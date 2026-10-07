"""Exact-geometry capability predicates: candidate x object x stage margins with killer attribution, no path planning.

The gripper's own collision geoms (hand, fingers, pads, fully open) are placed directly at each candidate grasp pose on
a scratch MjData and exact convex-hull distances (mj_geomDistance) are taken against every object's collision geoms
and the table at several heights along the descent. Thresholds are the executor's own eps values. Reach is one plain
IK solve per pose (tagged separately). Transport is destination reachability plus release clearance with the object
attached. Interventions are evaluated as edits of the world state (relocate O to P) with the same evaluator.
"""
from __future__ import annotations
import copy
import time
from dataclasses import dataclass, field
import numpy as np
import mujoco
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.scene import Scene, WorldState, MOVABLE, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.kinematics import Kin
from cap_pilot.primitive import Primitive, Dest, P_REGION, G_BASKET

THRESH = {"finger_object": 0.005, "hand_object": 0.005, "finger_table": 0.001, "hand_table": 0.005, "target_fit": 0.0,
          "release_object": 0.005, "limit_margin": 0.02}
DESCENT_HEIGHTS = (0.0, 0.01, 0.02, 0.03, 0.05, 0.07, 0.10)     # metres above the grasp TCP height, clipped at pregrasp


@dataclass
class CandidateEval:
    idx: int
    label: str
    closing_angle: float
    tcp: np.ndarray
    per_object: dict                 # object -> {"finger": d, "hand": d}   (min over descent heights)
    table: dict                      # {"finger": d, "hand": d}
    target_fit: float                # min gripper-target distance over the descent (negative = penetration)
    reach_margin: float | None       # min joint-limit margin of the best grasp/pregrasp IK, None if no solution
    hand_quat: np.ndarray | None
    killers: list = field(default_factory=list)   # (type, name)
    alive: bool = False
    margin: float = -np.inf          # min over ALL predicates of (value - threshold)
    margin_objects: float = np.inf   # min over neighbour clearances only (the obstruction margin)


@dataclass
class Evaluation:
    obj: str
    dest: str
    candidates: list
    alive: list
    best_idx: int | None
    best_margin: float
    transport_ok: bool
    transport_killers: list
    wall: float

    @property
    def feasible(self) -> bool:
        return bool(self.alive) and self.transport_ok

    def summary(self) -> dict:
        return {"obj": self.obj, "dest": self.dest, "feasible": self.feasible, "alive": self.alive, "best_idx": self.best_idx,
                "best_margin": self.best_margin, "transport_ok": self.transport_ok, "transport_killers": self.transport_killers,
                "killers": {c.idx: c.killers for c in self.candidates if not c.alive}, "wall": self.wall}


def diagnose_from_candidates(cands: list) -> dict:
    """Pure killer-set logic. cands: dicts/objects with idx, alive, killers. Relocation can only remove object killers."""
    get = lambda c, k: c[k] if isinstance(c, dict) else getattr(c, k)
    if any(get(c, "alive") for c in cands):
        return {"situation": "capable", "common_object_killers": []}
    rescuable = []
    for c in cands:
        ks = get(c, "killers")
        if ks and all(t == "object" for t, _ in ks):
            rescuable.append(sorted({n for _, n in ks}))
    if not rescuable:
        return {"situation": "multi_or_infeasible", "common_object_killers": [], "min_hitting_set": None}
    singles = sorted({ks[0] for ks in rescuable if len(ks) == 1})
    if singles:
        return {"situation": "candidate_one_step", "common_object_killers": singles, "min_hitting_set": 1}
    return {"situation": "multi_or_infeasible", "common_object_killers": [], "min_hitting_set": min(len(ks) for ks in rescuable)}


class PredicateEvaluator:
    def __init__(self, scene: Scene, kin: Kin, prim: Primitive):
        self.s, self.k, self.prim = scene, kin, prim
        self.m = copy.copy(scene.model)
        self.d = mujoco.MjData(self.m)
        m = self.m
        bname = lambda g: mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or ""
        active = lambda g: bool(m.geom_contype[g] or m.geom_conaffinity[g])
        self.hand_geoms = [g for g in range(m.ngeom) if bname(g) in ("robot0_right_hand", "gripper0_right_gripper") and active(g)]
        self.finger_geoms = [g for g in range(m.ngeom) if bname(g).startswith("gripper0") and bname(g) not in ("gripper0_right_gripper", "gripper0_eef") and active(g)]
        self.grip_geoms = self.hand_geoms + self.finger_geoms
        self.table_geoms = [g for g in range(m.ngeom) if bname(g) == "living_room_table_col" and active(g)]
        self.obj_geoms = {n: list(scene.objects[n].geom_ids) for n in MOVABLE}
        self.obj_adr = {n: scene.objects[n].joint_adr for n in MOVABLE}
        # gripper geom offsets in the hand frame, fingers fully open
        d = self.d
        d.qpos[:] = scene.data.qpos
        d.qpos[scene.finger_adr] = [0.04, -0.04]
        mujoco.mj_kinematics(m, d)
        hp, hq = d.xpos[scene.hand_body].copy(), d.xquat[scene.hand_body].copy()
        Rh = quat_wxyz_to_rot(hq).as_matrix()
        self.rel = {g: (Rh.T @ (d.geom_xpos[g] - hp), Rh.T @ d.geom_xmat[g].reshape(3, 3)) for g in self.grip_geoms}
        self._fromto = np.zeros(6)
        self.n_dist = 0

    # ------------------------------------------------------------------ posing
    def _pose_objects(self, poses: dict, attached: tuple | None = None) -> None:
        m, d = self.m, self.d
        for n, (p, q) in poses.items():
            a = self.obj_adr[n]
            d.qpos[a:a + 3] = p
            d.qpos[a + 3:a + 7] = q
        if attached is not None:
            n, p, q = attached
            a = self.obj_adr[n]
            d.qpos[a:a + 3] = p
            d.qpos[a + 3:a + 7] = q
        mujoco.mj_kinematics(m, d)

    def _place_gripper(self, hand_pos, R) -> None:
        d = self.d
        for g in self.grip_geoms:
            off, Rg = self.rel[g]
            d.geom_xpos[g] = hand_pos + R @ off
            d.geom_xmat[g] = (R @ Rg).reshape(9)

    def _min_dist(self, geoms_a, geoms_b, distmax: float = 0.15) -> float:
        m, d = self.m, self.d
        best = distmax
        for ga in geoms_a:
            pa = d.geom_xpos[ga]
            for gb in geoms_b:
                if np.abs(d.geom_xpos[gb] - pa).max() > distmax + 0.12:    # cheap AABB-style prefilter
                    continue
                self.n_dist += 1
                dist = mujoco.mj_geomDistance(m, d, ga, gb, distmax, self._fromto)
                if dist < best:
                    best = dist
        return float(best)

    # ------------------------------------------------------------------ predicates
    def _reach(self, tcp, closing) -> tuple:
        """Best plain-IK solution over the two hand orientations of the closing line; returns (margin, hand_quat)."""
        best = (None, None)
        for hq in (self.k.hand_quat_topdown(closing), self.k.hand_quat_topdown(closing + np.pi)):
            r = self.k.ik_tcp(tcp, hq)
            if r.pos_err < 0.005 and r.ang_err_deg < 3.0:
                margin = float(min((r.q - self.k.lower).min(), (self.k.upper - r.q).min()))
                if best[0] is None or margin > best[0]:
                    best = (margin, hq)
        return best

    def evaluate(self, state: WorldState, obj: str, dest: Dest, heights=DESCENT_HEIGHTS) -> Evaluation:
        t0 = time.time()
        poses = state.poses
        others = [n for n in MOVABLE if n != obj]
        info = self.s.objects[obj]
        pre_z = self.s.table_top + info.height + self.prim.p.pregrasp_above_top
        cands = []
        for cand in self.prim.candidates(obj):
            tcp, pre, closing = self.prim.grasp_geometry(obj, poses[obj], cand)
            R = quat_wxyz_to_rot(self.k.hand_quat_topdown(closing)).as_matrix()
            per = {n: {"finger": 0.15, "hand": 0.15} for n in others}
            table = {"finger": 0.15, "hand": 0.15}
            fit = 0.15
            self._pose_objects(poses)
            for h in heights:
                z = min(tcp[2] + h, pre_z)
                hand_pos = np.array([tcp[0], tcp[1], z]) - R @ np.array([0.0, 0.0, self.k.HAND_TO_TCP])
                self._place_gripper(hand_pos, R)
                for n in others:
                    per[n]["finger"] = min(per[n]["finger"], self._min_dist(self.finger_geoms, self.obj_geoms[n]))
                    per[n]["hand"] = min(per[n]["hand"], self._min_dist(self.hand_geoms, self.obj_geoms[n]))
                table["finger"] = min(table["finger"], self._min_dist(self.finger_geoms, self.table_geoms))
                table["hand"] = min(table["hand"], self._min_dist(self.hand_geoms, self.table_geoms))
                fit = min(fit, self._min_dist(self.grip_geoms, self.obj_geoms[obj]))
            reach_margin, hq = self._reach(tcp, closing)
            if hq is not None:
                pre_margin, _ = self._reach(pre, closing)
                reach_margin = None if pre_margin is None else min(reach_margin, pre_margin)
            c = CandidateEval(cand.idx, cand.label, float(closing), tcp, per, table, fit, reach_margin, hq)
            margins = []
            obj_margins = []
            for n in others:
                mf = per[n]["finger"] - THRESH["finger_object"]; mh = per[n]["hand"] - THRESH["hand_object"]
                margins += [mf, mh]; obj_margins += [mf, mh]
                if mf < 0 or mh < 0:
                    c.killers.append(("object", n))
            c.margin_objects = float(min(obj_margins)) if obj_margins else 0.15
            mt = min(table["finger"] - THRESH["finger_table"], table["hand"] - THRESH["hand_table"]); margins.append(mt)
            if mt < 0:
                c.killers.append(("table", "table"))
            margins.append(fit - THRESH["target_fit"])
            if fit < THRESH["target_fit"]:
                c.killers.append(("target", "fit"))
            if reach_margin is None:
                c.killers.append(("reach", "grasp")); margins.append(-1.0)
            else:
                margins.append(reach_margin - THRESH["limit_margin"])
                if reach_margin < THRESH["limit_margin"]:
                    c.killers.append(("reach", "limit"))
            c.margin = float(min(margins))
            c.alive = not c.killers
            cands.append(c)
        alive = [c.idx for c in cands if c.alive]
        best_idx = max(alive, key=lambda i: cands[i].margin_objects) if alive else None
        best_margin = cands[best_idx].margin_objects if alive else float(max(c.margin_objects for c in cands))
        t_ok, t_kill = self._transport(state, obj, dest, cands[best_idx] if alive else cands[0])
        return Evaluation(obj, dest.name, cands, alive, best_idx, float(best_margin), t_ok, t_kill, time.time() - t0)

    def _transport(self, state: WorldState, obj: str, dest: Dest, c: CandidateEval) -> tuple:
        """Destination reachability (4 yaw offsets, plain IK) and release clearance with the object attached."""
        hq0 = c.hand_quat if c.hand_quat is not None else self.k.hand_quat_topdown(c.closing_angle)
        above, release = self.prim.dest_geometry(obj, dest, float(c.tcp[2]))
        killers = []
        reachable = False
        best_hq = None
        for rot in self.prim.DEST_YAW_OFFSETS:
            hq = rot_to_quat_wxyz(Rot.from_euler("z", rot) * quat_wxyz_to_rot(hq0))
            r = self.k.ik_tcp(above, hq)
            if r.ok:
                reachable = True; best_hq = hq
                break
        if not reachable:
            killers.append(("reach", "transport"))
            return False, killers
        # release clearance: gripper + attached object at the release pose against everything else
        rel = self.prim.nominal_rel(obj, state, hq0, c.tcp)
        R = quat_wxyz_to_rot(best_hq).as_matrix()
        hand_pos = release - R @ np.array([0.0, 0.0, self.k.HAND_TO_TCP])
        Rh = Rot.from_matrix(R)
        obj_pos = hand_pos + Rh.apply(rel[0])
        obj_q = rot_to_quat_wxyz(Rh * quat_wxyz_to_rot(rel[1]))
        self._pose_objects(state.poses, attached=(obj, obj_pos, obj_q))
        self._place_gripper(hand_pos, R)
        moving = self.grip_geoms + self.obj_geoms[obj]
        for n in MOVABLE:
            if n == obj:
                continue
            if self._min_dist(moving, self.obj_geoms[n]) < THRESH["release_object"]:
                killers.append(("container" if (dest.kind == "basket" and n == "basket_1") else "object", n))
        if self._min_dist(self.obj_geoms[obj], self.table_geoms) < THRESH["finger_table"] or self._min_dist(self.finger_geoms, self.table_geoms) < THRESH["finger_table"]:
            killers.append(("table", "release"))
        return not killers, killers

    # ------------------------------------------------------------------ interventions
    def diagnose(self, state: WorldState, target: str, dest: Dest, neighbors, place: Dest = P_REGION) -> dict:
        e = self.evaluate(state, target, dest)
        out = {"feasible": e.feasible, "alive": e.alive, "best_margin": e.best_margin, "transport_ok": e.transport_ok,
               "killers": {c.idx: c.killers for c in e.candidates if not c.alive}, "helpers": [], "candidates_by_helper": {}}
        if e.feasible:
            out["situation"] = "capable" if e.best_margin > 0.01 else "boundary"
            return out
        if e.alive and not e.transport_ok:
            out["situation"] = "transport_blocked"
            return out
        d = diagnose_from_candidates(e.candidates)
        out["situation"] = d["situation"]
        out["common_object_killers"] = d["common_object_killers"]
        if d["situation"] != "candidate_one_step":
            return out
        helpers = []
        for o in d["common_object_killers"]:
            if o not in neighbors:
                continue
            reloc = self.evaluate(state, o, place)
            if not reloc.feasible:
                out["candidates_by_helper"][o] = "relocation_infeasible"
                continue
            edited = self.prim.nominal_state(state, o, place)
            after = self.evaluate(edited, target, dest)
            out["candidates_by_helper"][o] = {"feasible_after": after.feasible, "alive_after": after.alive, "margin_after": after.best_margin}
            if after.feasible:
                helpers.append(o)
        out["helpers"] = helpers
        out["situation"] = "one_step" if helpers else "multi_or_infeasible"
        return out
