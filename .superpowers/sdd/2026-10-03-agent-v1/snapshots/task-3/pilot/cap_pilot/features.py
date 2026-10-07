"""Cheap analytic feature set phi_cheap and the planner-augmented phi_full (no simulator imports)."""
from __future__ import annotations
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.layouts import SPECS, spec, GripperGeom, clearance_proxy, P_CENTER, BASKET_XY
from cap_pilot.scenecfg import SceneConfig, SCENE1

FEATURE_KEYS = ["obj_hx", "obj_hy", "obj_h", "obj_r", "obj_theta", "obj_reach_margin", "dest_is_basket", "dest_dist", "dest_heading",
                "n_neighbors_10cm", "best_clr", "second_clr", "n_clear_cands", "best_hand_clr", "nearest_neighbor_dist",
                "nearest_neighbor_height", "corridor_max_height"]
R_KEYS = ["R_grasp_ok", "R_transport_ok", "R_return_ok", "R_all_ok", "R_candidate_idx", "R_wall"]
FULL_KEYS = FEATURE_KEYS + R_KEYS
WORKSPACE_R = (0.31, 0.66)   # radial reach band (m from the base axis) covering the validated top-down workspace


def yaw_of(quat_wxyz, canonical_quat) -> float:
    q = Rot.from_quat([quat_wxyz[1], quat_wxyz[2], quat_wxyz[3], quat_wxyz[0]])
    qc = Rot.from_quat([canonical_quat[1], canonical_quat[2], canonical_quat[3], canonical_quat[0]])
    return float((q * qc.inv()).as_euler("zyx")[0])


def poses_to_triples(poses: dict, canonical: dict) -> dict:
    """(pos, quat_wxyz) world poses -> (x, y, yaw) layout triples using each object's canonical (yaw-0) orientation."""
    return {n: (float(p[0]), float(p[1]), yaw_of(q, canonical[n])) for n, (p, q) in poses.items()}


def phi_cheap(poses: dict, obj: str, dest: str, base_xy, g: GripperGeom, exclude=("basket_1", "ketchup_1"), config: SceneConfig = SCENE1) -> dict:
    """`exclude`: fixtures and parked objects, never counted as neighbours (scene 1: the basket and the parked ketchup)."""
    sp = spec(obj)
    x, y, _ = poses[obj]
    rel = np.array([x, y]) - np.asarray(base_xy, float)
    r = float(np.linalg.norm(rel))
    theta = float(np.arctan2(rel[1], rel[0]))
    dest_xy = np.array(BASKET_XY) if dest == "G" else np.array(P_CENTER)
    best, per = clearance_proxy(obj, poses, g, config)
    clrs = sorted((p["clr"] for p in per), reverse=True)
    skip = set(exclude) | {obj}
    nbrs = [(n, float(np.hypot(poses[n][0] - x, poses[n][1] - y))) for n in poses if n not in skip]
    nearest = min(nbrs, key=lambda t: t[1]) if nbrs else (None, 1.0)
    f = {
        "obj_hx": sp.half_xy[0], "obj_hy": sp.half_xy[1], "obj_h": sp.height,
        "obj_r": r, "obj_theta": theta, "obj_reach_margin": min(r - WORKSPACE_R[0], WORKSPACE_R[1] - r),
        "dest_is_basket": 1.0 if dest == "G" else 0.0,
        "dest_dist": float(np.linalg.norm(dest_xy - [x, y])), "dest_heading": float(np.arctan2(dest_xy[1] - y, dest_xy[0] - x)),
        "n_neighbors_10cm": sum(1 for _, d in nbrs if d < 0.10),
        "best_clr": best, "second_clr": clrs[1] if len(clrs) > 1 else clrs[0],
        "n_clear_cands": sum(1 for c in clrs if c > 0.01), "best_hand_clr": max(p["hand"] for p in per),
        "nearest_neighbor_dist": nearest[1], "nearest_neighbor_height": spec(nearest[0]).height if nearest[0] else 0.0,
        "corridor_max_height": max([spec(n).height for n in poses if n != obj] + [0.0]),
    }
    return {k: float(f[k]) for k in FEATURE_KEYS}


def phi_full(cheap: dict, rollout: dict) -> dict:
    out = dict(cheap)
    out["R_grasp_ok"] = float(bool(rollout.get("grasp_ok", False)))
    out["R_transport_ok"] = float(bool(rollout.get("transport_ok", False)))
    out["R_return_ok"] = float(bool(rollout.get("return_ok", False)))
    out["R_all_ok"] = float(bool(rollout.get("all_ok", False)))
    ci = rollout.get("candidate_idx")
    out["R_candidate_idx"] = float(-1 if ci is None else ci)
    out["R_wall"] = float(rollout.get("wall", 0.0))
    return {k: out[k] for k in FULL_KEYS}
