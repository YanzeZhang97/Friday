"""The public projection: what a program and a monitor are given from one step."""

from __future__ import annotations

import numpy as np
import pytest
from cap_harness.contracts import CameraObservation, Observation, Pose, RobotState
from cap_harness.errors import ErrorCode

from friday_agent.lifecycle import Refusal
from friday_agent.public_feedback import (
    fault_step_result,
    monitor_inputs,
    project_raw_observation,
    public_step_result,
    refused_step_result,
)

CAMERAS = ("agentview", "robot0_eye_in_hand")


def raw_observation(**extra):
    raw = {
        "robot0_joint_pos": np.arange(7, dtype=np.float64),
        "robot0_joint_vel": np.full(7, 0.5),
        "robot0_gripper_qpos": np.array([0.03, -0.03]),
        "robot0_eef_pos": np.array([0.1, 0.2, 0.3]),
        "robot0_eef_quat": np.array([0.0, 0.0, 0.0, 1.0]),
    }
    for camera in CAMERAS:
        raw[f"{camera}_image"] = np.zeros((2, 2, 3), dtype=np.uint8)
        raw[f"{camera}_depth"] = np.full((2, 2, 1), 0.5)
    raw.update(extra)
    return raw


def observation(*, time_s=0.25):
    pose = Pose(position=[0.1, 0.2, 0.3], quaternion_wxyz=[1.0, 0.0, 0.0, 0.0], frame="robot_base")
    cameras = {
        name: CameraObservation(
            rgb=np.full((2, 2, 3), index, dtype=np.uint8),
            depth_m=np.full((2, 2), 1.5),
            intrinsics=np.array([[1.0, 0.0, 1.0], [0.0, 1.0, 1.0], [0.0, 0.0, 1.0]]),
            frame=f"camera/{name}",
            camera_pose=pose,
            timestamp_s=time_s,
        )
        for index, name in enumerate(CAMERAS)
    }
    state = RobotState(
        joint_positions={"primary": np.arange(7, dtype=np.float64)},
        joint_velocities={"primary": np.zeros(7)},
        end_effector_poses={"primary": pose},
        gripper_positions={"primary": 0.75},
        base_frame="robot_base",
        timestamp_s=time_s,
        embodiment="libero",
    )
    return Observation(cameras=cameras, robot_state=state, timestamp_s=time_s)


# ------------------------------------------------------------ raw observation
def test_projection_keeps_the_robot_and_the_declared_cameras_only():
    raw = raw_observation(**{"object-state": np.ones(4), "cabinet_1_pos": np.ones(3)})

    public, withheld = project_raw_observation(raw, camera_names=CAMERAS)

    assert set(public) == set(raw_observation())
    assert withheld == ("cabinet_1_pos", "object-state")
    np.testing.assert_array_equal(public["robot0_joint_pos"], raw["robot0_joint_pos"])


def test_projection_withholds_a_camera_that_was_not_declared():
    raw = raw_observation(birdview_image=np.zeros((2, 2, 3), dtype=np.uint8))

    public, withheld = project_raw_observation(raw, camera_names=CAMERAS)

    assert "birdview_image" not in public
    assert withheld == ("birdview_image",)


def test_projection_hands_out_copies_not_the_simulator_arrays():
    raw = raw_observation()

    public, _ = project_raw_observation(raw, camera_names=CAMERAS)
    public["robot0_joint_pos"][0] = 99.0

    assert raw["robot0_joint_pos"][0] == 0.0


def test_projection_refuses_what_is_not_an_observation_mapping():
    with pytest.raises(ValueError, match="observation mapping"):
        project_raw_observation([1, 2, 3], camera_names=CAMERAS)


# -------------------------------------------------------------- monitor input
def test_monitor_inputs_carry_the_measurement_time_of_the_observation():
    inputs = monitor_inputs(observation(time_s=0.25), velocity_measured=True, commanded_gripper=None)

    assert inputs["robot.joint_positions"].value == (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
    assert inputs["robot.gripper_position"].value == 0.75
    assert {item.time_s for item in inputs.values()} == {0.25}
    assert all(item.valid for item in inputs.values())


def test_a_zero_filled_joint_velocity_is_marked_as_not_measured():
    inputs = monitor_inputs(observation(), velocity_measured=False, commanded_gripper=None)

    velocity = inputs["robot.joint_velocities"]
    assert velocity.valid is False
    assert velocity.source == "zero_filled"
    assert inputs["robot.joint_positions"].valid is True


def test_the_end_effector_pose_is_plain_data_in_the_base_frame():
    inputs = monitor_inputs(observation(), velocity_measured=True, commanded_gripper=None)

    assert inputs["robot.end_effector_pose"].value == {
        "position": (0.1, 0.2, 0.3),
        "quaternion_wxyz": (1.0, 0.0, 0.0, 0.0),
        "frame": "robot_base",
    }


def test_an_observation_without_a_measurement_time_gives_no_evidence():
    inputs = monitor_inputs(observation(time_s=None), velocity_measured=True, commanded_gripper=0.0)

    assert inputs
    assert not any(item.valid for item in inputs.values())
    assert {item.source for item in inputs.values()} == {"untimed"}


def test_monitor_inputs_name_each_camera_stream():
    inputs = monitor_inputs(observation(), velocity_measured=True, commanded_gripper=None)

    assert inputs["camera.robot0_eye_in_hand.rgb"].value.shape == (2, 2, 3)
    assert inputs["camera.agentview.depth_m"].value.shape == (2, 2)


def test_monitor_inputs_carry_the_calibration_of_each_camera():
    """What turns a pixel and its depth into a point in the robot's frame."""
    inputs = monitor_inputs(observation(time_s=0.25), velocity_measured=True, commanded_gripper=None)

    for camera in CAMERAS:
        intrinsics = inputs[f"camera.{camera}.intrinsics"]
        pose = inputs[f"camera.{camera}.pose"]
        assert intrinsics.value.shape == (3, 3) and intrinsics.time_s == 0.25 and intrinsics.valid
        assert set(pose.value) == {"position", "quaternion_wxyz", "frame"} and pose.value["frame"] == "robot_base"
        assert len(pose.value["position"]) == 3 and len(pose.value["quaternion_wxyz"]) == 4 and pose.time_s == 0.25


def test_the_commanded_gripper_is_an_input_only_once_a_command_was_sent():
    without = monitor_inputs(observation(), velocity_measured=True, commanded_gripper=None)
    with_command = monitor_inputs(observation(), velocity_measured=True, commanded_gripper=0.0)

    assert "robot.commanded_gripper_position" not in without
    assert with_command["robot.commanded_gripper_position"].value == 0.0
    assert with_command["robot.commanded_gripper_position"].source == "commanded"


# ---------------------------------------------------------------- step result
def test_a_public_step_carries_no_flag_no_reward_and_two_diagnostics():
    result = public_step_result(observation(), control_period_s=0.05, step_index=7)

    assert result.ok is True
    assert (result.terminated, result.truncated, result.reward) == (False, False, None)
    assert dict(result.diagnostics) == {"control_period_s": 0.05, "step_index": 7}


def test_a_step_refused_after_the_end_of_the_episode_is_truncated_never_terminated():
    result = refused_step_result(Refusal("terminated", "step_budget"))

    assert (result.ok, result.terminated, result.truncated) == (False, False, True)
    assert result.observation is None
    assert result.error.code is ErrorCode.TRUNCATED
    assert result.error.recoverable is False
    assert dict(result.error.details) == {"reason": "step_budget"}


def test_a_step_refused_by_a_cancelled_action_says_who_asked_and_stays_recoverable():
    details = {"request": "recover", "monitor": "joint_progress", "event": "stalled", "recovery": "retreat"}

    result = refused_step_result(Refusal("cancelled", "monitor:recover"), details=details)

    assert (result.ok, result.terminated, result.truncated) == (False, False, False)
    assert result.error.code is ErrorCode.CANCELLED
    assert result.error.recoverable is True
    assert dict(result.error.details) == {"reason": "monitor:recover", **details}


def test_the_refusal_details_survive_the_upstream_public_view():
    details = {"request": "cancel", "monitor": "m", "event": "e", "recovery": "r", "step_index": 3}
    result = refused_step_result(Refusal("cancelled", "monitor:cancel"), details=details)

    assert dict(result.public_view().error.details) == dict(result.error.details)


def test_a_fault_names_its_kind_and_the_exception_type_and_nothing_else():
    result = fault_step_result("native_step_failed", exception_type="ValueError")

    assert result.ok is False
    assert result.error.code is ErrorCode.ADAPTER_FAILED
    assert result.error.message == "the native control step failed"
    assert result.error.recoverable is False
    assert dict(result.error.details) == {"fault": "native_step_failed", "exception_type": "ValueError"}


def test_an_unknown_fault_kind_is_a_programming_error():
    with pytest.raises(ValueError):
        fault_step_result("something_else", exception_type="ValueError")


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("host_record_failed", "a host-side record of the episode could not be written"),
        ("public_record_failed", "the public record of the episode could not be written"),
    ],
)
def test_a_record_that_could_not_be_written_is_a_fault_with_a_fixed_message(kind, message):
    result = fault_step_result(kind, exception_type="OSError")

    assert result.ok is False
    assert result.error.code is ErrorCode.ADAPTER_FAILED
    assert result.error.message == message
    assert result.error.recoverable is False
    assert dict(result.error.details) == {"fault": kind, "exception_type": "OSError"}
