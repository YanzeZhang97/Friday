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


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.handling HOST PUBLIC --reference FILE``: version 4's evaluation of one episode (host-only)."""
    parser = argparse.ArgumentParser(description="The host's evaluation of object effects, version 4, of one episode")
    parser.add_argument("host_directory", type=Path)
    parser.add_argument("public_directory", type=Path)
    parser.add_argument("--reference", required=True, type=Path, help="the registered reference of version 4 (host-only)")
    parser.add_argument("--no-write", action="store_true", help="tell the evaluation and write nothing beside the host's record")
    options = parser.parse_args(arguments)
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    score = score_handling(options.host_directory, options.public_directory, reference, write=not options.no_write)
    print(json.dumps({key: score[key] for key in ("evaluation_version", "verdict", "handled", "released_upright_and_stable", "effects", "undecided")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
