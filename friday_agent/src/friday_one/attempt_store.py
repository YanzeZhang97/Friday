"""Every attempt of every run a campaign has on record, kept for the Host (Friday 1.0.1): a derived store of files.

    python -m friday_one.attempt_store DIR --out PLACE

**It decides nothing, and no role reads it.** The store is made from the tasks' logs, the runs' records and the Host's own
records of a run, which are only read; nothing is evaluated again, and every status, verdict and judgement is the one the run
recorded (:mod:`friday_one.attempt_reading`). It can be deleted and made anew at any time, and grown by a run it equals the store
made anew: a run's file is written again only when what it was made from changed, or the code that reads it (:func:`sources`). No planner, no stage, no tool and no text
of a role reads it (a test holds that): its only readers are this module and the campaign's report.

**Where it lies.** The report writes it beside itself (``attempts/`` of the report's folder), readable by its owner alone; a place
within the folders the campaign's roles, runs and library live in is refused (:func:`refused`). A role's process sees its own
workspace, the client and the system's files, and nothing else of the disk (:mod:`friday_agent.roles`): the report's folder is
bound to none.

**What is in it** (:func:`build`):

* ``runs/<run>.json``, one for each run of a program: where it came from and what the log says of it (class, start, verdict,
  validity, to which role it was handed, by which event and when), the program that ran and the identities and closures of its
  code (all read by the scheme the campaign credits by, ``evidence.identity_scheme``, under 3 with the declaration it ran under),
  what the Host did to it (a change of the scene, an entry disabled), the numbers its claims were handed, how it
  concluded, every opened step (:func:`friday_one.attempt_reading.attempts`, with the digest of the simulator's state at its
  opening and its units), every search (:func:`friday_one.attempt_views.census`) and the reading of the run as a whole;
* ``views.json``: the views (:mod:`friday_one.attempt_views`) for each set of runs: each class apart, ``all``, and the sets
  the campaign's options of the evidence could select, by the code that selects them (:func:`friday_one.applicability.admissible`);
  the runs by the word of their reading, and what else is counted of all;
* ``index.json``: every run with the digest of its file, and every run on the logs that is not in the store, with the reason.

**A run from a start the campaign holds out is never opened**, whatever its class: it is known by its class and its start's
registration, both in the log, and is listed by its name alone. An invalid run is kept with its reason and is in no view.
"""

from __future__ import annotations

import argparse
import dataclasses
import inspect
import json
import os
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_agent import outcomes, shared_calls

from friday_one import applicability, attempt_views, evidence_account, forms, methods
from friday_one import attempt_reading as reading

SCHEMA = 1
NAME = "attempts"  # the folder's, beside the report
INDEX, VIEWS, KEPT, RUNS = "index.json", "views.json", "kept.json", "runs"
WITHIN = ("run-root", "tasks", "conversations", "store", "episodes", "placed", "provenance", "services", "trees", "usage")  # of a campaign's folder: what its roles, its runs and its library use
NO_VERDICT = attempt_views.NO_VERDICT
HANDED_STEP = re.compile(r"(challenge|late)-\d+:handed(:.*)?")
GOES = "goes_to_the_actor"
OF_EVENT = {"actor_verdict": "actor", "proposer_trial_read": "proposer"}  # an event of the log by which the run it names was handed to that role
_STEP_ROW, _STEP = b'"record": "step"', re.compile(rb'"step": (\d+)')


# ------------------------------------------------------------------------------------------------ the logs
@dataclasses.dataclass
class _Run:
    """A run the logs say was done: what they say of it."""

    name: str
    outputs: Mapping[str, Any]
    source: Mapping[str, Any]
    told: dict[str, Any]


def _names(value: Any, runs: Iterable[str], at: str = "") -> Iterable[tuple[str, str]]:
    """The runs a value names, each with the field it is named in."""
    if isinstance(value, str):
        if value in runs:
            yield value, at
    elif isinstance(value, Mapping):
        for key, item in value.items():
            yield from _names(item, runs, f"{at}.{key}" if at else str(key))
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _names(item, runs, at)


def _handed(event: Mapping[str, Any], name: str) -> str | None:
    """The role an event of the log hands the run ``name`` to, by its own words; None where it hands it to none."""
    kind, step, outputs = event.get("kind"), str(event.get("step") or ""), event.get("outputs")
    if kind == "step_done" and isinstance(outputs, Mapping):
        run = outputs.get("run")
        if step.startswith("run:") and isinstance(run, Mapping) and run.get("name") == name:
            role = step.split(":")[1]
            return role if role in ("actor", "proposer", "curator") else None
        return "actor" if HANDED_STEP.fullmatch(step) and run == name else None
    if event.get("run") != name:
        return None
    return "actor" if event.get(GOES) is True else OF_EVENT.get(str(kind))


def _on_the_logs(campaign: Any) -> tuple[list[_Run], list[dict[str, Any]]]:
    """The runs of a program the logs say were done, in the order they were done, and those that are not read, each with its reason."""
    seeds, gates = applicability.held_out_seeds(campaign), applicability.gate_starts(campaign)
    logs = {k: evidence_account._log(Path(campaign.dir) / "tasks" / f"T{k}" / "events.jsonl") for k in range(1, len(campaign.tasks) + 1)}
    found: dict[str, _Run] = {}
    left: dict[str, dict[str, Any]] = {}
    for k, events in logs.items():
        for line, event in events:
            step, outputs = str(event.get("step") or ""), event.get("outputs")
            if event.get("kind") != "step_done" or not step.startswith("run:") or not isinstance(outputs, Mapping):
                continue
            which, held = evidence_account._class(step, outputs, seeds)
            run, start = (outputs.get(key) if isinstance(outputs.get(key), Mapping) else {} for key in ("run", "start"))
            name = str(run.get("name"))
            why = "held_out" if held else "evaluation" if which == "evaluation" else "no_run_of_a_program" if which is None else None if run.get("directory") else "the log names no record"
            if why is not None:
                if held:
                    found.pop(name, None)  # one event that says so is enough
                if held or name not in found:
                    left[name] = {"run": name, "task": k, "step": step, "why": why}
                continue
            if name in found or name in left:
                continue  # a run is what the logs say of it the first time
            found[name] = _Run(name=name, outputs=outputs, source={}, told={
                "run": name, "task": k, "class": which, "start": {"task": start.get("task", campaign.tasks[k - 1]), "seed": start.get("seed"), "scene": start.get("scene")},
                "log": {"task": k, "line": line, "step": step, "time": event.get("time")}})
    names, went = frozenset(found), {event["run"] for events in logs.values() for _line, event in events if event.get(GOES) is True and isinstance(event.get("run"), str)}
    for k, events in logs.items():
        for line, event in events:
            for name, field in dict.fromkeys(_names({key: value for key, value in event.items() if key not in ("kind", "step", "seq", "time")}, names)):
                told, at = found[name].told, {"event": event.get("kind"), "step": event.get("step"), "task": k, "line": line, "time": event.get("time")}
                role = _handed(event, name)
                if role is not None and not any(one["role"] == role and one["line"] == line and one["task"] == k for one in told.setdefault("handed", [])):
                    told["handed"].append({"role": role, **at})
                elif role is None and line != told["log"]["line"]:
                    told.setdefault("named_in", []).append({"field": field, **at})
    for run in found.values():
        for key in ("handed", "named_in"):
            run.told.setdefault(key, [])
        source = applicability.source_of(run.told["log"]["step"], run.outputs, handed=run.name in went, held_out=seeds)
        if source is not None and source["class"] in applicability.GATE_RUNS:
            source = {**source, applicability.GATE_SET: applicability.gate_set_of(run.outputs.get("start"), gates)}
        run.source = source or {"class": run.told["class"], "role": "host", "handed": None, "valid": run.outputs.get("valid") is True, applicability.HELD_OUT: False}
    return sorted(found.values(), key=lambda run: (run.told["log"]["time"] or 0.0, run.told["task"], run.told["log"]["line"])), sorted(left.values(), key=lambda one: (one["task"], one["run"]))


def _experiments(campaign: Any) -> dict[str, list[dict[str, Any]]]:
    """By run, the library's experiments that name it: ``{"experiment", "kind", "set", "entry", "name", "of"}`` (``of``: a skill or an operation)."""
    found: dict[str, list[dict[str, Any]]] = {}
    store = Path(campaign.dir) / "store"
    entries: dict[str, Mapping[str, Any]] = {}
    for path in sorted((store / "experiments").glob("*.json")) if (store / "experiments").is_dir() else ():
        experiment = json.loads(path.read_text(encoding="utf-8"))
        entry = str(experiment.get("entry"))
        if entry not in entries:
            held = store / "entries" / f"{entry}.json"
            entries[entry] = json.loads(held.read_text(encoding="utf-8")) if held.is_file() else {}
        for run in experiment.get("runs") or ():
            found.setdefault(str(run.get("run")), []).append({"experiment": experiment.get("id"), "kind": experiment.get("kind"), "set": run.get("set"), "entry": experiment.get("entry"),
                                                              "name": entries[entry].get("name"), "of": entries[entry].get("kind")})
    return found


# ------------------------------------------------------------------------------------------------ the program that ran
@dataclasses.dataclass(frozen=True)
class _Program:
    made: forms.FormalRun
    told: Mapping[str, Any]  # what the store says of it
    code: Mapping[str, Any]  # by skill: the identities of its step and claims, and the closures


def _read_program(session: Path, scheme: int) -> _Program:
    made = evidence_account._program(session)
    model = json.loads(made.model)
    of = applicability._identities(made.program, model, made.monitor, made.environment, scheme, made.declaration)

    def identity(record: Mapping[str, Any] | None) -> dict[str, Any]:
        return {key: (record or {}).get(key) for key in ("identity", "identity_basis")}

    def closure(skill: str, roots: Iterable[Any]) -> str:
        return forms._code(made.program, roots, scheme, made.declaration, skill)["identity"]

    code: dict[str, Any] = {}
    for skill, declared in forms._skills(model).items():
        checks = declared.get("checks") if isinstance(declared.get("checks"), Mapping) else {}
        conditions, effects = ([item for item in declared.get(key) or () if isinstance(item, Mapping) and isinstance(item.get("name"), str)] for key in ("conditions", "effects"))
        acts = [declared.get("execute"), model.get("observe"), checks.get("completion"), checks.get("deviation"), *(item.get("predict") for item in effects)]
        code[skill] = {"entry": of.entry(skill), "step": identity(of.claim(skill, applicability.STEP, applicability.AS_PREDICTED)),
                       "claims": {f"{kind}/{item['name']}": identity(of.claim(skill, kind, item["name"])) for kind, items in (("condition", conditions), ("effect", effects)) for item in items},
                       "closures": {"acts_and_judges": closure(skill, acts), "observe": closure(skill, [model.get("observe")]), "checks": {item["name"]: closure(skill, [item.get("check")]) for item in conditions}}}
    try:
        package = json.loads((session / "handover.json").read_text(encoding="utf-8")).get("package")
    except (OSError, ValueError):
        package = None
    version = reading.digest([made.program, made.model, None if made.monitor is None else list(made.monitor)])
    return _Program(made=made, code=code, told={"label": session.name, "version": version, "library": package})


def _session(run: _Run, summary: Mapping[str, Any]) -> Path | None:
    """The session that holds the program that ran: the log's, else (a practice run) the one whose program the Host's summary names."""
    bundle = run.outputs.get("bundle")
    if isinstance(bundle, Mapping) and bundle.get("session_dir"):
        return Path(bundle["session_dir"])
    program = reading._mapping(summary.get("plan")).get("program")
    return Path(program).parent.parent if isinstance(program, str) else None


def _states(host: Path, wanted: Iterable[int]) -> dict[int, str]:
    """The digest of the simulator's state after each of the ``wanted`` native steps, as the Host's record of the run holds it."""
    wanted, found = frozenset(wanted), {}
    try:
        with open(host / "host.jsonl", "rb") as stream:
            for line in stream:
                if _STEP_ROW in line and any(int(number) in wanted for number in _STEP.findall(line)):
                    row = json.loads(line)
                    if row.get("record") == "step" and row.get("step") in wanted:
                        found[row["step"]] = reading._mapping(reading._mapping(row.get("sim_state")).get("$array")).get("sha256")
    except (OSError, ValueError):
        return found
    return found


def _replaced(run: _Run, disabled: Sequence[Mapping[str, Any]], trace: reading.Trace, program: _Program | None, host: Path) -> tuple[list[Any], bool]:
    """The steps that ran what the Host had disabled, by its record: those of a disabled skill, and those in which its record of the
    calls shows a disabled operation entered. The second: whether that record is there, where one is needed."""
    skills = {one["name"] for one in disabled if one["of"] == "skill"}
    others = {one["name"] for one in disabled if one["of"] != "skill"}
    opened = [(row.get("index"), row.get("skill")) for row in trace.planner if row.get("kind") == "step_start"]
    entry = {} if program is None else {skill: (code["entry"] or {}).get("name") for skill, code in program.code.items()}
    steps = {index for index, skill in opened if skill in skills or entry.get(skill) in skills}
    if not others:
        return sorted(steps), True
    calls = shared_calls.read(host / "shared_calls.jsonl")
    for call in shared_calls.calls(calls):
        if call["function"] in others and isinstance(call.get("under"), Mapping):
            steps.add(call["under"].get("index"))
    return sorted(steps), calls is not None


# ------------------------------------------------------------------------------------------------ one run
def _document(run: _Run, campaign: Any, experiments: Sequence[Mapping[str, Any]], programs: dict[Path, Any], summary: Mapping[str, Any], scheme: int) -> dict[str, Any]:
    """What the store keeps of one run."""
    outputs, record, host = run.outputs, Path(run.outputs["run"]["directory"]), Path(campaign.run_root) / "host_only" / run.name
    valid, met = outputs.get("valid") is True, outputs.get("met")
    sets = list(dict.fromkeys(str(one["set"]) for one in experiments))
    disabled = [dict(one) for one in experiments if one["set"] == "disabled"]
    session = _session(run, summary)
    program, why = programs.get(session), []
    if isinstance(program, str) or program is None:
        why, program = ["the program was not read: " + (program or "no record names it")], None
    try:
        trace = reading.read_record(record)
    except (OSError, ValueError) as error:
        why.append(f"the record was not read: {type(error).__name__}")
        trace = reading.Trace(planner=(), acts=())
    word = summary.get("registered_change", outcomes._registered_change(summary.get("perturbation"))) or "none"
    change = forms.host_change(summary, trace.charged)
    steps, calls = _replaced(run, disabled, trace, program, host) if disabled else ([], True)
    if not calls:
        why.append("an operation was disabled and the run has no record of the calls")
    found = reading.attempts(trace, change=change, replaced=steps)
    native = {attempt["step"]: attempt["control_step"] + trace.charged for attempt in found if type(attempt["control_step"]) is int and type(trace.charged) is int}
    states = _states(host, {*native.values(), *(() if trace.charged is None else (trace.charged,))})
    code = None if program is None else program.code
    start, start_state = run.told["start"], states.get(trace.charged)

    def identity_of(skill: str) -> Any:
        told = ((code or {}).get(skill) or {"step": {"identity": None}})["step"]["identity"]
        return told if told is not None else ["not known", run.name, skill]

    registered = reading.units(found, start, identity_of)
    by_state = reading.units(found, ["state", start_state if start_state is not None else ["not known", run.name]], identity_of, change=[start["scene"], reading._mapping(change).get("kind")])
    rows = {kind: next((row for row in trace.planner if row.get("kind") == kind), None) for kind in ("start", "end", "conclusion")}
    numbers = None if rows["start"] is None else {
        "claims": {str(skill.get("name")): {part: {str(item.get("name")): item.get("reliability") for item in skill.get(part) or ()} for part in ("conditions", "effects")} for skill in rows["start"].get("skills") or ()},
        "handed": rows["start"].get("handed"), "evidence": rows["start"].get("evidence")}
    attempts = [{"id": forms.record_id(run.name, {"index": attempt["step"]}), **attempt, "state": states.get(native.get(attempt["step"])), "unit": unit, "unit_by_state": beside}
                for attempt, unit, beside in zip(found, registered, by_state, strict=True)]
    searches = attempt_views.census(trace, found)
    told = reading.run_reading(found, met) if valid and not why else None
    return {
        "schema": SCHEMA, "identity_scheme": scheme, **run.told, "sets": sets, "experiments": [dict(one) for one in experiments],
        "valid": valid, "invalid_reasons": list(summary.get("invalid_reasons") or ()) if not valid else [], "not_read": why,
        "verdict": dict(outputs["verdict"]) if isinstance(outputs.get("verdict"), Mapping) else NO_VERDICT, "met": met if type(met) is bool else None,
        "program": None if program is None else {**program.told, "bundle_hash": reading._mapping(outputs.get("run")).get("bundle_hash_ran")}, "code": code,
        "start_state": start_state, "change": {"registered": word, "label": reading._mapping(summary.get("perturbation")).get("label"), **{key: (change or {}).get(key) for key in ("kind", "after_step")}},
        "disabled": disabled, "numbers": None if numbers is None else {**numbers, "line": rows["start"]["line"], "sha256": reading.digest(numbers)},
        "concluded": {**dict(trace.ending or {}), **{kind: None if (row := rows[kind]) is None else {key: value for key, value in row.items() if key not in ("line", "step_index", "kind")} for kind in ("end", "conclusion")}},
        "record": {"path": str(record / "record.jsonl"), "sha256": trace.sha256}, "reading": told, "steps": len(found), "attempts": attempts, "searches": searches,
        "conditions": attempt_views.of_conditions(searches)}


# ------------------------------------------------------------------------------------------------ the sets and what is counted
def in_the_views(run: Mapping[str, Any]) -> bool:
    return run["valid"] and not run["not_read"]


def _sets(runs: Sequence[tuple[_Run, Mapping[str, Any]]]) -> list[dict[str, Any]]:
    """The sets of runs the views are taken of: ``{"set", "task", "runs"}``; ``task`` None: of every task."""
    classes: dict[str, list[str]] = {}
    for _run, told in runs:
        for name in (told["class"], *(f"{told['class']}:{one}" for one in told["sets"])):
            classes.setdefault(name, []).append(told["run"])
    found = [{"set": "all", "task": None, "runs": [told["run"] for _run, told in runs]}, *({"set": name, "task": None, "runs": names} for name, names in classes.items())]
    for task in dict.fromkeys(told["task"] for _run, told in runs):
        rows = [{"id": told["run"], "source": run.source} for run, told in runs if told["task"] == task]
        for sources in applicability.SOURCES:
            for accumulate, beside in applicability.ACCUMULATE.items():
                if accumulate != "given":  # runs of given programs are not in the store
                    kept = applicability.admissible(rows, sources=sources, beside=beside)["rows"]
                    found.append({"set": f"sources:{sources}" + ("" if accumulate == "none" else f"+{accumulate}"), "task": task, "runs": [row["id"] for row in kept]})
    return found


def _counted(runs: Sequence[tuple[_Run, Mapping[str, Any]]], scheme: int) -> dict[str, Any]:
    """``views.json``: of the runs that are in the views."""
    sets, views = _sets(runs), {}
    by_name: dict[str, list[dict[str, Any]]] = {}
    for row in attempt_views.rows(told for _run, told in runs):
        by_name.setdefault(row["run"]["run"], []).append(row)
    for one in sets:
        key = reading.digest(one["runs"])[:16]
        one["views"] = key if one["runs"] else None
        if one["runs"] and key not in views:
            views[key] = attempt_views.views([row for name in one["runs"] for row in by_name.get(name, ())])
    words: dict[str, dict[str, list[str]]] = {}
    failing: dict[str, dict[str, Any]] = {}
    marks: dict[str, dict[str, dict[str, int]]] = {}
    for _run, told in runs:
        if told["reading"] is not None:
            word = told["reading"]["word"]
            words.setdefault(told["class"], {}).setdefault(f"{word}, change not applied" if told["change"]["registered"] == "not_applied" else word, []).append(told["run"])
            if word == reading.MISSED_AS_PREDICTED:
                unit = [told["program"]["version"], told["start"]]
                failing.setdefault(reading.digest(unit), {"program": unit[0], "start": unit[1], "runs": []})["runs"].append(told["run"])
        for attempt in told["attempts"]:
            for mark, holds in (("set_aside", attempt["reading"]["why"]), ("own_error_words", attempt["own_error_words"] and attempt["reading"]["reading"] == reading.COUNTED), ("planner_raised", attempt["planner_raised"])):
                if holds:
                    of = marks.setdefault(mark, {}).setdefault(attempt["skill"], {})
                    of[str(holds)] = of.get(str(holds), 0) + 1
    states = [{"id": attempt["id"], "identity": attempt_views._identity(told, attempt, "step", reading.AS_PREDICTED)[0], "place": attempt["unit_by_state"]["place"],
               "first": told["attempts"][attempt["unit_by_state"]["first"]]["id"], "has_situation": attempt["unit_by_state"]["has_situation"], "outcome": attempt["reading"]["outcome"], "state": attempt["state"]}
              for _run, told in runs for attempt in told["attempts"]]
    return {"schema": SCHEMA, "identity_scheme": scheme, "sets": sets, "views": views, "runs": words, "failing_programs": list(failing.values()), "by_skill": marks,
            "not_begun": attempt_views.not_begun(told for _run, told in runs), "units_by_state": reading.marked(states)}


# ------------------------------------------------------------------------------------------------ the store
def refused(campaign: Any, place: Path | str) -> str | None:
    """Why the store may not lie in ``place``: it is within a folder of the campaign that a role, a run or the library uses; None: it may."""
    at = Path(place).resolve()
    for name in WITHIN:
        inside = (Path(campaign.dir) / name).resolve()
        if at == inside or inside in at.parents or at in inside.parents:
            return f"the store of the attempts is host-only: it does not lie in {inside}, where the campaign's roles, runs or library live"
    return None


def sources() -> str:
    """The digest of the code that reads a run into its file: every Python file of the packages that hold the functions a file is made
    by, ``friday_one`` and ``friday_agent``, each by its place in its package. Whole packages and no list of modules: what is read goes
    through imports made inside functions (the closures of a claim, the package a program was assembled with), and a list would
    miss the next one in silence. Too wide a digest costs one reading more of every run after a release; too narrow a one leaves
    a file of an older reading. A campaign's own tree is frozen, so within a campaign it does not change."""
    folders = sorted({Path(inspect.getfile(one)).resolve().parent for one in (_document, _read_program, reading.attempts, attempt_views.census, outcomes)})
    return reading.digest([[str(path.relative_to(folder.parent)), reading.hashlib.sha256(path.read_bytes()).hexdigest()] for folder in folders for path in sorted(folder.rglob("*.py"))])


def _write(path: Path, told: Any) -> str:
    text = json.dumps(told, indent=None, sort_keys=True, default=str, separators=(",", ":")) + "\n"
    beside = path.with_name(f".{path.name}.{os.getpid()}.writing")  # of this process alone: two reports may be written into one folder at once
    try:
        with open(os.open(beside, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(beside, path)
    finally:
        beside.unlink(missing_ok=True)  # there only when the writing failed
    return reading.hashlib.sha256(text.encode()).hexdigest()


def _load(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _stat(path: Path) -> list[int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return [stat.st_size, stat.st_mtime_ns]


def build(campaign: Any, place: Path | str) -> dict[str, Any]:
    """Make the store of ``campaign`` in ``place``, or grow the one that is there, and return its index.

    ``campaign``: what has the ``dir``, ``run_root``, ``tasks`` and ``raw`` of a :class:`friday_one.config.Campaign`; its files are only
    read. ``kept.json`` says what each run's file was made from: a run whose records, program and place in the logs are as they
    were is not read again by the code that read it (:func:`sources`), and is by any other. What is counted over runs is counted anew every time. ``index.json``: ``{"schema", "identity_scheme",
    "campaign", "runs": {run: {"file", "sha256", "task", "class", "in_the_views", "why"}}, "left_out": [{"run", "task", "step", "why"}],
    "views": {"file", "sha256"}, "attempts"}``."""
    why = refused(campaign, place)
    if why is not None:
        raise ValueError(why)
    place = Path(place)
    (place / RUNS).mkdir(parents=True, exist_ok=True)
    for folder in (place, place / RUNS):
        os.chmod(folder, 0o700)
    before, was = _load(place / KEPT), _load(place / INDEX)
    scheme, code = methods.value(campaign, "evidence.identity_scheme"), sources()
    found, left = _on_the_logs(campaign)
    experiments = _experiments(campaign)
    programs: dict[Path, Any] = {}
    texts: dict[Path, Any] = {}
    kept: dict[str, Any] = {}
    index: dict[str, Any] = {}
    told: list[tuple[_Run, Mapping[str, Any]]] = []
    for run in found:
        host = Path(campaign.run_root) / "host_only" / run.name
        summary = _load(host / "summary.json")
        session = _session(run, summary)
        if session is not None and session not in texts:
            texts[session] = {str(path.relative_to(session)): _stat(path) for folder in ("actor_out", "assembled") for path in sorted((session / folder).glob("*")) if path.is_file()} | {"handover.json": _stat(session / "handover.json")}
        of = reading.digest([SCHEMA, code, scheme, run.told, run.outputs, run.source, experiments.get(run.name), str(session), texts.get(session),
                             *(_stat(path) for path in (Path(run.outputs["run"]["directory"]) / "record.jsonl", host / "summary.json", host / "host.jsonl", host / "shared_calls.jsonl"))])
        file = f"{RUNS}/{run.name}.json"
        text = (place / file).read_bytes() if before.get(run.name, {}).get("of") == of and (place / file).is_file() else None
        if text is not None and reading.hashlib.sha256(text).hexdigest() == before[run.name]["sha256"]:
            document, sha256 = json.loads(text), before[run.name]["sha256"]
        else:
            if session is not None and session not in programs:
                try:
                    programs[session] = _read_program(session, scheme)
                except (OSError, ValueError) as error:
                    programs[session] = type(error).__name__
            document = json.loads(json.dumps(_document(run, campaign, experiments.get(run.name, ()), programs, summary, scheme), default=str))
            sha256 = _write(place / file, document)
        kept[run.name] = {"of": of, "sha256": sha256}
        index[run.name] = {"file": file, "sha256": sha256, "task": run.told["task"], "class": run.told["class"], "in_the_views": in_the_views(document),
                           "why": None if in_the_views(document) else "; ".join(document["not_read"]) or "invalid"}
        if in_the_views(document):
            told.append((run, document))
    for name, one in (was.get("runs") or {}).items():
        if name not in index and one.get("file") == f"{RUNS}/{name}.json":
            (place / one["file"]).unlink(missing_ok=True)  # a file of this store's own, of a run that is no longer to be read
    counted = _counted(told, scheme)
    index_told = {"schema": SCHEMA, "identity_scheme": scheme, "campaign": reading._mapping(campaign.raw).get("name"), "runs": index, "left_out": left,
                  "views": {"file": VIEWS, "sha256": _write(place / VIEWS, counted)}, "attempts": sum(document["steps"] for _run, document in told)}
    _write(place / INDEX, index_told)
    _write(place / KEPT, kept)
    return index_told


def beside_the_report(campaign: Any, folder: Path | str) -> dict[str, Any]:
    """The store beside a report written to ``folder``, and what the report says of it, in the part no role is given."""
    index = build(campaign, Path(folder) / NAME)
    return {"place": NAME, "runs": len(index["runs"]), "attempts": index["attempts"], "left_out": len(index["left_out"]), "index_sha256": reading.hashlib.sha256((Path(folder) / NAME / INDEX).read_bytes()).hexdigest()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.attempt_store", description=__doc__.split("\n\n")[0])
    parser.add_argument("dir")
    parser.add_argument("--out", required=True)
    given = parser.parse_args(argv)
    raw = json.loads((Path(given.dir) / "campaign.json").read_text(encoding="utf-8"))
    index = build(SimpleNamespace(dir=Path(given.dir), run_root=Path(given.dir) / "run-root", tasks=raw["tasks"], raw=raw), given.out)
    print(f"{len(index['runs'])} runs, {index['attempts']} attempts, {len(index['left_out'])} runs left out: {Path(given.out) / INDEX}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
