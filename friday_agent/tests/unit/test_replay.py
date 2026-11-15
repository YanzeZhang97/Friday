"""CPU diagnostics from a public record: feature requests told again, and a monitor judged again.

The record of these tests is written by the public recorder itself, as the
gated adapter and the feature host write it: a segmentation request with its
masks, the feature row that was made of it, and the control steps with their
frames. Nothing here resets a simulator, starts a service or asks a model.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from cap_harness.contracts import CameraObservation, Observation, Pose, RobotState, Segmentation, SegmentationSet, TaskContext
from cap_harness.geometry import estimate_oriented_bounding_box

from friday_agent import replay
from friday_agent.broker import ProcessLimits
from friday_agent.geometry_stats import GEOMETRY_FIELDS, describe_points
from friday_agent.recording import DiskPublicRecorder
from friday_agent.sandbox import verified_sandbox
from friday_agent.trajectory import export_trajectory
from support import ACTOR, valid_spec

HEIGHT, WIDTH = 8, 12
CHECKS = (20, 40)
LAST_STEP = 45
PROMPT = "a handle"


def _identity() -> Pose:
    return Pose(position=np.zeros(3), quaternion_wxyz=np.array([1.0, 0.0, 0.0, 0.0]), frame="robot_base")


def _depth(step: int) -> np.ndarray:
    """A depth image that differs from pixel to pixel and from step to step, so that the points span a volume."""
    rows, columns = np.mgrid[0:HEIGHT, 0:WIDTH]
    return 1.0 + 0.01 * rows + 0.002 * columns * columns + 0.001 * step


def _mask(number: int) -> np.ndarray:
    mask = np.zeros((HEIGHT, WIDTH), dtype=bool)
    mask[1 + number : 5 + number, 2:9] = True
    return mask


def _observation(step: int) -> Observation:
    time_s = step * 0.05
    camera = CameraObservation(
        rgb=np.full((HEIGHT, WIDTH, 3), step, dtype=np.uint8),
        depth_m=_depth(step),
        intrinsics=np.array([[10.0, 0.0, 6.0], [0.0, 10.0, 4.0], [0.0, 0.0, 1.0]]),
        frame="camera/agentview",
        camera_pose=_identity(),
        timestamp_s=time_s,
    )
    state = RobotState(
        joint_positions={"primary": np.full(7, 0.01 * step)},
        joint_velocities={"primary": np.full(7, 0.2)},
        end_effector_poses={"primary": Pose(position=np.array([0.4, 0.0, 0.3]), quaternion_wxyz=np.array([1.0, 0.0, 0.0, 0.0]), frame="robot_base")},
        gripper_positions={"primary": 0.5},
        base_frame="robot_base",
        joint_names={"primary": tuple(f"joint{number}" for number in range(1, 8))},
        timestamp_s=time_s,
        embodiment="libero",
    )
    context = TaskContext(suite="suite", task_id=0, task_name="task", language="Open the thing", family="goal")
    return Observation(cameras={"agentview": camera}, robot_state=state, task_context=context, timestamp_s=time_s)


def _points(step: int, number: int) -> np.ndarray:
    """The points under mask ``number`` at ``step``, by the pinhole model, in the camera's frame (= the base frame here)."""
    rows, columns = np.nonzero(_mask(number))
    depth = _depth(step)[rows, columns]
    return np.column_stack(((columns - 6.0) * depth / 10.0, (rows - 4.0) * depth / 10.0, depth))


def _old_candidate(step: int, number: int, *, shift: float = 0.0) -> dict:
    """A candidate as framework 0.5.0 recorded it: the centre and the sizes of the oriented box, nothing else."""
    from cap_harness.contracts import PointCloud

    box = estimate_oriented_bounding_box(PointCloud(points=_points(step, number), frame="robot_base"))
    return {
        "index": number,
        "score": 0.9 - 0.3 * number,
        "box_xyxy": (2.0, 1.0 + number, 9.0, 5.0 + number),
        "mask_pixels": 28,
        "point_count": 28,
        "center_xyz": tuple(float(value) + shift for value in box.pose.position),
        "extents_xyz": tuple(float(value) for value in box.extents),
        "frame": "robot_base",
    }


def write_record(directory: Path, *, shift: float = 0.0, failed_at: int | None = None, bundle: str | None = None, judged: bool = False) -> Path:
    recorder = DiskPublicRecorder(directory)
    recorder.on_reset(
        {
            "task": {"suite": "suite", "task_id": 0, "task_name": "task", "family": "goal", "language": "Open the thing"},
            "mode": "monitored",
            "limits": {"step_budget": 2000, "settle_steps": 10, "wall_clock_s": 1800.0, "max_recoveries": 0},
            "monitors": [{"name": "watch", "spec_hash": "s" * 64}],
            "framework_version": "0.5.0",
            "steps_charged_at_reset": 10,
            "time_s": 0.0,
            "observation": _observation(0),
        }
    )
    if bundle is not None:
        manifest = {"bundle_hash": bundle, "program_hash": "p" * 64, "tool_list_hash": "t" * 64, "monitors": []}
        recorder.on_event({"event": "run_manifest", "manifest": manifest, "validation": {}, "step_index": 0, "time_s": 0.0})
    request = 0
    for step in range(1, LAST_STEP + 1):
        observation = _observation(step)
        recorder.on_step(
            {
                "step_index": step,
                "time_s": step * 0.05,
                "phase": "action",
                "action": "move_to_pose",
                "command": {"joint_target": tuple(0.1 * joint for joint in range(7)), "gripper_position": 1.0},
                "velocity_measured": True,
                "observation": observation,
                "call_index": 0,
            }
        )
        if step not in CHECKS:
            continue
        common = {"step_index": step, "time_s": step * 0.05, "call_index": 0}
        asked = {"module": "segment_text_geometry", "camera": "agentview", "prompt": PROMPT}
        if step == failed_at:
            recorder.on_event(
                {
                    "event": "feature",
                    "monitor": "watch",
                    "feature": "handle",
                    **asked,
                    "request_index": None,
                    "frame_time_s": step * 0.05,
                    "wall_ms": 0.0,
                    "valid": False,
                    "source": "request_limit:episode",
                    "value": {**asked, "ok": False, "candidates": (), "request_index": None},
                    **common,
                }
            )
            continue
        request += 1
        found = tuple(
            Segmentation(
                mask=_mask(number),
                label=PROMPT,
                score=0.9 - 0.3 * number,
                camera_name="agentview",
                frame="camera/agentview",
                box_xyxy=np.array([2.0, 1.0 + number, 9.0, 5.0 + number]),
            )
            for number in range(2)
        )
        recorder.on_event(
            {
                "event": "provider_call",
                "provider": "sam3",
                "method": "segment_text",
                "ok": True,
                "raised": None,
                "wall_ms": 620.0,
                "request": {"args": [observation.cameras["agentview"], PROMPT], "kwargs": {}},
                "result": SegmentationSet(ok=True, segmentations=found, error=None, diagnostics={"provider": "sam3"}),
                **common,
            }
        )
        recorder.on_event(
            {
                "event": "feature",
                "monitor": "watch",
                "feature": "handle",
                **asked,
                "request_index": request,
                "frame_time_s": step * 0.05,
                "wall_ms": 700.0,
                "valid": True,
                "source": "perception",
                "value": {**asked, "ok": True, "candidates": tuple(_old_candidate(step, number, shift=shift) for number in range(2)), "request_index": request},
                **common,
            }
        )
        if judged:
            last = step == CHECKS[-1]
            recorder.on_monitor(
                {
                    "monitor": "watch",
                    "spec_hash": "s" * 64,
                    "forced": False,
                    "call_index": 0,
                    "goal_status": "supported" if last else "not_supported",
                    "progress_status": "unknown",
                    "deviation_events": [] if last else [{"event": "slow", "step": step}],
                    "evidence_refs": [f"reading={0.14 if last else 0.0} at step {step}"],
                    "validity": {"valid": True, "reasons": []},
                    "observation_time": step * 0.05,
                    "decision_time": step * 0.05,
                    "request": "declare_done" if last else "continue",
                    "recovery": None,
                    "new_evidence": True,
                    "step_index": step,
                }
            )
            if last:
                recorder.on_event({"event": "monitor_request", "monitor": "watch", "request": "declare_done", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": step, "time_s": step * 0.05})
    recorder.on_event(
        {"event": "program_end", "ending": "result", "ok": True, "error": None, "result": {}, "stdout": "", "calls": [], "step_index": LAST_STEP, "time_s": LAST_STEP * 0.05}
    )
    recorder.on_event(
        {
            "event": "episode_end",
            "termination_reason": "program_end",
            "declaration": "unknown",
            "sent_steps": LAST_STEP + 10,
            "charged_steps": LAST_STEP + 10,
            "recoveries_used": 0,
            "lifecycle_events": [],
            "step_index": LAST_STEP,
            "time_s": LAST_STEP * 0.05,
        }
    )
    recorder.close()
    return directory


# ------------------------------------------------------------------ feature requests, told again
def test_every_recorded_request_is_told_again_from_its_own_mask_and_depth(tmp_path):
    record = write_record(tmp_path / "episode")

    told = replay.recompute_features(record)

    assert [(row["step_index"], row["feature"], row["monitor"]) for row in told] == [(20, "handle", "watch"), (40, "handle", "watch")]
    for row in told:
        assert row["recomputed"] is True and row["geometry_schema"] == 2 and row["recorded_geometry_schema"] == 1
        assert row["camera"] == "agentview" and row["prompt"] == PROMPT and row["recorded_valid"] is True
        assert [candidate["index"] for candidate in row["candidates"]] == [0, 1]
        for candidate in row["candidates"]:
            expected = describe_points(_points(row["step_index"], candidate["index"]), "robot_base", estimate_obb=estimate_oriented_bounding_box)
            assert set(GEOMETRY_FIELDS) <= set(candidate) and candidate["mask_pixels"] == 28
            for name in GEOMETRY_FIELDS:
                if isinstance(expected[name], tuple):
                    assert np.asarray(candidate[name]) == pytest.approx(np.asarray(expected[name]), abs=1e-12)
                else:
                    assert candidate[name] == expected[name]
    assert told[0]["candidates"][0]["centroid_xyz_m"] != told[1]["candidates"][0]["centroid_xyz_m"]  # each from its own frame


def test_the_recomputation_is_checked_against_what_the_record_kept(tmp_path):
    same = replay.agreement_with_record(replay.recompute_features(write_record(tmp_path / "same")))
    assert same == {"requests": 2, "candidates_compared": 4, "max_center_difference_m": pytest.approx(0.0, abs=1e-12), "max_size_difference_m": pytest.approx(0.0, abs=1e-12), "exact": True}

    other = replay.agreement_with_record(replay.recompute_features(write_record(tmp_path / "other", shift=0.01)))
    assert other["exact"] is False and other["max_center_difference_m"] == pytest.approx(0.01)


def test_a_request_that_was_not_made_is_told_as_not_recomputed(tmp_path):
    told = replay.recompute_features(write_record(tmp_path / "episode", failed_at=40))

    assert told[1]["recomputed"] is False and told[1]["candidates"] == [] and told[1]["recorded_source"] == "request_limit:episode"
    assert told[0]["recomputed"] is True


def test_the_export_carries_the_requests_told_again_and_says_so(tmp_path):
    record = write_record(tmp_path / "episode")
    out = tmp_path / "export"

    export_trajectory(record, out, features_recomputed=replay.recompute_features(record))

    lines = [json.loads(line) for line in (out / "trace" / "features-recomputed.jsonl").read_text().splitlines()]
    assert [line["step_index"] for line in lines] == [20, 40] and "aabb_size_xyz_m" in lines[0]["candidates"][0]
    assert "trace/features-recomputed.jsonl" in (out / "README.md").read_text()
    plain = tmp_path / "plain"
    export_trajectory(record, plain)
    assert not (plain / "trace" / "features-recomputed.jsonl").exists()
    assert "features-recomputed" not in (plain / "README.md").read_text()


# ------------------------------------------------------------------------ a monitor, judged again
MONITOR = '''
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    feature = public_observation["inputs"]["feature.handle"]
    best = feature["candidates"][0]
    seen = short_term_state.values.get("seen", 0) + 1
    short_term_state.values["seen"] = seen
    return {
        "goal_status": "supported" if seen >= 2 else "unknown",
        "progress_status": "unknown",
        "deviation_events": (),
        "evidence_refs": ("size_z=" + str(round(best["aabb_size_xyz_m"][2], 4)), "seen=" + str(seen)),
        "request": "declare_done" if seen >= 2 else "continue",
    }
'''


def _spec(prompt: str = PROMPT, every: int = 20):
    entry = {"name": "handle", "module": "segment_text_geometry", "camera": "agentview", "prompt": prompt}
    base = valid_spec()
    return valid_spec(
        name="watch",
        required_inputs=("robot.gripper_position", "feature.handle"),
        feature_pipeline=(entry,),
        check_schedule={"every_n_steps": every, "deadline_s": None, "confirm_hold_steps": 2},
        parameter_sources={**base.parameter_sources, "feature_pipeline.handle": ACTOR},
    )


def _replayed(record, spec):
    return replay.replay_monitor(record, source=MONITOR, spec=spec, sandbox=verified_sandbox(), limits=ProcessLimits(program_s=30.0))


def test_a_monitor_is_judged_again_on_the_recorded_checks_with_the_corrected_features(tmp_path):
    record = write_record(tmp_path / "episode")

    told = _replayed(record, _spec())

    judged = told["judgements"]
    assert [row["step_index"] for row in judged] == [20, 40]
    assert [row["goal_status"] for row in judged] == ["unknown", "supported"]
    assert [row["request"] for row in judged] == ["continue", "declare_done"]
    size_z = describe_points(_points(20, 0), "robot_base", estimate_obb=estimate_oriented_bounding_box)["aabb_size_xyz_m"][2]
    assert judged[0]["evidence_refs"] == [f"size_z={round(size_z, 4)}", "seen=1"]
    assert all(row["validity"]["valid"] for row in judged)
    # What the replay is: the recorded trajectory, not a run. A request changes nothing in it.
    assert told["open_loop"] is True and told["checks"] == 2 and told["not_replayable"] == 0
    assert told["requests"] == {"continue": 1, "declare_done": 1} and told["first_declare_done_step"] == 40


def test_a_check_whose_feature_the_record_does_not_hold_is_unknown_and_counted(tmp_path):
    record = write_record(tmp_path / "episode")

    other_prompt = _replayed(record, _spec(prompt="another thing"))
    assert [row["goal_status"] for row in other_prompt["judgements"]] == ["unknown", "unknown"]
    assert other_prompt["not_replayable"] == 2
    assert other_prompt["judgements"][0]["validity"]["reasons"] == ["missing_input:feature.handle"]

    denser = _replayed(record, _spec(every=10))
    assert [row["step_index"] for row in denser["judgements"]] == [10, 20, 30, 40]
    assert denser["not_replayable"] == 2 and [row["validity"]["valid"] for row in denser["judgements"]] == [False, True, False, True]


def test_the_replay_reads_the_public_record_only(tmp_path):
    record = write_record(tmp_path / "public" / "episode")
    host = tmp_path / "host_only" / "episode"
    host.mkdir(parents=True)
    (host / "host.jsonl").write_text("not a record\n")

    assert _replayed(record, _spec())["checks"] == 2  # nothing beside the public directory is opened


OLD_MONITOR = '''
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    best = public_observation["inputs"]["feature.handle"]["candidates"][0]
    return {
        "goal_status": "unknown",
        "progress_status": "unknown",
        "deviation_events": ({"event": "seen", "x": round(best["center_xyz"][0], 4)},),
        "evidence_refs": ("e0=" + str(round(best["extents_xyz"][0], 4)),),
        "request": "continue",
    }
'''


def _judgement_rows(record: Path, source: str, spec) -> list[dict]:
    """What the monitor rows of a record are when ``source`` ran: here, made by a replay with the candidates as recorded."""
    told = replay.replay_monitor(record, source=source, spec=spec, sandbox=verified_sandbox(), limits=ProcessLimits(program_s=30.0), as_recorded=True)
    return told["judgements"]


def test_with_the_candidates_as_recorded_the_monitor_that_ran_reads_what_it_read_then(tmp_path):
    record = write_record(tmp_path / "episode")

    judged = _judgement_rows(record, OLD_MONITOR, _spec())

    assert [row["validity"]["valid"] for row in judged] == [True, True]
    first = _old_candidate(20, 0)
    assert judged[0]["deviation_events"] == [{"event": "seen", "x": round(first["center_xyz"][0], 4)}]
    assert judged[0]["evidence_refs"] == [f"e0={round(first['extents_xyz'][0], 4)}"]


def test_the_monitor_that_ran_fails_on_the_candidates_told_again_because_the_old_fields_are_gone(tmp_path):
    record = write_record(tmp_path / "episode")

    told = replay.replay_monitor(record, source=OLD_MONITOR, spec=_spec(), sandbox=verified_sandbox(), limits=ProcessLimits(program_s=30.0))

    assert told["features"] == "told again" and told["goal_status"] == {"unknown": 2}
    assert told["invalid"] == {"monitor_error:KeyError": 2}


# ------------------------------------------------------------------- the digest of an exported episode
def test_an_export_has_a_digest_of_what_the_monitor_judged_made_from_the_public_record(tmp_path):
    record = write_record(tmp_path / "episode", judged=True)
    out = tmp_path / "export"

    export_trajectory(record, out)

    digest = (out / "digest.md").read_text()
    flat = " ".join(digest.split())
    assert "Made from the public record" in flat and "not a judgement of the host" in flat
    assert "ended by `program_end`" in flat and "declaration `unknown`" in flat
    # One line per run of like judgements: the steps, how many, what was judged, asked and reported, and the evidence.
    assert "| 20 | 1 | not_supported | continue | slow | reading=0.0 at step 20 |" in digest
    assert "| 40 | 1 | supported | declare_done | - | reading=0.14 at step 40 |" in digest
    assert "declare_done at step 40: confirmed (hold 2)" in flat
    assert "digest.md" in (out / "README.md").read_text()


def test_an_episode_without_a_monitor_has_a_digest_that_says_so(tmp_path):
    out = tmp_path / "export"

    export_trajectory(write_record(tmp_path / "episode"), out)

    assert "No monitor judged in this episode." in (out / "digest.md").read_text()
