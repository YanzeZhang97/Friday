"""Validated motion: ASPIRE v1's cuRobo provider, with what a plan carries and what it takes to be absent. Host side.

The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "Use the existing ASPIRE interfaces and
cuRobo where suitable, while retaining Friday's skill model, task search and execution loop", "Start with
free-space movement and carried-object transport. Use permitted observations and existing robot/calibration
assumptions, including the carried object in collision checking. No additional sensors or hidden simulator state."

What is upstream's and is used as it is: the client (:class:`cap_harness.providers.curobo.client.CuRoboProvider`),
its request and its answer, the scene (every valid depth point of the public cameras whose pose is known in the
base frame, one point to a 1 cm cell), the robot's planning context, the trajectory that comes back resampled to the
control period, and the tool that asks for a plan (``plan_motion`` with a ``MotionStrategy``).

What Friday adds, and nothing more (engineering, not something an actor learned):

* **A carried thing.** Upstream's service has no way to say that the hand holds something. A plan may name the
  things it carries, as cylinders and spheres in the base frame where they are at the start of the plan. They are
  covered with spheres (:func:`cover`) and sent with the request; Friday's service attaches them to the hand for
  that one request, so that they are checked against the scene along the whole path and are not themselves taken
  for an obstacle. The robot model has room for :data:`CARRIED_SLOTS` such spheres.
* **A thing taken to be absent.** A plan that starts after something was picked up is asked for while that thing
  still stands in the frame. The points inside the regions a plan names are left out of its scene
  (:func:`without`), and the answer tells how many.
* **Holding the orientation of the hand** along a path, asked for per plan and reported with the largest deviation
  the service measured on the path it returns.
* **Where the arm was when the scene was seen.** Upstream's service leaves the arm's own points out of a scene at
  the configuration a plan starts from. A plan that starts elsewhere (a validation before the step is executed)
  would keep the arm as the cameras saw it as an obstacle; the measured configuration travels with such a request
  and Friday's service leaves the arm's points out there too.
* **A verdict in three words** (:func:`verdict`): ``validated`` (a path was found against the observed scene),
  ``refused`` (the planner answered that there is none, with its kind), ``unknown`` (no answer, a timeout, a
  failure of the service, an answer that is no plan). A timeout is not a refusal: nothing is known of the motion.
  The client asks once; whether to ask again is the caller's decision.
* **A check of a path somebody else chose** (:meth:`MotionProvider.check_path`, framework 0.23.0). Upstream's service
  searches for a path of its own. A caller that already has one (a short straight piece) can ask whether it is free:
  every point of it is put to the planner's own check of a configuration, with the same scene and the same carried
  thing, and nothing is planned. The verdict has the same three words.

What a validation is not. The scene is what the cameras show now: a surface nobody sees is not in it, and a path
through unseen space is not checked there. A carried thing is as large and as placed as the plan says, and the
check says nothing about how firmly it is held. The service plans for the arm as cuRobo models it; whether the
simulated arm follows the path is seen when it is executed, under the step gate like every motion.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import math
import re
import urllib.parse
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

import numpy as np
import requests
from cap_harness.contracts import PlanningScene, PlanResult, PointCloud, Pose, RobotPlanningContext, RobotState
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.providers.curobo.client import CuRoboProvider, _typed_service_failure
from cap_harness.providers.http import ProviderHttpError
from cap_harness.providers.wire import decode_numpy

from friday_agent.motion_check import CHECK_PATH, MAX_POINTS

CARRIED_SLOTS = 4  # the spheres of `attached_object` in the robot description cuRobo ships for the Panda
MAX_THINGS = 4  # of one list: carried things, or things taken to be absent
RADIUS_M = (0.005, 0.15)
MAX_LENGTH_M = 0.60
MAX_REACH_M = 1.5  # a thing of a plan lies within this of the origin of the base frame
ABSENT_MARGIN_M = 0.01  # points this near a thing that is taken to be absent are left out with it
STATUSES = ("validated", "refused", "unknown")
SHAPES = ("cylinder", "sphere")
_FIELDS = {"cylinder": ("shape", "bottom", "top", "radius"), "sphere": ("shape", "center", "radius")}


@dataclasses.dataclass(frozen=True)
class Thing:
    """A cylinder (``a`` to ``b`` along its axis) or a sphere (``a`` is ``b``), with its radius, in the base frame."""

    shape: str
    a: tuple[float, float, float]
    b: tuple[float, float, float]
    radius: float

    @property
    def length(self) -> float:
        return float(math.dist(self.a, self.b))

    def to_mapping(self) -> dict[str, Any]:
        if self.shape == "sphere":
            return {"shape": "sphere", "center": list(self.a), "radius": self.radius}
        return {"shape": "cylinder", "bottom": list(self.a), "top": list(self.b), "radius": self.radius}


def _point(value: Any, what: str) -> tuple[float, float, float]:
    try:
        numbers = [float(item) for item in value]
    except (TypeError, ValueError):
        numbers = []
    if len(numbers) != 3 or not all(math.isfinite(number) for number in numbers):
        raise ValueError(f"{what} is three numbers of metres in the base frame")
    if math.dist(numbers, (0.0, 0.0, 0.0)) > MAX_REACH_M:
        raise ValueError(f"{what} lies within {MAX_REACH_M} m of the origin of the base frame")
    return (numbers[0], numbers[1], numbers[2])


def things_of(value: Any, what: str) -> tuple[Thing, ...]:
    """The things a plan names under ``what`` (``carried`` or ``absent``); ``ValueError`` with the reason otherwise."""
    if value is None:
        return ()
    if not isinstance(value, list | tuple):
        raise ValueError(f"{what} is a list of things: cylinders and spheres in the base frame")
    if len(value) > MAX_THINGS:
        raise ValueError(f"{what} names at most {MAX_THINGS} things")
    found = []
    for index, item in enumerate(value):
        where = f"{what}[{index}]"
        shape = item.get("shape") if isinstance(item, Mapping) else None
        if shape not in SHAPES:
            raise ValueError(f"{where} is a cylinder ({', '.join(_FIELDS['cylinder'])}) or a sphere ({', '.join(_FIELDS['sphere'])})")
        if set(item) != set(_FIELDS[shape]):
            raise ValueError(f"{where}: a {shape} has exactly {', '.join(_FIELDS[shape])}")
        radius = item["radius"]
        if type(radius) not in (int, float) or not math.isfinite(radius) or not RADIUS_M[0] <= radius <= RADIUS_M[1]:
            raise ValueError(f"{where}.radius is a number of metres from {RADIUS_M[0]} to {RADIUS_M[1]}")
        if shape == "sphere":
            centre = _point(item["center"], f"{where}.center")
            found.append(Thing("sphere", centre, centre, float(radius)))
            continue
        bottom, top = _point(item["bottom"], f"{where}.bottom"), _point(item["top"], f"{where}.top")
        length = math.dist(bottom, top)
        if not 2 * RADIUS_M[0] <= length <= MAX_LENGTH_M:
            raise ValueError(f"{where}: the length of a cylinder, from bottom to top, is from {2 * RADIUS_M[0]} to {MAX_LENGTH_M} m")
        found.append(Thing("cylinder", bottom, top, float(radius)))
    return tuple(found)


def cover(things: Sequence[Thing], slots: int = CARRIED_SLOTS) -> np.ndarray:
    """Spheres ``(x, y, z, r)`` that hold every point of ``things``: what is attached to the hand for one plan.

    A sphere takes one slot. The slots that are left are shared by the cylinders in equal parts; a cylinder is
    covered by that many spheres along its axis, each as wide as it has to be to hold its part of the cylinder
    (so the spheres reach a little beyond the thing, never short of it). ``ValueError`` when the robot model has
    no room: nothing is dropped.
    """
    if not things:
        return np.zeros((0, 4), dtype=np.float64)
    cylinders = [thing for thing in things if thing.shape == "cylinder"]
    left = slots - (len(things) - len(cylinders))
    if left < len(cylinders) or left < 0:
        raise ValueError(f"the robot model has room for {slots} spheres of carried things: fewer things, or spheres only")
    share = left // len(cylinders) if cylinders else 0
    rows = []
    for thing in things:
        if thing.shape == "sphere":
            rows.append((*thing.a, thing.radius))
            continue
        a, b = np.asarray(thing.a), np.asarray(thing.b)
        part = thing.length / share
        radius = float(math.hypot(thing.radius, part / 2.0))
        for index in range(share):
            rows.append((*(a + (b - a) * ((index + 0.5) / share)), radius))
    return np.asarray(rows, dtype=np.float64).reshape(-1, 4)


def inside(points: np.ndarray, things: Sequence[Thing], margin: float = ABSENT_MARGIN_M) -> np.ndarray:
    """Which of ``points`` (N, 3) lie in one of ``things``, each widened by ``margin``.

    A cylinder is widened around its axis and beyond its top, not below its bottom: what it stands on is not part
    of it, and the surface under a thing that is taken to be absent stays in the scene.
    """
    points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    found = np.zeros(len(points), dtype=bool)
    for thing in things:
        a, b = np.asarray(thing.a), np.asarray(thing.b)
        if thing.shape == "sphere":
            found |= np.linalg.norm(points - a, axis=1) <= thing.radius + margin
            continue
        axis = (b - a) / thing.length
        along = (points - a) @ axis
        radial = np.linalg.norm(points - a - np.outer(along, axis), axis=1)
        found |= (along >= 0.0) & (along <= thing.length + margin) & (radial <= thing.radius + margin)
    return found


def without(points: np.ndarray, things: Sequence[Thing], margin: float = ABSENT_MARGIN_M) -> np.ndarray:
    """``points`` without those that lie in a thing that is taken to be absent."""
    points = np.asarray(points)
    return points[~inside(points, things, margin)] if things else points


# ----------------------------------------------------------------------------- the verdict
def _refusal_body(details: Mapping[str, Any]) -> dict[str, Any] | None:
    """What the service said when it refused (HTTP 422), as far as it can be read from the client's error.

    ``None`` when the answer is not the planner's: the web framework answers a request it could not read with the
    same status and a list of what it missed, which says nothing about a motion.
    """
    raw = details.get("response")
    try:
        body = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        body = None
    detail = body.get("detail") if isinstance(body, Mapping) else None
    if isinstance(detail, list) or (isinstance(raw, str) and raw.lstrip().startswith('{"detail":[')):
        return None
    if isinstance(detail, Mapping):
        told: dict[str, Any] = {"kind": detail.get("failure_kind") if isinstance(detail.get("failure_kind"), str) else "not_given"}
        for name in ("start_state_feasible", "goal_state_feasible", "max_orientation_deviation_deg", "first_infeasible_point", "points", "infeasible_points"):
            if type(detail.get(name)) in (bool, int, float):
                told[name] = detail[name]
        return told
    return {"kind": "not_given"}


def verdict(result: PlanResult) -> dict[str, Any]:
    """``validated``, ``refused`` or ``unknown`` for what the client returned, with the kind of a failure.

    Refused is only what the planner itself answered: the service's own refusal (HTTP 422). Everything else that
    is not a plan is unknown -- no answer in time, a service that failed or is not there, a request the service
    did not accept, an answer that is no trajectory.
    """
    if result.ok:
        return {"status": "validated"}
    error = result.error
    details = dict(error.details) if error is not None and isinstance(error.details, Mapping) else {}
    status = details.get("status_code")
    if status == 422:
        body = _refusal_body(details)
        if body is not None:
            return {"status": "refused", **body}
    text = f"{'' if error is None else error.message} {details.get('error', '')}".lower()
    if type(status) is not int:
        # Upstream's client tells a status it would try again (500, 503, ...) only in the text of its error.
        told = re.search(r"\bhttp (\d{3})\b", text)
        status = int(told.group(1)) if told else None
    if type(status) is int and 400 <= status < 500:
        kind = "invalid_request"
    elif type(status) is int and status >= 500:
        kind = "service_error"
    elif "timed out" in text or "timeout" in text:
        kind = "timeout"
    elif error is not None and error.code is ErrorCode.PROVIDER_UNAVAILABLE:
        kind = "unavailable"
    elif error is not None and error.code is ErrorCode.PLANNING_FAILED:
        kind = "invalid_plan"  # the client could not read a trajectory out of the answer
    else:
        kind = "not_given"
    return {"status": "unknown", "kind": kind}


_CAUSES = {
    "goal_ik": "no_goal_configuration", "plan_failed": "no_path_found", "orientation_not_held": "orientation_not_held",
    "unobserved": "not_observed", "empty_scene": "not_observed", "invalid_request": "invalid_request",
}
_CAUSES_BY_END = {"scene_collision": "scene_collision", "self_collision": "self_collision", "joint_limit": "joint_limit", "cspace": "joint_limit"}


def cause_of(kind: Any) -> str | None:
    """The cause of a refusal, or of an answer that is none, in the one vocabulary of the three checks; from its ``kind``.

    None for a kind that names no cause: a planner that said none, a service that gave no answer, and `no_result`, which the
    planner answers both when it found no joint positions at the goal and when it found some and no way to them.
    """
    if not isinstance(kind, str):
        return None
    if kind in _CAUSES:
        return _CAUSES[kind]
    if kind.startswith("start_"):
        return "start_not_free"
    return next((cause for end, cause in _CAUSES_BY_END.items() if kind.endswith(end)), None)


ANGLE_STEP, LENGTH_STEP, OPENING_STEP = 1e-4, 1e-4, 0.01  # two requests are the same one when they agree after rounding to this (rad, m, a share)
NEAR_ANGLE, NEAR_LENGTH = 2e-3, 2e-3  # and nearly the same when no number of theirs is farther apart than this


@dataclasses.dataclass(frozen=True)
class Request:
    """A request to a tool that checks, as it is compared with another: its form, and its numbers by what they measure."""

    form: str
    angles: tuple[float, ...] = ()
    lengths: tuple[float, ...] = ()
    openings: tuple[float, ...] = ()

    def digest(self) -> str:
        steps = [[round(value / step) for value in values] for values, step in ((self.angles, ANGLE_STEP), (self.lengths, LENGTH_STEP), (self.openings, OPENING_STEP))]
        return hashlib.sha256(json.dumps([self.form, *steps]).encode("utf-8")).hexdigest()[:16]

    def near(self, other: Request) -> bool:
        pairs = ((self.angles, other.angles, NEAR_ANGLE), (self.lengths, other.lengths, NEAR_LENGTH), (self.openings, other.openings, OPENING_STEP))
        return self.form == other.form and all(len(a) == len(b) and all(abs(x - y) <= step for x, y in zip(a, b, strict=True)) for a, b, step in pairs)


def request_of(tool: str, form: Any, *, joints: Sequence[Any] = (), targets: Sequence[Any] = (), things: Mapping[str, Sequence[Thing]] | None = None, openings: Sequence[float] = ()) -> Request:
    """The request ``tool`` was asked: ``form`` is everything of it that is not a measure; ``joints`` configurations, ``targets``
    poses and configurations in their order, ``things`` the declared shapes by the name of their argument."""
    angles, lengths, kinds = [float(value) for configuration in joints for value in np.asarray(configuration, dtype=np.float64).reshape(-1)], [], []
    for target in targets:
        if isinstance(target, Pose):
            lengths += [float(value) for value in target.position]
            angles += [float(value) for value in target.quaternion_wxyz]
            kinds.append("pose")
        else:
            angles += [float(value) for value in np.asarray(target, dtype=np.float64).reshape(-1)]
            kinds.append("joints")
    shapes = {}
    for name, given in (things or {}).items():
        shapes[name] = [thing.shape for thing in given]
        lengths += [value for thing in given for value in (*thing.a, *thing.b, thing.radius)]
    return Request(form=json.dumps([tool, form, kinds, shapes], sort_keys=True, default=str), angles=tuple(angles), lengths=tuple(lengths), openings=tuple(float(value) for value in openings))


class _EmptyScene(Exception):
    """Nothing of the scene is left after the things taken to be absent were left out."""


class _Post:
    """The client's JSON transport, keeping what Friday's service adds to an answer."""

    def __init__(self, inner: Any, owner: MotionProvider) -> None:
        self._inner, self._owner = inner, owner

    def post_json(self, path: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        fault = self._owner.fault
        # A registered fault is told whether the request asks for a plan or for the check of a proposed path (framework
        # 0.23.0): the kinds registered so far are faults of the planner's search and leave a check alone.
        asks = "check" if path == CHECK_PATH else "plan"
        if fault is not None and fault.silent(carried=bool(self._owner._carried), hand=self._owner._hand, request=asks):
            # A registered fault of the interface (:mod:`friday_agent.interface_fault`, host-only): the request is not
            # sent, the registered time passes, and what is raised is what the transport raises for a request that got
            # no answer in time. The text names the host, so it is withheld from a program like that of every timeout.
            fault.wait()
            url = self._inner._url(path)
            address = urllib.parse.urlsplit(url)
            unanswered = requests.ReadTimeout(
                f"HTTPConnectionPool(host={address.hostname!r}, port={address.port}): Read timed out. "
                "(no request was sent: a registered fault of the interface)"
            )
            raise self._inner._unavailable_error(url, 1, unanswered)
        answer = self._inner.post_json(path, payload)
        kept = {}
        for name in ("max_orientation_deviation_deg", "robot_points_removed_as_seen", "plan_wall_s"):
            if type(answer.get(name)) in (int, float):
                kept[name] = answer[name]
        self._owner._answer = kept
        return answer

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class MotionProvider(CuRoboProvider):
    """ASPIRE's cuRobo client, asking once, with the three entries Friday adds to a request and a verdict in its answer."""

    def __init__(self, base_url: str, **options: Any) -> None:
        options.setdefault("max_retries", 0)  # one request: a timeout is told as unknown, the caller may ask again
        super().__init__(base_url, **options)
        self._http = _Post(self._http, self)  # keeps what Friday's service adds to an answer
        self._answer: dict[str, Any] = {}
        self._carried: tuple[Thing, ...] = ()
        self._absent: tuple[Thing, ...] = ()
        self._hold = False
        self._observed: dict[str, list[float]] | None = None
        self._removed = 0
        self._sent: dict[str, Any] | None = None
        # The points of the scene of the last request, before the service leaves any out: read for what an answer tells of
        # them (the option `motion.answers`), never sent.
        self.scene_points: np.ndarray | None = None
        # A registered fault of the interface for this episode, or None (:mod:`friday_agent.interface_fault`): host-only,
        # set by the host that builds the episode. Without one every request is sent.
        self.fault: Any = None
        # Where the hand is at the start of the plan that is being asked for, when the plan starts where the arm is
        # (framework 0.22.0): told to a registered fault and to nothing else. None for a plan that starts elsewhere.
        self._hand: tuple[float, float, float] | None = None

    @contextlib.contextmanager
    def extended(
        self, *, carried: Any = None, absent: Any = None, hold_orientation: bool = False, observed_joints: Mapping[str, Any] | None = None
    ) -> Iterator[None]:
        """For the requests made inside the block: what the plan carries, what it takes to be absent, whether the
        hand's orientation is held, and -- for a plan that does not start where the arm is -- the configuration
        the arm was in when the scene was seen."""
        if type(hold_orientation) is not bool:
            raise ValueError("hold_orientation is true or false")
        seen: dict[str, list[float]] | None = None
        if observed_joints is not None:
            try:
                seen = {str(arm): [float(value) for value in joints] for arm, joints in observed_joints.items()}
            except (TypeError, ValueError, AttributeError) as error:
                raise ValueError("observed_joints maps an arm to its measured joint positions") from error
            if not seen or any(len(joints) != 7 or not all(math.isfinite(value) for value in joints) for joints in seen.values()):
                raise ValueError("observed_joints maps an arm to its seven measured joint positions")
        before = (self._carried, self._absent, self._hold, self._observed)
        self._carried = carried if isinstance(carried, tuple) and all(isinstance(item, Thing) for item in carried) else things_of(carried, "carried")
        self._absent = absent if isinstance(absent, tuple) and all(isinstance(item, Thing) for item in absent) else things_of(absent, "absent")
        self._hold = hold_orientation
        self._observed = seen
        try:
            cover(self._carried)  # refuses here, before anything is asked, what the robot model has no room for
            yield
        finally:
            self._carried, self._absent, self._hold, self._observed = before

    def _hand_of(self, robot_state: RobotState, arm: str) -> tuple[float, float, float] | None:
        """Where the hand is at the start of a plan: the measured pose of the end effector, for a plan from where the arm is.

        A plan that starts from another configuration (``observed_joints`` travels with it) is a statement about a state
        that is not the present one, and the state handed to the client still carries the measured pose: nothing is told.
        """
        if self._observed is not None:
            return None
        try:
            position = [float(value) for value in robot_state.end_effector_poses[arm].position]
        except (AttributeError, KeyError, TypeError, ValueError):
            return None
        return (position[0], position[1], position[2]) if len(position) == 3 and all(math.isfinite(value) for value in position) else None

    def _base_payload(self, state: RobotState, context: RobotPlanningContext, scene: PlanningScene | None = None) -> dict[str, object]:
        self._removed = 0
        if scene is not None and self._absent:
            kept = without(scene.point_cloud.points, self._absent)
            self._removed = int(len(scene.point_cloud.points) - len(kept))
            if len(kept) == 0:
                raise _EmptyScene
            scene = dataclasses.replace(scene, point_cloud=PointCloud(points=kept, frame=scene.point_cloud.frame))
        self.scene_points = None if scene is None else scene.point_cloud.points
        payload = super()._base_payload(state, context, scene)
        spheres = cover(self._carried)
        if len(spheres):
            payload["attached_spheres_base"] = [[float(value) for value in row] for row in spheres]
        if self._hold:
            payload["hold_orientation"] = True
        if self._observed is not None:
            payload["observed_joint_positions"] = {arm: list(joints) for arm, joints in self._observed.items()}
        self._sent = {
            "carried_spheres": [[round(float(value), 4) for value in row] for row in spheres],
            "absent_points_removed": self._removed,
            "hold_orientation": self._hold,
        }
        return payload

    def _plan(self, robot_state: RobotState, target: Pose | np.ndarray, **options: Any) -> PlanResult:
        self._sent = None
        self._answer = {}
        self._hand = self._hand_of(robot_state, str(options.get("arm", "primary")))
        try:
            result = super()._plan(robot_state, target, **options)
        except _EmptyScene:
            told = {"status": "unknown", "kind": "empty_scene", "carried_spheres": [], "absent_points_removed": 0, "hold_orientation": self._hold}
            error = ApiError(code=ErrorCode.PLANNING_FAILED, message="nothing of the observed scene is left once the things taken to be absent are left out", details={"motion": told})
            return PlanResult(ok=False, error=error, diagnostics={"motion": told})
        told = {**verdict(result), **(self._sent or {"carried_spheres": [], "absent_points_removed": 0, "hold_orientation": self._hold})}
        if result.ok:
            told["waypoints"] = int(len(result.trajectory.joint_positions))
            told["duration_s"] = round(float(len(result.trajectory.joint_positions) * result.trajectory.dt_s), 3)
            told.update(self._answer)
            return dataclasses.replace(result, diagnostics={**result.diagnostics, "motion": told})
        error = result.error
        if error is not None:
            error = ApiError(code=error.code, message=error.message, recoverable=error.recoverable, details={**dict(error.details), "motion": told})
        return PlanResult(ok=False, error=error, diagnostics={**result.diagnostics, "motion": told})

    # ------------------------------------------------------------------ a path somebody else chose (framework 0.23.0)
    def check_path(
        self,
        robot_state: RobotState,
        points: Any,
        *,
        arm: str = "primary",
        scene: PlanningScene | None = None,
        context: RobotPlanningContext | None = None,
        pieces: Sequence[int] | None = None,
    ) -> dict[str, Any]:
        """Whether a path is free: ``points`` are the joint positions of ``arm`` at every point the arm would be asked
        to be at, in order, from where ``robot_state`` has it. Asked once; nothing is planned and nothing moves.

        Inside :meth:`extended` the request carries what the hand holds and leaves out what is taken to be absent,
        as a plan does. ``pieces`` are the indices of the points at which a straight piece of the path ends (the last
        point when it is not given): the answer says how far the hand leaves the straight line between the ends of a
        piece. Returns the verdict as a plain mapping: ``status`` (``validated``, ``refused``, ``unknown``), the
        ``kind`` of a refusal or of a missing answer, and what the service said with it.
        """
        self._sent = None
        self._answer = {}
        self._hand = self._hand_of(robot_state, arm)
        nothing = {"carried_spheres": [], "absent_points_removed": 0}
        try:
            way = np.asarray(points, dtype=np.float64)
        except (TypeError, ValueError):
            way = np.zeros((0, 0))
        if way.ndim != 2 or len(way) == 0 or not np.all(np.isfinite(way)) or len(way) > MAX_POINTS or scene is None or context is None:
            return {"status": "unknown", "kind": "invalid_request", **nothing}
        if arm not in robot_state.joint_positions or way.shape[1] != len(robot_state.joint_positions[arm]):
            return {"status": "unknown", "kind": "invalid_request", **nothing}
        ends = sorted({int(index) for index in (pieces if pieces is not None else [len(way) - 1])})
        if not ends or ends[0] < 0 or ends[-1] != len(way) - 1:
            return {"status": "unknown", "kind": "invalid_request", **nothing}
        try:
            payload = self._base_payload(robot_state, context, scene)
        except _EmptyScene:
            return {"status": "unknown", "kind": "empty_scene", **nothing}
        payload.pop("hold_orientation", None)  # a path that is given is not bent: its orientation is told, not held
        payload.pop("observed_joint_positions", None)  # a check starts where the arm is
        payload.update({"arm": arm, "path_joint_positions": [[float(value) for value in row] for row in way]})
        sent = {"carried_spheres": self._sent["carried_spheres"], "absent_points_removed": self._sent["absent_points_removed"]} if self._sent else dict(nothing)
        try:
            answer = self._http.post_json(CHECK_PATH, payload)
            if answer.get("status") != "validated" or type(answer.get("points")) is not int or answer["points"] != len(way):
                raise ValueError("the answer is not that of this path")
            hand = np.asarray(decode_numpy(answer.get("hand_positions_base64")), dtype=np.float64)
            if hand.shape != (len(way) + 1, 3) or not np.all(np.isfinite(hand)):
                raise ValueError("the answer does not say where the hand is at every point")
            turned = float(answer.get("max_orientation_deviation_deg"))
        except ProviderHttpError as refused:
            failed = PlanResult(ok=False, error=_typed_service_failure(refused, ErrorCode.PLANNING_FAILED))
            return {**verdict(failed), **sent}
        except (TypeError, ValueError, KeyError):
            return {"status": "unknown", "kind": "invalid_plan", **sent}  # an answer that is no verdict on this path
        return {
            "status": "validated",
            **sent,
            "points": int(len(way)),
            "hand_travel_m": round(float(np.linalg.norm(np.diff(hand, axis=0), axis=1).sum()), 4),
            "max_line_deviation_m": round(line_deviation(hand, ends), 4),
            "max_orientation_deviation_deg": round(turned, 3),
        }


def line_deviation(hand: np.ndarray, ends: Sequence[int]) -> float:
    """How far the hand is, at its worst point, from the straight line between the ends of the piece it is on (metres).

    ``hand`` holds where the hand is at the start (row 0) and at every point of a path (row ``i + 1`` for point
    ``i``); ``ends`` are the indices of the points at which a piece ends, in order. A piece of no length counts the
    distance from its one place.
    """
    hand = np.asarray(hand, dtype=np.float64).reshape(-1, 3)
    worst, first = 0.0, 0
    for end in ends:
        last = int(end) + 1
        a, b = hand[first], hand[last]
        part = hand[first : last + 1]
        line = b - a
        length = float(np.linalg.norm(line))
        if length < 1e-9:
            away = np.linalg.norm(part - a, axis=1)
        else:
            along = np.clip((part - a) @ line / length**2, 0.0, 1.0)
            away = np.linalg.norm(part - (a + np.outer(along, line)), axis=1)
        worst = max(worst, float(away.max()))
        first = last
    return worst
