"""Contract, plan section 9.2, row "hidden-score invariance".

With the public observations and the physical response fixed, only the success
value that the fake host holds is changed. Nothing that a program, a monitor
or an offline role can see may change with it: no returned value, no error
code, no length of an action, no branch taken, no early stop. What the host
records does differ.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping

import pytest

from contract_sources import PROGRESS_MONITOR
from friday_agent.monitor_source import load_monitor
from support import Rig, fingerprint, run_program, spec_for

# Several tools, a branch on a result, a loop that stops when a result says that the
# episode is over, and a call that fails for a reason of its own.
BRANCHING = """
state = get_robot_state()
home = list(state.joint_positions["primary"])
away = list(home)
away[0] = away[0] + 0.1
log = []
moved = move_to_joints(away)
log.append(("move", moved.ok, moved.steps_executed, moved.terminated, moved.truncated))
if moved.ok:
    closed = close_gripper()
    log.append(("close", closed.ok, closed.steps_executed, closed.terminated, closed.truncated))
for k in range(3):
    command = ArmCommand(mode="joint_position", target=away, gripper_position=None, embodiment="libero")
    one = step(RobotAction(arms={"primary": command}))
    log.append(("step", one.ok, one.terminated, one.truncated))
    if one.terminated or one.truncated:
        break
bad = move_to_joints([0.0])
log.append(("bad", bad.ok, bad.error.code.value if bad.error is not None else None))
back = go_home()
log.append(("home", back.ok, back.steps_executed, back.terminated, back.truncated))
context = get_task_context()
print("used", context.metadata["episode_steps_used"])
result = {"log": log, "used": context.metadata["episode_steps_used"]}
"""
# Never; during the settle steps of the reset; inside the first action; later.
SUCCESS_FROM = (None, 1, 4, 9)


def _without_durations(value):
    """The wall-clock duration of a tool call is the one thing that differs between two equal runs."""
    if isinstance(value, Mapping):
        return {key: None if key == "duration_s" else _without_durations(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_without_durations(item) for item in value]
    return value


def _episode(tmp_path, success_from_step, monitored):
    monitors = ((spec_for({"min_frames": 3, "angle_rad": 0.05}), load_monitor(PROGRESS_MONITOR)),) if monitored else ()
    rig = Rig(tmp_path, monitors=monitors, env_options={"success_from_step": success_from_step})
    return rig, run_program(rig, BRANCHING)


def _seen(rig, report):
    """Everything of the episode that is not the host's."""
    program = report.program
    return fingerprint(
        {
            "ok": program.ok,
            "result": program.result,
            "stdout": program.stdout,
            "error": program.error,
            "calls": [dataclasses.replace(call, duration_s=0.0) for call in program.calls],
            "sealed": report.sealed,
            "invalid_reasons": report.invalid_reasons,
            "public_record": _without_durations(rig.recorder.rows),
            "lifecycle_events": rig.adapter.lifecycle.events,
            "monitor_requests": rig.adapter.monitor_requests,
            "native_actions": rig.env.actions,
        }
    )


@pytest.mark.parametrize("monitored", [False, True], ids=["collection_only", "monitored"])
def test_the_success_value_of_the_host_changes_nothing_outside_the_host(tmp_path, monitored):
    episodes = [_episode(tmp_path, value, monitored) for value in SUCCESS_FROM]
    reference_rig, reference = episodes[0]

    assert reference.valid
    for rig, report in episodes[1:]:
        assert _seen(rig, report) == _seen(reference_rig, reference)

    # The host does see the difference: in every step row and in the final evaluation.
    assert [rig.sink.final["task_success"] for rig, _ in episodes] == [False, True, True, True]
    done = [tuple(row["done"] for row in rig.sink.steps) for rig, _ in episodes]
    assert len(set(done)) == len(SUCCESS_FROM)


def test_no_action_stops_early_on_the_success_of_the_simulator(tmp_path):
    """Upstream's control loops stop on the simulator's end flag; here they never receive it."""
    rig, report = _episode(tmp_path, 1, monitored=False)

    assert all(row["done"] for row in rig.sink.steps)  # true from the first settle step on
    assert dict(report.program.result)["log"] == (
        ("move", True, 8, False, False),
        ("close", True, 6, False, False),
        ("step", True, False, False),
        ("step", True, False, False),
        ("step", True, False, False),
        ("bad", False, "invalid_request"),
        ("home", True, 8, False, False),
    )
    assert report.sealed["termination_reason"] == "program_end"
    assert report.sealed["declaration"] == "unknown"


def test_a_monitored_episode_ends_on_its_monitor_whatever_the_host_holds(tmp_path):
    for value in SUCCESS_FROM:
        _, report = _episode(tmp_path, value, monitored=True)
        assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("declared_done", "done")
        # Three frames at or beyond the angle, the third on the sixth step; two hold steps.
        assert report.sealed["sent_steps"] == 2 + 6 + 2
