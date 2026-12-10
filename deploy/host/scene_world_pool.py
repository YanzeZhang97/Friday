"""Agent B (operator), 2026-12-03, host side only, CPU, no rendering, no program of any role.
The host's simulator behind the scene operations of a cycle whose task is one of a pool of the benchmark and whose native starts are
placed for a seed (friday_agent.learning_cycle.World). One file for every task of the pool: which task it is, and which seed each
development start has, is read from the cycle's registration (`from_registration`). Names of the simulator stay in this file and
in the host's sheet of the task: a role is told the public name of a thing, which is made from the benchmark's own name of it by one
rule (`public_names`).

A start is the benchmark's own reset for its seed: the simulator is seeded and reset, as the episode's adapter does it. A thing is
set by lowering it from above the place, in steps, to its first contact with anything but the robot, half a millimetre above that,
in the orientation it had at the start. Nothing is simulated while it is lowered. The scene is then left to come to rest without the
robot acting, and the adapter tells what the simulator itself says of the result. The state it hands back is restored by an episode
after the same seeded reset, so everything the seed places that is no part of a saved state stands as at the native start.
"""
import math
import re

import numpy as np

try:
    from libero.envs.env_wrapper import ControlEnv
except ImportError:
    from libero.libero.envs.env_wrapper import ControlEnv
from cap_harness.libero.registry import LiberoSuiteRegistry

UPRIGHT_DEG, REST_M_S, MOVED_LIMIT_M, TURNED_LIMIT_DEG, REACH_MARGIN_M = 5.0, 0.01, 0.005, 1.0, 0.05
ZERO = np.array([0, 0, 0, 0, 0, 0, -1.0])
_INDEX = re.compile(r"_(\d+)$")


def public_names(names):
    """The public name of each thing: the benchmark's name without its number and with spaces; the number is kept where two things share the rest."""
    stems = {name: _INDEX.sub("", name).replace("_", " ") for name in names}
    counts = {}
    for stem in stems.values():
        counts[stem] = counts.get(stem, 0) + 1
    return {name: (stem if counts[stem] == 1 else f"{stem} {_INDEX.search(name).group(1)}") for name, stem in stems.items()}


def _rotation(q):  # MuJoCo quaternion w x y z
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def tip_deg(q_then, q_now):
    """How far what pointed straight up then points away from the vertical now, degrees: a turn about the vertical is no tip."""
    up_in_body = _rotation(q_then).T @ np.array([0.0, 0.0, 1.0])
    now = _rotation(q_now) @ up_in_body
    return math.degrees(math.acos(max(-1.0, min(1.0, float(now[2])))))


class Pool:
    """The benchmark's own environment of one task, on the CPU."""

    def __init__(self, suite, task_id):
        registry = LiberoSuiteRegistry()
        self.meta = registry.resolve(suite, int(task_id))
        self.env = ControlEnv(bddl_file_name=str(self.meta.bddl_path), has_renderer=False, has_offscreen_renderer=False, use_camera_obs=False, horizon=10**7)
        self.things = public_names(list(self.inner.objects_dict))           # the benchmark's name of a movable thing to its public name
        self.fixtures = public_names(list(self.inner.fixtures_dict))
        self.sim_name = {public: name for name, public in {**self.things, **self.fixtures}.items()}

    @property
    def inner(self): return self.env.env
    @property
    def sim(self): return self.env.env.sim
    def body(self, name): return self.sim.model.body_name2id({**self.inner.objects_dict, **self.inner.fixtures_dict}[name].root_body)
    def joint(self, name): return self.inner.objects_dict[name].joints[0]
    def pos(self, name): return self.sim.data.body_xpos[self.body(name)].copy()
    def quat(self, name): return self.sim.data.body_xquat[self.body(name)].copy()
    def speed(self, name): return float(np.linalg.norm(self.sim.data.get_joint_qvel(self.joint(name))[:3]))
    def reset(self, seed): self.env.seed(int(seed)); self.env.reset()
    def settle(self, steps):
        for _ in range(steps):
            self.inner.done = False      # a test of the things alone goes on after the goal holds
            self.env.step(ZERO)
    def put(self, name, xy, z, quat):
        q = self.sim.data.get_joint_qpos(self.joint(name)).copy()
        q[:2], q[2], q[3:] = xy, z, quat
        self.sim.data.set_joint_qpos(self.joint(name), q); self.sim.data.set_joint_qvel(self.joint(name), np.zeros(6)); self.sim.forward()
    def state(self): return np.asarray(self.sim.get_state().flatten(), dtype=np.float64)
    def goal(self): return bool(self.inner._check_success())
    def owner(self, geom):
        """The public name of what a geometry belongs to: a movable thing, a fixture, the robot, or the table."""
        m = self.sim.model; body = m.geom_bodyid[geom]
        for name, public in {**self.things, **self.fixtures}.items():
            root, x = self.body(name), body
            while x != 0 and x != root: x = m.body_parentid[x]
            if x == root: return public
        top = body
        while top != 0 and m.body_parentid[top] != 0: top = m.body_parentid[top]
        label = (m.body_id2name(top) or "") if top != 0 else ""
        return "robot" if any(key in label for key in ("robot0", "gripper0", "mount0")) else "table"
    def touching(self, public):
        found = set()
        for k in range(self.sim.data.ncon):
            c = self.sim.data.contact[k]; a, b = self.owner(c.geom1), self.owner(c.geom2)
            if a == public and b != public: found.add(b)
            if b == public and a != public: found.add(a)
        return sorted(found)


class SceneWorld:
    def __init__(self, starts, *, suite, task_id):
        self.w = Pool(suite, task_id); self.starts = dict(starts)
        # The part of the table the task uses: the box of where the benchmark itself stands the movable things at the registered starts, widened by a margin.
        xy = []
        for seed in sorted(set(self.starts.values())):
            self.w.reset(seed)
            xy += [self.w.pos(name)[:2].copy() for name in self.w.things]
        xy = np.array(xy); self.box = (xy.min(0) - REACH_MARGIN_M, xy.max(0) + REACH_MARGIN_M)

    # ---- the interface of friday_agent.learning_cycle.World
    def restore(self, start):
        self.w.reset(self.starts[start]); self.w.settle(40)
        self.before = {public: (self.w.pos(name).copy(), self.w.quat(name).copy()) for name, public in self.w.things.items()}
        self.placed = {}
    def centre(self, thing):
        xy = self.w.pos(self.w.sim_name[thing])[:2]
        return (float(xy[0]), float(xy[1]))
    def _lower(self, thing, xy):
        name = self.w.sim_name[thing]; table_z, quat = self.before[thing][0][2], self.before[thing][1]; xy = np.array(xy, dtype=float)
        rise = 0.40
        for step in (0.005, 0.0005):
            while rise > -0.004:
                self.w.put(name, xy, table_z + rise, quat)
                if [other for other in self.w.touching(thing) if other != "robot"]: break     # the arm hovers above the table: it is no support
                rise -= step
            if step == 0.005: rise += 0.006     # back above the first contact, then finely
        self.w.put(name, xy, table_z + rise + 0.0005, quat)
        return rise + 0.0005
    def set_on(self, thing, support, xy):
        self.placed[thing] = {"on": support, "xy": [float(xy[0]), float(xy[1])], "set_above_table_height_m": round(self._lower(thing, xy), 4)}
    def set_on_table(self, thing, xy):
        self.placed[thing] = {"on": "table", "xy": [float(xy[0]), float(xy[1])], "set_above_table_height_m": round(self._lower(thing, xy), 4)}
    def settle(self):
        self.w.settle(60); self._state = self.w.state(); self.w.settle(200)
        self._after = {public: (self.w.pos(name).copy(), self.w.quat(name).copy(), self.w.speed(name), self.w.touching(public)) for name, public in self.w.things.items()}
        self._goal_later = self.w.goal()
        self.w.sim.set_state_from_flattened(self._state); self.w.sim.forward()
    def state(self): return np.asarray(self._state, dtype=np.float64)
    def facts(self):
        things = {}
        for public in self.w.things.values():
            pos, quat, speed, touching = self._after[public]; start_pos, start_quat = self.before[public]
            tip = tip_deg(start_quat, quat)
            told = {"upright": tip <= UPRIGHT_DEG, "at_rest": speed <= REST_M_S, "tilt_deg": round(float(tip), 2), "touching": touching,
                    "upright_as_at_the_start": tip <= TURNED_LIMIT_DEG, "moved_while_settling_m": round(float(np.linalg.norm(pos - start_pos)), 4)}
            if public in self.placed:
                asked = self.placed[public]; drift = float(np.linalg.norm(pos[:2] - np.array(asked["xy"])))
                told["drift_from_the_place_asked_m"] = round(drift, 4)
                rests_on = asked["on"] in touching and "robot" not in touching and (asked["on"] != "table" or touching == ["table"])
                told["on_the_table_or_a_support"] = bool(rests_on and drift <= 0.02)
                inside = bool(np.all(pos[:2] >= self.box[0]) and np.all(pos[:2] <= self.box[1]))
                told["within_reach"] = inside if asked["on"] == "table" else bool(rests_on)
                told["at_rest"] = bool(told["at_rest"] and drift <= 0.02)
            things[public] = told
        return {"things": things, "goal_holds": bool(self.w.goal() or self._goal_later), "moved_limit_m": MOVED_LIMIT_M, "placed": dict(self.placed),
                "box_of_the_table_the_task_uses": [self.box[0].round(3).tolist(), self.box[1].round(3).tolist()]}


def from_registration(registered):
    """The adapter of the cycle a registration describes: its learning task of the pool, and the seed of each of its development starts."""
    task = registered["learning_task"]
    return SceneWorld({name: start["native_seed"] for name, start in registered["starts"]["development"].items()}, suite=task["suite"], task_id=task["task_id"])
