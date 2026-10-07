import os
import numpy as np
import pytest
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
        assert abs(np.percentile(pts[:, 2], 99) - (TABLE_TOP + h)) < 0.004, (cam, np.percentile(pts[:, 2], 99))   # 99th pct: a few visual-mesh pixels spike 6 cm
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


def test_fit_obb_returns_the_cleaned_points():
    from cap_pilot.perception import fit_obb
    g = np.linspace(-0.03, 0.03, 25)                       # 2.5 mm grid on a box top: dense enough for DBSCAN (eps 5 mm)
    pts = np.array([(x, y, 0.45) for x in g for y in g]) + np.array([0.1, 0.2, 0.0])
    obb = fit_obb(pts, np.random.default_rng(1))
    assert obb.points is not None and obb.points.shape[1] == 3 and 450 <= len(obb.points) <= 625 and obb.n_points == len(obb.points)


def test_estimate_from_masks_records_points_and_camera_positions():
    from cap_pilot.perception import PoseEstimator, CameraFrame, intrinsics, principal_camera
    K = intrinsics(45.0, 64, 48)
    frames = {}
    for cam, t in (("agentview", np.array([0.6, 0.0, 0.96])), ("robot0_eye_in_hand", np.array([0.05, 0.0, 0.78]))):
        depth = np.full((48, 64), 0.05, dtype=np.float32)          # 0.9 mm pixel spacing at 5 cm: dense enough for DBSCAN
        frames[cam] = CameraFrame(cam, np.zeros((48, 64, 3), np.uint8), depth, None, K, np.eye(3), t)
    masks = {cam: (np.ones((48, 64), bool), 0.5, 0.1, 0.0) for cam in frames}
    est = PoseEstimator(scene=None, client=None).estimate_from_masks(frames, "alphabet_soup_1", masks, "multiview")
    assert not est.failed and est.points is not None and len(est.points) >= 10
    assert set(est.cam_xyz) == set(frames) and np.allclose(est.cam_xyz["agentview"], [0.6, 0.0, 0.96])
    assert principal_camera(est) == "agentview"
    est.merge_mode = "wrist"; assert principal_camera(est) == "robot0_eye_in_hand"
    d = est.to_dict(); assert "points" not in d and d["cam_xyz"]["agentview"] == [0.6, 0.0, 0.96] and d["shape"] is None


def test_estimate_from_masks_without_grounder_call_has_empty_grounding():
    from cap_pilot.perception import PoseEstimator, CameraFrame, intrinsics

    class AllTrueSam3:
        def segment(self, rgb, prompt, cam=None):
            return [{"mask": np.ones(rgb.shape[:2], bool), "score": 0.5, "box": [0, 0, 1, 1], "label": prompt}]

    K = intrinsics(45.0, 64, 48)
    frames = {cam: CameraFrame(cam, np.zeros((48, 64, 3), np.uint8), np.full((48, 64), 0.05, np.float32), None, K, np.eye(3), t)
              for cam, t in (("agentview", np.array([0.6, 0.0, 0.96])), ("robot0_eye_in_hand", np.array([0.05, 0.0, 0.78])))}
    masks = {cam: (np.ones((48, 64), bool), 0.5, 0.1, 0.0) for cam in frames}
    pe = PoseEstimator(scene=None, client=AllTrueSam3(), prompts={"alphabet_soup_1": "alphabet soup"})
    grounded = pe.masks(frames, "alphabet_soup_1")                          # the grounder has just run: its record must not leak into other fits
    est = pe.estimate_from_masks(frames, "alphabet_soup_1", masks, "multiview")
    assert est.grounding == {} and est.to_dict()["grounding"] == {}
    est = pe.estimate_from_masks(frames, "alphabet_soup_1", grounded, "multiview")   # masks that came through the grounder carry their provenance
    assert set(est.grounding) == set(frames) and est.grounding["agentview"]["used"] == "text"
