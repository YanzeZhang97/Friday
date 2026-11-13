"""Public record of an episode.

What is written here is what an offline role may read after the episode: the
task as the robot was told it, the declared limits, every control step that
was sent with its public observation, every judgement of a monitor, and the
lifecycle events. Nothing in it comes from the host sink.

``MemoryPublicRecorder`` keeps the rows in memory, observations as objects.
``DiskPublicRecorder`` writes them to a public record directory
(:mod:`friday_agent.rows`): images, depth, calibration and timestamps as they
were given, nothing rounded.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from friday_agent.rows import RowWriter

PUBLIC_RECORD = "record"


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
