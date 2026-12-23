"""What a step of the host reads again and again, read once (framework 0.59.2).

A step of the host is one process. Within it the same files are read many times over: a package of the library is
loaded and parsed for every function of it that is asked about, the registration for every case of the catalog, the
state of every earlier cycle for every run. Nothing of what is read changes what a reading returns; it only costs
the time of reading it again, and that time grew with every task of a campaign (0.59.1: the library's file was
parsed 26,790 times while one workspace of a Curator was written).

This module keeps what was read of a file or of a directory for the length of the process, and gives it again only
while the file stands as it stood when it was read. Nothing is kept between processes, and nothing is written.

**When a kept reading is given again.** A reading is kept under the *signature* of what was read: for a file its
type, device, inode, size, time of last change of its bytes and time of last change of its inode (``lstat``, and for
a link the same of what it leads to); for a directory the same of the directory itself and of every entry directly
below it, by name. Before a kept reading is given, the signature is taken again; a reading whose signature differs
is dropped and the file is read anew.

A signature alone cannot tell two writings of a file that fall into the same tick of the clock the file system
stamps its files with (a few milliseconds). So a signature is trusted only once it has been *confirmed*: the file
was read again at a moment when this process had seen the same signature for at least :data:`SETTLE_S`, by the
monotonic clock. A writing after that moment falls into a later tick and changes the signature; a writing before it
was read by the confirming reading. Until a signature is confirmed every call reads the file itself. The wall clock
is asked nothing, so a reading is the same whatever the time of day is set to.

``FRIDAY_READ_ONCE=0`` in the environment of a step makes every call read (the behaviour of 0.59.1).
``FRIDAY_READ_ONCE=check`` reads at every call as well and compares what was read with what is kept: a difference
raises :class:`Stale`. Both are for testing; neither changes what a step returns.
"""

from __future__ import annotations

import os
import stat
import time
from collections.abc import Callable, Hashable
from typing import Any

SETTLE_S = 0.25
"""How long a signature must have been seen before a reading confirms it: far longer than a tick of any clock a file system stamps its files with."""

_MODE = os.environ.get("FRIDAY_READ_ONCE", "")
OFF = _MODE == "0"
CHECK = _MODE == "check"


class Stale(RuntimeError):
    """A kept reading differs from what a new reading returns (only raised with ``FRIDAY_READ_ONCE=check``)."""


def _numbers(told: os.stat_result) -> tuple[int, ...]:
    return (told.st_mode, told.st_dev, told.st_ino, told.st_size, told.st_mtime_ns, told.st_ctime_ns)


def _stat(path: str | os.PathLike[str]) -> tuple[Any, ...] | None:
    try:
        told = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    if not stat.S_ISLNK(told.st_mode):
        return _numbers(told)
    try:
        return (*_numbers(told), _numbers(os.stat(path)))      # a link: itself, and what it leads to
    except OSError:
        return (*_numbers(told), None)


def file_signature(path: str | os.PathLike[str]) -> tuple[Any, ...]:
    """What tells a file as it stands from the same file after a writing; ``None`` in the place of the numbers for a path that holds nothing."""
    return ("file", _stat(path))


def directory_signature(path: str | os.PathLike[str]) -> tuple[Any, ...]:
    """The signature of a directory and of every entry directly below it, by name (what an entry that is itself a directory holds is not part of it)."""
    try:
        names = sorted(os.listdir(path))
    except (FileNotFoundError, NotADirectoryError):
        return ("directory", None)
    return ("directory", _stat(path), tuple((name, _stat(os.path.join(path, name))) for name in names))


class Kept:
    """Readings kept by a key (a path, as a rule), each under the signature of what was read."""

    def __init__(self) -> None:
        self._kept: dict[Hashable, list[Any]] = {}      # key -> [signature, first seen (monotonic), confirmed, reading]
        self.read = 0
        self.given = 0

    def get(self, key: Hashable, signature: Callable[[], tuple[Any, ...]], read: Callable[[], Any], *, same: Callable[[Any, Any], bool] | None = None) -> Any:
        """The reading under ``key``: the kept one while its signature stands and is confirmed, a new one otherwise. What ``read`` raises is raised, and nothing is kept of it."""
        if OFF:
            return read()
        before = signature()
        now = time.monotonic()
        kept = self._kept.get(key)
        if kept is not None and kept[0] == before and kept[2]:
            if CHECK:
                again = read()
                if not (same(kept[3], again) if same is not None else kept[3] == again):
                    raise Stale(f"what is kept of {key!r} is not what a reading of it returns now")
            self.given += 1
            return kept[3]
        self.read += 1
        reading = read()
        if signature() != before:
            # It was written while it was read: nothing is kept of this reading.
            self._kept.pop(key, None)
            return reading
        if kept is not None and kept[0] == before:
            kept[3] = reading
            kept[2] = now - kept[1] >= SETTLE_S
        else:
            self._kept[key] = [before, now, False, reading]
        return reading

    def forget(self) -> None:
        self._kept.clear()
