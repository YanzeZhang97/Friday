"""A registered perturbation of an episode: one thing the host does to the scene while a program runs. Host-only.

The user's instruction of 2026-11-15 (item 4) asks for one situation that
exercises a recovery branch of a frozen bundle "through an observable
execution failure". A start state alone does not make an execution fail at a
chosen point, so a situation may carry a perturbation: a small specification,
registered before any result, of one thing the host does once, when a
condition on the simulator's state holds.

Two kinds exist.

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
so a pose read earlier is not where the object stands.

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

KINDS = ("carried_object_set_down", "standing_object_shifted")
FREE_JOINT_SUFFIX = "_joint0"  # the name the simulator gives the free joint of a movable object
# What a registered file holds, by kind: exactly these entries.
_FIELDS_OF = {
    "carried_object_set_down": ("kind", "object", "lifted_m", "moved_m", "offset_xy", "note"),
    "standing_object_shifted": ("kind", "object", "at_native_step", "offset_xy", "note"),
}
STANDING_TOLERANCE_M = 0.01  # a standing object is at the height it started at, within this
REST_SPEED_M_S = 0.05  # and slower than this


@dataclasses.dataclass(frozen=True)
class PerturbationSpec:
    """What is registered: the kind, the object, the condition and the offset, with a note of what it is for.

    The condition is ``lifted_m`` and ``moved_m`` for a carried object that is
    set down, and ``at_native_step`` for a standing object that is shifted; an
    entry of the other kind is None.
    """

    kind: str
    object: str
    lifted_m: float | None
    moved_m: float | None
    offset_xy: tuple[float, float]
    note: str
    at_native_step: int | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"the kind of a perturbation is one of: {', '.join(KINDS)}")
        if type(self.object) is not str or not self.object or not all(part.isalnum() for part in self.object.split("_")):
            raise ValueError("a perturbation names its object by letters, digits and '_'")
        if self.kind == "carried_object_set_down":
            for name in ("lifted_m", "moved_m"):
                value = getattr(self, name)
                if type(value) not in (int, float) or not math.isfinite(value):
                    raise ValueError(f"{name} is a number of metres")
            if self.at_native_step is not None:
                raise ValueError("a carried object is set down on a condition of its pose, not at a step")
        else:
            if type(self.at_native_step) is not int or self.at_native_step < 1:
                raise ValueError("at_native_step is a native step of the episode, an integer of at least 1")
            if self.lifted_m is not None or self.moved_m is not None:
                raise ValueError("a standing object is shifted at a step, not on a condition of its pose")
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
        return cls(
            kind=mapping["kind"],
            object=mapping["object"],
            lifted_m=mapping.get("lifted_m"),
            moved_m=mapping.get("moved_m"),
            offset_xy=tuple(offset),
            note=mapping["note"],
            at_native_step=mapping.get("at_native_step"),
        )

    def to_mapping(self) -> dict[str, Any]:
        told = {**dataclasses.asdict(self), "offset_xy": list(self.offset_xy)}
        return {name: told[name] for name in _FIELDS_OF[self.kind]}


def load_spec(path: Path | str) -> PerturbationSpec:
    """The perturbation a registered file describes; ``ValueError`` when it is not one."""
    try:
        mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"the perturbation is not JSON: {error}") from error
    return PerturbationSpec.from_mapping(mapping)


class Perturbation:
    """One registered perturbation during one episode. The gate calls it after every native step."""

    def __init__(self, spec: PerturbationSpec, *, settle_steps: int = 0) -> None:
        if type(settle_steps) is not int or settle_steps < 0:
            raise ValueError("settle_steps is the number of settle steps of the reset")
        self.spec = spec
        self.settle_steps = settle_steps
        self._start: np.ndarray | None = None
        self.applied: dict[str, Any] | None = None
        self.error: str | None = None

    def start_episode(self) -> None:
        """A reset came: the pose the object starts from is read again at the next step."""
        self._start = None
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
        if self._start is None:
            # Where the object stands when the program starts: after the settle steps of the reset.
            if native_step >= max(1, self.settle_steps):
                self._start = pose
            return None
        start = self._start
        rise = float(pose[2] - start[2])
        moved = float(math.hypot(pose[0] - start[0], pose[1] - start[1]))
        velocity = sim.model.get_joint_qvel_addr(joint)
        v_first, v_end = velocity if isinstance(velocity, tuple) else (velocity, velocity + 1)
        if self.spec.kind == "standing_object_shifted":
            if native_step < self.spec.at_native_step:
                return None
            speed = float(np.linalg.norm(np.asarray(sim.data.qvel[v_first : v_first + 3], dtype=np.float64)))
            if abs(rise) > STANDING_TOLERANCE_M or speed > REST_SPEED_M_S:
                return None  # something lifts it or it moves: the shift waits for a step at which it stands at rest
            target = pose.copy()  # the height and the orientation it has now
        else:
            if rise < self.spec.lifted_m or moved < self.spec.moved_m:
                return None
            target = start.copy()  # the height and the orientation it started with
        target[0] = pose[0] + self.spec.offset_xy[0]
        target[1] = pose[1] + self.spec.offset_xy[1]
        sim.data.qpos[first:end] = target
        sim.data.qvel[v_first:v_end] = 0.0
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
        return dict(self.applied)
