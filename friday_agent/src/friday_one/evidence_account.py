"""The evidence of every claim of every program a campaign has on record, by group of runs and by kind (Friday 1.0.1, track J).

A submission is given its evidence once, when it is made: what the runs after it show of its claims is in the records and
was in no account. :func:`account` makes that account from the logs and the records alone, for a report. **It is host-only
and decides nothing**: no stage, no tool and no text of a role reads it (a test holds that), nothing is written, and the
rules by which evidence is handed to a planner or listed for an Actor are elsewhere (:mod:`friday_one.applicability`).

**The programs**: every submission of the Actor, the program each task ended with, and each program linked anew for the
final verification. **Their claims**: every precondition and predicted effect of the declaration, by its identity
(the scheme of the campaign's ``evidence.identity_scheme``): a run counts for a claim when the claim had this identity in the program that
ran, whichever program or task that was. A skill taken from the library by reference has the claims of the package, under
the package's own identity (:func:`friday_one.forms.package_claims`: read on the files of the package alone, with no program
of a task, no monitor and no framework). Read on the program that takes it, it would be another claim with every
submission: the closure of a skill that writes to a log of the operator's kit takes in every function of the task that
does. Where the task's part of the program sets or stores into a name of the package that the skill needs, or reads a table
of it that the skill reads, what ran is not known to be the package's skill: its claims then have the identity they have in
that program (``library.read_on``: ``package`` or ``program``). An instance of a schema has the claims of its entry as
:func:`friday_one.applicability.ledger` reads them. A run counts for either in the version of the entry it executed.

**The groups** (:data:`GROUPS`), and in each the classes of run apart:

* ``learning``: the Actor's verdict runs (``verdict``), the Host's from the ordinary start (``ordinary``), its retests of a
  revision (``retest``), the Proposer's trials (``trial``);
* ``curator``: the runs of the Curator's gates and controls;
* ``final_known``: the final verification's runs from the starts development knew (``final``; ``control``: those of the
  program as adopted, where a campaign runs it beside the relinked one);
* ``held_out``: every run from a start the campaign holds out, whatever its class (:func:`friday_one.applicability.from_held_out`).
  It is given only when it is asked for by name; without that its records are not opened and its runs are listed as such.

No number here is a sum over groups, and :func:`counts` takes one group.

**The kinds** (:data:`KINDS`) of a counted item, which is one executed step or, where the skill was executed in no step, a run:

* ``supporting``, ``contradicting``, ``undetermined`` (``why``) and ``interrupted`` (the step the Host's own change of the
  scene came in; ``observed`` keeps what its closing gave): the row of the claim (:func:`friday_one.applicability.rows`);
* ``unobserved``: this implementation ran and there is no row, with the reason: ``skill_not_executed``; ``step_not_judged``
  (the episode ended in the step); of a precondition ``condition_fails`` or ``condition_unknown`` (what the planner read
  when it chose the step: a precondition is tested by a step chosen while it held) or ``condition_not_told`` (the search
  does not list the candidate chosen); of an effect ``effect_not_judged``.

**Provenance**: each item names its run and step and the lines of the run's record it was read from; the run names its
record with the SHA-256 of the file as read, and the line of the task's log that says it was done (:func:`provenance`
gives each item with all of it).

**What the record says of a step beside its judgement** (``steps`` of a run, and in each line of :func:`provenance`): raw
fields for whoever has to say what a step is evidence of. They are copied and not interpreted, and no kind and no count
here reads them:

* ``attempt``: the how-manieth execution of its skill in its run the step was, from 0. The claims judged by one attempt
  share the run and this number; one failed attempt is one item for each of them;
* ``ending``: the fields ``execution`` (``status``, ``evidence``, ``reason``, ``after_cancel``), ``completion``,
  ``deviations``, ``judgement`` and ``episode_over`` of the ``step`` row, in the record's own words. None: the record has
  no such row, the episode ended in the step;
* ``before``: ``control_step``, how many control steps the episode had executed when the step began (two steps of a run
  that began at one number had no motion between them), and the facts the program itself had observed last: the line of
  that ``observation`` row and a SHA-256 of the facts' values. A public record holds no pose of a thing: these facts are the
  program's perception, so equal values are the same reading and unequal ones may be noise. ``why`` when there is none;
* ``entered``: ``step_start``, whether the record says the step's ``execute`` was called (the row is written directly before
  the call), and ``control_steps``, those executed until the step was judged: 0 is a step in which nothing moved.

**Once.** A run is counted by its name, the first time the logs say it was done. A last line a kill tore is no event
(:class:`friday_one.events.EventLog`). The account is a function of the logs and the records: grown by a run it is the
account made anew, and ``kept`` only spares reading a record again.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import re
from collections.abc import Iterable, Iterator, Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import development, skill_package
from friday_agent import skill_model as skill_models

from friday_one import applicability, forms, methods, submissions
from friday_one.events import EventLog

SCHEMA = 1
HELD_OUT = applicability.HELD_OUT
GROUPS = ("learning", "curator", "final_known")  # what is given when nothing is asked by name
GROUP_OF = {"verdict": "learning", "ordinary": "learning", "retest": "learning", "trial": "learning", "curator": "curator", "final": "final_known", "control": "final_known"}
KINDS = ("supporting", "contradicting", "undetermined", "unobserved", "interrupted")
KIND_OF = {applicability.SUPPORTED: "supporting", applicability.CONTRADICTED: "contradicting", applicability.UNDETERMINED: "undetermined", applicability.INTERRUPTED: "interrupted"}
SUBMISSION, FINAL, KEPT, OFFICIAL, RELINKED = "submission", "final", "kept", "official", "relinked"  # what a program on record is
CLAIMS = (("condition", "conditions"), ("effect", "effects"))
RAW = ("attempt", "ending", "before", "entered")  # what the record says of a step beside its judgement: read by no count
ENDING = ("execution", "completion", "deviations", "judgement", "episode_over")
FINAL_STEP = re.compile(r"F:T(\d+):(relink|official)")


@dataclasses.dataclass(frozen=True)
class _Run:
    """A formal run on record that is to be counted."""

    name: str
    record: Path
    session: Path
    told: Mapping[str, Any]  # what the account says of it


@dataclasses.dataclass(frozen=True)
class _Reading:
    """What one record says of the claims of the program that ran."""

    sha256: str
    rows: Mapping[tuple[Any, str, str], Mapping[str, Any]]  # by the step, the skill and kind, and the name of the claim
    steps: tuple[Mapping[str, Any], ...]
    lines: Mapping[Any, Mapping[str, int]]


# ------------------------------------------------------------------------------------------------ reading
def _digest(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


def _log(path: Path) -> list[tuple[int, dict[str, Any]]]:
    """The events of a log (:class:`EventLog`: a torn last line is none, a damaged one before it is told), each with the number of its line."""
    if not path.is_file():
        return []
    events = EventLog(path).read()
    numbers = [number for number, line in enumerate(path.read_bytes().split(b"\n"), 1) if line.strip()]
    return list(zip(numbers, events, strict=False))


def _program(session: Path) -> forms.FormalRun:
    """What a session's program is: its code, monitor and framework (:func:`submissions.formal_run`), and its declaration with
    every skill it takes from the library written in as the session's assembled declaration holds it."""
    made = submissions.formal_run("", "", session)
    try:
        expanded = (session / development.ASSEMBLED_DIR / skill_models.MODEL_FILE).read_text(encoding="utf-8")
    except OSError:
        return made
    return dataclasses.replace(made, model=forms.with_shared(made.model, expanded))


def _package(program: str, entry: Mapping[str, Any]) -> str | None:
    """The files of the package in an assembled program (:func:`friday_agent.skill_package.assemble`), where the code ``entry`` needs
    is there as the package holds it: no other statement of the program sets or stores into a name of it, and none but the
    package's reads one of its tables, which it might change. None otherwise, and where that cannot be read."""
    head, mark, rest = program.partition(f"\n{skill_package.MARK_PROGRAM}\n")
    if not mark or not skill_package.is_assembled(program):
        return None
    package, task = forms._module(head), forms._module(rest)
    if package.why or task.why:
        return None
    checks = entry.get("checks") if isinstance(entry.get("checks"), Mapping) else {}
    needed = {name for name in (entry.get("candidates"), entry.get("validate"), entry.get("execute"), checks.get("completion"), checks.get("deviation"),
                                *(item.get(key) for part, key in (("conditions", "check"), ("effects", "predict")) for item in entry.get(part) or () if isinstance(item, Mapping)))
              if isinstance(name, str)}
    included: set[int] = set()
    while found := [statement for statement in package.statements if statement.index not in included and package.effects[statement.index] & needed]:
        for statement in found:
            included.add(statement.index)
            needed |= statement.reads
    needed &= package.bound
    tables = {name for statement in package.statements if statement.kind == "other" for name in statement.binds} & needed
    same = {statement.dump for statement in package.statements}  # an import both write is one
    touched = [statement for statement in task.statements if statement.dump not in same and ((statement.binds | statement.stores) & needed or statement.reads & tables)]
    return None if touched else head


def _claims(program: forms.FormalRun, scheme: int) -> dict[str, dict[str, Any]]:
    """Every claim of a program: ``{"identity", "identity_basis", "library"}``, the identity by the rule of its skill (see the module)."""
    model = json.loads(program.model)
    identities = applicability._identities(program.program, model, program.monitor, program.environment, scheme, program.declaration)
    told: dict[str, dict[str, Any]] = {}
    for skill, declared in forms._skills(model).items():
        library, package, own = identities.entry(skill), None, None
        if library is not None:
            package = None if library["instance"] else _package(program.program, declared)
            library = {**library, "read_on": "program" if package is None else "package"}
        if package is not None:
            own = {"observe": None, "skills": [{key: value for key, value in declared.items() if key != forms.SHARED}]}
            library["version"] = forms.entry_version(package, own, skill, scheme=scheme)
        for kind, key in CLAIMS:
            for item in declared.get(key) or ():
                if isinstance(item, Mapping) and isinstance(item.get("name"), str):
                    record = (identities.claim(skill, kind, item["name"]) if own is None else forms.claim_record(package, own, skill, kind, item["name"], scheme=scheme)) or {}
                    told[f"{skill}/{kind}/{item['name']}"] = {"identity": record.get("identity"), "identity_basis": record.get("identity_basis"), "library": library}
    return told


def _key(claim: Mapping[str, Any]) -> tuple[Any, Any]:
    """What a run's claim must share with a program's to be evidence of it: the identity, and the version of the library's entry."""
    return claim["identity"], (claim["library"] or {}).get("version")


def _read_record(run: _Run) -> tuple[str, list[dict[str, Any]], dict[Any, dict[str, int]], dict[Any, dict[str, Any]]]:
    """The SHA-256 of a run's record, its planner's rows (the lines :func:`friday_one.forms.planner_rows` reads), the numbers
    of the lines of each step (its start, its closing, and the search it was chosen in), and what was observed last before it."""
    digest, rows, search, observed = hashlib.sha256(), [], None, None
    lines: dict[Any, dict[str, int]] = {}
    before: dict[Any, dict[str, Any]] = {}
    with open(run.record / "record.jsonl", "rb") as stream:
        for number, line in enumerate(stream, 1):
            digest.update(line)
            if forms.PLANNER_EVENT.encode() not in line:
                continue
            row = json.loads(line)
            told = row.get("planner") if isinstance(row, Mapping) and row.get("event") == forms.PLANNER_EVENT else None
            if not isinstance(told, Mapping):
                continue
            rows.append(row)
            kind = told.get("kind")
            if kind == "search":
                search = number
            elif kind == "observation":
                observed = number, told.get("facts")
            elif kind in ("step_start", "step"):
                at = lines.setdefault(told.get("index"), {})
                if search is not None:
                    at.setdefault("search", search)
                at[kind] = number
                if kind == "step_start":
                    facts = None if observed is None else observed[1]
                    values = {name: fact.get("value") if isinstance(fact, Mapping) else fact for name, fact in facts.items()} if isinstance(facts, Mapping) else None
                    before[told.get("index")] = {"control_step": row.get("step_index"), "observation_line": None if values is None else observed[0],
                                                 "facts_sha256": None if values is None else _digest(values), "why": "no_observation_before_the_step" if values is None else None}
    return digest.hexdigest(), rows, lines, before


def _steps(planner: Sequence[Mapping[str, Any]], before: Mapping[Any, Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    """The executed steps of a record: of which skill, whether they were judged, the conditions they were chosen under, and
    the raw fields of :data:`RAW` (see the module)."""
    told = [{"step_index": row.get("step_index"), **row["planner"]} for row in planner]
    steps = forms.step_rows(told)
    judged = {step.get("index") for step in steps}
    begun = {row.get("index") for row in told if row.get("kind") == "step_start"}
    found, attempts = [], {}
    for step in [*steps, *(row for row in told if row.get("kind") == "step_start" and row.get("index") not in judged)]:
        index, skill, ended = step.get("index"), str(step.get("skill")), step.get("index") in judged
        began = (before.get(index) or {}).get("control_step")
        moved = step["step_index"] - began if ended and type(began) is int and type(step.get("step_index")) is int else None
        found.append({"step": index, "skill": skill, "judged": ended, "conditions": {str(item.get("name")): str(item.get("status")) for item in step.get("conditions_at_choice") or ()},
                      "attempt": attempts.get(skill, 0), "ending": {key: step.get(key) for key in ENDING} if ended else None,
                      "before": dict(before.get(index) or {"control_step": None, "observation_line": None, "facts_sha256": None, "why": "the_record_does_not_say_when_the_step_began"}),
                      "entered": {"step_start": index in begun, "control_steps": moved}})
        attempts[skill] = attempts.get(skill, 0) + 1
    return tuple(found)


def _reading(run: _Run, program: forms.FormalRun, scheme: int) -> _Reading:
    sha256, planner, lines, before = _read_record(run)
    found: dict[tuple[Any, str, str], Mapping[str, Any]] = {}
    for row in applicability.rows(planner, run=run.name, program=program.program, model=program.model, monitor=program.monitor, environment=program.environment,
                                  change=forms.host_change_of(run.record), scheme=scheme, declaration=program.declaration,
                                  host_change=forms.SET_APART):  # told apart in the Host's account whatever the campaign's ``evidence.host_change``: ``observed`` keeps the closing
        if row["kind"] != applicability.STEP:
            found.setdefault((row["step"], f"{row['skill']}/{row['kind']}", row["name"]), {key: row.get(key) for key in ("outcome", "why", "observed")})
    return _Reading(sha256=sha256, rows=found, steps=_steps(planner, before), lines=lines)


def _unobserved(step: Mapping[str, Any], kind: str, name: str) -> str:
    if not step["judged"]:
        return "step_not_judged"
    if kind == "effect":
        return "effect_not_judged"
    return f"condition_{step['conditions'][name]}" if name in step["conditions"] else "condition_not_told"


def _items(run: str, reading: _Reading, claim: str) -> Iterator[tuple[str, dict[str, Any]]]:
    """What one run of a claim's implementation says of it: the kind and the item of each step of the skill, or of the run."""
    skill, kind, name = claim.split("/", 2)
    executed = [step for step in reading.steps if step["skill"] == skill]
    if not executed:
        yield "unobserved", {"id": run, "run": run, "step": None, "why": "skill_not_executed", "observed": None, "lines": None}
    for step in executed:
        row = reading.rows.get((step["step"], f"{skill}/{kind}", name))
        base = {"id": forms.record_id(run, {"index": step["step"]}), "run": run, "step": step["step"]}
        lines = dict(reading.lines.get(step["step"]) or {})
        if row is None:
            yield "unobserved", {**base, "why": _unobserved(step, kind, name), "observed": None, "lines": lines}
        else:
            yield KIND_OF[row["outcome"]], {**base, "why": row["why"], "observed": copy.deepcopy(row["observed"]), "lines": lines}


# ------------------------------------------------------------------------------------------------ the runs and the programs of the logs
def _class(step: str, outputs: Mapping[str, Any], seeds: frozenset[int]) -> tuple[str | None, bool]:
    """The class of a formal run, and whether it is of the group of the held-out starts."""
    role, _, rest = step.removeprefix("run:").partition(":")
    control = role == "host" and rest.startswith("control")  # the program as adopted, run from the starts of the final verification
    source = applicability.source_of(f"run:host:final{rest.removeprefix('control')}" if control else step, outputs, held_out=seeds)
    if source is None:
        given = role == "host" and applicability.GIVEN_STAGE.fullmatch(rest.split(":")[0])
        return ("evaluation" if given else None), False
    return ("control" if control else source["class"]), applicability.from_held_out(source)


def _runs(logs: Mapping[int, tuple[Path, Sequence[tuple[int, Mapping[str, Any]]]]], seeds: frozenset[int], groups: Sequence[str]) -> tuple[list[_Run], list[dict[str, Any]]]:
    """The formal runs the logs say were done, in the order of the tasks and of their logs, and those that are not counted, each with its reason."""
    found: list[_Run] = []
    left: list[dict[str, Any]] = []
    met: set[str] = set()
    for k, (path, events) in logs.items():
        for number, event in events:
            step, outputs = str(event.get("step") or ""), event.get("outputs")
            if event.get("kind") != "step_done" or not step.startswith("run:") or not isinstance(outputs, Mapping) or not outputs.get("formal"):
                continue
            run, bundle, start = (outputs.get(key) if isinstance(outputs.get(key), Mapping) else {} for key in ("run", "bundle", "start"))
            name = str(run.get("name"))
            which, held = _class(step, outputs, seeds)
            group = HELD_OUT if held else GROUP_OF.get(str(which))
            why = ("met_twice" if name in met else "evaluation" if which == "evaluation" else "of_no_class" if group is None else "held_out" if held and group not in groups else
                   "not_asked" if group not in groups else "invalid" if outputs.get("valid") is not True else
                   "record_not_read: the log names none" if not run.get("directory") else "program_not_read: the log names none" if not bundle.get("session_dir") else None)
            met.add(name)
            if why is not None:
                left.append({"run": name, "task": k, "step": step, "why": why})
                continue
            found.append(_Run(name=name, record=Path(run["directory"]), session=Path(bundle["session_dir"]), told={
                "task": k, "class": which, "group": group, "program": bundle.get("label"), "seed": start.get("seed"), "record": str(Path(run["directory"]) / "record.jsonl"),
                "log": str(path), "log_line": number, "log_step": step}))
    return found, left


def _programs(campaign: Any, logs: Mapping[int, tuple[Path, Sequence[tuple[int, Mapping[str, Any]]]]], last: Sequence[tuple[int, Mapping[str, Any]]]) -> list[dict[str, Any]]:
    """The programs on record, each once with every role it has, in the order the logs name them."""
    dev = Path(campaign.run_root) / "host_only" / "dev"
    found: dict[str, dict[str, Any]] = {}

    def put(k: int, role: str, bundle: Any, **more: Any) -> None:
        if not isinstance(bundle, Mapping) or not bundle.get("label"):
            return
        label = str(bundle["label"])
        item = found.setdefault(label, {"program": label, "task": k, "roles": [], "stage": None, "bundle_hash": bundle.get("bundle_hash"), "relinked_from": None,
                                        "session": Path(bundle.get("session_dir") or dev / label)})
        item.update(more)
        if role not in item["roles"]:
            item["roles"].append(role)

    for k, (_path, events) in logs.items():
        for _number, event in events:
            if event.get("kind") == "actor_submission":
                put(k, SUBMISSION, event, stage=event.get("stage"))
            elif event.get("kind") == "step_done" and event.get("step") == "machine:settle" and isinstance(event.get("outputs"), Mapping):
                put(k, FINAL, event["outputs"].get("final_bundle"))
                put(k, KEPT, event["outputs"].get("kept_program"))
    for _number, event in [*last, *(item for _path, events in logs.values() for item in events)]:
        step = FINAL_STEP.fullmatch(str(event.get("step"))) if event.get("kind") == "step_done" else None
        if step is not None and isinstance(event.get("outputs"), Mapping):
            linked = step[2] == "relink"
            put(int(step[1]), RELINKED if linked else OFFICIAL, event["outputs"].get("bundle"), **({"relinked_from": event["outputs"].get("relinked_from")} if linked else {}))
    return list(found.values())


# ------------------------------------------------------------------------------------------------ the account
def account(campaign: Any, *, groups: Sequence[str] = GROUPS, kept: MutableMapping[Any, Any] | None = None) -> dict[str, Any]:
    """The evidence of every claim of every program on record (see the module). Host-only; files are only read.

    ``campaign``: a :class:`friday_one.config.Campaign`, or what has its ``dir``, ``run_root``, ``events_path``, ``tasks``
    and ``raw`` (for the starts it holds out). ``groups``: :data:`GROUPS`, or any of them and :data:`HELD_OUT`, by name.
    ``kept``: a mapping of the caller's, for the life of its process, in which what was read of a record is kept.

    ``{"schema", "identity_scheme", "groups", "programs", "runs", "left_out"}``:

    * ``programs``: ``[{"program" (the label of its session), "task", "roles", "stage", "bundle_hash", "relinked_from", "why",
      "claims"}]``; ``claims``: ``{"<skill>/<condition|effect>/<name>": {"identity", "identity_basis", "library" (None for a
      skill of the task's own, else ``{"name", "version", "instance", "read_on"}``), "runs", "evidence"}}``, None with ``why``
      when the program cannot be read. ``runs``: for each group how many runs ran this
      implementation. ``evidence``: ``{group: {class: {kind: [item]}}}``; a group in which none ran is empty, and a class that
      is there has all five kinds. An item: ``{"id", "run", "step", "why", "observed", "lines"}``;
    * ``runs``: ``{run: {"task", "class", "group", "program", "seed", "record", "record_sha256", "log", "log_line", "log_step",
      "steps"}}``; ``steps``: ``[{"step", "skill", "attempt", "ending", "before", "entered"}]``;
    * ``left_out``: ``[{"run", "task", "step", "why"}]``, every formal run on record that is not counted: ``held_out`` or
      ``not_asked`` (its group was not asked for), ``invalid``, ``met_twice``, ``evaluation``, ``of_no_class``,
      ``record_not_read``, ``program_not_read`` (with the error).
    """
    if isinstance(groups, str) or not groups or set(groups) - {*GROUPS, HELD_OUT}:
        raise ValueError(f"a group is one of {(*GROUPS, HELD_OUT)}, given in a sequence")
    asked = [group for group in (*GROUPS, HELD_OUT) if group in groups]
    kept = {} if kept is None else kept
    scheme = methods.value(campaign, "evidence.identity_scheme")
    logs = {k: (path := Path(campaign.dir) / "tasks" / f"T{k}" / "events.jsonl", _log(path)) for k in range(1, len(campaign.tasks) + 1)}
    found, left = _runs(logs, applicability.held_out_seeds(campaign), asked)
    sessions: dict[Path, tuple[forms.FormalRun, str] | str] = {}

    def program_of(session: Path) -> tuple[forms.FormalRun, str] | str:
        if session not in sessions:
            try:
                made = _program(session)
                key = _digest(made.program, made.model, made.monitor, made.environment, *([scheme, made.declaration] if scheme == 3 else []))
                if ("claims", key) not in kept:
                    kept["claims", key] = _claims(made, scheme)
                sessions[session] = made, key
            except (OSError, ValueError) as error:
                sessions[session] = f"program_not_read: {type(error).__name__}"
        return sessions[session]

    runs: dict[str, dict[str, Any]] = {}
    holding: dict[tuple[str, Any], list[tuple[str, _Reading]]] = {}  # the runs of an implementation: by the claim's label and what it must share
    for run in found:
        ran = program_of(run.session)
        if isinstance(ran, str):
            left.append({"run": run.name, "task": run.told["task"], "step": run.told["log_step"], "why": ran})
            continue
        made, key = ran
        try:
            stat = (run.record / "record.jsonl").stat()
            at = ("run", run.name, str(run.record), stat.st_size, stat.st_mtime_ns, key)
            if at not in kept:
                kept[at] = _reading(run, made, scheme)
        except (OSError, ValueError) as error:
            left.append({"run": run.name, "task": run.told["task"], "step": run.told["log_step"], "why": f"record_not_read: {type(error).__name__}"})
            continue
        runs[run.name] = {**run.told, "record_sha256": kept[at].sha256, "steps": [copy.deepcopy({key: step[key] for key in ("step", "skill", *RAW)}) for step in kept[at].steps]}
        for claim, record in kept["claims", key].items():
            holding.setdefault((claim, _key(record)), []).append((run.name, kept[at]))

    programs = []
    for item in _programs(campaign, logs, _log(Path(campaign.events_path))):
        made_of = program_of(item.pop("session"))
        if isinstance(made_of, str):
            programs.append({**item, "why": made_of, "claims": None})
            continue
        claims: dict[str, dict[str, Any]] = {}
        for claim, record in kept["claims", made_of[1]].items():
            evidence: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {group: {} for group in asked}
            number = dict.fromkeys(asked, 0)
            for name, reading in holding.get((claim, _key(record)), ()) if record["identity"] is not None else ():
                group, which = runs[name]["group"], runs[name]["class"]
                number[group] += 1
                kinds = evidence[group].setdefault(which, {kind: [] for kind in KINDS})
                for kind, one in _items(name, reading, claim):
                    kinds[kind].append(one)
            claims[claim] = {**record, "library": None if record["library"] is None else dict(record["library"]), "runs": number, "evidence": evidence}
        programs.append({**item, "why": None, "claims": claims})
    return {"schema": SCHEMA, "identity_scheme": scheme, "groups": asked, "programs": programs, "runs": runs,
            "left_out": sorted(left, key=lambda one: (one["task"], one["run"], one["why"]))}


def counts(claim: Mapping[str, Any], group: str) -> dict[str, int]:
    """How many items of each kind one group holds of a claim of :func:`account`, over its classes of run. One group at a
    time: a number over two groups is not to be had here. ``KeyError`` for a group the account was not asked for."""
    classes = claim["evidence"][group]
    return {kind: sum(len(kinds[kind]) for kinds in classes.values()) for kind in KINDS}


def provenance(told: Mapping[str, Any], *, programs: Iterable[str] | None = None) -> Iterator[dict[str, Any]]:
    """Every counted item of an account (of ``programs``, by their labels; default: of all) with where it was read and the raw
    fields of its step (:data:`RAW`; None for an item that is a run), one mapping each."""
    wanted = None if programs is None else set(programs)
    steps = {(name, step["step"]): step for name, run in told["runs"].items() for step in run["steps"]}
    for item in told["programs"]:
        if item["claims"] is None or (wanted is not None and item["program"] not in wanted):
            continue
        for claim, record in item["claims"].items():
            for group, classes in record["evidence"].items():
                for which, kinds in classes.items():
                    for kind, items in kinds.items():
                        for one in items:
                            run, step = told["runs"][one["run"]], steps.get((one["run"], one["step"])) or {}
                            yield {"program": item["program"], "claim": claim, "identity": record["identity"], "group": group, "class": which, "kind": kind,
                                   "id": one["id"], "run": one["run"], "step": one["step"], "why": one["why"], "observed": one["observed"], "ran_program": run["program"], "seed": run["seed"],
                                   "record": run["record"], "record_sha256": run["record_sha256"], "record_lines": one["lines"],
                                   "log": run["log"], "log_line": run["log_line"], "log_step": run["log_step"], **{key: step.get(key) for key in RAW}}
