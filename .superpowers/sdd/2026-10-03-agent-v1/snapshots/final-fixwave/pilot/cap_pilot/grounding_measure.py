"""Offline grounding comparison (design Section 2): every condition on the same frames through shared, memoised server calls."""
from __future__ import annotations
import numpy as np
from cap_pilot.perception import TextGrounder, principal_camera
from cap_pilot.primitive import stable_seed
from cap_pilot.grounding import PointGrounder, pixel_world, landing, scale_point, point_in_mask
from cap_pilot.amodal import shape_features

CONDITIONS = {"T": ("text",), "P": ("max_score", "text", 1), "P_whole": ("largest", "text", 1), "P2x": ("max_score", "text", 2),
              "P2x_whole": ("largest", "text", 2), "P_strict": ("largest", "none", 1), "P2x_strict": ("largest", "none", 2)}


class Memo:
    """Per-state memo in front of the SAM3 and Molmo clients: one text mask per (image, prompt), one point per (image, prompt),
    one point-prompt call per (image, pixel). Keys use the identity of the frame's rgb array, so clear() per state."""

    def __init__(self, sam3, molmo):
        self.sam3, self.molmo = sam3, molmo
        self.clear()

    def clear(self):
        self._seg, self._pt, self._segp = {}, {}, {}
        self.n_calls = {"segment": 0, "point": 0, "segment_point": 0}

    def segment(self, rgb, prompt, cam=None):
        key = (id(rgb), prompt)
        if key not in self._seg:
            self._seg[key] = self.sam3.segment(rgb, prompt, cam=cam); self.n_calls["segment"] += 1
        return self._seg[key]

    def point(self, rgb, prompt):
        key = (id(rgb), prompt)
        if key not in self._pt:
            self._pt[key] = self.molmo.point(rgb, prompt); self.n_calls["point"] += 1
        return self._pt[key]

    def segment_point(self, rgb, xy):
        key = (id(rgb), int(xy[0]), int(xy[1]))
        if key not in self._segp:
            self._segp[key] = self.sam3.segment_point(rgb, xy); self.n_calls["segment_point"] += 1
        return self._segp[key]


def grounders_for(memo: Memo, with_2x: bool = True) -> dict:
    out = {}
    for name, spec in CONDITIONS.items():
        if spec[0] == "text":
            out[name] = TextGrounder(memo)
        elif with_2x or spec[2] == 1:
            out[name] = PointGrounder(memo, memo, rule=spec[0], fallback=spec[1], scale=spec[2])
    return out


def mask_landing(frame, mask, truth_xy: dict, own: str) -> str:
    """The body under a mask: the median world point of its pixels, landed."""
    if mask is None or not np.any(mask):
        return "<none>"
    pts = frame.points_world()[np.asarray(mask, bool).ravel()]
    return landing(np.median(pts[:, :2], axis=0), truth_xy, own)


def condition_summary(e, obj: str, truth_xy: dict, table_top: float) -> dict:
    d = {"failed": bool(e.failed), "reason": e.reason, "center": None, "extent": None, "n_points": int(e.n_points), "merge_mode": e.merge_mode,
         "scores": {k: float(v) for k, v in e.scores.items()}, "mask_px": {k: int(v) for k, v in e.mask_px.items()}, "grounding": dict(e.grounding),
         "err_xy": None, "err_norm": None, "landing": "<none>", "bias_d": None, "k_true": None, "shape": None}
    if e.failed or e.center is None:
        return d
    c = np.asarray(e.center, float); true = np.asarray(truth_xy[obj], float)
    err = c[:2] - true[:2]
    d.update({"center": [float(v) for v in c], "extent": None if e.extent is None else [float(v) for v in e.extent],
              "err_xy": [float(err[0]), float(err[1])], "err_norm": float(np.hypot(*err)), "landing": landing(c[:2], truth_xy, obj)})
    if e.points is not None and len(e.points) and e.cam_xyz:
        cam = principal_camera(e)
        sh = shape_features(e.points, c, e.cam_xyz[cam], cam, table_top)
        d["shape"] = sh.to_dict()
        d["bias_d"] = float(err @ np.asarray(sh.d_xy, float))
        d["k_true"] = float(d["bias_d"] / sh.D) if sh.D > 1e-9 else None
    return d


def _answer_kind(ans) -> str:
    """What a Molmo reply was: a parsed point; an empty reply (the client returns "" for a non-200 status: a server error);
    "There are none."-style text (the object is not in view); any other text without a point."""
    if ans.xy is not None:
        return "point"
    if ans.raw == "":
        return "error"
    return "none" if "none" in ans.raw.lower() else "garbled"


def _cam_details(frames, frames_hi, memo: Memo, cam: str, prompt: str, obj: str, truth_xy: dict) -> dict:
    """Agent-visible per-camera outcomes of the shared calls, plus their truth landings (evaluation only)."""
    fr = frames[cam]
    H, W = fr.rgb.shape[:2]
    text = memo.segment(fr.rgb, prompt, cam=cam)
    best = max(text, key=lambda r: r["score"]) if text else None
    tmask = None if best is None else np.asarray(best["mask"], bool)
    out = {"text": {"score": (float(best["score"]) if best else 0.0), "px": (int(tmask.sum()) if best else 0), "landing": mask_landing(fr, tmask, truth_xy, obj)}}
    for tag, src in (("1x", fr), ("2x", frames_hi[cam] if frames_hi else None)):
        if src is None:
            out[f"molmo_{tag}"] = None; out[f"point_masks_{tag}"] = None; continue
        ans = memo.point(src.rgb, prompt)
        xy = scale_point(ans.xy, src.rgb.shape[1] / W)
        if xy is not None:                                       # the point exactly as PointGrounder hands it to SAM3: the far edge of a 2x frame maps to x == W
            xy = (min(xy[0], W - 1), min(xy[1], H - 1))
        out[f"molmo_{tag}"] = {"point": (None if xy is None else [int(xy[0]), int(xy[1])]), "point_src": (None if ans.xy is None else [int(ans.xy[0]), int(ans.xy[1])]),
                               "kind": _answer_kind(ans), "raw": ans.raw, "latency_s": float(ans.latency_s),
                               "landing": ("<none>" if xy is None else landing(pixel_world(fr, xy)[:2], truth_xy, obj))}
        res = memo.segment_point(fr.rgb, xy) if xy is not None else None
        out[f"point_masks_{tag}"] = None if res is None else {"scores": [float(r["score"]) for r in res], "px": [int(np.asarray(r["mask"], bool).sum()) for r in res],
                                                               "landing": [mask_landing(fr, r["mask"], truth_xy, obj) for r in res]}
    out["point_in_text_mask_1x"] = point_in_mask(tmask, out["molmo_1x"]["point"])
    return out


def measure_state(est, grounders: dict, frames: dict, frames_hi: dict | None, working, prompts: dict, truth_xy: dict, table_top: float, meta: dict) -> list:
    """One row per working object: per-camera shared outcomes and every condition's estimate against the truth. The 0.1 mm jitter of the box fit is
    seeded per (state, object) before every condition, so conditions with identical masks give identical boxes and a row does not depend on what ran before it."""
    memo = est.client
    rows = []
    for obj in working:
        prompt, seed = prompts[obj], stable_seed(meta["layout_id"], meta["k"], obj)
        row = {**meta, "obj": obj, "prompt": prompt, "truth_xy": {n: [float(t[0]), float(t[1])] for n, t in truth_xy.items()}, "cams": {}, "conditions": {}}
        for name, g in grounders.items():
            if getattr(g, "scale", 1) > 1 and frames_hi is None:
                continue
            masks = g.masks(frames, prompt, frames_hi)           # handed on unchanged: it carries how each camera's mask was obtained
            est.rng = np.random.default_rng(seed)
            e = est.estimate_from_masks(frames, obj, masks, "multiview")
            row["conditions"][name] = condition_summary(e, obj, truth_xy, table_top)
        for cam in frames:
            row["cams"][cam] = _cam_details(frames, frames_hi, memo, cam, prompt, obj, truth_xy)
        rows.append(row)
    return rows
