"""Agent B, 2026-11-18 (CPU only; read-only on every record): the frozen skill model of a session loaded outside an
episode, for planning analysis on recorded observations (the user's instruction of 2026-11-18, item 7).

The program that ran in an episode is the assembled program of the session followed by one call of the planner on the
declaration (friday_agent.skill_model.compose). Here that call is caught: the functions of the declaration are taken as
they are, and nothing of the episode runs. The public tools are stand-ins: `solve_ik` answers from the recorded answers
of a run (the same pose and seed) and, when a live solver is given, asks the PyRoki service on the CPU for a pose no
record holds; every other tool raises, because a search calls none of them. No simulator, no camera, no model."""
import json
import math
from pathlib import Path

import numpy as np

from friday_agent import skill_model
from friday_agent.isolation import planner as planner_module
from friday_agent.isolation.planner import Bounds, Planner, ToolGate

ROOT = Path.home() / "friday-runs/w0-libero"
TOOLS = ("get_observation", "get_robot_state", "get_task_context", "segment_text", "segment_points", "localize_object", "mask_to_point_cloud",
         "generate_grasps", "select_grasp", "move_to_pose", "move_to_joints", "open_gripper", "close_gripper", "set_gripper", "plan_pose_motion",
         "interpolate_joints", "execute_joint_trajectory", "wait", "sleep")


def arr(o):
    return o["$array"]["data"] if isinstance(o, dict) and "$array" in o else o


class Pose:
    """As much of the public Pose as a search uses: a position, a quaternion (w, x, y, z) and a frame."""

    def __init__(self, position, quaternion_wxyz=(1.0, 0.0, 0.0, 0.0), frame="robot_base"):
        self.position = tuple(float(v) for v in position)
        self.quaternion_wxyz = tuple(float(v) for v in quaternion_wxyz)
        self.frame = frame


class IKAnswer:
    def __init__(self, ok, joints):
        self.ok = bool(ok)
        self.joint_positions = None if joints is None else [float(v) for v in joints]


class Solver:
    """`solve_ik` for a search: recorded answers first (pose and seed to four places), then a live solver when one is given."""

    def __init__(self, runs=(), live=None, budget=None):
        self.recorded = {}
        self.calls = {"recorded": 0, "live": 0, "missing": 0, "refused": 0}
        self.budget = budget  # the planner's bound on solver calls while searching, as the gate of an episode applies it
        self.live = live
        self.template = None
        for run in runs:
            with open(ROOT / "public" / run / "record.jsonl") as f:
                for line in f:
                    if '"pyroki"' not in line:
                        continue
                    r = json.loads(line)
                    if r.get("event") != "provider_call" or r.get("provider") != "pyroki":
                        continue
                    pose, state = r["request"]["args"][0], r["request"]["args"][1]
                    if self.template is None:
                        self.template = state
                    res = r.get("result") or {}
                    self.recorded[self.key(arr(pose["position"]), arr(pose["quaternion_wxyz"]), arr(state["joint_positions"]["primary"]))] = (
                        bool(res.get("ok")), arr(res.get("joint_positions")) if res.get("ok") else None)

    @staticmethod
    def key(position, quat, seed):
        return (tuple(round(float(v), 4) for v in position), tuple(round(float(v), 4) for v in quat), tuple(round(float(v), 4) for v in seed) if seed is not None else None)

    def __call__(self, pose, seed=None, **_):
        if self.budget is not None and self.calls["recorded"] + self.calls["live"] >= self.budget:
            self.calls["refused"] += 1
            raise RuntimeError("ToolRefused: the search has used its solver calls")
        seed_used = seed if seed is not None else self.current
        k = self.key(pose.position, pose.quaternion_wxyz, seed_used)
        if k in self.recorded:
            self.calls["recorded"] += 1
            return IKAnswer(*self.recorded[k])
        if self.live is None:
            self.calls["missing"] += 1
            raise RuntimeError("no recorded answer of the solver for this pose and seed, and no live solver")
        self.calls["live"] += 1
        ok, joints = self.live(pose, seed_used)
        self.recorded[k] = (ok, joints)
        return IKAnswer(ok, joints)

    current = None  # the joints the robot has when a search asks without a seed (the recorded observation's)


def live_pyroki(url="http://127.0.0.1:8116"):
    """A live solver on the CPU service that the episodes use, asked the way the host asks it."""
    from cap_harness.contracts import Pose as RealPose, RobotState
    from cap_harness.providers.pyroki.client import PyRokiProvider

    provider = PyRokiProvider(url)

    def ask(pose, seed):
        state = RobotState(
            embodiment="libero", base_frame="robot_base",
            joint_names={"primary": tuple(f"robot0_joint{i}" for i in range(1, 8))},
            joint_positions={"primary": np.asarray(seed, dtype=np.float64)},
            joint_velocities={"primary": np.zeros(7)},
            end_effector_poses={"primary": RealPose(position=np.asarray(pose.position), quaternion_wxyz=np.asarray(pose.quaternion_wxyz), frame="robot_base")},
            gripper_positions={"primary": 1.0}, timestamp_s=0.0,
        )
        result = provider.solve_ik(RealPose(position=np.asarray(pose.position, dtype=np.float64), quaternion_wxyz=np.asarray(pose.quaternion_wxyz, dtype=np.float64), frame=pose.frame), state, arm="primary")
        return bool(result.ok), ([float(v) for v in result.joint_positions] if result.ok else None)

    return ask


def load(session, solver, ordering="guided", bounds=None):
    """The declaration of a session with its functions, as the planner got it in an episode, and the program's namespace."""
    directory = ROOT / "host_only/dev" / session / "assembled"
    source = (directory / "program.py").read_text(encoding="utf-8")
    model_text = (directory / "skill_model.json").read_text(encoding="utf-8")
    if bounds is None:
        import friday_agent
        from friday_agent.campaign import load_campaign
        campaign = load_campaign(Path(friday_agent.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
        bounds = Bounds.from_mapping(campaign["skill_search"]["bounds"])
    composed = skill_model.compose(source, model_text, ordering=ordering, bounds=bounds)
    caught = {}

    def run_skill_model(model, options):
        caught["model"], caught["options"] = model, options
        return {"offline": True}

    def refuse(name):
        def tool(*args, **kwargs):
            raise RuntimeError(f"`{name}` is not served outside an episode")
        return tool

    space = {name: refuse(name) for name in TOOLS}
    space.update({"solve_ik": solver, "Pose": Pose, "run_skill_model": run_skill_model, "__name__": "offline_program"})
    exec(compile(composed, str(directory / "program.py"), "exec"), space)
    return caught["model"], caught["options"], space


def observations(run):
    """The observation rows, search rows and step rows of a run's planner trace, in order."""
    found = []
    with open(ROOT / "public" / run / "record.jsonl") as f:
        for line in f:
            if '"skill_search"' not in line:
                continue
            r = json.loads(line)
            if r.get("event") == "skill_search":
                found.append(r["planner"])
    return found
