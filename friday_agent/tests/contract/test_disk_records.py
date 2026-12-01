"""Contract: the public record and the host's record of a run on disk, and the host-only evaluation.

The public directory holds what an offline role is handed after the episode.
It is the same, file by file, whatever the hidden side of the episode was.
The host's directory holds what the gate withheld and the evaluation; nothing
of it is written into the public directory.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import numpy as np
import pytest

from contract_sources import ALWAYS_DONE_MONITOR, BRANCHING, MOVE, PROGRESS_MONITOR
from friday_agent import rows
from friday_agent.host_record import EVALUATION_FILE, DiskHostSink, evaluate_run
from friday_agent.monitor_source import declare_monitor
from friday_agent.recording import DiskPublicRecorder
from friday_agent.rows import read_rows, restore
from support import Rig, permissive_umask, run_program, spec_for, valid_spec

HIDDEN_WORDS = (
    "reward",
    "task_success",
    "raw_state",
    "cabinet_drawer_joint_pos",
    "wooden_cabinet_1_pos",
    "object-state",
    "withheld",
    "bddl",
    "hidden_task_definition",
    "init_state_index",
    "native_traceback",
)


def _disk_rig(directory: Path, *, monitor=None, spec=None, **options) -> Rig:
    directory.mkdir(parents=True, exist_ok=True)
    monitors = ()
    if monitor is not None:
        monitors = ((spec or spec_for({"min_frames": 3, "angle_rad": 0.02}), declare_monitor(monitor)),)
    return Rig(
        directory,
        monitors=monitors,
        sink=DiskHostSink(directory / "host_only"),
        recorder=DiskPublicRecorder(directory / "public"),
        **options,
    )


def _run(directory: Path, program=MOVE, **options):
    rig = _disk_rig(directory, **options)
    report = run_program(rig, program, worker_log_dir=directory / "host_only")
    rig.recorder.close()
    rig.sink.close()
    return rig, report


def _files(directory: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes() for path in sorted(directory.rglob("*")) if path.is_file()
    }


def _without_durations(text: bytes) -> list:
    def clean(value):
        if isinstance(value, dict):
            return {key: None if key == "duration_s" else clean(item) for key, item in value.items()}
        if isinstance(value, list):
            return [clean(item) for item in value]
        return value

    return [clean(json.loads(line)) for line in text.decode("utf-8").splitlines()]


# ------------------------------------------------------------------- the public record
def test_the_public_directory_holds_the_public_record_of_the_run(tmp_path):
    rig, report = _run(tmp_path / "disk", monitor=PROGRESS_MONITOR)
    memory = Rig(tmp_path / "memory", monitors=rig.adapter.monitors)
    (tmp_path / "memory").mkdir(exist_ok=True)
    run_program(memory, MOVE)

    assert report.valid, report.invalid_reasons
    written = read_rows(tmp_path / "disk" / "public", "record")
    assert [row["record"] for row in written] == [row["record"] for row in memory.recorder.rows]
    assert [row.get("event") for row in written] == [row.get("event") for row in memory.recorder.rows]
    assert [row["seq"] for row in written] == list(range(len(written)))
    # Every control step with its observation, as it was given: nothing rounded.
    steps = [restore(tmp_path / "disk" / "public", row) for row in written if row["record"] == "step"]
    for on_disk, in_memory in zip(steps, memory.recorder.steps, strict=True):
        assert on_disk["step_index"] == in_memory["step_index"] and on_disk["time_s"] == in_memory["time_s"]
        assert tuple(on_disk["command"]["joint_target"]) == in_memory["command"]["joint_target"]
        observation = in_memory["observation"]
        robot = on_disk["observation"]["robot_state"]
        assert robot["joint_positions"]["primary"].tobytes() == np.asarray(
            observation.robot_state.joint_positions["primary"]
        ).tobytes()
        for name, camera in observation.cameras.items():
            stored = on_disk["observation"]["cameras"][name]
            assert stored["rgb"].dtype == camera.rgb.dtype and stored["rgb"].tobytes() == camera.rgb.tobytes()
            assert stored["depth_m"].dtype == camera.depth_m.dtype
            assert stored["depth_m"].tobytes() == camera.depth_m.tobytes()
            assert stored["intrinsics"].tobytes() == camera.intrinsics.tobytes()  # the calibration
            assert stored["timestamp_s"] == camera.timestamp_s and stored["frame"] == camera.frame
    # The end of the episode is the last public row.
    assert written[-1]["event"] == "episode_end" and written[-1]["declaration"] == "done"


@pytest.mark.parametrize("monitored", [False, True])
def test_the_public_directory_is_the_same_whatever_the_hidden_side_was(tmp_path, monitored, monkeypatch):
    monkeypatch.setattr(rows, "INLINE_ELEMENTS", 4)  # the fake's images are small: send them to the archives
    public = []
    for index, success_from_step in enumerate((None, 1, 4, 9)):
        directory = tmp_path / str(index)
        rig, report = _run(
            directory,
            program=BRANCHING,
            monitor=PROGRESS_MONITOR if monitored else None,
            env_options={"success_from_step": success_from_step, "chatter": f"hidden-chatter-{index}"},
        )
        assert report.valid, report.invalid_reasons
        public.append(_files(directory / "public"))
        assert json.loads((directory / "host_only" / "host.jsonl").read_text().splitlines()[-1])["task_success"] is (
            success_from_step is not None
        )

    first = public[0]
    assert len(first) >= 5 and any(name.startswith("arrays/") for name in first)
    for other in public[1:]:
        assert sorted(other) == sorted(first)
        for name, content in first.items():
            if name == "record.jsonl":
                assert _without_durations(other[name]) == _without_durations(content)
            else:
                assert other[name] == content, name


def test_nothing_of_the_hidden_side_is_written_into_the_public_directory(tmp_path):
    rig, report = _run(
        tmp_path,
        program=BRANCHING,
        monitor=PROGRESS_MONITOR,
        env_options={"success_from_step": 4, "chatter": "hidden-chatter-token"},
    )

    assert report.valid
    everything = b"\n".join(_files(tmp_path / "public").values()).decode("utf-8", "replace")
    assert [word for word in (*HIDDEN_WORDS, "hidden-chatter-token", str(tmp_path)) if word in everything] == []
    # The host's record does hold them.
    host = (tmp_path / "host_only" / "host.jsonl").read_text()
    assert all(word in host for word in ("reward", "task_success", "cabinet_drawer_joint_pos", "bddl_path"))
    assert "hidden-chatter-token" in host


def test_the_public_directory_holds_the_record_and_its_arrays_and_nothing_else(tmp_path, monkeypatch):
    monkeypatch.setattr(rows, "INLINE_ELEMENTS", 4)
    _run(tmp_path, monitor=PROGRESS_MONITOR)

    names = set(_files(tmp_path / "public"))
    assert "record.jsonl" in names
    assert all(name == "record.jsonl" or (name.startswith("arrays/") and name.endswith(".npz")) for name in names)
    assert sorted(os.listdir(tmp_path / "public")) == ["arrays", "record.jsonl"]


# --------------------------------------------------------------------- the host's record
def test_the_host_directory_is_for_its_owner_and_holds_what_the_gate_withheld(tmp_path):
    with permissive_umask():
        _run(tmp_path, env_options={"success_from_step": 4})

    def mode(path):
        return stat.S_IMODE(os.stat(path).st_mode)

    host = tmp_path / "host_only"
    assert mode(host) == 0o700 and mode(host / "host.jsonl") == 0o600
    written = read_rows(host, "host")
    kinds = [row["record"] for row in written]
    assert kinds.count("final") == 1 and kinds[-1] == "final"
    steps = [row for row in written if row["record"] == "step"]
    assert [row["done"] for row in steps][:5] == [False, False, False, True, True]
    assert steps[3]["reward"] == 1.0 and steps[3]["info"]["success"] is True
    assert set(steps[0]["withheld_observation"]) == {"cabinet_drawer_joint_pos", "wooden_cabinet_1_pos", "object-state"}
    assert "worker-program.log" in os.listdir(host)  # what the worker processes print stays here


# ------------------------------------------------------------------------ the evaluation
@pytest.mark.parametrize(
    ("monitor", "success_from_step", "judgement"),
    [
        (PROGRESS_MONITOR, 4, "true_done"),
        (ALWAYS_DONE_MONITOR, None, "false_done"),
        (None, 4, "missed_done"),
        (None, None, "true_not_done"),
    ],
)
def test_the_evaluation_compares_what_the_agent_declared_with_the_success_of_the_task(
    tmp_path, monitor, success_from_step, judgement
):
    spec = valid_spec() if monitor is ALWAYS_DONE_MONITOR else None
    _run(tmp_path, monitor=monitor, spec=spec, env_options={"success_from_step": success_from_step})
    public_before = _files(tmp_path / "public")

    with permissive_umask():
        evaluation = evaluate_run(tmp_path / "host_only", tmp_path / "public")

    assert evaluation["complete"] is True
    assert evaluation["judgement"] == judgement
    assert evaluation["task_success"] is (success_from_step is not None)
    assert evaluation["declared_done"] is (monitor is not None)
    assert evaluation["success_first_native_step"] == success_from_step
    assert evaluation["success_at_some_step"] is (success_from_step is not None)
    assert evaluation["episode"] == {"task_ref": "fake_suite:0", "seed": 1, "init_mode": "saved", "init_state_index": 0}
    assert evaluation["task"]["language"] == "open the middle drawer of the cabinet"
    assert evaluation["program"] == {"ending": "result", "ok": True}
    assert evaluation["faults"] == []
    assert len(evaluation["bundle_hash"]) == 64
    # Written beside the host's record, for its owner; the public directory is as it was.
    path = tmp_path / "host_only" / EVALUATION_FILE
    assert json.loads(path.read_text()) == evaluation
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert _files(tmp_path / "public") == public_before


def test_the_evaluation_counts_the_reward_and_the_steps_of_the_native_side(tmp_path):
    _run(tmp_path, env_options={"success_from_step": 9})

    evaluation = evaluate_run(tmp_path / "host_only", tmp_path / "public")
    steps = [row for row in read_rows(tmp_path / "host_only", "host") if row["record"] == "step"]

    assert evaluation["native_steps"] == len(steps) == 10  # two settle steps and eight of the action
    assert evaluation["reward_total"] == 2.0  # steps 9 and 10
    assert evaluation["termination_reason"] == "program_end"


def test_a_run_without_its_end_is_evaluated_as_incomplete(tmp_path):
    rig = _disk_rig(tmp_path)
    rig.reset()  # an episode that was opened and never run to its end
    rig.recorder.close()
    rig.sink.close()

    evaluation = evaluate_run(tmp_path / "host_only", tmp_path / "public")

    assert evaluation["complete"] is False
    assert evaluation["judgement"] is None and evaluation["task_success"] is None
    assert evaluation["declared_done"] is None and evaluation["program"] is None


def test_an_evaluation_is_written_once(tmp_path):
    _run(tmp_path)
    evaluate_run(tmp_path / "host_only", tmp_path / "public")
    (tmp_path / "host_only" / "evaluation.partial").write_text("left over")

    with pytest.raises(FileExistsError):
        evaluate_run(tmp_path / "host_only", tmp_path / "public")


def test_a_public_row_that_cannot_be_written_ends_the_episode_and_it_is_not_counted(tmp_path):
    rig = _disk_rig(tmp_path)
    original = rig.recorder.on_step
    written = []

    def full_disk(row):
        if len(written) == 3:
            raise OSError(28, "No space left on device")
        written.append(row)
        original(row)

    rig.recorder.on_step = full_disk

    report = run_program(rig, MOVE)

    assert "record_failed" in report.invalid_reasons
    assert report.sealed["termination_reason"] == "host_fault"
    steps = [row for row in read_rows(tmp_path / "public", "record") if row["record"] == "step"]
    assert len(steps) == 3
