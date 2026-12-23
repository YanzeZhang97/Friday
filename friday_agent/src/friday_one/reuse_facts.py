"""What became of each library entry, with the ways of reuse kept apart; read from a curation store's files, writing nothing.

Two questions are easily taken for one. *Does the entry do what the replaced code did?* is answered by a controlled
replacement: a copy of a task's program that the Curator or the Host built. *Do later Actors use it?* is answered by a
later task's own frozen program, whose author chose the entry. The ledger's rows tell the two apart by
``program_role``; an aggregate over every counted role (own frozen programs and copies together) does not, and in 1.0's
report a planner that ran inside a copy counted as reuse by a planner. Here each fact of each row goes into exactly one
:class:`friday_one.accounting.ReuseKind`:

* ``autonomous``: ``own_frozen`` in a task the entry was not made from;
* ``controlled_replacement``: ``copy_mechanical``, ``copy_curator``, ``copy_actor``, whatever the task;
* ``source_task``: ``own_frozen`` in a task the entry was made from;
* ``development``: ``own_development``, whatever the task.

An entry's source tasks are ``source_tasks``, else the round that created it: a component the Host entered because
another entry needs it carries no source of its own, and reading that as "from no task" would make its first task
"another task" (1.0's rows of such entries say ``independence: other_task_*`` for runs of the task they came from;
:func:`facts` counts them, ``rows_of_the_source_task_marked_as_another``).

The five facts of a planner's use (:class:`friday_one.accounting.UseFact`) are read per exact version, task and run, from
the same execution step, so that an effect confirmed in one run never completes a selection in another. The fifth, that an
exact version is verified across tasks, is no fact of a run and follows from none of the others: it is what the rule of
verification says of the entry (:func:`verified_across_tasks`). A later program that met with an entry is not enough for it:
that program might have met without the entry too, which only a run with the entry disabled can show.

:func:`use_lines` tells the four facts of each entry in each later task's final program
(:func:`friday_one.curation.reliance.facts_of_use`), each in a column of its own.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .accounting import REPLACEMENT_KINDS, EvidenceGrade, Experiment, ReuseKind, StartReading, UseFact, experiment_of, experiments_by_outcome

COPY_ROLES = ("copy_mechanical", "copy_curator", "copy_actor")


# ------------------------------------------------------------------------------------------------ reading (plain, no Store: it makes directories)
def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _lines(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    told = []
    for line in text.split("\n"):  # a line ends at a newline alone, as the log itself reads
        try:
            item = json.loads(line)
        except ValueError:  # a line being written while a live campaign is read
            continue
        if isinstance(item, dict):
            told.append(item)
    return told


def entries_of(store: Path | str) -> list[dict[str, Any]]:
    return [told for path in sorted((Path(store) / "entries").glob("E*.json")) if isinstance(told := _json(path), dict)]


def rows_of(store: Path | str, entry: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The entry's rows of every version, each with its id and ``effective`` polarity (0 when marked ``attributed_elsewhere``)."""
    store = Path(store)
    marked = {str(mark.get("row")) for mark in _lines(store / "ledger" / "marks.jsonl") if mark.get("mark") == "attributed_elsewhere"}
    told = []
    for number, version in enumerate(entry.get("versions") or (), 1):
        ordinal = version.get("ordinal", number)
        for line, row in enumerate(_lines(store / "ledger" / str(entry["id"]) / f"{version['version']}.jsonl"), 1):
            row_id = f"{entry['id']}.v{ordinal}.{line}"
            told.append({**row, "id": row_id, "effective": "0" if row_id in marked else row.get("polarity")})
    return told


def experiments_of(store: Path | str, *, kinds: Sequence[str] | None = REPLACEMENT_KINDS) -> list[Experiment]:
    found = [_json(path) for path in sorted((Path(store) / "experiments").glob("X*.json"))]
    return [experiment_of(item) for item in found if isinstance(item, dict) and (kinds is None or item.get("kind") in kinds)]


def sources_of(entry: Mapping[str, Any]) -> list[str]:
    return [str(task) for task in entry.get("source_tasks") or ()] or ([str(entry["created_in"])] if entry.get("created_in") else [])


def reuse_kind(row: Mapping[str, Any], sources: Iterable[str]) -> ReuseKind:
    role = row.get("program_role")
    if role in COPY_ROLES:
        return ReuseKind.CONTROLLED
    if role == "own_development":
        return ReuseKind.DEVELOPMENT
    return ReuseKind.SOURCE if row.get("task") in set(sources) else ReuseKind.AUTONOMOUS


# ------------------------------------------------------------------------------------------------ one entry
def uses(rows: Iterable[Mapping[str, Any]], sources: Iterable[str]) -> list[dict[str, Any]]:
    """One record per (exact version, task, run, program role): which facts that run shows.

    ``entered`` is the run's (the entry's function ran); the planner's facts are per step, joined on the step's index,
    and a fact the record leaves open is None, not False. ``met`` is the run's: completed with both principles met."""
    sources = list(sources)
    grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for row in rows:
        key = (str(row.get("version")), str(row.get("task")), str(row.get("run")), str(row.get("program_role")))
        claim = str(row.get("claim"))
        if claim.startswith("replaces(") or claim == "derived":
            continue  # a pair's reading belongs to its experiment; a derived copy is evidence of nothing
        told = grouped.setdefault(key, {"version": key[0], "task": key[1], "run": key[2], "program_role": key[3], "kind": reuse_kind(row, sources),
                                        "experiment": row.get("experiment"), "start": row.get("start"), "library_version": row.get("library_version"),
                                        "entered": False, "calls": 0, "met": None, "steps": {}})
        locus = row.get("locus") if isinstance(row.get("locus"), Mapping) else {}
        detail = row.get("detail") if isinstance(row.get("detail"), Mapping) else {}
        if claim == "executes" and row.get("polarity") == "+":
            told["entered"] = True
            told["calls"] += int(row.get("count") or 1)
        elif claim == "met_with":
            told["met"] = bool(detail.get("met")) if "met" in detail else row.get("polarity") == "+"
        elif claim == "selected":
            entered = {"entered": True, "not_entered": False}.get(str(detail.get("entered")), True if row.get("polarity") == "+" else False if row.get("polarity") == "-" else None)
            chosen = detail.get("selection")
            step = told["steps"].setdefault(locus.get("step"), {"effects": []})
            step.update(step_opened=True, entered=entered, selected=bool(chosen) if chosen is not None else (True if row.get("polarity") == "+" else None))
        elif claim.startswith("effect("):
            told["steps"].setdefault(locus.get("step"), {"effects": []})["effects"].append(str(row.get("effective", row.get("polarity"))))
    return [grouped[key] for key in sorted(grouped)]


def _facts_of_use(use: Mapping[str, Any]) -> set[UseFact]:
    """The planner facts one run shows, each from a step of its own record."""
    told = set()
    for step in use["steps"].values():
        if step.get("selected"):
            told.add(UseFact.SELECTED)
        if step.get("step_opened"):
            told.add(UseFact.STEP_OPENED)
        if step.get("entered"):
            told.add(UseFact.ENTERED)
            if step.get("selected") and step["effects"] and all(word == "+" for word in step["effects"]):
                told.add(UseFact.EFFECTS_CONFIRMED)
    return told


def _side(found: Iterable[Mapping[str, Any]], skill: bool) -> dict[str, Any]:
    """The uses of one kind: runs and tasks for each fact, never a total of the facts."""
    found = list(found)
    entered = [use for use in found if use["entered"]]
    told: dict[str, Any] = {"runs_entered": len({use["run"] for use in entered}), "tasks_entered": sorted({use["task"] for use in entered}),
                            "calls": sum(use["calls"] for use in entered), "runs_entered_and_met": len({use["run"] for use in entered if use["met"]}),
                            "tasks_entered_and_met": sorted({use["task"] for use in entered if use["met"]})}
    if skill:
        planner: dict[str, Any] = {}
        for fact in (UseFact.SELECTED, UseFact.STEP_OPENED, UseFact.ENTERED, UseFact.EFFECTS_CONFIRMED):
            shown = [use for use in found if fact in _facts_of_use(use)]
            planner[str(fact)] = {"runs": len({use["run"] for use in shown}), "tasks": sorted({use["task"] for use in shown})}
        whole = [use for use in found if {UseFact.SELECTED, UseFact.ENTERED, UseFact.EFFECTS_CONFIRMED} <= _facts_of_use(use) and use["met"]]
        planner["selected_entered_effects_confirmed_and_met"] = {"runs": len({use["run"] for use in whole}), "tasks": sorted({use["task"] for use in whole})}
        told["planner"] = planner
    return told


def grades(entry: Mapping[str, Any], found: Sequence[Mapping[str, Any]], *, offered: Mapping[str, str] | None = None,
           successes: Mapping[str, Sequence[str]] | None = None) -> dict[str, dict[str, Any]]:
    """How the evidence of the entry's version of record stands in each task, by :class:`EvidenceGrade`.

    ``direct``: this exact version ran, in a run that met. ``inherited``: only an earlier version did. ``reverified``: an
    earlier version did, then this one. ``not_exercised``: the task had the entry on offer (``offered``: task to the
    version its library held) and runs of its own frozen program that met (``successes``: task to run names), and
    none entered any version of it. Those runs say nothing about the entry, and it is no success of it."""
    versions = [str(item["version"]) for item in entry.get("versions") or ()]
    if not versions:
        return {}
    current = str(entry.get("version") or next((str(item["version"]) for item in reversed(entry["versions"]) if item.get("published_at") or item.get("status") not in ("observed", "rejected")), versions[-1]))
    told: dict[str, dict[str, Any]] = {}
    tasks = {use["task"] for use in found} | set(offered or ())
    for task in sorted(tasks):
        met = [use for use in found if use["task"] == task and use["entered"] and use["met"]]
        now = sorted({use["run"] for use in met if use["version"] == current})
        before = sorted({use["run"] for use in met if use["version"] != current})
        entered = {use["run"] for use in found if use["task"] == task and use["entered"]}
        without = sorted(set((successes or {}).get(task) or ()) - entered) if task in (offered or {}) else []
        grade = (EvidenceGrade.REVERIFIED if now and before else EvidenceGrade.DIRECT if now else EvidenceGrade.INHERITED if before
                 else EvidenceGrade.NOT_EXERCISED if without else None)
        told[task] = {"grade": None if grade is None else str(grade), "runs_of_this_version_met": len(now), "runs_of_earlier_versions_met": len(before),
                      "from": sorted({str(use["kind"]) for use in met if (use["version"] == current) == bool(now)}), "successful_runs_not_entered": len(without)}
    return told


# ------------------------------------------------------------------------------------------------ the rule of verification
def verified_across_tasks(store: Any, params: Any, derived: Iterable[Any] | None = None) -> dict[str, dict[str, list[str]]]:
    """Entry -> exact version -> the tasks its verification rests on, as rule V says it (:func:`friday_one.curation.states.rule_v`).

    An entry is in it only while its derived state is a verified one (as :func:`friday_one.curation.states.counts` counts them:
    verified, or revised after it and still offered). Of its versions, those the rule verifies **on their own records**, in two
    tasks or more, the tasks by name: a version that stands on the one it inherits from is not named, and that earlier one is. ``store``: an open
    :class:`friday_one.curation.store.Store`; ``params``: the numbers the campaign registers (:class:`friday_one.curation.states.Params`);
    ``derived``: what :func:`friday_one.curation.states.derive_all` gave of this store, where the caller has it. Nothing is written."""
    from .curation import states

    told: dict[str, dict[str, list[str]]] = {}
    for item in states.derive_all(store, write=False, params=params) if derived is None else derived:
        if item.kind != "entry" or not (item.state in states.VERIFIED or (item.state == "revised" and item.substate != "withdrawn")):
            continue
        for version in store.entry(item.item)["versions"]:
            rule = states.rule_v(store, item.item, version["version"], params=params)
            if rule.ok and rule.standing == "exact" and len(rule.tasks) >= 2:
                told.setdefault(item.item, {})[str(version["version"])] = sorted(rule.tasks)
    return told


def _verified_in(store: Path) -> dict[str, dict[str, list[str]]]:
    """:func:`verified_across_tasks` of a store on disk, read from a copy (opening one makes its folder), by the numbers of 1.0."""
    from .curation import states
    from .curation.store import Store

    with tempfile.TemporaryDirectory(prefix="friday-one-facts-") as scratch:
        copy = Path(scratch) / "store"
        shutil.copytree(store, copy)
        return verified_across_tasks(Store(copy), states.Params())


# ------------------------------------------------------------------------------------------------ the store
def facts(store: Path | str, tasks: Sequence[str], *, offered_to: Mapping[str, Mapping[str, str]] | None = None,
          successes: Mapping[str, Sequence[str]] | None = None, verified: Mapping[str, Mapping[str, Sequence[str]]] | None = None) -> dict[str, Any]:
    """The whole reading. ``tasks``: the campaign's, in order. ``offered_to``: task to ``{entry: version}`` of the library
    it was authored with; ``successes``: task to the runs of its frozen programs that met; ``verified``:
    :func:`verified_across_tasks` of this store, read from the store when it is not given."""
    store = Path(store)
    verified = _verified_in(store) if verified is None else verified
    experiments = experiments_of(store)
    by_entry: dict[str, list[Experiment]] = defaultdict(list)
    for item in experiments:
        by_entry[item.entry].append(item)
    entries = []
    mislabelled = 0
    for entry in entries_of(store):
        rows, sources = rows_of(store, entry), sources_of(entry)
        mislabelled += sum(1 for row in rows if row.get("task") in sources and str(row.get("independence") or "source") != "source")
        found = uses(rows, sources)
        skill = entry.get("kind") == "skill"
        sides = {str(kind): _side([use for use in found if use["kind"] is kind], skill) for kind in ReuseKind}
        offered = {task: told[entry["id"]] for task, told in (offered_to or {}).items() if entry["id"] in told}
        entries.append({
            "entry": entry["id"], "name": entry.get("name"), "kind": entry.get("kind"), "source_tasks": sources, "reuse": sides,
            "replacement": {**experiments_by_outcome(by_entry[entry["id"]]), "items": [item.told() for item in by_entry[entry["id"]]]},
            str(UseFact.VERIFIED_ACROSS_TASKS): {version: list(where) for version, where in sorted((verified.get(entry["id"]) or {}).items())},
            "evidence_by_task": grades(entry, found, offered=offered, successes=successes),
            "derived_in": sorted({str(row["task"]) for row in rows if row.get("claim") == "derived"}),
        })
    return {"entries": entries, "replacement": experiments_by_outcome(experiments), "by_task": _by_task(entries, experiments, tasks),
            "rows_of_the_source_task_marked_as_another": mislabelled}


def _by_task(entries: Sequence[Mapping[str, Any]], experiments: Sequence[Experiment], tasks: Sequence[str]) -> dict[str, Any]:
    """Entries per task and fact, with the way of reuse in the key, and the replacement experiments of the task by their
    one outcome. No row of this table is the sum of two ways."""
    told: dict[str, Any] = {}
    for number, task in enumerate(tasks, 1):
        here = [item for item in experiments if item.task == task]
        counts: dict[str, Any] = {"task": task, "replacement_experiments": experiments_by_outcome(here)}
        for kind in ReuseKind:
            sides = [(entry, entry["reuse"][str(kind)]) for entry in entries]
            counts[str(kind)] = {
                "entries_entered": sorted(entry["entry"] for entry, side in sides if task in side["tasks_entered"]),
                "entries_entered_and_met": sorted(entry["entry"] for entry, side in sides if task in side["tasks_entered_and_met"]),
                **{f"skills_{fact}": sorted(entry["entry"] for entry, side in sides if task in ((side.get("planner") or {}).get(str(fact)) or {}).get("tasks", ()))
                   for fact in (UseFact.SELECTED, UseFact.STEP_OPENED, UseFact.ENTERED, UseFact.EFFECTS_CONFIRMED)},
            }
        told[f"T{number}"] = counts
    return told


# ------------------------------------------------------------------------------------------------ the four facts of a use, in words
_STANDING = {"shown": "shown: with it disabled the program did not meet", "not_shown": "not shown: with it disabled the program met all the same"}


def _reliance_words(told: Mapping[str, Any]) -> str:
    if told["standing"] in _STANDING:
        return f"{_STANDING[told['standing']]} ({told['experiment']})"
    return f"not made: {str(told['reason']).replace('_', ' ')} ({told['why']})"


def use_lines(records: Sequence[Mapping[str, Any]], T: Mapping[str, str]) -> list[str]:
    """The Markdown of :func:`friday_one.curation.reliance.facts_of_use`: a row for each skill, exact version and later task, the
    four facts in columns of their own; the functions, which no planner selects, counted by task. ``T``: task to ``T<k>``."""
    out = ["", "### What became of each entry in the final programs of later tasks", "",
           "Four facts, each with its own count, and none implies the next: the planner selected the skill; its execution was entered, and returned what the record says it returned; the effects it predicted were confirmed; and "
           "the program was shown to rely on it, which only a run of that program with the entry disabled can show. That an execution returned done is what it says of itself. A run with the entry disabled that was not made is a "
           "question left open, and no finding against the entry. An entry's verified state is none of these four: it is the rule's (its state is in the list of the library)."]
    skills = [one for one in records if one["kind"] == "skill"]
    others = [one for one in records if one["kind"] != "skill"]
    if not records:
        return [*out, "", "No library entry stood before a later task's final program."]
    if skills:
        out += ["", "| skill | exact version | later task | runs of its final program with this version | selected by the planner | execution entered | it returned | predicted effects confirmed | reliance |", "|---|---|---|---|---|---|---|---|---|"]
    for one in skills:
        runs, effects = one["runs"], one["effects"]
        back = ", ".join(f"{status.replace('_', ' ')} {count}" for status, count in one["returned"].items() if status != "steps" and count)
        out.append(f"| {one['entry']} | {one['version'][:12]} | {T.get(one['task'], one['task'])} | {runs['with_this_version']} of {runs['of_the_program']}, {runs['met']} met | "
                   f"{one['selected']['steps']} steps in {one['selected']['runs']} runs | {one['entered']['steps']} steps in {one['entered']['runs']} runs | {back or '-'} | "
                   + (f"{effects['confirmed']} of {effects['predicted']} ({effects['contradicted']} contradicted, {effects['open']} open)" if effects["predicted"] else "-") + f" | {_reliance_words(one['reliance'])} |")
    if others:
        out += ["", "Functions of the library, by later task (no planner selects one, and it predicts nothing); each by name in `learning.library.facts_of_use`:", "",
                "| later task | functions published before it, or entered by it | entered by its final program | of them in a run that met | reliance |", "|---|---|---|---|---|"]
    for task in sorted({one["task"] for one in others}, key=lambda name: (len(T.get(name, name)), T.get(name, name))):
        here = [one for one in others if one["task"] == task]
        stands = Counter(one["reliance"]["standing"] if one["reliance"]["standing"] in _STANDING else f"not made: {str(one['reliance']['reason']).replace('_', ' ')}" for one in here)
        out.append(f"| {T.get(task, task)} | {len(here)} | {sum(bool(one['entered']['runs']) for one in here)} | {sum(bool(one['runs']['met']) for one in here)} | "
                   + ", ".join(f"{name.replace('_', ' ')} {count}" for name, count in sorted(stands.items())) + " |")
    return out


__all__ = ["EvidenceGrade", "StartReading", "entries_of", "experiments_of", "facts", "grades", "reuse_kind", "rows_of", "sources_of", "use_lines", "uses", "verified_across_tasks"]
