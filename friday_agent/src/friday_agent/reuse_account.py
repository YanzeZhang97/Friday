"""Reuse told three ways, from the raw records of the runs (framework 0.56.0).

The user's instruction of 2026-12-14: "The current records can show that shared code ran or that a replacement
preserved episode quality. Either can happen when a local action calls a shared helper. A shared action can also
appear in a plan even though the episode stops before execution reaches it. These cases need separate accounting.
Record three results: Component reuse. Identify the shared function or predicate each task actually called and link
the evidence. Direct planner reuse. Count one distinct frozen skill when two different tasks register the same
library entry and implementation digest, and each task's planner selects that entry and execution actually enters
it. For each task, retain the initial state, frozen identity, selection event, and corresponding execution-entry
event. Effect and quality. For each execution, record whether the expected effect was observed and whether the
episode met the quality criteria. If both planners executed the skill but only one task achieved its expected
effect, report one skill directly executed in both tasks and zero with the effect confirmed in both. Mark missing
effect evidence as unknown."

What stood before. The host already keeps everything this account reads: the planner's rows in the public record of
a run (which plan it chose, which step it opened, how the step ended and what it found of each predicted effect),
its own passive record of the calls into the functions of the skill library with the step of the planner that was
open (:mod:`friday_agent.shared_calls`), the summary of the run (the start, the digests of what ran, the host's
evaluation) and the evaluator's answers about the two principles. What it told from them ran together: a trace
counts a skill as executed by the planner's rows alone (:func:`friday_agent.library.skill_trace`), the evidence of a
library entry counts the runs in which its code was entered, whoever called it, and a replacement check says that a
copy did as well as its original, which holds as well when the copy's own action calls a function of the library.

This module adds no run, no record and no judgment. It reads the records of each run once (:func:`read`,
:func:`read_run`) and tells three results apart (:func:`account`, :func:`text`):

- **Component reuse**: every function of the package a run's program entered, by the host's record of calls, with
  the identity of its code (:func:`friday_agent.library.function_sha256`), the step of the planner it was entered
  under (a skill the task takes from the library, a skill of the task's own, or no step) and the row of each entry.
  A function counts for a task when a valid run of that task entered it.
- **Direct planner reuse**: of a skill the library shares (an entry of its catalog), by its name and the identity of
  its implementation (:func:`friday_agent.library.implementation_sha256`). A task counts when one valid run of it
  holds all of: the task's declaration registers the entry; a plan the planner chose holds it (the selection
  event: the ``search`` row that first chose the step; a plan chosen again after a step carries the selection over
  and is no second one, also when the planner binds the step anew then, which gives it another key); the planner
  opened that step (a ``step_start`` row, the first step of the plan it had last
  chosen); and the host's record of calls holds the entry into the entry's ``execute``, as the package defines it,
  under that step (the execution-entry event). A skill is directly reused when two different tasks count. For each
  task the account keeps the start, the frozen identity, the selection event and the execution-entry event of
  every such run.
- **Effect and quality**, of each execution that was entered: whether the expected effect was observed (every
  effect the plan predicted for the step was confirmed by the planner's comparison with what the task's own
  ``observe`` returned: :data:`EFFECTS`), and whether the episode met the quality criteria (the task completed at
  the end by the host's evaluation, and both principles answered ``met``: :data:`QUALITY`). What is not on record is
  ``unknown``, never a failure and never a success. The counts are told apart: executed in two tasks, the effect
  observed in two tasks, the quality criteria met in two tasks.

Whether a step was entered has three answers (:data:`ENTERED`). ``undetermined`` is what the records cannot settle:
the planner opened the step and the run has no record of calls, or the record stops before the program ended, or
did not watch the function, or holds more entries of it than rows. Such a run is counted nowhere, and a skill that
would be directly reused if it counted is told as indeterminate, so that a failure to record is never read as a
step that did not run.

Everything here is the host's: it names starts and the host's evaluation, and it is handed to no role.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library, quality_feedback, shared_calls, skill_package
from friday_agent.rows import read_rows
from friday_agent.run import PLANNER_EVENT

ENTERED = ("entered", "not_entered", "undetermined")
EFFECTS = ("observed", "not_observed", "unknown")
QUALITY = ("met", "not_met", "unknown")
UNDER = ("shared_skill", "own_skill", "no_step")
PUBLIC_RECORD, HOST_RECORD, SUMMARY_FILE = "record.jsonl", shared_calls.FILE, "summary.json"
ACCOUNT_FILE, TEXT_FILE = "reuse_account.json", "reuse_account.md"
RULE = (
    "A function of the library counts for a task when the host's record of calls holds an entry into its code in a valid run of that task. "
    "A shared skill counts for a task when one valid run of the task holds all of: the task's declaration registers the entry of the library; "
    "a plan the planner chose holds it (a selection: a step of the skill that a chosen plan holds and the rest of the plan chosen before did not; a plan chosen again after a "
    "step carries the selection over, also when it binds the step anew); the planner opened that "
    "step; and the host's record of calls holds the entry into the entry's `execute`, as the package defines it, under that step. It is directly reused when two different tasks "
    "count, under one name and one identity of its implementation. The expected effect of an execution is observed when the plan predicted at "
    "least one effect for the step and the planner confirmed every one; it is not observed when one was contradicted; it is unknown otherwise. "
    "An episode met the quality criteria when the host's evaluation says the task was completed at its end and both principles are answered "
    "`met`; it did not when the task was not completed or a principle is answered `violated`; it is unknown otherwise."
)


def _planner_rows(rows: Sequence[Mapping[str, Any]]) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    return [(row, row["planner"]) for row in rows if row.get("event") == PLANNER_EVENT and isinstance(row.get("planner"), Mapping)]


def _where(run: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """Where a row of the public record is, for a reader who opens the file."""
    return {"file": f"public/{run}/{PUBLIC_RECORD}", "seq": row.get("seq"), "control_step": row.get("step_index"), "time_s": row.get("time_s")}


def effect_of(step: Mapping[str, Any] | None) -> tuple[str, str]:
    """Whether the expected effect of one executed step was observed, with why (:data:`EFFECTS`). ``step``: the planner's row that closed it, or None."""
    if step is None:
        return EFFECTS[2], "the record holds no row that closes the step: what came of it is not on record"
    effects = [item for item in step.get("effects") or () if isinstance(item, Mapping)]
    if not effects:
        return EFFECTS[2], "the plan predicted no effect for the step: there is nothing the planner compared"
    contradicted = sorted(str(item.get("fact")) for item in effects if item.get("verdict") == "contradicted")
    if contradicted:
        return EFFECTS[1], "the planner found contradicted: " + ", ".join(f"`{name}`" for name in contradicted)
    unseen = sorted(str(item.get("fact")) for item in effects if item.get("verdict") != "confirmed")
    if unseen:
        return EFFECTS[2], "the fact was not observed after the step: " + ", ".join(f"`{name}`" for name in unseen)
    return EFFECTS[0], f"the planner confirmed every predicted effect ({len(effects)})"


def quality_of(summary: Mapping[str, Any] | None, answers: Mapping[str, Any] | None) -> dict[str, Any]:
    """Whether an episode met the quality criteria (:data:`QUALITY`), with the two things it rests on told apart."""
    evaluation = (summary or {}).get("evaluation") or {}
    completed = evaluation.get("task_success") if evaluation.get("complete") is True and type(evaluation.get("task_success")) is bool else None
    principles = {str(number): (answers or {}).get(str(number)) for number in quality_feedback.PRINCIPLE_NUMBERS}
    met, violated = quality_feedback.ANSWERS[0], quality_feedback.ANSWERS[1]
    if completed is False or any(answer == violated for answer in principles.values()):
        episode = QUALITY[1]
    elif completed is True and all(answer == met for answer in principles.values()):
        episode = QUALITY[0]
    else:
        episode = QUALITY[2]
    missing = ([] if completed is not None else ["the host's evaluation does not say whether the task was completed"]) + [
        f"principle {number} has no answer on record" for number, answer in principles.items() if answer is None]
    return {"episode": episode, "task_completed": completed, "principles": principles, "not_on_record": missing}


def read(
    *,
    run: str,
    task: str,
    rows: Sequence[Mapping[str, Any]],
    calls: Sequence[Mapping[str, Any]] | None,
    summary: Mapping[str, Any] | None,
    package_dir: Path | str | None,
    declaration: str | None,
    answers: Mapping[str, Any] | None = None,
    source: str | None = None,
    package: str | None = None,
    case: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    """What the records of one run show of the library: the functions entered, and each shared skill from its registration to its effect.

    ``rows``: the rows of the public record. ``calls``: the rows of the host's record of calls, None for a run that
    has none. ``summary``: the host's summary of the run. ``package_dir``: the package the program was assembled
    with. ``declaration``: the task's own declaration as it was handed over, which names what it takes from the
    library (``{"shared": name}``). ``answers``: the evaluator's answers about the run, by the number of the
    principle; None when none is on record. ``source``: the source that ran, to name the part of each caller.
    """
    summary = dict(summary or {})
    plan, evaluation = summary.get("plan") or {}, summary.get("evaluation") or {}
    episode = evaluation.get("episode") or {}
    entries = skill_package.shared_entries(package_dir) if package_dir is not None else {}
    taken: dict[str, Any] = {"shared": [], "own": []}
    if declaration is not None:
        try:
            _expanded, taken = skill_package.expand_declaration(declaration, package_dir)
        except ValueError as refused:
            raise ValueError(f"{run}: what its task's declaration takes from the library cannot be read against the package that ran: {refused}") from refused
    registered = {name: library.implementation_sha256(package_dir, name) for name in taken["shared"]}
    functions = library.package_functions(package_dir) if package_dir is not None else {}
    watch = shared_calls.state(calls)
    made = shared_calls.calls(calls, source)
    in_package = [call for call in made if str(call.get("part") or "").startswith(skill_package.PART_PACKAGE)]

    # ---- the planner's rows: what it chose, which step it opened, how the step closed
    # A plan is chosen again after every executed step, and a step it carries over from the plan before is the selection it was: a
    # selection is a step of a chosen plan, of a skill the rest of the last chosen plan did not hold. The planner binds a step it
    # carries over anew from what it observes then, so the key of the step may be another one: it is carried over by its skill.
    selections: list[dict[str, Any]] = []
    opened: list[dict[str, Any]] = []
    closed: dict[Any, tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
    rest: list[tuple[Any, Any, dict[str, Any] | None]] = []      # the steps of the last chosen plan that are not executed yet: skill, key, and the selection of a registered entry
    last_search: tuple[Mapping[str, Any], Mapping[str, Any]] | None = None
    for row, told in _planner_rows(rows):
        if told.get("kind") == "search":
            last_search = (row, told)
            chosen = told.get("chosen") if isinstance(told.get("chosen"), Mapping) else {}
            steps = [step for step in chosen.get("steps") or () if isinstance(step, Mapping)]
            carried, now = list(rest), []
            for position, step in enumerate(steps):
                name, key = step.get("skill"), step.get("key")
                kept = next((item for item in carried if item[0] == name and item[1] == key), None) or next((item for item in carried if item[0] == name), None)
                if kept is not None:
                    carried.remove(kept)
                    selection = kept[2]
                    if selection is not None:
                        selection["chosen_again"].append({"search": told.get("index"), "key": key, "bound_anew": key != kept[1], **_where(run, row)})
                elif name in registered:
                    selection = {"entry": name, "implementation_sha256": registered[name], "search": told.get("index"), "position_in_the_plan": position, "step": step.get("id"), "key": key,
                                 "plan": [item.get("skill") for item in steps], **_where(run, row), "chosen_again": [], "opened_as_step": None}
                    selections.append(selection)
                else:
                    selection = None
                now.append((name, key, selection))
            rest = now
        elif told.get("kind") == "step_start":
            selection = None
            if rest and rest[0][0] == told.get("skill") and rest[0][1] == told.get("key"):
                selection, rest = rest[0][2], rest[1:]
            if told.get("skill") in registered:
                if selection is not None:
                    selection["opened_as_step"] = told.get("index")
                opened.append({"entry": told["skill"], "index": told.get("index"), "key": told.get("key"), "row": row, "selection": selection,
                               "plan_last_chosen": None if last_search is None else {"search": last_search[1].get("index"), **_where(run, last_search[0])}})
        elif told.get("kind") == "step" and told.get("skill") in registered:
            closed[told.get("index")] = (row, told)

    # ---- each opened step against the host's record of calls
    executions: list[dict[str, Any]] = []
    for item in opened:
        name = item["entry"]
        execute = entries[name].get("execute")
        watched = isinstance(execute, str) and any(function == execute and str(part).startswith(skill_package.PART_PACKAGE) for (function, _line), part in watch["watched"].items())
        mine = [call for call in in_package if call["function"] == execute and call.get("under") == {"skill": name, "index": item["index"]}]
        counted = sum(count for key, count in (watch.get("entries") or {}).items() if key.rsplit(":", 1)[0] == execute)
        listed = sum(1 for call in in_package if call["function"] == execute)
        entry_event = None
        if mine:
            call = mine[0]
            state, why = ENTERED[0], f"the planner opened the step, and the host's record of calls holds the entry into `{execute}` of the package under it"
            entry_event = {"file": f"host_only/{run}/{HOST_RECORD}", "n": call["n"], "function": execute, "line": call["line"], "part": call.get("part"), "under": call.get("under"),
                           "calls_served_before": call.get("calls_served_before"), "ended": call.get("ended"), "entries_under_the_step": len(mine)}
        elif not watch["record"]:
            state, why = ENTERED[2], "the planner opened the step, and the run has no record of the calls into its skill library"
        elif not watch["on"]:
            state, why = ENTERED[2], f"the planner opened the step, and the calls of the run were not recorded: {watch['why_not']}"
        elif not watched:
            state, why = ENTERED[2], f"the planner opened the step, and `{execute}` was not among the functions of the package the host watched in that run"
        elif counted > listed:
            state, why = ENTERED[2], f"the planner opened the step, and the record holds a row for {listed} of {counted} entries into `{execute}`: under which step the others were made is not on record"
        elif not watch["complete"]:
            state, why = ENTERED[2], f"the planner opened the step, and the record of calls stops before the program ended and holds no entry into `{execute}` under it"
        else:
            state, why = ENTERED[1], f"the planner opened the step, and the host's record of calls, kept until the program ended, holds no entry into `{execute}` of the package under it"
        step_row, step = closed.get(item["index"], (None, None))
        effect, why_effect = effect_of(step) if state == ENTERED[0] else (EFFECTS[2], "the step is not on record as entered")
        executions.append({
            "entry": name, "implementation_sha256": registered[name], "index": item["index"], "key": item["key"], "entered": state, "why": why,
            "selection": None if item["selection"] is None else {key: item["selection"][key] for key in ("search", "position_in_the_plan", "step", "key", "plan", "file", "seq", "control_step", "time_s")},
            "plan_last_chosen": item["plan_last_chosen"], "step_opened": _where(run, item["row"]), "execution_entry": entry_event,
            "step_closed": None if step_row is None else _where(run, step_row),
            "execution": None if step is None else dict(step.get("execution") or {}), "judgement": None if step is None else step.get("judgement"),
            "effects": [] if step is None else [{key: effect_row.get(key) for key in ("effect", "fact", "predicted", "observed", "tolerance", "verdict")} for effect_row in step.get("effects") or ()],
            "completion": None if step is None else step.get("completion"), "episode_over_after_it": None if step is None else step.get("episode_over"),
            "effect": effect, "why_effect": why_effect,
        })
    # An entry into the `execute` of a registered skill under a step the public record does not open: the two files do not agree, and
    # which of them is short is not on record. It is told as a step the records do not settle.
    stray = [{"entry": name, "n": call["n"], "under": call.get("under")} for name in registered for call in in_package
             if call["function"] == entries[name].get("execute") and isinstance(call.get("under"), Mapping) and call["under"].get("skill") == name
             and not any(item["entry"] == name and item["index"] == call["under"].get("index") for item in opened)]
    for item in stray:
        executions.append({
            "entry": item["entry"], "implementation_sha256": registered[item["entry"]], "index": item["under"].get("index"), "key": None, "entered": ENTERED[2],
            "why": f"the host's record of calls holds entry {item['n']} into `{entries[item['entry']].get('execute')}` under a step of this skill that the public record does not open",
            "selection": None, "plan_last_chosen": None, "step_opened": None, "execution_entry": None, "step_closed": None, "execution": None, "judgement": None, "effects": [], "completion": None,
            "episode_over_after_it": None, "effect": EFFECTS[2], "why_effect": "the step is not on record as entered",
        })

    # ---- the functions of the package that were entered, each with where from
    of_entry = {function: name for name in sorted(entries) for function in library._entry_functions(entries[name])}
    components: dict[str, dict[str, Any]] = {}
    for call in in_package:
        under = call.get("under") if isinstance(call.get("under"), Mapping) else None
        how = UNDER[2] if under is None else UNDER[0] if under.get("skill") in registered else UNDER[1]
        item = components.setdefault(call["function"], {
            "function": call["function"], "function_sha256": library.function_sha256(package_dir, call["function"]) if call["function"] in functions else None,
            "file": (functions.get(call["function"]) or {}).get("file"), "named_by_the_entry": of_entry.get(call["function"]), "entries": 0, "under": {name: [] for name in UNDER}, "calls": [],
        })
        item["entries"] += 1
        if under is not None and under.get("skill") not in item["under"][how]:
            item["under"][how].append(under.get("skill"))
        caller = call.get("caller") or {}
        item["calls"].append({"file": f"host_only/{run}/{HOST_RECORD}", "n": call["n"], "under": under, "as": how, "ended": call.get("ended"),
                              "caller": {key: caller.get(key) for key in ("function", "line", "part", "line_in_part") if key in caller} or None})
    for key, count in (watch.get("entries") or {}).items():      # the count the worker told at the end, where it holds more entries than rows
        name = key.rsplit(":", 1)[0]
        if name in components:
            components[name]["entries"] = max(components[name]["entries"], int(count))
    for item in components.values():
        item["under"][UNDER[2]] = sum(1 for call in item["calls"] if call["as"] == UNDER[2])

    return {
        "run": run, "task": task, "kind": kind, "valid": summary.get("valid") is True,
        "initial_state": {"suite": plan.get("suite"), "task_id": plan.get("task_id"), "task_name": plan.get("task_name"), "task_ref": episode.get("task_ref"), "init_mode": plan.get("init_mode"),
                          "init_state_index": episode.get("init_state_index"), "seed": plan.get("seed"), "scene_variant_sha256": plan.get("scene_variant_sha256"),
                          "perturbation_sha256": plan.get("perturbation_sha256"), "constructed_definition_sha256": plan.get("constructed_definition_sha256"), "case": case},
        "frozen": {"bundle_hash": summary.get("bundle_hash"), "program_sha256": plan.get("program_sha256"), "skill_model_sha256": plan.get("skill_model_sha256"), "package": package,
                   "package_snapshot_sha256": None if package_dir is None else library.snapshot_sha256(package_dir),
                   "framework": {key: ((summary.get("identity") or {}).get("framework") or {}).get(key) for key in ("version", "code_hash")}},
        "watch": {key: watch.get(key) for key in ("record", "on", "complete", "why_not")},
        "registered": registered, "own_skills": list(taken["own"]), "selections": selections, "executions": executions, "entries_without_an_opened_step": stray,
        "components": [components[name] for name in sorted(components)], "quality": quality_of(summary, answers),
    }


def read_run(run_root: Path | str, run: str, *, task: str, answers: Mapping[str, Any] | None = None, case: str | None = None, kind: str | None = None) -> dict[str, Any]:
    """:func:`read` of one run of a run root, from the files the run left and the session directory its plan names.

    The public record (``public/<run>/record.jsonl``), the host's record of calls and its summary
    (``host_only/<run>/``). The summary names the program that ran; the directory of its session holds what the task
    handed over (``actor_out/skill_model.json``, the declaration with what it takes from the library) and names the
    package it was assembled with (``handover.json``), which is read where the run root registers it
    (``host_only/dev/packages/<label>``). A program that was assembled with no package took nothing from one.
    """
    root = Path(run_root)
    summary = json.loads((root / "host_only" / run / SUMMARY_FILE).read_text(encoding="utf-8"))
    plan = summary.get("plan") or {}
    program = Path(plan["program"]) if plan.get("program") else None
    session_dir = None
    if program is not None:
        session_dir = program.parent.parent if program.parent.name in ("assembled", "actor_out") else program.parent
    own = None if session_dir is None else session_dir / "actor_out" / "skill_model.json"
    if (own is None or not own.is_file()) and plan.get("skill_model"):
        own = Path(plan["skill_model"])
    handover = None if session_dir is None else session_dir / "handover.json"
    named = (json.loads(handover.read_text(encoding="utf-8")).get("package") or {}) if handover is not None and handover.is_file() else {}
    label = named.get("label")
    package_dir = root / "host_only" / "dev" / "packages" / label if label else None
    if package_dir is not None and not package_dir.is_dir():
        raise ValueError(f"{run}: the package `{label}` its session was handed is not in the run root: its record cannot be read against the code that ran")
    return read(
        run=run, task=task, rows=read_rows(root / "public" / run, "record"), calls=shared_calls.read(root / "host_only" / run / HOST_RECORD), summary=summary, package_dir=package_dir,
        declaration=own.read_text(encoding="utf-8") if own is not None and own.is_file() else None, answers=answers,
        source=program.read_text(encoding="utf-8") if program is not None and program.is_file() else None, package=label, case=case, kind=kind,
    )


def account(readings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The three results over the runs that were read (:func:`read`); a run that is not valid is counted nowhere and is named."""
    counted = [item for item in readings if item["valid"]]
    tasks = sorted({item["task"] for item in counted})

    # ---- component reuse
    functions: dict[tuple[str, Any], dict[str, Any]] = {}
    for item in counted:
        for component in item["components"]:
            told = functions.setdefault((component["function"], component["function_sha256"]), {
                "function": component["function"], "function_sha256": component["function_sha256"], "file": component["file"], "named_by_the_entry": component["named_by_the_entry"], "tasks": {}})
            of_task = told["tasks"].setdefault(item["task"], {"runs": [], "entries": 0, "under": {name: [] for name in UNDER[:2]}, "entries_under_no_step": 0, "evidence": []})
            of_task["runs"].append(item["run"])
            of_task["entries"] += component["entries"]
            for name in UNDER[:2]:
                of_task["under"][name] = sorted({*of_task["under"][name], *component["under"][name]})
            of_task["entries_under_no_step"] += component["under"][UNDER[2]]
            of_task["evidence"] += [{"run": item["run"], **call} for call in component["calls"]]
    components = [functions[key] for key in sorted(functions, key=lambda key: (key[0], str(key[1])))]
    for told in components:
        told["tasks_that_entered_it"] = sorted(told["tasks"])
        told["tasks_that_entered_it_from_a_skill_of_their_own"] = sorted(task for task, of_task in told["tasks"].items() if of_task["under"][UNDER[1]])

    # ---- direct planner reuse, effect and quality
    skills: dict[tuple[str, str], dict[str, Any]] = {}
    for item in counted:
        for name, identity in item["registered"].items():
            told = skills.setdefault((name, identity), {"entry": name, "implementation_sha256": identity, "tasks": {}})
            of_task = told["tasks"].setdefault(item["task"], {"registered_in": [], "selections": [], "executions": [], "direct": []})
            of_task["registered_in"].append(item["run"])
            of_task["selections"] += [{"run": item["run"], **selection} for selection in item["selections"] if selection["entry"] == name]
            for execution in item["executions"]:
                if execution["entry"] != name:
                    continue
                of_task["executions"].append({"run": item["run"], **{key: execution[key] for key in ("index", "entered", "why", "effect", "why_effect", "judgement")}})
                if execution["entered"] == ENTERED[0] and execution["selection"] is not None:
                    of_task["direct"].append({
                        "run": item["run"], "initial_state": item["initial_state"], "frozen_identity": {**item["frozen"], "entry": name, "implementation_sha256": identity},
                        "selection_event": execution["selection"], "plan_last_chosen": execution["plan_last_chosen"], "step_opened": execution["step_opened"], "execution_entry_event": execution["execution_entry"], "step_closed": execution["step_closed"],
                        "execution": execution["execution"], "judgement": execution["judgement"], "effects": execution["effects"], "effect": execution["effect"], "why_effect": execution["why_effect"],
                        "quality": item["quality"],
                    })
    listed = [skills[key] for key in sorted(skills)]
    for told in listed:
        states = {}
        for task, of_task in told["tasks"].items():
            entered = [execution for execution in of_task["executions"] if execution["entered"] == ENTERED[0]]
            unsettled = [execution for execution in of_task["executions"] if execution["entered"] == ENTERED[2]]
            # A step that was entered and that no chosen plan on record held is entered, and is no selection that was executed.
            states[task] = {
                "registered": True, "selected": bool(of_task["selections"]), "selection_events": len(of_task["selections"]), "steps_opened": len(of_task["executions"]),
                "execution_entries": len(entered), "undetermined": len(unsettled), "directly_executed": bool(of_task["direct"]),
                "effect_observed": any(run["effect"] == EFFECTS[0] for run in of_task["direct"]),
                "effect_by_run": {run["run"]: run["effect"] for run in of_task["direct"]},
                "quality_met": any(run["quality"]["episode"] == QUALITY[0] for run in of_task["direct"]),
                "quality_by_run": {run["run"]: run["quality"]["episode"] for run in of_task["direct"]},
                "effect_observed_and_quality_met_in_one_run": any(run["effect"] == EFFECTS[0] and run["quality"]["episode"] == QUALITY[0] for run in of_task["direct"]),
            }
        told["by_task"] = states
        direct = sorted(task for task, state in states.items() if state["directly_executed"])
        open_tasks = sorted(task for task, state in states.items() if not state["directly_executed"] and state["undetermined"])
        told["tasks_registered"] = sorted(states)
        told["tasks_selected"] = sorted(task for task, state in states.items() if state["selected"])
        told["tasks_directly_executed"] = direct
        told["tasks_effect_observed"] = sorted(task for task in direct if states[task]["effect_observed"])
        told["tasks_quality_met"] = sorted(task for task in direct if states[task]["quality_met"])
        told["tasks_undetermined"] = open_tasks
        told["directly_reused"] = len(direct) >= 2
        told["indeterminate"] = len(direct) < 2 <= len(direct) + len(open_tasks)
        if told["directly_reused"]:
            told["why"] = f"{len(direct)} tasks registered it, selected it and entered it: " + ", ".join(direct)
        elif told["indeterminate"]:
            told["why"] = "the records do not settle whether the step was entered in: " + ", ".join(open_tasks)
        else:
            stopped = {task: ("its planner chose no plan that holds it" if not state["selected"] else "its planner chose it and opened no step of it" if not state["steps_opened"]
                              else "its planner opened the step and the frozen implementation was not entered" if not state["execution_entries"] else "the step that was entered was in no plan on record as chosen")
                       for task, state in states.items() if not state["directly_executed"]}
            told["why"] = (f"{len(direct)} task(s) entered it" + (": " + ", ".join(direct) if direct else "") + "; " + "; ".join(f"{task}: {why}" for task, why in sorted(stopped.items()))).rstrip("; ")
    reused = [told for told in listed if told["directly_reused"]]
    return {
        "rule": RULE, "identity_rule": {"own_literals": library.identity_rule_now(), "bound_names": library.bound_names_now()},
        "runs_read": len(readings), "runs_counted": len(counted), "runs_not_valid": sorted(item["run"] for item in readings if not item["valid"]), "tasks": tasks,
        "runs_without_a_complete_record_of_calls": sorted(item["run"] for item in counted if not item["watch"]["complete"]),
        "component_reuse": {
            "functions_entered": len(components),
            "functions_entered_in_two_or_more_tasks": sum(1 for told in components if len(told["tasks_that_entered_it"]) >= 2),
            "of_them_entered_from_a_skill_of_the_tasks_own_in_two_or_more_tasks": sum(1 for told in components if len(told["tasks_that_entered_it_from_a_skill_of_their_own"]) >= 2),
            "functions": components,
        },
        "direct_planner_reuse": {
            "shared_skills_registered": len(listed),
            "skills_directly_reused": len(reused),
            "of_them_with_the_effect_observed_in_two_or_more_tasks": sum(1 for told in reused if len(told["tasks_effect_observed"]) >= 2),
            "of_them_with_the_quality_criteria_met_in_two_or_more_tasks": sum(1 for told in reused if len(told["tasks_quality_met"]) >= 2),
            "indeterminate": sum(1 for told in listed if told["indeterminate"]),
            "selection_events": sum(state["selection_events"] for told in listed for state in told["by_task"].values()),
            "execution_entries": sum(state["execution_entries"] for told in listed for state in told["by_task"].values()),
            "skills": listed,
        },
    }


def _short(digest: Any) -> str:
    return "none" if not digest else str(digest)[:12]


def text(told: Mapping[str, Any]) -> str:
    """The account as a text for the operator (:func:`account`). Host-only."""
    direct, component = told["direct_planner_reuse"], told["component_reuse"]
    lines = [
        "# Reuse, from the raw records of the runs", "",
        f"{told['runs_counted']} valid run(s) of {len(told['tasks'])} task(s) were read ({', '.join(told['tasks']) or 'none'})"
        + (f"; {len(told['runs_not_valid'])} run(s) that are not valid are counted nowhere" if told["runs_not_valid"] else "") + ".",
        "", told["rule"], "",
        "## The three results", "",
        f"- Component reuse: {component['functions_entered']} function(s) of the library were entered; {component['functions_entered_in_two_or_more_tasks']} in two or more tasks, "
        f"of them {component['of_them_entered_from_a_skill_of_the_tasks_own_in_two_or_more_tasks']} from a skill of the tasks' own in two or more tasks.",
        f"- Direct planner reuse: {direct['skills_directly_reused']} shared skill(s) directly reused, of {direct['shared_skills_registered']} registered by a task "
        f"({direct['selection_events']} selection event(s), {direct['execution_entries']} execution entr{'y' if direct['execution_entries'] == 1 else 'ies'})"
        + (f"; {direct['indeterminate']} indeterminate" if direct["indeterminate"] else "") + ".",
        f"- Effect and quality: of the {direct['skills_directly_reused']} directly reused, {direct['of_them_with_the_effect_observed_in_two_or_more_tasks']} with the expected effect observed in two or more tasks, "
        f"and {direct['of_them_with_the_quality_criteria_met_in_two_or_more_tasks']} with the quality criteria met in two or more tasks.",
        "",
    ]
    if told["runs_without_a_complete_record_of_calls"]:
        lines += [f"{len(told['runs_without_a_complete_record_of_calls'])} run(s) have no complete record of the calls into the library; nothing is read from them about a function that was not entered: "
                  + ", ".join(f"`{run}`" for run in told["runs_without_a_complete_record_of_calls"]) + ".", ""]
    lines += ["## Direct planner reuse, by shared skill", ""]
    if not direct["skills"]:
        lines += ["No task registered a shared skill of the library in a run that was read: there is no entry a planner could have selected.", ""]
    for skill in direct["skills"]:
        lines += [f"### `{skill['entry']}`, implementation `{_short(skill['implementation_sha256'])}`", "",
                  f"- Directly reused: {'yes' if skill['directly_reused'] else 'indeterminate' if skill['indeterminate'] else 'no'}. {skill['why']}.",
                  "", "| task | registered | selection events | steps opened | execution entries | undetermined | effect observed | quality met |", "|---|---|---|---|---|---|---|---|"]
        for task, state in sorted(skill["by_task"].items()):
            effect = "yes" if state["effect_observed"] else ("-" if not state["directly_executed"] else "/".join(sorted(set(state["effect_by_run"].values()))))
            quality = "yes" if state["quality_met"] else ("-" if not state["directly_executed"] else "/".join(sorted(set(state["quality_by_run"].values()))))
            lines.append(f"| {task} | yes | {state['selection_events']} | {state['steps_opened']} | {state['execution_entries']} | {state['undetermined']} | {effect} | {quality} |")
        lines.append("")
        for task, of_task in sorted(skill["tasks"].items()):
            for run in of_task["direct"]:
                start, frozen = run["initial_state"], run["frozen_identity"]
                # The start as the plan of the run asked for it; what the evaluator recorded of the episode is said beside it where it names another task.
                asked = f"{start.get('suite')}:{start.get('task_id')}" if start.get("task_id") is not None else str(start.get("suite"))
                recorded = start.get("task_ref")
                lines += [
                    f"- {task}, run `{run['run']}`:",
                    f"  - start: {asked}" + (f" (the evaluator's record of the episode names `{recorded}`)" if recorded not in (None, asked) else "") + f", `{start.get('init_mode')}`"
                    + (f", state {start['init_state_index']}" if start.get("init_state_index") is not None else "")
                    + f", seed {start.get('seed')}" + (f", case `{start['case']}`" if start.get("case") else ""),
                    f"  - frozen: bundle `{_short(frozen.get('bundle_hash'))}`, program `{_short(frozen.get('program_sha256'))}`, declaration `{_short(frozen.get('skill_model_sha256'))}`, "
                    f"package `{frozen.get('package')}` (`{_short(frozen.get('package_snapshot_sha256'))}`), implementation `{_short(frozen.get('implementation_sha256'))}`",
                    f"  - selected: search {run['selection_event']['search']}, row {run['selection_event']['seq']} of `{run['selection_event']['file']}` (step {run['selection_event']['position_in_the_plan'] + 1} of the plan "
                    + " -> ".join(f"`{name}`" for name in run["selection_event"]["plan"]) + ")",
                    f"  - entered: step {run['execution_entry_event']['under']['index']} opened at row {run['step_opened']['seq']} of `{run['step_opened']['file']}`; entry {run['execution_entry_event']['n']} of "
                    f"`{run['execution_entry_event']['file']}` into `{run['execution_entry_event']['function']}`",
                    f"  - effect: `{run['effect']}` ({run['why_effect']}); the episode: `{run['quality']['episode']}` (the task at its end: "
                    + {True: "completed", False: "not completed", None: "not on record"}[run["quality"]["task_completed"]]
                    + "".join(f"; principle {number}: {answer or 'no answer on record'}" for number, answer in sorted(run["quality"]["principles"].items())) + ")",
                ]
            for execution in of_task["executions"]:
                if execution["entered"] != ENTERED[0]:
                    lines.append(f"- {task}, run `{execution['run']}`, step {execution['index']}: `{execution['entered']}`. {execution['why']}.")
        lines.append("")
    lines += ["## Component reuse, by function of the library", ""]
    if not component["functions"]:
        lines += ["No entry into a function of the library is on record in a run that was read.", ""]
    else:
        lines += ["| function | identity | named by the entry | tasks that entered it | from a skill of their own | under a shared skill | entries under no step |", "|---|---|---|---|---|---|---|"]
        for item in component["functions"]:
            own = "; ".join(f"{task}: {', '.join(f'`{name}`' for name in of_task['under'][UNDER[1]])}" for task, of_task in sorted(item["tasks"].items()) if of_task["under"][UNDER[1]]) or "-"
            shared = "; ".join(f"{task}: {', '.join(f'`{name}`' for name in of_task['under'][UNDER[0]])}" for task, of_task in sorted(item["tasks"].items()) if of_task["under"][UNDER[0]]) or "-"
            entered = ", ".join(f"{task} ({len(set(of_task['runs']))} run(s), {of_task['entries']} entr{'y' if of_task['entries'] == 1 else 'ies'})" for task, of_task in sorted(item["tasks"].items()))
            loose = "; ".join(f"{task}: {of_task['entries_under_no_step']}" for task, of_task in sorted(item["tasks"].items()) if of_task["entries_under_no_step"]) or "-"
            lines.append(f"| `{item['function']}` | `{_short(item['function_sha256'])}` | {'`' + item['named_by_the_entry'] + '`' if item['named_by_the_entry'] else '-'} | {entered} | {own} | {shared} | {loose} |")
        lines += ["", "Every entry is a row of the host's record of calls of its run (`host_only/<run>/shared_calls.jsonl`, by its number `n`); the account as data names each.",
                  "An entry under no step was made while the planner searched or observed, or from the top level of the program: it is no execution of a skill."]
    lines.append("")
    return "\n".join(lines)


def write(directory: Path | str, told: Mapping[str, Any]) -> dict[str, str]:
    """Write the account as data and as a text into a directory of the host, and say where."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    data, words = directory / ACCOUNT_FILE, directory / TEXT_FILE
    data.write_text(json.dumps(told, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    words.write_text(text(told), encoding="utf-8")
    for path in (data, words):
        path.chmod(0o600)
    return {"account": str(data), "text": str(words)}
