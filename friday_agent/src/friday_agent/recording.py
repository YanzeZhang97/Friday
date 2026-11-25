"""Public record of an episode.

What is written here is what an offline role may read after the episode: the
task as the robot was told it, the declared limits, every control step that
was sent with its public observation, every judgement of a monitor, and the
lifecycle events. Nothing in it comes from the host sink.

``MemoryPublicRecorder`` keeps the rows in memory, observations as objects.
``DiskPublicRecorder`` writes them to a public record directory
(:mod:`friday_agent.rows`): images, depth, calibration and timestamps as they
were given, nothing rounded.

``TimedPublicRecorder`` (framework 0.27.0) is the host's own clock beside a
recorder: it hands every row on unchanged and writes, to a file of the host
only, when the row arrived and when it had been written. The public record
of a run is byte for byte what it is without it; nothing a program, a
monitor or an offline role reads holds these times.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Protocol

from friday_agent.rows import RowWriter

PUBLIC_RECORD = "record"
TIMING_FILE = "timing.jsonl"  # host-only: the wall clock of every public row of a run (framework 0.27.0)


class PublicRecorder(Protocol):
    """Receiver of public rows."""

    def on_reset(self, row: Mapping[str, Any]) -> None: ...

    def on_step(self, row: Mapping[str, Any]) -> None: ...

    def on_monitor(self, row: Mapping[str, Any]) -> None: ...

    def on_event(self, row: Mapping[str, Any]) -> None: ...


class MemoryPublicRecorder:
    """Public rows of one or more episodes, in arrival order."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def _add(self, record: str, row: Mapping[str, Any]) -> None:
        self.rows.append({"record": record, **row})

    def _of(self, record: str) -> list[dict[str, Any]]:
        return [row for row in self.rows if row["record"] == record]

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self._add("reset", row)

    def on_step(self, row: Mapping[str, Any]) -> None:
        self._add("step", row)

    def on_monitor(self, row: Mapping[str, Any]) -> None:
        self._add("monitor", row)

    def on_event(self, row: Mapping[str, Any]) -> None:
        self._add("event", row)

    @property
    def resets(self) -> list[dict[str, Any]]:
        return self._of("reset")

    @property
    def steps(self) -> list[dict[str, Any]]:
        return self._of("step")

    @property
    def monitors(self) -> list[dict[str, Any]]:
        return self._of("monitor")

    @property
    def events(self) -> list[dict[str, Any]]:
        return self._of("event")


class DiskPublicRecorder:
    """Public rows of one run, written to a directory as they arrive.

    The directory holds what an offline role is handed after the episode and
    nothing else: it is written by this recorder only, and this recorder is
    given public rows only. A row that cannot be written raises; the gated
    adapter then ends the episode and marks it as not counted.
    """

    def __init__(self, directory: Path | str) -> None:
        self._writer = RowWriter(directory, PUBLIC_RECORD)
        self.directory = self._writer.directory

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self._writer.write("reset", row)

    def on_step(self, row: Mapping[str, Any]) -> None:
        self._writer.write("step", row)

    def on_monitor(self, row: Mapping[str, Any]) -> None:
        self._writer.write("monitor", row)

    def on_event(self, row: Mapping[str, Any]) -> None:
        self._writer.write("event", row)

    def close(self) -> None:
        self._writer.close()


class TimedPublicRecorder:
    """Host-only: when each public row of a run arrived, beside the recorder that writes it (framework 0.27.0).

    Every row goes to ``inner`` as it came. For the n-th row handed on (the
    n-th line of the public record, counted from 0) one line is appended to
    ``path``, a file of the host: ``n``, the kind of record, the name of the
    event if it is one, the wall clock at arrival (``arrived``, seconds since
    the epoch) and two readings of a monotonic clock, at arrival (``a``) and
    after ``inner`` had written the row (``w``). The time a row took to be
    written (images and depth of a control step) can so be told apart from
    the time between two rows. A row ``inner`` refuses leaves no line and the
    refusal is raised as it was.
    """

    def __init__(
        self,
        inner: PublicRecorder,
        path: Path | str,
        *,
        wall: Callable[[], float] = time.time,
        monotonic: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._inner = inner
        self._wall, self._monotonic = wall, monotonic
        self.path = Path(path)
        self._stream = os.fdopen(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", buffering=1, encoding="utf-8")
        self._count = 0

    def _timed(self, record: str, row: Mapping[str, Any], write: Callable[[Mapping[str, Any]], None]) -> None:
        arrived, a = self._wall(), self._monotonic()
        write(row)
        w = self._monotonic()
        event = row.get("event") if record == "event" else None
        line = {"n": self._count, "record": record, "event": event if isinstance(event, str) else None, "arrived": arrived, "a": a, "w": w}
        self._stream.write(json.dumps(line, sort_keys=True, allow_nan=False) + "\n")
        self._count += 1

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self._timed("reset", row, self._inner.on_reset)

    def on_step(self, row: Mapping[str, Any]) -> None:
        self._timed("step", row, self._inner.on_step)

    def on_monitor(self, row: Mapping[str, Any]) -> None:
        self._timed("monitor", row, self._inner.on_monitor)

    def on_event(self, row: Mapping[str, Any]) -> None:
        self._timed("event", row, self._inner.on_event)

    def close(self) -> None:
        try:
            close = getattr(self._inner, "close", None)
            if close is not None:
                close()
        finally:
            self._stream.close()
