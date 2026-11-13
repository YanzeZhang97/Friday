"""Contract, plan section 9.2, row "a true stop".

The settle steps of the reset are charged to the budget. After the horizon,
the budget, the wall clock or an end from outside, nothing sends another step:
not a program that swallows what it is told and calls again, not a hold, not a
recovery.
"""

from __future__ import annotations

import pytest

from contract_sources import PROGRESS_MONITOR, STEP_ANOMALY_MONITOR, long_action_program
from friday_agent.monitor_source import declare_monitor
from support import Rig, events_named, run_program, spec_for

SETTLE = 2
# Forty steps are asked for. Whatever the answer, the program asks again, holds, goes
# home and moves the gripper.
STUBBORN = """
state = get_robot_state()
home = list(state.joint_positions["primary"])
away = list(home)
away[0] = away[0] + 0.5

def reason(outcome):
    return dict(outcome.error.details).get("reason") if outcome.error is not None else None

at_start = get_task_context().metadata
tried = []
first = move_to_joints(away)
tried.append(("move", first.ok, first.truncated, first.steps_executed, reason(first)))
for attempt in range(2):
    try:
        again = move_to_joints(away)
        tried.append(("again", again.ok, again.truncated, again.steps_executed, reason(again)))
    except Exception as error:
        tried.append(("raised", str(error)))
command = ArmCommand(mode="joint_position", target=home, gripper_position=None, embodiment="libero")
hold = step(RobotAction(arms={"primary": command}))
tried.append(("hold", hold.ok, hold.truncated, hold.diagnostics.get("episode_end")))
for name, tool in (("home", go_home), ("open", open_gripper), ("close", close_gripper)):
    outcome = tool()
    tried.append((name, outcome.ok, outcome.truncated, outcome.steps_executed, reason(outcome)))
at_end = get_task_context().metadata
result = {
    "tried": tried,
    "used_at_start": at_start["episode_steps_used"],
    "left_at_start": at_start["episode_steps_remaining"],
    "used_at_end": at_end["episode_steps_used"],
    "left_at_end": at_end["episode_steps_remaining"],
}
"""


def _budget(tmp_path):
    return Rig(tmp_path, budget=12), 12


def _wall_clock(tmp_path):
    def late(index: int) -> None:
        if index == 7:
            rig.clock.now = 6.0

    rig = Rig(tmp_path, wall_clock_s=5.0, env_options={"on_step": late})
    return rig, 7


def _external(tmp_path):
    def stop(index: int) -> None:
        if index == 7:
            rig.adapter.terminate_external()

    rig = Rig(tmp_path, env_options={"on_step": stop})
    return rig, 7


ENDS = {"step_budget": _budget, "wall_clock": _wall_clock, "external": _external}


@pytest.mark.parametrize("cause", list(ENDS))
def test_after_the_end_nothing_the_program_does_sends_another_step(tmp_path, cause):
    rig, sent = ENDS[cause](tmp_path)

    report = run_program(rig, STUBBORN)

    assert report.valid and report.program.ok, report.program.error
    told = dict(report.program.result)
    assert told["tried"] == (
        ("move", False, True, sent - SETTLE, cause),
        ("again", False, True, 0, cause),
        ("again", False, True, 0, cause),
        ("hold", False, True, cause),
        ("home", False, True, 0, cause),
        ("open", False, True, 0, cause),
        ("close", False, True, 0, cause),
    )
    assert len(rig.env.actions) == sent
    assert report.sealed == {
        "termination_reason": cause,
        "declaration": "unknown",
        "charged_steps": sent,
        "sent_steps": sent,
        "recoveries_used": 0,
    }
    assert rig.sink.final["native_steps"] == sent
    assert len(rig.recorder.steps) == sent - SETTLE


def test_the_settle_steps_are_charged_and_the_native_horizon_is_never_passed(tmp_path):
    rig, budget = _budget(tmp_path)

    report = run_program(rig, STUBBORN)

    told = dict(report.program.result)
    assert (told["used_at_start"], told["left_at_start"]) == (SETTLE, budget - SETTLE)
    assert (told["used_at_end"], told["left_at_end"]) == (budget, 0)
    # The fake raises, like robosuite, when it is stepped at its horizon. It was built with
    # the horizon of the budget and was stepped exactly that often.
    assert rig.env.horizon == budget == len(rig.env.actions)
    assert rig.sink.faults == []


def test_a_native_horizon_other_than_the_declared_one_opens_no_episode(tmp_path):
    rig = Rig(tmp_path, budget=12, native_horizon=1000)

    report = run_program(rig, STUBBORN)

    assert not report.started and report.program is None
    assert rig.env.actions == [] and rig.env.closed
    assert rig.recorder.rows == [
        {"record": "event", "event": "reset_failed", "fault": "reset_failed", "exception_type": "RuntimeError"}
    ]


def test_a_hold_after_the_last_step_of_the_budget_sends_nothing_and_confirms_nothing(tmp_path):
    # The third frame at or beyond the angle is the sixth step of the action: the last of the budget.
    spec = spec_for({"min_frames": 3, "angle_rad": 0.05})
    rig = Rig(tmp_path, budget=SETTLE + 6, monitors=((spec, declare_monitor(PROGRESS_MONITOR)),))

    report = run_program(rig, STUBBORN)

    asked = events_named(rig, "monitor_request")
    assert [(row["request"], row["outcome"], row["hold_steps_sent"]) for row in asked] == [
        ("declare_done", "interrupted", 0)
    ]
    assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("step_budget", "unknown")
    assert len(rig.env.actions) == SETTLE + 6
    assert [row["phase"] for row in rig.recorder.steps] == ["action"] * 6


def test_a_recovery_granted_on_the_last_step_of_the_budget_sends_nothing(tmp_path):
    kind = "move_to_joints"
    spec = spec_for({"action": kind, "at_step": 3})
    rig = Rig(tmp_path, budget=SETTLE + 3, monitors=((spec, declare_monitor(STEP_ANOMALY_MONITOR)),))

    report = run_program(rig, long_action_program(kind))

    told = dict(report.program.result)
    assert dict(dict(told["long"])["asked"])["granted"] is True
    recovery = dict(told["recovery"])
    assert (recovery["ok"], recovery["steps"], recovery["code"], recovery["reason"]) == (
        False,
        0,
        "truncated",
        "step_budget",
    )
    assert len(rig.env.actions) == SETTLE + 3
    assert (report.sealed["termination_reason"], report.sealed["recoveries_used"]) == ("step_budget", 1)
