"""The geometry of a set of points, as a feature tells it: frames, units and statistics.

Until framework 0.5.0 a feature candidate carried ``extents_xyz``: the sizes
of a PCA-oriented box along the box's own axes, in the order of decreasing
variance, under a name that reads as sizes along the x, y and z of the robot's
base frame, and without the orientation of the box. The shapes below are
synthetic and are rotated on purpose: a description of the points has to say
the same thing about the same shape wherever it points, and has to say
separately what its sizes along the frame's axes are.

All lengths are metres. All vectors are in the frame the points are given in.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from cap_harness.geometry import estimate_oriented_bounding_box

from friday_agent.geometry_stats import GEOMETRY_FIELDS, GEOMETRY_SCHEMA, describe_points

FRAME = "robot_base"
BOX = (0.20, 0.10, 0.04)  # a flat box: long side, short side, height
CENTRE = np.array([0.50, -0.10, 0.07])


def _rotation(axis: str, degrees: float) -> np.ndarray:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    if axis == "z":
        return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    if axis == "x":
        return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def _box_points(size=BOX, per_side: int = 9) -> np.ndarray:
    """A regular grid through a box centred at the origin, its sides along x, y, z; corners included."""
    axes = [np.linspace(-0.5 * length, 0.5 * length, per_side) for length in size]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    return grid


def _cylinder_points(radius: float = 0.02, height: float = 0.15, around: int = 48, along: int = 31) -> np.ndarray:
    """The surface of a cylinder centred at the origin, its axis along z."""
    angles = np.linspace(0.0, 2.0 * math.pi, around, endpoint=False)
    heights = np.linspace(-0.5 * height, 0.5 * height, along)
    return np.array([[radius * math.cos(a), radius * math.sin(a), h] for h in heights for a in angles])


def _placed(points: np.ndarray, rotation: np.ndarray, centre: np.ndarray = CENTRE) -> np.ndarray:
    return points @ rotation.T + centre


def _described(points: np.ndarray) -> dict:
    return describe_points(points, FRAME, estimate_obb=estimate_oriented_bounding_box)


def _parallel(a, b) -> float:
    return abs(float(np.dot(np.asarray(a), np.asarray(b))))


# ------------------------------------------------------------------- what is told, and in which form
def test_every_field_is_told_with_its_frame_and_plain_numbers():
    told = _described(_placed(_box_points(), np.eye(3)))
    assert set(told) == set(GEOMETRY_FIELDS) and GEOMETRY_SCHEMA == 2
    assert told["frame"] == FRAME and told["point_count"] == 9**3
    for name in GEOMETRY_FIELDS:
        if name.endswith("_xyz_m"):
            assert type(told[name]) is tuple and len(told[name]) == 3 and all(type(v) is float for v in told[name])
    assert len(told["obb_size_m"]) == 3 and len(told["obb_quaternion_wxyz"]) == 4
    assert len(told["obb_axes_xyz"]) == 3 and all(len(axis) == 3 for axis in told["obb_axes_xyz"])


def test_an_axis_aligned_box_has_the_same_sizes_both_ways():
    told = _described(_placed(_box_points(), np.eye(3)))
    assert told["aabb_size_xyz_m"] == pytest.approx(BOX, abs=1e-9)
    assert told["obb_size_m"] == pytest.approx(BOX, abs=1e-9)
    assert told["centroid_xyz_m"] == pytest.approx(tuple(CENTRE), abs=1e-9)
    assert told["median_xyz_m"] == pytest.approx(tuple(CENTRE), abs=1e-9)
    assert told["obb_center_xyz_m"] == pytest.approx(tuple(CENTRE), abs=1e-9)
    assert told["aabb_min_xyz_m"] == pytest.approx(tuple(CENTRE - 0.5 * np.array(BOX)), abs=1e-9)
    assert told["aabb_max_xyz_m"] == pytest.approx(tuple(CENTRE + 0.5 * np.array(BOX)), abs=1e-9)


# ------------------------------------------------------- the same shape, turned about the vertical
@pytest.mark.parametrize("yaw", [30.0, 45.0, 60.0, 90.0, 135.0])
def test_a_turned_box_keeps_its_own_sizes_and_changes_its_sizes_along_the_frame(yaw):
    rotation = _rotation("z", yaw)
    told = _described(_placed(_box_points(), rotation))
    # The box's own sizes do not depend on where it points.
    assert told["obb_size_m"] == pytest.approx(BOX, abs=1e-9)
    # Its sizes along the frame's x, y and z are those of the turned box.
    c, s = abs(math.cos(math.radians(yaw))), abs(math.sin(math.radians(yaw)))
    along_frame = (c * BOX[0] + s * BOX[1], s * BOX[0] + c * BOX[1], BOX[2])
    assert told["aabb_size_xyz_m"] == pytest.approx(along_frame, abs=1e-9)
    # The orientation that is told is the box's: its first axis is the long side, its last the height.
    assert _parallel(told["obb_axes_xyz"][0], rotation[:, 0]) == pytest.approx(1.0, abs=1e-9)
    assert _parallel(told["obb_axes_xyz"][1], rotation[:, 1]) == pytest.approx(1.0, abs=1e-9)
    assert _parallel(told["obb_axes_xyz"][2], (0.0, 0.0, 1.0)) == pytest.approx(1.0, abs=1e-9)


def test_the_oriented_sizes_are_not_sizes_along_the_frame():
    """The reading the old name invited: a box turned by 90 degrees is 0.10 long in x, and its first oriented size is 0.20."""
    told = _described(_placed(_box_points(), _rotation("z", 90.0)))
    assert told["obb_size_m"][0] == pytest.approx(0.20, abs=1e-9)
    assert told["aabb_size_xyz_m"][0] == pytest.approx(0.10, abs=1e-9)
    assert told["aabb_size_xyz_m"][1] == pytest.approx(0.20, abs=1e-9)


# ------------------------------------------------------------------------------ a tall thing
def test_the_height_of_an_upright_cylinder_is_its_first_oriented_size_and_its_third_size_along_the_frame():
    told = _described(_placed(_cylinder_points(), np.eye(3)))
    assert told["aabb_size_xyz_m"] == pytest.approx((0.04, 0.04, 0.15), abs=1e-3)
    # Ordered by spread: the long direction comes first, whatever it is in the frame.
    assert told["obb_size_m"][0] == pytest.approx(0.15, abs=1e-9)
    assert _parallel(told["obb_axes_xyz"][0], (0.0, 0.0, 1.0)) == pytest.approx(1.0, abs=1e-9)
    assert max(told["obb_size_m"][1:]) == pytest.approx(0.04, abs=2e-3)


@pytest.mark.parametrize("tilt", [0.0, 20.0, 45.0, 70.0, 90.0])
def test_a_tilted_cylinder_tells_its_tilt_by_its_axis_and_its_height_by_the_frame(tilt):
    rotation = _rotation("x", tilt)
    told = _described(_placed(_cylinder_points(), rotation))
    assert told["obb_size_m"][0] == pytest.approx(0.15, abs=1e-9)
    long_axis = told["obb_axes_xyz"][0]
    angle_from_vertical = math.degrees(math.acos(min(1.0, abs(long_axis[2]))))
    assert angle_from_vertical == pytest.approx(tilt, abs=1e-6)
    # The vertical size of the points: the projection of the cylinder on z.
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    assert told["aabb_size_xyz_m"][2] == pytest.approx(0.15 * c + 0.04 * s, abs=2e-3)


# ------------------------------------------------------------------------ the orientation itself
@pytest.mark.parametrize("seed", range(6))
def test_the_axes_and_the_quaternion_are_one_right_handed_orientation(seed):
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    rotation = q if np.linalg.det(q) > 0 else -q
    points = _placed(_box_points(), rotation)
    told = _described(points)
    axes = np.array(told["obb_axes_xyz"]).T  # columns are the axes
    assert axes.T @ axes == pytest.approx(np.eye(3), abs=1e-9)
    assert np.linalg.det(axes) == pytest.approx(1.0, abs=1e-9)
    w, x, y, z = told["obb_quaternion_wxyz"]
    from_quaternion = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    assert from_quaternion == pytest.approx(axes, abs=1e-9)
    assert told["obb_size_m"] == pytest.approx(BOX, abs=1e-9)
    # The box that is told holds every point: no point lies outside it along any of its axes.
    local = (points - np.array(told["obb_center_xyz_m"])) @ axes
    assert np.all(np.abs(local) <= 0.5 * np.array(told["obb_size_m"]) + 1e-9)


def test_moving_the_points_moves_the_positions_and_no_size():
    points = _placed(_box_points(), _rotation("z", 30.0))
    shift = np.array([-0.3, 0.25, 0.4])
    here, there = _described(points), _described(points + shift)
    for name in ("centroid_xyz_m", "median_xyz_m", "aabb_min_xyz_m", "aabb_max_xyz_m", "p05_xyz_m", "p95_xyz_m", "obb_center_xyz_m"):
        assert np.array(there[name]) - np.array(here[name]) == pytest.approx(shift, abs=1e-9)
    for name in ("aabb_size_xyz_m", "p05_p95_size_xyz_m", "obb_size_m"):
        assert there[name] == pytest.approx(here[name], abs=1e-9)


# -------------------------------------------------------------------- statistics over the points
def test_the_percentile_sizes_are_what_they_say_and_stand_against_a_few_far_points():
    rng = np.random.default_rng(7)
    inside = rng.uniform(-0.5, 0.5, size=(20_000, 3)) * np.array(BOX)
    clean = _described(_placed(inside, np.eye(3)))
    # For points spread evenly through a box, 5 % lie below and 5 % above along each axis.
    assert clean["p05_p95_size_xyz_m"] == pytest.approx(tuple(0.9 * np.array(BOX)), rel=0.03)
    assert np.array(clean["p05_xyz_m"]) + np.array(clean["p95_xyz_m"]) == pytest.approx(2.0 * CENTRE, abs=3e-3)
    # Two points in a hundred far behind the thing, as depth at the edge of a mask gives them.
    far = rng.uniform(-0.01, 0.01, size=(400, 3)) + np.array([-1.5, 0.0, -0.4])
    mixed = _described(np.vstack([_placed(inside, np.eye(3)), far + CENTRE]))
    assert mixed["aabb_size_xyz_m"][0] > 1.5  # every point counts in the box
    assert mixed["obb_size_m"][0] > 1.5  # and in the oriented box
    assert mixed["p05_p95_size_xyz_m"] == pytest.approx(clean["p05_p95_size_xyz_m"], rel=0.05)
    assert mixed["median_xyz_m"] == pytest.approx(clean["median_xyz_m"], abs=3e-3)
    assert abs(mixed["centroid_xyz_m"][0] - clean["centroid_xyz_m"][0]) > 0.02  # the mean is pulled


def test_the_centroid_is_the_mean_and_the_median_is_per_axis():
    points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 2.0, 0.0], [1.0, 2.0, 4.0], [7.0, 2.0, 4.0]])
    told = _described(points)
    assert told["centroid_xyz_m"] == pytest.approx((2.0, 1.2, 1.6))
    assert told["median_xyz_m"] == pytest.approx((1.0, 2.0, 0.0))
    assert told["aabb_min_xyz_m"] == (0.0, 0.0, 0.0) and told["aabb_max_xyz_m"] == (7.0, 2.0, 4.0)


# ----------------------------------------------------------------------------- where it cannot be told
def test_points_without_a_volume_have_their_frame_statistics_and_no_oriented_box():
    flat = _box_points((0.2, 0.1, 0.0), per_side=5)  # every point in one plane
    told = _described(_placed(flat, np.eye(3)))
    assert told["aabb_size_xyz_m"] == pytest.approx((0.2, 0.1, 0.0), abs=1e-12)
    assert told["obb_size_m"] is None and told["obb_axes_xyz"] is None and told["obb_center_xyz_m"] is None
    assert told["obb_quaternion_wxyz"] is None and told["obb_error"] == "ValueError"
    three = _described(np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0], [0.0, 0.1, 0.1]]))
    assert three["point_count"] == 3 and three["obb_size_m"] is None and three["centroid_xyz_m"] is not None


def test_a_healthy_description_has_no_error_entry():
    assert _described(_placed(_box_points(), np.eye(3)))["obb_error"] is None


@pytest.mark.parametrize(
    "points",
    [np.zeros((0, 3)), np.zeros((4, 2)), np.array([[0.0, 0.0, float("nan")], [0.0, 1.0, 0.0]]), np.zeros(3)],
)
def test_what_is_not_a_set_of_finite_points_is_refused(points):
    with pytest.raises(ValueError):
        _described(points)


def test_the_frame_is_named():
    with pytest.raises(ValueError):
        describe_points(_box_points(), "", estimate_obb=estimate_oriented_bounding_box)
