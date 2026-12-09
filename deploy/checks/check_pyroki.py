"""One real inverse-kinematics request to the PyRoki service, through the client an episode uses. CPU.

    deploy/friday check pyroki

The client is ``cap_harness.providers.pyroki.client.PyRokiProvider``, as ``friday_agent.libero_episode.real_providers``
builds it. The target is where the hand is at a known configuration of the arm, the seed is another configuration,
and the answer is checked without the service: the hand is put where the returned joints say by forward kinematics
on the framework's own copy of the arm's chain (``friday_agent.panda_model.CHAIN``) and compared with the target.
Exit status 0 when the service answers and the answer reaches the target.
"""

from __future__ import annotations

import argparse
import math
import sys
import time

import numpy as np
from cap_harness.contracts import Pose, RobotState
from cap_harness.providers.pyroki.client import PANDA_EEF_TO_HAND_OFFSET_M, PyRokiProvider

from friday_agent import panda_model

KNOWN = np.array([0.0, 0.196, 0.0, -2.618, 0.0, 2.942, 0.785])  # the configuration the motion check starts from
SEED = KNOWN + np.array([0.25, -0.20, 0.20, 0.30, -0.25, -0.30, 0.30])
POSITION_TOLERANCE_M, ANGLE_TOLERANCE_DEG = 0.005, 2.0


def rotation(roll: float, pitch: float, yaw: float) -> np.ndarray:
    cr, sr, cp, sp, cy, sy = math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr], [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr], [-sp, cp * sr, cp * cr]])


def about(axis: tuple[float, float, float], angle: float) -> np.ndarray:
    x, y, z = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    c, s, v = math.cos(angle), math.sin(angle), 1.0 - math.cos(angle)
    return np.array([[x * x * v + c, x * y * v - z * s, x * z * v + y * s], [y * x * v + z * s, y * y * v + c, y * z * v - x * s], [z * x * v - y * s, z * y * v + x * s, z * z * v + c]])


def hand(joints: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Where ``panda_hand`` is, in the base frame, at the seven joint positions: its position and its rotation."""
    values = dict(zip(panda_model.ARM_JOINTS, joints, strict=True))
    poses = {"base_link": (np.zeros(3), np.eye(3))}
    for link, parent, joint, kind, xyz, rpy, axis, _limit in panda_model.CHAIN:
        position, turned = poses[parent]
        here = turned @ rotation(*rpy)
        if kind == "revolute":
            here = here @ about(axis, float(values[joint]))
        poses[link] = (position + turned @ np.asarray(xyz, dtype=float), here)
    return poses["panda_hand"]


def quaternion(matrix: np.ndarray) -> np.ndarray:
    w = math.sqrt(max(0.0, 1.0 + matrix[0, 0] + matrix[1, 1] + matrix[2, 2])) / 2.0
    x = math.copysign(math.sqrt(max(0.0, 1.0 + matrix[0, 0] - matrix[1, 1] - matrix[2, 2])) / 2.0, matrix[2, 1] - matrix[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1.0 - matrix[0, 0] + matrix[1, 1] - matrix[2, 2])) / 2.0, matrix[0, 2] - matrix[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1.0 - matrix[0, 0] - matrix[1, 1] + matrix[2, 2])) / 2.0, matrix[1, 0] - matrix[0, 1])
    return np.array([w, x, y, z])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8116")
    options = parser.parse_args()
    provider = PyRokiProvider(base_url=options.url)
    if not provider.health():
        print(f"FAIL the PyRoki service answers at {options.url}")
        return 1
    position, turned = hand(KNOWN)
    wxyz = quaternion(turned)
    # The public pose is that of the end effector, 0.1 m along the hand's axis; the client moves it back to the hand.
    target = Pose(position=position - turned @ PANDA_EEF_TO_HAND_OFFSET_M, quaternion_wxyz=wxyz, frame="robot_base")
    names = tuple(f"robot0_joint{index}" for index in range(1, 8))
    state = RobotState(joint_positions={"primary": SEED}, joint_velocities={"primary": np.zeros(7)}, end_effector_poses={"primary": target},
                       gripper_positions={"primary": 1.0}, base_frame="robot_base", joint_names={"primary": names}, embodiment="libero")
    started = time.time()
    answer = provider.solve_ik(target, state)
    wall = time.time() - started
    if not answer.ok or answer.joint_positions is None:
        print(f"FAIL the service solved the request: {answer.error}")
        return 1
    joints = np.asarray(answer.joint_positions, dtype=float)[:7]
    reached, turned_there = hand(joints)
    miss = float(np.linalg.norm(reached - position))
    angle = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(turned.T @ turned_there) - 1.0) / 2.0))))
    moved = float(np.linalg.norm(joints - SEED))
    print(f"request: hand at {np.round(position, 4).tolist()}, seed {np.round(SEED, 3).tolist()}")
    print(f"answer in {wall:.2f}s: joints {np.round(joints, 4).tolist()}")
    checks = {
        f"the answer puts the hand within {POSITION_TOLERANCE_M * 1000:.0f} mm of the target (forward kinematics: {miss * 1000:.2f} mm)": miss <= POSITION_TOLERANCE_M,
        f"and within {ANGLE_TOLERANCE_DEG:.0f} degrees of its orientation ({angle:.2f} degrees)": angle <= ANGLE_TOLERANCE_DEG,
        f"the answer is not the seed (it moved {moved:.2f} rad in joint space)": moved > 0.05,
    }
    for what, ok in checks.items():
        print("PASS" if ok else "FAIL", what)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
