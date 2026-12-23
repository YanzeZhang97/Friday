"""Where a failed tool call failed, for the Host's record alone.

The wrapper of a role's tool tells the session one fixed sentence when the Host could not complete a call, and raises
it with its cause cut off: the error's own message may name what only the Host may read, and a trace made of what the
session is shown must not carry it either.  The Host's own record of the call therefore has to say where the error was
raised, or whoever reads the record sees the wrapper and not the place.  This is that line of the record.
"""
from __future__ import annotations

import traceback
from pathlib import Path

FRAMES = 8


def raised_at(error: BaseException) -> list[str]:
    """The frames ``error`` was raised through, the innermost last: file name, line and function, at most ``FRAMES``."""
    return [f"{Path(frame.filename).name}:{frame.lineno} {frame.name}" for frame in traceback.extract_tb(error.__traceback__)[-FRAMES:]]
