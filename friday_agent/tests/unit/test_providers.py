"""Providers the host calls for a program: every call is written to a record."""

from __future__ import annotations

import dataclasses
import enum

import numpy as np
import pytest

from cap_harness.contracts import SegmentationSet
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.providers.http import ProviderHttpError

from friday_agent.providers import RecordedProvider, public_error, public_row, recordable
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

    with pytest.raises(ConnectionError) as raised:
        proxy.fail("x")

    assert rows[0]["raised"] == "ConnectionError" and rows[0]["ok"] is False and rows[0]["result"] is None
    assert "127.0.0.1" not in repr(rows[0])  # the text of the exception names an endpoint of the host
    # ... and so it is not what the caller is told: the tool above would hand the text on to the program.
    assert "127.0.0.1" not in str(raised.value) and "sam3.fail raised ConnectionError" in str(raised.value)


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


# ------------------------------------------------- failures are told without the host (framework 0.5.0)
ENDPOINT = "http://127.0.0.1:8114/segment"


def _unavailable() -> ApiError:
    """What upstream's HTTP client builds when a service answers 500 three times (v1.0)."""
    return ApiError(
        code=ErrorCode.PROVIDER_UNAVAILABLE,
        message=f"Provider unavailable after 3 attempts: {ENDPOINT}",
        details={"url": ENDPOINT, "attempts": 3, "error": "transient HTTP 500"},
    )


class Failing:
    def unavailable(self, text):
        return SegmentationSet(ok=False, segmentations=(), error=_unavailable())

    def unreachable(self, pose):
        return SegmentationSet(
            ok=False,
            segmentations=(),
            error=ApiError(ErrorCode.IK_UNREACHABLE, "the target is out of reach", details={"residual_m": 0.21, "backend": "pyroki"}),
        )

    def http(self, text):
        raise ProviderHttpError(_unavailable())

    def plain(self, text):
        raise ValueError("the mask is empty")


def _failing():
    rows: list[dict] = []
    return RecordedProvider(Failing(), "sam3", rows.append, clock=Clock()), rows


def test_a_failure_that_names_an_endpoint_reaches_the_caller_and_the_record_without_it():
    proxy, rows = _failing()

    answer = proxy.unavailable("handle")

    assert "127.0.0.1" not in repr(answer) and "8114" not in repr(answer)
    assert "127.0.0.1" not in repr(rows) and "8114" not in repr(rows)


def test_a_reduced_failure_keeps_its_code_and_what_helps_a_program_decide():
    proxy, rows = _failing()

    error = proxy.unavailable("handle").error

    assert error.code is ErrorCode.PROVIDER_UNAVAILABLE and error.recoverable is True
    assert dict(error.details) == {
        "provider": "sam3",
        "attempts": 3,
        "error": "transient HTTP 500",
        "failure": "http_error",
        "http_status": 500,
        "withheld": ("url",),
    }
    assert error.message == "sam3 provider: provider_unavailable, HTTP 500 after 3 attempts"
    assert rows[0]["result"]["error"]["details"]["http_status"] == 500 and rows[0]["ok"] is False


def test_a_failure_that_names_nothing_of_the_host_is_passed_on_as_it_is():
    proxy, _ = _failing()

    error = proxy.unreachable(None).error

    assert error.message == "the target is out of reach"
    assert dict(error.details) == {"residual_m": 0.21, "backend": "pyroki"}


def test_the_text_a_service_answered_is_withheld_and_its_kind_is_told():
    body = 'RuntimeError: CUDA out of memory. Tried to allocate 2.00 GiB\n  File "/data/home/someone/serve.py", line 9'
    error = ApiError(
        ErrorCode.PROVIDER_UNAVAILABLE,
        f"Provider returned HTTP 500: {ENDPOINT}",
        details={"url": ENDPOINT, "status_code": 500, "response": body, "attempt": 1},
    )

    reduced = public_error(error, provider="sam3")

    assert "/data/home" not in repr(reduced) and "8114" not in repr(reduced)
    assert reduced.details["failure"] == "resource_exhausted" and reduced.details["http_status"] == 500
    assert reduced.details["status_code"] == 500 and reduced.details["attempt"] == 1
    assert reduced.details["withheld"] == ("response", "url")


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("HTTPConnectionPool(host='127.0.0.1', port=8114): Max retries exceeded with url: /segment", "connection_failed"),
        ("HTTPConnectionPool(host='127.0.0.1', port=8114): Read timed out. (read timeout=30)", "timeout"),
    ],
)
def test_the_kind_of_a_failure_is_told_from_a_text_that_is_itself_withheld(text, kind):
    error = ApiError(ErrorCode.PROVIDER_UNAVAILABLE, f"HTTP request to provider failed: {ENDPOINT}", details={"url": ENDPOINT, "error": text, "attempt": 2})

    reduced = public_error(error, provider="sam3")

    assert reduced.details["failure"] == kind and reduced.details["withheld"] == ("error", "url")
    assert "127.0.0.1" not in repr(reduced) and "8114" not in repr(reduced)


def test_an_exception_that_carries_a_structured_failure_is_raised_again_with_the_reduced_one():
    proxy, rows = _failing()

    with pytest.raises(ProviderHttpError) as raised:
        proxy.http("handle")

    assert raised.value.error.details["http_status"] == 500
    assert "8114" not in str(raised.value) and "8114" not in repr(raised.value.error) and "8114" not in repr(rows)


def test_an_exception_whose_text_names_nothing_of_the_host_is_raised_as_it_was():
    proxy, _ = _failing()

    with pytest.raises(ValueError, match="the mask is empty"):
        proxy.plain("handle")


def test_a_row_that_was_recorded_before_the_reduction_is_reduced_when_it_is_read_for_a_role():
    row = {
        "event": "provider_call",
        "provider": "sam3",
        "result": {
            "$type": "SegmentationSet",
            "ok": False,
            "error": {
                "$type": "ApiError",
                "code": "provider_unavailable",
                "message": f"Provider unavailable after 3 attempts: {ENDPOINT}",
                "recoverable": True,
                "details": {"attempts": 3, "error": "transient HTTP 500", "url": ENDPOINT},
            },
        },
        "notes": [f"fallback after: Provider unavailable after 3 attempts: {ENDPOINT}"],
    }

    told = public_row(row)

    assert "127.0.0.1" not in repr(told) and "8114" not in repr(told)
    error = told["result"]["error"]
    assert error["code"] == "provider_unavailable" and error["recoverable"] is True
    assert error["details"]["http_status"] == 500 and error["details"]["withheld"] == ["url"]
    assert told["notes"] == ["fallback after: Provider unavailable after 3 attempts: (address withheld)"]
    assert "8114" in repr(row)  # the row that was read is not changed
