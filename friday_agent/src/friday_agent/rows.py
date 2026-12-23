"""Rows of a record on disk.

A record is a directory that is written once: ``<name>.jsonl`` with one JSON
object per row, in the order of arrival, and ``arrays/<row>.npz`` for the
arrays of a row that are not small. Nothing is rounded and nothing is encoded
lossily: a small numeric array is written into its row as numbers, any other
array is written to the archive of its row with its type, its shape and the
SHA-256 of its data, and the row refers to it.

The same writer serves the public record and the host's record; they are two
directories that the caller names, and nothing here writes from one into the
other.

**The arrays of one row are compressed side by side (framework 0.59.3).** A
control step of LIBERO holds four camera arrays (two images, two depth maps,
nine megabytes together), and 0.59.2 compressed them one after another in
the thread that writes the row. In the two campaigns of 2026-12-14 the row
of a control step took 158 ms and 179 ms to write on the average of 440,493
such rows, which was 72% and 75% of the time of their episodes; nearly all
of it is the compression. Each array is its own entry of the archive,
compressed by itself, so the four streams do not depend on one another. From
this version
a writer hands the arrays of a row that has at least two large ones to a few
threads of its own, each of which makes of one array exactly what
:mod:`zipfile` would have made of it (the same serialization, the same call
of :mod:`zlib`), and the archive is then written by :mod:`zipfile` as
before, entry by entry in the order of the row, with each stream put where
:mod:`zipfile` would have computed it. The digests of the row are taken in
the writing thread meanwhile. What is on disk is byte for byte what 0.59.2
wrote: the archive, the row, and what a failed writing leaves behind. On
rows of those campaigns four threads write a step row in well under half
the time (thirty runs, thirty rows of each: 70 ms where the code of 0.59.2
takes 161 ms); more threads gain nothing, because one depth map alone takes
that long, and a single stream cannot be compressed by two threads into the
same bytes.

Nothing is put off: :meth:`RowWriter.write` returns when the archive of the
row and its line are written, as before, and what an array cannot be written
for is raised there, as before. The threads are :data:`RECORD_WORKERS`
unless the caller or the environment asks for another number (never more
than :data:`MAX_WORKERS`), are made with the first row that needs them and
end with :meth:`RowWriter.close`, or with a row whose writing is stopped (the
next row makes new ones); they compute bytes and touch no file. A writer
holds one row at a time, so what it keeps beside the caller's arrays is one
serialized and one compressed copy of that row; and a row whose arrays hold
:data:`ROW_BYTES` or more together is written as 0.59.2 wrote it, one array
after another, so that this is never more than about twice that many bytes.
Where a thread cannot be started the row is written in the writing thread,
as 0.59.2 wrote it, and so is every later row of that writer.

The writing thread deals with its threads by single calls of C and by nothing
else (:class:`_Threads`): a queue of the C library for the arrays, another
for what was made of them, a lock for the end of each thread. An interrupt of
the terminal is raised between two such calls or out of one that waits, and
leaves nothing half done, so that the writing of a row ends on an interrupt
as it ended under 0.59.2, which had no threads: with the interrupt, and with
the files 0.59.2 left at that point. The pools and the waits of the standard
library (:mod:`concurrent.futures`, :class:`threading.Condition`) are not
used for that reason: they take locks of their own in functions of Python,
and an interrupt between two lines of those can leave a lock taken, so that
the writing thread and one of its threads wait for each other.

Whatever stops the writing of a row (an error of the row, an interrupt, what
a handler of a signal raises) ends the threads with what they hold before it
goes on: what they have not begun is not begun, and what they are doing is
waited for, so nothing of a row is read by a thread once ``write`` has
returned or raised. The ending is tried a second time where the first was
itself stopped, so that an error of the row and one interrupt on top of it
end the same way. Only where both are stopped (three things at once) can a
thread still finish the array it is at; it writes no file, the writer has
let go of it, and it ends by itself when that array is done, because the
word to end is put before either ending begins. One thread is not waited
for: one whose starting an interrupt came into, before the writer knew of
it. It was given nothing, takes the word and ends. A row that is asked for
while another is being written (by a handler of a signal: 0.59.2 did not
write the two rightly either) is written as 0.59.2 wrote it, by the thread
that asks, and touches no thread.

A thread waits for its next array without a limit of time, and ends when it
is given the word to end, which it passes on to the next: :meth:`_Threads.end`
puts the word, and so does the interpreter itself when the threads are let
go of without having been ended (a writer nobody closed). No thread looks at
a clock to find out that it is not needed any more: a wait with a limit, of
several threads on one queue of CPython 3.12, can lose its limit (a thread
woken for an array that another takes, a moment after its limit has passed,
waits on without one), so nothing rests on such a wait. The writing thread
alone waits with a limit, for the answers of its threads, to look now and
then whether they are still there: a second line for a fault that was never
seen (a thread that ended without answering), which a handler of a signal
that runs past that limit can undo; the writing thread then still takes
every answer that comes and can still be interrupted.

``FRIDAY_RECORD_WORKERS=0`` in the environment of a process writes every
archive as 0.59.2 did, in the writing thread; another number sets how many
threads a writer may use. It is for testing and changes no byte.
"""

from __future__ import annotations

import _thread
import dataclasses
import enum
import functools
import hashlib
import io
import json
import math
import os
import queue
import sys
import weakref
import zipfile
import zlib
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import depth_form

INLINE_ELEMENTS = 64
_NUMERIC_KINDS = "biuf"
_ZIP_DATE = (1980, 1, 1, 0, 0, 0)  # archives of equal content are equal files

# ------------------------------------------------------------------------------ the arrays of a row, side by side (framework 0.59.3)
RECORD_WORKERS = 4
"""How many threads a writer uses for the arrays of one row, unless the environment says otherwise: one for each camera array of a control step."""
MAX_WORKERS = 8
"""More threads than this are never made, whatever is asked for."""
SIDE_BY_SIDE_BYTES = 1 << 16
"""An array smaller than this is compressed where the row is written: handing it to a thread costs more than compressing it."""
_IN_TURN_BYTES = 1 << 30
"""A row with an array of this size or larger is written as 0.59.2 wrote it (an entry near the size at which an archive changes its form)."""
ROW_BYTES = 64 << 20
"""A row whose arrays hold this much or more together is written as 0.59.2 wrote it, so that what a writer keeps of a row beside the caller's arrays is bounded (a control step holds nine megabytes)."""
WORKERS_VARIABLE = "FRIDAY_RECORD_WORKERS"
_LOOK_S = 5.0
"""How long the writing thread waits for an answer of its threads before it looks whether they are all still there, and for a thread to end before it tells the threads again."""
_start_new_thread = _thread.start_new_thread
_THREADS: set[int] = set()
"""The threads of writers there are in this process, by their numbers: told to no record, and read by whoever looks for a thread that was left."""


def workers_asked(workers: int | None = None) -> int:
    """How many threads a writer may use for the arrays of one row; 0: none, every archive is written as 0.59.2 wrote it.

    ``workers`` is the caller's number; without it the environment's (:data:`WORKERS_VARIABLE`), and without that
    :data:`RECORD_WORKERS`. Never more than :data:`MAX_WORKERS`, and never more than the processors this process may
    run on. Two arrays cannot be compressed side by side by fewer than two threads, so a process that has one
    processor, or a number of 1, writes as 0.59.2 did.
    """
    if workers is None:
        text = os.environ.get(WORKERS_VARIABLE, "").strip()
        if not text:
            workers = RECORD_WORKERS
        elif text.isdigit():
            workers = int(text)
        else:
            raise ValueError(f"{WORKERS_VARIABLE} is a whole number that is not negative (0: every archive is written in the writing thread)")
    if type(workers) is not int or workers < 0:
        raise ValueError("the number of threads of a writer is a whole number that is not negative")
    try:
        processors = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        processors = os.cpu_count() or 1
    workers = min(workers, MAX_WORKERS, processors)
    return workers if workers >= 2 else 0


class RowWriter:
    """Appends rows to a record directory that this writer created or found empty.

    ``workers`` (framework 0.59.3): how many threads the writer may use for the arrays of one row
    (:func:`workers_asked`). It changes how long a row takes to write and no byte of it.
    """

    def __init__(self, directory: Path | str, name: str, *, private: bool = False, workers: int | None = None) -> None:
        self._workers = workers_asked(workers)
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700 if private else 0o755)
        if private:
            os.chmod(self.directory, 0o700)
        if any(self.directory.iterdir()):
            raise FileExistsError(f"{self.directory} is not empty: a record directory is written once")
        self._arrays = self.directory / "arrays"
        self._path = self.directory / f"{name}.jsonl"
        self._file = open(self._path, "x", encoding="utf-8")  # noqa: SIM115 - closed by close()
        if private:
            os.chmod(self._path, 0o600)
        self._private = private
        self.rows_written = 0
        # The threads of this writer: made with the first row that has two large arrays, ended by close().
        self._threads: _Threads | None = None
        self._row_open = False  # whether a row is being written with the threads (a row asked for meanwhile is written without them)
        self.archives_side_by_side = 0  # how many archives were written from streams the threads made (told to no record)

    def write(self, record: str, row: Mapping[str, Any]) -> None:
        """Append one row. An exception leaves the record without that row."""
        if "seq" in row or "record" in row:
            raise ValueError("seq and record are set by the record, not by the row")
        seq = self.rows_written
        arrays: dict[str, np.ndarray] = {}
        if self._side_by_side() and not self._row_open:
            # Framework 0.59.3. The row is read as before, with the digest of every array of the archive left open; the
            # arrays are then handed to the threads, and the digests are taken here while those compress.
            with_threads = False      # whether something of this row can be with the threads
            try:
                self._row_open = True
                open_digests: list[tuple[dict[str, Any], np.ndarray]] = []
                unwritable: Exception | None = None
                try:
                    body = {key: _jsonable(value, arrays, seq, open_digests) for key, value in row.items()}
                except Exception as error:  # noqa: BLE001 - raised again below
                    unwritable = error
                if unwritable is not None:
                    # 0.59.2 took the digest of an array where it came to it in the row, before the values after it: what taking the digest of an
                    # array before the unwritable value raises is what it raised, and only then what the value was refused for.
                    for _reference, array in open_digests:
                        _digest(array)
                    raise unwritable
                streams: dict[str, Callable[[], tuple[bytes, bytes | Exception | None, bytes | Exception | None]]] | None = None
                if _worth_handing_out(arrays):
                    with_threads = True
                    streams = self._hand_out(arrays)
                for reference, array in open_digests:
                    reference["sha256"] = _digest(array)
                line = json.dumps({"seq": seq, "record": record, **body}, allow_nan=False, sort_keys=True, ensure_ascii=False)
                if arrays:
                    # The archive first: a row never refers to a file that is not there.
                    self._arrays.mkdir(exist_ok=True, mode=0o700 if self._private else 0o755)
                    if streams is None:
                        _write_archive(self._arrays / f"{seq:06d}.npz", arrays)
                    else:
                        _write_archive_of(self._arrays / f"{seq:06d}.npz", arrays, streams)
                        self.archives_side_by_side += 1
                with_threads = False      # every array that was handed out was taken back when its entry was written
            finally:
                try:
                    if with_threads:
                        # Something stopped the writing of the row: an error of the row, an interrupt, what a handler of a signal raised. What
                        # was handed out may not be counted, and an answer may have been taken and not kept, so nothing is counted here: the
                        # threads are ended with what they hold (what they are doing is waited for, what they have not begun is not begun), so
                        # that nothing of this row is read by a thread once write() has raised. The next row makes new ones.
                        stopped = self._threads
                        if stopped is not None:
                            stopped.row[0] = False      # said first, in plain statements: nothing more of the row is begun, whatever becomes of the ending
                        try:
                            if stopped is not None:
                                # The word to end, by a single call of C before anything else can come: it is in the queue whatever stops
                                # the ending itself, so the threads end when they have done what they are at, also where nobody waits for it.
                                stopped._work.put(None)
                            self._end_threads()
                        finally:
                            try:
                                self._end_threads()      # once more: nothing to do where the first ended them, the whole of it where an interrupt stopped the first
                            finally:
                                self._threads = None      # and where that was stopped too, the writer lets go of them: they have the word, and end by themselves
                finally:
                    self._row_open = False
        else:
            body = {key: _jsonable(value, arrays, seq) for key, value in row.items()}
            line = json.dumps({"seq": seq, "record": record, **body}, allow_nan=False, sort_keys=True, ensure_ascii=False)
            if arrays:
                # The archive first: a row never refers to a file that is not there.
                self._arrays.mkdir(exist_ok=True, mode=0o700 if self._private else 0o755)
                _write_archive(self._arrays / f"{seq:06d}.npz", arrays)
        self._file.write(line + "\n")
        self._file.flush()
        self.rows_written += 1

    def _side_by_side(self) -> bool:
        """Whether this writer hands arrays to threads: it was given some, it is open, and this interpreter writes such an archive as it writes any other."""
        # An interpreter that is ending runs no thread but the one that ends it: what is written then is written in that one.
        return self._workers > 0 and not self._file.closed and not sys.is_finalizing() and side_by_side_agrees()

    def _hand_out(self, arrays: Mapping[str, np.ndarray]) -> dict[str, Callable[[], tuple[bytes, bytes | Exception | None, bytes | Exception | None]]] | None:
        """Start the compression of the large arrays of one row, the largest first; a small one is compressed where the archive is written.

        Gives, for each array handed out, what waits for the stream a thread makes of it. None where a thread cannot
        be started (the process has as many as it may have, or the interpreter is ending): the threads that did
        start are ended, the writer has none from then on, and this row and every later one is written as 0.59.2
        wrote it. Whatever else stops the handing out (an interrupt, no memory for another array in the queue) is
        raised, and :meth:`write` ends the threads with what they were given; the next row makes new threads.
        """
        keys = sorted((key for key, array in arrays.items() if array.nbytes >= SIDE_BY_SIDE_BYTES), key=lambda key: -arrays[key].nbytes)
        threads = self._threads
        if threads is not None and not threads.here():
            threads = self._threads = None      # a process made from the one that made the threads has none of them: it makes its own
        if threads is None:
            # The threads are all made before an array is handed out: an interrupt while they are made finds none of them with an array.
            threads = self._threads = _Threads(self._workers)
            try:
                threads.start()
            except RuntimeError:
                self._workers = 0
                self._end_threads()
                return None
        threads.begin(arrays, keys)
        return {key: functools.partial(threads.made_of, key, arrays[key]) for key in keys}

    def _end_threads(self) -> None:
        """End the threads of this writer: what they have not begun is not begun, and what they are doing is waited for.

        They are the writer's until they have ended: an ending that was stopped (an interrupt where it begins, or out
        of the wait for a thread) can be done again, and then does what was left of it (:meth:`_Threads.end`).
        """
        threads = self._threads
        if threads is not None:
            threads.end()
            self._threads = None

    def close(self) -> None:
        try:
            if not self._file.closed:
                self._file.flush()
                os.fsync(self._file.fileno())
                self._file.close()
        finally:
            self._end_threads()


def _worth_handing_out(arrays: Mapping[str, np.ndarray]) -> bool:
    """Whether the archive of a row gains from threads: at least two large arrays, none so large that the archive changes its form, and not so much together that a second copy of the row is much to hold."""
    sizes = [array.nbytes for array in arrays.values()]
    return len(sizes) >= 2 and sum(1 for size in sizes if size >= SIDE_BY_SIDE_BYTES) >= 2 and max(sizes) < _IN_TURN_BYTES and sum(sizes) < ROW_BYTES


def _digest(array: np.ndarray) -> str:
    """The SHA-256 of the data of an array, as a row gives it."""
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def _jsonable(value: Any, arrays: dict[str, np.ndarray], seq: int, open_digests: list[tuple[dict[str, Any], np.ndarray]] | None = None) -> Any:
    """A value of a row as JSON takes it; an array that is not small is put into ``arrays`` and referred to.

    ``open_digests`` (framework 0.59.3): with a list, the digest of such an array is left open (``None``) and the
    reference is added to the list with its array, for the caller to fill in before the row is written; without one
    the digest is taken here, as it always was. The row is the same either way. Below a set the digest is always
    taken here: the elements of a set are put in the order of what they are written as, their digests included.
    """
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"$float": repr(value)}
    if isinstance(value, np.generic):
        return _jsonable(value.item(), arrays, seq, open_digests)
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in _NUMERIC_KINDS:
            raise TypeError(f"an array of type {value.dtype} cannot be written to a record")
        reference: dict[str, Any] = {"dtype": value.dtype.str, "shape": list(value.shape)}
        if value.size <= INLINE_ELEMENTS and (value.dtype.kind != "f" or bool(np.isfinite(value).all())):
            reference["data"] = value.tolist()
        else:
            key = f"a{len(arrays)}"
            arrays[key] = value
            reference.update(
                file=f"arrays/{seq:06d}.npz",
                key=key,
                sha256=None if open_digests is not None else hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest(),
            )
            if open_digests is not None:
                open_digests.append((reference, value))
        return {"$array": reference}
    if isinstance(value, enum.Enum):
        return _jsonable(value.value, arrays, seq, open_digests)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {field.name: _jsonable(getattr(value, field.name), arrays, seq, open_digests) for field in dataclasses.fields(value)}
        return {"$type": type(value).__name__, **fields}
    if isinstance(value, Mapping):
        if all(type(key) is str for key in value):
            return {key: _jsonable(item, arrays, seq, open_digests) for key, item in value.items()}
        return {"$map": [[_jsonable(key, arrays, seq, open_digests), _jsonable(item, arrays, seq, open_digests)] for key, item in value.items()]}
    if isinstance(value, list | tuple):
        return [_jsonable(item, arrays, seq, open_digests) for item in value]
    if isinstance(value, set | frozenset):
        return {"$set": sorted((_jsonable(item, arrays, seq) for item in value), key=repr)}
    if isinstance(value, bytes | bytearray):
        return {"$bytes": bytes(value).hex()}
    raise TypeError(f"a value of type {type(value).__name__} cannot be written to a record")


def _write_archive(path: Path, arrays: Mapping[str, np.ndarray]) -> None:
    """The archive of a row, every array compressed in turn where it is written (as every version up to 0.59.2 wrote it)."""
    partial = path.with_suffix(".partial")
    with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for key, array in arrays.items():
            data = io.BytesIO()
            np.lib.format.write_array(data, np.ascontiguousarray(array), allow_pickle=False)
            entry = zipfile.ZipInfo(f"{key}.npy", date_time=_ZIP_DATE)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, data.getvalue())
    os.replace(partial, path)


# ------------------------------------------------------------------------------ the arrays of a row, side by side (framework 0.59.3)
class _Raised:
    """What a thread could not make a stream of an array for: raised where the writer asks for the stream."""

    __slots__ = ("error",)

    def __init__(self, error: BaseException) -> None:
        self.error = error


def _in_a_thread(work: queue.SimpleQueue[Any], made: queue.SimpleQueue[Any], runs: list[bool], ended: Any, _word: Any) -> None:
    """A thread of a writer: of each array it takes it makes what :mod:`zipfile` would make of it, until it is given the word to end.

    It answers for every array it takes, also for one it could not make a stream of and for one of a row whose
    writing was stopped meanwhile (that one it does not begin). It keeps nothing of an array once it has answered:
    the answer is handed over by the call that takes it out of the thread's hands, so that whoever takes the answer
    finds the array with no thread. It touches no file.

    What it takes that is no array of a row is the word to end: it puts the word back for the next thread and ends.
    The word is put by :meth:`_Threads.end`, and by the interpreter when the threads are let go of without having
    been ended: ``_word`` is what makes it do so, and the thread does nothing with it but keep it. When the thread
    has ended, ``runs`` says so and ``ended`` is free: whoever waits for the thread waits for the lock, and whoever
    comes again after that looks at ``runs`` and does not wait for a lock that was taken once already.
    """
    number = _thread.get_ident()
    try:
        _THREADS.add(number)
        while True:
            task = work.get()
            if type(task) is not tuple:
                work.put(task)
                return
            row, key, array = task
            del task
            answer: Any
            try:
                answer = _deflated(array) if row[0] else None
            except BaseException as error:  # noqa: BLE001 - raised where the writer asks for the stream
                answer = _Raised(error)
            told = [(row, key, array, answer)]
            del row, key, array, answer
            made.put(told.pop())
    finally:
        _THREADS.discard(number)
        runs[0] = False
        ended.release()


class _Threads:
    """The threads of one writer, and the arrays of the row it is writing that are with them.

    One queue takes the arrays to the threads and another brings back what they made; both are queues of the C
    library, and the end of each thread is a lock of it. Whatever the writing thread does here is a single call of
    C on one of them, or plain statements between two such calls: an interrupt is raised between two calls or out
    of one that waits, and then no lock is left taken and no wait half begun (see the note of the module). What an
    interrupt, or what a handler of a signal raises, can leave is an array that was handed out and an answer that
    was taken and not kept; so nothing is counted here, and whatever stops the writing of a row ends the threads
    (:meth:`end`), which waits for the threads themselves and for no number of answers.

    A row is a list of one flag that its arrays carry to the threads and that their answers bring back: an answer
    is taken for the row that is being written and for no other, and with the array it is the answer for.
    """

    def __init__(self, count: int) -> None:
        self._count = count
        self._process = os.getpid()
        self._work: queue.SimpleQueue[Any] = queue.SimpleQueue()
        self._made: queue.SimpleQueue[Any] = queue.SimpleQueue()
        self._ended: list[tuple[list[bool], Any]] = []      # for each thread that was started: whether it runs, and the lock that is free when it has ended
        self.row: list[bool] = [False]      # the row whose arrays are with the threads; the flag is down once its writing was stopped
        self._ready: dict[str, tuple[np.ndarray, Any]] = {}      # what was made of arrays of the row and is not asked for yet

    def here(self) -> bool:
        """Whether the threads are of this process (a process that was made from the one that made them has none of them)."""
        return self._process == os.getpid()

    def start(self) -> None:
        """Make the threads. ``RuntimeError`` where one cannot be started: those that were started are there to be ended."""
        # What the threads keep of this object: it does not keep it there, and when it is let go of, the interpreter puts it in the queue
        # of the threads (a single call of C), where it is the word to end. So threads nobody ended end too, and no thread looks at a clock.
        word = weakref.ref(self, self._work.put)
        while len(self._ended) < self._count:
            runs, ended = [True], _thread.allocate_lock()
            ended.acquire()
            _start_new_thread(_in_a_thread, (self._work, self._made, runs, ended, word))
            self._ended.append((runs, ended))

    def begin(self, arrays: Mapping[str, np.ndarray], keys: Sequence[str]) -> None:
        """Hand the arrays ``keys`` of a new row to the threads, in that order."""
        self.row = row = [True]
        for key in keys:
            self._work.put((row, key, arrays[key]))

    def made_of(self, key: str, array: np.ndarray) -> tuple[bytes, bytes | Exception | None, bytes | Exception | None]:
        """What a thread made of the array ``key`` of the row (:func:`_deflated`), waited for; what it raised over it is raised here."""
        while key not in self._ready:
            row, name, of, answer = self._next()
            if row is self.row:
                self._ready[name] = (of, answer)
        of, answer = self._ready.pop(key)
        if of is not array or answer is None:
            raise RuntimeError("a thread of the writer answered for another array than it was asked for")
        if isinstance(answer, _Raised):
            raise answer.error
        return answer

    def _next(self) -> tuple[list[bool], str, np.ndarray, Any]:
        """The next answer of a thread, waited for. A thread that has ended will give none, and is not waited for without end."""
        while True:
            try:
                return self._made.get(timeout=_LOOK_S)
            except queue.Empty:
                if not self._ended or not all(runs[0] for runs, _ended in self._ended) or sys.is_finalizing():
                    raise RuntimeError("a thread of the writer has ended, and what it was given is not answered for") from None

    def end(self) -> None:
        """End the threads: what they have not begun they do not begin, and what one is doing is waited for.

        One word is put for all of them: each thread that takes it passes it on, also one whose start was
        interrupted before it was known here (that one is not waited for: it was given nothing). It can be done
        again where it was stopped (an interrupt where it begins, after its call, or out of the wait for a
        thread): a thread that has ended says so itself, so the lock of one that was waited for already is not
        waited for a second time, and a word too many is read by nobody. A thread that has not ended after
        :data:`_LOOK_S` is told again, and so on until it has: a word that was lost on its way (a thread that had
        no memory left to pass it on) strands nobody. The wait is that of a lock, which keeps its limit. A thread
        that is not of this process is not waited for, and neither is any when the interpreter is ending: it runs
        none of them any more, and none of them would ever be seen to end.
        """
        self.row[0] = False
        self._work.put(None)
        if self.here() and not sys.is_finalizing():
            for runs, ended in self._ended:
                while runs[0] and not ended.acquire(timeout=_LOOK_S):
                    self._work.put(None)


def _deflated(array: np.ndarray) -> tuple[bytes, bytes | Exception | None, bytes | Exception | None]:
    """One array as :func:`_write_archive` serializes it, and the stream :mod:`zipfile` makes of that, in the two pieces it writes.

    Run in a thread of a writer. The serialization is the call of :func:`_write_archive`; the compressor is the one
    :mod:`zipfile` makes for an entry of ``ZIP_DEFLATED`` without a level (``zipfile._get_compressor``), given the
    whole serialization at once as ``ZipFile.writestr`` gives it, and then flushed. :func:`side_by_side_agrees`
    compares what comes of it with what :mod:`zipfile` writes by itself. Nothing is written here.

    What the serialization raises is raised here, and so reaches the writer before the entry is begun, as it did.
    What the compressor raises is not raised here but given in the place of the piece it had no answer for:
    :mod:`zipfile` has begun the entry by the time it asks its compressor, so the error is raised there
    (:class:`_Stream`), where it was raised, and what is left of the archive is what was left of it. Where the
    compressor cannot be made at all, no stream is given (``None`` for both pieces): :mod:`zipfile` then writes the
    entry by itself, as it did, and what it raises when it cannot make its compressor either is what it raised.
    """
    data = io.BytesIO()
    np.lib.format.write_array(data, np.ascontiguousarray(array), allow_pickle=False)
    serialized = data.getvalue()
    try:
        compressor = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
    except Exception:  # noqa: BLE001 - the entry is left to zipfile, which makes its own compressor when it has begun the entry
        return serialized, None, None
    head: bytes | Exception
    tail: bytes | Exception
    try:
        head = compressor.compress(serialized)
    except Exception as error:  # noqa: BLE001 - raised by _Stream.compress, where zipfile asks for this piece
        head = error
    try:
        tail = compressor.flush()
    except Exception as error:  # noqa: BLE001 - raised by _Stream.flush, where zipfile asks for this piece
        tail = error
    return serialized, head, tail


_NO_DATA = b"\x03\x00"
"""What the compressor of an entry gives when it is flushed without having been given anything: the stream of no data (:func:`side_by_side_agrees` compares)."""


class _Stream:
    """Stands where :mod:`zipfile` keeps the compressor of an entry, and gives the stream that was made of the entry's data already.

    :mod:`zipfile` hands the data of an entry to its compressor once and flushes it when the entry is closed; the two
    answers are the two pieces of the stream, so what reaches the file, and in which pieces, is what its own
    compressor would have given. Where the compressor raised instead of answering, that error is raised here in the
    place of the answer. A second piece of data is refused: the entry is then not written.

    An entry can be closed before its data was handed over: something stopped :mod:`zipfile` in between (an
    interrupt, an error of its own) and is on its way out. Its own compressor then ends a stream of no data
    (:data:`_NO_DATA`), and so does this: what stopped it goes on as it did, and what is left of the archive is what
    was left of it. An entry that is closed so without anything having stopped it is refused by
    :func:`_write_entries`.

    ``compress`` is no function of Python where it has a piece to give. When :mod:`zipfile` asks its compressor it
    has taken the checksum of the data, and no interrupt can come before its own compressor has the data: one comes
    where a function of Python begins, or when a function of C has returned. A function of Python in this place
    could be interrupted where it begins, and the entry would be closed with the checksum of data its stream does
    not hold, which 0.59.2 never left. So the piece is given by ``next`` itself, with no line of Python between the
    asking and the answer.
    """

    __slots__ = ("compress", "_pieces", "_tail")

    def __init__(self, head: bytes | Exception, tail: bytes | Exception) -> None:
        # What compress(data) answers: the first piece of the stream, and to a second asking what zipfile cannot take for a piece of one.
        self._pieces = iter((head, None))
        self._tail = tail
        self.compress: Callable[[Any], Any] = functools.partial(next, self._pieces) if isinstance(head, bytes) else self._raise

    def _raise(self, _data: Any) -> bytes:
        piece = next(self._pieces, None)
        if isinstance(piece, Exception):
            raise piece
        raise RuntimeError("the entry of an archive was not handed over as the stream of it was made")

    @property
    def asked(self) -> int:
        """How often the data of the entry was handed over: 0, 1, or 2 for more than once."""
        return 2 - self._pieces.__length_hint__()

    def flush(self) -> bytes:
        asked = self.asked
        if asked == 0:
            return _NO_DATA
        if asked != 1:
            raise RuntimeError("the entry of an archive was not handed over as the stream of it was made")
        if isinstance(self._tail, Exception):
            raise self._tail
        return self._tail


def _write_entries(archive: zipfile.ZipFile, arrays: Mapping[str, np.ndarray], streams: Mapping[str, Any]) -> None:
    """The entries of :func:`_write_archive`, in its order; of an array that has a stream, the stream in the place of the compression."""
    for key, array in arrays.items():
        entry = zipfile.ZipInfo(f"{key}.npy", date_time=_ZIP_DATE)
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o644 << 16
        stream = streams.get(key)
        if stream is None:
            data = io.BytesIO()
            np.lib.format.write_array(data, np.ascontiguousarray(array), allow_pickle=False)
            archive.writestr(entry, data.getvalue())
            continue
        # What the array could not be serialized for is raised here, at its place in the order of the row and before its entry is begun.
        serialized, head, tail = stream() if callable(stream) else stream
        if head is None or tail is None:
            # No stream was made of it, because the compressor could not be made: zipfile writes the entry by itself, as 0.59.2 had it written.
            archive.writestr(entry, serialized)
            continue
        given = _Stream(head, tail)
        # ZipFile.writestr, with the stream that is there already put where it makes its compressor. What the array could not be compressed
        # for is raised in there, when the entry is begun and its compressor is asked, as it was.
        entry.file_size = len(serialized)
        with archive.open(entry, mode="w") as target:
            target._compressor = given  # noqa: SLF001 - see side_by_side_agrees
            target.write(serialized)
        if given.asked != 1 or isinstance(head, Exception) or isinstance(tail, Exception) or entry.compress_size != len(head) + len(tail) or entry.file_size != len(serialized):
            raise RuntimeError("the entry of an archive is not the stream that was made of it")


def _write_archive_of(path: Path, arrays: Mapping[str, np.ndarray], streams: Mapping[str, Any]) -> None:
    """The archive of a row as :func:`_write_archive` writes it, with the streams of ``streams`` (by key) in the place of the compression.

    The file is opened, written entry by entry in the order of the row and put in its place exactly as there. A
    stream is given as its pieces (:func:`_deflated`) or as what waits for them: an array whose stream is still
    being made is waited for when its turn has come.
    """
    partial = path.with_suffix(".partial")
    with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        _write_entries(archive, arrays, streams)
    os.replace(partial, path)


_AGREES: bool | None = None


def side_by_side_agrees() -> bool:
    """Whether, in this interpreter, an archive written from streams is byte for byte the archive :func:`_write_archive` writes.

    Found once a process, in memory, on a few small arrays of the kinds a record holds. :func:`_write_archive_of`
    rests on how :mod:`zipfile` writes an entry (``ZipFile.writestr`` opens the entry, hands its compressor the data
    once and flushes it at the close), which is no promise of the library: an interpreter in which that is otherwise
    gives another archive here, or none, and every writer of the process then writes as 0.59.2 did; so does every
    writer of a process in which the streams to compare could not be made. The framework's pinned interpreter
    (CPython 3.12) agrees, and the tests say so.

    The comparison is made in a thread of its own, and the thread that asks waits for its answer. A handler of a
    signal runs in the main thread only, so what one raises (the interrupt of the terminal) is raised here, in the
    waiting, and never in the middle of the comparison: there :mod:`zipfile` turns an interrupt into an error of its
    own, and the comparison would take it for an archive that differs, lose the interrupt and have every writer of
    the process write as 0.59.2 did. Where the thread cannot be started, or ends without an answer, nothing was
    compared: the row that asked is written as 0.59.2 wrote it, and the next one asks again. A comparison whose
    asking was interrupted is not waited for: it reads arrays of its own and nothing of a row, tells nobody, and
    ends; the next row asks anew.
    """
    global _AGREES
    if _AGREES is None:
        told: queue.SimpleQueue[bool] = queue.SimpleQueue()
        ended = _thread.allocate_lock()
        ended.acquire()
        try:
            _start_new_thread(_compare, (told, ended))
        except RuntimeError:
            return False
        while True:
            try:
                _AGREES = told.get(timeout=_LOOK_S)
                break
            except queue.Empty:
                if not ended.locked() or sys.is_finalizing():
                    try:
                        _AGREES = told.get_nowait()      # the answer it gave as it ended, if it gave one
                    except queue.Empty:
                        return False
                    break
    return _AGREES


def _compare(told: queue.SimpleQueue[bool], ended: Any) -> None:
    """The thread of :func:`side_by_side_agrees`: it tells whether the two archives are the same, and that they are not where they could not be made."""
    try:
        try:
            agrees = _agrees()
        except BaseException:  # noqa: BLE001 - whatever goes wrong here, the archives are written the old way
            agrees = False
        told.put(agrees)
    finally:
        ended.release()


def _agrees() -> bool:
    ramp = np.arange(40000, dtype=np.uint32)
    arrays: dict[str, np.ndarray] = {
        "a0": (ramp % 251).astype(np.uint8).reshape(100, 400)[:, ::2],  # not contiguous, as a view of a frame can be
        "a1": np.sqrt(ramp.astype(np.float64)).reshape(200, 200),
        "a2": np.zeros(0, dtype=np.float32),
        "a3": (ramp * 2654435761 % 4294967291).astype(np.float32),  # nearly incompressible: the stream comes in two pieces
    }

    def archive_of(write: Any) -> bytes:
        told = io.BytesIO()
        with zipfile.ZipFile(told, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            write(archive)
        return told.getvalue()

    streams = {key: _deflated(array) for key, array in arrays.items() if key != "a1"}  # one entry is left to zipfile, as a small array is
    if not all(isinstance(head, bytes) and isinstance(tail, bytes) for _serialized, head, tail in streams.values()):
        return False      # a stream could not be made here, so nothing was compared
    if zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15).flush() != _NO_DATA:
        return False      # an entry that is closed before its data is handed over would not be left as zipfile leaves it
    if queue.SimpleQueue.__module__ != "_queue":
        return False      # no queue of the C library here: the writing thread would wait for its threads in functions of Python
    return archive_of(lambda archive: _write_entries(archive, arrays, {})) == archive_of(lambda archive: _write_entries(archive, arrays, streams))


# ------------------------------------------------------------------------------ reading
def read_rows(directory: Path | str, name: str) -> list[dict[str, Any]]:
    """The rows of a record as they were written (arrays still as references)."""
    path = Path(directory) / f"{name}.jsonl"
    with open(path, encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_array(directory: Path | str, reference: Mapping[str, Any]) -> np.ndarray:
    """The array a row refers to, checked against the type, the shape and the digest in the row."""
    dtype = np.dtype(reference["dtype"])
    shape = tuple(reference["shape"])
    if "data" in reference:
        return np.array(reference["data"], dtype=dtype).reshape(shape)
    with np.load(Path(directory) / reference["file"], allow_pickle=False) as archive:
        key = reference["key"]
        # Framework 1.0.1: a depth map may be stored as the integers it was computed from; what is given back is checked below like any array.
        array = depth_form.decode(archive[key + depth_form.SUFFIX]) if key not in archive.files and key + depth_form.SUFFIX in archive.files else archive[key]
    if array.dtype != dtype or array.shape != shape:
        raise ValueError("the stored array is not the one its row describes")
    if hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest() != reference["sha256"]:
        raise ValueError("the stored array does not have the digest its row gives")
    return array


def restore(directory: Path | str, value: Any) -> Any:
    """A row, or a part of one, with its arrays and its non-finite numbers put back."""
    if isinstance(value, list):
        return [restore(directory, item) for item in value]
    if not isinstance(value, dict):
        return value
    if set(value) == {"$array"}:
        return load_array(directory, value["$array"])
    if set(value) == {"$float"}:
        return float(value["$float"])
    if set(value) == {"$bytes"}:
        return bytes.fromhex(value["$bytes"])
    return {key: restore(directory, item) for key, item in value.items()}
