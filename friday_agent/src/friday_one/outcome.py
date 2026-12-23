"""What becomes of a task whose first program was never accepted (track U of Friday 1.0.1): three decisions kept apart.

Friday 1.0 decides three things in one place. A task whose first program is not accepted within its verdict runs
(``machine:first_judged`` says ``stopped``) is *unresolved*, and by the way the machine is written it then also has no
program (``final_bundle`` null), no run from the ordinary start, no challenge, no reading by the Curator, and no row that
runs in the final verification or in an evaluation of given programs. Here they are three decisions:

1. **Development success** is what 1.0 says it is, and nothing here sets it: ``T<k>:settled.resolved`` is true when the
   first program was accepted within its verdict runs from the registered start. A failure from the ordinary start never
   takes it back (the rule of framework 0.60.0, ``friday_agent.sequence.task_outcome``, is not restored), and nothing done
   after the first judgement gives it to a task that did not have it.
2. **Which program stands for the task.** A resolved task: its accepted program, as 1.0. An unresolved task: none (1.0),
   or the program rule K keeps (:func:`select`, option ``outcome.kept_program``), with every candidate on record. A kept
   program is run from the ordinary start once, as an accepted one is; under ``outcome.unresolved_learning: repair`` a
   valid run with a sign goes to the Actor in the registered late revision.
3. **Whether it may be evaluated** (option ``outcome.evaluation``): a kept program enters the final verification and an
   evaluation of given programs only when the campaign says so, and then every row says ``development: unresolved`` and
   ``program: kept``.

What never follows from a kept program (:func:`never_published`): nothing is lifted from it, no copy is made of it, no
gate takes it as its original and no version of it is adopted for another task. The gates of the library stand as they
are; an unresolved task's runs are evidence about steps and claims, never about admission.

**Held-out starts.** :func:`candidates`, :func:`select` and :func:`kept_of` read the steps ``run:actor:develop:<n>`` of a
task's own log and nothing else: the verdict runs of the first program from the registered start. :func:`negative` reads
development runs only and refuses a run of a final or an evaluation start (:data:`DEVELOPMENT_CLASSES`).
:func:`final_seeds` and :func:`held_out_problems` say which starts those are and when a registration lets one be used
before the end.

Everything here reads; the two functions the machine calls (:func:`after_unresolved`, :func:`settled_fields`) do nothing
and return nothing new while the options are at their defaults.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import methods

KEPT, LEARNING, EVALUATION, CRITERIA = "outcome.kept_program", "outcome.unresolved_learning", "outcome.evaluation", "outcome.criteria"
RULES = ("last", "latest_completing")
STEP = "machine:kept"
VERDICT_STEP = "run:actor:develop:"
RESOLVED, UNRESOLVED, NOT_SETTLED = "resolved", "unresolved", "not_settled"
ACCEPTED, KEPT_PROGRAM, NO_PROGRAM = "accepted", "kept", "none"
EVIDENCE = "verdict runs of the develop stage from the registered start"
NO_CANDIDATE = "no submission of the task has a valid verdict run: nothing shows that a program of it executes"
KEPT_CLASSES = ("ordinary", "retest", "final", "final_control")
DEVELOPMENT_CLASSES = ("verdict", "ordinary", "retest", "trial")
"""The classes of run (:func:`friday_one.applicability.source_of`) that :func:`negative` reads: formal runs of the task's own
development. Never ``final``, ``control`` or ``evaluation``: what a program does from a held-out start is told by a report
and read by nothing that learns."""


# ------------------------------------------------------------------------------------------------ rule K
def _steps(events: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Each finished step of a log with its outputs, by id; of a step finished twice (a restart), the later record."""
    found: dict[str, dict[str, Any]] = {}
    for event in events:
        if event.get("kind") == "step_done" and isinstance(event.get("step"), str):
            found[event["step"]] = dict(event.get("outputs") or {})
    return found


def _number(sid: str) -> int:
    tail = sid.rpartition(":")[2]
    return int(tail) if tail.isdigit() else 0


def candidates(events: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The executable submissions of a task's first program, from the task's own log: each frozen bundle that has at least
    one valid, counted verdict run of the stage ``develop`` (from the registered start), with what its latest such run
    gave, in the order of those runs. A submission whose runs were all invalid is no candidate, and no practice run makes
    one. Nothing but the steps ``run:actor:develop:<n>`` is read."""
    found: dict[str, dict[str, Any]] = {}
    steps = _steps(events)
    for sid in sorted((sid for sid in steps if sid.startswith(VERDICT_STEP)), key=_number):
        outputs = steps[sid]
        bundle, hashed = outputs.get("bundle"), outputs.get("bundle_hash")
        if not (outputs.get("formal") and outputs.get("valid") and outputs.get("counted")) or not isinstance(bundle, Mapping) or not isinstance(hashed, str):
            continue
        verdict = outputs.get("verdict") if isinstance(outputs.get("verdict"), Mapping) else {}
        found.pop(hashed, None)  # a submission run again stands where its latest run stands
        found[hashed] = {"bundle": dict(bundle), "bundle_hash": hashed, "run": (outputs.get("run") or {}).get("name"), "step": sid, "verdict_index": outputs.get("index"),
                         "completed": verdict.get("completed"), "principles": dict(verdict.get("principles") or {}), "met": outputs.get("met")}
    return [{"index": index, **told} for index, told in enumerate(found.values(), 1)]


def select(found: Sequence[Mapping[str, Any]], rule: str) -> dict[str, Any]:
    """The program kept among ``found`` (:func:`candidates`) by ``rule``, with what the other rule would keep.

    ``last``: the candidate of the latest valid verdict run. ``latest_completing``: the latest candidate whose run brought
    the goal about (``completed`` is true), and the last one when none did. Deterministic, and a function of the
    candidates alone. ``selected_on`` names what the choice conditioned on: the kept program's own result from the
    registered start is then the criterion of the choice and no estimate of anything."""
    if rule not in RULES:
        raise ValueError(f"the program of an unresolved task is kept by one of: {', '.join(RULES)}")
    found = [dict(item) for item in found]
    last = found[-1] if found else None
    completing = next((item for item in reversed(found) if item.get("completed") is True), None)
    by = {"last": last, "latest_completing": completing or last}
    chosen = by[rule]
    told: dict[str, Any] = {
        "rule": rule, "bundle": None if chosen is None else dict(chosen["bundle"]),
        "selected": None if chosen is None else {key: chosen.get(key) for key in ("index", "run", "verdict_index", "completed", "principles", "met")},
        "is_last_submission": None if chosen is None else chosen["bundle_hash"] == last["bundle_hash"],
        "also": {name: None if item is None else item["bundle_hash"] for name, item in by.items()},
        "candidates": found, "evidence": EVIDENCE, "selected_on": ["completed"] if rule == "latest_completing" else [],
    }
    if chosen is None:
        told["why"] = NO_CANDIDATE
    return told


# ------------------------------------------------------------------------------------------------ the machine's two calls
def after_unresolved(machine: Any, tc: Any) -> dict[str, Any] | None:
    """What the machine does with a task whose first judgement is ``stopped``, before its curation. Under the 1.0 default
    (``outcome.kept_program: none``): nothing, and None. Otherwise the step :data:`STEP` (rule K, once), then the kept
    program from the ordinary start, at zero tokens, exactly as an accepted program is run from it; and under
    ``outcome.unresolved_learning: repair`` the registered late revision when that run is valid and shows a sign. Every
    step is one of the task's log and is taken up where a kill left it. Returns the program kept now, or None."""
    rule = methods.value(machine.campaign, KEPT)
    if rule == "none":
        return None
    kept = machine._once(tc.log, STEP, lambda: {"task": tc.task, **select(candidates(tc.log.read()), rule)})
    bundle = kept.get("bundle")
    if not bundle:
        return None
    machine._ordinary(tc, bundle)
    if methods.value(machine.campaign, LEARNING) == "repair":
        return machine._late(tc, bundle)
    return bundle


def kept_bundle(tc: Any) -> dict[str, Any] | None:
    """The program kept of ``tc``'s task as its log stands: the late revision when one was taken, else what rule K kept;
    None for a task without the step :data:`STEP` or with nothing kept."""
    state = tc.log.state()
    kept = state.outputs(STEP)
    if not kept or not kept.get("bundle"):
        return None
    late = state.outputs("machine:late")
    return dict(late["bundle"]) if late and late.get("taken") and late.get("bundle") else dict(kept["bundle"])


def settled_fields(tc: Any) -> dict[str, Any]:
    """What ``machine:settle`` says more of an unresolved task for which rule K ran: empty without the step :data:`STEP`
    (every task of a campaign at the defaults, and every resolved task). ``resolved``, ``judgement`` and ``final_bundle``
    are the machine's and keep their meaning."""
    state = tc.log.state()
    kept = state.outputs(STEP)
    if kept is None:
        return {}
    late = state.outputs("machine:late") or {}
    return {"development": UNRESOLVED, "kept_program": kept_bundle(tc), "kept_rule": kept.get("rule"), "kept_repaired": bool(late.get("taken"))}


# ------------------------------------------------------------------------------------------------ readers
def status(settled: Mapping[str, Any] | None) -> dict[str, Any]:
    """The first two decisions of a task from its ``T<k>:settled`` record (a record of 1.0 as well)."""
    if not settled:
        return {"development": NOT_SETTLED, "program": NO_PROGRAM, "bundle": None}
    if settled.get("resolved"):
        return {"development": RESOLVED, "program": ACCEPTED if settled.get("final_bundle") else NO_PROGRAM, "bundle": settled.get("final_bundle") or None}
    kept = settled.get("kept_program")
    return {"development": UNRESOLVED, "program": KEPT_PROGRAM if kept else NO_PROGRAM, "bundle": kept or None}


def never_published(settled: Mapping[str, Any] | None) -> bool:
    """Whether nothing may be lifted, copied, gated or adopted from the task: true for every task that is not resolved,
    whatever was kept of it and whether or not a revision repaired it. The standards of the library are not changed by
    anything in this module."""
    return status(settled)["development"] != RESOLVED


def evaluated(campaign: Any, settled: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The kept program a final verification runs for an unresolved task, or None: only under ``outcome.evaluation: kept``,
    only for a task without an accepted program, and only the program its own record says was kept."""
    if methods.value(campaign, EVALUATION) != "kept":
        return None
    told = status(settled)
    return dict(told["bundle"]) if told["program"] == KEPT_PROGRAM else None


def label(kept: Any) -> dict[str, str]:
    """What every row of a run of a kept program says of it (empty for an accepted one)."""
    return {"development": UNRESOLVED, "program": KEPT_PROGRAM} if kept else {}


def class_of(name: str, kept: Any) -> str:
    """The class of a run in a report: the Host's runs of a program kept of an unresolved task (from the ordinary start, a
    retest of its late revision, the final verification) are classes of their own, ``kept_<class>``, so that no tally of
    accepted programs holds one. ``kept``: the task's step :data:`STEP`, None without it."""
    return f"kept_{name}" if kept is not None and name in KEPT_CLASSES else name


def learning_open(campaign: Any) -> bool:
    """Whether a task without an accepted program may be investigated further by a role (track Q's question of the
    Curator): the Host keeps a program of it and the Curator may read it."""
    return methods.value(campaign, KEPT) != "none" and methods.value(campaign, "curator.unresolved_tasks") == "read"


def inquiry_target(campaign: Any, settled: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The bundle an investigation may run for an unresolved task: its kept program, when :func:`learning_open`; else None."""
    told = status(settled)
    return dict(told["bundle"]) if learning_open(campaign) and told["program"] == KEPT_PROGRAM else None


def _events(path: Path) -> list[dict[str, Any]]:
    """The events of a log, read only; a last line a writer has not finished is passed over."""
    found = []
    try:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                try:
                    found.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        return []
    return found


def kept_of(campaign_dir: Path | str, k: int, *, rule: str | None = None) -> dict[str, Any] | None:
    """The program kept of task ``k`` of the campaign in ``campaign_dir``, for a manifest, an evaluation or a report; None
    for a task that is resolved or not judged yet. Files are only read.

    ``recorded`` true: the campaign's own step :data:`STEP` (it ran with the option; ``rule`` is then not asked, and one
    that differs is a ``ValueError``). ``recorded`` false: computed now from the task's log by ``rule`` (default
    ``last``), for a campaign that ran without the option: a retrospective reading, which the campaign itself never
    acted on. ``repaired``: the late revision that took the program's place, when one did."""
    events = _events(Path(campaign_dir) / "tasks" / f"T{int(k)}" / "events.jsonl")
    steps = _steps(events)
    first = steps.get("machine:first_judged")
    if first is None or first.get("judgement") == "frozen":
        return None
    kept = steps.get(STEP)
    opened = steps.get("machine:open") or {}
    if kept is not None:
        if rule is not None and rule != kept.get("rule"):
            raise ValueError(f"the campaign kept the program of T{k} by the rule {kept.get('rule')}; {rule} is another reading: ask for it of select()")
        late = steps.get("machine:late") or {}
        repaired = None
        if late.get("taken") and late.get("bundle"):
            repaired = {"by": "late-1", "from": (kept.get("bundle") or {}).get("bundle_hash"), "taken": True}
        bundle = dict(late["bundle"]) if repaired else kept.get("bundle")
        return {**kept, "bundle": bundle, "T": f"T{int(k)}", "task": kept.get("task") or opened.get("task"), "recorded": True, "repaired": repaired}
    return {**select(candidates(events), rule or RULES[0]), "T": f"T{int(k)}", "task": opened.get("task"), "recorded": False, "repaired": None}


# ------------------------------------------------------------------------------------------------ the registration
def problems(raw: Any) -> list[str]:
    """What keeps the ``outcome.*`` options of a campaign.json from standing together (called by ``config.problems``)."""
    section = raw.get(methods.SECTION) if isinstance(raw, Mapping) and isinstance(raw.get(methods.SECTION), Mapping) else {}
    found = _twice(raw)  # whatever the options say: a final start named twice is run once and its one reading told as two starts
    if not any(str(name).startswith("outcome.") for name in section):
        return found
    told = {name: section.get(name, option.default) for name, option in methods.declared().items() if name.startswith("outcome.")}
    given = isinstance(raw, Mapping) and "evaluation" in raw  # an evaluation of given programs keeps nothing itself: it reads its checkpoint
    if told[KEPT] == "none" and not given:
        if told[LEARNING] != "closed":
            found.append(f"`methods.{LEARNING}` needs a program to go on with: set `methods.{KEPT}`")
        if told[EVALUATION] == "kept":
            found.append(f"`methods.{EVALUATION}` is `kept` and no program is kept: set `methods.{KEPT}`")
    return found


def final_seeds(raw: Any) -> frozenset[int]:
    """The final held-out starts of a campaign (``seeds.final_fresh`` of its campaign.json, or of a ``Campaign``)."""
    seeds = getattr(raw, "seeds", None) if not isinstance(raw, Mapping) else raw.get("seeds")
    fresh = seeds.get("final_fresh") if isinstance(seeds, Mapping) else None
    return frozenset(int(seed) for seed in fresh or () if type(seed) is int)


def _fresh(raw: Any) -> tuple[Mapping[str, Any], list[int]]:
    seeds = raw.get("seeds") if isinstance(raw, Mapping) and isinstance(raw.get("seeds"), Mapping) else {}
    return seeds, [seed for seed in seeds.get("final_fresh") or () if type(seed) is int] if isinstance(seeds.get("final_fresh"), list) else []


def _twice(raw: Any) -> list[str]:
    _seeds, fresh = _fresh(raw)
    return ["`seeds.final_fresh` names a start twice: each final held-out start is one start"] if len(set(fresh)) != len(fresh) else []


def held_out_problems(raw: Any) -> list[str]:
    """Why the final held-out starts of ``raw`` are not kept from everything before the end: one of them is also the
    registered or the ordinary start, a trial start or a start of the gate pool, or is named twice. ``config.problems``
    refuses the first three in its own words (Friday 1.0); this says each start by its number, and the fourth is refused
    through :func:`problems`."""
    seeds, fresh = _fresh(raw)
    found = _twice(raw)
    used = {"seeds.first": [seeds.get("first")], "seeds.ordinary": [seeds.get("ordinary")], "seeds.trials": seeds.get("trials"), "seeds.pool": seeds.get("pool")}
    for name, told in used.items():
        both = sorted(set(fresh) & {seed for seed in (told if isinstance(told, list) else []) if type(seed) is int})
        if both:
            found.append(f"the final held-out starts {both} are also in `{name}`: a final start is read by nothing that develops, verifies, revises, selects or adopts")
    return found


# ------------------------------------------------------------------------------------------------ what a failure says
@dataclasses.dataclass(frozen=True)
class _Run:
    sid: str
    outputs: Mapping[str, Any]
    source: Mapping[str, Any]


def _development_runs(steps: Mapping[str, Mapping[str, Any]]) -> list[_Run]:
    from friday_one import applicability

    found = []
    for sid, outputs in steps.items():
        if not sid.startswith("run:"):
            continue
        source = applicability.source_of(sid, outputs)
        if source is not None and source.get("class") in DEVELOPMENT_CLASSES and outputs.get("formal"):
            found.append(_Run(sid, outputs, source))
    return found


def negative(campaign_dir: Path | str, k: int, *, scheme: int | None = None) -> dict[str, Any]:
    """What the failed runs of task ``k`` say, made from the records the task left (its log and the public records of its
    runs): nothing is stored for it, so nothing can be lost when the task closes. Files are only read.

    Every valid formal run of the task's development that did not meet (classes :data:`DEVELOPMENT_CLASSES`) is a row:
    its start, the program that ran, what failed (the goal, each principle), and the claims of its executed steps that
    the run contradicted (:func:`friday_one.applicability.rows`, track D): a condition that held at a step judged failed,
    an effect that did not come. Each claim carries the identity it is credited under (the claim's closure in the program
    that ran, by ``scheme``; None: the one the campaign credits by, ``evidence.identity_scheme`` of its registered file; the step the
    Host's own change came in is read by that file's ``evidence.host_change``) and the binding it was
    executed with. ``kind`` of a run: ``claims`` when a claim was contradicted;
    ``quality_only`` when every step went as predicted, the goal held, and a principle was not met (nothing in the
    declaration is contradicted: the failure is in how the motion was made); ``goal_only`` when the goal did not hold and
    no claim was contradicted; ``not_read`` when the run's record or program is not on disk. An invalid run is evidence of
    nothing and is counted, not read. Where the same claim is credited again: at the level of a library entry by the
    Curator's ledger when the step ran an entry (its rows keep the role of the program that ran, never a copy's), which
    this function does not read.

    ``library_use``: beside these, what the task's program did with the library it was written under (an entry adapted, an
    entry that would have been admitted and was not taken) is the Host's record of :mod:`friday_one.library_use` (track A),
    one line a task. That record is the only one of those facts: it is read here through its own reader and given by
    reference (its program, whether that program was accepted, its counts), never copied or computed again. For a task
    without an accepted program its line is of the program ``submitted.json`` names, which is the program the Host kept."""
    from friday_one import applicability, submissions

    file = Path(campaign_dir) / "campaign.json"
    registered = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None
    scheme = methods.value(registered, "evidence.identity_scheme") if scheme is None else scheme
    host_change = methods.value(registered, "evidence.host_change")
    steps = _steps(_events(Path(campaign_dir) / "tasks" / f"T{int(k)}" / "events.jsonl"))
    rows, invalid, met = [], 0, 0
    for run in _development_runs(steps):
        outputs = run.outputs
        if not outputs.get("valid"):
            invalid += 1
            continue
        if outputs.get("met"):
            met += 1
            continue
        verdict = outputs.get("verdict") if isinstance(outputs.get("verdict"), Mapping) else {}
        record = outputs.get("run") if isinstance(outputs.get("run"), Mapping) else {}
        told: dict[str, Any] = {"run": record.get("name"), "step": run.sid, "class": run.source["class"], "start": outputs.get("start"), "program": outputs.get("bundle_hash"),
                                "completed": verdict.get("completed"), "principles": dict(verdict.get("principles") or {}), "contradicted": [], "supported": 0, "undetermined": 0}
        session = Path(str((outputs.get("bundle") or {}).get("session_dir") or ""))
        try:
            formal = dataclasses.replace(submissions.formal_run(str(record.get("name")), Path(str(record.get("directory"))), session), source=dict(run.source), start=outputs.get("start"))
            claims = applicability.run_rows(applicability.with_instances(formal, session), scheme=scheme, host_change=host_change)  # a step of a schema's instance is a row of the entry, not of nothing
        except (OSError, ValueError, TypeError, KeyError):
            claims = None
        if claims is None or not (Path(str(record.get("directory"))) / "record.jsonl").is_file():
            rows.append({**told, "kind": "not_read"})
            continue
        for row in claims:
            if row.get("kind") == "step":
                continue
            if row.get("outcome") == "contradicted":
                told["contradicted"].append({"claim": applicability.label(row), "identity": row.get("identity"), "identity_scheme": row.get("identity_scheme"),
                                             "binding": row.get("binding"), "record": row.get("id"), "judgement": row.get("judgement"),
                                             **({"entry": row["entry"]} if row.get("entry") else {})})
            elif row.get("outcome") == "supported":
                told["supported"] += 1
            else:
                told["undetermined"] += 1
        told["kind"] = "claims" if told["contradicted"] else "quality_only" if verdict.get("completed") else "goal_only"
        rows.append(told)
    by_kind: dict[str, int] = {}
    for row in rows:
        by_kind[row["kind"]] = by_kind.get(row["kind"], 0) + 1
    claims_by_identity: dict[str, dict[str, Any]] = {}
    for row in rows:
        for claim in row["contradicted"]:
            into = claims_by_identity.setdefault(str(claim["identity"]), {"claim": claim["claim"], "runs": [], "programs": []})
            into["runs"].append(row["run"])
            if row["program"] not in into["programs"]:
                into["programs"].append(row["program"])
    return {"T": f"T{int(k)}", "classes_read": list(DEVELOPMENT_CLASSES), "runs_not_met": len(rows), "runs_met": met, "runs_invalid": invalid, "by_kind": by_kind,
            "contradicted_claims": claims_by_identity, "runs": rows, "library_use": _library_use(Path(campaign_dir), (steps.get("machine:open") or {}).get("task"))}


def _library_use(campaign_dir: Path, task: Any) -> dict[str, Any] | None:
    """The line of ``task`` in track A's record of library use, by reference; None where the campaign wrote none."""
    from types import SimpleNamespace

    from friday_one import library_use

    try:
        line = next((item for item in library_use.read(SimpleNamespace(dir=campaign_dir / "store")) if item.get("task") == task), None)
    except (OSError, ValueError):
        line = None
    if line is None:
        return None
    return {"record": "friday_one.library_use", "file": str(library_use.path_of(SimpleNamespace(dir=campaign_dir / "store"))), "program": line.get("program"), "accepted": line.get("accepted"),
            "counts": library_use.counts(line)}
