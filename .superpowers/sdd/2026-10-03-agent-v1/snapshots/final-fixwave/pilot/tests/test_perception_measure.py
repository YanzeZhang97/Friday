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
        if r["view"] != "closeup":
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
    bad = _lay({"cream_cheese_1": (2.0, 2.0, 0.0), "alphabet_soup_1": (0.05, -0.12, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)})   # the box is placed off the table and falls
    rows = measure_state(s, kin, est, bad, 0, canonical)
    assert len(rows) == 1 and rows[0]["invalid"] is True and rows[0]["layout_id"] == "mA"
    s.close()


def test_occlusion_fraction_and_look_time_formulas():
    from cap_pilot.perception_measure import occluded_fraction, look_time
    assert occluded_fraction(50, 100) == 0.5 and occluded_fraction(0, 0) == 0.0 and occluded_fraction(120, 100) == 0.0
    assert abs(look_time(np.zeros(7), np.array([0.4, 0, 0, 0, 0, 0, 0])) - 1.0) < 1e-12      # 2 * 0.4 / 0.8
