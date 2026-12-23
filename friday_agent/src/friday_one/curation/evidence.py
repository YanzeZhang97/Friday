"""What the records hold of one exact version of an entry, and how a recorded experiment reads under either rule
(Friday 1.0.1; register C-19, C-20, C-22, C-23).

A version of an entry is the hash of its code. Rule V of 1.0 let a version published by a passed regression read as
the version it inherits from: the verified state and the list of tasks whose planners had selected the skill passed to
code that had not run in those tasks. A claim about a version rests on rows of that version. This module reads them:

- :func:`run_facts`: for every run that left a row of the version, the five facts ``selected``, ``step_opened``,
  ``entered``, ``effects_confirmed`` and ``met`` (None where a fact does not apply or is not on record), and
  ``complete`` (all that rule V asks of a run of a skill; for a function: entered and met).
- :func:`task_facts`: the same by task, in counts.
- :func:`task_grades`: for each task a verification rests on, what the exact version has there: ``direct`` (its own
  gate, adoption or use), ``reverified`` (re-run there by a regression with the version entered, enough for the rule),
  ``inherited`` (shown by an earlier version only, or re-run too little) or ``not_exercised`` (re-run there, the runs
  met, and the version did not run in any of them). :func:`friday_one.curation.states.rule_v` computes them.
- :func:`regrade`: every gate, adoption and regression on record read again from its own recorded readings under the
  rule as 1.0 coded it (a start that settles nothing is passed over) and under the rule of 1.0.1 (it leaves the phase
  insufficient), with and without a required held-back start, and every entry's standing by rule V as 1.0 read it and
  on the exact version's records. A record written by 1.0 is read as it is: nothing in it is needed that 1.0 did not write.

The module reads a store and writes nothing. ``python -m friday_one.curation.evidence <store directory> [--json]``
prints the regrade; run it on a copy of a store (JSON and JSONL files are all it reads), never in a campaign directory.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import reuse_account
from friday_one.curation import store as st

FACTS = ("selected", "step_opened", "entered", "effects_confirmed", "met")
GRADES = ("direct", "reverified", "inherited", "not_exercised")
# The reading rules a recorded gate is read again by: the open-start rule and the held-back starts a gate needs.
RULES = {
    "as_coded": {"open_starts": "ignored", "confirmation_floor": 0},
    "no_open_start": {"open_starts": "insufficient", "confirmation_floor": 0},
    "no_open_start_and_a_held_back_start": {"open_starts": "insufficient", "confirmation_floor": 1},
}
ORIGINS = ("own", "gate", "adoption", "regression", "reliance", "try", "sweep", "probe")


# ----------------------------------------------------------------------------------- the five facts, run by run
def run_facts(store: st.Store, eid: str, version: str, *, rows: Sequence[Mapping[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """Run -> what the ledger holds of ``version`` of the entry ``eid`` in that run. Only a run that left a row of the
    version is listed: a run in which nothing of the entry happened has no row and is not here.

    For a skill (a catalog entry the planner selects): ``step_opened``, the planner opened a step of the skill;
    ``selected``, the selection of that step is on record; ``entered``, ``execute`` was entered in a step;
    ``effects_confirmed``, a step that entered ``execute`` has at least one predicted effect and every one was
    confirmed (None when no step entered ``execute``); ``met``, the run met its task. ``complete``: one step has its
    selection on record, entered ``execute``, has every effect confirmed, and the run met with the entry: what
    :func:`friday_one.curation.states._planner_runs` counts. For a function: ``entered`` (the Host's record of calls
    names it), ``met``; the three planner facts are None; ``complete`` is entered and met.

    ``rows``: the rows of the version when the caller has them (with or without ``effective``)."""
    entry = store.entry(eid)
    skill = entry["kind"] == "skill"
    marks = store.marks() if rows is None or any("effective" not in row for row in rows) else {}
    ingested = store.ingested()
    kinds = {told["id"]: told["kind"] for told in store.experiments()}
    by_run: dict[str, list[dict[str, Any]]] = {}
    for row in store.rows(eid, version) if rows is None else rows:
        by_run.setdefault(str(row["run"]), []).append({**row, "effective": row.get("effective") or store.effective_polarity(row, marks)})
    told: dict[str, dict[str, Any]] = {}
    for run, of_run in by_run.items():
        first, info = of_run[0], ingested.get(run) or {}
        executes = any(row["claim"] == "executes" and row["effective"] == "+" for row in of_run)
        with_entry = [row for row in of_run if row["claim"] == "met_with"]
        met_with = any(row["effective"] == "+" for row in with_entry)
        pair = next((row for row in of_run if row["claim"].startswith("replaces(")), None)
        met: bool | None = True if met_with else info.get("met") if isinstance(info.get("met"), bool) else False if with_entry else None
        if met is None and pair is not None and isinstance((pair.get("detail") or {}).get("met"), bool):
            met = (pair.get("detail") or {})["met"]
        steps: dict[Any, dict[str, Any]] = {}
        for row in of_run:
            step = (row.get("locus") or {}).get("step") if isinstance(row.get("locus"), Mapping) else None
            detail = row.get("detail") or {}
            if row["claim"] == "selected":
                steps.setdefault(step, {"step": step, "effects": []}).update(
                    selected=bool(detail.get("selection")) or row["effective"] == "+", polarity=row["effective"],
                    entered=detail.get("entered") == reuse_account.ENTERED[0] or (detail.get("entered") is None and row["effective"] == "+"),
                    **({"binding": detail["binding"]} if detail.get("binding") else {}))
            elif row["claim"].startswith("effect("):
                steps.setdefault(step, {"step": step, "effects": []})["effects"].append(row["effective"])
        opened = [step for step in steps.values() if "polarity" in step]
        ran = [step for step in opened if step["entered"]]
        confirmed = [step for step in ran if step["effects"] and all(effect == "+" for effect in step["effects"])]
        if skill:
            pair_entered = (pair.get("detail") or {}).get("entered") if pair is not None else None
            facts: dict[str, Any] = {
                "step_opened": bool(opened) if opened or executes else None, "selected": any(step["selected"] for step in opened) if opened else None,
                "entered": True if ran else pair_entered if isinstance(pair_entered, bool) and not opened else False if opened else None,
                "effects_confirmed": bool(confirmed) if ran else None, "met": met,
            }
            complete = met_with and any(step["polarity"] == "+" and step["effects"] and all(effect == "+" for effect in step["effects"]) for step in opened)
        else:
            pair_entered = (pair.get("detail") or {}).get("entered") if pair is not None else None
            facts = {"step_opened": None, "selected": None, "entered": True if executes else pair_entered if isinstance(pair_entered, bool) else None,
                     "effects_confirmed": None, "met": met}
            complete = executes and met_with
        experiment = first.get("experiment")
        told[run] = {
            "run": run, "task": first["task"], "start": first.get("start"), "program": first.get("program"), "program_role": first["program_role"],
            "counted": first["program_role"] in st.COUNTED_ROLES, "set": first.get("set"), "experiment": experiment,
            "origin": kinds.get(experiment, "own") if experiment else "own", "valid": info.get("valid"), **facts, "complete": bool(complete),
            **({"steps": sorted(({key: value for key, value in step.items() if key != "polarity"} for step in opened), key=lambda item: str(item["step"]))} if skill else {}),
        }
    return told


def task_facts(store: st.Store, eid: str, version: str, *, rows: Sequence[Mapping[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """Task -> the counts of :func:`run_facts` over the runs that count (frozen programs and copies): ``runs``, ``starts``,
    and how many runs show each fact true; ``complete``; ``by_origin`` (runs by what made them)."""
    told: dict[str, dict[str, Any]] = {}
    for facts in run_facts(store, eid, version, rows=rows).values():
        if not facts["counted"]:
            continue
        of_task = told.setdefault(facts["task"], {"task": facts["task"], "runs": 0, "starts": set(), **{fact: 0 for fact in FACTS}, "complete": 0, "by_origin": {}})
        of_task["runs"] += 1
        of_task["starts"].add(facts.get("start"))
        for fact in FACTS:
            of_task[fact] += 1 if facts[fact] is True else 0
        of_task["complete"] += 1 if facts["complete"] else 0
        of_task["by_origin"][facts["origin"]] = of_task["by_origin"].get(facts["origin"], 0) + 1
    return {task: {**item, "starts": len(item["starts"] - {None})} for task, item in sorted(told.items(), key=lambda pair: store.task_index(pair[0]))}


def task_grades(store: st.Store, eid: str, version: str | None = None, **more: Any) -> dict[str, str]:
    """Task -> one of :data:`GRADES` for the version (default: the one the entry is read by), as rule V reads it
    (:func:`friday_one.curation.states.rule_v`; ``more`` goes to it)."""
    from friday_one.curation import states

    return dict(states.rule_v(store, eid, version, **more).task_grades)


# ----------------------------------------------------------------------------------- a recorded experiment, read again
def _start_readings(told: Sequence[Mapping[str, Any]] | None) -> list[Any]:
    from friday_one.curation.gate import StartReading

    names = {field.name for field in dataclasses.fields(StartReading)}
    return [StartReading(**{**{"runs": [], "met": None, "entered": None, "planner_ok": None, "why": ""}, **{key: value for key, value in item.items() if key in names}})
            for item in told or ()]


def gate_under(experiment: Mapping[str, Any], *, skill: bool, open_starts: str = "insufficient", confirmation_floor: int = 0, working_min: int = 1,
               confirmation_min: int = 1) -> dict[str, Any]:
    """The verdict of a recorded gate or adoption, from the start readings it recorded, under one reading rule:
    ``{"verdict": verified | failed | insufficient | not_run | awaiting_held_back_starts, "code", "phase"}``. A record
    whose runs stopped for a reason the readings do not hold (the round's episodes, a copy that was not the bound one)
    keeps that reason: the readings cannot tell more than the record did."""
    from friday_one.curation.gate import phase_verdict

    readings = experiment.get("readings") or {}
    starts = experiment.get("starts") or {}
    if readings.get("not_started") or (not readings.get("working") and experiment.get("outcome") is None and not experiment.get("runs")):
        return {"verdict": "not_run", "code": str(readings.get("not_started") or readings.get("insufficient") or ""), "phase": "working"}
    if confirmation_floor >= 1 and not (starts.get("confirmation") or ()):
        return {"verdict": "insufficient", "code": "no_confirmation_start", "phase": "working"}
    working = _start_readings(readings.get("working"))
    verdict, code = phase_verdict(working, skill=skill, minimum=working_min, open_starts=open_starts)
    stopped = readings.get("insufficient") if readings.get("insufficient") in ("budget", "copy_mismatch") else None
    sensitivity = readings.get("sensitivity")
    if verdict == "verified" and isinstance(sensitivity, Mapping) and sensitivity.get("met") is not False:
        verdict, code = ("failed", "sensitivity") if sensitivity.get("met") is True else ("insufficient", "sensitivity_invalid")
    if verdict != "verified":
        if stopped and verdict != "failed" and not readings.get("confirmation"):
            verdict, code = "insufficient", stopped
        return {"verdict": verdict, "code": code, "phase": "working"}
    if verdict == "verified" and sensitivity is None and not readings.get("confirmation") and stopped:
        return {"verdict": "insufficient", "code": stopped, "phase": "working"}
    held = list(starts.get("confirmation") or ())
    if "confirmation" not in readings:
        return {"verdict": "awaiting_held_back_starts", "code": "", "phase": "confirmation"} if held or experiment.get("outcome") is None else {"verdict": "verified", "code": "", "phase": "confirmation"}
    confirmation = _start_readings(readings.get("confirmation"))
    verdict, code = phase_verdict(confirmation, skill=skill, minimum=min(confirmation_min, len(held)), open_starts=open_starts)
    if stopped and verdict != "failed":
        verdict, code = "insufficient", stopped
    return {"verdict": verdict, "code": code, "phase": "confirmation"}


def regression_under(experiment: Mapping[str, Any], *, open_starts: str = "insufficient") -> dict[str, Any]:
    """The verdict of a recorded regression from the pairs it recorded, under one open-start rule."""
    from friday_one.curation.gate import regression_verdict

    pairs = (experiment.get("readings") or {}).get("pairs")
    if not pairs:
        return {"verdict": "not_run", "code": "", "phase": "regression"}
    verdict, code = regression_verdict(pairs, open_starts=open_starts)
    return {"verdict": verdict, "code": code, "phase": "regression"}


def _recorded(experiment: Mapping[str, Any]) -> str:
    """The verdict the record itself keeps, in the words of :func:`gate_under`."""
    outcome, readings = experiment.get("outcome"), experiment.get("readings") or {}
    if outcome == "passed":
        return "verified"
    if str(outcome or "").startswith("failed"):
        return "failed"
    if readings.get("not_started"):
        return "not_run"
    if readings.get("verdict") == "insufficient" or readings.get("phase") == "insufficient":
        return "insufficient"
    if readings.get("phase") == "awaiting_final":
        return "awaiting_held_back_starts"
    return "not_run" if not experiment.get("runs") else "insufficient"


def experiment_regrade(store: st.Store, experiment: Mapping[str, Any]) -> dict[str, Any]:
    """One gate, adoption or regression read under every rule of :data:`RULES`, beside what its record keeps: the
    verdicts, the starts that settle nothing, whether a start was held back, and the episodes the record names against
    the episodes it counts (1.0 kept the last phase's count only)."""
    from friday_one.curation.gate import open_pairs, open_starts

    skill = store.entry(experiment["entry"])["kind"] == "skill"
    readings = experiment.get("readings") or {}
    told: dict[str, Any] = {"experiment": experiment["id"], "kind": experiment["kind"], "entry": experiment["entry"], "version": str(experiment.get("version"))[:12],
                            "task": experiment.get("task"), "recorded": {"outcome": experiment.get("outcome"), "verdict": _recorded(experiment)}}
    if experiment["kind"] == "regression":
        told["under"] = {name: regression_under(experiment, open_starts=rule["open_starts"]) for name, rule in RULES.items() if rule["confirmation_floor"] == 0}
        told["open"] = open_pairs(readings.get("pairs") or ())
    else:
        told["under"] = {name: gate_under(experiment, skill=skill, **rule) for name, rule in RULES.items()}
        both = _start_readings(readings.get("working")) + _start_readings(readings.get("confirmation"))
        told["open"] = open_starts(both, skill=skill)
        told["held_back_starts"] = len((experiment.get("starts") or {}).get("confirmation") or ())
    told["agrees_with_its_record"] = told["under"]["as_coded"]["verdict"] == told["recorded"]["verdict"]
    told["episodes"] = {"recorded": (experiment.get("costs") or {}).get("episodes"), "runs_named": len(experiment.get("runs") or ())}
    return told


def regrade(store: st.Store, *, params: Any = None) -> dict[str, Any]:
    """Every gate, adoption and regression of the store read again (:func:`experiment_regrade`), and every entry's
    standing: by rule V as 1.0 read it (``as_coded``: a version reads as the one it inherits from) and on the exact
    version's records (``exact``), with the grade of each task and the five facts in counts. Reads only."""
    from friday_one.curation import states

    params = params or states.Params()
    experiments = [experiment_regrade(store, told) for told in store.experiments() if told["kind"] in ("gate", "adoption", "regression")]
    entries = []
    for entry in store.entries():
        current = store.current_version(entry["id"])
        if current is None:
            entries.append({"entry": entry["id"], "name": entry["name"], "kind": entry["kind"], "version": None})
            continue
        rule = states.rule_v(store, entry["id"], current["version"], params=params)
        exact = rule.detail.get("exact") or {}
        entries.append({
            "entry": entry["id"], "name": entry["name"], "kind": entry["kind"], "version": current["version"][:12], "status": current["status"],
            "inherits": None if not current.get("inherits") else str(current["inherits"])[:12],
            "as_coded": {"verified": rule.ok, "tasks": list(rule.tasks), "skill_tasks": list(rule.skill_tasks),
                         "reason": rule.reason},
            "exact": {"verified": rule.ok and rule.standing == "exact", "tasks": list(exact.get("tasks", rule.tasks if rule.standing == "exact" else [])),
                      "skill_tasks": list(exact.get("skill_tasks", rule.skill_tasks if rule.standing == "exact" else [])), "reason": exact.get("reason", rule.reason)},
            "standing": rule.standing, "task_grades": dict(rule.task_grades), "facts": task_facts(store, entry["id"], current["version"]),
        })
    changed = [item["experiment"] for item in experiments if item["under"]["as_coded"]["verdict"] != item["under"]["no_open_start"]["verdict"]]
    return {
        "tasks": store.tasks(), "experiments": experiments, "entries": entries,
        "summary": {
            "experiments": len(experiments), "verdict_changes_with_the_open_start_rule": changed,
            "records_that_do_not_agree_with_the_rule_as_coded": [item["experiment"] for item in experiments if not item["agrees_with_its_record"]],
            "gates_without_a_held_back_start": [item["experiment"] for item in experiments if item.get("held_back_starts") == 0 and item["recorded"]["verdict"] != "not_run"],
            "episodes_short_in_the_record": [item["experiment"] for item in experiments
                                             if item["episodes"]["recorded"] is not None and item["episodes"]["recorded"] < item["episodes"]["runs_named"]],
            "verified_as_coded": [item["entry"] for item in entries if (item.get("as_coded") or {}).get("verified")],
            "verified_on_exact_records": [item["entry"] for item in entries if (item.get("exact") or {}).get("verified")],
            "standing_inherited": [item["entry"] for item in entries if item.get("standing") == "inherited"],
        },
    }


def told_in_lines(found: Mapping[str, Any]) -> str:
    """The regrade in lines a person reads."""
    summary = found["summary"]
    lines = [f"tasks: {len(found['tasks'])}   experiments read: {summary['experiments']}   entries: {len(found['entries'])}", ""]
    lines.append("experiment  kind        entry  task                 recorded       as coded       no open start  +held-back     open  episodes (recorded / runs named)")
    for item in found["experiments"]:
        under = item["under"]
        third = under.get("no_open_start_and_a_held_back_start", {"verdict": "-"})
        lines.append(f"{item['experiment']:<11} {item['kind']:<11} {item['entry']:<6} {str(item['task'])[:20]:<20} {item['recorded']['verdict']:<14} {under['as_coded']['verdict']:<14} "
                     f"{under['no_open_start']['verdict']:<14} {third['verdict']:<14} {len(item['open']):<5} {item['episodes']['recorded']} / {item['episodes']['runs_named']}")
    lines += ["", "entry  name                              kind       as coded   exact      standing   grades"]
    for item in found["entries"]:
        if item.get("version") is None:
            continue
        grades = ", ".join(f"{task}: {grade}" for task, grade in item["task_grades"].items()) or "-"
        lines.append(f"{item['entry']:<6} {item['name'][:33]:<33} {item['kind']:<10} {'verified' if item['as_coded']['verified'] else '-':<10} "
                     f"{'verified' if item['exact']['verified'] else '-':<10} {str(item['standing'] or '-'):<10} {grades}")
    lines += ["", *[f"{key}: {value if value else 'none'}" for key, value in summary.items() if key != "experiments"]]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in arguments
    places = [item for item in arguments if not item.startswith("--")]
    if len(places) != 1:
        print("usage: python -m friday_one.curation.evidence <store directory> [--json]", file=sys.stderr)
        return 2
    import os
    from pathlib import Path

    if not (Path(places[0]) / "meta.json").is_file() and not (Path(places[0]) / "entries").is_dir():
        print(f"{places[0]} is not a store (run this on a copy of one: its JSON and JSONL files)", file=sys.stderr)
        return 2
    store = st.Store(places[0])
    root = os.path.realpath(places[0])

    def reads_only(event: str, args: tuple[Any, ...]) -> None:
        """Nothing below the store is written, made, renamed or removed while it is read."""
        if event == "open":
            mode = args[1] if len(args) > 1 and isinstance(args[1], str) else "r"
            writes = any(letter in mode for letter in "wax+")
        else:
            writes = event in ("os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.truncate", "os.chmod", "shutil.rmtree")
        if writes and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = os.path.realpath(os.fsdecode(args[0]))
            if path == root or path.startswith(root + os.sep):
                raise PermissionError(f"the regrade reads only: it would not {event} {path}")

    sys.addaudithook(reads_only)
    found = regrade(store)
    print(json.dumps(found, indent=1, ensure_ascii=False, default=str) if as_json else told_in_lines(found))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
