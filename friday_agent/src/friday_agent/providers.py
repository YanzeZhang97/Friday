"""Providers the host calls on a program's behalf, with every call in the public record.

A program has no network: when one of its tools needs a perception or a
planning service, the host process makes the request (runbook, section 4,
item 4). :class:`RecordedProvider` is the proxy the host puts around such a
provider. It changes nothing about the call and writes one row per call --
which provider, which method, how long it took in real time, what was asked
and what came back -- so that a later replay can tell a changed program from
a service that answered differently.

What is asked and what comes back are public: they are built from the public
observation and are returned to the program anyway. Large arrays of a request
(the image that was sent) are told by type, shape and digest, because the
frame itself is already in the step rows; results are kept whole.

A failure is told without the host (framework 0.5.0). Upstream's HTTP client
puts the address of the service, and sometimes the text the service answered,
into the error it returns; that error went to the program and into the public
record. :func:`public_error` keeps the code, whether the failure is
recoverable, every detail that names nothing of the host, the kind of the
failure and the HTTP status, and names the details it withheld. This is a
correction made by the framework, not something an agent learned (framework
register: "provider failures").
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import re
import time
from collections.abc import Callable, Mapping
from typing import Any

import numpy as np
from cap_harness.errors import ApiError

REQUEST_ARRAY_ELEMENTS = 64
_NUMERIC_KINDS = "biuf"


def recordable(value: Any, *, whole_arrays: bool) -> Any:
    """``value`` as something a record row can hold; nothing raises.

    Records of upstream's contracts become mappings with their class under
    ``$type``; a value of a kind a row cannot hold is told by its type.
    """
    if value is None or type(value) in (bool, int, float, str):
        return value
    if isinstance(value, np.generic):
        return recordable(value.item(), whole_arrays=whole_arrays)
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in _NUMERIC_KINDS:
            return {"$unrecorded": f"array of {value.dtype}"}
        if whole_arrays or value.size <= REQUEST_ARRAY_ELEMENTS:
            return value
        return {
            "$array_of": value.dtype.str,
            "shape": list(value.shape),
            "sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest(),
        }
    if isinstance(value, enum.Enum):
        return recordable(value.value, whole_arrays=whole_arrays)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {
            field.name: recordable(getattr(value, field.name), whole_arrays=whole_arrays)
            for field in dataclasses.fields(value)
        }
        return {"$type": type(value).__name__, **fields}
    if isinstance(value, Mapping):
        return {str(key): recordable(item, whole_arrays=whole_arrays) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [recordable(item, whole_arrays=whole_arrays) for item in value]
    return {"$unrecorded": type(value).__name__}


# ----------------------------------------------------------------- failures without the host
# Details that are about the service and not about the request, whatever they hold.
WITHHELD_DETAILS = frozenset({"url", "base_url", "endpoint", "host", "port", "response"})
ADDRESS_WITHHELD = "(address withheld)"
_ADDRESS = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s\"'<>)\]]+")
_HOST_MARKS = re.compile(
    r"://|\blocalhost\b|\b\d{1,3}(?:\.\d{1,3}){3}\b|\bhost\s*=|\bport\s*=|:\d{2,5}\b|(?:^|[\s'\"(=,:])/[\w.\-]+/"
    r"|\b0x[0-9a-fA-F]{6,}\b|Traceback|File \"",
)
_HTTP_STATUS = re.compile(r"\bHTTP (\d{3})\b")
# The kinds a failure is told by, first match first. A fixed vocabulary: no text of the service is passed on.
_KINDS = (
    ("resource_exhausted", re.compile(r"out of memory", re.IGNORECASE)),
    ("timeout", re.compile(r"timed out|timeout", re.IGNORECASE)),
    ("connection_failed", re.compile(r"connection refused|max retries exceeded|failed to establish|connection (?:error|aborted|reset)", re.IGNORECASE)),
    ("invalid_response", re.compile(r"invalid json|must be an object", re.IGNORECASE)),
)
MAX_DETAIL_TEXT = 200


def names_the_host(text: str) -> bool:
    """Whether ``text`` carries an address, a path, an object address or a traceback of the host."""
    return _HOST_MARKS.search(text) is not None


def _reduced(code: str, message: str, details: Mapping[str, Any], provider: str | None) -> tuple[str, dict[str, Any]] | None:
    """The message and the details of a failure without the host, or None when nothing has to change."""
    texts = [message]
    withheld: list[str] = []
    kept: dict[str, Any] = {}

    def public(value: Any) -> tuple[bool, Any]:
        if isinstance(value, str):
            texts.append(value)
            return (not names_the_host(value), value[:MAX_DETAIL_TEXT])
        if isinstance(value, Mapping):
            items = {str(key): public(item) for key, item in value.items()}
            return (all(ok for ok, _ in items.values()), {key: item for key, (_, item) in items.items()})
        if isinstance(value, list | tuple):
            items_ = [public(item) for item in value]
            return (all(ok for ok, _ in items_), type(value)(item for _, item in items_))
        return (True, value)

    for key, value in details.items():
        ok, told = public(value)
        if key in WITHHELD_DETAILS or not ok:
            withheld.append(str(key))
        else:
            kept[str(key)] = told
    if not withheld and not names_the_host(message):
        return None
    whole = "\n".join(texts)
    status = kept.get("status_code")
    if type(status) is not int:
        found = _HTTP_STATUS.search(whole)
        status = int(found.group(1)) if found else None
    kind = next((name for name, pattern in _KINDS if pattern.search(whole)), "http_error" if status is not None else None)
    out: dict[str, Any] = {}
    if provider is not None:
        out["provider"] = provider
    out.update(kept)
    if kind is not None:
        out["failure"] = kind
    if status is not None:
        out["http_status"] = status
    out["withheld"] = tuple(sorted(withheld))
    if names_the_host(message):
        attempts = kept.get("attempts")
        message = f"{provider or 'provider'} provider: {code}"
        if status is not None:
            message += f", HTTP {status}"
        if type(attempts) is int:
            message += f" after {attempts} attempts"
    return message, out


def public_error(error: ApiError, *, provider: str | None) -> ApiError:
    """``error`` as a program and the public record are told it: nothing of the host, everything else."""
    reduced = _reduced(error.code.value, error.message, error.details, provider)
    if reduced is None:
        return error
    message, details = reduced
    return ApiError(code=error.code, message=message, recoverable=error.recoverable, details=details)


def public_result(result: Any, *, provider: str | None) -> Any:
    """A provider's result with the failure it carries reduced (:func:`public_error`); otherwise the result itself."""
    error = getattr(result, "error", None)
    if not isinstance(error, ApiError) or not dataclasses.is_dataclass(result) or isinstance(result, type):
        return result
    reduced = public_error(error, provider=provider)
    return result if reduced is error else dataclasses.replace(result, error=reduced)


def public_row(row: Any, *, provider: str | None = None) -> Any:
    """A recorded row as a role is told it: failures reduced, addresses in other texts withheld.

    For rows that were written before failures were reduced at the call
    (framework 0.4.0 and earlier). The row that was read is not changed.
    """
    if isinstance(row, Mapping):
        if provider is None and isinstance(row.get("provider"), str):
            provider = row["provider"]
        if row.get("$type") == "ApiError" and isinstance(row.get("details"), Mapping):
            reduced = _reduced(str(row.get("code")), str(row.get("message", "")), row["details"], provider)
            if reduced is not None:
                message, details = reduced
                details["withheld"] = list(details["withheld"])
                return {**row, "message": message, "details": public_row(details, provider=provider)}
        return {key: public_row(value, provider=provider) for key, value in row.items()}
    if isinstance(row, list):
        return [public_row(item, provider=provider) for item in row]
    if isinstance(row, str):
        return _ADDRESS.sub(ADDRESS_WITHHELD, row)
    return row


def _public_exception(failure: Exception, provider: str, method: str) -> Exception:
    """What is raised to the tool above in place of ``failure``: the same kind, without the host in its text."""
    carried = getattr(failure, "error", None)
    if isinstance(carried, ApiError):
        reduced = public_error(carried, provider=provider)
        if reduced is carried:
            return failure
        try:
            return type(failure)(reduced)
        except Exception:  # noqa: BLE001 - a class that is not built from its error
            return RuntimeError(reduced.message)
    if not names_the_host(str(failure)):
        return failure
    text = f"{provider}.{method} raised {type(failure).__name__}"
    try:
        return type(failure)(text)
    except Exception:  # noqa: BLE001 - a class that is not built from a text
        return RuntimeError(text)


class RecordedProvider:
    """A provider whose calls are written to a record by ``record(fields)``.

    A failure is handed on and recorded without the host (:func:`public_error`).
    ``health`` and attributes that are not callable pass through. When the
    record cannot be written, what ``record`` raises is raised to the caller
    in place of the result: the gated adapter has then ended the episode.
    """

    def __init__(
        self,
        provider: Any,
        name: str,
        record: Callable[[Mapping[str, Any]], None],
        *,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._provider = provider
        self._name = name
        self._record = record
        self._clock = clock

    def __getattr__(self, attribute: str) -> Any:
        target = getattr(self._provider, attribute)
        if not callable(target) or attribute == "health":
            return target

        def call(*args: Any, **kwargs: Any) -> Any:
            fields: dict[str, Any] = {
                "provider": self._name,
                "method": attribute,
                "request": {
                    "args": recordable(args, whole_arrays=False),
                    "kwargs": recordable(kwargs, whole_arrays=False),
                },
            }
            started = self._clock()
            raised: str | None = None
            result: Any = None
            try:
                result = target(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - recorded by its type and raised again below
                raised = type(exc).__name__
                failure = exc
            fields["wall_ms"] = (self._clock() - started) * 1000.0
            fields["raised"] = raised
            if raised is None:
                # What the caller gets and what the record keeps are the same reduced result.
                result = public_result(result, provider=self._name)
                ok = getattr(result, "ok", None)
                fields["ok"] = ok if type(ok) is bool else None
                fields["result"] = recordable(result, whole_arrays=True)
            else:
                fields["ok"] = False
                fields["result"] = None
            self._record(fields)
            if raised is not None:
                told = _public_exception(failure, self._name, attribute)
                if told is failure:
                    raise failure
                raise told from None
            return result

        return call
