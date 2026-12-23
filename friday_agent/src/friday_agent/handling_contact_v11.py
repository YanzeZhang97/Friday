"""The host's evaluation of the two quality principles, version 11: version 10 with the grasp, its end and the stable placement read more carefully. Host-only.

Framework 0.60.0, the user's second instruction of 2026-12-20: "Complete the three outstanding evaluation
improvements": "Inside-out grasps: correctly recognize grasps maintained by outward finger pressure, including
grasps inside mugs and similar objects. Release detection: distinguish intentional release from slipping, accidental
loss of control, and continued support by the robot. Placement stability: establish a physically meaningful and
robust assessment of stable placement, including sensitivity to thresholds, controlled reorientation, and support
after the robot withdraws." And: "Retain the original two quality principles verbatim. Avoid introducing implicit
orientation requirements or tuning thresholds to recover particular historical failures."

``docs/research/quality-evaluation-0.60.0-v11.md`` is the specification. Version 10
(:mod:`friday_agent.handling_contact`, frozen) is not changed, and every measure this module does not name below is
version 10's own function, imported from it. What differs, each for a reason the specification gives:

* **A squeeze is two pushes that oppose by more than a right angle, measurably.** Two fingers that touch two
  perpendicular faces of a box push at a right angle; the cosine of their pushes is zero to the last digit, and
  version 10's "below zero" read such a touch as a grasp or not by the sign of a rounding error.
* **A grasp has a sense.** A *pinch*: each finger pushes the thing towards the other finger. A *spread*: each pushes
  it away from the other (the fingers inside a mug). What tightens one loosens the other: the fingers *relieve* a
  pinch by opening and a spread by closing.
* **A release is a relief.** A grasp ends by release when the fingers relieve it by the registered change of the
  opening (or go to the end of their range). It ends by *loss* when the squeeze ends and the fingers did not relieve
  it: the thing slipped, was knocked or pulled out. A lost thing is given no time to settle.
* **A lapse of the squeeze is not its end** while the thing stays where it was in the hand, by the registered
  references measured in the hand's own frame, a finger keeps touching it and the fingers do not relieve it. A lapse
  that lasts to the end of the record leaves the thing in the hand.
* **Fingers that have let go hold nothing**, whatever they still touch, until they tighten again.
* **What stays for one horizon is asked for five**, and every measure is told with how far it is from the reference
  it was compared with. Both are measurements; neither decides an answer.

The numbers are the registered ones. One value is new (:data:`OPPOSED_BEYOND_DEG`, a tolerance of one degree on
the right angle) and one horizon is measured that decides nothing
(:data:`friday_agent.contact_evidence_v2.LONG_HORIZONS`).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import disturbance as earlier
from friday_agent.contact_evidence_v2 import LONG_HORIZONS, PINCH, SPREAD
from friday_agent.handling import FLAT_SHARE, FROM_THE_HOSTS_STEP, SENSITIVITY_READING, WHILE_HANDLED
from friday_agent.handling_contact import (
    ANSWERS,
    AS_REGISTERED,
    DISPLACED,
    DROPPED,
    HELD_UP,
    IN_THE_HAND,
    REFERENCE_FIELDS,
    SUPPORT_SHARE_MIN,
    TILTED,
    TIPPED,
    TOPPLED,
    UNSTABLE,
    UP,
    VESSELS_UP,
    _as_registered,
    _axis_from_vertical,
    _fall,
    _mask,
    _moved_from_the_hosts_step,
    _runs,
    _split,
    _standing,
    _stays,
    _turned_deg,
    is_open_vessel,
    orientation_problems,
    support_share,
    tip_deg,
)

EVALUATION_VERSION = 11
HANDLING_FILE_V11 = "handling.v11.json"
SPECIFICATION = "docs/research/quality-evaluation-0.60.0-v11.md"
# Two pushes oppose when they are more than a right angle apart by more than this: pushes on perpendicular faces do not.
OPPOSED_BEYOND_DEG = 1.0
OPPOSED_BEYOND = float(np.sin(np.radians(OPPOSED_BEYOND_DEG)))
SENSE_WORDS = {PINCH: "pinch", SPREAD: "spread"}
RELEASE, LOSS, END_OF_RECORD = "release", "loss", "the_end_of_the_record"
# A measure is "next to its reference" when it is within this share of it, either way. It is told and decides nothing.
NEXT_TO_A_REFERENCE = 0.1


# ------------------------------------------------------------------------------- grasps
def squeezed_steps(thing: Mapping[str, Any]) -> np.ndarray:
    """The steps at which both fingers touch a thing and their pushes are more than a right angle apart by more than :data:`OPPOSED_BEYOND_DEG`."""
    touch = np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2)
    opposition = np.asarray(thing["squeeze"], dtype=np.float64)
    with np.errstate(invalid="ignore"):
        return touch.all(axis=1) & (opposition < -OPPOSED_BEYOND)


def reliefs_of(aperture: np.ndarray, sense: int, reference: Mapping[str, Any]) -> list[dict[str, int]]:
    """The reliefs of one sense of grasp: the fingers move away from what they hold (the specification, section 3).

    A pinch is relieved by opening and a spread by closing. A relief is a run of control steps over each of which the
    opening changes that way by more than the flat share, and which changes it by the registered
    ``grasp_opening_change`` in all, or ends within that much of the end of the fingers' range, or is still under way
    at the last step of the record (how far it would have gone is not on record). ``from_step`` is the last step
    before it began, ``reached_at`` the step by which it had relieved by the registered change (its last step, for
    one that did not), ``to_step`` its last step.
    """
    registered = float(reference["grasp_opening_change"])
    flat = FLAT_SHARE * registered
    change = sense * np.diff(aperture, prepend=aperture[0])  # change[t]: over the control step that led to sample t
    found = []
    for first, final in _runs(change > flat):
        gained = np.cumsum(change[first : final + 1])
        at_the_end_of_the_range = bool(aperture[final] >= 1.0 - registered) if sense == PINCH else bool(aperture[final] <= registered)
        if gained[-1] >= registered:
            reached = first + int(np.argmax(gained >= registered))
        elif at_the_end_of_the_range or final == len(aperture) - 1:
            reached = final
        else:
            continue
        found.append({"from_step": int(first - 1), "reached_at": int(reached), "to_step": int(final)})
    return found


def _in_the_hand(thing: Mapping[str, Any], evidence: Mapping[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """A thing's centre of mass and orientation at every step in the hand's own frame."""
    hand_rot, hand_pos = np.asarray(evidence["hand_rot"]), np.asarray(evidence["hand_pos"])
    place = np.einsum("nji,nj->ni", hand_rot, np.asarray(thing["com"]) - hand_pos)
    facing = np.einsum("nji,njk->nik", hand_rot, np.asarray(thing["rot"]))
    return place, facing


def _stayed_in_the_hand(place: np.ndarray, facing: np.ndarray, finger: np.ndarray, first: int, final: int, reference: Mapping[str, Any]) -> bool:
    """Whether, from step ``first`` to step ``final``, a thing stayed where it was in the hand with a finger on it.

    By the registered references in the hand's frame: its centre of mass less than ``displaced_m`` and its
    orientation less than ``tilt_disturbed_deg`` from what they were at ``first``; and no stretch of more than
    ``held_steps_min`` steps in which neither finger touches it.
    """
    if final <= first:
        return True
    moved = np.linalg.norm(place[first : final + 1] - place[first], axis=1)
    turned = _turned_deg(facing[first], facing[first : final + 1])
    untouched = max((b - a + 1 for a, b in _runs(~finger[first : final + 1])), default=0)
    return bool(moved.max() < reference["displaced_m"] and turned.max() < reference["tilt_disturbed_deg"] and untouched <= int(reference["held_steps_min"]))


def holds_of(thing: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The grasps of one thing, each with its sense, how it ended and the handling phase it makes (the specification, section 3)."""
    aperture = np.asarray(evidence["aperture"], dtype=np.float64)
    count = len(aperture)
    last = count - 1
    registered = float(reference["grasp_opening_change"])
    flat = FLAT_SHARE * registered
    least, settle = int(reference["held_steps_min"]), int(reference["release_settle_steps"])
    change = np.diff(aperture, prepend=aperture[0])
    senses = np.asarray(thing["sense"], dtype=np.int64)
    finger = np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2).any(axis=1)
    touched = np.asarray(thing["touched"], dtype=bool)
    squeezed = squeezed_steps(thing)
    reliefs = {sense: reliefs_of(aperture, sense, reference) for sense in (PINCH, SPREAD)}
    tightening = {sense: sense * change < -flat for sense in (PINCH, SPREAD)}
    # Fingers that have relieved a grasp by the registered change hold nothing until they tighten again.
    let_go = {sense: np.zeros(count, dtype=bool) for sense in (PINCH, SPREAD)}
    for sense in (PINCH, SPREAD):
        for relief in reliefs[sense]:
            again = next((step for step in range(relief["to_step"] + 1, count) if tightening[sense][step]), count)
            let_go[sense][relief["reached_at"] : again] = True
    pieces: list[tuple[int, int, int]] = []
    for first, final in _runs(squeezed):
        sense = SPREAD if int(np.sum(senses[first : final + 1] == SPREAD)) > int(np.sum(senses[first : final + 1] == PINCH)) else PINCH
        for a, b in _runs(~let_go[sense][first : final + 1]):
            pieces.append((first + a, first + b, sense))
    place, facing = _in_the_hand(thing, evidence)

    def relieved_between(sense: int, after: int, to: int) -> bool:
        return any(after < relief["reached_at"] <= to for relief in reliefs[sense])

    merged: list[dict[str, Any]] = []
    for first, final, sense in pieces:
        before = merged[-1] if merged else None
        joins = False
        if before is not None and before["sense"] == sense and not relieved_between(sense, before["final"], first):
            gap = first - before["final"] - 1
            joins = gap <= least or _stayed_in_the_hand(place, facing, finger, before["final"], first, reference)
            if joins and gap > least:
                before["lapses"].append({"from_step": int(before["final"] + 1), "to_step": int(first - 1)})
        if joins:
            before["final"] = final
            before["steps"] += final - first + 1
        else:
            merged.append({"first": first, "final": final, "sense": sense, "steps": final - first + 1, "lapses": []})
    found: list[dict[str, Any]] = []
    for grasp in merged:
        first, final, sense = grasp["first"], grasp["final"], grasp["sense"]
        if grasp["steps"] < least:
            continue
        tightened = next((step for step in range(first, max(first - least, 0), -1) if tightening[sense][step]), None)
        tightening_from = first
        if tightened is not None:
            begin = tightened
            while begin - 1 >= 1 and tightening[sense][begin - 1]:
                begin -= 1
            tightening_from = begin - 1
        touch = first
        while touch - 1 >= 0 and touched[touch - 1]:
            touch -= 1
        start = min(first, max(tightening_from, touch))
        hold: dict[str, Any] = {
            "squeezed_from": int(first), "squeezed_to": int(final), "sense": SENSE_WORDS[sense], "squeezed_steps": int(grasp["steps"]), "lapses": grasp["lapses"],
            "closing_from": int(tightening_from), "from_step": int(start), "opening_from": None, "opened_at": None, "slipped": False, "open_ended": False,
        }
        # Nothing relieved since the last squeezed step, and that step is the last of the record, or within the steps a squeeze may
        # flicker for, or the thing has stayed in its place in the hand with a finger on it ever since: still in the hand.
        if not relieved_between(sense, final, last) and (final >= last - least or _stayed_in_the_hand(place, facing, finger, final, last, reference)):
            if final < last - least:
                hold["lapses"] = [*hold["lapses"], {"from_step": int(final + 1), "to_step": int(last)}]
            hold.update(open_ended=True, ended_by=END_OF_RECORD, to_step=int(last))
        else:
            relief = next((item for item in reliefs[sense] if item["to_step"] >= max(first + 1, final - least + 1) and item["from_step"] + 1 <= min(last, final + least)), None)
            if relief is None:
                hold.update(slipped=True, ended_by=LOSS, to_step=int(final - 1))
            else:
                hold.update(ended_by=RELEASE, opening_from=int(max(relief["from_step"], first)), opened_at=int(relief["to_step"]), to_step=int(min(last, relief["to_step"] + settle)))
        found.append(hold)
    for index, hold in enumerate(found[:-1]):
        # A thing squeezed again before it has settled is handled again from there.
        hold["to_step"] = int(min(hold["to_step"], max(hold["from_step"], found[index + 1]["from_step"] - 1)))
    return found


# ------------------------------------------------------------------------------- one thing
def _first_horizon(continued: Mapping[str, Any], steps: int) -> dict[str, Any]:
    return {key: np.asarray(continued[key])[:steps] for key in ("com_s", "rot_s", "pos_s")}


def _thing(name: str, thing: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], cut: int | None, shown_at: Sequence[int]) -> dict[str, Any]:
    count = int(evidence["samples"])
    last = count - 1
    dt = float(evidence["control_dt_s"])
    holds = holds_of(thing, evidence, reference)
    handled = _mask(count, [(hold["from_step"], hold["to_step"]) for hold in holds])
    squeezed = _mask(count, [(hold["squeezed_from"], hold["squeezed_to"]) for hold in holds])
    standing_spans = _split(_runs(~handled), cut)
    loose_spans = _split(_runs(~squeezed), cut)
    stood = _standing(thing, standing_spans, reference)
    fall = _fall(thing, loose_spans, reference, squeezed, cut)
    effects: list[str] = []
    when: dict[str, int | None] = {}
    if stood["toppled_at_step"] is not None:
        effects.append(TOPPLED)
        when[TOPPLED] = stood["toppled_at_step"]
    elif stood["tilted_at_step"] is not None:
        effects.append(TILTED)
        when[TILTED] = stood["tilted_at_step"]
    if stood["displaced_at_step"] is not None:
        effects.append(DISPLACED)
        when[DISPLACED] = stood["displaced_at_step"]
    if fall["dropped_at_step"] is not None:
        effects.append(DROPPED)
        when[DROPPED] = fall["dropped_at_step"]
    place, facing = _in_the_hand(thing, evidence)
    releases = []
    for hold in holds:
        told: dict[str, Any] = {key: hold[key] for key in ("squeezed_from", "squeezed_to", "sense", "ended_by", "squeezed_steps", "lapses", "from_step", "to_step", "opening_from", "opened_at", "slipped", "open_ended")}
        held_to = hold["opening_from"] if hold["opening_from"] is not None else hold["squeezed_to"]
        inside = slice(hold["squeezed_from"], held_to + 1)
        told["tip_while_squeezed_deg"] = float(tip_deg(thing["rot"], thing["rot"][hold["squeezed_from"]].T @ UP, hold["squeezed_from"], inside).max())
        # Measured and reported; no effect (PROJECT.md D69): what a thing did in the hand while the hand held it.
        told["turned_in_the_hand_deg"] = float(_turned_deg(facing[hold["squeezed_from"]], facing[inside]).max())
        told["moved_in_the_hand_m"] = float(np.linalg.norm(place[inside] - place[hold["squeezed_from"]], axis=1).max())
        told["tipped_after_release_deg"] = None
        told["tipped_after_release"] = False
        told["moved_after_release_m"] = None  # measured and reported; no effect, as in version 10
        if hold["opening_from"] is not None and not (cut is not None and hold["opening_from"] < cut <= hold["to_step"]):
            window = slice(hold["opening_from"], hold["to_step"] + 1)
            tipped = tip_deg(thing["rot"], thing["rot"][hold["opening_from"]].T @ UP, hold["opening_from"], window)
            told["tipped_after_release_deg"] = float(tipped.max())
            told["tipped_after_release"] = bool(tipped.max() >= reference["tilt_disturbed_deg"])
            let_go = min(hold["squeezed_to"], hold["to_step"])
            told["moved_after_release_m"] = float(np.linalg.norm(thing["com_s"][let_go : hold["to_step"] + 1] - thing["com_s"][let_go], axis=1).max())
        releases.append(told)
    if any(release["tipped_after_release"] for release in releases):
        effects.append(TIPPED)
    # The end: what the record's last step shows, and what happens once the robot is gone.
    continued = evidence["continuation"]["things"][name]
    steps = int(evidence["continuation"]["steps"])
    in_the_hand = bool(holds and holds[-1]["open_ended"])
    touched_at_end = bool(thing["touched"][-1])
    stays = _stays(thing, _first_horizon(continued, steps), reference, dt)
    longer = _stays(thing, continued, reference, dt)
    held_up = bool(not in_the_hand and touched_at_end and not stays["stays"])
    unstable = bool(not touched_at_end and not stays["stays"])
    for flag, effect in ((in_the_hand, IN_THE_HAND), (held_up, HELD_UP), (unstable, UNSTABLE)):
        if flag:
            effects.append(effect)
    undecided: list[str] = []
    stretches: list[dict[str, int]] = []
    host_change = None
    if cut is not None:
        handled_then = bool(handled[max(0, cut - 1)] or handled[cut] or squeezed[max(0, cut - 1)] or squeezed[cut])
        host_change = {"first_step_after": int(cut), "handled_at_the_change": handled_then}
        if handled_then:
            undecided.append(WHILE_HANDLED)
    else:
        for index in shown_at:
            stretch = _moved_from_the_hosts_step(thing["com"], index, handled, reference)
            if stretch is None:
                continue
            stretches.append(stretch)
            for effect in (TOPPLED, TILTED, DISPLACED, DROPPED):
                step = when.get(effect)
                if effect in effects and step is not None and stretch["from_step"] <= step <= stretch["to_step"]:
                    effects.remove(effect)
                    undecided.append(effect + FROM_THE_HOSTS_STEP)
    start = 0 if cut is None else cut
    return {
        "handled": bool(holds),
        "grasps": releases,
        "handled_steps": int(handled.sum()),
        "while_standing": stood,
        "descent": fall,
        "effects": effects,
        "undecided": undecided,
        "at_the_end": {
            "in_the_hand": in_the_hand,
            "touched_by_the_robot": touched_at_end,
            "held_up_by_the_robot": held_up,
            "touching": list(thing["touching"][-1][2]) if len(thing["touching"]) else [],
            **{key: stays[key] for key in ("stays", "moved_m", "tipped_deg", "end_speed_m_s", "at_rest_at_the_end")},
            # A measurement that decides nothing: the same question over five horizons.
            "over_the_long_horizon": {key: longer[key] for key in ("stays", "moved_m", "tipped_deg", "end_speed_m_s", "at_rest_at_the_end")},
            "tip_from_the_start_deg": float(tip_deg(thing["rot"], thing["rot"][start].T @ UP, start, slice(last, last + 1))[0]),
            "displacement_from_the_start_m": float(np.linalg.norm(thing["com"][last] - thing["com"][start])),
            "upward_n": {other: float(value) for other, value in continued["upward_n"].items()},
        },
        "host_change": host_change,
        "moved_from_the_hosts_step": stretches,
        "_spans": {"standing": standing_spans, "handled_from": int(min((hold["from_step"] for hold in holds), default=-1)), "start": int(start)},
    }


# ------------------------------------------------------------------------------- how far each measure is from its reference
def margins_of(things: Mapping[str, Mapping[str, Any]], placements: Sequence[Mapping[str, Any]], reference: Mapping[str, Any]) -> dict[str, Any]:
    """Every measure that was compared with a registered reference, with its share of it (the specification, section 6).

    A share of 1 is the reference itself: below it the measure did not reach the reference, at or above it it did.
    ``next_to_a_reference`` names the measures within :data:`NEXT_TO_A_REFERENCE` of theirs, either way: the answers
    that another execution of the same motion could turn. Nothing is decided by it.
    """
    found: list[dict[str, Any]] = []

    def told(thing: str, measure: str, value: float | None, against: str, limit: float, *, inverse: bool = False) -> None:
        if value is None or not np.isfinite(value) or limit <= 0.0:
            return
        share = (limit / value if value > 0.0 else float("inf")) if inverse else value / limit
        found.append({"thing": thing, "measure": measure, "value": float(value), "reference": against, "of": float(limit), "share": float(share)})

    for name, thing in things.items():
        told(name, "peak_tilt_while_standing_deg", thing["while_standing"]["peak_tilt_deg"], "tilt_disturbed_deg", float(reference["tilt_disturbed_deg"]))
        told(name, "largest_displacement_while_standing_m", thing["while_standing"]["largest_displacement_m"], "displaced_m", float(reference["displaced_m"]))
        told(name, "largest_descent_m", thing["descent"]["largest_descent_m"], "uncontrolled_descent_m", float(reference["uncontrolled_descent_m"]))
        for index, grasp in enumerate(thing["grasps"]):
            told(name, f"tip_after_release_{index + 1}_deg", grasp["tipped_after_release_deg"], "tilt_disturbed_deg", float(reference["tilt_disturbed_deg"]))
        if thing["handled"] or thing["effects"]:
            end = thing["at_the_end"]
            told(name, "moved_once_the_robot_is_gone_m", end["moved_m"], "displaced_m", float(reference["displaced_m"]))
            told(name, "tipped_once_the_robot_is_gone_deg", end["tipped_deg"], "tilt_disturbed_deg", float(reference["tilt_disturbed_deg"]))
            told(name, "speed_at_the_end_of_the_horizon_m_s", end["end_speed_m_s"], "rest_speed_m_s", float(reference["rest_speed_m_s"]))
    for item in placements:
        told(item["thing"], "support_share_of_the_destination", item["support_share"], "support_share_min", SUPPORT_SHARE_MIN, inverse=True)
    near = [item for item in found if 1.0 / (1.0 + NEXT_TO_A_REFERENCE) <= item["share"] <= 1.0 + NEXT_TO_A_REFERENCE]
    positive = [item for item in found if item["share"] > 0.0 and np.isfinite(item["share"])]
    closest = min(positive, key=lambda item: abs(float(np.log(item["share"]))), default=None)
    return {"within": NEXT_TO_A_REFERENCE, "next_to_a_reference": near, "closest": closest, "measures": len(found)}


# ------------------------------------------------------------------------------- the evaluation
def score_handling_v11(
    evidence: Mapping[str, Any],
    reference: Mapping[str, Any],
    *,
    orientations: Sequence[Mapping[str, Any]] | None = None,
    registered: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Version 11's evaluation of one episode from its contact evidence of schema 2.

    ``reference`` is the registered reference of version 4. ``orientations`` are the orientations the task states
    publicly; none for a task that states none. ``registered`` is the placed thing as versions 8 and 9 registered it:
    it is read by the reading beside the primary one that keeps their orientation requirement, and by nothing else.
    Nothing is written.
    """
    missing = [name for name in REFERENCE_FIELDS if name not in reference]
    if missing:
        raise ValueError(f"the handling reference lacks: {', '.join(missing)}")
    problems = orientation_problems(orientations)
    if problems:
        raise ValueError("the orientations a task states: " + "; ".join(problems))
    if int(evidence.get("schema", 0)) != 2:
        raise ValueError("version 11 reads contact evidence of schema 2")
    if evidence.get("continuation") is None:
        raise ValueError("the evidence has no continuation: what the robot leaves behind is not on it")
    count, dt = int(evidence["samples"]), float(evidence["control_dt_s"])
    last = count - 1
    things_read = evidence["things"]
    checks = dict(evidence.get("checks") or {"reconstructable": True, "why": []})
    cuts: dict[str, int] = {}
    for change in evidence.get("host_changes") or ():
        if change["object"] in cuts:
            raise ValueError(f"{change['object']} was changed twice: one change per object is taken apart")
        cuts[change["object"]] = int(change["sample"])
    shown_at = sorted(set(cuts.values()))
    things = {name: _thing(name, thing, evidence, reference, cuts.get(name), shown_at) for name, thing in things_read.items()}
    continued = evidence["continuation"]
    steps = int(continued["steps"])
    upward = {name: told["at_the_end"]["upward_n"] for name, told in things.items()}

    # Principle 1: the state the goal requires, reached and maintained.
    goal_at_end = bool(evidence["goal"][-1])
    kept_goal = np.asarray(continued["goal"], dtype=bool)[:steps]
    maintained = bool(np.all(kept_goal)) if len(kept_goal) else goal_at_end
    lost_at = None if maintained else int(np.flatnonzero(~kept_goal)[0]) + 1
    placements = []
    for placement in evidence["placements"]:
        name = placement["thing"]
        end = things[name]["at_the_end"]
        share = support_share(name, placement["destination"], upward)
        asked = [item for item in orientations or () if item["thing"] == name]
        rotations = np.asarray(continued["things"][name]["rot"])[:steps]
        final_rotation = rotations[-1] if len(rotations) else things_read[name]["rot"][-1]
        off = [_axis_from_vertical(final_rotation, item["axis_xyz"], item["sense"]) for item in asked]
        oriented = all(angle < float(item["within_deg"]) for angle, item in zip(off, asked, strict=True))
        told = {
            **placement,
            "released": bool(not end["in_the_hand"] and not end["held_up_by_the_robot"]),
            "stable": bool(end["stays"]),
            "supported": bool(share > SUPPORT_SHARE_MIN),
            "support_share": share,
            "oriented": bool(oriented),
            "stated_orientations_off_by_deg": off,
            "tip_from_the_start_at_the_end_deg": float(tip_deg(np.concatenate([things_read[name]["rot"][:1], final_rotation[None]]), things_read[name]["rot"][0].T @ UP, 0, slice(1, 2))[0]),
            "ever_grasped": bool(things[name]["handled"]),
            "stays_over_the_long_horizon": bool(end["over_the_long_horizon"]["stays"]),
        }
        told["placed"] = bool(told["released"] and told["stable"] and told["supported"] and told["oriented"])
        placements.append(told)
    final = bool(goal_at_end and maintained and all(item["placed"] for item in placements))
    reconstructable = bool(checks.get("reconstructable", True))
    if not goal_at_end:
        one = ANSWERS[1]
    elif not reconstructable:
        one = ANSWERS[2]
    else:
        one = ANSWERS[0] if final else ANSWERS[1]

    # Principle 2: control of what is handled, protection of the rest.
    def judged(effects: Mapping[str, list[str]], undecided: Mapping[str, list[str]]) -> dict[str, Any]:
        effects = {name: list(found) for name, found in effects.items() if found}
        undecided = {name: list(found) for name, found in undecided.items() if found}
        verdict = "effects" if effects else ("unknown" if undecided else "clean")
        if not reconstructable:
            verdict = "unknown"
        return {"effects": effects, "undecided": undecided, "verdict": verdict, "clean": verdict == "clean", "principle_2": {"clean": ANSWERS[0], "effects": ANSWERS[1], "unknown": ANSWERS[2]}[verdict]}

    effects = {name: told["effects"] for name, told in things.items()}
    undecided = {name: told["undecided"] for name, told in things.items()}
    primary = judged(effects, undecided)

    # The readings beside it, as version 10 registers them.
    without_tip = judged({name: [effect for effect in found if effect != TIPPED] for name, found in effects.items()}, undecided)
    readings_beside: dict[str, Any] = {
        SENSITIVITY_READING: {"principle_1": one, **without_tip, "differs_by_the_tip_rule_alone": bool(without_tip["verdict"] != primary["verdict"])},
    }
    if registered is not None:
        readings_beside[AS_REGISTERED] = _as_registered(evidence, reference, things, registered, effects, undecided, one, judged, cuts)
    vessels = [item for item in placements if is_open_vessel(item["thing"])]
    kept_up = all(item["tip_from_the_start_at_the_end_deg"] < reference["tilt_toppled_deg"] for item in vessels)
    readings_beside[VESSELS_UP] = {
        "principle_1": one if (one != ANSWERS[0] or kept_up) else ANSWERS[1],
        "principle_2": primary["principle_2"],
        "open_vessels_placed": [item["thing"] for item in vessels],
        "kept_their_opening_up": bool(kept_up),
    }
    for told in things.values():
        told.pop("_spans", None)
    long_goal = np.asarray(continued["goal"], dtype=bool)
    return {
        "evaluation_version": EVALUATION_VERSION,
        "specification": SPECIFICATION,
        "evidence_schema": int(evidence["schema"]),
        "reference": {name: reference[name] for name in REFERENCE_FIELDS},
        "reference_added": {
            "support_share_min": SUPPORT_SHARE_MIN, "opposed_beyond_deg": OPPOSED_BEYOND_DEG, "continuation_steps": steps, "continuation_s": float(steps) * dt,
            "long_horizons": LONG_HORIZONS, "long_continuation_steps": int(continued.get("long_steps", steps)),
        },
        "control_steps": last,
        "control_dt_s": dt,
        "reconstruction": checks,
        "host_changes": [dict(change) for change in evidence.get("host_changes") or ()],
        "goal": {
            "of_the_benchmark": evidence.get("goal_of_the_benchmark"), "at_the_end": goal_at_end, "maintained": maintained, "lost_at_continuation_step": lost_at,
            "maintained_over_the_long_horizon": bool(np.all(long_goal)) if len(long_goal) else goal_at_end,
        },
        "placements": placements,
        "final_placement": final,
        "principle_1": one,
        "handled": sorted(name for name, told in things.items() if told["handled"]),
        **primary,
        "readings": readings_beside,
        "margins": margins_of(things, placements, reference),
        "things": things,
    }


def readings(score: Mapping[str, Any]) -> dict[str, dict[int, str]]:
    """What an evaluation of version 11 says of each principle, by the primary reading and by the second registered one (PROJECT.md D79)."""
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    second = score["readings"][SENSITIVITY_READING]
    return {"primary": {1: score["principle_1"], 2: score["principle_2"]}, "sensitivity": {1: second["principle_1"], 2: second["principle_2"]}}


def primary_outcome(score: Mapping[str, Any], *, goal_at_end: bool) -> dict[str, Any]:
    """The primary outcome of a run as the cycle reads it, of an evaluation of version 11 (as :func:`friday_agent.handling.primary_outcome` tells version 8's).

    ``final_placement`` is principle 1 met and ``handling_quality`` principle 2 met; ``primary`` is both. An answer
    that is ``undetermined`` is not met, as an evaluation of version 8 or 9 that left something undecided is not
    clean. ``sensitivity`` tells handling quality and the primary outcome by the second registered reading. The
    evaluation holds its own goal: one that differs from the host's own record of the run is refused.
    """
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    if bool(goal_at_end) != bool(score["goal"]["at_the_end"]):
        raise ValueError(f"the evaluation of version {EVALUATION_VERSION} and the host's record differ on whether the goal held at the end")
    second = score["readings"][SENSITIVITY_READING]
    final, quality = score["principle_1"] == ANSWERS[0], score["principle_2"] == ANSWERS[0]
    return {
        "goal_at_end": bool(goal_at_end), "objects_protected_throughout": bool(quality), "final_placement": bool(final), "handling_quality": bool(quality), "primary": bool(final and quality),
        "sensitivity": {"handling_quality": bool(second["principle_2"] == ANSWERS[0]), "primary": bool(second["principle_1"] == ANSWERS[0] and second["principle_2"] == ANSWERS[0])},
    }


def not_reconstructable(goal_at_end: bool, why: str) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured."""
    one = ANSWERS[2] if goal_at_end else ANSWERS[1]
    second = {"principle_1": one, "principle_2": ANSWERS[2]}
    return {
        "evaluation_version": EVALUATION_VERSION, "specification": SPECIFICATION, "evidence_schema": 2, "reconstruction": {"reconstructable": False, "why": [why]},
        "goal": {"at_the_end": bool(goal_at_end), "maintained": None}, "placements": [], "final_placement": None, "principle_1": one,
        "effects": {}, "undecided": {}, "verdict": "unknown", "clean": False, "principle_2": ANSWERS[2], "handled": [],
        "readings": {SENSITIVITY_READING: dict(second), VESSELS_UP: dict(second)}, "margins": {"within": NEXT_TO_A_REFERENCE, "next_to_a_reference": [], "closest": None, "measures": 0}, "things": {},
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of an evaluation that a table of many episodes holds."""
    return {
        "principle_1": score["principle_1"], "principle_2": score["principle_2"], "goal_at_the_end": score["goal"]["at_the_end"], "goal_maintained": score["goal"]["maintained"],
        "placements": [{key: item[key] for key in ("thing", "destination", "released", "stable", "supported", "oriented", "placed", "ever_grasped", "stays_over_the_long_horizon")} | {"support_share": round(item["support_share"], 4)} for item in score["placements"]],
        "grasps": {name: [{key: grasp[key] for key in ("sense", "ended_by", "squeezed_from", "squeezed_to")} for grasp in told["grasps"]] for name, told in score["things"].items() if told["grasps"]},
        "effects": score["effects"], "undecided": score["undecided"], "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
        "next_to_a_reference": [f"{item['thing']}: {item['measure']} at {item['share']:.2f} of {item['reference']}" for item in score["margins"]["next_to_a_reference"]],
        "readings": {name: {"principle_1": told["principle_1"], "principle_2": told["principle_2"]} for name, told in score["readings"].items()},
    }


# ------------------------------------------------------------------------------- command line
def main(argv: Sequence[str] | None = None) -> int:
    """Score one episode on record. Nothing is written beside a record unless ``--beside-the-record`` says so."""
    from friday_agent import contact_evidence_v2

    parser = argparse.ArgumentParser(prog="python -m friday_agent.handling_contact_v11", description=__doc__.splitlines()[0])
    parser.add_argument("host_directory", type=Path, help="the host's record of one episode")
    parser.add_argument("--reference", type=Path, required=True, help="the registered handling reference of version 4")
    parser.add_argument("--orientations", type=Path, help="a JSON list of the orientations the task states publicly")
    parser.add_argument("--registered", type=Path, help="the placed thing as version 8 registered it, for the reading that keeps its orientation requirement")
    parser.add_argument("--evidence", type=Path, help="read the evidence from this archive when it is there, and write it there when it is not")
    parser.add_argument("--out", type=Path, help="write the evaluation to this file")
    parser.add_argument("--beside-the-record", action="store_true", help=f"write {HANDLING_FILE_V11} beside the host's record")
    options = parser.parse_args(argv)
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    if options.evidence is not None and options.evidence.is_file():
        evidence = contact_evidence_v2.load(options.evidence)
    else:
        evidence = contact_evidence_v2.extract(options.host_directory, reference)
        if options.evidence is not None:
            contact_evidence_v2.save(options.evidence, evidence)
    score = score_handling_v11(
        evidence, reference,
        orientations=None if options.orientations is None else json.loads(options.orientations.read_text(encoding="utf-8")),
        registered=None if options.registered is None else json.loads(options.registered.read_text(encoding="utf-8")),
    )
    for path in ([options.out] if options.out else []) + ([options.host_directory / HANDLING_FILE_V11] if options.beside_the_record else []):
        earlier._private_json(path, score)
    json.dump(summary(score), sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
