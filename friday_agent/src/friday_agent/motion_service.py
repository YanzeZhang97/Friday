"""Friday's motion service: ASPIRE v1's cuRobo V2 service, with a carried thing and a held orientation. GPU side.

This module runs in ASPIRE's cuRobo environment, not in the process of the host::

    <ASPIRE-v1>/.venv-curobo/bin/python -m friday_agent.motion_service --port 8118
    <ASPIRE-v1>/.venv-curobo/bin/python -m friday_agent.motion_service --selftest

It serves upstream's three paths. ``/ik`` and ``/plan_synchronized`` are upstream's functions, unchanged.
``/plan`` is upstream's ``_plan`` between an attach and a detach: a request may carry

* ``attached_spheres_base``: spheres ``(x, y, z, r)`` in the base frame, where a carried thing is at the start
  state of the request. They are written into the sphere slots of the link ``attached_object`` of the robot model
  (a fixed child of the hand; cuRobo's own mechanism for a grasped thing, which upstream's service does not use),
  for this one request. The planner then checks them against the scene along the whole path, and upstream's
  removal of the robot's own points from the scene removes the points of the carried thing with them;
* ``hold_orientation``: the orientation of the hand along the path is kept near the goal's (cuRobo's tool-pose
  criteria with a cost on the orientation at every step). The answer tells how far the hand's orientation is, at
  its worst waypoint, from the nearer of the start's and the goal's, measured by forward kinematics on the path
  that is returned; a path that goes further than ``hold_orientation_max_deg`` from both is refused as
  ``orientation_not_held``.

* ``observed_joint_positions``: the configuration the arm was in when the scene was seen, for a request whose
  start is another one. Upstream leaves the arm's own points out of a scene at the start of the plan; here they
  are left out at the configuration the cameras saw as well, so that the arm as it was seen is no obstacle.

A refusal (HTTP 422) is answered with a short body that names its kind, so that the client can read it whole.
One request is served at a time: the planner is one cached object and a carried thing is attached to it.

A fourth path, ``/friday/check`` (framework 0.23.0, :mod:`friday_agent.motion_check`), plans nothing: it is asked
whether a path the caller proposes is free, with the same world and the same carried thing. It is registered here
and written there; ``plan`` and everything it calls are what they were.

Nothing here reads a simulator. The scene is the points the request brings.

Imports of cuRobo, torch and FastAPI are made when they are needed, so that the host's tests can import the
module's plain functions without them.
"""

from __future__ import annotations

import argparse
import functools
import json
import logging
import os
import sys
import time
from typing import Any

import numpy as np

ATTACHED_LINK = "attached_object"
MAX_SPHERES = 4  # the slots of ATTACHED_LINK in cuRobo's description of the Panda
# The weight of the orientation along the path, relative to the goal's. With 1 a path with a carried thing among the
# points of a recorded scene went 5 to 10 degrees off (the collision terms outweigh it); with 20 the same requests
# stay within a degree (probes of 2026-11-20, agent-a-checks/2026-11-20-round-14/probe and offline/carry_debug.py).
HOLD_SCALE = 20.0
HOLD_MAX_DEG = 5.0
REFUSED_SCENE = ("scene contains no points in range", "scene contains only robot points")
_LOGGER = logging.getLogger(__name__)


# --------------------------------------------------------------------- plain functions (no GPU)
def spheres_of(value: Any, slots: int = MAX_SPHERES) -> np.ndarray | None:
    """The spheres of a request as an array (n, 4); ``None`` when it carries none; ``ValueError`` otherwise."""
    if value is None:
        return None
    try:
        spheres = np.asarray(value, dtype=np.float64)
    except (TypeError, ValueError) as error:
        raise ValueError("attached_spheres_base is a list of spheres (x, y, z, r)") from error
    if spheres.ndim != 2 or spheres.shape[1] != 4 or len(spheres) == 0:
        raise ValueError("attached_spheres_base is a list of spheres (x, y, z, r)")
    if len(spheres) > slots:
        raise ValueError(f"the robot model has room for {slots} spheres of a carried thing")
    if not np.all(np.isfinite(spheres)) or np.any(spheres[:, 3] <= 0.0) or np.any(spheres[:, 3] > 0.25) or np.any(np.linalg.norm(spheres[:, :3], axis=1) > 2.0):
        raise ValueError("a sphere of a carried thing is finite, within 2 m of the base and of a radius up to 0.25 m")
    return spheres


def rotation_deg(quaternions: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """The angle, in degrees, of the rotation from ``reference`` (w, x, y, z) to each of ``quaternions`` (N, 4)."""
    quaternions = np.asarray(quaternions, dtype=np.float64).reshape(-1, 4)
    reference = np.asarray(reference, dtype=np.float64).reshape(4)
    quaternions = quaternions / np.linalg.norm(quaternions, axis=1, keepdims=True)
    reference = reference / np.linalg.norm(reference)
    cosine = np.clip(np.abs(quaternions @ reference), 0.0, 1.0)
    return np.degrees(2.0 * np.arccos(cosine))


def hold_deviation_deg(quaternions: np.ndarray, start: np.ndarray, goal: np.ndarray) -> float:
    """How far the hand's orientation is, at its worst waypoint, from the nearer of the start's and the goal's (degrees).

    A start that is a few degrees off the goal's orientation makes the path turn by that much, which is reaching
    the goal and not losing the orientation. So a waypoint is judged against both ends and the nearer one counts.
    """
    return float(np.minimum(rotation_deg(quaternions, start), rotation_deg(quaternions, goal)).max())


def compact_refusal(detail: Any) -> tuple[int, dict[str, Any]]:
    """Upstream's refusal as a status and a short body: the kind first, so that 512 characters hold it.

    A scene without a usable point is not an answer of the planner about a motion: it is told as a request that
    could not be served (400), not as a refusal.
    """
    if isinstance(detail, dict):
        body: dict[str, Any] = {"failure_kind": str(detail.get("failure_kind") or "not_given")[:60], "message": str(detail.get("message") or "")[:200]}
        for name in ("start_state_feasible", "goal_state_feasible"):
            if isinstance(detail.get(name), bool):
                body[name] = detail[name]
        return 422, body
    text = str(detail)
    if any(mark in text for mark in REFUSED_SCENE):
        return 400, {"failure_kind": "empty_scene", "message": text[:200]}
    return 422, {"failure_kind": "not_given", "message": text[:200]}


# ------------------------------------------------------------------------------ the service
def _upstream() -> Any:
    from cap_harness.providers.curobo import service

    return service


@functools.lru_cache(maxsize=1)
def _models() -> tuple[Any, Any]:
    """The request and the answer of ``/plan``: upstream's, with Friday's entries. Made once."""
    upstream = _upstream()

    class PlanRequest(upstream.PlanRequest):
        attached_spheres_base: list[list[float]] | None = None
        hold_orientation: bool = False
        hold_orientation_max_deg: float = HOLD_MAX_DEG
        observed_joint_positions: dict[str, list[float]] | None = None

    class PlanResponse(upstream.PlanResponse):
        max_orientation_deviation_deg: float | None = None
        robot_points_removed_as_seen: int | None = None
        plan_wall_s: float | None = None

    return PlanRequest, PlanResponse


def _hand_quaternions(planner: Any, joints: np.ndarray) -> np.ndarray:
    import torch
    from curobo.types import JointState

    state = JointState.from_position(torch.as_tensor(np.asarray(joints), device="cuda", dtype=torch.float32).reshape(-1, len(planner.joint_names)), joint_names=list(planner.joint_names))
    frame = planner.tool_frames[0]
    return planner.compute_kinematics(state).tool_poses.to_dict()[frame].quaternion.detach().cpu().numpy().reshape(-1, 4)


def attach(planner: Any, request: Any, spheres: np.ndarray) -> None:
    """Write ``spheres`` (base frame, at the start state of ``request``) into the slots of the carried thing."""
    import torch
    from curobo._src.collision.attachment_manager import AttachmentManager
    from curobo.types import Pose

    upstream = _upstream()
    manager = AttachmentManager(kinematics=planner.kinematics, device_cfg=planner.device_cfg)
    tensor = torch.as_tensor(spheres, device="cuda", dtype=torch.float32)
    base = Pose(position=torch.zeros((1, 3), device="cuda"), quaternion=torch.as_tensor([[1.0, 0.0, 0.0, 0.0]], device="cuda"))
    manager.update(tensor, upstream._state(request, planner), link_name=ATTACHED_LINK, world_objects_pose_offset=base)


def detach(planner: Any) -> None:
    planner.kinematics.config.kinematics_config.reset_link_spheres(ATTACHED_LINK)


def attached_in_base(planner: Any, request: Any) -> np.ndarray:
    """Where the spheres of the carried thing are in the base frame at the start state of ``request`` (n, 4), by the robot model."""
    upstream = _upstream()
    params = planner.kinematics.config.kinematics_config
    slots = params.get_sphere_index_from_link_name(ATTACHED_LINK).detach().cpu().numpy()
    spheres = planner.compute_kinematics(upstream._state(request, planner)).robot_spheres.detach().cpu().numpy().reshape(-1, 4)
    return spheres[slots]


def without_arm_as_seen(request: Any, planner: Any) -> tuple[Any, int | None]:
    """``request`` with the points of the arm left out of its scene where the cameras saw the arm; how many they were.

    The spheres are those of the robot model at the observed configuration, widened as upstream widens them at the
    start of a plan. Nothing is attached at that moment: a carried thing of the request belongs to its start.
    """
    from cap_harness.providers.wire import decode_numpy, encode_numpy
    from fastapi import HTTPException

    upstream = _upstream()
    if request.observed_joint_positions is None or request.scene_points_base64 is None:
        return request, None
    seen = request.model_copy(update={"joint_positions": request.observed_joint_positions})
    upstream._validate(seen)
    points = np.asarray(decode_numpy(request.scene_points_base64), dtype=np.float32)
    spheres = np.asarray(planner.compute_kinematics(upstream._state(seen, planner)).robot_spheres.detach().cpu(), dtype=np.float64).reshape(-1, 4)
    kept = upstream._filter_robot_points(points, spheres, padding_m=max(float(request.voxel_size_m), upstream._ROBOT_SEGMENTATION_DISTANCE_M))
    if len(kept) == 0:
        raise HTTPException(status_code=400, detail={"failure_kind": "empty_scene", "message": "the scene holds only points of the arm as it was seen"})
    return request.model_copy(update={"scene_points_base64": encode_numpy(kept.astype(np.float32))}), int(len(points) - len(kept))


def plan(request: Any) -> Any:
    """Upstream's ``_plan`` for ``request``, with its carried thing attached and its orientation held for this one request."""
    from fastapi import HTTPException

    upstream = _upstream()
    _, PlanResponse = _models()
    upstream._validate(request)
    try:
        spheres = spheres_of(request.attached_spheres_base)
    except ValueError as error:
        raise HTTPException(status_code=400, detail={"failure_kind": "invalid_request", "message": str(error)}) from error
    planner = upstream._planner(request.model_copy(update={"scene_points_base64": None}))  # the cached planner; its world is set below
    # The solvers draw their starting guesses at random. Their seeds are set again for every request, so that the
    # same request gets the same answer whatever was asked before it (a validation and the execution after it ask
    # for the same thing; a frozen program has to behave the same way twice).
    planner.reset_seed()
    attached = held = False
    started = time.time()
    request, removed_as_seen = without_arm_as_seen(request, planner)
    try:
        if spheres is not None:
            attach(planner, request, spheres)
            attached = True
        if request.hold_orientation:
            from curobo._src.cost.tool_pose_criteria import ToolPoseCriteria

            criteria = ToolPoseCriteria(terminal_pose_axes_weight_factor=[1.0] * 6, non_terminal_pose_axes_weight_factor=[0.0, 0.0, 0.0, HOLD_SCALE, HOLD_SCALE, HOLD_SCALE])
            planner.update_tool_pose_criteria(dict.fromkeys(planner.tool_frames, criteria))
            held = True
        try:
            answer = upstream._plan(request)
        except HTTPException as refused:
            if refused.status_code != 422:
                raise
            status, body = compact_refusal(refused.detail)
            raise HTTPException(status_code=status, detail=body) from refused
        from cap_harness.providers.wire import decode_numpy

        way = decode_numpy(answer.joint_positions_base64)
        start = np.asarray(request.joint_positions[request.arm], dtype=np.float64).reshape(1, -1)
        along = _hand_quaternions(planner, way)
        deviation = hold_deviation_deg(along, _hand_quaternions(planner, start)[0], along[-1])
        if request.hold_orientation and deviation > float(request.hold_orientation_max_deg):
            raise HTTPException(
                status_code=422,
                detail={"failure_kind": "orientation_not_held", "message": f"the path takes the hand {deviation:.1f} degrees away from the orientations of its start and its goal", "max_orientation_deviation_deg": round(deviation, 2)},
            )
        return PlanResponse(
            joint_positions_base64=answer.joint_positions_base64,
            dt_s=answer.dt_s,
            max_orientation_deviation_deg=round(deviation, 3),
            robot_points_removed_as_seen=removed_as_seen,
            plan_wall_s=round(time.time() - started, 3),
        )
    finally:
        if held:
            from curobo._src.cost.tool_pose_criteria import ToolPoseCriteria

            planner.update_tool_pose_criteria({frame: ToolPoseCriteria() for frame in planner.tool_frames})
        if attached:
            detach(planner)


def about() -> dict[str, Any]:
    """What serves: the versions of what plans, and what a request may carry."""
    import torch
    import warp

    told: dict[str, Any] = {"service": "friday_agent.motion_service", "attached_link": ATTACHED_LINK, "attached_spheres": MAX_SPHERES, "hold_orientation_max_deg": HOLD_MAX_DEG, "torch": torch.__version__, "warp": warp.__version__}
    from friday_agent import motion_check

    told["check_path"] = motion_check.CHECK_PATH
    told["check_max_points"] = motion_check.MAX_POINTS
    try:
        from importlib.metadata import version

        told["curobo"] = version("nvidia_curobo")
    except Exception:  # noqa: BLE001 - told when it can be
        told["curobo"] = None
    try:
        from friday_agent import FRAMEWORK_VERSION

        told["framework"] = FRAMEWORK_VERSION
    except Exception:  # noqa: BLE001
        told["framework"] = None
    return told


def build_app() -> Any:
    from cap_harness.providers.curobo.wire import IK_PATH, PLAN_PATH, PLAN_SYNCHRONIZED_PATH
    from cap_harness.providers.service_runtime import install_service_runtime
    from fastapi import FastAPI

    upstream = _upstream()
    PlanRequest, PlanResponse = _models()
    app = FastAPI(title="Friday motion service (cuRobo V2 through ASPIRE v1's provider)")
    install_service_runtime(app, limit=1)  # one at a time: a carried thing is attached to the one cached planner

    # The annotations of this module are texts (`from __future__ import annotations`), and the web framework cannot
    # resolve a text that names a class of this function: without the class itself in `__annotations__` it would
    # take `request` for a query parameter and answer every request with 422. So the classes are set by hand.
    async def solve_ik(request):
        return await upstream._run_request(upstream._solve_ik, request)

    async def plan_route(request):
        return await upstream._run_request(plan, request)

    async def plan_synchronized(request):
        return await upstream._run_request(upstream._plan_synchronized, request)

    async def about_route():
        return about()

    from friday_agent import motion_check

    CheckRequest, CheckResponse = motion_check.models()

    async def check_route(request):
        return await upstream._run_request(motion_check.check, request)

    solve_ik.__annotations__ = {"request": upstream.IkRequest}
    plan_route.__annotations__ = {"request": PlanRequest}
    plan_synchronized.__annotations__ = {"request": upstream.SynchronizedPlanRequest}
    check_route.__annotations__ = {"request": CheckRequest}
    app.post(IK_PATH)(solve_ik)
    app.post(PLAN_PATH, response_model=PlanResponse)(plan_route)
    app.post(PLAN_SYNCHRONIZED_PATH, response_model=upstream.SynchronizedPlanResponse)(plan_synchronized)
    app.post(motion_check.CHECK_PATH, response_model=CheckResponse)(check_route)
    app.get("/friday/about")(about_route)
    return app


# ------------------------------------------------------------------------------ the self-test
def selftest() -> dict[str, Any]:
    """Plans on made-up points, in this process: what the service's own additions do. No simulator, no service."""
    from cap_harness.providers.wire import decode_numpy, encode_numpy
    from fastapi import HTTPException

    upstream = _upstream()
    PlanRequest, _ = _models()
    joints = [0.0, 0.196, 0.0, -2.618, 0.0, 2.942, 0.785]
    names = [f"robot0_joint{index}" for index in range(1, 8)]

    def request(position, quaternion, points=None, **more):
        return PlanRequest(
            base_frame="robot_base", model="panda", joint_positions={"primary": joints}, joint_names={"primary": names},
            base_transforms={"primary": np.eye(4).tolist()}, end_effector_links={"primary": "panda_hand"},
            scene_points_base64=None if points is None else encode_numpy(np.asarray(points, dtype=np.float32)), arm="primary",
            target=upstream.Target(type="pose", position=list(position), quaternion_wxyz=list(quaternion), frame="robot_base"), **more,
        )

    def ask(req):
        started = time.time()
        try:
            answer = plan(req)
            way = decode_numpy(answer.joint_positions_base64)
            return {"ok": True, "wall_s": round(time.time() - started, 3), "waypoints": int(len(way)), "max_orientation_deviation_deg": answer.max_orientation_deviation_deg, "way": way}
        except HTTPException as refused:
            return {"ok": False, "wall_s": round(time.time() - started, 3), "status": refused.status_code, "detail": refused.detail}

    out: dict[str, Any] = {"about": about()}
    started = time.time()
    planner = upstream._planner(request((0.5, 0.0, 0.4), (0.0, 1.0, 0.0, 0.0)))
    out["planner_build_s"] = round(time.time() - started, 1)
    start = upstream._state(request((0.5, 0.0, 0.4), (0.0, 1.0, 0.0, 0.0)), planner)
    hand = planner.compute_kinematics(start).tool_poses.to_dict()["panda_hand"]
    p0 = hand.position.detach().cpu().numpy().reshape(-1)
    q0 = hand.quaternion.detach().cpu().numpy().reshape(-1)
    gx, gy = np.meshgrid(np.arange(0.15, 1.0, 0.01), np.arange(-0.6, 0.6, 0.01))
    table_z = float(p0[2]) - 0.30
    table = np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, table_z)], axis=1)
    goal = (float(p0[0]) + 0.10, float(p0[1]) + 0.25, float(p0[2]) - 0.05)
    checks: dict[str, bool] = {}

    # 1. a free plan on a scene, and the same with the orientation held
    free = ask(request(goal, q0, table))
    held = ask(request(goal, q0, table, hold_orientation=True))
    out["free"], out["held"] = ({k: v for k, v in item.items() if k != "way"} for item in (free, held))
    checks["a free plan is found"] = free["ok"]
    checks["a held plan is found and turns the hand by less than 1 degree"] = held["ok"] and held["max_orientation_deviation_deg"] < 1.0

    # 2. a carried cylinder, given in the base frame: it is where it was said to be, and it is gone afterwards
    axis_z = np.array([2 * (q0[1] * q0[3] + q0[0] * q0[2]), 2 * (q0[2] * q0[3] - q0[0] * q0[1]), 1 - 2 * (q0[1] ** 2 + q0[2] ** 2)])
    radius = float(np.hypot(0.035, 0.025))
    carried = np.array([[*(p0 + axis_z * (0.045 + 0.05 * index)), radius] for index in range(4)])
    req = request(goal, q0, table, attached_spheres_base=carried.tolist())
    attach(planner, req, carried)
    found = attached_in_base(planner, req)
    detach(planner)
    after = attached_in_base(planner, req)
    out["attached_error_m"] = float(np.abs(found - carried).max())
    checks["the attached spheres are where the request put them (1 mm)"] = out["attached_error_m"] < 1e-3
    checks["after the request nothing is attached"] = bool((after[:, 3] < 0).all())

    # 3. a goal the bare hand reaches and the carried thing does not: the hand 0.15 above the table, the thing 0.24 long
    low = (goal[0], goal[1], table_z + 0.15)
    bare, with_thing = ask(request(low, q0, table)), ask(request(low, q0, table, attached_spheres_base=carried.tolist()))
    out["low_goal_bare"], out["low_goal_carried"] = ({k: v for k, v in item.items() if k != "way"} for item in (bare, with_thing))
    checks["the bare hand reaches the low goal"] = bare["ok"]
    checks["the same goal is refused with the carried thing, with a kind"] = (not with_thing["ok"]) and with_thing["status"] == 422 and isinstance(with_thing["detail"].get("failure_kind"), str)
    checks["a refusal leaves nothing attached"] = bool((attached_in_base(planner, req)[:, 3] < 0).all())

    # 4. a bar across the way that the bare hand passes over and the carried thing would hit: the carried path keeps clear of it
    bx, bz = np.meshgrid(np.arange(p0[0] - 0.25, p0[0] + 0.35, 0.01), np.arange(table_z, p0[2] - 0.12, 0.01))
    bar = np.stack([bx.ravel(), np.full(bx.size, p0[1] + 0.12), bz.ravel()], axis=1)
    scene = np.concatenate([table, bar])
    over = ask(request(goal, q0, scene, attached_spheres_base=carried.tolist(), hold_orientation=True))
    out["bar_carried"] = {k: v for k, v in over.items() if k != "way"}
    clearance = None
    if over["ok"]:
        attach(planner, req, carried)
        try:
            import torch
            from curobo.types import JointState

            state = JointState.from_position(torch.as_tensor(over["way"], device="cuda", dtype=torch.float32), joint_names=list(planner.joint_names))
            slots = planner.kinematics.config.kinematics_config.get_sphere_index_from_link_name(ATTACHED_LINK).detach().cpu().numpy()
            moving = planner.compute_kinematics(state).robot_spheres.detach().cpu().numpy().reshape(len(over["way"]), -1, 4)[:, slots, :]
            gaps = np.linalg.norm(moving[:, :, None, :3] - bar[None, None, :, :], axis=3) - moving[:, :, None, 3]
            clearance = float(gaps.min())
        finally:
            detach(planner)
    out["bar_clearance_of_the_carried_thing_m"] = clearance
    checks["with a bar in the way a carried path is found and the carried spheres never touch the bar"] = over["ok"] and clearance is not None and clearance > 0.0

    # 5. a request that brings too many spheres is refused before anything is planned
    try:
        plan(request(goal, q0, table, attached_spheres_base=np.tile(carried, (2, 1)).tolist()))
        checks["five or more spheres are refused as a request"] = False
    except HTTPException as refused:
        checks["five or more spheres are refused as a request"] = refused.status_code == 400
    out["checks"] = checks
    out["passed"] = all(checks.values())
    return out


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Friday's motion service on ASPIRE v1's cuRobo provider")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8118)
    parser.add_argument("--selftest", action="store_true", help="plan on made-up points in this process and say what held; no service is started")
    options = parser.parse_args(arguments)
    logging.basicConfig(level=os.environ.get("CAP_HARNESS_LOG_LEVEL", "INFO").upper(), format="%(levelname)s:%(name)s:%(message)s")
    if options.selftest:
        told = selftest()
        from friday_agent import motion_check

        told["check"] = motion_check.selftest()  # after the plans: what the plans said is not touched by it
        told["passed"] = bool(told["passed"] and told["check"]["passed"])
        print(json.dumps(told, indent=1, default=str))
        return 0 if told["passed"] else 1
    import uvicorn

    uvicorn.run(build_app(), host=options.host, port=options.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
