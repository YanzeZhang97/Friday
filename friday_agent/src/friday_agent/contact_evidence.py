"""What an episode's saved simulator states show when they are replayed on the CPU: poses, contacts, supporters. Host-only.

Framework 0.60.0 (the user's instruction of 2026-12-20: "Use physically grounded evidence wherever possible. Consider
object poses, relative motion, rotational stability, gripper state, support relationships and contact information. If
necessary, investigate reconstructing contact relationships from saved simulator states on the CPU."). The evidence
evaluation version 9 reads (:mod:`friday_agent.handling_contact`). ``docs/research/quality-evaluation-0.60.0.md`` is
the specification; its sections 3 and 4 are what this module does.

The host's record of an episode keeps the simulator's state at every native step (``sim_state``). Versions 1 to 8
read poses from the withheld observation and inferred the rest from how a thing moves near the hand and from one
finger joint of the public record. Here every state is put back into the scene (the benchmark's own environment of
the task, built on the CPU after the same seeded reset, without a renderer) and the simulator is asked what touches
what. Nothing is simulated for that: a state is set and the kinematics and the collisions are computed.

One thing is simulated, after the last state (:func:`continuation`): the scene with the robot taken away, for the
time the registered references name, so that "leave it stably supported" and "maintain" are observed and not guessed
from the last ten steps.

The evidence is a plain mapping of arrays (:func:`extract`), which :func:`save` writes as one compressed archive and
:func:`load` reads back, so an episode is replayed once and can be scored again without the simulator. Everything
that names the simulator is imported inside the functions that need it: the module loads where there is none, and
the scorer never needs one.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

SCHEMA = 1
EVIDENCE_FILE = "contact_evidence.v1.npz"
ARENA = "arena"
ROBOT = "robot"
FINGERS = ("robot:finger_1", "robot:finger_2")
ROBOT_PARTS = (*FINGERS, "robot:other")
UP = np.array([0.0, 0.0, 1.0])
# Reconstruction checks (the specification, section 3 and section 9).
SETTLE_ACTION = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0)  # what the episode's adapter sends while the scene settles: no movement, the fingers open
GOAL_AGREEMENT_MIN = 0.99
START_AGREEMENT_M = 0.002
_THING_SERIES = ("com", "pos", "rot", "com_s", "pos_s", "rot_s", "grasped", "squeeze", "touched", "airborne", "supporter")
_CONTINUED_SERIES = ("com", "pos", "rot", "com_s", "pos_s", "rot_s", "supporter")


class NotReconstructable(Exception):
    """The record cannot be put back into a scene at all (no states, no scene, a state of another length)."""


# ------------------------------------------------------------------------------- the scene
def build_scene(bddl_path: Path | str, seed: int) -> Any:
    """The benchmark's own environment of a task on the CPU, after the seeded reset the episode's adapter makes.

    No renderer and no camera. The seed places the things and, in the model itself, the fixtures: a state of the
    record is only the state of this scene after the same seed.
    """
    try:
        from libero.envs.env_wrapper import ControlEnv
    except ImportError:
        from libero.libero.envs.env_wrapper import ControlEnv
    env = ControlEnv(bddl_file_name=str(bddl_path), has_renderer=False, has_offscreen_renderer=False, use_camera_obs=False, horizon=10**7)
    env.seed(int(seed))
    env.reset()
    return env


class Scene:
    """What of a built environment the replay reads: who each body belongs to, the fingers, the things' boxes."""

    def __init__(self, env: Any) -> None:
        import mujoco

        self.mujoco = mujoco
        self.env = env
        self.inner = env.env
        self.sim = self.inner.sim
        self.m = getattr(self.sim.model, "_model", self.sim.model)
        self.d = getattr(self.sim.data, "_data", self.sim.data)
        m = self.m
        robot = self.inner.robots[0]
        prefixes = tuple(prefix for prefix in (robot.robot_model.naming_prefix, robot.gripper.naming_prefix, getattr(getattr(robot.robot_model, "mount", None), "naming_prefix", None)) if prefix)
        self.things = {name: int(self.inner.obj_body_id[name]) for name in self.inner.objects_dict}
        fixtures = {name: int(self.sim.model.body_name2id(fixture.root_body)) for name, fixture in self.inner.fixtures_dict.items()}
        roots = {**{body: name for name, body in self.things.items()}, **{body: name for name, body in fixtures.items()}}
        self.fixtures = sorted(fixtures)
        finger_bodies = [int(m.jnt_bodyid[self.sim.model.joint_name2id(joint)]) for joint in robot.gripper.joints]
        if len(finger_bodies) != 2:
            raise NotReconstructable(f"the gripper has {len(finger_bodies)} finger joints: a grasp is read from two")
        self.finger_joints = [int(self.sim.model.joint_name2id(joint)) for joint in robot.gripper.joints]
        self.aperture_range = float(sum(abs(float(m.jnt_range[joint][1]) - float(m.jnt_range[joint][0])) for joint in self.finger_joints))
        self.hand_body = int(m.body_parentid[finger_bodies[0]])
        owner: list[str] = []
        for body in range(m.nbody):
            found, x = None, body
            while x != 0:
                if x in roots:
                    found = roots[x]
                    break
                if x in finger_bodies:
                    found = FINGERS[finger_bodies.index(x)]
                    break
                x = int(m.body_parentid[x])
            if found is None:
                top = body
                while top != 0 and int(m.body_parentid[top]) != 0:
                    top = int(m.body_parentid[top])
                label = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, top) or ""
                found = "robot:other" if top != 0 and label.startswith(prefixes) else ARENA
            owner.append(found)
        self.owner_of_body = owner
        self.entities = sorted({*owner})
        self.index_of = {name: index for index, name in enumerate(self.entities)}
        body_entity = np.array([self.index_of[name] for name in owner], dtype=np.int64)
        self.geom_body = np.array(m.geom_bodyid, dtype=np.int64)
        self.geom_entity = body_entity[self.geom_body]
        self.robot_entities = np.array([self.index_of[name] for name in ROBOT_PARTS if name in self.index_of], dtype=np.int64)
        self.finger_entities = [self.index_of[name] for name in FINGERS]
        self.is_robot_entity = np.zeros(len(self.entities), dtype=bool)
        self.is_robot_entity[self.robot_entities] = True
        self.robot_geoms = np.flatnonzero(self.is_robot_entity[self.geom_entity])
        robot_bodies = {body for body in range(m.nbody) if owner[body] in ROBOT_PARTS}
        self.robot_qpos = np.array([int(m.jnt_qposadr[joint]) for joint in range(m.njnt) if int(m.jnt_bodyid[joint]) in robot_bodies and int(m.jnt_type[joint]) in (2, 3)], dtype=np.int64)
        self.robot_dofs = np.array([int(m.jnt_dofadr[joint]) for joint in range(m.njnt) if int(m.jnt_bodyid[joint]) in robot_bodies and int(m.jnt_type[joint]) in (2, 3)], dtype=np.int64)
        self.substeps = int(round(float(self.inner.control_timestep) / float(self.inner.model_timestep)))
        self.control_dt = float(self.inner.control_timestep)
        self.state_length = 1 + int(m.nq) + int(m.nv)
        self.corners = {name: self._corners(body) for name, body in self.things.items()}
        self.mass = {name: float(m.body_subtreemass[body]) for name, body in self.things.items()}

    # -- the scene's own facts
    def fingerprint(self) -> str:
        """A digest of where the model has its bodies, geometries and sites: the seed is in it, the state is not."""
        digest = hashlib.sha256()
        for name in ("body_pos", "body_quat", "geom_pos", "geom_quat", "geom_size", "site_pos", "site_quat", "site_size", "body_mass", "geom_friction", "jnt_range"):
            digest.update(np.ascontiguousarray(getattr(self.m, name)).tobytes())
        return digest.hexdigest()

    def _subtree_geoms(self, body: int) -> list[int]:
        m, found = self.m, []
        for geom in range(m.ngeom):
            x = int(m.geom_bodyid[geom])
            while x != 0 and x != body:
                x = int(m.body_parentid[x])
            if x == body:
                found.append(geom)
        solid = [geom for geom in found if m.geom_contype[geom] or m.geom_conaffinity[geom]]
        return solid or found

    def _corners(self, body: int) -> np.ndarray:
        """The eight corners, in the thing's own frame, of the box that holds every solid part of it."""
        m, d = self.m, self.d
        rotation, origin = np.array(d.xmat[body]).reshape(3, 3), np.array(d.xpos[body])
        low, high = np.full(3, np.inf), np.full(3, -np.inf)
        for geom in self._subtree_geoms(body):
            centre, half = np.array(m.geom_aabb[geom][:3]), np.array(m.geom_aabb[geom][3:])
            turn, at = np.array(d.geom_xmat[geom]).reshape(3, 3), np.array(d.geom_xpos[geom])
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    for sz in (-1.0, 1.0):
                        corner = rotation.T @ (at + turn @ (centre + half * np.array([sx, sy, sz])) - origin)
                        low, high = np.minimum(low, corner), np.maximum(high, corner)
        return np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])], dtype=np.float64)

    def destination_of(self, argument: str) -> str:
        """The entity the second argument of an ``on`` or ``in`` of the goal is or belongs to."""
        if argument in self.things or argument in self.fixtures:
            return argument
        site = self.inner.object_sites_dict.get(argument)
        parent = getattr(site, "parent_name", None)
        return parent if parent in self.things or parent in self.fixtures else ARENA

    def placements(self) -> list[dict[str, str]]:
        """Every ``on`` or ``in`` of the benchmark's goal whose first argument is a movable thing: the thing and its destination."""
        found = []
        for item in self.inner.parsed_problem["goal_state"]:
            if item[0] in ("on", "in") and len(item) == 3 and item[1] in self.things:
                found.append({"thing": item[1], "relation": item[0], "onto": item[2], "destination": self.destination_of(item[2])})
        return found

    # -- one state
    def set(self, state: np.ndarray) -> None:
        self.sim.set_state_from_flattened(np.asarray(state, dtype=np.float64))
        self.sim.forward()

    def goal(self) -> bool:
        return bool(self.inner._check_success())

    def goal_as_judged(self, state: np.ndarray) -> bool:
        """The benchmark's goal as it judged the control step that left this state.

        The benchmark takes its reward after the last simulation substep of a control step without computing the
        places again, so it judged the step by the places (and the contacts) of the positions one substep before
        the state the record keeps, and by the joints as they are after it. Found by the work on framework 0.59.5
        (``goal_parts.BenchmarkWorld.show``), which this follows: the recorded positions are taken one substep back
        by the recorded velocities with the integrator's own function, the places are computed, and the positions
        are set to the recorded ones. The scene is left in that condition: :meth:`set` puts a state back whole.
        """
        m, d = self.m, self.d
        state = np.asarray(state, dtype=np.float64)
        positions, velocities = state[1 : 1 + int(m.nq)], state[1 + int(m.nq) : 1 + int(m.nq) + int(m.nv)]
        earlier = np.array(positions)
        self.mujoco.mj_integratePos(m, earlier, np.array(velocities), -float(m.opt.timestep))
        before = state.copy()
        before[1 : 1 + int(m.nq)] = earlier
        self.sim.set_state_from_flattened(before)
        self.sim.forward()
        d.qpos[:] = positions
        return bool(self.inner._check_success())

    def aperture(self) -> float:
        m, d = self.m, self.d
        return float(sum(abs(float(d.qpos[int(m.jnt_qposadr[joint])])) for joint in self.finger_joints) / self.aperture_range)

    def contacts(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The contacts of the state: the two geometries of each, and the normal from the first to the second."""
        d = self.d
        count = int(d.ncon)
        if count == 0:
            return np.zeros((0, 2), dtype=np.int64), np.zeros((0, 3)), np.zeros(0, dtype=np.int64)
        contact = d.contact
        geoms = np.array(contact.geom[:count], dtype=np.int64)
        normals = np.array(contact.frame[:count], dtype=np.float64)[:, :3]
        kept = np.flatnonzero(np.array(contact.exclude[:count]) == 0)
        return geoms[kept], normals[kept], kept

    def read(self) -> dict[str, Any]:
        """What one state shows of every thing: pose, who touches it, what holds it up."""
        d = self.d
        geoms, normals, _ = self.contacts()
        first, second = (self.geom_entity[geoms[:, 0]], self.geom_entity[geoms[:, 1]]) if len(geoms) else (np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64))
        told: dict[str, Any] = {}
        for name, body in self.things.items():
            me = self.index_of[name]
            as_first, as_second = first == me, second == me
            other = np.concatenate([second[as_first & ~as_second], first[as_second & ~as_first]])
            # The normal as it pushes this thing: from the other geometry into it.
            push = np.concatenate([-normals[as_first & ~as_second], normals[as_second & ~as_first]]) if len(geoms) else np.zeros((0, 3))
            other_body = np.concatenate([self.geom_body[geoms[as_first & ~as_second, 1]], self.geom_body[geoms[as_second & ~as_first, 0]]]) if len(geoms) else np.zeros(0, dtype=np.int64)
            touching = sorted({int(value) for value in other})
            robot = self.is_robot_entity[other] if len(other) else np.zeros(0, dtype=bool)
            weights: dict[int, float] = {}
            for index in np.flatnonzero(~robot):
                lift = float(push[index][2])
                if lift > 0.0:
                    weights[int(other_body[index])] = weights.get(int(other_body[index]), 0.0) + lift
            supporter = min((body_id for body_id, weight in weights.items() if weight == max(weights.values())), default=-1) if weights else -1
            # Squeezed between the fingers: both finger groups touch it, and the two push against each other.
            pushes = [push[other == finger].sum(axis=0) for finger in self.finger_entities] if len(other) else []
            squeeze = float("nan")
            if len(pushes) == 2 and all(float(np.linalg.norm(value)) > 0.0 for value in pushes):
                squeeze = float(pushes[0] @ pushes[1] / (np.linalg.norm(pushes[0]) * np.linalg.norm(pushes[1])))
            told[name] = {
                "com": np.array(d.subtree_com[body], dtype=np.float64),
                "pos": np.array(d.xpos[body], dtype=np.float64),
                "rot": np.array(d.xmat[body], dtype=np.float64).reshape(3, 3),
                "grasped": bool(squeeze < 0.0),
                "squeeze": squeeze,
                "touched": bool(robot.any()),
                "airborne": len(touching) == 0,
                "supporter": int(supporter),
                "touching": [self.entities[index] for index in touching],
            }
        return told

    def body_poses(self) -> tuple[np.ndarray, np.ndarray]:
        return np.array(self.d.xpos, dtype=np.float64), np.array(self.d.xmat, dtype=np.float64).reshape(-1, 3, 3)

    def shares(self) -> dict[str, dict[str, float]]:
        """For each thing, the upward force each entity's contacts give it, in newtons (the state must be one the robot acts on nothing in)."""
        mujoco, m, d = self.mujoco, self.m, self.d
        geoms, _, kept = self.contacts()
        found: dict[str, dict[str, float]] = {name: {} for name in self.things}
        force = np.zeros(6)
        frames = np.array(d.contact.frame[: int(d.ncon)], dtype=np.float64).reshape(-1, 3, 3) if int(d.ncon) else np.zeros((0, 3, 3))
        for row, index in enumerate(kept):
            a, b = self.geom_entity[geoms[row, 0]], self.geom_entity[geoms[row, 1]]
            if a == b:
                continue
            mujoco.mj_contactForce(m, d, int(index), force)
            lift = float((frames[index].T @ force[:3])[2])  # on the second geometry; the first is given its opposite
            for me, other, upward in ((a, b, -lift), (b, a, lift)):
                name = self.entities[me]
                if name in found:
                    found[name][self.entities[other]] = found[name].get(self.entities[other], 0.0) + upward
        return found


# ------------------------------------------------------------------------------- the record
def states_on_record(host_directory: Path | str) -> dict[str, Any]:
    """The states, the goal and the scene's name as the host's record of one episode keeps them."""
    from friday_agent.host_record import HOST_RECORD
    from friday_agent.rows import read_rows, restore

    directory = Path(host_directory)
    rows = read_rows(directory, HOST_RECORD)
    reset = next((row for row in reversed(rows) if row.get("record") == "reset" and row.get("source") == "episode"), None)
    if reset is None:
        raise NotReconstructable("the host's record has no reset of the episode")
    summary_file = directory / "summary.json"
    summary = json.loads(summary_file.read_text(encoding="utf-8")) if summary_file.is_file() else {}
    plan = summary.get("plan") or {}
    settle = int(plan.get("settle_steps", 0))
    native: dict[int, Any] = {}
    reward: dict[int, Any] = {}
    for row in rows:
        if row.get("record") == "step" and "sim_state" in row:
            native[int(row["step"])] = row["sim_state"]
            reward[int(row["step"])] = row.get("reward")
    if settle == 0 and "sim_state" in reset:
        native.setdefault(0, reset["sim_state"])
    steps = sorted(step for step in native if step >= settle)
    if not steps or steps[0] != settle:
        raise NotReconstructable("the host's record has no simulator state at the step the program started in")
    if steps != list(range(settle, settle + len(steps))):
        raise NotReconstructable("the host's record does not keep a simulator state of every native step")
    goal = [bool(type(reward.get(step)) in (int, float) and reward[step] > 0) for step in steps]
    return {
        "states": [np.asarray(restore(directory, native[step]), dtype=np.float64) for step in steps],
        "goal": goal,
        "settle_steps": settle,
        "bddl_path": reset.get("bddl_path"),
        "seed": reset.get("seed", plan.get("seed")),
        "init_mode": reset.get("init_mode"),
        "task_ref": reset.get("task_ref"),
        "scene_variant": bool(plan.get("scene_variant")),
        "host_changes": _host_changes(summary),
    }


def _host_changes(summary: Mapping[str, Any]) -> list[dict[str, Any]]:
    from friday_agent.disturbance import host_changes_of

    return [
        {"object": change["object"], "native_step": int(change["native_step"]), "pose_before": [float(value) for value in change["pose_before"]], "pose_after": [float(value) for value in change["pose_after"]]}
        for change in host_changes_of((summary.get("perturbation") or {}).get("applied"))
    ]


# ------------------------------------------------------------------------------- the frame of the supporter
class _Carried:
    """The frame in which a thing that rides on what supports it does not move (the specification, section 3).

    ``frame`` maps a place of the world now to where it is measured. It starts as the world's own frame, and over a
    control step at whose both ends the same body supports the thing, that body's rigid motion is taken out of it.
    """

    def __init__(self) -> None:
        self.turn, self.shift = np.eye(3), np.zeros(3)

    def step(self, supporter_before: int, supporter_now: int, before: tuple[np.ndarray, np.ndarray], now: tuple[np.ndarray, np.ndarray]) -> None:
        if supporter_now < 0 or supporter_now != supporter_before:
            return
        (p0, r0), (p1, r1) = (before[0][supporter_now], before[1][supporter_now]), (now[0][supporter_now], now[1][supporter_now])
        # The body moves a place x of the last step to r1 r0' (x - p0) + p1. Its inverse is put after the frame so far.
        back = r0 @ r1.T
        self.shift = self.turn @ (p0 - back @ p1) + self.shift
        self.turn = self.turn @ back

    def place(self, point: np.ndarray) -> np.ndarray:
        return self.turn @ point + self.shift

    def facing(self, rotation: np.ndarray) -> np.ndarray:
        return self.turn @ rotation


# ------------------------------------------------------------------------------- the continuation
def continuation(scene: Scene, last_state: np.ndarray, steps: int, carried: Mapping[str, _Carried], supporters: Mapping[str, int], poses: tuple[np.ndarray, np.ndarray]) -> dict[str, Any]:
    """The scene simulated on from the last state with the robot taken away (the specification, section 4).

    The robot's parts collide with nothing and are held where they are; the solver starts cold. ``steps`` control
    steps are simulated; of each, every thing's pose and supporter and the benchmark's own goal are read, and at the
    end the forces of the contacts. The scene is put back to the last state afterwards and its model is as it was.
    """
    mujoco, m, d = scene.mujoco, scene.m, scene.d
    contype, conaffinity = np.array(m.geom_contype), np.array(m.geom_conaffinity)
    scene.set(last_state)
    held = np.array(d.qpos[scene.robot_qpos], dtype=np.float64)
    told: dict[str, Any] = {"steps": int(steps), "goal": [], "things": {name: {key: [] for key in _CONTINUED_SERIES} for name in scene.things}}
    frames = {name: _copy(carried[name]) for name in scene.things}
    before_supporter = dict(supporters)
    before = poses
    unstable = [int(getattr(mujoco.mjtWarning, name)) for name in _UNSTABLE]
    warned = sum(int(d.warning[kind].number) for kind in unstable)
    try:
        m.geom_contype[scene.robot_geoms] = 0
        m.geom_conaffinity[scene.robot_geoms] = 0
        d.qacc_warmstart[:] = 0.0
        d.ctrl[:] = 0.0
        d.qvel[scene.robot_dofs] = 0.0
        mujoco.mj_forward(m, d)
        for _ in range(int(steps)):
            for _ in range(scene.substeps):
                mujoco.mj_step(m, d)
                d.qpos[scene.robot_qpos] = held
                d.qvel[scene.robot_dofs] = 0.0
            mujoco.mj_forward(m, d)
            read, now = scene.read(), scene.body_poses()
            told["goal"].append(scene.goal())
            for name, entry in read.items():
                frames[name].step(before_supporter[name], entry["supporter"], before, now)
                kept = told["things"][name]
                for key in ("com", "pos", "rot", "supporter"):
                    kept[key].append(entry[key])
                kept["com_s"].append(frames[name].place(entry["com"]))
                kept["pos_s"].append(frames[name].place(entry["pos"]))
                kept["rot_s"].append(frames[name].facing(entry["rot"]))
                before_supporter[name] = entry["supporter"]
            before = now
        final = scene.read()
        lifts = scene.shares()
        for name in scene.things:
            told["things"][name]["upward_n"] = {other: float(value) for other, value in sorted(lifts[name].items())}
            told["things"][name]["touching_at_end"] = final[name]["touching"]
        # The simulator starts a state again from the model's own when its numbers leave it: a continuation in which it did says nothing.
        told["simulator_warnings"] = sum(int(d.warning[kind].number) for kind in unstable) - warned
    finally:
        m.geom_contype[:] = contype
        m.geom_conaffinity[:] = conaffinity
        scene.set(last_state)
    return told


_UNSTABLE = ("mjWARN_BADQPOS", "mjWARN_BADQVEL", "mjWARN_BADQACC")  # the simulator's own signs that a state left its numbers


def continuation_problems(evidence: Mapping[str, Any]) -> list[str]:
    """Why the continuation of an evidence says nothing, if it does: the simulation left its numbers."""
    continued = evidence["continuation"]
    why = []
    if int(continued.get("simulator_warnings", 0)) > 0:
        why.append("the simulator left its numbers in the continuation")
    if not all(np.isfinite(np.asarray(thing[key], dtype=np.float64)).all() for thing in continued["things"].values() for key in ("com", "rot", "com_s", "rot_s")):
        why.append("the continuation holds a place that is no number")
    return why


def _copy(frame: _Carried) -> _Carried:
    copied = _Carried()
    copied.turn, copied.shift = frame.turn.copy(), frame.shift.copy()
    return copied


# ------------------------------------------------------------------------------- the evidence of one episode
def read_states(scene: Scene, states: Sequence[np.ndarray], goal: Sequence[bool], *, continuation_steps: int, host_changes: Sequence[Mapping[str, Any]] = (), settle_steps: int = 0) -> dict[str, Any]:
    """The evidence of a sequence of states of one scene: every state replayed, and the continuation after the last.

    ``states`` are the states at the control steps from the one the program started in; ``goal`` the benchmark's goal
    as it was recorded at each. Nothing is checked here against a record: :func:`extract` does that.
    """
    for state in states:
        if len(state) != scene.state_length:
            raise NotReconstructable(f"a state of the record has {len(state)} numbers, and the scene's model has {scene.state_length}")
    count = len(states)
    things: dict[str, dict[str, Any]] = {name: {key: [] for key in _THING_SERIES} for name in scene.things}
    touching: dict[str, list[list[Any]]] = {name: [] for name in scene.things}
    frames = {name: _Carried() for name in scene.things}
    aperture, replayed, judged, hand = [], [], [], []
    before, before_supporter = None, {name: -1 for name in scene.things}
    for index, state in enumerate(states):
        judged.append(scene.goal_as_judged(state))
        scene.set(state)
        read, now = scene.read(), scene.body_poses()
        aperture.append(scene.aperture())
        replayed.append(scene.goal())
        hand.append(now[1][scene.hand_body])
        for name, entry in read.items():
            if before is not None:
                frames[name].step(before_supporter[name], entry["supporter"], before, now)
            kept = things[name]
            for key in ("com", "pos", "rot", "grasped", "squeeze", "touched", "airborne", "supporter"):
                kept[key].append(entry[key])
            kept["com_s"].append(frames[name].place(entry["com"]))
            kept["pos_s"].append(frames[name].place(entry["pos"]))
            kept["rot_s"].append(frames[name].facing(entry["rot"]))
            if touching[name] and touching[name][-1][2] == entry["touching"]:
                touching[name][-1][1] = index
            else:
                touching[name].append([index, index, entry["touching"]])
            before_supporter[name] = entry["supporter"]
        before = now
    continued = continuation(scene, states[-1], continuation_steps, frames, before_supporter, before) if continuation_steps > 0 else None
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "control_dt_s": scene.control_dt,
        "samples": count,
        "aperture": np.array(aperture, dtype=np.float64),
        "goal": np.array([bool(value) for value in goal], dtype=bool),
        "goal_replayed": np.array(replayed, dtype=bool),
        "goal_as_judged": np.array(judged, dtype=bool),
        "hand_rot": np.array(hand, dtype=np.float64),
        "entities": list(scene.entities),
        "bodies": {str(body): owner for body, owner in enumerate(scene.owner_of_body)},
        "fixtures": list(scene.fixtures),
        "placements": scene.placements(),
        "goal_of_the_benchmark": [list(item) for item in scene.inner.parsed_problem["goal_state"]],
        "things": {},
        "continuation": None,
        "host_changes": [],
        "model_fingerprint": scene.fingerprint(),
    }
    for name, kept in things.items():
        evidence["things"][name] = {
            **{key: np.array(kept[key]) for key in _THING_SERIES},
            "corners": scene.corners[name],
            "mass_kg": scene.mass[name],
            "touching": touching[name],
        }
    if continued is not None:
        evidence["continuation"] = {
            "steps": continued["steps"],
            "simulator_warnings": continued["simulator_warnings"],
            "goal": np.array(continued["goal"], dtype=bool),
            "things": {
                name: {**{key: np.array(kept[key]) for key in _CONTINUED_SERIES}, "upward_n": kept["upward_n"], "touching_at_end": kept["touching_at_end"]}
                for name, kept in continued["things"].items()
            },
        }
    for change in host_changes:
        name = change["object"]
        if name not in things:
            raise NotReconstructable(f"the host's change names {name!r}, which is no movable thing of the scene")
        evidence["host_changes"].append({"object": name, "native_step": int(change["native_step"]), "sample": _first_sample_after(evidence["things"][name]["pos"], change, settle_steps)})
    return evidence


def _first_sample_after(positions: np.ndarray, change: Mapping[str, Any], settle_steps: int) -> int:
    """The first sample that shows a thing where the host left it (as :func:`friday_agent.disturbance._first_sample_after` reads it)."""
    before, after = np.asarray(change["pose_before"], dtype=np.float64)[:3], np.asarray(change["pose_after"], dtype=np.float64)[:3]
    if not float(np.linalg.norm(after - before)) > 0.0:
        raise NotReconstructable("the host's change did not move the object: there is nothing to take apart")
    public_step = int(change["native_step"]) - int(settle_steps)
    for index in range(max(0, public_step - 1), len(positions)):
        if np.linalg.norm(positions[index] - after) < np.linalg.norm(positions[index] - before):
            return index
    raise NotReconstructable("the record does not show the object where the host's change left it")


def continuation_steps_of(reference: Mapping[str, Any], control_dt: float) -> int:
    """The control steps of the continuation: the time a thing at the registered rest speed takes for the registered displacement."""
    return int(round(float(reference["displaced_m"]) / float(reference["rest_speed_m_s"]) / float(control_dt)))


def extract(host_directory: Path | str, reference: Mapping[str, Any], *, scene: Scene | None = None) -> dict[str, Any]:
    """The evidence of one episode on record, with the checks of its reconstruction.

    ``scene`` is the scene of the episode when the caller has built it; else it is built from the record's own name of
    the task and its seed, anew for every episode, and closed afterwards. (An environment that has been reset before
    does not always lay a scene out as a new one does for the same seed: found on the looks of the two campaigns on
    2026-12-20, where 23 of 263 came out 1 to 5 cm off in an environment kept from the episode before, and none in a
    new one. An episode ran in a new one.) An episode that cannot be put back at all raises
    :class:`NotReconstructable`; one that can and fails a check is returned with ``checks.reconstructable`` false and
    why.
    """
    record = states_on_record(host_directory)
    seeded = record["init_mode"] == "seeded" and not record["scene_variant"] and scene is None
    start: dict[str, np.ndarray] = {}
    built = None
    if scene is None:
        if not record["bddl_path"] or record["seed"] is None:
            raise NotReconstructable("the record names no task definition or no seed")
        if not Path(record["bddl_path"]).is_file():
            raise NotReconstructable(f"the task definition of the record is not on this host: {record['bddl_path']}")
        built = build_scene(record["bddl_path"], record["seed"])
    try:
        return _extract(record, reference, scene if built is None else Scene(built), built, seeded, start)
    finally:
        if built is not None:
            built.close()


def _extract(record: Mapping[str, Any], reference: Mapping[str, Any], scene: Scene, built: Any, seeded: bool, start: dict[str, np.ndarray]) -> dict[str, Any]:
    if built is not None and seeded:
        # The episode's adapter lets the scene settle before the program starts: the same steps, with nothing moved and the fingers open.
        for _ in range(int(record["settle_steps"])):
            built.step(list(SETTLE_ACTION))
        scene.sim.forward()
        start = {name: np.array(scene.d.subtree_com[body], dtype=np.float64) for name, body in scene.things.items()}
    evidence = read_states(scene, record["states"], record["goal"], continuation_steps=continuation_steps_of(reference, scene.control_dt), host_changes=record["host_changes"], settle_steps=record["settle_steps"])
    # The first state on record is the one the scene settled into: no step of the program left it, and its reward is not compared.
    agreement = float(np.mean(evidence["goal"][1:] == evidence["goal_as_judged"][1:])) if evidence["samples"] > 1 else 1.0
    apart = max(float(np.linalg.norm(evidence["things"][name]["com"][0] - start[name])) for name in start) if seeded and start else None
    why = continuation_problems(evidence)
    if agreement < GOAL_AGREEMENT_MIN:
        why.append(f"the goal the replay computes agrees with the recorded one on {agreement:.4f} of the steps, below {GOAL_AGREEMENT_MIN}")
    if apart is not None and apart > START_AGREEMENT_M:
        why.append(f"after the seeded reset and the settle steps a thing is {apart:.4f} m from where the record's first state has it, above {START_AGREEMENT_M}")
    evidence["checks"] = {
        "goal_agreement": agreement, "goal_agreement_of_the_states_as_recorded": float(np.mean(evidence["goal"][1:] == evidence["goal_replayed"][1:])) if evidence["samples"] > 1 else 1.0,
        "start_agreement_m": apart, "seeded_start": bool(seeded), "reconstructable": not why, "why": why,
    }
    evidence["scene"] = {key: record[key] for key in ("bddl_path", "seed", "init_mode", "task_ref", "scene_variant", "settle_steps")}
    return evidence


# ------------------------------------------------------------------------------- on disk
def save(path: Path | str, evidence: Mapping[str, Any]) -> None:
    """One compressed archive: the arrays under flat names, everything else as one JSON text."""
    arrays: dict[str, np.ndarray] = {}

    def keep(value: Any, name: str) -> Any:
        if isinstance(value, np.ndarray):
            arrays[name] = value
            return {"$array": name}
        if isinstance(value, Mapping):
            return {str(key): keep(item, f"{name}/{key}") for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [keep(item, f"{name}/{index}") for index, item in enumerate(value)]
        if isinstance(value, (np.bool_, np.integer, np.floating)):
            return value.item()
        return value

    told = keep(dict(evidence), "e")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    with open(temporary, "wb") as stream:
        np.savez_compressed(stream, __json__=np.frombuffer(json.dumps(told).encode("utf-8"), dtype=np.uint8), **arrays)
    temporary.replace(path)


def load(path: Path | str) -> dict[str, Any]:
    with np.load(Path(path), allow_pickle=False) as archive:
        told = json.loads(bytes(archive["__json__"]).decode("utf-8"))
        arrays = {name: archive[name] for name in archive.files if name != "__json__"}

    def back(value: Any) -> Any:
        if isinstance(value, dict):
            if set(value) == {"$array"}:
                return arrays[value["$array"]]
            return {key: back(item) for key, item in value.items()}
        if isinstance(value, list):
            return [back(item) for item in value]
        return value

    return back(told)
