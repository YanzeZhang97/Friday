"""The arrays of queued rows, compressed before their row is written: the same files, sooner.

A control step's four camera arrays take about a quarter of a second of processor time to compress. The framework's writer
(:mod:`friday_agent.rows`) does them side by side, one row at a time, so that one depth map alone sets how fast a record can
be written; an episode behind :class:`friday_one.episodes.QueuedRecorder` then waits for room in the queue, and at its
end for the queue to drain: on a recorded campaign a noticeable share of a task's wall time. While a row is written the
arrays of the rows behind it can be compressed already: :class:`Ahead` does that with a few threads, in the order the rows
were handed over, and the writer takes what is ready.

What is on disk does not change. Each stream is made by the writer's own function (``rows._deflated``) of the very array
the row holds, the archive and the row are written by the writer in the writing thread, in order, as before, and an array
nobody compressed ahead is compressed as before (``tests/unit/test_one_ahead.py`` compares every byte). What is kept in
memory is bounded by :data:`KEPT` arrays; what is kept of a row is let go when the row is written, used or not. An error of
the compression is raised where the writer asks for the array, as its own threads raise theirs.
"""

from __future__ import annotations

import dataclasses
import functools
import threading
from collections import deque
from collections.abc import Callable, Mapping
from typing import Any

import numpy as np

from friday_agent import rows

KEPT = 32
"""How many arrays may be compressed, or in compression, and not yet written: the rows of eight control steps, about 100 MB."""


class _Entry:
    __slots__ = ("array", "done", "made", "dropped", "slot")

    def __init__(self, array: np.ndarray) -> None:
        self.array: np.ndarray | None = array
        self.done = threading.Event()
        self.made: Any = None  # the answer of rows._deflated, or what it raised
        self.dropped = False
        self.slot = False


def large_arrays(value: Any, found: list[np.ndarray] | None = None) -> list[np.ndarray]:
    """The arrays of a row the writer would hand to its threads, in the order it finds them."""
    found = [] if found is None else found
    if isinstance(value, np.ndarray):
        if value.nbytes >= rows.SIDE_BY_SIDE_BYTES:
            found.append(value)
    elif isinstance(value, Mapping):
        for item in value.values():
            large_arrays(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            large_arrays(item, found)
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            large_arrays(getattr(value, field.name), found)
    return found


class Ahead:
    """The threads, and what they made of the arrays of rows that wait. ``workers``: how many (fewer than two: none)."""

    def __init__(self, workers: int, *, kept: int = KEPT, depth_as_integers: bool = False) -> None:
        self._kept, self._free = kept, kept
        self._forms = _DepthForms() if depth_as_integers else None
        self.depths_as_integers = 0
        self._waiting: deque[_Entry] = deque()
        self._entries: dict[int, _Entry] = {}
        self._change = threading.Condition()
        self._closed = False
        self.taken = 0  # arrays the writer took from here; told to the Host's checks only
        self._threads = [threading.Thread(target=self._work, name=f"friday-one-ahead-{n}", daemon=True) for n in range(workers if workers >= 2 else 0)]
        for thread in self._threads:
            thread.start()

    # -------------------------------------------------------------- the episode's side
    def offer(self, row: Any) -> list[_Entry]:
        """The arrays of a row that was put in the queue, for the threads; what :meth:`release` is given once it is written."""
        if not self._threads:
            return []
        arrays = [array for array in large_arrays(row) if array.nbytes < rows.ROW_BYTES][: self._kept // 2]
        offered = []
        with self._change:
            for array in arrays:
                if id(array) not in self._entries:  # an array two rows share is with the row that brought it first
                    entry = self._entries[id(array)] = _Entry(array)
                    self._waiting.append(entry)
                    offered.append(entry)
            self._change.notify(len(offered))
        return offered

    # -------------------------------------------------------------- the threads
    def _work(self) -> None:
        while True:
            with self._change:
                while not self._closed and not (self._waiting and self._free > 0):
                    self._change.wait()
                if self._closed:
                    return
                entry = self._waiting.popleft()
                if entry.dropped:
                    continue
                self._free -= 1
                entry.slot = True
                array = entry.array
            try:
                stored = None if self._forms is None else self._forms.of(array)
                made = stored, rows._deflated(array if stored is None else stored)  # noqa: SLF001 - the writer's own function: the same bytes
            except BaseException as error:  # noqa: BLE001 - raised where the writer asks for the array
                made = error
            with self._change:
                if not entry.dropped:
                    entry.made = made
                entry.done.set()

    # -------------------------------------------------------------- the writing thread's side
    def made_of(self, array: np.ndarray) -> Callable[[], Any] | None:
        """What waits for the stream of ``array`` when a thread has it, or had; None when none has begun it (the writer then
        compresses it itself, sooner than it would wait)."""
        with self._change:
            entry = self._entries.get(id(array))
            if entry is None or entry.array is not array:
                return None
            if not entry.slot:
                self._drop(entry)
                return None
        return functools.partial(self._answer, entry)

    def _answer(self, entry: _Entry) -> Any:
        """``(stored form or None, stream)`` of the entry's array."""
        entry.done.wait()
        if isinstance(entry.made, BaseException):
            raise entry.made
        self.taken += 1
        return entry.made

    def release(self, offered: list[_Entry]) -> None:
        """A row is written (or was refused): nothing of it is kept."""
        if not offered:
            return
        with self._change:
            for entry in offered:
                self._drop(entry)
                if entry.slot:
                    self._free += 1
            self._change.notify_all()

    def _drop(self, entry: _Entry) -> None:
        """Nothing more is made of the entry's array and nothing of it is kept (the caller holds the condition)."""
        if self._entries.get(id(entry.array)) is entry:
            del self._entries[id(entry.array)]
        entry.dropped, entry.array, entry.made = True, None, None

    def close(self) -> None:
        with self._change:
            self._closed = True
            self._change.notify_all()
        for thread in self._threads:
            thread.join()

    # -------------------------------------------------------------- the writer
    def serve(self, writer: rows.RowWriter) -> None:
        """Have ``writer`` take what is ready here: its ``_hand_out`` answers with it, and by itself for every other array."""
        by_itself = writer._hand_out  # noqa: SLF001 - the one place where the writer asks for the streams of a row

        def hand_out(arrays: Mapping[str, np.ndarray]) -> dict[str, Callable[[], Any]] | None:
            large = {key: array for key, array in arrays.items() if array.nbytes >= rows.SIDE_BY_SIDE_BYTES}
            ready = {key: made for key, array in large.items() if (made := self.made_of(array)) is not None}
            if self._forms is None:
                streams = {key: functools.partial(lambda made: made()[1], made) for key, made in ready.items()}
            else:
                streams = self._stored(arrays, ready)
            left = {key: array for key, array in arrays.items() if array.nbytes >= rows.SIDE_BY_SIDE_BYTES and key not in streams}
            if not left:
                return streams
            own = by_itself(left)
            return None if own is None else {**own, **streams}

        writer._hand_out = hand_out  # type: ignore[method-assign]  # noqa: SLF001

    def _stored(self, arrays: Any, ready: Mapping[str, Callable[[], Any]]) -> dict[str, Callable[[], Any]]:
        """Put the stored form of each depth map in its place among the arrays of the row's archive (``<key>.z24``), in the
        order they had. The rows were read before, so that their references and digests are those of the maps."""
        streams: dict[str, Callable[[], Any]] = {}
        archive: dict[str, np.ndarray] = {}
        for key, array in arrays.items():
            stored, stream = None, None
            if key in ready:
                stored, stream = ready[key]()  # waited for here: the name of its entry depends on it
            elif array.nbytes >= rows.SIDE_BY_SIDE_BYTES and self._forms is not None:
                stored = self._forms.of(array)
            name = key if stored is None else key + self._forms.suffix
            archive[name] = array if stored is None else stored
            self.depths_as_integers += stored is not None
            if stream is not None:
                streams[name] = functools.partial(lambda given: given, stream)
        arrays.clear()
        arrays.update(archive)
        return streams


class _DepthForms:
    """The stored forms of a run's depth maps (:mod:`friday_agent.depth_form`), the planes found from its first ones."""

    TRIES = 4  # maps the planes are looked for in; a run whose maps have none is stored as before

    def __init__(self) -> None:
        from friday_agent import depth_form  # asked for only where the form is: an earlier framework, which a given program may run on, has none

        self._form, self.suffix = depth_form, depth_form.SUFFIX
        self._lock, self._planes, self._tries = threading.Lock(), None, 0

    def of(self, array: np.ndarray) -> np.ndarray | None:
        if array.dtype != np.float64 or array.ndim != 2:
            return None
        with self._lock:
            if self._planes is None and self._tries < self.TRIES:
                self._tries += 1
                self._planes = self._form.planes_of(array)
            planes = self._planes
        return None if planes is None else self._form.encode(array, planes)
