"""The wire format: what may cross between the host and a worker, and what is refused."""

from __future__ import annotations

import enum
import json
import struct
from types import MappingProxyType

import numpy as np
import pytest
from cap_harness.contracts import ArmCommand, RobotAction
from cap_harness.errors import ApiError, ErrorCode
from cap_harness.runtime import CallTrace, ProgramExecutionResult

from friday_agent.isolation import wire
from support import Rig, fingerprint, joint_action


def _there_and_back(value):
    return wire.unpack(wire.pack(value))


# ------------------------------------------------------------------------ what crosses
@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        0,
        -7,
        2**80,
        1.5,
        -0.0,
        "",
        "text with é and \n",
        b"\x00\xffbytes",
        [],
        [1, "a", None],
        (),
        (1, (2, 3)),
        {},
        {"a": 1, "b": [1, 2]},
        {1: "int key", (2, 3): "tuple key", None: "none key"},
        {"$t": "a key that looks like a tag"},
        {1, 2, 3},
        frozenset({"a", "b"}),
        MappingProxyType({"a": (1, 2)}),
        [{"nested": ({"deep": [1.0, (None,)]},)}],
    ],
)
def test_plain_values_cross_with_their_types(value):
    back = _there_and_back(value)

    assert back == value
    assert type(back) is type(value)
    assert fingerprint(back) == fingerprint(value)


@pytest.mark.parametrize("value", [float("inf"), float("-inf")])
def test_infinite_numbers_cross(value):
    assert _there_and_back(value) == value


def test_not_a_number_crosses():
    assert np.isnan(_there_and_back(float("nan")))
    assert np.isnan(_there_and_back({"a": (float("nan"),)})["a"][0])


@pytest.mark.parametrize(
    "array",
    [
        np.arange(12, dtype=np.float64).reshape(3, 4),
        np.array([[1, 2], [3, 4]], dtype=np.uint8),
        np.array([True, False]),
        np.array([], dtype=np.float32),
        np.zeros((0, 3), dtype=np.int16),
        np.array(3.5),
        np.arange(24, dtype=np.int32).reshape(2, 3, 4)[:, ::2, ::-1],  # not contiguous
        np.array([1 + 2j], dtype=np.complex64),
        np.array([np.nan, np.inf, -np.inf]),
    ],
)
def test_numeric_arrays_cross_bit_for_bit(array):
    back = _there_and_back(array)

    assert type(back) is np.ndarray
    assert back.dtype == array.dtype and back.shape == array.shape
    assert back.tobytes() == np.ascontiguousarray(array).tobytes()
    assert back.flags.writeable


def test_a_read_only_array_stays_read_only():
    array = np.arange(3.0)
    array.flags.writeable = False

    back = _there_and_back(array)

    assert not back.flags.writeable
    with pytest.raises(ValueError):
        back[0] = 9.0


@pytest.mark.parametrize("scalar", [np.float32(1.25), np.int64(-3), np.bool_(True), np.uint8(255)])
def test_numpy_scalars_cross_with_their_types(scalar):
    back = _there_and_back(scalar)

    assert type(back) is type(scalar) and back == scalar


def test_the_records_of_the_public_contracts_cross_through_their_constructors(tmp_path):
    rig = Rig(tmp_path)
    observation = rig.reset()
    action = joint_action(rig.adapter, delta=0.01, gripper=0.5)
    state = rig.adapter.get_robot_state()
    context = rig.adapter.get_task_context()
    result = rig.adapter.step(action)

    for value in (observation, action, state, context, result.public_view()):
        back = _there_and_back(value)
        assert type(back) is type(value)
        assert fingerprint(back) == fingerprint(value)


def test_the_result_of_a_program_run_crosses():
    trace = CallTrace(
        index=0,
        tool="step",
        ok=True,
        duration_s=0.01,
        positional_count=1,
        keyword_names=("gripper",),
        inputs_summary=MappingProxyType({"positional": ({"type": "RobotAction"},), "keywords": MappingProxyType({})}),
        outputs_summary=MappingProxyType({"type": "StepResult"}),
        result_type="StepResult",
    )
    result = ProgramExecutionResult(
        ok=False,
        result={"read": (1, 2)},
        stdout="printed\n",
        calls=(trace,),
        error=ApiError(code=ErrorCode.EXECUTION_FAILED, message="failed", details={"exception_type": "KeyError"}),
    )

    back = _there_and_back(result)

    assert type(back) is ProgramExecutionResult and type(back.calls[0]) is CallTrace
    assert back.error.code is ErrorCode.EXECUTION_FAILED
    assert fingerprint(back) == fingerprint(result)


def test_what_a_worker_sends_is_checked_by_the_constructor_of_the_contract():
    # A record with a value its constructor refuses is not rebuilt on the other side.
    good = wire.pack(ArmCommand(mode="joint_position", target=np.zeros(7), embodiment="libero"))
    forged = good.replace(b"joint_position", b"joint_teleport")
    assert len(forged) == len(good)

    assert type(wire.unpack(good)) is ArmCommand
    with pytest.raises(wire.WireError, match="cannot be rebuilt"):
        wire.unpack(forged)


# ------------------------------------------------------------------- what is refused
class _Unlisted(enum.Enum):
    A = 1


@pytest.mark.parametrize(
    "value",
    [
        len,
        lambda: None,
        object(),
        type,
        _Unlisted.A,
        Rig,
        ValueError("an exception is not a value"),
        np.array(["a", "b"]),
        np.array([object()], dtype=object),
        np.array([(1, 2.0)], dtype=[("a", "i4"), ("b", "f8")]),
        np.datetime64("2026-11-13"),
        range(3),
        (x for x in ()),
        {"a": [1, {"b": (2, len)}]},
        memoryview(b"abc"),
        1 + 2j,
    ],
)
def test_other_values_do_not_cross(value):
    with pytest.raises(wire.WireError):
        wire.pack(value)


def test_a_subclass_of_a_plain_type_does_not_cross():
    class Sneaky(dict):
        pass

    class Text(str):
        pass

    for value in (Sneaky(a=1), Text("a"), [Text("a")]):
        with pytest.raises(wire.WireError):
            wire.pack(value)


def test_a_value_nested_too_deeply_does_not_cross():
    value: list = []
    for _ in range(wire.MAX_DEPTH + 5):
        value = [value]

    with pytest.raises(wire.WireError, match="deeply"):
        wire.pack(value)


def _body(header: dict, *buffers: bytes) -> bytes:
    text = json.dumps(header).encode()
    parts = [struct.pack("<I", len(text)), text]
    for buffer in buffers:
        parts += [struct.pack("<Q", len(buffer)), buffer]
    return b"".join(parts)


def _framed(header) -> bytes:
    """A frame with this header and as many eight-byte buffers as the header announces."""
    count = header.get("n") if isinstance(header, dict) and type(header.get("n")) is int else 0
    return _body(header, *([b"\x00" * 8] * count))


@pytest.mark.parametrize(
    "header",
    [
        {"v": {"$dc": "os:system", "f": []}, "n": 0},
        {"v": {"$dc": "builtins:eval", "f": []}, "n": 0},
        {"v": {"$dc": "cap_harness.runtime:ProgramExecutor", "f": []}, "n": 0},
        {"v": {"$dc": "cap_harness.contracts:ArmCommand", "f": [["__class__", 1]]}, "n": 0},
        {"v": {"$dc": "cap_harness.contracts:ArmCommand", "f": [["no_such_field", 1]]}, "n": 0},
        {"v": {"$dc": "cap_harness.errors:ErrorCode", "f": []}, "n": 0},
        {"v": {"$e": "cap_harness.contracts:ArmCommand", "v": 1}, "n": 0},
        {"v": {"$e": "cap_harness.errors:ErrorCode", "v": "no_such_code"}, "n": 0},
        {"v": {"$e": "enum:Enum", "v": 1}, "n": 0},
        {"v": {"$nd": ["|O", [1], 0, True]}, "n": 1},
        {"v": {"$nd": ["<U4", [1], 0, True]}, "n": 1},
        {"v": {"$nd": ["<U2", [1], 0, True]}, "n": 1},  # eight bytes that would be a text array
        {"v": {"$nd": ["|S8", [1], 0, True]}, "n": 1},
        {"v": {"$nd": ["<M8[s]", [1], 0, True]}, "n": 1},
        {"v": {"$nd": ["|V8", [1], 0, True]}, "n": 1},
        {"v": {"$ns": ["<M8[s]", 0]}, "n": 1},
        {"v": {"$nd": ["<f8", [2], 0, True]}, "n": 1},  # eight bytes of data for two numbers
        {"v": {"$nd": ["<f8", [-1], 0, True]}, "n": 1},
        {"v": {"$nd": ["<f8", [1], 5, True]}, "n": 1},
        {"v": {"$nd": ["<f8", "1", 0, True]}, "n": 1},
        {"v": {"$nd": "<f8"}, "n": 1},
        {"v": {"$ns": ["<f8", 0]}, "n": 0},
        {"v": {"$b": 0}, "n": 0},
        {"v": {"$b": -1}, "n": 1},
        {"v": {"$t": 5}, "n": 0},
        {"v": {"$d": [[1, 2, 3]]}, "n": 0},
        {"v": {"$d": [[[1], 2]]}, "n": 0},  # a list is not a key
        {"v": {"$f": "1e999"}, "n": 0},
        {"v": {"$unknown": 1}, "n": 0},
        {"v": {}, "n": 0},
        {"v": 1},
        {"v": 1, "n": 0, "extra": 1},
        {"v": 1, "n": "0"},
        [1, 2],
    ],
)
def test_a_frame_that_names_what_may_not_cross_is_refused(header):
    with pytest.raises(wire.WireError) as refused:
        wire.unpack(_framed(header))

    assert "more than its header says" not in str(refused.value) and "cut short" not in str(refused.value)


@pytest.mark.parametrize(
    ("header", "said"),
    [
        ({"v": {"$nd": ["<U2", [1], 0, True]}, "n": 1}, "may not cross"),
        ({"v": {"$nd": ["<f8", [2], 0, True]}, "n": 1}, "does not fit its shape"),
        ({"v": {"$ns": ["<f4", 0]}, "n": 1}, "does not fit its type"),
        ({"v": {"$dc": "cap_harness.contracts:ArmCommand", "f": [["no_such_field", 1]]}, "n": 0}, "a field it does not have"),
        ({"v": {"$dc": "cap_harness.contracts:ArmCommand", "f": [[5, 1]]}, "n": 0}, "a field it does not have"),
        ({"v": {"$e": "cap_harness.contracts:ArmCommand", "v": 1}, "n": 0}, "an enumeration that may not cross"),
        ({"v": {"$dc": "cap_harness.errors:ErrorCode", "f": []}, "n": 0}, "a record that may not cross"),
        ({"v": {"$dc": "os:system", "f": []}, "n": 0}, "a record that may not cross"),
    ],
)
def test_each_check_refuses_for_its_own_reason(header, said):
    # Without its check, each of these would be refused later and by accident, or not at all.
    with pytest.raises(wire.WireError, match=said):
        wire.unpack(_framed(header))


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"\x01",
        struct.pack("<I", 100) + b"{}",
        struct.pack("<I", 2) + b"{]",
        struct.pack("<I", 4) + b"\xff\xfe\xfd\xfc",
        _body({"v": 1, "n": 1}),  # says one buffer, carries none
        _body({"v": 1, "n": 1}) + struct.pack("<Q", 50) + b"short",
        _body({"v": 1, "n": 0}) + b"trailing",
    ],
)
def test_a_frame_that_is_cut_or_padded_is_refused(body):
    with pytest.raises(wire.WireError):
        wire.unpack(body)


def test_a_header_nested_beyond_measure_is_refused_not_crashed():
    deep = "[" * 100_000 + "]" * 100_000
    body = struct.pack("<I", len(deep) + 14) + b'{"n":0,"v":' + deep.encode() + b"}  "

    with pytest.raises(wire.WireError):
        wire.unpack(body)


def test_decoding_runs_no_code_of_the_sender():
    # What pickle would execute is only bytes here.
    import pickle

    class Boom:
        def __reduce__(self):
            return (exec, ("raise SystemExit('ran')",))

    payload = pickle.dumps(Boom())

    assert _there_and_back(payload) == payload
    with pytest.raises(wire.WireError):
        wire.unpack(payload)


# ----------------------------------------------------------------------------- frames
def test_frames_are_found_in_a_stream_that_arrives_in_pieces():
    first, second = wire.frame({"a": 1}), wire.frame([np.arange(4)])
    stream = first + second
    reader = wire.FrameReader()

    bodies = []
    for index in range(0, len(stream), 3):
        bodies += reader.feed(stream[index : index + 3])

    assert len(bodies) == 2
    assert wire.unpack(bodies[0]) == {"a": 1}
    assert wire.unpack(bodies[1])[0].tolist() == [0, 1, 2, 3]


def test_a_frame_longer_than_allowed_is_refused_before_it_is_read():
    reader = wire.FrameReader(max_bytes=1024)

    with pytest.raises(wire.WireError, match="too long"):
        reader.feed(struct.pack("<Q", 1025))
    with pytest.raises(wire.WireError, match="too long"):
        wire.FrameReader().feed(struct.pack("<Q", wire.MAX_FRAME_BYTES + 1))


def test_a_blocking_stream_gives_its_frames_and_then_none(tmp_path):
    path = tmp_path / "stream"
    path.write_bytes(wire.frame("one") + wire.frame("two") + b"\x05")

    with open(path, "rb") as stream:
        assert wire.unpack(wire.read_frame(stream)) == "one"
        assert wire.unpack(wire.read_frame(stream)) == "two"
        assert wire.read_frame(stream) is None  # cut in the middle of a length


# ------------------------------------------------------------------------- exceptions
@pytest.mark.parametrize(
    ("error", "text"),
    [
        (ValueError("bad value"), "bad value"),
        (TypeError("bad type"), "bad type"),
        (KeyError("missing"), "'missing'"),
        (IndexError(), ""),
        (ZeroDivisionError("division by zero"), "division by zero"),
        (PermissionError("the reward stays with the host sink"), "the reward stays with the host sink"),
    ],
)
def test_a_builtin_exception_of_a_tool_is_raised_again_as_itself(error, text):
    back = wire.exception_from(_there_and_back(wire.exception_message(error)))

    assert type(back) is type(error)
    assert str(back) == text == str(error)


def test_an_api_error_is_the_one_that_was_raised():
    error = ApiError(code=ErrorCode.IK_UNREACHABLE, message="no solution", details={"attempts": 3})

    back = wire.exception_from(_there_and_back(wire.exception_message(error)))

    assert type(back) is ApiError and back.code is ErrorCode.IK_UNREACHABLE
    assert back.message == "no solution" and dict(back.details) == {"attempts": 3}


def test_an_exception_that_carries_an_api_error_keeps_it():
    error = RuntimeError("planner failed")
    error.error = ApiError(code=ErrorCode.PLANNING_FAILED, message="collision")

    back = wire.exception_from(_there_and_back(wire.exception_message(error)))

    assert type(back) is RuntimeError and str(back) == "planner failed"
    assert back.error.code is ErrorCode.PLANNING_FAILED


def test_an_exception_of_another_class_arrives_as_a_runtime_error_that_names_it():
    class HostFault(Exception):
        pass

    back = wire.exception_from(_there_and_back(wire.exception_message(HostFault("host_record_failed OSError"))))

    assert type(back) is RuntimeError
    assert str(back) == "HostFault: host_record_failed OSError"


@pytest.mark.parametrize("name", ["KeyboardInterrupt", "SystemExit", "BaseException", "open", "exec", "__import__"])
def test_a_name_that_is_not_an_exception_class_never_becomes_one(name):
    back = wire.exception_from({"op": "raise", "type": name, "args": ("x",), "error": None})

    assert type(back) is RuntimeError


def test_the_text_of_an_exception_is_cut_to_a_bound():
    message = wire.exception_message(ValueError("x" * 100_000))

    assert len(message["args"][0]) == wire.MAX_TEXT


@pytest.mark.parametrize(
    "message",
    [
        {"op": "raise", "type": 5, "args": (), "error": None},
        {"op": "raise", "type": "ValueError", "args": [1], "error": None},
        {"op": "raise", "type": "ValueError", "args": ((1, 2),), "error": None},
        {"op": "raise", "type": "ValueError", "args": (), "error": "not an error"},
        {"op": "raise"},
    ],
)
def test_a_message_that_is_not_an_exception_is_refused(message):
    with pytest.raises(wire.WireError):
        wire.exception_from(message)


def test_only_the_public_contracts_are_named():
    modules = {name.split(":")[0] for name in wire.CLASSES}

    assert modules == {"cap_harness.contracts", "cap_harness.errors", "cap_harness.runtime"}
    assert {name for name in wire.CLASSES if name.startswith("cap_harness.runtime")} == {
        "cap_harness.runtime:CallTrace",
        "cap_harness.runtime:ProgramExecutionResult",
    }
    assert type(_there_and_back(RobotAction(arms={"primary": ArmCommand(mode="joint_position", target=np.zeros(7), embodiment="libero")}))) is RobotAction
