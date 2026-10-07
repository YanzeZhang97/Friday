# Real-Perception Regime (P) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace regime U's hand-made Gaussian pose noise with ASPIRE's SAM3-based object pose estimator: measure its error structure on the 336 pilot states (Stage A), then run the transfer protocol with the estimator in the loop, raw and bias-corrected (Stage B).

**Architecture:** A new `cap_pilot/perception.py` reproduces ASPIRE's `get_object_pose` pipeline in-process (SAM3 masks over HTTP, depth deprojection, two-view merge, DBSCAN, open3d OBB) with pure, unit-testable helpers and one scene-facing `PoseEstimator`. `cap_pilot/perception_measure.py` drives Stage A per state (home views, oracle masks, occlusion truth, close-up look); `cap_pilot/perception_stats.py` holds the pure Stage A/B statistics. The harness gets an injectable estimator with a fallback chain and a `perception.jsonl` log; the U analysis script gains a sigma override and a self-signal calibration variant.

**Tech Stack:** Python 3.12 in `ASPIRE/aspire/sim/.venv-libero` via `pilot/run.sh`; MuJoCo 3.3 offscreen rendering (EGL, GPU 1); ASPIRE's SAM3 FastAPI server (port 8114, tmux `cap-sam3`); numpy, scipy (`cKDTree`), scikit-learn (`DBSCAN`), open3d, requests, PIL, pandas.

**Spec:** `docs/superpowers/specs/2026-09-26-real-perception-regime-design.md`

## Global Constraints

- Every Python command runs through `pilot/run.sh` (`pilot/run.sh python <script>` or `pilot/run.sh pytest ...`); it isolates the environment, sets `PYTHONPATH=pilot:ASPIRE`, GPU 1, `JAX_PLATFORMS=cpu`.
- Simulator tests carry `@pytest.mark.slow` and run only with `PILOT_SLOW=1`; server-dependent tests additionally skip when `Sam3Client().alive()` is false.
- `Friday/` is not a git repository (ruling carried from the previous plan): every "Commit" step below is instead an append to the ledger `.superpowers/sdd/2026-09-26-real-perception-regime/progress.md`.
- Perception constants (verbatim from the spec): resolution 800x512; prompts `cream cheese box`, `alphabet soup`, `tomato sauce`; merge threshold 0.01 m; DBSCAN eps 0.005 m, min_samples 10; jitter 1e-4 m; statistical outlier removal 20 neighbours, 2.0 std; gross error threshold 0.03 m; close-up hand height `table_top + 0.20`; streamed joint speed 0.8 rad/s.
- Truth-derived quantities (errors, IoU, visibility) are logged for analysis only and never enter model features; agent-visible self-signals are the keys prefixed `p_`.
- The SAM3 server must be running (`pilot/serve_sam3.sh start`) before Stage A, Stage B and the server-dependent tests.

## Review Focus

1. SAM3 server unreachable or dying mid-run: the client must raise `PerceptionUnavailable` fast rather than degrade silently (ASPIRE's client swallows errors after a 120 s retry storm). Test: `test_sam3_client_raises_fast_when_server_down` (Task 2).
2. Bias correction sign: `p_corr` must subtract the mean of (estimate minus truth); a sign slip doubles the error. Test: `test_harness_bias_correction_cancels_a_constant_offset` (Task 4).
3. Cheese yaw wrap: an estimated yaw near +-pi/2 must map to the same grasp candidates; `yaw_from_obb` returns a value in `[0, pi)`. Test: `test_yaw_from_obb_wraps_mod_pi` (Task 1).
4. Initial estimate fails for an object: the plan evaluation must be marked `perception_failed` and `invalid`, never planned on the truth. Test: `test_harness_marks_perception_failed_when_initial_estimate_fails` (Task 4).
5. Layout that does not settle in Stage A: `measure_state` must return one `invalid` row and not crash the sweep. Test: `test_measure_state_returns_invalid_row_for_bad_layout` (Task 5).

---

### Task 1: Pure perception helpers

**Files:**
- Create: `pilot/cap_pilot/perception.py`
- Test: `pilot/tests/test_perception.py`

**Interfaces:**
- Consumes: `cap_pilot.layouts.SPECS` (`ObjectSpec(name, half_xy, height)`).
- Produces: `intrinsics(fovy_deg, W, H) -> (3,3)`, `deproject(depth, K) -> (H*W,3)`, `project(pts_cam, K) -> (N,2)`, `to_world(pts, R_cv, t)`, `best_result(results) -> (mask|None, score, gap)`, `merge_views(pa, pw, sa, sw, thresh=0.01) -> (pts, mode)`, `OBB(center, R, extent, n_points)`, `fit_obb(pts, rng) -> OBB|None`, `yaw_from_obb(obb) -> float in [0, pi)`, `truth_mask(seg, geom_ids) -> bool (H,W)`, `mask_iou(a, b) -> float`, `ObjectEstimate` dataclass with `to_dict()`, `self_signals(est, max_footprint_m) -> dict`, `max_footprint(name) -> float`, constants `PROMPTS, WORKING, BOX_OBJECTS, CAMS, VIEWS, GROSS_ERR_M, MERGE_THRESH_M, MIN_POINTS, OPENCV_FROM_MUJOCO, MJOBJ_GEOM`.

- [x] **Step 1: Write the failing tests**

```python
# pilot/tests/test_perception.py
import numpy as np
from scipy.spatial.transform import Rotation as Rot


def test_intrinsics_focal_from_fovy():
    from cap_pilot.perception import intrinsics
    K = intrinsics(90.0, 800, 512)
    assert abs(K[0, 0] - 256.0) < 1e-9 and K[0, 0] == K[1, 1] and K[0, 2] == 400.0 and K[1, 2] == 256.0


def test_deproject_is_inverse_of_projection_and_row_major():
    from cap_pilot.perception import intrinsics, deproject, project, to_world
    K = intrinsics(45.0, 8, 6); depth = np.full((6, 8), 1.5)
    pts = deproject(depth, K)
    assert pts.shape == (48, 3) and np.allclose(pts[:, 2], 1.5)
    grid = np.stack(np.meshgrid(np.arange(8), np.arange(6), indexing="xy"), -1).reshape(-1, 2)
    assert np.allclose(project(pts, K), grid, atol=1e-9)
    assert np.allclose(pts[1] - pts[0], [1.5 / K[0, 0], 0.0, 0.0])            # next column = +u
    assert np.allclose(pts[8] - pts[0], [0.0, 1.5 / K[1, 1], 0.0])            # next row = +v
    R = Rot.from_euler("z", np.pi / 2).as_matrix(); t = np.array([1.0, 2.0, 3.0])
    assert np.allclose(to_world(np.array([[1.0, 0.0, 0.0]]), R, t), [[1.0, 3.0, 3.0]])


def test_best_result_takes_max_score_and_reports_gap():
    from cap_pilot.perception import best_result
    m1, m2 = np.zeros((2, 2), bool), np.ones((2, 2), bool)
    mask, score, gap = best_result([{"mask": m1, "score": 0.2}, {"mask": m2, "score": 0.5}])
    assert mask.all() and score == 0.5 and abs(gap - 0.3) < 1e-12
    assert best_result([]) == (None, 0.0, 0.0)
    _, s, g = best_result([{"mask": m1, "score": 0.4}])
    assert s == 0.4 and g == 0.4


def test_merge_views_union_when_close_else_higher_score():
    from cap_pilot.perception import merge_views
    a = np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0]]); w = np.array([[0.1, 0.0, 0.005]])
    pts, mode = merge_views(a, w, 0.1, 0.9)
    assert mode == "union" and len(pts) == 3
    far = np.array([[1.0, 1.0, 1.0]])
    pts, mode = merge_views(a, far, 0.1, 0.9); assert mode == "wrist" and len(pts) == 1
    pts, mode = merge_views(a, far, 0.9, 0.1); assert mode == "agent" and len(pts) == 2
    pts, mode = merge_views(np.zeros((0, 3)), far, 0.0, 0.1); assert mode == "wrist" and len(pts) == 1
    pts, mode = merge_views(np.zeros((0, 3)), np.zeros((0, 3)), 0.0, 0.0); assert mode == "agent" and pts.shape == (0, 3)


def _box_surface(center, half, n, rng):
    parts = []
    for axis in range(3):
        for sign in (-1.0, 1.0):
            p = rng.uniform(-1.0, 1.0, (n // 6, 3)) * half; p[:, axis] = sign * half[axis]; parts.append(p)
    return np.concatenate(parts) + center


def test_fit_obb_recovers_box_and_documents_blob_behaviour():
    from cap_pilot.perception import fit_obb
    rng = np.random.default_rng(0); c = np.array([0.1, -0.2, 0.45]); half = np.array([0.04, 0.02, 0.01])
    box = _box_surface(c, half, 6000, rng)
    obb = fit_obb(box, np.random.default_rng(1))
    assert obb is not None and np.linalg.norm(obb.center - c) < 0.001
    assert np.allclose(np.sort(obb.extent), [0.02, 0.04, 0.08], atol=0.003)
    blob50 = c + np.array([0.2, 0.0, 0.0]) + rng.normal(0.0, 0.001, (50, 3))
    obb2 = fit_obb(np.concatenate([box, blob50]), np.random.default_rng(1))
    assert obb2.center[0] - c[0] > 0.05                      # ASPIRE keeps every DBSCAN cluster: the far blob stretches the box
    blob5 = c + np.array([0.2, 0.0, 0.0]) + rng.normal(0.0, 0.001, (5, 3))
    obb3 = fit_obb(np.concatenate([box, blob5]), np.random.default_rng(1))
    assert np.linalg.norm(obb3.center - c) < 0.001            # below min_samples the blob is noise
    assert fit_obb(box[:5], np.random.default_rng(1)) is None


def test_yaw_from_obb_wraps_mod_pi():
    from cap_pilot.perception import OBB, yaw_from_obb
    ext = np.array([0.08, 0.04, 0.02])
    for theta in (0.4, 2.0, 3.5, -0.3):
        R = Rot.from_euler("z", theta).as_matrix()
        yaw = yaw_from_obb(OBB(np.zeros(3), R, ext, 100))
        assert 0.0 <= yaw < np.pi and abs(((yaw - theta) + np.pi / 2) % np.pi - np.pi / 2) < 1e-9
    R = Rot.from_euler("z", 0.7).as_matrix()[:, [2, 0, 1]]      # long axis in column 1, vertical axis in column 0
    assert abs(yaw_from_obb(OBB(np.zeros(3), R, ext[[2, 0, 1]], 100)) - 0.7) < 1e-9


def test_truth_mask_and_iou():
    from cap_pilot.perception import truth_mask, mask_iou, MJOBJ_GEOM
    seg = np.zeros((2, 2, 2), np.int32); seg[..., 0] = MJOBJ_GEOM; seg[..., 1] = [[7, 8], [9, 7]]; seg[1, 1, 0] = 1
    m = truth_mask(seg, [7, 9])
    assert m.tolist() == [[True, False], [True, False]]
    assert abs(mask_iou(m, np.array([[True, True], [False, False]])) - 1 / 3) < 1e-12
    assert mask_iou(np.zeros((2, 2), bool), np.zeros((2, 2), bool)) == 0.0


def test_self_signals_are_agent_visible_only():
    from cap_pilot.perception import ObjectEstimate, self_signals, max_footprint
    est = ObjectEstimate(name="cream_cheese_1", view="multiview", center=np.zeros(3), yaw=0.0,
                         R=Rot.from_euler("z", 0.3).as_matrix(), extent=np.array([0.0812, 0.043, 0.018]), n_points=500,
                         scores={"agentview": 0.2, "robot0_eye_in_hand": 0.1}, score_gap={"agentview": 0.05, "robot0_eye_in_hand": 0.02},
                         mask_px={"agentview": 100, "robot0_eye_in_hand": 200}, merge_mode="union", failed=False)
    s = self_signals(est, max_footprint("cream_cheese_1"))
    assert all(k.startswith("p_") for k in s) and abs(s["p_extent_ratio"] - 1.0) < 1e-6 and s["p_merge_mode"] == 2.0 and s["p_failed"] == 0.0
    assert not any(w in k for k in s for w in ("err", "iou", "visible", "true"))
    assert abs(max_footprint("alphabet_soup_1") - 0.062) < 1e-9
    d = est.to_dict(); assert d["center"] == [0.0, 0.0, 0.0] and d["failed"] is False
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `cd /data/home/yanzezhang/Documents/RoboticAgent/Friday && pilot/run.sh pytest tests/test_perception.py -q 2>&1 | tail -3`
Expected: 8 errors/failures with `ModuleNotFoundError: No module named 'cap_pilot.perception'`

- [x] **Step 3: Write the pure module**

```python
# pilot/cap_pilot/perception.py
"""ASPIRE's get_object_pose pipeline reproduced in-process: SAM3 masks -> depth points -> two-view merge -> DBSCAN -> open3d OBB.

Pure helpers first (no scene, no server); the scene-facing capture, Sam3Client and PoseEstimator follow (Task 2)."""
from __future__ import annotations
import time
from dataclasses import dataclass, field
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.layouts import SPECS

PROMPTS = {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}
WORKING = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")
BOX_OBJECTS = ("cream_cheese_1",)
CAMS = ("agentview", "robot0_eye_in_hand")
VIEWS = ("multiview", "agentview", "wrist")
GROSS_ERR_M = 0.03
MERGE_THRESH_M = 0.01
MIN_POINTS = 10
OPENCV_FROM_MUJOCO = np.diag([1.0, -1.0, -1.0])     # MuJoCo camera (looks along -z, y up) -> OpenCV (z forward, y down)
MJOBJ_GEOM = 5


def intrinsics(fovy_deg: float, W: int, H: int) -> np.ndarray:
    f = 0.5 * H / np.tan(np.radians(fovy_deg) / 2.0)
    return np.array([[f, 0.0, 0.5 * W], [0.0, f, 0.5 * H], [0.0, 0.0, 1.0]])


def deproject(depth: np.ndarray, K: np.ndarray) -> np.ndarray:
    """One camera-frame point per pixel, row-major, OpenCV axes (x right, y down, z forward)."""
    H, W = depth.shape
    u, v = np.meshgrid(np.arange(W), np.arange(H), indexing="xy")
    z = depth.reshape(-1).astype(np.float64)
    x = (u.reshape(-1) - K[0, 2]) * z / K[0, 0]
    y = (v.reshape(-1) - K[1, 2]) * z / K[1, 1]
    return np.stack([x, y, z], axis=-1)


def project(pts_cam: np.ndarray, K: np.ndarray) -> np.ndarray:
    u = K[0, 0] * pts_cam[:, 0] / pts_cam[:, 2] + K[0, 2]
    v = K[1, 1] * pts_cam[:, 1] / pts_cam[:, 2] + K[1, 2]
    return np.stack([u, v], axis=-1)


def to_world(pts_cam: np.ndarray, R_cv: np.ndarray, t: np.ndarray) -> np.ndarray:
    return pts_cam @ np.asarray(R_cv).T + np.asarray(t)


def best_result(results: list) -> tuple:
    """ASPIRE takes the maximum-score SAM3 result. Returns (mask, score, score_gap); gap = best minus second best."""
    if not results:
        return None, 0.0, 0.0
    order = sorted(results, key=lambda r: r["score"], reverse=True)
    best = order[0]
    gap = float(best["score"]) - (float(order[1]["score"]) if len(order) > 1 else 0.0)
    return np.asarray(best["mask"], dtype=bool), float(best["score"]), float(gap)


def merge_views(pts_agent, pts_wrist, score_agent: float, score_wrist: float, thresh: float = MERGE_THRESH_M):
    """ASPIRE's rule: union when any agent point lies within `thresh` of a wrist point, else the higher-score view."""
    pa = np.asarray(pts_agent, dtype=np.float64).reshape(-1, 3)
    pw = np.asarray(pts_wrist, dtype=np.float64).reshape(-1, 3)
    if len(pa) and len(pw):
        if cKDTree(pw).query(pa, k=1)[0].min() < thresh:
            return np.concatenate([pa, pw]), "union"
        return (pw, "wrist") if score_wrist > score_agent else (pa, "agent")
    if len(pw):
        return pw, "wrist"
    return pa, "agent"


@dataclass
class OBB:
    center: np.ndarray
    R: np.ndarray
    extent: np.ndarray
    n_points: int


def fit_obb(pts, rng) -> OBB | None:
    """DBSCAN (every cluster with >= 10 points survives), 0.1 mm jitter, statistical outlier removal, open3d OBB."""
    from sklearn.cluster import DBSCAN
    import open3d as o3d
    pts = np.asarray(pts, dtype=np.float64).reshape(-1, 3)
    if len(pts) < MIN_POINTS:
        return None
    labels = DBSCAN(eps=0.005, min_samples=MIN_POINTS).fit_predict(pts)
    kept = pts[labels != -1]
    if len(kept) < MIN_POINTS:
        return None
    kept = kept + rng.normal(0.0, 1e-4, kept.shape)
    pc = o3d.geometry.PointCloud()
    pc.points = o3d.utility.Vector3dVector(kept)
    pc, _ = pc.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    if len(pc.points) < MIN_POINTS:
        return None
    try:
        obb = pc.get_oriented_bounding_box()
    except RuntimeError:
        return None
    return OBB(np.asarray(obb.center, float).copy(), np.asarray(obb.R, float).copy(), np.asarray(obb.extent, float).copy(), int(len(pc.points)))


def yaw_from_obb(obb: OBB) -> float:
    """Angle in [0, pi) of the box axis with the largest horizontal extent (the footprint's long side)."""
    best, yaw = -1.0, 0.0
    for i in range(3):
        ax = obb.R[:, i]
        h = float(np.hypot(ax[0], ax[1]) * obb.extent[i])
        if h > best:
            best, yaw = h, float(np.arctan2(ax[1], ax[0]))
    return float(yaw % np.pi)


def truth_mask(seg: np.ndarray, geom_ids) -> np.ndarray:
    return (seg[..., 0] == MJOBJ_GEOM) & np.isin(seg[..., 1], np.asarray(list(geom_ids)))


def mask_iou(a: np.ndarray, b: np.ndarray) -> float:
    u = int((a | b).sum())
    return float((a & b).sum() / u) if u else 0.0


def max_footprint(name: str) -> float:
    return float(2.0 * max(SPECS[name].half_xy))


@dataclass
class ObjectEstimate:
    name: str
    view: str
    center: np.ndarray | None = None
    yaw: float | None = None
    R: np.ndarray | None = None
    extent: np.ndarray | None = None
    n_points: int = 0
    scores: dict = field(default_factory=dict)
    score_gap: dict = field(default_factory=dict)
    mask_px: dict = field(default_factory=dict)
    merge_mode: str = "none"
    failed: bool = True
    reason: str = ""
    time_s: float = 0.0

    def to_dict(self) -> dict:
        return {"name": self.name, "view": self.view, "center": None if self.center is None else [float(v) for v in self.center],
                "yaw": None if self.yaw is None else float(self.yaw), "extent": None if self.extent is None else [float(v) for v in self.extent],
                "R": None if self.R is None else np.asarray(self.R).tolist(), "n_points": int(self.n_points),
                "scores": {k: float(v) for k, v in self.scores.items()}, "score_gap": {k: float(v) for k, v in self.score_gap.items()},
                "mask_px": {k: int(v) for k, v in self.mask_px.items()}, "merge_mode": self.merge_mode, "failed": bool(self.failed),
                "reason": self.reason, "time_s": float(self.time_s)}


def self_signals(est: ObjectEstimate, max_footprint_m: float) -> dict:
    """What the agent can see of its own estimate. Never truth-derived."""
    ext_h = 0.0
    if est.extent is not None and est.R is not None:
        ext_h = max(float(np.hypot(est.R[0, i], est.R[1, i]) * est.extent[i]) for i in range(3))
    return {"p_score_agent": float(est.scores.get("agentview", 0.0)), "p_score_wrist": float(est.scores.get("robot0_eye_in_hand", 0.0)),
            "p_score_gap": float(max(est.score_gap.values())) if est.score_gap else 0.0, "p_n_points": float(est.n_points),
            "p_extent_ratio": float(ext_h / max_footprint_m) if max_footprint_m > 0 else 0.0,
            "p_merge_mode": {"agent": 0.0, "wrist": 1.0, "union": 2.0}.get(est.merge_mode, 0.0), "p_failed": float(bool(est.failed))}
```

- [x] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_perception.py -q 2>&1 | tail -3`
Expected: `8 passed`

- [x] **Step 5: Record in the ledger**

Append to `.superpowers/sdd/2026-09-26-real-perception-regime/progress.md`: `Task 1: complete (pure perception helpers; tests: pilot/run.sh pytest tests/test_perception.py -q -> 8 passed)`.

---

### Task 2: Scene capture, SAM3 client, PoseEstimator, server script

**Files:**
- Modify: `pilot/cap_pilot/perception.py` (append)
- Create: `pilot/serve_sam3.sh`
- Test: `pilot/tests/test_perception.py` (append)

**Interfaces:**
- Consumes: Task 1 helpers; `Scene` attributes `model, data, sim, objects[name].body_id`; `robosuite.utils.camera_utils.get_real_depth_map`.
- Produces: `CameraFrame(name, rgb, depth, seg, K, R_cv, t)` with `.points_world()` (cached); `capture(scene, cam, W=800, H=512, seg=True) -> CameraFrame`; `body_geoms(scene, name) -> list[int]`; `PerceptionUnavailable`; `Sam3Client(url="http://127.0.0.1:8114")` with `.alive()`, `.segment(rgb, prompt, cam=None) -> list[dict(mask, box, score, label)]`; `PoseEstimator(scene, client, prompts=PROMPTS, W=800, H=512, seed=0)` with `.capture_views(cams=CAMS, seg=False) -> dict`, `.masks(frames, name) -> dict[cam, (mask|None, score, gap, dt)]`, `.estimate_from_masks(frames, name, masks, view) -> ObjectEstimate`, `.estimate(names, view="multiview", frames=None) -> dict`, `.estimate_with_fallback(names, view="multiview", frames=None) -> dict`, attribute `mode = "sam3_obb"`.

- [x] **Step 1: Write the failing tests**

```python
# append to pilot/tests/test_perception.py
import os, pytest


def _server_up():
    from cap_pilot.perception import Sam3Client
    return Sam3Client().alive()


def test_sam3_client_raises_fast_when_server_down():
    import time
    from cap_pilot.perception import Sam3Client, PerceptionUnavailable
    c = Sam3Client("http://127.0.0.1:1")
    assert c.alive() is False
    t0 = time.time()
    with pytest.raises(PerceptionUnavailable):
        c.segment(np.zeros((4, 4, 3), np.uint8), "x")
    assert time.time() - t0 < 10.0


@pytest.mark.slow
def test_capture_deprojects_object_top_to_its_true_height_and_xy():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene, TABLE_TOP
    from cap_pilot.layouts import full_poses
    from cap_pilot.perception import capture, truth_mask, body_geoms
    s = Scene()
    assert s.set_layout(full_poses({"cream_cheese_1": (-0.05, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)})).ok
    for cam, h in (("agentview", 0.018), ("robot0_eye_in_hand", 0.018)):
        fr = capture(s, cam, 800, 512, seg=True)
        assert fr.rgb.shape == (512, 800, 3) and fr.depth.shape == (512, 800) and fr.seg.shape == (512, 800, 2)
        m = truth_mask(fr.seg, body_geoms(s, "cream_cheese_1")); assert m.sum() > 200
        pts = fr.points_world()[m.ravel()]
        assert abs(pts[:, 2].max() - (TABLE_TOP + h)) < 0.004, (cam, pts[:, 2].max())
        assert np.linalg.norm(np.median(pts[:, :2], axis=0) - s.object_pose("cream_cheese_1")[0][:2]) < 0.012, cam
    s.close()


@pytest.mark.slow
def test_pose_estimator_with_oracle_masks_is_within_15mm():
    """A fake SAM3 that returns the truth mask isolates the geometric part of the pipeline (visible-surface OBB)."""
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.layouts import full_poses
    from cap_pilot.perception import PoseEstimator, capture, truth_mask, body_geoms, WORKING

    class OracleSam3:
        def __init__(self, scene): self.scene = scene
        def alive(self): return True
        def segment(self, rgb, prompt, cam=None):
            name = {"cream cheese box": "cream_cheese_1", "alphabet soup": "alphabet_soup_1", "tomato sauce": "tomato_sauce_1"}[prompt]
            seg = capture(self.scene, cam, rgb.shape[1], rgb.shape[0], seg=True).seg
            return [{"mask": truth_mask(seg, body_geoms(self.scene, name)), "box": [0, 0, 0, 0], "score": 0.9, "label": prompt}]

    s = Scene()
    assert s.set_layout(full_poses({"cream_cheese_1": (-0.05, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)})).ok
    est = PoseEstimator(s, OracleSam3(s))
    out = est.estimate(list(WORKING), view="multiview")
    for n, e in out.items():
        assert not e.failed and e.merge_mode == "union", (n, e.reason, e.merge_mode)
        assert np.linalg.norm(e.center[:2] - s.object_pose(n)[0][:2]) < 0.015, (n, e.center)
    assert abs(((out["cream_cheese_1"].yaw - 0.3) + np.pi / 2) % np.pi - np.pi / 2) < 0.15
    fb = est.estimate_with_fallback(list(WORKING), view="agentview")
    assert all(e.view == "agentview" and not e.failed for e in fb.values())
    s.close()


@pytest.mark.slow
@pytest.mark.skipif(not (os.environ.get("PILOT_SLOW") == "1" and _server_up()), reason="SAM3 server on 8114 required")
def test_sam3_cheese_estimate_within_10mm_at_layout_zero():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.layouts import load, full_poses
    from cap_pilot.perception import PoseEstimator, Sam3Client
    s = Scene(); lay = load("/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/transfer_v2/layouts.json")[0]
    assert s.set_layout(full_poses(lay.poses)).ok
    e = PoseEstimator(s, Sam3Client()).estimate(["cream_cheese_1"])["cream_cheese_1"]
    assert not e.failed and np.linalg.norm(e.center[:2] - s.object_pose("cream_cheese_1")[0][:2]) < 0.010
    s.close()
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_perception.py -q -k "client or capture or oracle" 2>&1 | tail -3` and `PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception.py -q -k "capture or oracle" 2>&1 | tail -3`
Expected: `ImportError: cannot import name 'Sam3Client'` (and `capture`, `PoseEstimator`)

- [x] **Step 3: Append the scene-facing part**

```python
# append to pilot/cap_pilot/perception.py
import base64, io
import requests
from PIL import Image


class PerceptionUnavailable(RuntimeError):
    """The SAM3 service cannot be reached: fail fast instead of ASPIRE's silent [] after a retry storm."""


@dataclass
class CameraFrame:
    name: str
    rgb: np.ndarray
    depth: np.ndarray
    seg: np.ndarray | None
    K: np.ndarray
    R_cv: np.ndarray
    t: np.ndarray
    _pts: np.ndarray | None = None

    def points_world(self) -> np.ndarray:
        if self._pts is None:
            self._pts = to_world(deproject(self.depth, self.K), self.R_cv, self.t)
        return self._pts


def body_geoms(scene, name: str) -> list:
    bid = scene.objects[name].body_id
    return [g for g in range(scene.model.ngeom) if scene.model.geom_bodyid[g] == bid]


def capture(scene, cam: str, W: int = 800, H: int = 512, seg: bool = True) -> CameraFrame:
    import mujoco
    from robosuite.utils.camera_utils import get_real_depth_map
    cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
    rgb, d = scene.sim.render(camera_name=cam, width=W, height=H, depth=True)
    rgb = np.ascontiguousarray(rgb[::-1])
    depth = get_real_depth_map(scene.sim, np.ascontiguousarray(d[::-1])).astype(np.float32)
    seg_img = np.ascontiguousarray(scene.sim.render(camera_name=cam, width=W, height=H, segmentation=True)[::-1]) if seg else None
    K = intrinsics(float(scene.model.cam_fovy[cid]), W, H)
    R_cv = scene.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO
    return CameraFrame(cam, rgb, depth, seg_img, K, R_cv, scene.data.cam_xpos[cid].copy())


class Sam3Client:
    """ASPIRE's SAM3 FastAPI protocol (PNG in, uint8 masks out), with fast failure."""

    def __init__(self, url: str = "http://127.0.0.1:8114", timeout=(5.0, 120.0)):
        self.url, self.timeout = url.rstrip("/"), timeout

    def alive(self) -> bool:
        try:
            requests.get(self.url + "/health", timeout=3.0)      # 404 when alive (no such route), connection error when down
            return True
        except requests.RequestException:
            return False

    def segment(self, rgb: np.ndarray, prompt: str, cam: str | None = None) -> list:
        buf = io.BytesIO()
        Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB").save(buf, format="PNG")
        payload = {"image_base64": base64.b64encode(buf.getvalue()).decode("utf-8"), "text_prompt": prompt}
        try:
            r = requests.post(self.url + "/segment", json=payload, timeout=self.timeout)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"SAM3 at {self.url}: {e}") from e
        if r.status_code != 200:
            return []                                               # inference error: ASPIRE returns no result
        out = []
        for item in r.json()["results"]:
            mask = np.frombuffer(base64.b64decode(item["mask_base64"]), dtype=np.uint8).reshape(tuple(item["shape"])).astype(bool)
            out.append({"mask": mask, "box": item["box"], "score": float(item["score"]), "label": item["label"]})
        return out


class PoseEstimator:
    mode = "sam3_obb"

    def __init__(self, scene, client, prompts: dict = PROMPTS, W: int = 800, H: int = 512, seed: int = 0):
        self.scene, self.client, self.prompts, self.W, self.H = scene, client, dict(prompts), W, H
        self.rng = np.random.default_rng(seed)

    def capture_views(self, cams=CAMS, seg: bool = False) -> dict:
        return {c: capture(self.scene, c, self.W, self.H, seg) for c in cams}

    def masks(self, frames: dict, name: str) -> dict:
        out = {}
        for cam, fr in frames.items():
            t0 = time.time()
            mask, score, gap = best_result(self.client.segment(fr.rgb, self.prompts[name], cam=cam))
            out[cam] = (mask, score, gap, time.time() - t0)
        return out

    def estimate_from_masks(self, frames: dict, name: str, masks: dict, view: str) -> ObjectEstimate:
        t0 = time.time()
        est = ObjectEstimate(name=name, view=view)
        clouds = {}
        for cam, (mask, score, gap, dt) in masks.items():
            est.scores[cam], est.score_gap[cam] = float(score), float(gap)
            est.mask_px[cam] = int(mask.sum()) if mask is not None else 0
            if mask is not None and mask.any():
                clouds[cam] = frames[cam].points_world()[mask.ravel()]
        a = clouds.get("agentview", np.zeros((0, 3))); w = clouds.get("robot0_eye_in_hand", np.zeros((0, 3)))
        if view == "agentview":
            pts, mode = a, "agent"
        elif view == "wrist":
            pts, mode = w, "wrist"
        else:
            pts, mode = merge_views(a, w, est.scores.get("agentview", 0.0), est.scores.get("robot0_eye_in_hand", 0.0))
        est.merge_mode = mode
        obb = fit_obb(pts, self.rng) if len(pts) else None
        if obb is None:
            est.failed, est.reason = True, ("no_mask" if not len(pts) else "too_few_points")
        else:
            est.center, est.R, est.extent, est.n_points = obb.center, obb.R, obb.extent, obb.n_points
            est.yaw, est.failed = yaw_from_obb(obb), False
        est.time_s = time.time() - t0 + sum(m[3] for m in masks.values())
        return est

    def estimate(self, names, view: str = "multiview", frames: dict | None = None) -> dict:
        frames = frames or self.capture_views(seg=False)
        return {n: self.estimate_from_masks(frames, n, self.masks(frames, n), view) for n in names}

    def estimate_with_fallback(self, names, view: str = "multiview", frames: dict | None = None) -> dict:
        """Per object: the configured view, then the other views in VIEWS order, until one succeeds."""
        frames = frames or self.capture_views(seg=False)
        order = [view] + [v for v in VIEWS if v != view]
        out = {}
        for n in names:
            masks = self.masks(frames, n)
            e = None
            for v in order:
                e = self.estimate_from_masks(frames, n, masks, v)
                if not e.failed:
                    break
            out[n] = e
        return out
```

- [x] **Step 4: Write the server script**

```bash
# pilot/serve_sam3.sh
#!/usr/bin/env bash
# ASPIRE's SAM3 FastAPI server for the perception regime: start | stop | status.  tmux session cap-sam3, GPU $PILOT_GPU (1), port 8114.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASPIRE_ROOT="${ASPIRE_ROOT:-$(cd "$HERE/../../ASPIRE" && pwd)}"
GPU="${PILOT_GPU:-1}"; PORT="${SAM3_PORT:-8114}"; LOG="$HOME/.cache/cap_sam3.log"
health() { curl -s -o /dev/null -w '%{http_code}' --max-time 2 "http://127.0.0.1:$PORT/health"; }
case "${1:-status}" in
  start)
    [ "$(health)" = "404" ] && { echo "already up on $PORT"; exit 0; }
    tmux kill-session -t cap-sam3 2>/dev/null
    tmux new-session -d -s cap-sam3 "cd '$ASPIRE_ROOT' && env -i HOME='$HOME' USER='${USER:-}' PATH=/usr/local/bin:/usr/bin:/bin PYTHONPATH='$ASPIRE_ROOT' CUDA_VISIBLE_DEVICES=$GPU HF_HUB_OFFLINE=1 TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 aspire/sim/.venv-libero/bin/python -m aspire.sim.cap.serving.launch_sam3_server --device cuda --port $PORT > '$LOG' 2>&1"
    for _ in $(seq 1 90); do sleep 2; [ "$(health)" = "404" ] && { echo "up on $PORT"; exit 0; }; done
    echo "did not come up, see $LOG"; exit 1 ;;
  stop) tmux kill-session -t cap-sam3 2>/dev/null && echo stopped || echo "not running" ;;
  status) [ "$(health)" = "404" ] && echo "up on $PORT" || echo "down" ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
```

Then `chmod +x pilot/serve_sam3.sh && pilot/serve_sam3.sh status` -> `up on 8114` (the server started during the survey).

- [x] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_perception.py -q 2>&1 | tail -3` then `PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception.py -q 2>&1 | tail -3`
Expected: `9 passed, 3 skipped` then `12 passed`

- [x] **Step 6: Record in the ledger**

`Task 2: complete (capture, Sam3Client, PoseEstimator, serve_sam3.sh; tests: PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception.py -q -> 12 passed)`

---

### Task 3: estimate_to_state and perturb_layout

**Files:**
- Modify: `pilot/cap_pilot/perception.py` (append), `pilot/cap_pilot/harness.py:71-80` (perturb)
- Test: `pilot/tests/test_perception.py` (append), `pilot/tests/test_harness.py` (append)

**Interfaces:**
- Consumes: `ObjectEstimate`; `WorldState(poses, robot_q)` duck-typed (any object with `.poses` dict of `(p, q)` and `.robot_q`); `cap_pilot.primitive.stable_seed`; `cap_pilot.layouts.full_poses`.
- Produces: `estimate_to_state(true_state, estimates, canonical, fallback=None) -> (state_of_same_type, info{"source": {name: view|"fallback"|"none"}, "failed": [names]})`; `harness.perturb_layout(layout, k, home_q) -> (poses, robot_q, rng)`.

- [x] **Step 1: Write the failing tests**

```python
# append to pilot/tests/test_perception.py
def test_estimate_to_state_rules_and_fallback():
    from cap_pilot.perception import ObjectEstimate, estimate_to_state
    from cap_pilot.features import yaw_of

    class St:
        def __init__(self, poses, q): self.poses, self.robot_q = poses, q

    ident = np.array([1.0, 0.0, 0.0, 0.0])
    truth = St({"cream_cheese_1": (np.array([0.0, 0.0, 0.4457]), ident.copy()), "alphabet_soup_1": (np.array([0.1, 0.0, 0.4752]), ident.copy()),
                "tomato_sauce_1": (np.array([0.2, 0.0, 0.4752]), ident.copy()), "basket_1": (np.array([0.0, 0.25, 0.43]), ident.copy())}, np.zeros(7))
    canonical = {n: ident.copy() for n in truth.poses}
    ests = {"cream_cheese_1": ObjectEstimate("cream_cheese_1", "multiview", center=np.array([0.01, -0.02, 0.9]), yaw=0.5, failed=False),
            "alphabet_soup_1": ObjectEstimate("alphabet_soup_1", "agentview", center=np.array([0.12, 0.03, 0.9]), yaw=1.0, failed=False),
            "tomato_sauce_1": ObjectEstimate("tomato_sauce_1", "multiview", failed=True, reason="no_mask")}
    st, info = estimate_to_state(truth, ests, canonical, fallback={"tomato_sauce_1": (np.array([0.21, 0.01, 0.4752]), ident.copy())})
    assert isinstance(st, St) and np.allclose(st.poses["cream_cheese_1"][0], [0.01, -0.02, 0.4457])          # xy estimate, z truth
    assert abs(yaw_of(st.poses["cream_cheese_1"][1], ident) - 0.5) < 1e-9                                       # box yaw from the estimate
    assert np.allclose(st.poses["alphabet_soup_1"][1], ident) and np.allclose(st.poses["alphabet_soup_1"][0][:2], [0.12, 0.03])   # can keeps truth yaw
    assert np.allclose(st.poses["tomato_sauce_1"][0], [0.21, 0.01, 0.4752]) and info["source"]["tomato_sauce_1"] == "fallback"
    assert np.allclose(st.poses["basket_1"][0], [0.0, 0.25, 0.43]) and info["failed"] == [] and info["source"]["alphabet_soup_1"] == "agentview"
    st2, info2 = estimate_to_state(truth, ests, canonical, fallback=None)
    assert info2["failed"] == ["tomato_sauce_1"] and np.allclose(st2.poses["tomato_sauce_1"][0], [0.2, 0.0, 0.4752])
```

```python
# append to pilot/tests/test_harness.py
def test_perturb_layout_is_deterministic_and_bounded():
    from cap_pilot.harness import perturb_layout
    from cap_pilot.layouts import Layout
    from cap_pilot.scene import HOME_Q
    lay = Layout("uA", "u", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                 {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)
    p1, q1, _ = perturb_layout(lay, 2, HOME_Q); p2, q2, _ = perturb_layout(lay, 2, HOME_Q); p3, _, _ = perturb_layout(lay, 3, HOME_Q)
    assert p1 == p2 and np.allclose(q1, q2) and p1 != p3
    assert set(p1) == {"cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"}
    assert abs(p1["cream_cheese_1"][0] + 0.10) <= 0.003 and abs(p1["cream_cheese_1"][2] - 0.3) <= np.radians(2.0) and np.abs(q1 - HOME_Q).max() <= 0.005
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_perception.py::test_estimate_to_state_rules_and_fallback tests/test_harness.py::test_perturb_layout_is_deterministic_and_bounded -q 2>&1 | tail -3`
Expected: `ImportError: cannot import name 'estimate_to_state'` and `cannot import name 'perturb_layout'`

- [x] **Step 3: Implement**

```python
# append to pilot/cap_pilot/perception.py
def _q_to_rot(q_wxyz) -> Rot:
    q = np.asarray(q_wxyz, dtype=float)
    return Rot.from_quat([q[1], q[2], q[3], q[0]])


def _rot_to_q(r: Rot) -> np.ndarray:
    x, y, z, w = r.as_quat()
    return np.array([w, x, y, z])


def estimate_to_state(true_state, estimates: dict, canonical: dict, fallback: dict | None = None):
    """xy from the estimate, z and tilt from the truth; yaw from the box for BOX_OBJECTS, from the truth for cans.
    A failed estimate falls back to `fallback[name]` (a previous (p, q)); otherwise the object is listed in info['failed']
    and keeps the true pose only as a placeholder (the caller must not plan on it)."""
    poses = dict(true_state.poses)
    info = {"source": {}, "failed": []}
    for name, est in estimates.items():
        p, q = poses[name]
        if est is not None and not est.failed and est.center is not None:
            q_new = _rot_to_q(Rot.from_euler("z", float(est.yaw)) * _q_to_rot(canonical[name])) if (name in BOX_OBJECTS and est.yaw is not None) else np.asarray(q, float).copy()
            poses[name] = (np.array([est.center[0], est.center[1], p[2]], dtype=float), q_new)
            info["source"][name] = est.view
        elif fallback is not None and name in fallback:
            poses[name] = (np.asarray(fallback[name][0], float).copy(), np.asarray(fallback[name][1], float).copy())
            info["source"][name] = "fallback"
        else:
            info["failed"].append(name)
            info["source"][name] = "none"
    return type(true_state)(poses, np.asarray(true_state.robot_q, float).copy()), info
```

In `pilot/cap_pilot/harness.py` add a module-level function after `Writer` and make the method delegate:

```python
def perturb_layout(layout: Layout, k: int, home_q: np.ndarray):
    """The per-repetition jitter of the runs: +-3 mm, +-2 deg on the working objects, +-0.005 rad on the home configuration."""
    rng = np.random.default_rng(stable_seed(layout.layout_id, k))
    poses = {}
    for n, (x, y, yaw) in layout.poses.items():
        poses[n] = (x + rng.uniform(-0.003, 0.003), y + rng.uniform(-0.003, 0.003), yaw + np.radians(rng.uniform(-2.0, 2.0)))
    poses = full_poses(poses)
    robot_q = np.asarray(home_q, float) + rng.uniform(-0.005, 0.005, 7)
    return poses, robot_q, rng
```

and replace the body of `Harness.perturb` with `return perturb_layout(layout, k, self.scene.home_q)`.

- [x] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_perception.py tests/test_harness.py::test_perturb_layout_is_deterministic_and_bounded -q 2>&1 | tail -3`
Expected: `10 passed, 3 skipped`

- [x] **Step 5: Record in the ledger**

`Task 3: complete (estimate_to_state, perturb_layout; tests: pilot/run.sh pytest tests -q -> all pure tests pass)`

---

### Task 4: Harness integration, worker and launcher flags

**Files:**
- Modify: `pilot/cap_pilot/harness.py` (constructor, `estimate`, `noisy`, `run_layout`, `close`), `pilot/scripts/run_worker.py`, `pilot/scripts/run_transfer.py:29-31,60-80`
- Test: `pilot/tests/test_harness.py` (append)

**Interfaces:**
- Consumes: `PoseEstimator.estimate_with_fallback(names, view)`, `Sam3Client`, `PerceptionUnavailable`, `estimate_to_state`, `self_signals`, `max_footprint`.
- Produces: `Harness(out_dir, gpu=None, video_every=0, seed=0, params=None, sigma_xy=0.0, sigma_yaw=0.0, perception=None, perception_view="multiview", bias_xy=None, sam3_url="http://127.0.0.1:8114")` where `perception` is `None`, the string `"sam3"`, an estimator object, or a callable `scene -> estimator`; `Harness.estimate(state, rng, tag="")`; log `perception.jsonl` rows `{tag, layout_id, k, view, info, estimates: {name: ObjectEstimate.to_dict() + true_xy, err_xy}}`; `features.jsonl` rows gain `phi_percep`; `plans.jsonl` rows `{..., invalid: true, perception_failed: true, failed_objects: [...]}` when the initial estimate fails; `executor.json["perception"] = {mode, view, W, H, prompts, bias_xy, server}`; worker flags `--perception none|sam3 --perception-view multiview|agentview|wrist --bias-json PATH`; `run_transfer.py` passes them through and merges `perception.jsonl`.

- [x] **Step 1: Write the failing tests**

```python
# append to pilot/tests/test_harness.py
def _lay():
    from cap_pilot.layouts import Layout
    return Layout("pA", "p", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"),
                  {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}, "free", 0.1, 0)


class _OffsetEstimator:
    """Fake estimator: truth plus a constant xy offset per object; `fail` lists objects that never resolve."""
    mode = "fake"; W = 800; H = 512; prompts = {}

    def __init__(self, scene, offset=(0.01, -0.005), fail=()):
        from cap_pilot.perception import Sam3Client
        self.scene, self.offset, self.fail, self.client = scene, np.array(offset), set(fail), Sam3Client("http://127.0.0.1:1")

    def estimate_with_fallback(self, names, view="multiview", frames=None):
        from cap_pilot.perception import ObjectEstimate
        out = {}
        for n in names:
            if n in self.fail:
                out[n] = ObjectEstimate(n, view, failed=True, reason="no_mask"); continue
            p = self.scene.object_pose(n)[0]
            out[n] = ObjectEstimate(n, view, center=np.array([p[0] + self.offset[0], p[1] + self.offset[1], p[2] + 0.005]), yaw=0.3, R=np.eye(3),
                                    extent=np.array([0.08, 0.04, 0.02]), n_points=300, scores={"agentview": 0.2, "robot0_eye_in_hand": 0.1},
                                    score_gap={"agentview": 0.1}, mask_px={"agentview": 100, "robot0_eye_in_hand": 50}, merge_mode="union", failed=False)
        return out


@pytest.mark.slow
def test_harness_uses_estimator_offsets_and_logs_perception(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    h = Harness(str(tmp_path), video_every=0, perception=lambda scene: _OffsetEstimator(scene))
    assert h.noisy
    h.run_layout(_lay(), 0)
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    first = {c["plan"]: c for c in calls if c["call_index"] == 0}
    for n in ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1"):
        d = np.array(first["direct"]["plan_poses"][n][0]) - np.array(first["direct"]["pre_poses"][n][0])
        assert np.allclose(d, [0.01, -0.005, 0.0], atol=1e-6), (n, d)                      # xy from the estimate, z from the truth
    assert np.allclose(np.concatenate(first["direct"]["plan_poses"]["basket_1"]), np.concatenate(first["direct"]["pre_poses"]["basket_1"]), atol=1e-6)
    assert first["direct"]["plan_poses"]["alphabet_soup_1"] == first["prep_o1"]["plan_poses"]["alphabet_soup_1"]
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    assert per and per[0]["tag"].endswith("est0") and np.allclose(per[0]["estimates"]["cream_cheese_1"]["err_xy"], [0.01, -0.005], atol=1e-6)
    feats = [json.loads(l) for l in open(tmp_path / "features.jsonl").read().strip().splitlines()]
    assert all("phi_percep" in f and set(f["phi_percep"]) and all(k.startswith("p_") for k in f["phi_percep"]) for f in feats)
    ex = json.load(open(tmp_path / "executor.json"))
    assert ex["perception"]["mode"] == "fake" and ex["perception"]["view"] == "multiview" and ex["sigma_xy"] == 0.0
    h.close()


@pytest.mark.slow
def test_harness_bias_correction_cancels_a_constant_offset(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    bias = {n: [0.01, -0.005] for n in ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")}
    h = Harness(str(tmp_path), video_every=0, perception=lambda scene: _OffsetEstimator(scene), bias_xy=bias)
    h.run_layout(_lay(), 0)
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    c = [c for c in calls if c["plan"] == "direct" and c["call_index"] == 0][0]
    for n in bias:
        assert np.allclose(c["plan_poses"][n][0], c["pre_poses"][n][0], atol=1e-6), n
    assert json.load(open(tmp_path / "executor.json"))["perception"]["bias_xy"]["cream_cheese_1"] == [0.01, -0.005]
    h.close()


@pytest.mark.slow
def test_harness_marks_perception_failed_when_initial_estimate_fails(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    h = Harness(str(tmp_path), video_every=0, perception=lambda scene: _OffsetEstimator(scene, fail=("cream_cheese_1",)))
    recs = h.run_layout(_lay(), 0)
    assert len(recs) == 3 and all(r["invalid"] and r["perception_failed"] and r["failed_objects"] == ["cream_cheese_1"] for r in recs)
    assert not os.path.exists(tmp_path / "calls.jsonl") or open(tmp_path / "calls.jsonl").read().strip() == ""
    h.close()


@pytest.mark.slow
def test_harness_refuses_sam3_when_server_is_down(tmp_path):
    from cap_pilot.harness import Harness
    from cap_pilot.perception import PerceptionUnavailable
    with pytest.raises(PerceptionUnavailable):
        Harness(str(tmp_path), video_every=0, perception="sam3", sam3_url="http://127.0.0.1:1")
```

Add `import os` at the top of `test_harness.py` if missing.

- [x] **Step 2: Run the tests to verify they fail**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -k "estimator or bias or perception_failed or refuses" 2>&1 | tail -3`
Expected: 4 failures, `TypeError: Harness.__init__() got an unexpected keyword argument 'perception'`

- [x] **Step 3: Implement the harness changes**

Constructor (replace the signature and add after `self.base_xy = ...`):

```python
    def __init__(self, out_dir: str, gpu: str | None = None, video_every: int = 0, seed: int = 0, params: PrimitiveParams | None = None,
                 sigma_xy: float = 0.0, sigma_yaw: float = 0.0, perception=None, perception_view: str = "multiview", bias_xy: dict | None = None,
                 sam3_url: str = "http://127.0.0.1:8114"):
        ...
        self.perception_view = perception_view
        self.bias_xy = {n: np.asarray(v, float)[:2] for n, v in (bias_xy or {}).items()}
        self._last_est, self._failed_objects, self._sig = {}, [], {}
        if perception == "sam3":
            client = Sam3Client(sam3_url)
            if not client.alive():
                self.scene.close()
                raise PerceptionUnavailable(f"SAM3 server not reachable at {sam3_url}; start it with pilot/serve_sam3.sh start")
            self.perception = PoseEstimator(self.scene, client)
        elif callable(perception):
            self.perception = perception(self.scene)
        else:
            self.perception = perception
        self.w_calls, self.w_plans, self.w_roll, self.w_feat, self.w_percep = (Writer(os.path.join(out_dir, n)) for n in ("calls.jsonl", "plans.jsonl", "rollouts.jsonl", "features.jsonl", "perception.jsonl"))
```

`executor.json` gets, next to `sigma_xy`:

```python
                       "perception": {"mode": (getattr(self.perception, "mode", "custom") if self.perception is not None else "none"),
                                      "view": self.perception_view, "W": getattr(self.perception, "W", None), "H": getattr(self.perception, "H", None),
                                      "prompts": getattr(self.perception, "prompts", None), "bias_xy": {n: v.tolist() for n, v in self.bias_xy.items()},
                                      "server": getattr(getattr(self.perception, "client", None), "url", None)},
```

Imports at the top of `harness.py`: `from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable, estimate_to_state, self_signals, max_footprint`.

`estimate` and `noisy`:

```python
    def estimate(self, state: WorldState, rng, tag: str = "") -> WorldState:
        """The agent's estimate: the perception pipeline when configured, else Gaussian noise (regime U), else the truth."""
        if self.perception is not None:
            ests = self.perception.estimate_with_fallback(list(self.ESTIMATED), self.perception_view)
            for n, e in ests.items():
                if not e.failed and n in self.bias_xy:
                    e.center = e.center - np.array([self.bias_xy[n][0], self.bias_xy[n][1], 0.0])
            st, info = estimate_to_state(state, ests, self.canonical, fallback=self._last_est or None)
            for n in ests:
                if info["source"].get(n) not in ("fallback", "none"):
                    self._last_est[n] = st.poses[n]
            self._failed_objects = list(info["failed"])
            self._sig = {n: self_signals(e, max_footprint(n)) for n, e in ests.items()}
            self.w_percep.write({"tag": tag, "view": self.perception_view, "info": info,
                                 "estimates": {n: {**e.to_dict(), "true_xy": [float(state.poses[n][0][0]), float(state.poses[n][0][1])],
                                                   "err_xy": (None if e.failed else [float(e.center[0] - state.poses[n][0][0]), float(e.center[1] - state.poses[n][0][1])])}
                                               for n, e in ests.items()}})
            return st
        if self.sigma_xy == 0.0 and self.sigma_yaw == 0.0:
            return WorldState(dict(state.poses), state.robot_q.copy())
        ... (existing Gaussian branch unchanged)

    @property
    def noisy(self) -> bool:
        return self.sigma_xy > 0.0 or self.sigma_yaw > 0.0 or self.perception is not None
```

`run_layout`: after `s_true = self.scene.world_state()` replace the `s0 = ...` line with

```python
        self._last_est, self._failed_objects, self._sig = {}, [], {}
        s0 = self.estimate(s_true, np.random.default_rng(stable_seed(layout.layout_id, k, "est0")), tag=f"{layout.layout_id}-{k}-est0")
        if self._failed_objects:
            recs = [{"layout_id": layout.layout_id, "parent_id": layout.parent_id, "k": k, "plan": plan, "invalid": True, "perception_failed": True,
                     "failed_objects": list(self._failed_objects)} for plan, _ in PLANS]
            for r in recs:
                self.w_plans.write(r)
            return recs
```

Every `self.w_feat.write({...})` call in `run_layout` gains `"phi_percep": dict(self._sig.get(<obj>, {}))` where `<obj>` is the row's `obj` (`T` for `initial_direct` and `nominal_target`, `O` for `initial_prep`, `obj` for `actual_target`). The later-call estimate becomes `self.estimate(now, np.random.default_rng(...), tag=call_id)`. `close()` also closes `self.w_percep`. The perception rows carry `layout_id` and `k`: set `self._cur = (layout.layout_id, k)` at the top of `run_layout` and include `"layout_id": self._cur[0], "k": self._cur[1]` in the perception row.

`run_worker.py`: add

```python
    ap.add_argument("--perception", default="none", choices=["none", "sam3"]); ap.add_argument("--perception-view", default="multiview", choices=["multiview", "agentview", "wrist"])
    ap.add_argument("--bias-json", default=None)
    ...
    bias = json.load(open(a.bias_json)) if a.bias_json else None
    h = Harness(a.out, video_every=a.video_every, sigma_xy=a.sigma_xy, sigma_yaw=a.sigma_yaw,
                perception=(None if a.perception == "none" else a.perception), perception_view=a.perception_view, bias_xy=bias)
```

(`import json` at the top.) `run_transfer.py`: the same three arguments; extend the worker command with `"--perception", a.perception, "--perception-view", a.perception_view` plus `"--bias-json", a.bias_json` when set; add `"perception.jsonl"` to the merged file names.

- [x] **Step 4: Run the tests to verify they pass**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q 2>&1 | tail -3`
Expected: `7 passed` (3 existing + 4 new)

- [x] **Step 5: Run the whole pure suite**

Run: `pilot/run.sh pytest tests -q 2>&1 | tail -3`
Expected: all pass (37 + the new pure tests), no failures

- [x] **Step 6: Record in the ledger**

`Task 4: complete (harness estimator injection, perception.jsonl, phi_percep, worker/launcher flags; tests: PILOT_SLOW=1 pilot/run.sh pytest tests/test_harness.py -q -> 7 passed; pilot/run.sh pytest tests -q -> N passed)`

---

### Task 5: Stage A measurement core and script

**Files:**
- Create: `pilot/cap_pilot/perception_measure.py`, `pilot/scripts/measure_perception.py`
- Test: `pilot/tests/test_perception_measure.py`

**Interfaces:**
- Consumes: `perturb_layout`, `PoseEstimator.capture_views/masks/estimate_from_masks`, `capture`, `truth_mask`, `body_geoms`, `self_signals`, `max_footprint`, `Kin.ik_hand(pos, quat, prev=None) -> IKResult(q, pos_err, ang_err_deg, ok)`, `Kin.hand_quat_topdown(0.0)`, `cap_pilot.features.yaw_of`.
- Produces: `VIEWS_HOME = ("multiview", "agentview", "wrist")`, `LOOK_HEIGHT = 0.20`, `JOINT_SPEED = 0.8`; `unoccluded_masks(scene, name, cams, W, H) -> dict[cam, mask]`; `look_config(kin, home_q, xy, table_top, height=LOOK_HEIGHT) -> (q|None, T_look|None)`; `set_q_kinematic(scene, q)`; `measure_state(scene, kin, est, layout, k, canonical, with_closeup=True, with_oracle=True) -> list[dict]` rows with keys `layout_id, parent_id, band, target, k, obj, view, invalid?, center, yaw, extent, n_points, scores, score_gap, mask_px, merge_mode, failed, reason, time_s, true_xy, true_yaw, err_xy, err_norm, err_along_cam, err_perp, yaw_err, z_err, iou_agent, iou_wrist, visible_px_agent, visible_px_wrist, unoccluded_px_agent, unoccluded_px_wrist, occluded_frac_agent, occluded_frac_wrist, T_look, ik_ok, p_*`; script `measure_perception.py --layouts-from DIR --out DIR [--perturbations 3] [--limit N] [--no-closeup] [--no-oracle] [--frames 6]` writing `perception_samples.jsonl`, `frames/*.png`, `meta.json`.

- [x] **Step 1: Write the failing tests**

```python
# pilot/tests/test_perception_measure.py
import os, json, numpy as np, pytest


class OracleSam3:
    def __init__(self, scene): self.scene = scene
    def alive(self): return True
    def segment(self, rgb, prompt, cam=None):
        from cap_pilot.perception import capture, truth_mask, body_geoms
        name = {"cream cheese box": "cream_cheese_1", "alphabet soup": "alphabet_soup_1", "tomato sauce": "tomato_sauce_1"}[prompt]
        seg = capture(self.scene, cam, rgb.shape[1], rgb.shape[0], seg=True).seg
        return [{"mask": truth_mask(seg, body_geoms(self.scene, name)), "box": [0, 0, 0, 0], "score": 0.9, "label": prompt}]


def _lay(poses=None):
    from cap_pilot.layouts import Layout
    poses = poses or {"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}
    return Layout("mA", "m", "A", "standard", "cream_cheese_1", ("alphabet_soup_1", "tomato_sauce_1"), poses, "free", 0.1, 0)


@pytest.mark.slow
def test_measure_state_rows_schema_oracle_accuracy_occlusion_and_closeup():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.perception_measure import measure_state
    s = Scene(); kin = Kin(s.base_pos); est = PoseEstimator(s, OracleSam3(s))
    canonical = {n: o.canonical_quat for n, o in s.objects.items()}
    rows = measure_state(s, kin, est, _lay(), 0, canonical)
    assert len(rows) == 15 and {r["view"] for r in rows} == {"multiview", "agentview", "wrist", "oracle_multiview", "closeup"}
    need = {"layout_id", "k", "obj", "view", "center", "err_xy", "err_norm", "err_along_cam", "err_perp", "yaw_err", "z_err", "iou_agent", "iou_wrist",
            "visible_px_agent", "unoccluded_px_agent", "occluded_frac_agent", "occluded_frac_wrist", "T_look", "ik_ok", "p_extent_ratio", "p_score_agent", "failed"}
    assert all(need <= set(r) for r in rows)
    for r in rows:
        if r["view"] in ("multiview", "oracle_multiview", "closeup"):
            assert not r["failed"] and r["err_norm"] < 0.03, (r["obj"], r["view"], r["err_norm"])
        assert 0.0 <= r["occluded_frac_agent"] <= 1.0 and r["visible_px_agent"] <= r["unoccluded_px_agent"]
    close = [r for r in rows if r["view"] == "closeup"]
    assert all(r["ik_ok"] and 0.0 < r["T_look"] < 10.0 for r in close)
    assert abs(rows[0]["iou_agent"] - 1.0) < 1e-9                       # oracle masks equal the truth masks
    assert np.allclose(s.robot_q(), rows[0]["robot_q"], atol=1e-9)      # the close-up restored the home configuration
    s.close()


@pytest.mark.slow
def test_measure_state_returns_invalid_row_for_bad_layout():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.perception_measure import measure_state
    s = Scene(); kin = Kin(s.base_pos); est = PoseEstimator(s, OracleSam3(s))
    canonical = {n: o.canonical_quat for n, o in s.objects.items()}
    bad = _lay({"cream_cheese_1": (0.0, 0.0, 0.0), "alphabet_soup_1": (0.0, 0.0, 0.0), "tomato_sauce_1": (0.005, 0.0, 0.0)})   # cans stacked on the box
    rows = measure_state(s, kin, est, bad, 0, canonical)
    assert len(rows) == 1 and rows[0]["invalid"] is True and rows[0]["layout_id"] == "mA"
    s.close()


def test_occlusion_fraction_and_look_time_formulas():
    from cap_pilot.perception_measure import occluded_fraction, look_time
    assert occluded_fraction(50, 100) == 0.5 and occluded_fraction(0, 0) == 0.0 and occluded_fraction(120, 100) == 0.0
    assert abs(look_time(np.zeros(7), np.array([0.4, 0, 0, 0, 0, 0, 0])) - 1.0) < 1e-12      # 2 * 0.4 / 0.8
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception_measure.py -q 2>&1 | tail -3`
Expected: `ModuleNotFoundError: No module named 'cap_pilot.perception_measure'`

- [x] **Step 3: Implement the measurement core**

```python
# pilot/cap_pilot/perception_measure.py
"""Stage A: one pilot state -> perception rows for every working object and view (home views, oracle masks, close-up look)."""
from __future__ import annotations
import time
import numpy as np
import mujoco
from cap_pilot.features import yaw_of
from cap_pilot.harness import perturb_layout
from cap_pilot.perception import (WORKING, BOX_OBJECTS, CAMS, capture, truth_mask, body_geoms, mask_iou, self_signals, max_footprint, GROSS_ERR_M)

VIEWS_HOME = ("multiview", "agentview", "wrist")
LOOK_HEIGHT = 0.20          # hand height above the table top for the close-up look (fingertips 9 cm above the table)
JOINT_SPEED = 0.8           # rad/s: the executor streams 0.04 rad per 20 Hz step


def occluded_fraction(visible_px: int, unoccluded_px: int) -> float:
    if unoccluded_px <= 0:
        return 0.0
    return float(min(1.0, max(0.0, 1.0 - visible_px / unoccluded_px)))


def look_time(q_home, q_look) -> float:
    return float(2.0 * np.max(np.abs(np.asarray(q_look) - np.asarray(q_home))) / JOINT_SPEED)


def set_q_kinematic(scene, q) -> None:
    scene.data.qpos[scene.jadr] = np.asarray(q, float)
    mujoco.mj_forward(scene.model, scene.data)


def unoccluded_masks(scene, name: str, cams, W: int, H: int) -> dict:
    """Truth masks of `name` with the other working objects sunk 1 m below the table (kinematic edit, restored, no physics step)."""
    d = scene.data; saved = d.qpos.copy()
    for other in WORKING:
        if other != name:
            d.qpos[scene.objects[other].joint_adr + 2] -= 1.0
    mujoco.mj_forward(scene.model, d)
    geoms = body_geoms(scene, name)
    out = {c: truth_mask(capture(scene, c, W, H, seg=True).seg, geoms) for c in cams}
    d.qpos[:] = saved
    mujoco.mj_forward(scene.model, d)
    return out


def look_config(kin, home_q, xy, table_top: float, height: float = LOOK_HEIGHT):
    res = kin.ik_hand(np.array([xy[0], xy[1], table_top + height]), kin.hand_quat_topdown(0.0), prev=np.asarray(home_q, float))
    if not res.ok:
        return None, None
    return np.asarray(res.q, float), look_time(home_q, res.q)


def _wrap_half_pi(a: float) -> float:
    return float((a + np.pi / 2) % np.pi - np.pi / 2)


def _row(layout, k, name, est, p_true, yaw_true, tmask: dict, umask: dict, masks: dict, cam_pos_agent, robot_q, T_look=None, ik_ok=None) -> dict:
    r = {"layout_id": layout.layout_id, "parent_id": layout.parent_id, "band": layout.band, "target": layout.target, "k": k, "obj": name, "invalid": False,
         **est.to_dict(), "true_xy": [float(p_true[0]), float(p_true[1])], "true_yaw": float(yaw_true), "T_look": T_look, "ik_ok": ik_ok,
         "robot_q": [float(v) for v in robot_q], **self_signals(est, max_footprint(name))}
    for cam, key in (("agentview", "agent"), ("robot0_eye_in_hand", "wrist")):
        m = masks.get(cam, (None,))[0]
        r[f"iou_{key}"] = mask_iou(m, tmask[cam]) if (m is not None and cam in tmask) else None
        r[f"visible_px_{key}"] = int(tmask[cam].sum()) if cam in tmask else None
        r[f"unoccluded_px_{key}"] = int(umask[cam].sum()) if cam in umask else None
        r[f"occluded_frac_{key}"] = occluded_fraction(r[f"visible_px_{key}"], r[f"unoccluded_px_{key}"]) if cam in tmask and cam in umask else None
    if est.failed or est.center is None:
        r.update({"err_xy": None, "err_norm": None, "err_along_cam": None, "err_perp": None, "yaw_err": None, "z_err": None, "gross": None})
        return r
    e = np.asarray(est.center[:2], float) - np.asarray(p_true[:2], float)
    to_cam = np.asarray(cam_pos_agent[:2], float) - np.asarray(p_true[:2], float); to_cam = to_cam / max(np.linalg.norm(to_cam), 1e-9)
    along = float(e @ to_cam); perp = float(e @ np.array([-to_cam[1], to_cam[0]]))
    r.update({"err_xy": [float(e[0]), float(e[1])], "err_norm": float(np.linalg.norm(e)), "err_along_cam": along, "err_perp": perp,
              "yaw_err": (_wrap_half_pi(est.yaw - yaw_true) if (name in BOX_OBJECTS and est.yaw is not None) else None),
              "z_err": float(est.center[2] - p_true[2]), "gross": bool(np.linalg.norm(e) > GROSS_ERR_M)})
    return r


def measure_state(scene, kin, est, layout, k: int, canonical: dict, with_closeup: bool = True, with_oracle: bool = True) -> list:
    poses, robot_q, _ = perturb_layout(layout, k, scene.home_q)
    chk = scene.set_layout(poses, robot_q=robot_q)
    if not chk.ok:
        return [{"layout_id": layout.layout_id, "parent_id": layout.parent_id, "k": k, "invalid": True, "message": chk.message}]
    robot_q = scene.robot_q()
    frames = est.capture_views(CAMS, seg=True)
    cam_agent = frames["agentview"].t
    rows = []
    for name in WORKING:
        p_true, q_true = scene.object_pose(name)
        yaw_true = yaw_of(q_true, canonical[name])
        geoms = body_geoms(scene, name)
        tmask = {c: truth_mask(frames[c].seg, geoms) for c in frames}
        umask = unoccluded_masks(scene, name, list(frames), est.W, est.H)
        masks = est.masks(frames, name)
        for view in VIEWS_HOME:
            rows.append(_row(layout, k, name, est.estimate_from_masks(frames, name, masks, view), p_true, yaw_true, tmask, umask, masks, cam_agent, robot_q))
        if with_oracle:
            omasks = {c: (tmask[c], 1.0, 1.0, 0.0) for c in frames}
            e = est.estimate_from_masks(frames, name, omasks, "multiview"); e.view = "oracle_multiview"
            rows.append(_row(layout, k, name, e, p_true, yaw_true, tmask, umask, omasks, cam_agent, robot_q))
        if with_closeup:
            q_look, T_look = look_config(kin, robot_q, p_true[:2], scene.table_top)
            if q_look is None:
                from cap_pilot.perception import ObjectEstimate
                e = ObjectEstimate(name, "closeup", failed=True, reason="ik_failed")
                rows.append(_row(layout, k, name, e, p_true, yaw_true, {}, {}, {}, cam_agent, robot_q, T_look=None, ik_ok=False))
            else:
                set_q_kinematic(scene, q_look)
                fr = {"robot0_eye_in_hand": capture(scene, "robot0_eye_in_hand", est.W, est.H, seg=True)}
                m = est.masks(fr, name)
                e = est.estimate_from_masks(fr, name, m, "wrist"); e.view = "closeup"
                tm = {"robot0_eye_in_hand": truth_mask(fr["robot0_eye_in_hand"].seg, geoms)}
                um = unoccluded_masks(scene, name, ["robot0_eye_in_hand"], est.W, est.H)
                rows.append(_row(layout, k, name, e, p_true, yaw_true, tm, um, m, cam_agent, robot_q, T_look=T_look, ik_ok=True))
                set_q_kinematic(scene, robot_q)
    return rows
```

Note: `_row` for the close-up receives `tmask` keyed by the wrist camera only, so `iou_agent` etc. are `None` there; `robot_q` is the state's home configuration (asserted by the test after the close-up restore).

- [x] **Step 4: Write the script**

```python
# pilot/scripts/measure_perception.py
"""Stage A: ASPIRE's perception pipeline measured against the truth on the pilot states (no executor involved)."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.layouts import load  # noqa: E402
from cap_pilot.harness import Writer  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable, PROMPTS, WORKING, CAMS  # noqa: E402
from cap_pilot.perception_measure import measure_state, LOOK_HEIGHT  # noqa: E402


def _hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]


def save_frames(scene, est, out_dir, tag):
    os.makedirs(out_dir, exist_ok=True)
    frames = est.capture_views(CAMS, seg=False)
    for cam, fr in frames.items():
        img = fr.rgb.copy()
        for name, colour in zip(WORKING, ((255, 0, 0), (0, 255, 0), (0, 0, 255))):
            mask = est.masks({cam: fr}, name)[cam][0]
            if mask is not None:
                img[mask] = (0.5 * img[mask] + 0.5 * np.array(colour)).astype(np.uint8)
        Image.fromarray(img).save(os.path.join(out_dir, f"{tag}_{cam}.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-closeup", action="store_true"); ap.add_argument("--no-oracle", action="store_true"); ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    client = Sam3Client(a.sam3_url)
    if not client.alive():
        raise PerceptionUnavailable(f"SAM3 server not reachable at {a.sam3_url}; run pilot/serve_sam3.sh start")
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)]
    if a.limit:
        jobs = jobs[:a.limit]
    scene = Scene(); kin = Kin(scene.base_pos); est = PoseEstimator(scene, client)
    canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
    here = os.path.dirname(os.path.abspath(__file__))
    json.dump({"layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "prompts": PROMPTS, "W": est.W, "H": est.H, "server": a.sam3_url,
               "look_height": LOOK_HEIGHT, "closeup": not a.no_closeup, "oracle": not a.no_oracle, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "code": {f: _hash(os.path.join(here, "..", "cap_pilot", f)) for f in ("perception.py", "perception_measure.py", "harness.py", "scene.py")}},
              open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(os.path.join(a.out, "perception_samples.jsonl"))
    t0 = time.time()
    for i, (lay, k) in enumerate(jobs):
        rows = measure_state(scene, kin, est, lay, k, canonical, with_closeup=not a.no_closeup, with_oracle=not a.no_oracle)
        for r in rows:
            w.write(r)
        if i < a.frames and not rows[0].get("invalid"):
            save_frames(scene, est, os.path.join(a.out, "frames"), f"{lay.layout_id}-{k}")
        ok = [r for r in rows if not r.get("invalid") and r["view"] == "multiview"]
        print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {lay.layout_id} k={k}: " + ", ".join(f"{r['obj'][:5]}={'F' if r['failed'] else f'{1000*r['err_norm']:.0f}mm'}" for r in ok), flush=True)
    w.close(); scene.close()
    print("done", a.out)


if __name__ == "__main__":
    main()
```

- [x] **Step 5: Run the tests to verify they pass, then a 2-state smoke run**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception_measure.py -q 2>&1 | tail -3`
Expected: `3 passed`

Run: `pilot/serve_sam3.sh status && pilot/run.sh python pilot/scripts/measure_perception.py --layouts-from outputs/pilot/transfer_v2 --out /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/percep_smoke --limit 2 --frames 2 2>&1 | grep -v Warning | tail -4 && wc -l /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/percep_smoke/perception_samples.jsonl`
Expected: two progress lines with millimetre errors, `done`, and `30` rows

- [x] **Step 6: Record in the ledger**

`Task 5: complete (perception_measure.py, measure_perception.py; tests: PILOT_SLOW=1 pilot/run.sh pytest tests/test_perception_measure.py -q -> 3 passed; smoke run 2 states -> 30 rows)`

---

### Task 6: Stage A statistics, analysis script, predeclaration

**Files:**
- Create: `pilot/cap_pilot/perception_stats.py`, `pilot/scripts/analyze_perception.py`, `docs/capability-perception-predeclaration.md`
- Test: `pilot/tests/test_perception_stats.py`

**Interfaces:**
- Consumes: `perception_samples.jsonl` rows (Task 5 schema); `cap_pilot.perception.GROSS_ERR_M, WORKING`.
- Produces: `SLACK = {"cream_cheese_1": 0.0185, "alphabet_soup_1": 0.0085, "tomato_sauce_1": 0.0085}`, `SIGNALS = ("p_extent_ratio", "p_score_agent", "p_score_wrist", "p_score_gap", "p_n_points")`; `load_samples(path) -> DataFrame` (adds `ex, ey`, drops invalid); `cluster_bootstrap_mean(values, groups, n_boot=1000, seed=0) -> (mean, lo, hi)`; `auc(scores, labels) -> float|None`; `summarize(df, gross_m=GROSS_ERR_M, n_boot=1000, seed=0) -> dict["view|obj" -> stats]`; `self_signal_auc(df_view) -> dict[signal -> {auc, direction}]`; `occlusion_relation(df_view, key="agent") -> {spearman, n, tercile_gross: [lo, mid, hi], tercile_med_err: [...]}`; `closeup_comparison(df) -> {n_pairs, gross_home, gross_close, med_home, med_close, T_look_median, by_obj}`; `cross_object_correlation(df_view) -> {rx, ry, n, pairs}`; `bias_r2(df_view) -> float|None`; `u_equivalence(df_view) -> {sigma_pooled, frac_exceeds_half_slack}`; `verdicts(summary, aucs, occl, close) -> dict`; `bias_json(summary) -> {obj: [bx, by]}`; `render_markdown(report) -> str`; `paired_brier_diff(p_a, p_b, y, groups, n_boot=500, seed=0) -> {point, ci}`; `paired_run_diff(plans_a, plans_b, lambdas, n_boot=500, seed=0) -> {str(lam): {point, ci, n}}` (used by Task 8).

- [x] **Step 1: Write the failing tests**

```python
# pilot/tests/test_perception_stats.py
import numpy as np, pandas as pd
WORKING = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")


def _synthetic(seed=0):
    rng = np.random.default_rng(seed); rows = []
    for p in range(30):
        for k in range(3):
            occ = rng.uniform(0.0, 0.6)
            for obj in WORKING:
                bias = np.array([0.001, 0.0]) if obj == "cream_cheese_1" else np.array([0.012, 0.0])
                for view in ("multiview", "closeup"):
                    gross = (view == "multiview" and obj != "cream_cheese_1" and rng.uniform() < 0.10)
                    e = (np.array([0.15, 0.1]) if gross else bias + rng.normal(0.0, 0.003 if view == "multiview" else 0.002, 2))
                    rows.append({"layout_id": f"L{p}", "parent_id": f"P{p}", "k": k, "obj": obj, "view": view, "failed": False, "invalid": False,
                                 "err_xy": [float(e[0]), float(e[1])], "err_norm": float(np.hypot(*e)), "err_along_cam": float(e[0]), "err_perp": float(e[1]),
                                 "z_err": 0.005, "yaw_err": (0.05 if obj == "cream_cheese_1" else None), "time_s": 1.7, "occluded_frac_agent": occ,
                                 "p_extent_ratio": (3.0 if gross else 1.1 + rng.normal(0, 0.05)), "p_score_agent": (0.02 if gross else 0.2),
                                 "p_score_wrist": 0.1, "p_score_gap": 0.05, "p_n_points": 2000.0, "T_look": (2.5 if view == "closeup" else None),
                                 "ik_ok": (True if view == "closeup" else None)})
    df = pd.DataFrame(rows); df["ex"] = df["err_xy"].map(lambda v: v[0]); df["ey"] = df["err_xy"].map(lambda v: v[1])
    return df


def test_cluster_bootstrap_and_auc_basics():
    from cap_pilot.perception_stats import cluster_bootstrap_mean, auc
    m, lo, hi = cluster_bootstrap_mean([1.0, 1.0, 1.0, 1.0], ["a", "a", "b", "b"], n_boot=50)
    assert m == 1.0 and lo == 1.0 and hi == 1.0
    assert auc([0.1, 0.2, 0.9, 0.8], [False, False, True, True]) == 1.0
    assert abs(auc([0.1, 0.9, 0.2, 0.8], [True, False, True, False]) - 0.0) < 1e-12
    assert auc([0.1, 0.2], [True, True]) is None


def test_summary_bias_gross_and_signals_on_synthetic_samples():
    from cap_pilot.perception_stats import summarize, self_signal_auc, closeup_comparison, occlusion_relation, verdicts, bias_json, u_equivalence, bias_r2, cross_object_correlation
    df = _synthetic()
    S = summarize(df, n_boot=200)
    can = S["multiview|alphabet_soup_1"]; cheese = S["multiview|cream_cheese_1"]
    assert abs(can["bias_x"] - 0.012) < 0.002 and can["bias_x_ci"][0] > 0.0 and 0.03 < can["gross_rate"] < 0.2
    assert cheese["bias_x_ci"][0] <= 0.002 and cheese["gross_rate"] == 0.0 and cheese["yaw_err_med_deg"] is not None
    assert 0.002 < can["sigma_resid"] < 0.0045 and can["n"] == 90
    mv = df[df["view"] == "multiview"]
    aucs = self_signal_auc(mv)
    assert aucs["p_extent_ratio"]["auc"] > 0.95 and aucs["p_score_agent"]["auc"] > 0.95 and aucs["p_score_agent"]["direction"] == "-"
    close = closeup_comparison(df)
    assert close["n_pairs"] == 270 and close["gross_close"] == 0.0 and close["gross_home"] > 0.03 and close["T_look_median"] == 2.5
    occ = occlusion_relation(mv)
    assert occ["n"] == 270 and abs(occ["spearman"]) < 0.25
    V = verdicts(S, aucs, occ, close)
    assert V["P-a_bias"] and V["P-a_self_diagnosis"] and V["P-c_lever"] and not V["P-b_occlusion"]
    b = bias_json(S)
    assert set(b) == set(WORKING) and abs(b["tomato_sauce_1"][0] - 0.012) < 0.002
    u = u_equivalence(mv)
    assert 0.002 < u["sigma_pooled"] < 0.0045 and u["frac_exceeds_half_slack"]["alphabet_soup_1"] > 0.9 and u["frac_exceeds_half_slack"]["cream_cheese_1"] < 0.05
    assert bias_r2(mv) > 0.7
    c = cross_object_correlation(mv)
    assert c["n"] > 50 and abs(c["rx"]) < 0.3


def test_paired_diffs():
    from cap_pilot.perception_stats import paired_brier_diff, paired_run_diff
    y = np.array([1, 0, 1, 1, 0, 1, 1, 1]); g = ["a", "a", "b", "b", "c", "c", "d", "d"]
    d = paired_brier_diff(np.full(8, 0.9), np.full(8, 0.6), y, g, n_boot=100)
    assert d["point"] < 0 and d["ci"][1] < 0                                             # 0.9 is better calibrated for a 75% success rate
    rows = [{"layout_id": f"L{i}", "parent_id": f"P{i//2}", "k": 0, "plan": pl, "success": True, "sim_seconds": 10.0} for i in range(8) for pl in ("direct", "prep_o1")]
    a = pd.DataFrame(rows); b = a.copy(); b["success"] = [i % 4 != 0 for i in range(len(b))]
    r = paired_run_diff(a, b, (0.0, 0.01), n_boot=100)
    assert r["0.0"]["n"] == 16 and abs(r["0.0"]["point"] + 0.25) < 1e-9 and r["0.0"]["ci"][1] < 0
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_perception_stats.py -q 2>&1 | tail -3`
Expected: `ModuleNotFoundError: No module named 'cap_pilot.perception_stats'`

- [x] **Step 3: Implement the statistics module**

```python
# pilot/cap_pilot/perception_stats.py
"""Pure statistics for the perception regime: Stage A summaries and verdicts, paired Brier and paired run differences."""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr
from cap_pilot.perception import GROSS_ERR_M, WORKING

SLACK = {"cream_cheese_1": 0.0185, "alphabet_soup_1": 0.0085, "tomato_sauce_1": 0.0085}
SIGNALS = ("p_extent_ratio", "p_score_agent", "p_score_wrist", "p_score_gap", "p_n_points")


def load_samples(path) -> pd.DataFrame:
    rows = [json.loads(l) for l in open(path) if l.strip()]
    df = pd.DataFrame([r for r in rows if not r.get("invalid")])
    df["ex"] = df["err_xy"].map(lambda v: v[0] if isinstance(v, list) else np.nan)
    df["ey"] = df["err_xy"].map(lambda v: v[1] if isinstance(v, list) else np.nan)
    return df


def cluster_bootstrap_mean(values, groups, n_boot: int = 1000, seed: int = 0):
    v = np.asarray(values, float); g = np.asarray(groups)
    if len(v) == 0:
        return None, None, None
    ug = np.unique(g); idx = {p: np.flatnonzero(g == p) for p in ug}
    rng = np.random.default_rng(seed); means = []
    for _ in range(n_boot):
        pick = rng.choice(ug, len(ug), replace=True)
        means.append(v[np.concatenate([idx[p] for p in pick])].mean())
    return float(v.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def auc(scores, labels):
    s = np.asarray(scores, float); y = np.asarray(labels, bool)
    if len(y) == 0 or y.all() or (~y).all():
        return None
    r = rankdata(s); n1 = int(y.sum()); n0 = len(y) - n1
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _ok(g: pd.DataFrame) -> pd.DataFrame:
    return g[(~g["failed"].astype(bool)) & g["err_norm"].notna()]


def summarize(df: pd.DataFrame, gross_m: float = GROSS_ERR_M, n_boot: int = 1000, seed: int = 0) -> dict:
    out = {}
    for (view, obj), g in df.groupby(["view", "obj"]):
        ok = _ok(g); ng = ok[ok["err_norm"] <= gross_m]
        rec = {"n": int(len(g)), "n_failed": int(len(g) - len(ok)), "fail_rate": (float(1 - len(ok) / len(g)) if len(g) else None),
               "gross_rate": (float((ok["err_norm"] > gross_m).mean()) if len(ok) else None), "n_nongross": int(len(ng)),
               "time_s": (float(ok["time_s"].mean()) if len(ok) else None)}
        if len(ng):
            bx = cluster_bootstrap_mean(ng["ex"], ng["parent_id"], n_boot, seed); by = cluster_bootstrap_mean(ng["ey"], ng["parent_id"], n_boot, seed + 1)
            var = (float(ng["ex"].var(ddof=1)), float(ng["ey"].var(ddof=1))) if len(ng) > 1 else (None, None)
            ye = ng["yaw_err"].dropna().abs() if "yaw_err" in ng else pd.Series([], dtype=float)
            rec.update({"med_err": float(ng["err_norm"].median()), "p90_err": float(ng["err_norm"].quantile(0.9)), "p95_err": float(ng["err_norm"].quantile(0.95)),
                        "bias_x": bx[0], "bias_x_ci": [bx[1], bx[2]], "bias_y": by[0], "bias_y_ci": [by[1], by[2]], "bias_norm": float(np.hypot(bx[0], by[0])),
                        "bias_along_cam": float(ng["err_along_cam"].mean()), "bias_perp": float(ng["err_perp"].mean()),
                        "sigma_x": (None if var[0] is None else float(np.sqrt(var[0]))), "sigma_y": (None if var[1] is None else float(np.sqrt(var[1]))),
                        "sigma_resid": (None if var[0] is None else float(np.sqrt(0.5 * (var[0] + var[1])))), "z_bias": float(ng["z_err"].mean()),
                        "yaw_err_med_deg": (float(np.degrees(ye.median())) if len(ye) else None), "yaw_err_p90_deg": (float(np.degrees(ye.quantile(0.9))) if len(ye) else None)})
        out[f"{view}|{obj}"] = rec
    return out


def self_signal_auc(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); y = ok["err_norm"] > gross_m; out = {}
    for s in SIGNALS:
        if s not in ok:
            continue
        a = auc(ok[s].fillna(0.0), y)
        out[s] = {"auc": (None if a is None else float(max(a, 1.0 - a))), "direction": (None if a is None else ("+" if a >= 0.5 else "-"))}
    return out


def occlusion_relation(df_view: pd.DataFrame, key: str = "agent", gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); col = f"occluded_frac_{key}"
    ok = ok[ok[col].notna()] if col in ok else ok.iloc[0:0]
    res = {"n": int(len(ok)), "spearman": None, "tercile_gross": [None, None, None], "tercile_med_err": [None, None, None], "tercile_edges": None}
    if len(ok) < 10 or ok[col].nunique() < 3:
        return res
    rho = spearmanr(ok[col], ok["err_norm"]).correlation
    res["spearman"] = None if np.isnan(rho) else float(rho)
    try:
        cats, edges = pd.qcut(ok[col], 3, labels=False, retbins=True, duplicates="drop")
    except ValueError:
        return res
    if cats.nunique() == 3:
        res["tercile_edges"] = [float(e) for e in edges]
        res["tercile_gross"] = [float((ok[cats == t]["err_norm"] > gross_m).mean()) for t in range(3)]
        res["tercile_med_err"] = [float(ok[cats == t]["err_norm"].median()) for t in range(3)]
    return res


def closeup_comparison(df: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    home = df[df["view"] == "multiview"].set_index(["layout_id", "k", "obj"])
    close = df[(df["view"] == "closeup") & (df["ik_ok"] == True)].set_index(["layout_id", "k", "obj"])  # noqa: E712
    idx = home.index.intersection(close.index)
    h, c = home.loc[idx], close.loc[idx]

    def block(h, c):
        gh = (h["failed"].astype(bool) | (h["err_norm"].fillna(np.inf) > gross_m)); gc = (c["failed"].astype(bool) | (c["err_norm"].fillna(np.inf) > gross_m))
        return {"n_pairs": int(len(h)), "gross_home": (float(gh.mean()) if len(h) else None), "gross_close": (float(gc.mean()) if len(c) else None),
                "med_home": (float(h["err_norm"].dropna().median()) if h["err_norm"].notna().any() else None),
                "med_close": (float(c["err_norm"].dropna().median()) if c["err_norm"].notna().any() else None),
                "T_look_median": (float(c["T_look"].dropna().median()) if c["T_look"].notna().any() else None)}
    out = block(h, c); out["by_obj"] = {}
    for obj in WORKING:
        sel = [i for i in idx if i[2] == obj]
        if sel:
            out["by_obj"][obj] = block(home.loc[sel], close.loc[sel])
    return out


def cross_object_correlation(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); ok = ok[ok["err_norm"] <= gross_m].copy()
    for ax in ("ex", "ey"):
        ok[ax] = ok[ax] - ok.groupby("obj")[ax].transform("mean")
    pairs, rx, ry, n = {}, [], [], 0
    px = ok.pivot_table(index=["layout_id", "k"], columns="obj", values="ex"); py = ok.pivot_table(index=["layout_id", "k"], columns="obj", values="ey")
    objs = [o for o in WORKING if o in px]
    for i in range(len(objs)):
        for j in range(i + 1, len(objs)):
            a, b = objs[i], objs[j]
            m = px[[a, b]].dropna()
            if len(m) >= 5:
                r1 = float(np.corrcoef(m[a], m[b])[0, 1]); m2 = py[[a, b]].dropna(); r2 = float(np.corrcoef(m2[a], m2[b])[0, 1])
                pairs[f"{a}~{b}"] = {"rx": r1, "ry": r2, "n": int(len(m))}; rx.append(r1); ry.append(r2); n = max(n, len(m))
    return {"rx": (float(np.mean(rx)) if rx else None), "ry": (float(np.mean(ry)) if ry else None), "n": int(n), "pairs": pairs}


def bias_r2(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M):
    ok = _ok(df_view); ng = ok[ok["err_norm"] <= gross_m]
    if len(ng) < 10:
        return None
    e = ng[["ex", "ey"]].to_numpy(float)
    ss_tot = float(((e - e.mean(axis=0)) ** 2).sum())
    resid = e - ng.groupby("obj")[["ex", "ey"]].transform("mean").to_numpy(float)
    return float(1.0 - (resid ** 2).sum() / ss_tot) if ss_tot > 0 else None


def u_equivalence(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); ng = ok[ok["err_norm"] <= gross_m]
    var = [0.5 * (g["ex"].var(ddof=1) + g["ey"].var(ddof=1)) for _, g in ng.groupby("obj") if len(g) > 1]
    frac = {}
    for obj, g in ok.groupby("obj"):
        half = 0.5 * SLACK.get(obj, 0.0)
        frac[obj] = float((np.maximum(g["ex"].abs(), g["ey"].abs()) > half).mean())
    return {"sigma_pooled": (float(np.sqrt(np.mean(var))) if var else None), "frac_exceeds_half_slack": frac}


def verdicts(summary: dict, aucs: dict, occl: dict, close: dict) -> dict:
    mv = {k.split("|", 1)[1]: v for k, v in summary.items() if k.startswith("multiview|")}
    pa = False
    for rec in mv.values():
        if rec.get("n_nongross", 0) >= 10 and rec.get("sigma_resid"):
            excl = (not (rec["bias_x_ci"][0] <= 0.0 <= rec["bias_x_ci"][1])) or (not (rec["bias_y_ci"][0] <= 0.0 <= rec["bias_y_ci"][1]))
            pa = pa or (excl and rec["bias_norm"] >= 0.5 * rec["sigma_resid"])
    n_ok = sum(r["n"] - r["n_failed"] for r in mv.values()); n_gross = sum((r["gross_rate"] or 0.0) * (r["n"] - r["n_failed"]) for r in mv.values())
    gross_mv = float(n_gross / n_ok) if n_ok else None
    pa2 = bool(gross_mv is not None and gross_mv >= 0.05 and any(v["auc"] is not None and v["auc"] >= 0.8 for v in aucs.values()))
    tg = occl.get("tercile_gross") or [None, None, None]
    pb = bool((occl.get("spearman") is not None and occl["spearman"] >= 0.3) or
              (tg[0] is not None and tg[2] is not None and tg[2] >= 0.05 and tg[2] >= 2.0 * tg[0]))
    pc = bool(close.get("n_pairs", 0) > 0 and close.get("T_look_median") is not None and close["T_look_median"] <= 4.0 and
              ((close["gross_home"] and close["gross_close"] <= 0.5 * close["gross_home"]) or
               (close["med_home"] and close["med_close"] is not None and close["med_close"] <= 0.7 * close["med_home"])))
    return {"P-a_bias": bool(pa), "P-a_self_diagnosis": pa2, "P-b_occlusion": pb, "P-c_lever": pc, "gross_rate_multiview": gross_mv}


def bias_json(summary: dict) -> dict:
    return {obj: [float(summary[f"multiview|{obj}"].get("bias_x", 0.0) or 0.0), float(summary[f"multiview|{obj}"].get("bias_y", 0.0) or 0.0)]
            for obj in WORKING if f"multiview|{obj}" in summary}


def paired_brier_diff(p_a, p_b, y, groups, n_boot: int = 500, seed: int = 0) -> dict:
    """Brier(a) - Brier(b) per call, parent bootstrap of the mean. Negative = a is better."""
    pa = np.asarray(p_a, float); pb = np.asarray(p_b, float); yy = np.asarray(y, float)
    d = (pa - yy) ** 2 - (pb - yy) ** 2
    m, lo, hi = cluster_bootstrap_mean(d, groups, n_boot, seed)
    return {"point": m, "ci": [lo, hi], "n": int(len(d))}


def paired_run_diff(plans_a: pd.DataFrame, plans_b: pd.DataFrame, lambdas, n_boot: int = 500, seed: int = 0) -> dict:
    """Mean over matched (layout, k, plan) of objective_b - objective_a with a parent bootstrap; objective = success - lam * sim_seconds."""
    key = ["layout_id", "k", "plan"]
    m = plans_a[key + ["parent_id", "success", "sim_seconds"]].merge(plans_b[key + ["success", "sim_seconds"]], on=key, suffixes=("_a", "_b"))
    out = {}
    for lam in lambdas:
        d = (m["success_b"].astype(float) - lam * m["sim_seconds_b"]) - (m["success_a"].astype(float) - lam * m["sim_seconds_a"])
        mean, lo, hi = cluster_bootstrap_mean(d, m["parent_id"], n_boot, seed)
        out[str(lam)] = {"point": mean, "ci": [lo, hi], "n": int(len(d))}
    return out


def render_markdown(rep: dict) -> str:
    L = [f"# Perception Stage A report ({rep['n_states']} states, {rep['n_rows']} rows)", ""]
    for view in rep["views"]:
        L += [f"## View: {view}", "", "| object | n | failed | gross | med err mm | p90 mm | bias x mm [CI] | bias y mm [CI] | along cam mm | sigma mm | z bias mm | yaw err med deg | s/est |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for obj in WORKING:
            r = rep["summary"].get(f"{view}|{obj}")
            if not r:
                continue
            f = lambda v, s=1000.0: "-" if v is None else f"{v*s:.1f}"
            ci = lambda k: "-" if r.get(k) is None else f"[{r[k][0]*1000:+.1f}, {r[k][1]*1000:+.1f}]"
            L.append(f"| {obj} | {r['n']} | {r['n_failed']} | {'-' if r['gross_rate'] is None else f'{r['gross_rate']:.3f}'} | {f(r.get('med_err'))} | {f(r.get('p90_err'))} | {f(r.get('bias_x'))} {ci('bias_x_ci')} | {f(r.get('bias_y'))} {ci('bias_y_ci')} | {f(r.get('bias_along_cam'))} | {f(r.get('sigma_resid'))} | {f(r.get('z_bias'))} | {'-' if r.get('yaw_err_med_deg') is None else f'{r['yaw_err_med_deg']:.1f}'} | {'-' if r.get('time_s') is None else f'{r['time_s']:.2f}'} |")
        L.append("")
    L += ["## Structure (multiview)", "", f"- self-signal AUC for gross errors: {rep['self_signal_auc']}", f"- occlusion (agentview): {rep['occlusion']}",
          f"- close-up vs home multiview (paired): {rep['closeup']}", f"- cross-object correlation of bias-removed errors: {rep['cross_object']}",
          f"- variance explained by a per-object constant bias: {rep['bias_r2']}", f"- U-equivalence: {rep['u_equivalence']}", "",
          "## Verdicts", ""] + [f"- {k}: {v}" for k, v in rep["verdicts"].items()]
    return "\n".join(L) + "\n"
```

- [x] **Step 4: Write the analysis script and the predeclaration**

```python
# pilot/scripts/analyze_perception.py
"""Stage A report: pilot/run.sh python pilot/scripts/analyze_perception.py --out outputs/pilot/perception_a"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.perception_stats import (load_samples, summarize, self_signal_auc, occlusion_relation, closeup_comparison, cross_object_correlation,
                                        bias_r2, u_equivalence, verdicts, bias_json, render_markdown)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--n-boot", type=int, default=1000); a = ap.parse_args()
    df = load_samples(os.path.join(a.out, "perception_samples.jsonl"))
    mv = df[df["view"] == "multiview"]
    S = summarize(df, n_boot=a.n_boot); aucs = self_signal_auc(mv); occ = occlusion_relation(mv); close = closeup_comparison(df)
    rep = {"n_states": int(df.groupby(["layout_id", "k"]).ngroups), "n_rows": int(len(df)), "views": sorted(df["view"].unique().tolist()), "summary": S,
           "self_signal_auc": aucs, "occlusion": occ, "occlusion_wrist": occlusion_relation(mv, key="wrist"), "closeup": close,
           "cross_object": cross_object_correlation(mv), "bias_r2": bias_r2(mv), "u_equivalence": u_equivalence(mv),
           "u_equivalence_by_view": {v: u_equivalence(df[df["view"] == v]) for v in df["view"].unique()}, "verdicts": verdicts(S, aucs, occ, close)}
    json.dump(rep, open(os.path.join(a.out, "perception_report.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    json.dump(bias_json(S), open(os.path.join(a.out, "bias.json"), "w"), indent=1)
    md = render_markdown(rep); open(os.path.join(a.out, "perception_report.md"), "w").write(md); print(md)


if __name__ == "__main__":
    main()
```

`docs/capability-perception-predeclaration.md` (written before any Stage A data is analysed): title, date, the Stage A protocol (Section 5 of the spec in one paragraph), the verdict rules P-a, P-a', P-b, P-c verbatim from the spec, the Stage B verdict rules (U-a to U-d unchanged, P-d, P-e), the bias-correction definition (`p_corr` subtracts the per-object multiview non-gross mean error from Stage A), and the fallback and `perception_failed` rules.

- [x] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_perception_stats.py -q 2>&1 | tail -3`
Expected: `3 passed`

- [x] **Step 6: Record in the ledger**

`Task 6: complete (perception_stats.py, analyze_perception.py, predeclaration; tests: pilot/run.sh pytest tests/test_perception_stats.py -q -> 3 passed)`

---

### Task 7: Run Stage A and report

**Files:**
- Create: `outputs/pilot/perception_a/{perception_samples.jsonl, meta.json, frames/, perception_report.md, perception_report.json, bias.json}`

**Interfaces:**
- Consumes: Task 5 script, Task 6 analysis.
- Produces: `outputs/pilot/perception_a/bias.json` (Stage B `--bias-json`), the pooled sigma in `perception_report.json["u_equivalence"]["sigma_pooled"]` (Stage B `--sigma`).

- [x] **Step 1: Start the server and launch the sweep in the background**

Run: `pilot/serve_sam3.sh start && nohup pilot/run.sh python pilot/scripts/measure_perception.py --layouts-from outputs/pilot/transfer_v2 --out outputs/pilot/perception_a > outputs/pilot/perception_a.log 2>&1 &`
Expected: `up on 8114`; the log shows one line per state, about 8 s each (about 45 min for 336 states).

- [x] **Step 2: Check completion**

Run: `tail -2 outputs/pilot/perception_a.log && wc -l outputs/pilot/perception_a/perception_samples.jsonl && grep -c '"invalid": true' outputs/pilot/perception_a/perception_samples.jsonl`
Expected: `done`, `5040` rows (336 x 15) minus 14 per invalid state, invalid count 0 (the 336 states settled in the runs).

- [x] **Step 3: Analyse**

Run: `pilot/run.sh python pilot/scripts/analyze_perception.py --out outputs/pilot/perception_a 2>&1 | tail -40 && cat outputs/pilot/perception_a/bias.json`
Expected: the markdown report with five view tables, structure lines and four verdicts; `bias.json` with three objects.

- [x] **Step 4: Record in the ledger**

`Task 7: complete (Stage A run: N states, verdicts P-a/P-a'/P-b/P-c = ..., sigma_pooled = ... mm, bias = ...)` with the actual values.

---

### Task 8: Stage B analysis extensions

**Files:**
- Modify: `pilot/cap_pilot/methods.py` (add `percep_of`), `pilot/scripts/analyze_uncertainty.py`
- Create: `pilot/scripts/compare_runs.py`
- Test: `pilot/tests/test_methods.py` (append)

**Interfaces:**
- Consumes: `Run.feature_index()`, `call_type_of`, `BinnedTable`, `perception_stats.paired_brier_diff`, `perception_stats.paired_run_diff`, `cluster_bootstrap_mean`.
- Produces: `methods.percep_of(fidx, layout_id, k, plan, call_index) -> dict`; `methods.quantile_edges(values, qs=(1/3, 2/3)) -> list`; `analyze_uncertainty.py --sigma METRES` (used when `executor.sigma_xy == 0`), report keys `perception_failed`, `calibration_variants` ({constant, ms, s_only, s_signals} Brier + `P-d`), decisions gain `calibrated_evaluator_p`, `bins_slack_by_obj`; `compare_runs.py --a DIR --b DIR --out FILE` writing `{by_lambda, success_diff, P-e, by_plan, by_band}`.

- [x] **Step 1: Write the failing tests**

```python
# append to pilot/tests/test_methods.py
def test_percep_of_picks_the_feature_row_of_the_call_and_quantile_edges():
    from cap_pilot.methods import percep_of, quantile_edges
    fidx = {("L", 0, "initial_direct", "direct"): {"phi_percep": {"p_extent_ratio": 1.1}},
            ("L", 0, "initial_prep", "prep_o1"): {"phi_percep": {"p_extent_ratio": 1.5}},
            ("L", 0, "actual_target", "prep_o1"): {"phi_percep": {"p_extent_ratio": 2.5}},
            ("L", 0, "nominal_target", "prep_o1"): {"phi_percep": {"p_extent_ratio": 1.1}}}
    assert percep_of(fidx, "L", 0, "direct", 0) == {"p_extent_ratio": 1.1}
    assert percep_of(fidx, "L", 0, "prep_o1", 0) == {"p_extent_ratio": 1.5}
    assert percep_of(fidx, "L", 0, "prep_o1", 1) == {"p_extent_ratio": 2.5}
    assert percep_of(fidx, "L", 1, "prep_o1", 1) == {}
    assert quantile_edges([1, 2, 3, 4, 5, 6]) == [pytest.approx(2.6667, abs=1e-3), pytest.approx(4.3333, abs=1e-3)]
    assert quantile_edges([1.0, 1.0, 1.0]) == []
```

(`import pytest` at the top of `test_methods.py` if missing.)

- [x] **Step 2: Run the test to verify it fails**

Run: `pilot/run.sh pytest tests/test_methods.py -q -k percep 2>&1 | tail -3`
Expected: `ImportError: cannot import name 'percep_of'`

- [x] **Step 3: Implement `percep_of`, `quantile_edges`, and extend the analysis**

```python
# append to pilot/cap_pilot/methods.py
def percep_of(fidx: dict, layout_id, k, plan, call_index) -> dict:
    """The agent-visible perception self-signals of the estimate a call was planned on (same row choice as build_call_table)."""
    kind = "initial_direct" if plan == "direct" else ("initial_prep" if call_index == 0 else "actual_target")
    f = fidx.get((layout_id, k, kind, plan))
    return dict((f or {}).get("phi_percep") or {})


def quantile_edges(values, qs=(1 / 3, 2 / 3)) -> list:
    v = np.asarray(list(values), float)
    if len(v) == 0:
        return []
    edges = sorted({float(np.quantile(v, q)) for q in qs})
    return [e for e in edges if v.min() < e < v.max()]
```

`analyze_uncertainty.py` changes (each a few lines):

1. Arguments: `ap.add_argument("--sigma", type=float, default=None, help="metres; normaliser for the bins when the run has no sigma_xy (regime P)")`; after `sigma = float(run.executor.get("sigma_xy", 0.0))` add `if sigma == 0.0 and a.sigma: sigma = float(a.sigma)` then `sig = max(sigma, 0.001)`.
2. Per-call rows: `fidx = run.feature_index()` before the loop; each row gains `**{s: float(v) for s, v in percep_of(fidx, c["layout_id"], c["k"], c["plan"], c["call_index"]).items()}`; after building `T`, for `s in ("p_extent_ratio", "p_score_agent", "p_score_wrist", "p_score_gap", "p_n_points", "p_merge_mode")`: `if s not in T: T[s] = np.nan`.
3. Perception failures: `pf = [p for p in _read_all(out, "plans.jsonl") if p.get("perception_failed")]` (import `_read_all` from `cap_pilot.methods`), stored as `res["perception_failed"] = {"n_plan_rows": len(pf), "by_object": Counter(o for p in pf for o in p.get("failed_objects", []))}`.
4. Per-object raw-slack table: `law["bins_slack_by_obj"] = {obj: bin_table_of(g, "slack", [0.006, 0.010, 0.015, 0.020]) for obj, g in pos.groupby("obj")}` where `bin_table_of(frame, col, edges)` is `bin_table` generalised to take the frame (refactor `bin_table` into `bin_table_of(frame, col, edges)` and keep `bin_table = lambda col, edges: bin_table_of(pos, col, edges)`).
5. Calibration variants, after the existing `table`: compute `ex_edges = quantile_edges(tr["p_extent_ratio"].dropna())`, `sc_edges = quantile_edges(tr["p_score_agent"].dropna())`; `EDGES_P = {"s": EDGES["s"], "x": ex_edges, "sc": sc_edges}`; `keyp = lambda r: {"s": r.s_sig, "x": (0.0 if np.isnan(r.p_extent_ratio) else r.p_extent_ratio), "sc": (0.0 if np.isnan(r.p_score_agent) else r.p_score_agent)}`; `table_p = BinnedTable.fit(EDGES_P, [keyp(r) for r in tr.itertuples()], tr["success"].tolist())`; `table_s = BinnedTable.fit({"s": EDGES["s"]}, [{"s": r.s_sig} for r in tr.itertuples()], tr["success"].tolist())`; predictions on `te` for each; `cal["variants"] = {"constant": brier(np.ones(len(te)), te["success"]), "ms": brier(p_te, ...), "s_only": ..., "s_signals": ...}`; `cal["P-d"] = paired_brier_diff(p_sig, p_te, te["success"], te["parent_id"])` with `cal["P-d"]["holds"] = bool(cal["P-d"]["ci"][1] < 0)`; `cal["edges_p"] = EDGES_P`.
6. Decisions: add `sc_calp` alongside `sc_cal`, using `table_p.predict(keyp(row), fallback="global")[0]` for the direct call and the prep call, and for the nominal target `{"s": fn["slack"] / sig, "x": <est0 T signals>, "sc": ...}` taken from `fidx[(lid, kk, "nominal_target", plan)]["phi_percep"]` (default 0.0 when missing); `dec["calibrated_evaluator_p"] = decision_block("calibrated_evaluator_p", sc_calp, plans_test, compute_s=None)` and the paired loop also compares `calibrated_evaluator_p - calibrated_evaluator` and `calibrated_evaluator_p - planner_rollout` (extend the `for other in (...)` loop into a list of (name_a, name_b) pairs: `[("calibrated_evaluator", o) for o in ("planner_rollout", "C_cheap", "direct_only")] + [("calibrated_evaluator_p", "calibrated_evaluator"), ("calibrated_evaluator_p", "planner_rollout")]`).
7. Markdown: after the calibration line add `f"- variants (Brier on test positive-verdict calls): {cal['variants']}; P-d (s+signals minus m,s) {cal['P-d']}"`, `f"- perception failures: {res['perception_failed']}"`, and a "slack by object" table from `law['bins_slack_by_obj']`. The title becomes `Regime U/P report`.

`compare_runs.py`:

```python
# pilot/scripts/compare_runs.py
"""P-e: paired comparison of two runs on the same (layout, k, plan) evaluations. pilot/run.sh python pilot/scripts/compare_runs.py --a outputs/pilot/p_raw --b outputs/pilot/p_corr --out outputs/pilot/p_corr/compare_raw.json"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd  # noqa: E402
from cap_pilot.methods import load_run, LAMBDAS  # noqa: E402
from cap_pilot.perception_stats import paired_run_diff  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--a", required=True); ap.add_argument("--b", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--splits", default=None); a = ap.parse_args()
    A, B = load_run(a.a), load_run(a.b)
    pa, pb = A.plans, B.plans
    if a.splits:
        test = json.load(open(a.splits))["test"]; pa = pa[pa["parent_id"].isin(test)]; pb = pb[pb["parent_id"].isin(test)]
    res = {"a": a.a, "b": a.b, "by_lambda": paired_run_diff(pa, pb, LAMBDAS), "success_a": float(pa["success"].mean()), "success_b": float(pb["success"].mean()),
           "by_plan": {pl: paired_run_diff(pa[pa["plan"] == pl], pb[pb["plan"] == pl], (0.0,))["0.0"] for pl in sorted(pa["plan"].unique())},
           "by_band": {bd: paired_run_diff(pa[pa["band"] == bd], pb[pb["band"] == bd], (0.0,))["0.0"] for bd in sorted(pa["band"].dropna().unique())}}
    d0 = res["by_lambda"]["0.0"]; res["P-e"] = bool(d0["point"] is not None and d0["ci"][0] > 0.0)
    json.dump(res, open(a.out, "w"), indent=1); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
```

- [x] **Step 4: Run the tests and a regression of the analysis on the U10 run**

Run: `pilot/run.sh pytest tests/test_methods.py tests/test_perception_stats.py -q 2>&1 | tail -3`
Expected: all pass

Run: `pilot/run.sh python pilot/scripts/analyze_uncertainty.py --out outputs/pilot/u10 2>&1 | grep -E "variants|perception failures|calibrated_evaluator_p \| 0.01" | head -5`
Expected: the variants line (signals absent in U10 so `s_signals` equals `s_only` up to binning), `perception failures: {'n_plan_rows': 0, ...}`, and a `calibrated_evaluator_p` decision row; the U10 numbers of the existing report unchanged (`R agreement 0.899`).

- [x] **Step 5: Record in the ledger**

`Task 8: complete (percep_of/quantile_edges, analyze_uncertainty --sigma + variants + P-d + calibrated_evaluator_p, compare_runs.py; tests: pilot/run.sh pytest tests -q -> N passed; U10 regression unchanged)`

---

### Task 9: Run Stage B (p_raw, p_corr) and analyse

**Files:**
- Create: `outputs/pilot/p_raw/`, `outputs/pilot/p_corr/` (+ `uncertainty_report.*`, `compare_raw.json`)

**Interfaces:**
- Consumes: Task 4 flags, Task 7 `bias.json` and `sigma_pooled`, Task 8 analysis.
- Produces: the Stage B artefacts for the results document.

- [x] **Step 1: Launch `p_raw`**

Run: `pilot/serve_sam3.sh start && nohup pilot/run.sh python pilot/scripts/run_transfer.py --out outputs/pilot/p_raw --layouts-from outputs/pilot/transfer_v2 --executor-json outputs/pilot/dev_gate_v2/executor.json --perception sam3 --perception-view multiview --workers 3 --video-every 4 --video-fraction 0.03 > outputs/pilot/p_raw.log 2>&1 &`
Expected: three worker logs under `outputs/pilot/p_raw/workers/w*/log.txt` advancing at roughly 25 to 40 s per (layout, k); about 2 h total.

- [x] **Step 2: Check `p_raw`, then launch `p_corr`**

Run: `tail -3 outputs/pilot/p_raw.log; grep -c . outputs/pilot/p_raw/plans.jsonl; grep -l Traceback outputs/pilot/p_raw/workers/w*/log.txt`
Expected: `worker exit codes [0, 0, 0]`, `merged into ...`, `1008` plan rows (some may be `perception_failed`), no tracebacks.

Run: `nohup pilot/run.sh python pilot/scripts/run_transfer.py --out outputs/pilot/p_corr --layouts-from outputs/pilot/transfer_v2 --executor-json outputs/pilot/dev_gate_v2/executor.json --perception sam3 --perception-view multiview --bias-json outputs/pilot/perception_a/bias.json --workers 3 --video-every 4 --video-fraction 0.03 > outputs/pilot/p_corr.log 2>&1 &`
Expected: as above, about 2 h.

- [x] **Step 3: Analyse both runs and compare**

Run (with `SIG` = `sigma_pooled` from `outputs/pilot/perception_a/perception_report.json`): `for r in p_raw p_corr; do pilot/run.sh python pilot/scripts/analyze_uncertainty.py --out outputs/pilot/$r --sigma $SIG > outputs/pilot/$r/analyze.log 2>&1; tail -3 outputs/pilot/$r/analyze.log; done; pilot/run.sh python pilot/scripts/compare_runs.py --a outputs/pilot/p_raw --b outputs/pilot/p_corr --out outputs/pilot/p_corr/compare_raw.json | tail -5`
Expected: two `uncertainty_report.md` files, `compare_raw.json` with `P-e`.

- [x] **Step 4: Record in the ledger**

`Task 9: complete (p_raw N plans, R agreement ..., positive-verdict failure rate ...; p_corr ...; P-d ..., P-e ...)` with the actual values.

---

### Task 10: Results document, memory, final review

**Files:**
- Create: `docs/capability-perception-results.md`
- Modify: `docs/capability-transfer-pilot.md` (status line: regime P executed), `~/.claude/projects/-data-home-yanzezhang-Documents-RoboticAgent-Friday/memory/capability-pilot-harness.md`, `MEMORY.md`

- [x] **Step 1: Write the results document**

Sections: (1) what was run (Stage A states, views, Stage B runs, server, prompts, deviations from ASPIRE's code), (2) Stage A tables (per view x object) and the four verdicts with the numbers behind them, (3) the decomposition segmentation-vs-geometry (oracle masks vs SAM3 masks), (4) Stage B: the U-a to U-d table for `p_raw` and `p_corr`, the calibration variants and P-d, the paired `p_corr - p_raw` and P-e, (5) reading in plain language, (6) what this changes for the next step (look-again lever, more objects), (7) limitations (MuJoCo renders, prompts, no Molmo/GraspNet).

- [x] **Step 2: Update the memory files and the protocol status line**

Add to `capability-pilot-harness.md`: the perception regime's location (`outputs/pilot/perception_a`, `p_raw`, `p_corr`), how to start the server (`pilot/serve_sam3.sh start`), and the headline numbers; add a line to `MEMORY.md` only if a new file is created.

- [x] **Step 3: Full suites**

Run: `pilot/run.sh pytest tests -q 2>&1 | tail -2 && PILOT_SLOW=1 pilot/run.sh pytest tests -q 2>&1 | tail -2`
Expected: all pass (server-dependent tests pass while the server is up)

- [x] **Step 4: Final whole-branch review and ledger closure**

Dispatch the fresh-context reviewer (executing-plans skill), fix Critical/Important findings with RED-GREEN tests, ledger `Final:` lines, then `Task 10: complete`.
