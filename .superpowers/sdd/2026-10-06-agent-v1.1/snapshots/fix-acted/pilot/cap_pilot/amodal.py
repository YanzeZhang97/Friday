"""Amodal corrector: code writes the structure, interaction fills the values.

Pure module: no scene, no server, no truth. The only inputs are the estimator's cleaned cloud and camera position, and the
executor's contact log (finger first-contact positions from the robot's own kinematics)."""
from __future__ import annotations
from dataclasses import dataclass, fields
import numpy as np

HD_EDGES = (0.6, 2.0)
ELEV_EDGES = (50.0, 70.0)
ARMS = (0.0, 0.1, 0.2, 0.3, 0.4)
PAD_HALF_THICKNESS = 0.004
TOP_SLAB = 0.006
TOP_VISIBLE_FRAC = 0.7
FORBIDDEN_TOKENS = ("true", "truth", "err")


def _extent(values) -> float:
    v = np.asarray(values, float)
    return float(np.percentile(v, 99) - np.percentile(v, 1)) if len(v) else 0.0


@dataclass
class ShapeFeatures:
    H: float
    D: float
    hd: float
    elev_deg: float
    d_xy: tuple
    cam: str
    top_visible: bool

    def to_dict(self) -> dict:
        return {"H": float(self.H), "D": float(self.D), "hd": float(self.hd), "elev_deg": float(self.elev_deg),
                "d_xy": [float(self.d_xy[0]), float(self.d_xy[1])], "cam": self.cam, "top_visible": bool(self.top_visible)}


def shape_features(points, center_xyz, cam_xyz, cam_name: str, table_top: float) -> ShapeFeatures:
    """Visible height over the table, depth extent along the horizontal centre-to-camera direction, their ratio, camera
    elevation, and whether the top slab spans the depth extent (all from the cleaned cloud, nothing from the truth)."""
    pts = np.asarray(points, float).reshape(-1, 3)
    c = np.asarray(center_xyz, float); cam = np.asarray(cam_xyz, float)
    v = cam[:2] - c[:2]; dist = float(np.linalg.norm(v))
    d = v / dist if dist > 1e-9 else np.array([1.0, 0.0])
    elev = float(np.degrees(np.arctan2(cam[2] - c[2], dist)))
    proj = pts[:, :2] @ d
    D = _extent(proj)
    z_max = float(np.percentile(pts[:, 2], 99)); H = float(z_max - table_top)
    top = pts[pts[:, 2] > z_max - TOP_SLAB]
    top_visible = bool(len(top) >= 3 and D > 0 and _extent(top[:, :2] @ d) >= TOP_VISIBLE_FRAC * D)
    hd = float(H / D) if D > 1e-9 else float("inf")
    return ShapeFeatures(H, D, hd, elev, (float(d[0]), float(d[1])), cam_name, top_visible)


@dataclass
class ContactObservation:
    residual_u: float          # (contact-derived centre - raw estimate) . u
    du: float                  # d . u
    D: float
    gap_final: float
    w_est_u: float             # the width used by the gate: whichever of w_all_u / w_band_u is closer to the gap
    contact_at_start: bool
    w_all_u: float = 0.0       # extent of the whole cloud along u
    w_band_u: float | None = None   # extent of the points at the grasp height along u (None without a band or below MIN_BAND_POINTS)


def _guard_names(names, what: str) -> None:
    bad = [n for n in names if any(t in str(n).lower() for t in FORBIDDEN_TOKENS)]
    if bad:
        raise ValueError(f"truth-derived {what} are not allowed in the learner's input: {bad}")


def contact_center_xy(contact: dict):
    """Centre of the grasped object along the closing axis from the first pad to touch and the final gap (design Section 4);
    None when no finger touched."""
    first = contact.get("first_step") or [None, None]
    idx = [i for i in range(2) if first[i] is not None]
    if not idx:
        return None
    i0 = min(idx, key=lambda i: first[i])
    u = np.asarray(contact["u_xy"], float); sign = 1.0 if i0 == 0 else -1.0
    face = np.asarray(contact["face_xy"][i0], float)
    return face - sign * (float(contact["gap_final"]) / 2.0) * u, u


MIN_BAND_POINTS = 10


def observation_from_contact(contact: dict, c_raw_xy, points, f: ShapeFeatures, z_band=None):
    """The learner's contact observation. The contact dict must carry agent-visible keys only (the executor's truth diagnostics
    are stripped by the caller); a truth-named key is refused. `z_band` = (z_lo, z_hi): the estimate's width along the closing
    axis is offered by the whole cloud and by the points at the grasp height, and the one closer to the final gap is kept: a can's
    cloud at the grasp height is only its front arc (half the diameter) while its top face spans the full width; a bottle gripped
    at its neck is narrower there than its body. Below MIN_BAND_POINTS the band is ignored."""
    _guard_names(list(contact.keys()), "contact keys")
    cc = contact_center_xy(contact)
    if cc is None:
        return None
    c_contact, u = cc
    pts = np.asarray(points, float).reshape(-1, 3)
    gap = float(contact["gap_final"])
    w_all = _extent(pts[:, :2] @ u); w_band = None
    if z_band is not None:
        band = pts[(pts[:, 2] >= z_band[0]) & (pts[:, 2] <= z_band[1])]
        if len(band) >= MIN_BAND_POINTS:
            w_band = _extent(band[:, :2] @ u)
    w_est = w_all if w_band is None else min((w_all, w_band), key=lambda w: abs(w - gap))
    residual_u = float((c_contact - np.asarray(c_raw_xy, float)[:2]) @ u)
    return ContactObservation(residual_u, float(np.asarray(f.d_xy, float) @ u), float(f.D), gap, w_est, bool(any(contact.get("contact_at_start", [False, False]))),
                              w_all_u=w_all, w_band_u=w_band)


# ---------------------------------------------------------------------- the corrector
class AmodalCorrector:
    """c_corr = c_raw - k(key) * D * d. structure: binned (k per (hd, elevation) bin) | global (one k) | param (k = a + b hd);
    signal: contact (median of contact-derived k observations) | binary (Thompson sampling over ARMS from held-after-lift)."""

    def __init__(self, structure: str = "binned", signal: str = "contact", hd_edges=HD_EDGES, elev_edges=ELEV_EDGES, arms=ARMS,
                 clip=(-0.5, 1.0), min_du: float = 0.5, min_gap: float = 0.004, width_tol: float = 0.02, ridge: float = 1.0, seed: int = 0,
                 frozen: bool = False):
        assert structure in ("binned", "global", "param") and signal in ("contact", "binary")
        self.structure, self.signal, self.frozen = structure, signal, bool(frozen)
        self.hd_edges, self.elev_edges, self.arms = tuple(float(e) for e in hd_edges), tuple(float(e) for e in elev_edges), tuple(float(a) for a in arms)
        self.clip, self.min_du, self.min_gap, self.width_tol, self.ridge, self.seed = tuple(float(c) for c in clip), float(min_du), float(min_gap), float(width_tol), float(ridge), int(seed)
        self.rng = np.random.default_rng(seed)
        self.obs: dict = {}                            # key -> [(k_obs, hd), ...]
        self.alpha: dict = {}; self.beta: dict = {}    # key -> per-arm Beta counts (binary signal)

    def describe(self) -> dict:
        return {"structure": self.structure, "signal": self.signal, "hd_edges": list(self.hd_edges), "elev_edges": list(self.elev_edges),
                "arms": list(self.arms), "clip": list(self.clip), "min_du": self.min_du, "min_gap": self.min_gap, "width_tol": self.width_tol,
                "ridge": self.ridge, "seed": self.seed, "frozen": bool(self.frozen)}

    # ------------------------------------------------------------------ structure
    def key(self, f: ShapeFeatures) -> tuple:
        if self.structure == "global":
            return ("all",)
        hd = "flat" if f.hd < self.hd_edges[0] else ("medium" if f.hd < self.hd_edges[1] else "tall")
        el = "low" if f.elev_deg < self.elev_edges[0] else ("mid" if f.elev_deg < self.elev_edges[1] else "high")
        return (hd, el)

    def _param_fit(self):
        rows = [r for v in self.obs.values() for r in v]
        if not rows:
            return 0.0, 0.0
        y = np.array([r[0] for r in rows]); X = np.column_stack([np.ones(len(rows)), [r[1] for r in rows]])
        ab = np.linalg.solve(X.T @ X + self.ridge * np.eye(2), X.T @ y)
        return float(ab[0]), float(ab[1])

    def _ensure_arms(self, key) -> None:
        if key not in self.alpha:
            self.alpha[key] = np.ones(len(self.arms)); self.beta[key] = np.ones(len(self.arms))

    def _n_pulls(self, key) -> int:
        return int(round(float((self.alpha[key] + self.beta[key] - 2.0).sum())))

    def coefficient(self, f: ShapeFeatures):
        """(k, n): the coefficient the structure currently holds for this shape and how many observations back it."""
        key = self.key(f)
        if self.signal == "binary":
            if key not in self.alpha:
                return 0.0, 0
            means = self.alpha[key] / (self.alpha[key] + self.beta[key])
            return float(self.arms[int(np.argmax(means))]), self._n_pulls(key)
        if self.structure == "param":
            n = sum(len(v) for v in self.obs.values())
            if n == 0:
                return 0.0, 0
            a, b = self._param_fit()
            return float(np.clip(a + b * f.hd, 0.0, 1.0)), n
        v = self.obs.get(key, [])
        return (float(np.median([k for k, _ in v])) if v else 0.0), len(v)

    # ------------------------------------------------------------------ use
    def correct(self, center_xy, f: ShapeFeatures):
        key = self.key(f); info = {"key": list(key), "arm": None}
        if self.signal == "binary":
            self._ensure_arms(key)
            theta = self.rng.beta(self.alpha[key], self.beta[key]); arm = int(np.argmax(theta))
            k, n = float(self.arms[arm]), self._n_pulls(key); info["arm"] = arm
        else:
            k, n = self.coefficient(f)
        info.update({"k": k, "n": n})
        return np.asarray(center_xy, float)[:2] - k * f.D * np.asarray(f.d_xy, float), info

    # ------------------------------------------------------------------ learn
    @staticmethod
    def _result(key, k_before, n_before, used=False, reason="", k_obs=None):
        return {"used": used, "reason": reason, "k_obs": k_obs, "k_before": k_before, "k_after": k_before, "n": n_before, "key": list(key)}

    def observe(self, f: ShapeFeatures, obs: ContactObservation) -> dict:
        """Contact signal. Gates and the update use agent-visible quantities only."""
        _guard_names([fl.name for fl in fields(obs)], "fields")
        key = self.key(f); k_before, n_before = self.coefficient(f)
        if self.frozen:
            return self._result(key, k_before, n_before, reason="frozen")
        if self.signal != "contact":
            return self._result(key, k_before, n_before, reason="signal_binary")
        if abs(obs.du) < self.min_du:
            return self._result(key, k_before, n_before, reason="weak_axis")
        if obs.gap_final < self.min_gap:
            return self._result(key, k_before, n_before, reason="no_object")
        if abs(obs.gap_final - obs.w_est_u) > self.width_tol:
            return self._result(key, k_before, n_before, reason="width_mismatch")
        k_obs = float(np.clip(-obs.residual_u / (obs.D * obs.du), self.clip[0], self.clip[1]))
        self.obs.setdefault(key, []).append((k_obs, float(f.hd)))
        k_after, n = self.coefficient(f)
        out = self._result(key, k_before, n_before, used=True, reason="ok", k_obs=k_obs); out.update({"k_after": k_after, "n": n})
        return out

    def reward(self, f: ShapeFeatures, arm_info: dict, success: bool) -> dict:
        """Binary signal (bandit): the arm used for the call is rewarded with the held-after-lift outcome."""
        _guard_names(list(arm_info.keys()), "keys")
        key = self.key(f); k_before, n_before = self.coefficient(f)
        if self.frozen:
            return self._result(key, k_before, n_before, reason="frozen")
        if self.signal != "binary":
            return self._result(key, k_before, n_before, reason="signal_contact")
        if arm_info.get("arm") is None:
            return self._result(key, k_before, n_before, reason="no_arm")
        self._ensure_arms(key); arm = int(arm_info["arm"])
        if success:
            self.alpha[key][arm] += 1.0
        else:
            self.beta[key][arm] += 1.0
        k_after, n = self.coefficient(f)
        out = self._result(key, k_before, n_before, used=True, reason="ok"); out.update({"k_after": k_after, "n": n, "arm": arm, "success": bool(success)})
        return out

    # ------------------------------------------------------------------ persistence
    def state(self) -> dict:
        d = self.describe()
        d.update({"obs": {"|".join(k): [[float(a), float(b)] for a, b in v] for k, v in self.obs.items()},
                  "alpha": {"|".join(k): v.tolist() for k, v in self.alpha.items()}, "beta": {"|".join(k): v.tolist() for k, v in self.beta.items()},
                  "param": (list(self._param_fit()) if self.structure == "param" else None),
                  "n_updates": int(sum(len(v) for v in self.obs.values()) + sum(self._n_pulls(k) for k in self.alpha))})
        return d

    @classmethod
    def load(cls, d: dict) -> "AmodalCorrector":
        c = cls(d["structure"], d["signal"], d["hd_edges"], d["elev_edges"], d["arms"], d["clip"], d["min_du"], d["min_gap"], d["width_tol"], d["ridge"], d["seed"],
                frozen=d.get("frozen", False))
        c.obs = {tuple(k.split("|")): [(float(a), float(b)) for a, b in v] for k, v in d.get("obs", {}).items()}
        c.alpha = {tuple(k.split("|")): np.asarray(v, float) for k, v in d.get("alpha", {}).items()}
        c.beta = {tuple(k.split("|")): np.asarray(v, float) for k, v in d.get("beta", {}).items()}
        return c
