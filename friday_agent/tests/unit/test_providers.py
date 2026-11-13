"""Providers the host calls for a program: every call is written to a record."""

from __future__ import annotations

import dataclasses
import enum

import numpy as np
import pytest

from friday_agent.providers import RecordedProvider, recordable
from friday_agent.rows import RowWriter, read_rows


class Colour(enum.Enum):
    RED = "red"


@dataclasses.dataclass(frozen=True)
class Answer:
    ok: bool
    mask: np.ndarray
    label: Colour


class Service:
    base_url = "http://127.0.0.1:1"

    def __init__(self) -> None:
        self.asked: list[tuple] = []

    def health(self) -> bool:
        return True

    def segment(self, image, text, *, limit=5):
        self.asked.append((image, text, limit))
        return Answer(ok=True, mask=np.ones((40, 40), dtype=bool), label=Colour.RED)

    def refuse(self, text):
        return Answer(ok=False, mask=np.zeros((2, 2), dtype=bool), label=Colour.RED)

    def fail(self, text):
        raise ConnectionError("http://127.0.0.1:1 refused")


class Clock:
    def __init__(self) -> None:
        self.now = 10.0

    def __call__(self) -> float:
        self.now += 0.25
        return self.now


def _recorded(record=None):
    rows: list[dict] = []
    service = Service()
    proxy = RecordedProvider(service, "sam3", record if record is not None else rows.append, clock=Clock())
    return service, proxy, rows


def test_a_call_reaches_the_provider_unchanged_and_returns_its_result():
    service, proxy, rows = _recorded()
    image = np.zeros((4, 5, 3), dtype=np.uint8)

    answer = proxy.segment(image, "robot arm", limit=3)

    assert service.asked == [(image, "robot arm", 3)] and service.asked[0][0] is image
    assert isinstance(answer, Answer) and answer.ok and answer.mask.shape == (40, 40)
    assert len(rows) == 1


def test_the_row_tells_provider_method_time_request_and_the_whole_result():
    _, proxy, rows = _recorded()
    image = np.arange(4 * 6 * 3, dtype=np.uint8).reshape(4, 6, 3)

    proxy.segment(image, "robot arm", limit=3)

    row = rows[0]
    assert (row["provider"], row["method"], row["ok"], row["raised"]) == ("sam3", "segment", True, None)
    assert row["wall_ms"] == pytest.approx(250.0)
    # The image that was sent is in the step rows already: told by type, shape and digest.
    sent = row["request"]["args"][0]
    assert sent["$array_of"] == "|u1" and sent["shape"] == [4, 6, 3] and len(sent["sha256"]) == 64
    assert row["request"]["args"][1] == "robot arm" and row["request"]["kwargs"] == {"limit": 3}
    # The result is kept whole.
    assert row["result"]["$type"] == "Answer" and row["result"]["label"] == "red"
    assert isinstance(row["result"]["mask"], np.ndarray) and row["result"]["mask"].all()


def test_a_result_that_says_not_ok_is_recorded_as_failed_and_returned():
    _, proxy, rows = _recorded()

    answer = proxy.refuse("x")

    assert answer.ok is False and rows[0]["ok"] is False and rows[0]["raised"] is None


def test_an_exception_of_the_provider_is_recorded_by_its_type_and_raised_again():
    _, proxy, rows = _recorded()

    with pytest.raises(ConnectionError, match="refused"):
        proxy.fail("x")

    assert rows[0]["raised"] == "ConnectionError" and rows[0]["ok"] is False and rows[0]["result"] is None
    assert "127.0.0.1" not in repr(rows[0])  # the text of the exception names an endpoint of the host


def test_health_and_plain_attributes_pass_through_without_a_row():
    _, proxy, rows = _recorded()

    assert proxy.health() is True and proxy.base_url == "http://127.0.0.1:1"
    assert rows == []


def test_a_row_that_cannot_be_written_is_raised_in_place_of_the_result():
    def broken(fields):
        raise OSError("disk full")

    service, proxy, _ = _recorded(record=broken)

    with pytest.raises(OSError, match="disk full"):
        proxy.segment(np.zeros(3), "x")
    assert len(service.asked) == 1  # the provider was called; its answer is not handed on


def test_a_recorded_row_can_be_written_by_the_row_writer(tmp_path):
    _, proxy, rows = _recorded()
    proxy.segment(np.zeros((30, 30, 3), dtype=np.uint8), "x")
    proxy.refuse(object())  # an argument of a kind a row cannot hold

    writer = RowWriter(tmp_path / "record", "record")
    for row in rows:
        writer.write("event", row)
    writer.close()

    written = read_rows(tmp_path / "record", "record")
    assert written[0]["result"]["mask"]["$array"]["shape"] == [40, 40]
    assert written[1]["request"]["args"][0] == {"$unrecorded": "object"}


def test_recordable_never_raises_on_values_of_other_kinds():
    value = {"a": [np.float32(1.5), {1: object()}], "b": np.array(["x"]), "c": (Colour.RED, None)}

    told = recordable(value, whole_arrays=True)

    assert told == {"a": [1.5, {"1": {"$unrecorded": "object"}}], "b": {"$unrecorded": "array of <U1"}, "c": ["red", None]}


def test_a_small_array_of_a_request_is_kept_and_a_large_one_is_told_by_its_digest():
    _, proxy, rows = _recorded()

    proxy.segment(np.arange(64.0), "x")
    proxy.segment(np.arange(65.0), "x")

    assert isinstance(rows[0]["request"]["args"][0], np.ndarray)
    assert rows[1]["request"]["args"][0]["shape"] == [65]
