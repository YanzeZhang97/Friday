"""Episodes of Friday 1.0: practice runs, formal runs and looks, all through the unchanged ``run_plan``.

The design is ``FRIDAY-1.0-DESIGN.md`` §3 and §5 of the development record, with B §4 and A §1.2 / §3.4. In short:

* **One process per episode**, built and launched the way ``deploy/friday … dev episode … --launch`` does it: the plan is
  made in that process by the existing functions (``development.revision_plan``, ``check_plan``, ``episode_limits``,
  ``execution_fields``), the static refusals of a hand-over are made before the reset, and ``libero_episode.run_plan``
  runs it (:class:`ProcessRunner`, whose child is ``python -m friday_one.episodes launch REQUEST``). Tests and the CPU
  walk inject :class:`StandInRunner`, which runs the same code in this process on the fake environment of
  :mod:`friday_agent.adapters.fake` and starts no simulator.
* **Three record modes**, chosen per class and handed to ``run_plan(build_recorder=…)``: ``full`` (today's recorder),
  ``queued`` (:class:`QueuedRecorder`: the same rows, written by a thread behind a bounded queue) and ``lean``
  (:class:`LeanRecorder`: every row and every value, the camera images of a step only at its key steps). The host record
  is the same in every mode. A practice run is ``lean``; a formal run and a look are ``queued`` once its gate passed,
  ``full`` otherwise.
* **What a role learns of a run** is :func:`public_digest`, made from the public record only (:mod:`friday_one.report`).
  The host's summary of a run (:attr:`Run.summary`), its evaluations and :meth:`Episodes.score_offline` are host-only.
* **The GPU** is asked through :class:`GpuGate` before every episode: it reads the markers of the other users of the card,
  writes none of them, yields to all of them and appends every ask to ``holds.jsonl``. Given the place runs are recorded
  at, it also reads that filesystem's free space (one ``statvfs``) and waits while it is under the campaign's floor.
* **An episode's process dies with the Host** (:func:`take_request`: ``PR_SET_PDEATHSIG``; the program's own workers die
  with it by bubblewrap's ``--die-with-parent``), and a Host started again waits for any episode process an earlier
  Host left alive before it starts one (:meth:`ProcessRunner.wait_for_orphans`): never two episodes of one campaign on
  the card.

Paths and service addresses are constructor arguments everywhere; nothing here reads a campaign of its own accord.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import hashlib
import inspect
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
import weakref
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.rows import RowWriter, workers_asked
from friday_one import report as reports
from friday_one.ahead import Ahead
from friday_one.report import IMAGE_FIELDS, KEY_STRIDE, reads_observation

PRACTICE = "development_practice"
LOOK = "development_collection"
FORMAL_PURPOSES = ("development_revision", "frozen_check")
LEAN_FORMAL_PURPOSES = ("frozen_check",)
"""The purposes a formal run may be recorded lean under: the Curator's runs (``friday_one.curation.gate.PURPOSES``: every
run of a curation experiment is a check of a frozen bundle). A verdict run (``development_revision``) never is; that the
ordinary run, a Proposer's trial and the final verification (checks too) are not is the machine's guard, by role
(``friday_one.machine.HostEpisodes.formal``)."""
RECORD_MODES = ("full", "queued", "lean")
KINDS = ("look", "session", "check")
QUEUE_ROWS = 128
INLINE_ELEMENTS = 64  # friday_agent.rows.INLINE_ELEMENTS: a larger array goes to the archive of its row
HOLDS_FILE = "holds.jsonl"
RUNS_FILE = "runs.jsonl"
OFFLINE_FILE = "offline_scores.jsonl"
SUMMARY_FILE = "summary.json"
PID_SUFFIX = ".pid"
ORPHANS_FILE = "orphans.jsonl"
HOST_GONE_EXIT = 75
"""The exit of an episode's process that found its Host gone before it could be tied to it: it starts nothing."""
HOST = f"{os.getpid()}-{uuid.uuid4().hex[:12]}"
"""This process as a Host, in the pid file of every episode process it starts (a pid alone may be used again)."""
GB = 10**9
"""A GB of a disk floor: 10**9 bytes."""


# ================================================================================ shared objects
@dataclasses.dataclass(frozen=True)
class Start:
    """Where an episode starts: the task, the seed, and optionally a registered case ``(label of the cases, case)``.

    With a case the seed of the case is the one the episode starts from (``skill_round.case_start``); ``seed`` is then
    what the caller knows of it and is not sent.
    """

    task: str
    seed: int
    scene: tuple[str, str] | None = None


@dataclasses.dataclass(frozen=True)
class Run:
    """One episode as the Host holds it.

    ``directory`` is the public record; ``host_dir`` the host's record of it. ``summary`` is the host's summary
    (``run_plan``'s, read from ``host_dir/summary.json``): host-only, never handed to a role; None when the run left
    none (interrupted or cancelled: never judged, never charged, planned again under a new name). ``gpu_wait_s``: the
    seconds the run waited at the GPU gate before its process started (None: no gate, or a run read from its records),
    for a tool's handler to note on its call (``call.note(gpu_wait_s=run.gpu_wait_s)``).
    """

    name: str
    directory: Path
    host_dir: Path
    purpose: str
    start: Start
    valid: bool
    summary: Mapping[str, Any] | None
    gpu_wait_s: float | None = None


@dataclasses.dataclass(frozen=True)
class Verdict:
    """The registered verdict of a formal run: whether the task was completed, and ``met`` / ``violated`` /
    ``undetermined`` for each principle (``principle_1``, ``principle_2``). An invalid run is not assessed."""

    valid: bool
    completed: bool | None
    principles: dict[str, str]


class EpisodeRefused(Exception):
    """No episode was started. ``reasons`` are short words; ``notes`` are for the Host (a refusal of a hand-over's
    static checks is about the source only and can go back to its writer)."""

    def __init__(self, reasons: Sequence[str], notes: Sequence[str] = (), *, gpu_wait_s: float | None = None) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = tuple(reasons)
        self.notes = tuple(notes)
        self.gpu_wait_s = gpu_wait_s  # what was waited at the GPU gate before the refusal, if anything


class ScoringIncomplete(Exception):
    """A formal run has no complete evaluation on record: it is scored again before it is read."""


def public_digest(run: Run, *, stride: int = KEY_STRIDE) -> dict[str, Any]:
    """What a role is told of ``run``: the report of :mod:`friday_one.report`, made from its public record only."""
    return reports.practice_report(run.directory, name=run.name, stride=stride)


# ================================================================================ recorders
def array_of(array: Any) -> dict[str, Any]:
    """An array as the record names one it does not keep: its type, its shape and the SHA-256 of its data (``$array_of``,
    the form the record already uses for the large arrays of a provider's request)."""
    value = np.asarray(array)
    return {"$array_of": value.dtype.str, "shape": list(value.shape), "sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}


def _fields(value: Any) -> dict[str, Any] | None:
    """A data class as the record writes it (``$type`` and its fields), a mapping as a dict; None for anything else."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"$type": type(value).__name__, **{field.name: getattr(value, field.name) for field in dataclasses.fields(value)}}
    if isinstance(value, Mapping):
        return dict(value)
    return None


def lean_observation(observation: Any) -> Any:
    """The observation of a step with the images of each camera as their digests (:func:`array_of`); every other value as it was."""
    fields = _fields(observation)
    if fields is None or not isinstance(fields.get("cameras"), Mapping):
        return observation
    cameras = {}
    for name, camera in fields["cameras"].items():
        told = _fields(camera)
        if told is None:
            cameras[name] = camera
            continue
        for key, value in list(told.items()):
            if isinstance(value, np.ndarray) and (key in IMAGE_FIELDS or value.size > INLINE_ELEMENTS):
                told[key] = array_of(value)
        cameras[name] = told
    fields["cameras"] = cameras
    return fields


class LeanRecorder:
    """The recorder of a practice run: every row and every value, the camera images of a step only at its key steps.

    A key step (design §5) is the last step of each tool call that sent steps (so the start and the end of every motion
    call), the last step of the episode, every step that a monitor, a feature or a segmentation that answered read, and
    every ``stride``-th step; the reset keeps its images always. Elsewhere the images of a step row are written as their
    type, shape and digest (:func:`lean_observation`), so a lean record and a full record of the same execution have
    the same rows, the same values and the same digests of every image (:func:`friday_one.report.key_steps` is the same
    rule read from a record).

    Whether a step is a key step is known only from the rows after it: the newest step row is held, with the rows that
    follow it, until the next step row, the end of the episode or :meth:`close`; then they are handed on in their order.
    A row the inner recorder refuses is therefore raised on a later row of the episode, which ends it as any refused
    row does; the record of such a run is not complete, as it is not under the recorder it replaces.
    """

    def __init__(self, inner: Any, *, stride: int = KEY_STRIDE, depth_as_integers: bool = False) -> None:
        if type(stride) is not int or stride < 1:
            raise ValueError("the stride of key steps is a positive number of control steps")
        self._inner = inner
        self._ahead = None
        if depth_as_integers and isinstance(getattr(inner, "_writer", None), RowWriter):
            self._ahead = Ahead(0, depth_as_integers=True)  # no thread: nothing waits here, only the form of the depth maps is another
            self._ahead.serve(inner._writer)  # noqa: SLF001 - as the queued recorder does
        self._stride = stride
        self._held: Mapping[str, Any] | None = None
        self._key = False
        self._after: list[tuple[str, Mapping[str, Any]]] = []
        self.kept_steps: list[int] = []
        self.lean_steps: list[int] = []

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self._flush(last=True)
        self._inner.on_reset(row)

    def on_step(self, row: Mapping[str, Any]) -> None:
        if self._held is not None:
            if self._held.get("call_index") != row.get("call_index"):
                self._key = True  # the held step ends its call
            self._flush(last=False)
        self._held, self._key = row, int(row.get("step_index") or 0) % self._stride == 0

    def on_monitor(self, row: Mapping[str, Any]) -> None:
        self._later("on_monitor", row, reads=True)

    def on_event(self, row: Mapping[str, Any]) -> None:
        self._later("on_event", row, reads=reads_observation(row))
        if row.get("event") == "episode_end":
            self._flush(last=True)  # nothing public is written after this row

    def _later(self, method: str, row: Mapping[str, Any], *, reads: bool) -> None:
        if self._held is None:
            getattr(self._inner, method)(row)
            return
        self._key = self._key or reads
        self._after.append((method, row))

    def _flush(self, *, last: bool) -> None:
        held, after, key = self._held, self._after, self._key or last
        self._held, self._after, self._key = None, [], False
        if held is None:
            for method, row in after:
                getattr(self._inner, method)(row)
            return
        if key:
            self.kept_steps.append(int(held["step_index"]))
            self._inner.on_step(held)
        else:
            self.lean_steps.append(int(held["step_index"]))
            self._inner.on_step({**held, "observation": lean_observation(held["observation"])} if "observation" in held else held)
        for method, row in after:
            getattr(self._inner, method)(row)

    def close(self) -> None:
        try:
            self._flush(last=True)
        finally:
            close = getattr(self._inner, "close", None)
            if close is not None:
                close()


def _snapshot(value: Any) -> Any:
    """The containers of a row copied (not its arrays and not its data classes): what is queued is what was handed over."""
    if isinstance(value, Mapping):
        return {key: _snapshot(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_snapshot(item) for item in value]
    if isinstance(value, tuple) and not hasattr(value, "_fields"):
        return tuple(_snapshot(item) for item in value)
    return value


def array_bytes(value: Any) -> int:
    """The bytes of the arrays a row holds (in mappings, sequences and data classes): what a queued row keeps alive.
    An array two rows share is counted with each."""
    if isinstance(value, np.ndarray):
        return int(value.nbytes)
    if isinstance(value, Mapping):
        return sum(array_bytes(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return sum(array_bytes(item) for item in value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return sum(array_bytes(getattr(value, field.name)) for field in dataclasses.fields(value))
    return 0


class QueuedRecorder:
    """Today's recorder behind a bounded queue and one writing thread: the same rows, in the same order, the same bytes.

    The same bytes on one condition: a row's containers are copied when it is handed over (``_snapshot``) and its arrays
    are not, so an array the episode changes in place after handing it over would be written as changed. The episode's
    observations are new arrays at every step; a check on this host showed it: a queued record
    differs from a full one only as two full records of two processes differ (the renderer's noise, within
    ``deploy/checks/one_gpu_smoke.py``'s ``RENDERER_BOUND``).

    The episode hands a row over and goes on; the thread writes it with ``inner``. While a row waits its arrays are
    compressed already (:mod:`friday_one.ahead`: the same bytes; ``ahead``: how many threads, by default as many as the
    framework's writer may use). ``depth_as_integers``: depth maps are stored as the integers they were computed from and read
    back bit for bit (:mod:`friday_agent.depth_form`; the option ``infra.depth_archive``). With ``capacity`` rows waiting the
    episode waits for room. The queue is drained, and what the thread could not write is raised, at the reset and at the
    end of the episode (``episode_end``: nothing public is written after it), so that a record that could not be written
    ends the episode and shows in its report as it does under the recorder it replaces; between those points a refusal
    is raised on the next row handed over. :meth:`close` drains, ends the thread and closes ``inner``. Adopted for formal
    runs only behind the replay test of ``tests/unit/test_one_episodes_recorders.py``.
    """

    def __init__(self, inner: Any, *, capacity: int = QUEUE_ROWS, drain_on: Sequence[str] = ("episode_end",), ahead: int | None = None,
                 depth_as_integers: bool = False) -> None:
        if type(capacity) is not int or capacity < 1:
            raise ValueError("the queue of a recorder holds at least one row")
        self._inner = inner
        writer = getattr(inner, "_writer", None)
        self._ahead: Ahead | None = None
        if isinstance(writer, RowWriter):  # the framework's own: what it asks its threads for can be made while a row waits
            self._ahead = Ahead(workers_asked(ahead), depth_as_integers=depth_as_integers)
            self._ahead.serve(writer)
        self._queue: queue.Queue[Any] = queue.Queue(maxsize=capacity)
        self._drain_on = tuple(drain_on)
        self._failure: BaseException | None = None
        self._told = False
        self._closed = False
        self.waited_s = 0.0  # how long the episode waited for room in the queue, in all
        self.most_waiting = 0
        self.waiting_bytes = 0  # the bytes of the arrays the rows in the queue hold now, and the most they held
        self.most_waiting_bytes = 0
        self._bytes_lock = threading.Lock()
        self._thread = threading.Thread(target=self._write, name="friday-one-queued-recorder", daemon=True)
        self._thread.start()

    def _write(self) -> None:
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                method, row, size, offered = item
                try:
                    getattr(self._inner, method)(row)
                except BaseException as error:  # noqa: BLE001 - raised to the episode at its next row
                    if self._failure is None:
                        self._failure = error
                finally:
                    if self._ahead is not None:
                        self._ahead.release(offered)
                with self._bytes_lock:
                    self.waiting_bytes -= size
            finally:
                self._queue.task_done()

    def _raise(self) -> None:
        if self._failure is not None and not self._told:
            self._told = True
            raise self._failure

    def _put(self, method: str, row: Mapping[str, Any], *, drain: bool) -> None:
        if self._closed:
            raise RuntimeError("the recorder is closed")
        self._raise()
        size = array_bytes(row)
        with self._bytes_lock:
            self.waiting_bytes += size
            self.most_waiting_bytes = max(self.most_waiting_bytes, self.waiting_bytes)
        row = _snapshot(row)
        item = (method, row, size, [] if self._ahead is None else self._ahead.offer(row))
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            began = time.perf_counter()
            self._queue.put(item)
            self.waited_s += time.perf_counter() - began
        self.most_waiting = max(self.most_waiting, self._queue.qsize())
        if drain:
            self.drain()

    def drain(self) -> None:
        """Wait until every row handed over is written; raise what could not be written, once."""
        self._queue.join()
        self._raise()

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self._put("on_reset", row, drain=True)

    def on_step(self, row: Mapping[str, Any]) -> None:
        self._put("on_step", row, drain=False)

    def on_monitor(self, row: Mapping[str, Any]) -> None:
        self._put("on_monitor", row, drain=False)

    def on_event(self, row: Mapping[str, Any]) -> None:
        self._put("on_event", row, drain=row.get("event") in self._drain_on)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._queue.put(None)
            self._thread.join()
            if self._ahead is not None:
                self._ahead.close()
        finally:
            close = getattr(self._inner, "close", None)
            if close is not None:
                close()
        self._raise()


def recorder_of(mode: str, *, stride: int = KEY_STRIDE, capacity: int = QUEUE_ROWS, made: list[Any] | None = None,
                depth_as_integers: bool = False) -> Callable[[Path, Path], Any] | None:
    """What ``run_plan(build_recorder=…)`` is given for a record mode: None for ``full`` (today's recorder, unchanged).

    ``made``: a list the queued or lean recorder is appended to when it is built, for what it tells afterwards
    (:func:`recorder_stats`).
    """
    if mode not in RECORD_MODES:
        raise ValueError(f"a record mode is one of {RECORD_MODES}")
    if mode == "full":
        return None

    def build(public_dir: Path, host_dir: Path) -> Any:
        from friday_agent.recording import TIMING_FILE, DiskPublicRecorder, TimedPublicRecorder

        inner = DiskPublicRecorder(public_dir)
        middle = LeanRecorder(inner, stride=stride, depth_as_integers=depth_as_integers) if mode == "lean" else QueuedRecorder(inner, capacity=capacity, depth_as_integers=depth_as_integers)
        if made is not None:
            made.append(middle)
        # The host's clock of each row is taken as the episode hands it over, as it is by the recorder these replace.
        return TimedPublicRecorder(middle, Path(host_dir) / TIMING_FILE)

    return build


def recorder_stats(mode: str, made: Sequence[Any]) -> dict[str, Any]:
    """What the recorder of one episode tells of itself, with the peak memory of the process (host-only, for the Host's checks)."""
    import resource

    told: dict[str, Any] = {"mode": mode, "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    for middle in made:
        if isinstance(middle, QueuedRecorder):
            told.update(capacity=middle._queue.maxsize, most_waiting=middle.most_waiting, most_waiting_mib=round(middle.most_waiting_bytes / 2**20, 3),
                        waited_s=round(middle.waited_s, 6), arrays_made_ahead=0 if middle._ahead is None else middle._ahead.taken,
                        depths_as_integers=0 if middle._ahead is None else middle._ahead.depths_as_integers)
        elif isinstance(middle, LeanRecorder):
            told.update(kept_steps=len(middle.kept_steps), lean_steps=len(middle.lean_steps), depths_as_integers=0 if middle._ahead is None else middle._ahead.depths_as_integers)
    return told


def run_facts(directory: Path | str | None) -> dict[str, Any]:
    """Two recorded facts of a run, from its public record, for its step in the task's log: what its monitor did
    (:func:`friday_one.monitor_dry.health_of`) and how many calls of the perception and motion services it made and how
    many of them raised (a service that failed, not one that answered it found nothing or no path). They decide nothing:
    a run stays valid or not as before. {} for a run without a record."""
    record = None if directory is None else Path(directory) / "record.jsonl"
    if record is None or not record.is_file():
        return {}
    from friday_one import monitor_dry

    calls, raised = 0, {}
    with open(record, encoding="utf-8") as stream:
        for line in stream:
            if '"provider_call"' not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("event") == "provider_call":
                calls += 1
                if row.get("raised"):
                    name = f"{row.get('provider')}.{row.get('method')}"
                    raised[name] = raised.get(name, 0) + 1
    return {"monitor": monitor_dry.health_of(record.parent), "services": {"calls": calls, "raised": raised}}


# ================================================================================ the GPU gate
def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def nvidia_free_mib(gpu: str = "0") -> int | None:
    """The free memory of one GPU in MiB, as ``nvidia-smi`` tells it; None when it cannot be read."""
    try:
        told = subprocess.run(["nvidia-smi", "-i", gpu, "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=30, check=False)
        return int(float(told.stdout.strip().splitlines()[0])) if told.returncode == 0 else None
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def locked_inodes(proc_locks: Path = Path("/proc/locks")) -> set[tuple[int, int, int]]:
    """The (major, minor, inode) of every file that holds a lock now, read from ``/proc/locks``: nothing is opened or locked."""
    found: set[tuple[int, int, int]] = set()
    try:
        lines = proc_locks.read_text(encoding="utf-8").splitlines()
    except OSError:
        return found
    for line in lines:
        for part in line.split():
            pieces = part.split(":")
            if len(pieces) == 3:
                try:
                    found.add((int(pieces[0], 16), int(pieces[1], 16), int(pieces[2])))
                except ValueError:
                    continue
                break
    return found


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


@dataclasses.dataclass(frozen=True)
class Readings:
    """What the gate read at one ask. Every list names what holds the GPU by the place it was read at."""

    waiting: tuple[str, ...]  # live markers of episodes that wait at another campaign's gate
    running: tuple[str, ...]  # campaigns whose driver says it runs episodes now
    evaluating: tuple[str, ...]  # evaluation runners that run a slot now
    queued: tuple[str, ...]  # queues of other experiments that hold or ask for the GPU
    locked: tuple[str, ...]  # lock files that are held now
    free_mib: int | None
    operator_hold: bool
    disk_free_gb: float | None = None  # free space of the filesystem runs are recorded on, in GB of 10**9 bytes; None: not read
    disk_floor_gb: float | None = None  # the floor it is held to; None: the gate was given no place to read
    disk_reserve_gb: float = 0.0  # what the filesystem is expected to lose, to every writer on it, before an episode started now has ended (DiskWatch)


def disk_free_bytes(path: Path) -> int:
    """The free space of the filesystem ``path`` is on (of its nearest existing directory): one ``statvfs``, no walk."""
    import shutil

    place = Path(path)
    while not place.exists() and place != place.parent:
        place = place.parent
    return int(shutil.disk_usage(place).free)


def bytes_of(directory: Path) -> int:
    """What one run's directory takes on disk (blocks, not lengths); milliseconds for the thousand files of a formal run. Kept with
    the run (``runs.jsonl``), so that what a campaign takes is a sum of lines and never a walk of its runs."""
    total = 0
    for folder, _folders, names in os.walk(directory):
        for name in names:
            try:
                total += os.lstat(os.path.join(folder, name)).st_blocks * 512
            except OSError:
                continue
    return total


def disk_reasons(readings: Readings) -> list[str]:
    """``disk_below:<floor>`` while the free space of the runs' filesystem is under the floor, ``disk_not_readable`` when
    it could not be read; nothing when the gate reads no disk. An episode waits for these as for the others."""
    if readings.disk_floor_gb is None:
        return []
    if readings.disk_free_gb is None:
        return ["disk_not_readable"]
    if readings.disk_free_gb < readings.disk_floor_gb:
        return [f"disk_below:{readings.disk_floor_gb:g}"]
    if readings.disk_free_gb - readings.disk_reserve_gb < readings.disk_floor_gb:
        return [f"disk_reserve_below:{readings.disk_floor_gb:g}"]
    return []


class DiskWatch:
    """What the filesystem of the runs is expected to lose before an episode that starts now has ended, so that the floor holds at
    its end and not only at its start. Read from the free space the gate reads anyway (``holds.jsonl`` keeps every ask's), which
    falls with every writer of the filesystem, the campaigns beside this one and their unfinished episodes included. No
    directory is walked: a walk of the runs takes many minutes.

    ``reserve_gb``: one record of this campaign (:data:`RECORD_GB`) and the loss of :data:`EPISODE_S` at the rate of the last
    :data:`WINDOW_S`. ``rate_gb_h`` is None before two readings a quarter of an hour apart; space that was freed gives 0."""

    RECORD_GB = 18.5  # 4,500 control steps, an episode's budget, at the most a recorded step took; every record so far is well below it
    EPISODE_S = 1_800.0  # the longest an episode may take from the gate to its end
    WINDOW_S = 6 * 3_600.0
    APART_S = 900.0
    TAIL_BYTES = 1 << 20

    def __init__(self, holds: Path | None = None) -> None:
        self._seen: list[tuple[float, float]] = []
        if holds is not None and Path(holds).is_file():
            with open(holds, "rb") as stream:
                stream.seek(0, os.SEEK_END)
                stream.seek(max(0, stream.tell() - self.TAIL_BYTES))
                lines = stream.read().decode("utf-8", errors="replace").split("\n")
            for line in lines:
                try:
                    told = json.loads(line)
                    self.saw(float(told["asked"]), float(told["disk_free_gb"]))
                except (KeyError, TypeError, ValueError):
                    continue  # the first line cut by the tail, a line of before the floor, an ask that read no disk

    def saw(self, at: float, free_gb: float | None) -> None:
        if free_gb is None:
            return
        self._seen.append((at, free_gb))
        if self._seen[0][0] < at - self.WINDOW_S:
            self._seen = [item for item in self._seen if item[0] >= at - self.WINDOW_S]

    def rate_gb_h(self) -> float | None:
        if not self._seen or self._seen[-1][0] - self._seen[0][0] < self.APART_S:
            return None
        (first, was), (last, now) = self._seen[0], self._seen[-1]
        return max(0.0, (was - now) / (last - first) * 3_600.0)

    def reserve_gb(self) -> float:
        return round(self.RECORD_GB + (self.rate_gb_h() or 0.0) * self.EPISODE_S / 3_600.0, 3)


def default_policy(readings: Readings, *, needed_mib: int = 40_000) -> list[str]:
    """Why an episode of Friday 1.0 waits now (empty: it may start). The lowest priority on the card: everybody else first."""
    why = [f"waits_at_its_gate:{name}" for name in readings.waiting]
    why += [f"runs_episodes:{name}" for name in readings.running]
    why += [f"evaluation_runs:{name}" for name in readings.evaluating]
    why += [f"queue_busy:{name}" for name in readings.queued]
    why += [f"lock_held:{name}" for name in readings.locked]
    if readings.free_mib is None:
        why.append("gpu_not_readable")
    elif readings.free_mib < needed_mib:
        why.append(f"free_below:{needed_mib}")
    why += disk_reasons(readings)
    if readings.operator_hold:
        why.append("operator_hold")
    return why


class GateWait:
    """One run's wait at the GPU gate, readable while it goes on: ``asked`` when the gate took the request (the gate's
    own clock, ``time.time``), ``ended`` when it let the run through (``started``) or gave up (cancelled); None before.
    A tool call that waits on a run notes the part of its own time the run spent here (``gpu_wait_s``), as it ends."""

    def __init__(self, name: str, asked: float) -> None:
        self.name, self.asked = name, float(asked)
        self.started: float | None = None
        self.ended: float | None = None

    def until(self, now: float) -> float:
        return now if self.ended is None else min(now, self.ended)

    def overlap(self, since: float, until: float) -> float:
        """Seconds of ``[since, until]`` the run waited at the gate."""
        return max(0.0, self.until(until) - max(float(since), self.asked))

    def length(self, now: float) -> float:
        """Seconds the run waited at the gate up to ``now`` (all of its wait once it ended)."""
        return max(0.0, self.until(now) - self.asked)

    def close(self, line: Mapping[str, Any] | None, now: float) -> None:
        """The wait as the gate's line tells it (``started``, ``waited_s``: started less asked), or ended ``now``."""
        line = line or {}
        waited, started = line.get("waited_s"), line.get("started")
        if isinstance(waited, (int, float)) and isinstance(started, (int, float)):
            self.asked, self.started, self.ended = float(started) - float(waited), float(started), float(started)
        elif isinstance(waited, (int, float)):
            self.ended = self.asked + float(waited)
        else:
            self.ended = float(now)


_GATE_WAITS: weakref.WeakKeyDictionary[threading.Thread, list[GateWait]] = weakref.WeakKeyDictionary()
_GATE_LOCK = threading.Lock()
_GATE_KEPT = 64  # the waits kept per thread: a thread of a ticket or of a question asks for a few runs


def _gate_wait_begun(name: str, asked: float) -> GateWait:
    told = GateWait(name, asked)
    with _GATE_LOCK:
        waits = _GATE_WAITS.setdefault(threading.current_thread(), [])
        waits.append(told)
        del waits[:-_GATE_KEPT]
    return told


def wait_at_gate(gate: Any, name: str, *, cancelled: Callable[[], bool] | None = None, clock: Callable[[], float] = time.time) -> dict[str, Any]:
    """``gate.wait`` for the run ``name``; meanwhile the wait is readable by the thread that asked (:func:`gate_waits`):
    the gate gives it its own ``asked`` when it takes a ``told`` (:class:`GpuGate`), and its line closes it."""
    waiting = _gate_wait_begun(name, clock())
    line = None
    try:
        line = gate.wait(name, cancelled=cancelled, **({"told": waiting} if _takes_told(gate) else {}))
    finally:
        waiting.close(line, clock())
    return line


def gate_waits(thread: threading.Thread | None) -> list[GateWait]:
    """The waits at the GPU gate of the runs ``thread`` asked :class:`Episodes` for, in order, the one going on included."""
    if thread is None:
        return []
    with _GATE_LOCK:
        return list(_GATE_WAITS.get(thread, ()))


def gate_seconds(thread: threading.Thread | None, since: float, until: float) -> tuple[float, float] | None:
    """Of the runs ``thread`` asked for: the seconds of ``[since, until]`` they waited at the GPU gate, and all they
    waited up to ``until``; None when none of them went through a gate (no gate, or not asked yet)."""
    waits = gate_waits(thread)
    if not waits:
        return None
    return sum(wait.overlap(since, until) for wait in waits), sum(wait.length(until) for wait in waits)


class GpuGate:
    """Friday 1.0's own gate before an episode on the GPU (design §5; operations study §2.3).

    It reads, and never writes, what the others on the card leave: the markers of episodes waiting at a campaign's gate
    (``<campaign>/runner/waiting/<who>-<pid>.json``, counted only while that process lives, never removed), a campaign
    driver's ``arm/state.json`` (phase ``episode``, younger than ``stale_s``, its driver alive), an evaluation runner's
    ``evaluation/runner-state.json`` (phase ``slot`` or ``replicate``, younger than ``slot_stale_s``, its process alive),
    the queues of other experiments (a non-empty directory), lock files (held, as ``/proc/locks`` tells, without
    opening them) and the free memory of the card, read again ``confirm_s`` later before an episode starts. A file
    ``hold_file`` of the operator holds every episode. Given ``disk`` (the run root) and ``disk_floor_gb``, every
    reading also takes the free space of that filesystem (``disk_free``: one ``statvfs``, no walk), and the policy waits
    while it is under the floor (:func:`disk_reasons`). ``policy`` turns the readings into reasons (default:
    :func:`default_policy`). Every ask, held or not, is one line of ``holds.jsonl``: when it asked and started, how long
    it waited and for what (seconds by reason), and the free memory and disk it started on. Nothing is started here.
    """

    def __init__(
        self,
        holds: Path,
        *,
        campaigns: Mapping[str, Path] | None = None,
        evaluations: Mapping[str, Path] | None = None,
        queues: Mapping[str, Path] | None = None,
        locks: Mapping[str, Path] | None = None,
        hold_file: Path | None = None,
        needed_mib: int = 40_000,
        every_s: float = 10.0,
        confirm_s: float = 2.0,
        stale_s: float = 6 * 3600.0,
        slot_stale_s: float = 4 * 3600.0,
        policy: Callable[[Readings], list[str]] | None = None,
        free_mib: Callable[[], int | None] = nvidia_free_mib,
        disk: Path | None = None,
        disk_floor_gb: float | None = None,
        disk_free: Callable[[Path], int] = disk_free_bytes,
        alive: Callable[[int], bool] = pid_alive,
        proc_locks: Path = Path("/proc/locks"),
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.holds = Path(holds)
        self.campaigns = dict(campaigns or {})
        self.evaluations = dict(evaluations or {})
        self.queues = dict(queues or {})
        self.locks = dict(locks or {})
        self.hold_file = hold_file
        self.needed_mib = needed_mib
        self.every_s, self.confirm_s = every_s, confirm_s
        self.stale_s, self.slot_stale_s = stale_s, slot_stale_s
        self.policy = policy if policy is not None else (lambda readings: default_policy(readings, needed_mib=needed_mib))
        self._free_mib, self._alive, self._proc_locks = free_mib, alive, proc_locks
        self._clock, self._sleep = clock, sleep
        if (disk is None) != (disk_floor_gb is None):
            raise ValueError("a gate reads the free disk of a place against a floor: both or neither")
        self.disk, self.disk_floor_gb, self._disk_free = None if disk is None else Path(disk), None if disk_floor_gb is None else float(disk_floor_gb), disk_free
        self.watch = None if disk is None else DiskWatch(self.holds)

    # ---------------------------------------------------------------- reading
    def _waiting(self) -> list[str]:
        found = []
        for name, home in self.campaigns.items():
            for path in sorted((Path(home) / "runner" / "waiting").glob("*-*.json")):
                try:
                    pid = int(path.stem.rsplit("-", 1)[-1])
                except ValueError:
                    continue
                if self._alive(pid):
                    found.append(f"{name}/{path.stem}")
        return found

    def _running(self) -> list[str]:
        found = []
        for name, home in self.campaigns.items():
            told = _json(Path(home) / "arm" / "state.json")
            if not isinstance(told, Mapping) or told.get("phase") != "episode":
                continue
            try:
                if self._clock() - float(told.get("time") or 0) > self.stale_s:
                    continue
            except (TypeError, ValueError):
                continue
            pid = told.get("driver_pid")
            if isinstance(pid, int) and not isinstance(pid, bool) and not self._alive(pid):
                continue
            found.append(name)
        return found

    def _evaluating(self) -> list[str]:
        found = []
        for name, home in self.evaluations.items():
            told = _json(Path(home) / "evaluation" / "runner-state.json")
            if not isinstance(told, Mapping) or told.get("phase") not in ("slot", "replicate"):
                continue
            try:
                if self._clock() - float(told.get("time") or 0) > self.slot_stale_s:
                    continue
            except (TypeError, ValueError):
                continue
            pid = told.get("pid")
            if isinstance(pid, int) and not isinstance(pid, bool) and not self._alive(pid):
                continue
            found.append(name)
        return found

    def _queued(self) -> list[str]:
        found = []
        for name, directory in self.queues.items():
            try:
                if any(Path(directory).iterdir()):
                    found.append(name)
            except OSError:
                continue
        return found

    def _locked(self) -> list[str]:
        held = locked_inodes(self._proc_locks) if self.locks else set()
        found = []
        for name, path in self.locks.items():
            try:
                status = os.stat(path)
            except OSError:
                continue  # no lock file: nobody holds it
            if (os.major(status.st_dev), os.minor(status.st_dev), status.st_ino) in held:
                found.append(name)
        return found

    def readings(self) -> Readings:
        free_gb = self._disk_free_gb()
        if self.watch is not None:
            self.watch.saw(self._clock(), free_gb)
        return Readings(
            waiting=tuple(self._waiting()),
            running=tuple(self._running()),
            evaluating=tuple(self._evaluating()),
            queued=tuple(self._queued()),
            locked=tuple(self._locked()),
            free_mib=self._free_mib(),
            operator_hold=self.hold_file is not None and Path(self.hold_file).exists(),
            disk_free_gb=free_gb,
            disk_floor_gb=self.disk_floor_gb,
            disk_reserve_gb=0.0 if self.watch is None else self.watch.reserve_gb(),
        )

    def _disk_free_gb(self) -> float | None:
        if self.disk is None:
            return None
        try:
            return round(self._disk_free(self.disk) / GB, 3)
        except OSError:
            return None

    # ---------------------------------------------------------------- waiting
    def wait(self, what: str, *, cancelled: Callable[[], bool] | None = None, told: GateWait | None = None) -> dict[str, Any]:
        """Wait until an episode of Friday 1.0 may start, and say so in ``holds.jsonl``. ``started`` is None when cancelled.
        ``told``: the run's :class:`GateWait`, given the gate's own ``asked`` at once (read while the run waits)."""
        asked = self._clock()
        if told is not None:
            told.asked = asked
        by_reason: dict[str, float] = {}
        last = asked
        readings = self.readings()
        while True:
            reasons = self.policy(readings)
            if not reasons:
                self._sleep(self.confirm_s)  # once more a moment later: a batch of somebody ahead that was starting is seen first
                now = self._clock()
                readings = self.readings()
                reasons = self.policy(readings)
                if not reasons:
                    break
                last = now
            if cancelled is not None and cancelled():
                return self._told(what, asked, None, by_reason, readings, cancelled=True)
            self._sleep(self.every_s)
            now = self._clock()
            for reason in reasons:
                by_reason[reason] = by_reason.get(reason, 0.0) + (now - last)
            last = now
            readings = self.readings()
        return self._told(what, asked, self._clock(), by_reason, readings, cancelled=False)

    def _told(self, what: str, asked: float, started: float | None, by_reason: Mapping[str, float], readings: Readings, *, cancelled: bool) -> dict[str, Any]:
        line = {
            "kind": "gpu",
            "what": what,
            "asked": asked,
            "started": started,
            "waited_s": (started if started is not None else self._clock()) - asked,
            "held": bool(by_reason),
            "by_reason": {key: round(value, 3) for key, value in sorted(by_reason.items())},
            "free_mib": readings.free_mib,
            "disk_free_gb": readings.disk_free_gb,
            "readings": {key: list(value) if isinstance(value, tuple) else value for key, value in dataclasses.asdict(readings).items()},
            "cancelled": cancelled,
        }
        append_line(self.holds, line)
        return line


def _takes_told(gate: Any) -> bool:
    try:
        return "told" in inspect.signature(gate.wait).parameters
    except (TypeError, ValueError):
        return False


def append_line(path: Path, value: Mapping[str, Any], *, text: str | None = None) -> None:
    """One JSON line appended to a host-only file by a single write (``text``: the line as it stands, for a file of another
    writing). Where the file's last line has no end, a write of it was cut (a kill, a full disk): it is ended first, so that
    what is left of it is a line of its own, which readers pass over, and is never joined to this one."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    line = (json.dumps(value, sort_keys=True, allow_nan=False, default=str) if text is None else text) + "\n"
    descriptor = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        size = os.fstat(descriptor).st_size
        cut = size > 0 and os.pread(descriptor, 1, size - 1) != b"\n"
        data = memoryview((("\n" if cut else "") + line).encode("utf-8"))
        while data:  # one write, but where the disk took a part of it
            data = data[os.write(descriptor, data):]
    finally:
        os.close(descriptor)


# ================================================================================ one episode, as its process runs it
@dataclasses.dataclass(frozen=True)
class Request:
    """What one episode is: the Host's side of it; where it runs is the runner's (paths, services, the ledger)."""

    name: str
    kind: str  # look | session | check
    purpose: str
    plan: str  # the task's plan of libero_episode.plans(): task, layout, look-only program
    seed: int | None = None
    case: tuple[str, str] | None = None
    session: str | None = None  # a development-session directory host_only/dev/<session> (kind session)
    label: str | None = None  # the label of the frozen bundle (kind check); None: frozen.json
    record: str = "full"
    max_steps: int | None = None  # control steps after the reset at most (a practice run's quota); None: the campaign's
    ordering: str = "guided"
    record_shared_calls: bool = True
    handed: str | None = None  # 1.0.1, ``evidence.handed_at: run``: the SHA-256 of what the planner is handed at the start (``host_only/handed/<sha256>.json``)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"a request is of one of the kinds {KINDS}")
        if self.record not in RECORD_MODES:
            raise ValueError(f"a record mode is one of {RECORD_MODES}")
        if self.kind == "session" and self.purpose not in (PRACTICE, "development_revision"):
            raise ValueError("a session's hand-over runs as a practice run or as a development revision")
        if self.kind == "check" and self.purpose != "frozen_check":
            raise ValueError("a check of a frozen bundle has the purpose frozen_check")
        if self.kind == "look" and self.purpose != LOOK:
            raise ValueError("a look has the purpose development_collection")
        if self.kind == "session" and (not self.session or not self.session.isalnum()):
            raise ValueError("a session is named by letters and digits")
        if self.max_steps is not None and (type(self.max_steps) is not int or self.max_steps < 1):
            raise ValueError("max_steps is a positive number of control steps")

    def to_json(self) -> dict[str, Any]:
        told = {**dataclasses.asdict(self), "case": None if self.case is None else list(self.case)}
        if told["handed"] is None:
            del told["handed"]  # a request that hands nothing is written as Friday 1.0 wrote it
        return told

    @classmethod
    def from_json(cls, told: Mapping[str, Any]) -> Request:
        fields = dict(told)
        if fields.get("case") is not None:
            fields["case"] = tuple(fields["case"])
        return cls(**fields)


class Unplanned(Exception):
    """No plan could be made for a request (an unseen start, no frozen bundle, a hand-over its static checks refuse)."""

    def __init__(self, reasons: Sequence[str], notes: Sequence[str] = ()) -> None:
        super().__init__("; ".join(reasons))
        self.reasons, self.notes = tuple(reasons), tuple(notes)


def plan_of(request: Request, *, run_root: Path, config_dir: Path, campaign: Mapping[str, Any], ledger_file: Path, motion_checks: Mapping[str, str] | None = None) -> tuple[Any, Any]:
    """The plan of ``request`` and its feature limits, made by the functions ``development.main`` and ``look.py`` use. ``motion_checks``:
    the options of the motion tools away from their default (1.0.1), which every program is planned with; a look asks no motion tool."""
    from friday_agent import development as dev
    from friday_agent.features import FeatureLimits
    from friday_agent.isolation.planner import Bounds
    from friday_agent.libero_episode import plans
    from friday_agent.rehearsal import places
    from friday_agent.skill_round import case_start

    where = places(run_root, config_dir, ledger_file)
    known = plans()
    if request.plan not in known:
        raise Unplanned(("no_such_plan",), (f"{request.plan} is not a plan of libero_episode.plans()",))
    seed_plan = dataclasses.replace(known[request.plan], **dev.episode_limits(campaign))
    bounds = Bounds.from_mapping(campaign["skill_search"]["bounds"])
    try:
        if request.kind == "look":
            # deploy/host/look.py: the task's look-only plan from the start, with the campaign's limits; no service is asked.
            start = {"seed": request.seed} if request.case is None else case_start(where.host_only, request.case[0], request.case[1], groups=("development",))["start"]
            plan = dataclasses.replace(seed_plan, name=request.name, **start)
            features = None
        else:
            seed_plan = dataclasses.replace(seed_plan, **dev.execution_fields(campaign), motion_checks=motion_checks)
            features = FeatureLimits.of_campaign(campaign)
            seed = None if request.case is not None else request.seed
            if request.kind == "session":
                plan = dev.revision_plan(where, session=request.session, name=request.name, seed_plan=seed_plan, seed=seed, case=request.case, ordering=request.ordering, bounds=bounds)
                if request.purpose == PRACTICE:
                    plan = dataclasses.replace(plan, purpose=PRACTICE, note=plan.note + " (a practice run of its actor)")
                session_dir = where.host_only / "dev" / request.session
                handover = _json(session_dir / "handover.json")
                tool_names = (handover.get("tool_names") if isinstance(handover, Mapping) else None) or dev._real_documentation(seed_plan)[1]
                refusals = dev.hand_over_refusals(plan, tool_names) + dev.account_refusals(session_dir, plan) + dev.shared_refusals(where, request.session)
                if refusals:
                    # As development.main: no episode is spent on a program that cannot run; what is wrong goes back to its writer.
                    dev._private_json(session_dir / "program_refused.json", {"episode": request.name, "refusal": "\n".join(refusals)})
                    raise Unplanned(("program_rejected_before_the_reset",), refusals)
            else:
                plan = dev.check_plan(where, seed=seed, name=request.name, seed_plan=seed_plan, label=request.label, case=request.case, ordering=request.ordering, bounds=bounds)
    except ValueError as refused:
        raise Unplanned(("no_episode_is_planned",), (str(refused),)) from None
    if request.max_steps is not None:
        plan = dataclasses.replace(plan, step_budget=min(plan.step_budget, plan.settle_steps + request.max_steps))
    return plan, features


def launch(
    request: Request,
    *,
    run_root: Path,
    config_dir: Path,
    campaign: Mapping[str, Any],
    ledger: Any,
    services: Mapping[str, str | None],
    stride: int = KEY_STRIDE,
    plan_hook: Callable[[Any], Any] | None = None,
    stats_file: Path | None = None,
    depth_as_integers: bool = False,
    motion_checks: Mapping[str, str] | None = None,
    **run_plan_options: Any,
) -> dict[str, Any]:
    """Plan ``request`` and run it with ``libero_episode.run_plan``; the host's summary. What the child process runs.

    Raises :class:`Unplanned` when no plan is made and ``PlanRefused`` when ``run_plan`` refuses one: in both cases no
    reset was made and nothing was entered in the ledger.
    """
    from friday_agent.libero_episode import run_plan

    plan, features = plan_of(request, run_root=Path(run_root), config_dir=Path(config_dir), campaign=campaign, ledger_file=Path(ledger.path), motion_checks=motion_checks)
    if plan_hook is not None:
        plan = plan_hook(plan)
    handed: str | None = None
    if request.handed is not None:  # 1.0.1: what the Host composed for the planner of this run, read by its digest and checked against it
        from friday_agent.isolation.planner import handed_digest

        place = Path(run_root) / "host_only" / "handed" / f"{request.handed}.json"
        try:
            handed = place.read_text(encoding="utf-8")
            same = handed_digest(json.loads(handed)) == request.handed
        except (OSError, ValueError):
            same = False
        if not same:
            raise Unplanned(("what_the_run_is_handed_is_not_what_the_host_composed",), (f"host_only/handed/{request.handed}.json",))
    made: list[Any] = []
    options: dict[str, Any] = {
        "sam3_url": services["sam3"],
        "pyroki_url": services["pyroki"],
        "motion_url": services["motion"],
        "grasp_url": services.get("grasp"),
        "ledger": ledger,
        "feature_limits": features,
        "build_recorder": recorder_of(request.record, stride=stride, made=made, depth_as_integers=depth_as_integers),
        **({"record_shared_calls": True} if request.record_shared_calls and request.kind != "look" else {}),
        **({} if handed is None else {"handed": handed}),
        **run_plan_options,
    }
    try:
        return run_plan(plan, Path(run_root), **options)
    finally:
        if stats_file is not None:
            append_line(Path(stats_file), {"run": request.name, **recorder_stats(request.record, made)})


@dataclasses.dataclass(frozen=True)
class Outcome:
    """How the process of one episode ended. ``refused``: no reset was made, and why; ``cancelled``: it was stopped."""

    exit: int | None
    refused: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    cancelled: bool = False


class ProcessRunner:
    """One process per episode, as ``deploy/friday`` launches ``friday_agent.development episode … --launch``.

    The process is ``python -B -m friday_one.episodes launch REQUEST`` in a cleared environment: ``environment`` as given
    (the deployment's ``run_dev`` sets HOME, PATH, LIBERO_CONFIG_PATH, TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD, MUJOCO_GL,
    PYOPENGL_PLATFORM, EGL_PLATFORM, CUDA_VISIBLE_DEVICES, MUJOCO_EGL_DEVICE_ID, CAP_HARNESS_SAM3_URL, FRIDAY_MOTION_URL
    and, where it has them, FRIDAY_GRASP_URL and FRIDAY_HOST_PLANS) and ``PYTHONPATH`` from ``pythonpath`` (the frozen
    tree's source first). The request, the paths and the services are a host-only file in ``work``; what the process
    prints goes to ``work/<name>.out`` and ``work/<name>.err``. A run that is cancelled is stopped with its whole
    process group (TERM, then KILL after ``grace_s``). ``record_workers``: ``FRIDAY_RECORD_WORKERS`` of a run that is not
    lean (threads only; it changes no byte).

    The child dies with the Host (:func:`take_request`), and while it lives ``work/<name>.pid`` names it and its Host
    (:data:`HOST`); the file goes when the Host has seen it end. A Host started again finds the files an earlier Host
    left, and :meth:`wait_for_orphans` waits, before the gate, until no process they name lives.
    """

    def __init__(
        self,
        *,
        python: Path,
        pythonpath: Sequence[Path],
        environment: Mapping[str, str],
        run_root: Path,
        config_dir: Path,
        campaign_file: Path,
        ledger_file: Path,
        services: Mapping[str, str | None],
        work: Path,
        stride: int = KEY_STRIDE,
        record_workers: int | None = 8,
        depth_as_integers: bool = False,
        motion_checks: Mapping[str, str] | None = None,
        poll_s: float = 1.0,
        grace_s: float = 30.0,
        popen: Callable[..., Any] = subprocess.Popen,
    ) -> None:
        self.python, self.pythonpath, self.environment = Path(python), [Path(path) for path in pythonpath], dict(environment)
        self.run_root, self.config_dir, self.campaign_file, self.ledger_file = Path(run_root), Path(config_dir), Path(campaign_file), Path(ledger_file)
        self.services, self.work, self.stride = dict(services), Path(work), stride
        self.depth_as_integers = bool(depth_as_integers)
        self.motion_checks = dict(motion_checks) if motion_checks else None  # a freeze of a program these runs run reads it here
        self.record_workers, self.poll_s, self.grace_s, self._popen = record_workers, poll_s, grace_s, popen

    def command(self, request_file: Path) -> list[str]:
        return [str(self.python), "-B", "-m", "friday_one.episodes", "launch", str(request_file)]

    def environment_of(self, request: Request) -> dict[str, str]:
        told = {**self.environment, "PYTHONPATH": os.pathsep.join(str(path) for path in self.pythonpath)}
        if self.record_workers is not None and request.record != "lean":
            told["FRIDAY_RECORD_WORKERS"] = str(self.record_workers)
        return told

    def __call__(self, request: Request, *, cancelled: Callable[[], bool] | None = None) -> Outcome:
        self.work.mkdir(parents=True, exist_ok=True, mode=0o700)
        request_file = self.work / f"{request.name}.request.json"
        told = {
            "request": request.to_json(),
            "run_root": str(self.run_root),
            "config_dir": str(self.config_dir),
            "campaign_file": str(self.campaign_file),
            "ledger_file": str(self.ledger_file),
            "services": self.services,
            "stride": self.stride,
            "depth_as_integers": self.depth_as_integers,
            **({} if self.motion_checks is None else {"motion_checks": self.motion_checks}),
            "host_pid": os.getpid(),
        }
        descriptor = os.open(request_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(told, stream, indent=1, sort_keys=True)
        out_file, err_file = self.work / f"{request.name}.out", self.work / f"{request.name}.err"
        with open(out_file, "x", encoding="utf-8") as out, open(err_file, "x", encoding="utf-8") as err:
            process = self._popen(self.command(request_file), env=self.environment_of(request), stdout=out, stderr=err, stdin=subprocess.DEVNULL, start_new_session=True)
            pid_file = self._pid_file(request, request_file, process)
            stopped = False
            while True:
                try:
                    code = process.wait(timeout=self.poll_s)
                    break
                except subprocess.TimeoutExpired:
                    if cancelled is not None and cancelled() and not stopped:
                        stopped = True
                        _stop_group(process, self.grace_s)
            if pid_file is not None:
                pid_file.unlink(missing_ok=True)
        if code == 2:
            refused = _json(out_file)
            if isinstance(refused, Mapping) and refused.get("refused"):
                return Outcome(exit=code, refused=tuple(refused["refused"]), notes=tuple(refused.get("notes") or ()), cancelled=stopped)
        return Outcome(exit=code, cancelled=stopped)


    def _pid_file(self, request: Request, request_file: Path, process: Any) -> Path | None:
        pid = getattr(process, "pid", None)
        if not isinstance(pid, int) or pid <= 0:
            return None
        path = self.work / f"{request.name}{PID_SUFFIX}"
        path.write_text(json.dumps({"pid": pid, "host": HOST, "host_pid": os.getpid(), "request": str(request_file), "started": time.time()}), encoding="utf-8")
        return path

    def orphans(self, *, proc: Path = Path("/proc")) -> list[dict[str, Any]]:
        """The episode processes an earlier Host started that still live (``work/*.pid`` of another :data:`HOST`, whose
        process runs ``launch`` of that request); a file whose process ended is removed. Reads one directory, no walk."""
        found = []
        for path in sorted(self.work.glob(f"*{PID_SUFFIX}")) if self.work.is_dir() else []:
            told = _json(path)
            if not isinstance(told, Mapping) or told.get("host") == HOST:
                continue
            pid = told.get("pid")
            if isinstance(pid, int) and not isinstance(pid, bool) and episode_alive(pid, told.get("request"), proc=proc):
                found.append({"run": path.name[: -len(PID_SUFFIX)], "pid": pid, "host_pid": told.get("host_pid")})
            else:
                path.unlink(missing_ok=True)
        return found

    def wait_for_orphans(self, *, cancelled: Callable[[], bool] | None = None) -> dict[str, Any] | None:
        """Wait until no episode process an earlier Host left lives (a restart soon after a kill): two episodes of the
        campaign never share the card. None when there was none; else what was waited for, for how long, and whether it
        was cancelled first (also a line of ``work/orphans.jsonl``)."""
        began = time.time()
        seen: dict[int, dict[str, Any]] = {}
        while True:
            live = self.orphans()
            if not live:
                break
            seen.update({item["pid"]: item for item in live})
            if cancelled is not None and cancelled():
                break
            time.sleep(self.poll_s)
        if not seen:
            return None
        told = {"orphans": list(seen.values()), "waited_s": round(time.time() - began, 3), "cancelled": bool(live), "host_pid": os.getpid()}
        append_line(self.work / ORPHANS_FILE, told)
        return told


def episode_alive(pid: int, request: str | None, *, proc: Path = Path("/proc")) -> bool:
    """Whether ``pid`` lives (not a zombie) and runs the episode of ``request`` (its file is one of its arguments)."""
    if not proc.is_dir():
        return pid_alive(pid)
    try:
        state = (proc / str(pid) / "stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[-1].split()[0]
        arguments = (proc / str(pid) / "cmdline").read_bytes().split(b"\0")
    except (OSError, IndexError):
        return False
    return state not in ("Z", "X") and (request is None or os.fsencode(str(request)) in arguments)


PR_SET_PDEATHSIG = 1


def die_with_host(host_pid: int | None, *, signal_number: int = signal.SIGKILL) -> bool:
    """Tie this process to the Host that started it: Linux kills it (``PR_SET_PDEATHSIG``) when the Host's thread that
    started it ends, a kill of the Host included. A Host already gone (this process's parent is no longer ``host_pid``)
    ends this process at once (:data:`HOST_GONE_EXIT`). False where the tie cannot be made (not Linux): the restarted
    Host's :meth:`ProcessRunner.wait_for_orphans` is then the only guard."""
    try:
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        tied = libc.prctl(PR_SET_PDEATHSIG, int(signal_number), 0, 0, 0) == 0
    except (OSError, AttributeError):
        tied = False
    if host_pid is not None and os.getppid() != int(host_pid):
        os._exit(HOST_GONE_EXIT)  # the Host ended before the tie was made: nothing of this episode is started
    return tied


def take_request(path: Path) -> dict[str, Any]:
    """What the child reads first: the request file the Host wrote, and the tie to that Host (:func:`die_with_host`)."""
    told = json.loads(Path(path).read_text(encoding="utf-8"))
    die_with_host(told.get("host_pid"))
    return told


def _stop_group(process: Any, grace_s: float) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=grace_s)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


# ================================================================================ the stand-in (no simulator)
def _pinned_identity() -> dict[str, Any]:
    from friday_agent.libero_episode import PINNED_UPSTREAM

    return {"upstream": {**PINNED_UPSTREAM, "root": "/stand-in", "libero_pro": "stand-in"}}


class _StandInSam3:
    """Answers every segmentation with one mask over the whole frame."""

    def segment_text(self, camera: Any, text: str) -> Any:
        from cap_harness.contracts import Segmentation, SegmentationSet

        found = Segmentation(mask=np.ones(camera.rgb.shape[:2], dtype=bool), label=text, score=0.9, camera_name=camera.frame, frame=camera.frame, box_xyxy=(0.0, 0.0, 1.0, 1.0))
        return SegmentationSet(ok=True, segmentations=(found,), error=None, diagnostics={})


class _StandInPyRoki:
    """Answers no inverse kinematics."""

    def solve_ik(self, *args: Any, **kwargs: Any) -> Any:
        from cap_harness.contracts import IKResult

        return IKResult(ok=False, joint_positions=None, arm="primary", error=None, diagnostics={}, embodiment="libero")


class StandInRunner:
    """The runner of tests and of the CPU walk: no simulator, no service, no GPU, no process.

    It plans a request with the same functions as :class:`ProcessRunner`'s child (:func:`launch`) and runs it with the
    real ``run_plan``, the gated adapter and the real recorders, on :class:`friday_agent.adapters.fake.FakeNativeEnv`
    (images of ``image_side`` pixels a side, so that a step's images are archived as a real step's are) with stand-in
    providers. What differs from a real episode: the plan names no planner that checks collisions (no motion service
    stands in), the fake's task is not the plan's, and the hidden success predicate is ``success_from_step``'s. A look runs the
    operator's look-only program whatever plan a test names for the task, as every task's own plan has it: so its record has
    a few control steps with the public inputs of each, and what reads the Host's look has something to read.
    """

    def __init__(
        self,
        *,
        run_root: Path,
        config_dir: Path,
        campaign: Mapping[str, Any],
        ledger: Any,
        stride: int = KEY_STRIDE,
        success_from_step: int | None = None,
        image_side: int = 16,
        stats_dir: Path | None = None,
        motion_checks: Mapping[str, str] | None = None,
    ) -> None:
        self.run_root, self.config_dir, self.campaign, self.ledger = Path(run_root), Path(config_dir), campaign, ledger
        self.motion_checks = dict(motion_checks) if motion_checks else None
        self.stats_dir = None if stats_dir is None else Path(stats_dir)
        self.stride, self.success_from_step, self.image_side = stride, success_from_step, image_side
        self.envs: list[Any] = []
        self.requests: list[Request] = []

    def build_adapter(self, plan: Any, *, sink: Any, recorder: Any, monitors: Any = ()) -> tuple[Any, Any]:
        from friday_agent.adapters.fake import FakeNativeEnv, FakeTaskRegistry
        from friday_agent.adapters.libero_gated import GatedLiberoAdapter

        side, from_step = self.image_side, self.success_from_step

        class Env(FakeNativeEnv):
            def _observation(self) -> dict[str, np.ndarray]:
                told = super()._observation()
                for key in ("agentview_image", "robot0_eye_in_hand_image", "agentview_depth", "robot0_eye_in_hand_depth"):
                    told[key] = np.ascontiguousarray(np.repeat(np.repeat(told[key], side // 2, axis=0), side // 2, axis=1))
                return told

        registry = FakeTaskRegistry(self.run_root / "stand_in_task_definition.bddl")

        def factory(**options: Any) -> Any:
            env = Env(horizon=options["horizon"], success_from_step=from_step)
            self.envs.append(env)
            return env

        monitors = tuple(monitors)
        adapter = GatedLiberoAdapter(registry=registry, env_factory=factory, sink=sink, limits=plan.limits, recorder=recorder, monitors=monitors, mode="monitored" if monitors else "collection_only", motion_checks=plan.motion_checks)
        return adapter, registry.metadata.task_ref

    @staticmethod
    def without_planner(plan: Any) -> Any:
        return plan if plan.interface_fault is not None else dataclasses.replace(plan, motion_backend=None)

    @classmethod
    def look_only(cls, plan: Any) -> Any:
        from friday_agent.libero_episode import plans, pool_plan_name

        real = plans()[pool_plan_name("libero_goal", 0)]
        return dataclasses.replace(cls.without_planner(plan), program=real.program, program_sha256=real.program_sha256)

    def hasher(self, plan: Any) -> str:
        """The bundle hash a run of this runner reports for ``plan`` (``run.episode_manifest`` on the fake environment's
        adapter): what a freeze of a program this runner runs is given in place of the Host's simulator
        (``development.bundle_hash_of_plan``), so that its formal runs are runs of the program frozen."""
        from friday_agent import skill_model as skill_models
        from friday_agent.libero_episode import spec_from_json
        from friday_agent.monitor_source import declare_monitor
        from friday_agent.rehearsal import _NoSink
        from friday_agent.run import episode_manifest

        plan = self.without_planner(plan)
        monitors = ((spec_from_json(plan.monitor_spec.read_text()), declare_monitor(plan.monitor_source.read_text())),) if plan.monitored else ()
        adapter, _ = self.build_adapter(plan, sink=_NoSink(), recorder=None, monitors=monitors)
        source = plan.program.read_text(encoding="utf-8")
        if plan.planned:
            source = skill_models.compose(source, plan.skill_model.read_text(), ordering=plan.search_ordering, bounds=plan.search_bounds, policy=plan.search_policy)
        return episode_manifest(adapter=adapter, program_source=source)["bundle_hash"]

    def __call__(self, request: Request, *, cancelled: Callable[[], bool] | None = None) -> Outcome:
        from friday_agent.libero_episode import GpuWatch, PlanRefused

        self.requests.append(request)
        if cancelled is not None and cancelled():
            return Outcome(exit=None, cancelled=True)
        try:
            launch(
                request,
                run_root=self.run_root,
                config_dir=self.config_dir,
                campaign=self.campaign,
                ledger=self.ledger,
                services={"sam3": "http://stand-in-sam3", "pyroki": "http://stand-in-pyroki", "motion": "http://stand-in-motion", "grasp": None},
                stride=self.stride,
                motion_checks=self.motion_checks,
                plan_hook=self.look_only if request.kind == "look" else self.without_planner,
                stats_file=None if self.stats_dir is None else self.stats_dir / f"{request.name}.recorder.jsonl",
                build_adapter=self.build_adapter,
                build_providers=lambda sam3_url, pyroki_url: {"sam3": _StandInSam3(), "pyroki": _StandInPyRoki()},
                identity=_pinned_identity,
                answers=lambda url: True,
                environment={"MUJOCO_GL": "egl", "MUJOCO_EGL_DEVICE_ID": "0", "CUDA_VISIBLE_DEVICES": ""},
                watch=lambda: GpuWatch(period_s=3600.0, snapshot=lambda: []),
            )
        except Unplanned as refused:
            return Outcome(exit=None, refused=refused.reasons, notes=refused.notes)
        except PlanRefused as refused:
            return Outcome(exit=None, refused=tuple(refused.reasons), notes=tuple(refused.notes))
        return Outcome(exit=0)


# ================================================================================ scoring
class Scorer:
    """Today's scoring of a run, each command its own process (``deploy/lib/campaign.sh`` ``campaign_score``).

    ``python -B -m friday_agent.handling HOST PUBLIC --reference REF --evaluation-version 8 --placed PLACED``, which
    writes versions 8 and 9 and makes version 11 in a process of its own, then ``python -B -m
    friday_agent.completion_score HOST PUBLIC`` when ``completion.json`` is not there yet. ``placed`` gives the file of
    what a task places; ``reference`` is the evaluator's reference of the run root.

    ``evaluation_version`` is the version the campaign registers (:mod:`friday_agent.evaluation_versions`); it is always
    given, here and to :func:`verdict_of`, so that nothing is judged by a version its caller did not name. For 11 the
    commands are the list above, element for element. For another version of the table the same commands run first, so
    every run keeps its evaluation of version 11, and one command more writes the registered version's evaluation
    beside it (``python -B -m friday_agent.evaluation_versions HOST --version N --reference REF --campaign CAMPAIGN_JSON
    [--shapes FILE]``; the writer states in the file whether N is the version that campaign file registers, and writes
    nothing where it is not).
    """

    def __init__(
        self,
        *,
        python: Path,
        pythonpath: Sequence[Path],
        environment: Mapping[str, str],
        reference: Path,
        placed: Callable[[str], Path],
        timeout_s: float = 3600.0,
        run: Callable[..., Any] = subprocess.run,
        evaluation_version: int,
        shapes: Path | None = None,
        campaign_file: Path | None = None,
    ) -> None:
        from friday_agent import evaluation_versions

        self.python, self.pythonpath, self.environment = Path(python), [Path(path) for path in pythonpath], dict(environment)
        self.reference, self.placed, self.timeout_s, self._run = Path(reference), placed, timeout_s, run
        self.judge, self.shapes = evaluation_versions.judge(evaluation_version), None if shapes is None else Path(shapes)
        self.evaluation_version = self.judge.version
        if evaluation_versions.SHAPES_FILE in self.judge.references and self.shapes is None:
            raise ValueError(f"evaluation version {self.judge.version} is scored with its shapes file ({evaluation_versions.SHAPES_FILE} of the run root)")
        self.campaign_file = None if campaign_file is None else Path(campaign_file)
        if self.judge.version != evaluation_versions.BASE and self.campaign_file is None:
            raise ValueError(f"evaluation version {self.judge.version} is written for a campaign that registers it: the campaign's file is named")

    def commands(self, run: Run) -> list[list[str]]:
        handling = [str(self.python), "-B", "-m", "friday_agent.handling", str(run.host_dir), str(run.directory), "--reference", str(self.reference), "--evaluation-version", "8", "--placed", str(self.placed(run.start.task))]
        told = [handling]
        if not (run.host_dir / "completion.json").exists():
            told.append([str(self.python), "-B", "-m", "friday_agent.completion_score", str(run.host_dir), str(run.directory)])
        if self.evaluation_version != 11:  # the registered version, beside version 11 which the first command has written
            told.append([str(self.python), "-B", "-m", self.judge.written_by, str(run.host_dir), "--version", str(self.evaluation_version), "--reference", str(self.reference), "--campaign", str(self.campaign_file),
                         *(() if self.shapes is None else ("--shapes", str(self.shapes)))])
        return told

    def score(self, run: Run) -> dict[str, Any]:
        environment = {**self.environment, "PYTHONPATH": os.pathsep.join(str(path) for path in self.pythonpath)}
        codes = []
        for command in self.commands(run):
            done = self._run(command, env=environment, capture_output=True, text=True, timeout=self.timeout_s, check=False)
            codes.append({"command": command[3], "exit": done.returncode})
        told = {"commands": codes, "version_11": (run.host_dir / "handling.v11.json").is_file()}
        if self.evaluation_version != 11:
            told[f"version_{self.evaluation_version}"] = (run.host_dir / self.judge.file).is_file()
        return told


def _unjudged(run: Run) -> Verdict:
    """What an :class:`Episodes` object that was given no scorer says of a run: it names no evaluation version, so it reads
    no verdict by any (an invalid run is told as such, as everywhere)."""
    if not run.valid:
        return Verdict(valid=False, completed=None, principles={})
    raise ScoringIncomplete(f"{run.name} is not judged: this object was given no scorer, so no evaluation version is named")


def verdict_of(run: Run, *, placed_file: Path | None = None, evaluation_version: int) -> Verdict:
    """The registered verdict of a scored formal run: by the evaluation version the campaign registers
    (:mod:`friday_agent.evaluation_versions`; 11 as the cycle reads it today, ``cycle_core.primary_of_version_11``).

    An invalid run is not assessed. A valid run whose evaluations are not complete raises :class:`ScoringIncomplete`;
    so does one that was scored with another placed thing than ``placed_file`` names (the file the scoring was given),
    when it is given. Under another version than 11 the run's evaluation of version 11 must be on record as well.
    """
    if not run.valid:
        return Verdict(valid=False, completed=None, principles={})
    from friday_agent import evaluation_versions

    judge = evaluation_versions.judge(evaluation_version)
    evaluation = _json(run.host_dir / "evaluation.json")
    if not isinstance(evaluation, Mapping) or evaluation.get("complete") is not True or type(evaluation.get("task_success")) is not bool:
        raise ScoringIncomplete(f"the host's evaluation of {run.name} is not complete")
    scored = _json(run.host_dir / judge.file)
    found = evaluation_versions.problems_of(judge.version, scored) if scored is not None else [f"no evaluation of version {judge.version}"]
    if found:
        raise ScoringIncomplete(f"the evaluation of {run.name} is not one of version {judge.version}: {'; '.join(found)}")
    if judge.version != evaluation_versions.BASE:
        base = _json(run.host_dir / evaluation_versions.file_of(evaluation_versions.BASE))
        if base is None or evaluation_versions.problems_of(evaluation_versions.BASE, base):
            raise ScoringIncomplete(f"{run.name} does not keep its evaluation of version {evaluation_versions.BASE}, which every scored run does")
    completed = evaluation["task_success"]
    if placed_file is not None:
        from friday_agent.handling import placed_as_registered

        if placed_as_registered(scored) != json.loads(Path(placed_file).read_text(encoding="utf-8")):
            raise ScoringIncomplete(f"{run.name} was not scored with what its task places: its evaluation is not read")
    try:
        words = evaluation_versions.words(judge.version, scored, goal_at_end=completed)
    except ValueError as error:
        raise ScoringIncomplete(f"the evaluation of {run.name} is not read: {error}") from None
    return Verdict(valid=True, completed=completed, principles={"principle_1": words[1], "principle_2": words[2]})


# ================================================================================ the Host's episodes
def stops_of_sessions(ledger: Any) -> tuple[str, ...]:
    """What stops the campaign on the ledger of its sessions, for an episode entered on a ledger of its own.

    Every reason of ``ledger.blocked`` but that a session is open (``session_not_ended:<id>``): a stop of the campaign,
    an allowance that is used up or amended, the campaign's own refusal. An episode asked for by an open session is
    entered on the episodes' ledger, which has no sessions (see the report of track E on B §2.6, "Two ledger files").
    """
    return tuple(reason for reason in ledger.blocked if not reason.startswith("session_not_ended"))


def _bundle_field(bundle: Any, name: str) -> Any:
    if isinstance(bundle, Mapping):
        return bundle.get(name)
    return getattr(bundle, name, None)


class Episodes:
    """The Host's episodes of one campaign: looks, practice runs and formal runs, one process each.

    ``runner`` runs one :class:`Request` (:class:`ProcessRunner`, or :class:`StandInRunner` in tests); ``plan_of_task``
    names the task's plan of ``libero_episode.plans()``; ``host`` is a host-only directory of this object (``runs.jsonl``,
    ``offline_scores.jsonl``); ``gate`` is asked before every episode; ``stops`` says what stops the campaign beside the
    episodes' own ledger (the sessions' ledger, read before every episode: an open session is no stop); ``task_closed``
    says whether practice runs of a task may be scored (:meth:`score_offline`); ``read_verdict`` reads the verdict of a
    scored run (default :func:`verdict_of`); ``on_named`` is told each request once the GPU is granted and before its
    process starts (the event log's ``run_named``). At most ``episode_parallelism`` episodes run at once: more than one needs a
    ledger that several processes may append to, which the ledger of today is not (one process, one snapshot).
    """

    def __init__(
        self,
        *,
        run_root: Path,
        host: Path,
        runner: Callable[..., Outcome],
        plan_of_task: Callable[[str], str],
        gate: GpuGate | None = None,
        scorer: Scorer | None = None,
        episode_parallelism: int = 1,
        formal_record: str = "queued",
        look_record: str | None = None,
        stride: int = KEY_STRIDE,
        prefix: str = "f1",
        stops: Callable[[], Sequence[str]] = lambda: (),
        task_closed: Callable[[str], bool] = lambda task: False,
        read_verdict: Callable[[Run], Verdict] | None = None,
        on_named: Callable[[Request], Any] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if formal_record not in ("queued", "full") or (look_record is not None and look_record not in ("queued", "full")):
            raise ValueError("a formal run and a look are recorded whole: queued or full")
        if type(episode_parallelism) is not int or episode_parallelism < 1:
            raise ValueError("episode_parallelism is a positive whole number")
        if not re.fullmatch(r"[a-z0-9]+", prefix):
            raise ValueError("the prefix of a run's name is lower-case letters and digits")
        self.run_root, self.host = Path(run_root), Path(host)
        self.runner, self.plan_of_task, self.gate, self.scorer = runner, plan_of_task, gate, scorer
        self.formal_record, self.look_record, self.stride, self.prefix = formal_record, look_record or formal_record, stride, prefix
        self._stops, self._task_closed, self._clock = stops, task_closed, clock
        self._on_named = on_named
        if read_verdict is not None:
            self._verdict = read_verdict
        elif scorer is not None:
            self._verdict = lambda run: verdict_of(run, placed_file=scorer.placed(run.start.task), evaluation_version=scorer.evaluation_version)
        else:
            self._verdict = _unjudged
        self._slots = threading.BoundedSemaphore(episode_parallelism)
        self._names = threading.Lock()
        self._given: set[str] = set()

    # ---------------------------------------------------------------- names
    def _name(self, task: str, kind: str) -> str:
        tag = re.sub(r"[^a-z0-9]+", "-", task.lower()).strip("-") or "task"
        stem = f"{self.prefix}-{tag}-{kind}-"
        with self._names:
            used = set(self._given)
            for area in (self.run_root / "public", self.run_root / "host_only"):
                if area.is_dir():
                    used.update(path.name for path in area.iterdir() if path.name.startswith(stem))
            work = self.host / "requests"
            if work.is_dir():
                used.update(path.name.split(".", 1)[0] for path in work.iterdir() if path.name.startswith(stem))
            numbers = [int(name[len(stem):]) for name in used if name.startswith(stem) and name[len(stem):].isdigit()]
            name = f"{stem}{(max(numbers) + 1) if numbers else 1:04d}"
            self._given.add(name)
            return name

    # ---------------------------------------------------------------- the three kinds
    def look(self, start: Start) -> Run:
        """A look at ``start``: the task's look-only program, recorded whole; ledger entry ``collection_reset``."""
        request = Request(name=self._name(start.task, "look"), kind="look", purpose=LOOK, plan=self.plan_of_task(start.task), seed=start.seed, case=start.scene, record=self.look_record)
        return self._run(request, start, klass="look")

    def practice(self, submission_dir: Path, start: Start, *, max_steps: int | None = None, cancelled: Callable[[], bool] | None = None) -> Run:
        """A practice run of the hand-over in ``submission_dir`` (``<run root>/host_only/dev/<session>``), lean, unscored."""
        session = self._session_of(submission_dir)
        request = Request(
            name=self._name(start.task, "practice"), kind="session", purpose=PRACTICE, plan=self.plan_of_task(start.task),
            seed=start.seed, case=start.scene, session=session, record="lean", max_steps=max_steps,
        )
        return self._run(request, start, klass="practice", cancelled=cancelled)

    def formal(self, bundle: Any, start: Start, purpose: str, *, record: str | None = None, handed: str | None = None) -> tuple[Run, Verdict]:
        """A formal run of a frozen ``bundle`` from ``start``, recorded whole, scored by today's commands; its verdict.

        ``handed`` (1.0.1, ``evidence.handed_at: run``): the SHA-256 of what the Host composed for the planner of this
        run (``host_only/handed/<sha256>.json``, :func:`friday_one.applicability.hand`); the program run is the bundle's.

        ``bundle`` names ``session_dir`` (the development-session directory it was frozen from), ``label`` (None: the
        first frozen record) and ``bundle_hash``. ``development_revision`` runs the session's hand-over and is refused
        afterwards when it ran another bundle; ``frozen_check`` is refused by ``run_plan`` before its reset when the
        host's copy is not the frozen bundle. ``record``: None records it as this object's ``formal_record``;
        ``queued`` or ``full`` whole; ``lean`` (the host's record whole, the public arrays at key steps only, exported
        at the stride) only under :data:`LEAN_FORMAL_PURPOSES`, refused under any other purpose before anything runs.
        The scoring reads the host's record and the rows of the public one, never its arrays: a lean run is scored as a
        whole one is.
        """
        if purpose not in FORMAL_PURPOSES:
            raise ValueError(f"a formal run has one of the purposes {FORMAL_PURPOSES}")
        if record is not None and record not in RECORD_MODES:
            raise ValueError(f"a record mode is one of {RECORD_MODES}")
        if record == "lean" and purpose not in LEAN_FORMAL_PURPOSES:
            raise EpisodeRefused(("a_lean_record_is_for_the_curators_checks_only",), (f"a run of the purpose {purpose} is recorded whole",))
        if self.scorer is None:
            raise ValueError("a formal run is scored: this object was given no scorer")
        kind = "session" if purpose == "development_revision" else "check"
        # A development revision runs the session's hand-over; a check runs what the frozen record of ``label`` names.
        session = self._session_of(Path(_bundle_field(bundle, "session_dir"))) if kind == "session" else None
        request = Request(
            name=self._name(start.task, "formal"), kind=kind, purpose=purpose, plan=self.plan_of_task(start.task),
            seed=start.seed, case=start.scene, session=session, label=_bundle_field(bundle, "label"), record=self.formal_record if record is None else record,
            **({} if handed is None else {"handed": handed}),
        )
        run = self._run(request, start, klass="formal")
        expected = _bundle_field(bundle, "bundle_hash")
        if run.summary is not None and expected is not None and run.summary.get("bundle_hash") not in (None, expected):
            self._index({"entry": "bundle_differs", "run": run.name, "expected": expected, "ran": run.summary.get("bundle_hash")})
            raise EpisodeRefused(("the_run_is_not_of_the_frozen_bundle",), (f"{run.name} ran {run.summary.get('bundle_hash')}, not {expected}",))
        if not run.valid:
            return run, Verdict(valid=False, completed=None, principles={})
        scored = self.scorer.score(run)
        self._index({"entry": "scored", "run": run.name, **scored})
        return run, self._verdict(run)

    def verdict(self, run: Run) -> Verdict | None:
        """The verdict of a run already on disk, read as :meth:`formal` reads it; None while it has none: no summary (it
        did not finish) or no complete scoring yet. An invalid run's verdict is that it is not valid."""
        if run.summary is None:
            return None
        if not run.valid:
            return Verdict(valid=False, completed=None, principles={})
        try:
            return self._verdict(run)
        except ScoringIncomplete:
            return None

    def score(self, run: Run) -> Verdict:
        """The verdict of a formal run that finished and was not scored (a kill between its summary and its scoring):
        today's scoring commands on its record, then its verdict. Nothing runs again and nothing is entered on the
        ledger; a run already scored is only read. ``ScoringIncomplete`` when it has no summary or its scoring is not
        complete afterwards."""
        if run.purpose not in FORMAL_PURPOSES:
            raise ValueError("only a formal run is scored here: a practice run is scored offline after its task closes")
        if run.summary is None:
            raise ScoringIncomplete(f"{run.name} left no summary: it did not finish and is not scored")
        known = self.verdict(run)
        if known is not None:
            return known
        if self.scorer is None:
            raise ValueError("this object was given no scorer")
        scored = self.scorer.score(run)
        self._index({"entry": "scored", "run": run.name, "after_a_kill": True, **scored})
        return self._verdict(run)

    def score_offline(self, run: Run) -> dict[str, Any]:
        """Host-only, after the run's task closed: today's scoring of a practice run, and what it says. Told to no role."""
        if run.purpose != PRACTICE:
            raise ValueError("only a practice run is scored offline: a formal run is scored when it ends")
        if not self._task_closed(run.start.task):
            raise ValueError(f"the task {run.start.task} is open: its practice runs are scored after it closes")
        if self.scorer is None:
            raise ValueError("this object was given no scorer")
        if not run.valid:
            told = {"run": run.name, "valid": False}
        else:
            scored = self.scorer.score(run)
            try:
                verdict = self._verdict(run)
                told = {"run": run.name, "valid": True, "scoring": scored, "completed": verdict.completed, "principles": verdict.principles,
                        "met_the_outcome": bool(verdict.completed) and all(word == "met" for word in verdict.principles.values())}
            except ScoringIncomplete as error:
                told = {"run": run.name, "valid": True, "scoring": scored, "incomplete": str(error)}
        append_line(self.host / OFFLINE_FILE, {**told, "task": run.start.task, "time": self._clock()})
        return told

    # ---------------------------------------------------------------- one episode
    def _session_of(self, submission_dir: Path) -> str:
        directory = Path(submission_dir).resolve()
        expected = (self.run_root / "host_only" / "dev").resolve()
        if directory.parent != expected or not directory.name.isalnum():
            raise ValueError(f"{submission_dir} is not a development-session directory of this run root ({expected}/<session>)")
        return directory.name

    def run_of(self, name: str, purpose: str, start: Start) -> Run:
        """The run ``name`` as its records hold it now."""
        public_dir, host_dir = self.run_root / "public" / name, self.run_root / "host_only" / name
        summary = _json(host_dir / SUMMARY_FILE)
        summary = summary if isinstance(summary, Mapping) else None
        valid = summary is not None and summary.get("valid") is True and not summary.get("invalid_reasons") and "refused" not in summary
        return Run(name=name, directory=public_dir, host_dir=host_dir, purpose=purpose, start=start, valid=valid, summary=summary)

    def _run(self, request: Request, start: Start, *, klass: str, cancelled: Callable[[], bool] | None = None) -> Run:
        stops = tuple(self._stops())
        if stops:
            raise EpisodeRefused(stops)
        asked = self._clock()
        line: dict[str, Any] = {"entry": "episode", "run": request.name, "class": klass, "task": start.task, "start": dataclasses.asdict(start),
                                "purpose": request.purpose, "record": request.record, "asked": asked}
        with self._slots:
            orphans = getattr(self.runner, "wait_for_orphans", None)
            waited = orphans(cancelled=cancelled) if orphans is not None else None
            if waited is not None:
                line["orphans_waited"] = waited
                if waited["cancelled"]:
                    self._index({**line, "gpu_wait_s": None, "outcome": "cancelled_before_the_start", "ended": self._clock()})
                    raise EpisodeRefused(("cancelled_before_the_start",), gpu_wait_s=None)
            gate = None if self.gate is None else wait_at_gate(self.gate, request.name, cancelled=cancelled, clock=self._clock)
            line["gpu_wait_s"] = None if gate is None else gate["waited_s"]
            if (gate is not None and gate["started"] is None) or (cancelled is not None and cancelled()):
                self._index({**line, "outcome": "cancelled_before_the_start", "ended": self._clock()})
                raise EpisodeRefused(("cancelled_before_the_start",), gpu_wait_s=line["gpu_wait_s"])
            line["started"] = self._clock()
            if self._on_named is not None:
                self._on_named(request)  # the name the run goes under, said before anything of it exists (recovery)
            outcome = self.runner(request, cancelled=cancelled)
        line["ended"] = self._clock()
        run = self.run_of(request.name, request.purpose, start)
        summary = run.summary or {}
        line.update(exit=outcome.exit, cancelled=outcome.cancelled, refused=list(outcome.refused), valid=run.valid, summary=run.summary is not None,
                    episode_s=(summary.get("wall") or {}).get("seconds"), record_bytes=bytes_of(run.directory) + bytes_of(run.host_dir))
        self._index(line)
        if outcome.refused:
            raise EpisodeRefused(outcome.refused, outcome.notes, gpu_wait_s=line["gpu_wait_s"])
        return dataclasses.replace(run, gpu_wait_s=line["gpu_wait_s"])

    def _index(self, line: Mapping[str, Any]) -> None:
        append_line(self.host / RUNS_FILE, {**line, "time": self._clock()})

    def index(self) -> list[dict[str, Any]]:
        """The host-only index of this object's runs, as written. What a cut write left of a line (:func:`append_line`) is passed over,
        as every other reader of the file does: that run's record is on the disk, and its step in the task's log."""
        path = self.host / RUNS_FILE
        found = []
        for line in path.read_text(encoding="utf-8").split("\n") if path.is_file() else ():
            with contextlib.suppress(ValueError):
                found.append(json.loads(line))
        return found


# ================================================================================ the process of one episode
def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One episode of Friday 1.0, as its own process: plan it and run it with run_plan")
    parser.add_argument("command", choices=("launch",))
    parser.add_argument("request", type=Path, help="the host-only file the Host wrote for this episode")
    options = parser.parse_args(arguments)
    told = take_request(options.request)
    from friday_agent.campaign import load_campaign
    from friday_agent.ledger import UsageLedger
    from friday_agent.libero_episode import PlanRefused

    campaign = load_campaign(Path(told["campaign_file"]))
    ledger = UsageLedger.open(Path(told["ledger_file"]), campaign=campaign)
    request = Request.from_json(told["request"])
    try:
        summary = launch(request, run_root=Path(told["run_root"]), config_dir=Path(told["config_dir"]), campaign=campaign, ledger=ledger, services=told["services"],
                         stride=int(told.get("stride", KEY_STRIDE)), stats_file=options.request.with_name(f"{request.name}.recorder.jsonl"),
                         depth_as_integers=bool(told.get("depth_as_integers")), motion_checks=told.get("motion_checks"))
    except (Unplanned, PlanRefused) as refused:
        print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
        return 2
    print(json.dumps({"run": request.name, "valid": summary.get("valid"), "summary": summary.get("host_only")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
