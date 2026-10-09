"""T-X2: sequential task pairs on known geometry (docs/capability-tx2-predeclaration.md). Planning only: the pilot's planner rollouts and nominal
edits on the true state; no physics after the layout is set, no perception, no GPU compute. A new module: the frozen v1.1 modules are not edited.

Per state: task 1 = put the target T into the basket; eligible when T's direct rollout is infeasible and relocating the helper neighbour O to some
candidate placement makes it feasible. Task 2 (revealed after task 1) = put X into the basket, X = the other neighbour (variant i) or O itself
(variant ii). Arms choose among the valid placements: M (first valid in the sampled order), J (first valid with task 2 feasible), the references
M_P (the pilot's fixed region P) and M_near (nearest to O); L (a learned prior) is fitted offline from the recorded candidates.
"""
from __future__ import annotations
import time
import numpy as np
import mujoco
from cap_pilot.scene import Scene, WorldState
from cap_pilot.scenecfg import SceneConfig
from cap_pilot.primitive import Primitive, Dest, G_BASKET, P_REGION, stable_seed, yaw_of
from cap_pilot.predicates import PredicateEvaluator
from cap_pilot.geometry2d import rect, signed_distance
from cap_pilot.harness import perturb_layout

N_SAMPLES = 24          # candidate placements per state
MAX_DRAWS = 200         # rejection-sampling budget
BASKET_MARGIN = 0.08    # extra clearance around the basket's footprint
FOOT_MARGIN = 0.02      # extra clearance between footprints and from the table edge
REGION_HALF = 0.02      # the placement region's half size (the planner places at its centre)
BASE_X_OFFSET = 0.15    # candidates lie at least this far in front of the robot base


def table_extent(scene: Scene):
    """Axis-aligned extent of the table top's collision geoms (body 'living_room_table_col'): (x_lo, x_hi, y_lo, y_hi)."""
    m = scene.model
    lo = np.array([np.inf, np.inf]); hi = -lo
    for g in range(m.ngeom):
        bname = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or ""
        if bname != "living_room_table_col" or not (m.geom_contype[g] or m.geom_conaffinity[g]):
            continue
        a, b = scene._geom_world_aabb(g)
        lo = np.minimum(lo, np.asarray(a)[:2]); hi = np.maximum(hi, np.asarray(b)[:2])
    if not np.all(np.isfinite(lo)):
        raise RuntimeError("table collision geoms not found")
    return float(lo[0]), float(hi[0]), float(lo[1]), float(hi[1])


def footprint(scene: Scene, name: str, pose) -> np.ndarray:
    info = scene.objects[name]
    p, q = pose
    yaw = yaw_of(np.asarray(q, float), info.canonical_quat)
    return rect(float(p[0]), float(p[1]), float(info.half_xy[0]), float(info.half_xy[1]), float(yaw))


class PlacementSampler:
    """Uniform candidates over the placement area A of the pre-declaration (Section 3) for one object in one state."""

    def __init__(self, scene: Scene, state: WorldState, obj: str):
        self.scene, self.state, self.obj = scene, state, obj
        info = scene.objects[obj]
        self.r = float(np.linalg.norm(info.half_xy)) + FOOT_MARGIN
        self.hx, self.hy = float(info.half_xy[0]), float(info.half_xy[1])
        x_lo, x_hi, y_lo, y_hi = table_extent(scene)
        self.x_lo = max(x_lo + self.r, float(scene.base_pos[0]) + BASE_X_OFFSET); self.x_hi = x_hi - self.r
        self.y_lo, self.y_hi = y_lo + self.r, y_hi - self.r
        self.others = {n: footprint(scene, n, pq) for n, pq in state.poses.items() if n != obj}
        bi = scene.objects["basket_1"]; bp, bq = state.poses["basket_1"]
        self.basket = rect(float(bp[0]), float(bp[1]), float(bi.half_xy[0]) + BASKET_MARGIN, float(bi.half_xy[1]) + BASKET_MARGIN, float(yaw_of(np.asarray(bq, float), bi.canonical_quat)))

    def admissible(self, x: float, y: float) -> bool:
        if not (self.x_lo <= x <= self.x_hi and self.y_lo <= y <= self.y_hi):
            return False
        c = rect(x, y, self.hx, self.hy, 0.0)
        if signed_distance(c, self.basket) < 0.0:
            return False
        for n, f in self.others.items():
            if n == "basket_1":
                continue
            if signed_distance(c, f) < FOOT_MARGIN:
                return False
        return True

    def sample(self, rng: np.random.Generator, n: int = N_SAMPLES, max_draws: int = MAX_DRAWS) -> tuple:
        out, draws = [], 0
        while len(out) < n and draws < max_draws:
            draws += 1
            x = float(rng.uniform(self.x_lo, self.x_hi)); y = float(rng.uniform(self.y_lo, self.y_hi))
            if self.admissible(x, y):
                out.append((x, y))
        return out, draws


def planar_dist(a, b) -> float:
    return float(np.linalg.norm(np.asarray(a, float)[:2] - np.asarray(b, float)[:2]))


def features(scene: Scene, s0: WorldState, c, O: str, T: str, X: str) -> dict:
    """Agent-computable features of a placement c (pre-declaration Section 3): distances to X, the basket, T, the nearest other object; c's x."""
    bx = s0.poses["basket_1"][0]
    others = [planar_dist(c, s0.poses[n][0]) for n in s0.poses if n not in (O, "basket_1")]
    return {"d_X": planar_dist(c, s0.poses[X][0]), "d_basket": planar_dist(c, bx), "d_T": planar_dist(c, s0.poses[T][0]),
            "d_nearest": float(min(others)) if others else float("nan"), "x": float(c[0]), "y": float(c[1])}


def analyse_state(scene: Scene, prim: Primitive, pe: PredicateEvaluator, cfg: SceneConfig, layout, k: int, state_index: int) -> dict:
    t_state = time.time(); lid = layout.layout_id
    rec = {"layout_id": lid, "parent_id": layout.parent_id, "k": k, "scene": cfg.name, "state_index": state_index, "band": layout.band, "clearance": float(layout.clearance),
           "target": layout.target, "neighbors": list(layout.neighbors)}
    poses, robot_q, _ = perturb_layout(layout, k, scene.home_q, cfg)
    chk = scene.set_layout(poses, robot_q=robot_q)
    if not chk.ok:
        rec.update(invalid=True, message=chk.message); return rec
    s0 = scene.world_state(); T = layout.target; nb = list(layout.neighbors)
    n_roll = [0]

    def roll(state, obj, dest, *tag):
        n_roll[0] += 1
        r = prim.rollout(state, obj, dest, stable_seed(lid, k, "tx2", *tag))
        return {"ok": bool(r.all_ok), "grasp_ok": bool(r.grasp_ok), "transport_ok": bool(r.transport_ok), "wall": float(r.wall)}

    direct = roll(s0, T, G_BASKET, "direct"); rec["direct"] = direct
    if direct["ok"]:
        rec.update(eligible=False, why="direct feasible", n_rollouts=n_roll[0], wall=time.time() - t_state); return rec
    # the helper neighbour. Scene 1: the single killer of T's grasp candidates named by PredicateEvaluator.diagnose when there is one, else the nearer
    # neighbour (R1). The evaluator is written for scene 1's object list and raises KeyError in scene 2 (amendment 1 of the pre-declaration): there the
    # nominal-edit test decides, the same test diagnose uses to name helpers (each neighbour moved to the pilot's region P, T re-planned); it is run in
    # both scenes and recorded, so the two rules' agreement can be reported.
    helpers_ne = [n for n in nb if roll(prim.nominal_state(s0, n, P_REGION), T, G_BASKET, "helper", n)["ok"]]
    diag, diag_error = None, None
    try:
        diag = pe.diagnose(s0, T, G_BASKET, nb, place=P_REGION)
    except Exception as e:                                                               # scene 2: the evaluator's object table is scene 1's
        diag_error = f"{type(e).__name__}: {e}"
    if diag is not None:
        killers = [o for o in diag.get("common_object_killers", []) if o in nb]
        if len(killers) == 1:
            O, rule = killers[0], "killer"
        else:
            O = min(nb, key=lambda n: planar_dist(s0.poses[n][0], s0.poses[T][0])); rule = "nearer (killers: %s)" % (killers or "none")
    else:
        if len(helpers_ne) == 1:
            O, rule = helpers_ne[0], "nominal-edit helper"
        else:
            O = min(nb, key=lambda n: planar_dist(s0.poses[n][0], s0.poses[T][0])); rule = "nearer (nominal-edit helpers: %s)" % (helpers_ne or "none")
    Op = [n for n in nb if n != O][0]
    rec.update(helper=O, helper_rule=rule, other=Op, helpers_nominal_edit=helpers_ne, diagnose=({kk: diag.get(kk) for kk in ("situation", "common_object_killers", "helpers")} if diag is not None else None), diagnose_error=diag_error)
    sampler = PlacementSampler(scene, s0, O)
    rng = np.random.default_rng(stable_seed(lid, k, "tx2", "samples"))
    cands, draws = sampler.sample(rng)
    rec.update(sampler=dict(x_lo=sampler.x_lo, x_hi=sampler.x_hi, y_lo=sampler.y_lo, y_hi=sampler.y_hi, draws=draws, n_candidates=len(cands)))

    def evaluate(c, dest, tag):
        out = {"xy": [float(c[0]), float(c[1])], "features": features(scene, s0, c, O, T, Op), "valid": False, "task2": {}}
        out["reloc"] = roll(s0, O, dest, "reloc", tag)
        if not out["reloc"]["ok"]:
            return out
        s1 = prim.nominal_state(s0, O, dest)
        out["task1"] = roll(s1, T, G_BASKET, "task1", tag)
        if not out["task1"]["ok"]:
            return out
        out["valid"] = True
        s2 = prim.nominal_state(s1, T, G_BASKET)
        for X in (Op, O):
            out["task2"][X] = roll(s2, X, G_BASKET, "task2", X, tag)
        return out

    rec["candidates"] = [evaluate(c, Dest("region", "T", (float(c[0]), float(c[1])), REGION_HALF), i) for i, c in enumerate(cands)]
    rec["p_region"] = evaluate(P_REGION.center_xy, P_REGION, "P")
    valid = [i for i, c in enumerate(rec["candidates"]) if c["valid"]]
    rec["n_valid"] = len(valid)
    if not valid and not rec["p_region"]["valid"]:
        rec.update(eligible=False, why="no helper placement", n_rollouts=n_roll[0], wall=time.time() - t_state); return rec
    rec["eligible"] = True
    arms = {}
    for X in (Op, O):
        a = {}
        feas = [i for i in valid if rec["candidates"][i]["task2"][X]["ok"]]
        a["attainable"] = bool(feas) or (rec["p_region"]["valid"] and rec["p_region"]["task2"][X]["ok"])
        a["M"] = valid[0] if valid else None
        a["J"] = feas[0] if feas else None
        a["J_tried"] = (valid.index(feas[0]) + 1) if feas else len(valid)
        a["M_near"] = min(valid, key=lambda i: planar_dist(rec["candidates"][i]["xy"], s0.poses[O][0])) if valid else None
        a["M_P"] = "P" if rec["p_region"]["valid"] else a["M"]
        def blocked(i):
            if i is None:
                return None
            c = rec["p_region"] if i == "P" else rec["candidates"][i]
            return not c["task2"][X]["ok"]
        a["blocked"] = {arm: blocked(a[arm]) for arm in ("M", "J", "M_near", "M_P")}
        arms[X] = a
    rec.update(arms={"other": arms[Op], "self": arms[O]}, n_rollouts=n_roll[0], wall=time.time() - t_state)
    return rec
