"""Rows of a record on disk.

A record is a directory that is written once: ``<name>.jsonl`` with one JSON
object per row, in the order of arrival, and ``arrays/<row>.npz`` for the
arrays of a row that are not small. Nothing is rounded and nothing is encoded
lossily: a small numeric array is written into its row as numbers, any other
array is written to the archive of its row with its type, its shape and the
SHA-256 of its data, and the row refers to it.

The same writer serves the public record and the host's record; they are two
directories that the caller names, and nothing here writes from one into the
other.
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import io
import json
import math
import os
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

INLINE_ELEMENTS = 64
_NUMERIC_KINDS = "biuf"
_ZIP_DATE = (1980, 1, 1, 0, 0, 0)  # archives of equal content are equal files


class RowWriter:
    """Appends rows to a record directory that this writer created or found empty."""

    def __init__(self, directory: Path | str, name: str, *, private: bool = False) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700 if private else 0o755)
        if private:
            os.chmod(self.directory, 0o700)
        if any(self.directory.iterdir()):
            raise FileExistsError(f"{self.directory} is not empty: a record directory is written once")
        self._arrays = self.directory / "arrays"
        self._path = self.directory / f"{name}.jsonl"
        self._file = open(self._path, "x", encoding="utf-8")  # noqa: SIM115 - closed by close()
        if private:
            os.chmod(self._path, 0o600)
        self._private = private
        self.rows_written = 0

    def write(self, record: str, row: Mapping[str, Any]) -> None:
        """Append one row. An exception leaves the record without that row."""
        if "seq" in row or "record" in row:
            raise ValueError("seq and record are set by the record, not by the row")
        seq = self.rows_written
        arrays: dict[str, np.ndarray] = {}
        body = {key: _jsonable(value, arrays, seq) for key, value in row.items()}
        line = json.dumps({"seq": seq, "record": record, **body}, allow_nan=False, sort_keys=True, ensure_ascii=False)
        if arrays:
            # The archive first: a row never refers to a file that is not there.
            self._arrays.mkdir(exist_ok=True, mode=0o700 if self._private else 0o755)
            _write_archive(self._arrays / f"{seq:06d}.npz", arrays)
        self._file.write(line + "\n")
        self._file.flush()
        self.rows_written += 1

    def close(self) -> None:
        if not self._file.closed:
            self._file.flush()
            os.fsync(self._file.fileno())
            self._file.close()


def _jsonable(value: Any, arrays: dict[str, np.ndarray], seq: int) -> Any:
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"$float": repr(value)}
    if isinstance(value, np.generic):
        return _jsonable(value.item(), arrays, seq)
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in _NUMERIC_KINDS:
            raise TypeError(f"an array of type {value.dtype} cannot be written to a record")
        reference: dict[str, Any] = {"dtype": value.dtype.str, "shape": list(value.shape)}
        if value.size <= INLINE_ELEMENTS and (value.dtype.kind != "f" or bool(np.isfinite(value).all())):
            reference["data"] = value.tolist()
        else:
            key = f"a{len(arrays)}"
            arrays[key] = value
            reference.update(
                file=f"arrays/{seq:06d}.npz",
                key=key,
                sha256=hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest(),
            )
        return {"$array": reference}
    if isinstance(value, enum.Enum):
        return _jsonable(value.value, arrays, seq)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {field.name: _jsonable(getattr(value, field.name), arrays, seq) for field in dataclasses.fields(value)}
        return {"$type": type(value).__name__, **fields}
    if isinstance(value, Mapping):
        if all(type(key) is str for key in value):
            return {key: _jsonable(item, arrays, seq) for key, item in value.items()}
        return {"$map": [[_jsonable(key, arrays, seq), _jsonable(item, arrays, seq)] for key, item in value.items()]}
    if isinstance(value, list | tuple):
        return [_jsonable(item, arrays, seq) for item in value]
    if isinstance(value, set | frozenset):
        return {"$set": sorted((_jsonable(item, arrays, seq) for item in value), key=repr)}
    if isinstance(value, bytes | bytearray):
        return {"$bytes": bytes(value).hex()}
    raise TypeError(f"a value of type {type(value).__name__} cannot be written to a record")


def _write_archive(path: Path, arrays: Mapping[str, np.ndarray]) -> None:
    partial = path.with_suffix(".partial")
    with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for key, array in arrays.items():
            data = io.BytesIO()
            np.lib.format.write_array(data, np.ascontiguousarray(array), allow_pickle=False)
            entry = zipfile.ZipInfo(f"{key}.npy", date_time=_ZIP_DATE)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, data.getvalue())
    os.replace(partial, path)


# ------------------------------------------------------------------------------ reading
def read_rows(directory: Path | str, name: str) -> list[dict[str, Any]]:
    """The rows of a record as they were written (arrays still as references)."""
    path = Path(directory) / f"{name}.jsonl"
    with open(path, encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_array(directory: Path | str, reference: Mapping[str, Any]) -> np.ndarray:
    """The array a row refers to, checked against the type, the shape and the digest in the row."""
    dtype = np.dtype(reference["dtype"])
    shape = tuple(reference["shape"])
    if "data" in reference:
        return np.array(reference["data"], dtype=dtype).reshape(shape)
    with np.load(Path(directory) / reference["file"], allow_pickle=False) as archive:
        array = archive[reference["key"]]
    if array.dtype != dtype or array.shape != shape:
        raise ValueError("the stored array is not the one its row describes")
    if hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest() != reference["sha256"]:
        raise ValueError("the stored array does not have the digest its row gives")
    return array


def restore(directory: Path | str, value: Any) -> Any:
    """A row, or a part of one, with its arrays and its non-finite numbers put back."""
    if isinstance(value, list):
        return [restore(directory, item) for item in value]
    if not isinstance(value, dict):
        return value
    if set(value) == {"$array"}:
        return load_array(directory, value["$array"])
    if set(value) == {"$float"}:
        return float(value["$float"])
    if set(value) == {"$bytes"}:
        return bytes.fromhex(value["$bytes"])
    return {key: restore(directory, item) for key, item in value.items()}
