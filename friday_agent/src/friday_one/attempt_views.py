"""What the recorded attempts show, as counted quantities, and the census of each search (Friday 1.0.1): pure functions, host-only.

They read the documents :mod:`friday_one.attempt_store` keeps, one of a run, and nothing else; **no role, no planner and no rule
reads them** (a test holds that). A view is a count of units (:func:`friday_one.attempt_reading.units`), never of steps.

**The views** (:data:`VIEWS`), each over the counted attempts of a set of runs:

* ``sufficiency`` of a step: those at whose decision every declared condition held;
* ``chosen_against`` a condition: those at whose decision its status was ``fails``, and apart ``unknown``; and of each the
  attempts at which it was the only declared condition not to hold (``only_one_failing``);
* ``effect_given_the_act`` of an effect: those that were carried out and in which the effect was not there before;
* ``reach`` of an effect: counted and raised attempts in which the effect was not there before, however far they came.

What is counted: ``tests`` that were as predicted (or brought the effect), each as the attempts that are it; ``situations`` that
failed, by the stage of their first attempt in the view; ``failed_though_confirmed`` and ``unread`` apart. A test of
``chosen_against`` that went as predicted stands with the reading of its runs: in a run that missed its verdict it is ``as
predicted, run not met`` and no success against the condition. **Nothing takes a unit out of a view**: which conditions a
later program declares changes no number of an attempt already made.

**Two keys.** ``by_identity``: the identity of the step or the claim in the program that ran. ``by_start``: the skill, its roles and the
registered start, over all identities, each with its units, in the order of their first run. There an identity of a condition,
or of a step for ``sufficiency``, names those it shares a reader with (``same_reader``: the code of the check and of
``observe`` are the same) and those that agree in the name alone (``by_name``), which are never a weight.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from friday_one import attempt_reading as reading

VIEWS = {"sufficiency": "step", "chosen_against": "condition", "effect_given_the_act": "effect", "reach": "effect"}  # and what each is a view of
READ_BY = ("sufficiency", "chosen_against")  # the views in which a status of a condition decides what is counted
WON = ONLY_ONE, BY_ESTIMATE, BY_COST, NEUTRAL, OTHERWISE = "only one", "by estimate", "in the tie by cost", "in the order of the keys", "otherwise"
NO_VERDICT = "no_verdict"  # of a class of run that is given none


# ------------------------------------------------------------------------------------------------ the census of a search
def _candidates(search: Mapping[str, Any]) -> dict[tuple[Any, ...], dict[str, Any]]:
    """The candidates a search lists, each once over its passes: by the steps it comes after, the skill and the key."""
    found: dict[tuple[Any, ...], dict[str, Any]] = {}
    for told in search.get("passes") or ():
        names: dict[Any, tuple[Any, Any]] = {}
        for item in told.get("considered") or ():
            if not isinstance(item, Mapping) or "generator_error" in item:
                continue
            names[item.get("id")] = (item.get("skill"), item.get("key"))
            after = tuple(names.get(step, (None, step)) for step in item.get("after") or ())
            conditions = [one for one in item.get("conditions") or () if isinstance(one, Mapping)]
            excluding = [str(one.get("name")) for one in conditions if one.get("kind") == "required" and one.get("status") == "fails"]
            if item.get("excluded_by") is not None and str(item["excluded_by"]) not in excluding:
                excluding.insert(0, str(item["excluded_by"]))
            found[(after, item.get("skill"), item.get("key"))] = {
                "after": [list(step) for step in after], "skill": item.get("skill"), "key": item.get("key"), "statuses": {str(one.get("name")): str(one.get("status")) for one in conditions},
                "excluded_by": excluding, "reads": sorted({str(read.get("fact")) for one in conditions if str(one.get("name")) in excluding for read in one.get("reads") or () if isinstance(read, Mapping)})}
    return found


def _sequence(steps: Iterable[Mapping[str, Any]]) -> tuple[tuple[Any, Any], ...]:
    return tuple((step.get("skill"), step.get("key")) for step in steps)


def _won(search: Mapping[str, Any], margin: float, failed: set[tuple[tuple[Any, Any], ...]]) -> dict[str, Any]:
    """The complete sequences within the tie margin of the best, and how the chosen one won: by the planner's own rule (``Planner._choose``)
    on what the row tells, of the last pass that has a complete sequence. A sequence that failed in the episode since the scene last
    changed is chosen only when every one did. ``agrees``: the planner's own words name as many within the margin."""
    chosen = search.get("chosen")
    passes = [told.get("complete") or [] for told in search.get("passes") or ()]
    complete = next((plans for plans in reversed(passes) if plans), [])
    fresh = [plan for plan in complete if _sequence(plan.get("steps") or ()) not in failed] or complete
    if not isinstance(chosen, Mapping) or not fresh:
        return {"won": None, "within_margin": [], "complete": len(complete), "agrees": None}
    best = max(plan.get("estimate") or 0.0 for plan in fresh)
    near = [plan for plan in fresh if (plan.get("estimate") or 0.0) >= best - margin]
    first = min(near, key=lambda plan: (plan.get("cost_steps") or 0.0, len(plan.get("steps") or ())))
    told = re.search(r"(\d+) sequences within", str(search.get("why") or ""))
    if search.get("ordering") == "neutral":
        won = NEUTRAL
    elif _sequence(first["steps"]) != _sequence(chosen.get("steps") or ()):
        won = OTHERWISE
    else:
        won = ONLY_ONE if len(fresh) == 1 else BY_ESTIMATE if len(near) == 1 else BY_COST
    return {"won": won, "within_margin": [{"steps": [list(step) for step in _sequence(plan.get("steps") or ())], "estimate": plan.get("estimate"), "cost_steps": plan.get("cost_steps")} for plan in near],
            "complete": len(complete), "agrees": None if won == NEUTRAL else (int(told[1]) if told else 1) == len(near)}


def census(trace: reading.Trace, found: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What each search of a run looked at and chose, and what kept it from a sequence; ``found``: the run's attempts.

    ``{"search", "line", "step" (the step it was opened for; None: none was), "candidates": [{"after", "skill", "key", "statuses",
    "excluded_by" (every condition that excludes it), "links" (for a fact an excluding condition read: the last step executed before whose
    effect had predicted it, :func:`friday_one.attempt_reading.predicted_by`; a candidate for the next step only)}], "listed_in_full",
    "found", "chosen", "estimate", "within_margin", "won" (:data:`WON`), "why" (the planner's words), "agrees", "widened", "blocked"}``.
    ``blocked``: no sequence and a candidate excluded, with the conditions that exclude."""
    margin = next((bounds.get("tie_margin") for row in trace.planner if row.get("kind") == "start" and isinstance(bounds := row.get("bounds"), Mapping)), None)
    opened = {attempt["lines"]["search"]: attempt["step"] for attempt in found}
    told, failed, last = [], set(), ()
    for row in trace.planner:
        if row.get("kind") == "step":
            if row.get("judgement") in ("failed", "deviated"):
                failed.add(last)
            else:
                failed = set()
        if row.get("kind") != "search":
            continue
        earlier = [attempt for attempt in found if attempt["lines"]["step"] is not None and attempt["lines"]["step"] < row["line"]]
        candidates = []
        for item in _candidates(row).values():
            facts = item.pop("reads")
            links = {fact: link for fact in facts if (link := reading.predicted_by(earlier, fact)) is not None} if item["excluded_by"] and not item["after"] else {}
            candidates.append({**item, "links": links})
        chosen = reading.chosen_steps(row)
        last = _sequence(chosen)
        excluding = sorted({name for item in candidates for name in item["excluded_by"]})
        won = _won(row, margin if isinstance(margin, int | float) else 0.0, failed)
        told.append({"search": row.get("index"), "line": row["line"], "step": opened.get(row["line"]), "candidates": candidates,
                     "listed_in_full": not any(one.get("considered_omitted") for one in row.get("passes") or ()), "found": bool(chosen), "chosen": [list(step) for step in last],
                     "estimate": reading._mapping(row.get("chosen")).get("estimate"), "within_margin": won["within_margin"], "won": won["won"], "complete": won["complete"], "why": row.get("why"),
                     "agrees": won["agrees"], "widened": len(row.get("passes") or ()) > 1, "blocked": excluding if not chosen and excluding else None})
    return told


def of_conditions(searches: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    """Per condition (``<skill>/<name>``) of one run: over the candidates its searches list, how often it was evaluated, held, failed,
    was unknown, excluded a candidate and excluded one alone."""
    found: dict[str, dict[str, int]] = {}
    for search in searches:
        for item in search["candidates"]:
            for name, status in item["statuses"].items():
                one = found.setdefault(f"{item['skill']}/{name}", dict.fromkeys(("evaluated", "held", "failed", "unknown", "excluded", "excluded_alone"), 0))
                one["evaluated"] += 1
                one[{"holds": "held", "fails": "failed"}.get(status, "unknown")] += 1
                one["excluded"] += name in item["excluded_by"]
                one["excluded_alone"] += item["excluded_by"] == [name]
    return found


# ------------------------------------------------------------------------------------------------ the views
def _identity(run: Mapping[str, Any], attempt: Mapping[str, Any], kind: str, name: str) -> tuple[str, str | None]:
    """The identity of the step or a claim of an attempt in the program that ran, and the digest of what reads it. Where the
    program could not be read it has the identity of nothing else on record."""
    code = (run["code"] or {}).get(attempt["skill"])
    told = None if code is None else code["step"] if kind == "step" else code["claims"].get(f"{kind}/{name}")
    if told is None or told["identity"] is None:
        return f"not known: {run['run']} {attempt['skill']}/{kind}/{name}", None
    checks, observe = code["closures"]["checks"], code["closures"]["observe"]
    reads = {"condition": [checks.get(name)], "step": sorted(checks.items())}.get(kind)
    return told["identity"], None if reads is None else reading.digest([observe, reads])


def rows(runs: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One row of every attempt for its step and one for each of its claims, in the order of the runs: what :func:`views` counts."""
    told: list[dict[str, Any]] = []
    for run in runs:
        for attempt in run["attempts"]:
            unit, roles = attempt["unit"], (attempt["binding"] or {}).get("roles")
            for kind, name in (("step", reading.AS_PREDICTED), *(("condition", item["name"]) for item in attempt["conditions"]), *(("effect", name) for name in attempt["effects"])):
                identity, reader = _identity(run, attempt, kind, name)
                told.append({"id": attempt["id"], "kind": kind, "name": name, "skill": attempt["skill"], "identity": identity, "reader": reader, "place": unit["place"],
                             "first": run["attempts"][unit["first"]]["id"], "has_situation": unit["has_situation"], "outcome": attempt["reading"]["outcome"], "state": attempt["state"],
                             "attempt": attempt, "run": run, "at": len(told), "roles": roles, "start": run["start"], "here": reading.digest([kind, attempt["skill"], name, roles, run["start"]]),
                             "status": next((item["status"] for item in attempt["conditions"] if item["name"] == name), None) if kind == "condition" else None,
                             "effect": attempt["effects"][name]["reading"] if kind == "effect" else None})
    return told


def _tally(chosen: Sequence[Mapping[str, Any]], marks: Mapping[Any, Mapping[str, Any]], word_of: Callable[[Mapping[str, Any]], str]) -> dict[str, Any]:
    """The units of rows: ``tests`` that are for it, ``situations`` against it, and those of any other word ``word_of`` gives, apart."""
    tests: dict[str, dict[str, Any]] = {}
    against: dict[str, dict[str, Any]] = {}
    apart: dict[str, dict[str, list[str]]] = {}
    for row in chosen:
        word, mark = word_of(row), marks[row["id"]]
        if word == "tests":
            one = tests.setdefault(mark["test"], {"attempts": [], "runs": {}})
            one["attempts"].append(row["id"])
            one["runs"][row["run"]["run"]] = (row["run"]["reading"] or {}).get("word", NO_VERDICT)
        elif word == "situations":
            against.setdefault(mark["situation"], {"stage": row["attempt"]["reading"]["stage"], "attempts": []})["attempts"].append(row["id"])
        else:
            apart.setdefault(word, {}).setdefault(mark["test" if word == reading.UNREAD else "situation"], []).append(row["id"])
    return {"tests": list(tests.values()), "situations": list(against.values()), **{word: list(units.values()) for word, units in apart.items()}}


def _step(row: Mapping[str, Any]) -> str:
    told = row["attempt"]["reading"]
    return "tests" if reading.succeeds(told) else "situations" if reading.fails(told) else reading.UNREAD


def _effect(row: Mapping[str, Any]) -> str:
    return {reading.BROUGHT: "tests", reading.NOT_BROUGHT: "situations"}.get(row["effect"], row["effect"])


def _against(chosen: Sequence[Mapping[str, Any]], marks: Mapping[Any, Mapping[str, Any]]) -> dict[str, Any]:
    return {status: {**_tally(found, marks, _step), "only_one_failing": _tally([row for row in found if row["attempt"]["only_one_failing"] == row["name"]], marks, _step)}
            for status in ("fails", "unknown") if (found := [row for row in chosen if row["status"] == status])}


def _is(row: Mapping[str, Any], *readings: str) -> bool:
    return row["attempt"]["reading"]["reading"] in readings


# Of each view: which rows of its claim it is over, and how they are counted.
_OVER: dict[str, tuple[Callable[[Mapping[str, Any]], bool], Callable[..., dict[str, Any]]]] = {
    "sufficiency": (lambda row: _is(row, reading.COUNTED) and row["attempt"]["held"] is True, lambda chosen, marks: _tally(chosen, marks, _step)),
    "chosen_against": (lambda row: _is(row, reading.COUNTED) and row["status"] in ("fails", "unknown"), _against),
    "effect_given_the_act": (lambda row: _is(row, reading.COUNTED) and row["attempt"]["reading"]["stage"] == reading.CARRIED_OUT and row["effect"] != reading.VACUOUS,
                             lambda chosen, marks: _tally(chosen, marks, _effect)),
    "reach": (lambda row: _is(row, reading.COUNTED, reading.RAISED_) and row["effect"] != reading.VACUOUS,
              lambda chosen, marks: _tally(chosen, marks, lambda row: "situations" if row["effect"] in reading.AGAINST else _effect(row))),
}


def views(found: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The views over ``found``, the :func:`rows` of a set of valid runs: ``{"by_identity": {view: [...]}, "by_start": {view: [...]},
    "mixed", "two_states"}``, the last two the attempts of the steps' tests so marked (:func:`friday_one.attempt_reading.marked`)."""
    claims: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for row in found:
        claims.setdefault((row["kind"], row["identity"]), []).append(row)
    marks = {claim: reading.marked(of) for claim, of in claims.items()}
    told: dict[str, Any] = {"by_identity": {}, "by_start": {}}
    for view, kind in VIEWS.items():
        over, count = _OVER[view]
        whole, places = [], {}
        for (of, identity), of_claim in claims.items():
            chosen = [row for row in of_claim if of == kind and over(row)]
            if not chosen:
                continue
            whole.append({"skill": chosen[0]["skill"], "name": chosen[0]["name"], "identity": identity, **count(chosen, marks[of, identity])})
            for here in dict.fromkeys(row["here"] for row in chosen):
                places.setdefault(here, []).append((identity, [row for row in chosen if row["here"] == here]))
        told["by_identity"][view] = whole
        told["by_start"][view] = []
        for of_place in places.values():
            of_place.sort(key=lambda item: item[1][0]["at"])
            first, listed = of_place[0][1][0], []
            for identity, chosen in of_place:
                one = {"identity": identity, **count(chosen, marks[kind, identity])}
                if view in READ_BY:
                    reader, others = chosen[0]["reader"], [(other, rows_[0]["reader"]) for other, rows_ in of_place if other != identity]
                    one["same_reader"] = [other for other, read_by in others if reader is not None and read_by == reader]
                    one["by_name"] = [other for other, read_by in others if reader is None or read_by != reader]
                listed.append(one)
            told["by_start"][view].append({"skill": first["skill"], "name": first["name"], "roles": first["roles"], "start": first["start"], "identities": listed})
    steps = [(key, mark) for (kind, _of), of_claim in marks.items() if kind == "step" for key, mark in of_claim.items()]
    return {**told, **{word: [key for key, mark in steps if mark[word]] for word in ("mixed", "two_states")}}


def numbers(view: Mapping[str, Any]) -> dict[str, Any]:
    """A view's entry in numbers: each list of units by its length, the situations also by stage."""
    told = {key: len(value) for key, value in view.items() if key not in ("same_reader", "by_name") and isinstance(value, list)}
    stages: dict[str, int] = {}
    for one in view.get("situations") or ():
        stages[one["stage"]] = stages.get(one["stage"], 0) + 1
    return {**told, "by_stage": stages, **{key: numbers(value) for key, value in view.items() if isinstance(value, Mapping)}}


def not_begun(runs: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Per registered start and skill, what kept the skill from beginning there, in its two forms side by side and never added:
    ``searches`` in which every candidate of the skill was excluded by its conditions, with the conditions; ``prevented``, its
    counted attempts that ended before anything moved."""
    found: dict[str, dict[str, Any]] = {}

    def of(run: Mapping[str, Any], skill: Any) -> dict[str, Any]:
        return found.setdefault(reading.digest([run["start"], skill]), {"start": run["start"], "skill": skill, "searches": [], "prevented": []})

    for run in runs:
        for search in run["searches"]:
            for skill in dict.fromkeys(item["skill"] for item in search["candidates"]):
                excluding = [item["excluded_by"] for item in search["candidates"] if item["skill"] == skill]
                if all(excluding):
                    of(run, skill)["searches"].append({"run": run["run"], "search": search["search"], "conditions": sorted({name for names in excluding for name in names}), "listed_in_full": search["listed_in_full"]})
        for attempt in run["attempts"]:
            if attempt["reading"]["reading"] == reading.COUNTED and attempt["reading"]["stage"] == reading.PREVENTED:
                of(run, attempt["skill"])["prevented"].append(attempt["id"])
    return list(found.values())
