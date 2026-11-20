"""``plan_motion`` and ``execute_trajectory`` of an episode with a planner that checks collisions.

The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "All trajectories must retain Friday's step
gate, monitoring, cancellation ... Cancellation must discard the remaining motion; do not silently resend it or fall
back to unchecked interpolation." The planner's client is the real one on a stand-in session; the environment is the
stand-in arm of the other tests. Nothing here is a robot task.
"""

from __future__ import annotations

import numpy as np
from cap_harness.contracts import MotionStrategy
from cap_harness.errors import ErrorCode
from cap_harness.providers.wire import encode_numpy

from friday_agent import motion
from friday_agent.api import CHECKED_STEP_RAD, paced, public_api_documentation, public_tool_specs
from friday_agent.providers import RecordedProvider
from support import Rig, Scripted, says, trajectory, valid_spec
from test_motion import Response, Session

BOTTLE = {"shape": "cylinder", "bottom": [0.60, 0.20, 0.10], "top": [0.60, 0.20, 0.30], "radius": 0.035}
CHECKED = MotionStrategy(pose_planner="curobo-integrated")


def path_from(rig: Rig, waypoints: int = 6, delta: float = 0.012, **more) -> Response:
    """What the service answers: a path from where the arm is, ``delta`` rad to a waypoint on the first joint."""
    start = np.array(rig.adapter.get_robot_state().joint_positions["primary"], dtype=np.float64)
    way = np.stack([start + np.eye(len(start))[0] * delta * index for index in range(waypoints + 1)])
    # 0.05 s between waypoints and no dilation: the client resamples to the control period and returns these very waypoints.
    return Response(200, {"joint_positions_base64": encode_numpy(way), "dt_s": 0.05, **more})


def episode(tmp_path, *answers, monitors=(), configured: bool = True, **rig_options):
    rig = Rig(tmp_path, monitors=monitors, **rig_options)
    rig.reset()
    session = Session(*[answer(rig) if callable(answer) else answer for answer in answers])
    options = {}
    if configured:
        planner = motion.MotionProvider("http://127.0.0.1:8118", session=session, timeout_s=(2.0, 20.0), time_dilation=1.0)
        recorded = RecordedProvider(planner, "curobo", lambda fields: rig.adapter.record_event("provider_call", fields))
        options = {"trajectory_planning_providers": {"curobo": recorded}, "integrated_pose_planning_providers": {"curobo-integrated": recorded}, "motion_provider": planner}
    return rig, rig.api(**options), session


def events(rig: Rig, name: str) -> list[dict]:
    return [row for row in rig.recorder.events if row["event"] == name]


def goal_of(api):
    return api.get_robot_state().end_effector_poses["primary"]


# ------------------------------------------------------------------------- asking for a plan
def test_a_plan_that_names_what_it_carries_is_asked_of_the_planner_that_checks_collisions(tmp_path):
    rig, api, session = episode(tmp_path, lambda rig: path_from(rig, max_orientation_deviation_deg=0.3))

    result = api.plan_motion(goal_of(api), carried=[BOTTLE], absent=[{**BOTTLE, "bottom": [0.6, 0.2, 0.0], "top": [0.6, 0.2, 0.2]}], hold_orientation=True)

    sent = session.asked[0]["json"]
    assert np.array(sent["attached_spheres_base"]).shape == (4, 4) and sent["hold_orientation"] is True and sent["target"]["type"] == "pose"
    assert result.ok and result.trajectory.collision_aware is True
    told = result.diagnostics["motion"]
    assert told["status"] == "validated" and len(told["carried_spheres"]) == 4 and told["max_orientation_deviation_deg"] == 0.3
    plans = events(rig, "motion_plan")
    assert len(plans) == 1 and plans[0]["status"] == "validated" and plans[0]["collision_aware"] is True
    assert plans[0]["waypoints"] == len(result.trajectory.joint_positions) and len(plans[0]["trajectory_sha256"]) == 64
    assert plans[0]["carried"] == 1 and plans[0]["absent"] == 1 and plans[0]["hold_orientation"] is True
    assert len(events(rig, "provider_call")) == 1 and events(rig, "provider_call")[0]["provider"] == "curobo"


def test_a_plan_from_start_joints_sends_the_measured_configuration_with_it(tmp_path):
    rig, api, session = episode(tmp_path, path_from, path_from)
    measured = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64)

    api.plan_motion(goal_of(api), measured + 0.2, carried=[BOTTLE])
    api.plan_motion(goal_of(api), carried=[BOTTLE])

    assert np.allclose(session.asked[0]["json"]["observed_joint_positions"]["primary"], measured)
    assert np.allclose(session.asked[0]["json"]["joint_positions"]["primary"], measured + 0.2)
    assert "observed_joint_positions" not in session.asked[1]["json"]
    assert [row["start"] for row in events(rig, "motion_plan")] == ["given", "measured"]


def test_a_strategy_that_checks_nothing_cannot_carry_and_nothing_is_asked(tmp_path):
    rig, api, session = episode(tmp_path, path_from)

    for strategy in (MotionStrategy(), MotionStrategy(ik_solver="pyroki", trajectory_planner="interpolation")):
        result = api.plan_motion(goal_of(api), strategy=strategy, carried=[BOTTLE])
        assert result.ok is False and result.error.code is ErrorCode.INVALID_REQUEST and "checks collisions" in result.error.message
        assert result.diagnostics["motion"] == {"status": "unknown", "kind": "invalid_request"}
    assert session.asked == []


def test_a_thing_that_is_not_of_the_form_is_told_with_the_reason_and_nothing_is_asked(tmp_path):
    rig, api, session = episode(tmp_path, path_from)

    result = api.plan_motion(goal_of(api), carried=[{**BOTTLE, "radius": 2.0}])

    assert result.ok is False and result.error.code is ErrorCode.INVALID_REQUEST and "radius" in result.error.message
    assert result.diagnostics["motion"] == {"status": "unknown", "kind": "invalid_request"} and session.asked == []
    assert events(rig, "motion_plan")[0]["status"] == "unknown"


def test_without_a_planner_that_checks_collisions_the_request_is_unknown_not_refused(tmp_path):
    rig, api, _ = episode(tmp_path, configured=False)

    result = api.plan_motion(goal_of(api), carried=[BOTTLE])

    assert result.ok is False and result.error.code is ErrorCode.UNSUPPORTED
    assert result.diagnostics["motion"] == {"status": "unknown", "kind": "not_configured"}


def test_a_refusal_and_a_timeout_reach_the_program_as_two_different_things(tmp_path):
    import requests

    refusal = Response(422, {"detail": {"failure_kind": "goal_scene_collision", "message": "cuRobo goal state infeasible (scene_collision)"}})
    rig, api, _ = episode(tmp_path, refusal, requests.Timeout("read timed out"))
    before = rig.adapter.lifecycle.sent_steps

    refused = api.plan_motion(goal_of(api), carried=[BOTTLE])
    silent = api.plan_motion(goal_of(api), carried=[BOTTLE])

    assert (refused.ok, refused.diagnostics["motion"]["status"], refused.diagnostics["motion"]["kind"]) == (False, "refused", "goal_scene_collision")
    assert (silent.ok, silent.diagnostics["motion"]["status"], silent.diagnostics["motion"]["kind"]) == (False, "unknown", "timeout")
    assert [row["status"] for row in events(rig, "motion_plan")] == ["refused", "unknown"]
    assert rig.adapter.lifecycle.sent_steps == before  # neither sent a control step
    # Nothing of the host reaches the program: the address of the service is in neither answer.
    assert "8118" not in str(refused.error.details) and "8118" not in str(silent.error.details)


def test_a_plan_that_names_nothing_is_upstreams_plan_unchanged(tmp_path):
    rig, api, session = episode(tmp_path, path_from)
    start = np.array(api.get_robot_state().joint_positions["primary"])

    result = api.plan_motion(start + 0.05)  # a joint goal by upstream's interpolation, as before

    assert result.ok and result.trajectory.collision_aware is False and "motion" not in result.diagnostics
    assert session.asked == [] and events(rig, "motion_plan") == []


def test_a_checked_plan_without_anything_carried_is_told_too(tmp_path):
    rig, api, session = episode(tmp_path, path_from)

    result = api.plan_motion(goal_of(api), strategy=CHECKED)

    assert result.ok and result.diagnostics["motion"]["status"] == "validated" and "attached_spheres_base" not in session.asked[0]["json"]
    assert events(rig, "motion_plan")[0]["carried"] == 0


# ------------------------------------------------------------------------- the pace of a checked path
# Round 14, found on the first readiness run (2026-11-20): upstream sends one waypoint of a planner's path per control
# step and waits at the last one. The arm of this benchmark turns a joint by about 0.008 rad in a step, and the
# planner's waypoints were up to 0.03 rad apart: the arm reached the end of each validated path and was, on the way, up
# to 0.15 rad away from it. A path that was checked is sent at the pace the arm can follow.
def test_paced_points_lie_on_the_planned_path_and_no_joint_is_asked_more_than_the_limit_in_a_step():
    rng = np.random.default_rng(3)
    start = rng.normal(size=7)
    way = start + np.cumsum(rng.normal(scale=0.02, size=(12, 7)), axis=0)

    points, source = paced(way, start, 0.006)

    path = np.vstack([start, way])
    assert np.abs(np.diff(np.vstack([start, points]), axis=0)).max() <= 0.006 + 1e-12
    assert np.array_equal(points[-1], way[-1]) and len(points) == len(source)
    assert list(source) == sorted(source) and set(source) == set(range(len(way)))  # every segment of the plan, in order
    for point, index in zip(points, source):  # each point is on the straight piece of the plan that ends in waypoint `index`
        a, b = path[index], path[index + 1]
        t = float(np.dot(point - a, b - a) / np.dot(b - a, b - a))
        assert -1e-9 <= t <= 1 + 1e-9 and np.abs(a + t * (b - a) - point).max() < 1e-12
    for index, waypoint in enumerate(way):  # and every waypoint of the plan is one of the points
        assert np.abs(points[np.asarray(source) == index] - waypoint).max(axis=1).min() < 1e-12


def test_paced_leaves_a_path_that_is_slow_enough_as_it_is_and_never_returns_nothing():
    start = np.zeros(7)
    slow = np.stack([start + 0.004 * (k + 1) for k in range(5)])

    points, source = paced(slow, start, 0.006)
    same, _ = paced(np.stack([start, start]), start, 0.006)

    assert np.array_equal(points, slow) and list(source) == [0, 1, 2, 3, 4]
    assert same.shape == (1, 7) and np.array_equal(same[0], start)  # a plan to where the arm is: one waypoint, not none


def test_a_checked_plan_comes_back_at_the_pace_the_arm_can_follow(tmp_path):
    rig, api, _ = episode(tmp_path, lambda rig: path_from(rig, waypoints=5, delta=0.03))
    start = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64)

    plan = api.plan_motion(goal_of(api), carried=[BOTTLE])

    sent = np.asarray(plan.trajectory.joint_positions)
    assert np.abs(np.diff(np.vstack([start, sent]), axis=0)).max() <= CHECKED_STEP_RAD + 1e-12
    for index in range(1, 6):  # every waypoint the planner returned is among what is sent
        assert np.abs(sent - (start + np.eye(len(start))[0] * 0.03 * index)).max(axis=1).min() < 1e-12
    assert len(sent) == 30 and len(plan.trajectory.gripper_positions) == 30  # five pieces of 0.03 rad at 0.005 rad a step
    told = plan.diagnostics["motion"]
    assert (told["status"], told["planned_waypoints"], told["waypoints"], told["step_limit_rad"]) == ("validated", 6, 30, CHECKED_STEP_RAD)
    assert told["duration_s"] == round(30 * plan.trajectory.dt_s, 3)
    row = events(rig, "motion_plan")[0]
    assert (row["waypoints"], row["planned_waypoints"], row["step_limit_rad"]) == (30, 6, CHECKED_STEP_RAD)


def test_a_plan_from_start_joints_is_paced_from_that_start_and_not_from_where_the_arm_is(tmp_path):
    # Found by the offline check before any corrected run (2026-11-20): upstream binds a trajectory to the measured
    # state also when the plan was asked from `start_joints`; pacing from that state put a long straight piece from
    # where the arm is to the plan's own start in front of every validated carry.
    rig = Rig(tmp_path)
    rig.reset()
    measured = np.array(rig.adapter.get_robot_state().joint_positions["primary"], dtype=np.float64)
    elsewhere = measured + 0.2
    way = np.stack([elsewhere + np.eye(len(measured))[0] * 0.03 * index for index in range(6)])
    session = Session(Response(200, {"joint_positions_base64": encode_numpy(way), "dt_s": 0.05}))
    planner = motion.MotionProvider("http://127.0.0.1:8118", session=session, timeout_s=(2.0, 20.0), time_dilation=1.0)
    recorded = RecordedProvider(planner, "curobo", lambda fields: rig.adapter.record_event("provider_call", fields))
    api = rig.api(trajectory_planning_providers={"curobo": recorded}, integrated_pose_planning_providers={"curobo-integrated": recorded}, motion_provider=planner)

    plan = api.plan_motion(goal_of(api), elsewhere, carried=[BOTTLE])

    sent = np.asarray(plan.trajectory.joint_positions)
    assert plan.ok and len(sent) == 30  # five pieces of 0.03 rad; nothing from where the arm is to the plan's start
    assert np.abs(sent[0] - elsewhere).max() <= CHECKED_STEP_RAD + 1e-12 and np.array_equal(sent[-1], way[-1])
    assert plan.diagnostics["motion"]["planned_waypoints"] == 6 and plan.diagnostics["motion"]["waypoints"] == 30


def test_the_paced_path_is_the_one_that_was_issued_and_is_sent_once(tmp_path):
    rig, api, _ = episode(tmp_path, lambda rig: path_from(rig, waypoints=5, delta=0.03))
    plan = api.plan_motion(goal_of(api), carried=[BOTTLE])
    before = rig.adapter.lifecycle.sent_steps

    done = api.execute_trajectory(plan.trajectory)
    again = api.execute_trajectory(plan.trajectory)

    sent = rig.adapter.lifecycle.sent_steps - before
    assert done.ok and len(plan.trajectory.joint_positions) == 30 <= sent == done.steps_executed  # upstream may wait a step at the end
    assert again.ok is False and again.error.code is ErrorCode.INVALID_REQUEST and rig.adapter.lifecycle.sent_steps - before == sent
    rows = events(rig, "motion_execution")
    assert [(row["issued"], row["outcome"], row["steps"], row["waypoints"]) for row in rows] == [(True, "completed", sent, 30), (True, "refused_already_sent", 0, 30)]
    assert rows[0]["trajectory_sha256"] == events(rig, "motion_plan")[0]["trajectory_sha256"] and rows[0]["waypoints_not_sent"] == 0


# ------------------------------------------------------------------------- sending a plan
def test_a_checked_plan_is_sent_through_the_gate_step_by_step_and_only_once(tmp_path):
    rig, api, _ = episode(tmp_path, lambda rig: path_from(rig, waypoints=5))
    plan = api.plan_motion(goal_of(api), carried=[BOTTLE])
    before = rig.adapter.lifecycle.sent_steps

    done = api.execute_trajectory(plan.trajectory)
    again = api.execute_trajectory(plan.trajectory)

    assert done.ok and done.steps_executed == len(plan.trajectory.joint_positions) == rig.adapter.lifecycle.sent_steps - before
    assert again.ok is False and again.steps_executed == 0 and again.error.code is ErrorCode.INVALID_REQUEST and "once" in again.error.message
    assert rig.adapter.lifecycle.sent_steps - before == done.steps_executed  # the second call sent nothing
    sent = events(rig, "motion_execution")
    assert [(row["issued"], row["collision_aware"], row["outcome"], row["steps"]) for row in sent] == [(True, True, "completed", done.steps_executed), (True, True, "refused_already_sent", 0)]
    assert sent[0]["trajectory_sha256"] == events(rig, "motion_plan")[0]["trajectory_sha256"]


def test_a_cancelled_plan_is_discarded_and_what_was_left_of_it_cannot_be_sent(tmp_path):
    # The monitor objects on the third step of the trajectory (two settle steps of the reset come first).
    monitor = Scripted(says(), says(), says(), says(), says("cancel"), says())
    rig, api, _ = episode(tmp_path, lambda rig: path_from(rig, waypoints=8), monitors=[(valid_spec(), monitor)])
    plan = api.plan_motion(goal_of(api), carried=[BOTTLE])
    before = rig.adapter.lifecycle.sent_steps

    stopped = api.execute_trajectory(plan.trajectory)
    again = api.execute_trajectory(plan.trajectory)

    sent = rig.adapter.lifecycle.sent_steps - before
    assert stopped.ok is False and stopped.error.code is ErrorCode.CANCELLED and 0 < sent < len(plan.trajectory.joint_positions)
    assert again.ok is False and again.steps_executed == 0 and rig.adapter.lifecycle.sent_steps - before == sent
    rows = events(rig, "motion_execution")
    assert [(row["outcome"], row["steps"]) for row in rows] == [("cancelled", sent), ("refused_already_sent", 0)]
    assert rows[0]["waypoints"] == len(plan.trajectory.joint_positions) and rows[0]["waypoints_not_sent"] == len(plan.trajectory.joint_positions) - sent


def test_a_trajectory_the_program_built_itself_is_sent_as_before_and_told_as_not_issued(tmp_path):
    rig, api, _ = episode(tmp_path, path_from)
    own = trajectory(rig.adapter, steps=3)

    done = api.execute_trajectory(own)
    second = api.execute_trajectory(trajectory(rig.adapter, steps=2))

    assert done.ok and second.ok
    assert [(row["issued"], row["collision_aware"], row["outcome"]) for row in events(rig, "motion_execution")] == [(False, False, "completed")] * 2


def test_an_episode_without_the_planner_writes_no_row_about_motion(tmp_path):
    rig, api, _ = episode(tmp_path, configured=False)

    assert api.execute_trajectory(trajectory(rig.adapter, steps=3)).ok
    assert events(rig, "motion_execution") == [] and events(rig, "motion_plan") == []


# ------------------------------------------------------------------------- what a program is told
def test_the_documentation_of_the_two_tools_says_what_a_validation_is_and_is_not(tmp_path):
    rig = Rig(tmp_path)
    by_name = {spec.name: spec for spec in public_tool_specs(rig.adapter)}
    signature = by_name["plan_motion"].documented_signature
    text = by_name["plan_motion"].docstring

    assert all(word in signature for word in ("carried", "absent", "hold_orientation"))
    for words in ("`validated`", "`refused`", "`unknown`", "not a refusal", "at most once", "what the cameras show", "how firmly"):
        assert words in text, words
    assert "at most once" in by_name["execute_trajectory"].docstring
    assert "## plan_motion(" in public_api_documentation(rig.adapter)
