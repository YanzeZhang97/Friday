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

from friday_agent import libero_episode

UPRIGHT_DEG, REST_M_S, MOVED_LIMIT_M, TURNED_LIMIT_DEG, REACH_MARGIN_M = 5.0, 0.01, 0.005, 1.0, 0.05
# Framework 0.52.0 (the second version of what a Proposer is given): a surface of a fixture is at least this wide; the part of the table the host uses is the box of
# the outlines of every thing and fixture at the registered starts, widened by this; a thing is slid toward another in steps of this until the first contact.
SURFACE_MIN_M, AREA_MARGIN_M, SLIDE_STEP_M, SLIDE_FROM_M = 0.02, 0.10, 0.002, 0.05
SWEEP_FROM_M, SWEEP_STEP_M = 0.30, 0.01       # a place beside a thing is clear when the thing set there meets nothing on its way down from this far above, looked at in steps of this
ALONG = {"left_of": (0.0, 1.0), "right_of": (0.0, -1.0), "in_front_of": (-1.0, 0.0), "behind": (1.0, 0.0),           # the robot's frame: x away from the robot, y to its left
         "left": (0.0, 1.0), "right": (0.0, -1.0), "toward_robot": (-1.0, 0.0), "away_from_robot": (1.0, 0.0)}


def turned(quat, degrees):
    """A MuJoCo quaternion (w x y z) turned about the vertical by an angle, counter-clockwise seen from above."""
    half = math.radians(float(degrees)) / 2.0; a = np.array([math.cos(half), 0.0, 0.0, math.sin(half)]); b = np.array(quat, dtype=float)
    return np.array([a[0] * b[0] - a[3] * b[3], a[0] * b[1] - a[3] * b[2], a[0] * b[2] + a[3] * b[1], a[0] * b[3] + a[3] * b[0]])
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
        # Framework 0.55.0: `suite` is the pool, which may be made of several suites, and `task_id` the pool's number of the task; the benchmark is asked for the suite the task is of and its number there.
        member, number = libero_episode.pool_member(suite, int(task_id))
        self.meta = registry.resolve(member, number)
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
    # ---- the outline of a thing and the surfaces of a fixture (framework 0.52.0; read from the simulator's own geometry, used by `SceneWorld.place`)
    def geoms(self, name):
        m, root, found = self.sim.model, self.body(name), []
        for g in range(m.ngeom):
            x = m.geom_bodyid[g]
            while x != 0 and x != root: x = m.body_parentid[x]
            if x == root: found.append(g)
        solid = [g for g in found if m.geom_contype[g] or m.geom_conaffinity[g]]
        return solid or found
    def outline(self, name):
        """The box, along the two table directions, that holds every solid part of a thing as it now stands: ((x0, y0), (x1, y1)). Conservative: the box of each part's own box."""
        m, d = self.sim.model, self.sim.data; raw = getattr(m, "_model", m)
        lo, hi = np.full(2, np.inf), np.full(2, -np.inf)
        for g in self.geoms(name):
            centre, half = np.array(raw.geom_aabb[g][:3]), np.array(raw.geom_aabb[g][3:]); rot, pos = np.array(d.geom_xmat[g]).reshape(3, 3), np.array(d.geom_xpos[g])
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    for sz in (-1.0, 1.0):
                        corner = (pos + rot @ (centre + half * np.array([sx, sy, sz])))[:2]
                        lo, hi = np.minimum(lo, corner), np.maximum(hi, corner)
        return lo, hi
    def surfaces(self):
        """The surfaces the benchmark itself names on a fixture, by a public name: {public name: (fixture's public name, the simulator's site)}.

        A site of the fixture's own model with an extent of at least SURFACE_MIN_M along both table directions (the benchmark's regions for `on` and `in`); the
        marker of the fixture's origin and thin marks are none. The public name is the fixture's with the site's own words.
        """
        m, found = self.sim.model, {}
        for name, public in self.fixtures.items():
            for s in range(m.nsite):
                site = m.site_id2name(s) or ""
                if site.startswith(name + "_") and not site.endswith("default_site") and min(float(m.site_size[s][0]), float(m.site_size[s][1])) >= SURFACE_MIN_M:
                    found[f"{public} {site[len(name) + 1:].replace('_', ' ')}"] = (public, site)
        return found
    def site_xy(self, site): return np.array(self.sim.data.site_xpos[self.sim.model.site_name2id(site)][:2], dtype=float)


class SceneWorld:
    def __init__(self, starts, *, suite, task_id):
        self.w = Pool(suite, task_id); self.starts = dict(starts)
        # The part of the table the task uses: the box of where the benchmark itself stands the movable things at the registered starts, widened by a margin.
        xy = []
        for seed in sorted(set(self.starts.values())):
            self.w.reset(seed)
            xy += [self.w.pos(name)[:2].copy() for name in self.w.things]
        xy = np.array(xy); self.box = (xy.min(0) - REACH_MARGIN_M, xy.max(0) + REACH_MARGIN_M)
        # Framework 0.52.0: the part of the table the host uses for a placement by outline (`place`): the box of the outlines of every thing and fixture at the
        # registered starts, widened by a margin. `box` above is what the placements of the earlier form are judged by, unchanged.
        corners = []
        for seed in sorted(set(self.starts.values())):
            self.w.reset(seed); self.w.settle(40)
            for name in [*self.w.things, *self.w.fixtures]: corners += list(self.w.outline(name))
        corners = np.array(corners); self.area = (corners.min(0) - AREA_MARGIN_M, corners.max(0) + AREA_MARGIN_M)
        self.surfaces = self.w.surfaces()

    # ---- the interface of friday_agent.learning_cycle.World
    def restore(self, start):
        self.w.reset(self.starts[start]); self.w.settle(40)
        self.before = {public: (self.w.pos(name).copy(), self.w.quat(name).copy()) for name, public in self.w.things.items()}
        self.placed = {}
        self.rests_on = {public: [other for other in self.w.touching(public) if other != "robot"] for public in self.w.things.values()}      # framework 0.52.0: what each thing stands on at the start
    def centre(self, thing):
        xy = self.w.pos(self.w.sim_name[thing])[:2]
        return (float(xy[0]), float(xy[1]))
    def _lower(self, thing, xy, quat=None):
        name = self.w.sim_name[thing]; table_z, quat = self.before[thing][0][2], (self.before[thing][1] if quat is None else quat); xy = np.array(xy, dtype=float)
        rise = 0.40
        for step in (0.005, 0.0005):
            while rise > -0.004:
                self.w.put(name, xy, table_z + rise, quat)
                if [other for other in self.w.touching(thing) if other != "robot"]: break     # the arm hovers above the table: it is no support
                rise -= step
            if step == 0.005: rise += 0.006     # back above the first contact, then finely
        self.w.put(name, xy, table_z + rise + 0.0005, quat)
        return rise + 0.0005
    # ---- placements by outline (framework 0.52.0; friday_agent.cycle_five.realise_placed)
    def simulator_name(self, thing): return self.w.sim_name[thing]
    def outline(self, thing):
        lo, hi = self.w.outline(self.w.sim_name[thing]); return [[float(lo[0]), float(lo[1])], [float(hi[0]), float(hi[1])]]
    def _middle(self, thing):
        lo, hi = self.w.outline(self.w.sim_name[thing]); return (lo + hi) / 2.0
    def _target(self, reference):
        """Where a thing set `on` a reference goes, and what it then rests on: a surface the benchmark names, a fixture's one surface, or over the reference's centre of mass."""
        if reference in self.surfaces:
            owner, site = self.surfaces[reference]; return self.w.site_xy(site), owner
        own = [site for owner, site in self.surfaces.values() if owner == reference]
        if len(own) == 1: return self.w.site_xy(own[0]), reference
        # No surface is named on it: over its centre of mass, where a thing with a handle or a spout has its body.
        return np.array(self.w.sim.data.subtree_com[self.w.body(self.w.sim_name[reference])][:2], dtype=float), reference
    def _hover(self, thing, origin_xy, quat):
        """Stand a thing at a place at the height it rests at, without simulating: for reading its outline there and whether it touches another thing."""
        self.w.put(self.w.sim_name[thing], origin_xy, self.before[thing][0][2] + 0.001, quat)
    def _others(self, thing): return [other for other in self.w.touching(thing) if other not in ("robot", "table")]
    def _clear(self, thing, origin_xy, quat):
        """Whether a thing can come down at a place without meeting another thing on its way: no contact but the table's at any height from above it to where it rests."""
        name, rest = self.w.sim_name[thing], self.before[thing][0][2] + 0.001
        for rise in np.arange(0.0, SWEEP_FROM_M + 1e-9, SWEEP_STEP_M):
            self.w.put(name, origin_xy, rest + rise, quat)
            if self._others(thing): return False
        return True
    def place(self, operation):
        """Apply one placement by outline and say where the thing was set. `operation`: `op` (on, beside, between, turn, shift), `thing`, `turn_deg`, and what the op needs.

        The middle of the thing's outline goes where the relation says. Beside a reference: in line with the middle of the reference's outline, slid toward it from
        clear of it until the first contact with anything but the table, then set `gap_m` back from there. The thing is then lowered from above to its first contact.
        """
        thing = operation["thing"]; name = self.w.sim_name[thing]; kind = operation["op"]
        origin, quat = self.w.pos(name)[:2].copy(), turned(self.w.quat(name), operation.get("turn_deg") or 0.0)
        self._hover(thing, origin, quat); shift = self._middle(thing) - origin          # from the thing's own origin to the middle of its outline, as it is turned
        support, told = "table", {}
        if kind in ("turn", "shift"):      # it stays on what it stood on: what an earlier placement of this scene set it on, else what it rests on at the start
            support = self.placed[thing]["on"] if thing in self.placed else next((other for other in self.rests_on[thing] if other != "table"), "table")
        if kind == "turn": middle = origin + shift
        elif kind == "shift": middle = origin + shift + np.array(operation["offset_m"], dtype=float)
        elif kind == "on":
            # The thing's own centre of mass goes over the place: a thing with a handle stands with its body there.
            over, support = self._target(operation["of"]); middle = over + shift - (np.array(self.w.sim.data.subtree_com[self.w.body(name)][:2], dtype=float) - origin)
        elif kind == "between":
            first, second = self._middle(operation["of"][0]), self._middle(operation["of"][1]); middle = first + float(operation["fraction"]) * (second - first)
        else:
            along = np.array(ALONG[operation["direction"]]); lo, hi = self.w.outline(self.w.sim_name[operation["of"]]); mine_lo, mine_hi = self.w.outline(name)
            half = float(np.abs(along) @ (mine_hi - mine_lo)) / 2.0; edge = float(along @ np.where(along > 0, hi, lo))      # the reference's side that faces the thing
            across = (lo + hi) / 2.0; start = across - along * (along @ across) + along * (edge + half + SLIDE_FROM_M)          # clear of it, in line with its middle
            slid, contact = 0.0, None
            while slid <= SLIDE_FROM_M + 2.0 * half + float(np.abs(along) @ (hi - lo)):
                if not self._clear(thing, start - along * slid - shift, quat): contact = slid; break
                slid += SLIDE_STEP_M
            touching = start - along * ((contact - SLIDE_STEP_M) if contact is not None else SLIDE_FROM_M)      # the last place clear of everything, or box against box
            middle = touching + along * float(operation["gap_m"]); told = {"first_contact_found": contact is not None, "gap_m": float(operation["gap_m"])}
        xy = middle - shift
        if kind == "turn": self._hover(thing, xy, quat); rise = 0.001
        else: rise = self._lower(thing, xy, quat)
        self.placed[thing] = {"on": support, "xy": [float(xy[0]), float(xy[1])], "middle_of_outline_xy": [float(middle[0]), float(middle[1])], "turn_deg": float(operation.get("turn_deg") or 0.0),
                              "set_above_table_height_m": round(float(rise), 4), "by_outline": True, **told}
        return self.placed[thing]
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
                if asked.get("by_outline"):
                    # Framework 0.52.0: a thing placed by its outline is judged by where the middle of its outline is, against the box of every thing and fixture.
                    lo, hi = self.w.outline(self.w.sim_name[public]); middle = (lo + hi) / 2.0
                    inside = bool(np.all(middle >= self.area[0]) and np.all(middle <= self.area[1]))
                    told["touches"] = [other for other in touching if other not in ("table", asked["on"])]
                told["within_reach"] = inside if asked["on"] == "table" else bool(rests_on)
                told["at_rest"] = bool(told["at_rest"] and drift <= 0.02)
            things[public] = told
        return {"things": things, "goal_holds": bool(self.w.goal() or self._goal_later), "moved_limit_m": MOVED_LIMIT_M, "placed": dict(self.placed),
                "box_of_the_table_the_task_uses": [self.box[0].round(3).tolist(), self.box[1].round(3).tolist()],
                "box_of_every_thing_and_fixture": [self.area[0].round(3).tolist(), self.area[1].round(3).tolist()]}


def from_registration(registered):
    """The adapter of the cycle a registration describes: its learning task of the pool, and the seed of each of its development starts."""
    task = registered["learning_task"]
    return SceneWorld({name: start["native_seed"] for name, start in registered["starts"]["development"].items()}, suite=task["suite"], task_id=task["task_id"])
