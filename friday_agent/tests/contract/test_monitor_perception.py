"""Contract: what a monitor can see of the scene, and what it costs.

A monitor judges in its sandboxed worker, from the public inputs its
declaration names. This file checks, through the run entry and its worker
processes, that those inputs can be the camera frames themselves and features
the host computed with a fixed perception module, that every such request is
in the public record with the tool call it was made during, and that a
declaration which asks for more perception than the limits allow is refused
before anything is reset.
"""

from __future__ import annotations

import numpy as np
import pytest
from cap_harness.contracts import Segmentation, SegmentationSet

from contract_sources import MOVE
from friday_agent.features import FeatureLimits
from friday_agent.monitor_source import declare_monitor
from friday_agent.run import RunRefused
from support import ACTOR, Rig, run_program, untouched, valid_spec

LIMITS = FeatureLimits(perception_requests_per_episode=4, perception_timeout_s=5.0, min_steps_between_perception_requests=5)
ARM = {"name": "arm", "module": "segment_text_geometry", "camera": "agentview", "prompt": "robot arm"}
# Reads a camera frame as an array and a feature of the host, and says what it read.
LOOKING = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    inputs = public_observation["inputs"]
    depth = inputs["camera.agentview.depth_m"]
    rgb = inputs["camera.agentview.rgb"]
    focal = inputs["camera.agentview.intrinsics"][0][0]
    arm = inputs["feature.arm"]
    refs = (
        "depth_min=" + str(round(float(depth.min()), 3)),
        "rgb=" + str(rgb.shape[0]) + "x" + str(rgb.shape[1]) + "x" + str(rgb.shape[2]),
        "focal=" + str(round(float(focal), 2)),
        "candidates=" + str(len(arm["candidates"])),
        "score=" + str(arm["candidates"][0]["score"]),
    )
    return {
        "goal_status": "not_supported",
        "progress_status": "unknown",
        "deviation_events": (),
        "evidence_refs": refs,
        "request": "continue",
    }
"""


class Sam3:
    def __init__(self) -> None:
        self.calls = 0

    def segment_text(self, camera, text):
        self.calls += 1
        found = Segmentation(
            mask=np.ones(camera.rgb.shape[:2], dtype=bool),
            label=text,
            score=0.75,
            camera_name="agentview",
            frame=camera.frame,
            box_xyxy=(0.0, 0.0, 1.0, 1.0),
        )
        return SegmentationSet(ok=True, segmentations=(found,), error=None, diagnostics={})


def _looking(tmp_path, *, every=5, **options) -> Rig:
    base = valid_spec()
    spec = valid_spec(
        required_inputs=("camera.agentview.depth_m", "camera.agentview.rgb", "camera.agentview.intrinsics", "feature.arm"),
        feature_pipeline=(ARM,),
        check_schedule={"every_n_steps": every, "deadline_s": None, "confirm_hold_steps": 2},
        parameter_sources={**base.parameter_sources, "feature_pipeline.arm": ACTOR},
    )
    return Rig(tmp_path, monitors=((spec, declare_monitor(LOOKING)),), **options)


def test_a_monitor_in_its_worker_judges_from_a_camera_frame_and_a_feature_of_the_host(tmp_path):
    rig, sam3 = _looking(tmp_path), Sam3()

    report = run_program(rig, MOVE, api_options={"segmentation_provider": sam3}, feature_limits=LIMITS)

    assert report.valid, report.invalid_reasons
    (row,) = rig.recorder.monitors  # the move takes eight steps and the monitor judges every fifth
    assert row["step_index"] == 5 and row["validity"] == {"valid": True, "reasons": []}
    refs = dict(item.split("=") for item in row["evidence_refs"])
    assert refs["rgb"] == "2x2x3" and refs["candidates"] == "1" and refs["score"] == "0.75"
    assert float(refs["depth_min"]) > 0.0 and float(refs["focal"]) > 0.0
    assert sam3.calls == 1  # one request for one judged step, and none for the program


def test_a_perception_request_for_a_monitor_is_a_public_row_with_the_call_it_was_made_during(tmp_path):
    rig = _looking(tmp_path)

    run_program(rig, MOVE, api_options={"segmentation_provider": Sam3()}, feature_limits=LIMITS)

    (told,) = [row for row in rig.recorder.events if row["event"] == "feature"]
    assert (told["monitor"], told["feature"], told["step_index"], told["valid"]) == ("joint_progress", "arm", 5, True)
    assert told["prompt"] == "robot arm" and told["request_index"] == 1 and told["wall_ms"] >= 0.0
    # MOVE calls get_robot_state (call 0) and then move_to_joints (call 1), which sends the steps.
    assert told["call_index"] == 1
    assert {row["call_index"] for row in rig.recorder.steps} == {1}
    assert rig.recorder.monitors[0]["call_index"] == 1


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        ({}, "feature_limits_not_given:joint_progress"),
        ({"feature_limits": LIMITS, "every": 1}, "perception_more_often_than_every_5_steps:joint_progress"),
    ],
)
def test_a_declaration_that_asks_for_more_perception_than_allowed_is_refused_before_any_reset(tmp_path, options, reason):
    every = options.pop("every", 5)
    rig = _looking(tmp_path, every=every)

    with pytest.raises(RunRefused) as refused:
        run_program(rig, MOVE, api_options={"segmentation_provider": Sam3()}, **options)

    assert refused.value.reasons == (reason,) and untouched(rig)


def test_a_run_without_monitor_features_needs_no_limits_and_asks_for_no_perception(tmp_path):
    rig, sam3 = Rig(tmp_path), Sam3()

    report = run_program(rig, MOVE, api_options={"segmentation_provider": sam3})

    assert report.valid and sam3.calls == 0
    assert [row for row in rig.recorder.events if row["event"] == "feature"] == []
    assert {row["call_index"] for row in rig.recorder.steps} == {1}


# The reductions of an array reach for a module on their first call; upstream's executor gives a
# source no import, so the worker has to have made that first call before any source runs.
REDUCING = """
depth = get_observation().cameras["agentview"].depth_m
rgb = get_observation().cameras["agentview"].rgb
result = {
    "min": float(depth.min()),
    "max": float(depth.max()),
    "mean": float(depth.mean()),
    "sum": float(depth.sum()),
    "std": float(depth.std()),
    "column_means": len(depth.mean(axis=0)),
    "any": bool((depth > 0).any()),
    "all": bool((depth > 0).all()),
    "clip": float(depth.clip(0.0, 0.05).max()),
    "argmax": int(rgb.argmax()),
    "pixels": int((rgb >= 0).sum()),
}
"""


def test_a_program_can_reduce_an_array_it_was_given(tmp_path):
    rig = Rig(tmp_path)

    report = run_program(rig, REDUCING)

    assert report.valid and report.program.ok, report.program.error
    told = report.program.result
    assert 0.0 < told["min"] <= told["mean"] <= told["max"] and told["sum"] > told["max"]
    assert told["column_means"] == 2 and told["any"] is True and told["all"] is True
    assert told["clip"] == 0.05 and told["pixels"] == 12


# What a program can learn of a scene beyond the masks of a prompt (framework 0.18.0; the user's instruction of
# 2026-11-19, PROJECT.md D59, item 3: "Audit the public inputs first"). An observation holds, for each camera, its
# depth frame, its intrinsics and its pose in the robot's frame, and `mask_to_point_cloud` takes any mask of the
# frame's shape: a comparison of the depth array, or a list of rows. So the whole frame can be put into the
# robot's frame and cropped with the public tools alone. The interface is upstream's; nothing was added for it.
WHOLE_FRAME = """
camera = get_observation().cameras["agentview"]
depth = camera.depth_m
cloud = mask_to_point_cloud(depth > 0, "agentview")
listed = mask_to_point_cloud([[True] * len(depth[0]) for row in range(len(depth))], "agentview")
points = cloud.points
low = [float(points[:, i].min()) for i in range(3)]
high = [float(points[:, i].max()) for i in range(3)]
part = crop_point_cloud(cloud, [low[0] - 0.001, low[1] - 0.001, low[2] - 0.001], [0.5 * (low[0] + high[0]) + 0.0005, high[1] + 0.001, high[2] + 0.001])
result = {
    "pixels": int((depth > 0).sum()),
    "points": len(points),
    "listed": len(listed.points),
    "frame": cloud.frame,
    "part": len(part.points),
    "intrinsics": [[float(v) for v in row] for row in camera.intrinsics],
    "camera_at": [float(v) for v in camera.camera_pose.position],
    "camera_frame": camera.camera_pose.frame,
}
"""


def test_a_program_can_put_the_whole_frame_of_a_camera_into_the_robots_frame_and_crop_it(tmp_path):
    rig = Rig(tmp_path)

    report = run_program(rig, WHOLE_FRAME)

    assert report.valid and report.program.ok, report.program.error
    told = report.program.result
    assert told["points"] == told["listed"] == told["pixels"] > 0 and told["frame"] == "robot_base"
    assert 0 < told["part"] <= told["points"]
    assert len(told["intrinsics"]) == 3 and all(len(row) == 3 for row in told["intrinsics"]) and told["intrinsics"][0][0] > 0
    assert len(told["camera_at"]) == 3 and told["camera_frame"] == "robot_base"
