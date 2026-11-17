"""Public feedback projection.

One native control step returns four things: an observation dictionary, a
reward, a ``done`` flag and an info mapping. Only a fixed part of the
observation dictionary is public: the robot's own joint, gripper and
end-effector readings and the images of the declared cameras. Object states,
the reward, the success-derived ``done`` and the info mapping stay with the
host.

The projection is a whitelist. A key that is not listed here is withheld, so a
key added by a later simulator version is withheld until someone decides
otherwise.

The step results built here are the only ones a program can receive from a
gated step. They never carry ``terminated``: upstream that flag means that the
task succeeded, and the end of an episode is reported as ``truncated`` with
the public reason.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np
from cap_harness.contracts import ExecutionResult, Observation, StepResult
from cap_harness.errors import ApiError, ErrorCode

from friday_agent.lifecycle import Refusal
from friday_agent.monitoring import PublicInput

PRIMARY_ARM = "primary"
JOINT_VELOCITY_KEY = "robot0_joint_vel"
ROBOT_KEYS = (
    "robot0_joint_pos",
    JOINT_VELOCITY_KEY,
    "robot0_gripper_qpos",
    "robot0_eef_pos",
    "robot0_eef_quat",
)

_FAULT_MESSAGES = {
    "native_step_failed": "the native control step failed",
    "malformed_native_result": "the native control step returned a malformed result",
    "observation_normalisation_failed": "the observation of the native control step could not be used",
    "host_record_failed": "a host-side record of the episode could not be written",
    "public_record_failed": "the public record of the episode could not be written",
}
_ENDED_MESSAGE = "the episode has ended; no further control step is sent"
_CANCELLED_MESSAGE = "the action in flight was cancelled; its remaining commands are not sent"


def public_observation_keys(camera_names: Iterable[str]) -> frozenset[str]:
    """Keys of the native observation dictionary that are public."""
    keys = set(ROBOT_KEYS)
    for camera in camera_names:
        keys.add(f"{camera}_image")
        keys.add(f"{camera}_depth")
    return frozenset(keys)


def project_raw_observation(
    raw: Any, *, camera_names: Iterable[str]
) -> tuple[dict[str, np.ndarray], tuple[str, ...]]:
    """Copy the public part of a native observation; name what was withheld."""
    if not isinstance(raw, Mapping):
        raise ValueError("the native step did not return an observation mapping")
    allowed = public_observation_keys(camera_names)
    public = {key: np.array(raw[key], copy=True) for key in raw if key in allowed}
    withheld = tuple(sorted(str(key) for key in raw if key not in allowed))
    return public, withheld


def _floats(values: Any) -> tuple[float, ...]:
    return tuple(float(item) for item in values)


def _timed(value: Any, time_s: float | None, *, valid: bool = True, source: str = "measured") -> PublicInput:
    if time_s is None:
        # Without a measurement time neither freshness nor repetition can be judged.
        return PublicInput(value, math.nan, valid=False, source="untimed")
    return PublicInput(value, float(time_s), valid=valid, source=source)


def monitor_inputs(
    observation: Observation, *, velocity_measured: bool, commanded_gripper: float | None
) -> dict[str, PublicInput]:
    """Name the public quantities of one observation for the monitors.

    ``velocity_measured=False`` says that the native observation had no joint
    velocity and the adapter filled zeros: the value is passed on, marked as
    not usable as evidence.
    """
    state = observation.robot_state
    pose = state.end_effector_poses[PRIMARY_ARM]
    inputs = {
        "robot.joint_positions": _timed(_floats(state.joint_positions[PRIMARY_ARM]), state.timestamp_s),
        "robot.joint_velocities": _timed(
            _floats(state.joint_velocities[PRIMARY_ARM]),
            state.timestamp_s,
            valid=velocity_measured,
            source="measured" if velocity_measured else "zero_filled",
        ),
        "robot.gripper_position": _timed(float(state.gripper_positions[PRIMARY_ARM]), state.timestamp_s),
        "robot.end_effector_pose": _timed(
            {
                "position": _floats(pose.position),
                "quaternion_wxyz": _floats(pose.quaternion_wxyz),
                "frame": pose.frame,
            },
            state.timestamp_s,
        ),
    }
    if commanded_gripper is not None:
        inputs["robot.commanded_gripper_position"] = _timed(
            float(commanded_gripper), observation.timestamp_s, source="commanded"
        )
    for name, camera in observation.cameras.items():
        inputs[f"camera.{name}.rgb"] = _timed(camera.rgb, camera.timestamp_s)
        inputs[f"camera.{name}.depth_m"] = _timed(camera.depth_m, camera.timestamp_s)
        # What turns a pixel and its depth into a point of the robot's frame.
        inputs[f"camera.{name}.intrinsics"] = _timed(camera.intrinsics, camera.timestamp_s)
        inputs[f"camera.{name}.pose"] = _timed(
            {
                "position": _floats(camera.camera_pose.position),
                "quaternion_wxyz": _floats(camera.camera_pose.quaternion_wxyz),
                "frame": camera.camera_pose.frame,
            },
            camera.timestamp_s,
        )
    return inputs


def public_step_result(
    observation: Observation,
    *,
    control_period_s: float,
    step_index: int,
    monitor_request: Mapping[str, object] | None = None,
) -> StepResult:
    """A step that was sent: the new observation, no flag, no reward.

    ``monitor_request`` says what a public monitor asked for on this step, what
    became of it and what the monitor said it saw when it asked; it is the
    monitor's own judgement, not the simulator's.
    """
    diagnostics: dict[str, object] = {"control_period_s": control_period_s, "step_index": step_index}
    if monitor_request is not None:
        diagnostics["monitor_request"] = dict(monitor_request)
    return StepResult(ok=True, observation=observation, diagnostics=diagnostics)


def _refusal_error(refusal: Refusal, details: Mapping[str, object] | None) -> ApiError:
    public_details = {"reason": refusal.reason, **(details or {})}
    if refusal.kind == "terminated":
        return ApiError(ErrorCode.TRUNCATED, _ENDED_MESSAGE, recoverable=False, details=public_details)
    if refusal.kind == "cancelled":
        return ApiError(ErrorCode.CANCELLED, _CANCELLED_MESSAGE, recoverable=True, details=public_details)
    raise ValueError(f"unknown refusal kind: {refusal.kind!r}")


def refused_step_result(refusal: Refusal, *, details: Mapping[str, object] | None = None) -> StepResult:
    """A step that was not sent, because the action was cancelled or the episode ended."""
    return StepResult(
        ok=False, truncated=refusal.kind == "terminated", error=_refusal_error(refusal, details)
    )


def refused_execution_result(
    refusal: Refusal,
    *,
    steps_executed: int = 0,
    final_observation: Observation | None = None,
    final_errors: Mapping[str, float] | None = None,
    diagnostics: Mapping[str, object] | None = None,
    details: Mapping[str, object] | None = None,
) -> ExecutionResult:
    """The result of a tool call that was cancelled, or during or after which the episode ended.

    The end of the episode is ``truncated``, never ``terminated``, whatever ended it.
    """
    return ExecutionResult(
        ok=False,
        steps_executed=steps_executed,
        final_observation=final_observation,
        truncated=refusal.kind == "terminated",
        error=_refusal_error(refusal, details),
        final_errors=final_errors or {},
        diagnostics=diagnostics or {},
    )


def fault_step_result(kind: str, *, exception_type: str) -> StepResult:
    """A step that failed inside the simulator or whose record could not be written.

    The message is fixed and only the exception type is passed on: the text of
    a native exception can name objects and states of the scene, and the text
    of a failed record can name host paths and what the host stores.
    """
    if kind not in _FAULT_MESSAGES:
        raise ValueError(f"unknown fault kind: {kind!r}")
    return StepResult(
        ok=False,
        error=ApiError(
            ErrorCode.ADAPTER_FAILED,
            _FAULT_MESSAGES[kind],
            recoverable=False,
            details={"fault": kind, "exception_type": exception_type},
        ),
    )
