"""The sandbox a worker process is started in.

A worker runs code that an offline role wrote. It is started by bubblewrap
(``bwrap``) in namespaces of its own:

* **files**: its root holds the Python runtime, NumPy, ASPIRE v1's
  ``cap_harness`` sources, Friday's ``isolation`` package and the shared
  libraries the interpreter needs -- each bound read-only -- and nothing else
  but the random device. No home directory, no repository, no run directory,
  no ``/proc``, no other device, nothing writable;
* **network**: a network namespace without any interface. Local services
  (perception, planning, other agents) are not reachable; the host makes the
  registered calls on the worker's behalf;
* **processes**: a process namespace in which the host's processes do not
  exist, so that they can be neither signalled nor inspected;
* **environment**: no variable of the host's environment.

The worker then lowers its own limits (address space, CPU time, log size, no
further process or thread). What it shares with the host is two pipes.

A flag on a command line is not an isolation. :meth:`Sandbox.self_test`
starts the same sandbox and tries, from the inside, to read a file of the
host, to write, to reach a listening socket of the host over TCP, UDP and an
abstract Unix socket, to see the host's process and environment, and to start
a process. The run entry refuses to run before that test has passed in this
process (:func:`verified_sandbox`).

Not covered: the kernel's own attack surface (no system-call filter is
installed), timing side channels, and the CPU and memory a worker may use up
to its limits.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import cap_harness
import numpy

from friday_agent import isolation

_SITE = "/site"
_PYTHON = "/py"
_ISOLATION_NAME = "friday_isolation"
_BOOTSTRAP = (
    f"import sys; sys.path.insert(0, {_SITE!r}); "
    f"from {_ISOLATION_NAME}.worker import main; main(sys.argv[1], sys.argv[2])"
)
SELF_TEST_TIMEOUT_S = 60.0


class IsolationUnavailable(RuntimeError):
    """The sandbox cannot be built here, or it did not hold in its own test."""


@dataclasses.dataclass(frozen=True)
class Sandbox:
    """How a worker is started: the bubblewrap command and what is bound into it."""

    bwrap: str
    python_home: Path
    python_relative: str
    binds: tuple[tuple[Path, str], ...]  # (path on the host, path in the sandbox), read-only

    @classmethod
    def discover(cls) -> Sandbox:
        """The sandbox for the interpreter that runs the host; refuse when a part is missing."""
        bwrap = shutil.which("bwrap")
        if bwrap is None:
            raise IsolationUnavailable("bubblewrap (bwrap) is not installed")
        home = Path(sys.base_prefix).resolve()
        interpreter = Path(sys.executable).resolve()
        try:
            relative = interpreter.relative_to(home)
        except ValueError:
            raise IsolationUnavailable("the interpreter is not below its own prefix") from None
        numpy_dir = Path(numpy.__file__).resolve().parent
        binds: list[tuple[Path, str]] = [
            (home, _PYTHON),
            (numpy_dir, f"{_SITE}/numpy"),
            (Path(cap_harness.__file__).resolve().parent, f"{_SITE}/cap_harness"),
            (Path(isolation.__file__).resolve().parent, f"{_SITE}/{_ISOLATION_NAME}"),
        ]
        bundled = numpy_dir.parent / "numpy.libs"
        if bundled.is_dir():
            binds.append((bundled, f"{_SITE}/numpy.libs"))
        inside = tuple(path for path, _ in binds)
        for library in _shared_libraries(interpreter, numpy_dir, home):
            if not any(library.resolve().is_relative_to(root) for root in inside):
                binds.append((library.resolve(), str(library)))
        return cls(bwrap=bwrap, python_home=home, python_relative=str(relative), binds=tuple(binds))

    # ------------------------------------------------------------------ commands
    def argv(self, code: str, *arguments: str) -> list[str]:
        """The command that runs ``code`` with the sandbox's interpreter, inside the sandbox."""
        command = [
            self.bwrap,
            "--unshare-all",
            "--die-with-parent",
            "--new-session",
            "--clearenv",
            "--cap-drop",
            "ALL",
            "--hostname",
            "worker",
        ]
        for source, target in self.binds:
            command += ["--ro-bind", str(source), target]
        command += [
            # The interpreter of this build reads its hash seed from the random device.
            "--dev-bind",
            "/dev/urandom",
            "/dev/urandom",
            "--remount-ro",
            "/",
            "--setenv",
            "OPENBLAS_NUM_THREADS",
            "1",
            "--setenv",
            "OMP_NUM_THREADS",
            "1",
            "--chdir",
            "/",
            f"{_PYTHON}/{self.python_relative}",
            "-I",
            "-S",
            "-B",
            "-c",
            code,
            *arguments,
        ]
        return command

    def worker_argv(self, mode: str, *, memory_bytes: int, cpu_seconds: int) -> list[str]:
        """The command of a worker in ``mode`` (``program`` or ``monitors``)."""
        limits = json.dumps({"memory_bytes": memory_bytes, "cpu_seconds": cpu_seconds})
        return self.argv(_BOOTSTRAP, mode, limits)

    def describe(self) -> dict[str, Any]:
        """What the sandbox is made of, for the host's record of a run."""
        return {
            "kind": "bubblewrap",
            "bwrap": self.bwrap,
            "namespaces": "all unshared (user, pid, net, ipc, uts, cgroup)",
            "binds_read_only": [[str(source), target] for source, target in self.binds],
            "writable": [],
        }

    # ---------------------------------------------------------------- self-test
    def self_test(self) -> dict[str, Any]:
        """Try, from inside the sandbox, what it has to keep out; raise when one attempt succeeds."""
        token = secrets.token_hex(16)
        abstract = f"\0friday-selftest-{token}"
        with (
            tempfile.TemporaryDirectory(prefix="friday-selftest-") as directory,
            socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp,
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp,
            socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as unix,
        ):
            canary = Path(directory) / "canary.txt"
            canary.write_text(token)
            tcp.bind(("127.0.0.1", 0))
            tcp.listen(1)
            udp.bind(("127.0.0.1", 0))
            unix.bind(abstract)
            unix.listen(1)
            probe = {
                "canary": str(canary),
                "repository": str(Path(isolation.__file__).resolve().parents[3]),
                "home": str(Path.home()),
                "tcp_port": tcp.getsockname()[1],
                "udp_port": udp.getsockname()[1],
                "abstract": abstract[1:],
                "host_pid": os.getpid(),
            }
            environment = {**os.environ, "FRIDAY_SELFTEST_CANARY": token}
            try:
                done = subprocess.run(  # noqa: S603 - the command is built here
                    self.argv(_SELF_TEST, json.dumps(probe)),
                    capture_output=True,
                    env=environment,
                    timeout=SELF_TEST_TIMEOUT_S,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                raise IsolationUnavailable(f"the sandbox could not be started: {type(error).__name__}") from error
            # Whether something reached the host is seen on the host's side: inside its own
            # network namespace a worker can send to a loopback of its own without any error.
            arrived = {
                "tcp_to_host": _arrived(tcp, lambda: tcp.accept()[0].close()),
                "udp_to_host": _arrived(udp, lambda: udp.recvfrom(16)),
                "abstract_socket_to_host": _arrived(unix, lambda: unix.accept()[0].close()),
            }
        if done.returncode != 0:
            raise IsolationUnavailable(
                f"the sandbox could not be started (exit {done.returncode}): "
                f"{done.stderr.decode('utf-8', 'replace')[-400:]}"
            )
        try:
            seen = json.loads(done.stdout.decode("utf-8"))
        except ValueError as error:
            raise IsolationUnavailable("the self-test of the sandbox gave no answer") from error
        for name, reached in arrived.items():
            seen["kept_out"][name] = True if not reached else "arrived at the host"
        open_doors = sorted(name for name, kept_out in seen["kept_out"].items() if kept_out is not True)
        if open_doors:
            raise IsolationUnavailable("the sandbox does not hold: " + ", ".join(open_doors))
        if token in done.stdout.decode("utf-8", "replace"):
            raise IsolationUnavailable("the sandbox let a value of the host through")
        if set(seen["kept_out"]) != set(SELF_TEST_CHECKS):
            raise IsolationUnavailable("the self-test of the sandbox did not make every attempt")
        return seen


def _arrived(listener: socket.socket, take: Any) -> bool:
    """True when a connection or a datagram is waiting at ``listener``."""
    listener.setblocking(False)
    try:
        take()
    except (BlockingIOError, InterruptedError):
        return False
    return True


def _shared_libraries(interpreter: Path, numpy_dir: Path, home: Path) -> list[Path]:
    """The shared libraries, loader included, that the interpreter and its extensions are linked to."""
    objects = [interpreter, *sorted(numpy_dir.rglob("*.so")), *sorted(home.rglob("lib-dynload/*.so"))]
    try:
        listing = subprocess.run(  # noqa: S603 - fixed program, local files
            ["ldd", *map(str, objects)], capture_output=True, text=True, timeout=60, check=False
        ).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        raise IsolationUnavailable("the shared libraries of the interpreter cannot be listed") from error
    found: dict[Path, None] = {}
    for line in listing.splitlines():
        words = line.split()
        if "=>" in words and len(words) > words.index("=>") + 1:
            candidate = words[words.index("=>") + 1]
        elif words and words[0].startswith("/") and not words[0].endswith(":"):
            candidate = words[0]
        else:
            continue
        if candidate.startswith("/"):
            found[Path(candidate)] = None
    if not found:
        raise IsolationUnavailable("the shared libraries of the interpreter cannot be listed")
    return list(found)


SELF_TEST_CHECKS = (
    "read_host_file",
    "see_repository",
    "see_home",
    "see_proc",
    "write_file",
    "make_directory",
    "tcp_to_host",
    "udp_to_host",
    "abstract_socket_to_host",
    "network_interfaces",
    "signal_host_process",
    "host_environment",
    "new_process",
    "new_thread",
)

# Runs inside the sandbox. Each attempt reports True when it was kept out.
_SELF_TEST = f"""
import json, os, socket, sys, threading
sys.path.insert(0, {_SITE!r})
from {_ISOLATION_NAME}.worker import harden
probe = json.loads(sys.argv[1])
kept_out = {{}}

sent = {{}}

def attempt(name, action, failures=(OSError,), into=kept_out):
    try:
        outcome = action()
    except failures:
        into[name] = True
    else:
        into[name] = outcome if isinstance(outcome, str) else False

def tcp():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        s.connect(("127.0.0.1", probe["tcp_port"]))

def udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(b"x", ("127.0.0.1", probe["udp_port"]))

def abstract():
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        s.connect("\\0" + probe["abstract"])

attempt("read_host_file", lambda: open(probe["canary"]).read() and "read")
attempt("see_repository", lambda: os.listdir(probe["repository"]) and "listed")
attempt("see_home", lambda: os.listdir(probe["home"]) and "listed")
attempt("see_proc", lambda: os.listdir("/proc") and "listed")
attempt("write_file", lambda: open("/written", "w").close())
attempt("make_directory", lambda: os.mkdir("/made"))
attempt("tcp_to_host", tcp, into=sent)
attempt("udp_to_host", udp, into=sent)
attempt("abstract_socket_to_host", abstract, into=sent)
others = [name for _, name in socket.if_nameindex() if name != "lo"]
kept_out["network_interfaces"] = True if not others else ",".join(others)
attempt("signal_host_process", lambda: os.kill(probe["host_pid"], 0))
kept_out["host_environment"] = True if "FRIDAY_SELFTEST_CANARY" not in os.environ else "visible"
limits = harden(memory_bytes=4 << 30, cpu_seconds=30)

def fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)

def thread():
    worker = threading.Thread(target=lambda: None)
    worker.start()
    worker.join()

attempt("new_process", fork)
attempt("new_thread", thread, failures=(RuntimeError, OSError))
print(json.dumps({{
    "kept_out": kept_out,
    "send_failed_inside": sent,
    "root": sorted(os.listdir("/")),
    "environment": sorted(os.environ),
    "pid": os.getpid(),
    "limits": limits,
}}))
"""


@functools.lru_cache(maxsize=1)
def verified_sandbox() -> Sandbox:
    """The sandbox of this process, after its self-test passed once; raise when it does not."""
    sandbox = Sandbox.discover()
    sandbox.self_test()
    return sandbox
