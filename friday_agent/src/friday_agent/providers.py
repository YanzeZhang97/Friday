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
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import time
from collections.abc import Callable, Mapping
from typing import Any

import numpy as np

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


class RecordedProvider:
    """A provider whose calls are written to a record by ``record(fields)``.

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
                ok = getattr(result, "ok", None)
                fields["ok"] = ok if type(ok) is bool else None
                fields["result"] = recordable(result, whole_arrays=True)
            else:
                fields["ok"] = False
                fields["result"] = None
            self._record(fields)
            if raised is not None:
                raise failure
            return result

        return call
