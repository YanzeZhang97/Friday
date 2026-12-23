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
WHOLE = ("arm", *HAND_KINDS)
# Of what an answer tells of the held thing where it is seen lower than it was declared, and of nothing that is decided:
LINK_M = 0.004  # seen points nearer to one another than this hang together
BELOW_M = CARRIED_PAD_M  # how far below a declared bottom seen points are looked at for it
ALSO = 3  # how many further bodies nearer than the clearance a refusal names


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


# ----------------------------------------------------------------------------- one body, and the scene around it
def left_out(cloud: np.ndarray, panda: Panda, joints: np.ndarray, opening_m: float) -> tuple[np.ndarray, np.ndarray]:
    """The spheres of the arm where it is seen, and which points of ``cloud`` are left out as its own: those within
    :data:`ROBOT_PAD_M` of one."""
    arm_now = panda.spheres(joints, opening_m)
    return arm_now, _Scene(cloud).within(arm_now, panda.radii + ROBOT_PAD_M)


def body_gap(panda: Panda, scene: _Scene, configuration: np.ndarray, opening_m: float, parts: Sequence[str]) -> tuple[float, str, np.ndarray | None]:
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


class Held:
    """What the hand carries, fixed to it. Where the hand has gone, the scene is looked at from the thing: a point of
    the scene is carried back to where it would be had the hand not moved, and measured against the thing as given."""

    def __init__(self, panda: Panda, joints: np.ndarray, things: Sequence[Thing]) -> None:
        self.things = tuple(things)
        self._panda, self._hand_then = panda, panda.hand(joints)
        self._heart, self._girth = _bound(self.things)

    def gap(self, some: _Scene, configuration: np.ndarray, only: Sequence[Thing] | None = None) -> tuple[float, np.ndarray | None]:
        """How near the thing, with the hand at ``configuration``, is to the nearest point of ``some``; and that point."""
        back = self._hand_then @ np.linalg.inv(self._panda.hand(configuration))
        there = np.linalg.inv(back)
        things = self.things if only is None else only
        return some.gap(self._heart @ there[:3, :3].T + there[:3, 3], self._girth, lambda points: gap_to(points @ back[:3, :3].T + back[:3, 3], things))

    def over(self, points: np.ndarray, configuration: np.ndarray) -> np.ndarray:
        """Which of ``points`` are under or over the thing, seen from straight above, with the hand at ``configuration``."""
        there = self._panda.hand(configuration) @ np.linalg.inv(self._hand_then)
        points = np.asarray(points, dtype=np.float64).reshape(-1, 3)[:, :2]
        found = np.zeros(len(points), dtype=bool)
        for thing in self.things:
            a, b = ((there[:3, :3] @ np.asarray(end) + there[:3, 3])[:2] for end in (thing.a, thing.b))
            way = b - a
            along = np.clip((points - a) @ way / max(float(way @ way), 1e-12), 0.0, 1.0)
            found |= np.linalg.norm(points - a - np.outer(along, way), axis=1) <= thing.radius
        return found

    def within(self, points: np.ndarray, configuration: np.ndarray, reach: float) -> np.ndarray:
        """Which of ``points`` are nearer than ``reach`` to the thing, with the hand at ``configuration``."""
        back = self._hand_then @ np.linalg.inv(self._panda.hand(configuration))
        return gap_to(points @ back[:3, :3].T + back[:3, 3], self.things) <= reach


def in_the_hand(panda: Panda, joints: np.ndarray, things: Sequence[Thing]) -> tuple[Thing, ...]:
    """``things``, declared in the base frame with the arm at ``joints``, in the frame of the hand."""
    back = np.linalg.inv(panda.hand(joints))
    ends = [[back[:3, :3] @ np.asarray(end, dtype=np.float64) + back[:3, 3] for end in (thing.a, thing.b)] for thing in things]
    return tuple(Thing(thing.shape, tuple(map(float, a)), tuple(map(float, b)), thing.radius) for thing, (a, b) in zip(things, ends, strict=True))


def reach_out(of: Sequence[Thing], beyond: Sequence[Thing]) -> float:
    """How far the shapes ``of`` reach out of the shapes ``beyond``, metres: 0 when these hold them all. Looked at on points
    of their surfaces, twenty-four around, five along an axis and three across an end."""
    turn = np.arange(24) * (2 * np.pi / 24)
    points = []
    for thing in of:
        a, b = np.asarray(thing.a, dtype=np.float64), np.asarray(thing.b, dtype=np.float64)
        axis = (b - a) / thing.length if thing.shape != "sphere" else np.array([0.0, 0.0, 1.0])
        side = np.cross(axis, np.eye(3)[int(np.argmin(np.abs(axis)))])
        side /= np.linalg.norm(side)
        ring = np.outer(np.cos(turn), side) + np.outer(np.sin(turn), np.cross(axis, side))
        if thing.shape == "sphere":
            points += [a + thing.radius * (np.cos(up) * ring + np.sin(up) * axis) for up in np.linspace(-np.pi / 2, np.pi / 2, 9)]
        else:
            points += [a + share * (b - a) + thing.radius * ring for share in np.linspace(0.0, 1.0, 5)] + [end + share * thing.radius * ring for end in (a, b) for share in (0.0, 0.5)]
    return max(0.0, float(gap_to(np.concatenate(points), beyond).max()))


def taken_as_absent(eyes: Sequence[Eye], panda: Panda, joints: np.ndarray, opening: float, *, carried: Sequence[Thing], absent: Sequence[Thing]) -> int:
    """How many seen points ``absent`` takes out of a scene that neither the arm where it is seen nor ``carried``, widened as
    the check of a release widens it, accounts for."""
    seen_points = [eye.points() for eye in eyes]
    cloud = _thinned(np.concatenate(seen_points) if seen_points else np.zeros((0, 3)))
    if not len(cloud):
        return 0
    return int((inside(cloud, absent) & ~left_out(cloud, panda, joints, float(opening) * FINGER_TRAVEL_M)[1] & ~inside(cloud, carried, margin=CARRIED_PAD_M)).sum())


# ----------------------------------------------------------------------------- what an answer tells beyond its verdict
def under_bottom(points: Any, things: Sequence[Thing]) -> np.ndarray:
    """How far each point lies below the declared bottom of a cylinder of ``things`` (within :data:`BELOW_M` of it, and
    within its radius and :data:`CARRIED_PAD_M` of its axis); NaN where it does not."""
    points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    found = np.full(len(points), np.nan)
    for thing in things:
        if thing.shape != "cylinder":
            continue
        a, b = np.asarray(thing.a), np.asarray(thing.b)
        axis = (b - a) / thing.length
        along = (points - a) @ axis
        here = (along < 0.0) & (along >= -BELOW_M) & (np.linalg.norm(points - a - np.outer(along, axis), axis=1) <= thing.radius + CARRIED_PAD_M)
        found = np.where(here & np.isnan(found), -along, found)
    return found


def seen_below(cloud: np.ndarray, own: np.ndarray, thing_now: np.ndarray, carried: Sequence[Thing], before: Sequence[Eye] | None) -> dict[str, Any]:
    """The seen points under a declared bottom that hang together with the points inside the declared shapes, counted and
    measured. Told only: they stay in the scene and the shapes stay as they were declared. Whose they are is not known: a
    thing that stands there and is touched, or is seen as touched, hangs together with the held one in the same way.

    ``contained``: no other seen point is within :data:`LINK_M` of them. ``free_before``: every one of them lies where the
    cameras of ``before``, a frame from before the hand closed, saw free space; None without such a frame.
    """
    from scipy.spatial import cKDTree

    below = under_bottom(cloud, carried)
    index = np.nonzero(~np.isnan(below) & ~own & ~thing_now)[0]
    grown = np.zeros(len(cloud), dtype=bool)
    seeds = cloud[thing_now & ~own]
    if len(index) and len(seeds):
        candidates = cloud[index]
        tree = cKDTree(candidates)
        near, _ = cKDTree(seeds).query(candidates, k=1, distance_upper_bound=LINK_M)
        taken = np.isfinite(near)
        frontier = np.nonzero(taken)[0]
        while len(frontier):
            around = tree.query_ball_point(candidates[frontier], LINK_M)
            reached = np.unique(np.concatenate([np.asarray(some, dtype=np.int64) for some in around]))
            frontier = reached[~taken[reached]]
            taken[frontier] = True
        grown[index[taken]] = True
    told: dict[str, Any] = {"points": int(grown.sum()), "contained": False, "free_before": None, "reaches_m": 0.0}
    if grown.any():
        rest = cloud[~own & ~thing_now & ~grown]
        told["contained"] = not len(rest) or not bool(np.isfinite(cKDTree(rest).query(cloud[grown], k=1, distance_upper_bound=LINK_M)[0]).any())
        told["reaches_m"] = round(float(below[grown].max()), 4)
        if before is not None:
            free = np.zeros(int(grown.sum()), dtype=bool)
            for eye in before:
                free |= eye.saw(cloud[grown])[1]
            told["free_before"] = bool(free.all())
    return told


class Told:
    """What an answer tells of one configuration beyond its verdict: how near each body is there, and where the point
    lies that is too near. Built from the scene a check was made against; nothing here decides."""

    def __init__(self, *, panda: Panda, cloud: np.ndarray, own: np.ndarray, thing_now: np.ndarray, arm_now: np.ndarray, scene: _Scene, around: _Scene,
                 held: Held | None, gone: np.ndarray | None = None, carried_seen: Sequence[Thing] = (), support: Sequence[Thing] = (), before: Sequence[Eye] | None = None) -> None:
        self.panda, self.cloud, self.own, self.thing_now, self.arm_now = panda, cloud, own, thing_now, arm_now
        self.gone = np.zeros(len(cloud), dtype=bool) if gone is None else gone  # what was declared absent
        self.scene, self.around, self.held, self.carried_seen, self.support, self.before = scene, around, held, tuple(carried_seen), tuple(support), before

    def bodies(self, configuration: np.ndarray, opening_m: float, *, holding: bool = True) -> list[tuple[float, str, np.ndarray | None]]:
        """Every body at a configuration: how near the scene is to it, its name, and the nearest point."""
        found = [(gap, part, point) for part in WHOLE for gap, _, point in [body_gap(self.panda, self.scene, configuration, opening_m, (part,))]]
        if holding and self.held is not None:
            found += [(gap, f"carried[{index}]", point) for index, thing in enumerate(self.held.things) for gap, point in [self.held.gap(self.around, configuration, (thing,))]]
        return found

    def point_in(self, point: np.ndarray) -> dict[str, Any]:
        """Where a point of the scene lies, by what the call declared and the frame shows; with ``carried_seen_below`` when it
        is under a declared bottom."""
        place = np.asarray(point, dtype=np.float64).reshape(1, 3)
        in_support = bool(self.support) and bool(inside(place, self.support, margin=0.0)[0])
        below = float(under_bottom(place, self.carried_seen)[0]) if self.carried_seen else float("nan")
        told: dict[str, Any] = {
            "support": in_support,
            "outside_support_m": round(max(0.0, float(gap_to(place, self.support)[0])), 4) if self.support and not in_support else None,
            "under_carried_bottom_m": None if np.isnan(below) else round(below, 4),
            "near_arm_as_seen": bool(((np.linalg.norm(self.arm_now - place, axis=1) - self.panda.radii) <= ROBOT_PAD_M).any()),
        }
        if np.isnan(below):
            return {"point_in": told}
        return {"point_in": told, "carried_seen_below": seen_below(self.cloud, self.own, self.thing_now, self.carried_seen, self.before)}

    def at(self, configuration: np.ndarray, opening_m: float, *, part: str | None = None, holding: bool = True) -> dict[str, Any]:
        """What is told of a configuration: ``part`` (the nearest body when none is named) with its gap and its point, how
        near every body is, and which others are nearer than the clearance."""
        found = sorted(self.bodies(configuration, opening_m, holding=holding), key=lambda body: body[0])
        named = {name: gap for gap, name, _ in found}
        things = [gap for name, gap in named.items() if name.startswith("carried")]
        nearest = {"arm": named["arm"], "hand": named["hand"], "fingers": min(named["left_finger"], named["right_finger"]), "carried": min(things) if things else None}
        first = next((body for body in found if part is None or body[1] == part or (part == "carried" and body[1].startswith("carried"))), found[0])
        told: dict[str, Any] = {"part": first[1] if first[2] is not None else None, "gap_m": round(first[0], 4), "scene_point": None if first[2] is None else _point(first[2])}
        told["nearest"] = {name: None if gap is None else round(gap, 4) for name, gap in nearest.items()}
        told["also"] = [{"part": name, "gap_m": round(gap, 4), "scene_point": _point(point)} for gap, name, point in found if name != first[1] and gap < CLEARANCE_M and point is not None][:ALSO]
        return {**told, **(self.point_in(first[2]) if first[2] is not None else {})}


def seen_around(eyes: Sequence[Eye], *, panda: Panda, joints: np.ndarray, opening: float, start: np.ndarray | None = None, carried: Sequence[Thing] = (),
                absent: Sequence[Thing] = (), before: Sequence[Eye] | None = None) -> Told | None:
    """What a frame shows around the arm for a question about a path: the scene as the check of a release has it, less what
    is declared ``absent``. None when nothing is left of it.

    ``joints`` and ``opening`` are the arm where it is seen: its own points are left out there. ``start`` is given for a path
    that begins elsewhere. ``carried`` is then declared at that start, where the frame does not show it: nothing is left out for it.
    """
    seen_points = [eye.points() for eye in eyes]
    cloud = _thinned(np.concatenate(seen_points) if seen_points else np.zeros((0, 3)))
    if not len(cloud):
        return None
    shown = tuple(carried) if start is None else ()
    arm_now, own = left_out(cloud, panda, joints, float(opening) * FINGER_TRAVEL_M)
    thing_now = inside(cloud, shown, margin=CARRIED_PAD_M)
    gone = inside(cloud, absent)
    kept = cloud[~(own | thing_now | gone)]
    if not len(kept):
        return None
    scene = _Scene(kept)
    held = Held(panda, joints if start is None else start, carried) if carried else None
    return Told(panda=panda, cloud=cloud, own=own, thing_now=thing_now, arm_now=arm_now, scene=scene, around=scene, held=held, gone=gone, carried_seen=shown, before=before)


def near_the_way(points: np.ndarray, panda: Panda, ways: Sequence[tuple[np.ndarray, float, Held | None]]) -> int:
    """How many of ``points`` lie within :data:`ROBOT_PAD_M` of the arm, the hand or what it holds, anywhere on ``ways``: each a
    row of configurations with the opening the fingers have there and the thing that is held. Every fourth step is looked at."""
    from scipy.spatial import cKDTree

    points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    near = np.zeros(len(points), dtype=bool)
    if not len(points):
        return 0
    for way, opening_m, held in ways:
        steps = [*way[::4], way[-1]]
        centres = np.stack([panda.spheres(configuration, opening_m) for configuration in steps])
        for radius in np.unique(panda.radii):
            distance, _ = cKDTree(centres[:, panda.radii == radius].reshape(-1, 3)).query(points, k=1, distance_upper_bound=float(radius) + ROBOT_PAD_M)
            near |= np.isfinite(distance)
        for configuration in steps if held is not None else ():
            near |= held.within(points, configuration, ROBOT_PAD_M)
    return int(near.sum())


def look(around: Told, *, start: np.ndarray, points: np.ndarray, opening: float, holding: bool = False, describe: bool = False, placed: bool = False) -> dict[str, Any]:
    """The look of a release's descent (:func:`check`, its first part) at any path: the arm and the hand with the fingers at
    ``opening``, and with ``holding`` the thing, at the start and at every control step, against the same scene with the same
    clearance. ``validated`` with how near the scene came, or ``refused`` at the first step at which something is too near;
    ``placed`` adds where that point lies in what is declared, ``describe`` that and everything else that is told of a refusal.

    It does not look at the arm against itself, at joint limits, or at whether the space was seen.
    """
    opening_m = float(opening) * FINGER_TRAVEL_M
    least: tuple[float, str | None, int | None] = (TOLD_M, None, None)
    for step, configuration in enumerate([np.asarray(start, dtype=np.float64), *np.asarray(points, dtype=np.float64)]):
        bodies = [body_gap(around.panda, around.scene, configuration, opening_m, WHOLE)]
        if holding and around.held is not None:
            bodies += [(gap, f"carried[{index}]", point) for index, thing in enumerate(around.held.things) for gap, point in [around.held.gap(around.around, configuration, (thing,))]]
        for gap, part, point in bodies:
            if gap < CLEARANCE_M:
                where = {} if step == 0 else {"first_infeasible_point": step - 1, "at_fraction": round(step / len(points), 4)}
                told = {"status": "refused", "kind": "start_scene_collision" if step == 0 else "path_scene_collision", **where, "part": part, "gap_m": round(gap, 4), "scene_point": _point(point)}
                if describe:
                    return {**told, **around.at(configuration, opening_m, part=part, holding=holding)}
                return {**told, **around.point_in(point)} if placed else told
            if gap < least[0]:
                least = (gap, part, step - 1)
    return {"status": "validated", "least_gap_m": round(least[0], 4), "least_gap_part": least[1], "least_gap_at_point": None if least[2] is None or least[2] < 0 else least[2]}


def left_out_by_the_planner(points: Any, panda: Panda, starts: Sequence[np.ndarray], spheres: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Which of ``points`` the planning service leaves out of its scene as the arm's, and which as the carried thing's: those
    within :data:`ROBOT_PAD_M` of its model of the arm at each of ``starts``, whose fingers are fully open, and of the
    ``spheres`` (x, y, z, r) that cover the thing. The service's rule computed here; it is not asked."""
    points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    scene = _Scene(points)
    arm = np.zeros(len(points), dtype=bool)
    for joints in starts:
        arm |= scene.within(panda.spheres(joints), panda.radii + ROBOT_PAD_M)
    spheres = np.asarray(spheres, dtype=np.float64).reshape(-1, 4)
    return arm, scene.within(spheres[:, :3], spheres[:, 3] + ROBOT_PAD_M)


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
    describe: bool = False,
    before: Sequence[Eye] | None = None,
    seen: tuple[Any, float] | None = None,
    absent: Sequence[Thing] = (),
) -> dict[str, Any]:
    """Whether a thing can be put down and let go of: the descent with it, the opening of the fingers, the retreat.

    ``start`` are the measured joint positions, ``descent`` and ``withdrawal`` the joint positions the arm passes in
    straight pieces (the withdrawal from wherever the descent ended), ``opening`` the measured opening of the gripper
    (0 closed, 1 fully open), ``carried`` what the hand holds and ``support`` the regions whose points are what the
    thing is put on, both where they are when the check is asked, ``eyes`` the cameras at that moment.

    Returns the verdict as a plain mapping (``status``, with what belongs to it) and, under ``_plan``, what a caller
    needs to send what was checked: the paced descent, the indices of the window, and the waypoints of the retreat.
    Nothing moves.

    With ``describe`` the answer tells more of the same verdict (:class:`Told`): where a refusal is and what is near
    there, how near the nearest thing came when nothing is refused. ``before`` are the cameras of a frame from before
    the hand closed, if there is one: read for what is told of the thing and for nothing else.

    ``seen`` makes it a question about a start the arm is not at: the joint positions and the opening at which the cameras
    see the arm, while ``start`` and ``opening`` are those of the question. The arm's own points are left out where it is
    seen and nowhere else, ``absent`` is the thing where the frame shows it, and ``carried`` is where it would be at that
    start. Such an answer has ``start: given`` and never a ``_plan``: there is nothing in it to send.
    """
    given = seen is not None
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
    if absent and not given:
        return _unknown("invalid_request", message="`absent` belongs to a question about a given start: what the hand holds now is `carried`")
    held_m = float(opening) * FINGER_TRAVEL_M
    seen_at, seen_m = (np.asarray(seen[0], dtype=np.float64).reshape(-1), float(seen[1]) * FINGER_TRAVEL_M) if seen is not None else (measured, held_m)
    points, source = paced(down, measured)
    if len(points) > MAX_POINTS:
        return _unknown("invalid_request", message=f"a descent that is checked is sent in at most {MAX_POINTS} control steps; this one takes {len(points)}")
    told: dict[str, Any] = {"descent_points": int(len(points)), "opening_from": round(float(opening), 3), "opening_to": 1.0, "carried": len(carried), "support": len(support)}
    if given:
        told["start"] = "given"
        if panda.beyond_limits(measured) is not None:
            return _refusal("descent", "start_joint_limit", **told)
    beyond = panda.beyond_limits(np.concatenate([points, away]))
    if beyond is not None:
        phase = "descent" if beyond < len(points) else "withdrawal"
        return _refusal(phase, "path_joint_limit", **told, **({"first_infeasible_point": beyond} if phase == "descent" else {"at_target": beyond - len(points)}))

    # The scene: what the cameras show, without the arm and the thing as they were seen.
    seen_points = [eye.points() for eye in eyes]
    cloud = _thinned(np.concatenate(seen_points) if seen_points else np.zeros((0, 3)))
    if not len(cloud):
        return _unknown("empty_scene", **told)
    arm_now, own = left_out(cloud, panda, seen_at, seen_m)
    thing_now = inside(cloud, absent) if given else inside(cloud, carried, margin=CARRIED_PAD_M)
    kept = cloud[~(own | thing_now)]
    told.update(scene_points=int(len(kept)), robot_points_removed=int(own.sum()), **{"absent_points_removed" if given else "carried_points_removed": int((thing_now & ~own).sum())})
    if not len(kept):
        return _unknown("empty_scene", **told)
    on_support = inside(kept, support, margin=0.0) if support else np.zeros(len(kept), dtype=bool)
    told["support_points"] = int(on_support.sum())
    scene, around, under = _Scene(kept), _Scene(kept[~on_support]), _Scene(kept[on_support])
    resting = {tuple(point) for point in np.round(kept[on_support], 6)} if support else set()

    def touched(gap: float, part: str, point: np.ndarray | None) -> dict[str, Any]:
        return {"part": part, "gap_m": round(gap, 4), "scene_point": _point(point), "on_support": tuple(np.round(point, 6)) in resting}

    thing = Held(panda, measured, carried)
    more = Told(panda=panda, cloud=cloud, own=own, thing_now=thing_now, arm_now=arm_now, scene=scene, around=around, held=thing, carried_seen=() if given else carried, support=support, before=before) if describe else None

    def said(verdict: dict[str, Any], configuration: np.ndarray, opening_m: float, at_point: int | None, *, part: str, holding: bool = True) -> dict[str, Any]:
        """The refusal as it is or, when more is to be told, with what is near where it is refused."""
        return verdict if more is None else {**verdict, "at_point": at_point, **more.at(configuration, opening_m, part=part, holding=holding)}

    least: tuple[float, str | None, str | None, int | None] = (TOLD_M, None, None, None)
    if describe:
        told["support_points_not_under_carried"] = int((~thing.over(kept[on_support], points[-1])).sum())

    if given:
        # Where the arm is seen its own points are left out, and what stands there with them: said, when the way comes near it.
        ways = [(np.concatenate([measured[None], points]), held_m, thing), (np.concatenate([points[-1:], paced(away, points[-1])[0]]), FINGER_TRAVEL_M, None)]
        told["left_out_near_given_start"] = near_the_way(cloud[own & ~thing_now], panda, ways)
        gap, part, point = body_gap(panda, scene, measured, held_m, WHOLE)
        beside, met = thing.gap(around, measured)
        if min(gap, beside) < CLEARANCE_M:
            first = touched(gap, part, point) if gap < CLEARANCE_M else touched(beside, "carried", met)
            return said(_refusal("descent", "start_scene_collision", **told, **first), measured, held_m, None, part=first["part"])

    # 1. The descent, holding the thing.
    clear = {"descent": TOLD_M, "carried": TOLD_M, "opening": TOLD_M, "withdrawal": TOLD_M}
    contact: int | None = None
    for step, configuration in enumerate(points):
        gap, part, point = body_gap(panda, scene, configuration, held_m, WHOLE)
        if gap < CLEARANCE_M:
            return said(_refusal("descent", "hand_scene_collision", **told, first_infeasible_point=step, at_fraction=round((step + 1) / len(points), 4), **touched(gap, part, point)), configuration, held_m, step, part=part)
        clear["descent"] = min(clear["descent"], gap)
        beside, met = thing.gap(around, configuration)
        if beside < CLEARANCE_M:
            return said(_refusal("descent", "carried_scene_collision", **told, first_infeasible_point=step, at_fraction=round((step + 1) / len(points), 4), gap_m=round(beside, 4), scene_point=_point(met)), configuration, held_m, step, part="carried")
        clear["carried"] = min(clear["carried"], beside)
        least = min(least, (gap, part, "descent", step), (beside, "carried", "descent", step), key=lambda one: one[0])
        if contact is None and len(under.points) and thing.gap(under, configuration)[0] < CLEARANCE_M:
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
            gap, part, point = body_gap(panda, scene, configuration, float(opened), HAND_KINDS[1:])
            if gap < CLEARANCE_M:
                return said(_refusal("opening", "finger_scene_collision", **told, at_descent_point=index, at_opening=round(float(opened / FINGER_TRAVEL_M), 3), **touched(gap, part, point)), configuration, float(opened), index, part=part, holding=False)
            clear["opening"] = min(clear["opening"], gap)
            least = min(least, (gap, part, "opening", index), key=lambda one: one[0])
        retreat, _ = paced(away, configuration)
        if len(retreat) > MAX_POINTS:
            return _unknown("invalid_request", **told, message=f"a withdrawal that is checked is sent in at most {MAX_POINTS} control steps; this one takes {len(retreat)}")
        retreat_points = max(retreat_points, len(retreat))
        for step, target in enumerate(retreat if index in retreats else ()):
            gap, part, point = body_gap(panda, scene, target, FINGER_TRAVEL_M, WHOLE)
            if gap < CLEARANCE_M:
                return said(_refusal("withdrawal", "hand_scene_collision", **told, at_descent_point=index, first_infeasible_point=step, at_fraction=round((step + 1) / len(retreat), 4), **touched(gap, part, point)), target, FINGER_TRAVEL_M, step, part=part, holding=False)
            clear["withdrawal"] = min(clear["withdrawal"], gap)
            least = min(least, (gap, part, "withdrawal", step), key=lambda one: one[0])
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
            stood = absent if given else carried  # the thing where the frame shows it
            taken = (reach <= OCCUPIED_PAD_M) | inside(samples, stood, margin=0.0)
            # Nearer to them than their points were left out: a surface there would have been taken for theirs, so
            # only a ray that went on beyond the place says it is free.
            shell = ((reach <= ROBOT_PAD_M) | inside(samples, stood, margin=CARRIED_PAD_M)) & ~taken
            unseen += int((~taken & np.where(shell, ~free, ~known)).sum())
            total += len(samples)
    share = unseen / total if total else 1.0
    told.update(withdrawal_points=int(retreat_points), unseen_share=round(share, 3), clearance_m={name: round(value, 4) for name, value in clear.items()})
    if describe:
        gap, part, phase, at = least
        told.update(least_gap_m=round(gap, 4), least_gap_part=part or None, least_gap_phase=phase if part else None, least_gap_at_point=at if part else None)
    if given:
        return _unknown("unobserved", **told) if share > UNSEEN_SHARE else {"status": "validated", **told}
    plan = {"descent": points, "source": source, "window": (first, last), "withdrawal": away.copy(), "opening": float(opening)}
    if share > UNSEEN_SHARE:
        return {**_unknown("unobserved", **told), "_plan": plan}
    return {"status": "validated", **told, "_plan": plan}
