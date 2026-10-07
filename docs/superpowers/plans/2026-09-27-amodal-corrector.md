# Amodal Corrector Learned From Interaction: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Verify that bias 1 of the real-perception regime (the 12 mm toward-camera offset of upright objects) is corrected by a fixed code structure (`c_corr = c_raw - k * D * d`, k per shape bin) whose values are filled only from the robot's own contact and lift signals, with SAM3 in the loop, against the privileged constant correction as the ceiling.

**Architecture:** A pure `cap_pilot/amodal.py` holds the shape features, the contact-derived observation and the `AmodalCorrector` (structures binned / global / param, signals contact / binary). The executor gains a slowed closing ramp that logs per-finger first contact; the estimator keeps its cleaned cloud and camera positions; the harness corrects estimates at estimate time and updates the corrector after every executed grasp, logging `learning.jsonl`. A sequential driver runs the 336 states in a seeded order; `amodal_stats.py` computes paired learning curves, k trajectories, truth k, residuals and the verdicts.

**Tech Stack:** Python 3.12 in `ASPIRE/aspire/sim/.venv-libero` through `pilot/run.sh`; MuJoCo 3.3 (EGL, GPU 1); ASPIRE's SAM3 server (port 8114, `pilot/serve_sam3.sh`); numpy, pandas, open3d, scikit-learn.

**Spec:** `docs/superpowers/specs/2026-09-27-amodal-corrector-design.md`

## Global Constraints

- Every Python command runs through `pilot/run.sh` from `pilot/` (`pilot/run.sh python scripts/<name>.py`, `pilot/run.sh pytest tests -q`); data paths are `../outputs/pilot/...`.
- Simulator tests carry `@pytest.mark.slow` (run with `PILOT_SLOW=1`); server-dependent tests skip when `Sam3Client().alive()` is false.
- `Friday/` is not a git repository: every "Commit" step is an append to the ledger `.superpowers/sdd/2026-09-27-amodal-corrector/progress.md`.
- Constants verbatim from the spec: `contact_close_steps = 60`; pad half thickness 0.004 m; hd edges (0.6, 2.0); elevation edges (50, 70) deg; arms (0, 0.1, 0.2, 0.3, 0.4); clip (-0.5, 1.0); `min_du = 0.5`; `min_gap = 0.004`; `width_tol = 0.02`; ridge 1.0; top slab 6 mm, top visible when its extent along d >= 0.7 D; windows: 6 of 56 states, final third = last 112 states; A-2 tolerance 0.05 from the 20th observation; A-4: median <= 5 mm and half-slack fraction >= 0.9 x priv; A-6: 2 mm / 1 mm; A-7: +-0.03.
- The learner's inputs never contain truth: `observe` / `reward` reject field names containing `true`, `truth` or `err`; `amodal.py` imports nothing from `scene`, `harness`, `primitive`.
- Executor outcome checks stay exactly as in M-v2; only the closing ramp and the `held_after_lift` flag are added.

## Review Focus

1. Sign of the correction: `correct` must move the centre away from the camera (`- k D d`), and `k_obs` must come out positive for an estimate biased toward the camera. Test: `test_observe_positive_k_for_estimate_biased_toward_camera` (Task 2).
2. Contact-centre sign when the second finger touches first (`sign_first = -1`). Test: `test_observation_sign_when_minus_finger_touches_first` (Task 1).
3. est0 versus fresh estimates: the learning row for a `call_index 0` call must use the est0 estimate of that object even after a later call re-estimated everything. Test: `test_learning_uses_est0_for_first_calls` (Task 5).
4. Gripper state after the ramp: later motions must keep the fingers closed and `release` must still open them. Test: `test_contact_close_then_lift_holds_and_release_opens` (Task 3).
5. Corrector state survives the process: `state()` / `load()` reproduce `coefficient` for every key and the bandit posteriors. Test: `test_state_round_trip` (Task 2).

---

### Task 1: Shape features and the contact observation (pure)

**Files:**
- Create: `pilot/cap_pilot/amodal.py`
- Test: `pilot/tests/test_amodal.py`

**Interfaces:**
- Consumes: nothing from the package.
- Produces: `ShapeFeatures(H, D, hd, elev_deg, d_xy, cam, top_visible)` with `to_dict()`; `shape_features(points, center_xyz, cam_xyz, cam_name, table_top) -> ShapeFeatures`; `ContactObservation(residual_u, du, D, gap_final, w_est_u, contact_at_start)`; `contact_center_xy(contact) -> (xy, u) | None`; `observation_from_contact(contact, c_raw_xy, points, f) -> ContactObservation | None`; constants `HD_EDGES, ELEV_EDGES, ARMS, PAD_HALF_THICKNESS, TOP_SLAB, FORBIDDEN_TOKENS`.
- Contact log dict (produced by Task 3, consumed here): `{"steps": int, "first_step": [int|None, int|None], "face_xy": [[x, y]|None, [x, y]|None], "u_xy": [ux, uy], "gap_final": float, "contact_at_start": [bool, bool], "held_after_lift": bool, "truth_body": [str|None, str|None]}`.

- [x] **Step 1: Write the failing tests**

```python
# pilot/tests/test_amodal.py
import numpy as np, pytest


def box_cloud(cx, cy, hx, hy, H, table=0.4368, n=40, visible_sides=("top", "front_x")):
    """Synthetic visible cloud of an upright box: the top face and the face toward +x (the camera side)."""
    pts = []
    xs, ys, zs = np.linspace(-hx, hx, n), np.linspace(-hy, hy, n), np.linspace(0, H, n)
    if "top" in visible_sides:
        pts += [(cx + x, cy + y, table + H) for x in xs for y in ys]
    if "front_x" in visible_sides:
        pts += [(cx + hx, cy + y, table + z) for y in ys for z in zs]
    return np.array(pts)


def test_shape_features_of_an_upright_box_seen_from_plus_x():
    from cap_pilot.amodal import shape_features
    pts = box_cloud(0.0, 0.0, 0.031, 0.031, 0.076)
    f = shape_features(pts, (0.0, 0.0, 0.47), (0.6, 0.0, 0.96), "agentview", 0.4368)
    assert abs(f.H - 0.076) < 1e-3 and abs(f.D - 0.062) < 2e-3 and abs(f.hd - 0.076 / 0.062) < 0.05
    assert np.allclose(f.d_xy, (1.0, 0.0)) and 35 < f.elev_deg < 45 and f.cam == "agentview" and f.top_visible


def test_shape_features_flat_box_is_flat_and_top_visible():
    from cap_pilot.amodal import shape_features
    pts = box_cloud(0.0, 0.0, 0.0406, 0.0213, 0.018)
    f = shape_features(pts, (0.0, 0.0, 0.445), (0.6, 0.0, 0.96), "agentview", 0.4368)
    assert f.hd < 0.6 and f.top_visible


def test_shape_features_without_top_is_not_top_visible():
    from cap_pilot.amodal import shape_features
    pts = box_cloud(0.0, 0.0, 0.031, 0.031, 0.076, visible_sides=("front_x",))
    f = shape_features(pts, (0.0, 0.0, 0.47), (0.6, 0.0, 0.96), "agentview", 0.4368)
    assert not f.top_visible and f.D < 0.01


def contact_log(first, face, u=(1.0, 0.0), gap=0.062, start=(False, False)):
    return {"steps": 60, "first_step": list(first), "face_xy": [None if f is None else list(f) for f in face], "u_xy": list(u),
            "gap_final": gap, "contact_at_start": list(start), "held_after_lift": True, "truth_body": [None, None]}


def test_contact_center_from_plus_finger_first():
    from cap_pilot.amodal import contact_center_xy
    # object of width 62 mm centred at x = +5 mm: pad 1 (+u side) touches its +x face at x = 0.036
    c, u = contact_center_xy(contact_log((3, 9), ((0.036, 0.0), (-0.026, 0.0))))
    assert abs(c[0] - 0.005) < 1e-9 and abs(c[1]) < 1e-9 and np.allclose(u, (1.0, 0.0))


def test_observation_sign_when_minus_finger_touches_first():
    from cap_pilot.amodal import contact_center_xy
    # object centred at x = -5 mm: pad 2 (-u side) touches its -x face at x = -0.036 first
    c, _ = contact_center_xy(contact_log((9, 3), ((0.026, 0.0), (-0.036, 0.0))))
    assert abs(c[0] + 0.005) < 1e-9


def test_contact_center_none_without_contact():
    from cap_pilot.amodal import contact_center_xy
    assert contact_center_xy(contact_log((None, None), (None, None))) is None


def test_observation_from_contact_residual_and_gates():
    from cap_pilot.amodal import shape_features, observation_from_contact
    pts = box_cloud(0.0, 0.0, 0.031, 0.031, 0.076)
    f = shape_features(pts, (0.0, 0.0, 0.47), (0.6, 0.0, 0.96), "agentview", 0.4368)
    log = contact_log((3, 9), ((0.036, 0.0), (-0.026, 0.0)), start=(True, False))
    obs = observation_from_contact(log, (0.0, 0.0), pts, f)
    assert abs(obs.residual_u - 0.005) < 1e-9 and abs(obs.du - 1.0) < 1e-9 and abs(obs.w_est_u - 0.062) < 3e-3
    assert obs.gap_final == 0.062 and obs.contact_at_start is True and abs(obs.D - f.D) < 1e-12
    assert observation_from_contact(contact_log((None, None), (None, None)), (0.0, 0.0), pts, f) is None
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_amodal.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.amodal'`

- [x] **Step 3: Write the module (features and observation only)**

```python
# pilot/cap_pilot/amodal.py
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
    top_visible = bool(len(top) >= 3 and _extent(top[:, :2] @ d) >= TOP_VISIBLE_FRAC * D and D > 0)
    hd = float(H / D) if D > 1e-9 else float("inf")
    return ShapeFeatures(H, D, hd, elev, (float(d[0]), float(d[1])), cam_name, top_visible)


@dataclass
class ContactObservation:
    residual_u: float          # (contact-derived centre - raw estimate) . u
    du: float                  # d . u
    D: float
    gap_final: float
    w_est_u: float             # extent of the estimate's cloud along u
    contact_at_start: bool


def contact_center_xy(contact: dict):
    """Centre of the grasped object along the closing axis from the first pad to touch and the final gap (spec Section 4);
    None when no finger touched."""
    first = contact.get("first_step") or [None, None]
    idx = [i for i in range(2) if first[i] is not None]
    if not idx:
        return None
    i0 = min(idx, key=lambda i: first[i])
    u = np.asarray(contact["u_xy"], float); sign = 1.0 if i0 == 0 else -1.0
    face = np.asarray(contact["face_xy"][i0], float)
    return face - sign * (float(contact["gap_final"]) / 2.0) * u, u


def observation_from_contact(contact: dict, c_raw_xy, points, f: ShapeFeatures):
    cc = contact_center_xy(contact)
    if cc is None:
        return None
    c_contact, u = cc
    pts = np.asarray(points, float).reshape(-1, 3)
    residual_u = float((c_contact - np.asarray(c_raw_xy, float)[:2]) @ u)
    return ContactObservation(residual_u, float(np.asarray(f.d_xy, float) @ u), float(f.D), float(contact["gap_final"]),
                              _extent(pts[:, :2] @ u), bool(any(contact.get("contact_at_start", [False, False]))))
```

- [x] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_amodal.py -q`
Expected: `7 passed`

- [x] **Step 5: Ledger**

Append `Task 1: complete (...)` with the test command and result.

---

### Task 2: AmodalCorrector (pure)

**Files:**
- Modify: `pilot/cap_pilot/amodal.py`
- Test: `pilot/tests/test_amodal.py`

**Interfaces:**
- Consumes: `ShapeFeatures`, `ContactObservation` (Task 1).
- Produces: `AmodalCorrector(structure, signal, hd_edges, elev_edges, arms, clip, min_du, min_gap, width_tol, ridge, seed)` with `key(f) -> tuple`, `coefficient(f) -> (k, n)`, `correct(center_xy, f) -> (xy, info{"key","arm","k","n"})`, `observe(f, obs) -> dict{"used","reason","k_obs","k_before","k_after","n","key"}`, `reward(f, arm_info, success) -> dict` (same keys, `k_obs` None), `state() -> dict`, `AmodalCorrector.load(d)`, `describe() -> dict` (constructor arguments, for executor.json).

- [x] **Step 1: Write the failing tests**

```python
def feat(hd=1.2, elev=40.0, D=0.062, d=(1.0, 0.0)):
    from cap_pilot.amodal import ShapeFeatures
    return ShapeFeatures(H=hd * D, D=D, hd=hd, elev_deg=elev, d_xy=d, cam="agentview", top_visible=True)


def obs(residual_u, du=1.0, D=0.062, gap=0.062, w=0.062, start=False):
    from cap_pilot.amodal import ContactObservation
    return ContactObservation(residual_u, du, D, gap, w, start)


def test_keys_follow_the_edges_and_global_shares_one():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned")
    assert c.key(feat(0.3, 40)) == ("flat", "low") and c.key(feat(0.6, 50)) == ("medium", "mid") and c.key(feat(2.0, 70)) == ("tall", "high")
    assert AmodalCorrector("global").key(feat(0.3)) == ("all",) == AmodalCorrector("global").key(feat(3.0, 80))


def test_correct_subtracts_k_D_d_and_starts_at_zero():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned")
    xy, info = c.correct((0.1, 0.2), feat())
    assert np.allclose(xy, (0.1, 0.2)) and info["k"] == 0.0 and info["n"] == 0 and info["key"] == ["medium", "low"]


def test_observe_positive_k_for_estimate_biased_toward_camera():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned")
    # camera at +x; the estimate sits 12 mm toward the camera, so the object is 12 mm at -x of it: residual_u = -0.012 for u = +x
    r = c.observe(feat(), obs(-0.012))
    assert r["used"] and abs(r["k_obs"] - 0.012 / 0.062) < 1e-9 and r["k_after"] == r["k_obs"] and r["n"] == 1
    xy, _ = c.correct((0.0, 0.0), feat())
    assert abs(xy[0] + 0.012) < 1e-9 and abs(xy[1]) < 1e-9


def test_observe_gates_and_clip():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned")
    assert c.observe(feat(), obs(-0.012, du=0.3))["reason"] == "weak_axis"
    assert c.observe(feat(), obs(-0.012, gap=0.002))["reason"] == "no_object"
    assert c.observe(feat(), obs(-0.012, w=0.100))["reason"] == "width_mismatch"
    assert c.coefficient(feat()) == (0.0, 0)
    r = c.observe(feat(), obs(-0.5))          # k_obs would be 8: clipped to 1.0
    assert r["used"] and r["k_obs"] == 1.0


def test_median_update_is_robust_to_one_outlier():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned")
    for r in (-0.012, -0.011, -0.013, -0.3):
        c.observe(feat(), obs(r))
    k, n = c.coefficient(feat())
    assert n == 4 and abs(k - 0.0125 / 0.062) < 1e-6


def test_bins_do_not_leak_and_global_does():
    from cap_pilot.amodal import AmodalCorrector
    b, g = AmodalCorrector("binned"), AmodalCorrector("global")
    for c in (b, g):
        c.observe(feat(1.2), obs(-0.012))
    assert b.coefficient(feat(0.3)) == (0.0, 0) and g.coefficient(feat(0.3))[0] > 0.0


def test_param_fits_a_line_through_two_clusters_and_clips():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("param", ridge=1e-6)
    for _ in range(20):
        c.observe(feat(0.3, D=0.05), obs(-0.001, D=0.05, gap=0.05, w=0.05))     # k 0.02
        c.observe(feat(1.2), obs(-0.0124))                                        # k 0.2
    k_flat, _ = c.coefficient(feat(0.3, D=0.05)); k_can, _ = c.coefficient(feat(1.2)); k_tall, n = c.coefficient(feat(3.5))
    assert abs(k_flat - 0.02) < 0.01 and abs(k_can - 0.2) < 0.01 and 0.5 < k_tall <= 1.0 and n == 40
    assert c.coefficient(feat(-2.0))[0] == 0.0                                    # clipped below at 0


def test_bandit_samples_updates_and_reports_best_arm():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned", "binary", seed=0)
    xy, info = c.correct((0.0, 0.0), feat())
    assert info["arm"] is not None and abs(xy[0] + c.arms[info["arm"]] * 0.062) < 1e-9
    for _ in range(30):
        _, info = c.correct((0.0, 0.0), feat())
        c.reward(feat(), info, success=(info["arm"] == 2))
    k, n = c.coefficient(feat())
    assert k == 0.2 and n == 30
    assert c.observe(feat(), obs(-0.012))["reason"] == "signal_binary"


def test_truth_guard_rejects_truth_named_inputs():
    from dataclasses import dataclass
    from cap_pilot.amodal import AmodalCorrector, ContactObservation
    @dataclass
    class Leaky(ContactObservation):
        true_residual: float = 0.0
    c = AmodalCorrector("binned")
    with pytest.raises(ValueError):
        c.observe(feat(), Leaky(-0.012, 1.0, 0.062, 0.062, 0.062, False, 0.0))
    b = AmodalCorrector("binned", "binary")
    with pytest.raises(ValueError):
        b.reward(feat(), {"arm": 1, "err_xy": 0.0}, True)


def test_state_round_trip():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned")
    for r in (-0.012, -0.010):
        c.observe(feat(), obs(r))
    c.observe(feat(0.3, D=0.05), obs(-0.001, D=0.05, gap=0.05, w=0.05))
    d = c.state(); c2 = AmodalCorrector.load(d)
    assert c2.coefficient(feat()) == c.coefficient(feat()) and c2.coefficient(feat(0.3, D=0.05)) == c.coefficient(feat(0.3, D=0.05))
    b = AmodalCorrector("binned", "binary", seed=1)
    _, info = b.correct((0, 0), feat()); b.reward(feat(), info, True)
    b2 = AmodalCorrector.load(b.state())
    assert b2.coefficient(feat()) == b.coefficient(feat()) and b2.describe() == b.describe()


def test_amodal_module_imports_no_scene():
    import cap_pilot.amodal as m, sys
    assert not any(name in sys.modules for name in ("cap_pilot.scene", "cap_pilot.harness", "cap_pilot.primitive")) or \
        all(getattr(m, n, None) is None for n in ("Scene", "Harness", "Primitive"))
    src = open(m.__file__).read()
    assert "cap_pilot.scene" not in src and "cap_pilot.harness" not in src and "cap_pilot.primitive" not in src
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_amodal.py -q`
Expected: the 11 new tests FAIL with `ImportError: cannot import name 'AmodalCorrector'`; the 7 of Task 1 pass.

- [x] **Step 3: Add the corrector to `amodal.py`**

```python
def _guard_names(names, what: str) -> None:
    bad = [n for n in names if any(t in str(n).lower() for t in FORBIDDEN_TOKENS)]
    if bad:
        raise ValueError(f"truth-derived {what} are not allowed in the learner's input: {bad}")


class AmodalCorrector:
    """c_corr = c_raw - k(key) * D * d. structure: binned (k per (hd, elevation) bin) | global (one k) | param (k = a + b hd);
    signal: contact (median of contact-derived k observations) | binary (Thompson sampling over ARMS from held-after-lift)."""

    def __init__(self, structure: str = "binned", signal: str = "contact", hd_edges=HD_EDGES, elev_edges=ELEV_EDGES, arms=ARMS,
                 clip=(-0.5, 1.0), min_du: float = 0.5, min_gap: float = 0.004, width_tol: float = 0.02, ridge: float = 1.0, seed: int = 0):
        assert structure in ("binned", "global", "param") and signal in ("contact", "binary")
        self.structure, self.signal = structure, signal
        self.hd_edges, self.elev_edges, self.arms = tuple(float(e) for e in hd_edges), tuple(float(e) for e in elev_edges), tuple(float(a) for a in arms)
        self.clip, self.min_du, self.min_gap, self.width_tol, self.ridge, self.seed = tuple(clip), float(min_du), float(min_gap), float(width_tol), float(ridge), int(seed)
        self.rng = np.random.default_rng(seed)
        self.obs: dict = {}                       # key -> [(k_obs, hd), ...]
        self.alpha: dict = {}; self.beta: dict = {}   # key -> per-arm Beta counts (binary signal)

    def describe(self) -> dict:
        return {"structure": self.structure, "signal": self.signal, "hd_edges": list(self.hd_edges), "elev_edges": list(self.elev_edges),
                "arms": list(self.arms), "clip": list(self.clip), "min_du": self.min_du, "min_gap": self.min_gap, "width_tol": self.width_tol,
                "ridge": self.ridge, "seed": self.seed}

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

    def coefficient(self, f: ShapeFeatures):
        key = self.key(f)
        if self.signal == "binary":
            if key not in self.alpha:
                return 0.0, 0
            means = self.alpha[key] / (self.alpha[key] + self.beta[key])
            return float(self.arms[int(np.argmax(means))]), int(round((self.alpha[key] + self.beta[key] - 2.0).sum()))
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
            k, n = float(self.arms[arm]), int(round((self.alpha[key] + self.beta[key] - 2.0).sum())); info["arm"] = arm
        else:
            k, n = self.coefficient(f)
        info.update({"k": k, "n": n})
        return np.asarray(center_xy, float)[:2] - k * f.D * np.asarray(f.d_xy, float), info

    # ------------------------------------------------------------------ learn
    def _result(self, key, k_before, n_before, used=False, reason="", k_obs=None):
        return {"used": used, "reason": reason, "k_obs": k_obs, "k_before": k_before, "k_after": k_before, "n": n_before, "key": list(key)}

    def observe(self, f: ShapeFeatures, obs: ContactObservation) -> dict:
        _guard_names([fl.name for fl in fields(obs)], "fields")
        key = self.key(f); k_before, n_before = self.coefficient(f)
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
        _guard_names(list(arm_info.keys()), "keys")
        key = self.key(f); k_before, n_before = self.coefficient(f)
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
                  "rng_state": None, "param": list(self._param_fit()) if self.structure == "param" else None,
                  "n_updates": int(sum(len(v) for v in self.obs.values()) + sum(int(round((a + self.beta[k] - 2.0).sum())) for k, a in self.alpha.items()))})
        return d

    @classmethod
    def load(cls, d: dict) -> "AmodalCorrector":
        c = cls(d["structure"], d["signal"], d["hd_edges"], d["elev_edges"], d["arms"], d["clip"], d["min_du"], d["min_gap"], d["width_tol"], d["ridge"], d["seed"])
        c.obs = {tuple(k.split("|")): [(float(a), float(b)) for a, b in v] for k, v in d.get("obs", {}).items()}
        c.alpha = {tuple(k.split("|")): np.asarray(v, float) for k, v in d.get("alpha", {}).items()}
        c.beta = {tuple(k.split("|")): np.asarray(v, float) for k, v in d.get("beta", {}).items()}
        return c
```

- [x] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_amodal.py -q`
Expected: `18 passed`

- [x] **Step 5: Ledger** `Task 2: complete (...)`.

---

### Task 3: Executor contact-logging slowed closing

**Files:**
- Modify: `pilot/cap_pilot/scene.py` (finger geoms, `pad_xy`, `finger_contacts`, `set_grip_ramp`)
- Modify: `pilot/cap_pilot/primitive.py` (`PrimitiveParams.contact_close_steps`, `CallRecord.contact`, `_close_with_contacts`, `execute`)
- Test: `pilot/tests/test_primitive.py`

**Interfaces:**
- Consumes: `Scene` internals (`data.contact`, `geom_xpos`, gripper ramp `robot.gripper.current_action`).
- Produces: `Scene.pad_xy() -> [xy1, xy2]`, `Scene.finger_contacts() -> [[body names], [body names]]`, `Scene.set_grip_ramp(a)`; `PrimitiveParams.contact_close_steps: int = 0`; `Primitive._close_with_contacts(steps) -> (steps, log)` with the contact log dict of Task 1's interface; `CallRecord.contact: dict | None`.

- [x] **Step 1: Write the failing tests**

```python
# append to pilot/tests/test_primitive.py
def test_contact_close_recovers_a_known_offset(prim):
    """The probe as a test: plan a can grasp on a state shifted by -8 mm along the closing axis (world x), close with the
    contact ramp, recover the shift from the contact log within 1.5 mm; the executor's outcome checks are untouched."""
    from cap_pilot.primitive import P_REGION, PrimitiveParams
    from cap_pilot.scene import WorldState
    from cap_pilot.amodal import contact_center_xy
    s, P = prim
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.02, -0.10, 0.0), "tomato_sauce_1": (0.06, 0.06, 0.0)}).ok
    st = s.world_state(); est = dict(st.poses); p, q = est["alphabet_soup_1"]; est["alphabet_soup_1"] = (p + np.array([-0.008, 0.0, 0.0]), q)
    old = P.p.contact_close_steps; P.p.contact_close_steps = 60
    try:
        rec = P.execute("alphabet_soup_1", P_REGION, "c1", np.random.default_rng(0), plan_state=WorldState(est, st.robot_q))
    finally:
        P.p.contact_close_steps = old
    assert rec.contact is not None and rec.contact["steps"] == 60 and rec.contact["u_xy"] is not None
    c_xy, u = contact_center_xy(rec.contact)
    assert abs(u[0]) > 0.99, u                                         # candidate 0 closes along world x
    assert abs(float((c_xy - p[:2]) @ u)) < 0.0015, (c_xy, p)           # recovers the true centre along the closing axis
    assert 0.055 < rec.contact["gap_final"] < 0.066 and all(b == "alphabet_soup_1_main" for b in rec.contact["truth_body"])
    assert rec.contact["held_after_lift"] is True and rec.success, (rec.failure_stage, rec.stages)


def test_contact_close_then_lift_holds_and_release_opens(prim):
    from cap_pilot.primitive import G_BASKET
    s, P = prim
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}).ok
    old = P.p.contact_close_steps; P.p.contact_close_steps = 60
    try:
        rec = P.execute("cream_cheese_1", G_BASKET, "c2", np.random.default_rng(0))
    finally:
        P.p.contact_close_steps = old
    assert rec.success, (rec.failure_stage, rec.stages)
    assert rec.contact["held_after_lift"] is True and s.finger_opening() > 0.07     # released and open again at the end


def test_default_params_keep_the_binary_close(prim):
    from cap_pilot.primitive import P_REGION
    s, P = prim
    assert P.p.contact_close_steps == 0
    assert s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}).ok
    rec = P.execute("alphabet_soup_1", P_REGION, "c3", np.random.default_rng(0))
    assert rec.contact is None and rec.success
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_primitive.py -q -k "contact_close or default_params"`
Expected: FAIL: `AttributeError: 'PrimitiveParams' object has no attribute 'contact_close_steps'` (and `rec.contact` missing).

- [x] **Step 3: Scene helpers**

In `Scene.__init__` after `self.hand_body = ...`:

```python
        gid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, n)
        self.pad_geoms = [gid("gripper0_finger1_pad_collision"), gid("gripper0_finger2_pad_collision")]
        self.finger_geoms = [[gid("gripper0_finger1_collision"), self.pad_geoms[0]], [gid("gripper0_finger2_collision"), self.pad_geoms[1]]]
        self.robot_geoms = {g for g in range(m.ngeom) if (mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or "").startswith(("robot0", "gripper0"))}
```

New methods (queries section):

```python
    def pad_xy(self) -> list:
        """World xy of the two finger pad centres (finger 1, finger 2), from the robot's own kinematics."""
        return [self.data.geom_xpos[g][:2].copy() for g in self.pad_geoms]

    def finger_contacts(self) -> list:
        """Per finger, the body names (non-robot) its geoms currently touch: the tactile signal."""
        d, m = self.data, self.model
        out = [[], []]
        for i in range(d.ncon):
            c = d.contact[i]
            for fi, geoms in enumerate(self.finger_geoms):
                for g in geoms:
                    other = c.geom2 if c.geom1 == g else (c.geom1 if c.geom2 == g else None)
                    if other is not None and other not in self.robot_geoms:
                        out[fi].append(mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[other]) or "")
        return out

    def set_grip_ramp(self, a: float) -> None:
        """Set the robosuite gripper ramp state directly: +1 fully open, -1 fully closed. A zero gripper command in step() leaves it."""
        self.robot.gripper.current_action = np.array([a, -a], dtype=float)
```

- [x] **Step 4: Executor**

`PrimitiveParams`: add `contact_close_steps: int = 0   # > 0: slowed closing ramp with per-finger first-contact logging (amodal design Section 4); 0 = M-v2's binary close`.
`CallRecord`: add `contact: dict | None = None` after `plan_poses`.
Module constant `PAD_HALF_THICKNESS = 0.004`.

```python
    def _close_with_contacts(self, steps: int):
        """Close the fingers along a linear ramp of `steps` control steps and log, per finger, the first control step with a
        contact and the pad's inner-face xy then (robot kinematics only). Returns (steps, log)."""
        s = self.s
        log = {"steps": int(steps), "first_step": [None, None], "face_xy": [None, None], "truth_body": [None, None],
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
```

In `execute`: initialise `contact = None` next to `cand_idx = None`; pass `contact` into `finish` (`CallRecord(..., plan_poses, contact)`); replace the close line:

```python
        if p.contact_close_steps > 0:
            u_c, contact = self._close_with_contacts(p.contact_close_steps); steps += u_c
        else:
            steps += self._gripper(True, p.close_steps)
```

After the lift's `_exec_path` and before `rise = ...`:

```python
        if contact is not None:
            contact["held_after_lift"] = bool(s.finger_opening() > p.min_finger_opening_after_close)
```

- [x] **Step 5: Run the tests to verify they pass**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_primitive.py -q`
Expected: all pass (the three new ones plus the existing ones).

- [x] **Step 6: Ledger** `Task 3: complete (...)`.

---

### Task 4: Estimator keeps the cleaned cloud and the camera positions

**Files:**
- Modify: `pilot/cap_pilot/perception.py`
- Test: `pilot/tests/test_perception.py`

**Interfaces:**
- Produces: `OBB.points`, `ObjectEstimate.points: np.ndarray | None`, `ObjectEstimate.cam_xyz: dict[cam -> [x, y, z]]`, `ObjectEstimate.center_raw`, `ObjectEstimate.shape` (ShapeFeatures | None), `ObjectEstimate.corr_info` (dict | None); `principal_camera(est) -> str` (`robot0_eye_in_hand` when `merge_mode == "wrist"`, else `agentview`). `to_dict()` gains `cam_xyz`, `center_raw`, `shape`, `corr_info`; `points` stay out of it.

- [x] **Step 1: Write the failing tests**

```python
def test_fit_obb_returns_the_cleaned_points():
    from cap_pilot.perception import fit_obb
    rng = np.random.default_rng(0)
    pts = rng.uniform(-0.03, 0.03, (500, 3)) + np.array([0.1, 0.2, 0.45])
    obb = fit_obb(pts, np.random.default_rng(1))
    assert obb.points is not None and obb.points.shape[1] == 3 and 400 <= len(obb.points) <= 500 and obb.n_points == len(obb.points)


def test_estimate_from_masks_records_points_and_camera_positions():
    from cap_pilot.perception import PoseEstimator, CameraFrame, intrinsics, principal_camera
    K = intrinsics(45.0, 16, 12)
    frames = {}
    for cam, t in (("agentview", np.array([0.6, 0.0, 0.96])), ("robot0_eye_in_hand", np.array([0.05, 0.0, 0.78]))):
        depth = np.full((12, 16), 0.5, dtype=np.float32)
        frames[cam] = CameraFrame(cam, np.zeros((12, 16, 3), np.uint8), depth, None, K, np.eye(3), t)
    masks = {cam: (np.ones((12, 16), bool), 0.5, 0.1, 0.0) for cam in frames}
    est = PoseEstimator(scene=None, client=None).estimate_from_masks(frames, "alphabet_soup_1", masks, "multiview")
    assert not est.failed and est.points is not None and len(est.points) >= 10
    assert set(est.cam_xyz) == set(frames) and np.allclose(est.cam_xyz["agentview"], [0.6, 0.0, 0.96])
    assert principal_camera(est) == "agentview"
    est.merge_mode = "wrist"; assert principal_camera(est) == "robot0_eye_in_hand"
    d = est.to_dict(); assert "points" not in d and d["cam_xyz"]["agentview"] == [0.6, 0.0, 0.96] and d["shape"] is None
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_perception.py -q -k "cleaned_points or camera_positions"`
Expected: FAIL (`OBB.__init__() got an unexpected keyword` / `AttributeError: points`).

- [x] **Step 3: Implement**

- `OBB`: add `points: np.ndarray | None = None`; `fit_obb` returns `OBB(center, R, extent, n, np.asarray(pc.points, float).copy())`.
- `ObjectEstimate`: add `points: np.ndarray | None = None`, `cam_xyz: dict = field(default_factory=dict)`, `center_raw: np.ndarray | None = None`, `shape=None`, `corr_info: dict | None = None`; `to_dict` adds `"cam_xyz": {k: [float(x) for x in v] for k, v in self.cam_xyz.items()}`, `"center_raw": None | list`, `"shape": None if self.shape is None else self.shape.to_dict()`, `"corr_info": self.corr_info`.
- `estimate_from_masks`: `est.cam_xyz = {cam: np.asarray(fr.t, float).tolist() for cam, fr in frames.items()}`; on success `est.points = obb.points`.
- `def principal_camera(est) -> str: return "robot0_eye_in_hand" if est.merge_mode == "wrist" else "agentview"`.

- [x] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_perception.py -q`
Expected: all pure tests pass (the two new ones included; server/scene ones skipped).

- [x] **Step 5: Ledger** `Task 4: complete (...)`.

---

### Task 5: Harness integration (correction, learning rows, corrector state)

**Files:**
- Modify: `pilot/cap_pilot/harness.py`
- Test: `pilot/tests/test_harness.py`

**Interfaces:**
- Consumes: `AmodalCorrector`, `shape_features`, `observation_from_contact` (Tasks 1-2); `principal_camera`, `ObjectEstimate.points/cam_xyz` (Task 4); `CallRecord.contact`, `PrimitiveParams.contact_close_steps` (Task 3).
- Produces: `Harness(..., corrector=None, contact_close_steps=0)`; attribute `state_index` (int | None, written into plan, call, perception and learning rows); `learning.jsonl` rows (schema below); `corrector_state.json` after every state when a corrector is set; `executor.json["corrector"]` = `corrector.describe()` or None; `perception.jsonl` estimates gain `shape, k_used, n_key, key, arm, center_raw, err_raw_xy, k_true`.
- `learning.jsonl` row: `call_id, layout_id, parent_id, k, plan, call_index, state_index, obj, key, k_before, k_after, n, used, reason, k_obs, residual_u, du, gap_final, w_est_u, contact_at_start, held_after_lift, success, failure_stage, true_residual_u, intended_object, k_true, err_raw_norm`.

- [x] **Step 1: Write the failing tests**

```python
# append to pilot/tests/test_harness.py
class _BiasedCloudEstimator:
    """Fake estimator: truth + a constant offset toward +x (the agentview side), with a synthetic visible cloud (top and +x face)."""
    mode = "fake_cloud"

    def __init__(self, scene, offset=(0.012, 0.0)):
        self.scene, self.offset = scene, np.asarray(offset, float)

    def estimate_with_fallback(self, names, view="multiview", frames=None):
        from cap_pilot.perception import ObjectEstimate
        from cap_pilot.layouts import SPECS
        out = {}
        for n in names:
            p, q = self.scene.object_pose(n); sp = SPECS[n]
            hx, hy, H = sp.half_xy[0], sp.half_xy[1], sp.height
            c = p + np.array([self.offset[0], self.offset[1], 0.0])
            xs, ys, zs = np.linspace(-hx, hx, 20), np.linspace(-hy, hy, 20), np.linspace(0, H, 20)
            top = [(c[0] + x, c[1] + y, self.scene.table_top + H) for x in xs for y in ys]
            front = [(c[0] + hx, c[1] + y, self.scene.table_top + z) for y in ys for z in zs]
            e = ObjectEstimate(name=n, view=view, center=c.copy(), yaw=0.0, R=np.eye(3), extent=np.array([2 * hx, 2 * hy, H]), n_points=800,
                               scores={"agentview": 0.5, "robot0_eye_in_hand": 0.4}, merge_mode="union", failed=False)
            e.points = np.array(top + front); e.cam_xyz = {"agentview": [0.607, 0.0, 0.96], "robot0_eye_in_hand": [0.05, 0.0, 0.78]}
            out[n] = e
        return out


LAY = ("aA", "a", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
       {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.02, -0.10, 0.0), "tomato_sauce_1": (0.06, 0.06, 0.0)}, "free", 0.1, 0)


def test_corrector_learns_a_constant_offset_from_contacts(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    from cap_pilot.amodal import AmodalCorrector
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, corrector=AmodalCorrector("binned"), contact_close_steps=60)
    h.state_index = 0
    h.run_layout(Layout(*LAY), 0)
    rows = [json.loads(l) for l in open(tmp_path / "learning.jsonl").read().strip().splitlines()]
    used = [r for r in rows if r["used"]]
    assert used, rows
    cans = [r for r in used if r["obj"] != "cream_cheese_1"]
    assert cans and all(r["key"] == ["medium", "low"] for r in cans)
    assert abs(cans[-1]["k_after"] - 0.012 / cans[-1]["D_est"]) < 0.06 if "D_est" in cans[-1] else abs(cans[-1]["k_after"] - 0.19) < 0.06
    assert all(abs(r["residual_u"] - r["true_residual_u"]) < 0.004 for r in used if not r["contact_at_start"])
    assert all(r["state_index"] == 0 for r in rows)
    st = json.load(open(tmp_path / "corrector_state.json")); assert st["structure"] == "binned" and "medium|low" in st["obs"]
    ex = json.load(open(tmp_path / "executor.json")); assert ex["corrector"]["structure"] == "binned" and ex["params"]["contact_close_steps"] == 60
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    e = per[0]["estimates"]["alphabet_soup_1"]
    assert e["shape"]["cam"] == "agentview" and e["k_used"] == 0.0 and e["center_raw"] is not None and abs(e["k_true"] - 0.012 / e["shape"]["D"]) < 0.02
    later = [p for p in per if p["tag"].endswith("-1")]
    assert later and any(p["estimates"]["alphabet_soup_1"]["k_used"] > 0.0 for p in later)     # fresh estimates use the updated k
    h.close()


def test_learning_uses_est0_for_first_calls(tmp_path, monkeypatch):
    """After prep_o1's second call re-estimates every object, prep_o2's first call (from est0) must be learned against est0's
    raw estimate of that object, not the fresh one."""
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    from cap_pilot.amodal import AmodalCorrector
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, corrector=AmodalCorrector("binned"), contact_close_steps=60)
    seen = {}
    real = h._learn
    def spy(rec, obj, plan, ci):
        e = (h._est0 if ci == 0 else h._raw_est).get(obj)
        seen[(plan, ci, obj)] = None if e is None else e.center_raw.copy()
        return real(rec, obj, plan, ci)
    monkeypatch.setattr(h, "_learn", spy)
    h.run_layout(Layout(*LAY), 0)
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    est0 = next(p for p in per if p["tag"].endswith("est0"))["estimates"]
    key = ("prep_o2", 0, "tomato_sauce_1")
    assert key in seen and np.allclose(seen[key], est0["tomato_sauce_1"]["center_raw"])
    h.close()


def test_bias_and_corrector_are_exclusive(tmp_path):
    from cap_pilot.harness import Harness
    from cap_pilot.amodal import AmodalCorrector
    with pytest.raises(AssertionError):
        Harness(str(tmp_path), perception=_BiasedCloudEstimator, corrector=AmodalCorrector("binned"), bias_xy={"alphabet_soup_1": [0.01, 0.0]})


def test_learning_rows_without_corrector_carry_the_signal(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, contact_close_steps=60)
    h.run_layout(Layout(*LAY), 0)
    rows = [json.loads(l) for l in open(tmp_path / "learning.jsonl").read().strip().splitlines()]
    assert rows and all(r["reason"] == "no_corrector" and not r["used"] for r in rows)
    assert any(r["residual_u"] is not None and r["true_residual_u"] is not None for r in rows)
    assert not os.path.exists(tmp_path / "corrector_state.json")
    h.close()
```

Note for the implementer: in the first test drop the `"D_est"` branch, assert `abs(cans[-1]["k_after"] - 0.012 / 0.062) < 0.06` (the fake cloud's D is the can's diameter 0.062).

- [x] **Step 2: Run the tests to verify they fail**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -k "corrector or est0 or exclusive or without_corrector"`
Expected: FAIL with `TypeError: Harness.__init__() got an unexpected keyword argument 'corrector'` (mark the three scene tests `slow`; the exclusivity test needs a Scene too, mark it slow as well).

- [x] **Step 3: Implement in `harness.py`**

Imports: `from cap_pilot.perception import ..., principal_camera`; `from cap_pilot.amodal import shape_features, observation_from_contact`.

Constructor: signature adds `corrector=None, contact_close_steps: int = 0`; before building the Primitive: `params = params or PrimitiveParams(); if contact_close_steps: params.contact_close_steps = int(contact_close_steps)`; `assert not (corrector is not None and bias_xy), "bias_xy and a corrector are mutually exclusive"`; `self.corrector = corrector; self._est0, self._raw_est, self.state_index = {}, {}, None`; `self.w_learn = Writer(os.path.join(out_dir, "learning.jsonl"))`; executor.json gains `"corrector": (None if corrector is None else corrector.describe())` (params already carry `contact_close_steps`).

`estimate()` perception branch becomes:

```python
        if self.perception is not None:
            ests = self.perception.estimate_with_fallback(list(self.ESTIMATED), self.perception_view)
            for n, e in ests.items():
                if e.failed or e.center is None:
                    continue
                e.center_raw = np.asarray(e.center, float).copy()
                if n in self.bias_xy:
                    e.center = e.center - np.array([self.bias_xy[n][0], self.bias_xy[n][1], 0.0])
                if e.points is not None and len(e.points) and e.cam_xyz:
                    cam = principal_camera(e)
                    e.shape = shape_features(e.points, e.center_raw, e.cam_xyz[cam], cam, self.scene.table_top)
                    if self.corrector is not None:
                        cxy, e.corr_info = self.corrector.correct(e.center_raw[:2], e.shape)
                        e.center = np.array([cxy[0], cxy[1], e.center_raw[2]], float)
            st, info = estimate_to_state(state, ests, self.canonical, fallback=self._last_est or None)
            for n in ests:
                if info["source"].get(n) not in ("fallback", "none"):
                    self._last_est[n] = st.poses[n]
            self._failed_objects = list(info["failed"])
            self._sig = {n: self_signals(e, max_footprint(n)) for n, e in ests.items()}
            if tag.endswith("est0"):
                self._est0 = dict(ests)
            self._raw_est = dict(ests)
            self.w_percep.write({"tag": tag, "layout_id": self._cur[0], "k": self._cur[1], "state_index": self.state_index, "view": self.perception_view, "info": info,
                                 "estimates": {n: self._percep_row(e, state.poses[n][0]) for n, e in ests.items()}})
            return st
```

with

```python
    def _percep_row(self, e, true_pos) -> dict:
        d = e.to_dict()
        tx, ty = float(true_pos[0]), float(true_pos[1])
        d.update({"true_xy": [tx, ty], "err_xy": None, "err_raw_xy": None, "k_used": None, "n_key": None, "key": None, "arm": None, "k_true": None})
        if e.failed or e.center is None:
            return d
        d["err_xy"] = [float(e.center[0] - tx), float(e.center[1] - ty)]
        raw = e.center_raw if e.center_raw is not None else e.center
        d["err_raw_xy"] = [float(raw[0] - tx), float(raw[1] - ty)]
        if e.corr_info is not None:
            d.update({"k_used": e.corr_info["k"], "n_key": e.corr_info["n"], "key": e.corr_info["key"], "arm": e.corr_info.get("arm")})
        if e.shape is not None and e.shape.D > 1e-9:
            d["k_true"] = float(((raw[0] - tx) * e.shape.d_xy[0] + (raw[1] - ty) * e.shape.d_xy[1]) / e.shape.D)
        return d
```

`run_layout`: `base` gains `"state_index": self.state_index`; the est0 call keeps its tag ending in `est0`; after `rec = self.prim.execute(...)` add `self._learn(rec, obj, plan, ci)`; after the plan loop, if `self.corrector is not None`: `json.dump(self.corrector.state(), open(os.path.join(self.out, "corrector_state.json"), "w"), indent=1)`.

```python
    def _learn(self, rec, obj: str, plan: str, ci: int) -> None:
        """One learning row per executed call with a contact log; updates the corrector from agent-visible quantities only."""
        contact = rec.contact
        if contact is None:
            return
        e = (self._est0 if ci == 0 else self._raw_est).get(obj)
        row = {"call_id": rec.call_id, "layout_id": self._cur[0], "k": self._cur[1], "plan": plan, "call_index": ci, "state_index": self.state_index, "obj": obj,
               "key": None, "k_before": None, "k_after": None, "n": None, "used": False, "reason": "", "k_obs": None, "residual_u": None, "du": None,
               "gap_final": contact.get("gap_final"), "w_est_u": None, "contact_at_start": bool(any(contact.get("contact_at_start", []))),
               "held_after_lift": bool(contact.get("held_after_lift")), "success": bool(rec.success), "failure_stage": rec.failure_stage,
               "true_residual_u": None, "intended_object": None, "k_true": None, "err_raw_norm": None}
        bodies = [b for b in contact.get("truth_body", []) if b]
        row["intended_object"] = bool(bodies) and all(b == f"{obj}_main" for b in bodies)
        if e is None or e.failed or e.shape is None or e.points is None:
            row["reason"] = "no_estimate"; self.w_learn.write(row); return
        obs = observation_from_contact(contact, e.center_raw, e.points, e.shape)
        c_true = np.asarray(rec.pre_poses[obj][0], float)[:2]
        err_raw = e.center_raw[:2] - c_true
        row["err_raw_norm"] = float(np.linalg.norm(err_raw))
        row["k_true"] = float((err_raw @ np.asarray(e.shape.d_xy)) / e.shape.D) if e.shape.D > 1e-9 else None
        if obs is not None:
            u = np.asarray(contact["u_xy"], float)
            row.update({"residual_u": obs.residual_u, "du": obs.du, "w_est_u": obs.w_est_u, "true_residual_u": float((c_true - e.center_raw[:2]) @ u)})
        if self.corrector is None:
            row["reason"] = "no_corrector"
        elif self.corrector.signal == "binary":
            res = self.corrector.reward(e.shape, e.corr_info or {}, bool(contact.get("held_after_lift")))
            row.update({k: res[k] for k in ("key", "k_before", "k_after", "n", "used", "reason")})
        elif obs is None:
            k0, n0 = self.corrector.coefficient(e.shape)
            row.update({"key": list(self.corrector.key(e.shape)), "k_before": k0, "k_after": k0, "n": n0, "reason": "no_contact"})
        else:
            res = self.corrector.observe(e.shape, obs)
            row.update({k: res[k] for k in ("key", "k_before", "k_after", "n", "used", "reason", "k_obs")})
        self.w_learn.write(row)
```

`close()` also closes `w_learn`. Worker/transfer scripts are untouched (they never pass a corrector).

- [x] **Step 4: Run the tests**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q`
Expected: all pass. Then `pilot/run.sh pytest tests -q` → pure suite green.

- [x] **Step 5: Ledger** `Task 5: complete (...)`.

---

### Task 6: Sequential driver `run_online.py`

**Files:**
- Create: `pilot/scripts/run_online.py`

**Interfaces:**
- Consumes: `Harness(out, perception="sam3", corrector=..., bias_xy=..., contact_close_steps=...)`, `AmodalCorrector`, `cap_pilot.layouts.load`.
- Produces: an output directory with `layouts.json, splits.json, [band_relabel.json], order.json ([{"state_index", "layout_id", "k"}]), calls/plans/rollouts/features/perception/learning.jsonl, executor.json, corrector_state.json, log lines`.

- [x] **Step 1: Write the script**

```python
"""One sequential online-learning run of the amodal corrector over the pilot states (spec Section 7).
Usage: pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/o_binned_s0 --condition binned --order-seed 0"""
from __future__ import annotations
import argparse, json, os, shutil, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.harness import Harness  # noqa: E402
from cap_pilot.layouts import load  # noqa: E402
from cap_pilot.amodal import AmodalCorrector  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CONDITIONS = {"none": None, "priv": None, "binned": ("binned", "contact"), "global": ("global", "contact"), "param": ("param", "contact"), "bandit": ("binned", "binary")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--condition", required=True, choices=sorted(CONDITIONS)); ap.add_argument("--order-seed", type=int, default=0)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--contact-close", type=int, default=60); ap.add_argument("--video-every", type=int, default=0)
    ap.add_argument("--bias-json", default=os.path.join(HERE, "..", "..", "outputs", "pilot", "perception_a", "bias.json"))
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114")
    a = ap.parse_args()
    out, src = os.path.abspath(a.out), os.path.abspath(a.layouts_from); os.makedirs(out, exist_ok=True)
    shutil.copy(os.path.join(src, "layouts.json"), os.path.join(out, "layouts.json"))
    sp = os.path.join(src, "splits_stratified.json") if os.path.exists(os.path.join(src, "splits_stratified.json")) else os.path.join(src, "splits.json")
    shutil.copy(sp, os.path.join(out, "splits.json"))
    if os.path.exists(os.path.join(src, "band_relabel.json")):
        shutil.copy(os.path.join(src, "band_relabel.json"), os.path.join(out, "band_relabel.json"))
    lays = load(os.path.join(out, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)]
    order = np.random.default_rng(a.order_seed).permutation(len(jobs))
    jobs = [jobs[i] for i in order][: (a.limit or None)]
    json.dump([{"state_index": i, "layout_id": l.layout_id, "k": k} for i, (l, k) in enumerate(jobs)], open(os.path.join(out, "order.json"), "w"), indent=1)
    spec = CONDITIONS[a.condition]
    corrector = None if spec is None else AmodalCorrector(spec[0], spec[1], seed=a.order_seed)
    bias = json.load(open(a.bias_json)) if a.condition == "priv" else None
    h = Harness(out, video_every=a.video_every, perception="sam3", corrector=corrector, bias_xy=bias, contact_close_steps=a.contact_close, sam3_url=a.sam3_url)
    json.dump({"condition": a.condition, "order_seed": a.order_seed, "n_states": len(jobs), "contact_close": a.contact_close, "bias_json": a.bias_json if bias else None},
              open(os.path.join(out, "run.json"), "w"), indent=1)
    t0 = time.time()
    for i, (l, k) in enumerate(jobs):
        h.state_index = i
        recs = h.run_layout(l, k)
        ks = "" if corrector is None else " k=" + json.dumps({"|".join(kk): round(float(np.median([o for o, _ in v])), 3) for kk, v in corrector.obs.items()}) if corrector.signal == "contact" else ""
        print(f"[{a.condition} s{a.order_seed} {time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k}: " +
              ", ".join(f"{r.get('plan')}={'OK' if r.get('success') else 'x:' + str(r.get('failure_stage'))}" for r in recs) + ks, flush=True)
    h.close()
    print("run done", a.condition, a.order_seed)


if __name__ == "__main__":
    main()
```

- [x] **Step 2: Smoke run (server up)**

Run: `pilot/serve_sam3.sh start && pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/o_smoke --condition binned --order-seed 0 --limit 2 2>&1 | tail -5`
Expected: two progress lines, `run done binned 0`; `o_smoke/` holds `order.json` with 2 entries, `learning.jsonl` with rows, `corrector_state.json`, `perception.jsonl` estimates with `shape`; `executor.json["corrector"]["structure"] == "binned"`. Delete `o_smoke` afterwards.

- [x] **Step 3: Ledger** `Task 6: complete (...)`.

---

### Task 7: Analysis module and script

**Files:**
- Create: `pilot/cap_pilot/amodal_stats.py`
- Create: `pilot/scripts/analyze_online.py`
- Test: `pilot/tests/test_amodal_stats.py`

**Interfaces:**
- Consumes: run directories (`plans.jsonl` with `state_index`, `learning.jsonl`, `perception.jsonl`, `order.json`, `calls.jsonl`), `cap_pilot.methods.load_run`, `cap_pilot.perception_stats.cluster_bootstrap_mean, paired_run_diff`.
- Produces: `load_learning(out_dir) -> DataFrame`, `load_estimates(out_dir) -> DataFrame` (one row per estimate per object: `tag, layout_id, k, state_index, obj, key, k_used, n_key, k_true, err_raw_norm, err_norm, err_xy, shape.*`), `windows(n, n_windows=6) -> list[(lo, hi)]`, `paired_windows(plans_run, plans_none, plans_priv, n_windows) -> list[dict(window, n, success_run, success_none, success_priv, gain)]`, `final_third(plans_run, plans_none, plans_priv) -> dict(gain, diff_none{point, ci}, n)`, `k_trajectory(learn, key) -> list[(n, k_after)]`, `settles_within(traj, k_true, tol=0.05, from_n=20) -> dict(ok, n_first_within, max_dev_after)`, `truth_k(estimates, key) -> dict(median, n)`, `residual_metrics(estimates, learn, objs, states, half_slack) -> dict(n, median_err, frac_within)`, `signal_accuracy(learn) -> dict`, `object_success(calls_a, calls_b) -> dict[obj -> paired diff]`, `identity_rate(learn) -> float`, `verdicts(report) -> dict`, `render_markdown(report) -> str`.

- [x] **Step 1: Write the failing tests**

```python
# pilot/tests/test_amodal_stats.py
import numpy as np, pandas as pd


def plans(n_states, success_fn, seed=0):
    rows = []
    for i in range(n_states):
        for plan in ("direct", "prep_o1", "prep_o2"):
            rows.append({"layout_id": f"L{i}", "parent_id": f"P{i // 2}", "k": 0, "plan": plan, "state_index": i, "success": bool(success_fn(i, plan)), "sim_seconds": 10.0, "band": "free"})
    return pd.DataFrame(rows)


def test_windows_cover_the_order():
    from cap_pilot.amodal_stats import windows
    w = windows(336, 6)
    assert w[0] == (0, 56) and w[-1] == (280, 336) and sum(hi - lo for lo, hi in w) == 336


def test_paired_windows_and_gain_fraction():
    from cap_pilot.amodal_stats import paired_windows, final_third
    none = plans(60, lambda i, p: False); priv = plans(60, lambda i, p: True)
    run = plans(60, lambda i, p: i >= 30)                      # learns half-way
    w = paired_windows(run, none, priv, 6)
    assert len(w) == 6 and w[0]["gain"] == 0.0 and w[-1]["gain"] == 1.0 and w[0]["n"] == 30
    ft = final_third(run, none, priv)
    assert ft["gain"] == 1.0 and ft["diff_none"]["point"] == 1.0 and ft["diff_none"]["ci"][0] > 0.0 and ft["n"] == 60


def test_k_trajectory_settles():
    from cap_pilot.amodal_stats import k_trajectory, settles_within
    learn = pd.DataFrame([{"key": ["medium", "low"], "used": True, "n": i + 1, "k_after": 0.19 + (0.2 if i < 5 else 0.01) * (-1) ** i, "state_index": i} for i in range(30)])
    traj = k_trajectory(learn, ("medium", "low"))
    assert len(traj) == 30 and traj[0][0] == 1
    s = settles_within(traj, 0.19, tol=0.05, from_n=20)
    assert s["ok"] and s["n_first_within"] == 6 and s["max_dev_after"] <= 0.011
    assert not settles_within(traj, 0.40, tol=0.05, from_n=20)["ok"]


def test_truth_k_and_residual_metrics():
    from cap_pilot.amodal_stats import truth_k, residual_metrics
    est = pd.DataFrame([{"obj": "alphabet_soup_1", "key": ["medium", "low"], "k_true": 0.2 + 0.01 * i, "err_raw_norm": 0.012, "err_norm": 0.003 * (i % 3), "state_index": i, "tag": f"t{i}"} for i in range(9)]
                       + [{"obj": "alphabet_soup_1", "key": ["medium", "low"], "k_true": 3.0, "err_raw_norm": 0.2, "err_norm": 0.2, "state_index": 9, "tag": "t9"}])
    assert abs(truth_k(est, ("medium", "low"))["median"] - 0.24) < 1e-9 and truth_k(est, ("medium", "low"))["n"] == 9      # gross row excluded
    learn = pd.DataFrame([{"call_id": f"c{i}", "obj": "alphabet_soup_1", "state_index": i, "intended_object": i != 4, "call_index": 0, "tag": f"t{i}"} for i in range(10)])
    r = residual_metrics(est, learn, ["alphabet_soup_1"], set(range(10)), 0.00425)
    assert r["n"] == 8 and abs(r["median_err"] - 0.003) < 1e-9 and abs(r["frac_within"] - 5 / 8) < 1e-9


def test_signal_accuracy_and_identity_rate():
    from cap_pilot.amodal_stats import signal_accuracy, identity_rate
    learn = pd.DataFrame([{"residual_u": 0.010 + e, "true_residual_u": 0.010, "contact_at_start": s, "intended_object": i % 4 != 0}
                          for i, (e, s) in enumerate([(0.0005, False), (-0.0008, False), (0.0025, True), (0.0015, True)])])
    acc = signal_accuracy(learn)
    assert abs(acc["mad_all"] - 0.00115) < 1e-9 and abs(acc["mad_clean"] - 0.00065) < 1e-9 and acc["n"] == 4
    assert abs(identity_rate(learn) - 0.25) < 1e-9


def test_verdict_rules():
    from cap_pilot.amodal_stats import verdicts
    rep = {"runs": {"o_binned_s0": {"final": {"gain": 0.85, "diff_none": {"point": 0.2, "ci": [0.1, 0.3]}}, "settle": {"ok": True}},
                    "o_binned_s1": {"final": {"gain": 0.9, "diff_none": {"point": 0.2, "ci": [0.1, 0.3]}}, "settle": {"ok": True}},
                    "o_global_s0": {"final": {"gain": 0.3, "diff_none": {"point": 0.05, "ci": [-0.1, 0.2]}}},
                    "o_bandit_s0": {"final": {"gain": 0.5, "diff_none": {"point": 0.1, "ci": [0.0, 0.2]}}}},
           "structure": {"binned_minus_global": {"point": 0.2, "ci": [0.1, 0.3]}, "object_harmed": {"cream_cheese_1": {"point": -0.2, "ci": [-0.3, -0.1]}}},
           "residual": {"binned": {"median_err": 0.003, "frac_within": 0.6}, "priv": {"median_err": 0.003, "frac_within": 0.62}},
           "signal_accuracy": {"mad_all": 0.0015, "mad_clean": 0.0006},
           "neutral": {"none_vs_p_raw": {"point": 0.01, "ci": [-0.02, 0.04]}, "priv_vs_p_corr": {"point": -0.01, "ci": [-0.04, 0.02]}}}
    v = verdicts(rep)
    assert v["A-1"] and v["A-2"] and v["A-3"] and v["A-4"] and v["A-6"] and v["A-7"]
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_amodal_stats.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.amodal_stats'`.

- [x] **Step 3: Implement `amodal_stats.py`**

```python
"""Pure analysis of the online amodal-corrector runs (spec Section 8): paired learning curves, k trajectories, truth k, residuals, verdicts."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean

HALF_SLACK = {"cream_cheese_1": 0.00925, "alphabet_soup_1": 0.00425, "tomato_sauce_1": 0.00425}
CANS = ("alphabet_soup_1", "tomato_sauce_1")
GROSS_M = 0.03


def _rows(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


def load_learning(out_dir: str) -> pd.DataFrame:
    df = pd.DataFrame(_rows(os.path.join(out_dir, "learning.jsonl")))
    return df


def load_estimates(out_dir: str) -> pd.DataFrame:
    rows = []
    for p in _rows(os.path.join(out_dir, "perception.jsonl")):
        for obj, e in p["estimates"].items():
            sh = e.get("shape") or {}
            err = e.get("err_xy"); raw = e.get("err_raw_xy")
            rows.append({"tag": p["tag"], "layout_id": p["layout_id"], "k": p["k"], "state_index": p.get("state_index"), "obj": obj, "key": e.get("key"),
                         "k_used": e.get("k_used"), "n_key": e.get("n_key"), "k_true": e.get("k_true"), "failed": e.get("failed"),
                         "err_norm": None if err is None else float(np.hypot(*err)), "err_raw_norm": None if raw is None else float(np.hypot(*raw)),
                         "err_xy": err, "hd": sh.get("hd"), "D": sh.get("D"), "H": sh.get("H"), "elev_deg": sh.get("elev_deg"), "top_visible": sh.get("top_visible"), "cam": sh.get("cam")})
    return pd.DataFrame(rows)


def windows(n: int, n_windows: int = 6) -> list:
    edges = np.linspace(0, n, n_windows + 1).round().astype(int)
    return [(int(edges[i]), int(edges[i + 1])) for i in range(n_windows)]


def _merge(run: pd.DataFrame, none: pd.DataFrame, priv: pd.DataFrame) -> pd.DataFrame:
    key = ["layout_id", "k", "plan"]
    m = run[key + ["parent_id", "state_index", "success"]].merge(none[key + ["success"]], on=key, suffixes=("", "_none"))
    m = m.merge(priv[key + ["success"]].rename(columns={"success": "success_priv"}), on=key)
    return m


def _gain(m: pd.DataFrame):
    s_run, s_none, s_priv = m["success"].mean(), m["success_none"].mean(), m["success_priv"].mean()
    gain = None if s_priv - s_none <= 1e-12 else float((s_run - s_none) / (s_priv - s_none))
    return float(s_run), float(s_none), float(s_priv), gain


def paired_windows(run, none, priv, n_windows: int = 6) -> list:
    m = _merge(run, none, priv); n_states = int(m["state_index"].max()) + 1
    out = []
    for lo, hi in windows(n_states, n_windows):
        w = m[(m["state_index"] >= lo) & (m["state_index"] < hi)]
        s_run, s_none, s_priv, gain = _gain(w)
        out.append({"window": [lo, hi], "n": int(len(w)), "success_run": s_run, "success_none": s_none, "success_priv": s_priv, "gain": gain})
    return out


def final_third(run, none, priv, n_boot: int = 500, seed: int = 0) -> dict:
    m = _merge(run, none, priv); n_states = int(m["state_index"].max()) + 1
    w = m[m["state_index"] >= n_states - n_states // 3]
    s_run, s_none, s_priv, gain = _gain(w)
    d = w["success"].astype(float) - w["success_none"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d, w["parent_id"], n_boot, seed)
    return {"n": int(len(w)), "success_run": s_run, "success_none": s_none, "success_priv": s_priv, "gain": gain, "diff_none": {"point": mean, "ci": [lo, hi]}}


def k_trajectory(learn: pd.DataFrame, key) -> list:
    if learn.empty:
        return []
    sel = learn[learn["used"].fillna(False).astype(bool) & learn["key"].apply(lambda k: k is not None and tuple(k) == tuple(key))]
    return [(int(r["n"]), float(r["k_after"])) for _, r in sel.sort_values("state_index", kind="stable").iterrows()]


def settles_within(traj: list, k_true: float, tol: float = 0.05, from_n: int = 20) -> dict:
    devs = [(n, abs(k - k_true)) for n, k in traj]
    after = [d for n, d in devs if n >= from_n]
    first = next((n for n, d in devs if d <= tol), None)
    return {"ok": bool(after) and max(after) <= tol, "n_first_within": first, "max_dev_after": (max(after) if after else None), "n_total": len(traj)}


def truth_k(estimates: pd.DataFrame, key) -> dict:
    sel = estimates[estimates["key"].apply(lambda k: k is not None and tuple(k) == tuple(key)) & estimates["k_true"].notna() & (estimates["err_raw_norm"] < GROSS_M)]
    return {"median": (float(sel["k_true"].median()) if len(sel) else None), "n": int(len(sel)), "iqr": (float(sel["k_true"].quantile(0.75) - sel["k_true"].quantile(0.25)) if len(sel) else None)}


def residual_metrics(estimates: pd.DataFrame, learn: pd.DataFrame, objs, states, half_slack: float) -> dict:
    """Corrected error of the estimates whose grasp closed on the intended object, on the given states."""
    good = learn[learn["intended_object"].fillna(False).astype(bool) & learn["obj"].isin(objs)]
    tags = set(good["tag"]) if "tag" in good else set()
    sel = estimates[estimates["obj"].isin(objs) & estimates["state_index"].isin(states) & estimates["err_norm"].notna()]
    if tags:
        sel = sel[sel["tag"].isin(tags)]
    if sel.empty:
        return {"n": 0, "median_err": None, "frac_within": None}
    return {"n": int(len(sel)), "median_err": float(sel["err_norm"].median()), "frac_within": float((sel["err_norm"] <= half_slack).mean())}


def signal_accuracy(learn: pd.DataFrame) -> dict:
    sel = learn[learn["residual_u"].notna() & learn["true_residual_u"].notna()]
    dev = (sel["residual_u"] - sel["true_residual_u"]).abs()
    clean = dev[~sel["contact_at_start"].astype(bool)]
    return {"n": int(len(sel)), "mad_all": (float(dev.median()) if len(dev) else None), "mad_clean": (float(clean.median()) if len(clean) else None),
            "n_clean": int(len(clean)), "p90_all": (float(dev.quantile(0.9)) if len(dev) else None)}


def identity_rate(learn: pd.DataFrame) -> float:
    sel = learn[learn["intended_object"].notna()]
    return float(1.0 - sel["intended_object"].astype(bool).mean()) if len(sel) else float("nan")


def object_success(calls_a: pd.DataFrame, calls_b: pd.DataFrame, n_boot: int = 500, seed: int = 0) -> dict:
    """Per grasped object, paired (by call_id) success of b minus a with a parent bootstrap."""
    m = calls_a[["call_id", "obj", "parent_id", "success"]].merge(calls_b[["call_id", "success"]], on="call_id", suffixes=("_a", "_b"))
    out = {}
    for obj, g in m.groupby("obj"):
        d = g["success_b"].astype(float) - g["success_a"].astype(float)
        mean, lo, hi = cluster_bootstrap_mean(d, g["parent_id"], n_boot, seed)
        out[obj] = {"point": mean, "ci": [lo, hi], "n": int(len(g)), "success_a": float(g["success_a"].mean()), "success_b": float(g["success_b"].mean())}
    return out


def verdicts(rep: dict) -> dict:
    runs = rep["runs"]
    binned = [r for n, r in runs.items() if n.startswith("o_binned")]
    a1 = bool(binned) and all(r["final"]["gain"] is not None and r["final"]["gain"] >= 0.8 and r["final"]["diff_none"]["ci"][0] > 0 for r in binned)
    a2 = bool(binned) and all(r.get("settle", {}).get("ok") for r in binned)
    st = rep.get("structure", {})
    a3 = bool(st) and st["binned_minus_global"]["ci"][0] > 0 and any(v["ci"][1] < 0 for v in st.get("object_harmed", {}).values())
    res = rep.get("residual", {})
    a4 = bool(res) and res["binned"]["median_err"] is not None and res["binned"]["median_err"] <= 0.005 and res["priv"]["frac_within"] and res["binned"]["frac_within"] >= 0.9 * res["priv"]["frac_within"]
    sa = rep.get("signal_accuracy", {})
    a6 = bool(sa) and sa["mad_all"] is not None and sa["mad_all"] <= 0.002 and sa["mad_clean"] is not None and sa["mad_clean"] <= 0.001
    ne = rep.get("neutral", {})
    within = lambda d: d is not None and (abs(d["point"]) <= 0.03 or d["ci"][0] <= 0.0 <= d["ci"][1])
    a7 = bool(ne) and within(ne.get("none_vs_p_raw")) and within(ne.get("priv_vs_p_corr"))
    return {"A-1": a1, "A-2": a2, "A-3": a3, "A-4": a4, "A-6": a6, "A-7": a7}


def render_markdown(rep: dict) -> str:
    L = [f"# Amodal corrector report", "", "## Learning curves (success per window; none / priv on the same states)", ""]
    names = list(rep["runs"])
    L.append("| window | " + " | ".join(names) + " | none | priv |"); L.append("|---|" + "---|" * (len(names) + 2))
    n_w = len(next(iter(rep["runs"].values()))["windows"])
    for i in range(n_w):
        w0 = next(iter(rep["runs"].values()))["windows"][i]
        cells = [f"{rep['runs'][n]['windows'][i]['success_run']:.3f} ({rep['runs'][n]['windows'][i]['gain'] if rep['runs'][n]['windows'][i]['gain'] is None else round(rep['runs'][n]['windows'][i]['gain'], 2)})" for n in names]
        L.append(f"| {w0['window'][0]}-{w0['window'][1]} | " + " | ".join(cells) + f" | {w0['success_none']:.3f} | {w0['success_priv']:.3f} |")
    L += ["", "## Final third", "", "| run | success | none | priv | gain | diff vs none [CI] |", "|---|---|---|---|---|---|"]
    for n in names:
        f = rep["runs"][n]["final"]
        L.append(f"| {n} | {f['success_run']:.3f} | {f['success_none']:.3f} | {f['success_priv']:.3f} | {'-' if f['gain'] is None else f'{f['gain']:.2f}'} | {f['diff_none']['point']:+.3f} [{f['diff_none']['ci'][0]:+.3f}, {f['diff_none']['ci'][1]:+.3f}] |")
    L += ["", "## k per key", "", f"- truth k (o_none, non-gross): {json.dumps(rep.get('truth_k'))}"]
    for n in names:
        L.append(f"- {n}: final k {json.dumps(rep['runs'][n].get('k_final'))}; settle {json.dumps(rep['runs'][n].get('settle'))}; identity error rate {rep['runs'][n].get('identity_rate')}")
    L += ["", "## Residuals (cans, intended object, final third)", "", f"{json.dumps(rep.get('residual'), indent=1)}", "",
          "## Structure and signal", "", f"{json.dumps(rep.get('structure'), indent=1)}", "", f"- signal accuracy (o_none): {json.dumps(rep.get('signal_accuracy'))}",
          f"- bandit: {json.dumps(rep.get('bandit'))}", f"- param: {json.dumps(rep.get('param'))}", f"- neutrality of the slowed close: {json.dumps(rep.get('neutral'))}", "",
          "## Verdicts", ""] + [f"- {k}: {v}" for k, v in rep["verdicts"].items()]
    return "\n".join(L) + "\n"
```

- [x] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_amodal_stats.py -q`
Expected: `6 passed` (adjust nothing in the tests; fix the module until they pass).

- [x] **Step 5: Write `analyze_online.py`**

```python
"""Report over the online amodal-corrector runs (spec Section 8).
Usage: pilot/run.sh python scripts/analyze_online.py --root ../outputs/pilot --runs o_binned_s0,o_binned_s1,o_binned_s2,o_global_s0,o_param_s0,o_bandit_s0 --none o_none_s0 --priv o_priv_s0 --out ../outputs/pilot/amodal_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd  # noqa: E402
from cap_pilot.methods import load_run  # noqa: E402
from cap_pilot.perception_stats import paired_run_diff  # noqa: E402
from cap_pilot.amodal_stats import (load_learning, load_estimates, paired_windows, final_third, k_trajectory, settles_within, truth_k, residual_metrics,  # noqa: E402
                                    signal_accuracy, identity_rate, object_success, verdicts, render_markdown, CANS, HALF_SLACK)

CAN_KEY = ("medium", "low"); CHEESE_KEY = ("flat", "low")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot"))
    ap.add_argument("--runs", required=True); ap.add_argument("--none", default="o_none_s0"); ap.add_argument("--priv", default="o_priv_s0")
    ap.add_argument("--p-raw", default="p_raw"); ap.add_argument("--p-corr", default="p_corr"); ap.add_argument("--out", required=True)
    ap.add_argument("--windows", type=int, default=6)
    a = ap.parse_args()
    P = lambda n: os.path.join(a.root, n)
    none, priv = load_run(P(a.none)), load_run(P(a.priv))
    est_none = load_estimates(P(a.none)); learn_none = load_learning(P(a.none))
    n_states = int(none.plans["state_index"].max()) + 1; final_states = set(range(n_states - n_states // 3, n_states))
    rep = {"n_states": n_states, "truth_k": {"can": truth_k(est_none, CAN_KEY), "cheese": truth_k(est_none, CHEESE_KEY)},
           "signal_accuracy": signal_accuracy(learn_none), "runs": {}, "residual": {}, "structure": {}, "bandit": {}, "param": {}}
    runs = {}
    for name in a.runs.split(","):
        r = load_run(P(name)); learn = load_learning(P(name)); est = load_estimates(P(name)); runs[name] = (r, learn, est)
        st = json.load(open(os.path.join(P(name), "corrector_state.json"))) if os.path.exists(os.path.join(P(name), "corrector_state.json")) else {}
        traj = k_trajectory(learn, CAN_KEY) if not name.startswith("o_global") else k_trajectory(learn, ("all",))
        kt = rep["truth_k"]["can"]["median"]
        entry = {"windows": paired_windows(r.plans, none.plans, priv.plans, a.windows), "final": final_third(r.plans, none.plans, priv.plans),
                 "k_final": {k: (float(np.median([o for o, _ in v])) if v else None) for k, v in st.get("obs", {}).items()} if st.get("signal") == "contact" else
                            ({k: float(st["arms"][int(np.argmax(np.asarray(al) / (np.asarray(al) + np.asarray(st["beta"][k]))))]) for k, al in st.get("alpha", {}).items()} if st else {}),
                 "n_obs": {k: len(v) for k, v in st.get("obs", {}).items()}, "settle": settles_within(traj, kt) if kt is not None and traj else {"ok": False, "n_total": len(traj)},
                 "identity_rate": identity_rate(learn), "reasons": learn["reason"].value_counts().to_dict() if len(learn) else {}}
        rep["runs"][name] = entry
    # residuals: main condition (first binned run) vs priv
    first_binned = next((n for n in runs if n.startswith("o_binned")), None)
    if first_binned:
        r, learn, est = runs[first_binned]
        rep["residual"] = {"binned": residual_metrics(est, learn, CANS, final_states, HALF_SLACK["alphabet_soup_1"]),
                           "priv": residual_metrics(load_estimates(P(a.priv)), learn_none.assign(intended_object=True) if learn_none.empty else load_learning(P(a.priv)), CANS, final_states, HALF_SLACK["alphabet_soup_1"]),
                           "none": residual_metrics(est_none, learn_none, CANS, final_states, HALF_SLACK["alphabet_soup_1"]),
                           "cheese_binned": residual_metrics(est, learn, ["cream_cheese_1"], final_states, HALF_SLACK["cream_cheese_1"])}
    # structure: binned (first) minus global, and per-object harm under global vs binned
    g = next((n for n in runs if n.startswith("o_global")), None)
    if first_binned and g:
        rb, rg = runs[first_binned][0], runs[g][0]
        rep["structure"] = {"binned_minus_global": paired_run_diff(rg.plans, rb.plans, (0.0,))["0.0"], "object_harmed": object_success(rb.calls, rg.calls),
                            "global_vs_none_by_object": object_success(none.calls, rg.calls), "binned_vs_none_by_object": object_success(none.calls, rb.calls)}
    b = next((n for n in runs if n.startswith("o_bandit")), None)
    if first_binned and b:
        rb, rbd = runs[first_binned][0], runs[b][0]
        learn_b = runs[b][1]; pulls = learn_b[learn_b["used"].fillna(False).astype(bool)]
        rep["bandit"] = {"bandit_minus_binned_final": final_third(rbd.plans, none.plans, priv.plans)["diff_none"], "binned_final": rep["runs"][first_binned]["final"]["diff_none"],
                         "n_pulls_can_key": int(pulls["key"].apply(lambda k: k is not None and tuple(k) == CAN_KEY).sum()),
                         "n_contacts_to_settle_binned": rep["runs"][first_binned]["settle"].get("n_first_within")}
    p = next((n for n in runs if n.startswith("o_param")), None)
    if p:
        st = json.load(open(os.path.join(P(p), "corrector_state.json")))
        ab = st.get("param") or [0.0, 0.0]
        rep["param"] = {"a_b": ab, "k_at_hd_0.3": float(np.clip(ab[0] + ab[1] * 0.3, 0, 1)), "k_at_hd_1.2": float(np.clip(ab[0] + ab[1] * 1.2, 0, 1)), "final": rep["runs"][p]["final"]}
    p_raw, p_corr = load_run(P(a.p_raw)), load_run(P(a.p_corr))
    rep["neutral"] = {"none_vs_p_raw": paired_run_diff(p_raw.plans, none.plans, (0.0,))["0.0"], "priv_vs_p_corr": paired_run_diff(p_corr.plans, priv.plans, (0.0,))["0.0"],
                      "success": {"p_raw": float(p_raw.plans["success"].mean()), "none": float(none.plans["success"].mean()), "p_corr": float(p_corr.plans["success"].mean()), "priv": float(priv.plans["success"].mean())}}
    rep["verdicts"] = verdicts(rep)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    open(a.out + ".md", "w").write(render_markdown(rep))
    print(render_markdown(rep))


if __name__ == "__main__":
    main()
```

- [x] **Step 6: Smoke the script on the Task 6 smoke output** (or on `--limit 6` runs of `none`, `priv`, `binned` produced during Task 8's first minutes) to check it runs end to end; `pilot/run.sh pytest tests -q` green.

- [x] **Step 7: Ledger** `Task 7: complete (...)`.

---

### Task 8: Pre-declaration and the runs

**Files:**
- Create: `docs/capability-amodal-predeclaration.md`
- Outputs: `outputs/pilot/o_none_s0, o_priv_s0, o_binned_s0, o_binned_s1, o_binned_s2, o_global_s0, o_param_s0, o_bandit_s0`

- [x] **Step 1: Write the pre-declaration** (spec Sections 7-8 verbatim: runs table, windows, criteria A-1 to A-7, what is reported without a verdict), dated before the first full run starts.

- [x] **Step 2: Launch batch 1** (server up; three processes; logs under `outputs/pilot/<run>.log`):

```bash
cd pilot
for c in "binned 0" "none 0" "priv 0"; do set -- $c
  nohup ./run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/o_${1}_s${2} --condition $1 --order-seed $2 > ../outputs/pilot/o_${1}_s${2}.log 2>&1 &
  sleep 5; done
```

Expected: three progress streams; about 60-90 minutes.

- [x] **Step 3: Launch batch 2** when batch 1 is done: `binned 1`, `binned 2`, `global 0`. **Batch 3**: `param 0`, `bandit 0`.

- [x] **Step 4: Ledger** the run summaries (n plans, invalid, perception_failed, success, k per key at the end, wall).

---

### Task 9: Analysis, results, review

**Files:**
- Create: `docs/capability-amodal-results.md`
- Modify: `docs/capability-transfer-pilot.md` (status line), memory file `capability-pilot-harness.md`

- [x] **Step 1: Run the analysis**

`pilot/run.sh python scripts/analyze_online.py --runs o_binned_s0,o_binned_s1,o_binned_s2,o_global_s0,o_param_s0,o_bandit_s0 --out ../outputs/pilot/amodal_report`

- [x] **Step 2: Write the results document**: what was run, the learning curves table, k per key against the truth k, residual tables, structure and signal comparisons, the seven verdicts with the numbers, a plain-language reading, limitations, next step (sub-project B).

- [x] **Step 3: Full suites**: `pilot/run.sh pytest tests -q` and `PILOT_SLOW=1 pilot/run.sh pytest tests -q` (server up).

- [x] **Step 4: Fresh-context review** of the whole change set (most capable model), then one fix pass; ledger the rulings and deferred minors.

- [x] **Step 5: Ledger** `Task 9: complete (...)`; update the memory index entry.
