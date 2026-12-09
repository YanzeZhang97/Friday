"""Motion-planning and collision-check requests to Friday's motion service, through the client an episode uses. CPU on this side.

    deploy/friday check motion

The client is ``friday_agent.motion.MotionProvider``, as ``friday_agent.libero_episode.real_motion`` builds it.
The scene is made up: a table of points and a bottle in the hand. The requests and what is required of the
answers are those of the operator's check of the service at UIC (``motion_doctor.py``, Agent A, 2026-11-20, which
ran before the batches of round 40), with two requests added for the path that plans nothing
(``/friday/check``): a path the service planned is put to the check, and the path it planned for the bare hand is
put to the check with the bottle in the hand. The service has to answer both; that the first is free and the second
refused is what is expected, and is reported as a note (these two requests are new with this deployment).

The first request builds the planner and compiles its kernels when they are not cached yet: on a new machine
that takes minutes. Exit status 0 when every check holds.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request

import numpy as np
from cap_harness.contracts import PlanningScene, PointCloud, Pose, RobotPlanningContext, RobotState

from friday_agent import motion

JOINTS = np.array([0.0, 0.196, 0.0, -2.618, 0.0, 2.942, 0.785])
NAMES = tuple(f"robot0_joint{index}" for index in range(1, 8))
HAND = np.array([0.4451, 0.0, 0.195])  # where the hand is at JOINTS by the planner's own model (its self-test prints it)
QUAT = np.array([0.0, 0.998, 0.0002, 0.064])
QUAT = QUAT / np.linalg.norm(QUAT)
EEF = HAND + np.array([0.0, 0.0, -0.1])  # the end effector of the public state is 0.1 m further along the hand's axis (pointing down here)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8118")
    parser.add_argument("--first-timeout-s", type=float, default=900.0, help="how long the first request may take (the planner is built and its kernels compiled)")
    options = parser.parse_args()
    try:
        about = json.loads(urllib.request.urlopen(options.url + "/friday/about", timeout=10).read())
    except OSError as error:
        print(f"FAIL the motion service answers at {options.url}: {error}")
        return 1
    print("about", about)
    state = RobotState(base_frame="robot_base", joint_positions={"primary": JOINTS}, joint_velocities={"primary": np.zeros(7)}, joint_names={"primary": NAMES},
                       end_effector_poses={"primary": Pose(position=EEF, quaternion_wxyz=QUAT, frame="robot_base")}, gripper_positions={"primary": 1.0}, embodiment="libero")
    context = RobotPlanningContext(embodiment="libero", model="panda", joint_names={"primary": NAMES}, base_transforms={"primary": np.eye(4)}, end_effector_links={"primary": "panda_hand"})
    gx, gy = np.meshgrid(np.arange(0.15, 1.0, 0.01), np.arange(-0.6, 0.6, 0.01))
    table_z = float(EEF[2]) - 0.20
    table = np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, table_z)], axis=1)
    scene = PlanningScene(point_cloud=PointCloud(points=table, frame="robot_base"))
    goal = Pose(position=EEF + np.array([0.10, 0.25, -0.01]), quaternion_wxyz=QUAT, frame="robot_base")  # the carried bottle ends 6 cm above the table
    low = Pose(position=np.array([EEF[0] + 0.10, EEF[1] + 0.25, table_z + 0.05]), quaternion_wxyz=QUAT, frame="robot_base")
    bottle = {"shape": "cylinder", "bottom": [float(EEF[0]), float(EEF[1]), float(EEF[2]) - 0.13], "top": [float(EEF[0]), float(EEF[1]), float(EEF[2]) + 0.03], "radius": 0.035}
    paths: dict[str, np.ndarray] = {}

    def ask(provider, label, target, **extension):
        started = time.time()
        with provider.extended(**extension):
            result = provider.plan_to_pose(state, target, scene=scene, context=context)
        told = dict(result.diagnostics["motion"])
        told.pop("carried_spheres", None)
        if result.ok and result.trajectory is not None:
            paths[label] = np.asarray(result.trajectory.joint_positions, dtype=float)
        print(f"{label:52} {time.time() - started:7.2f}s", told)
        return told

    def checked(provider, label, points, **extension):
        started = time.time()
        with provider.extended(**extension):
            told = dict(provider.check_path(state, points, scene=scene, context=context))
        for key in ("carried_spheres", "hand_positions"):
            told.pop(key, None)
        print(f"{label:52} {time.time() - started:7.2f}s", {key: value for key, value in told.items() if not isinstance(value, (list, dict)) or len(str(value)) < 200})
        return told

    first_provider = motion.MotionProvider(options.url, timeout_s=(2.0, options.first_timeout_s))
    provider = motion.MotionProvider(options.url, timeout_s=(2.0, 90.0))
    ask(first_provider, "warm-up (the first request builds the planner)", goal)
    free = ask(provider, "a free path", goal)
    held = ask(provider, "the same with the orientation held", goal, hold_orientation=True)
    carried = ask(provider, "with a bottle in the hand", goal, carried=[bottle], hold_orientation=True)
    refused = ask(provider, "a goal 5 cm above the table with the bottle", low, carried=[bottle], hold_orientation=True)
    bare = ask(provider, "the same goal with nothing in the hand", low)
    twice = [ask(provider, "the same request again", goal, carried=[bottle], hold_orientation=True) for _ in range(2)]
    checks = {
        "the service is Friday's and names 4 slots": about.get("service") == "friday_agent.motion_service" and about.get("attached_spheres") == motion.CARRIED_SLOTS,
        "a free path is validated": free["status"] == "validated",
        "a held path stays within 1 degree": held["status"] == "validated" and held["max_orientation_deviation_deg"] < 1.0,
        "a path with a carried bottle is validated": carried["status"] == "validated",
        "a goal that puts the carried bottle into the table is refused, with a kind": refused["status"] == "refused" and isinstance(refused.get("kind"), str),
        "the same goal is reached by the bare hand": bare["status"] == "validated",
        "the same request gets the same answer": twice[0]["status"] == twice[1]["status"] == carried["status"] and twice[0].get("waypoints") == twice[1].get("waypoints") == carried.get("waypoints"),
    }
    # The two requests of the path that plans nothing were written for this deployment and had not been put to a running
    # service when it was handed over (UIC's acceptance was on the CPU). The service has to answer them; what it answers is
    # printed with what is expected, and does not decide the exit status until it has been seen once.
    noted: dict[str, bool] = {}
    if "a free path" in paths and "the same goal with nothing in the hand" in paths:
        path_free = checked(provider, "check: the free path the service planned", paths["a free path"])
        path_hit = checked(provider, "check: the bare hand's low path, with the bottle", paths["the same goal with nothing in the hand"], carried=[bottle])
        checks["the check of a proposed path is answered (validated, or refused with a kind)"] = all(told.get("status") in ("validated", "refused") for told in (path_free, path_hit))
        noted["expected: the check validates a path the service planned"] = path_free.get("status") == "validated"
        noted["expected: the check refuses the bare hand's low path when the bottle is in the hand"] = path_hit.get("status") == "refused" and isinstance(path_hit.get("kind"), str)
    else:
        checks["the check of a proposed path was asked (two planned paths were returned to put to it)"] = False
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    for name, ok in noted.items():
        print("NOTE", name + (": so" if ok else ": NOT so (first use of these two requests; compare with the service's log before taking it for a fault)"))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
