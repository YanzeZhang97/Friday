"""The worker: the process in which a program or the monitors of a run are executed.

It is started in a sandbox by the host (``friday_agent.sandbox``), with two
pipes to it and nothing else: no file it can write, no network, no other
process in sight. It speaks the wire format on the pipes.

``program`` mode: wait for one program and its tool names, run the program
with ASPIRE v1's ``ProgramExecutor``, its code unchanged (framework 0.46.0:
through :class:`.loading.Executor`, which gives a source the names Friday
adds beside its tools), on stand-ins that send each tool call to the host
and return its answer, and send the result back. With
each call a stand-in tells which functions of the program were on the stack
when it was made (:func:`program_frames`). A program that was composed from
a skill model (``planner`` in the request) is given one more name, the entry
of the planner (:mod:`.planner`), and its stand-ins pass the planner's gate
first: no tool while the source is loaded, no control step outside a skill's
execution. The planner runs here, in this process; the rows of its trace go
to the host as notes. When the request names functions of the skill library
(``shared``, framework 0.44.0), every entry into the code of one of them is
told to the host as it happens (:mod:`.watch`); the program is told nothing.

``monitors`` mode: load monitor sources on request and answer one judgement
per request, each monitor with the short-term state it keeps here.

Before any of that code runs, the worker takes the pipes away from the
standard streams (what is printed goes to the host's log, not into the
channel), lowers its own limits (:func:`harden`) and makes the first call of
each reduction of an array itself (:func:`warm_array_methods`).
"""

from __future__ import annotations

import json
import os
import resource
import sys
import traceback
from typing import Any

import numpy as np
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES, ToolRegistry
from cap_harness.runtime import ProgramExecutionResult

from . import loading, planner, watch, wire

LOG_BYTES = 16 * 1024 * 1024
# What is told of where a tool call came from: so many frames of the program, a name of so many characters.
MAX_ORIGIN_FRAMES = 12
MAX_ORIGIN_NAME = 80
# The reductions and selections of an array that are warmed before a source runs.
ARRAY_METHODS = (
    "min",
    "max",
    "sum",
    "mean",
    "std",
    "var",
    "any",
    "all",
    "prod",
    "argmin",
    "argmax",
    "cumsum",
    "cumprod",
    "ptp",
    "trace",
    "nonzero",
    "round",
)


class Channel:
    """The two pipes to the host."""

    def __init__(self) -> None:
        self._input = os.fdopen(os.dup(0), "rb", buffering=0)
        self._output = os.fdopen(os.dup(1), "wb", buffering=0)
        os.dup2(2, 1)  # what is printed goes to the log of the host
        os.close(0)
        sys.stdout.reconfigure(line_buffering=True)  # a worker is ended by a kill: nothing may wait in a buffer

    def send(self, message: Any) -> None:
        self.send_frame(wire.frame(message))

    def send_frame(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            view = view[self._output.write(view) :]

    def receive(self) -> Any:
        body = wire.read_frame(self._input)
        if body is None:
            raise SystemExit(0)  # the host closed the channel
        return wire.unpack(body)


def harden(*, memory_bytes: int, cpu_seconds: int) -> dict[str, Any]:
    """Lower the limits of this process; they cannot be raised again."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LOG_BYTES, LOG_BYTES))
    resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))  # no further process and no further thread
    return {"memory_bytes": memory_bytes, "cpu_seconds": cpu_seconds, "processes": 0}


def warm_array_methods() -> None:
    """Make the first call of each reduction of an array here, before any source runs.

    NumPy's reductions (``min``, ``mean``, ``sum`` and the like) fetch a helper
    through an import on their first call, and CPython takes the import
    function from the builtins of the calling frame. Upstream's executor gives
    a source builtins without one, so the first such call made *by a source*
    fails with ``'mappingproxy' object has no attribute '__import__'`` (seen
    with NumPy 1.26.4). After one call from this module the helper is cached
    for the process and a source can reduce the arrays it is given. A method
    that is not listed here may still fail that way.
    """
    for kind in (np.float64, np.uint8, np.bool_):
        array = np.ones((2, 2), dtype=kind)
        for name in (*ARRAY_METHODS, "clip"):
            method = getattr(array, name, None)  # ``ptp`` is not a method in every NumPy
            if method is None:
                continue
            try:
                method(0, 1) if name == "clip" else method(1) if name == "round" else method()
            except TypeError:
                pass  # not defined for this type of element (a difference of booleans)


# ----------------------------------------------------------------------------- program
def program_frames() -> tuple[tuple[str, int], ...]:
    """The functions of the program on the caller's stack, outermost first, each with the line it is at.

    A frame belongs to the program when its code was compiled under the file
    name upstream's executor gives a source (``loading.SOURCE_FILE``). The top
    level of the source is not told: it is below every call. What stands
    between two functions of the program without being the program --
    upstream's executor, the planner, this module -- is left out. Of a deeper
    stack the innermost :data:`MAX_ORIGIN_FRAMES` frames are told, and a name
    is cut to :data:`MAX_ORIGIN_NAME` characters.
    """
    found: list[tuple[str, int]] = []
    frame = sys._getframe(1)
    while frame is not None and len(found) < MAX_ORIGIN_FRAMES:
        code = frame.f_code
        if code.co_filename == loading.SOURCE_FILE and code.co_name != "<module>":
            found.append((code.co_name[:MAX_ORIGIN_NAME], frame.f_lineno))
        frame = frame.f_back
    return tuple(reversed(found))


def _stand_in(channel: Channel, name: str):
    def tool(*args: Any, **kwargs: Any) -> Any:
        try:
            by = program_frames()
        except Exception:  # noqa: BLE001 - where a call came from is told beside it and never keeps it from being made
            by = ()
        try:
            request = wire.frame({"op": "call", "tool": name, "args": args, "kwargs": kwargs, "by": by})
        except wire.WireError as error:
            raise TypeError(f"{name}: {wire.NOT_SENT}: {error}") from None
        channel.send_frame(request)
        answer = channel.receive()
        if type(answer) is dict and answer.get("op") == "return":
            return answer.get("value")
        if type(answer) is dict and answer.get("op") == "raise":
            raise wire.exception_from(answer)
        raise RuntimeError("the host answered out of order")

    tool.__name__ = name.rsplit(".", 1)[-1]
    return tool


def _gated(gate: planner.ToolGate, name: str, tool: Any):
    def gated(*args: Any, **kwargs: Any) -> Any:
        gate.before(name)  # raises when the present phase of the planner may not call this tool
        result = tool(*args, **kwargs)
        gate.after(name, result)
        return result

    gated.__name__ = tool.__name__
    return gated


def _planner_entry(channel: Channel, gate: planner.ToolGate, handed: Any = None):
    started: list[bool] = []

    def note(row: dict[str, Any]) -> None:
        try:
            told = wire.frame({"op": "note", "row": row})
        except wire.WireError:
            told = wire.frame({"op": "note", "row": {"kind": str(row.get("kind")), "unsendable": True}})
        channel.send_frame(told)

    def run_skill_model(model: Any, options: Any) -> Any:
        if started:
            raise RuntimeError("the planner is the entry of the episode: it runs once")
        started.append(True)
        if handed is not None:  # 1.0.1: what the Host handed at the start of this run, beside the program
            return planner.run_skill_model(model, options, gate=gate, note=note, handed=handed)
        return planner.run_skill_model(model, options, gate=gate, note=note)

    return run_skill_model


def serve_program(channel: Channel) -> None:
    request = channel.receive()
    gate = planner.ToolGate() if request.get("planner") is True else None
    # The entry of the planner is a name of this process only: the host serves no tool of that name.
    allowed = (*SHARED_PUBLIC_TOOL_NAMES, *planner.FRIDAY_TOOLS)  # upstream's shared tools and Friday's own (framework 0.23.0)
    registry = ToolRegistry(shared_public_names=allowed) if gate is None else ToolRegistry(shared_public_names=(*allowed, planner.ENTRY_POINT))
    for name, layer, capability in request["tools"]:
        tool = _stand_in(channel, name)
        registry.add(name, tool if gate is None else _gated(gate, name, tool), layer=layer, capability=capability, public=True)
    if gate is not None:
        registry.add(planner.ENTRY_POINT, _planner_entry(channel, gate, request.get("handed")), layer="friday", capability="planning", public=True)
    watching = None
    if type(request.get("shared")) in (list, tuple):
        # Framework 0.44.0: the host asked for the passive record of the program's calls into the functions of its skill library
        # (:mod:`.watch`). The program is given nothing of it; without the request nothing is watched and the worker is what it was.
        def tell(row: dict[str, Any]) -> None:
            channel.send_frame(wire.frame({"op": "shared", "row": row}))

        try:
            watching = watch.Watch(tell, request["shared"], source_file=loading.SOURCE_FILE)
            watching.start()
        except Exception:  # noqa: BLE001 - a watch that cannot be made leaves the program as it is
            watching = None
    try:
        outcome = loading.Executor(registry).execute_program(request["source"])
    finally:
        if watching is not None:
            watching.stop()
    try:
        answer = wire.frame({"op": "result", "result": outcome})
    except wire.WireError as error:
        outcome = ProgramExecutionResult(
            ok=False,
            result=None,
            stdout=outcome.stdout,
            calls=outcome.calls,
            error=ApiError(
                code=ErrorCode.EXECUTION_FAILED,
                message=f"the result of the program cannot leave its process: {error}",
                details={"exception_type": "WireError"},
            ),
        )
        answer = wire.frame({"op": "result", "result": outcome})
    channel.send_frame(answer)


# ---------------------------------------------------------------------------- monitors
def serve_monitors(channel: Channel) -> None:
    loaded: dict[int, tuple[Any, loading.ShortTermState]] = {}
    logged: set[tuple[Any, ...]] = set()
    while True:
        request = channel.receive()
        operation = request["op"]
        if operation == "load":
            try:
                function = loading.load_monitor_function(request["source"])
            except ValueError as error:
                channel.send({"op": "refused", "message": str(error)[: wire.MAX_TEXT]})
                continue
            loaded[request["slot"]] = (function, loading.ShortTermState(window_steps=request["window_steps"]))
            channel.send({"op": "loaded"})
        elif operation == "judge":
            function, state = loaded[request["slot"]]
            try:
                output = function(request["observation"], request["intent"], request["receipt"], state)
            except Exception as error:  # noqa: BLE001 - a failing monitor is reported, not fatal
                told = loading.describe_error(error)
                place = (request["slot"], told["type"], told["line"])
                if place not in logged:  # the log is bounded: one trace per place, not one per step
                    logged.add(place)
                    traceback.print_exception(error, file=sys.stderr)
                    sys.stderr.flush()
                channel.send({"op": "raise", **told})
                continue
            try:
                answer = wire.frame({"op": "judged", "output": output})
            except wire.WireError:
                answer = wire.frame({"op": "raise", "type": "UnsendableOutput"})
            channel.send_frame(answer)
        else:
            raise SystemExit(2)


def main(mode: str, limits: str) -> None:
    channel = Channel()
    applied = harden(**json.loads(limits))
    warm_array_methods()
    # What this process finds around itself, for the host's record: the host does not take
    # a flag on a command line for an isolation.
    channel.send(
        {"op": "ready", "mode": mode, "limits": applied, "pid": os.getpid(), "root": sorted(os.listdir("/"))}
    )
    if mode == "program":
        serve_program(channel)
    elif mode == "monitors":
        serve_monitors(channel)
    else:
        raise SystemExit(2)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
