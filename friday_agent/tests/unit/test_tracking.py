"""Every joint path that is sent is followed by what the arm is measured to do (framework 0.34.0).

The user's instruction of 2026-11-30 (PROJECT.md D86): "Use measured joint progress to decide whether to advance, wait
within the remaining budget, or stop and return control. Preserve cancellation semantics and return the measured
stopping state and unfinished segment to the skill. Record geometric validation and execution tracking separately."

The first tests are of the plain function, on an arm made up here that answers a command as the arm of the benchmark
does (a joint closes a share of what it is asked, at most 0.05 rad of it, and turns at most 0.008 rad in a step). The
others are of the adapter and the API on the stand-in environment of the other tests. Nothing here is a robot task.
"""

from __future__ import annotations

import types

import numpy as np
import pytest
from cap_harness.errors import ErrorCode

from friday_agent import tracking
from friday_agent.api import CHECKED_STEP_RAD, FridayApi, paced
from support import Rig, Scripted, says, trajectory, valid_spec
from test_motion_api import episode, events, path_from

LIKE_THE_ARM = {"arm_share": 0.17, "arm_step_rad": 0.008, "arm_bound": 1.0}  # 0.05 rad within reach of a step, as on the benchmark


class Arm:
    """An arm that answers a joint target as the benchmark's does; ``held`` are the steps it does not move in."""

    def __init__(self, start, *, share=0.17, reach=0.05, most=0.008, held=(), refuse_at=None, end_at=None):
        self.q = np.asarray(start, dtype=np.float64).copy()
        self.share, self.reach, self.most, self.held = share, reach, most, set(held)
        self.refuse_at, self.end_at = refuse_at, end_at
        self.asked: list[np.ndarray] = []
        self.was: list[np.ndarray] = [self.q.copy()]

    def send(self, target):
        step = len(self.asked) + 1
        if self.refuse_at is not None and step >= self.refuse_at:
            return types.SimpleNamespace(ok=False, observation=None, terminated=False, truncated=True, error="refused")
        self.asked.append(np.asarray(target, dtype=np.float64).copy())
        if step not in self.held:
            self.q = self.q + np.clip(self.share * np.clip(target - self.q, -self.reach, self.reach), -self.most, self.most)
        self.was.append(self.q.copy())
        return types.SimpleNamespace(ok=True, observation=self.q.copy(), terminated=False, truncated=self.end_at is not None and step >= self.end_at, error=None)


def followed_by(arm: Arm, points, **options):
    return tracking.follow(points, lambda index: arm.send(points[index]), lambda result: result.observation, **{"budget": len(points) + tracking.WAIT_STEPS, **options})


def off_the_line(was, start, goal) -> float:
    """How far the measured joints were, at their worst, from the straight line between ``start`` and ``goal`` (rad)."""
    line = goal - start
    along = np.clip((np.asarray(was) - start) @ line / (line @ line), 0.0, 1.0)
    return float(np.max(np.linalg.norm(np.asarray(was) - (start + np.outer(along, line)), axis=1)))


START = np.zeros(7)
GOAL = np.array([0.60, -0.10, 0.25, -0.45, 0.05, 0.30, -0.02])


# ------------------------------------------------------------------------------------------- the plain function
def test_the_pace_is_the_one_of_the_checked_paths_and_paced_is_the_same_function_under_both_names():
    assert tracking.PACE_RAD == CHECKED_STEP_RAD == 0.005
    assert paced is tracking.paced
    assert tracking.ARRIVAL_RAD < tracking.ADVANCE_LAG_RAD < 0.05  # below the lag at which a joint runs at its own limit


def test_a_free_arm_follows_a_paced_line_and_stays_on_it():
    points, _ = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START)

    went = followed_by(arm, points)

    assert went.outcome == "followed" and went.not_asked == 0
    assert went.max_lag_rad < tracking.ADVANCE_LAG_RAD  # the arm kept up: it was never waited for on the way
    assert went.lag_rad <= tracking.ARRIVAL_RAD
    assert len(points) <= went.steps <= len(points) + 12  # the points, and the few steps the arm needs to arrive
    assert off_the_line(arm.was, START, GOAL) < 0.002


def test_the_same_arm_asked_for_the_goal_at_every_step_leaves_the_line():
    # What `move_to_joints` and upstream's line did before: each joint runs at its own limit and they arrive one by one.
    arm = Arm(START)
    for _ in range(200):
        arm.send(GOAL)

    assert float(np.max(np.abs(arm.q - GOAL))) < 0.01  # it gets there
    assert off_the_line(arm.was, START, GOAL) > 0.10  # and not along the line


def test_an_arm_that_is_held_is_waited_for_and_then_control_goes_back_with_what_was_measured():
    points, source = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START, held=range(40, 10_000))

    went = followed_by(arm, points)
    said = tracking.told(went, source=source, waypoints=GOAL.reshape(1, -1))

    assert went.outcome == "stalled"
    assert went.waited == tracking.STALL_STEPS + 1  # the steps over which the lag did not come down
    assert went.steps < 40 + 3 + tracking.STALL_STEPS + 2 and went.steps == len(arm.asked)  # nothing is sent after it
    assert np.allclose(went.measured, arm.q) and said["stopped_at"]["joint_positions"] == [round(float(v), 6) for v in arm.q]
    assert said["points_not_asked"] == went.not_asked > 0
    assert said["unfinished"] == {"waypoint": 0, "waypoints_left": 1, "next_joint_positions": [round(float(v), 6) for v in GOAL], "last_joint_positions": [round(float(v), 6) for v in GOAL]}
    # The arm was never asked for more than it can answer: the point asked stayed within reach of where it was.
    assert max(float(np.max(np.abs(asked - was))) for asked, was in zip(arm.asked, arm.was)) < 0.05


def test_an_arm_that_is_held_for_a_moment_is_waited_for_and_the_path_goes_on():
    points, _ = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START, held=range(40, 46))

    went = followed_by(arm, points)

    assert went.outcome == "followed" and went.waited > 0
    assert went.max_lag_rad < 0.05  # the point asked waited for the arm
    assert off_the_line(arm.was, START, GOAL) < 0.002


def test_without_waiting_the_same_hold_puts_the_arm_beyond_what_it_can_answer():
    # The path of 0.19.1 was sent open loop. A hold of six steps is enough to leave a joint more than 0.05 rad behind.
    points, _ = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START, held=range(40, 46))
    lags = []
    for point in points:
        arm.send(point)
        lags.append(float(np.max(np.abs(arm.q - point))))

    assert max(lags) > 0.05


def test_the_budget_of_control_steps_ends_the_following_and_says_so():
    points, source = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START)

    went = followed_by(arm, points, budget=25)
    said = tracking.told(went, source=source, waypoints=GOAL.reshape(1, -1))

    assert went.outcome == "budget" and went.steps == 25 == len(arm.asked)
    assert said["points_not_asked"] > 0 and "unfinished" in said


def test_a_step_that_is_not_sent_ends_the_following_with_that_step():
    points, _ = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START, refuse_at=11)

    went = followed_by(arm, points)

    assert went.outcome == "interrupted" and went.steps == 10
    assert went.refused.ok is False and went.refused.error == "refused" and went.result.ok is True


def test_a_step_that_ends_the_episode_ends_the_following():
    points, _ = tracking.paced(GOAL.reshape(1, -1), START)
    arm = Arm(START, end_at=7)

    went = followed_by(arm, points)

    assert went.outcome == "episode_ended" and went.steps == 7


def test_a_path_of_several_pieces_tells_the_piece_it_stopped_on():
    way = np.stack([GOAL * 0.4, GOAL])
    points, source = tracking.paced(way, START)
    first_piece = source.count(0)
    arm = Arm(START, held=range(first_piece + 20, 10_000))

    went = followed_by(arm, points)
    said = tracking.told(went, source=source, waypoints=way)

    assert went.outcome == "stalled"
    assert said["unfinished"]["waypoint"] == 1 and said["unfinished"]["waypoints_left"] == 1
    assert tracking.brief(said).keys() == {"outcome", "pace_rad", "points", "points_not_asked", "steps", "waited_steps", "max_lag_rad", "lag_rad"}  # a row holds no configuration


def test_a_path_is_at_least_one_point():
    with pytest.raises(ValueError):
        tracking.follow(np.zeros((0, 7)), lambda index: None, lambda result: None, budget=5)


# ------------------------------------------------------------------------------------- the adapter and the API
def far(rig, pieces: int = 4, delta: float = 0.05):
    return trajectory(rig.adapter, steps=pieces, delta=delta)


def test_a_trajectory_in_pieces_the_arm_cannot_follow_is_cut_to_its_pace_when_it_is_sent(tmp_path):
    rig = Rig(tmp_path, budget=400)
    rig.reset()
    api = rig.api()
    before = len(rig.envs[-1].actions)

    done = api.execute_trajectory(far(rig))  # upstream's line: 0.05 rad to a waypoint

    sent = np.stack(rig.envs[-1].actions[before:])
    assert done.ok and done.steps_executed == 40 == len(sent)  # 0.2 rad at 0.005 rad a step
    assert float(np.max(np.abs(sent[:, :7]))) / 20.0 <= CHECKED_STEP_RAD + 1e-9  # what the arm was asked in a step
    assert done.diagnostics["tracking"]["outcome"] == "followed" and done.diagnostics["tracking"]["points"] == 40


def test_an_adapter_built_without_tracking_sends_upstreams_loop_as_before(tmp_path):
    rig = Rig(tmp_path, budget=400, tracking=False)
    rig.reset()
    api = rig.api()
    before = len(rig.envs[-1].actions)

    done = api.execute_trajectory(far(rig))

    sent = np.stack(rig.envs[-1].actions[before:])
    assert done.ok and "tracking" not in done.diagnostics
    assert float(np.max(np.abs(sent[:4, :7]))) / 20.0 > 0.012  # a waypoint a step: more than the arm can answer
    assert events(rig, "motion_tracking") == []
    assert "tracking" not in events(rig, "action_execution")[0]


def test_an_arm_that_lags_like_the_benchmarks_is_followed_without_being_waited_for_on_the_way(tmp_path):
    rig = Rig(tmp_path, budget=400, env_options=LIKE_THE_ARM)
    rig.reset()
    api = rig.api()

    done = api.execute_trajectory(far(rig))

    told = done.diagnostics["tracking"]
    assert done.ok and told["outcome"] == "followed"
    assert 0.02 < told["max_lag_rad"] < tracking.ADVANCE_LAG_RAD and told["lag_rad"] <= tracking.ARRIVAL_RAD
    assert told["steps"] == done.steps_executed and told["steps"] - told["points"] == told["waited_steps"] < 12  # waited for only at the end


def test_an_arm_that_is_held_gives_control_back_with_the_measured_state_and_what_was_left(tmp_path):
    rig = Rig(tmp_path, budget=400, settle=2, env_options={**LIKE_THE_ARM, "arm_held": (2 + 15, None)})
    rig.reset()
    api = rig.api()
    path = far(rig)

    stopped = api.execute_trajectory(path)

    told = stopped.error.details["tracking"]
    measured = stopped.final_observation.robot_state.joint_positions["primary"]
    assert stopped.ok is False and stopped.error.code is ErrorCode.TIMEOUT and stopped.error.details["reason"] == "tracking_stalled"
    assert told["outcome"] == "stalled" and told["points_not_asked"] > 0
    assert list(told["stopped_at"]["joint_positions"]) == [round(float(value), 6) for value in measured]
    assert told["unfinished"]["waypoints_left"] >= 1 and list(told["unfinished"]["last_joint_positions"]) == [round(float(v), 6) for v in path.joint_positions[-1]]
    assert stopped.diagnostics["tracking"]["outcome"] == "stalled"
    assert stopped.steps_executed < 15 + 4 + tracking.STALL_STEPS + 2  # upstream would have sent its 4 waypoints and waited 119 steps
    sent = rig.adapter.lifecycle.sent_steps
    assert api.get_robot_state() is not None and rig.adapter.lifecycle.sent_steps == sent  # nothing is sent after it
    action = events(rig, "action_execution")[0]
    assert (action["outcome"], action["error_code"], action["tracking"], action["checked_path"]) == ("failed", "timeout", "stalled", False)
    row = events(rig, "motion_tracking")[0]
    assert row["action"] == "execute_trajectory" and row["outcome"] == "stalled" and "stopped_at" not in row and "unfinished" not in row


def test_a_new_call_goes_on_from_where_the_arm_was_left(tmp_path):
    rig = Rig(tmp_path, budget=400, env_options={**LIKE_THE_ARM, "arm_held": (2 + 15, 2 + 40)})
    rig.reset()
    api = rig.api()
    goal = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64) + np.eye(7)[0] * 0.2

    first = api.move_to_joints(goal)
    second = api.move_to_joints(goal)

    assert first.ok is False and first.error.details["reason"] == "tracking_stalled"
    assert second.ok and float(np.max(np.abs(api.get_robot_state().joint_positions["primary"] - goal))) <= 0.01
    assert [row["tracking"] for row in events(rig, "action_execution")] == ["stalled", "followed"]


def test_move_to_joints_follows_the_line_within_its_own_control_steps(tmp_path):
    rig = Rig(tmp_path, budget=400)
    rig.reset()
    api = rig.api()
    goal = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64) + np.eye(7)[0] * 0.3

    short = api.move_to_joints(goal, max_steps=20)
    rest = api.move_to_joints(goal, max_steps=120)

    assert short.ok is False and short.error.code is ErrorCode.TIMEOUT and short.steps_executed == 20
    assert short.error.details["reason"] == "joint_convergence_timeout" and "max_steps=20" in short.error.message
    assert short.error.details["tracking"]["outcome"] == "budget" and short.error.details["tracking"]["points_not_asked"] == 40 - 1
    assert rest.ok and rest.steps_executed == 40 and rest.diagnostics["joint_error_rad"] <= 0.01
    rows = events(rig, "action_execution")
    assert [(row["action"], row["outcome"], row["tracking"]) for row in rows] == [("move_to_joints", "failed", "budget"), ("move_to_joints", "completed", "followed")]


def test_what_move_to_joints_refuses_before_it_sends_anything_is_refused_as_before(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    api = rig.api()

    assert api.move_to_joints([0.0, 0.1]).error.code is ErrorCode.INVALID_REQUEST
    assert api.move_to_joints(np.zeros(7), max_steps=0).ok is False
    assert rig.adapter.lifecycle.sent_steps == rig.adapter.limits.settle_steps
    assert events(rig, "motion_tracking") == []


def test_go_home_is_one_action_of_several_paths_and_its_row_counts_them(tmp_path):
    rig = Rig(tmp_path, budget=900)
    rig.reset()
    api = rig.api()
    away = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64) + np.eye(7)[0] * 0.9
    for _ in range(2):
        api.move_to_joints(away)

    home = api.go_home()  # 0.9 rad at 0.005 rad a step: two calls of 120 control steps underneath

    row = events(rig, "action_execution")[-1]
    assert home.ok and row["action"] == "go_home" and row["tracking"] == "followed" and row["tracked_paths"] == 2
    assert row["steps"] == 180


def test_a_monitors_cancellation_ends_a_followed_path_as_it_ended_every_action(tmp_path):
    monitor = Scripted(says(), says(), says(), says(), says("cancel"), says())
    rig = Rig(tmp_path, budget=400, monitors=[(valid_spec(), monitor)])
    rig.reset()
    api = rig.api()
    before = rig.adapter.lifecycle.sent_steps

    stopped = api.execute_trajectory(far(rig))

    row = events(rig, "action_execution")[0]
    assert stopped.ok is False and stopped.error.code is ErrorCode.CANCELLED and stopped.error.details["monitor_request"]["request"] == "cancel"
    assert (row["outcome"], row["action_completed"], row["tracking"]) == ("cancelled", False, "interrupted")
    assert row["steps"] == rig.adapter.lifecycle.sent_steps - before == 5
    assert stopped.diagnostics["tracking"]["outcome"] == "interrupted" and stopped.diagnostics["tracking"]["points_not_asked"] > 0


def test_the_end_of_the_episode_ends_a_followed_path_with_its_public_reason(tmp_path):
    rig = Rig(tmp_path, budget=12, settle=2)
    rig.reset()
    api = rig.api()

    stopped = api.execute_trajectory(far(rig))

    assert stopped.ok is False and stopped.truncated and stopped.error.details["reason"] == "step_budget"
    assert events(rig, "action_execution")[0]["outcome"] == "episode_ended"
    assert events(rig, "motion_tracking")[0]["outcome"] in ("interrupted", "episode_ended")


def test_a_checked_path_is_followed_too_and_the_two_things_are_told_apart(tmp_path):
    rig, api, _ = episode(tmp_path, path_from, budget=400, env_options={**LIKE_THE_ARM, "arm_held": (2 + 6, None)})
    plan = api.plan_motion(api.get_robot_state().end_effector_poses["primary"], carried=[{"shape": "sphere", "center": [0.6, 0.2, 0.2], "radius": 0.03}])
    assert plan.ok and plan.trajectory.collision_aware

    stopped = api.execute_trajectory(plan.trajectory)

    action = events(rig, "action_execution")[0]
    sent = events(rig, "motion_execution")[0]
    assert stopped.ok is False and stopped.error.details["reason"] == "tracking_stalled"
    assert action["checked_path"] is True and action["tracking"] == "stalled"  # checked against the scene, and not followed
    assert sent["collision_aware"] is True and sent["tracking"]["outcome"] == "stalled" and sent["waypoints_not_sent"] > 0
    again = api.execute_trajectory(plan.trajectory)  # what was left of a checked path is discarded, as before
    assert again.ok is False and again.error.details["trajectory"] == "already_sent"


def test_a_path_that_was_followed_closely_is_not_thereby_a_checked_one(tmp_path):
    rig, api, _ = episode(tmp_path, budget=400)

    done = api.execute_trajectory(far(rig))

    action = events(rig, "action_execution")[0]
    assert done.ok and action["tracking"] == "followed" and action["checked_path"] is False
    assert events(rig, "motion_execution")[0]["collision_aware"] is False


def test_the_start_of_the_episode_tells_how_paths_are_sent(tmp_path):
    for tracked in (True, False):
        rig = Rig(tmp_path / str(tracked), tracking=tracked)
        (tmp_path / str(tracked)).mkdir(exist_ok=True)
        rig.reset()
        if tracked:
            assert rig.recorder.resets[-1]["motion_tracking"] == {"followed_by_measurement": True, "pace_rad": 0.005}
        else:
            # Framework 0.36.0: an adapter that sends upstream's loops tells the reset row of framework 0.33.1.
            assert "motion_tracking" not in rig.recorder.resets[-1]


def test_the_tools_that_send_a_path_say_how_it_is_sent_and_what_tracking_is_not():
    for name in ("execute_trajectory", "move_to_pose", "move_to_joints", "go_home"):
        text = getattr(FridayApi, name).__doc__
        assert "followed by what the joints are measured to do" in text and "tracking_stalled" in text and "unfinished" in text
        assert "What tracking is not." in text and "can still run into a thing" in text
    assert "max_steps` is the most\ncontrol steps the call sends" in FridayApi.move_to_joints.__doc__
    assert "not the control steps it is sent in" in FridayApi.move_to_pose.__doc__
    for name in ("step", "open_gripper", "close_gripper", "set_gripper"):
        assert "What tracking is not." not in getattr(FridayApi, name).__doc__
