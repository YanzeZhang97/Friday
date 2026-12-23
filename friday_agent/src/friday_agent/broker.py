"""Host run broker: the worker processes of one run and what the host does for them.

Code that an offline role wrote -- the program and the monitors -- runs in
worker processes (:mod:`friday_agent.isolation.worker`) inside the sandbox
(:mod:`friday_agent.sandbox`). The host keeps the native environment, the
gate, the records and the tools. A worker holds stand-ins: a tool call of the
program is one message to the host, which runs the tool and answers with what
a program may be given; a judgement of a monitor is one message to the monitor
worker.

Every wait of the host has a deadline, and a deadline that passes kills the
worker process:

* a worker has to report ready within ``start_s``;
* a monitor source has to be loaded within ``monitor_load_s`` -- loading runs
  its module-level code, in the worker;
* one judgement of a monitor has to be answered within ``monitor_callback_s``;
* the program has to give its result within ``program_s`` of its start;
* a worker has to take a message of the host within ``send_s``.

What a worker sends is not trusted: it is decoded by the wire format, which
runs no code of the sender and rebuilds values through their constructors; a
call of a tool that is not registered, or a message that is not one, ends the
worker and is reported. What the program worker tells of where a call came
from -- the functions of the program on its stack -- is taken in one bounded
form or not at all.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import math
import os
import re
import select
import subprocess
import time
from collections import deque
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import IO, Any

from cap_harness.errors import ApiError, ErrorCode
from cap_harness.registry import ToolRegistry, ToolSpec
from cap_harness.runtime import ProgramExecutionResult, ProgramExecutor

from friday_agent.isolation import wire
from friday_agent.isolation.loading import ERROR_TEXT
from friday_agent.isolation.worker import MAX_ORIGIN_FRAMES, MAX_ORIGIN_NAME
from friday_agent.sandbox import Sandbox


class WorkerLost(RuntimeError):
    """The worker process ended, or closed its channel."""

    monitor_detail = None  # the host's own error: its text is not a monitor's and is not recorded as one


class WorkerTimeout(RuntimeError):
    """The worker did not answer within its deadline and was killed."""

    monitor_detail = None


class WorkerProtocolError(RuntimeError):
    """The worker sent something that is not a message of the protocol and was killed."""

    monitor_detail = None


class MonitorRefused(ValueError):
    """The monitor worker refused a monitor source; the message says why."""


@dataclasses.dataclass(frozen=True)
class ProcessLimits:
    """Process-level limits of the workers of one run, in seconds of real time.

    ``program_s=None`` takes the wall clock of the episode. A run without
    either is refused: a program is never run without a limit.
    """

    start_s: float = 30.0
    monitor_load_s: float = 10.0
    monitor_callback_s: float = 2.0
    program_s: float | None = None
    send_s: float = 30.0
    memory_bytes: int = 8 * 1024**3
    cpu_margin_s: int = 60

    def __post_init__(self) -> None:
        for name in ("start_s", "monitor_load_s", "monitor_callback_s", "send_s"):
            _positive(name, getattr(self, name))
        if self.program_s is not None:
            _positive("program_s", self.program_s)
        if type(self.memory_bytes) is not int or self.memory_bytes < 256 * 1024**2:
            raise ValueError("memory_bytes must be an integer of at least 256 MiB")
        if type(self.cpu_margin_s) is not int or self.cpu_margin_s < 1:
            raise ValueError("cpu_margin_s must be a positive integer")


def _positive(name: str, value: Any) -> None:
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number of seconds")


class WorkerProcess:
    """One sandboxed worker and the two pipes to it."""

    def __init__(
        self,
        sandbox: Sandbox,
        mode: str,
        *,
        limits: ProcessLimits,
        cpu_seconds: int,
        log: IO[bytes] | None = None,
    ) -> None:
        self.mode = mode
        self._limits = limits
        self._reader = wire.FrameReader()
        self._bodies: deque[bytes] = deque()
        self._sent = hashlib.sha256()
        self.sent_frames = 0
        self.ended: str | None = None  # why the host gave the worker up, if it did
        self.ready: Mapping[str, Any] | None = None  # what the worker reported of itself when it started
        self._process = subprocess.Popen(  # noqa: S603 - the command is built by the sandbox
            sandbox.worker_argv(mode, memory_bytes=limits.memory_bytes, cpu_seconds=cpu_seconds),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log if log is not None else subprocess.DEVNULL,
            env={},
            cwd="/",
            close_fds=True,
            start_new_session=True,
        )
        assert self._process.stdin is not None and self._process.stdout is not None
        self._to_worker = self._process.stdin.fileno()
        self._from_worker = self._process.stdout.fileno()
        os.set_blocking(self._to_worker, False)
        os.set_blocking(self._from_worker, False)

    # ------------------------------------------------------------------- state
    @property
    def sent_sha256(self) -> str:
        """Digest of every byte the host sent to this worker, in order."""
        return self._sent.hexdigest()

    @property
    def alive(self) -> bool:
        return self.ended is None and self._process.poll() is None

    def kill(self, why: str) -> None:
        """End the worker now. The first reason is the one that is kept."""
        if self.ended is None:
            self.ended = why
        if self._process.poll() is None:
            self._process.kill()  # bubblewrap takes the sandboxed process with it
        with contextlib.suppress(subprocess.TimeoutExpired):
            self._process.wait(timeout=10)

    def close(self) -> None:
        self.kill("closed")
        for stream in (self._process.stdin, self._process.stdout):
            if stream is not None:
                with contextlib.suppress(OSError):
                    stream.close()

    # ---------------------------------------------------------------- messages
    def send(self, message: Any, deadline: float) -> None:
        """Send one message; ``WireError`` when it may not cross (nothing is sent then)."""
        data = wire.frame(message)
        if self.ended is not None:
            raise WorkerLost(self.ended)
        self._sent.update(data)
        self.sent_frames += 1
        view = memoryview(data)
        while view:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self.kill("send_timeout")
                raise WorkerTimeout("the worker did not take a message of the host in time")
            _, writable, _ = select.select([], [self._to_worker], [], remaining)
            if not writable:
                continue
            try:
                view = view[os.write(self._to_worker, view) :]
            except BlockingIOError:
                continue
            except OSError as error:
                self.kill("channel_closed")
                raise WorkerLost("the worker closed its channel") from error

    def receive(self, deadline: float) -> Any:
        """The next message of the worker, or the reason there is none."""
        while not self._bodies:
            if self.ended is not None:
                raise WorkerLost(self.ended)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self.kill("timeout")
                raise WorkerTimeout("the worker did not answer in time")
            readable, _, _ = select.select([self._from_worker], [], [], remaining)
            if not readable:
                continue
            try:
                data = os.read(self._from_worker, 1 << 20)
            except BlockingIOError:
                continue
            except OSError as error:
                self.kill("channel_closed")
                raise WorkerLost("the worker closed its channel") from error
            if not data:
                self.kill("ended")
                raise WorkerLost("the worker ended")
            try:
                self._bodies.extend(self._reader.feed(data))
            except wire.WireError as error:
                self.kill("protocol")
                raise WorkerProtocolError(str(error)) from error
        try:
            return wire.unpack(self._bodies.popleft())
        except wire.WireError as error:
            self.kill("protocol")
            raise WorkerProtocolError(str(error)) from error

    def expect(self, operation: str, deadline: float) -> dict[str, Any]:
        """The next message, which has to be a mapping with this ``op``."""
        message = self.receive(deadline)
        if type(message) is not dict or message.get("op") != operation:
            self.kill("protocol")
            raise WorkerProtocolError(f"expected {operation}")
        return message


# ------------------------------------------------------------------------------ monitors
_TYPE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


def _error_named(answer: Mapping[str, Any]) -> Exception:
    """An exception whose type has the name a monitor's own exception had in the worker.

    ``monitor_detail`` is what the worker told of it: the name, one line of
    text of at most :data:`ERROR_TEXT` characters, and the line in the source.
    The name is an identifier or it is replaced; a text or a line of another
    form is dropped. The text is the monitor's, never a statement of the host.
    """
    name = answer.get("type")
    safe = name if type(name) is str and _TYPE_NAME.fullmatch(name) else "MonitorError"
    message, line = answer.get("message"), answer.get("line")
    if type(message) is not str or len(message) > ERROR_TEXT or not message.isprintable():
        message = None
    if type(line) is not int or not 0 < line < 1_000_000:
        line = None
    error = type(safe, (Exception,), {})(message or "")
    error.monitor_detail = {"type": safe, "message": message, "line": line}
    return error


class RemoteMonitor:
    """One loaded monitor in the monitor worker, called like a monitor function."""

    def __init__(self, host: MonitorHost, slot: int) -> None:
        self._host = host
        self._slot = slot

    def __call__(
        self, public_observation: dict, action_intent: dict, public_receipt: dict, short_term_state: Any
    ) -> Any:
        # The short-term state of this monitor is kept by the worker, beside the monitor.
        return self._host.judge(self._slot, public_observation, action_intent, public_receipt)


class MonitorHost:
    """The monitor worker of one run, as the gated adapter uses it."""

    def __init__(self, worker: WorkerProcess, limits: ProcessLimits) -> None:
        self.worker = worker
        self._limits = limits
        self._slots = 0

    def load(self, name: str, source: str, window_steps: int) -> RemoteMonitor:
        """Load ``source`` in the worker; its module-level code runs there, under a deadline."""
        deadline = time.monotonic() + self._limits.monitor_load_s
        slot = self._slots
        self._slots += 1
        self.worker.send({"op": "load", "slot": slot, "source": source, "window_steps": window_steps}, deadline)
        answer = self.worker.receive(deadline)
        if type(answer) is dict and answer.get("op") == "loaded":
            return RemoteMonitor(self, slot)
        if type(answer) is dict and answer.get("op") == "refused" and type(answer.get("message")) is str:
            raise MonitorRefused(answer["message"])
        self.worker.kill("protocol")
        raise WorkerProtocolError(f"the monitor worker did not say whether {name} was loaded")

    def judge(self, slot: int, observation: dict, intent: dict, receipt: dict) -> Any:
        deadline = time.monotonic() + self._limits.monitor_callback_s
        self.worker.send(
            {"op": "judge", "slot": slot, "observation": observation, "intent": intent, "receipt": receipt}, deadline
        )
        answer = self.worker.receive(deadline)
        if type(answer) is dict and answer.get("op") == "judged" and "output" in answer:
            return answer["output"]
        if type(answer) is dict and answer.get("op") == "raise":
            raise _error_named(answer)
        self.worker.kill("protocol")
        raise WorkerProtocolError("the monitor worker did not answer a judgement")


# ------------------------------------------------------------------------------- program
@dataclasses.dataclass(frozen=True)
class ProgramOutcome:
    """How the program of a run ended, as the host saw it.

    ``ending`` is ``result`` (the worker sent the result of the program),
    ``timeout`` (stopped at its wall clock), ``lost`` (its process ended
    without a result) or ``protocol`` (it sent what is not a message, or
    called what is not a tool). ``served`` are the tools the host ran for it,
    in order. ``unsendable`` names tools whose result may not cross.
    """

    result: ProgramExecutionResult
    ending: str
    served: tuple[str, ...]
    unsendable: tuple[str, ...]


def host_tools(registry: ToolRegistry) -> dict[str, Callable[..., Any]]:
    """The public tools of ``registry`` by name, each returning what a program is given.

    The functions are those of upstream's executor: its projection of a result
    to its public value is applied on the host, before anything is sent.
    """
    namespace = ProgramExecutor(registry).public_namespace()
    tools: dict[str, Callable[..., Any]] = {}
    for spec in registry.all_specs(public_only=True):
        first, *rest = spec.name.split(".")
        target: Any = namespace[first]
        for part in rest:
            target = getattr(target, part)
        tools[spec.name] = target
    return tools


def _stopped(code: ErrorCode, message: str, **details: Any) -> ProgramExecutionResult:
    return ProgramExecutionResult(
        ok=False, result=None, stdout="", calls=(), error=ApiError(code=code, message=message, details=details)
    )


def _origin(told: Any) -> tuple[tuple[str, int], ...]:
    """Where a tool call came from, as its worker told it: functions of the program, each with a line.

    Taken only in the form Friday's worker gives it: at most
    :data:`MAX_ORIGIN_FRAMES` pairs of a name of at most
    :data:`MAX_ORIGIN_NAME` characters and a line of the source. Anything
    else is nothing told, and does not break the protocol: the call is served.
    """
    if type(told) not in (tuple, list) or len(told) > MAX_ORIGIN_FRAMES:
        return ()
    frames: list[tuple[str, int]] = []
    for frame in told:
        if type(frame) not in (tuple, list) or len(frame) != 2:
            return ()
        name, line = frame
        if type(name) is not str or len(name) > MAX_ORIGIN_NAME or type(line) is not int or line < 1:
            return ()
        frames.append((name, line))
    return tuple(frames)


SHARED_KINDS = ("watching", "unavailable", "entered", "returned", "raised", "end")
MAX_SHARED_VALUE = 8000  # characters of a returned value as the host keeps it


def _shared_row(told: Mapping[str, Any], asked: Collection[tuple[str, int]] = ()) -> dict[str, Any] | None:
    """A row of the worker's watch of the skill library, taken only in the form the watch gives it; None for anything else.

    The host keeps the row as evidence of what ran, so it takes nothing it cannot name: a kind of
    :data:`SHARED_KINDS`, a number of the entry, a name of at most :data:`MAX_ORIGIN_NAME` characters, a line, the
    frames an origin is taken with (:func:`_origin`), and a returned value as the watch encoded it.

    ``asked`` (framework 0.45.0): the functions the host itself asked the worker to watch, each as its name and
    its line. An entry into one of them is taken whatever the length of its name: the host named it first. Without
    this the row of an entry into a function with a long name was dropped while the count at the end of the run
    held the entry.
    """
    kind = told.get("kind")
    if kind not in SHARED_KINDS:
        return None
    short = lambda value: type(value) is str and len(value) <= 400  # noqa: E731
    if kind == "watching":
        return {"kind": kind, "functions": told["functions"]} if type(told.get("functions")) is int else None
    if kind == "unavailable":
        return {"kind": kind, "why": told["why"]} if short(told.get("why")) else None
    if kind == "end":
        entries = told.get("entries")
        if type(entries) is not dict or any(type(key) is not str or type(count) is not int for key, count in entries.items()) or type(told.get("rows_at_most")) is not int:
            return None
        return {"kind": kind, "entries": dict(entries), "rows_at_most": told["rows_at_most"]}
    if type(told.get("n")) is not int or told["n"] < 1:
        return None
    if kind == "entered":
        if type(told.get("function")) is not str or type(told.get("line")) is not int or told["line"] < 1:
            return None
        if len(told["function"]) > MAX_ORIGIN_NAME and (told["function"], told["line"]) not in asked:
            return None
        return {"kind": kind, "n": told["n"], "function": told["function"], "line": told["line"], "by": [list(frame) for frame in _origin(told.get("by"))]}
    if kind == "raised":
        return {"kind": kind, "n": told["n"], "exception": told["exception"]} if short(told.get("exception")) else None
    found: dict[str, Any] = {"kind": kind, "n": told["n"], "type": told["type"] if short(told.get("type")) else "?"}
    if "value" in told:
        try:
            written = json.dumps(told["value"], allow_nan=False)
        except (TypeError, ValueError):
            written = None
        if written is None or len(written) > MAX_SHARED_VALUE:
            found["not_recorded"] = "the value was not of the form the watch tells one in"
        else:
            found["value"] = json.loads(written)
    else:
        found["not_recorded"] = told["not_recorded"] if short(told.get("not_recorded")) else "the value was not recorded"
    return found


def serve_program(
    worker: WorkerProcess,
    *,
    source: str,
    specs: Iterable[ToolSpec],
    tools: Mapping[str, Callable[..., Any]],
    program_s: float,
    limits: ProcessLimits,
    on_call: Callable[[int | None, str | None, tuple[tuple[str, int], ...]], None] | None = None,
    planner: bool = False,
    on_note: Callable[[dict[str, Any]], None] | None = None,
    shared: Sequence[tuple[str, int]] | None = None,
    on_shared: Callable[[dict[str, Any]], None] | None = None,
    handed: str | None = None,
) -> ProgramOutcome:
    """Run ``source`` in the program worker and serve its tool calls until it ends.

    ``on_call`` is told the index and the name of each tool call before the
    host runs it -- the index is the one the program's own trace gives the
    call -- and the functions of the program that were on the stack when the
    call was made, as the worker told them: outermost first, each with its
    line, and none for a call from the top level of the source or when what
    the worker told is not of that form. It is told ``(None, None, ())`` when
    the program has ended. With ``planner`` the source was composed from a
    skill model: the worker runs it under its planner, and ``on_note`` is told
    each row of the planner's trace. A note from a program that has no
    planner breaks the protocol.

    ``shared`` (framework 0.44.0): the functions of the skill library in the
    source, each as its name and the line its code starts at. The worker then
    tells every entry into the code of one of them and how it ended, as it
    happens (:mod:`friday_agent.isolation.watch`), and ``on_shared`` is told
    each such row with the number of tool calls the host had served before it
    (``calls_served_before``): where in the run it happened. A row that is
    not of the watch's form is dropped, like an origin that is not of the
    worker's form. Without ``shared`` nothing is asked of the worker, and such
    a row breaks the protocol.

    ``handed`` (framework 1.0.1): what the Host hands the planner of this run
    at its start, beside the program (:func:`friday_agent.isolation.planner.with_handed`),
    as its JSON text. The source is the bundle's, byte for byte; without
    ``handed`` the request is what it was.
    """
    served: list[str] = []
    unsendable: list[str] = []
    watched = frozenset((str(name), int(line)) for name, line in shared or ())

    def outcome(result: ProgramExecutionResult, ending: str) -> ProgramOutcome:
        worker.kill(ending)
        if on_call is not None:
            on_call(None, None, ())
        return ProgramOutcome(result=result, ending=ending, served=tuple(served), unsendable=tuple(unsendable))

    deadline = time.monotonic() + program_s
    try:
        worker.send(
            {
                "op": "run",
                "source": source,
                "tools": [(spec.name, spec.layer, spec.capability) for spec in specs],
                **({"planner": True} if planner else {}),
                **({"shared": [(str(name), int(line)) for name, line in shared]} if shared is not None else {}),
                **({"handed": handed} if handed is not None else {}),  # 1.0.1: what the Host hands the planner at the start, as its JSON text
            },
            min(deadline, time.monotonic() + limits.send_s),
        )
        while True:
            message = worker.receive(deadline)
            operation = message.get("op") if type(message) is dict else None
            if operation == "result" and isinstance(message.get("result"), ProgramExecutionResult):
                return outcome(message["result"], "result")
            if operation == "note" and planner and type(message.get("row")) is dict:
                if on_note is not None:
                    on_note(message["row"])
                continue
            if operation == "shared" and shared is not None and type(message.get("row")) is dict:
                told = _shared_row(message["row"], watched)
                if told is not None and on_shared is not None:
                    on_shared({**told, "calls_served_before": len(served)})
                continue
            name, args, kwargs = (message.get(key) for key in ("tool", "args", "kwargs")) if operation == "call" else (None,) * 3
            if (
                type(name) is not str
                or name not in tools
                or type(args) is not tuple
                or type(kwargs) is not dict
                or any(type(key) is not str for key in kwargs)
            ):
                raise WorkerProtocolError("not a call of a registered tool")
            if on_call is not None:
                on_call(len(served), name, _origin(message.get("by")))
            served.append(name)
            try:
                answer: dict[str, Any] = {"op": "return", "value": tools[name](*args, **kwargs)}
            except Exception as error:  # noqa: BLE001 - the program is told, as it is in one process
                answer = wire.exception_message(error)
            send_deadline = min(deadline, time.monotonic() + limits.send_s)
            try:
                worker.send(answer, send_deadline)
            except wire.WireError:
                # The tool was run; what it returned is not a value that may cross.
                unsendable.append(name)
                worker.send(
                    wire.exception_message(TypeError(f"{name}: the result of the tool cannot be given to a program")),
                    send_deadline,
                )
    except WorkerTimeout:
        return outcome(
            _stopped(
                ErrorCode.TIMEOUT,
                "the program was stopped by the host: it did not end within its wall clock",
                limit_s=program_s,
            ),
            "timeout",
        )
    except WorkerLost:
        return outcome(
            _stopped(ErrorCode.EXECUTION_FAILED, "the process of the program ended without a result"), "lost"
        )
    except WorkerProtocolError:
        return outcome(
            _stopped(ErrorCode.EXECUTION_FAILED, "the process of the program broke the protocol of its channel"),
            "protocol",
        )
    except BaseException:
        worker.kill("interrupted")
        raise


# --------------------------------------------------------------------------- the workers
class Workers:
    """The worker processes of one run: one for the program, one for the monitors if there are any."""

    def __init__(self, program: WorkerProcess, monitors: MonitorHost | None) -> None:
        self.program = program
        self.monitors = monitors

    def describe(self) -> dict[str, Any]:
        """What the host knows of how the workers were used. Host-only."""

        def one(worker: WorkerProcess) -> dict[str, Any]:
            return {
                "ended": worker.ended,
                "sent_frames": worker.sent_frames,
                "sent_sha256": worker.sent_sha256,
                "reported_at_start": worker.ready,
            }

        return {
            "program": one(self.program),
            "monitors": None if self.monitors is None else one(self.monitors.worker),
        }


@contextlib.contextmanager
def started_workers(
    sandbox: Sandbox,
    *,
    limits: ProcessLimits,
    program_s: float,
    with_monitors: bool,
    log_dir: Path | None = None,
) -> Iterator[Workers]:
    """Start the workers of one run and wait until each reported ready; end them on the way out.

    ``log_dir`` is a directory of the host: what the worker processes write to
    their standard streams is kept there, never in a public record. Without it
    that output is dropped.
    """
    cpu_seconds = math.ceil(program_s) + limits.cpu_margin_s
    processes: list[WorkerProcess] = []
    logs: list[IO[bytes]] = []
    try:
        for mode in ("program", "monitors") if with_monitors else ("program",):
            log = None
            if log_dir is not None:
                log = open(Path(log_dir) / f"worker-{mode}.log", "ab")  # noqa: SIM115 - closed below
                logs.append(log)
            processes.append(WorkerProcess(sandbox, mode, limits=limits, cpu_seconds=cpu_seconds, log=log))
        deadline = time.monotonic() + limits.start_s
        for process in processes:
            ready = process.expect("ready", deadline)
            if ready.get("mode") != process.mode:
                process.kill("protocol")
                raise WorkerProtocolError("a worker reported another mode than it was started in")
            process.ready = {key: ready.get(key) for key in ("pid", "root", "limits")}
        yield Workers(processes[0], MonitorHost(processes[1], limits) if with_monitors else None)
    finally:
        for process in processes:
            process.close()
        for log in logs:
            log.close()
