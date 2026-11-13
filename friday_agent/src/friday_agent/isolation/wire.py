"""What crosses between the host and a worker process.

One message is one frame: an 8-byte length, a JSON header and the raw buffers
of the arrays the header refers to. Nothing is pickled: decoding a frame runs
no code of the sender. Only these values cross:

* ``None``, ``bool``, ``int``, ``float``, ``str``, ``bytes``;
* ``list``, ``tuple``, ``dict``, read-only mappings, ``set``, ``frozenset``;
* NumPy arrays and scalars of a numeric or boolean type;
* the dataclasses and enumerations of ASPIRE v1's public contracts
  (``cap_harness.contracts``, ``cap_harness.errors``) and the two records of a
  program run (``CallTrace``, ``ProgramExecutionResult``), by name.

A dataclass is rebuilt through its constructor, so that what a worker sends is
validated on the host exactly as if a program had built it there. Anything
else -- a function, an object of another class, an array of objects, a frame
that is too long or nested too deeply -- is refused with :class:`WireError`.
"""

from __future__ import annotations

import builtins
import dataclasses
import enum
import json
import math
import struct
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

import numpy as np
from cap_harness import contracts as _contracts
from cap_harness import errors as _errors
from cap_harness.runtime import CallTrace, ProgramExecutionResult

MAX_FRAME_BYTES = 256 * 1024 * 1024
MAX_DEPTH = 48
MAX_TEXT = 2000
NOT_SENT = "an argument cannot be given to a tool"  # how a stand-in says that a call never left the worker
_NUMERIC_KINDS = "biufc"
_LENGTH = struct.Struct("<Q")
_HEADER = struct.Struct("<I")


class WireError(ValueError):
    """A value that may not cross, or a frame that is not one."""


def _named_classes() -> dict[str, type]:
    found: dict[str, type] = {}
    for module in (_contracts, _errors):
        for value in vars(module).values():
            if (
                isinstance(value, type)
                and value.__module__ == module.__name__
                and (dataclasses.is_dataclass(value) or issubclass(value, enum.Enum))
            ):
                found[f"{value.__module__}:{value.__qualname__}"] = value
    for value in (CallTrace, ProgramExecutionResult):
        found[f"{value.__module__}:{value.__qualname__}"] = value
    return found


CLASSES: Mapping[str, type] = MappingProxyType(_named_classes())
_CLASS_NAMES: Mapping[type, str] = MappingProxyType({value: name for name, value in CLASSES.items()})


# ------------------------------------------------------------------------------ encode
def _encode(value: Any, buffers: list[bytes], depth: int) -> Any:
    if depth > MAX_DEPTH:
        raise WireError("the value is nested too deeply")
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"$f": repr(value)}
    deeper = depth + 1
    if type(value) is list:
        return [_encode(item, buffers, deeper) for item in value]
    if type(value) is tuple:
        return {"$t": [_encode(item, buffers, deeper) for item in value]}
    if type(value) in (dict, MappingProxyType):
        tag = "$d" if type(value) is dict else "$mp"
        return {tag: [[_encode(key, buffers, deeper), _encode(item, buffers, deeper)] for key, item in value.items()]}
    if type(value) in (set, frozenset):
        tag = "$s" if type(value) is set else "$fs"
        return {tag: [_encode(item, buffers, deeper) for item in value]}
    if type(value) in (bytes, bytearray):
        buffers.append(bytes(value))
        return {"$b": len(buffers) - 1}
    if type(value) is np.ndarray:
        if value.dtype.kind not in _NUMERIC_KINDS:
            raise WireError(f"an array of type {value.dtype} may not cross")
        buffers.append(np.ascontiguousarray(value).tobytes())
        return {"$nd": [value.dtype.str, list(value.shape), len(buffers) - 1, bool(value.flags.writeable)]}
    if isinstance(value, np.generic):
        if value.dtype.kind not in _NUMERIC_KINDS:
            raise WireError(f"a scalar of type {value.dtype} may not cross")
        buffers.append(value.tobytes())
        return {"$ns": [value.dtype.str, len(buffers) - 1]}
    name = _CLASS_NAMES.get(type(value))
    if name is not None and isinstance(value, enum.Enum):
        return {"$e": name, "v": _encode(value.value, buffers, deeper)}
    if name is not None:
        fields = [
            [field.name, _encode(getattr(value, field.name), buffers, deeper)]
            for field in dataclasses.fields(value)
            if field.init
        ]
        return {"$dc": name, "f": fields}
    raise WireError(f"a value of type {type(value).__name__} may not cross")


def pack(message: Any) -> bytes:
    """One message as the body of a frame."""
    buffers: list[bytes] = []
    header = json.dumps({"v": _encode(message, buffers, 0), "n": len(buffers)}, separators=(",", ":")).encode()
    parts = [_HEADER.pack(len(header)), header]
    for buffer in buffers:
        parts.append(_LENGTH.pack(len(buffer)))
        parts.append(buffer)
    body = b"".join(parts)
    if len(body) > MAX_FRAME_BYTES:
        raise WireError("the message is too long for one frame")
    return body


def frame(message: Any) -> bytes:
    """One message as a frame: its length and its body."""
    body = pack(message)
    return _LENGTH.pack(len(body)) + body


# ------------------------------------------------------------------------------ decode
def _dtype(text: Any) -> np.dtype:
    if type(text) is not str or len(text) > 8:
        raise WireError("not an array type")
    try:
        dtype = np.dtype(text)
    except TypeError as error:
        raise WireError("not an array type") from error
    if dtype.kind not in _NUMERIC_KINDS or dtype.hasobject:
        raise WireError(f"an array of type {dtype} may not cross")
    return dtype


def _buffer(buffers: list[bytes], index: Any) -> bytes:
    if type(index) is not int or not 0 <= index < len(buffers):
        raise WireError("a buffer that is not in the frame")
    return buffers[index]


def _items(value: Any) -> list:
    if type(value) is not list:
        raise WireError("not a sequence")
    return value


def _pairs(value: Any, buffers: list[bytes], depth: int) -> list[tuple[Any, Any]]:
    pairs = []
    for pair in _items(value):
        if type(pair) is not list or len(pair) != 2:
            raise WireError("not a pair")
        pairs.append((_decode(pair[0], buffers, depth), _decode(pair[1], buffers, depth)))
    return pairs


def _decode(node: Any, buffers: list[bytes], depth: int) -> Any:
    if depth > MAX_DEPTH:
        raise WireError("the value is nested too deeply")
    if node is None or type(node) in (bool, int, str, float):
        return node
    deeper = depth + 1
    if type(node) is list:
        return [_decode(item, buffers, deeper) for item in node]
    if type(node) is not dict or not node:
        raise WireError("not a value")
    try:
        if "$f" in node:
            if node["$f"] not in ("nan", "inf", "-inf"):
                raise WireError("not a number")
            return float(node["$f"])
        if "$t" in node:
            return tuple(_decode(item, buffers, deeper) for item in _items(node["$t"]))
        if "$d" in node:
            return dict(_pairs(node["$d"], buffers, deeper))
        if "$mp" in node:
            return MappingProxyType(dict(_pairs(node["$mp"], buffers, deeper)))
        if "$s" in node:
            return {_decode(item, buffers, deeper) for item in _items(node["$s"])}
        if "$fs" in node:
            return frozenset(_decode(item, buffers, deeper) for item in _items(node["$fs"]))
        if "$b" in node:
            return _buffer(buffers, node["$b"])
        if "$nd" in node:
            dtype_text, shape, index, writeable = _items(node["$nd"])
            dtype = _dtype(dtype_text)
            if type(shape) is not list or len(shape) > 8 or any(type(n) is not int or n < 0 for n in shape):
                raise WireError("not an array shape")
            data = _buffer(buffers, index)
            if math.prod(shape) * dtype.itemsize != len(data):
                raise WireError("an array whose data does not fit its shape")
            array = np.frombuffer(data, dtype=dtype).reshape(shape)
            if writeable is True:
                return array.copy()
            return array  # a view of the frame: read-only
        if "$ns" in node:
            dtype_text, index = _items(node["$ns"])
            dtype = _dtype(dtype_text)
            data = _buffer(buffers, index)
            if dtype.itemsize != len(data):
                raise WireError("a scalar whose data does not fit its type")
            return np.frombuffer(data, dtype=dtype)[0]
        if "$e" in node:
            cls = CLASSES.get(node["$e"]) if type(node["$e"]) is str else None
            if cls is None or not issubclass(cls, enum.Enum):
                raise WireError("an enumeration that may not cross")
            return cls(_decode(node.get("v"), buffers, deeper))
        if "$dc" in node:
            cls = CLASSES.get(node["$dc"]) if type(node["$dc"]) is str else None
            if cls is None or not dataclasses.is_dataclass(cls):
                raise WireError("a record that may not cross")
            allowed = {field.name for field in dataclasses.fields(cls) if field.init}
            fields = dict(_pairs(node.get("f"), buffers, deeper))
            if any(type(name) is not str or name not in allowed for name in fields):
                raise WireError("a record with a field it does not have")
            return cls(**fields)
    except WireError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        # A value the constructor of a contract refuses, or a tag with the wrong content.
        raise WireError(f"a value that cannot be rebuilt: {type(error).__name__}: {str(error)[:200]}") from error
    raise WireError("not a value")


def unpack(body: bytes) -> Any:
    """The message of one frame body."""
    if len(body) > MAX_FRAME_BYTES:
        raise WireError("the frame is too long")
    view = memoryview(body)
    if len(view) < _HEADER.size:
        raise WireError("the frame is cut short")
    (header_length,) = _HEADER.unpack_from(view, 0)
    offset = _HEADER.size
    if header_length > len(view) - offset:
        raise WireError("the frame is cut short")
    try:
        header = json.loads(bytes(view[offset : offset + header_length]).decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise WireError("the header of the frame cannot be read") from error
    offset += header_length
    if type(header) is not dict or set(header) != {"v", "n"} or type(header["n"]) is not int:
        raise WireError("the header of the frame is not one")
    buffers: list[bytes] = []
    for _ in range(header["n"]):
        if len(view) - offset < _LENGTH.size:
            raise WireError("the frame is cut short")
        (length,) = _LENGTH.unpack_from(view, offset)
        offset += _LENGTH.size
        if length > len(view) - offset:
            raise WireError("the frame is cut short")
        buffers.append(bytes(view[offset : offset + length]))
        offset += length
    if offset != len(view):
        raise WireError("the frame carries more than its header says")
    try:
        return _decode(header["v"], buffers, 0)
    except RecursionError as error:
        raise WireError("the value is nested too deeply") from error


class FrameReader:
    """Frames from a stream of bytes that arrives in pieces."""

    def __init__(self, max_bytes: int = MAX_FRAME_BYTES) -> None:
        self._max = max_bytes
        self._pending = bytearray()

    def feed(self, data: bytes) -> list[bytes]:
        """Add what arrived; return the bodies of the frames that are complete."""
        self._pending += data
        bodies: list[bytes] = []
        while len(self._pending) >= _LENGTH.size:
            (length,) = _LENGTH.unpack_from(self._pending, 0)
            if length > self._max:
                raise WireError("the frame is too long")
            end = _LENGTH.size + length
            if len(self._pending) < end:
                break
            bodies.append(bytes(self._pending[_LENGTH.size : end]))
            del self._pending[:end]
        return bodies


def read_frame(stream: Any, max_bytes: int = MAX_FRAME_BYTES) -> bytes | None:
    """The body of the next frame of a blocking stream; ``None`` at its end."""

    def exactly(count: int) -> bytes | None:
        data = bytearray()
        while len(data) < count:
            piece = stream.read(count - len(data))
            if not piece:
                return None
            data += piece
        return bytes(data)

    prefix = exactly(_LENGTH.size)
    if prefix is None:
        return None
    (length,) = _LENGTH.unpack(prefix)
    if length > max_bytes:
        raise WireError("the frame is too long")
    return exactly(length)


# -------------------------------------------------------------------------- exceptions
_PLAIN = (str, int, float, bool, type(None))


def exception_message(error: BaseException) -> dict[str, Any]:
    """An exception of a tool as a message: its type, its arguments, its ``ApiError``."""
    api_error = error if isinstance(error, _errors.ApiError) else getattr(error, "error", None)
    if not isinstance(api_error, _errors.ApiError):
        api_error = None
    args = error.args if all(type(item) in _PLAIN for item in error.args) else (str(error),)
    args = tuple(item[:MAX_TEXT] if type(item) is str else item for item in args[:8])
    return {"op": "raise", "type": type(error).__name__, "args": args, "error": api_error}


def exception_from(message: Mapping[str, Any]) -> Exception:
    """The exception a message of :func:`exception_message` stands for.

    A built-in exception is rebuilt as its own class; an ``ApiError`` is the
    one that was sent; anything else is a ``RuntimeError`` that names the type.
    """
    name, args, api_error = message.get("type"), message.get("args"), message.get("error")
    if type(name) is not str or type(args) is not tuple or any(type(item) not in _PLAIN for item in args):
        raise WireError("not an exception")
    if api_error is not None and not isinstance(api_error, _errors.ApiError):
        raise WireError("not an exception")
    if name == "ApiError" and api_error is not None:
        return api_error
    cls = getattr(builtins, name, None)
    if isinstance(cls, type) and issubclass(cls, Exception):
        try:
            error: Exception = cls(*args)
        except TypeError:
            error = RuntimeError(f"{name}: {' '.join(str(item) for item in args)}")
    else:
        error = RuntimeError(f"{name[:80]}: {' '.join(str(item) for item in args)}")
    if api_error is not None:
        error.error = api_error  # type: ignore[attr-defined]
    return error
