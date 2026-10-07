"""Convex 2D helpers for footprints and finger/hand sweep rectangles (closing axis = local x)."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class SweepGeom:
    finger_len: float   # along the closing axis: opening + 2 * finger thickness
    finger_w: float     # across the closing axis
    hand_len: float     # hand body along the closing axis
    hand_w: float


def rect(cx: float, cy: float, hx: float, hy: float, yaw: float) -> np.ndarray:
    c, s = np.cos(yaw), np.sin(yaw)
    R = np.array([[c, -s], [s, c]])
    corners = np.array([[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]], dtype=float)
    return corners @ R.T + np.array([cx, cy])


def _edges(P: np.ndarray) -> np.ndarray:
    return np.roll(P, -1, axis=0) - P


def _seg_point_dist(p, a, b) -> float:
    ab = b - a
    t = np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-18), 0.0, 1.0)
    return float(np.linalg.norm(p - (a + t * ab)))


def polygon_distance(A: np.ndarray, B: np.ndarray) -> float:
    """Minimum distance between the boundaries of two convex polygons (0 if they touch or overlap)."""
    best = np.inf
    for P, Q in ((A, B), (B, A)):
        for p in P:
            for i in range(len(Q)):
                best = min(best, _seg_point_dist(p, Q[i], Q[(i + 1) % len(Q)]))
    return float(best)


def _overlap_depth(A: np.ndarray, B: np.ndarray) -> float | None:
    """Separating-axis test. None if separated, else the minimal translation depth (> 0)."""
    depth = np.inf
    for P in (A, B):
        for e in _edges(P):
            n = np.array([-e[1], e[0]])
            n /= np.linalg.norm(n)
            pa, pb = A @ n, B @ n
            gap = max(pa.min() - pb.max(), pb.min() - pa.max())
            if gap > 0:
                return None
            depth = min(depth, min(pa.max() - pb.min(), pb.max() - pa.min()))
    return float(depth)


def signed_distance(A: np.ndarray, B: np.ndarray) -> float:
    """Positive: boundary distance. Negative: minus the minimal translation depth of the overlap."""
    d = _overlap_depth(A, B)
    if d is None:
        return polygon_distance(A, B)
    return -d


def sweep_rects(tcp_xy: np.ndarray, yaw: float, g: SweepGeom) -> tuple[np.ndarray, np.ndarray]:
    finger = rect(tcp_xy[0], tcp_xy[1], g.finger_len / 2, g.finger_w / 2, yaw)
    hand = rect(tcp_xy[0], tcp_xy[1], g.hand_len / 2, g.hand_w / 2, yaw)
    return finger, hand
