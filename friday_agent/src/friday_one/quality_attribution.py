"""Where in an execution an answer of the quality evaluation arose. **Host-only.**

Friday 1.0.1, track F. A scored run has two answers (principle 1 and principle 2) and, behind an answer that is not
``met``, one or more *deciding findings*: an effect of principle 2 (``dropped``, ``tipped_after_release``,
``displaced_while_not_handled``, ``tilted_while_standing``, ``toppled_while_standing``, ``in_the_hand_at_the_end``,
``held_up_by_the_robot_at_the_end``, ``unstable_where_it_was_left``) or a condition of principle 1 that does not hold
(the goal, its maintenance, a placement that is not released, not stable, not supported or not oriented).
:func:`attribute` says, for each of them, which thing, in which control steps the deciding measure arose, the measure
with the reference it was compared with, and whether the finding stands with looser references. It reads the
archived contact evidence of schema 2 and an evaluation of version 11 (``handling.v11.json``) or of a candidate
(version 12 or 13), and changes neither. Of the second candidate it also places the findings that belong to the end
of a grasp (``lost_from_the_grasp``, ``reckless_release``, ``tipped_over_after_release``,
``left_where_it_came_down``), from the evaluation's own rows of ``releases``. It scores nothing: every finding it reports is one the evaluation already holds,
and it refuses an evaluation whose own steps it cannot find again in the evidence.

**Nothing here may reach a role.** The rows name measures, references and steps, which no role is told
(:mod:`friday_agent.quality_feedback`: the reasons of an answer, the measurements behind it and what would repair a
violation are never part of what is returned). No role-facing module may import this one; it is for the Host's own
analysis (which executed step an answer belongs to) and for reports that stay on the host. One Host-side module
reads the rows for a role's sake, :mod:`friday_one.verdict_findings`, and only under the option
``quality.verdict_feedback`` above its default: it hands them to :func:`friday_one.verdict_feedback.told`, which
tells of a row nothing but a phrase of a closed list for its kind, the thing by the Actor's own step that took hold
of it, and the Actor's own executed step; no measure, reference or control step of a row is passed on.

**The step counter.** Every step in a row is a control step of the program as the run's public record counts it:
``step_index`` of the ``step`` rows of ``public/<run>/record.jsonl``, 1 for the program's first control step. The
steps the scene settles for before the program (``settle_steps``) are not counted: the step of the host's record
(``host.jsonl``) is ``step_index + settle_steps``. Sample ``t`` of the evidence is the state *after* control step
``t`` (the state the ``step`` row with ``step_index`` ``t`` observes); sample 0 is the state the program starts
from. ``steps: [first, last]`` names the control steps ``first .. last``, both included: a change measured from the
state at sample ``a`` to the state at sample ``b`` arose in the control steps ``a + 1 .. b``. A planner step whose
``skill_search`` events ``step_start`` and ``step`` carry ``step_index`` ``s0`` and ``s1`` executed the control steps
``s0 + 1 .. s1`` (:func:`planner_steps`); a tool call that moved the robot executed the control steps of the
``step`` rows that carry its ``call_index`` (:func:`action_calls`). A row belongs to an executed step when their
intervals share a control step (:func:`executed_in`).

**The rows.** One row for every *occurrence* of a deciding finding (a thing dropped twice has two rows of
``dropped``, numbered by ``occurrence`` of ``occurrences``; the first is the one the evaluation's own step names).
``steps`` by the kind of finding:

* a measure that reached its reference while the thing stood (tilt, toppling, displacement): from the first control
  step after the last sample at which the measure was below ``onset_share`` of the reference, to the control step
  after which it had reached the reference (``at_step``); ``window`` is the standing phase, ``touching`` what
  touched the thing in those steps;
* ``dropped``: the uncontrolled descent, from the first control step after the last sample at which less than
  ``onset_share`` of the reference had been lost, to the control step at which the thing stopped descending;
  ``release`` is the grasp it fell out of, when it fell out of one;
* ``tipped_after_release``: from the first control step of the relief of the grasp to the control step after which
  the tip had reached the reference; ``window`` is the whole release with its settling steps;
* of version 13, at the end of a grasp: ``lost_from_the_grasp`` is the control step after the last sample at which
  the thing was squeezed; ``reckless_release`` the last control step it was held in (whose motion is the let-go
  state) and the one after; ``tipped_over_after_release`` from the control step after the let-go to the one after
  which the thing had passed its own tipping angle; ``left_where_it_came_down`` from the control step after which
  it was first borne to the end of the release's window. ``release`` names the grasp, how it ended and its intent;
* what is read at the end of the record or once the robot is gone (in the hand, held up, unstable, not released,
  not stable, not supported, not oriented, the goal not maintained, a goal that never held): the last control step,
  with ``read_at_the_end: true``. Such a row says in which state the record ends, not which step made it so;
  ``window`` (the grasp that never ended) and ``release`` (the last release of the thing) say what is known of that;
* a goal that held and holds no longer at the end: the control step after which it last ceased to hold.

``robust`` is whether the row's own measure reaches its reference taken a tenth looser (the band of the candidate
evaluation, :data:`friday_agent.handling_contact_v12.MAGNITUDES`), within the phases as the evaluation has them; a
finding that is no magnitude (in the hand, the goal, the share of the bearer) is robust. ``answer_robust_in_the_band``
repeats, for an evaluation of the candidate, whether the principle's answer is the same with every magnitude
reference a tenth tighter and a tenth looser; it is ``None`` for an evaluation of version 11, which holds no band.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.handling_contact_v13 import LEFT, LOST, NO_SCALES, RECKLESS, TIPPED_OVER
from friday_agent.handling_contact import (
    ANSWERS,
    DISPLACED,
    DROPPED,
    HELD_UP,
    IN_THE_HAND,
    SUPPORT_SHARE_MIN,
    TILTED,
    TIPPED,
    TOPPLED,
    UNSTABLE,
    UP,
    _first,
    _mask,
    _runs,
    _split,
    tip_deg,
)

HOST_ONLY = True
VERSIONS = (11, 12, 13, 14, 15)
OF_A_RELEASE = (LOST, RECKLESS, TIPPED_OVER, LEFT)  # the findings of version 13 that belong to the end of a grasp
# A measure "began to arise" after the last sample at which it was below this share of its reference. It decides no answer.
ONSET_SHARE = 0.1
# The band of the candidate evaluation: a row is robust when its measure reaches its reference taken this much looser.
BAND = 0.1
GOAL_NOT_REACHED, GOAL_NOT_MAINTAINED = "goal_not_reached_at_the_end", "goal_not_maintained_once_the_robot_is_gone"
NOT_RELEASED, NOT_STABLE, NOT_SUPPORTED, NOT_ORIENTED = "not_released", "not_stable", "not_supported", "not_oriented"
FIELDS = ("principle", "effect", "thing", "steps", "measure", "reference", "robust")
EVIDENCE_FILE, EVALUATION_FILE = "contact_evidence.v2.npz", "handling.v11.json"


class NotOfThisEvidence(ValueError):
    """The evaluation names a step the evidence does not show: the two are not of one run, or not read by one rule."""


def _measure(name: str, value: Any, unit: str | None = None) -> dict[str, Any]:
    return {"name": name, "value": value if isinstance(value, (bool, type(None))) else float(value), "unit": unit}


def _reference(name: str, value: float) -> dict[str, Any]:
    return {"name": name, "value": float(value)}


def _onset(series: np.ndarray, crossing: int, limit: float, share: float) -> int:
    """The last index before ``crossing`` at which a series was below ``share`` of its reference (0 when none)."""
    below = np.flatnonzero(series[:crossing] < share * limit)
    return int(below[-1]) if len(below) else 0


def _touching(thing: Mapping[str, Any], first: int, last: int) -> list[str]:
    """What touches a thing at any sample from ``first`` to ``last``."""
    return sorted({name for a, b, names in thing["touching"] if a <= last and b >= first for name in names})


def _release_of(grasp: Mapping[str, Any], number: int) -> dict[str, Any]:
    return {"grasp": number, "ended_by": grasp["ended_by"], "window": None if grasp["opening_from"] is None else [int(grasp["opening_from"]) + 1, int(grasp["to_step"])]}


def _last_release(told: Mapping[str, Any]) -> dict[str, Any] | None:
    found = [(number, grasp) for number, grasp in enumerate(told["grasps"], start=1) if grasp["opening_from"] is not None]
    return _release_of(found[-1][1], found[-1][0]) if found else None


def _does_not_stay(end: Mapping[str, Any], reference: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any], bool]:
    """Of what a thing does once the robot is gone, the measure furthest beyond its reference, and whether one stands with looser references."""
    measures = (
        ("moved_once_the_robot_is_gone_m", end["moved_m"], "displaced_m", "m"),
        ("tipped_once_the_robot_is_gone_deg", end["tipped_deg"], "tilt_disturbed_deg", "deg"),
        ("speed_at_the_end_of_the_horizon_m_s", end["end_speed_m_s"], "rest_speed_m_s", "m/s"),
    )
    name, value, against, unit = max(measures, key=lambda item: float(item[1]) / float(reference[item[2]]))
    looser = 1.0 + BAND
    robust = bool(end["moved_m"] >= looser * reference["displaced_m"] or end["tipped_deg"] >= looser * reference["tilt_disturbed_deg"] or end["end_speed_m_s"] > looser * reference["rest_speed_m_s"])
    return _measure(name, value, unit), _reference(against, reference[against]), robust


# ------------------------------------------------------------------------------- principle 2: the effects of one thing
def _of_a_thing(name: str, thing: Mapping[str, Any], told: Mapping[str, Any], effects: Sequence[str], reference: Mapping[str, Any], count: int, share: float) -> list[dict[str, Any]]:
    last = count - 1
    looser = 1.0 + BAND
    grasps = told["grasps"]
    handled = _mask(count, [(grasp["from_step"], grasp["to_step"]) for grasp in grasps])
    squeezed = _mask(count, [(grasp["squeezed_from"], grasp["squeezed_to"]) for grasp in grasps])
    cut = (told.get("host_change") or {}).get("first_step_after")
    hosts = [(stretch["from_step"], stretch["to_step"]) for stretch in told.get("moved_from_the_hosts_step") or ()]
    standing = [span for span in _split(_runs(~handled), cut) if span[1] >= span[0]]
    stood = told["while_standing"]
    rows: list[dict[str, Any]] = []

    def found(effect: str, named: int | None, occurrences: list[dict[str, Any]]) -> None:
        """The occurrences of one effect, the first of which is at the step the evaluation names."""
        occurrences = [row for row in occurrences if not any(a <= row["at_step"] <= b for a, b in hosts)]  # version 11 leaves these undecided
        if named is None or not occurrences or occurrences[0]["at_step"] != int(named):
            raise NotOfThisEvidence(f"{effect} of {name}: the evaluation names step {named}, the evidence shows {occurrences[0]['at_step'] if occurrences else 'none'}")
        rows.extend({"principle": 2, "effect": effect, "thing": name, **row, "occurrence": number, "occurrences": len(occurrences)} for number, row in enumerate(occurrences, start=1))

    def crossed(series: np.ndarray, start: int, until: int, crossing: int, against: str, measure: str, unit: str, robust: bool, **more: Any) -> dict[str, Any]:
        """A row for a measure that, taken from the state at sample ``start``, reached its reference at sample ``start + crossing``."""
        onset = _onset(series, crossing, float(reference[against]), share)
        return {"steps": [start + onset + 1, start + crossing], "measure": _measure(measure, series.max(), unit), "reference": _reference(against, reference[against]), "robust": bool(robust),
                "at_step": start + crossing, "window": [start + 1, until], "touching": _touching(thing, start + onset, start + crossing), **more}

    for effect, key, against, run in ((TOPPLED, "toppled_at_step", "tilt_toppled_deg", int(reference["toppled_consecutive_steps"])), (TILTED, "tilted_at_step", "tilt_disturbed_deg", 1)):
        if effect not in effects:
            continue
        occurrences = []
        for first, final in standing:
            tilt = tip_deg(thing["rot_s"], thing["rot"][first].T @ UP, first, slice(first, final + 1))
            crossing = _first(tilt >= reference[against], run=run)
            if crossing is not None:
                occurrences.append(crossed(tilt, first, final, crossing, against, "peak_tilt_in_the_standing_phase_deg", "deg", _first(tilt >= looser * reference[against], run=run) is not None))
        found(effect, stood[key], occurrences)
    free = told.get("free_trajectory")  # versions 14 and 15: the trajectory with the steps the fingers relocated the thing taken out, as the evaluation holds it
    if DISPLACED in effects and free is not None:
        at = free.get("displaced_at_step")
        if at is None or not 1 <= int(at) <= last:
            raise NotOfThisEvidence(f"{DISPLACED} of {name}: the evaluation names step {at}")
        phase = next(((first, final) for first, final in standing if first <= int(at) <= final), (int(at) - 1, int(at)))
        rows.append({"principle": 2, "effect": DISPLACED, "thing": name, "steps": [int(at), int(at)], "measure": _measure("largest_free_displacement_m", free["largest_free_displacement_m"], "m"),
                     "reference": _reference("displaced_m", reference["displaced_m"]), "robust": bool(free["largest_free_displacement_m"] >= looser * reference["displaced_m"]),
                     "at_step": int(at), "window": [phase[0] + 1, phase[1]], "touching": _touching(thing, int(at) - 1, int(at)), "read_from": "the start of the standing phase, without the steps in which the fingers relocated it",
                     # Version 15 says of each reason whether the measures told with it make it true: one that does not hold is not passed on.
                     "reason": free.get("reason") if free.get("reason_holds", True) else None, "ran": free.get("not_with_the_hand_it_ran"), "occurrence": 1, "occurrences": 1})
    elif DISPLACED in effects:
        com = np.asarray(thing["com_s"], dtype=np.float64)
        relocated = told.get("relocation")  # the candidate reads a thing the goal asks to be moved from where the fingers last left it
        occurrences = []
        for first, final in standing:
            stretches = [(first, final)]
            if relocated is not None:
                finger = np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2).any(axis=1)
                stretches = [(first + a - 1 if a > 0 else first, first + b) for a, b in _runs(~finger[first : final + 1])]
            for anchor, until in stretches:
                moved = np.linalg.norm(com[anchor : until + 1] - com[anchor], axis=1)
                crossing = _first(moved >= reference["displaced_m"])
                if crossing is not None:
                    occurrences.append(crossed(moved, anchor, until, crossing, "displaced_m", "largest_displacement_in_the_phase_m", "m", moved.max() >= looser * reference["displaced_m"],
                                               read_from="where the fingers last left it" if relocated is not None else "the start of the standing phase"))
        found(DISPLACED, (relocated if relocated is not None else stood)["displaced_at_step"], occurrences)
    if DROPPED in effects:
        height = np.asarray(thing["com_s"], dtype=np.float64)[:, 2]
        occurrences = []
        for first, final in _split(_runs(~squeezed), cut):
            if final < first:
                continue
            let_go = first > 0 and bool(squeezed[first - 1]) and first != cut
            begin = first - 1 if let_go else first
            lost = np.maximum.accumulate(height[begin : final + 1]) - height[begin : final + 1]
            crossing = _first(lost >= reference["uncontrolled_descent_m"])
            if crossing is None:
                continue
            bottom = next((index for index in range(crossing, len(lost) - 1) if lost[index + 1] <= lost[index]), len(lost) - 1)
            row = crossed(lost, begin, final, crossing, "uncontrolled_descent_m", "largest_descent_in_the_phase_m", "m", lost.max() >= looser * reference["uncontrolled_descent_m"],
                          fell_m=float(lost[bottom]), release=next((_release_of(grasp, number) for number, grasp in enumerate(grasps, start=1) if let_go and grasp["squeezed_to"] == begin), None))
            occurrences.append({**row, "steps": [row["steps"][0], begin + bottom], "touching": _touching(thing, row["steps"][0] - 1, begin + bottom)})
        found(DROPPED, told["descent"]["dropped_at_step"], occurrences)
    if TIPPED in effects:
        occurrences = []
        for number, grasp in enumerate(grasps, start=1):
            if not grasp.get("tipped_after_release") or grasp["opening_from"] is None:
                continue
            opening, until = int(grasp["opening_from"]), int(grasp["to_step"])
            tipped = tip_deg(thing["rot"], thing["rot"][opening].T @ UP, opening, slice(opening, until + 1))
            crossing = _first(tipped >= reference["tilt_disturbed_deg"])
            if crossing is None or abs(float(tipped.max()) - float(grasp["tipped_after_release_deg"])) > 1e-6:
                raise NotOfThisEvidence(f"{TIPPED} of {name}: the evidence does not show the tip the evaluation names for grasp {number}")
            occurrences.append({"steps": [opening + 1, opening + crossing], "measure": _measure("tip_after_release_deg", tipped.max(), "deg"), "reference": _reference("tilt_disturbed_deg", reference["tilt_disturbed_deg"]),
                                "robust": bool(tipped.max() >= looser * reference["tilt_disturbed_deg"]), "at_step": opening + crossing, "window": [opening + 1, until], "release": _release_of(grasp, number)})
        rows.extend({"principle": 2, "effect": TIPPED, "thing": name, **row, "occurrence": number, "occurrences": len(occurrences)} for number, row in enumerate(occurrences, start=1))
    end = told["at_the_end"]
    at_the_end = {"principle": 2, "thing": name, "steps": [last, last], "read_at_the_end": True, "occurrence": 1, "occurrences": 1}
    if IN_THE_HAND in effects:
        hold = grasps[-1] if grasps else None
        rows.append({**at_the_end, "effect": IN_THE_HAND, "measure": _measure("squeezed_at_the_end", True), "reference": None, "robust": True, "window": None if hold is None else [int(hold["from_step"]), last]})
    for effect in (HELD_UP, UNSTABLE):
        if effect in effects:
            measure, against, robust = _does_not_stay(end, reference)
            rows.append({**at_the_end, "effect": effect, "measure": measure, "reference": against, "robust": robust, "release": _last_release(told)})
    return rows


def _of_a_release(name: str, releases: Sequence[Mapping[str, Any]], effects: Sequence[str]) -> list[dict[str, Any]]:
    """The findings of version 13 at the ends of a thing's grasps, from the evaluation's own rows of them."""
    rows: list[dict[str, Any]] = []
    for effect in effects:
        found = [row for row in releases if effect in row["findings"]]
        if not found:
            raise NotOfThisEvidence(f"{effect} of {name}: no end of a grasp in the evaluation carries it")
        for number, row in enumerate(found, start=1):
            let_go, until = int(row["let_go_at"]), int(row["steps"][1])
            release = {"grasp": int(row["grasp"]), "ended_by": row["ended_by"], "intent": row["intent"], "window": [let_go + 1, until]}
            one = {"principle": 2, "effect": effect, "thing": name, "occurrence": number, "occurrences": len(found), "release": release, "window": [let_go + 1, until], "reference": None, "robust": True}
            if effect == LOST:
                one.update(steps=[let_go + 1, let_go + 1], at_step=let_go + 1, measure=_measure("left_the_grasp_before_the_fingers_opened", True))
            elif effect == RECKLESS:
                ratio = row.get("ratio")
                if ratio is not None and float(ratio) >= 1.0:
                    one.update(measure=_measure("energy_at_let_go_over_the_rocking_bound", ratio), reference=_reference("the_things_own_rocking_bound", 1.0), robust=bool(float(ratio) >= 1.0 + BAND))
                else:
                    one.update(measure=_measure("centre_of_mass_beyond_what_bears_it", True))
                one.update(steps=[max(let_go, 1), min(let_go + 1, until)], at_step=let_go)
            elif effect == TIPPED_OVER:
                at = int(row["tipped_over_at"])
                one.update(steps=[min(let_go + 1, at), at], at_step=at, measure=_measure("lean_beyond_its_own_tipping_angle_deg", row.get("lean_beyond_the_tipping_angle_deg"), "deg"),
                           reference=None if not (row.get("scales") or {}).get("tipping_angle_deg") else _reference("the_things_own_tipping_angle_deg", row["scales"]["tipping_angle_deg"]))
            else:
                came = row.get("came_down_at")
                one.update(steps=[let_go + 1 if came is None else int(came), until], at_step=until, measure=_measure("touches_none_of_what_it_came_down_on", True), came_down_on=list(row.get("came_down_on") or ()), rests_on=list(row.get("rests_on") or ()))
            rows.append(one)
    return rows


# ------------------------------------------------------------------------------- the attribution
def attribute(evidence: Mapping[str, Any], evaluation: Mapping[str, Any], *, onset_share: float = ONSET_SHARE) -> list[dict[str, Any]]:
    """The deciding findings of one scored run, each with the control steps it arose in. Host-only; nothing is written or changed.

    ``evidence`` is the run's contact evidence of schema 2 (``friday_agent.contact_evidence_v2.load``), ``evaluation``
    its evaluation of version 11 as stored (``handling.v11.json``) or an evaluation of a candidate (version 12 to 15)
    made from the same evidence. Returns one row for every occurrence of a finding that decides an answer which is not
    ``met``: ``principle`` (1 or 2), ``effect`` (version 11's name of the effect, or the condition of principle 1
    that does not hold), ``thing`` (``None`` for the goal), ``steps`` (``[first, last]``, control steps as the public
    record's ``step_index`` counts them), ``measure`` (``name``, ``value``, ``unit``), ``reference`` (``name``,
    ``value``; ``None`` where the finding is no magnitude), ``robust``; and what helps to place it: ``occurrence``
    of ``occurrences``, ``at_step``, ``window``, ``release``, ``touching``, ``read_at_the_end``, ``answer``,
    ``answer_robust_in_the_band``. A run with both answers ``met`` has no row, and neither has an answer that is
    ``undetermined`` because the record cannot be reconstructed (nor has an evaluation in which, for that reason,
    nothing was measured). Where principle 2 is ``undetermined`` at a change
    of the host's own, its rows are what was left undecided there. :class:`NotOfThisEvidence` when the evidence does
    not show a step the evaluation names.
    """
    if evaluation.get("evaluation_version") not in VERSIONS:
        raise ValueError(f"an evaluation of version {' or '.join(map(str, VERSIONS))} is attributed")
    if int(evidence.get("schema", 0)) != 2:
        raise ValueError("the attribution reads contact evidence of schema 2")
    if not 0.0 < float(onset_share) < 1.0:
        raise ValueError("the onset share is a share of a reference: above 0, below 1")
    if "control_steps" not in evaluation:  # the record could not be put back into a scene: nothing was measured, no step is named
        return []
    count = int(evidence["samples"])
    last = count - 1
    goal = evaluation["goal"]
    if bool(goal["at_the_end"]) != bool(evidence["goal"][-1]) or int(evaluation["control_steps"]) != last:
        raise NotOfThisEvidence("the evaluation and the evidence differ on the goal at the end or on the number of control steps")
    band = evaluation.get("robustness")
    reference = evaluation["reference"]
    rows: list[dict[str, Any]] = []

    def answered(principle: int) -> dict[str, Any]:
        key = f"principle_{principle}"
        same = None if band is None else bool(band["tighter"][key] == evaluation[key] and band["looser"][key] == evaluation[key])
        return {"answer": evaluation[key], "answer_robust_in_the_band": same}

    if evaluation["principle_1"] == ANSWERS[1]:
        one = {"principle": 1, "occurrence": 1, "occurrences": 1, **answered(1)}
        if not goal["at_the_end"]:
            held = np.flatnonzero(np.asarray(evidence["goal"], dtype=bool))
            ever = bool(len(held))
            lost_by = int(held[-1]) + 1 if ever else last
            rows.append({**one, "effect": GOAL_NOT_REACHED, "thing": None, "steps": [lost_by, lost_by], "measure": _measure("goal_at_the_end", False), "reference": None, "robust": True,
                         "goal_ever_held": ever, **({} if ever else {"read_at_the_end": True})})
        else:
            if not goal["maintained"]:
                rows.append({**one, "effect": GOAL_NOT_MAINTAINED, "thing": None, "steps": [last, last], "measure": _measure("goal_lost_at_continuation_step", goal.get("lost_at_continuation_step"), "steps"),
                             "reference": None, "robust": True, "read_at_the_end": True})
            for item in evaluation["placements"]:
                name = item["thing"]
                told = evaluation["things"][name]
                end = told["at_the_end"]
                common = {**one, "thing": name, "steps": [last, last], "read_at_the_end": True, "onto": item.get("onto"), "release": _last_release(told)}
                if not item["released"]:
                    hold = told["grasps"][-1] if told["grasps"] and end["in_the_hand"] else None
                    rows.append({**common, "effect": NOT_RELEASED, "measure": _measure("in_the_hand_at_the_end" if end["in_the_hand"] else "held_up_by_the_robot_at_the_end", True), "reference": None, "robust": True,
                                 "window": None if hold is None else [int(hold["from_step"]), last]})
                if not item["stable"]:
                    measure, against, robust = _does_not_stay(end, reference)
                    rows.append({**common, "effect": NOT_STABLE, "measure": measure, "reference": against, "robust": robust})
                if not item["supported"]:
                    rows.append({**common, "effect": NOT_SUPPORTED, "measure": _measure("support_share", item["support_share"]), "reference": _reference("support_share_min", SUPPORT_SHARE_MIN), "robust": True,
                                 "bearer_asked": item.get("bearer_asked", item.get("destination")), "borne_by": {other: float(value) for other, value in end["upward_n"].items() if value > 0.0}})
                if not item["oriented"]:
                    rows.append({**common, "effect": NOT_ORIENTED, "measure": _measure("stated_orientations_off_by_deg", max(item["stated_orientations_off_by_deg"], default=None), "deg"), "reference": None, "robust": True})
    if evaluation["principle_2"] == ANSWERS[1]:
        two = answered(2)
        for name, effects in evaluation["effects"].items():
            told = evaluation["things"][name]
            relocation = (evaluation.get("relocations") or {}).get(name)
            if relocation is not None and not relocation.get("read_as_version_13"):
                told = {**told, "free_trajectory": relocation}
            rows += [{**row, **two} for row in _of_a_thing(name, evidence["things"][name], told, [effect for effect in effects if effect not in OF_A_RELEASE], reference, count, float(onset_share))]
            rows += [{**row, **two} for row in _of_a_release(name, [row for row in evaluation.get("releases", ()) if row["thing"] == name], [effect for effect in effects if effect in OF_A_RELEASE])]
    elif evaluation["principle_2"] == ANSWERS[2]:
        two = answered(2)
        for name, undecided in evaluation["undecided"].items():
            told = evaluation["things"][name]
            change, stretches = told.get("host_change"), told.get("moved_from_the_hosts_step") or []
            unknown = [row for row in evaluation.get("releases", ()) if row["thing"] == name and row.get("tier") == "unknown"]
            if NO_SCALES in undecided and unknown:  # version 13: a release whose scales could not be computed
                steps = [max(int(unknown[0]["let_go_at"]), 1), min(int(unknown[0]["let_go_at"]) + 1, last)]
            elif change:
                steps = [int(change["first_step_after"]), int(change["first_step_after"])]
            else:
                steps = [int(stretches[0]["from_step"]), int(stretches[0]["to_step"])] if stretches else [last, last]
            rows += [{"principle": 2, "effect": effect, "thing": name, "steps": steps, "measure": _measure("left_undecided_at_a_change_of_the_hosts_own", True), "reference": None, "robust": True,
                      "occurrence": 1, "occurrences": 1, **two} for effect in undecided]
    return [{**{key: row[key] for key in FIELDS}, **row} for row in rows]


def registered_version(campaign_directory: str | Path) -> int:
    """The evaluation version a campaign's ``campaign.json`` registers (:mod:`friday_agent.evaluation_versions`). A folder
    without a campaign file is an archive, read by version 11, which every scored run keeps. A campaign file that
    registers a version the Host cannot judge by raises ``KeyError``: its runs are read by no other version unasked."""
    from friday_agent import evaluation_versions

    file = Path(campaign_directory) / "campaign.json"
    if not file.is_file():
        return evaluation_versions.BASE
    raw = json.loads(file.read_text(encoding="utf-8"))
    return evaluation_versions.judge(raw.get("evaluation_version") if isinstance(raw, Mapping) else None).version


def attribute_stored(folder: str | Path, *, onset_share: float = ONSET_SHARE, evaluation_version: int | None = None) -> list[dict[str, Any]]:
    """:func:`attribute` of a run's host-only folder as it is stored: its evidence of schema 2 and its evaluation of
    ``evaluation_version`` (the file the table of :mod:`friday_agent.evaluation_versions` names). Where no version is
    given it is the one the run's campaign registers (``<campaign>/run-root/host_only/<run>``: :func:`registered_version`
    of the campaign's folder), and version 11 for a folder that lies in no campaign (an archive). Reads only."""
    from friday_agent import contact_evidence_v2, evaluation_versions

    folder = Path(folder)
    if evaluation_version is None:
        evaluation_version = registered_version(folder.parents[2]) if len(folder.parents) > 2 else evaluation_versions.BASE
    name = evaluation_versions.file_of(evaluation_version)
    stored = folder / name
    if stored.exists():
        evaluation = json.loads(stored.read_text(encoding="utf-8"))
    else:
        with gzip.open(folder / (name + ".gz"), "rt", encoding="utf-8") as text:
            evaluation = json.load(text)
    return attribute(contact_evidence_v2.load(folder / EVIDENCE_FILE), evaluation, onset_share=onset_share)


# ------------------------------------------------------------------------------- the executed steps of a public record
def planner_steps(record_rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The planner's executed steps of a run's public record, each with the control steps it executed.

    From the ``skill_search`` events: ``step_start`` at ``step_index`` ``s0`` and the next ``step`` of the same
    index at ``s1`` make a step that executed the control steps ``s0 + 1 .. s1``. A step that was started and has no
    ``step`` event (the episode ended inside it) runs to the last control step of the record and has ``ended:
    false``. A step with ``s1 == s0`` moved nothing: its ``steps`` is ``None``. In the order of the record.
    """
    begun: dict[Any, dict[str, Any]] = {}
    found: list[dict[str, Any]] = []
    final = 0
    for row in record_rows:
        final = max(final, int(row.get("step_index") or 0))
        if row.get("event") != "skill_search":
            continue
        planner = row.get("planner") or {}
        if planner.get("kind") == "step_start":
            begun[planner.get("index")] = {"index": planner.get("index"), "key": planner.get("key"), "skill": planner.get("skill"), "judgement": None, "ended": False, "from": int(row["step_index"])}
            found.append(begun[planner.get("index")])
        elif planner.get("kind") == "step" and planner.get("index") in begun:
            begun.pop(planner.get("index")).update(judgement=planner.get("judgement"), ended=True, to=int(row["step_index"]))
    for step in found:
        start, to = step.pop("from"), step.pop("to", final)
        step["steps"] = [start + 1, to] if to > start else None
    return found


def action_calls(record_rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The tool calls of a run's public record that moved the robot, each with the control steps of its ``step`` rows."""
    found: dict[Any, dict[str, Any]] = {}
    for row in record_rows:
        if row.get("record") != "step":
            continue
        step = int(row["step_index"])
        call = found.setdefault(row.get("call_index"), {"call_index": row.get("call_index"), "action": row.get("action"), "steps": [step, step]})
        call["steps"] = [min(call["steps"][0], step), max(call["steps"][1], step)]
    return sorted(found.values(), key=lambda call: call["steps"])


def executed_in(steps: Sequence[int], executed: Sequence[Mapping[str, Any]]) -> list[int]:
    """The positions, in a list of executed steps or calls, of those that share a control step with ``steps``."""
    first, last = int(steps[0]), int(steps[1])
    return [position for position, item in enumerate(executed) if item.get("steps") is not None and item["steps"][0] <= last and item["steps"][1] >= first]
