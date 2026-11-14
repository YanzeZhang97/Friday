"""The geometry of a set of 3D points, told with its frame, its units and what each number is.

Framework 0.5.0 and earlier told a feature candidate by ``center_xyz`` and
``extents_xyz``. Both came from upstream's PCA-oriented bounding box
(``cap_harness.geometry.estimate_oriented_bounding_box``): the centre of that
box, and its sizes *along the box's own axes in the order of decreasing
variance*. The name and the documentation ("metres, in ``frame``") read as
sizes along the x, y and z of the robot's base frame, and the orientation of
the box was not told, so the three numbers could not be read correctly at
all. This module is the correction (framework register: "geometry of a
candidate"). It is generic: it knows no object, no task and no threshold.

A description holds, for the points ``P`` (N rows of x, y, z) in ``frame``:

==========================  =======================================================================
``frame``                   the frame every vector below is expressed in
``point_count``             N
``centroid_xyz_m``          the mean of the points
``median_xyz_m``            the median of the points along each axis of the frame, axis by axis
``aabb_min_xyz_m``          the smallest x, the smallest y, the smallest z over all points
``aabb_max_xyz_m``          the largest x, y, z over all points
``aabb_size_xyz_m``         ``aabb_max - aabb_min``: the size of the points along the frame's x, y, z
``p05_xyz_m``, ``p95_xyz_m``  the 5th and the 95th percentile of the points along each axis of the frame
``p05_p95_size_xyz_m``      ``p95 - p05``: the size along each axis of the frame that leaves out the
                            lowest and the highest twentieth of the points
``obb_center_xyz_m``        the centre of the oriented box (not the mean of the points)
``obb_size_m``              the three side lengths of the oriented box along its *own* axes 0, 1, 2
``obb_axes_xyz``            the three axes of the oriented box as unit vectors in the frame:
                            ``obb_axes_xyz[i]`` is the direction of side ``obb_size_m[i]``
``obb_quaternion_wxyz``     the same orientation as a quaternion (w, x, y, z): the rotation whose
                            matrix has the three axes as its columns
``obb_error``               None, or the type of the exception that left the oriented box untold
==========================  =======================================================================

All lengths are metres. The oriented box is upstream's: the axes are the
principal axes of the points, **ordered by decreasing variance of the points
along them** (axis 0 is the direction in which the points are spread most,
wherever it points in the frame), right-handed, each with its largest
component positive; the box is the smallest box with these axes that holds
every point. It needs four points that span a volume.

Every point counts in the mean, in both boxes and in the oriented axes: a few
points that are not on the thing (depth read at the edge of a mask) lengthen
the boxes and pull the mean and can turn the axes. The median and the
percentiles are told so that a reader can see that.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
from cap_harness.contracts import PointCloud

GEOMETRY_SCHEMA = 2  # 1: ``center_xyz`` and ``extents_xyz`` of framework 0.5.0 and earlier
LOWER_PERCENTILE, UPPER_PERCENTILE = 5.0, 95.0
GEOMETRY_FIELDS = (
    "frame",
    "point_count",
    "centroid_xyz_m",
    "median_xyz_m",
    "aabb_min_xyz_m",
    "aabb_max_xyz_m",
    "aabb_size_xyz_m",
    "p05_xyz_m",
    "p95_xyz_m",
    "p05_p95_size_xyz_m",
    "obb_center_xyz_m",
    "obb_size_m",
    "obb_axes_xyz",
    "obb_quaternion_wxyz",
    "obb_error",
)
# What a candidate without points carries: every field, none of them a number.
NO_GEOMETRY: dict[str, Any] = {name: None for name in GEOMETRY_FIELDS} | {"point_count": 0}


def _floats(values: Any) -> tuple[float, ...]:
    return tuple(float(item) for item in np.asarray(values, dtype=np.float64).reshape(-1))


def describe_points(points: Any, frame: str, *, estimate_obb: Callable[[PointCloud], Any]) -> dict[str, Any]:
    """The description of ``points`` (N x 3, finite, metres, in ``frame``) defined at the top of this module.

    ``estimate_obb`` is the oriented-box estimator a program is given
    (``estimate_geometry``): the feature and the program see the same box.
    Where it raises -- fewer than four points, or points without a volume --
    the fields of the oriented box are None and ``obb_error`` names the
    exception; the statistics along the frame's axes do not depend on it.
    """
    if not isinstance(frame, str) or not frame:
        raise ValueError("the frame of the points is named")
    cloud = np.asarray(points, dtype=np.float64)
    if cloud.ndim != 2 or cloud.shape[1] != 3 or cloud.shape[0] == 0:
        raise ValueError("points are N rows of x, y, z with N of at least one")
    if not bool(np.all(np.isfinite(cloud))):
        raise ValueError("points are finite")
    lowest, highest = cloud.min(axis=0), cloud.max(axis=0)
    p05, p95 = np.percentile(cloud, [LOWER_PERCENTILE, UPPER_PERCENTILE], axis=0)
    told: dict[str, Any] = {
        "frame": frame,
        "point_count": int(cloud.shape[0]),
        "centroid_xyz_m": _floats(cloud.mean(axis=0)),
        "median_xyz_m": _floats(np.median(cloud, axis=0)),
        "aabb_min_xyz_m": _floats(lowest),
        "aabb_max_xyz_m": _floats(highest),
        "aabb_size_xyz_m": _floats(highest - lowest),
        "p05_xyz_m": _floats(p05),
        "p95_xyz_m": _floats(p95),
        "p05_p95_size_xyz_m": _floats(p95 - p05),
        "obb_center_xyz_m": None,
        "obb_size_m": None,
        "obb_axes_xyz": None,
        "obb_quaternion_wxyz": None,
        "obb_error": None,
    }
    try:
        box = estimate_obb(PointCloud(points=cloud, frame=frame))
        rotation = np.asarray(box.pose.as_matrix(), dtype=np.float64)[:3, :3]
        told.update(
            obb_center_xyz_m=_floats(box.pose.position),
            obb_size_m=_floats(box.extents),
            obb_axes_xyz=tuple(_floats(rotation[:, column]) for column in range(3)),
            obb_quaternion_wxyz=_floats(box.pose.quaternion_wxyz),
        )
    except Exception as error:  # noqa: BLE001 - the statistics along the frame's axes stand without the oriented box
        told["obb_error"] = type(error).__name__
    return told
