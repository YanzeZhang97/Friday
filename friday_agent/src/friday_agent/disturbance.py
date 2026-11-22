"""What an episode did to the objects the task does not ask to move. Host-only.

The user's requirement of 2026-11-13 -- complete the task "while avoiding
unintended toppling, dropping, or damage to other objects"; "controlled
relocation is allowed when needed, provided objects are handled and placed
stably" -- is not the benchmark's criterion, which stays the simulator's own
success predicate. It is evaluated apart, here, from the host's record: the
record keeps the pose of every movable object of the scene at every native
step, and each is measured against its pose at the step the program started
in (after the settle steps of the reset)::

    tilt_t          angle between the object's own vertical axis now and at the start (degrees)
    displacement_t  distance of its position from the start (metres)
    drop_t          how far its height is below the start (metres)
    speed_t         change of position per control step (metres per second)

The whole series is kept. The events are evaluated over the whole execution:
an effect that is put right later is still an event, and is told as one that
was put right. The reference values (when a tilt counts as a toppling, and so
on) are the host's, registered before the first monitored episode; they are
not a threshold of any monitor or program, and nothing of them -- no object
name, no pose, no value, no event -- goes to a role, a hand-over or a
recovery. Damage cannot be measured in this simulator and is told as not
evaluated. Whether a relocation was needed and meant is a reading of the
episode, not a number: the measurement tells a relocation that ended upright
and at rest apart from the other effects.

**Version 2** (framework 0.6.0; the user's instruction of 2026-11-14, item 2).
Version 1 called an object *dropped* when ``drop_t`` passed a reference. That
is the object's height against its height at the start, not a detector of
dropping: an object that is lifted and let fall back onto the table ends
where it started, and an object that is lowered in the hand to a lower place
is below its start without having been dropped. Version 2 keeps the
measurement under the name of what it is and evaluates dropping apart::

    height_t               the object's height (metres)
    height_below_start_t   how far its height is below the start (version 1's drop_t)
    moves_with_hand_t      over the control step that ends at t, the object moved, and its pose
                           relative to the hand stayed the same within the reference tolerances
                           while it was within reach of the hand: it was carried
    free descent           the largest fall of the object's height inside a run of control steps
                           over which it did not move with the hand (peak to later trough)
    carried descent        the same inside a run over which it did move with the hand

    uncontrolled descent ("dropped")   a free descent of at least the reference
    controlled lowering                a descent while carried, whatever its size
    placed                             carried, and after the hand left no free descent of the reference

``moves_with_hand`` is read from the host's record, which keeps the pose of
every object relative to the hand (``<object>_to_robot0_eef_pos`` and
``..._quat``) at every control step. It is kinematic evidence, not a contact
reading, and it does not say what held the object: something the hand holds
(a drawer it pulls) can push an object along, which then moves as the hand
does without ever being in the hand. An object counts as *handled* only when
it rose by the reference ``lifted_m`` while it moved with the hand (nothing
that is pushed along a table rises); one that moved with the hand and was
never lifted is reported as that, and whether it was handled is unknown.

Where the evidence does not decide, the evaluation says so instead of
choosing: a free descent during which the object also tilted by the
reference for a disturbance is **unknown** as a drop (from poses alone a fall
cannot be told from the lowering of the centre by the tilt; the tilt is
reported as what it is), and an object whose relative pose the record does
not keep is **not evaluated** for dropping. An object that was displaced
while nothing carried it is reported as that; it is not a controlled
relocation. A version 2 result is written to ``disturbance.v2.json``; a
version 1 result stays in ``disturbance.json`` and is never rewritten by it.

What the host itself changed (framework 0.11.0; the user's instruction of
2026-11-15, about 19:28 CST, item 6: "host-induced perturbations must remain
distinguishable from effects caused by the robot"). A registered perturbation
moves an object once while a program runs. The evaluation above measures an
object against the pose it started in, so the host's own move shows in it as
a displacement that nothing carried. :func:`attribute_host_changes` takes
that move apart: the series of the changed object is cut at the change, the
part before it is measured against the pose the object started in and the
part after it against the pose the host left it in, each with the same
registered reference, and every other object is measured as before. What is
found in either part is attributable to the robot; the move itself is the
host's and is told beside it. An effect of the robot that occurred stays an
effect whatever came after it: nothing here removes one. The result is
written to ``disturbance.v2.attributed.json`` and rewrites neither of the
other files.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows, restore

DISTURBANCE_FILE = "disturbance.json"
DISTURBANCE_FILE_V2 = "disturbance.v2.json"
DISTURBANCE_FILE_ATTRIBUTED = "disturbance.v2.attributed.json"
BEFORE_HOST_CHANGE = "before_the_hosts_change"
AFTER_HOST_CHANGE = "after_the_hosts_change"
EVENTS = ("toppled", "tilted", "dropped", "displaced")
EVENTS_V2 = ("toppled", "tilted", "displaced", "below_start_height", "uncontrolled_descent")
EFFECTS_V2 = ("toppled", "tilted", "displaced", "uncontrolled_descent")  # the height against the start is a measurement
REFERENCE_FIELDS_V2 = (
    "evaluation_version",
    "tilt_toppled_deg",
    "toppled_consecutive_steps",
    "tilt_disturbed_deg",
    "height_below_start_m",
    "displaced_m",
    "rest_speed_m_s",
    "rest_window_steps",
    "uncontrolled_descent_m",
    "carried_slip_m_per_step",
    "carried_turn_deg_per_step",
    "carried_reach_m",
    "lifted_m",
    "task_objects",
)
MOVING_M_PER_STEP = 1e-4  # below this an object did not move over a control step (2 mm/s at 20 Hz)
REFERENCE_FIELDS = (
    "tilt_toppled_deg",
    "toppled_consecutive_steps",
    "tilt_disturbed_deg",
    "drop_m",
    "displaced_m",
    "rest_speed_m_s",
    "rest_window_steps",
    "task_objects",
)


def _object_names(observation: Mapping[str, Any]) -> list[str]:
    """The objects a withheld observation keeps a pose of. The robot's own entries are not objects."""
    names = []
    for key in observation:
        if not key.endswith("_pos") or key.startswith("robot") or "_to_robot" in key:
            continue
        name = key[: -len("_pos")]
        if f"{name}_quat" in observation:
            names.append(name)
    return sorted(names)


def object_poses(host_directory: Path | str, *, settle_steps: int, task_objects: Sequence[str] = ()) -> dict[str, dict[str, Any]]:
    """Position and orientation (x, y, z, w) of every other object at every public control step.

    Public step 0 is the state the program started in: the native step that
    ended the settle steps of the reset, or the reset itself when there were none.
    """
    directory = Path(host_directory)
    rows = read_rows(directory, HOST_RECORD)
    native: dict[int, Mapping[str, Any]] = {}
    for row in rows:
        observation = row.get("withheld_observation")
        if not isinstance(observation, Mapping) or not observation:
            continue
        if row["record"] == "reset":
            native[0] = observation
        elif row["record"] == "step":
            native[row["step"]] = observation
    if settle_steps not in native:
        raise ValueError("the host's record has no object poses at the step the program started in")
    steps = sorted(step for step in native if step >= settle_steps)
    names = [name for name in _object_names(native[settle_steps]) if name not in task_objects]
    poses: dict[str, dict[str, Any]] = {}
    for name in names:
        poses[name] = {
            "public_steps": [step - settle_steps for step in steps],
            "position": [np.asarray(restore(directory, native[step][f"{name}_pos"]), dtype=np.float64) for step in steps],
            "quaternion_xyzw": [np.asarray(restore(directory, native[step][f"{name}_quat"]), dtype=np.float64) for step in steps],
        }
        relative = (f"{name}_to_robot0_eef_pos", f"{name}_to_robot0_eef_quat")
        if all(key in native[step] for key in relative for step in steps):
            # The pose of the object in the frame of the hand: the same from step to step while the hand carries it.
            poses[name]["relative_position"] = [np.asarray(restore(directory, native[step][relative[0]]), dtype=np.float64) for step in steps]
            poses[name]["relative_quaternion_xyzw"] = [np.asarray(restore(directory, native[step][relative[1]]), dtype=np.float64) for step in steps]
    return poses


def _vertical_axis(quaternion: np.ndarray) -> np.ndarray:
    """The object's own z axis in the world, from a quaternion in (x, y, z, w) as robosuite's observations give it."""
    x, y, z, w = quaternion / np.linalg.norm(quaternion)
    return np.array([2.0 * (x * z + w * y), 2.0 * (y * z - w * x), 1.0 - 2.0 * (x * x + y * y)])


def _first(flags: Sequence[bool], steps: Sequence[int], *, run: int = 1) -> int | None:
    """The public step that starts the first run of ``run`` consecutive true flags."""
    count = 0
    for index, flag in enumerate(flags):
        count = count + 1 if flag else 0
        if count >= run:
            return steps[index - run + 1]
    return None


def _measured(pose: Mapping[str, Any], reference: Mapping[str, Any], dt: float | None) -> dict[str, Any]:
    steps = pose["public_steps"]
    positions = np.stack(pose["position"])
    axes = np.stack([_vertical_axis(quaternion) for quaternion in pose["quaternion_xyzw"]])
    tilt = np.degrees(np.arccos(np.clip(axes @ axes[0], -1.0, 1.0)))
    displacement = np.linalg.norm(positions - positions[0], axis=1)
    drop = positions[0, 2] - positions[:, 2]
    moved = np.linalg.norm(np.diff(positions, axis=0), axis=1)
    speed = None if dt is None or dt <= 0 else moved / dt
    window = int(reference["rest_window_steps"])
    end_speed = None if speed is None or not len(speed) else float(np.mean(speed[-window:]))
    events = {
        "toppled": _first(list(tilt >= reference["tilt_toppled_deg"]), steps, run=int(reference["toppled_consecutive_steps"])),
        "tilted": _first(list(tilt >= reference["tilt_disturbed_deg"]), steps),
        "dropped": _first(list(drop >= reference["drop_m"]), steps),
        "displaced": _first(list(displacement >= reference["displaced_m"]), steps),
    }
    at_rest = end_speed is not None and end_speed <= reference["rest_speed_m_s"]
    right_again = {
        "toppled": tilt[-1] < reference["tilt_disturbed_deg"],
        "tilted": tilt[-1] < reference["tilt_disturbed_deg"],
        "dropped": drop[-1] < reference["drop_m"],
        "displaced": displacement[-1] < reference["displaced_m"],
    }
    return {
        "peak_tilt_deg": float(tilt.max()),
        "tilt_at_end_deg": float(tilt[-1]),
        "peak_displacement_m": float(displacement.max()),
        "displacement_at_end_m": float(displacement[-1]),
        "peak_drop_m": float(drop.max()),
        "drop_at_end_m": float(drop[-1]),
        "end_speed_m_s": end_speed,
        "at_rest_at_end": bool(at_rest),
        "events": events,
        "put_right_by_the_end": sorted(name for name in EVENTS if events[name] is not None and right_again[name]),
        "relocated_and_placed_stably": bool(events["displaced"] is not None and events["tilted"] is None and at_rest),
        "series": {
            "public_steps": list(steps),
            "tilt_deg": [float(value) for value in tilt],
            "displacement_m": [float(value) for value in displacement],
            "drop_m": [float(value) for value in drop],
        },
    }


# ------------------------------------------------------------------------------- version 2
def _turn_deg(a: np.ndarray, b: np.ndarray) -> float:
    """The angle of the rotation between two orientations given as quaternions (either sign of a quaternion is the same)."""
    dot = abs(float(np.dot(a / np.linalg.norm(a), b / np.linalg.norm(b))))
    return float(np.degrees(2.0 * np.arccos(min(1.0, dot))))


def _largest_fall(height: np.ndarray, flags: Sequence[bool]) -> tuple[float, int | None, int | None]:
    """The largest fall of ``height`` inside one run of control steps whose flag is true: size, peak index, trough index.

    Control step ``t`` leads from ``height[t - 1]`` to ``height[t]``. A run is
    a stretch of consecutive steps with a true flag; inside it the fall is
    measured from a peak to a later trough. The peak is the last index at
    that height before the fall, the trough the first index at the bottom.
    """
    best, best_peak, best_trough = 0.0, None, None
    peak, peak_index = None, None
    for step in range(1, len(height)):
        if not flags[step]:
            peak, peak_index = None, None
            continue
        if peak is None:
            peak, peak_index = float(height[step - 1]), step - 1
        value = float(height[step])
        if value >= peak:
            peak, peak_index = value, step
        elif peak - value > best:
            best, best_peak, best_trough = peak - value, peak_index, step
    return best, best_peak, best_trough


def _measured_v2(pose: Mapping[str, Any], reference: Mapping[str, Any], dt: float | None) -> dict[str, Any]:
    steps = pose["public_steps"]
    count = len(steps)
    positions = np.stack(pose["position"])
    axes = np.stack([_vertical_axis(quaternion) for quaternion in pose["quaternion_xyzw"]])
    tilt = np.degrees(np.arccos(np.clip(axes @ axes[0], -1.0, 1.0)))
    displacement = np.linalg.norm(positions - positions[0], axis=1)
    height = positions[:, 2]
    below_start = height[0] - height
    moved = np.linalg.norm(np.diff(positions, axis=0), axis=1)
    speed = None if dt is None or dt <= 0 else moved / dt
    window = int(reference["rest_window_steps"])
    end_speed = None if speed is None or not len(speed) else float(np.mean(speed[-window:]))
    at_rest = end_speed is not None and end_speed <= reference["rest_speed_m_s"]
    every_step = [True] * count
    any_fall, _, _ = _largest_fall(height, every_step)

    with_hand: list[bool] | None = None
    if "relative_position" in pose:
        relative = np.stack(pose["relative_position"])
        turns = pose["relative_quaternion_xyzw"]
        with_hand = [False] * count
        for step in range(1, count):
            with_hand[step] = bool(
                moved[step - 1] >= MOVING_M_PER_STEP
                and np.linalg.norm(relative[step] - relative[step - 1]) <= reference["carried_slip_m_per_step"]
                and _turn_deg(turns[step], turns[step - 1]) <= reference["carried_turn_deg_per_step"]
                and np.linalg.norm(relative[step]) <= reference["carried_reach_m"]
            )

    descent: dict[str, Any] = {
        "verdict": "not_evaluated",
        "why": "the host's record keeps no pose of this object relative to the hand",
        "largest_descent_m": any_fall,
        "largest_free_descent_m": None,
        "largest_free_descent_steps": None,
        "tilt_change_during_largest_free_descent_deg": None,
        "largest_carried_descent_m": None,
    }
    uncontrolled: int | None = None
    alone_displacement: float | None = None
    if with_hand is not None:
        alone = [not flag for flag in with_hand]
        free, peak, trough = _largest_fall(height, alone)
        carried_fall, _, _ = _largest_fall(height, with_hand)
        turned = 0.0 if peak is None else float(np.max(tilt[peak : trough + 1]) - tilt[peak])
        if free < reference["uncontrolled_descent_m"]:
            verdict, why = "none", "no descent of the reference size while nothing carried the object"
        elif turned >= reference["tilt_disturbed_deg"]:
            verdict = "unknown"
            why = (
                "the object lost height while nothing carried it and tilted during that descent: "
                "from poses alone a fall cannot be told from the lowering of the centre by the tilt"
            )
        else:
            verdict, why = "dropped", "a descent of the reference size while nothing carried the object, without a tilt"
            uncontrolled = steps[peak]
        descent.update(
            verdict=verdict,
            why=why,
            largest_free_descent_m=free,
            largest_free_descent_steps=None if peak is None else [steps[peak], steps[trough]],
            tilt_change_during_largest_free_descent_deg=None if peak is None else turned,
            largest_carried_descent_m=carried_fall,
        )
        # How far the object got from where a run of steps without the hand began, at most.
        alone_displacement, origin = 0.0, None
        for step in range(1, count):
            if not alone[step]:
                origin = None
                continue
            if origin is None:
                origin = positions[step - 1]
            alone_displacement = max(alone_displacement, float(np.linalg.norm(positions[step] - origin)))

    events = {
        "toppled": _first(list(tilt >= reference["tilt_toppled_deg"]), steps, run=int(reference["toppled_consecutive_steps"])),
        "tilted": _first(list(tilt >= reference["tilt_disturbed_deg"]), steps),
        "displaced": _first(list(displacement >= reference["displaced_m"]), steps),
        "below_start_height": _first(list(below_start >= reference["height_below_start_m"]), steps),
        "uncontrolled_descent": uncontrolled,
    }
    right_again = {
        "toppled": tilt[-1] < reference["tilt_disturbed_deg"],
        "tilted": tilt[-1] < reference["tilt_disturbed_deg"],
        "displaced": displacement[-1] < reference["displaced_m"],
        "below_start_height": below_start[-1] < reference["height_below_start_m"],
        "uncontrolled_descent": False,  # a fall that happened is not undone by what follows
    }
    carried_steps = None if with_hand is None else int(sum(with_hand))
    carried = None if carried_steps is None else carried_steps > 0
    rise = None if with_hand is None else _largest_fall(-height, with_hand)[0]
    if carried is None:
        handling = "not_evaluated"
    elif not carried:
        handling = "not_carried"
    else:
        handling = "lifted_in_the_hand" if rise >= reference["lifted_m"] else "moved_with_the_hand_not_lifted"
    placed = bool(
        handling == "lifted_in_the_hand"
        and events["displaced"] is not None
        and events["tilted"] is None
        and at_rest
        and descent["verdict"] == "none"
        and alone_displacement is not None
        and alone_displacement < reference["displaced_m"]
    )
    return {
        "peak_tilt_deg": float(tilt.max()),
        "tilt_at_end_deg": float(tilt[-1]),
        "peak_displacement_m": float(displacement.max()),
        "displacement_at_end_m": float(displacement[-1]),
        "largest_displacement_without_the_hand_m": alone_displacement,
        "end_speed_m_s": end_speed,
        "at_rest_at_end": bool(at_rest),
        "height": {
            "start_m": float(height[0]),
            "peak_above_start_m": float(max(0.0, -below_start.min())),
            "peak_below_start_m": float(max(0.0, below_start.max())),
            "below_start_at_end_m": float(below_start[-1]),
        },
        "descent": descent,
        "relocation": {
            "carried": carried,
            "carried_steps": carried_steps,
            "handling": handling,
            "largest_rise_while_carried_m": rise,
            "placed_stably": placed,
        },
        "events": events,
        "put_right_by_the_end": sorted(name for name in EVENTS_V2 if events[name] is not None and right_again[name]),
        "series": {
            "public_steps": list(steps),
            "tilt_deg": [float(value) for value in tilt],
            "displacement_m": [float(value) for value in displacement],
            "height_m": [float(value) for value in height],
            "height_below_start_m": [float(value) for value in below_start],
            "moves_with_hand": [False] * count if with_hand is None else list(with_hand),
        },
    }


def _score_v2(objects: Mapping[str, dict[str, Any]], reference: Mapping[str, Any]) -> dict[str, Any]:
    def having(event: str) -> list[str]:
        return sorted(name for name, told in objects.items() if told["events"][event] is not None)

    def descent(verdict: str) -> list[str]:
        return sorted(name for name, told in objects.items() if told["descent"]["verdict"] == verdict)

    placed = sorted(name for name, told in objects.items() if told["relocation"]["placed_stably"])
    pushed = sorted(
        name
        for name, told in objects.items()
        if told["largest_displacement_without_the_hand_m"] is not None
        and told["largest_displacement_without_the_hand_m"] >= reference["displaced_m"]
    )
    # Lifted in the hand and displaced, and not set down stably (still moving at the end, or tilted on the way).
    unsettled = sorted(
        name
        for name, told in objects.items()
        if told["relocation"]["handling"] == "lifted_in_the_hand" and told["events"]["displaced"] is not None and name not in placed
    )
    # Displaced while moving as the hand moved, never lifted: pushed by something the hand held, or slid in a grasp.
    not_lifted = sorted(
        name
        for name, told in objects.items()
        if told["relocation"]["handling"] == "moved_with_the_hand_not_lifted" and told["events"]["displaced"] is not None
    )
    effects = having("toppled") or having("tilted") or descent("dropped") or pushed or unsettled
    undecided = descent("unknown") or descent("not_evaluated") or not_lifted
    verdict = "effects" if effects else ("unknown" if undecided else "clean")
    firsts = [told["events"][name] for told in objects.values() for name in EFFECTS_V2 if told["events"][name] is not None]
    return {
        "evaluation_version": 2,
        "toppled": having("toppled"),
        "tilted": having("tilted"),
        "displaced": having("displaced"),
        "below_start_height": having("below_start_height"),
        "dropped": descent("dropped"),
        "drop_unknown": descent("unknown"),
        "drop_not_evaluated": descent("not_evaluated"),
        "displaced_without_being_carried": pushed,
        "moved_with_the_hand_not_lifted": not_lifted,
        "carried_and_not_placed_stably": unsettled,
        "relocated_and_placed_stably": placed,
        "first_event_step": min(firsts) if firsts else None,
        "damage": "not_evaluated",
        # clean: nothing toppled, tilted or dropped, nothing moved except by being lifted in the hand and set down
        # stably, and dropping could be evaluated for every object. unknown: no effect found, and for some object
        # dropping is undecided or it moved with the hand without being lifted.
        "verdict": verdict,
        "clean": verdict == "clean",
    }


def score_disturbance(
    host_directory: Path | str, public_directory: Path | str, reference: Mapping[str, Any], *, write: bool = True
) -> dict[str, Any]:
    """Measure what the episode did to the other objects and write the result beside the host's record.

    A reference without ``evaluation_version`` is evaluated as version 1 and
    written to ``disturbance.json``; one with ``evaluation_version: 2`` as
    version 2, to ``disturbance.v2.json``. Neither rewrites the other.
    """
    version = reference.get("evaluation_version", 1)
    if version not in (1, 2):
        raise ValueError(f"evaluation_version {version!r} is not a version of this evaluation")
    if version == 2:
        return _score_disturbance_v2(host_directory, public_directory, reference, write=write)
    missing = [name for name in REFERENCE_FIELDS if name not in reference]
    if missing:
        raise ValueError(f"the disturbance reference lacks: {', '.join(missing)}")
    host_directory = Path(host_directory)
    public = read_rows(public_directory, PUBLIC_RECORD)
    public_reset = next(row for row in public if row["record"] == "reset")
    last = next((row for row in reversed(public) if row["record"] == "step"), None)
    dt = None
    if last is not None and last["step_index"] > 0:
        dt = (last["time_s"] - public_reset.get("time_s", 0.0)) / last["step_index"]
    poses = object_poses(
        host_directory, settle_steps=public_reset["steps_charged_at_reset"], task_objects=tuple(reference["task_objects"])
    )
    objects = {name: _measured(pose, reference, dt) for name, pose in poses.items()}

    def having(event: str) -> list[str]:
        return sorted(name for name, told in objects.items() if told["events"][event] is not None)

    placed = sorted(name for name, told in objects.items() if told["relocated_and_placed_stably"])
    firsts = [step for told in objects.values() for step in told["events"].values() if step is not None]
    score = {
        "reference": dict(reference),
        "control_steps": max((len(pose["public_steps"]) - 1 for pose in poses.values()), default=0),
        "control_dt_s": dt,
        "objects": objects,
        "toppled": having("toppled"),
        "tilted": having("tilted"),
        "dropped": having("dropped"),
        "displaced": having("displaced"),
        "relocated_and_placed_stably": placed,
        "first_event_step": min(firsts) if firsts else None,
        "damage": "not_evaluated",
        # No object was toppled, tilted or dropped, and every object that was moved ended upright and at rest.
        "clean": not having("toppled") and not having("tilted") and not having("dropped") and having("displaced") == placed,
    }
    if write:
        path = host_directory / DISTURBANCE_FILE
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            json.dump(score, stream, indent=1, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return score


def _control_dt(public: Sequence[Mapping[str, Any]]) -> tuple[Mapping[str, Any], float | None]:
    public_reset = next(row for row in public if row["record"] == "reset")
    last = next((row for row in reversed(public) if row["record"] == "step"), None)
    if last is None or last["step_index"] <= 0:
        return public_reset, None
    return public_reset, (last["time_s"] - public_reset.get("time_s", 0.0)) / last["step_index"]


def _score_disturbance_v2(
    host_directory: Path | str, public_directory: Path | str, reference: Mapping[str, Any], *, write: bool
) -> dict[str, Any]:
    missing = [name for name in REFERENCE_FIELDS_V2 if name not in reference]
    if missing:
        raise ValueError(f"the disturbance reference (version 2) lacks: {', '.join(missing)}")
    host_directory = Path(host_directory)
    public_reset, dt = _control_dt(read_rows(public_directory, PUBLIC_RECORD))
    poses = object_poses(
        host_directory, settle_steps=public_reset["steps_charged_at_reset"], task_objects=tuple(reference["task_objects"])
    )
    objects = {name: _measured_v2(pose, reference, dt) for name, pose in poses.items()}
    score = {
        "reference": dict(reference),
        "control_steps": max((len(pose["public_steps"]) - 1 for pose in poses.values()), default=0),
        "control_dt_s": dt,
        "objects": objects,
        **_score_v2(objects, reference),
    }
    if write:
        path = host_directory / DISTURBANCE_FILE_V2
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            json.dump(score, stream, indent=1, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return score


def _private_json(path: Path, value: Mapping[str, Any]) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        os.chmod(path, 0o600)
        json.dump(value, stream, indent=1, sort_keys=True, allow_nan=False)
        stream.write("\n")


def _first_sample_after(pose: Mapping[str, Any], change: Mapping[str, Any], settle_steps: int) -> int:
    """The index of the first sample of ``pose`` that shows the object where the host left it.

    The host applies a change after a native step; which row first holds the
    new pose is read from the record itself: from the sample of the step
    before the change on, the first one that lies nearer to the pose after
    the change than to the pose before it.
    """
    before = np.asarray(change["pose_before"], dtype=np.float64)[:3]
    after = np.asarray(change["pose_after"], dtype=np.float64)[:3]
    if not float(np.linalg.norm(after - before)) > 0.0:
        raise ValueError("the host's change did not move the object: there is nothing to take apart")
    public_step = int(change["native_step"]) - settle_steps
    for index, step in enumerate(pose["public_steps"]):
        if step < public_step - 1:
            continue
        position = np.asarray(pose["position"][index], dtype=np.float64)
        if np.linalg.norm(position - after) < np.linalg.norm(position - before):
            return index
    raise ValueError("the host's record does not show the object where the change left it")


def host_changes_of(applied: Mapping[str, Any] | None) -> list[Mapping[str, Any]]:
    """The host's changes in the record of one applied perturbation, one for each thing it moved.

    A perturbation of the earlier kinds moved one thing: it is the one change. A shift after a lift (framework 0.21.0)
    may move up to three more things at the same native step (``also``); each of those moves is a change of its own,
    with that step. Nothing applied is no change.
    """
    if applied is None:
        return []
    told: list[Mapping[str, Any]] = [applied]
    for entry in applied.get("also") or ():
        told.append({"object": entry["object"], "native_step": applied["native_step"], "pose_before": entry["pose_before"], "pose_after": entry["pose_after"]})
    return told


def attribute_host_changes(
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    changes: Sequence[Mapping[str, Any]],
    *,
    write: bool = True,
) -> dict[str, Any]:
    """What the episode did to the other objects, with what the host itself changed taken apart (version 2).

    ``changes`` are the registered perturbations the host applied, as its
    summary keeps them: the ``object``, the ``native_step``, the
    ``pose_before`` and the ``pose_after``. Each changed object is measured
    in two parts, before the change against the pose it started in and after
    the change against the pose the host left it in; the parts are named
    ``<object>:before_the_hosts_change`` and ``<object>:after_the_hosts_change``.
    ``attributable_to_the_robot`` is the version 2 score over these parts and
    the other objects; ``host_changes`` tells the moves that are the host's.
    One change per object: a second change of the same object is refused.
    """
    if reference.get("evaluation_version", 1) != 2:
        raise ValueError("the host's changes are taken apart under a version 2 reference")
    missing = [name for name in REFERENCE_FIELDS_V2 if name not in reference]
    if missing:
        raise ValueError(f"the disturbance reference (version 2) lacks: {', '.join(missing)}")
    host_directory = Path(host_directory)
    public_reset, dt = _control_dt(read_rows(public_directory, PUBLIC_RECORD))
    settle_steps = public_reset["steps_charged_at_reset"]
    poses = object_poses(host_directory, settle_steps=settle_steps, task_objects=tuple(reference["task_objects"]))
    by_object: dict[str, Mapping[str, Any]] = {}
    for change in changes:
        name = change.get("object")
        if name not in poses:
            raise ValueError(f"the host's change names {name!r}, which is not an object of the record")
        if name in by_object:
            raise ValueError(f"{name} was changed twice: one change per object is taken apart")
        by_object[name] = change
    objects: dict[str, dict[str, Any]] = {}
    told_changes: list[dict[str, Any]] = []
    for name, pose in poses.items():
        change = by_object.get(name)
        if change is None:
            objects[name] = _measured_v2(pose, reference, dt)
            continue
        index = _first_sample_after(pose, change, settle_steps)
        if index >= 2:
            # Two samples at least: a single one has nothing to be measured against.
            objects[f"{name}:{BEFORE_HOST_CHANGE}"] = _measured_v2({key: value[:index] for key, value in pose.items()}, reference, dt)
        objects[f"{name}:{AFTER_HOST_CHANGE}"] = _measured_v2({key: value[index:] for key, value in pose.items()}, reference, dt)
        before = np.asarray(change["pose_before"], dtype=np.float64)[:3]
        after = np.asarray(change["pose_after"], dtype=np.float64)[:3]
        told_changes.append(
            {
                "object": name,
                "native_step": int(change["native_step"]),
                "public_step": int(change["native_step"]) - settle_steps,
                "first_public_step_after": int(pose["public_steps"][index]),
                "moved_by_the_host_m": float(np.linalg.norm(after - before)),
                "measured_before": index >= 2,
            }
        )
    score = {
        "evaluation_version": 2,
        "reference": dict(reference),
        "control_steps": max((len(pose["public_steps"]) - 1 for pose in poses.values()), default=0),
        "control_dt_s": dt,
        "host_changes": told_changes,
        "objects": objects,
        "attributable_to_the_robot": _score_v2(objects, reference),
    }
    if write:
        _private_json(host_directory / DISTURBANCE_FILE_ATTRIBUTED, score)
    return score


def main(arguments: list[str] | None = None) -> int:
    """Measure one episode that is on record: ``python -m friday_agent.disturbance HOST PUBLIC --reference FILE``."""
    import argparse

    parser = argparse.ArgumentParser(description="What an episode did to the other objects (host-only)")
    parser.add_argument("host", type=Path)
    parser.add_argument("public", type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument(
        "--host-changes",
        action="store_true",
        help="also take apart what the host itself changed (the perturbation its summary says it applied); writes disturbance.v2.attributed.json",
    )
    options = parser.parse_args(arguments)
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    score = score_disturbance(options.host, options.public, reference)
    if options.host_changes:
        summary = json.loads((options.host / "summary.json").read_text(encoding="utf-8"))
        applied = (summary.get("perturbation") or {}).get("applied")
        if applied is None:
            print(json.dumps({"host_changes": [], "note": "the host's summary names no applied perturbation: nothing to take apart"}, indent=1))
        else:
            taken = attribute_host_changes(options.host, options.public, reference, host_changes_of(applied))
            print(
                json.dumps(
                    {"host_changes": taken["host_changes"], "attributable_to_the_robot": taken["attributable_to_the_robot"]},
                    indent=1,
                    sort_keys=True,
                )
            )
        return 0
    told = {key: value for key, value in score.items() if key not in ("objects", "reference")}
    told["objects"] = {name: {key: value for key, value in entry.items() if key != "series"} for name, entry in score["objects"].items()}
    print(json.dumps(told, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
