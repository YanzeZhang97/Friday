"""The run entry: one program, one episode, one bundle."""

from __future__ import annotations

import pytest
from cap_harness.runtime import ProgramExecutionResult

from friday_agent import versions
from friday_agent.api import public_tool_specs, tool_registry
from friday_agent.lifecycle import TerminationReason
from friday_agent.monitor_source import declare_monitor
from friday_agent.broker import ProcessLimits
from friday_agent.isolation.planner import Bounds
from friday_agent.run import PLANNER_EVENT, EpisodeReport, RunRefused, episode_manifest, run_episode
from support import (
    Counting,
    Rig,
    break_record,
    joint_action,
    tells_nothing_of_the_record,
    untouched,
    valid_spec,
)

# Four control steps of 0.005 rad on the first joint: the pace of a path that is sent (framework 0.34.0).
MOVE = """
state = get_robot_state()
target = list(state.joint_positions["primary"])
target[0] = target[0] + 0.02
moved = move_to_joints(target)
print("moved", moved.ok)
result = {"moved": moved.ok, "steps": moved.steps_executed}
"""
# Eight steps: far enough from the first target that upstream's joint tolerance (0.01 rad)
# does not end both moves on the same step.
OTHER_MOVE = MOVE.replace("0.02", "0.04")

MONITOR = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    wanted = public_observation["parameters"]["window_and_conditions"]
    angle = float(public_observation["inputs"]["robot.joint_positions"][0])
    frames = short_term_state.values.get("frames", 0) + (1 if angle >= wanted["angle_rad"] else 0)
    short_term_state.values["frames"] = frames
    reached = frames >= wanted["min_frames"]
    return {
        "goal_status": "supported" if reached else "not_supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "declare_done" if reached else "continue",
    }
"""
NAME = "joint_progress"


def _monitored(tmp_path, **spec_changes) -> Rig:
    # The angle is passed on the second of the four steps of MOVE (0.005 rad a step), so that the third frame is its last step.
    spec = valid_spec(**{"window_and_conditions": {"min_frames": 3, "angle_rad": 0.008}, **spec_changes})
    return Rig(tmp_path, monitors=((spec, declare_monitor(MONITOR)),))


def _run(rig: Rig, program: str = MOVE, **options) -> EpisodeReport:
    options.setdefault("process_limits", ProcessLimits(program_s=60.0, monitor_callback_s=30.0))
    return run_episode(adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=program, **options)


def _events(rig: Rig, name: str) -> list[dict]:
    return [row for row in rig.recorder.events if row["event"] == name]


# ------------------------------------------------------------------ one episode
def test_an_episode_runs_one_program_and_records_how_it_ended(tmp_path):
    rig = Rig(tmp_path)

    report = _run(rig)

    assert isinstance(report, EpisodeReport)
    assert (report.started, report.valid, report.invalid_reasons, report.host_failures) == (True, True, (), ())
    assert isinstance(report.program, ProgramExecutionResult) and report.program.ok
    assert dict(report.program.result) == {"moved": True, "steps": 4}
    assert report.sealed == {
        "termination_reason": "program_end",
        "declaration": "unknown",
        "charged_steps": 6,
        "sent_steps": 6,
        "recoveries_used": 0,
    }
    # Framework 0.21.2: the action the program made is a row of its own, written when it ended.
    # Framework 0.34.0: the path the action followed is a row too, written before the row of the action.
    assert [row["record"] for row in rig.recorder.rows] == ["reset", "event", *["step"] * 4, "event", "event", "event", "event"]
    assert [row["event"] for row in rig.recorder.events] == ["run_manifest", "motion_tracking", "action_execution", "program_end", "episode_end"]
    action = _events(rig, "action_execution")[0]
    assert (action["action"], action["steps"], action["outcome"], action["checked_path"]) == ("move_to_joints", 4, "completed", False)
    program = _events(rig, "program_end")[0]
    assert (program["ok"], program["error"], program["stdout"]) == (True, None, "moved True\n")
    assert dict(program["result"]) == {"moved": True, "steps": 4}
    assert [call["tool"] for call in program["calls"]] == ["get_robot_state", "move_to_joints"]
    end = _events(rig, "episode_end")[0]
    assert {key: end[key] for key in report.sealed} == report.sealed
    assert list(end["lifecycle_events"]) == rig.adapter.lifecycle.events
    assert [event["event"] for event in end["lifecycle_events"]] == ["terminate_episode"]
    assert (end["step_index"], program["step_index"]) == (4, 4)


def test_a_monitored_run_ends_on_the_confirmed_declaration_of_its_monitor(tmp_path):
    rig = _monitored(tmp_path)

    report = _run(rig)

    assert report.valid
    assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("declared_done", "done")
    # The declaration came on the last step of the action; two hold steps followed.
    assert dict(report.program.result) == {"moved": False, "steps": 4}
    assert report.sealed["sent_steps"] == 2 + 4 + 2
    assert [row["event"] for row in rig.recorder.events] == [
        "run_manifest",
        "monitor_request",
        "motion_tracking",  # framework 0.34.0: the path of that action, which was followed to its end
        "action_execution",  # framework 0.21.2: the action the declaration came in, told as ended by the episode
        "program_end",
        "episode_end",
    ]
    action = _events(rig, "action_execution")[0]
    assert (action["action"], action["steps"], action["outcome"], action["action_completed"]) == ("move_to_joints", 4 + 2, "episode_ended", True)


@pytest.mark.parametrize(
    ("source", "code", "message"),
    [
        ("result = undefined_name\n", "execution_failed", "program execution failed: NameError"),
        ("import os\n", "invalid_request", "program rejected"),
    ],
    ids=["raises", "rejected"],
)
def test_a_program_that_fails_is_recorded_with_its_error_and_the_episode_stands(tmp_path, source, code, message):
    rig = Rig(tmp_path)

    report = _run(rig, program=source)

    assert report.valid and not report.program.ok
    row = _events(rig, "program_end")[0]
    assert row["ok"] is False and row["error"]["code"] == code and message in row["error"]["message"]
    assert report.sealed["termination_reason"] == "program_end"
    assert len(rig.env.actions) == 2  # the settle steps of the reset


def test_every_run_on_an_adapter_is_an_episode_of_its_own(tmp_path):
    rig = Rig(tmp_path)

    first, second = _run(rig), _run(rig, program=OTHER_MOVE)

    assert first.valid and second.valid
    assert first.manifest["bundle_hash"] != second.manifest["bundle_hash"]
    assert [row["record"] for row in rig.recorder.rows].count("reset") == 2
    assert [row["manifest"]["bundle_hash"] for row in _events(rig, "run_manifest")] == [
        first.manifest["bundle_hash"],
        second.manifest["bundle_hash"],
    ]
    assert dict(second.program.result) == {"moved": True, "steps": 8}


# ------------------------------------------------------------ the whole version
def test_the_manifest_of_the_run_is_known_before_the_reset_and_is_in_the_public_record(tmp_path):
    rig = Rig(tmp_path)
    before = episode_manifest(adapter=rig.adapter, program_source=MOVE)
    assert untouched(rig)

    report = _run(rig)

    row = _events(rig, "run_manifest")[0]
    assert row["manifest"] == report.manifest == before
    assert row["validation"] == {}
    assert before["program_hash"] == versions.text_hash(MOVE)
    assert before["framework"] == versions.framework_version()
    assert before["upstream"] == versions.upstream_version()


def test_the_public_tool_list_is_the_same_before_the_reset_and_after_it(tmp_path):
    rig = Rig(tmp_path)

    before = versions.tool_entries(public_tool_specs(rig.adapter))
    assert untouched(rig)
    rig.reset()
    registered = rig.api().register_tools(tool_registry()).all_specs(public_only=True)

    assert before == versions.tool_entries(registered)
    assert {"step", "move_to_joints", "libero.get_task_metadata"} <= {entry["name"] for entry in before}


def test_a_run_for_another_bundle_is_refused_before_anything_is_reset(tmp_path):
    rig = Rig(tmp_path)
    expected = episode_manifest(adapter=rig.adapter, program_source=MOVE)["bundle_hash"]

    with pytest.raises(RunRefused) as refused:
        _run(rig, program=OTHER_MOVE, expected_bundle_hash=expected)

    assert refused.value.reasons == ("bundle_hash_mismatch",)
    assert refused.value.manifest["program_hash"] == versions.text_hash(OTHER_MOVE)
    assert refused.value.manifest["bundle_hash"] != expected
    assert untouched(rig)

    report = _run(rig, expected_bundle_hash=expected)
    assert report.valid and report.manifest["bundle_hash"] == expected


def test_a_validation_holds_for_the_bundle_it_names_and_is_stale_for_any_other(tmp_path):
    candidate = _monitored(tmp_path)
    bundle = episode_manifest(adapter=candidate.adapter, program_source=MOVE)["bundle_hash"]
    status = {"state": "validated", "bundle_hash": bundle, "ref": "validation/0001.json"}
    rig = _monitored(tmp_path, validation_status=status)
    # What was established about a monitor is not part of what the monitor is.
    assert episode_manifest(adapter=rig.adapter, program_source=MOVE)["bundle_hash"] == bundle

    report = _run(rig, require_validated=True)
    assert report.valid
    assert _events(rig, "run_manifest")[-1]["validation"] == {NAME: "validated"}

    rows = len(rig.recorder.rows)
    with pytest.raises(RunRefused) as refused:
        _run(rig, program=OTHER_MOVE, require_validated=True)
    assert refused.value.reasons == (f"monitor_not_validated:{NAME}:stale",)
    assert len(rig.recorder.rows) == rows and len(rig.envs) == 1

    report = _run(rig, program=OTHER_MOVE)
    assert report.valid
    assert _events(rig, "run_manifest")[-1]["validation"] == {NAME: "stale"}


def test_a_candidate_monitor_is_refused_where_validation_is_required(tmp_path):
    rig = _monitored(tmp_path)

    with pytest.raises(RunRefused) as refused:
        _run(rig, require_validated=True)

    assert refused.value.reasons == (f"monitor_not_validated:{NAME}:unvalidated",)
    assert untouched(rig)


def test_a_blank_program_is_refused_before_anything_is_reset(tmp_path):
    rig = Rig(tmp_path)

    with pytest.raises(ValueError, match="program"):
        _run(rig, program="  \n")

    assert untouched(rig)


def test_a_monitor_without_source_cannot_be_part_of_a_run(tmp_path):
    rig = Rig(tmp_path, monitors=((valid_spec(), Counting()),))

    with pytest.raises(ValueError, match="not loaded from source"):
        _run(rig)

    assert untouched(rig)


def test_a_program_is_not_run_when_the_registered_tools_differ_from_the_manifest(tmp_path):
    def drop_an_extension(index: int) -> None:
        rig.adapter.get_controller_metadata = None

    rig = Rig(tmp_path, env_options={"on_step": drop_an_extension})

    report = _run(rig)

    assert report.started and not report.valid
    assert report.invalid_reasons == ("tool_list_changed_after_reset",)
    assert report.program is None
    assert report.sealed["termination_reason"] == "external"
    assert [row["event"] for row in rig.recorder.events] == ["run_manifest", "program_skipped", "episode_end"]
    assert _events(rig, "program_skipped")[0]["reason"] == "tool_list_changed_after_reset"
    assert len(rig.env.actions) == 2


# ------------------------------------------------------------------- the reset
@pytest.mark.parametrize(
    ("rig_options", "fault", "host_words"),
    [
        ({"native_horizon": 7}, "reset_failed", "native horizon is 7"),
        ({"env_options": {"fail_at_step": 1, "fail_message": "NATIVE-TEXT"}}, "native_step_failed", "NATIVE-TEXT"),
    ],
    ids=["host-side", "native"],
)
def test_a_reset_that_fails_opens_no_episode_and_tells_the_public_record_its_type_only(
    tmp_path, rig_options, fault, host_words
):
    rig = Rig(tmp_path, **rig_options)

    report = _run(rig)

    assert (report.started, report.valid, report.program, report.sealed) == (False, False, None, None)
    assert report.invalid_reasons == ("reset_failed:RuntimeError",)
    assert rig.recorder.rows == [
        {"record": "event", "event": "reset_failed", "fault": fault, "exception_type": "RuntimeError"}
    ]
    assert any(host_words in str(row.get("message", "")) for row in rig.sink.faults)
    assert rig.sink.final is None


# ------------------------------------------------------------ the host's part
def test_the_final_evaluation_reaches_the_host_and_nothing_public_follows_the_end(tmp_path):
    rig = Rig(tmp_path, env_options={"success_from_step": 3})

    _run(rig)

    assert rig.sink.final == {"task_success": True, "native_steps": 6}
    assert rig.env.success_calls == 1
    assert rig.recorder.rows[-1]["event"] == "episode_end"


def test_a_final_evaluation_that_fails_is_told_to_the_host_only(tmp_path):
    def break_the_predicate(index: int) -> None:
        def failing() -> bool:
            raise RuntimeError("PREDICATE-TEXT drawer joint short of its goal")

        rig.env.check_success = failing

    rig = Rig(tmp_path, env_options={"on_step": break_the_predicate})

    report = _run(rig)

    assert report.started and not report.valid
    assert report.invalid_reasons == ("final_evaluation_failed:RuntimeError",)
    assert rig.sink.final is None
    fault = rig.sink.faults[-1]
    assert fault["kind"] == "final_evaluation_failed" and fault["message"].startswith("PREDICATE-TEXT")
    assert rig.recorder.rows[-1]["event"] == "episode_end"
    assert "PREDICATE-TEXT" not in repr(rig.recorder.rows)


def test_a_record_that_cannot_be_written_invalidates_that_episode_only(tmp_path):
    rig = Rig(tmp_path)
    failed: list[dict] = []

    def the_first_program_row(row) -> bool:
        if row["event"] == "program_end" and not failed:
            failed.append(dict(row))
            return True
        return False

    break_record(rig.recorder, "on_event", when=the_first_program_row)

    report = _run(rig)

    assert report.started and not report.valid
    assert report.invalid_reasons == ("record_failed",)
    assert [failure["kind"] for failure in report.host_failures] == ["public_record_failed"]
    assert report.sealed["termination_reason"] == "host_fault"
    # The row of the action was written before the row that failed (framework 0.21.2).
    assert [row["event"] for row in rig.recorder.events] == ["run_manifest", "motion_tracking", "action_execution", "episode_end"]
    assert rig.sink.final == {"task_success": False, "native_steps": 6}
    assert tells_nothing_of_the_record(rig.recorder.rows, report.sealed, report.invalid_reasons)

    later = _run(rig)
    assert later.valid and later.host_failures == ()


def test_a_program_is_not_run_when_the_manifest_cannot_be_recorded(tmp_path):
    rig = Rig(tmp_path)
    break_record(rig.recorder, "on_event", when=lambda row: row["event"] == "run_manifest")

    report = _run(rig)

    assert report.started and not report.valid and report.program is None
    assert report.invalid_reasons == ("record_failed",)
    assert report.sealed["termination_reason"] == "host_fault"
    assert len(rig.env.actions) == 2
    assert [row["event"] for row in rig.recorder.events] == ["program_skipped", "episode_end"]
    assert _events(rig, "program_skipped")[0]["reason"] == "episode_ended_before_the_program"


# ------------------------------------------------- what the entry does not leave open
def test_an_episode_that_was_ended_from_outside_before_the_program_runs_no_program(tmp_path):
    def end_it_on_the_last_settle_step(index: int) -> None:
        if index == 2:
            rig.adapter.terminate_external()

    rig = Rig(tmp_path, env_options={"on_step": end_it_on_the_last_settle_step})

    report = _run(rig)

    assert report.started and not report.valid and report.program is None
    assert report.invalid_reasons == ("episode_ended_before_the_program",)
    assert report.sealed["termination_reason"] == "external"
    assert [row["event"] for row in rig.recorder.events] == ["run_manifest", "program_skipped", "episode_end"]
    assert _events(rig, "program_skipped")[0]["reason"] == "episode_ended_before_the_program"
    assert len(rig.env.actions) == 2
    assert rig.sink.final == {"task_success": False, "native_steps": 2}


def test_a_failure_of_the_entry_itself_ends_the_episode_and_its_text_stays_with_the_host(tmp_path):
    rig = Rig(tmp_path)

    # FridayApi refuses a recorder of its own: the entry fails after the reset, before the program.
    report = _run(rig, api_options={"recorder": object()})

    assert report.started and not report.valid and report.program is None
    assert report.invalid_reasons == ("run_entry_failed:TypeError",)
    assert report.sealed["termination_reason"] == "external"
    assert [row["event"] for row in rig.recorder.events] == ["run_manifest", "run_entry_failed", "episode_end"]
    assert _events(rig, "run_entry_failed")[0]["exception_type"] == "TypeError"
    fault = rig.sink.faults[-1]
    assert fault["kind"] == "run_entry_failed" and "takes no recorder" in fault["message"]
    assert "takes no recorder" not in repr(rig.recorder.rows)
    assert len(rig.env.actions) == 2
    assert rig.sink.final == {"task_success": False, "native_steps": 2}


def test_an_interrupt_ends_the_episode_before_it_is_passed_on(tmp_path):
    def interrupt(index: int) -> None:
        if index == 4:
            raise KeyboardInterrupt

    rig = Rig(tmp_path, env_options={"on_step": interrupt})

    with pytest.raises(KeyboardInterrupt):
        _run(rig)

    assert rig.adapter.lifecycle.termination_reason is TerminationReason.EXTERNAL
    assert not rig.adapter.step(joint_action(rig.adapter)).ok
    assert len(rig.env.actions) == 4


def test_the_public_tool_list_is_told_for_a_gated_adapter_only():
    with pytest.raises(TypeError, match="GatedLiberoAdapter"):
        public_tool_specs(object())


# ------------------------------------------------------------ the host's call before the reset
def test_before_reset_is_called_once_after_the_workers_started_and_before_anything_is_reset(tmp_path):
    rig = Rig(tmp_path)
    seen: list[tuple] = []

    report = _run(rig, before_reset=lambda: seen.append((len(rig.envs), len(rig.recorder.rows))))

    assert report.valid
    assert seen == [(0, 0)]  # no environment was built and no row written when it was called


def test_before_reset_is_not_called_for_a_run_that_is_refused(tmp_path):
    rig = Rig(tmp_path)
    seen: list[int] = []

    with pytest.raises(RunRefused):
        _run(rig, expected_bundle_hash="0" * 64, before_reset=lambda: seen.append(1))

    assert seen == [] and rig.envs == []


def test_what_before_reset_raises_is_raised_and_nothing_is_reset(tmp_path):
    rig = Rig(tmp_path)

    def refuse():
        raise OSError("the ledger cannot be written")

    with pytest.raises(OSError, match="ledger"):
        _run(rig, before_reset=refuse)

    assert rig.envs == [] and rig.recorder.rows == []


# ------------------------------------------------------------ a program under the planner
# A skill model written out as the composed program hands it to the planner: one skill that turns the
# first joint by four control steps, and the goal that the joint is raised. Nothing of a real task.
PLANNED = """
def angle():
    return float(get_robot_state().joint_positions["primary"][0])

def observe(previous, focus):
    return {"raised": angle() > 0.04}

def raised(facts):
    return facts.get("raised") is True

def ways_up(facts, limit, history):
    return [{"roles": {}, "parameters": {"delta": 0.05}, "evidence": "one way up"}]

def lifted(facts, binding):
    return {"raised": True}

def turn(delta):
    target = list(get_robot_state().joint_positions["primary"])
    target[0] = target[0] + delta
    return move_to_joints(target)

def raise_arm(facts, binding):
    moved = turn(binding["parameters"]["delta"])
    return {"status": "done" if moved.ok else "failed", "evidence": "the arm was turned"}

def conclude(facts, history, end):
    task = "complete" if end["goal_observed"] else "unknown"
    return {"task": task, "evidence": "ended by " + str(end["episode_end"])}

effect = {"name": "lifted", "predict": lifted, "support": 2, "counterexamples": 0}
skill = {"name": "raise_arm", "candidates": ways_up, "conditions": [], "effects": [effect], "execute": raise_arm}
model = {"observe": observe, "goal": raised, "finish": None, "conclude": conclude, "skills": [skill]}
result = run_skill_model(model, {"ordering": "guided", "bounds": BOUNDS})
""".replace("BOUNDS", repr(Bounds().to_mapping()))


def _line(text: str) -> int:
    """The number of the one line of ``PLANNED`` that holds ``text``."""
    (number,) = [number for number, line in enumerate(PLANNED.splitlines(), start=1) if text in line]
    return number


def _trace(rig: Rig) -> list[dict]:
    return [row["planner"] for row in rig.recorder.events if row["event"] == PLANNER_EVENT]


def test_under_the_planner_the_origin_of_a_call_names_the_functions_of_the_model(tmp_path):
    rig = Rig(tmp_path)

    report = _run(rig, PLANNED, planner=True)

    assert report.valid and report.program.ok, (report.invalid_reasons, report.program.error)
    assert dict(report.program.result)["goal_observed"] is True
    looked = [["observe", _line("angle() > 0.04")], ["angle", _line("return float(get_robot_state()")]]
    by_the_skill = ["raise_arm", _line("moved = turn(")]
    # The functions of the model, outermost first, and nothing of the planner that called them.
    assert [(row["call_index"], row["tool"], row["by"]) for row in _events(rig, "call_origin")] == [
        (0, "get_robot_state", looked),
        (1, "get_robot_state", [by_the_skill, ["turn", _line("target = list(get_robot_state()")]]),
        (2, "move_to_joints", [by_the_skill, ["turn", _line("return move_to_joints(target)")]]),
        (3, "get_robot_state", looked),
    ]
    # Every control step of the episode was sent for the call that the skill's `execute` made through `turn`.
    assert len(rig.recorder.steps) == 10 and {row["call_index"] for row in rig.recorder.steps} == {2}  # 0.05 rad at 0.005 rad a step


def _ended_by_the_budget(tmp_path) -> Rig:
    return Rig(tmp_path, budget=2 + 2)  # two control steps after the settle steps: the skill needs four


@pytest.mark.parametrize(
    ("rig_of", "reason"),
    [(_ended_by_the_budget, "step_budget"), (_monitored, "declared_done")],
    ids=["step_budget", "declared_done"],
)
def test_the_end_row_of_the_planner_says_by_which_public_reason_the_episode_ended(tmp_path, rig_of, reason):
    rig = rig_of(tmp_path)

    report = _run(rig, PLANNED, planner=True)

    assert report.valid and report.program.ok, (report.invalid_reasons, report.program.error)
    assert report.sealed["termination_reason"] == reason
    trace = _trace(rig)
    assert [row["kind"] for row in trace][-3:] == ["step", "end", "conclusion"]
    step, end, account = trace[-3:]
    assert step["episode_over"] is True and end["why"] == "the episode ended"
    assert end["episode_end"] == dict(report.program.result)["episode_end"] == reason
    assert account["evidence"] == f"ended by {reason}"  # the model's `conclude` was handed it


def test_the_end_row_of_a_planner_that_ended_by_itself_names_no_reason(tmp_path):
    rig = Rig(tmp_path)

    report = _run(rig, PLANNED, planner=True)

    end, account = _trace(rig)[-2:]
    assert (end["kind"], end["why"], end["episode_end"]) == ("end", "the goal is observed", None)
    assert account["task"] == "complete" and account["evidence"] == "ended by None"
    assert report.sealed["termination_reason"] == "program_end"
