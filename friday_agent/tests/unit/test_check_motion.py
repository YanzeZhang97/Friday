"""``check_motion``: a path a program proposes is checked without a search and without a motion (framework 0.23.0).

The user's instruction of 2026-11-22 to Agent B (PROJECT.md D64): "It should let a skill submit a path from the
measured arm pose, with the carried object attached, and receive a result without executing the motion. Distinguish
a validated path, a rejected path, and an unanswered request. Version and test the interface separately, document it
for the actor, and expose it equally to both bundles."

Three layers are tested here without a service and without a GPU: the plain functions of the service's side
(:mod:`friday_agent.motion_check`), the client (:meth:`friday_agent.motion.MotionProvider.check_path`, the real one
on a stand-in session) and the tool a program is given (:meth:`friday_agent.api.FridayApi.check_motion`, on the
stand-in arm of the other tests). What the service itself answers on a GPU is the service's own self-test
(``python -m friday_agent.motion_service --selftest``). Nothing here is a robot task.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
import requests
from cap_harness.contracts import IKResult, Pose
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.providers.wire import decode_numpy, encode_numpy

from friday_agent import motion, motion_check
from friday_agent.api import CHECKED_PLANNER, CHECKED_STEP_RAD, MAX_CHECK_POINTS, MAX_CHECK_TARGETS, public_api_documentation, public_tool_specs
from friday_agent.evidence import _motion
from friday_agent.interface_fault import InterfaceFault, InterfaceFaultSpec
from friday_agent.isolation.planner import FRIDAY_TOOLS, SOLVER_TOOLS, Bounds, ToolGate, ToolRefused
from test_motion import BOTTLE, JOINTS, Response, Session, context, planned, provider, scene, state
from test_motion_api import episode, events, goal_of, path_from

REFUSED = {"detail": {"failure_kind": "path_scene_collision", "message": "point 7 of 12 is not free (path_scene_collision)", "points": 12, "infeasible_points": 5, "first_infeasible_point": 7}}


def free(points: int, *, turned: float = 0.4, hand=None) -> Response:
    """What the service answers for a free path of ``points`` points: where the hand is at the start and at each of them."""
    if hand is None:
        hand = np.stack([[0.5, 0.0, 0.30 - 0.002 * index] for index in range(points + 1)])
    return Response(200, {"status": "validated", "points": points, "hand_positions_base64": encode_numpy(np.asarray(hand, dtype=np.float32)), "max_orientation_deviation_deg": turned, "check_wall_s": 0.01})


def line(points: int = 12, delta: float = 0.004) -> np.ndarray:
    return np.stack([JOINTS + np.eye(7)[1] * delta * (index + 1) for index in range(points)])


def answering(rig):
    """A stand-in for the service: whatever path it is asked about is free."""

    class Free(Session):
        def request(self, method, url, json=None, timeout=None):
            self.asked.append({"method": method, "url": url, "json": json, "timeout": timeout})
            return free(len(json["path_joint_positions"]))

    return Free()


def checked_episode(tmp_path, *answers, **rig_options):
    """An episode whose planner answers ``answers`` in turn; with none, every path it is asked about is free."""
    rig, api, session = episode(tmp_path, *answers, **rig_options)
    if not answers:
        session = answering(rig)
        api._motion._http._inner.session = session  # the client's own transport, with the stand-in in place of its session
    return rig, api, session


def joints_of(api) -> np.ndarray:
    return np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64)


# ------------------------------------------------------------------------- the service's side, without a GPU
def test_the_points_of_a_path_are_the_arms_joints_finite_and_not_too_many():
    assert motion_check.points_of(line(3).tolist()).shape == (3, 7)
    for given, words in (([], "list of points"), ([[0.0, 0.1]], "7 joint positions"), ([[float("nan")] * 7], "finite"), ("a path", "list of points"), (np.zeros((motion_check.MAX_POINTS + 1, 7)).tolist(), "at most")):
        with pytest.raises(ValueError, match=words):
            motion_check.points_of(given)


def test_a_point_beyond_a_joint_limit_is_found_and_one_at_the_limit_is_not():
    lower, upper = np.full(7, -2.0), np.full(7, 2.0)
    points = np.zeros((4, 7))
    points[1, 3] = 2.0  # at the limit
    points[2, 3] = 2.3
    assert motion_check.beyond_limits(points, lower, upper) == 2
    assert motion_check.beyond_limits(points[:2], lower, upper) is None


def test_the_first_point_that_did_not_pass_is_told_and_none_when_all_passed():
    assert motion_check.first_infeasible([True, True, False, True, False]) == 2
    assert motion_check.first_infeasible([True] * 5) is None


def test_a_refusal_names_its_kind_first_and_says_whether_it_is_the_start_or_a_point_of_the_path():
    on_path = motion_check.refusal("scene_collision", 7, 12, 5)
    at_start = motion_check.refusal("self_collision", None, 12, 0)
    unnamed = motion_check.refusal(None, 3, 12, 1)
    limit = motion_check.refusal("path_joint_limit", 0, 12, 12)

    assert list(on_path)[0] == "failure_kind" and on_path["failure_kind"] == "path_scene_collision" and on_path["first_infeasible_point"] == 7 and on_path["points"] == 12
    assert at_start["failure_kind"] == "start_self_collision" and "first_infeasible_point" not in at_start
    assert unnamed["failure_kind"] == "path_infeasible" and limit["failure_kind"] == "path_joint_limit"
    assert all(len(json.dumps(body)) < 512 for body in (on_path, at_start, unnamed, limit))  # the client reads it whole


# ------------------------------------------------------------------------- the client
def test_a_check_sends_the_path_with_what_is_carried_and_no_target_and_tells_a_free_path_as_validated():
    session = Session(free(12))
    asking = provider(session)

    with asking.extended(carried=[BOTTLE]):
        told = asking.check_path(state(), line(12), scene=scene(), context=context())

    asked = session.asked[0]
    assert asked["url"].endswith("/friday/check") and len(session.asked) == 1
    sent = asked["json"]
    assert "target" not in sent and "hold_orientation" not in sent and "observed_joint_positions" not in sent
    assert np.allclose(sent["path_joint_positions"], line(12)) and np.allclose(sent["joint_positions"]["primary"], JOINTS)
    assert np.array(sent["attached_spheres_base"]).shape == (4, 4)
    assert told["status"] == "validated" and told["points"] == 12 and len(told["carried_spheres"]) == 4
    assert told["hand_travel_m"] == pytest.approx(0.024, abs=1e-4) and told["max_line_deviation_m"] == 0.0 and told["max_orientation_deviation_deg"] == 0.4


def test_a_point_that_is_not_free_is_a_refusal_with_its_kind_and_where_it_is():
    session = Session(Response(422, REFUSED))

    told = provider(session).check_path(state(), line(12), scene=scene(), context=context())

    assert (told["status"], told["kind"], told["first_infeasible_point"], told["infeasible_points"]) == ("refused", "path_scene_collision", 7, 5)


@pytest.mark.parametrize(
    "answer, kind",
    [
        (requests.Timeout("read timed out"), "timeout"),
        (requests.ConnectionError("connection refused"), "unavailable"),
        (Response(500, "Internal Server Error"), "service_error"),
        (Response(400, {"detail": {"failure_kind": "invalid_request", "message": "a path that is checked has at most 2000 points"}}), "invalid_request"),
        (Response(422, {"detail": [{"loc": ["body", "path_joint_positions"], "msg": "field required"}]}), "invalid_request"),
        (Response(200, {"status": "validated", "points": 3}), "invalid_plan"),  # an answer about another path
        (Response(200, {"joint_positions_base64": "x", "dt_s": 0.05}), "invalid_plan"),  # the answer of a plan
    ],
)
def test_an_unanswered_request_is_unknown_and_never_a_refusal(answer, kind):
    session = Session(answer)

    told = provider(session).check_path(state(), line(12), scene=scene(), context=context())

    assert told["status"] == "unknown" and told["kind"] == kind
    assert len(session.asked) == 1  # asked once: whether to ask again is the caller's


def test_a_check_leaves_out_what_is_taken_to_be_absent_and_says_how_many_points_that_were():
    standing = {**BOTTLE, "bottom": [0.60, 0.20, 0.005], "top": [0.60, 0.20, 0.20]}
    session = Session(free(12))
    asking = provider(session)

    with asking.extended(absent=[standing]):
        told = asking.check_path(state(), line(12), scene=scene(), context=context())

    kept = decode_numpy(session.asked[0]["json"]["scene_points_base64"])
    assert told["absent_points_removed"] == 1 and len(kept) == len(scene().point_cloud.points) - 1


def test_a_path_that_cannot_be_one_is_not_asked():
    session = Session()
    asking = provider(session)

    for path in (np.zeros((0, 7)), np.zeros((3, 6)), np.full((2, 7), np.nan), np.zeros((motion_check.MAX_POINTS + 1, 7)), "a path"):
        assert asking.check_path(state(), path, scene=scene(), context=context()) == {"status": "unknown", "kind": "invalid_request", "carried_spheres": [], "absent_points_removed": 0}
    assert asking.check_path(state(), line(3), scene=None, context=context())["kind"] == "invalid_request"
    assert asking.check_path(state(), line(3), scene=scene(), context=context(), pieces=[1])["kind"] == "invalid_request"  # the last piece ends at the last point
    assert session.asked == []


def test_the_hand_s_distance_from_a_straight_line_is_measured_piece_by_piece():
    straight = np.stack([[0.5, 0.0, 0.3 - 0.01 * index] for index in range(6)])
    bowed = straight.copy()
    bowed[3, 0] += 0.004
    corner = np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0], [0.2, 0.0, 0.0], [0.2, 0.1, 0.0], [0.2, 0.2, 0.0]])

    assert motion.line_deviation(straight, [4]) == pytest.approx(0.0, abs=1e-12)
    assert motion.line_deviation(bowed, [4]) == pytest.approx(0.004, abs=1e-6)
    assert motion.line_deviation(corner, [1, 3]) == pytest.approx(0.0, abs=1e-12)  # two straight pieces with a corner between them
    assert motion.line_deviation(corner, [3]) == pytest.approx(np.hypot(0.1, 0.1), abs=1e-9)  # the same points as one piece
    assert motion.line_deviation(np.zeros((3, 3)) + [0.0, 0.0, 0.01] * np.arange(3)[:, None] * 0, [1]) == 0.0


@pytest.mark.parametrize("mapping", [
    {"kind": "checking_planner_silent_while_carrying", "until": "end_of_skill", "wait_s": 0.5, "note": "for a test"},
    {"kind": "checking_planner_silent_once_carried_away", "until": "end_of_skill", "wait_s": 0.5, "away_m": 0.05, "note": "for a test"},
])
def test_the_faults_registered_so_far_silence_the_planners_search_and_leave_a_check_alone(mapping):
    slept: list[float] = []
    first_kind = mapping["kind"].endswith("while_carrying")  # silent from the first carried request: that plan is not sent
    session = Session(free(12), free(12)) if first_kind else Session(planned(), free(12), free(12))
    asking = provider(session)
    asking.fault = InterfaceFault(InterfaceFaultSpec.from_mapping(mapping), sleep=slept.append)
    asking.fault.note({"kind": "step_start", "index": 0, "skill": "relocate"})
    far = state()
    far = type(far)(**{**{name: getattr(far, name) for name in ("base_frame", "joint_positions", "joint_velocities", "joint_names", "gripper_positions", "embodiment")},
                       "end_effector_poses": {"primary": Pose(position=np.array([0.7, 0.3, 0.3]), quaternion_wxyz=np.array([0.0, 1.0, 0.0, 0.0]), frame="robot_base")}})

    with asking.extended(carried=[BOTTLE]):
        first = asking.plan_to_pose(state(), state().end_effector_poses["primary"], scene=scene(), context=context())  # the second kind: fixes the place, answered
        check_near = asking.check_path(state(), line(12), scene=scene(), context=context())
        silenced = asking.plan_to_pose(far, far.end_effector_poses["primary"], scene=scene(), context=context())
        check_far = asking.check_path(far, line(12), scene=scene(), context=context())

    told = asking.fault.told()
    assert silenced.diagnostics["motion"] == {"status": "unknown", "kind": "timeout", "carried_spheres": silenced.diagnostics["motion"]["carried_spheres"], "absent_points_removed": 0, "hold_orientation": False}
    assert check_near["status"] == "validated" and check_far["status"] == "validated"  # a check is another request: answered
    assert told["checks"] == 2 and told["silenced"] >= 1 and told["started"] is not None
    assert [asked["url"].rsplit("/", 1)[-1] for asked in session.asked].count("check") == 2
    if first_kind:
        assert first.diagnostics["motion"]["status"] == "unknown" and told["requests"] == 2 and told["silenced"] == 2
    else:
        assert first.ok and told["requests"] == 2 and told["silenced"] == 1


def test_a_summary_of_a_fault_without_a_check_is_what_it_was():
    fault = InterfaceFault(InterfaceFaultSpec.from_mapping({"kind": "checking_planner_silent_while_carrying", "until": "end_of_skill", "wait_s": 0.5, "note": "for a test"}), sleep=lambda seconds: None)
    fault.silent(carried=False)

    assert fault.told() == {"started": None, "ended": None, "requests": 1, "silenced": 0}


# ------------------------------------------------------------------------- the tool a program is given
def test_a_proposed_path_is_cut_into_the_steps_it_is_sent_in_and_every_one_of_them_is_checked(tmp_path):
    rig, api, session = checked_episode(tmp_path)
    start = joints_of(api)
    before = rig.adapter.lifecycle.sent_steps

    result = api.check_motion(start + np.eye(7)[1] * 0.05, carried=[BOTTLE])

    sent = session.asked[0]["json"]
    way = np.array(sent["path_joint_positions"])
    assert session.asked[0]["url"].endswith("/friday/check") and len(session.asked) == 1
    assert way.shape == (10, 7) and np.allclose(way[-1], start + np.eye(7)[1] * 0.05)
    assert np.abs(np.diff(np.vstack([start, way]), axis=0)).max() <= CHECKED_STEP_RAD + 1e-12
    assert np.allclose(sent["joint_positions"]["primary"], start) and np.array(sent["attached_spheres_base"]).shape == (4, 4)
    assert result.ok and result.trajectory.collision_aware is True and result.trajectory.planner == CHECKED_PLANNER
    assert np.array_equal(result.trajectory.joint_positions, way)  # what is checked is what is sent
    told = result.diagnostics["motion"]
    assert told["status"] == "validated" and told["waypoints"] == 10 and told["duration_s"] == round(10 * result.trajectory.dt_s, 3) and told["step_limit_rad"] == CHECKED_STEP_RAD
    assert {"hand_travel_m", "max_line_deviation_m", "max_orientation_deviation_deg", "carried_spheres"} <= set(told) and "points" not in told
    assert rig.adapter.lifecycle.sent_steps == before  # nothing moved
    rows = events(rig, "motion_check")
    assert len(rows) == 1 and rows[0]["status"] == "validated" and rows[0]["targets"] == 1 and rows[0]["carried"] == 1 and rows[0]["start"] == "measured"
    assert rows[0]["waypoints"] == 10 and len(rows[0]["trajectory_sha256"]) == 64 and rows[0]["planner"] == CHECKED_PLANNER
    assert events(rig, "motion_plan") == []  # a check is not a plan
    calls = events(rig, "provider_call")
    assert len(calls) == 1 and calls[0]["provider"] == "curobo" and calls[0]["method"] == "check_path"


def test_a_validated_path_is_sent_once_behind_the_gate_and_its_rows_say_who_chose_it(tmp_path):
    rig, api, _ = checked_episode(tmp_path)
    start = joints_of(api)
    checked = api.check_motion(start + np.eye(7)[1] * 0.03)
    before = rig.adapter.lifecycle.sent_steps

    done = api.execute_trajectory(checked.trajectory)
    again = api.execute_trajectory(checked.trajectory)

    assert done.ok and rig.adapter.lifecycle.sent_steps - before == len(checked.trajectory.joint_positions)
    assert again.ok is False and again.error.code is ErrorCode.INVALID_REQUEST and "check_motion" in again.error.message
    actions = events(rig, "action_execution")
    assert [(row["action"], row["checked_path"], row.get("checked_by"), row["outcome"]) for row in actions] == [
        ("execute_trajectory", True, "check_motion", "completed"),
        ("execute_trajectory", False, None, "failed"),
    ]
    sent = events(rig, "motion_execution")
    assert [(row["issued"], row["collision_aware"], row["planner"], row.get("checked_by"), row["outcome"]) for row in sent] == [
        (True, True, CHECKED_PLANNER, "check_motion", "completed"),
        (True, True, CHECKED_PLANNER, "check_motion", "refused_already_sent"),
    ]


def test_a_path_the_planner_chose_is_told_as_before_without_the_new_entry(tmp_path):
    rig, api, _ = episode(tmp_path, lambda rig: path_from(rig, waypoints=5))
    plan = api.plan_motion(goal_of(api), carried=[BOTTLE])

    assert api.execute_trajectory(plan.trajectory).ok

    assert all("checked_by" not in row for row in events(rig, "action_execution") + events(rig, "motion_execution"))
    assert events(rig, "motion_check") == []


def test_validated_refused_and_unanswered_reach_the_program_as_three_different_things(tmp_path):
    rig, api, session = checked_episode(tmp_path, free(10), Response(422, {"detail": {**REFUSED["detail"], "points": 10}}), requests.Timeout("read timed out"))
    target = joints_of(api) + np.eye(7)[1] * 0.05
    before = rig.adapter.lifecycle.sent_steps

    validated, refused, silent = (api.check_motion(target, carried=[BOTTLE]) for _ in range(3))

    assert (validated.ok, validated.diagnostics["motion"]["status"]) == (True, "validated") and validated.trajectory is not None
    told = refused.diagnostics["motion"]
    assert (refused.ok, told["status"], told["kind"], told["first_infeasible_point"], told["at_fraction"]) == (False, "refused", "path_scene_collision", 7, 0.8)
    assert refused.trajectory is None and refused.error.code is ErrorCode.PLANNING_FAILED
    assert (silent.ok, silent.diagnostics["motion"]["status"], silent.diagnostics["motion"]["kind"]) == (False, "unknown", "timeout")
    assert silent.trajectory is None and silent.error.code is ErrorCode.PROVIDER_UNAVAILABLE
    assert [row["status"] for row in events(rig, "motion_check")] == ["validated", "refused", "unknown"]
    assert events(rig, "motion_check")[1]["at_fraction"] == 0.8 and "trajectory_sha256" not in events(rig, "motion_check")[1]
    assert rig.adapter.lifecycle.sent_steps == before and len(session.asked) == 3
    assert "8118" not in str(refused.error.details) and "8118" not in str(silent.error.details)  # nothing of the host


def test_a_path_through_several_targets_is_one_check_and_its_pieces_are_told_to_the_client(tmp_path):
    rig, api, session = checked_episode(tmp_path)
    start = joints_of(api)
    via, end = start + np.eye(7)[1] * 0.02, start + np.eye(7)[1] * 0.02 + np.eye(7)[3] * 0.03

    result = api.check_motion([via, end])

    way = np.array(session.asked[0]["json"]["path_joint_positions"])
    assert len(session.asked) == 1 and way.shape == (10, 7) and np.allclose(way[3], via) and np.allclose(way[-1], end)
    assert result.ok and events(rig, "motion_check")[0]["targets"] == 2


def test_a_plain_list_of_seven_numbers_is_one_target_as_a_program_writes_it(tmp_path):
    rig, api, session = checked_episode(tmp_path)
    start = joints_of(api)
    end = start + np.eye(7)[1] * 0.02

    one = api.check_motion([float(value) for value in end])  # a program has no arrays: it writes a list of numbers
    two = api.check_motion([[float(value) for value in start + np.eye(7)[1] * 0.01], tuple(float(value) for value in end)])
    table = api.check_motion(np.stack([start + np.eye(7)[1] * 0.01, end]))

    assert one.ok and two.ok and table.ok
    assert [row["targets"] for row in events(rig, "motion_check")] == [1, 2, 2]
    assert all(np.allclose(np.array(asked["json"]["path_joint_positions"])[-1], end) for asked in session.asked)


class Ik:
    """In place of an inverse-kinematics provider: answers in turn."""

    def __init__(self, *answers) -> None:
        self.answers, self.seeds = list(answers), []

    def solve_ik(self, target_pose, robot_state, *, arm="primary"):
        self.seeds.append(np.array(robot_state.joint_positions[arm], dtype=np.float64))
        answer = self.answers.pop(0)
        if isinstance(answer, ApiError):
            return IKResult(ok=False, arm=arm, error=answer, embodiment=robot_state.embodiment)
        return IKResult(ok=True, joint_positions=np.asarray(answer, dtype=np.float64), arm=arm, embodiment=robot_state.embodiment)


def with_ik(tmp_path, *answers):
    rig, api, session = checked_episode(tmp_path)
    ik = Ik(*answers)
    api._ik_providers = {"pyroki": ik}
    return rig, api, session, ik


def test_a_pose_is_turned_into_joint_positions_from_where_its_piece_starts(tmp_path):
    rig, api, session, ik = with_ik(tmp_path)
    start = joints_of(api)
    first, second = start + np.eye(7)[1] * 0.02, start + np.eye(7)[1] * 0.04
    ik.answers = [first, second]
    pose = goal_of(api)

    result = api.check_motion([pose, pose])

    assert result.ok and np.allclose(ik.seeds[0], start) and np.allclose(ik.seeds[1], first)  # each piece from where the one before ended
    assert np.allclose(np.array(session.asked[0]["json"]["path_joint_positions"])[-1], second)


def test_a_pose_without_joint_positions_is_a_refusal_that_names_the_target_and_nothing_is_asked(tmp_path):
    rig, api, session, ik = with_ik(tmp_path)
    ik.answers = [joints_of(api) + np.eye(7)[1] * 0.02, ApiError(code=ErrorCode.IK_FAILED, message="no solution")]

    result = api.check_motion([goal_of(api), goal_of(api)])

    told = result.diagnostics["motion"]
    assert (result.ok, told["status"], told["kind"], told["at_target"]) == (False, "refused", "goal_ik", 1) and session.asked == []
    assert events(rig, "motion_check")[0]["at_target"] == 1


def test_inverse_kinematics_that_gives_no_answer_is_unknown_not_a_refusal(tmp_path):
    rig, api, session, ik = with_ik(tmp_path, ApiError(code=ErrorCode.PROVIDER_UNAVAILABLE, message="no answer"))

    result = api.check_motion(goal_of(api))

    assert result.diagnostics["motion"] == {"status": "unknown", "kind": "unavailable", "at_target": 0} and session.asked == []


def test_a_request_that_cannot_be_a_path_is_told_as_that_and_nothing_is_asked(tmp_path):
    rig, api, session = checked_episode(tmp_path)
    start = joints_of(api)

    cases = {
        "no target": api.check_motion([]),
        "too many targets": api.check_motion([start] * (MAX_CHECK_TARGETS + 1)),
        "a target of the wrong size": api.check_motion(np.zeros(6)),
        "a target that is not a number": api.check_motion([start, "there"]),
        "a target that is not finite": api.check_motion(start + np.inf),
        "a thing that is not of the form": api.check_motion(start + 0.01, carried=[{**BOTTLE, "radius": 2.0}]),
        "a path of too many control steps": api.check_motion([start + 2.8 * (-1) ** index * np.eye(7)[0] for index in range(MAX_CHECK_TARGETS)]),
    }

    for what, result in cases.items():
        assert result.ok is False and result.error.code is ErrorCode.INVALID_REQUEST, what
        assert result.diagnostics["motion"] == {"status": "unknown", "kind": "invalid_request"}, what
    assert session.asked == [] and len(events(rig, "motion_check")) == len(cases)
    assert MAX_CHECK_POINTS == motion_check.MAX_POINTS == motion.MAX_POINTS


def test_without_a_planner_that_checks_collisions_the_check_is_unknown_not_refused(tmp_path):
    rig, api, _ = episode(tmp_path, configured=False)

    result = api.check_motion(joints_of(api) + 0.01)

    assert result.ok is False and result.error.code is ErrorCode.UNSUPPORTED
    assert result.diagnostics["motion"] == {"status": "unknown", "kind": "not_configured"}
    assert events(rig, "motion_check")[0]["status"] == "unknown"


def test_the_tool_is_public_documented_and_counted_as_a_solver_call(tmp_path):
    rig, api, _ = episode(tmp_path, configured=False)
    specs = {spec.name: spec for spec in public_tool_specs(rig.adapter)}
    text = public_api_documentation(rig.adapter)

    assert FRIDAY_TOOLS[0] == "check_motion" and "check_motion" in SOLVER_TOOLS  # the first of Friday's own tools; the others came with framework 0.35.0
    assert specs["check_motion"].capability == "planning" and specs["check_motion"].layer == "shared_atomic"
    assert "## check_motion(" in text
    for words in ("`validated`", "`refused`", "`unknown`", "without moving", "This is not a refusal", "What a check is not", "first_infeasible_point"):
        assert words in specs["check_motion"].docstring, words
    assert "it is not the time the planner took to answer" in specs["plan_motion"].docstring  # what `duration_s` is
    gate = ToolGate(Bounds(max_solver_calls=2))
    gate.phase = "search"
    gate.before("check_motion")
    gate.before("plan_motion")
    with pytest.raises(ToolRefused, match="solver calls"):
        gate.before("check_motion")
    gate.phase = "execute"
    gate.before("check_motion")  # inside a skill's execution: counted, without a bound of its own
    assert gate.planning["solver"] == 2 and gate.execution["solver"] == 1


def test_the_compact_evidence_restates_the_checks_and_is_what_it_was_without_one():
    plan = {"event": "motion_plan", "step_index": 3, "status": "validated", "kind": None, "carried": 1, "absent": 0, "hold_orientation": True, "start": "measured", "waypoints": 40, "planned_waypoints": 12, "duration_s": 2.0}
    check = {"event": "motion_check", "step_index": 9, "status": "refused", "kind": "path_scene_collision", "targets": 1, "carried": 1, "absent": 0, "waypoints": 12, "first_infeasible_point": 7, "at_fraction": 0.6667}

    without = _motion({"planner": [], "motion": [plan]})
    with_one = _motion({"planner": [], "motion": [plan, check]})

    assert "checks" not in without and "checks_by_status" not in without
    assert with_one["checks"] == [{"at_step": 9, **{name: value for name, value in check.items() if name not in ("event", "step_index")}}]
    assert with_one["checks_by_status"] == {"refused": 1} and {name: value for name, value in with_one.items() if not name.startswith("checks")} == without
