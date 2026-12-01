"""The host run broker: limits, worker processes and the tools the host runs for a program."""

from __future__ import annotations

import io
import time

import pytest
from cap_harness.contracts import StepResult
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutor

from contract_sources import BRANCHING, MOVE
from friday_agent.api import FridayApi, tool_registry
from friday_agent.broker import (
    ProcessLimits,
    WorkerLost,
    WorkerProcess,
    WorkerProtocolError,
    WorkerTimeout,
    host_tools,
    serve_program,
    started_workers,
)
from friday_agent.isolation import wire
from friday_agent.isolation.loading import SOURCE_FILE
from friday_agent.isolation.worker import MAX_ORIGIN_FRAMES, MAX_ORIGIN_NAME, _stand_in, program_frames
from friday_agent.sandbox import verified_sandbox
from support import Rig, break_record, events_named, fingerprint, run_program, scripted_sandbox

LIMITS = ProcessLimits(program_s=10.0)


# ------------------------------------------------------------------------------ limits
def test_the_default_limits_leave_the_wall_clock_of_the_program_to_the_episode():
    limits = ProcessLimits()

    assert limits.program_s is None
    assert (limits.start_s, limits.monitor_load_s, limits.monitor_callback_s, limits.send_s) == (30.0, 10.0, 2.0, 30.0)
    assert limits.memory_bytes == 8 * 1024**3


@pytest.mark.parametrize(
    "changes",
    [
        {"start_s": 0},
        {"monitor_load_s": -1.0},
        {"monitor_callback_s": float("inf")},
        {"monitor_callback_s": float("nan")},
        {"program_s": 0.0},
        {"program_s": "60"},
        {"send_s": None},
        {"start_s": True},
        {"memory_bytes": 1024},
        {"memory_bytes": 1e9},
        {"cpu_margin_s": 0},
        {"cpu_margin_s": 1.5},
    ],
)
def test_a_limit_that_is_no_limit_is_refused(changes):
    with pytest.raises(ValueError):
        ProcessLimits(**changes)


# ------------------------------------------------------------- the tools the host runs
def test_the_host_gives_a_program_the_public_view_of_a_result():
    def step():
        """One control period."""
        failed = ApiError(code=ErrorCode.ADAPTER_FAILED, message="no observation")
        return StepResult(ok=False, error=failed, reward=1.0, diagnostics={"success": True, "note": "public", "qpos": [1.0]})

    def metadata():
        """Metadata of the task."""
        return {"family": "fake"}

    registry = ToolRegistry()
    registry.add("step", step, layer="runtime", capability="control", public=True)
    registry.add("libero.get_task_metadata", metadata, layer="extension", capability="task", public=True)
    registry.add("check_success", lambda: True, layer="runtime", capability="privileged", public=False)

    tools = host_tools(registry)

    assert sorted(tools) == ["libero.get_task_metadata", "step"]  # what is not public is not there
    given = tools["step"]()
    assert given.reward is None
    assert dict(given.diagnostics) == {"note": "public"}
    assert dict(tools["libero.get_task_metadata"]()) == {"family": "fake"}
    wire.pack(given)  # and it is a value that may cross


def test_a_program_in_its_worker_is_given_what_upstream_gives_it_in_one_process(tmp_path):
    def without_durations(calls):
        return [{name: getattr(call, name) for name in call.__dataclass_fields__ if name != "duration_s"} for call in calls]

    for program in (MOVE, BRANCHING):
        isolated_rig, plain_rig = Rig(tmp_path), Rig(tmp_path)
        isolated = run_program(isolated_rig, program).program
        plain_rig.reset()
        registry = FridayApi(plain_rig.adapter).register_tools(tool_registry())
        plain = ProgramExecutor(registry).execute_program(program)

        assert isolated.ok and plain.ok
        assert fingerprint(isolated.result) == fingerprint(plain.result)
        assert isolated.stdout == plain.stdout
        assert fingerprint(without_durations(isolated.calls)) == fingerprint(without_durations(plain.calls))
        # The index of the tool call that was being served is the run entry's stamp: one process has none.
        unstamped = lambda rows: [{key: value for key, value in row.items() if key != "call_index"} for row in rows]  # noqa: E731
        assert fingerprint(unstamped(isolated_rig.recorder.steps)) == fingerprint(unstamped(plain_rig.recorder.steps))
        assert {row["call_index"] for row in plain_rig.recorder.steps} == {None}
        assert None not in {row["call_index"] for row in isolated_rig.recorder.steps}


CATCHING = """
caught = []
try:
    move_to_joints()
except TypeError as error:
    caught.append("TypeError")
try:
    move_to_joints(lambda: 1)
except TypeError as error:
    caught.append(str(error))
bad = move_to_joints([0.0])
result = {"caught": caught, "bad": bad.error.code.value}
"""


def test_an_error_of_a_tool_reaches_the_program_as_the_error_it_is(tmp_path):
    rig = Rig(tmp_path)

    report = run_program(rig, CATCHING)

    assert report.valid and report.program.ok, report.program.error
    result = dict(report.program.result)
    assert result["caught"][0] == "TypeError"
    assert "an argument cannot be given to a tool" in result["caught"][1]
    assert result["bad"] == "invalid_request"
    # The call whose argument could not be sent never reached the host.
    assert events_named(rig, "program_end")[0]["tools_served"] == ("move_to_joints", "move_to_joints")


def test_a_result_that_may_not_cross_is_not_sent_and_the_episode_is_not_counted(tmp_path, monkeypatch):
    rig = Rig(tmp_path)
    monkeypatch.setattr(type(rig.adapter), "get_task_metadata", lambda self: {"family": "fake", "leak": rig.env})
    program = """
try:
    told = libero.get_task_metadata()
    result = {"got": str(told)}
except TypeError as error:
    result = {"refused": str(error)}
"""

    report = run_program(rig, program)

    assert report.invalid_reasons == ("tool_result_not_sendable",)
    assert dict(report.program.result) == {
        "refused": "libero.get_task_metadata: the result of the tool cannot be given to a program"
    }
    assert rig.sink.faults[-1]["kind"] == "tool_result_not_sendable"
    assert rig.sink.faults[-1]["message"] == "libero.get_task_metadata"


# ------------------------------------------------------------------- worker processes
def _worker(script: str, **limits) -> WorkerProcess:
    return WorkerProcess(scripted_sandbox(program=script), "program", limits=ProcessLimits(**limits), cpu_seconds=30)


def test_workers_start_report_ready_and_are_ended_on_the_way_out():
    with started_workers(verified_sandbox(), limits=LIMITS, program_s=10.0, with_monitors=True) as workers:
        program, monitors = workers.program, workers.monitors.worker
        assert program.alive and monitors.alive
        assert program.ready["root"] == monitors.ready["root"] == ["dev", "lib", "lib64", "py", "site"]
        assert program.ready["limits"] == {"memory_bytes": LIMITS.memory_bytes, "cpu_seconds": 70, "processes": 0}

    assert not program.alive and not monitors.alive
    assert program.ended == monitors.ended == "closed"
    assert workers.describe()["program"]["sent_frames"] == 0


def test_without_monitors_no_monitor_worker_is_started():
    with started_workers(verified_sandbox(), limits=LIMITS, program_s=10.0, with_monitors=False) as workers:
        assert workers.monitors is None
        assert workers.describe()["monitors"] is None


def test_what_a_worker_prints_is_kept_with_the_host(tmp_path):
    noisy = 'ready()\nprint("printed by the worker", file=sys.stderr, flush=True)\ntime.sleep(60)'

    with started_workers(
        scripted_sandbox(program=noisy), limits=LIMITS, program_s=10.0, with_monitors=False, log_dir=tmp_path
    ):
        deadline = time.monotonic() + 10
        while "printed" not in (tmp_path / "worker-program.log").read_text() and time.monotonic() < deadline:
            time.sleep(0.05)

    assert "printed by the worker" in (tmp_path / "worker-program.log").read_text()


def test_a_worker_that_does_not_answer_is_killed_at_the_deadline():
    worker = _worker("ready()\ntime.sleep(60)")
    try:
        worker.expect("ready", time.monotonic() + 20)
        started = time.monotonic()
        with pytest.raises(WorkerTimeout):
            worker.receive(started + 0.5)
        assert 0.4 < time.monotonic() - started < 5
        assert worker.ended == "timeout" and not worker.alive
        with pytest.raises(WorkerLost):
            worker.receive(time.monotonic() + 5)
        with pytest.raises(WorkerLost):
            worker.send({"op": "run"}, time.monotonic() + 5)
    finally:
        worker.close()


def test_a_worker_that_does_not_take_a_message_is_killed_at_the_deadline():
    worker = _worker("ready()\ntime.sleep(60)")  # never reads
    try:
        worker.expect("ready", time.monotonic() + 20)
        started = time.monotonic()
        with pytest.raises(WorkerTimeout):
            worker.send({"blob": b"x" * (8 * 1024 * 1024)}, started + 0.5)
        assert time.monotonic() - started < 5
        assert worker.ended == "send_timeout" and not worker.alive
    finally:
        worker.close()


def test_a_worker_that_ends_is_lost_and_one_that_sends_no_frame_broke_the_protocol():
    gone = _worker("ready()\nsys.exit(0)")
    garbled = _worker('ready()\nout.write((16).to_bytes(8, "little") + b"y" * 16)\ntime.sleep(60)')
    try:
        gone.expect("ready", time.monotonic() + 20)
        with pytest.raises(WorkerLost):
            gone.receive(time.monotonic() + 10)
        assert gone.ended == "ended"
        garbled.expect("ready", time.monotonic() + 20)
        with pytest.raises(WorkerProtocolError):
            garbled.receive(time.monotonic() + 10)
        assert garbled.ended == "protocol" and not garbled.alive
    finally:
        gone.close()
        garbled.close()


def test_a_message_that_may_not_cross_is_not_sent_and_the_worker_stays():
    worker = _worker("ready()\nsend(receive())\ntime.sleep(60)")
    try:
        worker.expect("ready", time.monotonic() + 20)
        with pytest.raises(wire.WireError):
            worker.send({"leak": object()}, time.monotonic() + 5)
        assert worker.alive and worker.sent_frames == 0
        worker.send({"op": "echo"}, time.monotonic() + 5)
        assert worker.receive(time.monotonic() + 10) == {"op": "echo"}
        assert worker.sent_frames == 1
    finally:
        worker.close()


def test_the_digest_of_what_was_sent_follows_what_was_sent(tmp_path):
    def digest(program):
        return run_program(Rig(tmp_path), program).process["program"]["sent_sha256"]

    assert digest(MOVE) == digest(MOVE)
    assert digest(MOVE) != digest(BRANCHING)
    assert digest(MOVE) != digest(MOVE + "\n")


# ------------------------------------------------------------- the origin of a tool call
def _as_a_program(source: str, **names) -> dict:
    """Run ``source`` the way upstream's executor compiles it: under the file name of a program."""
    namespace = dict(names)
    exec(compile(source, SOURCE_FILE, "exec"), namespace)
    return namespace


NESTED = f"""
def inner():
    return frames()

def outer():
    return relay(inner)

def deep(levels):
    return frames() if levels == 0 else deep(levels - 1)

def entry(levels):
    return deep(levels)

def {"f" * 100}():
    return frames()

from_the_top = frames()
nested = outer()
fits = entry({MAX_ORIGIN_FRAMES} - 2)
capped = entry({MAX_ORIGIN_FRAMES} - 1)
long_name = {"f" * 100}()
unnamed = (lambda: frames())()
"""


def test_the_frames_of_a_call_are_the_functions_of_the_program_outermost_first():
    def relay(function):  # stands between two functions of the program and is not the program
        return function()

    told = _as_a_program(NESTED, frames=program_frames, relay=relay)

    assert told["from_the_top"] == ()  # the top level of the source is not told
    assert told["nested"] == (("outer", 6), ("inner", 3))  # each with the line it is at, and nothing of this file
    # Of a deeper stack the innermost frames are told.
    assert MAX_ORIGIN_FRAMES == 12
    assert told["fits"] == (("entry", 12), *[("deep", 9)] * (MAX_ORIGIN_FRAMES - 1))
    assert told["capped"] == (("deep", 9),) * MAX_ORIGIN_FRAMES
    assert told["long_name"] == (("f" * MAX_ORIGIN_NAME, 15),) and MAX_ORIGIN_NAME == 80
    assert told["unnamed"] == (("<lambda>", 22),)
    assert program_frames() == ()  # no code of this file is a program


class _Pipe:
    """A channel that keeps what a stand-in sends and answers every call with one value."""

    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send_frame(self, data: bytes) -> None:
        self.sent.append(wire.unpack(wire.read_frame(io.BytesIO(data))))

    def receive(self) -> dict:
        return {"op": "return", "value": "answered"}


LOOKING = """
def look(camera):
    return get_observation(camera, wait=True)

seen = look("agentview")
top = get_observation()
"""


def test_a_stand_in_tells_the_frames_of_the_program_with_its_call():
    pipe = _Pipe()

    told = _as_a_program(LOOKING, get_observation=_stand_in(pipe, "get_observation"))

    assert told["seen"] == told["top"] == "answered"
    assert pipe.sent == [
        {"op": "call", "tool": "get_observation", "args": ("agentview",), "kwargs": {"wait": True}, "by": (("look", 3),)},
        {"op": "call", "tool": "get_observation", "args": (), "kwargs": {}, "by": ()},
    ]


def test_a_call_is_made_whatever_becomes_of_telling_where_it_came_from(monkeypatch):
    def failing():
        raise RuntimeError("no frame to be had")

    monkeypatch.setattr("friday_agent.isolation.worker.program_frames", failing)
    pipe = _Pipe()

    assert _stand_in(pipe, "get_observation")() == "answered"
    assert pipe.sent == [{"op": "call", "tool": "get_observation", "args": (), "kwargs": {}, "by": ()}]


# What a worker may tell of where a call came from, and what the host takes it for.
AS_TOLD = (("reach", 7), ("turn", 12))
AT_THE_BOUNDS = (("x" * MAX_ORIGIN_NAME, 1), *[("deep", 9)] * (MAX_ORIGIN_FRAMES - 1))
ORIGINS = [
    (AS_TOLD, AS_TOLD),
    ([["reach", 7], ("turn", 12)], AS_TOLD),  # lists are pairs as well
    (AT_THE_BOUNDS, AT_THE_BOUNDS),
    ((), ()),  # a call from the top level of the source
    (None, ()),
    ("reach", ()),
    (7, ()),
    ({"reach": 7}, ()),
    ((("reach", 0),), ()),  # no line of a source
    ((("reach", True),), ()),
    ((("reach", 7.0),), ()),
    (((7, "reach"),), ()),
    ((("reach",),), ()),
    ((("reach", 7, 8),), ()),
    ((("x" * (MAX_ORIGIN_NAME + 1), 1),), ()),
    ((("deep", 9),) * (MAX_ORIGIN_FRAMES + 1), ()),
    ((("reach", 7), "turn"), ()),  # one frame that is none: nothing of it is taken
]


def test_the_host_takes_the_origin_of_a_call_in_one_bounded_form_or_not_at_all():
    script = f"""
ready()
receive()
for by in {[told for told, _ in ORIGINS]!r}:
    send({{"op": "call", "tool": "ping", "args": (), "kwargs": {{}}, "by": by}})
    receive()
send({{"op": "call", "tool": "ping", "args": (), "kwargs": {{}}}})  # a worker that tells no origin
receive()
send({{"op": "result", "result": ProgramExecutionResult(ok=True, result="done", stdout="", calls=())}})
time.sleep(60)
"""
    worker = _worker(script)
    seen: list[tuple] = []
    try:
        worker.expect("ready", time.monotonic() + 20)
        outcome = serve_program(
            worker,
            source="result = None\n",
            specs=(),
            tools={"ping": lambda: "pong"},
            program_s=30.0,
            limits=LIMITS,
            on_call=lambda index, name, by: seen.append((index, name, by)),
        )
    finally:
        worker.close()

    # Whatever was told of its origin, every call was served: an origin that is none does not break the protocol.
    assert outcome.ending == "result" and outcome.result.result == "done"
    assert outcome.served == ("ping",) * (len(ORIGINS) + 1)
    taken = [*[kept for _, kept in ORIGINS], ()]
    assert seen == [*[(index, "ping", by) for index, by in enumerate(taken)], (None, None, ())]
    assert all(type(by) is tuple and all(type(frame) is tuple for frame in by) for _, _, by in seen)


# Tools called from the top level of the source, from a function, and from a function that another one called.
CALLING = """
def joints():
    return list(get_robot_state().joint_positions["primary"])

def reach(delta):
    target = joints()
    target[0] = target[0] + delta
    return move_to_joints(target)

def there_and_back():
    out = reach(0.02)
    back = go_home()
    return out.ok and back.ok

state = get_robot_state()
result = {"done": there_and_back()}
"""


def test_the_public_record_says_which_functions_of_the_program_made_each_call(tmp_path):
    rig = Rig(tmp_path)

    report = run_program(rig, CALLING)

    assert report.valid and report.program.ok, report.program.error
    assert dict(report.program.result) == {"done": True}
    told = events_named(rig, "call_origin")
    assert [(row["call_index"], row["tool"], row["by"]) for row in told] == [
        (1, "get_robot_state", [["there_and_back", 11], ["reach", 6], ["joints", 3]]),
        (2, "move_to_joints", [["there_and_back", 11], ["reach", 8]]),
        (3, "go_home", [["there_and_back", 12]]),
    ]  # call 0 came from the top level of the source and has no row
    # The index is the one of the program's own trace and of the control steps the host sent for the call.
    calls = events_named(rig, "program_end")[0]["calls"]
    assert [calls[row["call_index"]]["tool"] for row in told] == [row["tool"] for row in told]
    sent = {index: {row["action"] for row in rig.recorder.steps if row["call_index"] == index} for index in (2, 3)}
    assert sent == {2: {"move_to_joints"}, 3: {"go_home"}}
    # The row is written before the tool is run: it stands before the control steps of its call.
    assert [row.get("event", row["record"]) for row in rig.recorder.rows] == [
        "reset",
        "run_manifest",
        "call_origin",
        "call_origin",
        *["step"] * 4,
        "motion_tracking",  # framework 0.34.0: every path that was followed is a row, before the row of its action
        "action_execution",  # framework 0.21.2: every action ends with a row of its own
        "call_origin",
        *["step"] * 4,
        "motion_tracking",
        "action_execution",
        "program_end",
        "episode_end",
    ]
    assert [(row["call_index"], row["action"], row["steps"]) for row in events_named(rig, "action_execution")] == [(2, "move_to_joints", 4), (3, "go_home", 4)]
    assert [row["step_index"] for row in told] == [0, 0, 4]


def test_an_origin_that_cannot_be_recorded_ends_the_episode_and_does_not_fail_the_entry(tmp_path):
    rig = Rig(tmp_path)
    break_record(rig.recorder, "on_event", when=lambda row: row["event"] == "call_origin")

    report = run_program(rig, CALLING)

    assert report.invalid_reasons == ("record_failed",)  # an episode that cannot be counted, as with any other row
    assert report.sealed["termination_reason"] == "host_fault"
    assert [failure["row"]["event"] for failure in report.host_failures] == ["call_origin"] * 3
    # The program went on and was told by the tools it called next: nothing was sent to the robot for them.
    assert report.program.ok and dict(report.program.result) == {"done": False}
    assert len(rig.env.actions) == 2 and rig.recorder.steps == []
