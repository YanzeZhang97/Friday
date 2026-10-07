import numpy as np, pytest
from cap_pilot.geometry2d import rect, signed_distance, sweep_rects, SweepGeom

def test_disjoint_rects_positive_distance():
    a = rect(0, 0, 1, 1, 0.0); b = rect(3, 0, 1, 1, 0.0)
    assert signed_distance(a, b) == pytest.approx(1.0, abs=1e-9)

def test_overlapping_rects_negative_depth():
    a = rect(0, 0, 1, 1, 0.0); b = rect(1.5, 0, 1, 1, 0.0)
    assert signed_distance(a, b) == pytest.approx(-0.5, abs=1e-9)

def test_rotated_rect_distance_corner():
    a = rect(0, 0, 1, 1, 0.0); b = rect(2 + np.sqrt(2), 0, 1, 1, np.pi / 4)  # corner points at a's edge
    assert signed_distance(a, b) == pytest.approx(1.0, abs=1e-6)

def test_symmetry():
    a = rect(0.1, 0.2, 0.03, 0.04, 0.3); b = rect(0.2, 0.15, 0.031, 0.031, -0.7)
    assert signed_distance(a, b) == pytest.approx(signed_distance(b, a), abs=1e-9)

def test_sweep_rects_orientation():
    g = SweepGeom(finger_len=0.128, finger_w=0.03, hand_len=0.21, hand_w=0.07)
    f, h = sweep_rects(np.array([0.0, 0.0]), 0.0, g)
    assert f[:, 0].max() == pytest.approx(0.064) and f[:, 1].max() == pytest.approx(0.015)
    f2, _ = sweep_rects(np.array([0.0, 0.0]), np.pi / 2, g)
    assert f2[:, 1].max() == pytest.approx(0.064)
