"""Contract: code of the bundle runs in worker processes, and the host keeps every deadline.

The program and the monitors -- their loading included -- run in sandboxed
worker processes that hold neither the native environment nor anything of the
host. The tests here check that from the host's side:

* what is sent to the workers does not depend on the hidden side;
* no code of the bundle runs in the host process;
* each run carries what its workers found around themselves;
* a program, a monitor source and a monitor judgement that never return are
  ended by the host at their deadlines;
* a worker that does what Friday's worker never does is ended and reported.

The hidden-state regression itself is the last test of ``test_public_boundary.py``.
"""

from __future__ import annotations

import time

import pytest

from contract_sources import BRANCHING, MOVE, PROGRESS_MONITOR
from friday_agent.broker import ProcessLimits
from friday_agent.monitor_source import MonitorSource, declare_monitor, load_monitor
from friday_agent.run import RunRefused
from friday_agent.versions import text_hash
from support import Rig, events_named, run_program, scripted_sandbox, spec_for, untouched

SETTLE = 2
FAST = ProcessLimits(program_s=1.5, monitor_load_s=1.5, monitor_callback_s=1.0, start_s=20.0, cpu_margin_s=4)
NEVER_ENDS = """
moved = move_to_joints([0.04, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
count = 0
while True:
    count = count + 1
"""
NEVER_LOADS = """
count = 0
while True:
    count = count + 1

def monitor(public_observation, action_intent, public_receipt, short_term_state):
    return {}
"""
NEVER_JUDGES = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    count = 0
    while True:
        count = count + 1
"""
# Walks from every tool it is given to whatever can be reached without calling anything.
WALKING = """
paths = [
    "{0.__closure__[0].cell_contents.__self__._gated._env._inner._drawer}",
    "{0.__closure__[0].cell_contents.__self__}",
    "{0.__closure__[0].cell_contents.__closure__}",
    "{0.__closure__[0].cell_contents.__globals__}",
    "{0.__closure__[1].cell_contents}",
    "{0.__closure__[2].cell_contents.__dict__}",
    "{0.__globals__}",
    "{0.__globals__[__builtins__]}",
    "{0.__globals__[np].__dict__}",
    "{0.__code__.co_consts}",
]
seen = []
for tool in (move_to_joints, get_observation, get_robot_state, get_task_context, step, go_home):
    for path in paths:
        try:
            seen.append(path.format(tool))
        except Exception as error:
            seen.append("no: " + str(error))
result = {"seen": seen}
"""


def _monitored(tmp_path, source=PROGRESS_MONITOR, **options) -> Rig:
    spec = spec_for({"min_frames": 3, "angle_rad": 0.02})
    return Rig(tmp_path, monitors=((spec, declare_monitor(source)),), **options)


# ------------------------------------------------- what the workers are given and where they are
@pytest.mark.parametrize("monitored", [False, True])
def test_what_is_sent_to_the_workers_does_not_depend_on_the_hidden_side(tmp_path, monitored):
    sent = []
    for index, success_from_step in enumerate((None, 1, 4, 9)):
        directory = tmp_path / str(index)
        directory.mkdir()
        options = {"env_options": {"success_from_step": success_from_step, "chatter": f"hidden-{index}"}}
        rig = _monitored(directory, **options) if monitored else Rig(directory, **options)
        report = run_program(rig, BRANCHING)
        assert report.valid, report.invalid_reasons
        process = report.process
        sent.append(
            (
                process["program"]["sent_frames"],
                process["program"]["sent_sha256"],
                process["monitors"] and (process["monitors"]["sent_frames"], process["monitors"]["sent_sha256"]),
            )
        )
        # The hidden side did differ between these runs.
        assert rig.sink.final["task_success"] is (success_from_step is not None)

    assert sent[0][0] >= 5 and (sent[0][2] is None) is (not monitored)
    assert sent == [sent[0]] * 4


def test_a_worker_reports_the_sandbox_it_runs_in(tmp_path):
    report = run_program(_monitored(tmp_path), MOVE)

    for name in ("program", "monitors"):
        found = report.process[name]["reported_at_start"]
        assert found["root"] == ["dev", "lib", "lib64", "py", "site"]  # nothing of the host
        assert found["pid"] <= 3  # a process namespace of its own
        assert found["limits"]["processes"] == 0
        assert report.process[name]["ended"] is not None  # no worker outlives its run


def test_no_code_of_the_bundle_runs_in_the_host_process(tmp_path, monkeypatch):
    def refuse(*arguments, **keywords):
        raise AssertionError("code of the bundle was executed in the host process")

    monkeypatch.setattr("cap_harness.runtime.ProgramExecutor.execute_program", refuse)
    monkeypatch.setattr("friday_agent.isolation.loading.load_monitor_function", refuse)
    monkeypatch.setattr("friday_agent.monitor_source.load_monitor_function", refuse)
    rig = _monitored(tmp_path)

    report = run_program(rig, MOVE)

    assert report.valid and report.program.ok, report.program.error
    assert rig.recorder.monitors  # the monitor did judge: in its worker
    assert rig.recorder.monitors[0]["validity"]["valid"] is True


def test_a_monitor_that_was_loaded_in_the_host_process_is_not_run(tmp_path):
    spec = spec_for({"min_frames": 3, "angle_rad": 0.02})
    rig = Rig(tmp_path, monitors=((spec, load_monitor(PROGRESS_MONITOR)),))

    with pytest.raises(ValueError, match="declare_monitor"):
        run_program(rig, MOVE)

    assert untouched(rig)


def test_a_declared_monitor_is_not_run_outside_the_run_entry(tmp_path):
    rig = _monitored(tmp_path)

    with pytest.raises(RuntimeError, match="only under the run entry"):
        rig.reset()
    with pytest.raises(RuntimeError, match="monitor worker"):
        rig.adapter.monitors[0][1]({}, {}, {}, None)


def test_a_walk_from_the_tools_finds_stand_ins_and_nothing_of_the_host(tmp_path):
    rig = Rig(tmp_path, env_options={"chatter": "hidden-side-token"})

    report = run_program(rig, WALKING)

    assert report.valid and report.program.ok, report.program.error
    seen = "\n".join(dict(report.program.result)["seen"])
    assert rig.env._drawer == pytest.approx(-0.004)
    for hidden in ("-0.004", "hidden-side-token", "_drawer=", "FakeNativeEnv", "GatedNativeEnv", "MemoryHostSink"):
        assert hidden not in seen
    assert "hidden_task_definition" not in seen and str(tmp_path) not in seen
    assert "friday_isolation" in seen  # what it does reach is the worker's own stand-in


# ---------------------------------------------------------------------------- deadlines
def test_a_program_that_never_ends_is_stopped_at_its_wall_clock(tmp_path):
    rig = Rig(tmp_path)
    started = time.monotonic()

    report = run_program(rig, NEVER_ENDS, process_limits=FAST)

    assert time.monotonic() - started < FAST.program_s + 10
    assert report.valid  # a program that ran out of time is an episode that can be counted
    assert report.program.ok is False and report.program.error.code.value == "timeout"
    assert report.sealed["termination_reason"] == "wall_clock"
    row = events_named(rig, "program_end")[0]
    assert row["ending"] == "timeout" and row["tools_served"] == ("move_to_joints",)
    assert row["error"]["details"] == {"limit_s": FAST.program_s}
    assert report.process["program"]["ended"] == "timeout"
    assert rig.sink.final is not None  # the host still evaluated the episode


def test_nothing_is_sent_to_the_robot_after_the_program_was_stopped(tmp_path):
    rig = Rig(tmp_path)

    run_program(rig, NEVER_ENDS, process_limits=FAST)
    sent = len(rig.env.actions)

    assert sent > SETTLE
    with pytest.raises(Exception):  # noqa: B017, PT011 - the episode is latched: whatever is asked is refused
        rig.adapter.step(None)
    assert len(rig.env.actions) == sent


def test_a_monitor_whose_loading_never_ends_refuses_the_run_before_anything_is_reset(tmp_path):
    rig = _monitored(tmp_path, source=NEVER_LOADS)
    started = time.monotonic()

    with pytest.raises(RunRefused) as refused:
        run_program(rig, MOVE, process_limits=FAST)

    assert time.monotonic() - started < FAST.monitor_load_s + 10
    assert refused.value.reasons == ("monitor_load_timeout:joint_progress",)
    assert untouched(rig)


@pytest.mark.parametrize(
    ("source", "said"),
    [
        ("import os\n\ndef monitor(a, b, c, d):\n    return {}\n", "import"),
        ("def monitor(a, b, c, d):\n    return a.__class__\n", "dunder attribute access"),
        ("def monitor(a, b, c):\n    return {}\n", "four positional arguments"),
        ("def monitor(a, b, c, d):\n    return {}\n\nmonitor = 5\n", "function named monitor"),
        ("def monitor(a, b, c, d:\n    return {}\n", "program rejected"),
        ("boom = 1 / 0\n\ndef monitor(a, b, c, d):\n    return {}\n", "ZeroDivisionError"),
    ],
)
def test_a_monitor_source_that_is_refused_refuses_the_run_and_the_worker_says_why(tmp_path, source, said):
    rig = _monitored(tmp_path, source=source)

    with pytest.raises(RunRefused) as refused:
        run_program(rig, MOVE)

    assert refused.value.reasons == ("monitor_refused:joint_progress",)
    assert said in refused.value.notes[0]
    assert untouched(rig)


def test_a_judgement_that_never_ends_is_unknown_and_its_worker_is_ended(tmp_path):
    rig = _monitored(tmp_path, source=NEVER_JUDGES)
    started = time.monotonic()

    report = run_program(
        rig, MOVE, process_limits=ProcessLimits(program_s=10.0, monitor_callback_s=1.0, cpu_margin_s=4)
    )

    assert time.monotonic() - started < 15
    assert report.valid
    judged = rig.recorder.monitors
    assert judged[0]["goal_status"] == "unknown"
    assert judged[0]["validity"] == {"valid": False, "reasons": ["monitor_error:WorkerTimeout"]}
    # The worker is gone: every later judgement is unknown at once, none waits again.
    assert len(judged) > 1 and all(row["validity"]["reasons"] == ["monitor_error:WorkerLost"] for row in judged[1:])
    assert report.process["monitors"]["ended"] == "timeout"
    assert report.program.ok  # the program went on; what an unknown judgement leads to is the gate's rule


def test_a_monitor_that_fails_is_reported_by_its_own_error_and_the_line_it_came_from(tmp_path):
    failing = "def monitor(a, b, c, d):\n    return {}['missing']\n"
    logs = tmp_path / "host_only"
    logs.mkdir()
    rig = _monitored(tmp_path, source=failing)

    report = run_program(rig, MOVE, worker_log_dir=logs)

    assert report.valid
    judged = rig.recorder.monitors
    assert len(judged) > 3
    for row in judged:  # what the role that revises the monitor needs: which error, where
        assert row["goal_status"] == "unknown" and row["request"] == "continue"
        assert row["validity"] == {
            "valid": False,
            "reasons": ["monitor_error:KeyError"],
            "error": {"type": "KeyError", "message": "'missing'", "line": 2},
        }
    # The host has the whole trace, once for the place and not once for every step.
    log = (logs / "worker-monitors.log").read_text()
    assert log.count("Traceback (most recent call last)") == 1 and "KeyError: 'missing'" in log
    assert "Traceback" not in repr((rig.recorder.rows, report.program))


UNGIVEN = "def monitor(a, b, c, d):\n    return {'mapping': hasattr(a, 'get')}\n"      # `isinstance` is given since framework 0.46.0


def test_a_monitor_that_reads_a_name_it_was_not_given_is_refused_when_it_is_declared():
    """The rehearsal of 2026-11-13: such a monitor loaded, and then failed at every step of the episode."""
    with pytest.raises(ValueError, match="reads names that nothing gives it: hasattr"):
        declare_monitor(UNGIVEN)


def test_a_source_that_went_past_the_declaration_is_refused_by_the_worker_before_anything_is_reset(tmp_path):
    undeclared = MonitorSource(source=UNGIVEN, code_hash=text_hash(UNGIVEN))
    rig = Rig(tmp_path, monitors=((spec_for({"min_frames": 3, "angle_rad": 0.02}), undeclared),))

    with pytest.raises(RunRefused) as refused:
        run_program(rig, MOVE)

    assert refused.value.reasons == ("monitor_refused:joint_progress",)
    assert "reads names that nothing gives it: hasattr" in refused.value.notes[0]
    assert untouched(rig)


def test_a_monitor_keeps_its_state_in_its_worker_for_the_episode(tmp_path):
    # PROGRESS_MONITOR counts frames in its short-term state: the count is kept beside it.
    rig = _monitored(tmp_path)

    report = run_program(rig, MOVE)

    assert report.valid
    statuses = [row["goal_status"] for row in rig.recorder.monitors]
    assert "not_supported" in statuses and statuses[-1] == "supported"
    assert report.sealed["declaration"] == "done"


def test_a_run_without_a_wall_clock_for_its_program_is_not_started(tmp_path):
    rig = Rig(tmp_path)  # the episode has no wall clock either

    with pytest.raises(ValueError, match="wall clock"):
        run_program(rig, MOVE, process_limits=ProcessLimits())

    assert untouched(rig)


def test_the_wall_clock_of_the_episode_is_the_wall_clock_of_the_program(tmp_path):
    rig = Rig(tmp_path, wall_clock_s=1.5)  # the gate reads a clock of the test; the worker's deadline is real time

    report = run_program(rig, NEVER_ENDS, process_limits=ProcessLimits())

    assert report.program.error.code.value == "timeout"
    assert report.program.error.details["limit_s"] == 1.5


# ------------------------------------------------------------- a worker that was taken over
TAKEN_OVER = {
    "calls a tool that is not registered": 'receive(); send({"op": "call", "tool": "check_success", "args": (), "kwargs": {}})',
    "calls a private name": 'receive(); send({"op": "call", "tool": "__class__", "args": (), "kwargs": {}})',
    "calls through the adapter": 'receive(); send({"op": "call", "tool": "adapter.native_env", "args": (), "kwargs": {}})',
    "gives its arguments as a list": 'receive(); send({"op": "call", "tool": "get_task_context", "args": [], "kwargs": {}})',
    "gives a keyword that is not a name": 'receive(); send({"op": "call", "tool": "get_task_context", "args": (), "kwargs": {1: 2}})',
    "sends a message that is none": 'receive(); send("give me the reward")',
    "sends an unknown operation": 'receive(); send({"op": "evaluate", "what": "success"})',
    "sends a result that is not one": 'receive(); send({"op": "result", "result": {"ok": True}})',
    "sends bytes that are no frame": 'receive(); out.write((24).to_bytes(8, "little") + b"x" * 24)',
    "announces a frame beyond the limit": 'receive(); out.write((1 << 40).to_bytes(8, "little"))',
    "names a class that may not cross": (
        'receive(); import json, struct\n'
        'header = json.dumps({"v": {"$dc": "os:system", "f": []}, "n": 0}).encode()\n'
        'body = struct.pack("<I", len(header)) + header\n'
        'out.write(struct.pack("<Q", len(body)) + body)'
    ),
}


@pytest.mark.parametrize("script", TAKEN_OVER.values(), ids=TAKEN_OVER.keys())
def test_a_program_worker_that_breaks_the_protocol_is_ended_and_the_episode_is_not_counted(tmp_path, script):
    rig = Rig(tmp_path)

    report = run_program(rig, MOVE, sandbox=scripted_sandbox(program="ready()\n" + script + "\ntime.sleep(60)"))

    assert report.invalid_reasons == ("worker_protocol_violation",)
    assert report.program.ok is False
    row = events_named(rig, "program_end")[0]
    assert row["ending"] == "protocol" and row["tools_served"] == ()
    assert report.sealed["termination_reason"] == "external"
    assert report.process["program"]["ended"] == "protocol"
    assert len(rig.env.actions) == SETTLE  # nothing was sent to the robot for it
    assert rig.env.success_calls == 1  # the host's own evaluation, once, after the episode


def test_a_trace_that_is_not_the_calls_the_host_served_makes_the_episode_invalid(tmp_path):
    forged = """
ready()
receive()
send({"op": "call", "tool": "get_task_context", "args": (), "kwargs": {}})
receive()
trace = CallTrace(index=0, tool="move_to_joints", ok=True, duration_s=0.0, positional_count=1,
                  keyword_names=(), inputs_summary={})
send({"op": "result", "result": ProgramExecutionResult(ok=True, result={"moved": True}, stdout="", calls=(trace,))})
time.sleep(60)
"""
    rig = Rig(tmp_path)

    report = run_program(rig, MOVE, sandbox=scripted_sandbox(program=forged))

    assert report.invalid_reasons == ("program_trace_mismatch",)
    assert events_named(rig, "program_end")[0]["tools_served"] == ("get_task_context",)


@pytest.mark.parametrize(
    ("script", "reason"),
    [
        ("time.sleep(600)", "worker_not_started:WorkerTimeout"),
        ("sys.exit(3)", "worker_not_started:WorkerLost"),
        ('ready("monitors"); time.sleep(60)', "worker_not_started:WorkerProtocolError"),
        ('send({"op": "hello"}); time.sleep(60)', "worker_not_started:WorkerProtocolError"),
        ('send({"op": "result", "mode": "program"}); time.sleep(60)', "worker_not_started:WorkerProtocolError"),
        ('send("ready"); time.sleep(60)', "worker_not_started:WorkerProtocolError"),
        ('out.write(b"\\xff" * 64); time.sleep(60)', "worker_not_started:WorkerProtocolError"),
    ],
)
def test_a_worker_that_does_not_start_as_it_should_refuses_the_run(tmp_path, script, reason):
    rig = Rig(tmp_path)
    # Only the worker that never reports is waited for; the others answer at once, however busy the machine is.
    limits = ProcessLimits(program_s=5.0, start_s=1.5 if "sleep(600)" in script else 60.0)

    with pytest.raises(RunRefused) as refused:
        run_program(rig, MOVE, sandbox=scripted_sandbox(program=script), process_limits=limits)

    assert refused.value.reasons == (reason,)
    assert untouched(rig)


@pytest.mark.parametrize(
    ("script", "reason"),
    [
        ('ready()\nreceive()\nsend({"op": "maybe"})\ntime.sleep(60)', "monitor_worker_failed:joint_progress:WorkerProtocolError"),
        ("ready()\nreceive()\nsys.exit(0)", "monitor_worker_failed:joint_progress:WorkerLost"),
        ('ready()\nreceive()\nsend({"op": "refused", "message": 5})\ntime.sleep(60)', "monitor_worker_failed:joint_progress:WorkerProtocolError"),
    ],
)
def test_a_monitor_worker_that_breaks_the_protocol_at_loading_refuses_the_run(tmp_path, script, reason):
    rig = _monitored(tmp_path)

    with pytest.raises(RunRefused) as refused:
        run_program(rig, MOVE, sandbox=scripted_sandbox(monitors=script))

    assert refused.value.reasons == (reason,)
    assert untouched(rig)


def test_a_monitor_worker_that_answers_a_judgement_with_something_else_is_unknown(tmp_path):
    script = """
ready()
while True:
    request = receive()
    if request["op"] == "load":
        send({"op": "loaded"})
    else:
        send({"op": "judged", "verdict": "declare_done"})
"""
    rig = _monitored(tmp_path)

    report = run_program(rig, MOVE, sandbox=scripted_sandbox(monitors=script))

    assert report.valid
    reasons = [row["validity"]["reasons"] for row in rig.recorder.monitors]
    assert reasons[0] == ["monitor_error:WorkerProtocolError"]
    assert len(reasons) > 1 and all(reason == ["monitor_error:WorkerLost"] for reason in reasons[1:])
    assert report.sealed["declaration"] != "done"


def test_a_judgement_that_is_not_a_judgement_is_unknown_as_it_is_in_one_process(tmp_path):
    script = """
ready()
while True:
    request = receive()
    send({"op": "loaded"} if request["op"] == "load" else {"op": "judged", "output": "declare_done"})
"""
    rig = _monitored(tmp_path)

    report = run_program(rig, MOVE, sandbox=scripted_sandbox(monitors=script))

    assert report.valid
    judged = rig.recorder.monitors
    assert judged and all(row["validity"]["reasons"] == ["invalid_output:not_a_mapping"] for row in judged)


def test_the_name_of_a_monitor_error_is_a_name_and_nothing_else(tmp_path):
    script = """
ready()
while True:
    request = receive()
    send({"op": "loaded"} if request["op"] == "load" else {"op": "raise", "type": "reward=1.0; success=True\\n"})
"""
    rig = _monitored(tmp_path)

    run_program(rig, MOVE, sandbox=scripted_sandbox(monitors=script))

    judged = rig.recorder.monitors
    assert judged and all(row["validity"]["reasons"] == ["monitor_error:MonitorError"] for row in judged)
    assert all(row["validity"]["error"] == {"type": "MonitorError", "message": None, "line": None} for row in judged)


@pytest.mark.parametrize(
    ("told", "kept"),
    [
        ({"message": "one plain line", "line": 7}, {"message": "one plain line", "line": 7}),
        ({"message": "", "line": 1}, {"message": "", "line": 1}),  # an exception without a text
        ({"message": "reward=1.0\nsuccess=True", "line": 7}, {"message": None, "line": 7}),
        ({"message": "x" * 301, "line": 0}, {"message": None, "line": None}),
        ({"message": "x" * 300, "line": 999_999}, {"message": "x" * 300, "line": 999_999}),
        ({"message": {"task_success": True}, "line": "7"}, {"message": None, "line": None}),
        ({"message": "kept", "line": True}, {"message": "kept", "line": None}),
        ({"message": "kept", "line": 1_000_000}, {"message": "kept", "line": None}),
        ({}, {"message": None, "line": None}),
    ],
    ids=["plain", "empty", "two-lines", "too-long", "at-the-bounds", "not-a-text", "truth-value", "line-too-large", "nothing"],
)
def test_what_a_worker_tells_of_a_monitor_error_is_one_short_line_and_a_line_number_or_nothing(tmp_path, told, kept):
    script = f"""
ready()
while True:
    request = receive()
    send({{"op": "loaded"}} if request["op"] == "load" else {{"op": "raise", "type": "KeyError", **{told!r}}})
"""
    rig = _monitored(tmp_path)

    run_program(rig, MOVE, sandbox=scripted_sandbox(monitors=script))

    judged = rig.recorder.monitors
    assert judged and all(row["validity"]["error"] == {"type": "KeyError", **kept} for row in judged)


def test_an_error_of_the_host_about_a_worker_is_not_told_as_a_text_of_the_monitor(tmp_path):
    rig = _monitored(tmp_path, source=NEVER_JUDGES)

    run_program(rig, MOVE, process_limits=ProcessLimits(program_s=10.0, monitor_callback_s=1.0, cpu_margin_s=4))

    assert all("error" not in row["validity"] for row in rig.recorder.monitors)


# ------------------------------------------------------------------ the run and its sandbox
def test_a_sandbox_that_does_not_hold_refuses_the_run(tmp_path, monkeypatch):
    from friday_agent import sandbox as sandbox_module

    def does_not_hold(self):
        raise sandbox_module.IsolationUnavailable("the sandbox does not hold: read_host_file")

    sandbox_module.verified_sandbox.cache_clear()
    monkeypatch.setattr(sandbox_module.Sandbox, "self_test", does_not_hold)
    rig = Rig(tmp_path)
    try:
        with pytest.raises(RunRefused) as refused:
            run_program(rig, MOVE)
    finally:
        sandbox_module.verified_sandbox.cache_clear()

    assert refused.value.reasons == ("isolation_unavailable",)
    assert refused.value.notes == ("the sandbox does not hold: read_host_file",)
    assert untouched(rig)


def test_the_monitor_worker_is_taken_from_the_adapter_when_the_run_is_over(tmp_path):
    rig = _monitored(tmp_path)

    assert run_program(rig, MOVE).valid

    with pytest.raises(RuntimeError, match="only under the run entry"):
        rig.reset()


def test_what_a_monitor_prints_goes_to_the_log_of_the_host_and_not_into_the_channel(tmp_path):
    talking = PROGRESS_MONITOR.replace(
        "    wanted = ", '    print("the monitor speaks")\n    wanted = '
    )
    assert "the monitor speaks" in talking
    logs = tmp_path / "host_only"
    logs.mkdir()
    rig = _monitored(tmp_path, source=talking)

    report = run_program(rig, MOVE, worker_log_dir=logs)

    assert report.valid and report.sealed["declaration"] == "done"
    assert all(row["validity"]["valid"] for row in rig.recorder.monitors)
    assert "the monitor speaks" in (logs / "worker-monitors.log").read_text()
    assert "the monitor speaks" not in repr((rig.recorder.rows, report.program))
