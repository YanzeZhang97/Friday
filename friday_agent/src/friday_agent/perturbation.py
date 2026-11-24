"""A registered perturbation of an episode: one thing the host does to the scene while a program runs. Host-only.

The user's instruction of 2026-11-15 (item 4) asks for one situation that
exercises a recovery branch of a frozen bundle "through an observable
execution failure". A start state alone does not make an execution fail at a
chosen point, so a situation may carry a perturbation: a small specification,
registered before any result, of one thing the host does once, when a
condition on the simulator's state holds.

Five kinds exist.

``carried_object_set_down``. When the named object has risen by at least
``lifted_m`` above its height at the start of the episode and has moved at
least ``moved_m`` horizontally from where it started, it is taken out of
whatever carries it and set standing on the surface it started on: at its
height and orientation of the start, at rest, ``offset_xy`` away from the point
below it. For a program this is a carried object that slipped out of the hand
and came to stand below: its gripper closes on nothing, and its next look
shows the object on the table.

``standing_object_shifted`` (framework 0.10.0; the user's follow-up
instruction of 2026-11-15, item 6: a positive control with a genuine,
unintended displacement of an object). At the first native step from
``at_native_step`` on at which the named object stands where nothing lifts it
(its height within :data:`STANDING_TOLERANCE_M` of the height it started at)
and is at rest (slower than :data:`REST_SPEED_M_S`), it is moved by
``offset_xy`` on the surface it stands on, keeping the height and the
orientation it has at that moment, and left at rest. The object really is
somewhere else afterwards; no program moved it. For a program and its monitor
this is a thing that was displaced while nothing handled it: the next look
shows it away from where it stood.

``standing_object_shifted_in_motion`` (framework 0.14.0; the user's
instruction of 2026-11-16, item 7: a case that requires a response to a
change during execution). At the first native step at which the robot's hand
(the body :data:`HAND_BODY`) is at least ``after_hand_travel_m`` away, in a
straight line, from where it was at the start of the episode, and the named
object stands where nothing lifts it and is at rest (the two tests of
``standing_object_shifted``), the object is moved by ``offset_xy`` on the
surface it stands on, keeping the height and the orientation it has at that
moment, and left at rest. Both hold at that one step: a step at which the
hand is back within that distance is not one. The condition is on where the
hand is and not on a step, so the change comes while a motion of the robot is
under way, whatever step that motion starts at. For a program and its monitor
this is a thing that was displaced while the arm was moving toward its work,
and nothing tells them when.

``standing_object_shifted_on_approach`` (framework 0.15.0; the user's
instruction of 2026-11-16, about 19:25 CST, item 2: "a relevant change occurs
while the shared skill is executing, after its last relevant check"). At the
first native step at which the robot's hand (the body :data:`HAND_BODY`) is
within ``within_m``, in a straight line, of the thing named ``approached``
(the position of its free joint, where the simulator has the thing's own
origin), and the named object stands where nothing lifts it and is at rest
(the two tests of ``standing_object_shifted``), the object is moved by
``offset_xy`` on the surface it stands on, keeping the height and the
orientation it has at that moment, and left at rest. ``approached`` can be
the object itself: the thing the hand is coming for is then displaced as the
hand comes down on it. It can be another thing: something else is then
displaced at that same moment, which is what a control needs. The condition
is on where the hand is relative to a thing, and not on a step or on how far
the hand is from its start: the change comes at the same point of an approach
whatever a program did before it, so that two bundles meet it at the same
point of their own work. A hand that is within that distance when the program
starts meets the condition at once: a registration chooses a distance the
hand reaches only on its approach, and its check on the simulator shows the
step. For a program and its monitor this is a thing that was displaced when
the hand was about to take hold of something, after whatever the program
looked at on its way.

``standing_object_shifted_after_lift`` (framework 0.21.0; the user's
instruction of 2026-11-21, 20:23 CST, PROJECT.md D62, item 4: "The chosen
destination becomes occupied after pickup"). At the first native step at
which the thing named ``lifted`` has risen at least ``lifted_m`` above its
height at the start of the episode, and the named object stands where nothing
lifts it and is at rest (the two tests of ``standing_object_shifted``), the
object is moved by ``offset_xy`` on the surface it stands on, keeping the
height and the orientation it has at that moment, and left at rest. The
object is never the thing that is taken up. ``also`` names up to three more
standing things, each with its own offset: all are moved at that same step,
once each of them stands at rest, so that a registration can make a region
occupied and not only a point. The condition is on the thing a
hand takes up and not on a step, a skill or a program: the change comes after
the pickup whatever a program did before it, so that two bundles meet it at
the same point of their own work. A registration chooses the offset from where
the object stands at the start, so that it ends where the registration says
(for instance, on the place a bundle chose for the thing it took up); the
host's record keeps where it was before and after.

``standing_objects_shifted_in_motion`` (framework 0.26.0; the user's
instruction of 2026-11-23, PROJECT.md D65: a hand-off condition in which
"none of the earlier placement alternatives for that object remains
feasible"). ``standing_object_shifted_in_motion`` with the ``also`` of a
shift after a lift: at the first native step at which the hand is at least
``after_hand_travel_m`` from where it was at the start of the episode and the
named object and every thing of ``also`` stand at rest, the object is moved
by ``offset_xy`` and each of up to three more standing things by its own
offset, all at that one step, so that a registration can make a region
occupied while a thing is being carried and not only a point. A file of the
earlier kind is what it was: it has no ``also`` and moves one thing.

The condition is read from the simulator's state and the change is made in
it. Both are the host's. Nothing of a perturbation reaches a role, a program,
a monitor or a public record: a program learns of it only through what its
cameras and its gripper show afterwards. The host's record keeps the native
step at which it was applied and what it changed. The host's evaluation of the
effects on objects then holds a descent of that object which no program
caused; a report that uses it says so.

The start of the episode is the state the program starts in: the native step
that ends the settle steps of the reset. The simulator sets movable things a
little above the surface they start on and lets them come down during those
steps (a check on the real simulator, 2026-11-15: 5.8 cm in the first steps),
so a pose read earlier is not where the object stands. Where the hand is at
the start is read at that same step, and only for the kind that waits for its
travel. The first two kinds read nothing of the hand; the fourth reads where
the hand is at every step after the start, and nothing of where it started.

A perturbation is part of the configuration of a run, like its start: it is
not part of the bundle, and the bundle hash does not change with it.
"""

from __future__ import annotations

import dataclasses
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

KINDS = (
    "carried_object_set_down",
    "standing_object_shifted",
    "standing_object_shifted_in_motion",
    "standing_object_shifted_on_approach",
    "standing_object_shifted_after_lift",
    "standing_objects_shifted_in_motion",
)
FREE_JOINT_SUFFIX = "_joint0"  # the name the simulator gives the free joint of a movable object
HAND_BODY = "gripper0_eef"  # the body of the robot's hand; its position is read by its name
# What a registered file holds, by kind: exactly these entries.
_FIELDS_OF = {
    "carried_object_set_down": ("kind", "object", "lifted_m", "moved_m", "offset_xy", "note"),
    "standing_object_shifted": ("kind", "object", "at_native_step", "offset_xy", "note"),
    "standing_object_shifted_in_motion": ("kind", "object", "after_hand_travel_m", "offset_xy", "note"),
    "standing_object_shifted_on_approach": ("kind", "object", "approached", "within_m", "offset_xy", "note"),
    "standing_object_shifted_after_lift": ("kind", "object", "lifted", "lifted_m", "offset_xy", "also", "note"),
    "standing_objects_shifted_in_motion": ("kind", "object", "after_hand_travel_m", "offset_xy", "also", "note"),
}
_NEAR_ONLY = "only a shift on approach names a thing the hand comes near and a distance to it"
_LIFT_ONLY = "only a shift after a lift names a thing taken up, and only it and a shift of several things in motion name more things to move"
MAX_ALSO = 3  # more things a shift after a lift, or a shift of several things in motion, moves at the same step
IN_MOTION_KINDS = ("standing_object_shifted_in_motion", "standing_objects_shifted_in_motion")  # on the travel of the hand
ALSO_KINDS = ("standing_object_shifted_after_lift", "standing_objects_shifted_in_motion")  # these move more things at that step
STANDING_TOLERANCE_M = 0.01  # a standing object is at the height it started at, within this
REST_SPEED_M_S = 0.05  # and slower than this


@dataclasses.dataclass(frozen=True)
class PerturbationSpec:
    """What is registered: the kind, the object, the condition and the offset, with a note of what it is for.

    The condition is ``lifted_m`` and ``moved_m`` for a carried object that is
    set down, ``at_native_step`` for a standing object that is shifted,
    ``after_hand_travel_m`` for a standing object that is shifted in motion, and
    ``approached`` with ``within_m`` for a standing object that is shifted on
    approach; an entry of another kind is None.
    """

    kind: str
    object: str
    lifted_m: float | None
    moved_m: float | None
    offset_xy: tuple[float, float]
    note: str
    at_native_step: int | None = None
    after_hand_travel_m: float | None = None
    approached: str | None = None
    within_m: float | None = None
    lifted: str | None = None  # the thing taken up, for a shift after a lift (0.21.0)
    also: tuple[tuple[str, tuple[float, float]], ...] = ()  # more standing things moved at that step, each with its offset

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"the kind of a perturbation is one of: {', '.join(KINDS)}")
        if type(self.object) is not str or not self.object or not all(part.isalnum() for part in self.object.split("_")):
            raise ValueError("a perturbation names its object by letters, digits and '_'")
        named_near = self.approached is not None or self.within_m is not None
        if (self.kind != "standing_object_shifted_after_lift" and self.lifted is not None) or (self.kind not in ALSO_KINDS and self.also != ()):
            raise ValueError(_LIFT_ONLY)
        if self.kind in ALSO_KINDS:
            taken = self.lifted
            if self.kind == "standing_object_shifted_after_lift":
                if type(taken) is not str or not taken or not all(part.isalnum() for part in taken.split("_")):
                    raise ValueError("a shift after a lift names the thing taken up by letters, digits and '_'")
                if taken == self.object:
                    raise ValueError("the object of a shift after a lift stands: it is not the thing taken up")
            if not isinstance(self.also, tuple) or len(self.also) > MAX_ALSO:
                raise ValueError(f"also names at most {MAX_ALSO} more things, each with its offset")
            moved = [self.object]
            for entry in self.also:
                if not isinstance(entry, tuple) or len(entry) != 2:
                    raise ValueError("an entry of also is a thing and its offset")
                name, offset = entry
                if type(name) is not str or not name or not all(part.isalnum() for part in name.split("_")):
                    raise ValueError("also names a thing by letters, digits and '_'")
                if name == taken or name in moved:
                    raise ValueError("a thing of also stands and is moved once: not the thing taken up, not another of the things moved")
                if not isinstance(offset, tuple) or len(offset) != 2 or any(type(value) not in (int, float) or not math.isfinite(value) for value in offset):
                    raise ValueError("the offset of a thing of also is two numbers of metres")
                moved.append(name)
        if self.kind == "standing_object_shifted_after_lift":
            rise = self.lifted_m
            if type(rise) not in (int, float) or not math.isfinite(rise) or rise <= 0:
                raise ValueError("lifted_m is a number of metres greater than 0")
            if self.at_native_step is not None or self.moved_m is not None or self.after_hand_travel_m is not None or named_near:
                raise ValueError(
                    "a standing object is shifted after a lift when another thing has been taken up, "
                    "not at a step, on the travel of the hand, near a thing or on its own pose"
                )
        elif self.kind == "carried_object_set_down":
            for name in ("lifted_m", "moved_m"):
                value = getattr(self, name)
                if type(value) not in (int, float) or not math.isfinite(value):
                    raise ValueError(f"{name} is a number of metres")
            if self.at_native_step is not None:
                raise ValueError("a carried object is set down on a condition of its pose, not at a step")
            if self.after_hand_travel_m is not None:
                raise ValueError("a carried object is set down on a condition of its pose, not on the travel of the hand")
            if named_near:
                raise ValueError(_NEAR_ONLY)
        elif self.kind == "standing_object_shifted":
            if type(self.at_native_step) is not int or self.at_native_step < 1:
                raise ValueError("at_native_step is a native step of the episode, an integer of at least 1")
            if self.lifted_m is not None or self.moved_m is not None:
                raise ValueError("a standing object is shifted at a step, not on a condition of its pose")
            if self.after_hand_travel_m is not None:
                raise ValueError("a standing object is shifted at a step, not on the travel of the hand")
            if named_near:
                raise ValueError(_NEAR_ONLY)
        elif self.kind in IN_MOTION_KINDS:
            travel = self.after_hand_travel_m
            if type(travel) not in (int, float) or not math.isfinite(travel) or travel <= 0:
                raise ValueError("after_hand_travel_m is a number of metres greater than 0")
            if self.at_native_step is not None or self.lifted_m is not None or self.moved_m is not None:
                raise ValueError("a standing object is shifted in motion on the travel of the hand, not at a step or on a condition of its pose")
            if named_near:
                raise ValueError(_NEAR_ONLY)
        else:
            near = self.approached
            if type(near) is not str or not near or not all(part.isalnum() for part in near.split("_")):
                raise ValueError("a shift on approach names the thing the hand comes near by letters, digits and '_'")
            within = self.within_m
            if type(within) not in (int, float) or not math.isfinite(within) or within <= 0:
                raise ValueError("within_m is a number of metres greater than 0")
            if self.at_native_step is not None or self.lifted_m is not None or self.moved_m is not None or self.after_hand_travel_m is not None:
                raise ValueError(
                    "a standing object is shifted on approach when the hand comes near a thing, "
                    "not at a step, on the travel of the hand or on a condition of its pose"
                )
        offset = self.offset_xy
        if len(offset) != 2 or any(type(value) not in (int, float) or not math.isfinite(value) for value in offset):
            raise ValueError("offset_xy is two numbers of metres")
        if type(self.note) is not str or not self.note.strip():
            raise ValueError("a perturbation says what it is for")

    @classmethod
    def from_mapping(cls, mapping: Any) -> PerturbationSpec:
        if not isinstance(mapping, Mapping):
            raise ValueError(f"a perturbation is exactly: {', '.join(_FIELDS_OF[KINDS[0]])}")
        kind = mapping.get("kind")
        fields = _FIELDS_OF.get(kind) if isinstance(kind, str) else None
        if fields is None:
            if any(set(mapping) == set(names) for names in _FIELDS_OF.values()):
                raise ValueError(f"the kind of a perturbation is one of: {', '.join(KINDS)}")
            raise ValueError(f"a perturbation is exactly: {', '.join(_FIELDS_OF[KINDS[0]])}")
        if set(mapping) != set(fields):
            raise ValueError(f"a perturbation is exactly: {', '.join(fields)}")
        offset = mapping["offset_xy"]
        if not isinstance(offset, list | tuple):
            raise ValueError("offset_xy is two numbers of metres")
        also: tuple[tuple[str, tuple[float, float]], ...] = ()
        if "also" in fields:
            listed = mapping["also"]
            if not isinstance(listed, list):
                raise ValueError("also is a list of things to move, each with its offset")
            entries = []
            for item in listed:
                if not isinstance(item, Mapping) or set(item) != {"object", "offset_xy"} or not isinstance(item["offset_xy"], list | tuple):
                    raise ValueError("an entry of also is exactly: object, offset_xy")
                entries.append((item["object"], tuple(item["offset_xy"])))
            also = tuple(entries)
        return cls(
            kind=mapping["kind"],
            object=mapping["object"],
            lifted_m=mapping.get("lifted_m"),
            moved_m=mapping.get("moved_m"),
            offset_xy=tuple(offset),
            note=mapping["note"],
            at_native_step=mapping.get("at_native_step"),
            after_hand_travel_m=mapping.get("after_hand_travel_m"),
            approached=mapping.get("approached"),
            within_m=mapping.get("within_m"),
            lifted=mapping.get("lifted"),
            also=also,
        )

    def to_mapping(self) -> dict[str, Any]:
        told = {**dataclasses.asdict(self), "offset_xy": list(self.offset_xy)}
        told["also"] = [{"object": name, "offset_xy": list(offset)} for name, offset in self.also]
        return {name: told[name] for name in _FIELDS_OF[self.kind]}


def load_spec(path: Path | str) -> PerturbationSpec:
    """The perturbation a registered file describes; ``ValueError`` when it is not one."""
    try:
        mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"the perturbation is not JSON: {error}") from error
    return PerturbationSpec.from_mapping(mapping)


def _hand_position(sim: Any) -> np.ndarray:
    """Where the robot's hand is: the position of :data:`HAND_BODY` as the simulator has it, three numbers of metres."""
    position = np.array(sim.data.get_body_xpos(HAND_BODY), dtype=np.float64, copy=True)
    if position.shape != (3,) or not bool(np.isfinite(position).all()):
        raise ValueError("the hand has no position")
    return position


class Perturbation:
    """One registered perturbation during one episode. The gate calls it after every native step."""

    def __init__(self, spec: PerturbationSpec, *, settle_steps: int = 0) -> None:
        if type(settle_steps) is not int or settle_steps < 0:
            raise ValueError("settle_steps is the number of settle steps of the reset")
        self.spec = spec
        self.settle_steps = settle_steps
        self._start: np.ndarray | None = None
        self._hand_start: np.ndarray | None = None  # read for a shift in motion only
        self._lifted_start: np.ndarray | None = None  # read for a shift after a lift only
        self._also_start: dict[str, np.ndarray] = {}  # and where its further things stand
        self.applied: dict[str, Any] | None = None
        self.error: str | None = None

    def start_episode(self) -> None:
        """A reset came: the pose the object starts from, and where the hand starts, are read again at the next step."""
        self._start = None
        self._hand_start = None
        self._lifted_start = None
        self._also_start = {}
        self.applied = None
        self.error = None

    def after_step(self, inner: Any, native_step: int) -> dict[str, Any] | None:
        """Look at the simulator after a native step and apply the perturbation when its condition holds, once.

        Returns what was done, for the host's row of that step, or None. What
        fails here is told by the type of the exception and the perturbation
        then counts as not applied: an episode does not end on it.
        """
        if self.applied is not None or self.error is not None:
            return None
        try:
            return self._look(inner, native_step)
        except Exception as error:  # noqa: BLE001 - the host's own intervention must not end the episode
            self.error = type(error).__name__
            return {"error": self.error}

    def _look(self, inner: Any, native_step: int) -> dict[str, Any] | None:
        sim = inner.sim
        joint = self.spec.object + FREE_JOINT_SUFFIX
        address = sim.model.get_joint_qpos_addr(joint)
        first, end = address if isinstance(address, tuple) else (address, address + 1)
        if end - first != 7:
            raise ValueError("the object has no free joint")
        pose = np.array(sim.data.qpos[first:end], dtype=np.float64, copy=True)
        in_motion = self.spec.kind in IN_MOTION_KINDS
        on_approach = self.spec.kind == "standing_object_shifted_on_approach"
        after_lift = self.spec.kind == "standing_object_shifted_after_lift"
        with_others = self.spec.kind in ALSO_KINDS
        if self._start is None:
            # Where the object stands when the program starts: after the settle steps of the reset.
            if native_step >= max(1, self.settle_steps):
                if in_motion:
                    self._hand_start = _hand_position(sim)  # and where the hand is then; no other kind reads it
                if after_lift:
                    self._lifted_start = self._free_pose(sim, self.spec.lifted)  # and where the thing to be taken up stands
                if with_others:
                    self._also_start = {name: self._free_pose(sim, name) for name, _ in self.spec.also}
                self._start = pose
            return None
        start = self._start
        rise = float(pose[2] - start[2])
        moved = float(math.hypot(pose[0] - start[0], pose[1] - start[1]))
        velocity = sim.model.get_joint_qvel_addr(joint)
        v_first, v_end = velocity if isinstance(velocity, tuple) else (velocity, velocity + 1)
        travel: float | None = None
        distance: float | None = None
        lifted_rise: float | None = None
        if self.spec.kind == "carried_object_set_down":
            if rise < self.spec.lifted_m or moved < self.spec.moved_m:
                return None
            target = start.copy()  # the height and the orientation it started with
        else:
            if in_motion:
                travel = float(np.linalg.norm(_hand_position(sim) - self._hand_start))
                if travel < self.spec.after_hand_travel_m:
                    return None  # the hand is not that far from where it started, at this step
            elif on_approach:
                near = pose[:3]  # the object itself, unless another thing is the approached one
                if self.spec.approached != self.spec.object:
                    near_address = sim.model.get_joint_qpos_addr(self.spec.approached + FREE_JOINT_SUFFIX)
                    near_first = near_address[0] if isinstance(near_address, tuple) else near_address
                    near = np.array(sim.data.qpos[near_first : near_first + 3], dtype=np.float64, copy=True)
                distance = float(np.linalg.norm(_hand_position(sim) - near))
                if distance > self.spec.within_m:
                    return None  # the hand is not that near the approached thing, at this step
            elif after_lift:
                lifted_rise = float(self._free_pose(sim, self.spec.lifted)[2] - self._lifted_start[2])
                if lifted_rise < self.spec.lifted_m:
                    return None  # the other thing has not been taken up that far, at this step
            elif native_step < self.spec.at_native_step:
                return None
            speed = float(np.linalg.norm(np.asarray(sim.data.qvel[v_first : v_first + 3], dtype=np.float64)))
            if abs(rise) > STANDING_TOLERANCE_M or speed > REST_SPEED_M_S:
                return None  # something lifts it or it moves: the shift waits for a step at which it stands at rest
            if with_others and not all(self._stands_at_rest(sim, name) for name, _ in self.spec.also):
                return None  # every thing moved at this step stands at rest, or the shift waits
            target = pose.copy()  # the height and the orientation it has now
        target[0] = pose[0] + self.spec.offset_xy[0]
        target[1] = pose[1] + self.spec.offset_xy[1]
        sim.data.qpos[first:end] = target
        sim.data.qvel[v_first:v_end] = 0.0
        also_told = []
        for name, offset in self.spec.also if with_others else ():
            other_first, other_end, other_v_first, other_v_end = self._addresses(sim, name)
            before = np.array(sim.data.qpos[other_first:other_end], dtype=np.float64, copy=True)
            after = before.copy()
            after[0] = before[0] + offset[0]
            after[1] = before[1] + offset[1]
            sim.data.qpos[other_first:other_end] = after
            sim.data.qvel[other_v_first:other_v_end] = 0.0
            also_told.append({"object": name, "pose_before": [float(value) for value in before], "pose_after": [float(value) for value in after]})
        sim.forward()
        self.applied = {
            "kind": self.spec.kind,
            "object": self.spec.object,
            "native_step": int(native_step),
            "rise_m": rise,
            "moved_m": moved,
            "pose_before": [float(value) for value in pose],
            "pose_after": [float(value) for value in target],
        }
        if travel is not None:
            self.applied["hand_travel_m"] = travel  # how far the hand was from its start at the step of the change
        if distance is not None:
            self.applied["approached"] = self.spec.approached
            self.applied["hand_distance_m"] = distance  # how far the hand was from the approached thing at that step
        if lifted_rise is not None:
            self.applied["lifted"] = self.spec.lifted
            self.applied["lifted_rise_m"] = lifted_rise  # how far the thing taken up had risen at the step of the change
        if with_others:
            self.applied["also"] = also_told  # the further things moved at that step, each before and after
        return dict(self.applied)

    @staticmethod
    def _addresses(sim: Any, name: str) -> tuple[int, int, int, int]:
        """Where the free joint of the thing named ``name`` is in the positions and in the velocities of the simulator."""
        address = sim.model.get_joint_qpos_addr(name + FREE_JOINT_SUFFIX)
        first, end = address if isinstance(address, tuple) else (address, address + 1)
        velocity = sim.model.get_joint_qvel_addr(name + FREE_JOINT_SUFFIX)
        v_first, v_end = velocity if isinstance(velocity, tuple) else (velocity, velocity + 1)
        if end - first != 7 or v_end - v_first != 6:
            raise ValueError("the thing has no free joint")
        return first, end, v_first, v_end

    def _stands_at_rest(self, sim: Any, name: str) -> bool:
        """Whether a further thing of a shift after a lift stands where it stood at the start (in height) and is at rest."""
        first, end, v_first, _ = self._addresses(sim, name)
        rise = float(sim.data.qpos[first + 2] - self._also_start[name][2])
        speed = float(np.linalg.norm(np.asarray(sim.data.qvel[v_first : v_first + 3], dtype=np.float64)))
        return abs(rise) <= STANDING_TOLERANCE_M and speed <= REST_SPEED_M_S

    @staticmethod
    def _free_pose(sim: Any, name: str) -> np.ndarray:
        """The pose (position and orientation, seven numbers) of the free joint of the thing named ``name``."""
        address = sim.model.get_joint_qpos_addr(name + FREE_JOINT_SUFFIX)
        first, end = address if isinstance(address, tuple) else (address, address + 1)
        if end - first != 7:
            raise ValueError("the thing has no free joint")
        return np.array(sim.data.qpos[first:end], dtype=np.float64, copy=True)
