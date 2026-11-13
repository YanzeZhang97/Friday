"""Rows of a record on disk: nothing rounded, nothing lost, written once."""

from __future__ import annotations

import enum
import json
import os
import stat
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np
import pytest

from friday_agent import rows
from friday_agent.rows import RowWriter, load_array, read_rows, restore
from support import permissive_umask


class Phase(enum.Enum):
    ACTION = "action"


@dataclass(frozen=True)
class Reading:
    name: str
    values: np.ndarray


def _written(tmp_path, *given, name="record", **options):
    writer = RowWriter(tmp_path / "run", name, **options)
    for index, row in enumerate(given):
        writer.write("step" if index else "reset", row)
    writer.close()
    return read_rows(tmp_path / "run", name)


def test_rows_are_numbered_and_kept_in_the_order_of_arrival(tmp_path):
    read = _written(tmp_path, {"a": 1}, {"b": "two"}, {"c": None})

    assert [(row["seq"], row["record"]) for row in read] == [(0, "reset"), (1, "step"), (2, "step")]
    assert read[1]["b"] == "two" and read[2]["c"] is None


@pytest.mark.parametrize(
    "array",
    [
        np.array([0.1, 1 / 3, -2.5e-17, 1e300]),
        np.array([0.1, 1 / 3], dtype=np.float32),
        np.arange(12, dtype=np.uint8).reshape(2, 2, 3),
        np.array([True, False]),
        np.array([], dtype=np.float64),
        np.int64(7) * np.ones((2, 3), dtype=np.int64),
        np.array(1.5),
    ],
)
def test_a_small_array_is_written_into_its_row_and_comes_back_bit_for_bit(tmp_path, array):
    row = _written(tmp_path, {"value": array})[0]

    assert set(row["value"]["$array"]) == {"dtype", "shape", "data"}
    back = load_array(tmp_path / "run", row["value"]["$array"])
    assert back.dtype == array.dtype and back.shape == array.shape
    assert back.tobytes() == array.tobytes()
    assert not (tmp_path / "run" / "arrays").exists()


def test_a_larger_array_goes_to_the_archive_of_its_row_with_its_digest(tmp_path):
    image = (np.arange(8 * 8 * 3) % 251).astype(np.uint8).reshape(8, 8, 3)
    depth = np.linspace(0.1, 3.0, 8 * 8, dtype=np.float32).reshape(8, 8)
    read = _written(tmp_path, {"a": 1}, {"image": image, "depth": {"front": depth}})

    reference = read[1]["image"]["$array"]
    assert reference["file"] == "arrays/000001.npz" and reference["shape"] == [8, 8, 3]
    assert sorted(os.listdir(tmp_path / "run" / "arrays")) == ["000001.npz"]
    assert load_array(tmp_path / "run", reference).tobytes() == image.tobytes()
    restored = restore(tmp_path / "run", read[1])
    assert restored["depth"]["front"].dtype == np.float32
    assert restored["depth"]["front"].tobytes() == depth.tobytes()


def test_numbers_that_are_not_finite_are_kept(tmp_path):
    values = np.array([1.0, np.nan, np.inf])
    read = _written(tmp_path, {"scalar": float("nan"), "low": float("-inf"), "values": values})

    assert read[0]["scalar"] == {"$float": "nan"}
    back = restore(tmp_path / "run", read[0])
    assert np.isnan(back["scalar"]) and back["low"] == float("-inf")
    assert "file" in read[0]["values"]["$array"]  # JSON has no such numbers: the array goes to the archive
    assert back["values"].tobytes() == values.tobytes()


def test_records_enumerations_mappings_and_sequences_are_written_plainly(tmp_path):
    row = {
        "reading": Reading("joints", np.zeros(7)),
        "phase": Phase.ACTION,
        "read_only": MappingProxyType({"a": (1, 2)}),
        "by_number": {1: "one", 2: "two"},
        "names": {"b", "a"},
        "raw": b"\x00\xff",
        "count": np.int32(3),
        "flag": np.bool_(True),
    }
    read = _written(tmp_path, row)[0]

    assert read["reading"]["$type"] == "Reading" and read["reading"]["name"] == "joints"
    assert read["phase"] == "action"
    assert read["read_only"] == {"a": [1, 2]}
    assert read["by_number"] == {"$map": [[1, "one"], [2, "two"]]}
    assert read["names"] == {"$set": ["a", "b"]}
    assert restore(tmp_path / "run", read)["raw"] == b"\x00\xff"
    assert read["count"] == 3 and read["flag"] is True


@pytest.mark.parametrize("value", [object(), len, np.array(["a"]), np.array([object()], dtype=object), 1 + 2j])
def test_a_value_that_cannot_be_written_raises_and_leaves_no_row(tmp_path, value):
    writer = RowWriter(tmp_path / "run", "record")
    writer.write("reset", {"a": 1})

    with pytest.raises(TypeError):
        writer.write("step", {"value": value, "image": np.zeros((9, 9))})
    writer.write("step", {"b": 2})
    writer.close()

    read = read_rows(tmp_path / "run", "record")
    assert [row["seq"] for row in read] == [0, 1] and read[1]["b"] == 2
    assert not (tmp_path / "run" / "arrays").exists()


def test_a_row_cannot_set_its_own_number_or_kind(tmp_path):
    writer = RowWriter(tmp_path / "run", "record")

    for row in ({"seq": 5}, {"record": "final"}):
        with pytest.raises(ValueError):
            writer.write("step", row)
    writer.close()


def test_a_record_directory_is_written_once(tmp_path):
    _written(tmp_path, {"a": 1})

    with pytest.raises(FileExistsError, match="written once"):
        RowWriter(tmp_path / "run", "record")
    with pytest.raises(FileExistsError):
        RowWriter(tmp_path / "run", "other")


def test_equal_rows_give_equal_files(tmp_path):
    image = np.arange(300, dtype=np.uint8).reshape(10, 10, 3)
    for name in ("one", "two"):
        writer = RowWriter(tmp_path / name, "record")
        writer.write("step", {"image": image, "time_s": 0.05})
        writer.close()

    for file in ("record.jsonl", "arrays/000000.npz"):
        assert (tmp_path / "one" / file).read_bytes() == (tmp_path / "two" / file).read_bytes()


def test_a_stored_array_that_was_changed_is_not_loaded(tmp_path):
    image = np.arange(300, dtype=np.uint8).reshape(10, 10, 3)
    read = _written(tmp_path, {"image": image})
    reference = read[0]["image"]["$array"]
    other = RowWriter(tmp_path / "other", "record")
    other.write("reset", {"image": image[::-1].copy()})
    other.close()
    os.replace(tmp_path / "other" / "arrays" / "000000.npz", tmp_path / "run" / "arrays" / "000000.npz")

    with pytest.raises(ValueError, match="digest"):
        load_array(tmp_path / "run", reference)
    with pytest.raises(ValueError, match="describes"):
        load_array(tmp_path / "run", {**reference, "shape": [10, 30]})


def test_a_private_record_is_for_its_owner_only(tmp_path):
    with permissive_umask():
        writer = RowWriter(tmp_path / "host", "host", private=True)
        writer.write("step", {"image": np.zeros((9, 9))})
        writer.close()
        public = RowWriter(tmp_path / "public", "record")
        public.close()

    def mode(path):
        return stat.S_IMODE(os.stat(path).st_mode)

    assert mode(tmp_path / "host") == 0o700
    assert mode(tmp_path / "host" / "host.jsonl") == 0o600
    assert mode(tmp_path / "host" / "arrays") == 0o700
    assert mode(tmp_path / "public") == 0o755 and mode(tmp_path / "public" / "record.jsonl") == 0o644


def test_every_row_is_one_line_of_strict_json(tmp_path):
    _written(tmp_path, {"text": "line\nbreak é", "value": float("inf")}, {"x": np.float32(0.1)})

    lines = (tmp_path / "run" / "record.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line in lines:
        json.loads(line, parse_constant=lambda name: pytest.fail(f"{name} is not JSON"))
    assert json.loads(lines[1])["x"] == float(np.float32(0.1))


def test_the_size_below_which_an_array_stays_in_its_row_is_sixty_four_elements(tmp_path):
    read = _written(tmp_path, {"small": np.zeros(64), "large": np.zeros(65)})

    assert rows.INLINE_ELEMENTS == 64
    assert "data" in read[0]["small"]["$array"] and "file" in read[0]["large"]["$array"]
