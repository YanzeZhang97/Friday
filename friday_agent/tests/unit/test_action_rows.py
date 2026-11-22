"""Every action of an episode is one row of the public record: what was asked, the control steps it sent, how it ended.

Framework 0.21.2, a generic correction of the record. Until then only a trajectory that was sent through
``execute_trajectory`` left a row of its own (``motion_execution``, in an episode with the planner that checks
collisions): a servo of the joints (``move_to_joints``), the gripper, ``go_home`` and a single ``step`` sent
control steps that no row named as a motion, so that "a motion that was not checked is told as such" did not hold
for them, and a trajectory sent inside another tool was told ``completed`` when the action around it had been
cancelled on its last step. Found in the validation of round 16 (records/2026-11-21-round-16/report.md, section 14,
item 2) and again by the replay of a recorded episode on the CPU (round 16B). The environment is the stand-in arm of
the other tests. Nothing here is a robot task.
"""

from __future__ import annotations

import numpy as np
import pytest
from cap_harness.errors import ErrorCode

from friday_agent.lifecycle import TerminationReason
from support import Rig, Scripted, joint_action, says, trajectory, valid_spec
from test_motion_api import BOTTLE, episode, events, goal_of, path_from

ROW = "action_execution"


def plain(tmp_path, **options):
    rig = Rig(tmp_path, **options)
    rig.reset()
    return rig, rig.api()


def joints_plus(api, delta: float) -> np.ndarray:
    target = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64)
    target[0] += delta
    return target


def test_a_servo_of_the_joints_is_one_row_with_its_steps_and_its_end(tmp_path):
    rig, api = plain(tmp_path)
    before = rig.adapter.lifecycle.sent_steps

    done = api.move_to_joints(joints_plus(api, 0.03))

    rows = events(rig, ROW)
    assert done.ok
    assert len(rows) == 1
    assert rows[0]["action"] == "move_to_joints" and rows[0]["outcome"] == "completed" and rows[0]["checked_path"] is False
    assert rows[0]["steps"] == rig.adapter.lifecycle.sent_steps - before > 0
    assert rows[0]["step_index"] == rig.adapter.lifecycle.sent_steps - rig.adapter.limits.settle_steps  # written when the action has ended


def test_the_gripper_and_a_single_step_are_actions_too(tmp_path):
    rig, api = plain(tmp_path)

    closed = api.close_gripper()
    one = api.step(joint_action(rig.adapter))

    rows = events(rig, ROW)
    assert closed.ok and one.ok
    assert [(row["action"], row["outcome"]) for row in rows] == [("close_gripper", "completed"), ("step", "completed")]
    assert rows[0]["steps"] > 0 and rows[1]["steps"] == 1 and not rows[0]["checked_path"] and not rows[1]["checked_path"]


def test_a_tool_that_calls_other_tools_is_one_action_and_one_row(tmp_path):
    rig, api = plain(tmp_path)
    api.move_to_joints(joints_plus(api, 0.03))
    before = rig.adapter.lifecycle.sent_steps

    home = api.go_home()

    rows = events(rig, ROW)
    assert home.ok
    assert [row["action"] for row in rows] == ["move_to_joints", "go_home"]  # nothing for what go_home called underneath
    assert rows[1]["steps"] == rig.adapter.lifecycle.sent_steps - before > 0


def test_the_row_names_the_call_it_belongs_to_like_the_step_rows_do(tmp_path):
    rig, api = plain(tmp_path)
    rig.adapter.serving_call(7, "move_to_joints")

    api.move_to_joints(joints_plus(api, 0.02))

    assert events(rig, ROW)[0]["call_index"] == 7
    assert {row["call_index"] for row in rig.recorder.steps} == {7}


def test_a_cancelled_action_is_told_as_cancelled_with_the_steps_it_sent(tmp_path):
    # The monitor is asked once for every control step of the episode: it objects on the fifth.
    monitor = Scripted(says(), says(), says(), says(), says("cancel"), says())
    rig, api = plain(tmp_path, monitors=[(valid_spec(), monitor)])
    before = rig.adapter.lifecycle.sent_steps

    stopped = api.move_to_joints(joints_plus(api, 0.2))

    row = events(rig, ROW)[0]
    assert stopped.ok is False and stopped.error.code is ErrorCode.CANCELLED
    assert (row["action"], row["outcome"], row["action_completed"]) == ("move_to_joints", "cancelled", False)
    assert row["steps"] == rig.adapter.lifecycle.sent_steps - before == 5


def test_a_cancel_on_the_last_step_of_an_action_is_still_a_cancelled_action(tmp_path):
    # The inner trajectory ran to its end: its own row says `completed`. The action around it was cancelled, and its row says so.
    monitor = Scripted(says(), says(), says(), says(), says("cancel"), says())
    rig, api, _ = episode(tmp_path, path_from, monitors=[(valid_spec(), monitor)])

    stopped = api.execute_trajectory(trajectory(rig.adapter, steps=5))  # the monitor objects on the fifth control step: its last

    row = events(rig, ROW)[0]
    assert stopped.ok is False and stopped.error.code is ErrorCode.CANCELLED and stopped.error.details["action_completed"] is True
    assert (row["action"], row["outcome"], row["action_completed"], row["steps"]) == ("execute_trajectory", "cancelled", True, 5)


def test_an_action_after_the_end_of_the_episode_sends_nothing_and_is_told_so(tmp_path):
    rig, api = plain(tmp_path)
    rig.adapter.lifecycle.terminate_episode(TerminationReason.EXTERNAL)

    refused = api.move_to_joints(joints_plus(api, 0.03))

    row = events(rig, ROW)[0]
    assert refused.ok is False and refused.truncated is True
    assert (row["action"], row["outcome"], row["steps"]) == ("move_to_joints", "episode_ended", 0)


def test_an_action_that_meets_the_end_of_the_episode_is_told_with_the_steps_it_sent(tmp_path):
    rig, api = plain(tmp_path, budget=6, settle=2)

    cut = api.move_to_joints(joints_plus(api, 0.5))

    row = events(rig, ROW)[0]
    assert cut.ok is False and cut.truncated is True
    assert (row["outcome"], row["steps"]) == ("episode_ended", 4)


def test_an_action_that_fails_by_itself_is_told_with_the_code_of_its_error(tmp_path):
    rig, api = plain(tmp_path)

    short = api.move_to_joints(joints_plus(api, 0.5), max_steps=2)

    row = events(rig, ROW)[0]
    assert short.ok is False and short.error.code is not ErrorCode.CANCELLED and not short.truncated
    assert (row["outcome"], row["error_code"]) == ("failed", short.error.code.value)
    assert row["steps"] == 2


def test_an_action_that_raises_is_told_and_the_exception_is_raised_as_before(tmp_path):
    rig, api, _ = episode(tmp_path, path_from)

    with pytest.raises(AttributeError):  # upstream's own exception for a value that is no trajectory
        api.execute_trajectory("not a trajectory")

    row = events(rig, ROW)[0]
    assert (row["action"], row["outcome"], row["steps"], row["exception_type"]) == ("execute_trajectory", "raised", 0, "AttributeError")
    assert api.move_to_joints(joints_plus(api, 0.02)).ok  # the next action runs as ever: nothing was left open


def test_only_a_path_the_checking_planner_issued_is_told_as_a_checked_path(tmp_path):
    rig, api, _ = episode(tmp_path, lambda rig: path_from(rig, waypoints=5))
    plan = api.plan_motion(goal_of(api), carried=[BOTTLE])

    done = api.execute_trajectory(plan.trajectory)
    again = api.execute_trajectory(plan.trajectory)
    own = api.execute_trajectory(trajectory(rig.adapter, steps=3))
    servo = api.move_to_joints(joints_plus(api, 0.02))

    rows = events(rig, ROW)
    assert done.ok and own.ok and servo.ok and again.ok is False
    assert [(row["action"], row["checked_path"], row["outcome"]) for row in rows] == [
        ("execute_trajectory", True, "completed"),
        ("execute_trajectory", False, "failed"),  # what was issued is sent at most once: the second call sends nothing
        ("execute_trajectory", False, "completed"),
        ("move_to_joints", False, "completed"),
    ]
    assert rows[0]["steps"] == len(plan.trajectory.joint_positions) and rows[1]["steps"] == 0 and rows[1]["error_code"] == "invalid_request"
    # The rows of the trajectories are what they were.
    assert [(row["issued"], row["outcome"]) for row in events(rig, "motion_execution")] == [(True, "completed"), (True, "refused_already_sent"), (False, "completed")]


def test_an_episode_without_the_checking_planner_tells_its_actions_the_same_way(tmp_path):
    rig, api, _ = episode(tmp_path, configured=False)

    assert api.execute_trajectory(trajectory(rig.adapter, steps=3)).ok

    assert events(rig, "motion_execution") == [] and events(rig, "motion_plan") == []
    assert [(row["action"], row["steps"], row["outcome"], row["checked_path"]) for row in events(rig, ROW)] == [("execute_trajectory", 3, "completed", False)]
