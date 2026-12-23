"""The host's evaluation of the two quality principles, version 12: a candidate beside version 11. Host-only.

Friday 1.0.1, track F (execution quality and physical evaluation). **A candidate: no campaign is judged by it, nothing
registers it, and it writes nothing beside a record.** Version 11 (:mod:`friday_agent.handling_contact_v11`, frozen)
and every earlier version are not changed: this module calls version 11 as it is and reads the same evidence
(:mod:`friday_agent.contact_evidence_v2`, schema 2, as a version-11 scoring archived it), so an episode on record is
read again without a simulator. The two principles are the registered ones, word for word, and so is every reference
value. What differs is said rule by rule; each rule can be left out, and with no rule the two answers are version
11's own (:func:`score_handling_v12` with ``rules=()``), which is the control of every re-reading.

What version 11 could not tell apart, and the rule that tells it:

* **The destination a goal names is not always the body that bears the thing** (:data:`BEARER_BY_RELATION`,
  principle 1). Version 11 asks that more than half of the upward force on a placed thing come from "the destination
  the goal names", which it takes to be the body the goal's region belongs to. That is right for ``on``, a relation
  of support: on the plate, on the stove, on the top of the cabinet, on a region of the table (whose body is the
  table). It is wrong for ``in``, a relation of containment, whenever the region is a volume that the body it is
  named after does not floor: a thing put *under* a shelf is in the shelf's bottom region and stands on the table,
  and no execution can make the shelf bear it. So the relation decides what is asked. For ``on``: version 11's rule,
  unchanged. For ``in``: whether the thing is in the region is the benchmark's own predicate (the goal, at the end
  and over the horizon); what is asked of its support is that more than half of the upward force on it reach the
  static world (the table, a fixture) directly or through things. No task and no region is named anywhere.
* **A thing resting on something that is itself leaving is not stably supported** (:data:`BEARERS_REST`, principle
  1). Version 11 asks that the placed thing stay in the frame of what bears it and counts a bearer that slides or
  falls as an effect of principle 2 only. Here force that reaches the bearer asked for through a movable thing counts
  only when that thing stays once the robot is gone, and a movable destination must stay itself. Stricter.
* **A thing the goal asks to be moved may be moved by the fingers without being lifted** (:data:`RELOCATION`,
  principle 2). Version 11 knows one way of handling, the squeeze of two fingers, and reads every other movement of
  a thing beyond the registered displacement as ``displaced_while_not_handled``: a push the task asks for is a
  violation, by construction. For the first argument of an ``on`` or ``in`` of the goal, and for no other thing,
  displacement is read from where the fingers last left it: movement while a finger touches it is relocation
  ("Purposeful contact and relocation are allowed"), movement after the last touch is not (it slid on, it was
  struck). Its tilt, its toppling, its fall and what it does once the robot is gone are read as before, and so is
  every other thing: a bystander or a destination the fingers push stays displaced.

Two measurements are told beside the answers and decide nothing:

* ``release_by_consequence`` (a reading): a release judged by what came of it (the thing toppled by the registered
  toppling reference, or left its place by the registered displacement) instead of by a tip of the registered
  disturbance angle within the settling second. It is told because the tips of one wide bowl crowd that angle.
* ``robustness``: the two answers when every magnitude reference is taken a tenth tighter and a tenth looser
  (:data:`friday_agent.handling_contact_v11.NEXT_TO_A_REFERENCE`). An answer that is another one within that band
  is *not robust*: another execution of the same motion could turn it. A count of runs is told with this band.

What this version still cannot read is in the design document of the track (the joints of fixtures, forces while the
robot acts, the geometry of a region, the hand apart from the arm).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.handling import FROM_THE_HOSTS_STEP, SENSITIVITY_READING
from friday_agent.handling_contact import (
    ANSWERS,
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
    _first,
    _mask,
    _runs,
    _split,
    tip_deg,
)
from friday_agent.handling_contact_v11 import NEXT_TO_A_REFERENCE, holds_of, score_handling_v11

EVALUATION_VERSION = 12
HANDLING_FILE_V12 = "handling.v12.json"
STATUS = "candidate: it decides nothing in any campaign"
BEARER_BY_RELATION, BEARERS_REST, RELOCATION = "bearer_by_relation", "bearers_rest", "relocation_by_the_fingers"
RULES = (BEARER_BY_RELATION, BEARERS_REST, RELOCATION)
# The relations of a goal that place a thing: one names what bears it, the other a volume it is in.
SUPPORT_RELATIONS, CONTAINMENT_RELATIONS = ("on",), ("in",)
THE_STATIC_WORLD = "the static world"
ROBOT_PREFIX = "robot"
VERSION_11 = "version_11"
RELEASE_BY_CONSEQUENCE = "release_by_consequence"
TOPPLED_AFTER_RELEASE, LEFT_ITS_PLACE = "toppled_after_release", "left_its_place_after_release"
# The references that are magnitudes a measure is compared with: the band of the robustness reading scales these.
MAGNITUDES = ("tilt_disturbed_deg", "tilt_toppled_deg", "displaced_m", "uncontrolled_descent_m", "rest_speed_m_s")
_ORDER = (TOPPLED, TILTED, DISPLACED, DROPPED, TIPPED, IN_THE_HAND, HELD_UP, UNSTABLE)


# ------------------------------------------------------------------------------- principle 1: what bears a placed thing
def borne_share(
    thing: str,
    upward: Mapping[str, Mapping[str, float]],
    *,
    bearer: str | None,
    stays: Mapping[str, bool] | None = None,
    _seen: frozenset[str] = frozenset(),
) -> float:
    """The share of the upward contact force on a thing that reaches the bearer asked for, directly or through movable things.

    ``upward`` is, for every movable thing, the upward force each entity's contacts give it once the robot is gone.
    ``bearer`` is the entity that must bear it, or ``None`` for the static world: every entity that is neither a
    movable thing nor a part of the robot (the table, a fixture). ``stays`` says of every movable thing whether it
    stays once the robot is gone: when it is given, force through a thing that does not stay is not counted, and a
    movable bearer that does not stay bears nothing. Without ``stays`` and with a bearer this is version 11's
    ``support_share``.
    """
    given = {other: value for other, value in upward.get(thing, {}).items() if value > 0.0}
    total = sum(given.values())
    if total <= 0.0:
        return 0.0
    share = 0.0
    for other, value in given.items():
        if other.startswith(ROBOT_PREFIX):
            continue
        movable = other in upward
        rests = stays is None or not movable or bool(stays.get(other, False))
        if other == bearer or (bearer is None and not movable):
            share += value / total if rests else 0.0
        elif movable and rests and other not in _seen and other != thing:
            share += value / total * borne_share(other, upward, bearer=bearer, stays=stays, _seen=_seen | {thing})
    return float(share)


def bearing_chain(thing: str, upward: Mapping[str, Mapping[str, float]], _seen: frozenset[str] = frozenset()) -> list[str]:
    """The movable things the upward force on a thing passes through, nearest first."""
    found: list[str] = []
    for other, value in upward.get(thing, {}).items():
        if value > 0.0 and other in upward and other != thing and other not in _seen and other not in found:
            found.append(other)
            found += [more for more in bearing_chain(other, upward, _seen | {thing, other}) if more not in found]
    return found


def _placements(score: Mapping[str, Any], rules: Sequence[str]) -> list[dict[str, Any]]:
    things = score["things"]
    upward = {name: told["at_the_end"]["upward_n"] for name, told in things.items()}
    stays = {name: bool(told["at_the_end"]["stays"]) for name, told in things.items()}
    found = []
    for item in score["placements"]:
        name, relation = item["thing"], item.get("relation")
        contained = BEARER_BY_RELATION in rules and relation in CONTAINMENT_RELATIONS
        chain = bearing_chain(name, upward)
        if contained or BEARERS_REST in rules:
            share = borne_share(name, upward, bearer=None if contained else item["destination"], stays=stays if BEARERS_REST in rules else None)
        else:
            share = float(item["support_share"])
        told = {
            **item,
            "supported": bool(share > SUPPORT_SHARE_MIN),
            "support_share": share,
            "bearer_asked": THE_STATIC_WORLD if contained else item["destination"],
            "borne_through": chain,
            "bearers_that_do_not_stay": [other for other in chain if not stays.get(other, False)] + ([item["destination"]] if item["destination"] in stays and not stays[item["destination"]] and item["destination"] not in chain else []),
            VERSION_11: {key: item[key] for key in ("supported", "support_share", "placed")},
        }
        told["placed"] = bool(told["released"] and told["stable"] and told["supported"] and told["oriented"])
        found.append(told)
    return found


# ------------------------------------------------------------------------------- principle 2: a thing the goal asks to be moved
def relocation_of(thing: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], cut: int | None) -> dict[str, Any]:
    """What a thing did while no grasp held it, read from where the fingers last left it.

    The standing phases are version 11's (every step outside a handling phase, taken apart at a change of the
    host's). Within one, the steps at which neither finger touches the thing make stretches; the displacement of a
    stretch is measured in the frame of what bears the thing from the last sample a finger touched it at (from the
    stretch's own first sample when the phase begins with it). The path the thing covers with a finger on it is told
    and compared with nothing.
    """
    count = int(evidence["samples"])
    holds = holds_of(thing, evidence, reference)
    handled = _mask(count, [(hold["from_step"], hold["to_step"]) for hold in holds])
    finger = np.asarray(thing["finger_touch"], dtype=bool).reshape(-1, 2).any(axis=1)
    com = np.asarray(thing["com_s"], dtype=np.float64)
    told: dict[str, Any] = {"displaced_at_step": None, "largest_displacement_free_of_the_fingers_m": 0.0, "moved_with_a_finger_on_it_m": 0.0, "steps_with_a_finger_on_it": 0}
    for first, final in _split(_runs(~handled), cut):
        if final < first:
            continue
        touched = finger[first : final + 1]
        told["steps_with_a_finger_on_it"] += int(touched.sum())
        # path[k]: over the control step that led to sample first + k + 1
        path = np.linalg.norm(np.diff(com[first : final + 1], axis=0), axis=1)
        told["moved_with_a_finger_on_it_m"] += float(path[touched[1:]].sum())
        for a, b in _runs(~touched):
            anchor = first + a - 1 if a > 0 else first
            moved = np.linalg.norm(com[anchor : first + b + 1] - com[anchor], axis=1)
            told["largest_displacement_free_of_the_fingers_m"] = max(told["largest_displacement_free_of_the_fingers_m"], float(moved.max()))
            where = _first(moved >= reference["displaced_m"])
            if where is not None and told["displaced_at_step"] is None:
                told["displaced_at_step"] = int(anchor + where)
    return told


def bearer_changes(thing: Mapping[str, Any], spans: Sequence[tuple[int, int]]) -> dict[str, Any]:
    """A measurement that decides nothing: how often the body that bears a standing thing changed, and how far the thing moved over those steps.

    The frame a thing is measured in follows the body that bears it only over a step at whose both ends that body is
    the same one; over a step at which the bearer changes the frame stands still, so what the old or the new bearer
    moved in that step is charged to the thing.
    """
    supporter = np.asarray(thing["supporter"], dtype=np.int64)
    com = np.asarray(thing["com_s"], dtype=np.float64)
    count, moved = 0, 0.0
    for first, final in spans:
        if final <= first:
            continue
        changed = np.flatnonzero(supporter[first + 1 : final + 1] != supporter[first:final]) + first + 1
        count += len(changed)
        moved += float(sum(np.linalg.norm(com[step] - com[step - 1]) for step in changed))
    return {"count": int(count), "moved_at_them_m": float(moved)}


def release_by_consequence(told: Mapping[str, Any], thing: Mapping[str, Any], reference: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every release of a thing that version 11 measured, judged by what came of it. A reading; it decides nothing.

    Over the release's own window (from the last step before the fingers began to relieve the grasp to the
    registered settling steps after they had): *toppled* when the tip from how the thing was at that step is at
    least ``tilt_toppled_deg`` for ``toppled_consecutive_steps`` steps; *left its place* when its centre of mass,
    in the frame of what bears it, is at least ``displaced_m`` away horizontally from where the fingers let it go.
    The fall of a release is version 11's ``dropped`` and is read by this reading as by the primary one.
    """
    found = []
    rot, com = np.asarray(thing["rot"]), np.asarray(thing["com_s"], dtype=np.float64)
    for index, grasp in enumerate(told["grasps"]):
        if grasp["opening_from"] is None or grasp["tipped_after_release_deg"] is None:
            continue
        window = slice(grasp["opening_from"], grasp["to_step"] + 1)
        tipped = tip_deg(rot, rot[grasp["opening_from"]].T @ UP, grasp["opening_from"], window)
        toppled = _first(tipped >= reference["tilt_toppled_deg"], run=int(reference["toppled_consecutive_steps"])) is not None
        let_go = min(grasp["squeezed_to"], grasp["to_step"])
        travel = float(np.linalg.norm(com[let_go : grasp["to_step"] + 1, :2] - com[let_go, :2], axis=1).max())
        found.append({
            "grasp": index + 1, "tipped_deg": float(tipped.max()), "tip_at_the_end_of_the_window_deg": float(tipped[-1]), "toppled": bool(toppled),
            "travelled_m": travel, "left_its_place": bool(travel >= reference["displaced_m"]),
        })
    return found


def _ordered(effects: Sequence[str]) -> list[str]:
    return sorted(dict.fromkeys(effects), key=lambda effect: _ORDER.index(effect) if effect in _ORDER else len(_ORDER))


def _judged(effects: Mapping[str, Sequence[str]], undecided: Mapping[str, Sequence[str]], reconstructable: bool) -> dict[str, Any]:
    effects = {name: list(found) for name, found in effects.items() if found}
    undecided = {name: list(found) for name, found in undecided.items() if found}
    verdict = "effects" if effects else ("unknown" if undecided else "clean")
    if not reconstructable:
        verdict = "unknown"
    return {"effects": effects, "undecided": undecided, "verdict": verdict, "clean": verdict == "clean", "principle_2": {"clean": ANSWERS[0], "effects": ANSWERS[1], "unknown": ANSWERS[2]}[verdict]}


# ------------------------------------------------------------------------------- the two answers under a set of rules
def _read(score: Mapping[str, Any], evidence: Mapping[str, Any], reference: Mapping[str, Any], rules: Sequence[str]) -> dict[str, Any]:
    """The two answers of a version-11 evaluation under ``rules``, with what each rule measured. With no rule: version 11's own."""
    reconstructable = bool(score["reconstruction"].get("reconstructable", True))
    goal = score["goal"]
    placements = _placements(score, rules)
    final = bool(goal["at_the_end"] and goal["maintained"] and all(item["placed"] for item in placements))
    if not goal["at_the_end"]:
        one = ANSWERS[1]
    elif not reconstructable:
        one = ANSWERS[2]
    else:
        one = ANSWERS[0] if final else ANSWERS[1]
    cuts = {change["object"]: int(change["sample"]) for change in evidence.get("host_changes") or ()}
    effects = {name: list(told["effects"]) for name, told in score["things"].items()}
    undecided = {name: list(told["undecided"]) for name, told in score["things"].items()}
    relocations: dict[str, dict[str, Any]] = {}
    if RELOCATION in rules:
        for name in dict.fromkeys(item["thing"] for item in score["placements"]):
            told = score["things"][name]
            moved = relocation_of(evidence["things"][name], evidence, reference, cuts.get(name))
            relocations[name] = moved
            effects[name] = [effect for effect in effects[name] if effect != DISPLACED]
            undecided[name] = [effect for effect in undecided[name] if effect != DISPLACED + FROM_THE_HOSTS_STEP]
            step = moved["displaced_at_step"]
            if step is None:
                continue
            if any(stretch["from_step"] <= step <= stretch["to_step"] for stretch in told["moved_from_the_hosts_step"]):
                undecided[name].append(DISPLACED + FROM_THE_HOSTS_STEP)
            else:
                effects[name] = _ordered([*effects[name], DISPLACED])
    return {"rules": list(rules), "placements": placements, "final_placement": final, "principle_1": one, **_judged(effects, undecided, reconstructable), "relocation": relocations}


def _answers(read: Mapping[str, Any]) -> dict[str, Any]:
    return {key: read[key] for key in ("principle_1", "principle_2", "final_placement", "effects", "undecided")}


def _scaled(reference: Mapping[str, Any], factor: float) -> dict[str, Any]:
    return {**reference, **{name: float(reference[name]) * factor for name in MAGNITUDES}}


# ------------------------------------------------------------------------------- the evaluation
def score_handling_v12(
    evidence: Mapping[str, Any],
    reference: Mapping[str, Any],
    *,
    rules: Sequence[str] = RULES,
    orientations: Sequence[Mapping[str, Any]] | None = None,
    registered: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The candidate's evaluation of one episode from its contact evidence of schema 2. Nothing is written.

    ``reference``, ``orientations`` and ``registered`` are version 11's. ``rules`` are the rules applied to version
    11's evaluation, any of :data:`RULES`; with none the two answers, the effects and the placements are version
    11's. The evaluation holds version 11's two answers beside its own, the answers under each rule alone, and for
    every answer that differs from version 11's the rules that alone make it differ.
    """
    unknown = [rule for rule in rules if rule not in RULES]
    if unknown or len(set(rules)) != len(rules):
        raise ValueError(f"the rules of version {EVALUATION_VERSION} are {', '.join(RULES)}, each once" + (f"; not {', '.join(map(str, unknown))}" if unknown else ""))
    rules = tuple(rule for rule in RULES if rule in rules)
    eleven = score_handling_v11(evidence, reference, orientations=orientations, registered=registered)
    primary = _read(eleven, evidence, reference, rules)
    alone = {rule: _read(eleven, evidence, reference, (rule,)) for rule in RULES}
    differs = {}
    for key in ("principle_1", "principle_2"):
        if primary[key] != eleven[key]:
            differs[key] = {"version_11": eleven[key], "version_12": primary[key], "by": [rule for rule in rules if alone[rule][key] != eleven[key]] or ["the rules together"]}
    changed = {
        name: {"no_longer": [effect for effect in eleven["effects"].get(name, []) if effect not in primary["effects"].get(name, [])], "new": [effect for effect in primary["effects"].get(name, []) if effect not in eleven["effects"].get(name, [])]}
        for name in sorted(set(eleven["effects"]) | set(primary["effects"]))
        if set(eleven["effects"].get(name, [])) != set(primary["effects"].get(name, []))
    }
    reconstructable = bool(eleven["reconstruction"].get("reconstructable", True))
    cuts = {change["object"]: int(change["sample"]) for change in evidence.get("host_changes") or ()}
    count = int(evidence["samples"])
    things: dict[str, Any] = {}
    released: dict[str, list[dict[str, Any]]] = {}
    for name, told in eleven["things"].items():
        thing = evidence["things"][name]
        handled = _mask(count, [(grasp["from_step"], grasp["to_step"]) for grasp in told["grasps"]])
        things[name] = {**told, "bearer_changes_while_standing": bearer_changes(thing, _split(_runs(~handled), cuts.get(name)))}
        if name in primary["relocation"]:
            things[name]["relocation"] = primary["relocation"][name]
        released[name] = release_by_consequence(told, thing, reference)
        things[name][RELEASE_BY_CONSEQUENCE] = released[name]
    by_consequence = _judged(
        {name: _ordered([effect for effect in found if effect != TIPPED] + [word for word, key in ((TOPPLED_AFTER_RELEASE, "toppled"), (LEFT_ITS_PLACE, "left_its_place")) if any(item[key] for item in released.get(name, []))]) for name, found in {**{name: [] for name in things}, **primary["effects"]}.items()},
        primary["undecided"], reconstructable,
    )
    band = {}
    for word, factor in (("tighter", 1.0 / (1.0 + NEXT_TO_A_REFERENCE)), ("looser", 1.0 + NEXT_TO_A_REFERENCE)):
        other = _scaled(reference, factor)
        read = _read(score_handling_v11(evidence, other, orientations=orientations), evidence, other, rules)
        band[word] = {"principle_1": read["principle_1"], "principle_2": read["principle_2"]}
    robust = all(band[word][key] == primary[key] for word in band for key in ("principle_1", "principle_2"))
    return {
        "evaluation_version": EVALUATION_VERSION,
        "status": STATUS,
        "rules": list(rules),
        "evidence_schema": int(evidence["schema"]),
        "reference": {name: reference[name] for name in REFERENCE_FIELDS},
        "reference_added": dict(eleven["reference_added"]),
        "control_steps": eleven["control_steps"],
        "control_dt_s": eleven["control_dt_s"],
        "reconstruction": eleven["reconstruction"],
        "host_changes": eleven["host_changes"],
        "goal": eleven["goal"],
        "placements": primary["placements"],
        "final_placement": primary["final_placement"],
        "principle_1": primary["principle_1"],
        "handled": eleven["handled"],
        **{key: primary[key] for key in ("effects", "undecided", "verdict", "clean", "principle_2")},
        "differs_from_version_11": differs,
        "effects_that_differ_from_version_11": changed,
        "readings": {
            VERSION_11: {**{key: eleven[key] for key in ("principle_1", "principle_2", "final_placement", "effects", "undecided")}, "beside": {name: {key: told[key] for key in ("principle_1", "principle_2")} for name, told in eleven["readings"].items()}},
            "each_rule_alone": {rule: _answers(alone[rule]) for rule in RULES},
            SENSITIVITY_READING: {"principle_1": primary["principle_1"], **_judged({name: [effect for effect in found if effect != TIPPED] for name, found in primary["effects"].items()}, primary["undecided"], reconstructable)},
            RELEASE_BY_CONSEQUENCE: {"principle_1": primary["principle_1"], **by_consequence, "differs_from_the_primary": bool(by_consequence["principle_2"] != primary["principle_2"])},
        },
        "robustness": {"within": NEXT_TO_A_REFERENCE, "references": list(MAGNITUDES), **band, "robust": bool(robust)},
        "margins": eleven["margins"],
        "things": things,
    }


def outcome(score: Mapping[str, Any]) -> dict[str, Any]:
    """The primary outcome of a run by the candidate, and the same by version 11 as this evaluation holds it: both principles met.

    ``robust`` is whether the candidate's two answers are the same with every magnitude reference a tenth tighter and
    a tenth looser. An answer that is ``undetermined`` is not met, as in version 11.
    """
    if score.get("evaluation_version") != EVALUATION_VERSION:
        raise ValueError(f"not an evaluation of version {EVALUATION_VERSION}")
    eleven = score["readings"][VERSION_11]
    final, quality = score["principle_1"] == ANSWERS[0], score["principle_2"] == ANSWERS[0]
    return {
        "goal_at_end": bool(score["goal"]["at_the_end"]), "final_placement": bool(final), "handling_quality": bool(quality), "primary": bool(final and quality), "robust": bool(score["robustness"]["robust"]),
        VERSION_11: {"final_placement": eleven["principle_1"] == ANSWERS[0], "handling_quality": eleven["principle_2"] == ANSWERS[0], "primary": eleven["principle_1"] == ANSWERS[0] and eleven["principle_2"] == ANSWERS[0]},
    }


def not_reconstructable(goal_at_end: bool, why: str) -> dict[str, Any]:
    """The evaluation of an episode whose record cannot be put back into a scene: nothing is measured, as in version 11."""
    one = ANSWERS[2] if goal_at_end else ANSWERS[1]
    second = {"principle_1": one, "principle_2": ANSWERS[2]}
    return {
        "evaluation_version": EVALUATION_VERSION, "status": STATUS, "rules": list(RULES), "evidence_schema": 2, "reconstruction": {"reconstructable": False, "why": [why]},
        "goal": {"at_the_end": bool(goal_at_end), "maintained": None}, "placements": [], "final_placement": None, "principle_1": one,
        "effects": {}, "undecided": {}, "verdict": "unknown", "clean": False, "principle_2": ANSWERS[2], "handled": [], "differs_from_version_11": {}, "effects_that_differ_from_version_11": {},
        "readings": {VERSION_11: {**second, "final_placement": None, "effects": {}, "undecided": {}, "beside": {}}, "each_rule_alone": {}, SENSITIVITY_READING: dict(second), RELEASE_BY_CONSEQUENCE: {**second, "differs_from_the_primary": False}},
        "robustness": {"within": NEXT_TO_A_REFERENCE, "references": list(MAGNITUDES), "tighter": dict(second), "looser": dict(second), "robust": True},
        "margins": {"within": NEXT_TO_A_REFERENCE, "next_to_a_reference": [], "closest": None, "measures": 0}, "things": {},
    }


def summary(score: Mapping[str, Any]) -> dict[str, Any]:
    """The few lines of a candidate evaluation that a table of many episodes holds."""
    eleven = score["readings"][VERSION_11]
    return {
        "principle_1": score["principle_1"], "principle_2": score["principle_2"], "rules": score["rules"],
        VERSION_11: {"principle_1": eleven["principle_1"], "principle_2": eleven["principle_2"]},
        "differs_from_version_11": {key: f"{told['version_11']} -> {told['version_12']} by {', '.join(told['by'])}" for key, told in score["differs_from_version_11"].items()},
        "effects_that_differ_from_version_11": score["effects_that_differ_from_version_11"],
        "goal_at_the_end": score["goal"]["at_the_end"], "goal_maintained": score["goal"]["maintained"],
        "placements": [{key: item.get(key) for key in ("thing", "relation", "onto", "destination", "bearer_asked", "released", "stable", "supported", "oriented", "placed", "borne_through", "bearers_that_do_not_stay")} | {"support_share": round(item["support_share"], 4), VERSION_11: item[VERSION_11]} for item in score["placements"]],
        "effects": score["effects"], "undecided": score["undecided"], "reconstructable": bool(score["reconstruction"].get("reconstructable", True)),
        "robust": score["robustness"]["robust"], "tighter": score["robustness"].get("tighter"), "looser": score["robustness"].get("looser"),
        RELEASE_BY_CONSEQUENCE: score["readings"][RELEASE_BY_CONSEQUENCE]["principle_2"],
    }


# ------------------------------------------------------------------------------- command line
def main(argv: Sequence[str] | None = None) -> int:
    """Read one archived evidence of schema 2 again. No simulator is started; nothing is written beside the evidence."""
    from friday_agent import contact_evidence_v2
    from friday_agent import disturbance as earlier

    parser = argparse.ArgumentParser(prog="python -m friday_agent.handling_contact_v12", description=__doc__.splitlines()[0])
    parser.add_argument("evidence", type=Path, help="an archived contact evidence of schema 2 (contact_evidence.v2.npz)")
    parser.add_argument("--reference", type=Path, required=True, help="the registered handling reference of version 4")
    parser.add_argument("--orientations", type=Path, help="a JSON list of the orientations the task states publicly")
    parser.add_argument("--rules", default=",".join(RULES), help="the rules applied, comma-separated; an empty text for none (version 11's answers)")
    parser.add_argument("--out", type=Path, help="write the evaluation to this file, which is not in the folder of the evidence")
    options = parser.parse_args(argv)
    if options.out is not None and options.out.resolve().parent == options.evidence.resolve().parent:
        parser.error("the candidate writes nothing beside a record: --out names a file in another folder")
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    score = score_handling_v12(
        contact_evidence_v2.load(options.evidence), reference, rules=tuple(rule for rule in options.rules.split(",") if rule),
        orientations=None if options.orientations is None else json.loads(options.orientations.read_text(encoding="utf-8")),
    )
    if options.out is not None:
        earlier._private_json(options.out, score)
    json.dump(summary(score), sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
