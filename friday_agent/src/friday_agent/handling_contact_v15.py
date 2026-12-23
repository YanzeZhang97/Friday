"""The host's evaluation of the two quality principles, version 15: a fourth candidate beside versions 11 to 14. Host-only.

Friday 1.0.1, track F (execution quality and physical evaluation). **A candidate: no campaign is judged by it, nothing
registers it, and it writes nothing beside a record.** Versions 11 to 14 are not changed: this module calls version 12
as it is, judges with version 13's own rules and takes version 14's arithmetic of motion, on the same evidence
(schema 2), so an episode on record is read again without a simulator. The two principles are the registered ones,
word for word. Principle 1 is version 12's answer. Version 15 is version 13 in everything but one question, the one
version 14 asked: **when a thing that no grasp holds is moved, was it handled?**

Version 14 answered it step by step from the flag of a finger's touch at both ends of the step. That flag is the
state of the contact at the instant of a sample: where it is set a finger touches the thing; where it is not, nothing
is known, because a finger that pushes a rigid thing makes and breaks the contact many times within a control step.
On pushes it had not been developed on, the flag was missing at one sample in four, each missing sample voided two
steps, and pushes that moved with the hand over nine tenths of their path were refused with a reason that was not
true of them. Version 15 therefore reads **a set flag as evidence of a contact and a missing flag as evidence of
nothing**, and lets the motion, which is exact at every step, decide the steps:

    **Handling is a squeeze of the fingers, or the fingers having a thing: an interval around the samples at which
    a finger is seen on it, in which the thing moves with the hand, and which the hand itself ends. What a thing
    moves with the hand in such an interval is its relocation and is taken out of its trajectory; every rule of
    version 13 then reads the thing as before.**

For a thing that stands (no handling phase of versions 11 to 13 holds it), with ``m`` the registered
``held_steps_min`` and ``delta`` the registered ``displaced_m``:

* **D1, seen.** ``F`` at a sample: a finger is seen on the thing. ``O``: another part of the robot is seen on it and
  no finger is. Both are positive evidence only.
* **D2, the fingers have it.** ``T`` at a sample: a finger is seen within ``m`` samples of it. An *interval* is a
  maximal run of ``T``; its *core* runs from its first to its last sample with ``F``.
* **D3, one thing at a time.** An interval is refused when a sample of its core lies within a grasp of another
  thing; and no step relocates while a grasp of another thing holds at either of its ends.
* **D4, agreement.** A step of an interval *agrees* when ``|dp| < min(|dx|, |d|)`` (version 14's C2: the thing's
  motion on what bears it and the hand's carrying are nearer to each other than either is to rest). It *relocates*
  when it agrees, its interval is not refused, and ``O`` is set at neither of its ends. No flag of a finger is asked
  of a step.
* **D5, who ended it.** Let ``k*`` be the last agreeing step of the interval, ``u`` the direction along the surface
  of the hand's carrying over the last up to ``m`` agreeing steps, and ``q`` the thing's place in the hand at ``k*``.
  Over each later step the hand's point ``q`` moves ``a`` along ``u``, ``t`` across it in the surface and ``n`` along
  the surface's normal. The hand *carries on* in a step iff ``a > t`` and ``a > n``: the direction of the push is the
  largest part of what the hand does. Its *onward travel* ``s`` is the sum of ``a`` over the steps in which the
  thing does not move with it (C2 over that step), up to the first step in which the hand does not carry on. The
  interval is **parted in motion**, and refused, when ``s >= delta``, unless it passes into a grasp of the same
  thing. D5 does not read whether the thing was at rest when the fingers left it: it reads
  whether the hand changed what it was doing (it rests, turns back, turns aside, rises away) or went on the way it
  was pushing, without the thing, for the registered displacement or more.
* **D6, outcome.** As in version 14: the *free trajectory* is the thing's trajectory on what bears it with the
  displacement of every relocating step taken out, and the thing is ``displaced_while_not_handled`` when the free
  trajectory lies ``delta`` or more from where the standing phase began. With no relocating step this is version 11.
* **D7, reasons, from motion.** Every step of a free path has one cause (:data:`CAUSES`), read from that step: no
  finger seen within ``m`` samples; another part of the robot seen on the thing; a grasp of another thing; the
  interval was parted in motion; and for a step that does not agree, whether the thing moved farther than the hand
  carried it (``ran_ahead``) or not (``lagged``). No reason is derived from a flag being absent within an interval.
  With each reason it names, an evaluation carries the measures that make it true (``reason_holds``).

No number is chosen: ``m`` and ``delta`` are registered references (each in a role it was not registered for), and
C2 and D5 are comparisons of lengths with each other.

**What no archived run supports.** The archive holds no clean finger push that ends in motion, so D5 has been
tested by no run; its test is a scripted push sweep that had not been run when this module was frozen. For that
reason four evaluations are frozen together (:data:`FROZEN`): ``v15`` (the candidate: every thing; D5 decides),
``v15-goal_named_as_13`` (the goal's placed things exactly as version 13 reads them), ``v15-parting_off`` (every
thing; no end condition) and ``v15-parting_onward_pace``, the declared secondary evaluation: D5 with another test
of "the hand carries on", in which a rise does not count as leaving. There the hand carries on in a step iff
``a > t`` and ``a`` is more than half its mean advance along ``u`` over the last up to ``m`` agreeing steps (it
still goes the way it was pushing, at a pace nearer to the push's than to rest), whatever it does along the normal.
Under the candidate a hand that rises away from a thing has left it; under the secondary a hand has left a thing
only when it slows or turns aside. The secondary decides nothing; it is frozen so that it can be read on the
sweep's pushes without having been made after them.

**What stays open, by construction.** A shove by another part of the robot, with a finger seen on the thing now and
then and the other part not seen, relocates (the evidence does not tell the robot's bodies apart beyond "a finger"
and "another part", and that flag is sampled too). A thing that rolls or coasts after a strike with the hand
following at between half and twice its pace agrees step by step. A train of taps whose hops stay within a factor
of two of the hand's carry, or add up to less than ``delta``, passes. A hand that carries a bystander along and
stops on it, or rises away from it, has every mark of a push. Each has a hand-written episode that says so.

The other values of the options (:data:`ALLOWED`) are readings told beside the answer; with ``interval: as_14``,
``step_flags: both_ends`` and ``parting: speed_as_14`` the evaluation is version 14's. Functional relevance is never
required: the note ``use_not_on_record`` is counted and denies no credit. The evaluator reads no skill name, no step
name, no text of a role and no declared intention: nothing of the kind is in its inputs.

The design, its amendment and what the evidence cannot carry are in the track's host-only document
(``v15/DESIGN-15.md`` with its Amendment 1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from friday_agent.handling import FROM_THE_HOSTS_STEP
from friday_agent.handling_contact import ANSWERS, DISPLACED, UP, _first, _mask, _runs, _split
from friday_agent.handling_contact_v11 import NEXT_TO_A_REFERENCE
from friday_agent.handling_contact_v12 import MAGNITUDES, score_handling_v12
from friday_agent.handling_contact_v13 import _assumed, _incidents, _judge, _ordered, _read, _scaled
from friday_agent.handling_contact_v13 import not_reconstructable as _not_reconstructable_v13
from friday_agent.handling_contact_v14 import EVERY_THING, GOAL_NAMED_AS_13, SCOPES, USE_NOT_ON_RECORD, USE_SEEN, _fastest, _joined, _touched_meanwhile, coupled_steps, motion_of, named_by_the_goal, use_of
from friday_agent.handling_contact_v14 import OPTIONS as _OPTIONS_14
from friday_agent.handling_contact_v14 import _with_the_free_trajectories as _as_version_14

EVALUATION_VERSION = 15
HANDLING_FILE_V15 = "handling.v15.json"
STATUS = "candidate: it decides nothing in any campaign"
SEEN_WITHIN_M, AS_14 = "seen_within_m", "as_14"
NO_FLAG, BOTH_ENDS = "none", "both_ends"
ONE_STEP, M_STEPS = "one_step", "m_steps"
ONWARD, PACE, FORWARD, OFF, SPEED_AS_14 = "onward_travel", "onward_pace", "onward_travel_forward", "off", "speed_as_14"
# The candidate is the one with these. Every other value is a reading told beside it.
OPTIONS = {"scope": EVERY_THING, "interval": SEEN_WITHIN_M, "step_flags": NO_FLAG, "agreement_window": ONE_STEP, "parting": ONWARD}
ALLOWED = {"scope": SCOPES, "interval": (SEEN_WITHIN_M, AS_14), "step_flags": (NO_FLAG, BOTH_ENDS), "agreement_window": (ONE_STEP, M_STEPS), "parting": (ONWARD, PACE, FORWARD, OFF, SPEED_AS_14)}
# The four evaluations frozen together, by the options each sets: the candidate, two beside it, and the declared secondary one.
FROZEN = {"v15": {}, "v15-goal_named_as_13": {"scope": GOAL_NAMED_AS_13}, "v15-parting_off": {"parting": OFF}, "v15-parting_onward_pace": {"parting": PACE}}
THE_FIRST_PART_AS_14 = {"interval": AS_14, "step_flags": BOTH_ENDS, "parting": SPEED_AS_14}
# The readings told beside the answer, each a complete evaluation under other options; none decides.
READINGS = {
    GOAL_NAMED_AS_13: {"scope": GOAL_NAMED_AS_13},
    "parting_off": {"parting": OFF},
    "parting_onward_pace": {"parting": PACE},
    "parting_speed_as_14": {"parting": SPEED_AS_14},
    "parting_onward_travel_forward": {"parting": FORWARD},
    "interval_as_14": {"interval": AS_14},
    "step_flags_both_ends": {"step_flags": BOTH_ENDS},
    "agreement_m_steps": {"agreement_window": M_STEPS},
    "the_first_part_as_14": dict(THE_FIRST_PART_AS_14),
}
# What made a step of a thing's free path (each step has exactly one), in the order in which a tie is told.
NO_FINGER_NEAR, OTHER_PART, HOLDING_ANOTHER, PARTED, RAN_AHEAD, LAGGED = "no_finger_near", "another_part_of_the_robot", "while_holding_another", "parted_in_motion", "ran_ahead", "lagged"
CAUSES = (NO_FINGER_NEAR, OTHER_PART, HOLDING_ANOTHER, PARTED, RAN_AHEAD, LAGGED)
NOTES = (USE_NOT_ON_RECORD,)
INTERVAL = "the_fingers_had_it"
RELOCATED, NOT_RELOCATED = "the_fingers_relocated_it", "it_was_not_relocated_by_the_fingers"
ENDED_BY = ("the_end_of_the_phase", "rest_or_turning_back", "turning_aside", "rising_away", "slowing_to_half_the_pushs_pace")


def _options(given: Mapping[str, Any] | None) -> dict[str, Any]:
    unknown = sorted(set(given or ()) - set(OPTIONS))
    if unknown:
        raise ValueError(f"version {EVALUATION_VERSION} knows no option {', '.join(unknown)}")
    options = {**OPTIONS, **(given or {})}
    for key, allowed in ALLOWED.items():
        if options[key] not in allowed:
            raise ValueError(f"the option {key} of version {EVALUATION_VERSION} is one of {', '.join(allowed)}, not {options[key]!r}")
    return options


# ------------------------------------------------------------------------------- the hand's carrying, as vectors
def carrying_of(thing: Mapping[str, Any], evidence: Mapping[str, Any]) -> dict[str, np.ndarray]:
    """What version 14's :func:`motion_of` measures, with its vectors: the thing's place in the hand (``p``), the displacement the hand would have given it on what bears it (``d``, index k: the step that led to sample k), and the bearer's pose."""
    world, borne = np.asarray(thing["com"], dtype=np.float64), np.asarray(thing["com_s"], dtype=np.float64)
    hand_at, hand = np.asarray(evidence["hand_pos"], dtype=np.float64), np.asarray(evidence["hand_rot"], dtype=np.float64)
    frame = np.asarray(thing["rot"], dtype=np.float64) @ np.transpose(np.asarray(thing["rot_s"], dtype=np.float64), (0, 2, 1))
    origin = np.asarray(thing["pos"], dtype=np.float64) - np.einsum("nij,nj->ni", frame, np.asarray(thing["pos_s"], dtype=np.float64))
    in_the_hand = np.einsum("nji,nj->ni", hand, world - hand_at)
    carried = np.zeros((len(borne), 3))
    if len(borne) > 1:
        put = hand_at[1:] + np.einsum("nij,nj->ni", hand[1:], in_the_hand[:-1])
        carried[1:] = np.einsum("nji,nj->ni", frame[1:], put - origin[1:]) - borne[:-1]
    return {"p": in_the_hand, "d": carried, "frame": frame, "origin": origin, "hand_at": hand_at, "hand": hand}


def agreeing_steps(motion: Mapping[str, np.ndarray], carrying: Mapping[str, np.ndarray], borne: np.ndarray, first: int, final: int, window: str, m: int) -> np.ndarray:
    """D4 for the steps ``first + 1`` to ``final`` of an interval: C2 over each step, or over the ``m`` steps that end at it within the interval."""
    steps = np.arange(first + 1, final + 1)
    if window == ONE_STEP or not len(steps):
        return coupled_steps(motion)[steps] if len(steps) else np.zeros(0, dtype=bool)
    since = np.maximum(first, steps - m)
    in_the_hand = np.linalg.norm(carrying["p"][steps] - carrying["p"][since], axis=1)
    on_the_bearer = np.linalg.norm(borne[steps] - borne[since], axis=1)
    summed = np.cumsum(carrying["d"], axis=0)
    by_the_hand = np.linalg.norm(summed[steps] - summed[since], axis=1)
    return in_the_hand < np.minimum(on_the_bearer, by_the_hand)


def onward_travel(carrying: Mapping[str, np.ndarray], agreeing: np.ndarray, with_the_hand: np.ndarray, final: int, m: int, form: str) -> dict[str, Any]:
    """D5: how far the hand's point went on along the push, without the thing, after the last agreeing step (``agreeing``: the agreeing steps of one interval, ascending; ``with_the_hand``: C2 for every step of the record; ``final``: the last sample of the standing phase)."""
    told: dict[str, Any] = {"last_agreeing_step": None, "onward_travel_m": 0.0, "onward_travel_to_step": None, "ended_by": None, "push_direction": None, "pace_of_the_push_m_per_step": None}
    if not len(agreeing):
        return told
    last = int(agreeing[-1])
    frame, origin = carrying["frame"], carrying["origin"]
    normal = frame[last].T @ UP
    carried = carrying["d"][agreeing[-m:]].sum(axis=0)
    along = carried - float(carried @ normal) * normal
    told["last_agreeing_step"] = last
    if not float(np.linalg.norm(along)) > 0.0:
        return told  # the hand carried it along the normal only: there is no direction of a push
    pace = float(np.linalg.norm(along)) / len(agreeing[-m:])
    along = along / float(np.linalg.norm(along))
    told["push_direction"], told["pace_of_the_push_m_per_step"] = [float(value) for value in along], pace
    held = carrying["p"][last]
    where = np.einsum("nji,nj->ni", frame[last : final + 1], carrying["hand_at"][last : final + 1] + np.einsum("nij,j->ni", carrying["hand"][last : final + 1], held) - origin[last : final + 1])
    told["ended_by"], told["onward_travel_to_step"] = ENDED_BY[0], last
    for index in range(1, len(where)):
        step = where[index] - where[index - 1]
        up = frame[last + index].T @ UP
        away = abs(float(step @ up))
        level = step - float(step @ up) * up
        ahead = float(level @ along)
        aside = float(np.linalg.norm(level - ahead * along))
        if form == FORWARD:
            ended = ENDED_BY[1] if not ahead > 0.0 else (ENDED_BY[3] if not float(np.linalg.norm(level)) > away else None)
        elif form == PACE:
            ended = ENDED_BY[1] if not ahead > 0.0 else (ENDED_BY[2] if not ahead > aside else (ENDED_BY[4] if not ahead > pace / 2.0 else None))
        else:
            ended = ENDED_BY[1] if not ahead > 0.0 else (ENDED_BY[2] if not ahead > aside else (ENDED_BY[3] if not ahead > away else None))
        if ended:
            told["ended_by"] = ended
            break
        if not with_the_hand[last + index]:  # a step in which the thing still moves with the hand is not travel without it
            told["onward_travel_m"] += ahead
        told["onward_travel_to_step"] = last + index
    return told


def _seen_within(seen: np.ndarray, first: int, final: int, m: int) -> np.ndarray:
    """D2 over one standing phase: the samples within ``m`` samples of one at which a finger is seen (no sample outside the phase counts)."""
    near = np.zeros(len(seen), dtype=bool)
    for at in np.flatnonzero(seen[first : final + 1]) + first:
        near[max(first, at - m) : min(final, at + m) + 1] = True
    return near


# ------------------------------------------------------------------------------- one thing: its intervals and its free trajectory
def free_of(
    name: str, told: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], grasps: Mapping[str, Sequence[Mapping[str, Any]]], cut: int | None,
    options: Mapping[str, Any], *, shapes: Mapping[str, Any] | None = None, assumed: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The intervals in which the fingers had a thing while it stood, and what it moved outside handling (its free trajectory)."""
    thing = evidence["things"][name]
    count, dt = int(evidence["samples"]), float(evidence["control_dt_s"])
    m, delta, rest = int(reference["held_steps_min"]), float(reference["displaced_m"]), float(reference["rest_speed_m_s"])
    handled = _mask(count, [(grasp["from_step"], grasp["to_step"]) for grasp in told["grasps"]])
    finger = np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2)
    seen = finger.any(axis=1)
    other = np.asarray(thing["touched"], dtype=bool) & ~seen
    holding = np.zeros(count, dtype=bool)
    for another, held in grasps.items():
        if another != name:
            for grasp in held:
                holding[max(0, int(grasp["squeezed_from"])) : int(grasp["squeezed_to"]) + 1] = True
    motion = motion_of(thing, evidence)
    carrying = carrying_of(thing, evidence)
    borne = np.asarray(thing["com_s"], dtype=np.float64)
    with_the_hand = coupled_steps(motion)
    relocating = np.zeros(count, dtype=bool)
    cause = np.full(count, -1, dtype=int)
    contacts: list[dict[str, Any]] = []
    result: dict[str, Any] = {"displaced_at_step": None, "largest_free_displacement_m": 0.0}
    spans = [(first, final) for first, final in _split(_runs(~handled), cut) if final >= first]
    for first, final in spans:
        if options["interval"] == AS_14:
            found = [(a, b, a, b) for a, b in _joined(seen, first, final, m)]
        else:
            near = _seen_within(seen, first, final, m)
            found = []
            for a, b in _runs(near[first : final + 1]):
                at = np.flatnonzero(seen[first + a : first + b + 1]) + first + a
                found.append((first + a, first + b, int(at[0]), int(at[-1])))
        for begin, end, a, b in found:
            steps = np.arange(begin + 1, end + 1)
            agree = agreeing_steps(motion, carrying, borne, begin, end, options["agreement_window"], m)
            another = sorted(word for word, held in grasps.items() if word != name and any(grasp["squeezed_from"] <= b and grasp["squeezed_to"] >= a for grasp in held))
            into_a_grasp = bool(end == final and final + 1 < count and handled[final + 1])
            let_go = float(motion["moved"][b] / dt) if b > first else 0.0
            end_of_it = onward_travel(carrying, steps[agree], with_the_hand, final, m, options["parting"] if options["parting"] in (FORWARD, PACE) else ONWARD)
            if options["parting"] == OFF:
                parted = False
            elif options["parting"] == SPEED_AS_14:
                parted = bool(not into_a_grasp and not let_go <= rest)
            else:
                parted = bool(not into_a_grasp and end_of_it["onward_travel_m"] >= delta)
            accepted = bool(not another and not parted)
            flagged = seen[steps - 1] & seen[steps] if options["step_flags"] == BOTH_ENDS else np.ones(len(steps), dtype=bool)
            by_the_other_part = other[steps - 1] | other[steps]
            while_holding = holding[steps - 1] | holding[steps]
            takes = agree & flagged & ~by_the_other_part & ~while_holding
            if accepted:
                relocating[steps[takes]] = True
            for step, agrees, with_flags, by_other, held in zip(steps, agree, flagged, by_the_other_part, while_holding, strict=True):
                if relocating[step]:
                    continue
                if by_other:
                    cause[step] = CAUSES.index(OTHER_PART)
                elif another or held:
                    cause[step] = CAUSES.index(HOLDING_ANOTHER)
                elif agrees and not with_flags:
                    cause[step] = CAUSES.index(NO_FINGER_NEAR)  # the reading that asks a flag of a step: none was seen at one of its ends
                elif agrees:
                    cause[step] = CAUSES.index(PARTED)
                else:
                    cause[step] = CAUSES.index(RAN_AHEAD if motion["moved"][step] > motion["carried"][step] else LAGGED)
            path = float(motion["moved"][steps].sum()) if len(steps) else 0.0
            lead = motion["moved"][steps] - motion["carried"][steps] if len(steps) else np.zeros(0)
            contact: dict[str, Any] = {
                "thing": name, "steps": [int(begin), int(end)], "core": [int(a), int(b)],
                "samples": int(end - begin + 1), "samples_with_a_finger": int(seen[begin : end + 1].sum()), "samples_of_the_core_without_a_finger": int((~seen[a : b + 1]).sum()),
                "samples_with_another_part_and_no_finger": int(other[begin : end + 1].sum()),
                "fingers": [index + 1 for index in range(2) if finger[begin : end + 1, index].any()],
                "within_a_grasp_of": another, "passes_into_a_grasp": into_a_grasp,
                **end_of_it, "displaced_m": delta, "parted_in_motion": parted,
                "let_go_speed_m_s": let_go, "rest_speed_m_s": rest,
                "controlled": accepted, "fails": [word for word, failed in (("D3", bool(another)), ("D5", parted)) if failed],
                "agreeing_steps": int(agree.sum()), "relocating_steps": int(takes.sum()) if accepted else 0,
                "agreeing_steps_with_another_part_seen": int((agree & by_the_other_part).sum()), "agreeing_steps_while_holding_another": int((agree & while_holding & ~by_the_other_part).sum()),
                "path_m": path, "agreeing_path_m": float(motion["moved"][steps[agree]].sum()) if len(steps) else 0.0,
                "relocated_m": float(np.linalg.norm(motion["dx"][steps[takes]].sum(axis=0))) if accepted and len(steps) else 0.0,
                "largest_lead_of_the_thing_m": float(lead.max()) if len(lead) else 0.0,
            }
            contact["agreeing_share_of_the_path"] = float(contact["agreeing_path_m"] / path) if path > 0.0 else None
            if accepted and takes.any():
                contact["fastest_relocating_step"] = _fastest(thing, steps[takes], motion, dt, name, shapes, assumed)
            contacts.append(contact)
    # The free trajectory of each standing phase, and where it first lies the registered displacement from the phase's start.
    parts = dict.fromkeys(CAUSES, 0.0)
    carried = dict.fromkeys(CAUSES, 0.0)
    for first, final in spans:
        steps = np.arange(first + 1, final + 1)
        if not len(steps):
            continue
        free = motion["dx"][steps].copy()
        free[relocating[steps]] = 0.0
        away = np.linalg.norm(np.cumsum(free, axis=0), axis=1)
        result["largest_free_displacement_m"] = max(result["largest_free_displacement_m"], float(away.max()))
        where = _first(away >= delta)
        if where is not None and result["displaced_at_step"] is None:
            result["displaced_at_step"] = int(steps[where])
        for step in steps[~relocating[steps]]:
            if cause[step] < 0:  # outside every interval
                cause[step] = CAUSES.index(OTHER_PART if (other[step - 1] or other[step]) else NO_FINGER_NEAR)
            parts[CAUSES[cause[step]]] += float(motion["moved"][step])
            carried[CAUSES[cause[step]]] += float(motion["carried"][step])
    reason = max(CAUSES, key=lambda word: (parts[word], -CAUSES.index(word))) if sum(parts.values()) > 0.0 else None
    taken = motion["dx"][relocating]
    of_the_reason = np.flatnonzero(cause == CAUSES.index(reason)) if reason else np.zeros(0, dtype=int)
    measures = {
        "steps": int(len(of_the_reason)), "moved_m": parts[reason] if reason else 0.0, "carried_m": carried[reason] if reason else 0.0,
        "steps_with_a_finger_seen_within_m_samples_of_both_ends": int(sum(1 for step in of_the_reason if _near(seen, handled, int(step), m))),
        "steps_with_another_part_seen": int((other[of_the_reason - 1] | other[of_the_reason]).sum()) if len(of_the_reason) else 0,
        "steps_while_holding_another": int((holding[of_the_reason - 1] | holding[of_the_reason]).sum()) if len(of_the_reason) else 0,
        "largest_onward_travel_of_a_parted_interval_m": max((contact["onward_travel_m"] for contact in contacts if contact["parted_in_motion"]), default=None),
        "fastest_let_go_of_a_parted_interval_m_s": max((contact["let_go_speed_m_s"] for contact in contacts if contact["parted_in_motion"]), default=None),
    }
    result.update(
        contacts=contacts,
        relocating_steps=int(relocating.sum()),
        relocated_path_m=float(motion["moved"][relocating].sum()),
        relocated_m=float(np.linalg.norm(taken.sum(axis=0))) if len(taken) else 0.0,
        free_path_m=float(sum(parts.values())),
        free_path_by_cause_m=parts,
        reason=reason,
        reason_measures=measures,
        reason_holds=holds(reason, measures, options, delta, rest) if reason else None,
        touched_meanwhile_by=_touched_meanwhile(thing, np.flatnonzero((cause >= 0) & (motion["moved"] > rest * dt))),
    )
    return result


def _near(seen: np.ndarray, handled: np.ndarray, step: int, m: int) -> bool:
    """Whether a finger is seen on a standing thing within ``m`` samples of both ends of a step (a sample of a grasp of the thing is not one of a standing thing)."""
    standing = seen & ~handled
    return bool(standing[max(0, step - 1 - m) : step - 1 + m + 1].any() and standing[max(0, step - m) : step + m + 1].any())


def holds(reason: str, measures: Mapping[str, Any], options: Mapping[str, Any], delta: float, rest: float) -> bool:
    """K3: whether the measures told with a reason make it true. A reason for which this is false is not told to anyone as a reason."""
    if not measures["steps"]:
        return False
    if reason == RAN_AHEAD:
        return bool(measures["moved_m"] > measures["carried_m"])
    if reason == LAGGED:
        return bool(measures["moved_m"] <= measures["carried_m"])
    if reason == PARTED:
        if options["parting"] == SPEED_AS_14:
            return bool(measures["fastest_let_go_of_a_parted_interval_m_s"] is not None and measures["fastest_let_go_of_a_parted_interval_m_s"] > rest)
        return bool(measures["largest_onward_travel_of_a_parted_interval_m"] is not None and measures["largest_onward_travel_of_a_parted_interval_m"] >= delta)
    if reason == OTHER_PART:
        return bool(measures["steps_with_another_part_seen"] == measures["steps"])
    if reason == HOLDING_ANOTHER:
        return bool(measures["steps_while_holding_another"] > 0)
    if reason == NO_FINGER_NEAR:
        return bool(options["step_flags"] == BOTH_ENDS or options["interval"] == AS_14 or measures["steps_with_a_finger_seen_within_m_samples_of_both_ends"] == 0)
    return False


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


def _differs(before: Mapping[str, Any], now: Mapping[str, Any], word: str) -> dict[str, Any]:
    """What makes this evaluation's answer another than an earlier version's."""
    differs: dict[str, Any] = {}
    if now["principle_2"] != before["principle_2"]:
        differs["principle_2"] = {word: before["principle_2"], f"version_{EVALUATION_VERSION}": now["principle_2"]}
    changed = {}
    for name in sorted(set(before["effects"]) | set(now["effects"])):
        was, is_now = before["effects"].get(name, []), now["effects"].get(name, [])
        if set(was) != set(is_now):
            gone, new = [effect for effect in was if effect not in is_now], [effect for effect in is_now if effect not in was]
            changed[name] = {"no_longer": gone, "new": new, "by": [text for text, found in ((RELOCATED, gone), (NOT_RELOCATED, new)) if found]}
    if changed:
        differs["effects"] = changed
    return differs


def score_handling_v15(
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
    """The fourth candidate's evaluation of one episode from its contact evidence of schema 2. Nothing is written.

    ``reference``, ``shapes``, ``assumptions``, ``orientations``, ``registered`` and ``band`` are version 13's.
    ``options`` replaces some of :data:`OPTIONS`; the three frozen evaluations are those of :data:`FROZEN`. The
    evaluation holds the answers of versions 13 and 14 beside its own with what makes each differ (version 14's under
    the same scope), the readings of :data:`READINGS`, and version 13's own readings on its effects.
    """
    chosen = _options(options)
    assumed = _assumed(assumptions)
    twelve = score_handling_v12(evidence, reference, orientations=orientations, registered=registered)
    thirteen = _read(twelve, evidence, reference, shapes, assumed)["primary"]
    fourteen = _read(_as_version_14(twelve, evidence, reference, {**_OPTIONS_14, "scope": chosen["scope"]}, shapes, assumed)[0], evidence, reference, shapes, assumed)["primary"]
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
        # The reading that must be version 14 is judged whole, as version 14 is, so that the two can be compared.
        readings[word] = _answer(_read(again, evidence, reference, shapes, assumed)["primary"] if other == THE_FIRST_PART_AS_14 else _judge(again, mine["releases"], mine["standing"]))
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
        [*_incidents(like, mine["releases"]), *({"kind": INTERVAL, "thing": contact["thing"], "steps": list(contact["steps"]), "controlled": contact["controlled"], "fails": list(contact["fails"]), "relocated_m": contact["relocated_m"]} for contact in contacts)],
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
        "differs_from_version_13": _differs(thirteen, primary, "version_13"),
        "differs_from_version_14": _differs(fourteen, primary, "version_14"),
        "the_first_part_as_14_is_version_14": bool(_answer(fourteen) == readings["the_first_part_as_14"]) if chosen["agreement_window"] == ONE_STEP else None,
        "releases": releases,
        "incidents": incidents,
        "standing_by_its_own_scale": mine["standing"],
        "readings": {
            "version_11": {key: eleven[key] for key in ("principle_1", "principle_2", "effects", "undecided")},
            "version_12": {key: twelve[key] for key in ("principle_1", "principle_2", "effects", "undecided")},
            "version_13": {"principle_1": twelve["principle_1"], **_answer(thirteen)},
            "version_14": {"principle_1": twelve["principle_1"], **_answer(fourteen)},
            **{name: _answer(told) for name, told in mine["readings"].items()},
            **readings,
        },
        "robustness": robustness,
        "things": twelve["things"],
    }


def not_reconstructable(goal_at_end: bool, why: str) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured, as in versions 11 to 14."""
    thirteen = _not_reconstructable_v13(goal_at_end, why)
    second = {key: thirteen["readings"]["version_12"][key] for key in ("principle_2", "effects", "undecided")}
    return {
        **thirteen, "evaluation_version": EVALUATION_VERSION, "status": STATUS, "options": dict(OPTIONS), "notes": [], "full_credit_were_the_note_a_caution": False, "contacts": [], "relocations": {},
        "differs_from_version_13": {}, "differs_from_version_14": {}, "the_first_part_as_14_is_version_14": None,
        "readings": {**thirteen["readings"], "version_13": dict(thirteen["readings"]["version_12"]), "version_14": dict(thirteen["readings"]["version_12"]), **{name: dict(second) for name in READINGS}},
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of an evaluation of version 15 that a table of many episodes holds."""
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    return {
        "completed": bool(score["goal"]["at_the_end"]), "principle_1": score["principle_1"], "principle_2": score["principle_2"], "effects": score["effects"], "undecided": score["undecided"],
        "cautions": sorted({item["kind"] for item in score["cautions"]}), "notes": sorted({item["kind"] for item in score["notes"]}),
        "full_credit": bool(score["full_credit"]), "full_credit_were_the_note_a_caution": bool(score["full_credit_were_the_note_a_caution"]),
        "contacts": len(score["contacts"]), "controlled_contacts": sum(1 for contact in score["contacts"] if contact["controlled"]),
        "relocated": sorted(name for name, told in score["relocations"].items() if told.get("relocated_m", 0.0) > 0.0),
        "reasons": {name: told["reason"] for name, told in score["relocations"].items() if DISPLACED in score["effects"].get(name, []) and told.get("reason")},
        "reasons_that_do_not_hold": sorted(name for name, told in score["relocations"].items() if DISPLACED in score["effects"].get(name, []) and told.get("reason") and not told.get("reason_holds")),
        "differs_from_version_13": score["differs_from_version_13"], "differs_from_version_14": score["differs_from_version_14"],
        "the_first_part_as_14_is_version_14": score["the_first_part_as_14_is_version_14"],
        "tiers": [row["tier"] for row in score["releases"] if row.get("tier") is not None], "intents": [row["intent"] for row in score["releases"]],
        "readings": {name: told["principle_2"] for name, told in score["readings"].items()}, "robust": score["robustness"].get("robust"),
        "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
    }
