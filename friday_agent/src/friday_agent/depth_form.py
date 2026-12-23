"""A recorded depth map stored as the integers it was computed from, and given back bit for bit (framework 1.0.1).

A depth map of a control step is written in double precision (3.3 MB, 0.7 to 2.9 MB compressed), and the two of a step are
three quarters of a record. It holds no more than the renderer's buffer: LIBERO's adapter computes
``metric = near / (1 - z (1 - near / far))`` from a buffer ``z`` in single precision whose values between 1/2 and 1 are whole
multiples of 2^-24. So ``k = (1 - z) 2^24`` is an integer below 2^23, and ``1 / metric`` is linear in it. A plane in the
scene is linear in ``1 / metric`` over the image, so ``k`` is close to the plane through its three neighbours, and the
difference from it is mostly 0 or 1. That difference, by byte planes, is what is stored; deflate makes 0.05 to 0.14 MB of it.

Nothing rests on this being so. :func:`encode` computes the map back from the integers and gives a stored form only when it
is the same in every bit; any other array is stored as before. ``near`` and ``far`` are not told: :func:`planes_of` finds
them from the first map (they are one number, the scene's extent, times two constants of the model), again accepted only
when the whole map comes back in every bit. The row keeps the type, the shape and the SHA-256 of the *map*, and
:func:`friday_agent.rows.load_array` checks all three of what it decodes, as of any array.
"""

from __future__ import annotations

import struct

import numpy as np

SUFFIX = ".z24"
"""Added to an array's key for the entry of its archive that holds the stored form instead of the map."""
_MAGIC = b"FDZ24\x01\x00\x00"
_HEAD = struct.Struct("<8sddII")
_UNIT = 2.0**-24
_MODEL_PLANES = ((float(np.float32(0.001)), 50.0),)  # robosuite's vis.map.znear and zfar as MuJoCo holds them, in units of the extent


def _integers(depth: np.ndarray, near: float, far: float) -> np.ndarray:
    return np.rint((1.0 - (1.0 - near / depth) / (1.0 - near / far)) / _UNIT)


def _metric(integers: np.ndarray, near: float, far: float) -> np.ndarray:
    buffer = (1.0 - integers * _UNIT).astype(np.float32).astype(np.float64)
    return near / (1.0 - buffer * (1.0 - near / far))


def _same(one: np.ndarray, other: np.ndarray) -> bool:
    return bool(np.array_equal(one.view(np.uint64), other.view(np.uint64)))


def takes(array: np.ndarray) -> bool:
    """Whether an array can be a depth map at all: double precision, two axes, positive and finite."""
    return array.dtype == np.float64 and array.ndim == 2 and array.size > 0 and bool(np.all(np.isfinite(array))) and bool(array.min() > 0.0)


def planes_of(depth: np.ndarray, *, neighbours: int = 4096) -> tuple[float, float] | None:
    """The near and far planes a map was computed with, or None when no pair gives the map back in every bit."""
    if not takes(depth):
        return None
    flat = np.ascontiguousarray(depth).ravel()
    some = flat[:: max(1, flat.size // 256)]
    steps = np.diff(np.unique(1.0 / flat))
    steps = steps[steps > 0.0]
    if steps.size < 16:
        return None
    for znear, zfar in _MODEL_PLANES:
        smallest = float(steps.min())
        near_smallest = steps[steps < 1.5 * smallest]  # one unit of the buffer; the others are two or more
        extent = (1.0 - znear / zfar) * _UNIT / float(np.median(near_smallest)) / znear
        for _ in range(8):  # the extent that makes the integers of the present one exact
            buffer = 1.0 - _integers(some, extent * znear, extent * zfar) * _UNIT
            better = float(np.median(some * (1.0 - buffer * (1.0 - znear / zfar)))) / znear
            if better == extent:
                break
            extent = better
        if not np.isfinite(extent) or extent <= 0.0:
            continue
        for step in sorted(range(-neighbours, neighbours + 1), key=abs):  # and the double itself, among its neighbours
            candidate = extent + step * float(np.spacing(extent))
            near, far = candidate * znear, candidate * zfar
            if _same(_metric(_integers(some, near, far), near, far), some) and _same(_metric(_integers(flat, near, far), near, far), flat):
                return near, far
    return None


def encode(depth: np.ndarray, planes: tuple[float, float]) -> np.ndarray | None:
    """The stored form of a map (bytes), or None when the map does not come back from it in every bit."""
    if not takes(depth):
        return None
    depth, (near, far) = np.ascontiguousarray(depth), planes
    integers = _integers(depth, near, far)
    if not _same(_metric(integers, near, far), depth):
        return None
    if float(integers.min()) < 0.0 or float(integers.max()) > 2.0**24:
        return None
    across = integers.astype(np.int32)
    across[:, 1:] -= across[:, :-1].copy()
    across[1:] -= across[:-1].copy()
    folded = ((across << 1) ^ (across >> 31)).astype("<u4")  # small differences of either sign are small numbers
    head = _HEAD.pack(_MAGIC, near, far, *depth.shape)
    return np.frombuffer(head + folded.view(np.uint8).reshape(-1, 4).T.tobytes(), dtype=np.uint8)


def decode(stored: np.ndarray) -> np.ndarray:
    """The map of a stored form. ``ValueError`` for anything that is not one."""
    data = np.ascontiguousarray(stored).tobytes()
    if stored.dtype != np.uint8 or len(data) < _HEAD.size:
        raise ValueError("not a stored depth map")
    magic, near, far, height, width = _HEAD.unpack_from(data)
    if magic != _MAGIC or len(data) != _HEAD.size + 4 * height * width:
        raise ValueError("not a stored depth map")
    folded = np.frombuffer(data, dtype=np.uint8, offset=_HEAD.size).reshape(4, -1).T.copy().view("<u4").reshape(height, width)
    integers = ((folded >> 1) ^ (0 - (folded & 1))).astype(np.int32)
    integers = np.cumsum(np.cumsum(integers, axis=0, dtype=np.int32), axis=1, dtype=np.int32)
    return _metric(integers.astype(np.float64), near, far)
