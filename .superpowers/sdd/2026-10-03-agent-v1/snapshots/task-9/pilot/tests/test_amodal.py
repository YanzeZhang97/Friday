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
    # agent-visible keys only: the executor's truth_* diagnostics are stripped by the harness before the learner sees the log
    return {"steps": 60, "first_step": list(first), "face_xy": [None if f is None else list(f) for f in face], "u_xy": list(u),
            "gap_final": gap, "contact_at_start": list(start), "held_after_lift": True}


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


# ---------------------------------------------------------------------- corrector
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
    import cap_pilot.amodal as m
    src = open(m.__file__).read()
    assert "cap_pilot.scene" not in src and "cap_pilot.harness" not in src and "cap_pilot.primitive" not in src


def test_observation_rejects_contact_dicts_with_truth_keys():
    from cap_pilot.amodal import shape_features, observation_from_contact
    pts = box_cloud(0.0, 0.0, 0.031, 0.031, 0.076)
    f = shape_features(pts, (0.0, 0.0, 0.47), (0.6, 0.0, 0.96), "agentview", 0.4368)
    log = contact_log((3, 9), ((0.036, 0.0), (-0.026, 0.0)))
    assert observation_from_contact(log, (0.0, 0.0), pts, f) is not None
    log["truth_xy_at_close"] = [0.005, 0.0]
    with pytest.raises(ValueError):
        observation_from_contact(log, (0.0, 0.0), pts, f)


# ---------------------------------------------------------------------- cross-object sub-project
def test_observation_width_uses_the_grasp_height_band():
    from cap_pilot.amodal import shape_features, observation_from_contact
    # a bottle: 56 mm wide body up to 0.10 above the table, a 40 mm neck above it (points on the +x face and the top)
    table = 0.4368; pts = []
    for z in np.linspace(0, 0.10, 40):
        pts += [(0.028, y, table + z) for y in np.linspace(-0.028, 0.028, 20)]
    for z in np.linspace(0.10, 0.146, 20):
        pts += [(0.020, y, table + z) for y in np.linspace(-0.020, 0.020, 15)]
    pts += [(x, y, table + 0.146) for x in np.linspace(-0.02, 0.02, 15) for y in np.linspace(-0.02, 0.02, 15)]
    pts = np.array(pts)
    f = shape_features(pts, (0.0, 0.0, 0.5), (0.6, 0.0, 0.96), "agentview", table)
    log = {"steps": 60, "first_step": [3, 9], "face_xy": [[0.02, 0.0], [-0.02, 0.0]], "u_xy": [0.0, 1.0], "gap_final": 0.040, "contact_at_start": [False, False], "held_after_lift": True}
    obs_all = observation_from_contact(log, (0.0, 0.0), pts, f)
    obs_band = observation_from_contact(log, (0.0, 0.0), pts, f, z_band=(table + 0.125, table + 0.146))
    assert abs(obs_all.w_est_u - 0.056) < 0.004 and abs(obs_band.w_est_u - 0.040) < 0.004        # the neck width matches the 40 mm gap
    thin = observation_from_contact(log, (0.0, 0.0), pts, f, z_band=(table + 0.30, table + 0.31))     # no points in the band: whole cloud
    assert abs(thin.w_est_u - 0.056) < 0.004
    # a can: top disc (full diameter) plus the front arc; at the grasp height only the arc is visible (half the diameter along the view)
    r = 0.031; can = [(r * np.cos(a), r * np.sin(a), table + z) for a in np.linspace(-np.pi / 2, np.pi / 2, 25) for z in np.linspace(0, 0.076, 30)]
    can += [(x, y, table + 0.076) for x in np.linspace(-r, r, 25) for y in np.linspace(-r, r, 25) if x * x + y * y <= r * r]
    can = np.array(can); fc = shape_features(can, (0.0, 0.0, 0.47), (0.6, 0.0, 0.96), "agentview", table)
    log_can = dict(log, u_xy=[1.0, 0.0], gap_final=0.062, face_xy=[[0.031, 0.0], [-0.031, 0.0]])
    o = observation_from_contact(log_can, (0.0, 0.0), can, fc, z_band=(table + 0.036, table + 0.066))
    assert abs(o.w_est_u - 0.062) < 0.008 and o.w_est_u > 0.05                                        # whole-cloud width wins for the can (percentile clipping trims the disc)


def test_frozen_corrector_never_updates():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned"); c.observe(feat(), obs(-0.012))
    c2 = AmodalCorrector.load(c.state()); c2.frozen = True
    before = c2.state()
    r = c2.observe(feat(), obs(-0.030))
    b = AmodalCorrector("binned", "binary"); b.frozen = True; rb = b.reward(feat(), {"arm": 1}, True)
    assert r["reason"] == "frozen" and not r["used"] and rb["reason"] == "frozen" and not rb["used"]
    assert c2.state() == before and c2.coefficient(feat()) == c.coefficient(feat())
    assert AmodalCorrector.load(c2.state()).frozen is True and c2.describe()["frozen"] is True and not c.describe()["frozen"]


def test_observation_reports_both_widths():
    from cap_pilot.amodal import shape_features, observation_from_contact
    table = 0.4368; pts = []
    for z in np.linspace(0, 0.10, 40):
        pts += [(0.028, y, table + z) for y in np.linspace(-0.028, 0.028, 20)]
    for z in np.linspace(0.10, 0.146, 20):
        pts += [(0.020, y, table + z) for y in np.linspace(-0.020, 0.020, 15)]
    pts = np.array(pts)
    f = shape_features(pts, (0.0, 0.0, 0.5), (0.6, 0.0, 0.96), "agentview", table)
    log = {"steps": 60, "first_step": [3, 9], "face_xy": [[0.02, 0.0], [-0.02, 0.0]], "u_xy": [0.0, 1.0], "gap_final": 0.040, "contact_at_start": [False, False], "held_after_lift": True}
    o = observation_from_contact(log, (0.0, 0.0), pts, f, z_band=(table + 0.125, table + 0.146))
    assert abs(o.w_all_u - 0.056) < 0.004 and abs(o.w_band_u - 0.040) < 0.004 and o.w_est_u == o.w_band_u
    o2 = observation_from_contact(log, (0.0, 0.0), pts, f)
    assert o2.w_band_u is None and o2.w_est_u == o2.w_all_u
