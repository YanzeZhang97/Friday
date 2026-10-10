"""Hand-written drawer skills on the pilot's planner and executor (design notes Section 4): open(D, q_target), close(D) and place_in(X, D).

`DrawerPrimitive` subclasses the frozen `Primitive`: the pick-and-place machinery is reused unchanged, the drawer destination is added by
overriding the destination geometry, the nominal edit and the destination check; the open and close skills are new methods that use the
parent's IK, planner and execution helpers. Planning poses the drawer joints through `ArticulatedWorld.joints`; whoever calls a skill
decides what opening the planner believes (the truth under known geometry, W2's estimate in the probe). Stage logs name the five phase
classes of the memory spec (pre | engage | actuate | release | post) in their `phase` field. Truth is never read here except in the
`eval` block of the returned record, which the evaluation writer keeps apart from the agent-visible fields."""
from __future__ import annotations
import time
from contextlib import contextmanager
from collections import Counter
from dataclasses import dataclass, asdict, field
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.scene import WorldState, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.collision import CheckContext
from cap_pilot.planner import interpolate
from cap_pilot.primitive import Primitive, PrimitiveParams, Dest, StageLog, stable_seed
from cap_pilot.release import resting_on_table
from cap_pilot.kitchen.scene_kitchen import KitchenScene
from cap_pilot.kitchen.world import ArticulatedWorld

PHASE = {"open_plan": "pre", "approach": "pre", "engage": "engage", "actuate": "actuate", "release": "release", "return": "release", "post": "post",
         "close_plan": "pre", "push": "actuate"}


@dataclass
class DrawerParams:
    standoff: float = 0.06                   # pregrasp distance from the handle bar along the approach direction (m)
    approach_opening: float = 0.05           # finger opening during the approach to the bar (m); 0.08 = fully open (the K0 / E-V1 runs), 0.05 lets the fingers pass between the neighbouring bars
    pitches: tuple = (0.0, 0.35, 0.7)        # approach pitch below horizontal (rad); 0 = horizontal, the pads close vertically on the bar
    close_steps: int = 20                    # gripper closing steps on the bar
    extra_close_steps: int = 20              # more closing steps while the opening is still wide
    hold_opening: tuple = (0.008, 0.026)     # finger opening consistent with holding the 16 mm bar (m)
    retreat: float = 0.05                    # retreat along the approach direction after release (m)
    push_overshoot: float = 0.010            # push this far beyond the closed position (the stop is at +0.01)
    push_contact_gap: float = 0.002          # fingertips start this far from the bar
    stall_window: int = 20                   # control steps over which progress is measured
    stall_progress: float = 0.002            # minimal TCP progress over the window (m), else "stalled"
    slip_steps: int = 6                      # consecutive steps without the hold before "slipped"
    pull_step: float = 0.01                  # waypoint spacing along the pull / push (m)
    motion_carrot_step: float = 0.015        # joint-space carrot spacing for the pull / push (rad per control step; the parent uses 0.04)
    release_clearance_above_floor: float = 0.075   # object bottom above the drawer floor at release: above the walls, a drop-in
    release_outward: float = 0.025           # release point shifted outward from the region centre (m): clears the bar above with the hand turned across the drawer, keeps a long box inside the cavity (the top-level K0 / E-V1 runs used 0)
    q_open_target: float = -0.15
    version: str = "D-v1.2"      # D-v1.1 (2026-10-09 22:20): blocker bookkeeping added to the open / close planners; motions unchanged. D-v1.2 (2026-10-10): the place criterion option below; the truth block renamed truth_eval; no planning or motion change
    place_criterion: str = "resting"      # "resting": the frozen E-V1 check (on the floor within the release tolerance); "closable": D-b of 2026-10-10 (inside, not in the way of closing)
    cavity_height: float = 0.060          # the drawer cavity's inner height (design Section 1: about 6 cm)
    closable_margin_top: float = 0.005    # the highest corner must stay this far below the cavity ceiling
    closable_margin_xy: float = 0.010     # the interior footprint = the region box widened by this
    closable_floor_tol: float = 0.010     # no corner more than this below the floor top


def hand_quat_facing(approach, closing) -> np.ndarray:
    """Hand z along `approach` (fingertips lead), fingers closing along `closing` (made perpendicular); wxyz."""
    z = np.asarray(approach, float); z = z / np.linalg.norm(z)
    y = np.asarray(closing, float); y = y - (y @ z) * z; y = y / np.linalg.norm(y)
    x = np.cross(y, z)
    return rot_to_quat_wxyz(Rot.from_matrix(np.stack([x, y, z], axis=1)))


@dataclass
class OpenPlan:
    level: str
    q0: float
    q_target: float
    pitch: float
    flip: float
    hand_quat: np.ndarray
    tcp_bar: np.ndarray
    tcp_pre: np.ndarray
    q_pre: np.ndarray
    path_to_pre: list
    approach: list
    motion: list                 # pull (open) or push (close) configurations
    motion_qs: list              # the drawer opening assumed at each motion waypoint
    stage: StageLog


@dataclass
class SkillRecord:
    call_id: str
    skill: str                   # open | close
    level: str
    q_planned: float             # the opening the planner believed before the skill
    q_target: float
    success: bool                # the executor's own stage checks (agent-visible), not the truth
    failure_stage: str | None
    stages: list
    control_steps: int
    sim_seconds: float
    plan_wall: float
    monitor: dict                # the monitored motion: steps, stalled, slipped, w1_dq (hand displacement along the axis while engaged)
    side_effects: dict           # truth: displacement of every other object (m); kept apart in eval by the writer
    toppled: list
    truth_eval: dict             # truth block: q before / after, LIBERO criteria (renamed from `eval` 2026-10-10, A-0030 / A-0031: truth kept apart)
    version: str

    def d(self):
        return asdict(self)


class DrawerPrimitive(Primitive):
    def __init__(self, scene: KitchenScene, kin, world: ArticulatedWorld, planner, params: PrimitiveParams, dparams: DrawerParams | None = None):
        super().__init__(scene, kin, world, planner, params)
        self.dp = dparams or DrawerParams()
        self.cab = scene.cabinet

    # ------------------------------------------------------------------ geometry helpers
    def outward(self) -> np.ndarray:
        return -self.cab.axis

    def approach_axes(self, pitch: float):
        """(approach direction, closing axis) for a pitch below horizontal: the hand comes from outside the drawer, pads closing vertically."""
        inward = self.cab.axis
        a = np.cos(pitch) * inward - np.sin(pitch) * np.array([0.0, 0.0, 1.0])
        c = np.cos(pitch) * np.array([0.0, 0.0, 1.0]) + np.sin(pitch) * inward
        return a, c

    @contextmanager
    def _posed(self, level: str, q: float, grasped: bool):
        saved_q, saved_g = dict(self.w.joints), self.w.grasped_level
        self.w.joints[level] = float(q); self.w.grasped_level = level if grasped else None
        try:
            yield
        finally:
            self.w.joints = saved_q; self.w.grasped_level = saved_g

    def bar_half_along(self, level: str, direction) -> float:
        lo, hi = self.cab.drawers[level].bar_aabb0
        return float(abs((hi - lo) @ np.asarray(direction)) / 2)

    # ------------------------------------------------------------------ planning
    def riders(self, level: str, q: float, poses: dict) -> list:
        """Objects inside the drawer's region box at opening q: they move with the drawer (the drawer's effect on its contents)."""
        c = self.cab.region_center(level, q); half = self.cab.drawers[level].region_half
        out = []
        for n, (p, _) in poses.items():
            if abs(p[0] - c[0]) < half[0] and abs(p[1] - c[1]) < half[1] and abs(p[2] - c[2]) < half[2] + 0.03:
                out.append(n)
        return out

    def _note_blockers(self, pairs) -> None:
        """Bookkeeping for the preparation rules (Amendment 6): which movable objects a colliding configuration touches, by geom / body name
        prefix. Never changes a planning decision."""
        if not hasattr(self, "_blockers"):
            self._blockers = Counter()
        for n1, n2, _ in pairs:
            for name in self.s.movable:
                if n1.startswith(name) or n2.startswith(name):
                    self._blockers[name] += 1

    def _blockers_tag(self) -> str:
        bl = getattr(self, "_blockers", None)
        return (";blockers=" + ",".join(f"{n}:{c}" for n, c in bl.most_common())) if bl else ""

    def _name_cartesian_blockers(self, p_from, p_to, hq, q_init, ctx, method: str) -> None:
        """After the planner's straight segment failed at step k of n, re-check the steps up to k to name the colliding objects (bookkeeping
        only; called inside the drawer's posed context)."""
        try:
            k, n = (int(v) for v in method.split("@")[1].split("/"))
        except (IndexError, ValueError):
            return
        q = np.asarray(q_init, float); p_from = np.asarray(p_from, float); p_to = np.asarray(p_to, float)
        for i in range(1, min(k, n - 1) + 1):
            r = self._ik(p_from + (p_to - p_from) * (i / (n - 1)), hq, init=q)
            if not r.ok:
                return
            res = self.w.check(r.q, ctx)
            if not res.free:
                self._note_blockers(res.pairs); return
            q = r.q

    def _straight_motion(self, level: str, q_cfg, hq, tcp_from, direction, length: float, q_from: float, q_to: float, poses: dict, finger_opening: float):
        """Straight TCP line of `length` along `direction`; the drawer opening moves linearly from q_from to q_to with the hand, and so do the
        objects inside it; each waypoint checked with the gripper exempt from contacts with this drawer. Returns (configurations, drawer
        openings, failure or None)."""
        n = max(2, int(np.ceil(length / self.dp.pull_step)) + 1)
        q = np.asarray(q_cfg, float); path = [q]; qs = [q_from]
        lo, hi = self.cab.drawers[level].range
        riders = self.riders(level, q_from, poses)
        for i in range(1, n):
            t = i / (n - 1)
            tcp = tcp_from + direction * length * t
            qd = float(np.clip(q_from + (q_to - q_from) * t, lo, hi))
            r = self.k.ik_tcp(tcp, hq, prev=q); self.n_ik += 1
            if not (r.pos_err < 0.006 and r.ang_err_deg < 4.0 and self.k.within_limits(r.q)):
                return None, None, f"ik_fail@{i}/{n}"
            if np.abs(r.q - q).max() > self.pl.max_joint_jump:
                return None, None, f"jump@{i}/{n}"
            moved = dict(poses)
            for nm in riders:
                p0, qq = poses[nm]
                moved[nm] = (np.asarray(p0, float) + self.cab.axis * (qd - q_from), qq)
            ctx = CheckContext(poses=moved, finger_opening=finger_opening)
            with self._posed(level, qd, True):
                free = self.pl._free(r.q, ctx)
                if not free:
                    self._note_blockers(self.w.check(r.q, ctx).pairs)
            if not free:
                return None, None, f"collision@{i}/{n}"
            path.append(r.q); qs.append(qd); q = r.q
        return path, qs, None

    def plan_open(self, level: str, q0: float, q_target: float, q_start, seed: int, poses: dict) -> OpenPlan | None:
        t0 = time.time()
        bar = self.cab.bar_pos(level, q0)
        ctx = CheckContext(poses=poses, finger_opening=self.dp.approach_opening)
        tried = []
        self._blockers = Counter()
        for pitch in self.dp.pitches:
            a, c = self.approach_axes(pitch)
            for flip in (1.0, -1.0):
                hq = hand_quat_facing(a, flip * c)
                pre = bar - a * self.dp.standoff
                best = None
                with self._posed(level, q0, False):
                    for init in [None] + self.k.SEEDS:
                        r = self._ik(pre, hq, init=init)
                        if r.ok:
                            res = self.w.check(r.q, ctx)
                            if res.free:
                                best = r; break
                            self._note_blockers(res.pairs)
                tag = f"p{pitch:.2f}f{flip:+.0f}"
                if best is None:
                    tried.append(f"{tag}:no_pregrasp"); continue
                with self._posed(level, q0, True):
                    desc = self.pl.cartesian_path(pre, bar, hq, best.q, ctx, step=0.005)
                    if desc.path is None:
                        self._name_cartesian_blockers(pre, bar, hq, best.q, ctx, desc.method)
                if desc.path is None:
                    tried.append(f"{tag}:{desc.method}"); continue
                length = q0 - q_target
                pull, qs, fail = self._straight_motion(level, desc.path[-1], hq, bar, self.outward(), length, q0, q_target, poses, 0.016)
                if pull is None:
                    tried.append(f"{tag}:pull_{fail}"); continue
                with self._posed(level, q0, False):
                    app = self.pl.plan(q_start, best.q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table, budget_s=self.p.grasp_plan_budget_s, seed=seed)
                if app.path is None:
                    tried.append(f"{tag}:{app.method}"); continue
                self.last_open_blockers = dict(self._blockers)
                return OpenPlan(level, q0, q_target, pitch, flip, hq, bar, pre, best.q, app.path, desc.path, pull, qs,
                                StageLog("open_plan", True, time.time() - t0, f"{tag};approach={app.method};tried={tried}"))
        self.last_open_blockers = dict(self._blockers)
        self._last_fail = StageLog("open_plan", False, time.time() - t0, (";".join(tried) or "no_candidates") + self._blockers_tag())
        return None

    def plan_close(self, level: str, q0: float, q_start, seed: int, poses: dict) -> OpenPlan | None:
        """Push the handle bar inward with the closed gripper until the stop."""
        t0 = time.time()
        bar = self.cab.bar_pos(level, q0)
        ctx = CheckContext(poses=poses, finger_opening=0.0)
        tried = []
        self._blockers = Counter()
        lo, hi = self.cab.drawers[level].range
        for pitch in self.dp.pitches:
            a, c = self.approach_axes(pitch)
            for flip in (1.0, -1.0):
                hq = hand_quat_facing(a, flip * c)
                contact = bar - a * (self.w.FINGERTIP_BELOW_PAD + self.bar_half_along(level, a) + self.dp.push_contact_gap)
                pre = contact - a * self.dp.standoff
                best = None
                with self._posed(level, q0, False):
                    for init in [None] + self.k.SEEDS:
                        r = self._ik(pre, hq, init=init)
                        if r.ok:
                            res = self.w.check(r.q, ctx)
                            if res.free:
                                best = r; break
                            self._note_blockers(res.pairs)
                tag = f"p{pitch:.2f}f{flip:+.0f}"
                if best is None:
                    tried.append(f"{tag}:no_prepush"); continue
                with self._posed(level, q0, True):
                    desc = self.pl.cartesian_path(pre, contact, hq, best.q, ctx, step=0.005)
                    if desc.path is None:
                        self._name_cartesian_blockers(pre, contact, hq, best.q, ctx, desc.method)
                if desc.path is None:
                    tried.append(f"{tag}:{desc.method}"); continue
                length = (hi - q0) + self.dp.push_overshoot          # to the stop and a little beyond (the stop ends the motion)
                push, qs, fail = self._straight_motion(level, desc.path[-1], hq, contact, self.cab.axis, length, q0, hi, poses, 0.0)
                if push is None:
                    tried.append(f"{tag}:push_{fail}"); continue
                with self._posed(level, q0, False):
                    app = self.pl.plan(q_start, best.q, ctx, lift_z=self.s.table_top + self.p.transport_z_above_table, budget_s=self.p.grasp_plan_budget_s, seed=seed)
                if app.path is None:
                    tried.append(f"{tag}:{app.method}"); continue
                self.last_close_blockers = dict(self._blockers)
                return OpenPlan(level, q0, hi, pitch, flip, hq, contact, pre, best.q, app.path, desc.path, push, qs,
                                StageLog("close_plan", True, time.time() - t0, f"{tag};approach={app.method};tried={tried}"))
        self.last_close_blockers = dict(self._blockers)
        self._last_fail = StageLog("close_plan", False, time.time() - t0, (";".join(tried) or "no_candidates") + self._blockers_tag())
        return None

    # ------------------------------------------------------------------ execution helpers
    def _tcp_now(self) -> np.ndarray:
        hp, hq = self.s.hand_pose()
        return hp + quat_wxyz_to_rot(hq).apply([0.0, 0.0, self.k.HAND_TO_TCP])

    def _engaged(self, level: str, pushing: bool) -> bool:
        """Pulling: the fingers are closed on something the size of the bar (the opening stays in the hold band; contacts flicker in the
        simulator and are logged, not required). Pushing: a finger touches the drawer."""
        body = self.s.level_body_name(level)
        touching = [any(b == body for b in t) for t in self.s.finger_contacts()]
        if pushing:
            return any(touching)
        o = self.s.finger_opening()
        return self.dp.hold_opening[0] <= o <= self.dp.hold_opening[1]

    def _exec_monitored(self, path, rng, budget: int, level: str, pushing: bool) -> dict:
        """Stream `path` as the parent's carrot, logging per control step the hand's displacement along the drawer axis while engaged (W1),
        stopping on a stall (no TCP progress over the window while the carrot is held) or a slip (the hold lost for `slip_steps` steps)."""
        axis = self.cab.axis
        dense = []
        for a, b in zip(path[:-1], path[1:]):
            dense += interpolate(np.asarray(a, float), np.asarray(b, float), self.dp.motion_carrot_step)[1:]
        i, used, dq, hold_steps, lost, touch_steps = 0, 0, 0.0, 0, 0, 0
        body = self.s.level_body_name(level)
        tcp_prev = self._tcp_now(); tcp_start = tcp_prev.copy(); tcp_first_engaged = None; tcp_last_engaged = None
        proj_hist = [float(tcp_prev @ axis)]
        stalled = slipped = False
        while i < len(dense) and used < budget:
            target = dense[i] + rng.normal(0.0, self.p.exec_noise_std, 7)
            err = target - self.s.robot_q()
            self.s.step(err * self.s.control_freq, self.s.grip_cmd)
            used += 1
            if np.abs(err).max() <= self.p.max_lag:
                i += 1
            tcp = self._tcp_now()
            eng = self._engaged(level, pushing)
            touch_steps += int(all(any(b == body for b in t) for t in self.s.finger_contacts()))
            if eng:
                dq += float((tcp - tcp_prev) @ axis); hold_steps += 1; lost = 0
                if tcp_first_engaged is None:
                    tcp_first_engaged = tcp_start.copy() if used == 1 else tcp_prev.copy()   # engaged from the start: anchor before the first step
                tcp_last_engaged = tcp.copy()
            else:
                lost += 1
                if not pushing and lost >= self.dp.slip_steps:
                    slipped = True; break
            tcp_prev = tcp
            proj_hist.append(float(tcp @ axis))
            if used >= self.dp.stall_window and abs(proj_hist[-1] - proj_hist[-1 - self.dp.stall_window]) < self.dp.stall_progress and np.abs(err).max() > self.p.max_lag:
                stalled = True; break
        # converge on the last waypoint while still engaged (the parent's _exec_path does this in _move): the arm lags the carrot by up to
        # max_lag, and the drawer follows the hand during this settling, so the displacement must be counted to the end
        if dense and not stalled and not slipped:
            target = np.asarray(dense[-1], float); conv = 0
            while conv < self.p.motion_max_steps and used < budget:
                err = target - self.s.robot_q()
                if np.abs(err).max() < self.p.motion_tol and conv > 0:
                    break
                self.s.step(err * self.s.control_freq, self.s.grip_cmd); used += 1; conv += 1
                tcp = self._tcp_now()
                if self._engaged(level, pushing):
                    dq += float((tcp - tcp_prev) @ axis); hold_steps += 1
                    tcp_first_engaged = tcp.copy() if tcp_first_engaged is None else tcp_first_engaged
                    tcp_last_engaged = tcp.copy()
                tcp_prev = tcp
        gross = None if tcp_first_engaged is None else float((tcp_last_engaged - tcp_first_engaged) @ axis)
        # W1: the hand's displacement along the axis between the first and the last engaged step (a slip resets nothing: the integrated
        # displacement over engaged steps is kept beside it as `w1_dq_integrated`); when never engaged, W1 is 0
        w1 = dq if gross is None or slipped else gross
        return {"steps": used, "waypoints_reached": i, "n_waypoints": len(dense), "stalled": stalled, "slipped": slipped, "hold_steps": hold_steps, "touch_steps": touch_steps,
                "w1_dq": w1, "w1_dq_integrated": dq, "w1_dq_gross": gross, "tcp_start": tcp_start.tolist(), "tcp_end": self._tcp_now().tolist()}

    def _set_opening(self, opening: float, steps: int = 15) -> int:
        """Set the gripper's ramp so that the fingers settle at `opening` (0.08 fully open); robosuite's ramp is linear in the opening."""
        a = float(np.clip(2.0 * opening / 0.08 - 1.0, -1.0, 1.0))
        self.s.set_grip_ramp(a)
        for _ in range(steps):
            self.s.step(np.zeros(7), 0.0)
        return steps

    def _close_on_bar(self) -> int:
        steps = self._gripper(True, self.dp.close_steps)
        extra = 0
        while self.s.finger_opening() > 0.03 and extra < self.dp.extra_close_steps:
            steps += self._gripper(True, 1); extra += 1
        return steps

    # ------------------------------------------------------------------ the skills
    def execute_open(self, level: str, q_target: float, call_id: str, rng, q_planned: float, poses_plan: dict | None = None) -> SkillRecord:
        return self._execute_drawer("open", level, q_target, call_id, rng, q_planned, poses_plan)

    def execute_close(self, level: str, call_id: str, rng, q_planned: float, poses_plan: dict | None = None) -> SkillRecord:
        return self._execute_drawer("close", level, self.cab.drawers[level].range[1], call_id, rng, q_planned, poses_plan)

    def _execute_drawer(self, skill: str, level: str, q_target: float, call_id: str, rng, q_planned: float, poses_plan: dict | None) -> SkillRecord:
        s, p, dp = self.s, self.p, self.dp
        pushing = skill == "close"
        state0 = s.world_state()
        poses = poses_plan if poses_plan is not None else dict(state0.poses)
        pre_poses = {n: (v[0].copy(), v[1].copy()) for n, v in state0.poses.items()}
        q_truth0 = s.drawer_q(level)
        stages, steps, t_plan = [], 0, 0.0
        monitor = {}

        def finish(success, stage_name):
            se, top, _ = self._side_effects(pre_poses, "__none__")
            q1 = s.drawer_q(level)
            ev = {"q_before": q_truth0, "q_after": q1, "is_open": bool(q1 < -0.14), "is_closed": bool(q1 > 0.0), "drawer_state": s.drawer_state()}
            return SkillRecord(call_id, skill, level, float(q_planned), float(q_target), bool(success), None if success else stage_name,
                               [x.d() | {"phase": PHASE.get(x.name, "")} for x in stages], int(steps), steps / s.control_freq, float(t_plan), monitor, se, top, ev, dp.version)

        seed = stable_seed(call_id, skill)
        plan = self.plan_open(level, q_planned, q_target, s.robot_q(), seed, poses) if not pushing else self.plan_close(level, q_planned, s.robot_q(), seed, poses)
        if plan is None:
            stages.append(self._last_fail); t_plan += self._last_fail.wall
            return finish(False, self._last_fail.name)
        stages.append(plan.stage); t_plan += plan.stage.wall
        # pre: to the pregrasp, then the approach to the bar (fingers open for the pull, closed for the push)
        t0 = time.time()
        if pushing:
            steps += self._gripper(True, p.close_steps)
        else:
            steps += self._set_opening(dp.approach_opening)
        u, _ = self._exec_path(plan.path_to_pre, rng, p.max_control_steps - steps); steps += u
        u, _ = self._exec_path(plan.approach, rng, p.max_control_steps - steps); steps += u
        tcp_err = float(np.linalg.norm(self._tcp_now() - plan.tcp_bar))
        stages.append(StageLog("approach", tcp_err < 0.02, time.time() - t0, f"tcp_err={tcp_err:.4f}"))
        if tcp_err >= 0.02:
            if not pushing:
                steps += self._gripper(False, p.release_steps)
            steps += self._retreat_home(plan, level, rng, steps, stages)
            return finish(False, "approach")
        # engage: close on the bar (open) or confirm the fingertips touch it (close)
        t0 = time.time()
        if not pushing:
            steps += self._close_on_bar()
        opening = s.finger_opening(); touching = s.finger_contacts()
        body = s.level_body_name(level)
        eng = True if pushing else (all(any(b == body for b in t) for t in touching) and dp.hold_opening[0] <= opening <= dp.hold_opening[1])
        stages.append(StageLog("engage", eng, time.time() - t0, f"opening={opening:.4f} touching={[bool(t) for t in touching]}"))
        if not eng:
            steps += self._gripper(False, p.release_steps)
            steps += self._retreat_home(plan, level, rng, steps, stages)
            return finish(False, "engage")
        # actuate: the monitored pull / push
        t0 = time.time()
        monitor = self._exec_monitored(plan.motion, rng, p.max_control_steps - steps, level, pushing); steps += monitor["steps"]
        if pushing:
            # W1 for a push: the hand's displacement along the axis past the planned contact point (the robot's own kinematics against the
            # believed bar position); the contact-based displacement is kept beside it
            monitor["w1_dq_contact"] = monitor["w1_dq"]
            monitor["w1_dq"] = float(max(0.0, (np.asarray(monitor["tcp_end"]) - plan.tcp_bar) @ self.cab.axis))
        reached = monitor["waypoints_reached"] >= monitor["n_waypoints"] - 1
        ok = (not monitor["slipped"]) and (reached or monitor["stalled"]) if pushing else (not monitor["slipped"]) and reached
        stages.append(StageLog("actuate", ok, time.time() - t0, f"reached={monitor['waypoints_reached']}/{monitor['n_waypoints']} stalled={monitor['stalled']} slipped={monitor['slipped']} w1_dq={monitor['w1_dq']:+.4f}"))
        # release: open the fingers, retreat, return home (the planner believes the drawer where the hand left it: q_planned + W1's displacement)
        steps += self._gripper(False, p.release_steps)
        steps += self._retreat_home(plan, level, rng, steps, stages, q_believed=float(np.clip(q_planned + monitor["w1_dq"], *self.cab.drawers[level].range)))
        home_err = float(np.abs(s.robot_q() - s.home_q).max())
        success = ok and home_err < 0.05 and steps <= p.max_control_steps
        return finish(success, None if success else ("actuate" if not ok else "return"))

    def _retreat_home(self, plan: OpenPlan, level: str, rng, steps_so_far: int, stages: list, q_believed: float | None = None) -> int:
        t0 = time.time(); s, p = self.s, self.p
        a, _ = self.approach_axes(plan.pitch)
        tcp = self._tcp_now()
        back = self.pl.cartesian_path(tcp, tcp - a * self.dp.retreat, plan.hand_quat, s.robot_q(), None, step=0.01)
        steps = 0
        if back.path is not None:
            u, _ = self._exec_path(back.path, rng, p.max_control_steps - steps_so_far); steps += u
        qb = plan.q0 if q_believed is None else q_believed
        with self._posed(level, qb, False):
            rp = self.pl.plan(s.robot_q(), s.home_q, CheckContext(poses=s.world_state().poses), lift_z=s.table_top + p.transport_z_above_table,
                              budget_s=p.return_plan_budget_s, seed=stable_seed(plan.level, "ret", steps_so_far))
        if rp.path is None:
            stages.append(StageLog("return", False, time.time() - t0, f"retreat={back.method};{rp.method}"))
            return steps
        u, _ = self._exec_path(rp.path, rng, p.max_control_steps - steps_so_far - steps); steps += u
        home_err = float(np.abs(s.robot_q() - s.home_q).max())
        stages.append(StageLog("return", home_err < 0.05, time.time() - t0, f"retreat={back.method};{rp.method};home_err={home_err:.3f}"))
        return steps

    # ------------------------------------------------------------------ place_in: the parent's pick-and-place with a drawer destination
    def dest_geometry(self, obj: str, dest: Dest, tcp_grasp_z: float):
        if dest.kind != "drawer":
            return super().dest_geometry(obj, dest, tcp_grasp_z)
        dr = self.cab.drawers[dest.name]
        c = self.cab.region_center(dest.name, self.w.joints[dest.name]) + self.outward() * self.dp.release_outward
        bottom_to_tcp = tcp_grasp_z - self.s.table_top
        release_z = dr.floor_top_z + self.dp.release_clearance_above_floor + bottom_to_tcp
        above = np.array([c[0], c[1], self.s.table_top + self.p.transport_z_above_table])
        return above, np.array([c[0], c[1], release_z])

    def nominal_state(self, state: WorldState, obj: str, dest: Dest) -> WorldState:
        if dest.kind != "drawer":
            return super().nominal_state(state, obj, dest)
        poses = dict(state.poses)
        info = self.s.objects[obj]
        dr = self.cab.drawers[dest.name]
        c = self.cab.region_center(dest.name, self.w.joints[dest.name]) + self.outward() * self.dp.release_outward
        poses[obj] = (np.array([c[0], c[1], dr.floor_top_z + self.s.object_rest_offset(obj)]), info.canonical_quat.copy())
        return WorldState(poses, self.s.home_q.copy())

    def dest_check(self, obj: str, dest: Dest, pos) -> bool:
        if dest.kind != "drawer":
            return super().dest_check(obj, dest, pos)
        pos = np.asarray(pos, float)
        if self.dp.place_criterion == "closable":
            return self.closable_inside(obj, dest.name, pos, self.s.object_pose(obj)[1])
        return self.resting_inside(obj, dest.name, pos)

    def resting_inside(self, obj: str, level: str, pos) -> bool:
        """The frozen E-V1 criterion (pre-declaration Section 5): inside the region box and resting on the drawer floor within the release tolerance."""
        pos = np.asarray(pos, float)
        c, half = self.s.region_box(level)
        dr = self.cab.drawers[level]
        inside = bool(np.all(np.abs(pos[:2] - c[:2]) < half[:2]) and pos[2] < c[2] + half[2] + 0.02 and pos[2] > dr.floor_top_z - 0.01)
        return inside and resting_on_table(float(pos[2]), dr.floor_top_z, self.s.objects[obj].height)

    def closable_inside(self, obj: str, level: str, pos, quat) -> bool:
        """D-b (the user, 2026-10-10: a placement counts when it does not get in the way of closing): every corner of X's box (measured half
        extents and height, the given pose) lies within the drawer's interior footprint (the region box widened by closable_margin_xy) at the
        current opening, no corner more than closable_floor_tol below the floor top, and the highest corner at least closable_margin_top below the
        cavity ceiling (floor top + cavity_height). What X rests on (floor, hidden object, wall) does not matter."""
        info = self.s.objects[obj]
        c, half = self.s.region_box(level)
        dr = self.cab.drawers[level]
        R = quat_wxyz_to_rot(np.asarray(quat, float)).as_matrix()
        hx, hy, hz = float(info.half_xy[0]), float(info.half_xy[1]), float(info.height) / 2
        corners = np.array([[sx * hx, sy * hy, sz * hz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) @ R.T + np.asarray(pos, float)
        fp_ok = bool(np.all(np.abs(corners[:, 0] - c[0]) < half[0] + self.dp.closable_margin_xy) and np.all(np.abs(corners[:, 1] - c[1]) < half[1] + self.dp.closable_margin_xy))
        z_ok = bool(corners[:, 2].min() > dr.floor_top_z - self.dp.closable_floor_tol and corners[:, 2].max() < dr.floor_top_z + self.dp.cavity_height - self.dp.closable_margin_top)
        return fp_ok and z_ok


def drawer_dest(level: str) -> Dest:
    return Dest("drawer", level, None, None)
