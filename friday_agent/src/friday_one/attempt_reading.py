"""How one executed step is read, and what counts once (Friday 1.0.1): pure functions over the rows a run's record holds.

An *attempt* is one opened step of a planner. :func:`attempts` lays out what the record says of each, in the record's own
words; :func:`read` says what an attempt is a reading of; :func:`effects` what became of each effect it predicted;
:func:`units` which attempts are one test and one situation. Nothing is evaluated again: every status, verdict and
judgement is the one the run recorded.

**The reading** (:func:`read`): ``{"reading", "why", "stage", "outcome"}``.

* ``not_judged``: the episode ended in the step. ``set_aside`` with ``why``: ``replaced`` (the Host had disabled what the
  step runs, by the Host's record and never by a text), ``interfered`` (the Host changed the scene during the step) or
  ``service`` (a call of the step to one of the Host's services was left without an answer, wherever in the step it was and
  however the step came out). Without an answer is a call that raised, or a check of a kind of :data:`NO_ANSWER`; a refusal
  is an answer, and a request the program itself malformed sets no step aside;
* ``raised``: the planner itself recorded that the call of ``execute`` raised (:data:`RAISED`). It says nothing of a
  condition; it is a way of not bringing an effect;
* ``counted``: every other one.

``stage`` and ``outcome`` of a counted or raised attempt. A step the planner took to its checks (``done``, or a
cancellation the declaration sends to them) is ``carried_out`` with the planner's judgement: ``as_predicted``,
``without_effect``, ``deviated`` or ``unread``. Where the only deviation is that the author's deviation check itself raised, the
check is broken and not the act: the step is read as the planner would have judged it without that check, ``unread`` where nothing
else says that it failed. Any other step ``failed``: ``prevented`` where nothing moved, ``stopped`` where
something had, whatever the Host's last row of the step says: that row shows how the last motion *sent* ended, and cannot show that
the rest was never sent. It is recorded beside the stage (``acts.last``). An attempt *fails* when its outcome is one of
:data:`FAILED` and *succeeds* when it went as predicted.

**The effects** (:func:`effects`) of a counted or raised attempt: ``vacuous`` when every fact of the effect had its
predicted value in the observation before the step, by the planner's own comparison within the effect's tolerance; else
``failed_though_confirmed`` where the attempt fails while every fact of its effects was confirmed, by whatever test (``why``
says which: the body's word, the completion check, a reported deviation): it is counted against the effect, because the count must not
depend on where an author put the test, and the confirmed facts stay as they are recorded; else ``brought`` or
``not_brought`` with ``why``, else ``unread``.

**The units** (:func:`units`). The *place* of an attempt is all that fixes what the same code would be asked to do:
the registered start, whether the Host had changed the scene, every earlier step of the run that moved (its own identity,
skill, key, text and judgement), the skill, the key and a digest of the binding's whole text. A **test** is an identity at
a place: a run repeated with the same code is one test. A **situation** is the test of the first of a row of failures of one
skill at one set of roles: trying again is no second failure. Successes are counted by test, failures by situation. A
scene is a registered start, and the digest of the simulator's state is recorded beside it and merges nothing.
:func:`marked` holds what is not assumed: attempts of one test that came out otherwise, among the runs a count reads, are
``mixed``, and each is then a unit of its own. Where only the digest of the state differs the test has ``two_states``: a
mark for the Host alone, which changes no count.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.evidence import MOTION_EVENTS
from friday_agent.isolation import planner as _planner

from friday_one import forms

READINGS = COUNTED, RAISED_, SET_ASIDE, NOT_JUDGED = "counted", "raised", "set_aside", "not_judged"
ASIDE = REPLACED, INTERFERED, SERVICE = "replaced", "interfered", "service"
STAGES = PREVENTED, STOPPED, CARRIED_OUT = "prevented", "stopped", "carried_out"
OUTCOMES = AS_PREDICTED, WITHOUT_EFFECT, DEVIATED, UNREAD, FAILED_ = "as_predicted", "without_effect", "deviated", "unread", "failed"
FAILED = (FAILED_, WITHOUT_EFFECT, DEVIATED)  # the outcomes of an attempt that fails
OF_JUDGEMENT = {"as_predicted": AS_PREDICTED, "failed": WITHOUT_EFFECT, "deviated": DEVIATED, "unconfirmed": UNREAD}
VACUOUS, BROUGHT, NOT_BROUGHT, THOUGH_CONFIRMED = "vacuous", "brought", "not_brought", "failed_though_confirmed"
AGAINST = (NOT_BROUGHT, THOUGH_CONFIRMED)  # the readings of an effect that count against it
# Who told the failure of an attempt whose every effect the record confirms. The last: a fact that was predicted to be unknown
# afterwards and was seen; the record names no effect for it.
TOLD_BY = BY_BODY, BY_COMPLETION, BY_DEVIATION, BY_NO_EFFECT = "the_body_returned_failed", "the_completion_check_failed", "the_deviation_check_deviated", "a_fact_of_no_effect"
RUN_READINGS = MET, MISSED_FAILED, MISSED_ASIDE, MISSED_NOT_READ, MISSED_AS_PREDICTED, MISSED_NO_STEP = (
    "met", "missed, a step failed", "missed, no counted step failed, a step set aside", "missed, a step not read", "missed, every step as predicted", "missed, no step")

RAISED = "`execute` raised "  # the planner's own words where the call of a skill's body raised (``Planner.execute``)
CHECK_RAISED = "the deviation check raised"  # and where the call of its deviation check did
OWN_ERROR = re.compile(r"\braised\b|\b\w*(?:Error|Exception)\b|\b(?:KeyboardInterrupt|StopIteration|SystemExit)\b")  # a call raised, or an exception is named: a mark for a separate count; no reading rests on it
NO_ANSWER = ("service_error", "timeout", "unavailable")  # a check no answer came for because a service failed (:func:`friday_agent.motion.verdict`)
CALL = "provider_call"
NOT_TOLD = "not_told"
ENDING = ("execution", "completion", "deviations", "judgement", "episode_over")


def digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


# ------------------------------------------------------------------------------------------------ the record
@dataclasses.dataclass(frozen=True)
class Trace:
    """What is read of a run's public record: the planner's rows and the Host's rows of what was checked, moved and asked, each with its line."""

    planner: tuple[Mapping[str, Any], ...]
    acts: tuple[Mapping[str, Any], ...]  # ``{"line", "step_index", "event", "word", "kind"}``; of the calls of services only those that raised
    charged: int | None = None  # the control steps the record charges at its reset
    ending: Mapping[str, Any] | None = None  # how the program and the episode ended
    sha256: str | None = None


_WANTED = tuple(f'"{name}"'.encode() for name in (forms.PLANNER_EVENT, *MOTION_EVENTS, CALL, "steps_charged_at_reset", "program_end", "episode_end"))


def trace_of(rows: Iterable[Any], *, sha256: str | None = None) -> Trace:
    """The :class:`Trace` of the rows of a public record, given as they are or as ``(line, row)``."""
    planner, acts, charged, ending = [], [], None, {}
    for number, item in enumerate(rows, 1):
        line, row = item if isinstance(item, tuple) else (number, item)
        if not isinstance(row, Mapping):
            continue
        event, at = row.get("event"), {"line": line, "step_index": row.get("step_index")}
        if charged is None and type(row.get("steps_charged_at_reset")) is int:
            charged = row["steps_charged_at_reset"]
        if event == forms.PLANNER_EVENT and isinstance(row.get("planner"), Mapping):
            planner.append({**at, **row["planner"]})
        elif event in MOTION_EVENTS:
            acts.append({**at, "event": event, "word": row.get("outcome") if "outcome" in row else row.get("status"), "kind": row.get("kind")})
        elif event == CALL and row.get("raised"):
            acts.append({**at, "event": CALL, "word": "raised", "kind": f"{row.get('provider')}.{row.get('method')}"})
        elif event == "program_end":
            ending["program"] = row.get("ending")
        elif event == "episode_end":
            ending["episode"] = row.get("termination_reason")
    return Trace(planner=tuple(planner), acts=tuple(acts), charged=charged, ending=ending, sha256=sha256)


def read_record(record: Path | str) -> Trace:
    """The :class:`Trace` of the run whose public record lies in ``record``; ``OSError`` and ``ValueError`` as reading it gives them."""
    whole, rows = hashlib.sha256(), []
    with open(Path(record) / "record.jsonl", "rb") as stream:
        for number, line in enumerate(stream, 1):
            whole.update(line)
            if any(name in line for name in _WANTED):
                rows.append((number, json.loads(line)))
    return trace_of(rows, sha256=whole.hexdigest())


def unanswered(act: Mapping[str, Any]) -> bool:
    """Whether a service left a call without an answer: a check it did not answer, or a call of it that raised."""
    return act["event"] == CALL or (act["word"] == "unknown" and act["kind"] in NO_ANSWER)


# ------------------------------------------------------------------------------------------------ the attempts of a run
def considered(search: Mapping[str, Any] | None) -> dict[Any, Mapping[str, Any]]:
    """The candidates a ``search`` row lists, over its passes, by their ids."""
    return {item.get("id"): item for told in _mapping(search).get("passes") or () for item in _mapping(told).get("considered") or () if isinstance(item, Mapping)}


def chosen_steps(search: Mapping[str, Any] | None) -> list[Mapping[str, Any]]:
    return [step for step in _mapping(_mapping(search).get("chosen")).get("steps") or () if isinstance(step, Mapping)]


def predicted_by(earlier: Sequence[Mapping[str, Any]], fact: Any) -> dict[str, Any] | None:
    """The last of the steps executed before whose effect had predicted ``fact``: ``{"step", "skill", "key", "effect", "verdict"}``."""
    for attempt in reversed(earlier):
        for name, told in attempt["effects"].items():
            for item in told["facts"]:
                if item["fact"] == fact:
                    return {"step": attempt["step"], "skill": attempt["skill"], "key": attempt["key"], "effect": name, "verdict": item["verdict"]}
    return None


def _conditions(told: Mapping[str, Any] | None, declared: Sequence[Mapping[str, Any]], plan: Sequence[Mapping[str, Any]], ran: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The declared conditions with the status a search gave them for one candidate (``not_told`` where it does not list it),
    each with the facts it read; a fact read as predicted names the step of the sequence and the effect that predicted it."""
    listed = {str(item.get("name")): item for item in _mapping(told).get("conditions") or () if isinstance(item, Mapping)}
    place = {step.get("id"): number for number, step in enumerate(plan)}

    def by(read: Mapping[str, Any]) -> dict[str, Any]:
        number = place.get(read["by"])
        done = ran[number] if number is not None and number < len(ran) else None
        effect = None if done is None else next((name for name, one in done["effects"].items() if any(item["fact"] == read.get("fact") for item in one["facts"])), None)
        of = {} if number is None else plan[number]
        return {"id": read["by"], "skill": of.get("skill"), "key": of.get("key"), "step": None if done is None else done["step"], "effect": effect}

    known = {str(item.get("name")) for item in declared}
    found = []
    for item in [*declared, *(item for name, item in listed.items() if name not in known)]:
        one = listed.get(str(item.get("name")))
        found.append({"name": str(item.get("name")), "kind": item.get("kind"), "declared_kind": item.get("declared_kind"), "basis": item.get("basis"),
                      "status": NOT_TOLD if one is None else str(one.get("status")),
                      "reads": [{"fact": read.get("fact"), "source": read.get("source"), **({"by": by(read)} if read.get("by") is not None else {})}
                                for read in _mapping(one).get("reads") or () if isinstance(read, Mapping)]})
    return found


def _effects(step: Mapping[str, Any], facts: Mapping[str, Any]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """The facts of each effect of a judged step with what was observed before and after, and those the record names no effect
    for (a fact that was predicted to be unknown afterwards)."""
    found: dict[str, dict[str, Any]] = {}
    unnamed = []
    for item in step.get("effects") or ():
        if not isinstance(item, Mapping):
            continue
        fact = item.get("fact")
        told = {"fact": fact, "predicted": item.get("predicted"), "before": facts.get(fact), "before_known": fact in facts, "after": item.get("observed"),
                "tolerance": item.get("tolerance"), "verdict": item.get("verdict")}
        if isinstance(item.get("effect"), str):
            found.setdefault(item["effect"], {"facts": []})["facts"].append(told)
        else:
            unnamed.append(told)
    for told in found.values():
        told["vacuous"] = all(item["predicted"] is not None and _planner._agrees(item["predicted"], item["before"], item["tolerance"] or 0.0) for item in told["facts"])
    return found, unnamed


def attempts(trace: Trace, *, change: Mapping[str, Any] | None = None, replaced: Iterable[Any] = ()) -> list[dict[str, Any]]:
    """Every opened step of a run in order, with what the record says of it (see the module).

    ``change``: the Host's change of the scene (:func:`friday_one.forms.host_change`). ``replaced``: the indices of the steps
    that ran something the Host had disabled, by the Host's record. Each attempt:

    ``step``, ``skill``, ``key``, ``binding`` (:func:`friday_one.forms.binding_of`), ``text_sha256`` (of the whole binding);
    ``attempt`` (the how-manieth of its skill), ``control_step`` at its opening and ``control_steps`` until it was judged;
    ``lines`` of the record; ``observed``: the observation the planner last read before it, its facts by name with their
    values; ``conditions``: every declared one with the status and the reads of the search it was opened from; ``held``
    (whether all hold; None where one is not told); ``only_one_failing`` (the name of the only one that does not hold);
    ``sequence``: the search that put the step into the sequence it was executed of, its place there and its conditions as
    read then (None for the first step of a sequence: it is the same reading); ``links``: for each fact a condition of it read, the
    last step executed before whose effect had predicted it, with that effect's verdict; ``ending`` (:data:`ENDING`; None:
    the episode ended in the step); ``effects`` and ``facts_of_no_effect``; ``acts``: how many checks and motions, the last
    of them, the calls left ``unanswered`` and whether the last was one; ``replaced``, ``interfered`` and
    ``changed_before``; the marks ``planner_raised`` and ``own_error_words``; ``reading`` (:func:`read`)."""
    rows, disabled = trace.planner, set(replaced)
    steps = [row for row in rows if row.get("kind") == "step"]
    ended = {row.get("index"): row for row in steps}
    after = None if change is None else change.get("after_step")
    declared = {str(skill.get("name")): [item for item in skill.get("conditions") or () if isinstance(item, Mapping)]
                for row in rows if row.get("kind") == "start" for skill in row.get("skills") or () if isinstance(skill, Mapping)}
    found: list[dict[str, Any]] = []
    number: dict[str, int] = {}
    observed = search = None
    plan: dict[str, Any] = {"search": None, "steps": [], "ran": []}
    revised = False
    for row in rows:
        kind = row.get("kind")
        if kind == "observation":
            observed = row
        elif kind == "search":
            search = row
        elif kind == "revision":
            revised = True
        if kind != "step_start":
            continue
        chosen, skill, step = chosen_steps(search), str(row.get("skill")), ended.get(row.get("index"))
        names = [item.get("skill") for item in chosen]
        if revised or not plan["ran"] or not names or names != [item.get("skill") for item in plan["steps"][len(plan["ran"]):]]:
            plan = {"search": search, "steps": chosen, "ran": []}  # else what is left of the sequence was searched for again: the planner's own rule (its names, and no revision)
        revised = False
        at = len(plan["ran"])
        facts = {name: item.get("value") if isinstance(item, Mapping) else item for name, item in _mapping(_mapping(observed).get("facts")).items()}
        listed = next((considered(search).get(item.get("id")) for item in chosen if (item.get("skill"), item.get("key")) == (row.get("skill"), row.get("key"))), None)
        conditions = _conditions(listed, declared.get(skill) or (), chosen, ())
        sequence = None
        if at > 0:
            planned = plan["steps"][at]
            sequence = {"search": plan["search"].get("index"), "line": plan["search"].get("line"), "place": at, "key": planned.get("key"),
                        "conditions": _conditions(considered(plan["search"]).get(planned.get("id")), declared.get(skill) or (), plan["steps"], plan["ran"])}
        began, judged = row.get("step_index"), _mapping(step).get("step_index")
        moved = judged - began if type(began) is int and type(judged) is int else None
        effects_of, unnamed = _effects(step or {}, facts)
        acts = [act for act in trace.acts if row["line"] < act["line"] < step["line"]] if step is not None else []
        execution = _mapping(_mapping(step).get("execution"))
        words = str(execution.get("evidence") or "")
        raised = execution.get("status") == "failed" and words.startswith(RAISED)
        failing = [item["name"] for item in conditions if item["status"] != "holds"]
        untold = any(item["status"] == NOT_TOLD for item in conditions) or (listed is None and skill not in declared)
        read_facts = dict.fromkeys(read["fact"] for told in (conditions, _mapping(sequence).get("conditions") or ()) for item in told for read in item["reads"])
        one = {
            "step": row.get("index"), "skill": skill, "key": row.get("key"), "binding": forms.binding_of(row.get("binding")), "text_sha256": digest(row.get("binding")),
            "attempt": number.get(skill, 0), "control_step": began, "control_steps": moved,
            "lines": {"observation": _mapping(observed).get("line"), "search": _mapping(search).get("line"), "step_start": row["line"], "step": _mapping(step).get("line")},
            "observed": None if observed is None else {"index": observed.get("index"), "facts": facts, "unknown": list(observed.get("unknown") or ()), "error": observed.get("error")},
            "conditions": conditions, "held": None if untold else not failing, "only_one_failing": failing[0] if len(failing) == 1 and not untold else None,
            "sequence": sequence, "links": {str(fact): told for fact in read_facts if (told := predicted_by(found, fact)) is not None},
            "ending": None if step is None else {key: step.get(key) for key in ENDING},
            "effects": effects_of, "facts_of_no_effect": unnamed,
            "acts": {"checks_and_motions": sum(act["event"] != CALL for act in acts),
                     "last": next(({key: act[key] for key in ("event", "word", "kind", "line")} for act in reversed(acts) if act["event"] != CALL), None),
                     "unanswered": [{key: act[key] for key in ("event", "kind", "line")} for act in acts if unanswered(act)], "last_unanswered": bool(acts) and unanswered(acts[-1])},
            "replaced": row.get("index") in disabled, "interfered": False, "changed_before": type(after) is int and type(began) is int and began >= after,
            "planner_raised": raised, "own_error_words": execution.get("status") == "failed" and moved == 0 and not raised and OWN_ERROR.search(words) is not None,
        }
        number[skill] = one["attempt"] + 1
        found.append(one)
        plan["ran"].append(one)
    opened = {one["step"]: one["control_step"] for one in found}
    cut = None if change is None else forms.interrupted_step([{**row, "began_at": opened.get(row.get("index"))} for row in steps], after)
    for one in found:
        one["interfered"] = cut is not None and one["step"] == cut and one["ending"] is not None
        one["reading"] = read(one)
        for name, told in effects(one).items():
            one["effects"][name].update(told)
    return found


# ------------------------------------------------------------------------------------------------ READ
def to_the_checks(execution: Mapping[str, Any]) -> bool:
    """Whether the planner judged a step by its checks: its body returned ``done``, or a cancellation the declaration sends to them."""
    return execution.get("status") == "done" or (execution.get("status") == "cancelled" and execution.get("after_cancel") == "check")


def _outcome(attempt: Mapping[str, Any]) -> str:
    """The outcome of a step that was judged by its checks."""
    ending = attempt["ending"]
    if ending["judgement"] == "deviated" and ending["deviations"] and all(_mapping(item).get("what") == CHECK_RAISED for item in ending["deviations"]):
        failed = any(item["verdict"] == "contradicted" for told in attempt["effects"].values() for item in told["facts"]) or any(item["verdict"] == "contradicted" for item in attempt["facts_of_no_effect"])
        return WITHOUT_EFFECT if failed or _mapping(ending["completion"]).get("status") == "fails" else UNREAD
    return OF_JUDGEMENT.get(str(ending["judgement"]), UNREAD)


def read(attempt: Mapping[str, Any]) -> dict[str, Any]:
    """What one attempt is a reading of (see the module)."""
    def told(reading: str, why: str | None = None, stage: str | None = None, outcome: str | None = None) -> dict[str, Any]:
        return {"reading": reading, "why": why, "stage": stage, "outcome": outcome}

    if attempt["ending"] is None:
        return told(NOT_JUDGED)
    for why, holds in ((REPLACED, attempt["replaced"]), (INTERFERED, attempt["interfered"]), (SERVICE, attempt["acts"]["unanswered"])):
        if holds:
            return told(SET_ASIDE, why)
    if to_the_checks(_mapping(attempt["ending"]["execution"])):
        stage, outcome = CARRIED_OUT, _outcome(attempt)
    else:
        stage, outcome = STOPPED if attempt["control_steps"] else PREVENTED, FAILED_
    return told(RAISED_ if attempt["planner_raised"] else COUNTED, None, stage, outcome)


def fails(reading: Mapping[str, Any]) -> bool:
    return reading["outcome"] in FAILED


def succeeds(reading: Mapping[str, Any]) -> bool:
    return reading["reading"] == COUNTED and reading["outcome"] == AS_PREDICTED


def told_by(attempt: Mapping[str, Any]) -> str | None:
    """Who told the failure of an attempt that fails while every fact of its effects was confirmed (:data:`TOLD_BY`, or
    ``raised``); None for every other attempt."""
    reading, verdicts = attempt["reading"], [item["verdict"] for told in attempt["effects"].values() for item in told["facts"]]
    if not fails(reading) or not verdicts or set(verdicts) != {"confirmed"}:
        return None
    ending = attempt["ending"]
    if reading["reading"] == RAISED_:
        return RAISED_
    if not to_the_checks(_mapping(ending["execution"])):
        return BY_BODY
    if reading["outcome"] == DEVIATED:
        return BY_DEVIATION
    return BY_COMPLETION if _mapping(ending["completion"]).get("status") == "fails" else BY_NO_EFFECT


def effects(attempt: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """For each effect of an attempt ``{"reading": vacuous | brought | not_brought | failed_though_confirmed | unread | None,
    "why"}``; None for an attempt that is neither counted nor raised."""
    reading, by = attempt["reading"], told_by(attempt)

    def one(told: Mapping[str, Any]) -> tuple[str | None, str | None]:
        verdicts = [item["verdict"] for item in told["facts"]]
        if reading["stage"] is None:
            return None, None
        if told["vacuous"]:
            return VACUOUS, None
        if by is not None:
            return THOUGH_CONFIRMED, by
        if reading["reading"] == RAISED_ or reading["stage"] != CARRIED_OUT:
            return NOT_BROUGHT, RAISED_ if reading["reading"] == RAISED_ else reading["stage"]
        if "contradicted" in verdicts:
            return NOT_BROUGHT, "contradicted"
        return (BROUGHT if set(verdicts) == {"confirmed"} else UNREAD), None

    return {name: dict(zip(("reading", "why"), one(told), strict=True)) for name, told in attempt["effects"].items()}


def run_reading(found: Sequence[Mapping[str, Any]], met: Any) -> dict[str, Any] | None:
    """What a run with a registered verdict says of its program as a whole: ``{"word" (:data:`RUN_READINGS`), "steps" (the
    steps the word speaks of), "raised" (those of them the planner recorded as raised)}``; None without a verdict (``met``
    neither True nor False)."""
    if type(met) is not bool:
        return None

    def of(holds: Callable[[Mapping[str, Any]], bool]) -> list[Any]:
        return [attempt["step"] for attempt in found if holds(attempt["reading"])]

    def told(word: str, steps: list[Any]) -> dict[str, Any]:
        return {"word": word, "steps": steps, "raised": [step for step in of(lambda reading: reading["reading"] == RAISED_) if step in steps]}

    if met:
        return told(MET, [])
    for word, steps in ((MISSED_FAILED, of(fails)), (MISSED_ASIDE, of(lambda reading: reading["reading"] == SET_ASIDE)),
                        (MISSED_NOT_READ, of(lambda reading: not succeeds(reading)))):
        if steps:
            return told(word, steps)
    return told(MISSED_AS_PREDICTED if found else MISSED_NO_STEP, [attempt["step"] for attempt in found])


# ------------------------------------------------------------------------------------------------ UNITS
def units(found: Sequence[Mapping[str, Any]], start: Any, identity_of: Callable[[str], Any], *, change: Any = True) -> list[dict[str, Any]]:
    """The place of each attempt of a run and the first attempt of its row of failures, in the order of ``found``.

    ``start``: the registered start, which is task, seed and registered scene together (or, for the Host's own reading, the
    digest of the state there, which does not say what the Host is to change: ``change`` then stands for it in the place, once
    it has come); ``identity_of`` gives the identity of a step of a skill. ``{"place", "first" (the index in
    ``found``), "changed", "has_situation"}``: a test is ``[identity, place]``, a situation the test of ``first``. An attempt set
    aside or not judged has no situation."""
    told: list[dict[str, Any]] = []
    prefix: list[list[Any]] = []
    changed, streak = False, None
    for number, attempt in enumerate(found):
        reading, skill = attempt["reading"], attempt["skill"]
        changed = changed or bool(attempt["changed_before"])  # the change came in an earlier step, or while none was open
        roles = (skill, digest(_mapping(attempt["binding"]).get("roles")))
        one = {"place": digest([start, change if changed else False, prefix, skill, attempt["key"], attempt["text_sha256"]]), "first": number, "changed": changed,
               "has_situation": reading["reading"] in (COUNTED, RAISED_)}
        if one["has_situation"] and fails(reading):
            if streak is not None and streak[0] == roles:
                one["first"] = streak[1]
            else:
                streak = (roles, number)
        if succeeds(reading) or attempt["interfered"]:
            streak = None
        if attempt["control_steps"]:
            prefix = [*prefix, [identity_of(skill), skill, attempt["key"], attempt["text_sha256"], _mapping(attempt["ending"]).get("judgement")]]
        told.append(one)
    return told


def marked(rows: Iterable[Mapping[str, Any]]) -> dict[Any, dict[str, Any]]:
    """The test and the situation of the attempts one count reads, by ``id``: ``{"test", "situation", "mixed", "two_states"}``.

    A row: ``{"id", "identity", "place", "first" (the id of the first of its row of failures, else its own), "has_situation",
    "outcome"[, "state"]}``. ``identity``: of the step, or of the claim that is counted. ``mixed``: the attempts of the test, among
    these rows, differ in outcome; each is then its own unit. ``two_states``: they differ only in ``state``, the Host's digest at
    their opening. No unit depends on it: a number a planner or a role can read is never computed from a digest only the Host holds."""
    rows = list(rows)
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for row in rows:
        groups.setdefault(digest([row["identity"], row["place"]]), []).append(row)
    told: dict[Any, dict[str, Any]] = {}
    for key, group in groups.items():
        outcomes, states = ({row.get(name) for row in group if row["has_situation"] and row.get(name) is not None} for name in ("outcome", "state"))
        for row in group:
            told[row["id"]] = {"test": digest([key, row["id"]]) if len(outcomes) > 1 else key, "situation": None, "mixed": len(outcomes) > 1, "two_states": len(outcomes) <= 1 < len(states)}
    for row in rows:
        if row["has_situation"]:
            told[row["id"]]["situation"] = told.get(row["first"], told[row["id"]])["test"]
    return told


# ------------------------------------------------------------------------------------------------ what an attempt says of a claim
def says(attempt: Mapping[str, Any], *, met: Any) -> list[tuple[str, str, bool]]:
    """What a planner is handed of one attempt under ``evidence.attribution: staged``: ``(kind, name, for it)`` for each claim it bears on.

    An effect: for it where the attempt brought it, against it where not (a raised attempt, and one that failed though every
    fact was confirmed, included). A condition: for it
    where a counted attempt failed while the condition failed, against it where one went as predicted while it failed, in a run
    whose registered verdict was met (``met`` is True); a raised attempt says nothing of a condition. Where a condition held, was unknown or was not told, nothing. The
    step itself: for it as predicted, against it where a counted or raised attempt fails."""
    reading = attempt["reading"]
    told = [("effect", name, one["reading"] == BROUGHT) for name, one in attempt["effects"].items() if one["reading"] in (BROUGHT, *AGAINST)]
    if reading["reading"] == COUNTED:
        for condition in attempt["conditions"]:
            if condition["status"] == "fails" and (fails(reading) or (succeeds(reading) and met is True)):
                told.append(("condition", condition["name"], fails(reading)))
    if fails(reading) or succeeds(reading):
        told.append(("step", AS_PREDICTED, succeeds(reading)))
    return told
