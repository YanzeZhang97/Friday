"""Offline measurement of the observe subtask (design Sections 2 to 4): per-camera records of the hybrid grounding, the agent-visible
trigger, the candidate-aware views, the adoption rule, one row per working object. Truth enters the evaluation fields only."""
from __future__ import annotations
import numpy as np
from cap_pilot.perception import GroundedMasks
from cap_pilot.primitive import stable_seed
from cap_pilot.grounding import landing, point_in_mask
from cap_pilot.grounding_measure import condition_summary, mask_landing, _answer_kind
from cap_pilot.observe import AGREE_M, ORDER, FAMILY, candidate_views, camera_pose, horizontal_dir

X_THRESHOLDS = (0.02, 0.03, 0.04)
HOME_CAMS = ("agentview", "robot0_eye_in_hand")


def _frame_key(name: str) -> str:
    return "agentview" if name == "agentview" else "robot0_eye_in_hand"


def single_view_estimate(est, frame, obj: str, mask, score: float, gap: float, seed: int):
    """The box from one camera's mask alone: the per-view centre the trigger and the adoption rule compare. None without a usable mask or cloud.
    Any camera other than the agentview is handed to the estimator as the wrist view (the only other key it knows)."""
    if mask is None or not np.any(mask):
        return None
    key = _frame_key(frame.name)
    est.rng = np.random.default_rng(seed)
    e = est.estimate_from_masks({key: frame}, obj, GroundedMasks({key: (np.asarray(mask, bool), float(score), float(gap), 0.0)}, {}), "agentview" if key == "agentview" else "wrist")
    return None if (e.failed or e.center is None) else e


def est_summary(e, obj: str, truth_xy: dict):
    if e is None:
        return None
    c = np.asarray(e.center, float); t = np.asarray(truth_xy[obj], float)[:2]
    return {"center": [float(v) for v in c], "extent": (None if e.extent is None else [float(v) for v in e.extent]), "n_points": int(e.n_points),
            "landing": landing(c[:2], truth_xy, obj), "err_norm": float(np.hypot(*(c[:2] - t)))}


def cam_record(hybrid, est, frame, frame_hi, prompt: str, obj: str, truth_xy: dict, seed: int, hypothetical: bool = False) -> dict:
    """One camera's agent-visible quantities under the hybrid grounding, with their truth landings (evaluation only)."""
    src = frame_hi if hybrid.scale > 1 else frame                      # the frame Molmo sees: the larger render at scale > 1, else the frame itself
    ch = hybrid.ground_camera(frame, src, prompt, frame.name)
    ans = hybrid.molmo.point(src.rgb, prompt)   # the memoised answer: Molmo's own latency and text, not the camera's wall time
    xy = ch.info.point
    instances = [{"score": float(r["score"]), "px": int(np.asarray(r["mask"], bool).sum()), "contains_point": point_in_mask(np.asarray(r["mask"], bool), xy),
                  "landing": mask_landing(frame, np.asarray(r["mask"], bool), truth_xy, obj)} for r in ch.text]
    source = {"point_instance": "text_instance", "point": "point_mask", "text": "text_top", "text_fallback": "text_top"}[ch.info.used]
    point_mask = None
    if ch.point_results:
        top = max(ch.point_results, key=lambda r: float(r["score"]))
        point_mask = {"score": float(top["score"]), "px": int(np.asarray(top["mask"], bool).sum()), "landing": mask_landing(frame, np.asarray(top["mask"], bool), truth_xy, obj)}
    chosen = {"source": source, "instance_index": ch.info.instance_index, "flag": ch.info.flag, "px": (0 if ch.mask is None else int(np.asarray(ch.mask, bool).sum())),
              "landing": mask_landing(frame, ch.mask, truth_xy, obj)}
    top_mask = np.asarray(ch.text[0]["mask"], bool) if ch.text else None
    top_score = float(ch.text[0]["score"]) if ch.text else 0.0
    return {"name": frame.name, "hypothetical": bool(hypothetical), "instances": instances,
            "molmo": {"point": (None if xy is None else [int(xy[0]), int(xy[1])]), "point_src": (None if ch.info.point_hi is None else [int(ch.info.point_hi[0]), int(ch.info.point_hi[1])]),
                      "kind": _answer_kind(ans), "raw": ans.raw, "latency_s": float(ans.latency_s), "wall_s": float(ch.info.latency_s)},
            "point_mask": point_mask, "chosen": chosen,
            "chosen_estimate": est_summary(single_view_estimate(est, frame, obj, ch.mask, ch.score, ch.gap, seed), obj, truth_xy),
            "text_top_estimate": est_summary(single_view_estimate(est, frame, obj, top_mask, top_score, ch.gap, seed), obj, truth_xy)}


def candidates(home: dict) -> list:
    """The doubt's candidate positions: both home cameras' chosen and text-top single-view centres, deduplicated within AGREE_M (first kept)."""
    out = []
    for cam in HOME_CAMS:
        r = home.get(cam)
        if r is None:
            continue
        for key in ("chosen_estimate", "text_top_estimate"):
            e = r.get(key)
            if e is None:
                continue
            c = np.asarray(e["center"], float)
            if all(np.linalg.norm(c[:2] - np.asarray(o["center"], float)[:2]) >= AGREE_M for o in out):
                out.append({"center": [float(v) for v in c[:3]], "source": f"{cam}:{key}", "landing": e["landing"]})
    return out


def trigger_flags(home: dict, merged_xy: dict, obj: str, working) -> dict:
    """Agent-visible doubt signals of the home estimate. W: a hybrid flag or a point in a non-top text instance in either camera.
    X{d}: the two cameras' chosen single-view centres more than d apart in the plane (False when a camera has no estimate). D: another working
    object's merged estimate within AGREE_M of this one's. primary = W or X3 or D."""
    W = any(r["chosen"]["flag"] is not None or (r["chosen"]["instance_index"] or 0) > 0 for r in home.values())
    cs = [np.asarray(r["chosen_estimate"]["center"], float)[:2] for r in home.values() if r.get("chosen_estimate")]
    dist = float(np.linalg.norm(cs[0] - cs[1])) if len(cs) == 2 else None
    out = {"W": bool(W)}
    for d in X_THRESHOLDS:
        out[f"X{int(round(d * 100))}"] = bool(dist is not None and dist > d)
    me = merged_xy.get(obj)
    D = me is not None and any(merged_xy.get(o) is not None and np.linalg.norm(np.asarray(me, float)[:2] - np.asarray(merged_xy[o], float)[:2]) < AGREE_M for o in working if o != obj)
    out.update({"D": bool(D), "view_distance": dist, "primary": bool(W or out["X3"] or D)})
    return out


def adoption(cands: list, views: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The subtask's stopping rule on records: views in `order` (unavailable or missing ones are not taken); the first available view whose
    chosen single-view centre is within tol of a candidate is adopted, the adopted centre being the mean of the pair; a view agreeing with
    nothing joins the candidates; a view without an estimate costs a view and agrees with nothing. A view also answers to the family name
    whose pose it has (`same_as`, the candidate-aware views of a single-candidate doubt), and a pose already taken under one name is never
    taken again under the other, so no view confirms itself."""
    pool = [dict(c) for c in cands]; used = 0
    by_name = {v["name"]: v for v in views}
    for v in views:
        if v.get("same_as") and v["same_as"] not in by_name:
            by_name[v["same_as"]] = v
    taken = set()
    for name in order:
        v = by_name.get(name)
        if v is None or id(v) in taken or not v.get("available"):
            continue
        taken.add(id(v)); used += 1
        e = (v.get("cam") or {}).get("chosen_estimate")
        if e is None:
            continue
        c = np.asarray(e["center"], float)[:2]
        for cand in pool:
            cc = np.asarray(cand["center"], float)[:2]
            if np.linalg.norm(c - cc) <= tol:
                mid = (c + cc) / 2.0
                return {"resolved": True, "adopted_view": v["name"], "adopted_with": cand["source"], "n_views_used": used, "center": [float(mid[0]), float(mid[1])]}
        pool.append({"center": [float(c[0]), float(c[1])], "source": f"view:{v['name']}"})
    return {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": used, "center": None}


def control_sampled(layout_id: str, k: int, obj: str, frac: float) -> bool:
    """Deterministic 'observe this untriggered object as a control' draw, independent of the order of states."""
    return bool(np.random.default_rng(stable_seed(layout_id, k, obj, "control")).random() < frac)


def observe_object(hybrid, est, obj: str, prompt: str, truth_xy: dict, home: dict, c, u, h_ests: dict, observe_fn, seed_parts: tuple, keep: list) -> dict:
    """The views of one doubt, up to eleven (four candidate-aware, seven of the family): poses, reachability, the camera record of each (real wrist frames when available, virtual otherwise), the adoption.
    Without candidates (the merged H estimate exists but no single-view estimate does) there are no A views, so only the seven family views are taken.
    A family view whose pose a candidate-aware view already has (a single-candidate doubt's S180 / S0 / C180 / C0) is not rendered again; in `adoption` the A record answers to both names.
    The frames go into `keep` so that they outlive this call: Memo keys its caches by id(rgb), and a freed array's id can be reused by the next view."""
    cands = candidates(home)
    a_views = candidate_views(cands, u)
    twins = {p["same_as"] for p in a_views if p.get("same_as")}          # single-candidate doubts: S180 / S0 / C180 / C0 are the A views' poses
    plan = a_views + [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None}
                      for s in FAMILY if s.name not in twins]
    views = []
    for p in plan:
        reach, f1, f2 = observe_fn(p["cam_pos"], p["cam_quat"], h_ests)
        keep.extend((f1, f2))
        avail = bool(reach.get("available"))
        rec = cam_record(hybrid, est, f1, f2, prompt, obj, truth_xy, stable_seed(*seed_parts, p["name"]), hypothetical=not avail)
        views.append({"name": p["name"], "cam_pos": [float(v) for v in p["cam_pos"]], "cam_quat": [float(v) for v in p["cam_quat"]],
                      "c1": (None if p["c1"] is None else [float(v) for v in p["c1"]]), "c2": (None if p["c2"] is None else [float(v) for v in p["c2"]]),
                      "same_as": p["same_as"], "reach": reach, "available": avail, "hypothetical": not avail, "cam": rec})
    ad = adoption(cands, views)
    ad["landing"] = None if ad["center"] is None else landing(ad["center"], truth_xy, obj)
    ad["err_norm"] = None if ad["center"] is None else float(np.hypot(*(np.asarray(ad["center"]) - np.asarray(truth_xy[obj], float)[:2])))
    return {"candidates": cands, "views": views, "adoption": ad}


def measure_state_observe(est, memo, hybrid, grounders: dict, frames: dict, frames_hi: dict, working, prompts: dict, truth_xy: dict, table_top: float,
                          meta: dict, observe_fn, control_frac: float = 0.2) -> list:
    """One row per working object: the home cameras' records, the merged H / T / P2x estimates, the trigger flags, and for the triggered objects
    (plus a seeded control sample of the others) the observation. `grounders` must contain H (the home estimate) and T (the centre when H has none):
    conds["H"] and conds["T"] raise KeyError otherwise. `hybrid.molmo` must be `memo`: cam_record reads Molmo's own latency from the memoised answer."""
    if hybrid.molmo is not memo:
        raise ValueError("hybrid.molmo must be the memo: cam_record reads Molmo's latency from the memoised answer, a cache hit only when the hybrid asks through the memo")
    rows, merged_xy, h_ests, keep = [], {}, {}, []
    for obj in working:
        prompt = prompts[obj]
        home = {cam: cam_record(hybrid, est, frames[cam], frames_hi[cam], prompt, obj, truth_xy, stable_seed(meta["layout_id"], meta["k"], obj, cam)) for cam in frames}
        conds = {}
        for name, g in grounders.items():
            masks = g.masks(frames, prompt, frames_hi if getattr(g, "scale", 1) > 1 else None)
            est.rng = np.random.default_rng(stable_seed(meta["layout_id"], meta["k"], obj, name))
            e = est.estimate_from_masks(frames, obj, masks, "multiview")
            conds[name] = condition_summary(e, obj, truth_xy, table_top)
            if name == "H":
                h_ests[obj] = e
        merged_xy[obj] = conds["H"]["center"] if conds["H"]["center"] is not None else conds["T"]["center"]
        rows.append({**meta, "obj": obj, "prompt": prompt, "truth_xy": {n: [float(t[0]), float(t[1])] for n, t in truth_xy.items()}, "home": home, "conditions": conds})
    # second pass: D and the h_ests handed to observe_fn need every object's merged estimate, so the triggers and the observations wait until all objects are grounded
    for row in rows:
        obj = row["obj"]
        row["trigger"] = trigger_flags(row["home"], merged_xy, obj, list(working))
        reason = "triggered" if row["trigger"]["primary"] else ("control" if control_sampled(meta["layout_id"], meta["k"], obj, control_frac) else None)
        if reason is None:
            row["observe"] = None
            continue
        c = merged_xy.get(obj)
        if c is None:
            row["observe"] = {"reason": "no_centre", "candidates": candidates(row["home"]), "views": [],
                              "adoption": {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": 0, "center": None, "landing": None, "err_norm": None}}
            continue
        c = np.asarray(c, float); u_obj = horizontal_dir(frames["agentview"].t, c)
        row["observe"] = {"reason": reason, **observe_object(hybrid, est, obj, row["prompt"], truth_xy, row["home"], c, u_obj, h_ests, observe_fn,
                                                             (meta["layout_id"], meta["k"], obj), keep)}
    return rows
