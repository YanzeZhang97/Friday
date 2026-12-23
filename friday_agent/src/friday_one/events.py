"""The append-only event log of a campaign, and its state as a fold.

Every effect of the Host is a *step*, bracketed by two events: ``step_started`` (its id, its kind and its inputs) and
``step_done`` (its outputs). The protocol's state (what ran, what was charged, what was judged) is read from the outputs
of ``step_done`` and from nothing else, so killing the orchestrator loses at most the steps that were open, and every
boundary between two events is a point it can be resumed from::

    log = EventLog(campaign_dir / "events.jsonl")
    with log.step("T1:ordinary:run:1", kind="episode", run="f1x5-t1-ordinary-1") as s:
        if not s.done_already:
            run = episodes.formal(...)
            s.done(run=run.name, valid=run.valid)
    outputs = s.outputs

A step that is already done is not run again: ``s.done_already`` is true and ``s.outputs`` holds what it gave. A step
that was started and never closed (the process died) is *open*; the orchestrator recovers it by kind before anything
else (:data:`STEP_KINDS`): a CPU step is redone, an episode is adopted when its record is complete and otherwise marked
interrupted and planned again, a turn is resumed or restarted from the dossier. An exception inside a step closes it as
``step_failed``; a kill (a :class:`BaseException` that is not an :class:`Exception`) writes nothing, as a real kill does.

The file is written by one line per event, appended under an exclusive ``flock`` and synced, so that the CLI's
``stop`` can append from another process. A line torn by a kill is not an event: :meth:`EventLog.read` ignores it and
the next append removes it first (and says so in a ``log_repaired`` event).
"""

from __future__ import annotations

import dataclasses
import fcntl
import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

STEP_KINDS = ("cpu", "episode", "turn")
"""How a step is recovered after a kill: ``cpu`` redone; ``episode`` adopted or interrupted and planned again; ``turn``
resumed or restarted from the dossier."""

RESTART_KINDS = ("orchestrator_started", "orchestrator_stopped", "step_started", "step_interrupted", "log_repaired", "stop_requested", "halt_cleared", "run_named",
                 "turn_calls_from", "turn_charged", "turn_refused", "ledger_mended", "identity_change_cleared", "services_started", "services_stopped",
                 "store_copy_cut", "cut_write_put_aside", "usage_line_raised")
# ``run_named``: the name an episode step runs under, written before its run, for recovery only (B §3.3).
# ``turn_calls_from``: where the tool server's record of a turn's attempt begins (``friday_one.task.calls_of_turn``).
# ``turn_charged``, ``turn_refused``: what an attempt of a turn that did not end the turn used, and one that never had a
# client (``friday_one.recovery``). ``ledger_mended``, ``identity_change_cleared``: the operator's (``clear``).
# ``services_started``, ``services_stopped``: the campaign's service set (``friday_one.wiring``).
# ``store_copy_cut``: a kill cut the copy of the curation's store that a step makes before it writes; the copy is kept aside
# and never put back (``friday_one.stage_curate``).
# ``cut_write_put_aside``: a folder or a record a stop cut while it was written (``friday_one.recovery.put_aside_cut``).
# ``usage_line_raised``: the operator's, on the user's word after a hold (``friday_one.usage.raise_line``).
"""Events that say how a walk was run, not what it did: left out of :func:`canonical`."""

VOLATILE = frozenset({"seq", "time", "attempt", "pid", "seconds", "wall", "started", "ended_at", "usage", "context_tokens", "last_request_at", "mode", "generation",
                      "duration_s", "resumed", "message_sha256", "recovery", "start_mode", "start_reason", "budget_tokens", "wall_s", "external_s", "text_sha256",
                      "session_id", "interrupted", "completed_by_host", "full_tokens", "release_file_sha256", "process", "compactions"})
"""Fields that differ between two walks that did the same things (clocks, process ids, token counts of a killed
invocation, the resume-or-fresh choice, a call a kill cut that the Host completed, the client's compactions of a context, the digest of a release file, which
holds the time it was cut): left out of :func:`canonical` at any depth."""


class EventLogCorrupt(Exception):
    """A line of the log that is not an event and is not its last (a torn last line is not corruption)."""


class StepConflict(Exception):
    """A step was started again with other inputs than it was first started with: the orchestrator is not deterministic."""


class StepOpen(Exception):
    """A step was started while an earlier start of it is still open in this process: open steps are recovered first."""


def _plain(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {field.name: getattr(value, field.name) for field in dataclasses.fields(value)}
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=repr)
    if isinstance(value, bytes):
        return {"sha256": hashlib.sha256(value).hexdigest(), "bytes": len(value)}
    return repr(value)


def dumps(value: Any) -> str:
    """The one JSON form of the log: keys sorted, no ASCII escaping, paths and dataclasses as plain values."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=_plain)


def digest(value: Any) -> str:
    return hashlib.sha256(dumps(value).encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------------------------- the fold
@dataclasses.dataclass
class StepState:
    id: str
    kind: str
    attempts: int = 0
    state: str = "open"  # open | done | failed | interrupted
    inputs: dict[str, Any] = dataclasses.field(default_factory=dict)
    inputs_sha256: str = ""
    outputs: dict[str, Any] | None = None
    started_at: float | None = None  # of the latest attempt
    first_started_at: float | None = None
    done_at: float | None = None
    error: str | None = None
    interruptions: list[dict[str, Any]] = dataclasses.field(default_factory=list)


class Fold:
    """The state of a campaign as the fold of its events, applied one event at a time.

    ``steps``: every step by id. ``done``: ids of done steps in the order they were done. ``open``: ids started and not
    closed, in the order they were started. ``stop_requested``: a ``stop_requested`` after the latest
    ``orchestrator_started``. ``halted``: the reason of the latest ``halted`` not followed by ``halt_cleared``.
    """

    def __init__(self) -> None:
        self.events = 0
        self.last_seq = 0
        self.last_time: float | None = None
        self.initialized: dict[str, Any] | None = None
        self.steps: dict[str, StepState] = {}
        self.done: list[str] = []
        self.open: list[str] = []
        self.starts = 0
        self.stops: list[dict[str, Any]] = []
        self.last_start: dict[str, Any] | None = None
        self.last_stop: dict[str, Any] | None = None
        self.stop_requested: dict[str, Any] | None = None
        self.halted: dict[str, Any] | None = None
        self.other: dict[str, int] = {}

    def apply(self, event: Mapping[str, Any]) -> None:
        self.events += 1
        self.last_seq = int(event.get("seq") or self.last_seq + 1)
        self.last_time = event.get("time", self.last_time)
        kind = event.get("kind")
        if kind == "step_started":
            sid = event["step"]
            step = self.steps.get(sid)
            if step is None:
                step = self.steps[sid] = StepState(id=sid, kind=event.get("step_kind", "cpu"), first_started_at=event.get("time"))
            step.attempts = int(event.get("attempt") or step.attempts + 1)
            step.state = "open"
            step.inputs = dict(event.get("inputs") or {})
            step.inputs_sha256 = event.get("inputs_sha256", "")
            step.started_at = event.get("time")
            step.error = None
            if sid not in self.open:
                self.open.append(sid)
        elif kind in ("step_done", "step_failed", "step_interrupted"):
            sid = event["step"]
            step = self.steps.get(sid) or self.steps.setdefault(sid, StepState(id=sid, kind=event.get("step_kind", "cpu")))
            if sid in self.open:
                self.open.remove(sid)
            if kind == "step_done":
                step.state, step.outputs, step.done_at = "done", dict(event.get("outputs") or {}), event.get("time")
                self.done.append(sid)
            elif kind == "step_failed":
                step.state, step.error = "failed", event.get("error")
            else:
                step.state = "interrupted"
                step.interruptions.append({key: value for key, value in event.items() if key not in ("kind", "step", "seq")})
        elif kind == "campaign_initialized":
            self.initialized = dict(event)
        elif kind == "orchestrator_started":
            self.starts += 1
            self.last_start = dict(event)
            self.stop_requested = None
        elif kind == "orchestrator_stopped":
            self.last_stop = dict(event)
            self.stops.append(dict(event))
        elif kind == "stop_requested":
            self.stop_requested = dict(event)
        elif kind == "halted":
            self.halted = dict(event)
        elif kind == "halt_cleared":
            self.halted = None
        else:
            self.other[str(kind)] = self.other.get(str(kind), 0) + 1

    def outputs(self, sid: str) -> dict[str, Any] | None:
        step = self.steps.get(sid)
        return step.outputs if step is not None and step.state == "done" else None

    def is_done(self, sid: str) -> bool:
        step = self.steps.get(sid)
        return step is not None and step.state == "done"

    def done_with(self, prefix: str) -> list[tuple[str, dict[str, Any]]]:
        """Done steps whose id starts with ``prefix``, in the order they were done, with their outputs."""
        return [(sid, self.steps[sid].outputs or {}) for sid in self.done if sid.startswith(prefix)]

    def started_with(self, prefix: str, kind: str | None = None) -> int:
        """How many attempts of steps whose id starts with ``prefix`` were started (every attempt counts)."""
        return sum(step.attempts for sid, step in self.steps.items() if sid.startswith(prefix) and (kind is None or step.kind == kind))

    def view(self) -> dict[str, Any]:
        """A plain summary for ``status``."""
        return {
            "events": self.events,
            "initialized": bool(self.initialized),
            "orchestrator_starts": self.starts,
            "last_stop": self.last_stop,
            "stop_requested": self.stop_requested,
            "halted": self.halted,
            "open": [{"step": sid, "kind": self.steps[sid].kind, "attempt": self.steps[sid].attempts, "inputs": self.steps[sid].inputs} for sid in self.open],
            "done": len(self.done),
            "last_done": self.done[-1] if self.done else None,
        }


def fold(events: Iterable[Mapping[str, Any]]) -> Fold:
    state = Fold()
    for event in events:
        state.apply(event)
    return state


def _strip(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _strip(item) for key, item in sorted(value.items()) if key not in VOLATILE}
    if isinstance(value, list):
        return [_strip(item) for item in value]
    return value


def canonical(events: Iterable[Mapping[str, Any]], *, ignore: Iterable[str] = ()) -> list[dict[str, Any]]:
    """What a walk did, without how it was run: two walks that did the same things have the same canonical log.

    Kept: every event but those of :data:`RESTART_KINDS`, in order, each without the fields of :data:`VOLATILE` at any
    depth. So a walk that was killed and resumed compares equal with one that was not when, and only when, it made the
    same steps in the same order with the same outputs.
    """
    skipped = set(RESTART_KINDS) | set(ignore)
    return [_strip(event) for event in events if event.get("kind") not in skipped]


# ----------------------------------------------------------------------------------------------- the log
class EventLog:
    """``events.jsonl`` of a campaign: append, read, fold, and step brackets.

    ``after_append`` is called with each event once it is on disk (a mirror, or a test that kills the walk there).
    """

    def __init__(self, path: Path | str, *, clock: Callable[[], float] = time.time, after_append: Callable[[dict[str, Any]], None] | None = None) -> None:
        self.path = Path(path)
        self.clock = clock
        self.after_append = after_append
        self._lock = threading.RLock()
        self._fold: Fold | None = None
        self._size = -1

    # ------------------------------------------------------------------ reading
    def _read_lines(self) -> tuple[list[dict[str, Any]], int]:
        """The events of the file and the size of the bytes they take (a torn last line excluded)."""
        try:
            data = self.path.read_bytes()
        except FileNotFoundError:
            return [], 0
        end = data.rfind(b"\n") + 1  # a last line without its newline was torn by a kill
        events = []
        lines = data[:end].split(b"\n")[:-1] if end else []
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError as error:
                raise EventLogCorrupt(f"{self.path}: line {number} is not JSON ({error})") from None
            if not isinstance(event, dict) or "kind" not in event:
                raise EventLogCorrupt(f"{self.path}: line {number} is not an event")
            events.append(event)
        return events, end

    def read(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._read_lines()[0]

    def state(self) -> Fold:
        """The fold of the log, kept as events are appended; read again when another process appended."""
        with self._lock:
            size = self.path.stat().st_size if self.path.exists() else 0
            if self._fold is None or size != self._size:
                events, _ = self._read_lines()
                self._fold = fold(events)
                self._size = size
            return self._fold

    # ------------------------------------------------------------------ writing
    def append(self, kind: str, **fields: Any) -> dict[str, Any]:
        if not isinstance(kind, str) or not kind:
            raise ValueError("an event has a kind")
        if {"seq", "time", "kind"} & set(fields):
            raise ValueError("seq, time and kind are the log's own fields")
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX)
                size = os.fstat(descriptor).st_size
                repaired = 0
                if size and self._last_byte(descriptor, size) != b"\n":
                    data = self._all(descriptor, size)
                    keep = data.rfind(b"\n") + 1
                    os.ftruncate(descriptor, keep)
                    repaired, size = size - keep, keep
                state = self._state_at(size)
                pending = []
                if repaired:
                    pending.append({"kind": "log_repaired", "dropped_bytes": repaired})
                pending.append({"kind": kind, **fields})
                written = []
                for item in pending:
                    event = {"seq": state.last_seq + 1, "time": self.clock(), **item}
                    line = (dumps(event) + "\n").encode("utf-8")
                    os.lseek(descriptor, 0, os.SEEK_END)
                    view = memoryview(line)
                    while view:
                        view = view[os.write(descriptor, view):]
                    os.fsync(descriptor)
                    state.apply(event)
                    size += len(line)
                    written.append(event)
                self._fold, self._size = state, size
            finally:
                os.close(descriptor)
        if self.after_append is not None:
            for event in written:
                self.after_append(event)
        return written[-1]

    @staticmethod
    def _last_byte(descriptor: int, size: int) -> bytes:
        os.lseek(descriptor, size - 1, os.SEEK_SET)
        return os.read(descriptor, 1)

    @staticmethod
    def _all(descriptor: int, size: int) -> bytes:
        os.lseek(descriptor, 0, os.SEEK_SET)
        chunks, left = [], size
        while left:
            chunk = os.read(descriptor, min(left, 1 << 20))
            if not chunk:
                break
            chunks.append(chunk)
            left -= len(chunk)
        return b"".join(chunks)

    def _state_at(self, size: int) -> Fold:
        if self._fold is not None and self._size == size:
            return self._fold
        events, _ = self._read_lines()
        return fold(events)

    # ------------------------------------------------------------------ steps
    def step(self, id: str, *, kind: str = "cpu", **inputs: Any) -> Step:
        """A bracket around one effect (see the module's text). ``kind`` is one of :data:`STEP_KINDS`."""
        if kind not in STEP_KINDS:
            raise ValueError(f"a step's kind is one of {', '.join(STEP_KINDS)}")
        return Step(self, id, kind, inputs)

    def once(self, id: str, effect: Callable[[], Mapping[str, Any]], *, kind: str = "cpu", **inputs: Any) -> dict[str, Any]:
        """Run ``effect`` as the step ``id`` unless it is done; its outputs either way."""
        with self.step(id, kind=kind, **inputs) as step:
            if not step.done_already:
                step.done(**dict(effect()))
        return dict(step.outputs or {})

    def interrupt(self, id: str, **fields: Any) -> dict[str, Any]:
        """Close an open step as interrupted (recovery after a kill)."""
        step = self.state().steps.get(id)
        if step is None or step.state != "open":
            raise ValueError(f"the step {id} is not open")
        return self.append("step_interrupted", step=id, step_kind=step.kind, attempt=step.attempts, **fields)


class Step:
    """One bracket: see :meth:`EventLog.step`."""

    def __init__(self, log: EventLog, id: str, kind: str, inputs: Mapping[str, Any]) -> None:
        if not isinstance(id, str) or not id:
            raise ValueError("a step has an id")
        self.log = log
        self.id = id
        self.kind = kind
        self.inputs = json.loads(dumps(dict(inputs)))
        self.inputs_sha256 = digest(self.inputs)
        self.done_already = False
        self.outputs: dict[str, Any] | None = None
        self.attempt = 0
        self.started: dict[str, Any] | None = None
        self._closed = False

    def __enter__(self) -> Step:
        state = self.log.state()
        known = state.steps.get(self.id)
        if known is not None and known.state == "done":
            if known.inputs_sha256 and known.inputs_sha256 != self.inputs_sha256:
                raise StepConflict(f"the step {self.id} was done with other inputs than it is asked with now")
            self.done_already, self.outputs, self.attempt, self._closed = True, dict(known.outputs or {}), known.attempts, True
            return self
        if known is not None and known.state == "open":
            raise StepOpen(f"the step {self.id} is open: it is recovered before it is started again")
        if known is not None and known.inputs_sha256 and known.inputs_sha256 != self.inputs_sha256:
            raise StepConflict(f"the step {self.id} was started with other inputs than it is asked with now")
        self.attempt = (known.attempts if known is not None else 0) + 1
        self.started = self.log.append("step_started", step=self.id, step_kind=self.kind, attempt=self.attempt, inputs=self.inputs, inputs_sha256=self.inputs_sha256)
        return self

    def done(self, **outputs: Any) -> dict[str, Any]:
        if self.done_already:
            if json.loads(dumps(outputs)) != self.outputs:
                raise StepConflict(f"the step {self.id} is done with other outputs")
            return {"kind": "step_done", "step": self.id, "outputs": self.outputs}
        if self._closed:
            raise RuntimeError(f"the step {self.id} is closed")
        event = self.log.append("step_done", step=self.id, step_kind=self.kind, attempt=self.attempt, outputs=json.loads(dumps(outputs)))
        self.outputs = event["outputs"]
        self._closed = True
        return event

    def __exit__(self, kind: Any, error: Any, trace: Any) -> bool:
        if self._closed:
            return False
        if kind is None:
            self.log.append("step_failed", step=self.id, step_kind=self.kind, attempt=self.attempt, error="the step ended without its outputs")
            self._closed = True
            raise RuntimeError(f"the step {self.id} ended without s.done(...)")
        if issubclass(kind, Exception):
            self.log.append("step_failed", step=self.id, step_kind=self.kind, attempt=self.attempt, error=f"{kind.__name__}: {str(error)[:2000]}")
            self._closed = True
        # A BaseException that is no Exception (a kill, an interrupt, an exit) writes nothing: the step stays open.
        return False
