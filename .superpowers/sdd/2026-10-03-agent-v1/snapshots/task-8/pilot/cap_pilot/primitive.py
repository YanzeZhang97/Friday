"""The frozen manipulation primitive M(x, d) and its planner rollout R.

Stages (spec 5.2): grasp_plan, grasp_exec, lift, transport_plan, transport_exec, release, return.
All geometry is known (MuJoCo state); planning uses pyroki IK + kinematic collision checks; execution uses the
robosuite JOINT_POSITION delta controller with frozen gains (Scene).
"""
from __future__ import annotations
import time
import zlib
from dataclasses import dataclass, asdict
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.scene import Scene, WorldState, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld, CheckContext
from cap_pilot.planner import Planner, PlanResult, interpolate
from cap_pilot.layouts import GripperGeom, grasp_tcp_height_above_table, GRASP_MARGINS
from cap_pilot.release import sidestep, resting_on_table


def stable_seed(*parts) -> int:
    return zlib.crc32("|".join(str(p) for p in parts).encode()) & 0x7FFFFFFF


@dataclass(frozen=True)
class Dest:
    kind: str                 # "basket" | "region"
    name: str                 # "G" | "P"
    center_xy: tuple | None   # region centre (basket centre is read from the scene)
    half: float | None        # region half size


P_REGION = Dest("region", "P", (0.0, -0.30), 0.06)
G_BASKET = Dest("basket", "G", None, None)
BOX_LIKE = {"cream_cheese_1"}                      # scene-1 defaults; the executor reads the scene's config (SceneConfig.box_like)
CYLINDER_LIKE = {"alphabet_soup_1", "tomato_sauce_1"}
CYL_CLOSING_ANGLES = (0.0, np.pi / 4, np.pi / 2, 3 * np.pi / 4)
BOX_OFFSETS = (0.0, 0.02, -0.02)
PAD_HALF_THICKNESS = 0.004                  # finger pad box half thickness along the closing axis (panda_gripper.xml)


@dataclass
class PrimitiveParams:
    pregrasp_above_top: float = 0.10
    transport_z_above_table: float = 0.28
    basket_release_clearance: float = 0.03      # object bottom above the rim at release
    region_release_clearance: float = 0.01      # object bottom above the table at release
    fingertip_table_margin: float = 0.001
    hand_object_clearance: float = 0.006        # hand body above the object top at the grasp
    pad_overlap_margin: float = 0.004           # pad centre at least this far below the object top
    close_steps: int = 15
    contact_close_steps: int = 0                # > 0: slowed closing ramp with per-finger first-contact logging (amodal design Section 4); 0 = the binary close
    release_steps: int = 15
    release_sidestep: float = 0.01              # M-v3: hand step along the closing axis away from a pad that still touches after opening
    settle_steps: int = 20
    min_finger_opening_after_close: float = 0.004
    max_target_push_before_close: float = 0.03
    lift_min_rise: float = 0.08
    hold_drift_tol: float = 0.02
    side_effect_tol: float = 0.05
    topple_deg: float = 45.0
    grasp_plan_budget_s: float = 4.0
    transport_plan_budget_s: float = 3.0
    return_plan_budget_s: float = 2.0
    max_control_steps: int = 600
    motion_tol: float = 0.01
    motion_max_steps: int = 120
    exec_noise_std: float = 0.003
    carrot_step: float = 0.04                   # joint-space (max-norm) spacing of streamed waypoints, rad per control step
    max_lag: float = 0.08                       # hold the carrot when the tracking error exceeds this (rad)
    version: str = "M-v4"   # v2: transport IK plain solver first; v3: touch-guided release side step + re-check after the ascent (the scene-2 runs); v4: region check requires the object to rest on the table


@dataclass
class GraspCandidate:
    idx: int
    label: str
    closing_angle: float | None    # absolute closing-axis angle for cylinders; None = across the box short side
    offset_local: tuple            # offset along the box long axis (local frame), metres


@dataclass
class StageLog:
    name: str
    ok: bool
    wall: float
    detail: str = ""

    def d(self):
        return asdict(self)


@dataclass
class GraspPlan:
    cand: GraspCandidate
    hand_quat: np.ndarray
    q_pre: np.ndarray
    path_to_pre: list
    descent: list
    tcp_grasp: np.ndarray
    tcp_pre: np.ndarray
    stage: StageLog


@dataclass
class TransportPlan:
    path: list
    lowering: list
    tcp_release: np.ndarray
    tcp_above: np.ndarray
    hand_quat: np.ndarray      # hand orientation used above/at the destination (may differ from the grasp by a z-rotation)
    stage: StageLog


@dataclass
class RolloutRecord:
    grasp_ok: bool
    transport_ok: bool
    return_ok: bool
    all_ok: bool
    candidate_idx: int | None
    wall: float
    n_checks: int
    detail: str

    def d(self):
        return asdict(self)


@dataclass
class CallRecord:
    call_id: str
    obj: str
    dest: str
    success: bool
    failure_stage: str | None
    stages: list
    candidate_idx: int | None
    pre_poses: dict
    post_poses: dict
    pre_q: list
    post_q: list
    control_steps: int
    sim_seconds: float
    path_length_rad: float
    plan_wall: float
    n_ik: int
    n_checks: int
    side_effects: dict
    toppled: list
    off_table: list
    rollout: dict
    native_success: bool | None
    version: str
    plan_poses: dict | None = None      # poses the call was planned on (estimate) when they differ from pre_poses
    contact: dict | None = None         # contact log of the slowed closing (contact_close_steps > 0): agent-visible fields plus truth_body

    def d(self):
        return asdict(self)


def yaw_of(quat_wxyz, canonical_quat) -> float:
    rel = quat_wxyz_to_rot(quat_wxyz) * quat_wxyz_to_rot(canonical_quat).inv()
    return float(rel.as_euler("zyx")[0])


class Primitive:
    def __init__(self, scene: Scene, kin: Kin, world: KinematicWorld, planner: Planner, params: PrimitiveParams):
        self.s, self.k, self.w, self.pl, self.p = scene, kin, world, planner, params
        self.n_ik = 0
        self._last_fail: StageLog | None = None

    # ------------------------------------------------------------------ candidates and grasp geometry
    def is_box(self, obj: str) -> bool:
        return obj in self.s.config.box_like

    def candidates(self, obj: str) -> list:
        if self.is_box(obj):
            return [GraspCandidate(i, f"box_off{off:+.2f}", None, (off, 0.0)) for i, off in enumerate(BOX_OFFSETS)]
        return [GraspCandidate(i, f"cyl_ang{a:.2f}", float(a), (0.0, 0.0)) for i, a in enumerate(CYL_CLOSING_ANGLES)]

    def gripper_geom(self) -> GripperGeom:
        """Measured gripper geometry, shared with the layout generator and the feature computation."""
        return GripperGeom(finger_len=0.135, finger_w=0.03, hand_len=2 * self.w.HAND_HALF_LEN, hand_w=2 * self.w.HAND_HALF_W,
                           hand_bottom_above_tcp=self.w.HAND_BOTTOM_ABOVE_TCP, fingertip_below_pad=self.w.FINGERTIP_BELOW_PAD)

    def grasp_height(self, obj: str) -> float:
        assert (self.p.fingertip_table_margin, self.p.hand_object_clearance, self.p.pad_overlap_margin) == \
            (GRASP_MARGINS["fingertip_table"], GRASP_MARGINS["hand_object"], GRASP_MARGINS["pad_overlap"])
        info = self.s.objects[obj]
        return self.s.table_top + grasp_tcp_height_above_table(info.height, self.is_box(obj), self.gripper_geom())

    def grasp_geometry(self, obj: str, obj_pose, cand: GraspCandidate):
        """Returns (tcp_grasp, tcp_pre, closing_angle) for a candidate on an object at obj_pose."""
        pos, quat = obj_pose
        info = self.s.objects[obj]
        if self.is_box(obj):
            yaw_obj = yaw_of(quat, info.canonical_quat)
            closing = yaw_obj + np.pi / 2                      # across the short side (box long axis = local x)
            c, s_ = np.cos(yaw_obj), np.sin(yaw_obj)
            off = np.array([cand.offset_local[0] * c - cand.offset_local[1] * s_,
                            cand.offset_local[0] * s_ + cand.offset_local[1] * c])
        else:
            closing = cand.closing_angle
            off = np.zeros(2)
        tcp = np.array([pos[0] + off[0], pos[1] + off[1], self.grasp_height(obj)])
        pre = tcp.copy()
        pre[2] = self.s.table_top + info.height + self.p.pregrasp_above_top
        return tcp, pre, float(closing)

    def _ik(self, tcp, hq, prev=None, init=None):
        self.n_ik += 1
        return self.k.ik_tcp(tcp, hq, prev=prev, init=init)

    def _best_pregrasp_ik(self, pre, closing, ctx):
        """Try both hand orientations of the closing line and several IK seeds; return (IKResult, hand_quat) nearest the home wrist."""
        best = None
        for hq in (self.k.hand_quat_topdown(closing), self.k.hand_quat_topdown(closing + np.pi)):
            for init in [None] + self.k.SEEDS:
                r = self._ik(pre, hq, init=init)
                if not r.ok or not self.w.check(r.q, ctx).free:
                    continue
                if best is None or abs(r.q[6] - self.s.home_q[6]) < abs(best[0].q[6] - self.s.home_q[6]):
                    best = (r, hq)
                break
        return best

    # ------------------------------------------------------------------ planning stages
    def plan_grasp(self, state: WorldState, obj: str, q_start, seed: int) -> GraspPlan | None:
        t0 = time.time()
        ctx = CheckContext(poses=state.poses)
        ctx_desc = CheckContext(poses=state.poses, target=obj)
        tried = []
        for cand in self.candidates(obj):
            tcp, pre, closing = self.grasp_geometry(obj, state.poses[obj], cand)
            best = self._best_pregrasp_ik(pre, closing, ctx)
            if best is None:
                tried.append(f"{cand.label}:no_pregrasp")
                continue
            r_pre, hq = best
            desc = self.pl.cartesian_path(pre, tcp, hq, r_pre.q, ctx_desc)
            if desc.path is None:
                tried.append(f"{cand.label}:{desc.method}")
                continue
            remaining = self.p.grasp_plan_budget_s - (time.time() - t0)
            if remaining <= 0:
                tried.append("budget_exhausted")
                break
            approach = self.pl.plan(q_start, r_pre.q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table,
                                    budget_s=remaining, seed=seed)
            if approach.path is None:
                tried.append(f"{cand.label}:{approach.method}")
                continue
            return GraspPlan(cand, hq, r_pre.q, approach.path, desc.path, tcp, pre,
                             StageLog("grasp_plan", True, time.time() - t0, f"{cand.label};approach={approach.method};tried={tried}"))
        self._last_fail = StageLog("grasp_plan", False, time.time() - t0, ";".join(tried) or "no_candidates")
        return None

    def dest_geometry(self, obj: str, dest: Dest, tcp_grasp_z: float):
        bottom_to_tcp = tcp_grasp_z - self.s.table_top
        if dest.kind == "basket":
            c, _, _ = self.s.contain_region()
            center = c[:2]
            release_z = self.s.basket_rim_z + self.p.basket_release_clearance + bottom_to_tcp
        else:
            center = np.asarray(dest.center_xy, float)
            release_z = self.s.table_top + self.p.region_release_clearance + bottom_to_tcp
        above = np.array([center[0], center[1], self.s.table_top + self.p.transport_z_above_table])
        return above, np.array([center[0], center[1], release_z])

    DEST_YAW_OFFSETS = (0.0, np.pi, np.pi / 2, -np.pi / 2)   # placement yaw is free at P and in the basket

    def plan_transport(self, state: WorldState, obj: str, dest: Dest, q_start, rel, tcp_grasp_z: float, hq, seed: int) -> TransportPlan | None:
        t0 = time.time()
        ctx = CheckContext(poses=state.poses, attached=obj, attached_rel=rel, finger_opening=0.0)
        above, release = self.dest_geometry(obj, dest, tcp_grasp_z)
        tried = []
        for rot in self.DEST_YAW_OFFSETS:
            hq_d = rot_to_quat_wxyz(Rot.from_euler("z", rot) * quat_wxyz_to_rot(hq))
            r_above = None
            # plain solver first (the destination is far from the lift configuration, so a velocity-cost solve seeded
            # there under-reaches), then the velocity-cost solver from the start, then the fixed seeds
            attempts = [dict(), dict(prev=q_start)] + [dict(init=sd) for sd in self.k.SEEDS]
            for kw in attempts:
                r = self._ik(above, hq_d, **kw)
                if r.ok and self.w.check(r.q, ctx).free:
                    r_above = r
                    break
            if r_above is None:
                tried.append(f"rot{rot:+.2f}:no_ik")
                continue
            remaining = self.p.transport_plan_budget_s - (time.time() - t0)
            if remaining <= 0:
                tried.append("budget_exhausted")
                break
            path = self.pl.plan(q_start, r_above.q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table,
                                budget_s=remaining, seed=seed)
            if path.path is None:
                tried.append(f"rot{rot:+.2f}:{path.method}")
                continue
            low = self.pl.cartesian_path(above, release, hq_d, r_above.q, ctx)
            if low.path is None:
                tried.append(f"rot{rot:+.2f}:lowering:{low.method}")
                continue
            return TransportPlan(path.path, low.path, release, above, hq_d,
                                 StageLog("transport_plan", True, time.time() - t0, f"rot{rot:+.2f};{path.method};tried={tried}"))
        self._last_fail = StageLog("transport_plan", False, time.time() - t0, ";".join(tried))
        return None

    def plan_return(self, state: WorldState, q_from, seed: int) -> PlanResult:
        ctx = CheckContext(poses=state.poses)
        return self.pl.plan(q_from, self.s.home_q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table,
                            budget_s=self.p.return_plan_budget_s, seed=seed)

    # ------------------------------------------------------------------ nominal edits (no physics)
    def nominal_state(self, state: WorldState, obj: str, dest: Dest) -> WorldState:
        poses = dict(state.poses)
        info = self.s.objects[obj]
        if dest.kind == "region":
            poses[obj] = (np.array([dest.center_xy[0], dest.center_xy[1], info.rest_z]), info.canonical_quat.copy())
        else:
            c, _, _ = self.s.contain_region()
            poses[obj] = (np.array([c[0], c[1], self.s.objects["basket_1"].rest_z + 0.03 + info.height / 2]), info.canonical_quat.copy())
        return WorldState(poses, self.s.home_q.copy())

    def nominal_rel(self, obj: str, state: WorldState, hq, tcp_grasp) -> tuple:
        """Object pose in the hand frame if the grasp lands exactly at tcp_grasp with hand orientation hq."""
        pos, quat = state.poses[obj]
        Rh = quat_wxyz_to_rot(hq)
        hand_pos = np.asarray(tcp_grasp) - Rh.apply([0.0, 0.0, self.k.HAND_TO_TCP])
        return (Rh.inv().apply(pos - hand_pos), rot_to_quat_wxyz(Rh.inv() * quat_wxyz_to_rot(quat)))

    def rollout(self, state: WorldState, obj: str, dest: Dest, seed: int) -> RolloutRecord:
        """Planner rollout R: planning stages only, on the known geometry of `state`, without physics."""
        t0 = time.time()
        c0 = self.pl.n_checks
        gp = self.plan_grasp(state, obj, state.robot_q, seed)
        if gp is None:
            return RolloutRecord(False, False, False, False, None, time.time() - t0, self.pl.n_checks - c0, self._last_fail.detail)
        rel = self.nominal_rel(obj, state, gp.hand_quat, gp.tcp_grasp)
        lift = gp.tcp_grasp.copy()
        lift[2] = self.s.table_top + self.p.transport_z_above_table
        r_lift = self._ik(lift, gp.hand_quat, prev=gp.descent[-1])
        st_lifted = WorldState(dict(state.poses), r_lift.q)
        tp = self.plan_transport(st_lifted, obj, dest, r_lift.q, rel, float(gp.tcp_grasp[2]), gp.hand_quat, seed)
        if tp is None:
            return RolloutRecord(True, False, False, False, gp.cand.idx, time.time() - t0, self.pl.n_checks - c0, self._last_fail.detail)
        post = self.nominal_state(state, obj, dest)
        rp = self.plan_return(post, tp.lowering[-1], seed)
        ok = rp.path is not None
        return RolloutRecord(True, True, ok, ok, gp.cand.idx, time.time() - t0, self.pl.n_checks - c0,
                             f"{gp.stage.detail}|{tp.stage.detail}|{rp.method}")

    # ------------------------------------------------------------------ execution helpers
    def _move(self, q_target, rng, budget: int) -> int:
        q_target = np.asarray(q_target, float) + rng.normal(0.0, self.p.exec_noise_std, 7)
        steps = 0
        limit = min(self.p.motion_max_steps, max(0, budget))
        while steps < limit:
            err = q_target - self.s.robot_q()
            if np.abs(err).max() < self.p.motion_tol and steps > 0:
                break
            self.s.step(err * self.s.control_freq, self.s.grip_cmd)
            steps += 1
        return steps

    def _exec_path(self, path, rng, budget: int):
        """Stream the path as a moving carrot (one control step per dense waypoint, bounded lag), then converge."""
        used, length = 0, 0.0
        dense = []
        for a, b in zip(path[:-1], path[1:]):
            a, b = np.asarray(a, float), np.asarray(b, float)
            length += float(np.linalg.norm(b - a))
            dense += interpolate(a, b, self.p.carrot_step)[1:]
        i = 0
        while i < len(dense) and used < budget:
            target = dense[i] + rng.normal(0.0, self.p.exec_noise_std, 7)
            err = target - self.s.robot_q()
            self.s.step(err * self.s.control_freq, self.s.grip_cmd)
            used += 1
            if np.abs(err).max() <= self.p.max_lag:
                i += 1
        if path:
            used += self._move(np.asarray(path[-1], float), rng, budget - used)
        return used, length

    def _gripper(self, close: bool, steps: int) -> int:
        for _ in range(steps):
            self.s.step(np.zeros(7), 1.0 if close else -1.0)
        return steps

    def _close_with_contacts(self, steps: int, obj: str | None = None):
        """Close the fingers along a linear ramp of `steps` control steps and log, per finger, the first control step with a
        contact and the pad's inner-face xy then (robot kinematics only). Returns (steps, log). `truth_*` keys are diagnostics
        for the analysis (the intended object's true xy when the ramp starts, the bodies touched); the learner never reads them."""
        s = self.s
        log = {"steps": int(steps), "first_step": [None, None], "face_xy": [None, None], "truth_body": [None, None],
               "truth_xy_at_close": (None if obj is None else s.object_pose(obj)[0][:2].tolist()),
               "contact_at_start": [bool(c) for c in s.finger_contacts()], "u_xy": None, "gap_final": None, "held_after_lift": False}
        for t in range(steps):
            s.set_grip_ramp(1.0 - 2.0 * (t + 1) / steps)
            s.step(np.zeros(7), 0.0)
            p1, p2 = s.pad_xy(); u = (p1 - p2) / max(float(np.linalg.norm(p1 - p2)), 1e-9)
            touched = s.finger_contacts()
            for i in range(2):
                if log["first_step"][i] is None and touched[i]:
                    sign = 1.0 if i == 0 else -1.0
                    log["first_step"][i] = t
                    log["face_xy"][i] = ((p1 if i == 0 else p2) - sign * PAD_HALF_THICKNESS * u).tolist()
                    log["truth_body"][i] = touched[i][0]
        s.grip_cmd = 1.0
        p1, p2 = s.pad_xy(); u = (p1 - p2) / max(float(np.linalg.norm(p1 - p2)), 1e-9)
        log["u_xy"] = u.tolist(); log["gap_final"] = float((p1 - p2) @ u - 2.0 * PAD_HALF_THICKNESS)
        return steps, log

    def _hold_drift(self, obj: str, rel) -> float:
        hp, hq = self.s.hand_pose()
        op, _ = self.s.object_pose(obj)
        expected = hp + quat_wxyz_to_rot(hq).apply(rel[0])
        return float(np.linalg.norm(op - expected))

    def _side_effects(self, pre_poses, obj: str):
        out, toppled, off = {}, [], []
        for n in self.s.movable:
            if n == obj:
                continue
            p, _ = self.s.object_pose(n)
            out[n] = float(np.linalg.norm(p[:2] - pre_poses[n][0][:2]))
            if self.s.tilt_deg(n) > self.p.topple_deg:
                toppled.append(n)
            if p[2] < self.s.table_top - 0.05:
                off.append(n)
        return out, toppled, off

    def dest_check(self, obj: str, dest: Dest, pos) -> bool:
        pos = np.asarray(pos, float)
        if dest.kind == "basket":
            c, R, half = self.s.contain_region()
            size = np.abs(R @ half)
            lb, ub = c - size, c + size
            lb[2] -= 0.01
            return bool(np.all(pos > lb) and np.all(pos < ub))
        return bool(np.all(np.abs(pos[:2] - np.asarray(dest.center_xy)) < dest.half) and resting_on_table(float(pos[2]), self.s.table_top, self.s.objects[obj].height))

    # ------------------------------------------------------------------ the M call
    def execute(self, obj: str, dest: Dest, call_id: str, rng, plan_state: WorldState | None = None) -> CallRecord:
        """Execute M(obj, dest). Planning uses `plan_state` (the agent's estimate) when given, physics and all outcome
        checks use the true simulator state."""
        s, p = self.s, self.p
        ik0, ck0 = self.n_ik, self.pl.n_checks
        state0 = s.world_state()
        pstate = plan_state if plan_state is not None else state0
        pre_poses = {n: (v[0].copy(), v[1].copy()) for n, v in state0.poses.items()}
        plan_poses = None if plan_state is None else {n: [v[0].tolist(), v[1].tolist()] for n, v in pstate.poses.items()}
        pre_q = s.robot_q()
        stages: list[StageLog] = []
        steps, length, t_plan = 0, 0.0, 0.0
        cand_idx = None
        contact = None
        roll = self.rollout(WorldState(dict(pstate.poses), pre_q), obj, dest, seed=stable_seed(call_id, "R")).d()

        def finish(success: bool, stage_name: str | None) -> CallRecord:
            post = s.world_state()
            se, top, off = self._side_effects(pre_poses, obj)
            try:
                native = s.native_success()
            except Exception:
                native = None
            return CallRecord(call_id, obj, dest.name, bool(success), None if success else stage_name, [x.d() for x in stages], cand_idx,
                              {n: [v[0].tolist(), v[1].tolist()] for n, v in pre_poses.items()},
                              {n: [v[0].tolist(), v[1].tolist()] for n, v in post.poses.items()},
                              pre_q.tolist(), post.robot_q.tolist(), int(steps), steps / s.control_freq, float(length), float(t_plan),
                              self.n_ik - ik0, self.pl.n_checks - ck0, se, top, off, roll, native, p.version, plan_poses, contact)

        # 1 grasp_plan (on the planning state)
        gp = self.plan_grasp(WorldState(dict(pstate.poses), pre_q), obj, pre_q, seed=stable_seed(call_id, "g"))
        if gp is None:
            stages.append(self._last_fail); t_plan += self._last_fail.wall
            return finish(False, "grasp_plan")
        stages.append(gp.stage); t_plan += gp.stage.wall; cand_idx = gp.cand.idx
        # 2 grasp_exec
        t0 = time.time()
        obj_before = s.object_pose(obj)[0].copy()
        u, l = self._exec_path(gp.path_to_pre, rng, p.max_control_steps - steps); steps += u; length += l
        u, l = self._exec_path(gp.descent, rng, p.max_control_steps - steps); steps += u; length += l
        pushed = float(np.linalg.norm(s.object_pose(obj)[0][:2] - obj_before[:2]))
        if p.contact_close_steps > 0:
            u_c, contact = self._close_with_contacts(p.contact_close_steps, obj); steps += u_c
        else:
            steps += self._gripper(True, p.close_steps)
        opening = s.finger_opening()
        ok = opening > p.min_finger_opening_after_close and pushed < p.max_target_push_before_close
        stages.append(StageLog("grasp_exec", ok, time.time() - t0, f"opening={opening:.4f} pushed={pushed:.4f}"))
        if not ok:
            self._gripper(False, p.release_steps)
            return finish(False, "grasp_exec")
        # 3 lift (vertical retreat; IK only, the grasp state is already achieved)
        t0 = time.time()
        hp, hq_now = s.hand_pose()
        op, oq = s.object_pose(obj)
        Rh = quat_wxyz_to_rot(hq_now)
        rel = (Rh.inv().apply(op - hp), rot_to_quat_wxyz(Rh.inv() * quat_wxyz_to_rot(oq)))
        lift = gp.tcp_grasp.copy(); lift[2] = s.table_top + p.transport_z_above_table
        asc = self.pl.cartesian_path(self.k.fk_tcp(s.robot_q()), lift, gp.hand_quat, s.robot_q(), None)
        lift_path = asc.path if asc.path is not None else [s.robot_q(), self._ik(lift, gp.hand_quat, prev=s.robot_q()).q]
        u, l = self._exec_path(lift_path, rng, p.max_control_steps - steps); steps += u; length += l
        if contact is not None:
            contact["held_after_lift"] = bool(s.finger_opening() > p.min_finger_opening_after_close)
        rise = float(s.object_pose(obj)[0][2] - obj_before[2]); drift = self._hold_drift(obj, rel)
        ok = rise > p.lift_min_rise and drift < p.hold_drift_tol
        stages.append(StageLog("lift", ok, time.time() - t0, f"rise={rise:.3f} drift={drift:.3f}"))
        if not ok:
            self._gripper(False, p.release_steps)
            return finish(False, "lift")
        # 4 transport_plan (other objects as estimated; the held object's pose comes from the attachment)
        st = WorldState(dict(pstate.poses), s.robot_q())
        tp = self.plan_transport(st, obj, dest, s.robot_q(), rel, float(gp.tcp_grasp[2]), gp.hand_quat, seed=stable_seed(call_id, "t"))
        if tp is None:
            stages.append(self._last_fail); t_plan += self._last_fail.wall
            self._gripper(False, p.release_steps)
            return finish(False, "transport_plan")
        stages.append(tp.stage); t_plan += tp.stage.wall
        # 5 transport_exec
        t0 = time.time()
        u, l = self._exec_path(tp.path, rng, p.max_control_steps - steps); steps += u; length += l
        u, l = self._exec_path(tp.lowering, rng, p.max_control_steps - steps); steps += u; length += l
        drift = self._hold_drift(obj, rel)
        ok = drift < p.hold_drift_tol and steps < p.max_control_steps
        stages.append(StageLog("transport_exec", ok, time.time() - t0, f"drift={drift:.3f} steps={steps}"))
        if not ok:
            self._gripper(False, p.release_steps)
            return finish(False, "transport_exec")
        # 6 release (M-v3): open and settle; if a pad still touches something (an object gripped off-centre, e.g. at a gabled top,
        #   leans on the open pad), step the hand 1 cm along the closing axis away from that pad and settle again; if the object is
        #   still not in the destination, perform the ascent the return stage does anyway and check once more
        t0 = time.time()
        steps += self._gripper(False, p.release_steps)
        for _ in range(p.settle_steps):
            s.step(np.zeros(7), -1.0)
        steps += p.settle_steps
        touching = s.finger_contacts(); did_sidestep = False; side_note = ""
        p1, p2 = s.pad_xy(); u_pad = (p1 - p2) / max(float(np.linalg.norm(p1 - p2)), 1e-9)
        shift = sidestep([bool(t) for t in touching], u_pad, p.release_sidestep)
        if shift is not None:
            side_note = f" touching={[bool(t) for t in touching]}"
            tcp_now = self.k.fk_tcp(s.robot_q()); r_side = self._ik(tcp_now + np.array([shift[0], shift[1], 0.0]), s.hand_pose()[1], prev=s.robot_q())
            if r_side.ok:
                steps += self._move(r_side.q, rng, p.max_control_steps - steps); did_sidestep = True
                for _ in range(p.settle_steps):
                    s.step(np.zeros(7), -1.0)
                steps += p.settle_steps
            else:
                side_note += " sidestep_ik_failed"
        asc = self.pl.cartesian_path(self.k.fk_tcp(s.robot_q()), tp.tcp_above, tp.hand_quat, s.robot_q(), None)
        ascended = False
        pos = s.object_pose(obj)[0]; speed = s.object_speed(obj)
        ok = self.dest_check(obj, dest, pos) and speed < 0.02
        if not ok and asc.path is not None:
            u, l = self._exec_path(asc.path, rng, p.max_control_steps - steps); steps += u; length += l; ascended = True
            for _ in range(p.settle_steps):
                s.step(np.zeros(7), -1.0)
            steps += p.settle_steps
            pos = s.object_pose(obj)[0]; speed = s.object_speed(obj)
            ok = self.dest_check(obj, dest, pos) and speed < 0.02
        stages.append(StageLog("release", ok, time.time() - t0, f"pos={np.round(pos, 3).tolist()} speed={speed:.3f} sidestep={did_sidestep} ascended={ascended}{side_note}"))
        if not ok:
            return finish(False, "release")
        # 7 return (other objects as estimated; the released object where the robot put it)
        t0 = time.time()
        ret_poses = dict(pstate.poses)
        ret_poses[obj] = s.object_pose(obj)
        st = WorldState(ret_poses, s.robot_q())
        q_up = asc.path[-1] if asc.path is not None else s.robot_q()
        rp = self.plan_return(st, q_up, seed=stable_seed(call_id, "r"))
        t_plan += rp.wall
        if rp.path is None:
            stages.append(StageLog("return", False, time.time() - t0, rp.method))
            return finish(False, "return")
        if asc.path is not None and not ascended:
            u, l = self._exec_path(asc.path, rng, p.max_control_steps - steps); steps += u; length += l
        u, l = self._exec_path(rp.path, rng, p.max_control_steps - steps); steps += u; length += l
        home_err = float(np.abs(s.robot_q() - s.home_q).max())
        in_dest = self.dest_check(obj, dest, s.object_pose(obj)[0])
        ok = home_err < 0.05 and steps <= p.max_control_steps and in_dest
        stages.append(StageLog("return", ok, time.time() - t0, f"home_err={home_err:.3f} steps={steps} in_dest={in_dest}"))
        return finish(ok, None if ok else "return")
