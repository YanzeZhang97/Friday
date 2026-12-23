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

Version 6 (framework 0.32.0; the user's decision of 2026-11-26, PROJECT.md D73, decision 2): version 5's reading with
one thing measured in the frame of the part that carries it.

A task may put a thing into a part that slides (a bowl into a drawer), and the drawer may be left open or pushed shut:
"After release, measure bowl displacement relative to the drawer." Versions 4 and 5 know of no drawer, so a bowl that
rides in a closing drawer reads as a standing thing displaced. Version 6 is given a registered *carrier*: the thing,
the joint the part slides on, where the part goes in the world for one unit of that joint (a horizontal unit vector),
and how the record says the thing is inside the part (the benchmark's own goal holds at the step, which the host's
record keeps as the reward of every step). The joint is read from the simulator's state in the host's record.

* Over every control step at whose both ends the thing was inside the part, the part's movement is taken out of the
  thing's position before its standing displacement is measured. So a thing that rides with the part has not moved;
  one that slides in it has moved by how far it slid; one that stays where it was in the world while the part moves
  under it has moved by as much as the part did; and a thing outside the part is measured in the world as before.
* Nothing else changes. Tilt and toppling while standing, a drop, a thing still in the hand, and the conditions at the
  end (released, at rest in the world, upright) are version 5's, and so is every other thing: what the robot's hand or
  the moving part does to the thing or to a bystander shows as displacement or tilt of that thing.

The part itself is not a tracked body: how hard it was shut is not measured. With no carrier movement while the thing
is inside, version 6 is version 5, effect for effect. It uses the registered reference of version 4 and adds the
carrier as a registration of its own; it writes ``handling.v6.json`` and touches no earlier file.

Version 7 (framework 0.32.0; the user's revision of 2026-11-27, PROJECT.md D76): version 5's reading with one thing
read *flat against gravity* once it has been handled.

A task may set a flat box on a plate, and "either broad face of the box may rest on the plate". Versions 4 and 5 read
a handled thing's orientation against how it stood at the start, so a box set down on its other broad face reads as
turned over. Version 7 is given a registered *flat thing*: the thing, and the direction, in the thing's own frame, of
the normal of its two broad faces. Its **flatness** at a control step is the angle between that normal and the
vertical, whichever way the normal points (0 degrees on either broad face, 90 on an edge).

* Until its first handling phase the thing is a standing bystander like any other, read against how it stood at the
  start: a knock before the grasp stays a knock.
* From its first handling phase on, wherever versions 4 and 5 read the tilt of a standing thing or ask whether it is
  upright at the end, version 7 reads its flatness against the same registered reference. So a box that stands on an
  edge after its release is tilted or toppled while standing, and one that is not flat at the end is
  ``not_flat_at_the_end``. A thing that is released, at rest and flat at the end is *released flat and stable*.
* While it is handled the tilt is measured and reported and is no effect by itself, as before; a drop is.
* **A tip after the release is scored apart from the final placement** (the user's decision of 2026-11-27, PROJECT.md
  D77). The reference is the orientation at the release, and the release begins when the fingers begin to open:
  how far the thing tipped is the largest angle between its normal at a step from then to the end of the release's
  settling and its normal at the last step before the opening began (the orientation it was held in). A tip of the
  registered angle (the tilt reference) or more is a *loss of control* (``tipped_after_release``), an effect: the
  episode does not meet the handling-quality requirement. Whether the thing then ends released, at rest and flat is
  told by itself, and when it does *the final placement is credited* although control was lost. After the settling
  the existing rules read the thing as a standing one. (The first form of this measurement took the orientation when
  the fingers had opened; on the simulator a box let go leaning fell flat while they were still opening, and it
  read no tip.)

Every measurement of versions 4 and 5 stays in the output beside it, the original tilt among them. Every other thing
is read as version 5 reads it. Version 7 uses the registered reference of version 4, adds the flat thing as a
registration of its own, writes ``handling.v7.json`` and touches no earlier file.

Version 8 (framework 0.32.0; the user's decision of 2026-11-27 17:44, PROJECT.md D78): one reading for *the thing a
task places*, whatever the task, with a tip after its release scored apart from its final placement.

"Apply the post-release tipping rule consistently across this study. Use it for the cream cheese box in T1.5 and the
bowl in T1, T2 and the sealed task, with the same host-side angle threshold and settling interval across comparison
arms. Keep final placement and handling quality as separate outcomes. A bowl that tips after release and rocks back
upright can receive final-placement credit while failing handling quality." Versions 5 and 6 have no such rule (a
bowl let go leaning that rocks back upright reads clean), and version 7 has it for a flat thing only. Version 8 is
given a registered *placed thing*: the thing, how it has to end (``upright``: against how it stood at the start, as
versions 4 to 6 read it; ``flat``: flat against gravity on either broad face, with the normal of those faces, as
version 7 reads it) and, when the task puts it into a part that slides, that part's joint, axis and inside-rule (the
carrier of version 6, read the same way). A task that places nothing is given none, and is read as version 5 reads it.

* **The release, as it can be observed.** The fingers' own opening in the public record says when a grasp ends
  (:func:`grasps`). The orientation reference of a release is the thing's orientation at *the last control step before
  the fingers begin to open*: how it was held. The tip is measured from that step, through the opening of the fingers,
  to the end of the registered settling after the fingers have opened (``release_settle_steps``), which is where the
  thing's handling phase ends. A reference taken when the fingers had opened missed a thing that fell while they were
  opening.
* **The tip is measured against gravity.** Take the direction, in the thing's own frame, that pointed straight up at
  the reference step. The tip at a later step is the angle between where that direction points then and the vertical
  (:func:`tip_from`). So a thing that turns about the vertical as a whole has not tipped, however it was held; one that
  was let go leaning and came upright has tipped by how far it leaned; and nothing of the thing's shape is asked.
  (Version 7 took the angle between the two normals of a flat thing. The two agree for a thing that tips about a
  horizontal axis, and differ for a leaning thing that spins; version 7 stays as it is.)
* **A tip of the registered angle (the tilt reference) or more is a loss of control** (``tipped_after_release``), an
  effect of the placed thing: the episode does not meet the handling-quality requirement. Whether the thing then ends
  released, at rest and upright (or flat) is told by itself, and when it does *the final placement is credited*
  although control was lost. :func:`primary_outcome` tells the two apart: ``final_placement`` (the benchmark's goal at
  the end, and the thing released, at rest and upright or flat), ``handling_quality`` (the verdict is clean) and
  ``primary`` (both).
* After the settling the existing rules read the thing as a standing one, and drops, displacement, a thing still in
  the hand and every other thing are read as before. The tip of every other thing the robot let go of is measured the
  same way and told beside it (``tipped_after_release_deg_of_every_released_thing``); it is scored by the rules that
  thing had, and is no effect.
* **A second reading of the same record is registered beside it** (the user's decision of 2026-11-27 19:12,
  PROJECT.md D79: "Please preregister and report both scoring readings on the same trajectories. Keep version 8 as the
  primary outcome. Add a sensitivity analysis in which release-phase tipping is measured and reported, but crossing
  the angle threshold alone does not fail handling quality. Keep every other requirement identical, including drops,
  disturbances, stable release and the required final pose. Use the same release reference and observation window for
  both readings."). ``sensitivity`` in the evaluation: the same release, reference step, window and measured tip,
  every effect but ``tipped_after_release``, and the verdict that follows; ``differs_by_the_tip_rule_alone`` says
  whether the two verdicts differ, which they can only by that one effect. :func:`primary_outcome` tells handling
  quality and the primary outcome by it under ``sensitivity``; the final placement is the same in both.

With no tip of the registered size, version 8 is version 5 for a thing that ends upright, version 6 when it has a
carrier and version 7 for a flat thing, effect for effect. It uses the registered reference of version 4 and adds no
reference value, takes the placed thing as a registration of its own, writes ``handling.v8.json`` and touches no
earlier file: every recorded evaluation stays what it was.

Version 9 (framework 0.59.5; the user's instruction of 2026-12-20): version 8's reading with two of its measurements
corrected. No rule, no reference value and no requirement changes: what counts as a tilt, a topple, a displacement, a
drop, a release and a final placement is what version 8 says, against the registered reference of version 4.

* **The tilt of a thing is measured against gravity** (correction ``orientation``). Versions 2 to 8 read the tilt of a
  standing thing, and whether a handled thing ends upright, as the angle between the thing's own z axis now and at the
  start. That is the tip of a thing only when its z axis stood upright at the start. Six kinds of things of LIBERO-90
  stand on their own y axis (alphabet soup, tomato sauce, ketchup, milk, orange juice, salad dressing): a turn about
  the vertical in the hand, set down upright, read as a topple of the size of the turn (89 degrees on a can that stood
  0.4 degrees from the vertical), and a fall about the thing's own z axis read as nothing. Version 9 follows the
  direction of the thing's own frame that pointed straight up at the reference pose
  (:func:`friday_agent.disturbance.tilt_against_gravity`): the tilt is the angle between where that direction points
  now and the vertical. It is the measurement the tip of a release has had since version 8 (:func:`tip_from`), now
  used wherever a tilt is read: standing, handled, at the end, and during a descent. The reference pose is what it
  was: the start, and for a thing the host moved the pose the host left it in. A thing whose z axis stood upright at
  the start reads as before; a thing that leaned at the start and is turned about the vertical has not tipped (the z
  axis of a leaning thing swings when it is turned); a flat thing that is registered as one is read flat against
  gravity by its registered normal from its first handling phase on, as before.
* **A thing is inside the part that carries it when the goal's own conjunct says so** (correction ``containment``).
  Versions 6 and 8 took "the benchmark's goal holds" for "the thing is inside the part". For a goal of one conjunct
  that is the same. A goal of several ("put the chocolate pudding in the top drawer of the cabinet and close it")
  holds only when the drawer has arrived, so a thing that rode in the drawer all the way was measured in the world for
  nearly all of the way and read as displaced by as far as the drawer went. Version 9 reads the conjuncts of the goal
  one by one from the simulator's states of the host's record, by the benchmark's own predicates
  (:mod:`friday_agent.goal_parts`), and the thing is inside when the conjuncts ``in`` that name it hold. Everything
  else of the carrier is version 6's: the part's movement over a control step is taken out of the thing's position
  when the thing was inside at both ends of that step, and only then. So a thing that rides with the part has not
  moved, one that slides in it has moved by how far it slid, one that stays where it was in the world while the part
  moves under it has moved by as much as the part did, and a thing that enters or leaves the part is measured in the
  world over that step. The replay is checked against the record: the thing is where the record has it and the
  conjunction of the replayed conjuncts is the reward of the record, at every step. Where the goal differs at any
  step, what the replay says of the conjunct is not relied on: the thing is *undecided*
  (``inside_not_reproduced``).

Each correction can be left out (:func:`score_handling_v9`, ``corrections``), so that what one of them changes in a
record can be told apart from what the other does; the registered version 9 has both, and only that reading is ever
written. Version 8's own verdict over the same record is told beside it (``version_8``), so a run scored by version 9
has both readings on record. It uses the registered reference of version 4 and the registration of the placed thing
as version 8 has it, writes ``handling.v9.json`` and touches no earlier file: every recorded evaluation stays what it
was.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import disturbance as earlier
from friday_agent.host_record import HOST_RECORD
from friday_agent.motion_score import motion_series

HANDLING_FILE = "handling.v4.json"
# The versions that are given the thing a task places and tell its final placement apart from its handling quality (8, and 9 since framework 0.59.5).
PLACED_VERSIONS = (8, 9)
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
    # Version 6: a thing that rests inside a registered sliding part is measured where it is in that part's frame.
    positions = np.stack(pose["standing_position"] if "standing_position" in pose else pose["position"])
    handled = np.zeros(len(steps), dtype=bool)
    for phase in phases:
        handled |= np.array([phase["from_step"] <= step <= phase["to_step"] for step in steps])
    standing = ~handled
    # Standing: tilt against how it stood at the start; displacement against where it stood when the phase began.
    # Version 7: a registered flat thing is read flat against gravity from its first handling phase on.
    stood = tilt
    if "flat_deg" in pose and phases:
        first = min(phase["from_step"] for phase in phases)
        stood = np.where(np.array(steps) >= first, np.asarray(pose["flat_deg"], dtype=np.float64), tilt)
    tilted = earlier._first(list(standing & (stood >= reference["tilt_disturbed_deg"])), steps)
    toppled = earlier._first(list(standing & (stood >= reference["tilt_toppled_deg"])), steps, run=int(reference["toppled_consecutive_steps"]))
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
            "peak_tilt_deg": float(stood[standing].max()) if standing.any() else None,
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
        # Version 7: for a registered flat thing "upright" is flat against gravity, on either broad face.
        upright = (float(pose["flat_deg"][-1]) if "flat_deg" in pose else told["tilt_at_end_deg"]) < reference["tilt_disturbed_deg"]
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
    """The primary outcome of a run of a task that moves ``moved`` onto something: goal, release, protection.

    Of an evaluation of version 8 with a placed thing the two outcomes are told apart beside it: ``final_placement``
    (the goal at the end, and the thing released, at rest and upright or flat) and ``handling_quality`` (the verdict
    is clean: no effect, no loss of control, nothing undecided). ``primary`` is both. ``sensitivity`` tells handling
    quality and the primary outcome by the second registered reading of the same record, in which the tip of the
    release is measured and reaching the registered angle is by itself no effect; the final placement is one.
    """
    placed = score.get("placed") if score.get("evaluation_version") in PLACED_VERSIONS else None
    if placed is not None and placed["thing"] != moved:
        raise ValueError(f"the primary outcome is asked of {moved!r}, and {placed['thing']!r} was registered as placed")
    flat = (score.get("flat") or {}).get("thing") == moved or (placed is not None and placed["ends"] == "flat")
    released = moved in score["released_flat_and_stable" if flat else "released_upright_and_stable"]
    told = {
        "goal_at_end": bool(goal_at_end),
        ("moved_thing_released_flat_and_stable" if flat else "moved_thing_released_upright_and_stable"): released,
        "objects_protected_throughout": bool(score["clean"]),
    }
    primary = bool(goal_at_end and released and score["clean"])
    if placed is None:
        return {**told, "primary": primary}
    second = score.get("sensitivity")
    if not isinstance(second, Mapping) or second.get("reading") != SENSITIVITY_READING:
        raise ValueError("the evaluation has no sensitivity reading beside the primary one: it is scored again before it is read")
    return {
        **told, "final_placement": bool(goal_at_end and released), "handling_quality": bool(score["clean"]), "primary": primary,
        "sensitivity": {"handling_quality": bool(second["clean"]), "primary": bool(goal_at_end and released and second["clean"])},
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
    told: Mapping[str, Any], pose: Mapping[str, Any], index: int, found: Sequence[Mapping[str, Any]], reference: Mapping[str, Any], dt: float | None, openings: Mapping[int, float],
    against_gravity: bool = False,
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
        measured = earlier._measured_v3(cut, reference, dt, openings, against_gravity=against_gravity)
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
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    changes: Sequence[Mapping[str, Any]] | None = None,
    *,
    write: bool = True,
    _standing: Mapping[str, Sequence[Any]] | None = None,
    _flat: Mapping[str, Sequence[float]] | None = None,
    _against_gravity: bool = False,
) -> dict[str, Any]:
    """Version 5's evaluation of one episode: version 4's with the host's own changes taken apart.

    ``changes`` are the changes the host applied, each with its ``object``, ``native_step``, ``pose_before`` and
    ``pose_after``; None reads them from the host's summary of the episode (:func:`host_changes_on_record`). The
    reference is the registered one of version 4. ``handling.v5.json`` beside the host's record when ``write``; no
    other file is touched.

    ``_standing`` is version 6's: by thing, the positions its standing displacement is measured at. ``_flat`` is
    version 7's: by thing, its flatness against gravity at every public control step. ``_against_gravity`` is version
    9's: the tilt of every thing is measured against gravity from its reference pose
    (:func:`friday_agent.disturbance.tilt_against_gravity`), where the versions before it follow the thing's own z axis.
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
    for name, positions in (_standing or {}).items():
        poses[name] = {**poses[name], "standing_position": list(positions)}
    for name, series in (_flat or {}).items():
        poses[name] = {**poses[name], "flat_deg": [float(value) for value in series]}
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
        told = earlier._measured_v3(pose, reference, dt, openings, against_gravity=_against_gravity)
        phases = _phases(told, found, reference) if "relative_position" in pose else []
        told["version_4"] = _object_v4(told, phases, reference, dt, pose)
        objects[name] = told
    shown_at = sorted(set(cuts.values()))  # every thing has the same control steps: a sample index is the same step for all
    for name, told in objects.items():
        if name in cuts:
            told["version_5"] = _named_v5(told, poses[name], cuts[name], found, reference, dt, openings, _against_gravity)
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


# ------------------------------------------------------------------------------- version 6
HANDLING_FILE_V6 = "handling.v6.json"
CARRIER_FIELDS = ("thing", "joint", "axis_xyz", "inside_when")
INSIDE_WHEN = ("the_benchmark_goal_holds",)
_JUDGED = ("handled", "released_upright_and_stable", "effects", "undecided", "verdict", "clean")


def goal_held(host_directory: Path | str, *, settle_steps: int) -> list[bool]:
    """Whether the benchmark's goal held at every public control step, from the host's record (its reward at the step).

    Public step 0 is the state the program started in; the reset itself has no reward, and the goal does not hold there.
    """
    held = {0: False}
    for row in earlier.read_rows(Path(host_directory), HOST_RECORD):
        if row["record"] == "step" and row["step"] >= settle_steps:
            reward = row.get("reward")
            held[row["step"] - settle_steps] = bool(type(reward) in (int, float) and reward > 0)
    return [held[step] for step in sorted(held)]


def carried_positions(positions: Sequence[Any], inside: Sequence[bool], slide: Sequence[float], axis: Sequence[float]) -> list[np.ndarray]:
    """Where a thing is measured at each control step when what its carrier did is taken out.

    ``slide`` is the carrier's joint and ``axis`` where the carrier goes in the world for one unit of it. The
    carrier's movement over a control step is taken out of the thing's position when the thing was inside the carrier
    at both ends of that step, and only then: a thing that rides with the carrier stays where it was, one that stays
    behind while the carrier moves under it has moved by as much, and a thing outside the carrier is measured in the
    world.
    """
    axis = np.asarray(axis, dtype=np.float64)
    taken_out = 0.0
    measured = [np.asarray(positions[0], dtype=np.float64)]
    for index in range(1, len(positions)):
        if inside[index - 1] and inside[index]:
            taken_out += float(slide[index]) - float(slide[index - 1])
        measured.append(np.asarray(positions[index], dtype=np.float64) - axis * taken_out)
    return measured


def _carrier_problems(carrier: Mapping[str, Any]) -> list[str]:
    if set(carrier) != set(CARRIER_FIELDS):
        return [f"a carrier names exactly {', '.join(CARRIER_FIELDS)}"]
    problems = []
    if type(carrier["thing"]) is not str or not carrier["thing"]:
        problems.append("the carrier's thing is a name")
    if type(carrier["joint"]) is not str or not carrier["joint"]:
        problems.append("the carrier's joint is a name")
    axis = carrier["axis_xyz"]
    if not isinstance(axis, Sequence) or isinstance(axis, str) or len(axis) != 3 or any(type(value) not in (int, float) for value in axis):
        problems.append("the carrier's axis is three numbers")
    else:
        if abs(float(np.linalg.norm(axis)) - 1.0) > 1e-6:
            problems.append("the carrier's axis is a unit vector")
        elif abs(float(axis[2])) > 1e-6:
            problems.append("the carrier's axis is horizontal: a sliding part that goes up or down is not read by version 6")
    if carrier["inside_when"] not in INSIDE_WHEN:
        problems.append(f"inside_when is one of {', '.join(INSIDE_WHEN)}")
    return problems


def score_handling_v6(
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    carrier: Mapping[str, Any],
    changes: Sequence[Mapping[str, Any]] | None = None,
    *,
    slide: Sequence[float] | None = None,
    inside: Sequence[bool] | None = None,
    write: bool = True,
) -> dict[str, Any]:
    """Version 6's evaluation of one episode: version 5's, with one thing measured in the frame of the part that carries it.

    ``carrier`` is registered on the host's side before the runs it scores: the ``thing`` (the one the task puts into
    the part), the ``joint`` the part slides on, ``axis_xyz`` (where the part goes in the world for one unit of the
    joint, a horizontal unit vector) and ``inside_when`` (how the record says the thing is inside the part: the
    benchmark's own goal holds). ``slide`` and ``inside`` are the joint and that flag at every public control step;
    None reads them from the host's record. The reference is the registered one of version 4, and ``changes`` are the
    host's own changes as for version 5. ``handling.v6.json`` beside the host's record when ``write``; no other file
    is touched, and versions 4 and 5 over the same record are told beside it.
    """
    problems = _carrier_problems(carrier)
    if problems:
        raise ValueError("the carrier of version 6: " + "; ".join(problems))
    host_directory = Path(host_directory)
    public_reset, _ = earlier._control_dt(earlier.read_rows(public_directory, earlier.PUBLIC_RECORD))
    settle_steps = public_reset["steps_charged_at_reset"]
    poses = earlier.object_poses(host_directory, settle_steps=settle_steps, task_objects=())
    thing = carrier["thing"]
    if thing not in poses:
        raise ValueError(f"the carrier names {thing!r}, which is not an object of the record")
    samples = len(poses[thing]["public_steps"])
    if slide is None:
        slide = motion_series(host_directory, {"joint": carrier["joint"], "unit": "m", "sign": 1}, settle_steps=settle_steps)["q"]
    if inside is None:
        inside = goal_held(host_directory, settle_steps=settle_steps)
    if len(slide) != samples or len(inside) != samples:
        raise ValueError("the carrier's joint and whether the thing is inside are told at every public control step of the record")
    inside = [bool(flag) for flag in inside]
    slide = [float(value) for value in slide]
    measured_at = carried_positions(poses[thing]["position"], inside, slide, carrier["axis_xyz"])
    plain = score_handling_v5(host_directory, public_directory, reference, changes, write=False)
    carried = score_handling_v5(host_directory, public_directory, reference, changes, write=False, _standing={thing: measured_at})
    objects = plain["objects"]
    for name, told in objects.items():
        told["version_6"] = carried["objects"][name]["version_5"]
    both = [index for index in range(1, samples) if inside[index - 1] and inside[index]]
    score = {
        "evaluation_version": 6,
        "reference": dict(reference),
        "carrier": {
            **{key: carrier[key] for key in CARRIER_FIELDS},
            "steps_inside": int(sum(inside)),
            "slid_while_the_thing_was_inside_m": float(sum(abs(slide[index] - slide[index - 1]) for index in both)),
            "largest_slide_from_the_start_m": float(max(abs(value - slide[0]) for value in slide)),
        },
        "control_steps": plain["control_steps"],
        "control_dt_s": plain["control_dt_s"],
        "gripper_openings_read": plain["gripper_openings_read"],
        "grasps": plain["grasps"],
        "host_changes": plain["host_changes"],
        "objects": objects,
        **{key: carried[key] for key in _JUDGED},
        # The readings of versions 5 and 4 over the same record, beside it: no part carries anything there.
        "version_5": {"evaluation_version": 5, **{key: plain[key] for key in _JUDGED}},
        "version_4": plain["version_4"],
        "version_3": plain["version_3"],
    }
    if write:
        earlier._private_json(host_directory / HANDLING_FILE_V6, score)
    return score


# ------------------------------------------------------------------------------- version 7
HANDLING_FILE_V7 = "handling.v7.json"
FLAT_FIELDS = ("thing", "normal_xyz")
TIPPED_AFTER_RELEASE = "tipped_after_release"


def _in_world(quaternion_xyzw: Sequence[float], axis: Sequence[float]) -> np.ndarray:
    """A direction of a thing's own frame in the world, from its quaternion in (x, y, z, w)."""
    x, y, z, w = np.asarray(quaternion_xyzw, dtype=np.float64) / np.linalg.norm(quaternion_xyzw)
    rotation = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    return rotation @ np.asarray(axis, dtype=np.float64)


def _flat_problems(flat: Mapping[str, Any]) -> list[str]:
    missing = [name for name in FLAT_FIELDS if name not in flat]
    if missing:
        return ["it lacks: " + ", ".join(missing)]
    problems = []
    normal = flat["normal_xyz"]
    if not (isinstance(normal, (list, tuple)) and len(normal) == 3 and abs(float(np.linalg.norm(normal)) - 1.0) <= 1e-6):
        problems.append("normal_xyz is a unit vector in the thing's own frame: the normal of its two broad faces")
    unread = sorted(set(flat) - set(FLAT_FIELDS))
    if unread:
        problems.append("it names what version 7 does not read: " + ", ".join(unread))
    return problems


def score_handling_v7(
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    flat: Mapping[str, Any],
    changes: Sequence[Mapping[str, Any]] | None = None,
    *,
    write: bool = True,
) -> dict[str, Any]:
    """Version 7's evaluation of one episode: version 5's, with one registered thing read flat against gravity once handled.

    ``flat`` is registered on the host's side before the runs it scores: the ``thing``, ``normal_xyz`` (the normal of
    its two broad faces, a unit vector in the thing's own frame). The reference is the registered one of version 4
    (its tilt reference is the angle of a tip after the release, its settling of a release the window in which a
    tip is one), and ``changes`` are the host's own changes as for version 5. ``handling.v7.json`` beside the host's
    record when ``write``; no other file is touched, and versions 5 and 4 over the same record are told beside it.
    """
    problems = _flat_problems(flat)
    if problems:
        raise ValueError("the flat thing of version 7: " + "; ".join(problems))
    host_directory = Path(host_directory)
    public_reset, _ = earlier._control_dt(earlier.read_rows(public_directory, earlier.PUBLIC_RECORD))
    poses = earlier.object_poses(host_directory, settle_steps=public_reset["steps_charged_at_reset"], task_objects=())
    thing = flat["thing"]
    if thing not in poses:
        raise ValueError(f"the flat thing names {thing!r}, which is not an object of the record")
    normals = np.stack([_in_world(quaternion, flat["normal_xyz"]) for quaternion in poses[thing]["quaternion_xyzw"]])
    flatness = np.degrees(np.arccos(np.clip(np.abs(normals[:, 2]), 0.0, 1.0)))
    plain = score_handling_v5(host_directory, public_directory, reference, changes, write=False)
    read = score_handling_v5(host_directory, public_directory, reference, changes, write=False, _flat={thing: flatness})
    objects = plain["objects"]
    for name, told in objects.items():
        told["version_7"] = read["objects"][name]["version_5"]
    own = dict(objects[thing]["version_7"])
    steps = poses[thing]["public_steps"]
    # How far the thing tipped at its release, against how it was held when the fingers began to open, from then to the end of
    # the settling of each release.
    opening_from = {grasp["opened_at"]: grasp["opening_from"] for grasp in plain["grasps"] if grasp["opened_at"] is not None}
    turned = 0.0
    for phase in own["handling_phases"]:
        opened = phase["fingers_opened_at"]
        if opened is None:
            continue
        begun = opening_from.get(opened, opened)
        inside = [index for index, step in enumerate(steps) if begun <= step <= phase["to_step"]]
        if inside:
            cosines = np.clip(normals[inside] @ normals[inside[0]], -1.0, 1.0)
            turned = max(turned, float(np.degrees(np.arccos(cosines)).max()))
    effects = {name: list(found) for name, found in read["effects"].items()}
    if thing in effects:
        effects[thing] = ["not_flat_at_the_end" if effect == "not_upright_at_the_end" else effect for effect in effects[thing]]
    # The final placement is told by itself: a tip after the release is a loss of control and takes nothing from it.
    released_flat = bool(own["released_upright_and_stable"])
    tipped = bool(turned >= reference["tilt_disturbed_deg"])
    if tipped:
        effects.setdefault(thing, []).append(TIPPED_AFTER_RELEASE)
    own.update(effects=effects.get(thing, []), released_flat_and_stable=released_flat)
    objects[thing]["version_7"] = own
    verdict = "effects" if effects else ("unknown" if read["undecided"] else "clean")
    score = {
        "evaluation_version": 7,
        "reference": dict(reference),
        "flat": {
            **{key: flat[key] for key in FLAT_FIELDS},
            "flatness_at_start_deg": float(flatness[0]),
            "flatness_at_end_deg": float(flatness[-1]),
            "peak_flatness_deg": float(flatness.max()),
            "flat_at_the_end": bool(flatness[-1] < reference["tilt_disturbed_deg"]),
            "tipped_after_release_deg": turned,
            "tipped_after_release": tipped,
            "final_placement_credited": released_flat,
            "tilt_from_the_start_at_end_deg": objects[thing]["tilt_at_end_deg"],
        },
        "loss_of_control": {thing: [TIPPED_AFTER_RELEASE]} if tipped else {},
        "control_steps": plain["control_steps"],
        "control_dt_s": plain["control_dt_s"],
        "gripper_openings_read": plain["gripper_openings_read"],
        "grasps": plain["grasps"],
        "host_changes": plain["host_changes"],
        "objects": objects,
        "handled": read["handled"],
        "released_upright_and_stable": [name for name in read["released_upright_and_stable"] if name != thing],
        "released_flat_and_stable": [thing] if released_flat else [],
        "effects": effects,
        "undecided": read["undecided"],
        "verdict": verdict,
        "clean": verdict == "clean",
        # The readings of versions 5 and 4 over the same record, beside it: every thing against how it stood at the start.
        "version_5": {"evaluation_version": 5, **{key: plain[key] for key in _JUDGED}},
        "version_4": plain["version_4"],
        "version_3": plain["version_3"],
    }
    if write:
        earlier._private_json(host_directory / HANDLING_FILE_V7, score)
    return score


# ------------------------------------------------------------------------------- version 8
HANDLING_FILE_V8 = "handling.v8.json"
PLACED_ENDS = ("upright", "flat")
PLACED_FIELDS = ("thing", "ends")
PLACED_CARRIER_FIELDS = tuple(name for name in CARRIER_FIELDS if name != "thing")
_PLACED_READ = (*PLACED_FIELDS, "normal_xyz", "carrier")
# The second reading registered beside the primary one (PROJECT.md D79): the tip of the release is measured and told,
# from the same reference step over the same window, and reaching the registered angle is by itself no effect.
SENSITIVITY_READING = "release_tip_measured_and_not_scored"


def _rotation(quaternion_xyzw: Sequence[float]) -> np.ndarray:
    """The rotation of a thing's own frame into the world, from its quaternion in (x, y, z, w)."""
    return np.stack([_in_world(quaternion_xyzw, axis) for axis in np.eye(3)], axis=1)


def tip_from(quaternions: Sequence[Sequence[float]], reference: int, samples: Sequence[int]) -> float:
    """How far a thing tipped over ``samples`` against how it was at the sample ``reference``, in degrees, against gravity.

    The direction of the thing's own frame that pointed straight up at the reference is followed: the tip at a sample
    is the angle between where it points there and the vertical, and the largest one is told. A turn about the
    vertical is no tip.
    """
    up_in_the_thing = _rotation(quaternions[reference])[2]
    largest = 0.0
    for sample in samples:
        now = _rotation(quaternions[sample]) @ up_in_the_thing
        largest = max(largest, float(np.degrees(np.arccos(np.clip(now[2], -1.0, 1.0)))))
    return largest


def _placed_problems(placed: Mapping[str, Any]) -> list[str]:
    missing = [name for name in PLACED_FIELDS if name not in placed]
    if missing:
        return ["it lacks: " + ", ".join(missing)]
    problems = []
    if type(placed["thing"]) is not str or not placed["thing"]:
        problems.append("the thing is a name")
    if placed["ends"] not in PLACED_ENDS:
        problems.append(f"ends is one of {', '.join(PLACED_ENDS)}")
    elif placed["ends"] == "flat":
        normal = placed.get("normal_xyz")
        if not (isinstance(normal, (list, tuple)) and len(normal) == 3 and abs(float(np.linalg.norm(normal)) - 1.0) <= 1e-6):
            problems.append("normal_xyz is a unit vector in the thing's own frame: the normal of the two broad faces of a thing that ends flat")
    elif "normal_xyz" in placed:
        problems.append("normal_xyz goes with a thing that ends flat")
    if "carrier" in placed:
        carrier = placed["carrier"]
        if not isinstance(carrier, Mapping) or set(carrier) != set(PLACED_CARRIER_FIELDS):
            problems.append(f"the carrier names exactly {', '.join(PLACED_CARRIER_FIELDS)}")
        else:
            problems += _carrier_problems({**carrier, "thing": placed["thing"]})
    unread = sorted(set(placed) - set(_PLACED_READ))
    if unread:
        problems.append("it names what version 8 does not read: " + ", ".join(unread))
    return problems


def placed_problems(placed: Mapping[str, Any] | None) -> list[str]:
    """What is wrong with the registration of the thing a task places; None (the task places nothing) is in order."""
    return [] if placed is None else _placed_problems(placed)


def placed_as_registered(score: Mapping[str, Any]) -> dict[str, Any] | None:
    """The placed thing an evaluation of version 8 was given, without what the evaluation measured of it; None when it was given none."""
    told = score.get("placed")
    if told is None:
        return None
    registered = {key: told[key] for key in _PLACED_READ if key in told}
    if "carrier" in registered:
        registered["carrier"] = {key: registered["carrier"][key] for key in PLACED_CARRIER_FIELDS}
    return registered


def score_handling_v8(
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    placed: Mapping[str, Any] | None,
    changes: Sequence[Mapping[str, Any]] | None = None,
    *,
    slide: Sequence[float] | None = None,
    inside: Sequence[bool] | None = None,
    write: bool = True,
    _against_gravity: bool = False,
) -> dict[str, Any]:
    """Version 8's evaluation of one episode: the thing the task places, with a tip after its release scored apart from its final placement.

    ``placed`` is registered on the host's side before the runs it scores: the ``thing``, how it ``ends`` (``upright``
    or ``flat``; ``normal_xyz`` with ``flat``, the normal of its two broad faces in its own frame) and, for a thing
    put into a part that slides, the ``carrier`` (``joint``, ``axis_xyz``, ``inside_when``, as version 6 reads them;
    ``slide`` and ``inside`` likewise). None for a task that places nothing. The reference is the registered one of
    version 4: its tilt reference is the angle of a tip, its settling of a release the time after the fingers have
    opened in which a tip is one. ``changes`` are the host's own changes as for version 5. ``handling.v8.json`` beside
    the host's record when ``write``; no other file is touched, and versions 5 and 4 over the same record are told
    beside it. ``_against_gravity`` is version 9's (:func:`score_handling_v9`): the tilt of every thing against gravity.
    """
    if placed is not None:
        problems = _placed_problems(placed)
        if problems:
            raise ValueError("the placed thing of version 8: " + "; ".join(problems))
    host_directory = Path(host_directory)
    public_reset, _ = earlier._control_dt(earlier.read_rows(public_directory, earlier.PUBLIC_RECORD))
    settle_steps = public_reset["steps_charged_at_reset"]
    poses = earlier.object_poses(host_directory, settle_steps=settle_steps, task_objects=())
    thing = None if placed is None else placed["thing"]
    if placed is not None and thing not in poses:
        raise ValueError(f"the placed thing names {thing!r}, which is not an object of the record")
    plain = score_handling_v5(host_directory, public_directory, reference, changes, write=False, _against_gravity=_against_gravity)
    told_placed: dict[str, Any] | None = None
    standing: dict[str, Any] = {}
    flatness = None
    if placed is not None:
        told_placed = {key: placed[key] for key in _PLACED_READ if key in placed}
        if "carrier" in placed:
            carrier = placed["carrier"]
            samples = len(poses[thing]["public_steps"])
            if slide is None:
                slide = motion_series(host_directory, {"joint": carrier["joint"], "unit": "m", "sign": 1}, settle_steps=settle_steps)["q"]
            if inside is None:
                inside = goal_held(host_directory, settle_steps=settle_steps)
            if len(slide) != samples or len(inside) != samples:
                raise ValueError("the carrier's joint and whether the thing is inside are told at every public control step of the record")
            inside = [bool(flag) for flag in inside]
            slide = [float(value) for value in slide]
            standing = {thing: carried_positions(poses[thing]["position"], inside, slide, carrier["axis_xyz"])}
            both = [index for index in range(1, samples) if inside[index - 1] and inside[index]]
            told_placed["carrier"] = {
                **{key: carrier[key] for key in PLACED_CARRIER_FIELDS},
                "steps_inside": int(sum(inside)),
                "slid_while_the_thing_was_inside_m": float(sum(abs(slide[index] - slide[index - 1]) for index in both)),
                "largest_slide_from_the_start_m": float(max(abs(value - slide[0]) for value in slide)),
            }
        if placed["ends"] == "flat":
            normals = np.stack([_in_world(quaternion, placed["normal_xyz"]) for quaternion in poses[thing]["quaternion_xyzw"]])
            flatness = np.degrees(np.arccos(np.clip(np.abs(normals[:, 2]), 0.0, 1.0)))
    if standing or flatness is not None:
        read = score_handling_v5(
            host_directory, public_directory, reference, changes, write=False, _standing=standing or None, _flat=None if flatness is None else {thing: flatness},
            _against_gravity=_against_gravity,
        )
    else:
        read = plain
    # The release of every thing a grasp held: from the last step before the fingers begin to open to the end of its settling.
    opening_from = {grasp["opened_at"]: grasp["opening_from"] for grasp in plain["grasps"] if grasp["opened_at"] is not None}
    releases: dict[str, list[dict[str, Any]]] = {}
    for name, pose in poses.items():
        steps = pose["public_steps"]
        found = []
        for phase in read["objects"][name]["version_5"]["handling_phases"]:
            opened = phase["fingers_opened_at"]
            if opened is None:
                continue
            begun = opening_from.get(opened, opened)
            within = [index for index, step in enumerate(steps) if begun <= step <= phase["to_step"]]
            if within:
                found.append({
                    "orientation_reference_step": steps[within[0]],
                    "fingers_opened_at": opened,
                    "measured_to_step": phase["to_step"],
                    "tipped_deg": tip_from(pose["quaternion_xyzw"], within[0], within),
                })
        if found:
            releases[name] = found
    tips = {name: max(release["tipped_deg"] for release in found) for name, found in releases.items()}
    effects = {name: list(found) for name, found in read["effects"].items()}
    released_upright = list(read["released_upright_and_stable"])
    released_flat: list[str] = []
    loss: dict[str, list[str]] = {}
    turned, tipped = None, False
    if placed is not None:
        flat = placed["ends"] == "flat"
        if flat and thing in effects:
            effects[thing] = ["not_flat_at_the_end" if effect == "not_upright_at_the_end" else effect for effect in effects[thing]]
    # Every requirement but the tip rule: what the second registered reading judges by.
    effects_but_the_tip = {name: list(found) for name, found in effects.items()}
    if placed is not None:
        turned = tips.get(thing)
        tipped = bool(turned is not None and turned >= reference["tilt_disturbed_deg"])
        if tipped:
            effects.setdefault(thing, []).append(TIPPED_AFTER_RELEASE)
            loss = {thing: [TIPPED_AFTER_RELEASE]}
        # The final placement is told by itself: a tip after the release is a loss of control and takes nothing from it.
        credited = bool(read["objects"][thing]["version_5"]["released_upright_and_stable"])
        if flat:
            released_upright = [name for name in released_upright if name != thing]
            released_flat = [thing] if credited else []
            told_placed.update(
                flatness_at_start_deg=float(flatness[0]), flatness_at_end_deg=float(flatness[-1]), peak_flatness_deg=float(flatness.max()),
                flat_at_the_end=bool(flatness[-1] < reference["tilt_disturbed_deg"]),
            )
        told_placed.update(
            tilt_from_the_start_at_end_deg=plain["objects"][thing]["tilt_at_end_deg"],
            releases=releases.get(thing, []),
            tipped_after_release_deg=turned,
            tipped_after_release=tipped,
            final_placement_credited=credited,
        )
    objects = plain["objects"]
    for name, told in objects.items():
        own = dict(read["objects"][name]["version_5"])
        own.update(effects=effects.get(name, []), releases=releases.get(name, []), tipped_after_release_deg=tips.get(name))
        if name == thing and placed["ends"] == "flat":
            own["released_flat_and_stable"] = bool(released_flat)
        told["version_8"] = own
    verdict = "effects" if effects else ("unknown" if read["undecided"] else "clean")
    second_verdict = "effects" if effects_but_the_tip else ("unknown" if read["undecided"] else "clean")
    score = {
        "evaluation_version": 8,
        "reference": dict(reference),
        "placed": told_placed,
        "loss_of_control": loss,
        "tipped_after_release_deg_of_every_released_thing": tips,
        "control_steps": plain["control_steps"],
        "control_dt_s": plain["control_dt_s"],
        "gripper_openings_read": plain["gripper_openings_read"],
        "grasps": plain["grasps"],
        "host_changes": plain["host_changes"],
        "objects": objects,
        "handled": read["handled"],
        "released_upright_and_stable": released_upright,
        "released_flat_and_stable": released_flat,
        "effects": effects,
        "undecided": read["undecided"],
        "verdict": verdict,
        "clean": verdict == "clean",
        # The second registered reading of the same record (PROJECT.md D79): the same release, reference step, window
        # and measurement, every other requirement the same, and the registered angle by itself no effect.
        "sensitivity": {
            "reading": SENSITIVITY_READING,
            "tipped_after_release_deg": turned,
            "reached_the_registered_angle": tipped,
            "effects": effects_but_the_tip,
            "undecided": read["undecided"],
            "verdict": second_verdict,
            "clean": second_verdict == "clean",
            "differs_by_the_tip_rule_alone": bool(verdict != "clean" and second_verdict == "clean"),
        },
        # The readings of versions 5 and 4 over the same record, beside it: no placed thing, no carrier, no tip of a release.
        "version_5": {"evaluation_version": 5, **{key: plain[key] for key in _JUDGED}},
        "version_4": plain["version_4"],
        "version_3": plain["version_3"],
    }
    if write:
        earlier._private_json(host_directory / HANDLING_FILE_V8, score)
    return score


# ------------------------------------------------------------------------------- version 9
HANDLING_FILE_V9 = "handling.v9.json"
ORIENTATION, CONTAINMENT = "orientation", "containment"
CORRECTIONS = (ORIENTATION, CONTAINMENT)
CORRECTED = {
    ORIENTATION: "the tilt of every thing is measured against gravity from its reference pose, where version 8 followed the thing's own z axis",
    CONTAINMENT: "a thing is inside its registered carrier when the conjuncts `in` of the benchmark's goal that name it hold, where version 8 asked for the whole goal",
}
# How a registration of version 9 may say that the thing is inside the part. A carrier registered for version 8 names the first, and version 9
# reads it by its own rule all the same (that is the correction); a sheet written for version 9 names the second.
INSIDE_WHEN_V9 = (*INSIDE_WHEN, "the_goals_own_conjunct_holds")
INSIDE_NOT_REPRODUCED = "inside_not_reproduced"
_JUDGED_V8 = (*_JUDGED, "released_flat_and_stable", "loss_of_control", "sensitivity")


def _as_version_8_reads_it(placed: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The registration of a placed thing with its carrier named as version 8 knows it; version 9 gives the series of its own."""
    if placed is None or "carrier" not in placed or not isinstance(placed["carrier"], Mapping):
        return None if placed is None else dict(placed)
    return {**placed, "carrier": {**placed["carrier"], "inside_when": INSIDE_WHEN[0] if placed["carrier"].get("inside_when") in INSIDE_WHEN_V9 else placed["carrier"].get("inside_when")}}


def placed_problems_v9(placed: Mapping[str, Any] | None) -> list[str]:
    """What is wrong with the registration of the thing a task places, as version 9 reads it; None (the task places nothing) is in order."""
    return [] if placed is None else _placed_problems(_as_version_8_reads_it(placed))


def score_handling_v9(
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    placed: Mapping[str, Any] | None,
    changes: Sequence[Mapping[str, Any]] | None = None,
    *,
    corrections: Sequence[str] = CORRECTIONS,
    slide: Sequence[float] | None = None,
    inside: Sequence[bool] | None = None,
    parts: Mapping[str, Any] | None = None,
    world: Any = None,
    write: bool = True,
    _eight: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Version 9's evaluation of one episode: version 8's, with the tilt measured against gravity and a carried thing inside by the goal's own conjunct.

    ``reference``, ``placed`` and ``changes`` are version 8's, as they are registered. ``corrections`` names the
    corrections that are made: both for version 9; one or none for a reading that tells what a correction changes by
    itself, which is a comparison and is never written. ``inside`` is, for a placed thing with a carrier, whether the
    thing was inside at every public control step (None reads it from the simulator's states of the host's record by
    the benchmark's own predicates, :func:`friday_agent.goal_parts.read`; ``parts`` is what that reading gave when the
    caller has it already, ``world`` the benchmark's environment of the run when the caller keeps one). ``slide`` is
    the carrier's joint as for version 8. ``handling.v9.json`` beside the host's record when ``write``; no other file
    is touched, and version 8's verdict over the same record is told beside it (``_eight`` is version 8's evaluation
    of the same record with the same registration, for a caller that has made it already).
    """
    from friday_agent import goal_parts

    corrections = tuple(corrections)
    unknown = [name for name in corrections if name not in CORRECTIONS]
    if unknown or len(set(corrections)) != len(corrections):
        raise ValueError(f"the corrections of version 9 are {', '.join(CORRECTIONS)}, each named once")
    whole = set(corrections) == set(CORRECTIONS)
    if write and not whole:
        raise ValueError("version 9 has both corrections: a reading with fewer is a comparison and is not written")
    problems = placed_problems_v9(placed)
    if problems:
        raise ValueError("the placed thing of version 9: " + "; ".join(problems))
    host_directory = Path(host_directory)
    as_eight = _as_version_8_reads_it(placed)
    carrier = None if placed is None else placed.get("carrier")
    thing = None if placed is None else placed["thing"]
    public_reset, _ = earlier._control_dt(earlier.read_rows(public_directory, earlier.PUBLIC_RECORD))
    settle_steps = public_reset["steps_charged_at_reset"]
    poses = earlier.object_poses(host_directory, settle_steps=settle_steps, task_objects=())
    if placed is not None and thing not in poses:
        raise ValueError(f"the placed thing names {thing!r}, which is not an object of the record")
    told_inside: dict[str, Any] | None = None
    not_reproduced = False
    if carrier is not None and CONTAINMENT in corrections:
        if inside is None:
            if parts is None:
                parts = goal_parts.read(host_directory, settle_steps=settle_steps, world=world, positions={thing: poses[thing]["position"]})
            inside = goal_parts.inside(parts, thing)
            not_reproduced = bool(parts["differs_from_the_record_at"])
            told_inside = {
                "read_from": "the simulator's states of the host's record, by the benchmark's own predicates",
                "conjuncts_of_the_goal": parts["conjuncts"],
                "conjuncts_that_say_inside": [parts["conjuncts"][place] for place in goal_parts.conjuncts_in(parts, thing)],
                "steps_each_conjunct_held": [int(sum(series)) for series in parts["held"]],
                "steps_the_whole_goal_held": int(sum(parts["goal"])),
                "steps_compared_with_the_record": parts["steps_compared_with_the_record"],
                "replayed_goal_differs_from_the_record_at_steps": list(parts["differs_from_the_record_at"]),
                "world": parts["world"],
            }
        else:
            told_inside = {"read_from": "the series the caller gave"}
        inside = [bool(flag) for flag in inside]
        told_inside["inside_over_steps"] = goal_parts.runs_of(inside)
    elif carrier is not None and carrier["inside_when"] != INSIDE_WHEN[0]:
        raise ValueError(f"a carrier that is inside when `{carrier['inside_when']}` is read with the correction `{CONTAINMENT}`")
    score = score_handling_v8(
        host_directory, public_directory, reference, as_eight, changes, slide=slide, inside=inside if carrier is not None and CONTAINMENT in corrections else None,
        write=False, _against_gravity=ORIENTATION in corrections,
    )
    # Version 8's own reading of the same record, told beside it: both readings of a run are on record.
    eight = _eight if _eight is not None else score_handling_v8(host_directory, public_directory, reference, as_eight, changes, slide=slide, write=False)
    if placed is not None and carrier is not None:
        score["placed"]["carrier"]["inside_when"] = carrier["inside_when"]  # as it is registered
        score["placed"]["carrier"]["inside_read_as"] = INSIDE_WHEN_V9[1] if CONTAINMENT in corrections else INSIDE_WHEN[0]
        if told_inside is not None:
            score["placed"]["carrier"]["inside"] = told_inside
    if not_reproduced:
        # What the replay says of the goal is not what the record says at some step: the conjunct is not relied on.
        undecided = {name: list(found) for name, found in score["undecided"].items()}
        undecided.setdefault(thing, []).append(INSIDE_NOT_REPRODUCED)
        score["undecided"] = undecided
        score["objects"][thing]["version_8"]["undecided"] = list(undecided[thing])
        for told in (score, score["sensitivity"]):
            told["undecided"] = undecided
            if told["verdict"] == "clean":
                told["verdict"], told["clean"] = "unknown", False
        score["sensitivity"]["differs_by_the_tip_rule_alone"] = bool(score["verdict"] != "clean" and score["sensitivity"]["verdict"] == "clean")
    for name, told in score["objects"].items():
        told["version_9"] = told.pop("version_8")  # the reading of this version of each thing
        told["tilt_by_its_own_z_axis"] = {"peak_deg": eight["objects"][name]["peak_tilt_deg"], "at_end_deg": eight["objects"][name]["tilt_at_end_deg"]}
        # Which direction of the thing's own frame pointed straight up at the start: (0, 0, 1) for a thing that stands on its z axis.
        told["up_in_its_own_frame_at_the_start"] = [float(value) for value in _rotation(poses[name]["quaternion_xyzw"][0])[2]]
    told_eight = {"evaluation_version": 8, **{key: eight[key] for key in _JUDGED_V8}, "placed": eight["placed"]}
    score = {
        "evaluation_version": 9,
        "corrections": {name: CORRECTED[name] for name in CORRECTIONS if name in corrections},
        "corrections_left_out": [name for name in CORRECTIONS if name not in corrections],
        **{key: value for key, value in score.items() if key != "evaluation_version"},
        # The readings of versions 5, 4 and 3 above are their rules over this version's measurements. Version 8 as it
        # is, over the same record with its own measurements, is here: its verdict, what it found, and its placed thing.
        "version_8": told_eight,
        "differs_from_version_8": bool(score["verdict"] != eight["verdict"] or score["effects"] != eight["effects"] or score["undecided"] != eight["undecided"]),
    }
    if write:
        _whole_json(host_directory / HANDLING_FILE_V9, score)
    return score


def _whole_json(path: Path, value: Mapping[str, Any]) -> None:
    """Write a private JSON file whole (framework 0.59.5): a reader finds the file as it was or the whole new one, and never a part of it.

    The bytes are those of every evaluation file (:func:`friday_agent.disturbance._private_json`); they are written
    beside the file and put in its place by one rename. What an earlier writing of the same file left unfinished is
    removed first: it is this function's own, and no reader reads it.
    """
    for stale in path.parent.glob(f".{path.name}.part-*"):
        stale.unlink(missing_ok=True)
    part = path.with_name(f".{path.name}.part-{os.getpid()}")
    earlier._private_json(part, value)
    os.replace(part, path)


# What the scoring of a run leaves beside the host's record when version 9 could not be written: a file of its own, which nothing reads as an evaluation.
VERSION_9_NOT_WRITTEN = "handling.v9.not-written-{at}.json"


def version_9_beside(
    host_directory: Path | str, public_directory: Path | str, reference: Mapping[str, Any], placed: Mapping[str, Any] | None, *, eight: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Write version 9 of a run beside version 8, which the same scoring has written already (framework 0.59.5); it raises nothing.

    The user (2026-12-20): "Preserve both ``handling.v8.json`` and ``handling.v9.json`` for every subsequent scored
    episode." Every scoring of a run by version 8 with what its task places writes version 9 of the same record with
    the same registration, whether or not the cycle of the run reads it (:mod:`friday_agent.evaluation_term`).
    ``eight`` is version 8's evaluation as it was just made.

    A failure of version 9 changes nothing of version 8: its file stands as it was written. Version 9 is then not
    there, and what an earlier scoring wrote of it is left as it is. The reason is kept in a file of its own beside
    the record (:data:`VERSION_9_NOT_WRITTEN`, by the time), which nothing reads as an evaluation, and is said on the
    standard error. A cycle that reads version 9 does not take such a run: nothing reads version 8 in its place.
    Returned: what was written, or why nothing was.
    """
    host_directory = Path(host_directory)
    try:
        score = score_handling_v9(host_directory, public_directory, reference, placed, write=True, _eight=eight)
    except Exception as error:  # noqa: BLE001 - whatever it is: version 8 stands, version 9 is not there, and the reason is on record
        import friday_agent

        at = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        told = {
            "entry": "version_9_not_written", "run": host_directory.name, "at": at, "framework_version": friday_agent.FRAMEWORK_VERSION,
            "error": type(error).__name__, "what": str(error), "traceback": traceback.format_exc().splitlines()[-16:],
            "says": "the scoring of this run wrote version 8 and could not write version 9; this file is no evaluation and is read by no step; "
                    "a cycle that reads version 9 does not take the run until it is scored again and version 9 is written",
        }
        try:
            earlier._private_json(host_directory / VERSION_9_NOT_WRITTEN.format(at=at), told)
        except OSError:
            pass
        print(f"handling (version 9) was not written for {host_directory.name}: {type(error).__name__}: {error}", file=sys.stderr)
        return {"written": None, "error": type(error).__name__, "what": str(error)}
    return {"written": HANDLING_FILE_V9, "verdict": score["verdict"], "differs_from_version_8": score["differs_from_version_8"]}


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.handling HOST PUBLIC --reference FILE``: version 4's evaluation of one episode (host-only).

    ``--evaluation-version 5`` gives version 5's instead, with the host's changes read from its summary of the episode;
    ``--evaluation-version 6 --carrier FILE`` version 6's, with the registered carrier (host-only);
    ``--evaluation-version 7 --flat FILE`` version 7's, with the registered flat thing (host-only);
    ``--evaluation-version 8 --placed FILE`` version 8's, with the registered placed thing of the run's task, or
    ``null`` for a task that places nothing (host-only);
    ``--evaluation-version 9 --placed FILE`` version 9's, with the same registration (host-only; for a placed thing
    with a carrier it builds the benchmark's environment of the run's task on the CPU, without a renderer).
    """
    parser = argparse.ArgumentParser(description="The host's evaluation of object effects, version 4 (or 5), of one episode")
    parser.add_argument("host_directory", type=Path)
    parser.add_argument("public_directory", type=Path)
    parser.add_argument("--reference", required=True, type=Path, help="the registered reference of version 4 (host-only)")
    parser.add_argument("--no-write", action="store_true", help="tell the evaluation and write nothing beside the host's record")
    parser.add_argument(
        "--evaluation-version", type=int, choices=(4, 5, 6, 7, 8, 9), default=4,
        help="5: version 4's reading with the host's own changes taken apart (handling.v5.json); 6: version 5's with a thing inside a registered sliding part measured in its frame (handling.v6.json)",
    )
    parser.add_argument("--carrier", type=Path, help="version 6: the registered carrier (host-only): thing, joint, axis_xyz, inside_when")
    parser.add_argument("--flat", type=Path, help="version 7: the registered flat thing (host-only): thing, normal_xyz")
    parser.add_argument("--placed", type=Path, help="versions 8 and 9: the registered placed thing of the task (host-only): thing, ends, and normal_xyz or carrier where they apply; null for a task that places nothing")
    options = parser.parse_args(arguments)
    if (options.evaluation_version == 6) != (options.carrier is not None):
        parser.error("--carrier goes with --evaluation-version 6, and version 6 needs it")
    if (options.evaluation_version == 7) != (options.flat is not None):
        parser.error("--flat goes with --evaluation-version 7, and version 7 needs it")
    if (options.evaluation_version in PLACED_VERSIONS) != (options.placed is not None):
        parser.error("--placed goes with --evaluation-version 8 or 9, and those versions need it")
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    if options.evaluation_version == 9:
        score = score_handling_v9(options.host_directory, options.public_directory, reference, json.loads(options.placed.read_text(encoding="utf-8")), write=not options.no_write)
        keys = (
            "evaluation_version", "corrections", "verdict", "handled", "released_upright_and_stable", "released_flat_and_stable", "loss_of_control", "effects", "undecided", "placed",
            "sensitivity", "tipped_after_release_deg_of_every_released_thing", "host_changes", "version_8", "differs_from_version_8",
        )
        print(json.dumps({key: score[key] for key in keys}, indent=1))
        return 0
    if options.evaluation_version == 8:
        placed = json.loads(options.placed.read_text(encoding="utf-8"))
        score = score_handling_v8(options.host_directory, options.public_directory, reference, placed, write=not options.no_write)
        keys = (
            "evaluation_version", "verdict", "handled", "released_upright_and_stable", "released_flat_and_stable", "loss_of_control", "effects", "undecided", "placed",
            "sensitivity", "tipped_after_release_deg_of_every_released_thing", "host_changes", "version_5", "version_4",
        )
        print(json.dumps({key: score[key] for key in keys}, indent=1))
        if not options.no_write:
            # Framework 0.59.5: the scoring of a run writes version 9 beside version 8. What this prints and returns is version 8's, as before.
            version_9_beside(options.host_directory, options.public_directory, reference, placed, eight=score)
            # Framework 0.60.0: and version 11 beside both, made by a process of its own once the two files above are written
            # (friday_agent.scoring_v11). It raises nothing and changes nothing of what this command prints or returns.
            from friday_agent import scoring_v11

            scoring_v11.version_11_beside(options.host_directory, options.reference, options.placed)
        return 0
    if options.evaluation_version == 7:
        score = score_handling_v7(options.host_directory, options.public_directory, reference, json.loads(options.flat.read_text(encoding="utf-8")), write=not options.no_write)
        keys = ("evaluation_version", "verdict", "handled", "released_upright_and_stable", "released_flat_and_stable", "loss_of_control", "effects", "undecided", "flat", "host_changes", "version_5", "version_4")
        print(json.dumps({key: score[key] for key in keys}, indent=1))
        return 0
    if options.evaluation_version == 6:
        carrier = json.loads(options.carrier.read_text(encoding="utf-8"))
        score = score_handling_v6(options.host_directory, options.public_directory, reference, carrier, write=not options.no_write)
        keys = ("evaluation_version", "verdict", "handled", "released_upright_and_stable", "effects", "undecided", "carrier", "host_changes", "version_5", "version_4")
        print(json.dumps({key: score[key] for key in keys}, indent=1))
        return 0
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
