"""Witnesses and verdicts for the drawer post-conditions (design notes Section 5; pre-declaration Section 4).

W1: the hand's displacement along the drawer axis while it holds (or pushes) the handle, from the robot's own kinematics, turned into an
opening estimate relative to the opening believed before the motion. W2: the opening read from depth images registered to the known
cabinet model (privilege P5): the front panel's outer face is found as the mode of the depth points' distance from the panel's closed
position, inside the panel's known x / z extent; no SAM3, no truth. Verdicts combine the two witnesses with the pre-declared rule."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np

OPEN_T = -0.14          # LIBERO's is_open: q < -0.14
CLOSE_T = -0.005        # verdict threshold for "closed" (LIBERO's is_close is q > 0; W2 cannot resolve 5 mm from flush, hence the band)
OPEN_BAND = 0.010       # |q2 - OPEN_T| below this: ambiguous
CLOSE_BAND = 0.005


def verdict_open(q1, q2, thresh: float = OPEN_T, band: float = OPEN_BAND) -> str:
    if q1 is None or q2 is None or abs(q2 - thresh) < band:
        return "ambiguous"
    o1, o2 = q1 < thresh, q2 < thresh
    return "open" if (o1 and o2) else ("not_open" if (not o1 and not o2) else "ambiguous")


def verdict_closed(q1, q2, thresh: float = CLOSE_T, band: float = CLOSE_BAND) -> str:
    if q1 is None or q2 is None or abs(q2 - thresh) < band:
        return "ambiguous"
    c1, c2 = q1 > thresh, q2 > thresh
    return "closed" if (c1 and c2) else ("not_closed" if (not c1 and not c2) else "ambiguous")


def w1_estimate(q_before_est, dq: float):
    """W1's opening estimate: the believed opening before the motion plus the hand's displacement along the drawer axis while engaged."""
    return None if q_before_est is None else float(q_before_est + dq)


def mode_offset(s_vals: np.ndarray, lo: float, hi: float, bin_m: float = 0.002, refine: float = 0.003):
    """The modal position of a 1-D sample within [lo, hi]: histogram mode, then the mean of the samples within `refine` of it."""
    s_vals = s_vals[(s_vals >= lo) & (s_vals <= hi)]
    if len(s_vals) == 0:
        return None, 0
    edges = np.arange(lo, hi + bin_m, bin_m)
    h, _ = np.histogram(s_vals, bins=edges)
    i = int(np.argmax(h))
    centre = 0.5 * (edges[i] + edges[i + 1])
    sel = s_vals[np.abs(s_vals - centre) <= refine]
    return float(sel.mean()), int(len(sel))


def outer_mode_offset(s_vals: np.ndarray, lo: float, hi: float, bin_m: float = 0.002, refine: float = 0.003, min_count: int = 30):
    """W2 v2 (Amendment 5 (i) / 6): the outermost modal position, i.e. the bin with the largest offset holding at least `min_count` samples,
    then the mean of the samples within `refine` of it. The drawer's front is by construction its outermost surface along the opening
    direction, so the open tray's interior (floor, back wall) can never be chosen; the handle bar is removed from the slab beforehand."""
    s_vals = s_vals[(s_vals >= lo) & (s_vals <= hi)]
    if len(s_vals) == 0:
        return None, 0
    edges = np.arange(lo, hi + bin_m, bin_m)
    h, _ = np.histogram(s_vals, bins=edges)
    idx = np.flatnonzero(h >= min_count)
    if len(idx) == 0:
        return None, 0
    i = int(idx[-1])
    centre = 0.5 * (edges[i] + edges[i + 1])
    sel = s_vals[np.abs(s_vals - centre) <= refine]
    return float(sel.mean()), int(len(sel))


@dataclass
class W2Result:
    q_hat: float | None
    per_cam: dict = field(default_factory=dict)      # cam -> {"q_hat", "n_slab", "n_mode", "q_hat_global", "n_mode_global", "q_hat_outer", "n_mode_outer"}
    n_cams_used: int = 0
    q_hat_alt: float | None = None                   # the median under the other rule (v1 global mode / v2 outermost), for the record
    rule: str = "global"


class VisualOpening:
    """W2: depth-registered opening estimate against the known cabinet model (P5)."""

    def __init__(self, scene, cams=("robot0_eye_in_hand", "sideview", "agentview"), W: int = 800, H: int = 512,
                 bin_m: float = 0.002, min_points: int = 150, x_margin: float = 0.02, z_margin: float = 0.006, s_lo: float = -0.012, s_hi: float = 0.20,
                 rule: str = "global", exclude_bar: bool = False, bar_margin_z: float = 0.012, bar_margin_x: float = 0.015, min_mode: int = 30):
        self.s, self.cams, self.W, self.H = scene, tuple(cams), W, H
        self.bin_m, self.min_points, self.x_margin, self.z_margin, self.s_lo, self.s_hi = bin_m, min_points, x_margin, z_margin, s_lo, s_hi
        assert rule in ("global", "outermost")
        self.rule, self.exclude_bar, self.bar_margin_z, self.bar_margin_x, self.min_mode = rule, exclude_bar, bar_margin_z, bar_margin_x, min_mode

    def estimate(self, level: str, cams=None) -> W2Result:
        from cap_pilot.perception import capture
        cab = self.s.cabinet; dr = cab.drawers[level]
        outward = -cab.axis
        face0 = cab.face_pos(level, 0.0)
        lo0, hi0 = dr.panel_aabb0
        # the panel's extent across the slide axis (world x for the yaw-pi cabinet) and in z does not change with q
        across = np.cross(outward, np.array([0.0, 0.0, 1.0])); across /= np.linalg.norm(across)
        cx = float(((lo0 + hi0) / 2) @ across); half_x = float((hi0 - lo0) @ np.abs(across) / 2)
        z_lo, z_hi = float(lo0[2]), float(hi0[2])
        res = W2Result(None, rule=self.rule)
        qs, qs_alt = [], []
        bar_box = None
        if self.exclude_bar and getattr(dr, "bar_aabb0", None) is not None:
            b_lo, b_hi = dr.bar_aabb0
            a_b = sorted([float(np.asarray(b_lo) @ across), float(np.asarray(b_hi) @ across)])
            bar_box = (a_b[0] - self.bar_margin_x, a_b[1] + self.bar_margin_x, float(b_lo[2]) - self.bar_margin_z, float(b_hi[2]) + self.bar_margin_z)
        for cam in (cams or self.cams):
            fr = capture(self.s, cam, self.W, self.H, seg=False)
            pts = fr.points_world()
            ok = np.isfinite(pts).all(1) & (fr.depth.reshape(-1) > 0.05) & (fr.depth.reshape(-1) < 4.0)
            pts = pts[ok]
            s_vals = (pts - face0) @ outward
            a_vals = pts @ across
            m = (np.abs(a_vals - cx) < half_x - self.x_margin) & (pts[:, 2] > z_lo + self.z_margin) & (pts[:, 2] < z_hi - self.z_margin) & (s_vals > self.s_lo) & (s_vals < self.s_hi)
            if bar_box is not None:
                m &= ~((a_vals > bar_box[0]) & (a_vals < bar_box[1]) & (pts[:, 2] > bar_box[2]) & (pts[:, 2] < bar_box[3]))
            n_slab = int(m.sum())
            if n_slab < self.min_points:
                res.per_cam[cam] = {"q_hat": None, "n_slab": n_slab, "n_mode": 0}
                continue
            s_g, n_g = mode_offset(s_vals[m], self.s_lo, self.s_hi, self.bin_m)
            s_o, n_o = outer_mode_offset(s_vals[m], self.s_lo, self.s_hi, self.bin_m, min_count=self.min_mode)
            q_g = None if s_g is None else float(-s_g); q_o = None if s_o is None else float(-s_o)
            (q_hat, n_mode), (q_alt, n_alt) = ((q_o, n_o), (q_g, n_g)) if self.rule == "outermost" else ((q_g, n_g), (q_o, n_o))
            res.per_cam[cam] = {"q_hat": q_hat, "n_slab": n_slab, "n_mode": n_mode, "q_hat_global": q_g, "n_mode_global": n_g, "q_hat_outer": q_o, "n_mode_outer": n_o}
            if q_hat is not None and n_mode >= self.min_mode:
                qs.append(q_hat)
            if q_alt is not None and n_alt >= self.min_mode:
                qs_alt.append(q_alt)
        if qs:
            res.q_hat = float(np.median(qs)); res.n_cams_used = len(qs)
        if qs_alt:
            res.q_hat_alt = float(np.median(qs_alt))
        return res
