"""The host's clock beside the public recorder (framework 0.27.0): rows go on unchanged, their times stay with the host."""

import json
import os
import stat

import pytest

from friday_agent.recording import TIMING_FILE, DiskPublicRecorder, MemoryPublicRecorder, TimedPublicRecorder
from friday_agent.rows import read_rows


class _Clock:
    def __init__(self, start: float, tick: float) -> None:
        self.now, self.tick = start, tick

    def __call__(self) -> float:
        self.now += self.tick
        return self.now


def _rows():
    return [
        ("on_reset", {"task": "t"}),
        ("on_event", {"event": "skill_search", "planner": {"kind": "search"}}),
        ("on_step", {"step_index": 1}),
        ("on_monitor", {"monitor": "m", "verdict": "ok"}),
        ("on_event", {"event": "motion_plan", "status": "validated"}),
    ]


def test_every_row_goes_to_the_recorder_as_it_came_and_leaves_one_line_of_the_hosts_clock(tmp_path):
    inner = MemoryPublicRecorder()
    timed = TimedPublicRecorder(inner, tmp_path / TIMING_FILE, wall=_Clock(1000.0, 1.0), monotonic=_Clock(5.0, 0.25))
    for method, row in _rows():
        getattr(timed, method)(row)
    timed.close()

    assert inner.rows == [{"record": method[3:], **row} for method, row in _rows()]
    lines = [json.loads(line) for line in (tmp_path / TIMING_FILE).read_text(encoding="utf-8").splitlines()]
    assert [line["n"] for line in lines] == [0, 1, 2, 3, 4]
    assert [line["record"] for line in lines] == ["reset", "event", "step", "monitor", "event"]
    assert [line["event"] for line in lines] == [None, "skill_search", None, None, "motion_plan"]
    # One reading of the wall clock at arrival; two of the monotonic clock, at arrival and after the row was written.
    assert [line["arrived"] for line in lines] == [1001.0, 1002.0, 1003.0, 1004.0, 1005.0]
    assert [(line["a"], line["w"]) for line in lines] == [(5.25, 5.5), (5.75, 6.0), (6.25, 6.5), (6.75, 7.0), (7.25, 7.5)]
    assert all(set(line) == {"n", "record", "event", "arrived", "a", "w"} for line in lines)


def test_the_public_record_is_byte_for_byte_what_it_is_without_the_clock(tmp_path):
    plain = DiskPublicRecorder(tmp_path / "plain")
    timed = TimedPublicRecorder(DiskPublicRecorder(tmp_path / "timed"), tmp_path / TIMING_FILE)
    for method, row in _rows():
        getattr(plain, method)(row)
        getattr(timed, method)(row)
    plain.close()
    timed.close()

    assert (tmp_path / "plain" / "record.jsonl").read_bytes() == (tmp_path / "timed" / "record.jsonl").read_bytes()
    assert sorted(path.name for path in (tmp_path / "timed").iterdir()) == sorted(path.name for path in (tmp_path / "plain").iterdir())
    # No time of the host's clock is in a row of the public record, and the n-th line of the clock is the n-th row.
    rows = read_rows(tmp_path / "timed", "record")
    assert not any(key in row for row in rows for key in ("arrived", "a", "w"))
    lines = [json.loads(line) for line in (tmp_path / TIMING_FILE).read_text(encoding="utf-8").splitlines()]
    assert [line["record"] for line in lines] == [row["record"] for row in rows] and len(lines) == len(rows)
    assert all(later["a"] >= earlier["w"] >= earlier["a"] for earlier, later in zip(lines, lines[1:]))


def test_the_file_of_the_clock_is_the_owners_and_is_not_written_over(tmp_path):
    timed = TimedPublicRecorder(MemoryPublicRecorder(), tmp_path / TIMING_FILE)
    timed.on_event({"event": "x"})
    timed.close()

    assert stat.S_IMODE(os.stat(tmp_path / TIMING_FILE).st_mode) == 0o600
    with pytest.raises(FileExistsError):
        TimedPublicRecorder(MemoryPublicRecorder(), tmp_path / TIMING_FILE)


def test_a_row_the_recorder_refuses_is_raised_as_it_was_and_leaves_no_line(tmp_path):
    class Refusing(MemoryPublicRecorder):
        def on_step(self, row):
            raise ValueError("cannot be written")

    timed = TimedPublicRecorder(Refusing(), tmp_path / TIMING_FILE)
    timed.on_event({"event": "x"})
    with pytest.raises(ValueError, match="cannot be written"):
        timed.on_step({"step_index": 1})
    timed.on_event({"event": "y"})
    timed.close()

    lines = [json.loads(line) for line in (tmp_path / TIMING_FILE).read_text(encoding="utf-8").splitlines()]
    assert [(line["n"], line["event"]) for line in lines] == [(0, "x"), (1, "y")]
