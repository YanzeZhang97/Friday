"""The check of a proposed path: Friday's motion service asked whether a path somebody else chose is free. GPU side.

The user's instruction of 2026-11-22 to Agent B (PROJECT.md D64): "I approve adding the generic check-only interface
the actor requested if the existing API cannot validate a proposed short segment. It should let a skill submit a path
from the measured arm pose, with the carried object attached, and receive a result without executing the motion.
Distinguish a validated path, a rejected path, and an unanswered request. Version and test the interface separately,
document it for the actor, and expose it equally to both bundles. Continue using cuRobo and keep collision-model
calibration separate."

What was there before cannot do it. ``/plan`` searches: it returns a path of its own to a goal, or says it found
none, and it cannot be told to look at a path the caller proposes. ``/ik`` answers for one configuration, without a
scene and without a carried thing.

``/friday/check`` (framework 0.23.0) takes the request of a plan without its target, and with it the path: the joint
positions of one arm at every point at which the arm would be asked to be, in order, starting from the configuration
the request names as its start. Nothing is searched and nothing moves. Every point, and the start before them, is
put to the check upstream's service itself puts a start and a goal to before it plans
(``graph_planner.check_samples_feasibility``: the planner's configured constraints, which are the joint limits, the
arm against itself and the arm against the scene), with the world of this request: its scene, with the arm's own
points left out where the path starts, and its carried thing attached to the hand and checked with the arm, as
``/plan`` attaches it. The collision model, the robot model, the scene and the spheres of a carried thing are those
of ``/plan``; nothing of them is set here.

The answer is one of three things, as the client tells it:

* every point is free: the number of points, where the hand is at each of them (forward kinematics, for the client
  to say how far the hand leaves a straight line) and how far its orientation is, at the worst point, from the
  nearer of the start's and the end's;
* a point is not: HTTP 422 with ``failure_kind`` (``path_scene_collision``, ``path_self_collision``, ``path_cspace``
  for a point at a joint limit by the planner's own constraint, ``path_joint_limit`` for a point beyond a limit of
  the robot model, ``path_infeasible`` when the planner names no constraint; ``start_...`` when the start itself is
  not free) and ``first_infeasible_point``, the index of the first such point;
* anything else is no answer about the path (a request that cannot be read: 400).

What a check is not. Points are checked, not the motion between them: the client sends the points the arm is asked
to be at, one per control step, which are close together (:data:`friday_agent.api.CHECKED_STEP_RAD`). The scene is
what the cameras show now. A carried thing is as large and as placed as the request says. Whether the arm follows
the path is seen when it is sent.

The plain functions import nothing of cuRobo, so that the host's tests can use them.
"""

from __future__ import annotations

import functools
import time
from typing import Any

import numpy as np

CHECK_PATH = "/friday/check"
MAX_POINTS = 2000  # of one path: at one point a control step, 100 s of motion
LIMIT_MARGIN_RAD = 1e-3  # upstream's: a configuration this near a joint limit is taken as at it, not beyond it
_KINDS = {"cspace": "cspace", "self_collision": "self_collision", "scene_collision": "scene_collision"}


# --------------------------------------------------------------------- plain functions (no GPU)
def points_of(value: Any, joints: int = 7, most: int = MAX_POINTS) -> np.ndarray:
    """The points of a path as an array (n, joints); ``ValueError`` with the reason for anything else."""
    try:
        points = np.asarray(value, dtype=np.float64)
    except (TypeError, ValueError) as error:
        raise ValueError(f"path_joint_positions is a list of points, each the {joints} joint positions of the arm") from error
    if points.ndim != 2 or points.shape[1] != joints or len(points) == 0:
        raise ValueError(f"path_joint_positions is a list of points, each the {joints} joint positions of the arm")
    if len(points) > most:
        raise ValueError(f"a path that is checked has at most {most} points")
    if not np.all(np.isfinite(points)):
        raise ValueError("the joint positions of a path are finite numbers")
    return points


def beyond_limits(points: np.ndarray, lower: np.ndarray, upper: np.ndarray, tolerance: float = 1e-6) -> int | None:
    """The index of the first point with a joint beyond a limit of the robot model; ``None`` when there is none."""
    outside = np.any((points < lower - tolerance) | (points > upper + tolerance), axis=1)
    return int(np.argmax(outside)) if bool(outside.any()) else None


def first_infeasible(mask: Any) -> int | None:
    """The index of the first point the check did not pass; ``None`` when every point passed."""
    passed = np.asarray(mask, dtype=bool).reshape(-1)
    return None if bool(passed.all()) else int(np.argmin(passed))


def refusal(kind: str | None, index: int | None, points: int, infeasible: int) -> dict[str, Any]:
    """The body of a refusal: the kind first, then where along the path. ``index`` is ``None`` for the start itself."""
    part = "start" if index is None else "path"
    name = f"{part}_{_KINDS[kind]}" if kind in _KINDS else kind if kind == "path_joint_limit" else f"{part}_infeasible"
    where = "the configuration the path starts from" if index is None else f"point {index} of {points}"
    body: dict[str, Any] = {"failure_kind": name, "message": f"{where} is not free ({name})", "points": int(points), "infeasible_points": int(infeasible)}
    if index is not None:
        body["first_infeasible_point"] = int(index)
    return body


# ------------------------------------------------------------------------------ the service
@functools.lru_cache(maxsize=1)
def models() -> tuple[Any, Any]:
    """The request and the answer of ``/friday/check``: upstream's request of a plan without a target, with the path."""
    from pydantic import BaseModel

    from friday_agent.motion_service import _upstream

    upstream = _upstream()

    class CheckRequest(upstream.BaseRequest):
        arm: str
        path_joint_positions: list[list[float]]
        attached_spheres_base: list[list[float]] | None = None

    class CheckResponse(BaseModel):
        status: str
        points: int
        hand_positions_base64: str
        max_orientation_deviation_deg: float
        check_wall_s: float

    return CheckRequest, CheckResponse


def _limits(planner: Any) -> tuple[np.ndarray, np.ndarray]:
    limits = planner.kinematics.get_joint_limits()
    lower = np.asarray(limits.position_lower_limits.detach().cpu(), dtype=np.float64).reshape(-1)
    upper = np.asarray(limits.position_upper_limits.detach().cpu(), dtype=np.float64).reshape(-1)
    return lower, upper


def check(request: Any) -> Any:
    """Whether the path of ``request`` is free, for the world of this one request. Nothing is planned and nothing moves."""
    import torch
    from cap_harness.providers.wire import encode_numpy
    from curobo.types import JointState
    from fastapi import HTTPException

    from friday_agent import motion_service as service

    upstream = service._upstream()
    _, CheckResponse = models()
    upstream._validate(request)
    if request.arm not in request.joint_positions:
        raise HTTPException(status_code=400, detail={"failure_kind": "invalid_request", "message": "unknown arm"})
    try:
        spheres = service.spheres_of(request.attached_spheres_base)
        points = points_of(request.path_joint_positions, joints=len(request.joint_positions[request.arm]))
    except ValueError as error:
        raise HTTPException(status_code=400, detail={"failure_kind": "invalid_request", "message": str(error)}) from error
    planner = upstream._planner(request.model_copy(update={"scene_points_base64": None}))  # the cached planner; its world is set below
    graph = getattr(planner, "graph_planner", None)
    if graph is None:
        raise HTTPException(status_code=500, detail="the planner has no check of a configuration")
    started = time.time()
    attached = False
    try:
        if spheres is not None:
            service.attach(planner, request, spheres)
            attached = True
        # The world of this request, as ``/plan`` sets it: the scene with the arm's own points, and those of the
        # carried thing, left out where the path starts.
        planner = upstream._planner(request)
        start = upstream._state(request, planner)
        names = list(planner.joint_names)
        indices = upstream._requested_indices(request, request.arm, names)
        lower, upper = _limits(planner)
        beyond = beyond_limits(points, lower[indices], upper[indices])
        if beyond is not None:
            raise HTTPException(status_code=422, detail=refusal("path_joint_limit", beyond, len(points), int(np.any((points < lower[indices] - 1e-6) | (points > upper[indices] + 1e-6), axis=1).sum())))
        samples = start.position.reshape(1, -1).repeat(len(points) + 1, 1).clone()
        samples[1:, indices] = torch.as_tensor(points, device=samples.device, dtype=samples.dtype)
        # As upstream does for a start and a goal: a joint within a hair of its limit is taken as at it.
        low = torch.as_tensor(lower + LIMIT_MARGIN_RAD, device=samples.device, dtype=samples.dtype)
        high = torch.as_tensor(upper - LIMIT_MARGIN_RAD, device=samples.device, dtype=samples.dtype)
        samples = torch.minimum(torch.maximum(samples, low), high)
        mask = np.asarray(graph.check_samples_feasibility(samples).detach().cpu(), dtype=bool).reshape(-1)
        failed = first_infeasible(mask)
        if failed is not None:
            state = JointState.from_position(samples[failed : failed + 1], joint_names=names)
            kind = upstream._dominant_constraint(upstream._configuration_constraint_detail(planner, state))
            raise HTTPException(status_code=422, detail=refusal(kind, None if failed == 0 else failed - 1, len(points), int((~mask[1:]).sum())))
        frame = planner.tool_frames[0]
        hand = planner.compute_kinematics(JointState.from_position(samples, joint_names=names)).tool_poses.to_dict()[frame]
        positions = hand.position.detach().cpu().numpy().reshape(-1, 3)
        quaternions = hand.quaternion.detach().cpu().numpy().reshape(-1, 4)
        deviation = service.hold_deviation_deg(quaternions, quaternions[0], quaternions[-1])
        return CheckResponse(
            status="validated",
            points=int(len(points)),
            hand_positions_base64=encode_numpy(positions.astype(np.float32)),
            max_orientation_deviation_deg=round(float(deviation), 3),
            check_wall_s=round(time.time() - started, 3),
        )
    finally:
        if attached:
            service.detach(planner)


# ------------------------------------------------------------------------------ the self-test
def selftest() -> dict[str, Any]:
    """Checks on made-up points, in this process, beside plans of the same scenes. No simulator, no service."""
    from cap_harness.providers.wire import decode_numpy, encode_numpy
    from fastapi import HTTPException

    from friday_agent import motion_service as service

    upstream = service._upstream()
    PlanRequest, _ = service._models()
    CheckRequest, _ = models()
    joints = [0.0, 0.196, 0.0, -2.618, 0.0, 2.942, 0.785]
    names = [f"robot0_joint{index}" for index in range(1, 8)]
    base = {"base_frame": "robot_base", "model": "panda", "joint_positions": {"primary": joints}, "joint_names": {"primary": names},
            "base_transforms": {"primary": np.eye(4).tolist()}, "end_effector_links": {"primary": "panda_hand"}, "arm": "primary"}

    def scene_of(points):
        return None if points is None else encode_numpy(np.asarray(points, dtype=np.float32))

    def plan_to(position, quaternion, points, **more):
        req = PlanRequest(**base, scene_points_base64=scene_of(points), target=upstream.Target(type="pose", position=list(position), quaternion_wxyz=list(quaternion), frame="robot_base"), **more)
        try:
            return np.asarray(decode_numpy(service.plan(req).joint_positions_base64), dtype=np.float64)
        except HTTPException as refused:
            return {"status": refused.status_code, "detail": refused.detail}

    def ask(path, points, **more):
        started = time.time()
        try:
            answer = check(CheckRequest(**base, scene_points_base64=scene_of(points), path_joint_positions=np.asarray(path).tolist(), **more))
            return {"ok": True, "wall_s": round(time.time() - started, 3), "points": answer.points, "max_orientation_deviation_deg": answer.max_orientation_deviation_deg,
                    "hand": np.asarray(decode_numpy(answer.hand_positions_base64), dtype=np.float64)}
        except HTTPException as refused:
            return {"ok": False, "wall_s": round(time.time() - started, 3), "status": refused.status_code, "detail": refused.detail}

    def dense(way, limit=0.005):
        previous, out = np.asarray(joints, dtype=np.float64), []
        for waypoint in np.asarray(way, dtype=np.float64):
            pieces = max(1, int(np.ceil(np.max(np.abs(waypoint - previous)) / limit - 1e-9)))
            out += [previous + (waypoint - previous) * (k / pieces) for k in range(1, pieces + 1)]
            previous = waypoint
        return np.stack(out)

    shown = lambda item: {k: v for k, v in item.items() if k != "hand"}  # noqa: E731
    out: dict[str, Any] = {}
    planner = upstream._planner(PlanRequest(**base, scene_points_base64=None, target=upstream.Target(type="pose", position=[0.5, 0.0, 0.4], quaternion_wxyz=[0.0, 1.0, 0.0, 0.0], frame="robot_base")))
    start = upstream._state(PlanRequest(**base, target=upstream.Target(type="pose", position=[0.5, 0.0, 0.4], quaternion_wxyz=[0.0, 1.0, 0.0, 0.0], frame="robot_base")), planner)
    hand = planner.compute_kinematics(start).tool_poses.to_dict()["panda_hand"]
    p0 = hand.position.detach().cpu().numpy().reshape(-1)
    q0 = hand.quaternion.detach().cpu().numpy().reshape(-1)
    gx, gy = np.meshgrid(np.arange(0.15, 1.0, 0.01), np.arange(-0.6, 0.6, 0.01))
    table_z = float(p0[2]) - 0.30
    table = np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, table_z)], axis=1)
    goal = (float(p0[0]) + 0.10, float(p0[1]) + 0.25, float(p0[2]) - 0.05)
    axis_z = np.array([2 * (q0[1] * q0[3] + q0[0] * q0[2]), 2 * (q0[2] * q0[3] - q0[0] * q0[1]), 1 - 2 * (q0[1] ** 2 + q0[2] ** 2)])
    radius = float(np.hypot(0.035, 0.025))
    carried = np.array([[*(p0 + axis_z * (0.045 + 0.05 * index)), radius] for index in range(4)]).tolist()
    checks: dict[str, bool] = {}

    # 1. a path the planner found is a path the check passes, point by point at the pace it is sent
    free = plan_to(goal, q0, table)
    planned = isinstance(free, np.ndarray)
    first = ask(dense(free), table) if planned else {"ok": False}
    out["planned_path_checked"] = shown(first)
    checks["a path the planner found on a scene passes the check at every point it is sent in"] = planned and first["ok"]
    checks["the answer says where the hand is at every point, the start first"] = bool(first.get("ok")) and first["hand"].shape == (first["points"] + 1, 3) and float(np.abs(first["hand"][0] - p0).max()) < 1e-3

    # 2. a goal the bare hand reaches and the carried thing does not: the same path is free bare and refused with the thing
    low = (goal[0], goal[1], table_z + 0.15)
    bare = plan_to(low, q0, table)
    reached = isinstance(bare, np.ndarray)
    path = dense(bare) if reached else None
    without, with_thing = (ask(path, table), ask(path, table, attached_spheres_base=carried)) if reached else ({"ok": False}, {"ok": True})
    out["low_path_bare"], out["low_path_carried"] = shown(without), shown(with_thing)
    checks["the bare hand's path to a low goal passes"] = bool(without.get("ok"))
    refused_kind = (with_thing.get("detail") or {}).get("failure_kind") if not with_thing["ok"] else None
    checks["the same path is refused with the carried thing, as a collision with the scene, at a point after the start"] = (
        not with_thing["ok"] and with_thing.get("status") == 422 and refused_kind == "path_scene_collision" and isinstance(with_thing["detail"].get("first_infeasible_point"), int)
    )
    if reached and not with_thing["ok"] and isinstance(with_thing["detail"].get("first_infeasible_point"), int):
        index = with_thing["detail"]["first_infeasible_point"]
        shorter = ask(path[:index], table, attached_spheres_base=carried) if index > 0 else {"ok": True}
        checks["the path up to the point before the first refused one passes with the carried thing"] = bool(shorter.get("ok"))
        out["low_path_carried_first_infeasible_point"] = index
    checks["a refusal leaves nothing attached"] = bool((service.attached_in_base(planner, PlanRequest(**base, target=upstream.Target(type="pose", position=list(goal), quaternion_wxyz=list(q0), frame="robot_base")))[:, 3] < 0).all())

    # 3. a straight line in joint space through the table is refused; a start inside the scene is told as the start
    under = np.asarray(joints, dtype=np.float64) + np.array([0.0, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0])
    through = ask(dense([under]), table)
    out["through_the_table"] = shown(through)
    checks["a path through the table is refused as a collision with the scene"] = not through["ok"] and through.get("status") == 422 and (through["detail"].get("failure_kind") == "path_scene_collision")
    lz = np.arange(table_z, float(p0[2]) + 0.30, 0.01)
    wall_y, wall_z = np.meshgrid(np.arange(-0.3, 0.3, 0.01), lz)
    box = np.stack([np.full(wall_y.size, float(p0[0]) + 0.20), wall_y.ravel(), wall_z.ravel()], axis=1)
    forward = np.asarray(joints, dtype=np.float64) + np.array([0.0, 0.5, 0.0, 0.6, 0.0, 0.0, 0.0])
    wall = ask(dense([forward]), np.concatenate([table, box]))
    out["into_a_wall"] = shown(wall)
    checks["a path into a wall in front of the hand is refused"] = not wall["ok"] and wall.get("status") == 422

    # 4. a point beyond a joint limit, too many points, and points of the wrong size
    beyond = np.asarray(joints, dtype=np.float64) + np.array([0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0])  # joint 4 below its lower limit
    limit = ask(np.stack([beyond]), table)
    out["beyond_a_limit"] = shown(limit)
    checks["a point beyond a joint limit is refused as that"] = not limit["ok"] and limit.get("status") == 422 and limit["detail"].get("failure_kind") == "path_joint_limit"
    many = ask(np.tile(np.asarray(joints), (MAX_POINTS + 1, 1)), table)
    checks["more points than a path may have are refused as a request"] = not many["ok"] and many.get("status") == 400
    try:
        check(CheckRequest(**base, scene_points_base64=scene_of(table), path_joint_positions=[[0.0, 0.1]]))
        checks["a point that is not the arm's joints is refused as a request"] = False
    except HTTPException as refused:
        checks["a point that is not the arm's joints is refused as a request"] = refused.status_code == 400

    # 5. a check leaves the planner as it was: the plan asked after the checks is the plan asked before them
    again = plan_to(goal, q0, table)
    checks["the same plan is found after the checks as before them"] = planned and isinstance(again, np.ndarray) and again.shape == free.shape and bool(np.allclose(again, free, atol=1e-6))
    out["checks"] = checks
    out["passed"] = all(checks.values())
    return out
