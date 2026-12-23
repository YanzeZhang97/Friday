"""Scenes of a trial beyond the forms of Friday 1.0, on the Host's CPU scene world (options ``proposer.scene_forms`` and
``proposer.scene_account``; Friday 1.0.1).

A trial in the extended form is split (:func:`split`) into a *plain* trial, which passes the rules of
:mod:`friday_agent.cycle_five` unchanged and is realised by :func:`friday_agent.cycle_five.realise_placed`, and what those
rules do not know, which this module checks (:func:`findings`) and applies around the scene world (:class:`Extended`). No
simulator name and no coordinate leaves this module towards a role.

The forms (:data:`friday_one.methods.proposer.SCENE_FORMS`):

``aside``
    ``aside_cm`` on a side relation: the place is moved off the line through the middle of the reference, along the side,
    before the thing is brought toward it. The gap is measured as ever, from the first contact.
``over``
    ``over_cm`` on ``on``: the place is that far from the middle of the support. The scene stands only if the thing stays
    at rest on it, by the checks every placement has.
``opening``
    ``{"place": P, "relation": "part_moved", "share": s}``: a hinged or sliding part of a fixture is set, before anything is
    placed, at ``q = q0 + s (q1 - q0)``: ``q0`` where it stands at the start, ``q1`` the end of its travel farther from ``q0``. A
    part that does not stay there while the scene comes to rest is refused.
``sight``
    the relation ``toward_camera`` (beside the reference on the side of the scene camera), and :func:`seen_shares`: for each
    named thing, of the lines from the camera that would meet it if it stood alone, the share on which it is met first.
``at_lift``
    a slip from 0 cm carried (the registered perturbation takes it: ``moved_m`` 0).

**A thing set `on` a surface comes to rest on that surface** (:class:`Resting`; always, under every option). The scene world
knows of a surface the benchmark names on a fixture where its middle is, lowers the thing over it, and then checks that the thing
touches the *fixture*, whatever part of it: four surfaces of one closed fixture gave one scene under four names. The realised
scene is read instead: the middle of what bears the thing, each contact weighed by the force with which it holds the thing up,
lies in the region the benchmark names (:func:`_rest`). This is read of the thing as it stands and not from a look from above
before it is set, because the look is at one place: it cannot say where a thing moved off the middle, set over a half-open part,
or caught on an edge ends.

What a look from above can say is which surfaces are covered as a start stands. :func:`covered` tells it beforehand under
``proposer.scene_account`` (:func:`_covered_now`: the first part of a fixture met from straight above the middle lies above the
region); it refuses nothing.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from friday_agent import cycle_five
from friday_one import proposer_texts as texts

PART_MOVED, TOWARD_CAMERA = "part_moved", "toward_camera"
SIDES = ("left_of", "right_of", "in_front_of", "behind")
ASIDE_CM, OVER_CM, SHARE = (-15.0, 15.0), (-20.0, 20.0), (0.05, 1.0)
CAMERA = "agentview"  # the scene camera the perception tools show by default
PART_DRIFT = 0.02  # of its travel: a part that moves more while the scene comes to rest does not stay where it was set
COVER_FROM_M = 0.6  # looked at from so far above
FLAT_M, MARGIN_M, FLAT_MARGIN_M = 0.01, 0.005, 0.05  # a region lower than FLAT_M (half its height) is a mark, and its body's own top may lie up to FLAT_MARGIN_M off it
SIGHT_GRID = 9  # lines to a grid of so many points a side of the thing's box
SIGHT_HOPS = 12
ACROSS = {"left_of": (1.0, 0.0), "right_of": (1.0, 0.0), "in_front_of": (0.0, 1.0), "behind": (0.0, 1.0)}  # the robot's frame: x away from it, y to its left
ALONG = {"left_of": (0.0, 1.0), "right_of": (0.0, -1.0), "in_front_of": (-1.0, 0.0), "behind": (1.0, 0.0)}
SLIDE_STEP_M, SLIDE_FROM_M = 0.002, 0.05  # deploy/host/scene_world_pool.py


def _number(value: Any, bounds: tuple[float, float]) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and bounds[0] <= value <= bounds[1]


# ------------------------------------------------------------------------------ the form
def split(trial: Mapping[str, Any], forms: Sequence[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(plain, extra)``: the trial as the rules of 1.0 read it, and what they do not know. Only what an enabled form allows is
    taken out: a field of a form that is not enabled stays, and those rules refuse it as they always did.

    ``extra``: ``parts`` ``[(name, share)]``; ``placements`` ``{index in the plain trial: {"aside_cm" | "over_cm" |
    "toward_camera"}}``; ``index`` the place of each plain placement in the trial as asked."""
    plain = dict(trial)
    extra: dict[str, Any] = {"parts": [], "placements": {}, "index": []}
    asked = trial.get("placements")
    if isinstance(asked, list):
        kept: list[Any] = []
        for number, placement in enumerate(asked):
            if not isinstance(placement, Mapping):
                kept.append(placement)
                extra["index"].append(number)
                continue
            relation = placement.get("relation")
            if relation == PART_MOVED and "opening" in forms:
                extra["parts"].append((placement.get("place"), placement.get("share")))
                continue
            told, more = dict(placement), {}
            if relation == TOWARD_CAMERA and "sight" in forms:
                told["relation"], more["toward_camera"] = "behind", True
            if relation in SIDES and "aside" in forms and "aside_cm" in told:
                more["aside_cm"] = told.pop("aside_cm")
            if relation == "on" and "over" in forms and "over_cm" in told:
                more["over_cm"] = told.pop("over_cm")
            if more:
                extra["placements"][len(kept)] = more
            kept.append(told)
            extra["index"].append(number)
        plain["placements"] = kept
    during = trial.get("during")
    if "at_lift" in forms and isinstance(during, Mapping) and "slip" in during and _number(during.get("after_carried_cm"), (0.0, cycle_five.CARRIED_CM[0])):
        plain["during"] = {**during, "after_carried_cm": cycle_five.CARRIED_CM[0]}
    return plain, extra


def findings(trial: Any, operations: Any, forms: Sequence[str], parts: Sequence[str] = ()) -> list[str]:
    """What the rules say of one trial, extended forms included: :func:`friday_agent.cycle_five.trial_refusals` of its plain
    part, with the placements numbered as asked, and this module's checks. Static."""
    if not isinstance(trial, Mapping) or not forms:
        return cycle_five.trial_refusals(trial, operations)
    plain, extra = split(trial, forms)
    name, number = trial.get("name"), extra["index"]
    found = [re.sub(r"(?<=, placement )\d+(?=: )", lambda told: str(number[int(told.group()) - 1] + 1), text, count=1) for text in cycle_five.trial_refusals(plain, operations)]
    asked = trial.get("placements")
    asked = asked if isinstance(asked, list) else []
    if len(asked) > operations.max_operations >= len(plain.get("placements") or ()):
        found.append(f"trial `{name}`: `placements` is a list of at most {operations.max_operations}")
    named: list[Any] = []
    for index, placement in enumerate(asked):
        if not isinstance(placement, Mapping):
            continue
        said, relation = [], placement.get("relation")
        if relation == PART_MOVED and "opening" in forms:
            said += [f"`{key}` is not a field of a placement `{PART_MOVED}`" for key in sorted(set(placement) - {"place", "relation", "share"})]
            if placement.get("place") not in parts:
                said.append(f"`place` is one of {list(parts)}" if parts else "no part of a fixture of this task can be moved")
            elif placement["place"] in named:
                said.append("a part is moved once")
            named.append(placement.get("place"))
            if not _number(placement.get("share"), SHARE):
                said.append(f"`share` is a number from {SHARE[0]:g} to {SHARE[1]:g}")
        if relation in SIDES and "aside" in forms and "aside_cm" in placement and not _number(placement["aside_cm"], ASIDE_CM):
            said.append(f"`aside_cm` is a number from {ASIDE_CM[0]:g} to {ASIDE_CM[1]:g}")
        if relation == "on" and "over" in forms and "over_cm" in placement:
            over = placement["over_cm"]
            if not isinstance(over, Mapping) or set(over) != {"away", "left"} or not all(_number(value, OVER_CM) for value in over.values()):
                said.append(f'`over_cm` is {{"away": N, "left": N}}, each a number from {OVER_CM[0]:g} to {OVER_CM[1]:g}')
        found += [f"trial `{name}`, placement {index + 1}: {text}" for text in said]
    return list(dict.fromkeys(found))


# ------------------------------------------------------------------------------ the simulator's geometry (Host only)
def _sim(world: Any) -> tuple[Any, Any, Any]:
    sim = world.w.sim
    return sim, getattr(sim.model, "_model", sim.model), getattr(sim.data, "_data", sim.data)


def parts(world: Any) -> dict[str, tuple[int, float, float]]:
    """The hinged and sliding parts of the fixtures, by a public name (the fixture's, with the joint's own words):
    ``{name: (address of its position, low, high)}``."""
    import mujoco

    sim, model, _data = _sim(world)
    moving = (int(mujoco.mjtJoint.mjJNT_SLIDE), int(mujoco.mjtJoint.mjJNT_HINGE))
    found = {}
    for simulator_name, public in world.w.fixtures.items():
        for joint in range(model.njnt):
            name = sim.model.joint_id2name(joint) or ""
            low, high = (float(value) for value in model.jnt_range[joint])
            if name.startswith(simulator_name + "_") and int(model.jnt_type[joint]) in moving and high > low:
                found[f"{public} {name[len(simulator_name) + 1:].replace('_', ' ')}"] = (int(model.jnt_qposadr[joint]), low, high)
    return found


def _ray(model: Any, data: Any, origin: np.ndarray, direction: np.ndarray, group: np.ndarray | None) -> tuple[int, float]:
    import mujoco

    geom = np.array([-1], dtype=np.int32)
    far = mujoco.mj_ray(model, data, origin, direction, group, 1, -1, geom)
    return int(geom[0]), float(far)


def _margin(half: float) -> float:
    """How far off a region, up or down, the place that bears a thing may lie and still be the region's: a region with a height (the
    benchmark's ``in``) holds it; a flat one (its ``on``) is a mark in the body of the fixture, whose own top lies a little off it."""
    return MARGIN_M if half > FLAT_M else FLAT_MARGIN_M


def _covered_now(world: Any) -> dict[str, bool]:
    """Whether each surface is covered as the scene now stands: straight above its middle the first part of a fixture met from
    above (the robot and the movable things are passed through) lies above the region the benchmark names there
    (:func:`_margin`)."""
    sim, model, data = _sim(world)
    things = set(world.w.things.values())
    told = {}
    for name, (_owner, site) in world.surfaces.items():
        number = sim.model.site_name2id(site)
        middle, turn = np.array(data.site_xpos[number], dtype=float), np.array(data.site_xmat[number], dtype=float).reshape(3, 3)
        half = float(np.abs(turn[2]) @ np.array(model.site_size[number], dtype=float))
        at, height = np.array([middle[0], middle[1], middle[2] + COVER_FROM_M]), None
        for _hop in range(SIGHT_HOPS):
            geom, far = _ray(model, data, at, np.array([0.0, 0.0, -1.0]), None)
            if geom < 0:
                break
            if world.w.owner(geom) not in things | {"robot"}:
                height = at[2] - far
                break
            at = at - np.array([0.0, 0.0, far + 1e-4])
        told[name] = height is not None and height > middle[2] + half + _margin(half)
    return told


def covered(world: Any, starts: Sequence[str]) -> dict[str, list[str]]:
    """The surfaces of the task's fixtures that are covered from above, by name, with the starts at which they are."""
    found: dict[str, list[str]] = {}
    for start in starts:
        world.restore(start)
        for name, held in _covered_now(world).items():
            if held:
                found.setdefault(name, []).append(start)
    return found


def alike(world: Any, starts: Sequence[str]) -> dict[str, list[list[str]]]:
    """For each start, each group of things of one name but for its number, from the robot's left to its right."""
    groups: dict[str, list[str]] = {}
    for public in world.w.things.values():
        groups.setdefault(re.sub(r" \d+$", "", public), []).append(public)
    several = [group for group in groups.values() if len(group) > 1]
    told: dict[str, list[list[str]]] = {}
    for start in starts if several else ():
        world.restore(start)
        told[start] = [sorted(group, key=lambda thing: (-world.centre(thing)[1], world.centre(thing)[0])) for group in several]
    return told


def _camera(world: Any) -> np.ndarray | None:
    sim, _model, data = _sim(world)
    try:
        return np.array(data.cam_xpos[sim.model.camera_name2id(CAMERA)], dtype=float)
    except (KeyError, ValueError):
        return None


def camera_side(world: Any) -> str | None:
    """On which side of the table the scene camera stands, in the robot's directions; None when the task has no such camera."""
    at = _camera(world)
    if at is None:
        return None
    middle = (np.asarray(world.area[0]) + np.asarray(world.area[1])) / 2.0
    away, left = float(at[0] - middle[0]), float(at[1] - middle[1])
    if abs(away) >= abs(left):
        return texts.CAMERA_SIDES["beyond" if away > 0 else "near"]
    return texts.CAMERA_SIDES["left" if left > 0 else "right"]


def seen_shares(world: Any, state: Any, things: Sequence[str]) -> dict[str, float | None]:
    """Of each thing, in the saved ``state``: of the lines from the scene camera that would meet it if it stood alone, the share
    on which it is met before any other thing or fixture. The robot is left out. None when no line meets it. The geometry
    is the one a camera sees (group 1; the contact geometry is group 0)."""
    sim, model, data = _sim(world)
    sim.set_state_from_flattened(np.asarray(state, dtype=np.float64))
    sim.forward()
    at = _camera(world)
    if at is None:
        return {}
    seen_by_a_camera = np.array([0, 1, 0, 0, 0, 0], dtype=np.uint8)
    owners: dict[int, str] = {}

    def owner(geom: int) -> str:
        body = int(model.geom_bodyid[geom])
        if body not in owners:
            owners[body] = world.w.owner(geom)
        return owners[body]

    told: dict[str, float | None] = {}
    for thing in things:
        first = alone = 0
        for point in _box_points(model, data, world.w.geoms(world.w.sim_name[thing])):
            direction = (point - at) / np.linalg.norm(point - at)
            origin, hidden = at.copy(), False
            for _hop in range(SIGHT_HOPS):
                geom, far = _ray(model, data, origin, direction, seen_by_a_camera)
                if geom < 0:
                    break
                met = owner(geom)
                if met == thing:
                    alone += 1
                    first += not hidden
                    break
                hidden = hidden or met != "robot"
                origin = origin + direction * (far + 1e-4)
        told[thing] = None if not alone else first / alone
    return told


def _box_points(model: Any, data: Any, geoms: Sequence[int]) -> np.ndarray:
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for geom in geoms:
        centre, half = np.array(model.geom_aabb[geom][:3]), np.array(model.geom_aabb[geom][3:])
        turn, pos = np.array(data.geom_xmat[geom]).reshape(3, 3), np.array(data.geom_xpos[geom])
        middle, reach = pos + turn @ centre, np.abs(turn) @ half
        low, high = np.minimum(low, middle - reach), np.maximum(high, middle + reach)
    if not np.all(np.isfinite(low)):
        return np.zeros((0, 3))
    axes = [np.linspace(low[k], high[k], SIGHT_GRID) for k in range(3)]
    return np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)


# ------------------------------------------------------------------------------ the scene world with the extended forms
class Extended:
    """The scene world of one trial with what the plain rules do not know: its parts are moved right after each ``restore``, and
    a placement that carries an extended field is set here, by the steps of the scene world's own ``place``."""

    def __init__(self, world: Any, extra: Mapping[str, Any]) -> None:
        self._world, self._extra, self._count = world, extra, 0
        self._set: dict[str, tuple[int, float, float]] = {}
        self.part_drift: dict[str, float] = {}

    def __getattr__(self, name: str) -> Any:
        return getattr(self._world, name)

    def restore(self, start: str) -> None:
        self._world.restore(start)
        self._count, self._set = 0, {}
        if self._extra["parts"]:
            held = parts(self._world)
            sim, _model, data = _sim(self._world)
            for name, share in self._extra["parts"]:
                address, low, high = held[name]
                at = float(data.qpos[address])
                far = low if abs(low - at) > abs(high - at) else high
                value = at + float(share) * (far - at)
                self._set[name] = (address, value, high - low)
                data.qpos[address] = value
            sim.forward()

    def settle(self) -> None:
        self._world.settle()  # leaves the scene as it is saved
        if self._set:
            data = _sim(self._world)[2]
            self.part_drift = {name: abs(float(data.qpos[address]) - value) / travel for name, (address, value, travel) in self._set.items()}

    def place(self, operation: Mapping[str, Any]) -> dict[str, Any]:
        more = self._extra["placements"].get(self._count)
        self._count += 1
        if not more or operation["op"] not in ("beside", "on"):
            return self._world.place(operation)
        return _on(self._world, operation, more["over_cm"]) if operation["op"] == "on" else _beside(self._world, operation, more)


def _rest(world: Any, thing: str, surface: str) -> dict[str, Any]:
    """Where a thing that stands in the scene as it now is rests, against a surface the benchmark names on a fixture:
    ``{"on": the surface, "rests": "on" | "above" | "below" | "beside" | None, "from_its_middle_m": [x, y, z]}``. The place is the
    middle of the contacts that hold the thing up, weighed by how much each holds (at rest: under its centre of mass). None:
    nothing holds it up."""
    import mujoco

    sim, model, data = _sim(world)
    own = set(world.w.geoms(world.w.sim_name[thing]))
    held, place, force = 0.0, np.zeros(3), np.zeros(6)
    for number in range(int(data.ncon)):
        contact = data.contact[number]
        first, second = int(contact.geom1) in own, int(contact.geom2) in own
        if first == second:
            continue
        mujoco.mj_contactForce(model, data, number, force)
        up = float((np.array(contact.frame, dtype=float).reshape(3, 3).T @ force[:3])[2]) * (1.0 if second else -1.0)
        if up > 0.0:
            held, place = held + up, place + up * np.array(contact.pos, dtype=float)
    if held <= 0.0:
        return {"on": surface, "rests": None, "from_its_middle_m": None}
    site = sim.model.site_name2id(world.surfaces[surface][1])
    turn, size = np.array(data.site_xmat[site], dtype=float).reshape(3, 3), np.array(model.site_size[site], dtype=float)
    off = place / held - np.array(data.site_xpos[site], dtype=float)
    half, upright = float(np.abs(turn[2]) @ size), int(np.argmax(np.abs(turn[2])))
    aside = any(abs(float(turn[:, axis] @ off)) > size[axis] + MARGIN_M for axis in range(3) if axis != upright)
    rests = "above" if off[2] > half + _margin(half) else "below" if off[2] < -half - _margin(half) else "beside" if aside else "on"
    return {"on": surface, "rests": rests, "from_its_middle_m": [round(float(value), 4) for value in off]}


class Resting:
    """The scene world of one trial, whose ``facts`` say of a thing set `on` a surface the benchmark names on a fixture that it is
    not on what it was set on when it stands elsewhere (:func:`_rest`). A thing the scene world itself does not vouch for is left as
    it is told. ``found``: for each look at the facts, in order, where each such thing rests."""

    def __init__(self, world: Any) -> None:
        self._world, self._on = world, {}
        self.found: list[dict[str, dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        return getattr(self._world, name)

    def restore(self, start: str) -> None:
        self._world.restore(start)
        self._on = {}

    def place(self, operation: Mapping[str, Any]) -> dict[str, Any]:
        if operation["op"] == "on" and operation["of"] in self._world.surfaces:
            self._on[operation["thing"]] = operation["of"]
        elif operation["op"] != "turn":  # a turn leaves it where it stands
            self._on.pop(operation["thing"], None)
        return self._world.place(operation)

    def facts(self) -> dict[str, Any]:
        told = self._world.facts()
        things, found = dict(told["things"]), {}
        for thing, surface in self._on.items():
            rest, said = _rest(self._world, thing, surface), things[thing]
            vouched = bool(said.get("upright") and said.get("at_rest") and said.get("on_the_table_or_a_support") and not said.get("touches"))
            found[thing] = {**rest, "refused": vouched and rest["rests"] != "on"}
            if found[thing]["refused"]:
                things[thing] = {**said, "on_the_table_or_a_support": False}
        self.found.append(found)
        return {**told, "things": things}

    def told(self, name: str, realised: Mapping[str, Any]) -> dict[str, Any]:
        """The answer of :func:`friday_agent.cycle_five.realise_placed` on this world, with what was found in the place of its sentence
        that the thing is not on what it is set on, and ``rests``: where each thing rests at the last place tried."""
        def said(refusals: Sequence[str], found: Mapping[str, Mapping[str, Any]]) -> list[str]:
            instead = {f"trial `{name}`: the {thing} is not on the table or on the thing it is set on": f"trial `{name}`: " + texts.rests_elsewhere(thing, rest["on"], rest["rests"])
                       for thing, rest in found.items() if rest["refused"]}
            return [instead.get(text, text) for text in refusals]

        tried = [{**attempt, "refusals": said(attempt["refusals"], found)} for attempt, found in zip(realised.get("tried") or (), self.found, strict=False)]
        answer = {**realised, "tried": tried, "rests": {thing: {key: rest[key] for key in ("on", "rests", "from_its_middle_m")}
                                                        for thing, rest in (self.found[len(tried) - 1] if tried else {}).items()}}
        if tried and tried[-1]["refusals"]:  # no place stood
            answer["refusals"] = cycle_five.refusal_account(name, tried)
        return answer


def _turned(quat: Any, degrees: float) -> np.ndarray:
    half = math.radians(degrees) / 2.0
    c, s, (w, x, y, z) = math.cos(half), math.sin(half), np.array(quat, dtype=float)
    return np.array([c * w - s * z, c * x - s * y, c * y + s * x, c * z + s * w])


def _stood(world: Any, operation: Mapping[str, Any]) -> tuple[str, str, np.ndarray, np.ndarray, float, np.ndarray]:
    """The thing held over where it stands, turned as asked: ``(thing, its simulator name, origin, quat, turn, from its origin
    to the middle of its outline)``."""
    thing, turn = operation["thing"], float(operation.get("turn_deg") or 0.0)
    name = world.w.sim_name[thing]
    origin, quat = world.w.pos(name)[:2].copy(), _turned(world.w.quat(name), turn)
    world._hover(thing, origin, quat)
    return thing, name, origin, quat, turn, world._middle(thing) - origin


def _placed(world: Any, thing: str, support: str, middle: np.ndarray, shift: np.ndarray, quat: np.ndarray, turn: float, **told: Any) -> dict[str, Any]:
    xy = middle - shift
    rise = world._lower(thing, xy, quat)
    world.placed[thing] = {"on": support, "xy": [float(xy[0]), float(xy[1])], "middle_of_outline_xy": [float(middle[0]), float(middle[1])], "turn_deg": turn,
                           "set_above_table_height_m": round(float(rise), 4), "by_outline": True, **told}
    return world.placed[thing]


def _on(world: Any, operation: Mapping[str, Any], over_cm: Mapping[str, float]) -> dict[str, Any]:
    """The scene world's ``on`` with the place moved off the middle of the support."""
    thing, name, origin, quat, turn, shift = _stood(world, operation)
    over, support = world._target(operation["of"])
    centre_of_mass = np.array(world.w.sim.data.subtree_com[world.w.body(name)][:2], dtype=float) - origin
    offset = np.array([float(over_cm["away"]), float(over_cm["left"])]) / 100.0
    return _placed(world, thing, support, over + offset + shift - centre_of_mass, shift, quat, turn, over_m=[float(offset[0]), float(offset[1])])


def _beside(world: Any, operation: Mapping[str, Any], more: Mapping[str, Any]) -> dict[str, Any]:
    """The scene world's ``beside`` along any direction and off the line of the reference's middle: from clear of the reference
    toward it in the scene world's steps until the first contact, then back by the gap."""
    thing, name, _origin, quat, turn, shift = _stood(world, operation)
    low, high = (np.array(side, dtype=float) for side in world.w.outline(world.w.sim_name[operation["of"]]))
    mine_low, mine_high = (np.array(side, dtype=float) for side in world.w.outline(name))
    across, aside = (low + high) / 2.0, np.zeros(2)
    if more.get("toward_camera"):
        along = np.asarray(_camera(world))[:2] - across
        along = along / np.linalg.norm(along)
    else:
        along = np.array(ALONG[operation["direction"]])
        aside = np.array(ACROSS[operation["direction"]]) * float(more.get("aside_cm") or 0.0) / 100.0
    half = float(np.abs(along) @ (mine_high - mine_low)) / 2.0
    edge = float(along @ np.where(along > 0, high, low))
    start = across - along * (along @ across) + along * (edge + half + SLIDE_FROM_M) + aside
    slid, contact = 0.0, None
    while slid <= SLIDE_FROM_M + 2.0 * half + float(np.abs(along) @ (high - low)):
        if not world._clear(thing, start - along * slid - shift, quat):
            contact = slid
            break
        slid += SLIDE_STEP_M
    touching = start - along * ((contact - SLIDE_STEP_M) if contact is not None else SLIDE_FROM_M)
    return _placed(world, thing, "table", touching + along * float(operation["gap_m"]), shift, quat, turn, first_contact_found=contact is not None,
                   gap_m=float(operation["gap_m"]), aside_m=[float(aside[0]), float(aside[1])])


# ------------------------------------------------------------------------------ a trial's scene
def realise(world: Any, trial: Mapping[str, Any], *, forms: Sequence[str] = (), ladder: Mapping[str, Sequence[float]] | None = None) -> dict[str, Any]:
    """The scene of one trial: :func:`friday_agent.cycle_five.realise_placed` of its plain part, with its form of answer. A trial that
    sets nothing on a surface the benchmark names on a fixture and uses no form beyond those of 1.0 is that function's alone. One
    that does is realised on :class:`Resting`, and its answer has ``rests`` (the audit reads a recorded trial of 1.0 with it)."""
    plain, extra = split(trial, forms)
    name = str(trial.get("name"))
    surfaces = getattr(world, "surfaces", None) or {}
    named = any(isinstance(one, Mapping) and one.get("relation") == "on" and one.get("of") in surfaces for one in plain.get("placements") or ())
    held = Extended(world, extra) if extra["parts"] or extra["placements"] else None
    under = world if held is None else held
    resting = Resting(under) if named else None
    told = cycle_five.realise_placed(under if resting is None else resting, plain, ladder=dict(ladder or {}))
    if resting is not None:
        told = resting.told(name, told)
    if held is None:
        return told
    loose = [part for part, drift in held.part_drift.items() if drift > PART_DRIFT]
    if loose and not told["refusals"]:
        told = {**told, "refusals": cycle_five.refusal_account(name, [{"refusals": [f"trial `{name}`: " + texts.PART_LOOSE.format(part=part) for part in loose]}])}
    return {**told, "extended": {"parts": extra["parts"], "placements": {str(key): value for key, value in extra["placements"].items()}, "part_drift": held.part_drift}}


def sight(world: Any, trial: Mapping[str, Any], realised: Mapping[str, Any]) -> tuple[list[str], dict[str, float | None]]:
    """What a scene check says of the scene camera's line of sight to the things a trial names, and the shares."""
    if realised.get("refusals") or realised.get("state") is None:
        return [], {}
    movable = set(world.w.things.values())
    named: list[str] = []
    for placement in trial.get("placements") or ():
        of = placement.get("of")
        for thing in (placement.get("place"), *(of if isinstance(of, list) else [of])):
            if thing in movable and thing not in named:
                named.append(thing)
    shares = seen_shares(world, realised["state"], named)
    return [texts.SEEN.format(thing=thing, share=10 * round(10 * share)) if share is not None else texts.NOT_IN_SIGHT.format(thing=thing) for thing, share in shares.items()], shares


# ------------------------------------------------------------------------------ the account of the forms
def account(operations: Any, *, covered_at: Mapping[str, Sequence[str]], alike_at: Mapping[str, Sequence[Sequence[str]]], side: str | None, margin_cm: float = 10.0) -> list[str]:
    """What ``scene_ops`` also says under ``proposer.scene_account`` ``full``: the account of framework 0.52.0
    (``cycle_five.SCENES_SECTION_2``, ``DURING_SECTION``) in short sentences, and what of this task's scenes no form shows."""
    def cm(values: Sequence[float]) -> str:
        return ", ".join(f"{100 * value:g}" for value in values)

    lifted = f"{100 * cycle_five.LIFTED_M:g}"
    told = [texts.OUTLINE, texts.ON, texts.BESIDE, texts.DISTANCES.format(near=cm(cycle_five.NEAR_GAP_M), apart=cm(cycle_five.APART_GAP_M)),
            texts.BETWEEN.format(between=", ".join(f"{value:g}" for value in cycle_five.BETWEEN)), texts.TURN, texts.AREA.format(margin=f"{margin_cm:g}")]
    if operations.during:
        told += [texts.SHIFT, texts.MOMENTS.format(lifted=lifted), texts.SLIP.format(lifted=lifted), texts.MOVED_BY_THE_HOST]
    told += [texts.COVERED.format(surface=surface, starts=", ".join(starts)) for surface, starts in sorted(covered_at.items())]
    told += [texts.ALIKE.format(start=start, names=", ".join(group)) for start, groups in alike_at.items() for group in groups]
    if side is not None:
        told.append(texts.CAMERA.format(side=side))
    return told


def forms_account(forms: Sequence[str]) -> list[str]:
    """The sentences of the enabled forms, in the order of the forms."""
    said = {"aside": texts.ASIDE.format(low=f"{ASIDE_CM[0]:g}", high=f"{ASIDE_CM[1]:g}"), "over": texts.OVER.format(low=f"{OVER_CM[0]:g}", high=f"{OVER_CM[1]:g}"),
            "opening": texts.OPENING, "sight": texts.SIGHT, "at_lift": texts.AT_LIFT.format(lifted=f"{100 * cycle_five.LIFTED_M:g}")}
    return [text for form, text in said.items() if form in forms]


__all__ = ["CAMERA", "Extended", "PART_MOVED", "Resting", "TOWARD_CAMERA", "account", "alike", "camera_side", "covered", "findings", "forms_account", "parts", "realise", "seen_shares",
           "sight", "split"]
