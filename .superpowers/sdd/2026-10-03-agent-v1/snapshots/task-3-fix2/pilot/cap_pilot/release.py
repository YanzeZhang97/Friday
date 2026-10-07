"""Pure helpers of the executor's release stage (M-v4): the touch-guided side step and the resting check for table regions."""
from __future__ import annotations
import numpy as np


def sidestep(touching, u_pad, step: float):
    """Hand displacement (xy) that moves the touching pad away from the object it still presses on after opening: +u for pad 1
    (the +u side), -u for pad 2; None when no pad touches. When both touch (an object wider than the opening), pad 1 is chosen."""
    if not any(touching):
        return None
    u = np.asarray(u_pad, float)
    return (1.0 if touching[0] else -1.0) * float(step) * u


def resting_on_table(z_centre: float, table_top: float, height: float, tol: float = 0.015) -> bool:
    """The object's centre is at most `tol` above where it sits when its bottom rests on the table (an object still hanging on a
    pad is higher)."""
    return bool(z_centre <= table_top + height / 2.0 + tol)
