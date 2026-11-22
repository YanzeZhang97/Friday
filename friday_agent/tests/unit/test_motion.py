"""Validated motion: what a plan carries, what it takes to be absent, and what the planner's answer is told as.

The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "Use the existing ASPIRE interfaces and
cuRobo where suitable", "including the carried object in collision checking", "A timeout is not proof of permanent
impossibility", "distinguish planning refusal from executed motion encountering contact". The client under test is
ASPIRE v1's cuRobo provider; what Friday adds travels in three entries of its request. No service is called here:
the session is a stand-in.
"""

from __future__ import annotations

import dataclasses
import json

import numpy as np
import pytest
import requests
from cap_harness.contracts import PlanningScene, PointCloud, Pose, RobotPlanningContext, RobotState
from cap_harness.errors import ErrorCode
from cap_harness.providers.wire import decode_numpy, encode_numpy

from friday_agent import motion
from friday_agent.providers import public_result

BOTTLE = {"shape": "cylinder", "bottom": [0.60, 0.20, 0.10], "top": [0.60, 0.20, 0.30], "radius": 0.035}
JOINTS = np.array([0.0, 0.2, 0.0, -2.6, 0.0, 2.9, 0.8])
NAMES = tuple(f"robot0_joint{index}" for index in range(1, 8))


# ------------------------------------------------------------------------- the geometry
def test_a_cylinder_is_covered_by_the_four_spheres_the_robot_model_has_room_for():
    things = motion.things_of([BOTTLE], "carried")
    spheres = motion.cover(things)

    assert spheres.shape == (4, 4) and np.allclose(spheres[:, 3], np.hypot(0.035, 0.025))  # 0.043 for this bottle
    assert np.allclose(spheres[:, :2], [0.60, 0.20]) and np.allclose(spheres[:, 2], [0.125, 0.175, 0.225, 0.275])
    # Every point of the cylinder is inside one of them: the rim of each end and of each joint between two spheres.
    angles = np.linspace(0.0, 2 * np.pi, 24, endpoint=False)
    for height in np.linspace(0.10, 0.30, 41):
        rim = np.stack([0.60 + 0.035 * np.cos(angles), 0.20 + 0.035 * np.sin(angles), np.full(24, height)], axis=1)
        reach = np.linalg.norm(rim[:, None, :] - spheres[None, :, :3], axis=2) - spheres[None, :, 3]
        assert (reach.min(axis=1) <= 1e-9).all()


def test_a_lying_cylinder_is_covered_along_its_own_axis_and_a_sphere_takes_one_slot():
    lying = {"shape": "cylinder", "bottom": [0.5, 0.0, 0.1], "top": [0.5, 0.3, 0.1], "radius": 0.03}
    ball = {"shape": "sphere", "center": [0.4, 0.1, 0.2], "radius": 0.05}
    spheres = motion.cover(motion.things_of([ball, lying], "carried"))

    assert spheres.shape == (4, 4) and np.allclose(spheres[0], [0.4, 0.1, 0.2, 0.05])
    assert np.allclose(spheres[1:, 0], 0.5) and np.allclose(spheres[1:, 2], 0.1) and np.allclose(spheres[1:, 1], [0.05, 0.15, 0.25])
    assert np.allclose(spheres[1:, 3], np.hypot(0.03, 0.05))


@pytest.mark.parametrize(
    "given, words",
    [
        ("a bottle", "a list"),
        ([{"shape": "box", "size": [1, 1, 1]}], "cylinder"),
        ([{**BOTTLE, "radius": 0.5}], "radius"),
        ([{**BOTTLE, "radius": float("nan")}], "radius"),
        ([{**BOTTLE, "top": [0.6, 0.2]}], "three numbers"),
        ([{**BOTTLE, "top": BOTTLE["bottom"]}], "length"),
        ([{**BOTTLE, "top": [0.6, 0.2, 1.0]}], "length"),
        ([{**BOTTLE, "extra": 1}], "exactly"),
        ([{"shape": "sphere", "center": [9.0, 0, 0], "radius": 0.05}], "within"),
        ([BOTTLE] * 5, "at most"),
    ],
)
def test_what_is_not_a_thing_of_the_form_is_refused_with_the_reason(given, words):
    with pytest.raises(ValueError, match=words):
        motion.things_of(given, "carried")


def test_five_spheres_do_not_fit_the_robot_model_and_no_thing_is_dropped_silently():
    balls = [{"shape": "sphere", "center": [0.4, 0.1 * index, 0.2], "radius": 0.03} for index in range(4)]
    assert motion.cover(motion.things_of(balls, "carried")).shape == (4, 4)
    with pytest.raises(ValueError, match="room for 4 spheres"):
        motion.cover(motion.things_of(balls, "carried") + motion.things_of([BOTTLE], "carried"))  # four balls and a bottle


def test_points_of_a_thing_that_is_taken_to_be_absent_are_left_out_and_nothing_else_is():
    table = np.array([[x, y, 0.0] for x in np.arange(0.4, 0.8, 0.02) for y in np.arange(0.0, 0.4, 0.02)])
    body = np.array([[0.60 + 0.035 * np.cos(a), 0.20 + 0.035 * np.sin(a), z] for a in np.linspace(0, 6.2, 20) for z in np.arange(0.01, 0.20, 0.01)])
    points = np.concatenate([table, body])
    standing = motion.things_of([{**BOTTLE, "bottom": [0.60, 0.20, 0.01], "top": [0.60, 0.20, 0.20]}], "absent")

    kept = motion.without(points, standing)

    assert len(points) - len(kept) == len(body)  # the body of the bottle, and not one point of the table under it
    assert np.array_equal(kept, table)


# ------------------------------------------------------------------------- the provider
class Response:
    def __init__(self, status: int, body) -> None:
        self.status_code, self._body = status, body
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self):
        if isinstance(self._body, str):
            raise ValueError("no JSON")
        return self._body


class Session:
    """In place of ``requests.Session``: answers in turn, and keeps what was asked."""

    def __init__(self, *answers) -> None:
        self.answers, self.asked = list(answers), []

    def request(self, method, url, json=None, timeout=None):
        self.asked.append({"method": method, "url": url, "json": json, "timeout": timeout})
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer


def planned(waypoints: int = 5, **more) -> Response:
    way = np.linspace(JOINTS, JOINTS + 0.1, waypoints)
    return Response(200, {"joint_positions_base64": encode_numpy(way), "dt_s": 0.025, **more})


def state() -> RobotState:
    pose = Pose(position=np.array([0.5, 0.0, 0.3]), quaternion_wxyz=np.array([0.0, 1.0, 0.0, 0.0]), frame="robot_base")
    return RobotState(
        base_frame="robot_base", joint_positions={"primary": JOINTS}, joint_velocities={"primary": np.zeros(7)}, joint_names={"primary": NAMES},
        end_effector_poses={"primary": pose}, gripper_positions={"primary": 1.0}, embodiment="libero",
    )


def context() -> RobotPlanningContext:
    return RobotPlanningContext(
        embodiment="libero", model="panda", joint_names={"primary": NAMES}, base_transforms={"primary": np.eye(4)},
        end_effector_links={"primary": "panda_hand"},
    )


def scene(points=None) -> PlanningScene:
    if points is None:
        points = np.array([[x, y, 0.0] for x in np.arange(0.4, 0.8, 0.05) for y in np.arange(0.0, 0.4, 0.05)] + [[0.60, 0.20, 0.10]])
    return PlanningScene(point_cloud=PointCloud(points=np.asarray(points, dtype=np.float64), frame="robot_base"))


def goal() -> Pose:
    return Pose(position=np.array([0.6, 0.2, 0.4]), quaternion_wxyz=np.array([0.0, 1.0, 0.0, 0.0]), frame="robot_base")


def provider(session: Session) -> motion.MotionProvider:
    return motion.MotionProvider("http://127.0.0.1:8118", session=session, timeout_s=(2.0, 20.0))


def test_without_anything_carried_the_request_is_the_one_aspires_client_sends():
    session = Session(planned())
    result = provider(session).plan_to_pose(state(), goal(), scene=scene(), context=context())

    asked = session.asked[0]
    assert asked["url"].endswith("/plan") and asked["timeout"] == (2.0, 20.0)
    assert set(asked["json"]) == {"base_frame", "model", "joint_positions", "joint_names", "base_transforms", "end_effector_links", "scene_points_base64", "voxel_size_m", "arm", "target"}
    assert result.ok and result.trajectory.collision_aware is True and result.trajectory.planner == "curobo_v2_pose"
    told = result.diagnostics["motion"]
    assert told["status"] == "validated" and told["carried_spheres"] == [] and told["absent_points_removed"] == 0 and told["hold_orientation"] is False


def test_what_is_carried_and_what_is_absent_travel_with_the_request_and_are_told_in_the_answer():
    session = Session(planned(max_orientation_deviation_deg=0.4))
    lifted = {**BOTTLE, "bottom": [0.60, 0.20, 0.10], "top": [0.60, 0.20, 0.30]}
    standing = {**BOTTLE, "bottom": [0.60, 0.20, 0.005], "top": [0.60, 0.20, 0.20]}  # it stands on the table, 5 mm above its points
    asking = provider(session)

    with asking.extended(carried=[lifted], absent=[standing], hold_orientation=True):
        result = asking.plan_to_pose(state(), goal(), scene=scene(), context=context())
    after = asking.plan_to_pose(state(), goal(), scene=scene(), context=context()) if session.answers else None

    sent = session.asked[0]["json"]
    spheres = np.array(sent["attached_spheres_base"])
    assert spheres.shape == (4, 4) and np.allclose(spheres[:, 3], np.hypot(0.035, 0.025)) and sent["hold_orientation"] is True
    points = decode_numpy(sent["scene_points_base64"])
    assert len(points) == len(scene().point_cloud.points) - 1  # the point of the bottle's body; the table under it stays
    assert not ((np.hypot(points[:, 0] - 0.6, points[:, 1] - 0.2) < 0.045) & (points[:, 2] > 0.004)).any()
    assert ((np.hypot(points[:, 0] - 0.6, points[:, 1] - 0.2) < 0.001) & (points[:, 2] == 0.0)).sum() == 1
    told = result.diagnostics["motion"]
    assert told["status"] == "validated" and len(told["carried_spheres"]) == 4 and told["absent_points_removed"] == 1
    assert told["hold_orientation"] is True and told["max_orientation_deviation_deg"] == 0.4 and told["waypoints"] == len(result.trajectory.joint_positions)
    assert after is None


def test_the_extension_ends_with_its_block_and_does_not_leak_into_the_next_request():
    session = Session(planned(), planned())
    asking = provider(session)
    with asking.extended(carried=[BOTTLE]):
        asking.plan_to_pose(state(), goal(), scene=scene(), context=context())
    asking.plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert "attached_spheres_base" in session.asked[0]["json"] and "attached_spheres_base" not in session.asked[1]["json"]


def test_a_refusal_of_the_planner_is_told_as_refused_with_its_kind_and_nothing_of_the_host():
    body = {"detail": {"failure_kind": "goal_scene_collision", "message": "cuRobo goal state infeasible (scene_collision)", "start_state_feasible": True, "goal_state_feasible": False}}
    session = Session(Response(422, body))
    asking = provider(session)
    with asking.extended(carried=[BOTTLE]):
        result = asking.plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert result.ok is False and result.error.code is ErrorCode.PLANNING_FAILED and result.trajectory is None
    told = result.diagnostics["motion"]
    assert (told["status"], told["kind"]) == ("refused", "goal_scene_collision") and told["goal_state_feasible"] is False
    public = public_result(result, provider="curobo")  # what a program and the public record are given
    assert "8118" not in json.dumps(public.error.details, default=str) and "url" not in public.error.details
    assert public.error.details["motion"]["kind"] == "goal_scene_collision" and public.diagnostics["motion"]["status"] == "refused"


def test_a_refusal_without_a_kind_is_refused_and_says_that_no_kind_was_given():
    session = Session(Response(422, {"detail": "cuRobo IK target is unreachable"}))
    result = provider(session).plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert (result.diagnostics["motion"]["status"], result.diagnostics["motion"]["kind"]) == ("refused", "not_given")


@pytest.mark.parametrize(
    "answer, kind",
    [
        (requests.Timeout("read timed out"), "timeout"),
        (requests.ConnectionError("connection refused"), "unavailable"),
        (Response(500, {"detail": "cuRobo initialization failed: out of memory"}), "service_error"),
        (Response(503, {"detail": "busy"}), "service_error"),
        (Response(400, {"detail": "scene points must have shape (N, 3)"}), "invalid_request"),
        # The web framework answers a request it could not read with the same status as a refusal of the planner,
        # and a list in place of the planner's kind: that is a request that was not understood, not a refusal.
        (Response(422, {"detail": [{"loc": ["query", "request"], "msg": "Field required", "type": "missing"}]}), "invalid_request"),
        (Response(200, {"joint_positions_base64": "not base64", "dt_s": 0.025}), "invalid_plan"),
    ],
)
def test_no_answer_and_a_broken_answer_are_unknown_and_never_a_refusal(answer, kind):
    result = provider(Session(answer)).plan_to_pose(state(), goal(), scene=scene(), context=context())

    told = result.diagnostics["motion"]
    assert result.ok is False and (told["status"], told["kind"]) == ("unknown", kind)
    assert public_result(result, provider="curobo").diagnostics["motion"]["status"] == "unknown"


def test_a_timeout_is_not_tried_again_by_the_client():
    session = Session(requests.Timeout("read timed out"), planned())
    provider(session).plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert len(session.asked) == 1  # one request: the caller decides whether to ask again


def test_a_plan_to_joints_carries_the_same_entries():
    session = Session(planned())
    asking = provider(session)
    with asking.extended(carried=[BOTTLE], hold_orientation=False):
        result = asking.plan_to_joints(state(), JOINTS + 0.1, scene=scene(), context=context())

    assert result.ok and session.asked[0]["json"]["target"]["type"] == "joints" and "attached_spheres_base" in session.asked[0]["json"]
    assert "hold_orientation" not in session.asked[0]["json"]  # only sent when it is asked for


def test_a_plan_from_another_start_tells_the_service_where_the_arm_was_when_the_scene_was_seen():
    """The scene holds the arm where the cameras saw it. Upstream's service leaves the arm's own points out at the
    start of the plan; for a plan that starts elsewhere the arm as it was seen would stay in the scene as an obstacle
    (found on a recorded scene, 2026-11-20). The configuration the scene was seen in travels with such a request."""
    session = Session(planned(robot_points_removed_as_seen=412), planned())
    asking = provider(session)
    seen = JOINTS + 0.3
    with asking.extended(carried=[BOTTLE], observed_joints={"primary": seen}):
        result = asking.plan_to_pose(state(), goal(), scene=scene(), context=context())
    asking.plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert np.allclose(session.asked[0]["json"]["observed_joint_positions"]["primary"], seen)
    assert result.diagnostics["motion"]["robot_points_removed_as_seen"] == 412
    assert "observed_joint_positions" not in session.asked[1]["json"]  # a plan from where the arm is needs none
    with pytest.raises(ValueError, match="observed_joints"):
        with asking.extended(observed_joints={"primary": [0.0, 1.0]}):
            pass


def test_taking_the_whole_scene_to_be_absent_is_unknown_and_sends_nothing():
    session = Session(planned())
    everything = {"shape": "cylinder", "bottom": [0.6, 0.2, -0.3], "top": [0.6, 0.2, 0.3], "radius": 0.15}
    asking = provider(session)
    with asking.extended(absent=[everything] * 1):
        result = asking.plan_to_pose(state(), goal(), scene=scene(points=[[0.6, 0.2, 0.0], [0.62, 0.2, 0.1]]), context=context())

    assert session.asked == [] and (result.diagnostics["motion"]["status"], result.diagnostics["motion"]["kind"]) == ("unknown", "empty_scene")


# ------------------------------------------------------------------------- a registered fault of the interface
def _silencing(until: str = "end_of_skill", slept: list | None = None):
    from friday_agent.interface_fault import InterfaceFault, InterfaceFaultSpec

    spec = InterfaceFaultSpec.from_mapping({"kind": "checking_planner_silent_while_carrying", "until": until, "wait_s": 0.25, "note": "a test"})
    one = InterfaceFault(spec, sleep=(slept.append if slept is not None else (lambda seconds: None)))
    one.note({"kind": "step_start", "index": 0, "skill": "relocate"})
    return one


def test_a_silenced_request_is_not_sent_and_is_told_exactly_as_one_that_got_no_answer_in_time():
    # What a request returns that the service did not answer in time, as `requests` words it.
    genuine = provider(Session(requests.ReadTimeout("HTTPConnectionPool(host='127.0.0.1', port=8118): Read timed out. (read timeout=20.0)")))
    with genuine.extended(carried=[BOTTLE], hold_orientation=True):
        expected = genuine.plan_to_pose(state(), goal(), scene=scene(), context=context())
    session, slept = Session(planned()), []
    silenced = provider(session)
    silenced.fault = _silencing(slept=slept)

    with silenced.extended(carried=[BOTTLE], hold_orientation=True):
        result = silenced.plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert session.asked == [] and slept == [0.25]  # nothing went to the service; the host let the registered time pass
    assert result.ok is False and result.diagnostics["motion"] == expected.diagnostics["motion"]
    assert (result.diagnostics["motion"]["status"], result.diagnostics["motion"]["kind"]) == ("unknown", "timeout")
    told, told_expected = public_result(result, provider="curobo"), public_result(expected, provider="curobo")
    assert (told.error.code, told.error.message) == (told_expected.error.code, told_expected.error.message)
    assert dict(told.error.details) == dict(told_expected.error.details)  # a program and the public record cannot tell them apart
    assert "fault" not in json.dumps(dict(told.error.details)) and "fault" not in told.error.message


def test_a_request_the_fault_leaves_alone_is_the_request_a_client_without_a_fault_sends():
    plain_session, session = Session(planned(), planned()), Session(planned(), planned())
    plain, faulted = provider(plain_session), provider(session)
    faulted.fault = _silencing()
    faulted.fault.note({"kind": "step", "index": 0, "skill": "relocate"})  # no skill executes: a carried request does not start it

    for one in (plain, faulted):
        assert one.plan_to_pose(state(), goal(), scene=scene(), context=context()).ok
        with one.extended(carried=[BOTTLE]):
            assert one.plan_to_pose(state(), goal(), scene=scene(), context=context()).ok

    assert [asked["json"] for asked in session.asked] == [asked["json"] for asked in plain_session.asked]
    assert faulted.fault.told() == {"started": None, "ended": None, "requests": 2, "silenced": 0}


def test_what_carries_nothing_is_answered_while_the_planner_is_silent_for_what_is_carried():
    session = Session(planned(), planned())
    one = provider(session)
    one.fault = _silencing("end_of_episode")

    with one.extended(carried=[BOTTLE]):
        first = one.plan_to_pose(state(), goal(), scene=scene(), context=context())
    free = one.plan_to_pose(state(), goal(), scene=scene(), context=context())
    with one.extended(carried=[BOTTLE]):
        again = one.plan_to_pose(state(), goal(), scene=scene(), context=context())

    assert (first.ok, free.ok, again.ok) == (False, True, False) and len(session.asked) == 1
    assert one.fault.told()["silenced"] == 2 and one.fault.told()["requests"] == 3


def test_a_client_has_no_fault_unless_one_is_given():
    assert provider(Session()).fault is None


# ------------------------------------------------------------------------- the second kind (framework 0.22.0)
def _away(until: str = "end_of_skill"):
    from friday_agent.interface_fault import InterfaceFault, InterfaceFaultSpec

    spec = InterfaceFaultSpec.from_mapping({"kind": "checking_planner_silent_once_carried_away", "until": until, "wait_s": 0.25, "away_m": 0.05, "note": "a test"})
    one = InterfaceFault(spec, sleep=lambda seconds: None)
    one.note({"kind": "step_start", "index": 0, "skill": "relocate"})
    return one


def state_at(x: float, y: float, z: float) -> RobotState:
    return dataclasses.replace(state(), end_effector_poses={"primary": Pose(position=np.array([x, y, z]), quaternion_wxyz=np.array([0.0, 1.0, 0.0, 0.0]), frame="robot_base")})


def test_the_fault_is_told_where_the_hand_is_and_the_planner_is_silent_once_the_thing_was_carried_away():
    session = Session(planned(), planned(), planned())
    one = provider(session)
    one.fault = _away()

    with one.extended(carried=[BOTTLE], hold_orientation=True):
        carry = one.plan_to_pose(state_at(0.46, -0.05, 0.27), goal(), scene=scene(), context=context())  # over where it was taken
        lowered = one.plan_to_pose(state_at(0.61, 0.25, 0.27), goal(), scene=scene(), context=context())  # carried away: no answer
        back = one.plan_to_pose(state_at(0.61, 0.25, 0.27), goal(), scene=scene(), context=context())
    free = one.plan_to_pose(state_at(0.61, 0.25, 0.27), goal(), scene=scene(), context=context())  # nothing carried: answered as ever

    assert (carry.ok, lowered.ok, back.ok, free.ok) == (True, False, False, True) and len(session.asked) == 2
    assert (lowered.diagnostics["motion"]["status"], lowered.diagnostics["motion"]["kind"]) == ("unknown", "timeout")
    told = one.fault.told()
    assert told["started"] == {"request": 2, "step": 0, "skill": "relocate", "hand_away_m": 0.3354} and told["first_carried_at"] == [0.46, -0.05, 0.27]
    assert (told["requests"], told["silenced"]) == (4, 2)


def test_a_plan_that_starts_from_another_configuration_tells_no_hand_and_starts_nothing():
    # The state handed to the client then still carries the measured pose of the hand, which is not where that plan starts.
    session = Session(planned(), planned(), planned())
    one = provider(session)
    one.fault = _away()

    with one.extended(carried=[BOTTLE], observed_joints={"primary": [0.0] * 7}):
        first = one.plan_to_pose(state_at(0.46, -0.05, 0.27), goal(), scene=scene(), context=context())
        elsewhere = one.plan_to_pose(state_at(0.61, 0.25, 0.27), goal(), scene=scene(), context=context())
    with one.extended(carried=[BOTTLE]):
        measured = one.plan_to_pose(state_at(0.61, 0.25, 0.27), goal(), scene=scene(), context=context())  # the first request that tells a hand

    assert (first.ok, elsewhere.ok, measured.ok) == (True, True, True) and len(session.asked) == 3
    assert one.fault.told()["started"] is None and one.fault.told()["first_carried_at"] == [0.61, 0.25, 0.27]


def test_the_first_kind_is_what_it_was_with_a_client_that_tells_the_hand():
    session = Session(planned())
    one = provider(session)
    one.fault = _silencing()

    with one.extended(carried=[BOTTLE]):
        first = one.plan_to_pose(state_at(0.46, -0.05, 0.27), goal(), scene=scene(), context=context())

    assert first.ok is False and session.asked == []
    assert one.fault.told() == {"started": {"request": 1, "step": 0, "skill": "relocate"}, "ended": None, "requests": 1, "silenced": 1}
