"""The host run broker: limits, worker processes and the tools the host runs for a program."""

from __future__ import annotations

import time

import pytest
from cap_harness.contracts import StepResult
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutor

from contract_sources import BRANCHING, MOVE
from friday_agent.api import FridayApi
from friday_agent.broker import (
    ProcessLimits,
    WorkerLost,
    WorkerProcess,
    WorkerProtocolError,
    WorkerTimeout,
    host_tools,
    started_workers,
)
from friday_agent.isolation import wire
from friday_agent.sandbox import verified_sandbox
from support import Rig, events_named, fingerprint, run_program, scripted_sandbox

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
        registry = FridayApi(plain_rig.adapter).register_tools(ToolRegistry())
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
