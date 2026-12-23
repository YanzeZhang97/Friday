"""The disabled-entry control of the independent route (rule V): which controls are owed, and from which start (Host).

Rule V's independent route (:mod:`.states`) counts a later task for a version when that task's own frozen program
entered the version in at least ``n_ind`` runs from at least two starts, each meeting completion and both principles,
**and** a Host run of that same program with the entry disabled does not meet (:meth:`friday_one.curation.gate.Gate.reliance`).
This module decides, from the store alone, which of those controls are owed and where each starts.

**The choice of the start is a function of the set of rows, never of their order** (Friday 1.0.1; register C-18). In
1.0 the control started where the first row listed had started and was passed over without a record when that start
could not be rebuilt; the first row of a program taken after a challenge is a challenge scene, which 1.0 could not
rebuild, so the usual order was the one that dropped the control. The rule here:

1. the candidates are the distinct starts of the version's ``met_with`` rows that read ``+`` from valid runs of the
   task's own frozen program (one program: the task's final one);
2. a start can be *rebuilt* when it is a plain seed start (``<task>/seed<n>``), or a registered case whose record the
   Host kept when it ingested the run (:func:`remember`: the task, the seed and the ``(label, case)`` of the scene, as
   the machine's log holds them; ``<store>/curation/starts.json``);
3. of those that can be rebuilt, the start from which the program met in the largest share of its valid runs with the
   entry on comes first (:func:`entry_on`): a program that also fails from a start with the entry on may fail from it
   with the entry disabled for a reason that is not the entry. So a start from which it always met is taken wherever one
   can be rebuilt, and where none can the control's own record says from how many of how many runs it met;
4. a start whose earlier control of the same program ended without an outcome (refused, not scored, not decided, no valid run) comes
   after the others: a start that gives nothing in one round gives way to another in the next. A start from which the
   program always met still comes before one it also failed from: what the control can show comes before how soon. Two
   controls of the version in the program that ended in the same way without an outcome are a replicated non-result
   (:func:`closed`): the control stands as not decided, with its endings, whatever other start there is, and nothing is run
   or owed until the version or the task's final program is another;
5. among equals, the plain seed start with the lowest seed; where there is none, the registered case with the smallest
   key; where no candidate can be rebuilt the control is told as ``no_eligible_start`` with the starts it found,
   and nothing runs.

A plain seed start comes before a case because it needs nothing but its number: it stays reproducible when a case's
registration is gone.

Nothing here runs an episode or is shown to a role; :func:`facts_of_use`, for the report alone, reads the public records of runs.
"""

from __future__ import annotations

import ast
import json
import os
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from fractions import Fraction
from pathlib import Path
from typing import Any

from . import store as st
from .adapter import start_key

FILE = "starts.json"
STATUS = ("owed", "no_eligible_start", "no_draft", "not_final_program", "cannot_run", "withdrawn", "closed")
"""What :func:`owed` says of a control: it can be run (``owed``); none of its starts can be rebuilt; the version has
no draft to disable; the program that entered the version is not the task's final one (read back only for that one);
the program was found not to link with this version disabled, which no later round finds otherwise; the entry was
withdrawn, so that no run is spent on what is no longer offered; it was begun twice and ended twice in the
same way without an outcome, and stands as not decided (:func:`closed`)."""


ENDED_WITHOUT = ("refused", "not_scored", "cannot_run", "not_decided")
"""Why a control that was begun has no outcome, as its experiment's ``readings`` keep it with the text of the reason
(:meth:`friday_one.curation.gate.Gate.reliance`): the machine did not run it; it ran and its scoring is not complete; the
program does not link with the entry disabled; the evaluation left open whether its run met. ``valid`` False there: no run of it was valid."""


def ended_without(experiment: Mapping[str, Any]) -> tuple[str, str] | None:
    """The status and the text of a control that has no outcome, or None when its record gives neither."""
    readings = experiment.get("readings") or {}
    return next(((status, str(readings[status])) for status in ENDED_WITHOUT if readings.get(status)), None)


CLOSED_AFTER = 2
"""How many controls of one version in one program end in the same way without an outcome before the control stands as not
decided. One may be an accident of its start; the second starts from another where the order of :func:`choose` has one, and what
gave nothing twice is not asked a third time."""


def endings(controls: Iterable[Mapping[str, Any]], version: str) -> list[dict[str, Any]]:
    """How the controls of ``version`` among ``controls`` (those on record of one entry in one program of one task) ended without
    an outcome: ``{start, ended, experiments}``, ``ended`` one of :data:`ENDED_WITHOUT` or ``no_valid_run``, by start and way of
    ending. A control whose record says neither (one of Friday 1.0, or one never finished) is no ending."""
    told: dict[tuple[str, str], list[str]] = {}
    for item in controls:
        if item["version"] != version or item.get("outcome") is not None:
            continue
        why = ended_without(item)
        ended = why[0] if why is not None else "no_valid_run" if (item.get("readings") or {}).get("valid") is False else None
        for start in ((item.get("starts") or {}).get("working") or ()) if ended is not None else ():
            told.setdefault((str(start), ended), []).append(str(item["id"]))
    return [{"start": start, "ended": ended, "experiments": sorted(found)} for (start, ended), found in sorted(told.items())]


def closed(controls: Iterable[Mapping[str, Any]], version: str) -> bool:
    """Whether :data:`CLOSED_AFTER` controls of ``version`` ended in the same way without an outcome, from whatever starts."""
    count: Counter[str] = Counter()
    for told in endings(controls, version):
        count[told["ended"]] += len(told["experiments"])
    return any(number >= CLOSED_AFTER for number in count.values())


def start_record(start: Any) -> dict[str, Any]:
    """A start as the machine's logs keep it: ``{task, seed, scene}`` (``scene``: ``[label, case]`` or None)."""
    scene = getattr(start, "scene", None)
    return {"task": str(start.task), "seed": int(start.seed), "scene": [str(scene[0]), str(scene[1])] if scene else None}


def known_starts(path: Path | str) -> dict[str, dict[str, Any]]:
    """The starts the Host kept (:func:`remember`), by key; empty when the file is not there (a 1.0 store has none)."""
    try:
        told = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(key): dict(value) for key, value in told.items() if isinstance(value, Mapping)} if isinstance(told, Mapping) else {}


def remember(path: Path | str, starts: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """Keep the record of every start of ``starts`` under its key (merged into the file; a key is written once and never
    changed, so the file is the same whatever the order the starts come in). Returns what the file holds."""
    path = Path(path)
    told = known_starts(path)
    added = False
    for start in starts:
        key = start_key(start)
        if key is None or key in told:
            continue
        told[key] = start_record(start)
        added = True
    if added:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(sorted(told.items())), indent=1, sort_keys=True) + "\n")
        os.replace(temporary, path)
    return told


def rebuild(key: Any, *, task: str, known: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any] | None:
    """The record of the start named ``key`` in ``task``, or None when the Host cannot state it: what the Host kept of
    it (``known``), else a plain seed start from its key. A registered case is rebuilt only from what was kept."""
    if not isinstance(key, str) or not key:
        return None
    kept = (known or {}).get(key)
    if isinstance(kept, Mapping) and kept.get("task") == task and type(kept.get("seed")) is int:
        scene = kept.get("scene")
        if scene is None:
            return {"task": task, "seed": int(kept["seed"]), "scene": None}
        if isinstance(scene, (list, tuple)) and len(scene) == 2:
            return {"task": task, "seed": int(kept["seed"]), "scene": [str(scene[0]), str(scene[1])]}
        return None
    prefix = f"{task}/seed"
    if key.startswith(prefix) and key[len(prefix):].isdigit():
        return {"task": task, "seed": int(key[len(prefix):]), "scene": None}
    return None


def entry_on(rows: Iterable[Mapping[str, Any]], ingested: Iterable[tuple[str, Mapping[str, Any]]]) -> dict[str, dict[str, Any]]:
    """Start -> ``{met, runs, always}``: of the valid runs of one program with an entry on, how many met. ``rows``: the
    entry's ``met_with`` rows of that program, whatever they read; ``ingested``: the runs of the program as the Host
    entered them, by name, those in which the entry did not run included (the program ran from that start all the same).
    A run whose reading is undetermined is one that did not meet."""
    told: dict[str, tuple[str, bool]] = {}
    for name, info in ingested:
        if info.get("valid") is True and info.get("start") is not None:
            told[str(name)] = (str(info["start"]), info.get("met") is True)
    for row in rows:
        if row.get("start") is not None:
            told[str(row["run"])] = (str(row["start"]), (row.get("detail") or {}).get("met") is True or row["polarity"] == "+")
    counts: dict[str, dict[str, Any]] = {}
    for start, met in told.values():
        count = counts.setdefault(start, {"met": 0, "runs": 0})
        count["runs"] += 1
        count["met"] += int(met)
    return {start: {**count, "always": count["met"] == count["runs"]} for start, count in counts.items()}


def _library(package: Path | None) -> tuple[dict[str, list[str]], dict[str, set[str]], dict[str, Any]]:
    """What a library package holds, by name: the statements that bind it (as code), what they read, and the catalog. What
    binds no name (the imports, a bare statement) is kept under the empty name."""
    from friday_agent import skill_package

    from . import lift

    source = (lift.library_source(package) if package is not None else None) or ""
    model = None if package is None else package / lift.MODEL_FILE
    held: dict[str, list[str]] = {}
    reads: dict[str, set[str]] = {}
    for node in ast.parse(source).body:
        for name in (() if lift._is_import(node) else skill_package._binds(node)) or ("",):
            held.setdefault(name, []).append(ast.unparse(node))
            reads.setdefault(name, set()).update(lift._reads(node))
    catalog = (json.loads(model.read_text(encoding="utf-8")).get("skills") or ()) if model is not None and model.is_file() else ()
    return held, reads, {str(skill.get("name")): skill for skill in catalog}


def other_entries(bundle: Path | str, program: Any, repaired: Any) -> list[str]:
    """What a regression's bundle of a task's own program holds otherwise than the library the program was frozen with,
    besides the entry whose repaired version (``repaired``, a :class:`friday_one.curation.lift.Draft`) it was linked with:
    the names of functions, values and skills that are new, gone or not the same, and of those that reach code that is not
    the same. Empty: the run is one of the task's program, in which nothing but that entry is another (Friday 1.0.1).

    Read as strictly as it can be: a name that was only added counts; so does an entry that calls the repaired one, whose
    own version is another by that; and a skill of the catalog is compared whole, its texts and records included."""
    from . import lift

    before, _reads, skills_before = _library(None if program.package is None else Path(program.package))
    now, reads, skills = _library(Path(bundle) / lift.PACKAGE_DIR)
    mine = {*repaired.bound(), repaired.name}
    changed = {name for name in {*before, *now} if before.get(name) != now.get(name)}
    reach, waiting = set(changed), True
    while waiting:
        more = {name for name, read in reads.items() if name not in reach and read & reach}
        reach |= more
        waiting = bool(more)
    found = reach - mine
    for name in {*skills_before, *skills} - {repaired.name}:
        if skills_before.get(name) != skills.get(name) or set(lift.skill_functions(skills[name])) & reach:
            found.add(name)
    return sorted(name or "(what binds no name)" for name in found)


def _order(item: tuple[str, dict[str, Any]]) -> tuple[int, int, str]:
    key, record = item
    return (0, int(record["seed"]), key) if record["scene"] is None else (1, 0, key)


def choose(keys: Iterable[Any], *, task: str, known: Mapping[str, Mapping[str, Any]] | None = None, on: Mapping[str, Mapping[str, Any]] | None = None,
           fruitless: Mapping[str, int] | None = None) -> dict[str, Any] | None:
    """The start a control is run from, of the starts ``keys`` (a set: their order and repetitions count for nothing): one
    from which the program always met with the entry on before one it also failed from (``on``: :func:`entry_on`; a start it
    does not name counts as one it always met from); then the one with the fewest earlier controls without an outcome
    (``fruitless``: start -> how many); then the one it met from in the largest share of its runs; then the plain seed
    start with the lowest seed, else the registered case with the smallest key. None where none can be rebuilt."""
    found = {}
    for key in keys:
        record = rebuild(key, task=task, known=known)
        if record is not None:
            found[str(key)] = record
    if not found:
        return None

    def missed(key: str) -> Fraction:
        count = (on or {}).get(key) or {"met": 1, "runs": 1}
        return Fraction(int(count["runs"]) - int(count["met"]), int(count["runs"]))

    key, record = min(found.items(), key=lambda item: (missed(item[0]) > 0, int((fruitless or {}).get(item[0], 0)), missed(item[0]), _order(item)))
    return {"key": key, "start": record}


NOT_FINAL = {
    "superseded": "an earlier program of the task: only a task's final program is read back",
    "no_final_program": "the task has no final program on record",
    "relinked": "a regression linked the task's final program again, and besides this entry its library is not the one the program was frozen with",
}
"""Why the program that entered a version is not the task's final one (``cause`` of a ``not_final_program``)."""


def _not_final(entry: Mapping[str, Any], rows: Iterable[Mapping[str, Any]], ingested: Mapping[str, Mapping[str, Any]], final: str | None) -> dict[str, Any]:
    """The cause, and for a program a regression linked again the names of what else differs in its library."""
    told = [link for row in rows if (link := (ingested.get(str(row["run"])) or {}).get("relinked")) and link.get("of") == final]
    if told:
        others = sorted({name for link in told for name in link.get("others") or ()} | {str(link["name"]) for link in told if link.get("entry") != entry["id"]})
        more = f" and {len(others) - 5} more" if len(others) > 5 else ""  # a library grows by every task: all of them are in `others`
        return {"cause": "relinked", "others": others, "why": f"{NOT_FINAL['relinked']}: {', '.join(others[:5])}{more}"}
    cause = "no_final_program" if final is None else "superseded"
    return {"cause": cause, "why": NOT_FINAL[cause]}


def finals_of(store: st.Store) -> dict[str, str | None] | None:
    """Task -> the bundle hash of its final program, as the Host's rounds keep them; None where the store keeps none."""
    try:
        told = json.loads((Path(store.dir) / "curation" / "finals.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return _hashes(told)


def _hashes(finals: Mapping[str, Any]) -> dict[str, str | None]:
    return {str(task): (told.get("bundle_hash") if isinstance(told, Mapping) else told) for task, told in dict(finals).items()}


def of_program(experiments: Iterable[Mapping[str, Any]], eid: str, task: str, program: str) -> list[Mapping[str, Any]]:
    """The controls on record of an entry in one program of one task."""
    return [item for item in experiments if item["kind"] == "reliance" and item["entry"] == eid and item["task"] == task and str(item.get("program")) == program]


def unable(*, version: str, task: str, program: str, keys: Iterable[Any], final: str | None, known: Mapping[str, Mapping[str, Any]], has_draft: Callable[[str], bool] | None,
           controls: Iterable[Mapping[str, Any]], withdrawn: bool = False) -> tuple[str, str] | None:
    """Why the Host cannot make the control of ``version`` in ``program``: a status of :data:`STATUS` and its text, or None
    where it can. ``keys``: the starts the program met from; ``final``: the task's final program; ``controls``: those on
    record of the entry in this program (:func:`owed` and :mod:`friday_one.curation.states` ask it alike)."""
    if final != program:
        return "not_final_program", NOT_FINAL["no_final_program" if final is None else "superseded"]
    if withdrawn:
        return "withdrawn", "the entry was withdrawn"
    if has_draft is not None and not has_draft(version):
        return "no_draft", "the version has no draft the Host can disable"
    controls = list(controls)
    unlinked = sorted(ended[1] for item in controls if item["version"] == version and item.get("outcome") is None and (ended := ended_without(item)) is not None and ended[0] == "cannot_run")
    if unlinked:
        return "cannot_run", unlinked[0]
    if closed(controls, version):
        return "closed", ("not decided: two controls of this version in this program ended in the same way without an outcome. No other is begun until the entry's version "
                          "or the task's final program is another")
    if choose(keys, task=task, known=known) is None:
        return "no_eligible_start", "none of the starts the program met from can be rebuilt: no plain seed start, and no registered case the Host kept the record of"
    return None


def _standing(store: st.Store, entry: Mapping[str, Any], version: str, experiments: list[dict[str, Any]]) -> set[str]:
    """``version``; and, under the option that reuses such a run (:func:`friday_one.curation.states.later_controls_carry`), those
    it inherits from whose controls say of it what they say of them (:func:`friday_one.curation.states.controls_stand`)."""
    from . import states

    if not states.later_controls_carry(experiments, entry["id"], version):
        return {version}
    before = {item["version"]: item.get("inherits") for item in entry["versions"]}
    lineage, earlier = {version}, before.get(version)
    while earlier and earlier not in lineage:
        lineage.add(earlier)
        earlier = before.get(earlier)
    return {version, *states.controls_stand(store, entry, version, sorted(lineage - {version}), experiments=experiments)} if len(lineage) > 1 else {version}


def owed(store: st.Store, *, n_ind: int, finals: Mapping[str, Any] | None = None, known: Mapping[str, Mapping[str, Any]] | None = None,
         has_draft: Callable[[str], bool] | None = None, entries: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """The reliance controls rule V waits on, one record per (entry, current version, task, program): a later task's own frozen program entered the version in at least ``n_ind`` met runs from
    two starts, and no control of that program with an outcome is on record.

    ``finals``: task -> the bundle hash of its final program (a mapping, or a mapping of records with ``bundle_hash``);
    None reads ``<store>/curation/finals.json``. Only a task's final program is read back. ``known``: the starts the
    Host kept (None reads ``<store>/curation/starts.json``). ``has_draft``: whether a version has a draft to disable
    (None: every version has). ``entries``: the entries asked about (None: every one).

    A run of a regression that ran a task's final program with nothing but the repaired entry changed is one of that
    program, for that entry (:func:`other_entries`; its rows name it so); with anything else changed too it is a run of
    another program, and the ``cause`` says so (:data:`NOT_FINAL`, with the names in ``others``).

    The controls of the tasks' final programs come first, then those of the other programs, each in the order of (task,
    program, entry); :func:`in_short` puts those of the superseded ones on one line.

    Each record: ``entry, version, task, program, runs, starts`` (the keys, sorted), ``start`` (the key chosen, or
    None), ``start_record``, ``entry_on`` (of the start chosen, :func:`entry_on`), ``status`` (one of :data:`STATUS`) and
    ``why``; one that is ``closed`` holds its ``endings`` (:func:`endings`). The records are the same for every order of the
    same rows."""
    final_of = _hashes(finals) if finals is not None else finals_of(store) or {}
    kept = known_starts(Path(store.dir) / "curation" / FILE) if known is None else known
    experiments = store.experiments()
    ingested = store.ingested()
    entered: dict[tuple[str, ...], list[tuple[str, Mapping[str, Any]]]] = {}  # the runs of a program; and those with one version of one entry in place of its own
    for name, info in ingested.items():
        if info.get("program_role") == "own_frozen" and info.get("set") != "disabled":
            entered.setdefault((str(info.get("task")), str(info.get("program"))), []).append((name, info))
            link = info.get("relinked")
            if link and not link["others"]:
                entered.setdefault((str(info.get("task")), str(link["of"]), str(link["entry"]), str(link["version"])), []).append((name, info))
    found: list[dict[str, Any]] = []
    for entry in store.entries() if entries is None else [store.entry(eid) for eid in entries]:
        current = store.current_version(entry["id"])
        if current is None:
            continue
        version = current["version"]
        standing = _standing(store, entry, version, experiments)
        sources = set(entry.get("source_tasks") or ())
        by: dict[tuple[str, str], list[dict[str, Any]]] = {}
        every: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for row in store.rows(entry["id"], version):
            if row["program_role"] == "own_frozen" and row["claim"] == "met_with" and row["task"] not in sources:
                every.setdefault((row["task"], str(row.get("program"))), []).append(row)
                if store.effective_polarity(row) == "+":
                    by.setdefault((row["task"], str(row.get("program"))), []).append(row)
        for (task, program), rows in by.items():
            keys = sorted({str(row.get("start")) for row in rows if row.get("start") is not None})
            if len({row["run"] for row in rows}) < int(n_ind) or len({row.get("start") for row in rows}) < 2:
                continue
            # A control is of the exact version, as in 1.0; under ``curator.disabled_run: on_record`` that of a version this
            # one inherits from stands too where the two disabled bundles are the same program
            # (:func:`friday_one.curation.states.controls_stand`). It is of one task, as rule V reads it: of a program two
            # tasks share, each owes its own.
            controls = of_program(experiments, entry["id"], task, program)
            if any(item["version"] in standing and item.get("outcome") is not None for item in controls):
                continue
            record = {"entry": entry["id"], "version": version, "task": task, "program": program, "runs": len({row["run"] for row in rows}), "starts": keys,
                      "start": None, "start_record": None, "entry_on": None}
            stopped = unable(version=version, task=task, program=program, keys=keys, final=final_of.get(task), known=kept, has_draft=has_draft, controls=controls,
                             withdrawn=bool(entry.get("withdrawn")))
            if stopped is not None:
                more = (_not_final(entry, rows, ingested, final_of.get(task)) if stopped[0] == "not_final_program" else
                        {"endings": endings(controls, version)} if stopped[0] == "closed" else {})
                found.append({**record, "status": stopped[0], "why": stopped[1], **more})
                continue
            # The program's own runs are runs of this version where its library holds it (where one of them entered it).
            holds = any((ingested.get(str(row["run"])) or {}).get("program", program) == program for row in every[(task, program)])
            on = entry_on(every[(task, program)], [*(entered.get((task, program), ()) if holds else ()), *entered.get((task, program, entry["id"], version), ())])
            nothing = Counter(str(start) for item in controls if item.get("outcome") is None for start in (item.get("starts") or {}).get("working") or ())
            chosen = choose(keys, task=task, known=kept, on=on, fruitless=nothing)
            found.append({**record, "start": chosen["key"], "start_record": chosen["start"], "entry_on": on.get(chosen["key"]), "status": "owed", "why": ""})
    return sorted(found, key=lambda item: (item["status"] == "not_final_program", store.task_index(item["task"]), item["program"], item["entry"], item["version"]))


def in_short(lines: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The account as a step of the round keeps it: every line as it is but those of superseded programs, which no later round
    can make and which are most of a long campaign's. These are one line at the end, with their ``count`` and each of them
    named in ``controls``."""
    lines = [dict(line) for line in lines]
    old = [line for line in lines if line.get("cause") == "superseded"]
    if not old:
        return lines
    return [*(line for line in lines if line.get("cause") != "superseded"), {
        "status": "not_final_program", "cause": "superseded", "why": NOT_FINAL["superseded"], "count": len(old),
        "controls": [{key: line[key] for key in ("entry", "version", "task", "program")} for line in old]}]


# ------------------------------------------------------------------------------------ the four facts, for the report
STEPS_OF_THE_ACCOUNT = ("curate:host:after", "curate:host:follow")
RETURNED = ("done", "failed", "cancelled")  # the status of a planner's execution (friday_agent.isolation.planner)
NOT_MADE = {
    "not_entered": "no run of the task's final program entered this version",
    "not_met": "no run of the task's final program that entered this version met",
    "runs_short": "the task's final program met with this version in fewer runs, or from fewer starts, than the rule asks before a run with the entry disabled is owed",
    "not_current": "the version is not the entry's current one, and the Host makes the run for the current one only",
    "budget": "the round had no episode left for it",
    "not_started": "the round did not start it",
    "no_valid_run": "it was begun, and none of its runs was valid",
    "left_over": "it is still owed: no round has made it, and none has said why",
}
"""Why no run with the entry disabled has an outcome, besides the statuses of the account (:data:`STATUS` but ``owed``) and of a
control that ended with nothing (:data:`ENDED_WITHOUT`), whose own text is told."""


def told_in(campaign: Path | str) -> list[dict[str, Any]]:
    """The lines of the accounts of a campaign's rounds (``reliance_owed`` of :data:`STEPS_OF_THE_ACCOUNT`), in the order of its
    tasks and of their logs; none for a campaign of 1.0. Read from ``tasks/T<k>/events.jsonl``."""
    lines: list[dict[str, Any]] = []
    for log in sorted((Path(campaign) / "tasks").glob("T*/events.jsonl"), key=lambda path: int(path.parent.name[1:])):
        for text in st._whole_lines(log):
            if '"reliance_owed"' in text and (event := json.loads(text)).get("kind") == "step_done" and event.get("step") in STEPS_OF_THE_ACCOUNT:
                lines.extend(dict(line) for line in (event.get("outputs") or {}).get("reliance_owed") or ())
    return lines


def _returned(run_root: Path | str | None, run: str) -> dict[Any, dict[str, Any]]:
    """Planner's step -> the status its execution returned, from the run's public record, with the file and the row that say so."""
    from friday_agent.run import PLANNER_EVENT

    path = None if run_root is None else Path(run_root) / "public" / run / "record.jsonl"
    if path is None or not path.is_file():
        return {}
    told = {}
    with path.open(encoding="utf-8") as stream:
        for text in stream:
            if PLANNER_EVENT not in text:
                continue
            row = json.loads(text)
            planner = row.get("planner")
            if row.get("event") == PLANNER_EVENT and isinstance(planner, Mapping) and planner.get("kind") == "step":
                execution = planner.get("execution") if isinstance(planner.get("execution"), Mapping) else {}
                told[planner.get("index")] = {"status": execution.get("status"), "reason": execution.get("reason"), "file": f"public/{run}/record.jsonl", "seq": row.get("seq")}
    return told


def facts_of_use(store: st.Store, *, n_ind: int, told: Iterable[Mapping[str, Any]] = (), run_root: Path | str | None = None,
                 has_draft: Callable[[str], bool] | None = None) -> list[dict[str, Any]]:
    """What the records hold of every entry in every later task's final program: four facts, each with its own counts and
    none read from another (HOST-ONLY; for the report). A pure function of the store, of ``told`` (:func:`told_in`) and of the
    public records under ``run_root``; what any of them does not hold is told as not on record.

    One record per (entry, exact version, task). The tasks: those after the entry's first source task that have a final
    program, any other whose own program left a row of the entry, and none it was made from. The versions: the current
    one, and each other one the final program ran with. An entry with no published version and no such run has no record.

    - ``entry, name, kind, version, current, withdrawn, task, program`` (None: the task has no final program);
    - ``runs``: ``of_the_program`` (valid runs of the final program), ``with_this_version`` (those that left a row of the
      version), ``met`` and ``starts`` (of the latter: how many met, and from how many starts they did);
    - ``selected``: ``{runs, steps}``, the planner selected it; ``entered``: ``{runs, steps}``, its ``execute`` was entered;
    - ``returned``: over the steps entered, how many returned each status of :data:`RETURNED` and how many have none on
      record (``not_on_record``), and in ``steps`` each with ``run, step, status, reason, file, seq``: the ledger holds no
      status, so it is read from the run's public record at that row. ``returned_success``: ``{steps, of}``, those that
      returned ``done`` of the steps entered. That it returned ``done`` is what the execution says of itself, not that an
      effect came;
    - ``effects``: over the steps entered, ``{confirmed, predicted, contradicted, open}`` and ``steps_all_confirmed`` of
      ``steps``;
    - ``reliance``: ``standing`` ``shown`` (a run of the program with the entry disabled did not meet), ``not_shown`` (it met
      all the same) or ``not_made``, with ``experiment``, ``outcome``, ``entry_on`` or, where none has an outcome, ``reason``
      (:data:`NOT_MADE`, :data:`STATUS`, :data:`ENDED_WITHOUT`), ``why`` and for ``not_final_program`` ``cause`` and ``others``.

    For a function (not a skill of the catalog) ``selected``, ``returned``, ``returned_success`` and ``effects`` are None: a planner
    selects none, opens no step of it and predicts no effect; ``entered`` counts runs alone (``steps`` None)."""
    from . import evidence

    finals = finals_of(store) or {}
    experiments = store.experiments()
    account = owed(store, n_ind=n_ind, has_draft=has_draft)
    last: dict[tuple[str, ...], Mapping[str, Any]] = {}
    for line in told:
        if "controls" not in line:
            last[tuple(str(line.get(key)) for key in ("entry", "version", "task", "program"))] = line
    runs_of: dict[tuple[str, str], dict[str, Mapping[str, Any]]] = {}
    for name, info in store.ingested().items():
        if info.get("program_role") == "own_frozen" and info.get("set") != "disabled" and info.get("valid") is True:
            runs_of.setdefault((str(info.get("task")), str(info.get("program"))), {})[name] = info
    records: dict[str, dict[Any, dict[str, Any]]] = {}
    found = []
    for entry in store.entries():
        eid, skill, sources = entry["id"], entry["kind"] == "skill", set(entry.get("source_tasks") or ())
        latest = store.current_version(eid) or {}
        now, published = latest.get("version"), latest.get("status") == "published"
        facts = {}
        for version in (item["version"] for item in entry["versions"]):
            rows = [row for row in store.rows(eid, version) if row["claim"] != "derived"]  # code the program wrote itself that is like the entry's is evidence of nothing
            facts[version] = [fact for fact in evidence.run_facts(store, eid, version, rows=rows).values() if fact["program_role"] == "own_frozen" and fact["valid"] is not False]
        first = min((store.task_index(task) for task in sources), default=-1)
        tasks = ({task for task in finals if store.task_index(task) > first} if published else set()) | {fact["task"] for of_version in facts.values() for fact in of_version}
        for task in sorted(tasks - sources, key=store.task_index):
            program = finals.get(task)
            for version, of_version in facts.items():
                mine = [fact for fact in of_version if fact["task"] == task and fact["program"] == program and program is not None]
                if not mine and not (version == now and published):
                    continue
                own = runs_of.get((task, str(program)), {})
                met = [fact for fact in mine if fact["met"] is True and fact["entered"] is True]
                steps = sorted(({"run": fact["run"], **step} for fact in mine for step in fact.get("steps") or ()), key=lambda step: (step["run"], str(step["step"])))
                ran = [step for step in steps if step["entered"]]
                record: dict[str, Any] = {
                    "entry": eid, "name": entry["name"], "kind": entry["kind"], "version": version, "current": version == now, "withdrawn": bool(entry.get("withdrawn")), "task": task, "program": program,
                    "runs": {"of_the_program": len({*own, *(fact["run"] for fact in mine)}), "with_this_version": len(mine), "met": len(met), "starts": len({fact["start"] for fact in met} - {None})},
                    "selected": {"runs": sum(fact["selected"] is True for fact in mine), "steps": sum(bool(step.get("selected")) for step in steps)} if skill else None,
                    "entered": {"runs": sum(fact["entered"] is True for fact in mine), "steps": len(ran) if skill else None},
                    "returned": None, "returned_success": None, "effects": None,
                }
                if skill:
                    for run in {step["run"] for step in ran} - set(records):
                        records[run] = _returned(run_root, run)
                    nothing = {"status": None, "reason": None, "file": None, "seq": None}
                    back = [{"run": step["run"], "step": step["step"], **records[step["run"]].get(step["step"], nothing)} for step in ran]
                    count = Counter(step["status"] if step["status"] in RETURNED else "not_on_record" for step in back)
                    effects = [word for step in ran for word in step["effects"]]
                    record.update(
                        returned={**{status: count[status] for status in (*RETURNED, "not_on_record")}, "steps": back}, returned_success={"steps": count["done"], "of": len(ran)},
                        effects={"confirmed": effects.count("+"), "predicted": len(effects), "contradicted": effects.count("-"), "open": len(effects) - effects.count("+") - effects.count("-"),
                                 "steps_all_confirmed": sum(bool(step["effects"]) and set(step["effects"]) == {"+"} for step in ran), "steps": len(ran)})
                line = next((item for item in account if (item["entry"], item["version"], item["task"], item["program"]) == (eid, version, task, program)), None)
                others = [item for item in account if (item["entry"], item["version"], item["task"]) == (eid, version, task) and item["status"] == "not_final_program"]
                record["reliance"] = _shown(of_program(experiments, eid, task, str(program)), _standing(store, entry, version, experiments)) or {
                    "standing": "not_made", "experiment": None, "outcome": None, "entry_on": None,
                    **_not_made(line, others, last.get((eid, version, task, str(program))), of_program(experiments, eid, task, str(program)), current=version == now,
                                entered=bool(record["entered"]["runs"]), met=bool(met))}
                found.append(record)
    return found


def _shown(controls: Iterable[Mapping[str, Any]], standing: set[str]) -> dict[str, Any] | None:
    """What the controls that stand for a version show, as rule V reads them: one that did not meet is enough."""
    ended = [item for item in controls if item["version"] in standing and item.get("outcome") in ("met", "not_met")]
    if not ended:
        return None
    told = next((item for item in ended if item["outcome"] == "not_met"), ended[-1])
    return {"standing": "shown" if told["outcome"] == "not_met" else "not_shown", "experiment": told["id"], "outcome": told["outcome"], "entry_on": (told.get("readings") or {}).get("entry_on"),
            "reason": None, "cause": None, "others": None, "why": None}


def _not_made(line: Mapping[str, Any] | None, others: list[Mapping[str, Any]], told: Mapping[str, Any] | None, controls: Iterable[Mapping[str, Any]], *, current: bool, entered: bool,
              met: bool) -> dict[str, Any]:
    """Why no control of the final program has an outcome. ``line``: the account's of this program; ``others``: those of the task's
    other programs; ``told``: the last line a round wrote of it; ``controls``: those begun of it."""
    def because(reason: str, why: str | None = None, cause: str | None = None, names: Any = None) -> dict[str, Any]:
        return {"reason": reason, "cause": cause, "others": names, "why": why or NOT_MADE[reason]}

    if not current:
        return because("not_current")
    if line is not None and line["status"] != "owed":
        return because(line["status"], line["why"], line.get("cause"), line.get("others"))
    if line is not None:
        if told is not None and str(told["status"]).startswith("not_started"):
            return because("budget" if told["status"].endswith(":budget") else "not_started", told.get("why"))
        begun = [item for item in controls if item.get("outcome") is None and item["version"] == line["version"]]
        if not begun:
            return because("left_over")
        ended = ended_without(begun[-1])
        return because("no_valid_run") if ended is None else because(*ended)
    if met:
        return because("runs_short")
    if others:
        named = next((item for item in others if item.get("cause") == "relinked"), others[0])
        return because("not_final_program", named["why"], named.get("cause"), named.get("others"))
    return because("not_met" if entered else "not_entered")
