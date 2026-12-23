"""The frames one conversation may look at: recorded public observations, rebuilt on the Host's CPU.

A frame is one observation as a public record keeps it: the reset row of the conversation's look, or a row of a run
the conversation holds. It is named

* ``start``: the reset row of the look of the registered start. Class ``observation``: no program of the role ran.
* ``run:<name>@<step>``: the observation of a run the conversation holds, after control step ``<step>``; ``@0`` is
  the run's reset row. Class ``execution_feedback``: it shows what a program did.

The class goes with the frame wherever it goes: in what :meth:`FrameStore.get` returns and in the row the store
writes for each request.

What a frame is rebuilt from is the public record and nothing else: ``record.jsonl`` and ``arrays/`` of the run's
public directory, read the way :func:`friday_agent.replay._rebuild` reads them (arrays loaded and checked against the
digest in the row, data classes of upstream's contracts built again). No simulator is started, and nothing is read
from a run's host-only directory: a directory with ``host_only`` in its path is refused.

A run recorded lean keeps camera arrays at some steps only. Its other steps still have their rows (the robot state,
the time), but a frame of such a step is refused with a sentence that names the nearest steps that have images, so
that the role can ask for one of them.
"""

from __future__ import annotations

import bisect
import collections
import dataclasses
import json
import os
import re
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from cap_harness import contracts
from cap_harness.contracts import CameraObservation, Observation, RobotState

from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import load_array, read_rows

OBSERVATION = "observation"
EXECUTION_FEEDBACK = "execution_feedback"
CLASSES = (OBSERVATION, EXECUTION_FEEDBACK)
START = "start"
HOST_ONLY_PART = "host_only"
_RUN_FRAME = re.compile(r"^run:(?P<name>[^@\s]{1,200})@(?P<step>\d{1,7})$")
_NAME = re.compile(r"^[^@\s:]{1,200}$")
CACHED_FRAMES = 4  # rebuilt frames kept in memory (one frame of two cameras is about 9 MB)
SHOWN_RANGES = 12  # ranges of steps told in one sentence before "and more"


class FrameRefused(LookupError):
    """A frame that cannot be given; ``sentence`` is what the role is told."""

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)
        self.sentence = sentence


@dataclasses.dataclass(frozen=True)
class Frame:
    """One recorded observation, rebuilt: upstream's ``Observation`` with the cameras that were asked for."""

    id: str
    klass: str  # OBSERVATION or EXECUTION_FEEDBACK
    run: str | None  # the run's name; None for ``start``
    step: int
    time_s: float | None
    observation: Observation

    @property
    def cameras(self) -> tuple[str, ...]:
        return tuple(self.observation.cameras)

    @property
    def robot_state(self) -> RobotState:
        return self.observation.robot_state

    def camera(self, name: str) -> CameraObservation:
        if name not in self.observation.cameras:
            raise FrameRefused(f"The frame {self.id} has no camera {name!r}; its cameras are {', '.join(self.cameras)}.")
        return self.observation.cameras[name]

    def told(self) -> dict[str, Any]:
        """What every tool result says of its frame: the id, the class, the step and the time; never the look's name."""
        told: dict[str, Any] = {"frame": self.id, "class": self.klass}
        if self.run is not None:
            told.update(run=self.run, step=self.step)
        told["time_s"] = self.time_s
        return told


# ------------------------------------------------------------------------------ reading a record
def rebuild(directory: Path, node: Any) -> Any:
    """A part of a public row as the objects it was written from, as :func:`friday_agent.replay._rebuild` does it."""
    if isinstance(node, list):
        return [rebuild(directory, item) for item in node]
    if not isinstance(node, dict):
        return node
    if set(node) == {"$array"}:
        return load_array(directory, node["$array"])
    if set(node) == {"$float"}:
        return float(node["$float"])
    if "$array_of" in node:
        raise ValueError("the row keeps the digest of this array, not the array")
    fields = {key: rebuild(directory, value) for key, value in node.items() if key != "$type"}
    if "$type" in node:
        return getattr(contracts, node["$type"])(**fields)
    return fields


def _array_there(directory: Path, node: Any, files: dict[str, bool]) -> bool:
    """Whether ``node`` is an array the record holds (inline, or in an archive of its ``arrays/``), without loading it."""
    if not isinstance(node, Mapping) or set(node) != {"$array"} or not isinstance(node["$array"], Mapping):
        return False
    reference = node["$array"]
    if "data" in reference:
        return True
    name = reference.get("file")
    if not isinstance(name, str) or not isinstance(reference.get("sha256"), str):
        return False
    parts = Path(name).parts
    if len(parts) != 2 or parts[0] != "arrays" or name.startswith("/") or ".." in parts:
        return False
    if name not in files:
        files[name] = (directory / name).is_file()
    return files[name]


def _cameras_with_images(directory: Path, observation: Any, files: dict[str, bool]) -> tuple[str, ...]:
    """The cameras of a recorded observation whose colour and depth arrays are both in the record."""
    if not isinstance(observation, Mapping) or not isinstance(observation.get("cameras"), Mapping):
        return ()
    return tuple(
        sorted(
            name
            for name, camera in observation["cameras"].items()
            if isinstance(camera, Mapping) and _array_there(directory, camera.get("rgb"), files) and _array_there(directory, camera.get("depth_m"), files)
        )
    )


def ranges(steps: Iterable[int], *, limit: int = SHOWN_RANGES) -> str:
    """``0-5, 40, 80-82``: whole numbers as runs of consecutive ones, at most ``limit`` runs and then how many more."""
    ordered = sorted(set(steps))
    runs: list[tuple[int, int]] = []
    for step in ordered:
        if runs and step == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], step)
        else:
            runs.append((step, step))
    told = [str(a) if a == b else f"{a}-{b}" for a, b in runs[:limit]]
    if len(runs) > limit:
        told.append(f"and {sum(b - a + 1 for a, b in runs[limit:])} more")
    return ", ".join(told) if told else "none"


@dataclasses.dataclass
class _Source:
    """One permitted record: its rows by step, what of them is permitted, and which steps have images."""

    name: str | None  # None for the look
    directory: Path
    klass: str
    nodes: dict[int, Any]  # step -> the observation node of its row (0: the reset row)
    times: dict[int, float | None]
    images: dict[int, tuple[str, ...]]  # step -> cameras with both arrays
    permitted: set[int]

    def with_images(self) -> list[int]:
        return sorted(step for step in self.permitted if self.images.get(step))


def _read_source(name: str | None, directory: Path, klass: str) -> _Source:
    rows = read_rows(directory, PUBLIC_RECORD)
    nodes: dict[int, Any] = {}
    times: dict[int, float | None] = {}
    for row in rows:
        if row.get("record") == "reset" and 0 not in nodes:
            nodes[0], times[0] = row.get("observation"), _time(row.get("time_s", 0.0))
        elif row.get("record") == "step" and type(row.get("step_index")) is int and row["step_index"] > 0:
            # As replay reads a record: one row a step, the last one written if there were two.
            nodes[row["step_index"]], times[row["step_index"]] = row.get("observation"), _time(row.get("time_s"))
    if 0 not in nodes:
        raise ValueError(f"the public record in {directory} has no reset row")
    files: dict[str, bool] = {}
    images = {step: _cameras_with_images(directory, node, files) for step, node in nodes.items()}
    return _Source(name, directory, klass, nodes, times, images, set())


def _time(value: Any) -> float | None:
    if isinstance(value, dict) and set(value) == {"$float"}:
        return None
    return float(value) if type(value) in (int, float) else None


# ------------------------------------------------------------------------------ the store
class FrameStore:
    """The frames of one conversation: what it may see, given rebuilt on request, every request a row of ``log_path``.

    The machine permits: the look of the registered start (``permit(look, look=True)``, frame ``start``) and each run
    the conversation holds (``permit(run)``, frames ``run:<name>@<step>``). A run is any object with ``name`` and
    ``directory`` (the run's public record directory). Permitting again is harmless: the steps are added.
    """

    def __init__(self, log_path: Path | str | None = None, *, cache_frames: int = CACHED_FRAMES, clock: Callable[[], float] = time.time) -> None:
        self.log_path = None if log_path is None else Path(log_path)
        self._clock = clock
        self._start: _Source | None = None
        self._runs: dict[str, _Source] = {}
        self._cache: collections.OrderedDict[tuple[str, tuple[str, ...]], Frame] = collections.OrderedDict()
        self._cache_frames = max(0, int(cache_frames))
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ permitting
    def permit(self, run: Any, steps: Iterable[int] | None = None, *, look: bool = False) -> dict[str, Any]:
        """Let the conversation see ``run``: with ``look=True`` its reset row as ``start``, else its rows as ``run:<name>@<step>``.

        ``steps``: the steps of the run it may see (0 is the reset row); None: every step the record has. Returns the
        entry :meth:`permitted` lists for it.
        """
        directory = Path(getattr(run, "directory"))
        name = getattr(run, "name", None)
        if HOST_ONLY_PART in directory.resolve().parts or HOST_ONLY_PART in directory.parts:
            raise ValueError(f"a frame is read from a public record, never from a host-only directory: {directory}")
        if not (directory / f"{PUBLIC_RECORD}.jsonl").is_file():
            raise ValueError(f"{directory} holds no public record ({PUBLIC_RECORD}.jsonl)")
        with self._lock:
            if look:
                if self._start is not None:
                    if self._start.directory.resolve() != directory.resolve():
                        raise ValueError("this conversation's start is the look of another record already")
                    return self._entry_of(self._start)
                source = _read_source(None, directory, OBSERVATION)
                source.permitted = {0}
                self._start = source
                self._log({"op": "permit", "frame": START, "class": OBSERVATION, "steps": [0]})
                return self._entry_of(source)
            if not isinstance(name, str) or not _NAME.match(name):
                raise ValueError(f"a run is permitted by a name without '@', ':' or spaces, not {name!r}")
            source = self._runs.get(name)
            if source is None:
                source = _read_source(name, directory, EXECUTION_FEEDBACK)
            elif source.directory.resolve() != directory.resolve():
                raise ValueError(f"a run named {name!r} with another record is permitted already")
            asked = set(source.nodes) if steps is None else {int(step) for step in steps}
            added = asked & set(source.nodes)
            source.permitted |= added
            self._runs[name] = source
            self._log({"op": "permit", "run": name, "class": EXECUTION_FEEDBACK, "steps": ranges(added, limit=50), "not_in_record": sorted(asked - set(source.nodes))[:20]})
            return self._entry_of(source)

    def _entry_of(self, source: _Source) -> dict[str, Any]:
        if source.name is None:
            return {"frame": START, "class": source.klass, "images": bool(source.images.get(0)), "cameras": list(source.images.get(0, ()))}
        permitted = sorted(source.permitted)
        return {
            "frames": f"run:{source.name}@<step>",
            "run": source.name,
            "class": source.klass,
            "steps": ranges(permitted),
            "steps_with_images": ranges(source.with_images()),
        }

    def permitted(self) -> list[dict[str, Any]]:
        """What the conversation may see: ``start`` if it has a look, then one entry per run, in the order permitted."""
        with self._lock:
            entries = [] if self._start is None else [self._entry_of(self._start)]
            return entries + [self._entry_of(source) for source in self._runs.values()]

    def permitted_text(self) -> str:
        """The same, in one sentence."""
        told = []
        for entry in self.permitted():
            if "frame" in entry:
                told.append(START)
            else:
                told.append(f"run:{entry['run']}@<step> for steps {entry['steps']} (with images: {entry['steps_with_images']})")
        return "; ".join(told) if told else "none yet"

    # ------------------------------------------------------------------ resolving
    def _resolve(self, frame_id: Any) -> tuple[_Source, int]:
        if not isinstance(frame_id, str):
            raise FrameRefused("A frame is named `start` or `run:<name>@<step>`.")
        if frame_id == START:
            if self._start is None:
                raise FrameRefused(f"This conversation has no look of its start. It may see: {self.permitted_text()}.")
            return self._start, 0
        matched = _RUN_FRAME.match(frame_id)
        if matched is None:
            raise FrameRefused(f"A frame is named `start` or `run:<name>@<step>`, not {frame_id[:120]!r}.")
        name, step = matched.group("name"), int(matched.group("step"))
        source = self._runs.get(name)
        if source is None:
            raise FrameRefused(f"The frame {frame_id[:120]} is not one this conversation may see. It may see: {self.permitted_text()}.")
        if step not in source.permitted:
            if step in source.nodes:
                raise FrameRefused(f"Step {step} of run {name} is not one this conversation may see; it may see steps {ranges(source.permitted)}.")
            raise FrameRefused(f"Run {name} has no step {step}; its record has steps {ranges(source.nodes)}.")
        return source, step

    def _no_images(self, source: _Source, step: int, frame_id: str, missing: Iterable[str] = ()) -> FrameRefused:
        having = source.with_images()
        if source.images.get(step):
            return FrameRefused(f"The frame {frame_id} has images of {', '.join(source.images[step])} only, not of {', '.join(missing)}.")
        if not having:
            return FrameRefused(f"The frame {frame_id} has no camera images, and no step of this run that you may see has any.")
        place = bisect.bisect_left(having, step)
        nearest = [having[place - 1]] if place > 0 else []
        nearest += [having[place]] if place < len(having) else []
        named = " and ".join(f"run:{source.name}@{near}" for near in nearest)
        return FrameRefused(f"The frame {frame_id} has no camera images: this run's record keeps them at some steps only. The nearest frames that have them are {named}.")

    def classify(self, frame_id: str) -> str:
        """The class of a permitted frame (``observation`` or ``execution_feedback``); FrameRefused for any other."""
        with self._lock:
            source, _ = self._resolve(frame_id)
            return source.klass

    def told(self, frame_id: str) -> dict[str, Any]:
        """What :meth:`Frame.told` says of a permitted frame, without loading its arrays; FrameRefused for any other."""
        with self._lock:
            source, step = self._resolve(frame_id)
            told: dict[str, Any] = {"frame": frame_id, "class": source.klass}
            if source.name is not None:
                told.update(run=source.name, step=step)
            told["time_s"] = source.times.get(step)
            return told

    # ------------------------------------------------------------------ giving
    def get(self, frame_id: str, cameras: Iterable[str] | None = None) -> Frame:
        """The frame, rebuilt on the CPU from its public record: all its cameras with images, or those named.

        Raises :class:`FrameRefused` (with the sentence for the role) for a frame that is not permitted, a step
        without images, or a camera the frame does not have. Every request is a row of the log, with its class.
        """
        with self._lock:
            try:
                source, step = self._resolve(frame_id)
            except FrameRefused as refused:
                self._log({"op": "get", "frame": str(frame_id)[:200], "class": None, "outcome": "refused", "reason": refused.sentence})
                raise
            having = source.images.get(step, ())
            asked = tuple(having) if cameras is None else tuple(dict.fromkeys(cameras))
            missing = [name for name in asked if name not in having]
            if not asked or missing:
                node_cameras = source.nodes[step].get("cameras") if isinstance(source.nodes[step], Mapping) else None
                unknown = [name for name in missing if not (isinstance(node_cameras, Mapping) and name in node_cameras)]
                if unknown and having:
                    refused = FrameRefused(f"The frame {frame_id} has no camera {unknown[0]!r}; its cameras are {', '.join(having)}.")
                else:
                    refused = self._no_images(source, step, frame_id, missing)
                self._log({"op": "get", "frame": frame_id, "class": source.klass, "outcome": "refused", "reason": refused.sentence})
                raise refused
            key = (frame_id, asked)
            frame = self._cache.get(key)
            if frame is None:
                node = dict(source.nodes[step])
                node["cameras"] = {name: source.nodes[step]["cameras"][name] for name in asked}
                observation = rebuild(source.directory, node)
                if not isinstance(observation, Observation):
                    raise ValueError(f"the row of {frame_id} does not hold an observation")
                frame = Frame(frame_id, source.klass, source.name, step, source.times.get(step), observation)
                if self._cache_frames:
                    self._cache[key] = frame
                    while len(self._cache) > self._cache_frames:
                        self._cache.popitem(last=False)
            else:
                self._cache.move_to_end(key)
            self._log({"op": "get", "frame": frame_id, "class": source.klass, "run": source.name, "step": step, "cameras": list(asked), "outcome": "ok"})
            return frame

    def robot_state(self, frame_id: str) -> RobotState:
        """The robot state of a permitted frame, also of a step recorded without images."""
        with self._lock:
            source, step = self._resolve(frame_id)
            node = source.nodes[step]
            if not isinstance(node, Mapping) or "robot_state" not in node:
                raise FrameRefused(f"The record of {frame_id} keeps no robot state.")
            state = rebuild(source.directory, node["robot_state"])
            self._log({"op": "robot_state", "frame": frame_id, "class": source.klass, "outcome": "ok"})
            return state

    # ------------------------------------------------------------------ the log
    def _log(self, row: Mapping[str, Any]) -> None:
        if self.log_path is None:
            return
        line = json.dumps({"time": self._clock(), **row}, sort_keys=True, ensure_ascii=False, default=repr) + "\n"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.log_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            data = memoryview(line.encode("utf-8"))
            while data:
                data = data[os.write(descriptor, data):]
        finally:
            os.close(descriptor)
