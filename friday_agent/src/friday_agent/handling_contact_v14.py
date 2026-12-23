"""The host's evaluation of the two quality principles, version 14: a third candidate beside versions 11, 12 and 13. Host-only.

Friday 1.0.1, track F (execution quality and physical evaluation). **A candidate: no campaign is judged by it, nothing
registers it, and it writes nothing beside a record.** Versions 11, 12 and 13 are not changed: this module calls
version 12 as it is and judges with version 13's own rules, on the same evidence (schema 2), so an episode on record
is read again without a simulator. The two principles are the registered ones, word for word. Principle 1 is version
12's answer. Version 14 is version 13 in everything but one question: **when a thing that no grasp holds is moved,
was it handled?**

Versions 9 and 11 know one way of handling, the squeeze of two fingers: every other movement of a thing by the
registered displacement is ``displaced_while_not_handled``, a deliberate push exactly as a collision. Versions 12 and
13 exempt the first argument of an ``on`` or ``in`` of the goal while a finger touches it, whatever the contact was.
The registered principle says "the robot should maintain control of what it handles and protect surrounding objects.
Purposeful contact and relocation are allowed." Purpose is not on a record. What a record shows is whether the
thing's motion was the end effector's motion until the thing was at rest again; so, for every thing alike:

    **Handling is a squeeze of the fingers or a controlled contact of the fingers. What a thing moves in a
    controlled contact, together with the hand, is its relocation and is taken out of its trajectory; every rule of
    version 13 then reads the thing as before.**

A *contact* of the fingers with a thing that stands (no handling phase of versions 11 to 13 holds it) is a run of
samples in which a finger touches it; runs no more than ``held_steps_min`` samples apart are one contact. A contact
is *controlled* when

* **C1** the touching body is a finger (a contact by another part of the robot, by a carried thing or by a part of
  a fixture is no contact of the fingers);
* **C3** no sample of it lies within a grasp of another thing (from its first squeezed step to its last);
* **C4** the thing is at rest when the fingers leave it: its speed over the last step of the contact is at most the
  registered ``rest_speed_m_s`` (the backward difference, as version 13 reads a let-go state), or the contact passes
  into a grasp of the same thing (the push-grasp).

A step of a controlled contact *relocates* when a finger touches the thing at both of its ends and

* **C2** ``|dp| < min(|dx|, |d|)``: with ``dx`` the thing's displacement in the frame of what bears it, ``d`` the
  displacement it would have had there had it been rigid in the hand's frame, and ``dp`` its displacement in the
  hand's frame (``|dx - d| = |dp|``). The thing's motion and the hand's carrying are nearer to each other than
  either is to rest. No number is chosen; in one dimension the condition reads ``v_thing / v_hand`` in (1/2, 2).

The *free trajectory* of a thing over a standing phase is its trajectory in its bearer's frame with the
displacement of every relocating step taken out. It is ``displaced_while_not_handled`` when the free trajectory is
at or beyond the registered ``displaced_m`` from where the phase began: version 11's rule on the free trajectory.
With no relocating step this is version 11's reading exactly. Tilt, toppling, the ends of the record, every release
and every other thing are read by version 13 unchanged.

What C4 is: not a physical distinction (at these speeds friction stops a thing within micrometres whether the hand
stopped first or not) but the only sign on a record that the robot ended the motion itself. It is the condition
that keeps an empty hand which sweeps a thing along and goes on from being read as a push, and it refuses a
deliberate push that ends in motion. The three numbers are registered references; ``rest_speed_m_s`` and
``held_steps_min`` are used here in a role they were not registered for (one step of a contact; a finger's touch).

Two evaluations are frozen together (:data:`SCOPES`): ``every_thing`` (the candidate: one definition for every
thing, so a goal's thing that a finger struck, grazed or swept along is displaced again, as in version 11) and
``goal_named_as_13`` (the goal's placed things exactly as version 13 reads them, every other thing by this rule:
it can only accept more than version 13).

A refusal carries its reason (:data:`CAUSES`): the free path of a thing is told by what made it. Functional
relevance is never required: a relocated thing the goal does not name, with nothing on record to show a use (another
thing later resting in the place it left), gets the note ``use_not_on_record``, which is counted and denies no
credit. The evaluator reads no skill name, no step name, no text of a role and no declared intention: nothing of
the kind is in its inputs.

The design, the adversarial constructions, what the evidence cannot carry and the readings told beside are in the
track's host-only document (``v14/DESIGN-14.md`` with its Amendment 1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from friday_agent.handling import FROM_THE_HOSTS_STEP
from friday_agent.handling_contact import ANSWERS, DISPLACED, UP, _first, _mask, _runs, _split
from friday_agent.handling_contact_v11 import NEXT_TO_A_REFERENCE
from friday_agent.handling_contact_v12 import MAGNITUDES, score_handling_v12
from friday_agent.handling_contact_v13 import G, UNKNOWN, _assumed, _hull, _incidents, _judge, _ordered, _read, _scaled, _scales, bounds_of, shape_for
from friday_agent.handling_contact_v13 import not_reconstructable as _not_reconstructable_v13

EVALUATION_VERSION = 14
HANDLING_FILE_V14 = "handling.v14.json"
STATUS = "candidate: it decides nothing in any campaign"
EVERY_THING, GOAL_NAMED_AS_13 = "every_thing", "goal_named_as_13"
SCOPES = (EVERY_THING, GOAL_NAMED_AS_13)
SYMMETRIC, ONE_SIDED = "symmetric", "one_sided"
LAST_STEP, WINDOW, THREE_POINT, OFF = "last_step", "window", "three_point", "off"
REGISTERED, NONE = "registered", "none"
# The frozen candidate is the one with these. Every other value is a reading told beside it.
OPTIONS = {"scope": EVERY_THING, "coupling": SYMMETRIC, "rest": LAST_STEP, "rest_factor": 1.0, "gaps": REGISTERED}
ALLOWED = {"scope": SCOPES, "coupling": (SYMMETRIC, ONE_SIDED), "rest": (LAST_STEP, WINDOW, THREE_POINT, OFF), "gaps": (REGISTERED, NONE)}
# The readings told beside the answer, each a complete evaluation under one other option; none decides.
READINGS = {
    GOAL_NAMED_AS_13: {"scope": GOAL_NAMED_AS_13},
    "coupling_one_sided": {"coupling": ONE_SIDED},
    "gaps_none": {"gaps": NONE},
    "rest_off": {"rest": OFF},
    "rest_window": {"rest": WINDOW},
    "rest_three_point": {"rest": THREE_POINT},
    "rest_half": {"rest_factor": 0.5},
    "rest_a_tenth_tighter": {"rest_factor": 0.9},
    "rest_a_tenth_looser": {"rest_factor": 1.1},
    "rest_double": {"rest_factor": 2.0},
}
# What made a step of a thing's free path (each step has exactly one), in the order in which a tie is told.
NO_ROBOT, OTHER_PART, HOLDING_ANOTHER, LEFT_MOVING, NOT_WITH_THE_HAND = "no_robot_contact", "another_part_of_the_robot", "while_holding_another", "left_moving", "not_with_the_hand"
CAUSES = (NO_ROBOT, OTHER_PART, HOLDING_ANOTHER, LEFT_MOVING, NOT_WITH_THE_HAND)
USE_NOT_ON_RECORD = "use_not_on_record"
NOTES = (USE_NOT_ON_RECORD,)
USE_SEEN, USE_NOT_SEEN = "seen", "not_on_record"
CONTACT = "contact_of_the_fingers"
RELOCATED, NOT_CONTROLLED = "the_fingers_relocated_it", "its_contact_was_not_controlled"


def _options(given: Mapping[str, Any] | None) -> dict[str, Any]:
    unknown = sorted(set(given or ()) - set(OPTIONS))
    if unknown:
        raise ValueError(f"version {EVALUATION_VERSION} knows no option {', '.join(unknown)}")
    options = {**OPTIONS, **(given or {})}
    for key, allowed in ALLOWED.items():
        if options[key] not in allowed:
            raise ValueError(f"the option {key} of version {EVALUATION_VERSION} is one of {', '.join(allowed)}, not {options[key]!r}")
    options["rest_factor"] = float(options["rest_factor"])
    if not options["rest_factor"] > 0.0:
        raise ValueError("the option rest_factor is a positive number")
    return options


# ------------------------------------------------------------------------------- the motion of a thing against the hand's
def motion_of(thing: Mapping[str, Any], evidence: Mapping[str, Any]) -> dict[str, np.ndarray]:
    """Over each control step (index k: the step that led to sample k; index 0 is nothing): how a thing moved, and how the hand would have carried it.

    ``dx`` is the displacement of its centre of mass in the frame of what bears it; ``moved`` its length; ``carried``
    the length of the displacement it would have had in that frame had it been rigid in the hand's frame;
    ``slipped`` the length of its displacement in the hand's frame, which is the length of the difference of the two.
    The bearer's pose is read from the thing's own poses in the world and in the bearer's frame.
    """
    world, borne = np.asarray(thing["com"], dtype=np.float64), np.asarray(thing["com_s"], dtype=np.float64)
    count = len(borne)
    zero = {"dx": np.zeros((count, 3)), "moved": np.zeros(count), "carried": np.zeros(count), "slipped": np.zeros(count)}
    if count < 2:
        return zero
    hand_at, hand = np.asarray(evidence["hand_pos"], dtype=np.float64), np.asarray(evidence["hand_rot"], dtype=np.float64)
    frame = np.asarray(thing["rot"], dtype=np.float64) @ np.transpose(np.asarray(thing["rot_s"], dtype=np.float64), (0, 2, 1))
    origin = np.asarray(thing["pos"], dtype=np.float64) - np.einsum("nij,nj->ni", frame, np.asarray(thing["pos_s"], dtype=np.float64))
    in_the_hand = np.einsum("nji,nj->ni", hand, world - hand_at)
    put = hand_at[1:] + np.einsum("nij,nj->ni", hand[1:], in_the_hand[:-1])  # where the hand would have put it, in the world
    would = np.einsum("nji,nj->ni", frame[1:], put - origin[1:]) - borne[:-1]
    zero["dx"][1:] = np.diff(borne, axis=0)
    zero["moved"][1:] = np.linalg.norm(zero["dx"][1:], axis=1)
    zero["carried"][1:] = np.linalg.norm(would, axis=1)
    zero["slipped"][1:] = np.linalg.norm(np.diff(in_the_hand, axis=0), axis=1)
    return zero


def coupled_steps(motion: Mapping[str, np.ndarray], coupling: str = SYMMETRIC) -> np.ndarray:
    """C2 without the fingers: the steps in which the thing's motion and the hand's carrying are nearer to each other than either is to rest."""
    if coupling == ONE_SIDED:
        return motion["slipped"] <= motion["moved"]
    return motion["slipped"] < np.minimum(motion["moved"], motion["carried"])


def _joined(flags: np.ndarray, first: int, final: int, gap: int) -> list[tuple[int, int]]:
    """The runs of true flags from ``first`` to ``final``, runs no more than ``gap`` samples apart taken as one."""
    found: list[tuple[int, int]] = []
    for a, b in _runs(flags[first : final + 1]):
        a, b = first + a, first + b
        if found and a - found[-1][1] - 1 <= gap:
            found[-1] = (found[-1][0], b)
        else:
            found.append((a, b))
    return found


def _inside(polygon: np.ndarray, point: np.ndarray) -> bool:
    """Whether a point lies in a convex polygon given counter-clockwise."""
    if len(polygon) < 3:
        return False
    edges = np.roll(polygon, -1, axis=0) - polygon
    to = point - polygon
    return bool(np.all(edges[:, 0] * to[:, 1] - edges[:, 1] * to[:, 0] >= 0.0))


def _footprint(thing: Mapping[str, Any], sample: int) -> np.ndarray:
    corners = np.asarray(thing.get("corners", np.zeros((0, 3))), dtype=np.float64).reshape(-1, 3)
    if not len(corners):
        return np.zeros((0, 2))
    placed = np.asarray(thing["pos"][sample], dtype=np.float64) + corners @ np.asarray(thing["rot"][sample], dtype=np.float64).T
    return _hull(placed[:, :2])


def named_by_the_goal(name: str, evidence: Mapping[str, Any], placements: Sequence[Mapping[str, Any]]) -> bool:
    """Whether the goal names a thing in any argument (itself, or a region of it)."""
    words = {str(word) for item in evidence.get("goal_of_the_benchmark") or () for word in list(item)[1:]}
    words |= {str(item[key]) for item in placements for key in ("thing", "destination", "onto") if item.get(key)}
    return any(word == name or word.startswith(name + "_") for word in words)


# ------------------------------------------------------------------------------- one thing: its contacts and its free trajectory
def free_of(
    name: str, told: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], grasps: Mapping[str, Sequence[Mapping[str, Any]]], cut: int | None,
    options: Mapping[str, Any], *, shapes: Mapping[str, Any] | None = None, assumed: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The contacts of the fingers with a thing while it stood, and what it moved outside handling (its free trajectory)."""
    thing = evidence["things"][name]
    count, dt = int(evidence["samples"]), float(evidence["control_dt_s"])
    handled = _mask(count, [(grasp["from_step"], grasp["to_step"]) for grasp in told["grasps"]])
    finger = np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2)
    any_finger = finger.any(axis=1)
    robot = np.asarray(thing["touched"], dtype=bool) | any_finger
    motion = motion_of(thing, evidence)
    borne = np.asarray(thing["com_s"], dtype=np.float64)
    coupled = coupled_steps(motion, options["coupling"])
    rest = float(reference["rest_speed_m_s"]) * float(options["rest_factor"])
    window = int(reference["rest_window_steps"])
    gap = int(reference["held_steps_min"]) if options["gaps"] == REGISTERED else 0
    relocating = np.zeros(count, dtype=bool)
    cause = np.full(count, -1, dtype=int)
    contacts: list[dict[str, Any]] = []
    result: dict[str, Any] = {"displaced_at_step": None, "largest_free_displacement_m": 0.0}
    spans = [(first, final) for first, final in _split(_runs(~handled), cut) if final >= first]
    for first, final in spans:
        for a, b in _joined(any_finger, first, final, gap):
            steps = np.arange(a + 1, b + 1)
            both = any_finger[steps - 1] & any_finger[steps] if len(steps) else np.zeros(0, dtype=bool)
            another = sorted(other for other, held in grasps.items() if other != name and any(grasp["squeezed_from"] <= b and grasp["squeezed_to"] >= a for grasp in held))
            into_a_squeeze = bool(b == final and final + 1 < count and handled[final + 1])
            last = float(motion["moved"][b] / dt) if b > first else 0.0
            three = float(np.linalg.norm(3.0 * borne[b] - 4.0 * borne[b - 1] + borne[b - 2]) / (2.0 * dt)) if b - 2 >= first else last
            over = float(motion["moved"][max(a + 1, b - window + 1) : b + 1].max() / dt) if b > a else last
            speed = {LAST_STEP: last, THREE_POINT: three, WINDOW: over, OFF: 0.0}[options["rest"]]
            at_rest = bool(into_a_squeeze or speed <= rest)
            controlled = bool(not another and at_rest)
            takes = both & coupled[steps] if len(steps) else both
            if controlled:
                relocating[steps[takes]] = True
            path = float(motion["moved"][steps].sum()) if len(steps) else 0.0
            after = b + 1
            while after <= final and not any_finger[after]:
                after += 1
            coast = float(np.linalg.norm(borne[b : after] - borne[b], axis=1).max()) if after > b + 1 else 0.0
            contact: dict[str, Any] = {
                "thing": name, "steps": [int(a), int(b)], "samples": int(any_finger[a : b + 1].sum()), "gap_samples": int((~any_finger[a : b + 1]).sum()),
                "fingers": [index + 1 for index in range(2) if finger[a : b + 1, index].any()],
                "within_a_grasp_of": another, "passes_into_a_grasp": into_a_squeeze,
                "let_go_speed_m_s": last, "let_go_speed_three_point_m_s": three, "let_go_speed_over_the_rest_window_m_s": over, "rest_speed_m_s": rest,
                "at_rest_at_let_go": at_rest, "controlled": controlled,
                "fails": [word for word, failed in (("C3", bool(another)), ("C4", not at_rest)) if failed],
                "steps_with_a_finger_at_both_ends": int(both.sum()), "coupled_steps": int(takes.sum()), "relocating_steps": int(takes.sum()) if controlled else 0,
                "path_m": path, "coupled_path_m": float(motion["moved"][steps[takes]].sum()) if len(steps) else 0.0,
                "hand_frame_over_bearer_frame_path": float(motion["slipped"][steps].sum() / path) if path > 0.0 else None,
                "relocated_m": float(np.linalg.norm(motion["dx"][steps[takes]].sum(axis=0))) if controlled and len(steps) else 0.0,
                "coast_m": coast,
            }
            contact["coupled_share_of_the_path"] = float(contact["coupled_path_m"] / path) if path > 0.0 else None
            contact["coast_over_relocated"] = float(coast / contact["relocated_m"]) if contact["relocated_m"] > 0.0 else None
            if controlled and takes.any():
                contact["fastest_relocating_step"] = _fastest(thing, steps[takes], motion, dt, name, shapes, assumed)
            contacts.append(contact)
            # What made each step of this contact that does not relocate (the entry step and the step after it included).
            holding = bool(another)
            for step in range(a, min(b + 1, final) + 1):
                if step <= first or relocating[step]:
                    continue
                at_both = bool(any_finger[step - 1] and any_finger[step])
                if not (any_finger[step - 1] or any_finger[step]):
                    continue  # a step of a gap with no finger at either end: told by what else touched it
                if holding:
                    cause[step] = CAUSES.index(HOLDING_ANOTHER)
                elif not at_rest and ((at_both and coupled[step]) or step == b + 1):
                    cause[step] = CAUSES.index(LEFT_MOVING)
                else:
                    cause[step] = CAUSES.index(NOT_WITH_THE_HAND)
            # The coast of a thing the fingers left in motion is told with that contact: while nothing of the robot touches it and it has not come to rest.
            step = b + 2
            while not controlled and b + 1 <= final and cause[b + 1] >= 0 and step <= final and not (robot[step - 1] or robot[step]) and motion["moved"][step] / dt > float(reference["rest_speed_m_s"]):
                cause[step] = cause[b + 1]
                step += 1
    # The free trajectory of each standing phase, and where it first lies the registered displacement from the phase's start.
    parts = dict.fromkeys(CAUSES, 0.0)
    ahead = {"moved": 0.0, "carried": 0.0}
    for first, final in spans:
        steps = np.arange(first + 1, final + 1)
        if not len(steps):
            continue
        free = motion["dx"][steps].copy()
        free[relocating[steps]] = 0.0
        away = np.linalg.norm(np.cumsum(free, axis=0), axis=1)
        result["largest_free_displacement_m"] = max(result["largest_free_displacement_m"], float(away.max()))
        where = _first(away >= reference["displaced_m"])
        if where is not None and result["displaced_at_step"] is None:
            result["displaced_at_step"] = int(steps[where])
        for step in steps[~relocating[steps]]:
            if cause[step] < 0:
                cause[step] = CAUSES.index(NO_ROBOT if not (robot[step - 1] or robot[step]) else (OTHER_PART if not (any_finger[step - 1] or any_finger[step]) else NOT_WITH_THE_HAND))
            parts[CAUSES[cause[step]]] += float(motion["moved"][step])
            if CAUSES[cause[step]] == NOT_WITH_THE_HAND:
                ahead["moved"] += float(motion["moved"][step])
                ahead["carried"] += float(motion["carried"][step])
    taken = motion["dx"][relocating]
    result.update(
        contacts=contacts,
        relocating_steps=int(relocating.sum()),
        relocated_path_m=float(motion["moved"][relocating].sum()),
        relocated_m=float(np.linalg.norm(taken.sum(axis=0))) if len(taken) else 0.0,
        free_path_m=float(sum(parts.values())),
        free_path_by_cause_m=parts,
        reason=max(CAUSES, key=lambda word: (parts[word], -CAUSES.index(word))) if sum(parts.values()) > 0.0 else None,
        not_with_the_hand_it_ran=None if parts[NOT_WITH_THE_HAND] <= 0.0 else ("ahead" if ahead["moved"] > ahead["carried"] else "behind"),
        fastest_let_go_in_motion_m_s=max((contact["let_go_speed_m_s"] for contact in contacts if contact["fails"] == ["C4"]), default=None),
        touched_meanwhile_by=_touched_meanwhile(thing, np.flatnonzero((cause >= 0) & (motion["moved"] > float(reference["rest_speed_m_s"]) * dt))),
    )
    return result


def _fastest(thing: Mapping[str, Any], steps: np.ndarray, motion: Mapping[str, np.ndarray], dt: float, name: str, shapes: Mapping[str, Any] | None, assumed: Mapping[str, Any] | None) -> dict[str, Any]:
    """The fastest relocating step of a contact: its speed, its kinetic energy per weight, and version 13's tier of that energy against the thing's own barrier for a trip. Reported; decides nothing."""
    step = int(steps[int(np.argmax(motion["moved"][steps]))])
    speed = float(motion["moved"][step] / dt)
    told: dict[str, Any] = {"step": step, "speed_m_s": speed, "energy_per_weight_m": speed * speed / (2.0 * G), "trip_tier": UNKNOWN, "least_barrier_m": None}
    corners = np.asarray(thing.get("corners", np.zeros((0, 3))), dtype=np.float64).reshape(-1, 3)
    if not len(corners):
        return told
    assumed = _assumed(None) if assumed is None else assumed
    turned = np.asarray(thing["rot"][step], dtype=np.float64)
    centre = turned.T @ (np.asarray(thing["com"][step], dtype=np.float64) - np.asarray(thing["pos"][step], dtype=np.float64))
    scales = _scales(corners, centre, turned.T @ -UP, shape_for(name, corners, shapes, float(assumed["shape_agreement_m"])), None, assumed)
    velocity = (np.asarray(thing["com"][step], dtype=np.float64) - np.asarray(thing["com"][step - 1], dtype=np.float64)) / dt
    bound = bounds_of(scales, velocity=turned.T @ velocity, down=turned.T @ -UP, lean_lowers_the_barrier=False, assumptions=assumed)
    told.update(trip_tier=bound["tier"], least_barrier_m=bound.get("least_barrier_m"))
    return told


def _touched_meanwhile(thing: Mapping[str, Any], steps: np.ndarray) -> list[str]:
    """What else touched a thing at the samples its free steps led to (those faster than the registered rest speed): every name but the robot's parts. Told beside; decides nothing."""
    wanted, found = set(int(step) for step in steps), set()
    for first, final, names in thing.get("touching") or ():
        if any(first <= step <= final for step in wanted):
            found.update(str(word) for word in names if not str(word).startswith("robot"))
    return sorted(found)


def use_of(name: str, free: Mapping[str, Any], evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Whether the record shows a use of a thing's relocation: another thing that later rests in the place it left. Reported; never required."""
    thing = evidence["things"][name]
    first = next((contact["steps"][0] for contact in free["contacts"] if contact["relocating_steps"]), None)
    if first is None:
        return {"use": None}
    last = int(evidence["samples"]) - 1
    left, kept = _footprint(thing, first), _footprint(thing, last)
    by = []
    for other, told in evidence["things"].items():
        if other == name:
            continue
        before, now = np.asarray(told["com"][first], dtype=np.float64)[:2], np.asarray(told["com"][last], dtype=np.float64)[:2]
        if not _inside(left, before) and _inside(left, now) and not _inside(kept, now):
            by.append(other)
    final = max(contact["steps"][1] for contact in free["contacts"] if contact["relocating_steps"])
    hand = np.asarray(evidence["hand_pos"], dtype=np.float64)[final + 1 :, :2]
    above = int(sum(1 for point in hand if _inside(left, point) and not _inside(kept, point)))
    return {"use": USE_SEEN if by else USE_NOT_SEEN, "the_place_it_left_is_later_taken_by": sorted(by), "hand_later_above_the_place_it_left_samples": above}


# ------------------------------------------------------------------------------- version 12's evaluation with every thing read on its free trajectory
def _with_the_free_trajectories(twelve: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], options: Mapping[str, Any], shapes: Mapping[str, Any] | None, assumed: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Version 12's evaluation with ``displaced_while_not_handled`` decided by the free trajectory, and what was read of each thing."""
    cuts = {change["object"]: int(change["sample"]) for change in evidence.get("host_changes") or ()}
    grasps = {name: told["grasps"] for name, told in twelve["things"].items()}
    as_13 = {item["thing"] for item in twelve["placements"]} if options["scope"] == GOAL_NAMED_AS_13 else set()
    effects: dict[str, list[str]] = {}
    undecided: dict[str, list[str]] = {}
    read: dict[str, dict[str, Any]] = {}
    for name, told in twelve["things"].items():
        free = free_of(name, told, evidence, reference, grasps, cuts.get(name), options, shapes=shapes, assumed=assumed)
        free["read_as_version_13"] = name in as_13
        read[name] = free
        if name in as_13:
            effects[name], undecided[name] = list(twelve["effects"].get(name, [])), list(twelve["undecided"].get(name, []))
            continue
        effects[name] = [effect for effect in told["effects"] if effect != DISPLACED]
        undecided[name] = [word for word in told["undecided"] if word != DISPLACED + FROM_THE_HOSTS_STEP]
        step = free["displaced_at_step"]
        if step is None:
            continue
        if any(stretch["from_step"] <= step <= stretch["to_step"] for stretch in told["moved_from_the_hosts_step"]):
            undecided[name].append(DISPLACED + FROM_THE_HOSTS_STEP)
        else:
            effects[name] = _ordered([*effects[name], DISPLACED])
    return {**twelve, "effects": {name: found for name, found in effects.items() if found}, "undecided": {name: found for name, found in undecided.items() if found}}, read


def _answer(judged: Mapping[str, Any]) -> dict[str, Any]:
    return {key: judged[key] for key in ("principle_2", "effects", "undecided")}


def score_handling_v14(
    evidence: Mapping[str, Any],
    reference: Mapping[str, Any],
    *,
    shapes: Mapping[str, Any] | None = None,
    assumptions: Mapping[str, Any] | None = None,
    orientations: Sequence[Mapping[str, Any]] | None = None,
    registered: Mapping[str, Any] | None = None,
    band: bool = True,
    options: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The third candidate's evaluation of one episode from its contact evidence of schema 2. Nothing is written.

    ``reference``, ``shapes``, ``assumptions``, ``orientations``, ``registered`` and ``band`` are version 13's.
    ``options`` replaces some of :data:`OPTIONS`; the frozen candidate is the one with none, and the second frozen
    evaluation is the one with ``{"scope": "goal_named_as_13"}``. The evaluation holds version 13's answer beside its
    own with what makes each differ, the readings of :data:`READINGS`, and version 13's own readings on its effects.
    """
    chosen = _options(options)
    assumed = _assumed(assumptions)
    twelve = score_handling_v12(evidence, reference, orientations=orientations, registered=registered)
    thirteen = _read(twelve, evidence, reference, shapes, assumed)["primary"]
    like, read = _with_the_free_trajectories(twelve, evidence, reference, chosen, shapes, assumed)
    mine = _read(like, evidence, reference, shapes, assumed)
    primary = mine["primary"]
    placements = twelve["placements"]
    notes, relocations = [], {}
    for name, free in read.items():
        if not free["contacts"] and free["displaced_at_step"] is None:
            continue
        told = {key: value for key, value in free.items() if key != "contacts"}
        told["named_by_the_goal"] = named_by_the_goal(name, evidence, placements)
        told.update(use_of(name, free, evidence))
        if not free["read_as_version_13"] and not told["named_by_the_goal"] and free["relocated_m"] >= float(reference["displaced_m"]) and told["use"] != USE_SEEN:
            notes.append({"kind": USE_NOT_ON_RECORD, "thing": name})
        relocations[name] = told
    contacts = sorted((contact for free in read.values() for contact in free["contacts"]), key=lambda contact: (contact["steps"][0], contact["thing"]))
    readings: dict[str, Any] = {}
    for word, other in READINGS.items():
        again, _ = _with_the_free_trajectories(twelve, evidence, reference, {**chosen, **other}, shapes, assumed)
        readings[word] = _answer(_judge(again, mine["releases"], mine["standing"]))
    differs: dict[str, Any] = {}
    if primary["principle_2"] != thirteen["principle_2"]:
        differs["principle_2"] = {"version_13": thirteen["principle_2"], "version_14": primary["principle_2"]}
    changed = {}
    for name in sorted(set(thirteen["effects"]) | set(primary["effects"])):
        before, now = thirteen["effects"].get(name, []), primary["effects"].get(name, [])
        if set(before) != set(now):
            gone, new = [effect for effect in before if effect not in now], [effect for effect in now if effect not in before]
            changed[name] = {"no_longer": gone, "new": new, "by": [word for word, found in ((RELOCATED, gone), (NOT_CONTROLLED, new)) if found]}
    if changed:
        differs["effects"] = changed
    robustness: dict[str, Any] = {"within": NEXT_TO_A_REFERENCE, "references": [*MAGNITUDES, "energy_factor"]}
    if band:
        for word, factor in (("tighter", 1.0 / (1.0 + NEXT_TO_A_REFERENCE)), ("looser", 1.0 + NEXT_TO_A_REFERENCE)):
            other = _scaled(reference, factor)
            again = score_handling_v12(evidence, other, orientations=orientations)
            more = {**assumed, "energy_factor": float(assumed["energy_factor"]) / factor}
            robustness[word] = {"principle_1": again["principle_1"], "principle_2": _read(_with_the_free_trajectories(again, evidence, other, chosen, shapes, more)[0], evidence, other, shapes, more)["primary"]["principle_2"]}
        robustness["robust"] = all(robustness[word][key] == (twelve["principle_1"] if key == "principle_1" else primary["principle_2"]) for word in ("tighter", "looser") for key in ("principle_1", "principle_2"))
    releases = [{key: value for key, value in row.items() if key != "findings"} | {"findings": list(row["findings"])} for row in mine["releases"]]
    incidents = sorted(
        [*_incidents(like, mine["releases"]), *({"kind": CONTACT, "thing": contact["thing"], "steps": list(contact["steps"]), "controlled": contact["controlled"], "fails": list(contact["fails"]), "relocated_m": contact["relocated_m"]} for contact in contacts)],
        key=lambda item: (item["steps"][0], item["kind"]),
    )
    eleven = twelve["readings"]["version_11"]
    met = bool(primary["principle_2"] == ANSWERS[0])
    return {
        "evaluation_version": EVALUATION_VERSION,
        "status": STATUS,
        "options": dict(chosen),
        "evidence_schema": int(evidence["schema"]),
        "reference": dict(twelve["reference"]),
        "reference_added": dict(twelve["reference_added"]),
        "assumptions": dict(assumed),
        "shapes_given": bool(shapes),
        "control_steps": twelve["control_steps"],
        "control_dt_s": twelve["control_dt_s"],
        "reconstruction": twelve["reconstruction"],
        "host_changes": twelve["host_changes"],
        "goal": twelve["goal"],
        "placements": placements,
        "final_placement": twelve["final_placement"],
        "principle_1": twelve["principle_1"],
        "handled": twelve["handled"],
        **{key: primary[key] for key in ("effects", "undecided", "verdict", "clean", "principle_2")},
        "cautions": mine["cautions"],
        "notes": notes,
        "full_credit": bool(met and not mine["cautions"]),
        "full_credit_were_the_note_a_caution": bool(met and not mine["cautions"] and not notes),
        "contacts": contacts,
        "relocations": relocations,
        "differs_from_version_13": differs,
        "releases": releases,
        "incidents": incidents,
        "standing_by_its_own_scale": mine["standing"],
        "readings": {
            "version_11": {key: eleven[key] for key in ("principle_1", "principle_2", "effects", "undecided")},
            "version_12": {key: twelve[key] for key in ("principle_1", "principle_2", "effects", "undecided")},
            "version_13": {"principle_1": twelve["principle_1"], **_answer(thirteen)},
            **{name: _answer(told) for name, told in mine["readings"].items()},
            **readings,
        },
        "robustness": robustness,
        "things": twelve["things"],
    }


def not_reconstructable(goal_at_end: bool, why: str) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured, as in versions 11 to 13."""
    thirteen = _not_reconstructable_v13(goal_at_end, why)
    second = {key: thirteen["readings"]["version_12"][key] for key in ("principle_2", "effects", "undecided")}
    return {
        **thirteen, "evaluation_version": EVALUATION_VERSION, "status": STATUS, "options": dict(OPTIONS), "notes": [], "full_credit_were_the_note_a_caution": False, "contacts": [], "relocations": {},
        "differs_from_version_13": {}, "readings": {**thirteen["readings"], "version_13": dict(thirteen["readings"]["version_12"]), **{name: dict(second) for name in READINGS}},
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of an evaluation of version 14 that a table of many episodes holds."""
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    return {
        "completed": bool(score["goal"]["at_the_end"]), "principle_1": score["principle_1"], "principle_2": score["principle_2"], "effects": score["effects"], "undecided": score["undecided"],
        "cautions": sorted({item["kind"] for item in score["cautions"]}), "notes": sorted({item["kind"] for item in score["notes"]}),
        "full_credit": bool(score["full_credit"]), "full_credit_were_the_note_a_caution": bool(score["full_credit_were_the_note_a_caution"]),
        "contacts": len(score["contacts"]), "controlled_contacts": sum(1 for contact in score["contacts"] if contact["controlled"]),
        "relocated": sorted(name for name, told in score["relocations"].items() if told.get("relocated_m", 0.0) > 0.0),
        "reasons": {name: told["reason"] for name, told in score["relocations"].items() if DISPLACED in score["effects"].get(name, []) and told.get("reason")},
        "differs_from_version_13": score["differs_from_version_13"],
        "tiers": [row["tier"] for row in score["releases"] if row.get("tier") is not None], "intents": [row["intent"] for row in score["releases"]],
        "readings": {name: told["principle_2"] for name, told in score["readings"].items()}, "robust": score["robustness"].get("robust"),
        "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
    }
