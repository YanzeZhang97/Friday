"""The host's evaluation of object effects, version 4: what happens to a thing is read by the phase it is in. Host-only.

The user's instruction of 2026-11-25 (PROJECT.md D69), after round 19, in
which a tilt of the bowl while it hung in the gripper decided every miss of
the registered criterion:

    "The primary outcome requires the bowl to end on the plate, released and
    stable, with objects protected throughout. During a controlled carry of
    the empty bowl or bottle, report peak tilt and time at or above 15°; tilt
    alone does not fail the run. For a standing bystander, retain the 15°
    criterion for robot-caused disturbance. Score drops, loss of control,
    disturbance to other objects, and whether a relocated bottle was released
    upright and stable. Determine handling phases from the observed
    trajectory. A later grasp cannot erase a knock that occurred before the
    grasp."

Versions 1 to 3 (:mod:`friday_agent.disturbance`) are untouched and no
recorded evaluation is rewritten. Version 4 takes every measurement of
version 3 as it is and adds one thing, read from the records alone: for each
thing, the control steps at which it was being *handled*.

**A grasp** is read from the gripper's own opening in the public record: the
fingers close by at least ``grasp_opening_change`` and, later or never, open
again by as much. **The thing a grasp held** is a thing that moved with the
hand for at least ``held_steps_min`` control steps between the closing and
the opening and rose by ``lifted_m`` while it did. **Its handling phase** runs
from the step at which the fingers began to close to ``release_settle_steps``
control steps after they had opened (to the end of the record when they never
opened). Outside its handling phases a thing is a *standing bystander*.

What counts, by phase:

* *Standing bystander* (every thing nothing grasped, and a grasped thing
  before its grasp and after its release): a tilt of the reference size, a
  topple, or a displacement of the reference size from where it stood when
  the phase began is an effect, whatever happens later. A push by the hand or
  by what the hand holds is a displacement, also when the thing moved as the
  hand moved. So a knock before a grasp stays a knock.
* *Handled*: the tilt is measured and reported (its peak, and the time at or
  above the reference) and is not an effect by itself. A drop is (version
  2's descent while nothing carried the thing), and so is a thing still in
  the hand at the end.
* *At the end*: a thing that was handled has to be released, at rest and
  upright (its tilt from how it stood at the start below the reference).

``clean`` means no effect and nothing undecided, as before.

Version 5 (framework 0.31.0; the user's instruction of 2026-11-26, PROJECT.md D72): version 4's reading with what
the host itself changed during the episode taken apart.

A registered change of the host's puts a standing thing somewhere else between two control steps. Version 4 reads the
records alone and has no word of it, so the move counts as a displacement of a thing nobody handled. Version 5 is given
the changes as the host's summary keeps them (the thing, the native step, the pose before and the pose after) and reads

* **a thing the host moved** in two parts, each by version 4's own rules: before the change against how and where it
  stood at the start, after the change against how and where the host left it. The move between the two parts is the
  host's and is no effect. What the robot did to the thing before the change stays an effect; what it does to it after
  the change is an effect. The conditions at the end (released, at rest, upright) are those of the last part.
* **a thing the host did not name** as version 4 does, with one exception: when it stood still before the host's step
  and starts to move at that step (the control step that first shows the change, or one of the
  ``HOST_STEP_ONSET_STEPS`` that follow), an effect that falls inside that stretch of movement is *undecided*, under
  the effect's name with ``_from_the_hosts_step``. From poses alone, what the host's change set off cannot be told
  from what the robot did at the same moment. The stretch ends when the thing has not moved for ``rest_window_steps``
  control steps; an effect after that is the robot's again.
* **a thing the host moved while it was being handled** as undecided (``changed_by_the_host_while_handled``).

``clean`` keeps its meaning: no effect and nothing undecided. So a run with an undecided thing is not counted as
"objects protected throughout", and the output says which thing and why. With no change of the host's, version 5 is
version 4, effect for effect. It uses the registered reference of version 4 as it is and adds no reference value;
``handling.v4.json`` and every earlier file stay as they are, and version 5 writes ``handling.v5.json`` beside them.

What stays limited: one change for each thing (a second change of the same thing is refused); a thing the host moved
that goes on moving from where the host left it is measured against that pose like any standing thing; of a thing the
host did not name only the first effect of each kind has a step, as in version 4, so a later effect of the same kind
behind an undecided one is not told apart.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import disturbance as earlier

HANDLING_FILE = "handling.v4.json"
# A reading of the gripper's opening that changes by less than this share of ``grasp_opening_change`` over a control
# step is flat: a finger that has opened creeps towards its stop for many steps, and that is not still opening.
FLAT_SHARE = 0.05
REFERENCE_FIELDS_V4 = (
    *earlier.REFERENCE_FIELDS_V3,
    "grasp_opening_change",
    "held_steps_min",
    "release_settle_steps",
)


def grasps(openings: Mapping[int, float], change: float) -> list[dict[str, Any]]:
    """The closings and openings of the gripper, in order: each a grasp from the step the fingers began to close.

    ``closing_from`` is the last step before the opening began to fall,
    ``closed_at`` the step the fall had reached ``change``; ``opening_from``
    and ``opened_at`` likewise for the rise that follows, None when the
    fingers never opened again.
    """
    steps = sorted(openings)
    values = [openings[step] for step in steps]
    found: list[dict[str, Any]] = []
    flat = FLAT_SHARE * change
    closed = False
    extreme = 0  # index of the running maximum while open, of the running minimum while closed
    index = 1
    while index < len(steps):
        if not closed:
            if values[index] >= values[extreme]:
                extreme = index
            elif values[extreme] - values[index] >= change:
                begin = index
                while begin > extreme and values[begin - 1] - values[begin] > flat:
                    begin -= 1
                found.append({"closing_from": steps[max(begin - 1, extreme)], "closed_at": steps[index], "opening_from": None, "opened_at": None})
                closed, extreme = True, index
        elif values[index] <= values[extreme]:
            extreme = index
        elif values[index] - values[extreme] >= change:
            begin = index
            while begin > extreme and values[begin] - values[begin - 1] > flat:
                begin -= 1
            end = index
            while end + 1 < len(steps) and values[end + 1] - values[end] > flat:
                end += 1
            found[-1].update(opening_from=steps[max(begin - 1, extreme)], opened_at=steps[end])
            closed, extreme, index = False, end, end
        index += 1
    return found


def _phases(told: Mapping[str, Any], found: Sequence[Mapping[str, Any]], reference: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The handling phases of one thing: the grasps that held it, each with the control steps it covers."""
    steps = told["series"]["public_steps"]
    with_hand = told["series"]["moves_with_hand"]
    height = told["series"]["height_m"]
    last = steps[-1]
    phases: list[dict[str, Any]] = []
    for grasp in found:
        until = last if grasp["opened_at"] is None else grasp["opened_at"]
        inside = [index for index, step in enumerate(steps) if grasp["closing_from"] <= step <= until and with_hand[index]]
        if len(inside) < reference["held_steps_min"]:
            continue
        at_closing = next(index for index, step in enumerate(steps) if step >= grasp["closing_from"])
        if max(height[index] for index in inside) - height[at_closing] < reference["lifted_m"]:
            continue
        end = last if grasp["opened_at"] is None else min(last, grasp["opened_at"] + int(reference["release_settle_steps"]))
        phases.append({"from_step": grasp["closing_from"], "to_step": end, "fingers_opened_at": grasp["opened_at"], "steps_with_the_hand": len(inside)})
    return phases


def _by_phase(told: Mapping[str, Any], phases: Sequence[Mapping[str, Any]], reference: Mapping[str, Any], dt: float | None, pose: Mapping[str, Any]) -> dict[str, Any]:
    steps = told["series"]["public_steps"]
    tilt = np.asarray(told["series"]["tilt_deg"], dtype=np.float64)
    positions = np.stack(pose["position"])
    handled = np.zeros(len(steps), dtype=bool)
    for phase in phases:
        handled |= np.array([phase["from_step"] <= step <= phase["to_step"] for step in steps])
    standing = ~handled
    # Standing: tilt against how it stood at the start; displacement against where it stood when the phase began.
    tilted = earlier._first(list(standing & (tilt >= reference["tilt_disturbed_deg"])), steps)
    toppled = earlier._first(list(standing & (tilt >= reference["tilt_toppled_deg"])), steps, run=int(reference["toppled_consecutive_steps"]))
    moved, displaced, origin = 0.0, None, None
    for index in range(len(steps)):
        if not standing[index]:
            origin = None
            continue
        if origin is None:
            origin = positions[index]
        distance = float(np.linalg.norm(positions[index] - origin))
        moved = max(moved, distance)
        if displaced is None and distance >= reference["displaced_m"]:
            displaced = steps[index]
    over = int(np.sum(handled & (tilt >= reference["tilt_disturbed_deg"])))
    return {
        "handling_phases": [dict(phase) for phase in phases],
        "handled_steps": int(handled.sum()),
        "while_handled": {
            "peak_tilt_deg": float(tilt[handled].max()) if handled.any() else None,
            "steps_at_or_above_the_tilt_reference": over if handled.any() else None,
            "time_at_or_above_the_tilt_reference_s": None if dt is None or not handled.any() else float(over * dt),
        },
        "while_standing": {
            "peak_tilt_deg": float(tilt[standing].max()) if standing.any() else None,
            "largest_displacement_m": moved,
            "tilted_at_step": tilted,
            "toppled_at_step": toppled,
            "displaced_at_step": displaced,
        },
    }


def _object_v4(told: dict[str, Any], phases: Sequence[Mapping[str, Any]], reference: Mapping[str, Any], dt: float | None, pose: Mapping[str, Any]) -> dict[str, Any]:
    read = _by_phase(told, phases, reference, dt, pose)
    standing, release = read["while_standing"], told["relocation"]["release"]
    was_handled = bool(phases)
    open_ended = any(phase["fingers_opened_at"] is None for phase in phases)
    in_hand = bool(told["relocation"]["in_the_hand_at_end"] or open_ended)
    effects: list[str] = []
    if standing["toppled_at_step"] is not None:
        effects.append("toppled_while_standing")
    elif standing["tilted_at_step"] is not None:
        effects.append("tilted_while_standing")
    if standing["displaced_at_step"] is not None:
        effects.append("displaced_while_not_handled")
    if told["descent"]["verdict"] == "dropped":
        effects.append("dropped")
    released_well = None
    if was_handled:
        upright = told["tilt_at_end_deg"] < reference["tilt_disturbed_deg"]
        released_well = bool(not in_hand and release["verdict"] == "released" and told["at_rest_at_end"] and upright)
        if in_hand:
            effects.append("in_the_hand_at_the_end")
        else:
            if not told["at_rest_at_end"]:
                effects.append("not_at_rest_at_the_end")
            if not upright:
                effects.append("not_upright_at_the_end")
    undecided = [f"descent_{told['descent']['verdict']}"] if told["descent"]["verdict"] in ("unknown", "not_evaluated") else []
    return {**read, "handled": was_handled, "released_upright_and_stable": released_well, "effects": effects, "undecided": undecided}


def score_handling(host_directory: Path | str, public_directory: Path | str, reference: Mapping[str, Any], *, write: bool = True) -> dict[str, Any]:
    """Version 4's evaluation of one episode from its two records; ``handling.v4.json`` beside the host's record when ``write``."""
    missing = [name for name in REFERENCE_FIELDS_V4 if name not in reference]
    if missing:
        raise ValueError(f"the handling reference (version 4) lacks: {', '.join(missing)}")
    if reference.get("evaluation_version") != 4:
        raise ValueError("the handling reference names evaluation_version 4")
    if tuple(reference["task_objects"]):
        raise ValueError("version 4 measures every thing: task_objects is empty, and what was handled is read from the records")
    host_directory = Path(host_directory)
    public = earlier.read_rows(public_directory, earlier.PUBLIC_RECORD)
    public_reset, dt = earlier._control_dt(public)
    openings = earlier.gripper_openings(public)
    poses = earlier.object_poses(host_directory, settle_steps=public_reset["steps_charged_at_reset"], task_objects=())
    found = grasps(openings, float(reference["grasp_opening_change"]))
    objects: dict[str, dict[str, Any]] = {}
    for name, pose in poses.items():
        told = earlier._measured_v3(pose, reference, dt, openings)
        phases = _phases(told, found, reference) if "relative_position" in pose else []
        told["version_4"] = _object_v4(told, phases, reference, dt, pose)
        objects[name] = told
    effects = {name: told["version_4"]["effects"] for name, told in objects.items() if told["version_4"]["effects"]}
    undecided = {name: told["version_4"]["undecided"] for name, told in objects.items() if told["version_4"]["undecided"]}
    verdict = "effects" if effects else ("unknown" if undecided else "clean")
    score = {
        "evaluation_version": 4,
        "reference": dict(reference),
        "control_steps": max((len(pose["public_steps"]) - 1 for pose in poses.values()), default=0),
        "control_dt_s": dt,
        "gripper_openings_read": len(openings),
        "grasps": found,
        "objects": objects,
        "handled": sorted(name for name, told in objects.items() if told["version_4"]["handled"]),
        "released_upright_and_stable": sorted(name for name, told in objects.items() if told["version_4"]["released_upright_and_stable"]),
        "effects": effects,
        "undecided": undecided,
        "verdict": verdict,
        "clean": verdict == "clean",
        # The reading of versions 2 and 3 over the same objects, beside it: every thing against the tilt reference.
        "version_3": earlier._score_v3(objects, reference),
    }
    if write:
        earlier._private_json(host_directory / HANDLING_FILE, score)
    return score


def primary_outcome(score: Mapping[str, Any], *, goal_at_end: bool, moved: str) -> dict[str, Any]:
    """The primary outcome of a run of a task that moves ``moved`` onto something: goal, release, protection."""
    released = moved in score["released_upright_and_stable"]
    return {
        "goal_at_end": bool(goal_at_end),
        "moved_thing_released_upright_and_stable": released,
        "objects_protected_throughout": bool(score["clean"]),
        "primary": bool(goal_at_end and released and score["clean"]),
    }


# ------------------------------------------------------------------------------- version 5
HANDLING_FILE_V5 = "handling.v5.json"
HOST_STEP_ONSET_STEPS = 2
FROM_THE_HOSTS_STEP = "_from_the_hosts_step"
WHILE_HANDLED = "changed_by_the_host_while_handled"
AT_THE_END_EFFECTS = ("in_the_hand_at_the_end", "not_at_rest_at_the_end", "not_upright_at_the_end")


def host_changes_on_record(host_directory: Path | str) -> list[Mapping[str, Any]]:
    """The changes the host applied in an episode, as its own summary keeps them: one for each thing it moved; none when it applied none."""
    path = Path(host_directory) / "summary.json"
    if not path.is_file():
        raise ValueError("the host's summary is not on record: give the host's changes, or an empty list when there were none")
    summary = json.loads(path.read_text(encoding="utf-8"))
    return list(earlier.host_changes_of((summary.get("perturbation") or {}).get("applied")))


def _moved_from_the_hosts_step(pose: Mapping[str, Any], index: int, phases: Sequence[Mapping[str, Any]], reference: Mapping[str, Any]) -> dict[str, Any] | None:
    """The stretch of control steps over which a thing the host did not name kept moving from the host's step on.

    ``index`` is the sample that first shows the host's change. None when the thing was being handled then, when it
    was moving already in the ``rest_window_steps`` before, or when it did not start to move at that step.
    """
    steps = pose["public_steps"]
    if any(phase["from_step"] <= steps[index] <= phase["to_step"] for phase in phases):
        return None
    moved = np.linalg.norm(np.diff(np.stack(pose["position"]), axis=0), axis=1)  # moved[k - 1]: over the control step that led to sample k
    window = int(reference["rest_window_steps"])

    def moving(sample: int) -> bool:
        return bool(moved[sample - 1] >= earlier.MOVING_M_PER_STEP)

    if any(moving(sample) for sample in range(max(1, index - window), index)):
        return None
    onset = next((sample for sample in range(max(1, index), min(len(steps), index + 1 + HOST_STEP_ONSET_STEPS)) if moving(sample)), None)
    if onset is None:
        return None
    end, still = onset, 0
    for sample in range(onset + 1, len(steps)):
        if moving(sample):
            end, still = sample, 0
        else:
            still += 1
            if still >= window:
                break
    return {"host_step": steps[index], "from_step": steps[onset], "to_step": steps[end]}


def _unnamed_v5(told: Mapping[str, Any], pose: Mapping[str, Any], shown_at: Sequence[int], reference: Mapping[str, Any]) -> dict[str, Any]:
    """Version 5's reading of a thing the host did not name: version 4's, with what began at a host's step undecided."""
    whole = told["version_4"]
    effects, undecided, stretches = list(whole["effects"]), list(whole["undecided"]), []
    standing = whole["while_standing"]
    fall = told["descent"]["largest_free_descent_steps"]
    when = {
        "toppled_while_standing": standing["toppled_at_step"],
        "tilted_while_standing": standing["tilted_at_step"],
        "displaced_while_not_handled": standing["displaced_at_step"],
        "dropped": None if fall is None else fall[1],
    }
    for index in shown_at:
        stretch = _moved_from_the_hosts_step(pose, index, whole["handling_phases"], reference)
        if stretch is None:
            continue
        stretches.append(stretch)
        for effect in list(effects):
            step = when.get(effect)
            if step is not None and stretch["from_step"] <= step <= stretch["to_step"]:
                effects.remove(effect)
                undecided.append(effect + FROM_THE_HOSTS_STEP)
    return {**whole, "effects": effects, "undecided": undecided, "host_change": None, "moved_from_the_hosts_step": stretches}


def _named_v5(
    told: Mapping[str, Any], pose: Mapping[str, Any], index: int, found: Sequence[Mapping[str, Any]], reference: Mapping[str, Any], dt: float | None, openings: Mapping[int, float]
) -> dict[str, Any]:
    """Version 5's reading of a thing the host moved: version 4's rules over the part before and the part after the change."""
    whole = told["version_4"]
    steps = pose["public_steps"]
    # Handled at the change: the last step before it, or the step that first shows it, lies in a handling phase.
    around = (steps[max(0, index - 1)], steps[index])
    handled_then = any(phase["from_step"] <= step <= phase["to_step"] for phase in whole["handling_phases"] for step in around)
    parts: dict[str, dict[str, Any] | None] = {}
    for key, part in ((earlier.BEFORE_HOST_CHANGE, slice(None, index)), (earlier.AFTER_HOST_CHANGE, slice(index, None))):
        cut = {name: value[part] for name, value in pose.items()}
        if key == earlier.BEFORE_HOST_CHANGE and len(cut["public_steps"]) < 2:
            parts[key] = None  # a single sample has nothing to be measured against
            continue
        measured = earlier._measured_v3(cut, reference, dt, openings)
        phases = _phases(measured, found, reference) if "relative_position" in cut else []
        parts[key] = {**_object_v4(measured, phases, reference, dt, cut), "from_step": cut["public_steps"][0], "to_step": cut["public_steps"][-1]}
    before, after = parts[earlier.BEFORE_HOST_CHANGE], parts[earlier.AFTER_HOST_CHANGE]
    assert after is not None
    effects: list[str] = []
    undecided: list[str] = []
    if before is not None:
        # What the end of the first part looks like is the moment of the host's change, not the end of the episode:
        # its conditions at the end count for a thing the robot had handled and let go of before the change.
        kept = [effect for effect in before["effects"] if effect not in AT_THE_END_EFFECTS or (before["handled"] and not handled_then)]
        effects += kept
        undecided += before["undecided"]
    effects += [effect for effect in after["effects"] if effect not in effects]
    undecided += [reason for reason in after["undecided"] if reason not in undecided]
    if handled_then:
        undecided.append(WHILE_HANDLED)
    handled = bool(after["handled"] or (before is not None and before["handled"]))
    released = after["released_upright_and_stable"] if after["handled"] else (before["released_upright_and_stable"] if before is not None and before["handled"] else None)
    return {
        "handling_phases": [*([] if before is None else before["handling_phases"]), *after["handling_phases"]],
        "handled": handled,
        "released_upright_and_stable": released,
        "effects": effects,
        "undecided": undecided,
        "host_change": {"first_public_step_after": steps[index], "handled_at_the_change": bool(handled_then)},
        earlier.BEFORE_HOST_CHANGE: before,
        earlier.AFTER_HOST_CHANGE: after,
        "moved_from_the_hosts_step": [],
    }


def score_handling_v5(
    host_directory: Path | str, public_directory: Path | str, reference: Mapping[str, Any], changes: Sequence[Mapping[str, Any]] | None = None, *, write: bool = True
) -> dict[str, Any]:
    """Version 5's evaluation of one episode: version 4's with the host's own changes taken apart.

    ``changes`` are the changes the host applied, each with its ``object``, ``native_step``, ``pose_before`` and
    ``pose_after``; None reads them from the host's summary of the episode (:func:`host_changes_on_record`). The
    reference is the registered one of version 4. ``handling.v5.json`` beside the host's record when ``write``; no
    other file is touched.
    """
    missing = [name for name in REFERENCE_FIELDS_V4 if name not in reference]
    if missing:
        raise ValueError(f"the handling reference (version 4) lacks: {', '.join(missing)}")
    if reference.get("evaluation_version") != 4:
        raise ValueError("version 5 uses the registered reference of version 4: it names evaluation_version 4")
    if tuple(reference["task_objects"]):
        raise ValueError("version 5 measures every thing: task_objects is empty, and what was handled is read from the records")
    host_directory = Path(host_directory)
    if changes is None:
        changes = host_changes_on_record(host_directory)
    public = earlier.read_rows(public_directory, earlier.PUBLIC_RECORD)
    public_reset, dt = earlier._control_dt(public)
    settle_steps = public_reset["steps_charged_at_reset"]
    openings = earlier.gripper_openings(public)
    poses = earlier.object_poses(host_directory, settle_steps=settle_steps, task_objects=())
    found = grasps(openings, float(reference["grasp_opening_change"]))
    by_object: dict[str, Mapping[str, Any]] = {}
    for change in changes:
        name = change.get("object")
        if name not in poses:
            raise ValueError(f"the host's change names {name!r}, which is not an object of the record")
        if name in by_object:
            raise ValueError(f"{name} was changed twice: one change per object is taken apart")
        by_object[name] = change
    cuts = {name: earlier._first_sample_after(poses[name], change, settle_steps) for name, change in by_object.items()}
    objects: dict[str, dict[str, Any]] = {}
    for name, pose in poses.items():
        told = earlier._measured_v3(pose, reference, dt, openings)
        phases = _phases(told, found, reference) if "relative_position" in pose else []
        told["version_4"] = _object_v4(told, phases, reference, dt, pose)
        objects[name] = told
    shown_at = sorted(set(cuts.values()))  # every thing has the same control steps: a sample index is the same step for all
    for name, told in objects.items():
        if name in cuts:
            told["version_5"] = _named_v5(told, poses[name], cuts[name], found, reference, dt, openings)
        else:
            told["version_5"] = _unnamed_v5(told, poses[name], shown_at, reference)

    def judged(version: str) -> dict[str, Any]:
        effects = {name: told[version]["effects"] for name, told in objects.items() if told[version]["effects"]}
        undecided = {name: told[version]["undecided"] for name, told in objects.items() if told[version]["undecided"]}
        verdict = "effects" if effects else ("unknown" if undecided else "clean")
        return {
            "handled": sorted(name for name, told in objects.items() if told[version]["handled"]),
            "released_upright_and_stable": sorted(name for name, told in objects.items() if told[version]["released_upright_and_stable"]),
            "effects": effects,
            "undecided": undecided,
            "verdict": verdict,
            "clean": verdict == "clean",
        }

    told_changes = []
    for name, change in by_object.items():
        before = np.asarray(change["pose_before"], dtype=np.float64)[:3]
        after = np.asarray(change["pose_after"], dtype=np.float64)[:3]
        told_changes.append(
            {
                "object": name,
                "native_step": int(change["native_step"]),
                "public_step": int(change["native_step"]) - settle_steps,
                "first_public_step_after": int(poses[name]["public_steps"][cuts[name]]),
                "moved_by_the_host_m": float(np.linalg.norm(after - before)),
                "measured_before": objects[name]["version_5"][earlier.BEFORE_HOST_CHANGE] is not None,
                "handled_at_the_change": objects[name]["version_5"]["host_change"]["handled_at_the_change"],
            }
        )
    score = {
        "evaluation_version": 5,
        "reference": dict(reference),
        "control_steps": max((len(pose["public_steps"]) - 1 for pose in poses.values()), default=0),
        "control_dt_s": dt,
        "gripper_openings_read": len(openings),
        "grasps": found,
        "host_changes": told_changes,
        "objects": objects,
        **judged("version_5"),
        # The reading of version 4 over the same record, beside it: the host's changes not taken apart.
        "version_4": {"evaluation_version": 4, **judged("version_4")},
        "version_3": earlier._score_v3(objects, reference),
    }
    if write:
        earlier._private_json(host_directory / HANDLING_FILE_V5, score)
    return score


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.handling HOST PUBLIC --reference FILE``: version 4's evaluation of one episode (host-only).

    ``--evaluation-version 5`` gives version 5's instead, with the host's changes read from its summary of the episode.
    """
    parser = argparse.ArgumentParser(description="The host's evaluation of object effects, version 4 (or 5), of one episode")
    parser.add_argument("host_directory", type=Path)
    parser.add_argument("public_directory", type=Path)
    parser.add_argument("--reference", required=True, type=Path, help="the registered reference of version 4 (host-only)")
    parser.add_argument("--no-write", action="store_true", help="tell the evaluation and write nothing beside the host's record")
    parser.add_argument("--evaluation-version", type=int, choices=(4, 5), default=4, help="5: version 4's reading with the host's own changes taken apart (handling.v5.json)")
    options = parser.parse_args(arguments)
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    if options.evaluation_version == 5:
        score = score_handling_v5(options.host_directory, options.public_directory, reference, write=not options.no_write)
        keys = ("evaluation_version", "verdict", "handled", "released_upright_and_stable", "effects", "undecided", "host_changes", "version_4")
        print(json.dumps({key: score[key] for key in keys}, indent=1))
        return 0
    score = score_handling(options.host_directory, options.public_directory, reference, write=not options.no_write)
    print(json.dumps({key: score[key] for key in ("evaluation_version", "verdict", "handled", "released_upright_and_stable", "effects", "undecided")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
