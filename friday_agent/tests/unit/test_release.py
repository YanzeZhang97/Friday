"""The check of a release, from what cameras show and the planner's description of the arm (framework 0.35.0).

The user's instruction of 2026-11-30 (PROJECT.md D86): "Give a skill a way to check a candidate placement through the
held-object descent, the change in finger opening, and the empty-hand withdrawal. The check should distinguish intended
contact between the object and its support from unintended contact between the hand and surrounding geometry. ...
Return `unknown` when those inputs are insufficient."

The scenes are made up here: a flat surface, a low wall beside the place, two cameras whose depth images are drawn from
those surfaces. The hand comes straight down with a small upright cylinder between its fingers. Nothing is a robot task,
and no service or simulator is used.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pytest
import yaml

from friday_agent import panda_model, release
from friday_agent.motion import things_of

PANDA = release.Panda()
SURFACE_Z = 0.10
DOWN = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, -1.0]])  # the hand's axes as columns: it opens along x, and points down
SEED = np.array([0.0, 0.2, 0.0, -2.2, 0.0, 2.4, 0.785])
SITE = 0.0965  # from the frame of the hand to the point between the fingertips, along the hand


# ----------------------------------------------------------------------------- what the tests build
def _error(joints, target):
    frame = PANDA.hand(joints)
    turn = target[:3, :3] @ frame[:3, :3].T
    angle = np.arccos(np.clip((np.trace(turn) - 1.0) / 2.0, -1.0, 1.0))
    axis = np.zeros(3) if angle < 1e-9 else np.array([turn[2, 1] - turn[1, 2], turn[0, 2] - turn[2, 0], turn[1, 0] - turn[0, 1]]) / (2.0 * np.sin(angle)) * angle
    return np.r_[target[:3, 3] - frame[:3, 3], axis]


def joints_for(point, seed=SEED):
    """Joint positions that put the point between the fingertips at ``point`` with the hand pointing down (numerically)."""
    target = np.eye(4)
    target[:3, :3] = DOWN
    target[:3, 3] = np.asarray(point, dtype=np.float64) - DOWN[:, 2] * SITE
    joints = np.asarray(seed, dtype=np.float64).copy()
    for _ in range(80):
        error = _error(joints, target)
        if np.linalg.norm(error) < 1e-9:
            break
        jacobian = np.stack([(_error(joints, target) - _error(joints + step, target)) / 1e-6 for step in np.eye(7) * 1e-6], axis=1)
        joints = joints + jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + 1e-10 * np.eye(6), error)
    assert np.linalg.norm(_error(joints, target)) < 1e-6
    return joints


def patch(x, y, z, step=0.002):
    """Points of an axis-aligned rectangle: two of ``x``, ``y``, ``z`` are ranges, the third a number."""
    axes = [np.arange(value[0], value[1] + 1e-9, step) if isinstance(value, tuple) else np.array([float(value)]) for value in (x, y, z)]
    grid = np.meshgrid(*axes, indexing="ij")
    return np.stack([part.ravel() for part in grid], axis=1)


def eye(name, position, look_at, surfaces, size=(240, 320), focal=260.0):
    """A camera at ``position`` looking at ``look_at``, with the depth image those surfaces give it."""
    position, look_at = np.asarray(position, dtype=np.float64), np.asarray(look_at, dtype=np.float64)
    forward = (look_at - position) / np.linalg.norm(look_at - position)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right = np.array([1.0, 0.0, 0.0]) if np.linalg.norm(right) < 1e-6 else right / np.linalg.norm(right)
    rotation = np.stack([right, np.cross(forward, right), forward], axis=1)
    height, width = size
    intrinsics = np.array([[focal, 0.0, width / 2.0], [0.0, focal, height / 2.0], [0.0, 0.0, 1.0]])
    local = (surfaces - position) @ rotation
    ahead = local[:, 2] > 0.05
    columns = np.rint(local[ahead, 0] / local[ahead, 2] * focal + width / 2.0).astype(int)
    rows = np.rint(local[ahead, 1] / local[ahead, 2] * focal + height / 2.0).astype(int)
    inside = (columns >= 0) & (columns < width) & (rows >= 0) & (rows < height)
    depth = np.full(height * width, np.inf)
    np.minimum.at(depth, rows[inside] * width + columns[inside], local[ahead, 2][inside])
    depth[~np.isfinite(depth)] = 0.0  # nothing was seen along that ray
    return release.Eye(name=name, depth_m=depth.reshape(height, width), intrinsics=intrinsics, position=position, rotation=rotation)


PLACE = np.array([0.55, 0.0])
ABOVE, AT = 0.40, 0.158  # how high the fingertips are when the check is asked, and where the descent ends


def scene(wall_gap=None, wall_top=0.18, ledge=None, eyes=("above", "side")):
    """The surface under the place; a wall whose face is ``wall_gap`` from the middle of the hand, on the side of
    smaller x; a ``ledge`` at that height beside the place, on the side of larger y; and the cameras that see them."""
    parts = [patch((0.25, 0.85), (-0.3, 0.45), SURFACE_Z)]
    if wall_gap is not None:
        face = PLACE[0] - wall_gap
        parts += [patch(face, (-0.2, 0.2), (SURFACE_Z, wall_top), step=0.001), patch((face - 0.02, face), (-0.2, 0.2), wall_top, step=0.001)]
    if ledge is not None:
        parts.append(patch((PLACE[0] - 0.1, PLACE[0] + 0.1), (0.17, 0.33), ledge))
    surfaces = np.concatenate(parts)
    made = {"above": lambda: eye("above", (PLACE[0] + 0.02, 0.0, 1.1), (PLACE[0] + 0.02, 0.0, 0.0), surfaces), "side": lambda: eye("side", (1.25, 0.0, 0.70), (PLACE[0], 0.0, 0.15), surfaces)}
    return [made[name]() for name in eyes]


def asked(eyes, *, opening=0.5, support=True, carried=True, end=AT, away=None, thing_radius=0.02):
    start = joints_for((PLACE[0], PLACE[1], ABOVE))
    down = joints_for((PLACE[0], PLACE[1], end), start)
    held = things_of([{"shape": "cylinder", "bottom": [PLACE[0], PLACE[1], ABOVE - 0.06], "top": [PLACE[0], PLACE[1], ABOVE], "radius": thing_radius}], "carried") if carried else ()
    under = things_of([{"shape": "cylinder", "bottom": [PLACE[0], PLACE[1], SURFACE_Z - 0.01], "top": [PLACE[0], PLACE[1], SURFACE_Z + 0.004], "radius": 0.1}], "support") if support else ()
    out = start if away is None else joints_for(away, down)
    told = release.check(start=start, descent=down.reshape(1, -1), withdrawal=np.asarray(out).reshape(1, -1), opening=opening, carried=held, support=under, eyes=eyes, panda=PANDA)
    return told, start, down


# ----------------------------------------------------------------------------- the description of the arm
def test_the_copy_of_the_planners_description_is_the_two_files_it_names():
    root = Path(__file__).resolve().parents[4] / "ASPIRE-v1" / "third_party" / "curobo" / "curobo" / "content"
    urdf, config = root / "assets/robot/franka_description/franka_panda.urdf", root / "configs/robot/franka.yml"
    if not (urdf.is_file() and config.is_file()):
        pytest.skip("the planner's description is not beside this tree")
    assert hashlib.sha256(urdf.read_bytes()).hexdigest() == panda_model.URDF_SHA256
    assert hashlib.sha256(config.read_bytes()).hexdigest() == panda_model.CONFIG_SHA256
    kinematics = yaml.safe_load(config.read_text())["robot_cfg"]["kinematics"]
    for link, spheres in panda_model.SPHERES.items():
        assert [tuple(float(v) for v in (*sphere["center"], sphere["radius"])) for sphere in kinematics["collision_spheres"][link]] == [tuple(sphere) for sphere in spheres]
    assert kinematics["lock_joints"] == panda_model.LOCKED == {"panda_finger_joint1": 0.04, "panda_finger_joint2": 0.04}


def test_forward_kinematics_puts_the_hand_where_the_arm_is_known_to_have_it():
    # The arm's customary ready pose: its flange is at (0.3069, 0, 0.5903) and points straight down.
    hand = PANDA.hand([0.0, -np.pi / 4, 0.0, -3 * np.pi / 4, 0.0, np.pi / 2, np.pi / 4])
    assert np.allclose(hand[:3, 3], [0.3069, 0.0, 0.5903], atol=2e-3)
    assert np.allclose(hand[:3, 2], [0.0, 0.0, -1.0], atol=1e-3)


def test_the_fingers_are_where_they_are_asked_to_be_and_not_where_the_planner_keeps_them():
    joints = joints_for((0.5, 0.0, 0.3))
    for opening in (0.0, 0.013, release.FINGER_TRAVEL_M):
        frames = PANDA.frames(joints, opening)
        left = np.linalg.inv(frames["panda_hand"]) @ frames["panda_leftfinger"]
        right = np.linalg.inv(frames["panda_hand"]) @ frames["panda_rightfinger"]
        assert np.allclose(left[:3, 3], [0.0, opening, 0.0584]) and np.allclose(right[:3, 3], [0.0, -opening, 0.0584])
    assert PANDA.kinds.tolist().count("arm") == int(PANDA.of_the_arm.sum()) == 39 and set(PANDA.hulls) == set(release.HAND_KINDS)
    # The shape of a finger in the description: 2.64 cm thick where it is widest; the planner's spheres reach 3.1 cm.
    assert PANDA.hulls["left_finger"].corners[:, 1].max() == pytest.approx(0.0264, abs=2e-4)
    assert PANDA.beyond_limits(joints.reshape(1, -1)) is None and PANDA.beyond_limits(np.zeros((1, 7))) == 0  # the fourth joint cannot be straight


def test_how_far_a_point_is_from_a_hull_and_from_a_thing():
    box = release.Hull.of("a_link", [[x, y, z] for x in (0.0, 0.02) for y in (0.0, 0.04) for z in (0.0, 0.06)])
    gaps = box.gap(np.array([[0.01, 0.02, 0.03], [0.03, 0.02, 0.03], [0.01, 0.045, 0.03], [0.01, 0.02, -0.002]]))
    assert gaps == pytest.approx([-0.01, 0.01, 0.005, 0.002])
    things = things_of([{"shape": "cylinder", "bottom": [0.5, 0.0, 0.1], "top": [0.5, 0.0, 0.2], "radius": 0.03}, {"shape": "sphere", "center": [0.8, 0.0, 0.1], "radius": 0.05}], "carried")
    points = np.array([[0.5, 0.0, 0.15], [0.54, 0.0, 0.15], [0.5, 0.0, 0.21], [0.54, 0.0, 0.23], [0.8, 0.0, 0.17], [0.8, 0.0, 0.1]])
    assert release.gap_to(points, things) == pytest.approx([-0.03, 0.01, 0.01, np.hypot(0.01, 0.03), 0.02, -0.05])


def test_a_camera_tells_what_it_reached_and_what_it_saw_beyond():
    seen = scene(wall_gap=0.1)[1]  # the camera at the side
    surface = seen.points()
    assert len(surface) > 10_000
    reached, beyond = seen.saw(surface[::50])
    assert reached.all() and not beyond.any()  # a surface is reached, and nothing is seen beyond it
    toward = seen.position + (surface[::50] - seen.position) * 0.5
    reached, beyond = seen.saw(toward)
    assert reached.all() and beyond.all()  # half way to a surface the ray went on
    behind = seen.position + (surface[::50] - seen.position) * 1.05
    reached, beyond = seen.saw(behind)
    assert not reached.any() and not beyond.any()  # behind a surface nothing is known
    assert not any(part.any() for part in seen.saw(np.array([[0.0, 5.0, 0.0], seen.position - seen.rotation[:, 2]])))  # outside the image, behind the camera


# ----------------------------------------------------------------------------- the check
def test_a_place_with_room_is_validated_and_tells_where_the_thing_meets_its_support():
    told, start, down = asked(scene(wall_gap=0.15))

    assert told["status"] == "validated"
    first, last = told["release_window"]
    assert told["support_contact_at_point"] == first < last == told["descent_points"] - 1
    # The thing's bottom is 6 cm below the fingertips: it meets the surface when the fingertips are that far above it.
    height = PANDA.hand(told["_plan"]["descent"][first])[2, 3] - SITE
    assert height == pytest.approx(SURFACE_Z + 0.06, abs=0.008)
    assert told["opening_from"] == 0.5 and told["opening_to"] == 1.0 and told["release_configurations"] >= 3
    assert told["clearance_m"]["opening"] >= 0.03 and told["clearance_m"]["descent"] >= 0.03 and told["unseen_share"] <= release.UNSEEN_SHARE
    assert told["support_points"] > 0 and told["carried"] == 1
    assert np.allclose(told["_plan"]["descent"][-1], down) and np.allclose(told["_plan"]["withdrawal"][-1], start)


def test_a_wall_beside_a_finger_is_met_when_the_hand_opens_and_not_before():
    # Closed on the thing a finger reaches 4.6 cm from the middle of the hand, fully open 6.6 cm; the wall is at 5.5 cm.
    told, *_ = asked(scene(wall_gap=0.055))

    assert (told["status"], told["phase"], told["kind"]) == ("refused", "opening", "finger_scene_collision")
    assert told["part"] == "right_finger" and 0.5 < told["at_opening"] < 1.0 and told["gap_m"] < release.CLEARANCE_M
    assert told["scene_point"][0] == pytest.approx(PLACE[0] - 0.055, abs=0.002) and told["on_support"] is False
    assert told["support_contact_at_point"] is not None and told["release_window"][0] <= told["at_descent_point"] <= told["release_window"][1]
    assert "_plan" not in told


def test_the_same_wall_a_little_farther_leaves_the_fingers_room_and_the_answer_says_how_much():
    near, *_ = asked(scene(wall_gap=0.066))
    far, *_ = asked(scene(wall_gap=0.075))

    assert near["status"] == "refused" and near["at_opening"] > 0.9  # the finger comes too near only when almost fully open
    assert far["status"] == "validated" and 0.004 < far["clearance_m"]["opening"] < 0.012


def test_a_wall_in_the_way_of_the_closed_hand_is_met_on_the_way_down():
    told, *_ = asked(scene(wall_gap=0.03))

    assert (told["status"], told["phase"], told["kind"]) == ("refused", "descent", "hand_scene_collision")
    assert told["part"] == "right_finger" and 0.0 < told["at_fraction"] < 1.0 and told["first_infeasible_point"] < told["descent_points"] - 1


def test_the_thing_may_meet_what_it_is_put_on_and_nothing_else():
    without, *_ = asked(scene(wall_gap=0.15), support=False)
    assert (without["status"], without["phase"], without["kind"]) == ("refused", "descent", "carried_scene_collision")
    assert without["scene_point"][2] == pytest.approx(SURFACE_Z, abs=3e-3)  # a point as a camera's pixel gives it back

    wide, *_ = asked(scene(wall_gap=0.06, wall_top=0.22), thing_radius=0.07)  # a thing wider than the room beside it
    assert (wide["status"], wide["phase"]) == ("refused", "descent") and wide["kind"] in ("carried_scene_collision", "hand_scene_collision")


def test_the_hand_may_not_meet_the_support_either():
    told, *_ = asked(scene(wall_gap=0.15), end=SURFACE_Z - 0.01)  # the fingertips are asked below the surface

    assert (told["status"], told["phase"], told["kind"]) == ("refused", "descent", "hand_scene_collision")
    assert told["on_support"] is True and told["part"] in ("left_finger", "right_finger")


def test_a_retreat_into_something_is_refused_as_the_retreat():
    told, *_ = asked(scene(wall_gap=0.15, ledge=0.42), away=(PLACE[0], 0.25, 0.40))  # up and aside, to under a ledge the hand does not fit under

    assert (told["status"], told["phase"], told["kind"]) == ("refused", "withdrawal", "hand_scene_collision")
    assert 0.0 < told["at_fraction"] <= 1.0 and told["scene_point"][2] == pytest.approx(0.42, abs=4e-3) and told["part"] in ("hand", "arm")


def test_space_no_camera_saw_is_an_answer_that_is_none():
    # A tall screen stands between the place and the one camera that looks at it from the side: behind the screen that
    # camera sees nothing. The hand comes down behind it.
    face = PLACE[0] + 0.14
    surfaces = np.concatenate([patch((0.25, 0.85), (-0.3, 0.3), SURFACE_Z), patch(face, (-0.25, 0.25), (SURFACE_Z, 0.5)), patch((face - 0.02, face), (-0.25, 0.25), 0.5)])
    side = eye("side", (1.25, 0.0, 0.45), (PLACE[0], 0.0, 0.2), surfaces)
    above = eye("above", (PLACE[0], 0.0, 1.1), (PLACE[0], 0.0, 0.0), surfaces)

    told, *_ = asked([side])

    assert (told["status"], told["kind"]) == ("unknown", "unobserved") and told["unseen_share"] > 0.8
    assert told["clearance_m"]["opening"] > release.CLEARANCE_M  # nothing that was seen is touched: it is not a refusal
    assert "_plan" in told  # what was checked is there; the caller of the module decides, and the API issues nothing
    again, *_ = asked([side, above])
    assert again["status"] == "validated" and again["unseen_share"] <= release.UNSEEN_SHARE  # a camera that sees behind the screen gives the answer


def test_what_cannot_be_checked_is_told_as_a_request_and_not_as_a_refusal():
    eyes = scene(wall_gap=0.15)
    assert asked(eyes, carried=False)[0] == {"status": "unknown", "kind": "invalid_request", "message": "a release lets go of something: `carried` says what the hand holds"}
    assert asked(eyes, opening=1.4)[0]["kind"] == "invalid_request"
    assert asked([])[0]["kind"] == "empty_scene"
    start = joints_for((PLACE[0], 0.0, ABOVE))
    held = things_of([{"shape": "sphere", "center": [PLACE[0], 0.0, ABOVE - 0.03], "radius": 0.02}], "carried")
    beyond = start.copy()
    beyond[3] = 0.2
    told = release.check(start=start, descent=beyond.reshape(1, -1), withdrawal=start.reshape(1, -1), opening=0.5, carried=held, eyes=eyes, panda=PANDA)
    assert (told["status"], told["phase"], told["kind"]) == ("refused", "descent", "path_joint_limit")
