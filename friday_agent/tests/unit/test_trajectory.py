"""The export of a public record for inspection: upstream's keyframes, overlays and trace, from our record.

The record is written here by the public recorder itself, with frames whose
pixels say which step they are, so that every exported image can be traced
back to the step it must show.
"""

from __future__ import annotations

import ast
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from cap_harness import runtime as upstream_runtime
from cap_harness.artifacts import RunRecorder, RunTiming
from cap_harness.contracts import (
    CameraObservation,
    IKResult,
    Observation,
    Pose,
    RobotState,
    Segmentation,
    SegmentationSet,
    TaskContext,
)
from cap_harness.errors import ApiError, ErrorCode
from PIL import Image

from friday_agent.libero_episode import HOST_ONLY_KEYS
from friday_agent.recording import DiskPublicRecorder
from friday_agent.trajectory import CHECK_ALPHABET, MOTION_TOOLS, STRIP_PX, export_trajectory

CAMERAS = ("agentview", "robot0_eye_in_hand")
HEIGHT, WIDTH = 6, 12  # 72 pixels: more than a row keeps inline, so that masks are archived as on the real record
PROGRAM = "result = {'done': False}\n"


def _pose() -> Pose:
    return Pose(position=np.array([0.4, 0.0, 0.3]), quaternion_wxyz=np.array([1.0, 0.0, 0.0, 0.0]), frame="robot_base")


def _observation(step: int) -> Observation:
    """The frame after ``step`` control steps: every pixel of camera ``i`` has the value ``10 * i + step``."""
    time_s = step * 0.05
    cameras = {}
    for index, name in enumerate(CAMERAS):
        cameras[name] = CameraObservation(
            rgb=np.full((HEIGHT, WIDTH, 3), 10 * index + step, dtype=np.uint8),
            depth_m=np.full((HEIGHT, WIDTH), 1.0 + step * 0.01),
            intrinsics=np.eye(3),
            frame=f"camera/{name}",
            camera_pose=_pose(),
            timestamp_s=time_s,
        )
    state = RobotState(
        joint_positions={"primary": np.arange(7, dtype=np.float64) * 0.1 + step * 0.01},
        joint_velocities={"primary": np.full(7, 0.2)},
        end_effector_poses={"primary": _pose()},
        gripper_positions={"primary": 0.5},
        base_frame="robot_base",
        joint_names={"primary": tuple(f"joint{number}" for number in range(1, 8))},
        timestamp_s=time_s,
        embodiment="libero",
    )
    context = TaskContext(suite="suite", task_id=0, task_name="task", language="Open the thing", family="goal")
    return Observation(cameras=cameras, robot_state=state, task_context=context, timestamp_s=time_s)


def _call(index: int, tool: str, *, steps: int | None = None, ok: bool = True, failure: str | None = None) -> dict:
    outputs: dict = {"type": "RobotState"}
    if steps is not None:
        outputs = {
            "type": "ExecutionResult",
            "ok": ok,
            "status": "success" if ok else failure,
            "steps_executed": steps,
            "final_errors": {"primary": 0.001} if ok else {},
            "terminated": False,
            "truncated": False,
        }
    return {
        "index": index,
        "tool": tool,
        "ok": ok,
        "duration_s": 0.25,
        "error_type": None,
        "error_message": None,
        "failure_code": failure,
        "frame": None,
        "provider": None,
        "result_type": outputs["type"],
        "inputs_summary": {"positional": [], "keywords": {"max_steps": {"type": "int", "value": 400}}},
        "outputs_summary": outputs,
        "keyword_names": ["max_steps"],
        "positional_count": 0,
    }


# The episode of these tests: (tool, control steps or None for a tool that sends none, provider call before it).
SCRIPT = (
    ("get_robot_state", None, None),
    ("segment_text", None, "sam3"),
    ("open_gripper", 0, None),
    ("move_to_pose", 5, "pyroki"),
    ("move_to_pose", 45, "pyroki"),
)
LAST_STEP = 50


def _segmentation_set(observation: Observation) -> SegmentationSet:
    camera = observation.cameras["agentview"]
    masks = []
    for number in range(2):
        mask = np.zeros((HEIGHT, WIDTH), dtype=bool)
        mask[number : number + 2, 1:4] = True
        masks.append(
            Segmentation(
                mask=mask,
                label="a handle",
                score=0.9 - 0.3 * number,
                camera_name="agentview",
                frame=camera.frame,
                box_xyxy=np.array([1.0, float(number), 3.0, number + 1.0]),
            )
        )
    return SegmentationSet(ok=True, segmentations=tuple(masks), error=None, diagnostics={"provider": "sam3"})


ENDPOINT = "http://127.0.0.1:8114/segment"


def _unavailable_set() -> SegmentationSet:
    """A failed segmentation as upstream's client returned it before framework 0.5.0: it names the service."""
    return SegmentationSet(
        ok=False,
        segmentations=(),
        error=ApiError(
            ErrorCode.PROVIDER_UNAVAILABLE,
            f"Provider unavailable after 3 attempts: {ENDPOINT}",
            details={"url": ENDPOINT, "attempts": 3, "error": "transient HTTP 500"},
        ),
    )


def write_record(directory: Path, *, stamped: bool | None = True, unavailable: bool = False) -> Path:
    """Write the public record of the episode of ``SCRIPT`` as the gated adapter and the run entry write it."""
    recorder = DiskPublicRecorder(directory)
    first = _observation(0)
    recorder.on_reset(
        {
            "task": {"suite": "suite", "task_id": 0, "task_name": "task", "family": "goal", "language": "Open the thing"},
            "mode": "collection_only",
            "limits": {"step_budget": 2000, "settle_steps": 10, "wall_clock_s": 1800.0, "max_recoveries": 0},
            "monitors": [],
            "framework_version": "0.4.0",
            "steps_charged_at_reset": 10,
            "time_s": 0.0,
            "observation": first,
        }
    )
    manifest = {"bundle_hash": "b" * 64, "program_hash": "p" * 64, "tool_list_hash": "t" * 64, "monitors": []}
    recorder.on_event({"event": "run_manifest", "manifest": manifest, "validation": {}, "step_index": 0, "time_s": 0.0})
    step = 0
    calls = []
    for index, (tool, steps, provider) in enumerate(SCRIPT):
        stamp = {"call_index": index} if stamped else ({} if stamped is False else {"call_index": None})
        if provider == "sam3":
            recorder.on_event(
                {
                    "event": "provider_call",
                    "provider": "sam3",
                    "method": "segment_text",
                    "ok": not unavailable,
                    "raised": None,
                    "wall_ms": 620.0,
                    "request": {"args": [_observation(step).cameras["agentview"], "a handle"], "kwargs": {}},
                    "result": _unavailable_set() if unavailable else _segmentation_set(_observation(step)),
                    "step_index": step,
                    "time_s": step * 0.05,
                    **stamp,
                }
            )
        elif provider == "pyroki":
            recorder.on_event(
                {
                    "event": "provider_call",
                    "provider": "pyroki",
                    "method": "solve_ik",
                    "ok": True,
                    "raised": None,
                    "wall_ms": 3.0,
                    "request": {"args": [_pose()], "kwargs": {}},
                    "result": IKResult(
                        ok=True, joint_positions=np.zeros(7), arm="primary", error=None, diagnostics={}, embodiment="libero"
                    ),
                    "step_index": step,
                    "time_s": step * 0.05,
                    **stamp,
                }
            )
        for _ in range(steps or 0):
            step += 1
            recorder.on_step(
                {
                    "step_index": step,
                    "time_s": step * 0.05,
                    "phase": "action",
                    "action": tool,
                    "command": {"joint_target": tuple(0.1 * joint for joint in range(7)), "gripper_position": 1.0},
                    "velocity_measured": True,
                    "observation": _observation(step),
                    **stamp,
                }
            )
        failed = index == len(SCRIPT) - 1
        calls.append(_call(index, tool, steps=steps, ok=not failed, failure="timeout" if failed else None))
    assert step == LAST_STEP
    recorder.on_event(
        {
            "event": "program_end",
            "ending": "result",
            "ok": True,
            "error": None,
            "result": {"attempts": [{"localized": True, "oriented": False}]},
            "stdout": f"segment_text failed: Provider unavailable after 3 attempts: {ENDPOINT}\n" if unavailable else "",
            "calls": calls,
            "tools_served": [tool for tool, _, _ in SCRIPT],
            "step_index": step,
            "time_s": step * 0.05,
        }
    )
    recorder.on_event(
        {
            "event": "episode_end",
            "termination_reason": "program_end",
            "declaration": "unknown",
            "sent_steps": step + 10,
            "charged_steps": step + 10,
            "recoveries_used": 0,
            "lifecycle_events": [{"event": "terminate_episode", "reason": "program_end", "step": step + 10}],
            "step_index": step,
            "time_s": step * 0.05,
        }
    )
    recorder.close()
    return directory


@pytest.fixture
def exported(tmp_path):
    record = write_record(tmp_path / "public" / "episode")
    out = tmp_path / "handover" / "episode-0001"
    done = export_trajectory(record, out, program_source=PROGRAM, frame_stride=20, check_key=b"key of the host")
    return SimpleNamespace(record=record, out=out, index=done.index, codes=done.codes)


def _keyframes(out: Path) -> list[Path]:
    return sorted((out / "media" / "keyframes").iterdir())


def _frame(path: Path) -> np.ndarray:
    """The pixels of an exported image without the caption strip below them."""
    return np.asarray(Image.open(path).convert("RGB"))[:HEIGHT]


def _text_files(out: Path) -> list[Path]:
    return [path for path in out.rglob("*") if path.is_file() and path.suffix in (".json", ".jsonl", ".md", ".py", ".csv")]


# ----------------------------------------------------------------------- upstream's conventions
def test_the_motion_tools_are_the_ones_upstream_takes_keyframes_around():
    """Upstream's set is a literal inside its executor; ours has to be the same names."""
    tree = ast.parse(inspect.getsource(upstream_runtime))
    literals = [
        {element.value for element in node.value.comparators[0].elts}
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "motion" for target in node.targets)
        and isinstance(node.value, ast.Compare)
    ]
    # Upstream's ten; the export takes its keyframes around Friday's own tool that sends control steps as well (framework 0.35.0).
    assert literals == [set(MOTION_TOOLS) - {"execute_release"}]


def test_the_export_has_upstreams_layout(exported):
    for name in ("run.json", "source/program.py", "source/program-result.json", "trace/events.jsonl", "episode/steps.jsonl"):
        assert (exported.out / name).is_file(), name
    for name in ("media/keyframes", "media/overlays", "trace/calls"):
        assert (exported.out / name).is_dir(), name
    assert (exported.out / "source/program.py").read_text() == PROGRAM
    # What upstream writes for its operator and a role must not get: the outcome with the task's success.
    assert not (exported.out / "outcome.json").exists() and not (exported.out / "evaluation").exists()


def test_a_keyframe_is_taken_before_and_after_every_motion_call_and_at_the_stride_inside_one(exported):
    assert [path.name for path in _keyframes(exported.out)] == [
        "000001-before-open-gripper",
        "000002-after-open-gripper",
        "000003-before-move-to-pose",
        "000004-after-move-to-pose",
        "000005-before-move-to-pose",
        "000006-step-0020",
        "000007-step-0040",
        "000008-after-move-to-pose",
    ]


def test_a_keyframe_shows_the_frame_of_the_step_its_metadata_names(exported):
    steps = [0, 0, 0, 5, 5, 20, 40, 50]
    for directory, step in zip(_keyframes(exported.out), steps, strict=True):
        metadata = json.loads((directory / "metadata.json").read_text())
        assert metadata["step_index"] == step and metadata["simulator_time_s"] == pytest.approx(step * 0.05)
        for index, camera in enumerate(CAMERAS):
            assert metadata["cameras"][camera] == {"rgb": f"{camera}.png", "frame": f"camera/{camera}"}
            assert (_frame(directory / f"{camera}.png") == 10 * index + step).all()


def test_keyframe_names_files_and_metadata_are_what_upstreams_recorder_writes(exported, tmp_path):
    """Upstream's own recorder code, run on the same frame, gives the same directory, files and keys."""
    shim = SimpleNamespace(
        root=tmp_path / "upstream",
        keyframe_index=3,
        last_observation=_observation(5),
        step_count=5,
        depth_saved=True,
        timing=RunTiming(),
    )
    (shim.root / "media/keyframes").mkdir(parents=True)
    RunRecorder._keyframe(shim, "after-move_to_pose")
    theirs = next((shim.root / "media/keyframes").iterdir())
    ours = _keyframes(exported.out)[3]

    assert ours.name == theirs.name
    their_metadata = json.loads((theirs / "metadata.json").read_text())
    our_metadata = json.loads((ours / "metadata.json").read_text())
    assert {key: our_metadata[key] for key in their_metadata} == their_metadata
    for camera in CAMERAS:
        assert (_frame(ours / f"{camera}.png") == np.asarray(Image.open(theirs / f"{camera}.png"))).all()


def test_a_keyframe_tells_the_call_it_belongs_to_and_how_that_call_ended(exported):
    told = [json.loads((directory / "metadata.json").read_text()) for directory in _keyframes(exported.out)]

    assert [item["call_index"] for item in told] == [2, 2, 3, 3, 4, 4, 4, 4]
    assert [item["tool"] for item in told] == ["open_gripper"] * 2 + ["move_to_pose"] * 6
    assert told[3]["result"] == {"ok": True, "status": "success", "steps_executed": 5, "failure_code": None}
    assert told[7]["result"] == {"ok": False, "status": "timeout", "steps_executed": 45, "failure_code": "timeout"}
    assert told[4]["label"] == "before-move_to_pose" and told[5]["label"] == "step-0020"


# ------------------------------------------------------------------------------ the caption strip
def test_every_image_has_a_caption_strip_below_a_frame_that_is_unchanged(exported):
    images = sorted(exported.out.rglob("*.png"))
    assert len(images) == 8 * len(CAMERAS) + 1
    for path in images:
        assert Image.open(path).size == (WIDTH, HEIGHT + STRIP_PX), path
    directory = _keyframes(exported.out)[5]
    metadata = json.loads((directory / "metadata.json").read_text())
    assert metadata["frame_rows"] == HEIGHT and metadata["caption_strip_px"] == STRIP_PX


def test_the_check_code_of_an_image_is_in_its_pixels_and_in_no_text_of_the_export(exported):
    images = {str(path.relative_to(exported.out)) for path in exported.out.rglob("*.png")}
    assert set(exported.codes) == images
    assert all(len(code) == 4 and set(code) <= set(CHECK_ALPHABET) for code in exported.codes.values())
    assert len(set(exported.codes.values())) > len(images) // 2  # codes tell images apart
    for path in _text_files(exported.out):
        text = path.read_text()
        assert not [code for code in exported.codes.values() if code in text], path


def test_the_check_codes_depend_on_the_hosts_key_and_without_a_key_there_are_none(exported, tmp_path):
    other = export_trajectory(exported.record, tmp_path / "other", frame_stride=20, check_key=b"another key")
    plain = export_trajectory(exported.record, tmp_path / "plain", frame_stride=20)
    name = "media/keyframes/000004-after-move-to-pose/agentview.png"

    assert other.codes[name] != exported.codes[name]
    assert plain.codes == {}
    assert (_frame(tmp_path / "other" / name) == _frame(exported.out / name)).all()


# ----------------------------------------------------------------------------------- overlays
def test_an_overlay_is_rendered_for_a_segmentation_call_by_upstreams_renderer(exported, tmp_path):
    ours = exported.out / "media" / "overlays"
    assert sorted(path.name for path in ours.iterdir()) == ["sam3-000001-agentview.json", "sam3-000001-agentview.png"]
    shim = SimpleNamespace(root=tmp_path / "upstream", overlay_index=0, last_observation=_observation(0))
    RunRecorder._segmentation_overlay(shim, _segmentation_set(_observation(0)))
    theirs = tmp_path / "upstream" / "media" / "overlays"

    their_json = json.loads((theirs / "sam3-000001-agentview.json").read_text())
    our_json = json.loads((ours / "sam3-000001-agentview.json").read_text())
    assert {key: our_json[key] for key in their_json} == their_json
    assert [candidate["mask_pixels"] for candidate in our_json["candidates"]] == [6, 6]
    their_pixels = np.asarray(Image.open(theirs / "sam3-000001-agentview.png").convert("RGB"))
    our_pixels = np.asarray(Image.open(ours / "sam3-000001-agentview.png").convert("RGB"))
    assert (our_pixels[: their_pixels.shape[0]] == their_pixels).all()


def test_an_overlay_tells_the_step_the_call_and_the_request_it_shows(exported):
    told = json.loads((exported.out / "media/overlays/sam3-000001-agentview.json").read_text())

    assert told["step_index"] == 0 and told["simulator_time_s"] == 0.0 and told["call_index"] == 1
    assert told["prompt"] == "a handle" and told["tool"] == "segment_text"


# ---------------------------------------------------------------------------- the action log
def _events(out: Path) -> list[dict]:
    return [json.loads(line) for line in (out / "trace/events.jsonl").read_text().splitlines()]


def test_the_event_log_has_a_span_for_every_tool_call_with_its_provider_calls_inside(exported):
    events = _events(exported.out)
    starts = [event for event in events if event["event"] == "span_start"]
    ends = {event["span_id"]: event for event in events if event["event"] == "span_end"}

    assert [event["event_index"] for event in events] == list(range(1, len(events) + 1))
    assert [(event["name"], event["category"]) for event in starts] == [
        ("get_robot_state", "program"),
        ("segment_text", "program"),
        ("sam3.segment_text", "provider"),
        ("open_gripper", "program"),
        ("move_to_pose", "program"),
        ("pyroki.solve_ik", "provider"),
        ("move_to_pose", "program"),
        ("pyroki.solve_ik", "provider"),
    ]
    assert set(ends) == {event["span_id"] for event in starts}
    by_name = {(event["name"], event["span_id"]): event for event in starts}
    sam3 = next(event for event in starts if event["name"] == "sam3.segment_text")
    assert sam3["parent_id"] == next(span for (name, span) in by_name if name == "segment_text")
    last = [event for event in starts if event["name"] == "move_to_pose"][-1]
    assert ends[last["span_id"]]["ok"] is False and ends[last["span_id"]]["failure_code"] == "timeout"
    assert (last["step_index"], ends[last["span_id"]]["step_index"]) == (5, 50)
    assert ends[last["span_id"]]["simulator_time_s"] == pytest.approx(2.5)
    assert ends[sam3["span_id"]]["duration_s"] == pytest.approx(0.62)


def test_every_span_has_its_inputs_and_outputs_in_a_call_directory_named_as_upstream_names_it(exported):
    names = sorted(path.name for path in (exported.out / "trace/calls").iterdir())
    assert names[:3] == ["call-000001-get-robot-state", "call-000002-segment-text", "call-000003-sam3-segment-text"]
    assert len(names) == 8
    last = json.loads((exported.out / "trace/calls" / names[-2] / "output.json").read_text())
    assert last["ok"] is False and last["status"] == "timeout" and last["steps_executed"] == 45
    asked = json.loads((exported.out / "trace/calls" / names[-2] / "input.json").read_text())
    assert asked["keywords"]["max_steps"] == {"type": "int", "value": 400}
    request = json.loads((exported.out / "trace/calls" / names[2] / "input.json").read_text())
    assert request["args"][1] == "a handle"
    answer = json.loads((exported.out / "trace/calls" / names[2] / "output.json").read_text())
    assert [item["score"] for item in answer["segmentations"]] == [0.9, pytest.approx(0.6)]
    # A role cannot open an array archive: an array that is not small is told by type, shape and digest.
    assert "file" not in json.dumps(answer) and answer["segmentations"][0]["mask"]["$array_of"] == "|b1"


def test_the_steps_file_has_one_row_per_control_step_with_the_call_it_belongs_to(exported):
    rows = [json.loads(line) for line in (exported.out / "episode/steps.jsonl").read_text().splitlines()]

    assert [row["step_index"] for row in rows] == list(range(1, LAST_STEP + 1))
    assert [row["call_index"] for row in rows] == [3] * 5 + [4] * 45
    assert rows[9]["simulator_time_s"] == pytest.approx(0.5) and rows[9]["action"] == "move_to_pose"
    state = rows[9]["robot_state"]
    assert state["joint_positions"] == pytest.approx([0.1 * joint + 0.1 for joint in range(7)])
    assert state["joint_velocities"] == pytest.approx([0.2] * 7) and state["gripper_position"] == 0.5
    assert state["end_effector_pose"]["position"] == pytest.approx([0.4, 0.0, 0.3])
    assert rows[9]["command"] == {"joint_target": pytest.approx([0.1 * joint for joint in range(7)]), "gripper_position": 1.0}
    assert "terminated" not in rows[9] and "cameras" not in json.dumps(rows[9])


def test_the_steps_table_is_the_same_steps_in_a_form_that_is_short_to_read(exported):
    lines = (exported.out / "episode/steps.csv").read_text().splitlines()

    assert len(lines) == LAST_STEP + 1
    header = lines[0].split(",")
    assert header[:4] == ["step", "time_s", "call", "tool"] and "q1" in header and "dq7" in header and "target_q1" in header
    row = dict(zip(header, lines[10].split(","), strict=True))
    assert (row["step"], row["call"], row["tool"]) == ("10", "4", "move_to_pose")
    assert float(row["q1"]) == pytest.approx(0.1) and float(row["dq7"]) == pytest.approx(0.2)


def test_the_index_ties_calls_steps_results_and_images_together(exported):
    calls = exported.index["calls"]

    assert [(call["index"], call["tool"]) for call in calls] == list(enumerate(tool for tool, _, _ in SCRIPT))
    assert calls[4]["steps"] == {"first": 6, "last": 50, "count": 45}
    assert calls[4]["status"] == "timeout" and calls[4]["ok"] is False
    assert calls[4]["keyframes"] == [
        "media/keyframes/000005-before-move-to-pose",
        "media/keyframes/000006-step-0020",
        "media/keyframes/000007-step-0040",
        "media/keyframes/000008-after-move-to-pose",
    ]
    assert calls[1]["overlays"] == ["media/overlays/sam3-000001-agentview.png"]
    assert calls[0]["steps"] is None and calls[0]["keyframes"] == []
    assert exported.index["linking"] == "recorded"
    assert json.loads((exported.out / "index.json").read_text()) == exported.index
    text = (exported.out / "INDEX.md").read_text()
    assert "000008-after-move-to-pose" in text and "timeout" in text and "6-50" in text


def test_a_record_without_call_stamps_is_linked_by_the_order_of_its_rows(tmp_path):
    """The collection episode of 2026-11-13 was recorded before rows carried the index of their call."""
    stamped = export_trajectory(write_record(tmp_path / "a"), tmp_path / "out-a", frame_stride=20)
    plain = export_trajectory(write_record(tmp_path / "b", stamped=False), tmp_path / "out-b", frame_stride=20)

    assert plain.index["linking"] == "inferred"
    assert plain.index["calls"] == stamped.index["calls"]
    assert _events(tmp_path / "out-b") == _events(tmp_path / "out-a")


def test_rows_that_were_written_while_no_call_was_served_are_linked_by_their_order_too(tmp_path):
    """An episode that was not run through the run entry has rows whose call index is empty."""
    stamped = export_trajectory(write_record(tmp_path / "a"), tmp_path / "out-a", frame_stride=20)
    empty = export_trajectory(write_record(tmp_path / "b", stamped=None), tmp_path / "out-b", frame_stride=20)

    assert empty.index["linking"] == "inferred" and empty.index["calls"] == stamped.index["calls"]


# ------------------------------------------------------------------------------ the episode
def test_what_is_told_of_the_episode_is_how_it_ended_and_never_whether_the_task_succeeded(exported):
    episode = json.loads((exported.out / "episode.json").read_text())

    assert episode["termination_reason"] == "program_end" and episode["declaration"] == "unknown"
    assert episode["control_steps"] == LAST_STEP and episode["settle_steps"] == 10
    result = json.loads((exported.out / "source/program-result.json").read_text())
    assert result["result"] == {"attempts": [{"localized": True, "oriented": False}]} and len(result["calls"]) == 5
    run = json.loads((exported.out / "run.json").read_text())
    assert run["task"]["language"] == "Open the thing" and run["cameras"] == list(CAMERAS)
    assert run["control_period_s"] == pytest.approx(0.05) and run["limits"]["step_budget"] == 2000
    for path in _text_files(exported.out):
        text = path.read_text()
        for key in sorted(HOST_ONLY_KEYS - {"seed", "info", "done"}):
            assert f'"{key}"' not in text, (path, key)
        assert "task_success" not in text and '"terminated"' not in text


def test_the_export_reads_the_public_record_only(tmp_path):
    record = write_record(tmp_path / "public" / "episode")
    host = tmp_path / "host_only" / "episode"
    host.mkdir(parents=True)
    (host / "evaluation.json").write_text('{"task_success": true}')
    (host / "host.jsonl").write_text('{"record": "step", "reward": 1.0}\n')
    host.chmod(0o000)
    try:
        done = export_trajectory(record, tmp_path / "out", frame_stride=20)
    finally:
        host.chmod(0o700)

    assert done.index["source"] == "public record only"


def test_a_directory_that_was_used_is_not_written_into(exported):
    with pytest.raises(FileExistsError):
        export_trajectory(exported.record, exported.out, frame_stride=20)


def test_the_readme_says_what_each_part_is_and_what_is_not_there(exported):
    text = (exported.out / "README.md").read_text()

    for word in ("media/keyframes", "media/overlays", "trace/events.jsonl", "episode/steps.csv", "check code", "INDEX.md"):
        assert word in text
    assert "whether the task succeeded" in text


def test_a_record_of_an_earlier_framework_is_exported_without_the_address_of_a_service(tmp_path):
    record = write_record(tmp_path / "public" / "episode", unavailable=True)
    assert ENDPOINT in (record / "record.jsonl").read_text(encoding="utf-8")  # the record keeps what was written

    out = tmp_path / "handover" / "episode-0001"
    export_trajectory(record, out, program_source=PROGRAM, frame_stride=20, check_key=b"key of the host")

    texts = {path: path.read_text(encoding="utf-8") for path in _text_files(out)}
    assert not [path for path, text in texts.items() if "127.0.0.1" in text or "8114" in text]
    told = "\n".join(texts.values())
    assert '"http_status": 500' in told and "provider_unavailable" in told and "(address withheld)" in told
