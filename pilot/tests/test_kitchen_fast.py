"""Fast tests of the kitchen drawer package (no simulator): verdict rules, the mode estimator, hand orientations, zone geometry."""
import numpy as np


def test_verdicts():
    from cap_pilot.kitchen.judges import verdict_open, verdict_closed
    assert verdict_open(-0.155, -0.152) == "open"
    assert verdict_open(-0.08, -0.09) == "not_open"
    assert verdict_open(-0.155, -0.10) == "ambiguous"           # witnesses disagree
    assert verdict_open(-0.155, -0.145) == "ambiguous"          # W2 within the band of the threshold
    assert verdict_open(None, -0.155) == "ambiguous"
    assert verdict_closed(0.004, 0.003) == "closed"
    assert verdict_closed(-0.03, -0.04) == "not_closed"
    assert verdict_closed(0.004, -0.004) == "ambiguous"


def test_mode_offset_picks_the_panel_not_the_handle():
    from cap_pilot.kitchen.judges import mode_offset
    rng = np.random.default_rng(0)
    panel = rng.normal(0.153, 0.0005, 2000)       # the panel face at 15.3 cm
    bar = rng.normal(0.177, 0.0005, 200)          # the handle bar in front of it
    s, n = mode_offset(np.concatenate([panel, bar]), -0.012, 0.20)
    assert abs(s - 0.153) < 0.001 and n > 1500


def test_hand_quat_facing_is_orthonormal_and_oriented():
    from cap_pilot.kitchen.drawer import hand_quat_facing
    from cap_pilot.scene import quat_wxyz_to_rot
    q = hand_quat_facing(np.array([0.0, -1.0, 0.0]), np.array([0.0, 0.0, 1.0]))
    R = quat_wxyz_to_rot(q).as_matrix()
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-9) and np.isclose(np.linalg.det(R), 1.0)
    assert np.allclose(R[:, 2], [0.0, -1.0, 0.0]) and np.allclose(R[:, 1], [0.0, 0.0, 1.0])


def test_zone_geometry_and_sampler_without_simulator():
    from cap_pilot.kitchen.layouts_kitchen import Zones, box_rect, sample_parent, valid_poses
    from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B
    from cap_pilot.layouts import load_specs, footprint, DEFAULT_GRIPPER
    load_specs(KITCHEN_B)
    z = Zones("top", (-0.42, 0.18, -0.45, 0.20), (-0.15, 0.15, -0.23, -0.01), (-0.16, 0.16, -0.45, -0.19), box_rect((-0.127, 0.127, -0.22, -0.03)))
    assert z.in_s(footprint("alphabet_soup_1", (0.0, -0.10, 0.0))) and not z.in_s(footprint("alphabet_soup_1", (-0.30, 0.10, 0.0)))
    assert z.in_cab(footprint("alphabet_soup_1", (0.0, -0.30, 0.0)))
    assert z.sweep_clearance(footprint("alphabet_soup_1", (0.0, -0.10, 0.0))) < 0.0
    rng = np.random.default_rng(1)
    lay = sample_parent(rng, z, KITCHEN_B, DEFAULT_GRIPPER, "top", "blocked", hidden_p=1.0, cabinet_region_xy=(0.0, -0.31))
    assert lay is not None and lay.o1_in_sweep and lay.sweep_band == "blocked" and lay.hidden is not None and lay.hidden != lay.target
    assert valid_poses(lay.poses, z, allow_in_s=(lay.neighbors[0],), hidden=lay.hidden)
    lay2 = sample_parent(rng, z, KITCHEN_B, DEFAULT_GRIPPER, "top", None, hidden_p=0.0)
    assert lay2 is not None and not lay2.o1_in_sweep and lay2.hidden is None


def test_outer_mode_offset_picks_the_outermost_surface():
    """W2 v2: a big peak behind the closed face (the open tray's back wall), a plateau (the tray floor) and the panel's smaller peak far out:
    the global mode picks the wall, the outermost mode the panel; a thin scatter further out (< 30 points per bin) is ignored."""
    from cap_pilot.kitchen.judges import mode_offset, outer_mode_offset
    rng = np.random.default_rng(0)
    wall = rng.normal(-0.007, 0.0004, 12000); floor = rng.uniform(0.0, 0.12, 3000); panel = rng.normal(0.160, 0.0004, 2800); scatter = rng.uniform(0.17, 0.20, 200)
    s_vals = np.concatenate([wall, floor, panel, scatter])
    g, _ = mode_offset(s_vals, -0.012, 0.20)
    o, n = outer_mode_offset(s_vals, -0.012, 0.20)
    assert abs(g - (-0.007)) < 0.002 and abs(o - 0.160) < 0.002 and n > 1000
    assert outer_mode_offset(np.array([]), -0.012, 0.20) == (None, 0)
