"""The sandbox of the worker processes: what it keeps out, tried from the inside."""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
from pathlib import Path

import pytest

from friday_agent.sandbox import SELF_TEST_CHECKS, IsolationUnavailable, Sandbox, verified_sandbox

REPOSITORY = Path(__file__).resolve().parents[3]


def _inside(sandbox: Sandbox, code: str, *arguments: str, **options) -> subprocess.CompletedProcess:
    return subprocess.run(sandbox.argv(code, *arguments), capture_output=True, text=True, timeout=60, **options)


def _json_inside(sandbox: Sandbox, code: str, *arguments: str):
    done = _inside(sandbox, code, *arguments)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def sandbox() -> Sandbox:
    return verified_sandbox()


def test_the_self_test_makes_every_attempt_and_each_is_kept_out(sandbox):
    seen = sandbox.self_test()

    assert set(seen["kept_out"]) == set(SELF_TEST_CHECKS)
    assert all(value is True for value in seen["kept_out"].values()), seen["kept_out"]
    assert len(SELF_TEST_CHECKS) == 14


def test_the_root_of_a_worker_holds_the_runtime_and_nothing_of_the_host(sandbox):
    seen = sandbox.self_test()

    assert seen["root"] == ["dev", "lib", "lib64", "py", "site"]
    assert seen["environment"] == ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "PWD"]
    assert seen["pid"] <= 3  # a process namespace of its own
    listing = _json_inside(
        sandbox,
        "import json, os; print(json.dumps({d: sorted(os.listdir('/' + d)) for d in ('dev', 'site')}))",
    )
    assert listing["dev"] == ["urandom"]
    assert set(listing["site"]) <= {"cap_harness", "friday_isolation", "numpy", "numpy.libs"}


def test_what_is_bound_is_the_runtime_and_the_isolation_package_only(sandbox):
    targets = [target for _, target in sandbox.binds]
    sources = [source for source, _ in sandbox.binds]

    assert targets[:4] == ["/py", "/site/numpy", "/site/cap_harness", "/site/friday_isolation"]
    assert all(target.startswith(("/py", "/site/", "/lib/", "/lib64/", "/usr/lib/")) for target in targets)
    # Of Friday, only the package that runs inside the worker: not the gate, not the fake, not the records.
    friday = [source for source in sources if REPOSITORY in source.parents]
    assert friday == [REPOSITORY / "friday_agent" / "src" / "friday_agent" / "isolation"]
    # Framework 0.44.0: and the watch of the calls into the skill library, which runs beside the program in the worker.
    assert sorted(path.name for path in friday[0].glob("*.py")) == ["__init__.py", "loading.py", "planner.py", "watch.py", "wire.py", "worker.py"]
    # No directory of tasks, of runs or of the user is bound, whole or in part.
    home = Path.home()
    assert not any(source == home or source in (REPOSITORY, REPOSITORY.parent) for source in sources)
    assert not any("libero" in str(source).lower().replace(".venv-libero", "") for source in sources)
    assert sandbox.describe()["writable"] == []


def test_every_bind_is_read_only_and_nothing_else_is_shared(sandbox):
    command = sandbox.argv("pass")

    flags = [word for word in command if word.startswith("--")]
    assert set(flags) == {
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--cap-drop",
        "--hostname",
        "--ro-bind",
        "--dev-bind",
        "--remount-ro",
        "--setenv",
        "--chdir",
    }
    assert flags.count("--dev-bind") == 1 and command[command.index("--dev-bind") + 1] == "/dev/urandom"
    assert "--share-net" not in command and "--bind" not in command and "--tmpfs" not in command
    assert command[command.index("--chdir") + 2 :][1:4] == ["-I", "-S", "-B"]


@pytest.mark.parametrize(
    "attempt",
    [
        "open('/site/friday_isolation/planted.py', 'w')",
        "open('/py/planted', 'w')",
        "open('/planted', 'w')",
        "open('/dev/planted', 'w')",
        "os.mkdir('/tmp')",
        "open('/site/friday_isolation/wire.py', 'a')",
        "os.mkdir('/site/friday_isolation/planted_directory')",
        "os.symlink('/site', '/link')",
        f"open({str(REPOSITORY / 'PROJECT.md')!r})",
        f"os.listdir({str(REPOSITORY.parent)!r})",
        f"os.listdir({str(Path.home())!r})",
        "os.listdir('/proc')",
        "os.listdir('/etc')",
        "os.listdir('/tmp')",
        "open('/etc/passwd')",
        "open('/proc/self/environ')",
    ],
)
def test_a_worker_can_neither_write_nor_read_outside_its_runtime(sandbox, attempt):
    done = _inside(sandbox, f"import os\ntry:\n    {attempt}\nexcept OSError as error:\n    print(type(error).__name__)\n")

    planted = [REPOSITORY / "friday_agent/src/friday_agent/isolation" / name for name in ("planted.py", "planted_directory")]
    planted.append(sandbox.python_home / "planted")
    reached_the_host = [path for path in planted if path.exists()]
    for path in reached_the_host:  # only when the sandbox is broken: leave nothing behind
        path.rmdir() if path.is_dir() else path.unlink()
    assert reached_the_host == []
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() in {"OSError", "PermissionError", "FileNotFoundError", "NotADirectoryError"}, done.stdout


def test_an_array_method_that_writes_a_file_fails_in_a_worker(sandbox):
    code = (
        "import sys; sys.path.insert(0, '/site'); import numpy as np\n"
        "for write in (lambda a: a.tofile('/dump.bin'), lambda a: a.dump('/dump.pkl'), lambda a: np.save('/dump.npy', a)):\n"
        "    try:\n        write(np.arange(3))\n    except OSError as error:\n        print(type(error).__name__)\n"
    )
    done = _inside(sandbox, code)

    assert done.returncode == 0, done.stderr
    assert len(done.stdout.split()) == 3


def test_a_variable_of_the_host_environment_does_not_reach_a_worker(sandbox):
    done = _inside(
        sandbox,
        "import os; print(sorted(os.environ))",
        env={**os.environ, "ANTHROPIC_API_KEY": "sk-not-a-key", "CLAUDE_CODE_OAUTH_TOKEN": "not-a-token"},
    )

    assert done.returncode == 0, done.stderr
    assert "ANTHROPIC" not in done.stdout and "CLAUDE" not in done.stdout and "HOME" not in done.stdout


def test_a_worker_whose_parent_ends_does_not_stay(sandbox):
    # The worker of a host that is killed must not go on running a program.
    starter = subprocess.Popen(
        ["bash", "-c", 'exec "$@"', "starter", *sandbox.argv("import time; time.sleep(600)")],
        start_new_session=True,
    )
    try:
        deadline = __import__("time").monotonic() + 20

        def sleepers() -> list[str]:
            listing = subprocess.run(["pgrep", "-g", str(starter.pid), "-a"], capture_output=True, text=True)
            return [line for line in listing.stdout.splitlines() if "time.sleep(600)" in line]

        while not sleepers() and __import__("time").monotonic() < deadline:
            __import__("time").sleep(0.05)
        assert sleepers()
        starter.kill()
        starter.wait(timeout=10)
        while sleepers() and __import__("time").monotonic() < deadline:
            __import__("time").sleep(0.05)
        assert sleepers() == []
    finally:
        if starter.poll() is None:
            starter.kill()


# ------------------------------------------------- a sandbox that does not hold is found
def _leaky(sandbox: Sandbox, **changes) -> Sandbox:
    return dataclasses.replace(sandbox, **changes)


def test_a_sandbox_that_binds_a_directory_of_the_host_fails_its_self_test(sandbox):
    leaky = _leaky(sandbox, binds=(*sandbox.binds, (Path("/tmp"), "/tmp")))

    with pytest.raises(IsolationUnavailable, match="read_host_file"):
        leaky.self_test()


def test_a_sandbox_that_shows_the_repository_fails_its_self_test(sandbox):
    leaky = _leaky(sandbox, binds=(*sandbox.binds, (REPOSITORY, str(REPOSITORY))))

    with pytest.raises(IsolationUnavailable, match="see_repository"):
        leaky.self_test()


def test_a_sandbox_that_shares_the_network_fails_its_self_test(sandbox):
    @dataclasses.dataclass(frozen=True)
    class Networked(Sandbox):
        def argv(self, code: str, *arguments: str) -> list[str]:
            command = super().argv(code, *arguments)
            index = command.index("--unshare-all")
            return [*command[: index + 1], "--share-net", *command[index + 1 :]]

    networked = Networked(**{field.name: getattr(sandbox, field.name) for field in dataclasses.fields(sandbox)})

    with pytest.raises(IsolationUnavailable) as refused:
        networked.self_test()
    assert {"tcp_to_host", "udp_to_host", "abstract_socket_to_host", "network_interfaces"} & set(
        str(refused.value).replace(",", " ").split()
    )


def test_a_sandbox_that_keeps_the_environment_fails_its_self_test(sandbox):
    @dataclasses.dataclass(frozen=True)
    class Talkative(Sandbox):
        def argv(self, code: str, *arguments: str) -> list[str]:
            return [word for word in super().argv(code, *arguments) if word != "--clearenv"]

    talkative = Talkative(**{field.name: getattr(sandbox, field.name) for field in dataclasses.fields(sandbox)})

    with pytest.raises(IsolationUnavailable, match="host_environment"):
        talkative.self_test()


def test_what_arrives_at_the_host_is_looked_at_on_the_host(sandbox, monkeypatch):
    import socket

    from friday_agent import sandbox as sandbox_module

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener, socket.socket() as caller:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        assert sandbox_module._arrived(listener, lambda: listener.accept()[0].close()) is False
        caller.connect(listener.getsockname())
        assert sandbox_module._arrived(listener, lambda: listener.accept()[0].close()) is True

    # A sandbox whose worker says that nothing could be sent, while something arrived, does not hold.
    monkeypatch.setattr(sandbox_module, "_arrived", lambda listener, take: True)
    with pytest.raises(IsolationUnavailable, match="abstract_socket_to_host, tcp_to_host, udp_to_host"):
        sandbox.self_test()


def test_a_self_test_that_skips_an_attempt_does_not_pass(sandbox, monkeypatch):
    from friday_agent import sandbox as sandbox_module

    monkeypatch.setattr(sandbox_module, "SELF_TEST_CHECKS", (*SELF_TEST_CHECKS, "an_attempt_that_was_not_made"))

    with pytest.raises(IsolationUnavailable, match="did not make every attempt"):
        sandbox.self_test()


def test_a_sandbox_that_cannot_start_is_unavailable(sandbox):
    with pytest.raises(IsolationUnavailable, match="could not be started"):
        _leaky(sandbox, bwrap="/nonexistent/bwrap").self_test()
    with pytest.raises(IsolationUnavailable, match="could not be started"):
        _leaky(sandbox, python_relative="bin/no-such-python").self_test()


def test_without_bubblewrap_no_sandbox_is_discovered(monkeypatch):
    monkeypatch.setattr("friday_agent.sandbox.shutil.which", lambda name: None)

    with pytest.raises(IsolationUnavailable, match="bwrap"):
        Sandbox.discover()
