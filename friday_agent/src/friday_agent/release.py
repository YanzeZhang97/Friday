"""A release that is checked before it is made (framework 0.35.0). Host side: numpy and scipy; no service, no simulator.

The user's instruction of 2026-11-30 (PROJECT.md D86): "Give a skill a way to check a candidate placement through the
held-object descent, the change in finger opening, and the empty-hand withdrawal. The check should distinguish intended
contact between the object and its support from unintended contact between the hand and surrounding geometry. Use the
observations and geometry available to the Actor. Return `unknown` when those inputs are insufficient. A checked result
should apply to the actual finger motion and withdrawal the robot will execute."

What was there cannot do it (the audit; framework register, entry "release"):

* ``check_motion`` and ``plan_motion`` attach what the hand carries and check it against the whole scene, so a path
  that ends with the thing on what it is put on is refused there. A skill therefore stopped its checked path short,
  and the last steps before a release, the opening and the retreat were sent without a check.
* The planner's robot description keeps the fingers fully open. A hand that holds something has them nearly closed,
  and what they pass through when they open was never looked at.
* A check starts where the arm is. After the descent the hand is among the things it must not touch, and the planner
  leaves the points near the arm out of its scene as the arm's own: asked from there, what stands beside the hand is gone.

What this module checks, from what the public cameras show when it is asked (before the descent) and the planner's own
description of the arm (:mod:`friday_agent.panda_model`: the chain of cuRobo's Panda; for the links of the arm its
collision spheres; for the hand and the two fingers the collision shapes the description itself names, as their convex
hulls, because the spheres reach up to 7 mm beyond those shapes; the fingers are where they are measured or asked
to be, not where the planner keeps them):

1. **The descent, holding the thing.** At every point the arm is asked to be at (the pace of a path that is sent),
   the arm, the hand and the fingers at their measured opening against every point of the scene; and the thing that
   is carried against every point of the scene that is not its support. A point of the scene that lies in a region
   the caller names as the *support* is where the thing is meant to come to rest: the thing may meet it, the hand may
   not. The first point at which the thing meets its support is told; from there to the end of the descent is the
   *window* in which the release may happen (the arm stops where the thing is stopped).
2. **The opening.** At up to five configurations of that window, the fingers from their measured opening to fully
   open, in steps of 2.5 mm, against every point of the scene.
3. **The retreat, with the hand empty and open.** From the first, the middle and the last of those configurations,
   the straight pieces in joint space to the targets of the withdrawal, at the pace of a path, against every point
   of the scene.

The verdict has the three words of every check: ``validated``; ``refused`` with the phase and the kind (which part of
the arm or the thing, at which point, how near to which point of the scene); ``unknown`` when the inputs do not allow
an answer -- no scene, or the space the hand and the fingers take in the window was not seen: hidden from every camera,
or so near the arm or the thing as they were seen that their own points were left out there.

What it is not. The scene is what the cameras show when the check is asked, at full resolution; a surface no camera
sees is not in it, and outside the window unseen space is taken as free, as the planner takes it. The thing is as large
and as placed as the call says: the cylinders and spheres themselves, not spheres that cover them (the planner's check
has four spheres for a carried thing; this one has no such limit). The arm is its description, not its true shape. The arm is not checked against itself. Nothing is said about how firmly the thing is held, whether
it stays where it is let go, or what the hand does to it on the retreat: once released it is in nobody's scene. A point
of the scene nearer than 2 mm to the arm or the thing counts as touched; how near the nearest one is, is told up to 5 cm.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from typing import Any

import numpy as np

from friday_agent import panda_model
from friday_agent.motion import Thing, inside
from friday_agent.tracking import paced

CLEARANCE_M = 0.002  # a point of the scene nearer than this to the arm or the thing counts as touched
TOLD_M = 0.05  # how near the scene is, is told up to this distance
ROBOT_PAD_M = 0.05  # upstream's: points this near the arm as it was seen are left out as its own
CARRIED_PAD_M = 0.02  # points this near the thing that is carried, as the call places it, are left out as its own
OCCUPIED_PAD_M = 0.01  # space this near the arm as it was seen, or inside the thing, was taken by them: it is free
FINGER_TRAVEL_M = 0.04  # a finger's way from closed to fully open (the limit of its joint in the description)
OPENING_STEP_M = 0.0025
SEEN_EPS_M = 0.005  # a camera saw a point when its depth along that ray is at least the point's, less this
UNSEEN_SHARE = 0.2  # the answer is unknown when more than this share of the hand's space in the window was not seen
WINDOW_STARTS = 5  # configurations of the window at which the opening is checked; the retreat from the first, the middle and the last
MAX_POINTS = 2000  # of the paced descent, and of a paced retreat
THIN_M = 0.001  # the scene is kept at one point to a cell of this size: finer than the clearance, so that no edge is thinned away
COARSE_M = 0.005  # a first look is taken at one point to a cell of this size
FINE_BELOW_M = 0.02  # and the whole scene is looked at where the first look finds something nearer than this
LIMIT_MARGIN_RAD = 1e-3
HAND_KINDS = ("hand", "left_finger", "right_finger")


# ----------------------------------------------------------------------------- the arm, by the planner's description
def _rpy(roll: float, pitch: float, yaw: float) -> np.ndarray:
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr], [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr], [-sp, cp * sr, cp * cr]])


def _about(axis: Sequence[float], angle: float) -> np.ndarray:
    unit = np.asarray(axis, dtype=np.float64)
    unit = unit / np.linalg.norm(unit)
    cross = np.array([[0.0, -unit[2], unit[1]], [unit[2], 0.0, -unit[0]], [-unit[1], unit[0], 0.0]])
    return np.eye(3) + np.sin(angle) * cross + (1.0 - np.cos(angle)) * cross @ cross


@dataclasses.dataclass(frozen=True)
class Hull:
    """The convex hull of a collision shape, in the frame of its link: its corners and its faces as half-spaces."""

    link: str
    corners: np.ndarray  # (n, 3)
    faces: np.ndarray  # (m, 4): a point x is inside when faces[:, :3] @ x + faces[:, 3] <= 0 for every face
    centre: np.ndarray
    reach: float  # no corner is farther than this from the centre

    @classmethod
    def of(cls, link: str, corners: Any) -> Hull:
        from scipy.spatial import ConvexHull

        points = np.asarray(corners, dtype=np.float64).reshape(-1, 3)
        hull = ConvexHull(points)
        centre = points[hull.vertices].mean(axis=0)
        return cls(link=link, corners=points[hull.vertices].copy(), faces=np.unique(np.round(hull.equations, 9), axis=0), centre=centre, reach=float(np.linalg.norm(points - centre, axis=1).max()))

    def gap(self, points: np.ndarray) -> np.ndarray:
        """How far each point (in the frame of the link) is outside the hull, by its nearest face: negative inside.

        Beside an edge or a corner this is less than the true distance, never more: a point is taken for nearer than it is.
        """
        return (points @ self.faces[:, :3].T + self.faces[:, 3]).max(axis=1)


class Panda:
    """Forward kinematics of the planner's description of the arm, its collision spheres, and the hulls of its hand.

    ``opening_m`` is how far each finger is from closed (0 to :data:`FINGER_TRAVEL_M`): the planner keeps it at the
    end of that way, here it is what the hand is measured or asked to have.
    """

    def __init__(self) -> None:
        self._chain = []
        for link, parent, joint, kind, xyz, rpy, axis, limit in panda_model.CHAIN:
            origin = np.eye(4)
            origin[:3, :3] = _rpy(*rpy)
            origin[:3, 3] = xyz
            self._chain.append((link, parent, joint, kind, origin, None if axis is None else np.asarray(axis, dtype=np.float64), limit))
        limits = {joint: limit for _, _, joint, kind, _, _, limit in self._chain if kind == "revolute"}
        self.joints = tuple(panda_model.ARM_JOINTS)
        self.lower = np.array([limits[name][0] for name in self.joints])
        self.upper = np.array([limits[name][1] for name in self.joints])
        self._links = [link for link, *_ in self._chain if link in panda_model.SPHERES]
        self._local = {link: np.asarray(panda_model.SPHERES[link], dtype=np.float64).reshape(-1, 4) for link in self._links}
        kinds = {"panda_hand": "hand", "panda_leftfinger": "left_finger", "panda_rightfinger": "right_finger"}
        self.kinds = np.array([kinds.get(link, "arm") for link in self._links for _ in self._local[link]])
        self.radii = np.concatenate([self._local[link][:, 3] for link in self._links])
        self.of_the_arm = ~np.isin(self.kinds, HAND_KINDS)
        self.hulls = {kinds[link]: Hull.of(link, corners) for link, corners in panda_model.HULLS.items()}

    def frames(self, joints: Any, opening_m: float = FINGER_TRAVEL_M) -> dict[str, np.ndarray]:
        """The frame of every link in the base frame, for the seven joints of the arm and the opening of the fingers."""
        angles = dict(zip(self.joints, np.asarray(joints, dtype=np.float64).reshape(len(self.joints)), strict=True))
        frames: dict[str, np.ndarray] = {"base_link": np.eye(4)}
        for link, parent, joint, kind, origin, axis, _ in self._chain:
            moved = np.eye(4)
            if kind == "revolute":
                moved[:3, :3] = _about(axis, float(angles[joint]))
            elif kind == "prismatic":
                moved[:3, 3] = axis * float(opening_m)
            frames[link] = frames[parent] @ origin @ moved
        return frames

    def spheres(self, joints: Any, opening_m: float = FINGER_TRAVEL_M, frames: dict[str, np.ndarray] | None = None) -> np.ndarray:
        """The centres of the collision spheres in the base frame, in the order of :attr:`kinds` and :attr:`radii`."""
        frames = frames if frames is not None else self.frames(joints, opening_m)
        return np.concatenate([self._local[link][:, :3] @ frames[link][:3, :3].T + frames[link][:3, 3] for link in self._links])

    def hand(self, joints: Any) -> np.ndarray:
        """The frame of the hand (``panda_hand``), which carries the fingers and whatever is held."""
        return self.frames(joints)["panda_hand"]

    def beyond_limits(self, points: Any) -> int | None:
        """The index of the first configuration with a joint at or beyond a limit of the description; None when there is none."""
        way = np.asarray(points, dtype=np.float64).reshape(-1, len(self.joints))
        outside = np.any((way < self.lower + LIMIT_MARGIN_RAD) | (way > self.upper - LIMIT_MARGIN_RAD), axis=1)
        return int(np.argmax(outside)) if bool(outside.any()) else None


# ----------------------------------------------------------------------------- what a camera saw
@dataclasses.dataclass(frozen=True)
class Eye:
    """One public camera at the moment of the check: its depth image, its intrinsics, and where it is in the base frame.

    ``rotation`` has the camera's axes as its columns (x to the right of the image, y down, z along the view), as
    upstream's pose of a camera has them.
    """

    name: str
    depth_m: np.ndarray
    intrinsics: np.ndarray
    position: np.ndarray
    rotation: np.ndarray

    def points(self) -> np.ndarray:
        """Every pixel with a valid depth, as a point of the base frame (upstream's back-projection)."""
        depth = np.asarray(self.depth_m, dtype=np.float64)
        rows, columns = np.nonzero(np.isfinite(depth) & (depth > 0.0))
        depths = depth[rows, columns]
        x = (columns - self.intrinsics[0, 2]) * depths / self.intrinsics[0, 0]
        y = (rows - self.intrinsics[1, 2]) * depths / self.intrinsics[1, 1]
        return np.column_stack((x, y, depths)) @ np.asarray(self.rotation, dtype=np.float64).T + np.asarray(self.position, dtype=np.float64)

    def saw(self, points: Any) -> tuple[np.ndarray, np.ndarray]:
        """For each point of the base frame, two answers. Whether this camera's ray to it reached it: nothing stood
        before it. And whether the ray went on beyond it: the point itself was seen to be free."""
        local = (np.asarray(points, dtype=np.float64).reshape(-1, 3) - np.asarray(self.position, dtype=np.float64)) @ np.asarray(self.rotation, dtype=np.float64)
        depth = np.asarray(self.depth_m, dtype=np.float64)
        height, width = depth.shape
        ahead = local[:, 2] > 1e-6
        along = np.where(ahead, local[:, 2], 1.0)
        columns = np.rint(local[:, 0] / along * self.intrinsics[0, 0] + self.intrinsics[0, 2]).astype(np.int64)
        rows = np.rint(local[:, 1] / along * self.intrinsics[1, 1] + self.intrinsics[1, 2]).astype(np.int64)
        within = ahead & (columns >= 0) & (columns < width) & (rows >= 0) & (rows < height)
        reached = np.zeros(len(local), dtype=bool)
        beyond = np.zeros(len(local), dtype=bool)
        measured = depth[rows[within], columns[within]]
        valid = np.isfinite(measured) & (measured > 0.0)
        reached[within] = valid & (measured >= local[within, 2] - SEEN_EPS_M)
        beyond[within] = valid & (measured >= local[within, 2] + SEEN_EPS_M)
        return reached, beyond


def eyes_of(observation: Any, frame: str) -> list[Eye]:
    """The cameras of an observation whose pose is known in ``frame``, as upstream fuses them into a scene."""
    eyes = []
    for name, camera in observation.cameras.items():
        if camera.camera_pose.frame != frame:
            continue
        pose = camera.camera_pose.as_matrix()
        eyes.append(Eye(name=str(name), depth_m=np.asarray(camera.depth_m, dtype=np.float64), intrinsics=np.asarray(camera.intrinsics, dtype=np.float64), position=pose[:3, 3].copy(), rotation=pose[:3, :3].copy()))
    return eyes


# ----------------------------------------------------------------------------- the scene, and the spheres against it
class _Scene:
    """Points of the base frame, indexed for the nearest one."""

    def __init__(self, points: np.ndarray) -> None:
        from scipy.spatial import cKDTree

        self.points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
        self._tree = cKDTree(self.points) if len(self.points) else None
        # A thinner copy for a first look. It is a part of the whole: nothing is nearer in it than in the whole, and a
        # point of the whole is at most the diagonal of a cell (8.7 mm) nearer than the nearest point of the copy.
        self._few = _thinned(self.points, COARSE_M)
        self._few_tree = cKDTree(self._few) if len(self._few) else None

    def gap(self, centre: np.ndarray, reach: float, measure: Any) -> tuple[float, np.ndarray | None]:
        """How near a body is to the scene, and the point of the scene that is nearest to it.

        ``centre`` and ``reach`` are a sphere that holds the body; ``measure(points)`` gives, for points of the
        scene, how far each is outside the body (negative inside). Told up to :data:`TOLD_M`. A first look at the
        thinner copy decides whether the whole scene is looked at: it is wherever the body may be nearer than
        :data:`FINE_BELOW_M`, so that what is told below that distance is told of every point.
        """
        if self._few_tree is None:
            return TOLD_M, None
        chosen = np.asarray(self._few_tree.query_ball_point(np.asarray(centre, dtype=np.float64), float(reach) + TOLD_M), dtype=np.int64)
        if not len(chosen):
            return TOLD_M, None
        gaps = measure(self._few[chosen])
        worst = int(np.argmin(gaps))
        if gaps[worst] >= FINE_BELOW_M:
            return min(float(gaps[worst]), TOLD_M), self._few[chosen[worst]]
        chosen = self.near(centre, float(reach) + FINE_BELOW_M)
        gaps = measure(self.points[chosen])
        worst = int(np.argmin(gaps))
        return float(gaps[worst]), self.points[chosen[worst]]

    def nearest(self, centres: np.ndarray, radii: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """For each sphere: how far its surface is from the nearest point (negative inside it), and that point's index.

        A sphere with no point within :data:`TOLD_M` of its surface is told that distance and the index -1.
        """
        centres = np.asarray(centres, dtype=np.float64).reshape(-1, 3)
        radii = np.asarray(radii, dtype=np.float64).reshape(-1)
        if self._tree is None:
            return np.full(len(centres), TOLD_M), np.full(len(centres), -1, dtype=np.int64)
        distance, index = self._tree.query(centres, k=1, distance_upper_bound=float(radii.max()) + TOLD_M)
        missing = ~np.isfinite(distance)
        gap = np.where(missing, TOLD_M, distance - radii)
        return np.minimum(gap, TOLD_M), np.where(missing, -1, index).astype(np.int64)

    def within(self, centres: np.ndarray, reach: np.ndarray) -> np.ndarray:
        """Whether each point of the scene lies within ``reach`` of one of ``centres``."""
        mask = np.zeros(len(self.points), dtype=bool)
        if self._tree is None:
            return mask
        for centre, radius in zip(np.asarray(centres, dtype=np.float64).reshape(-1, 3), np.asarray(reach, dtype=np.float64).reshape(-1), strict=True):
            mask[self._tree.query_ball_point(centre, float(radius))] = True
        return mask


    def near(self, centre: np.ndarray, reach: float) -> np.ndarray:
        """The indices of the points within ``reach`` of ``centre``."""
        if self._tree is None:
            return np.zeros(0, dtype=np.int64)
        return np.asarray(self._tree.query_ball_point(np.asarray(centre, dtype=np.float64), float(reach)), dtype=np.int64)


def gap_to(points: Any, things: Sequence[Thing]) -> np.ndarray:
    """How far each of ``points`` (N, 3) is from the surface of the nearest of ``things`` (negative inside one), metres."""
    points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    best = np.full(len(points), np.inf)
    for thing in things:
        a, b = np.asarray(thing.a, dtype=np.float64), np.asarray(thing.b, dtype=np.float64)
        if thing.shape == "sphere":
            best = np.minimum(best, np.linalg.norm(points - a, axis=1) - thing.radius)
            continue
        axis = (b - a) / thing.length
        along = (points - a) @ axis
        beside = np.linalg.norm(points - a - np.outer(along, axis), axis=1) - thing.radius
        beyond = np.maximum(-along, along - thing.length)
        outside = np.hypot(np.maximum(beside, 0.0), np.maximum(beyond, 0.0))
        best = np.minimum(best, np.where((beside <= 0.0) & (beyond <= 0.0), np.maximum(beside, beyond), outside))
    return best


def _bound(things: Sequence[Thing]) -> tuple[np.ndarray, float]:
    """A sphere that holds every one of ``things``: its centre and its radius."""
    ends = np.array([end for thing in things for end in (thing.a, thing.b)], dtype=np.float64)
    centre = ends.mean(axis=0)
    return centre, float(max(max(np.linalg.norm(np.asarray(thing.a) - centre), np.linalg.norm(np.asarray(thing.b) - centre)) + thing.radius for thing in things))


def _thinned(points: np.ndarray, cell: float = THIN_M) -> np.ndarray:
    if not len(points):
        return points
    _, first = np.unique(np.floor(points / cell).astype(np.int64), axis=0, return_index=True)
    return points[np.sort(first)]


def _point(value: np.ndarray) -> list[float]:
    return [round(float(item), 4) for item in value]


def _refusal(phase: str, kind: str, **more: Any) -> dict[str, Any]:
    return {"status": "refused", "phase": phase, "kind": kind, **more}


def _unknown(kind: str, **more: Any) -> dict[str, Any]:
    return {"status": "unknown", "kind": kind, **more}


# ----------------------------------------------------------------------------- the check
def check(
    *,
    start: Any,
    descent: Any,
    withdrawal: Any,
    opening: float,
    carried: Sequence[Thing],
    support: Sequence[Thing] = (),
    eyes: Sequence[Eye],
    panda: Panda | None = None,
) -> dict[str, Any]:
    """Whether a thing can be put down and let go of: the descent with it, the opening of the fingers, the retreat.

    ``start`` are the measured joint positions, ``descent`` and ``withdrawal`` the joint positions the arm passes in
    straight pieces (the withdrawal from wherever the descent ended), ``opening`` the measured opening of the gripper
    (0 closed, 1 fully open), ``carried`` what the hand holds and ``support`` the regions whose points are what the
    thing is put on, both where they are when the check is asked, ``eyes`` the cameras at that moment.

    Returns the verdict as a plain mapping (``status``, with what belongs to it) and, under ``_plan``, what a caller
    needs to send what was checked: the paced descent, the indices of the window, and the waypoints of the retreat.
    Nothing moves.
    """
    panda = panda if panda is not None else Panda()
    measured = np.asarray(start, dtype=np.float64).reshape(-1)
    down = np.asarray(descent, dtype=np.float64)
    away = np.asarray(withdrawal, dtype=np.float64)
    joints = len(panda.joints)
    if measured.shape != (joints,) or down.ndim != 2 or down.shape[1] != joints or len(down) == 0 or away.ndim != 2 or away.shape[1] != joints or len(away) == 0:
        return _unknown("invalid_request", message="the start, the descent and the withdrawal are joint positions of the arm, at least one of each")
    if not (np.all(np.isfinite(measured)) and np.all(np.isfinite(down)) and np.all(np.isfinite(away))):
        return _unknown("invalid_request", message="joint positions are finite numbers")
    if not carried:
        return _unknown("invalid_request", message="a release lets go of something: `carried` says what the hand holds")
    if not np.isfinite(opening) or not 0.0 <= float(opening) <= 1.0:
        return _unknown("invalid_request", message="the opening of the gripper is a number from 0 to 1")
    held_m = float(opening) * FINGER_TRAVEL_M
    points, source = paced(down, measured)
    if len(points) > MAX_POINTS:
        return _unknown("invalid_request", message=f"a descent that is checked is sent in at most {MAX_POINTS} control steps; this one takes {len(points)}")
    told: dict[str, Any] = {"descent_points": int(len(points)), "opening_from": round(float(opening), 3), "opening_to": 1.0, "carried": len(carried), "support": len(support)}
    beyond = panda.beyond_limits(np.concatenate([points, away]))
    if beyond is not None:
        phase = "descent" if beyond < len(points) else "withdrawal"
        return _refusal(phase, "path_joint_limit", **told, **({"first_infeasible_point": beyond} if phase == "descent" else {"at_target": beyond - len(points)}))

    # The scene: what the cameras show, without the arm and the thing as they were seen.
    seen_points = [eye.points() for eye in eyes]
    cloud = _thinned(np.concatenate(seen_points) if seen_points else np.zeros((0, 3)))
    if not len(cloud):
        return _unknown("empty_scene", **told)
    arm_now = panda.spheres(measured, held_m)
    own = _Scene(cloud).within(arm_now, panda.radii + ROBOT_PAD_M)
    thing_now = inside(cloud, carried, margin=CARRIED_PAD_M)
    kept = cloud[~(own | thing_now)]
    told.update(scene_points=int(len(kept)), robot_points_removed=int(own.sum()), carried_points_removed=int((thing_now & ~own).sum()))
    if not len(kept):
        return _unknown("empty_scene", **told)
    on_support = inside(kept, support, margin=0.0) if support else np.zeros(len(kept), dtype=bool)
    told["support_points"] = int(on_support.sum())
    scene, around, under = _Scene(kept), _Scene(kept[~on_support]), _Scene(kept[on_support])
    resting = {tuple(point) for point in np.round(kept[on_support], 6)} if support else set()

    def body_against(configuration: np.ndarray, opening_m: float, parts: Sequence[str]) -> tuple[float, str, np.ndarray | None]:
        """How near the named parts of the arm, at a configuration, are to the nearest point of the scene: the gap,
        the part, and that point. The links of the arm are their spheres; the hand and the fingers their hulls."""
        frames = panda.frames(configuration, opening_m)
        best: tuple[float, str, np.ndarray | None] = (TOLD_M, "", None)
        if "arm" in parts:
            centres = panda.spheres(configuration, opening_m, frames)[panda.of_the_arm]
            gap, nearest = scene.nearest(centres, panda.radii[panda.of_the_arm])
            worst = int(np.argmin(gap))
            if gap[worst] < best[0]:
                best = (float(gap[worst]), "arm", scene.points[nearest[worst]])
        for part in parts:
            hull = panda.hulls.get(part)
            if hull is None:
                continue
            frame = frames[hull.link]
            gap, point = scene.gap(frame[:3, :3] @ hull.centre + frame[:3, 3], hull.reach, lambda some, hull=hull, frame=frame: hull.gap((some - frame[:3, 3]) @ frame[:3, :3]))
            if gap < best[0]:
                best = (gap, part, point)
        return best

    def touched(gap: float, part: str, point: np.ndarray | None) -> dict[str, Any]:
        return {"part": part, "gap_m": round(gap, 4), "scene_point": _point(point), "on_support": tuple(np.round(point, 6)) in resting}

    # What is carried is fixed to the hand. Where the hand has gone, the scene is looked at from the thing: a point of
    # the scene is carried back to where it would be had the hand not moved, and measured against the thing as given.
    hand_then = panda.hand(measured)
    heart, girth = _bound(carried)

    def thing_against(some: _Scene, configuration: np.ndarray) -> tuple[float, np.ndarray | None]:
        """How near the thing, with the hand at ``configuration``, is to the nearest point of ``some``; and that point."""
        back = hand_then @ np.linalg.inv(panda.hand(configuration))
        there = np.linalg.inv(back)
        return some.gap(heart @ there[:3, :3].T + there[:3, 3], girth, lambda points: gap_to(points @ back[:3, :3].T + back[:3, 3], carried))

    # 1. The descent, holding the thing.
    whole = ("arm", *HAND_KINDS)
    clear = {"descent": TOLD_M, "carried": TOLD_M, "opening": TOLD_M, "withdrawal": TOLD_M}
    contact: int | None = None
    for step, configuration in enumerate(points):
        gap, part, point = body_against(configuration, held_m, whole)
        if gap < CLEARANCE_M:
            return _refusal("descent", "hand_scene_collision", **told, first_infeasible_point=step, at_fraction=round((step + 1) / len(points), 4), **touched(gap, part, point))
        clear["descent"] = min(clear["descent"], gap)
        beside, met = thing_against(around, configuration)
        if beside < CLEARANCE_M:
            return _refusal("descent", "carried_scene_collision", **told, first_infeasible_point=step, at_fraction=round((step + 1) / len(points), 4), gap_m=round(beside, 4), scene_point=_point(met))
        clear["carried"] = min(clear["carried"], beside)
        if contact is None and len(under.points) and thing_against(under, configuration)[0] < CLEARANCE_M:
            contact = step
    last = len(points) - 1
    first = last if contact is None else contact
    starts = sorted({int(round(value)) for value in np.linspace(first, last, min(WINDOW_STARTS, last - first + 1))})
    told.update(support_contact_at_point=contact, support_contact_at_fraction=None if contact is None else round((contact + 1) / len(points), 4), release_window=[first, last], release_configurations=len(starts))

    # 2. The opening of the fingers, and 3. the retreat with the hand empty and open, from every configuration of the window.
    openings = np.linspace(held_m, FINGER_TRAVEL_M, max(2, int(np.ceil((FINGER_TRAVEL_M - held_m) / OPENING_STEP_M)) + 1))
    retreat_points = 0
    unseen = total = 0
    retreats = {starts[0], starts[len(starts) // 2], starts[-1]}
    for index in starts:
        configuration = points[index]
        for opened in openings:
            gap, part, point = body_against(configuration, float(opened), HAND_KINDS[1:])
            if gap < CLEARANCE_M:
                return _refusal("opening", "finger_scene_collision", **told, at_descent_point=index, at_opening=round(float(opened / FINGER_TRAVEL_M), 3), **touched(gap, part, point))
            clear["opening"] = min(clear["opening"], gap)
        retreat, _ = paced(away, configuration)
        if len(retreat) > MAX_POINTS:
            return _unknown("invalid_request", **told, message=f"a withdrawal that is checked is sent in at most {MAX_POINTS} control steps; this one takes {len(retreat)}")
        retreat_points = max(retreat_points, len(retreat))
        for step, target in enumerate(retreat if index in retreats else ()):
            gap, part, point = body_against(target, FINGER_TRAVEL_M, whole)
            if gap < CLEARANCE_M:
                return _refusal("withdrawal", "hand_scene_collision", **told, at_descent_point=index, first_infeasible_point=step, at_fraction=round((step + 1) / len(retreat), 4), **touched(gap, part, point))
            clear["withdrawal"] = min(clear["withdrawal"], gap)
        # Was the space the hand and the fingers take here seen? Held as they are, and fully open: the corners of their hulls.
        for opened in (held_m, FINGER_TRAVEL_M):
            frames = panda.frames(configuration, opened)
            samples = np.concatenate([np.vstack([hull.corners, hull.centre]) @ frames[hull.link][:3, :3].T + frames[hull.link][:3, 3] for hull in panda.hulls.values()])
            known = np.zeros(len(samples), dtype=bool)
            free = np.zeros(len(samples), dtype=bool)
            for eye in eyes:
                reached, beyond = eye.saw(samples)
                known |= reached
                free |= beyond
            # Space the arm or the thing took when the scene was seen is free once they have left it.
            reach = (np.linalg.norm(samples[:, None, :] - arm_now[None, :, :], axis=2) - panda.radii[None, :]).min(axis=1)
            taken = (reach <= OCCUPIED_PAD_M) | inside(samples, carried, margin=0.0)
            # Nearer to them than their points were left out: a surface there would have been taken for theirs, so
            # only a ray that went on beyond the place says it is free.
            shell = ((reach <= ROBOT_PAD_M) | inside(samples, carried, margin=CARRIED_PAD_M)) & ~taken
            unseen += int((~taken & np.where(shell, ~free, ~known)).sum())
            total += len(samples)
    share = unseen / total if total else 1.0
    told.update(withdrawal_points=int(retreat_points), unseen_share=round(share, 3), clearance_m={name: round(value, 4) for name, value in clear.items()})
    plan = {"descent": points, "source": source, "window": (first, last), "withdrawal": away.copy(), "opening": float(opening)}
    if share > UNSEEN_SHARE:
        return {**_unknown("unobserved", **told), "_plan": plan}
    return {"status": "validated", **told, "_plan": plan}
