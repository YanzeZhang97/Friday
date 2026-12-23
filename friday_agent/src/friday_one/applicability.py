"""Evidence with its context: what each executed step says of each claim, for which binding (Friday 1.0.1, track D).

Friday 1.0 keeps two lists of record ids for a claim. This module keeps the rows behind them and answers, from the
rows alone, the three questions the lists cannot:

* **which executions count** (:func:`admissible`): the run is valid, the code that ran is the code asked about (the
  row's ``identity``, :mod:`friday_one.forms`), its class is among the campaign's sources, the reader may know of it,
  and its guard functioned where the campaign asks for that. Each is a field of the row and a reason of its own;
* **how far a claim is trusted for one binding** (:func:`estimate`): a Beta posterior of the rows for and against,
  each weighted by how near its binding is to the one asked about (``friday_agent.isolation.planner.posterior``, the
  one implementation, which the planner also runs);
* **whether a binding is inside what was tried** (:func:`scope`, :func:`scopes`, :func:`conflicts`).

A row is one claim of one executed planner step, or the step itself (``kind: "step"``, ``name: "as_predicted"``):

``id`` (``<run>#step<index>``, :func:`friday_one.forms.record_id`), ``run``, ``step``, ``skill``, ``kind``, ``name``,
``identity``, ``behaviour``, ``proposal``, ``identity_scheme``, ``identity_basis`` (of the claim in the program that
ran), ``outcome`` (``supported``, ``contradicted``, ``undetermined``, and under ``evidence.host_change: interrupted``
``interrupted`` for the step the Host's own change of the scene came in, which then keeps what its closing gave in ``observed``) with ``why`` when undetermined or
interrupted, ``judgement``,
``binding`` (``{"roles", "parameters"}`` as executed), ``key``, ``context`` (the binding's numbers and labels by the
path of each leaf), ``source`` (``{"class", "role", "handed", "valid"}``, and ``held_out`` where the run says it), ``task``, ``situation`` (a digest of the
task, the start, the steps executed before and this step's key: the same program in the same situation gives the same
row), ``control_steps``, ``guard`` (what the monitor did in the run, from the run's own record where its step of the
task's log has one, and within the step, both by :func:`friday_one.monitor_dry.health`: :func:`guard_of`) and
``quality`` (what an evaluation attributed to the step; host-only).

The outcome rule (``evidence.attribution: step``, the default) is that of Friday 1.0, written once: an effect is contradicted by a step in which any fact it
predicted was contradicted and supported by one in which all were confirmed; a condition that held when the step was
chosen is supported by a step that went as predicted and contradicted by one judged ``failed``; the step row follows
the condition's rule. A row exists only for an executed step of that skill. Under ``evidence.host_change: interrupted``
one step is taken out of that rule: the step the Host's own change of a scene came in (:func:`rows`), which is evidence
of what the world did after an intervention and of no claim.

Under ``evidence.attribution: staged`` a row says what the attempt is a reading of (:func:`friday_one.attempt_reading.says`):
of an effect, whether the step brought it; of a condition, how a step went that was executed while it failed; of nothing else.
It selects no run, and changes no claim's identity, kind or basis.

With every option at its default :func:`ledger` is :func:`friday_one.forms.claim_ledger`, call for call.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_agent.isolation import planner as _planner

from friday_one import attempt_reading, forms, methods, monitor_dry
from friday_one.events import EventLog

CLASSES = ("verdict", "practice", "ordinary", "retest", "trial", "curator", "final", "control", "evaluation")
FORMAL = ("verdict", "ordinary", "retest", "trial", "curator", "final", "control")
SOURCES = {"verdict": ("verdict",), "formal": FORMAL, "formal_and_practice": (*FORMAL, "practice")}
UNITS = ("execution", "situation", "unit")
ONCE = "unit"  # of UNITS: a success once a test, a failure once a situation (:func:`friday_one.attempt_reading.units`)
ATTRIBUTIONS = ("step", "staged")
STAGED = "staged"
MET = "met"  # of a run's source: whether its registered verdict was met; read for ``staged`` alone and kept on no row
LEFT_OF_A_CONDITION = ("run_missed", "no_verdict")  # why, under ``staged``, a step that went as predicted while a condition failed is not against it
UNGUARDED = ("counted", "not_counted")
READERS = ("actor", "proposer", "curator", "host", "offline")
# What a reader may know of. A trial reaches the Actor and the Curator only when it was handed over; an evaluation
# reaches nobody in an experiment: its rows are for an analysis outside one (``reader="offline"``), which no stage asks for.
VISIBLE = {
    "actor": ("verdict", "practice", "ordinary", "retest", "trial"),
    "proposer": ("verdict", "ordinary", "retest", "trial"),
    "curator": ("verdict", "ordinary", "retest", "trial", "curator", "final", "control"),
    "host": tuple(name for name in CLASSES if name != "evaluation"),
    "offline": CLASSES,
}
HANDED_ONLY = ("actor", "curator")
# The runs from the starts a campaign holds out are a group of their own (:func:`from_held_out`): :func:`admissible` gives
# them to nobody, whatever their class, unless they are asked for by this name, which no role can do.
HELD_OUT = "held_out"
GROUP_READERS = ("host", "offline")
# A gate holds starts back from the session that proposes the copies (``friday_one.curation.gate``). Of the runs of these two classes a
# planner is handed only those from a start known as a working one of a gate and held back by none (:func:`gate_set_of`): a run's source
# says which it is, and one that does not say is handed to nobody.
GATE_RUNS = ("curator", "control")
GATE_SET, WORKING, HELD_BACK, NO_WORKING_START = "gate_set", "working", "held_back", "no_working_start"
FINAL_KNOWN = ("final-registered", "final-ordinary")  # the stages of a final verification's runs from the starts development knew (``stage_final.starts_of``)
QUALITY_READERS = ("host", "offline")  # who a row's ``quality`` is given to: no role, and no planner
SUPPORTED, CONTRADICTED, UNDETERMINED = "supported", "contradicted", "undetermined"
INTERRUPTED = "interrupted"  # the outcome of a row of the step the Host's own change of the scene came in, where it says nothing of the claim (``evidence.host_change``)
STEP, AS_PREDICTED = "step", "as_predicted"
QUALITY, NO_FINDING = "quality", "no_finding"  # the kind and the name of a step's quality row (:func:`quality_rows`): host-only
VERDICT_RUN = {"class": "verdict", "role": "actor", "handed": None, "valid": True}  # what a run of evidence is when it does not say: Friday 1.0's
PRIOR = _planner.EVIDENCE_PRIOR
LISTED = 8  # rows a scope names at most
DEFAULTS = {"sources": "verdict", "count_unit": "execution", "unguarded_support": "counted", "prior": "uniform", "scope_rho": "1.0", "scope_width": "1.0",
            "planner_score": "claims", "risk": "neutral", "attribution": "step", "identity_scheme": forms.IDENTITY_SCHEME,
            "host_change": forms.AS_CLOSED}
READING = ("sources", "count_unit", "unguarded_support", "attribution")  # the options that decide which rows count and what a row says


# ------------------------------------------------------------------------------------------------ rows
def context(binding: Any) -> dict[str, dict[str, Any]]:
    """The numbers and the labels of a binding's roles and parameters (or of a context), by the path of each leaf, and
    for a step of a schema's instance its ports as labels (:func:`friday_one.forms.binding_of`): the wiring is part of
    where a step was tried."""
    numbers, labels = _planner.binding_context(binding)
    return {"numbers": numbers, "labels": labels}


def _pair(row_or_binding: Any) -> tuple[dict[str, float], dict[str, Any]]:
    if isinstance(row_or_binding, Mapping) and "context" in row_or_binding and "outcome" in row_or_binding:
        return _planner.binding_context(row_or_binding["context"])
    return _planner.binding_context(row_or_binding)


def _monitor_rows(record: Path | str) -> list[dict[str, Any]]:
    path = Path(record) / "record.jsonl"
    rows: list[dict[str, Any]] = []
    if not path.is_file():
        return rows
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            if '"monitor"' not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("record") == "monitor":
                rows.append(row)
    return rows


def _read(record: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The planner's rows and the monitor's rows of a record: a public record directory, or its rows already read."""
    if isinstance(record, str | Path):
        return forms.planner_rows(record), _monitor_rows(record)
    planner: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    for row in record or ():
        if not isinstance(row, Mapping):
            continue
        if row.get("event") == forms.PLANNER_EVENT and isinstance(row.get("planner"), Mapping):
            planner.append({"step_index": row.get("step_index"), **row["planner"]})
        elif row.get("record") == "monitor":
            checks.append(dict(row))
        elif "kind" in row and "record" not in row and "event" not in row:
            planner.append(dict(row))  # a planner's row as :func:`friday_one.forms.planner_rows` gives it
    return planner, checks


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


class _Identities:
    """The identities of the claims and the steps of one program that ran, each computed once."""

    def __init__(self, program: str, model: Mapping[str, Any], monitor: Any, environment: Mapping[str, Any] | None, scheme: int,
                 declaration: Mapping[str, Any] | str | None = None) -> None:
        self.args = (program, model)
        self.options = {"monitor": monitor, "environment": environment, "scheme": scheme, "declaration": declaration}
        self.found: dict[tuple[str, str, str], dict[str, Any] | None] = {}

    def claim(self, skill: str, kind: str, name: str) -> dict[str, Any] | None:
        key = (skill, kind, name)
        if key not in self.found:
            self.found[key] = (forms.step_record(*self.args, skill, **self.options) if kind == STEP
                               else forms.claim_record(*self.args, skill, kind, name, **self.options))
        return self.found[key]

    def entry(self, skill: str) -> dict[str, Any] | None:
        """Whose skill a step's is when the task took it from the library: ``{"name", "version", "instance"}``, the
        version by the entry's content (:func:`friday_one.forms.entry_version`). None for a skill of the task's own."""
        key = (skill, "entry", "")
        if key not in self.found:
            declared = forms._skills(self.args[1]).get(skill)
            instance = forms.instance_of(declared)
            shared = declared.get(forms.SHARED) if isinstance(declared, Mapping) else None
            self.found[key] = None if not isinstance(shared, str) and instance is None else {
                "name": shared if isinstance(shared, str) else skill, "version": forms.entry_version(*self.args, skill, scheme=self.options["scheme"]),
                "instance": instance is not None}
        return self.found[key]


_KEPT: dict[str, _Identities] = {}
_KEEP = 48


def _identities(program: str, model: Mapping[str, Any], monitor: Any, environment: Mapping[str, Any] | None, scheme: int,
                declaration: Mapping[str, Any] | str | None = None) -> _Identities:
    """``declaration``: the complete one the program runs under, which scheme 3 alone reads (:func:`friday_one.forms.live_record`)."""
    if scheme != 3:
        declaration = None
    key = _digest([program, model, None if monitor is None else list(monitor), None if environment is None else dict(environment), scheme, declaration])
    if key not in _KEPT:
        while len(_KEPT) >= _KEEP:
            _KEPT.pop(next(iter(_KEPT)))
        _KEPT[key] = _Identities(program, model, monitor, environment, scheme, declaration)
    return _KEPT[key]


def _why(step: Mapping[str, Any]) -> str:
    judgement = step.get("judgement")
    if judgement == "deviated":
        return "deviated"
    if judgement == "unconfirmed":
        return "not_observed"
    return "cancelled" if (step.get("execution") or {}).get("status") == "cancelled" else "unfinished"


def _by_judgement(step: Mapping[str, Any]) -> tuple[str, str | None]:
    judgement = step.get("judgement")
    if judgement == AS_PREDICTED:
        return SUPPORTED, None
    if judgement == "failed":
        return CONTRADICTED, None
    return UNDETERMINED, _why(step)


GUARD_FACTS = ("checks", "raised", "ran", "answered", "acted")


def guard_of(checks: Iterable[Mapping[str, Any]], executed: Sequence[int] | None, run: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """What the monitor did beside one step (``executed``: its control steps, first and last; None: it moved nothing).

    ``run``: the run's own record of its monitor, which the Host writes into the run's step of the task's log
    (``monitor``: :func:`friday_one.monitor_dry.health_of` of the run, framework 1.0.1). It is read first. A run of
    Friday 1.0 has none in its step: the same facts are then read from ``checks`` (the monitor's rows of the record) by
    the same function, so the two readings of one record are equal (``run_from``: ``run_step`` or ``record``).

    ``status``, and the level it was read at (``of``): ``void`` of the ``run`` when the run's record says that no check
    of the whole run ran; otherwise of the ``step``, by the checks within it, never merged: ``none`` (no check fell in
    the step), ``void`` (every check there raised: nothing ran beside the step), ``functioned`` (a check ran); and
    ``functioned`` of the ``run`` when the run's record says a check ran and the monitor's rows are not at hand.
    ``checks``, ``raised``, ``ran``, ``answered``, ``acted``: of the step; ``run``: the same five of the whole run."""
    checks = list(checks)
    whole = monitor_dry.health(checks) if run is None else run
    inside = [] if executed is None else [row for row in checks if type(row.get("step_index")) is int and executed[0] <= row["step_index"] <= executed[1]]
    told = monitor_dry.health(inside)
    if whole.get("checks") and not whole.get("ran"):
        status, level = "void", "run"
    elif whole.get("checks") and not checks:
        status, level = "functioned", "run"
    else:
        status, level = ("none" if not told["checks"] else "functioned" if told["ran"] else "void"), "step"
    return {"status": status, "of": level, **{name: told[name] for name in GUARD_FACTS}, "run": {name: whole.get(name) for name in GUARD_FACTS},
            "run_from": "record" if run is None else "run_step"}


def rows(record: Any, *, run: str, program: str, model: Any, monitor: tuple[str, Any] | None = None, environment: Mapping[str, Any] | None = None,
         source: Mapping[str, Any] | None = None, start: Mapping[str, Any] | None = None, task: str | None = None,
         scheme: int = forms.IDENTITY_SCHEME, change: Mapping[str, Any] | None = None, attribution: str = "step", units: bool = False,
         declaration: Mapping[str, Any] | str | None = None, host_change: str = forms.AS_CLOSED) -> list[dict[str, Any]]:
    """The rows of one run: one for each claim an executed step judged, and one for each step (see the module).

    ``record``: the run's public record directory (``record.jsonl``), or its rows; ``program``, ``model``, ``monitor``,
    ``environment``: what ran (a :class:`friday_one.forms.FormalRun` holds them; ``model`` as text or read), and under
    ``scheme`` 3 ``declaration``, the complete one it ran under (:func:`friday_one.forms.live_record`). ``source``:
    ``{"class", "role", "handed", "valid"}``; without one the run is a valid verdict run of the Actor, which is what a
    run of evidence was in Friday 1.0. A source may also hold ``held_out`` (whether the run is from a start the campaign holds
    out: :func:`from_held_out`), which every row keeps, and ``monitor``: the run's own record of its monitor from its
    step of the task's log (:func:`source_of`), which :func:`guard_of` reads first. ``start``: ``{"task", "seed", "scene"}``. ``control_steps``: the control steps
    the step executed, ``[s0 + 1, s1]`` between its ``step_start`` (written at ``s0``) and its ``step`` (at ``s1``), as
    :mod:`friday_one.quality_attribution` counts them; None for a step that moved nothing. ``quality`` is None here:
    :func:`with_quality` fills it, for the Host alone.

    **A change the Host itself made in the scene** (a trial may ask for one; a retest, a gate run and a practice run
    from its scene meet it again). ``change``: ``{"kind", "after_step"}`` (:func:`friday_one.forms.host_change`); for a
    record directory it is read from the Host's summary of the run (:func:`friday_one.forms.host_change_of`). The step
    it came in (:func:`friday_one.forms.interrupted_step`) was chosen, and its conditions read, in a scene the Host
    then changed. ``host_change``: the campaign's ``evidence.host_change``. ``as_closed``: its rows say what its closing gave, by
    the rule of any other step. ``interrupted``: every row of that step has the outcome :data:`INTERRUPTED` with ``why`` ``the_hosts_change``, and
    keeps what the step's own closing gave in ``observed`` (``{"outcome", "why"}``). Such a row is kept and counted as
    what it is and is for nothing and against nothing: no estimate, no count of a claim and no scope reads it.
    ``attribution`` ``staged`` sets the step aside by its own rule, whichever value this is. Under both values the
    rows of that step and of every step after it carry ``host_change`` (``{"kind", "after_step", "step": "under_way" |
    "after"}``): what a program did after the change is evidence as any other, of the skills that ran then, and a
    reader can tell it apart as what was shown of a scene the Host had changed.

    ``attribution`` ``staged``: the rows of a step are what its attempt is a reading of (:func:`friday_one.attempt_reading.says`),
    each ``supported`` (for the claim) or ``contradicted`` (against it), with ``attribution`` on it; the step's own row is there always,
    ``undetermined`` with the reason where the attempt says nothing; a step that went as predicted while a condition failed, in a run that is not
    known to have met (``source["met"]``), leaves a row that is ``undetermined`` for one of :data:`LEFT_OF_A_CONDITION`. ``staged`` or ``units``: every
    row holds the unit of its attempt (``attempt``: :func:`_attempts`). By default neither is read, and the rows are the bytes they were.
    """
    if attribution not in ATTRIBUTIONS:
        raise ValueError(f"evidence.attribution is one of {ATTRIBUTIONS}, not {attribution!r}")
    apart = forms.host_change_reading(host_change) != forms.AS_CLOSED or attribution == STAGED
    if isinstance(model, str):
        try:
            model = json.loads(model)
        except ValueError:
            return []
    if not isinstance(model, Mapping):
        return []
    planner, checks = _read(record)
    if change is None and isinstance(record, str | Path):
        change = forms.host_change_of(record)
    identities = _identities(program, model, monitor, environment, scheme, declaration)
    told_source = dict(VERDICT_RUN) if source is None else {"class": source.get("class"), "role": source.get("role"), "handed": source.get("handed"),
                                                            "valid": source.get("valid") if type(source.get("valid")) is bool else None,
                                                            **({HELD_OUT: source[HELD_OUT]} if type(source.get(HELD_OUT)) is bool else {}),
                                                            **({GATE_SET: source[GATE_SET]} if isinstance(source.get(GATE_SET), str) else {})}
    recorded = source.get("monitor") if source is not None and isinstance(source.get("monitor"), Mapping) else None
    start = dict(start or {})
    task = task if task is not None else start.get("task") if start.get("task") is not None else model.get("task")
    steps = forms.step_rows(planner)
    done = {step.get("index") for step in steps}
    last = max((row["step_index"] for row in planner if type(row.get("step_index")) is int), default=None)
    for row in planner:  # a step the episode ended in: it began, was never judged, and ran to the end of the record
        if row.get("kind") == "step_start" and row.get("index") not in done:
            steps.append({"index": row.get("index"), "skill": row.get("skill"), "key": row.get("key"), "judgement": None, "began_at": row.get("step_index"),
                          "step_index": last, "binding": forms.binding_of(row.get("binding"))})
    read = _attempts(record, run, {"task": task, "seed": start.get("seed"), "scene": start.get("scene")}, identities, model, change) if steps and (units or attribution == STAGED) else {}
    changed_after = None if change is None else change.get("after_step")
    cut = None if change is None else forms.interrupted_step(steps, changed_after)
    told: list[dict[str, Any]] = []
    before: list[list[Any]] = []
    previous_end: Any = None
    for step in steps:
        skill, binding = str(step.get("skill")), step.get("binding")
        began = step.get("began_at") if type(step.get("began_at")) is int else previous_end
        ended = step.get("step_index")
        previous_end = ended if type(ended) is int else previous_end
        executed = [began + 1, ended] if type(began) is int and type(ended) is int and ended > began else None
        base = {
            "id": forms.record_id(run, step), "run": run, "step": step.get("index"), "skill": skill, "judgement": step.get("judgement"),
            "binding": binding, "key": step.get("key"), "context": context(binding), "source": dict(told_source), "task": task,
            "situation": _digest([task, start.get("seed"), start.get("scene"), before, skill, step.get("key")]),
            "control_steps": executed, "guard": guard_of(checks, executed, recorded), "quality": None,
        }
        entry = identities.entry(skill)
        if entry is not None:  # a skill taken from the library: the row is the entry's at its version, under this task's binding
            base["entry"] = dict(entry)
        before = [*before, [skill, step.get("key")]]
        under_way = cut is not None and step.get("index") == cut  # the Host's change came in this step
        interrupted = under_way and apart  # and it is evidence of no claim
        if under_way or (type(changed_after) is int and type(began) is int and began >= changed_after):
            base["host_change"] = {"kind": change.get("kind"), "after_step": changed_after, "step": "under_way" if under_way else "after"}
        attempt, unit = read.get(step.get("index")) or (None, None)
        if unit is not None:
            base["attempt"] = unit
        if attribution == STAGED:
            base["attribution"] = STAGED

        def put(kind: str, name: str, outcome: str, why: str | None, base: dict[str, Any] = base, skill: str = skill, interrupted: bool = interrupted) -> None:
            record = identities.claim(skill, kind, name) or {}
            read = {"outcome": INTERRUPTED, "why": forms.HOST_CHANGE, "observed": {"outcome": outcome, "why": why}} if interrupted else {"outcome": outcome, "why": why}
            told.append({**base, "kind": kind, "name": name, "identity": record.get("identity"), "behaviour": record.get("behaviour"),
                         "proposal": record.get("proposal"), "identity_scheme": scheme, "identity_basis": record.get("identity_basis"), **read})

        if attribution == STAGED and not interrupted:  # the row of an interrupted step is what it was: of no claim
            for kind, name, outcome, why in _staged(attempt, (source or {}).get(MET)):
                put(kind, name, outcome, why)
            continue
        effects: dict[str, list[str]] = {}
        for item in step.get("effects") or ():
            if isinstance(item, Mapping) and isinstance(item.get("effect"), str):
                effects.setdefault(item["effect"], []).append(str(item.get("verdict")))
        for effect, verdicts in effects.items():
            if "contradicted" in verdicts:
                put("effect", effect, CONTRADICTED, None)
            elif verdicts and all(verdict == "confirmed" for verdict in verdicts):
                put("effect", effect, SUPPORTED, None)
            else:
                put("effect", effect, UNDETERMINED, "not_observed")
        for condition in step.get("conditions_at_choice") or ():
            if condition.get("status") == "holds":
                put("condition", str(condition.get("name")), *_by_judgement(step))
        put(STEP, AS_PREDICTED, *_by_judgement(step))
    return told


def _attempts(record: Any, run: str, start: Mapping[str, Any], identities: _Identities, model: Mapping[str, Any], change: Mapping[str, Any] | None) -> dict[Any, tuple[dict[str, Any], dict[str, Any]]]:
    """The attempts of a run by their step (:func:`friday_one.attempt_reading.attempts`), each with what a row holds of its unit:
    ``place`` and ``first`` (the id of the first attempt of its row of failures) of :func:`friday_one.attempt_reading.units` at the registered start
    (task, seed and scene together), ``has_situation``, ``outcome``, ``at`` (the start and the roles, which a condition is counted
    once for) and ``claims`` (the identity each claim of its skill had). A start whose seed is not known is the start of no other run. No digest of a state
    is read: what a count is made of is what a role may be shown."""
    trace = attempt_reading.read_record(record) if isinstance(record, str | Path) else attempt_reading.trace_of(record or ())
    where = dict(start) if type(start.get("seed")) is int else ["not known", run]
    found = attempt_reading.attempts(trace, change=change)

    def identity_of(skill: str, kind: str = STEP, name: str = AS_PREDICTED) -> Any:
        return (identities.claim(skill, kind, name) or {}).get("identity")

    declared = forms._skills(model)
    placed = attempt_reading.units(found, where, lambda skill: identity_of(skill) or ["not known", run, skill])
    told: dict[Any, tuple[dict[str, Any], dict[str, Any]]] = {}
    for attempt, unit in zip(found, placed, strict=True):
        skill = attempt["skill"]
        claims = {f"{kind}/{item['name']}": identity_of(skill, kind, item["name"]) for kind, key in (("condition", "conditions"), ("effect", "effects"))
                  for item in (declared.get(skill) or {}).get(key) or () if isinstance(item, Mapping) and isinstance(item.get("name"), str)}
        told[attempt["step"]] = (attempt, {
            "place": unit["place"], "first": forms.record_id(run, {"index": found[unit["first"]]["step"]}), "has_situation": unit["has_situation"],
            "outcome": attempt["reading"]["outcome"], "at": _digest([where, (attempt["binding"] or {}).get("roles")]), "claims": claims})
    return told


def _staged(attempt: Mapping[str, Any] | None, met: Any) -> list[tuple[str, str, str, str | None]]:
    """What the rows of one step say under ``evidence.attribution: staged``: ``(kind, name, outcome, why)`` each."""
    if attempt is None:
        return [(STEP, AS_PREDICTED, UNDETERMINED, attempt_reading.NOT_JUDGED)]
    said = {(kind, name): for_it for kind, name, for_it in attempt_reading.says(attempt, met=met)}
    told = [(kind, name, SUPPORTED if for_it else CONTRADICTED, None) for (kind, name), for_it in said.items()]
    if met is not True:
        why = LEFT_OF_A_CONDITION[0 if met is False else 1]
        told += [(kind, name, UNDETERMINED, why) for kind, name, _for_it in attempt_reading.says(attempt, met=True) if (kind, name) not in said]
    if (STEP, AS_PREDICTED) not in said:
        reading = attempt["reading"]
        told.append((STEP, AS_PREDICTED, UNDETERMINED, reading["why"] or reading["outcome"] or reading["reading"]))
    return told


def run_rows(run: forms.FormalRun, *, scheme: int = forms.IDENTITY_SCHEME, attribution: str = "step", units: bool = False,
             host_change: str = forms.AS_CLOSED) -> list[dict[str, Any]]:
    """:func:`rows` of a run of evidence as a submission is given it."""
    return rows(run.record, run=run.name, program=run.program, model=run.model, monitor=run.monitor, environment=run.environment, source=run.source,
                start=run.start, scheme=scheme, attribution=attribution, units=units, declaration=run.declaration, host_change=host_change)


def _rows_by(options: Mapping[str, Any]) -> dict[str, Any]:
    """What :func:`run_rows` is asked for beside the rows of 1.0 under a campaign's ``options``: nothing by default."""
    return {**{name: options[name] for name in ("attribution", "host_change") if options[name] != DEFAULTS[name]}, **({"units": True} if options["count_unit"] == ONCE else {})}


def label(row: Mapping[str, Any]) -> str:
    """The claim of a row as a ledger names it: ``<skill>/<kind>/<name>``."""
    return f"{row['skill']}/{row['kind']}/{row['name']}"


def from_held_out(source: Any) -> bool:
    """Whether the run of ``source`` is read as one from a start its campaign holds out: its source says so, or it is a run of
    a final verification that does not say it started from a known one. What is not known to be known is held out."""
    source = source if isinstance(source, Mapping) else {}
    return source.get(HELD_OUT) is True or (source.get("class") == "final" and source.get(HELD_OUT) is not False)


def source_of(step_id: str, outputs: Mapping[str, Any], *, handed: bool | None = None, held_out: Iterable[int] = ()) -> dict[str, Any] | None:
    """The source of a run from the step of the task's log that made it (``run:<role>:<stage>:<n>``) and what the log
    keeps of it; None for a step that is no run of a program (a look). ``handed``: of a trial, whether the Actor was
    handed it. Where the step keeps what the run's monitor did (``monitor``, framework 1.0.1), the source holds it for
    the guard of the run's rows. A run of a final verification says whether its start is held out (``held_out``, read from
    the name of its stage; absent where the name does not tell), and so does, where it is so, every run whose seed is
    among ``held_out`` (the campaign's: :func:`held_out_seeds`), whatever its class."""
    parts = str(step_id).split(":")
    if len(parts) < 3 or parts[0] != "run":
        return None
    role, stage = parts[1], parts[2]
    formal = bool(outputs.get("formal"))
    if role == "actor":
        found = "verdict" if formal else "practice" if "formal" in outputs else None
    elif role == "proposer":
        found = "trial"
    elif role == "curator":
        found = "curator"
    elif role == "host" and formal:
        found = "ordinary" if stage == "ordinary" else "retest" if re.fullmatch(r"(challenge|late)-\d+", stage) else "final" if stage.startswith("final") else None
    else:
        found = None
    if found is None:
        return None
    valid = outputs.get("valid")
    told = {"class": found, "role": role, "handed": handed if found == "trial" else None, "valid": valid if type(valid) is bool else None}
    start = outputs.get("start")
    if stage.startswith("final-fresh-") or (isinstance(start, Mapping) and type(start.get("seed")) is int and start["seed"] in frozenset(held_out)):
        told[HELD_OUT] = True
    elif stage in FINAL_KNOWN and found == "final":
        told[HELD_OUT] = False
    if isinstance(outputs.get("monitor"), Mapping):
        told["monitor"] = dict(outputs["monitor"])
    return told


# ------------------------------------------------------------------------------------------------ which rows count
def admissible(rows: Iterable[Mapping[str, Any]], *, sources: str = "verdict", reader: str = "actor", unit: str = "execution",
               unguarded: str = "counted", beside: Sequence[str] = (), group: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """The rows that count for ``reader`` under the campaign's rules, in the order given, and those left out with the
    reason of each (``{"rows", "left_out": [{"id", "kind", "name", "why"}]}``).

    ``why``: ``invalid_run`` (the run is not known to be valid), ``source`` (its class is not among ``sources``),
    ``not_visible`` (the reader may not know of it), ``guard_void`` (``unguarded="not_counted"``: a supporting row of a
    step beside which every check of the monitor raised; a contradiction counts whatever the guard; of rows read as ``staged`` a row
    of a step that went as predicted, whichever way it counts, and no other), ``same_situation`` (``unit="situation"``: a later row of
    the same claim in the same situation with the same outcome; one that reads otherwise is kept, and :func:`conflicts` lists it) and ``same_unit``
    (``unit="unit"``: :func:`_counted_once`). The caller selects by identity.
    A row's ``quality`` (what an evaluation attributed to its step) is given back only to the Host and to an analysis
    outside an experiment: for every other reader it is None, whatever the row held, and a quality row
    (:func:`quality_rows`, whose outcome is the evaluation's) is left out as ``host_only``. What a verdict told of a
    row's run (:func:`with_told`) stays with the reader it was told to: for another role those fields are None.
    ``beside``: classes of run whose valid rows count whatever ``sources`` and the reader's visibility say: what a
    campaign's ``evidence.accumulate`` names for the planner of a run (:func:`hand`), and nothing a role reads. Of the
    classes of :data:`GATE_RUNS` they count only where the source says that the run is from a working start of a gate
    (``gate_set``: :func:`gate_set_of`); the others are left out as ``held_back`` or ``no_working_start``, whatever their outcome.

    A row of a run from a start the campaign holds out (:func:`from_held_out`) is left out as ``held_out`` for every
    reader, whatever its class, ``sources`` and ``beside``. ``group``: :data:`HELD_OUT` asks for those rows by name and
    gives them alone (every other row is left out as ``another_group``), so that no count of them is ever one with
    another's; only the Host and an analysis outside an experiment may ask, and no role is given the group.
    """
    if group not in (None, HELD_OUT):
        raise ValueError(f"group is None or {HELD_OUT!r}")
    if group is not None and reader not in GROUP_READERS:
        raise ValueError(f"no role is given the runs from the starts a campaign holds out: they are read by {GROUP_READERS}")
    if set(beside) - set(CLASSES):
        raise ValueError(f"a class of run is one of {CLASSES}")
    if sources not in SOURCES or reader not in READERS or unit not in UNITS or unguarded not in UNGUARDED:
        raise ValueError(f"sources is one of {sorted(SOURCES)}, reader one of {READERS}, unit one of {UNITS}, unguarded one of {UNGUARDED}")
    allowed = SOURCES[sources] if reader != "offline" else (*SOURCES[sources], "evaluation")
    kept: list[dict[str, Any]] = []
    left: list[dict[str, Any]] = []
    read: list[Mapping[str, Any]] = []  # the rows of the runs that are read
    seen: dict[tuple[Any, ...], set[str]] = {}
    for row in rows:
        source = row.get("source") or {}
        found = source.get("class")
        why = None
        if from_held_out(source) is not (group is not None):
            why = HELD_OUT if group is None else "another_group"
        elif found in beside and found in GATE_RUNS and source.get(GATE_SET) != WORKING:
            why = HELD_BACK if source.get(GATE_SET) == HELD_BACK else NO_WORKING_START
        elif row.get("kind") == QUALITY and reader not in QUALITY_READERS:
            why = "host_only"
        elif source.get("valid") is not True:
            why = "invalid_run"
        elif found not in beside and found == "evaluation" and reader != "offline":
            why = "not_visible"
        elif found not in beside and found not in allowed:
            why = "source"
        elif found not in beside and (found not in VISIBLE[reader] or (found == "trial" and reader in HANDED_ONLY and source.get("handed") is not True)):
            why = "not_visible"
        elif unguarded == "not_counted" and _went_well(row) and (row.get("guard") or {}).get("status") == "void":
            why = "guard_void"
        elif unit == "situation":
            outcomes = seen.setdefault((row.get("skill"), row.get("kind"), row.get("name"), row.get("identity"), row.get("situation")), set())
            if row.get("outcome") in outcomes:
                why = "same_situation"
            outcomes.add(str(row.get("outcome")))
        if why is None:
            if reader in QUALITY_READERS:
                kept.append(dict(row))
            elif "told_to" in row and row.get("told_to") != reader:
                kept.append({**row, "quality": None, **dict.fromkeys(TOLD_FIELDS)})  # told to another reader: this one holds nothing of it
            else:
                kept.append({**row, "quality": None})
        else:
            left.append({"id": row.get("id"), "kind": row.get("kind"), "name": row.get("name"), "why": why})
        if why in (None, "guard_void"):
            read.append(row)
    if unit == ONCE:
        kept, again = _counted_once(kept, read)
        left += [{"id": row.get("id"), "kind": row.get("kind"), "name": row.get("name"), "why": "same_unit"} for row in again]
    return {"rows": kept, "left_out": left}


def _went_well(row: Mapping[str, Any]) -> bool:
    """Whether ``row`` is of a step that went as predicted, as ``evidence.unguarded_support`` asks: by the rule of 1.0 a supporting row."""
    return (row.get("attempt") or {}).get("outcome") == attempt_reading.AS_PREDICTED if row.get("attribution") == STAGED else row.get("outcome") == SUPPORTED


def _counted_once(rows: Sequence[Mapping[str, Any]], read: Iterable[Mapping[str, Any]]) -> tuple[list[Any], list[Any]]:
    """``evidence.count_unit: unit``: the ``rows`` that count and those that repeat an earlier one.

    Of an effect and of the step itself a row for it counts once a test and a row against it once a situation (:func:`friday_one.attempt_reading.marked`), where
    the attempts of one test, among the steps of the runs the count reads (``read``), do not differ in outcome; where they do, each is its own. Of a
    condition a row counts once for each start and set of roles, for it and against it apart. A row for a claim that has another identity or is of another
    version of its entry is another claim's. The first row of a unit is the one that counts, so its binding is that of the unit's first attempt. A row that says nothing,
    one of a step the Host's own change came in and one whose claim's code could not be shown are no count and stay. ``ValueError`` for rows of
    claims without the rows of their steps: whether a test is one unit is read from every attempt of it."""

    def whose(row: Mapping[str, Any], name: str, identity: Any) -> tuple[Any, ...]:
        return (row.get("skill"), name, identity, (row.get("entry") or {}).get("version"))

    attempts: dict[tuple[Any, ...], dict[Any, dict[str, Any]]] = {}
    for row in read:
        unit = row.get("attempt")
        if row.get("kind") == STEP and unit is not None:
            for name, identity in ((f"{STEP}/{AS_PREDICTED}", row.get("identity")), *unit["claims"].items()):
                claim = whose(row, name, identity)
                attempts.setdefault(claim, {})[row["id"]] = {**{key: unit[key] for key in ("place", "first", "has_situation", "outcome")}, "id": row["id"], "identity": claim}
    marks: dict[tuple[Any, ...], dict[Any, dict[str, Any]]] = {}
    seen: set[tuple[Any, ...]] = set()
    kept, again = [], []
    for row in rows:
        if row.get("outcome") not in (SUPPORTED, CONTRADICTED) or row.get("identity") is None:
            kept.append(row)
            continue
        claim = whose(row, f"{row['kind']}/{row['name']}", row["identity"])
        if row["id"] not in attempts.get(claim, {}):
            raise ValueError("under `evidence.count_unit: unit` the rows of a claim are read with those of the steps they are of (`rows(..., units=True)`)")
        if row["kind"] == "condition":
            key = row["attempt"]["at"]
        else:
            if claim not in marks:
                marks[claim] = attempt_reading.marked(attempts[claim].values())
            mark = marks[claim][row["id"]]
            key = mark["test"] if row["outcome"] == SUPPORTED or mark["situation"] is None else mark["situation"]
        (again if (claim, row["outcome"], key) in seen else kept).append(row)
        seen.add((claim, row["outcome"], key))
    return kept, again


def _records(rows: Iterable[Mapping[str, Any]]) -> list[tuple[tuple[dict[str, float], dict[str, Any]], int]]:
    return [(_planner.binding_context(row["context"]), 1 if row["outcome"] == SUPPORTED else 0) for row in rows if row.get("outcome") in (SUPPORTED, CONTRADICTED)]


# ------------------------------------------------------------------------------------------------ the estimate
def estimate(rows: Iterable[Mapping[str, Any]], x: Any = None, *, prior: Sequence[float] = PRIOR, rho: float = 1.0, width: float = 1.0) -> dict[str, Any]:
    """How far the claim of ``rows`` is trusted for the binding ``x`` (none: whatever the binding): ``mean`` and ``sd`` of
    ``Beta(a, b)``, the weighted rows for and against (``support``, ``against``), all of them (``all``: ``[S, C]``) and
    how near the nearest is (``nearest``). With the defaults ``mean`` is ``(S + 1) / (S + C + 2)``.
    ``rows``: the admissible rows of one claim of one identity; ``x``: a binding or its context."""
    found = _planner.posterior(_records(rows), None if x is None else _pair(x), prior=prior, rho=rho, factor=width)
    return {"mean": found["mean"], "sd": found["sd"], "a": found["a"], "b": found["b"], "support": found["support"], "against": found["against"],
            "all": [int(found["all_support"]), int(found["all_against"])], "nearest": found["nearest"]}


def pooled(rows: Iterable[Mapping[str, Any]]) -> tuple[float, float]:
    """The prior of ``evidence.prior: pooled``: how often the claims of ``rows`` came out true, whatever their code
    (``(1 + S) / (2 + n)``), weighing as two rows. ``rows``: the admissible rows of one kind of one task, any identity."""
    found = _records(rows)
    return (1 + sum(y for _context, y in found)) / (2 + len(found)), PRIOR[1]


def same_binding(a: Any, b: Any) -> bool:
    """Whether two bindings are one: roles and labels equal, every number within 1 % (at least 0.001). True when either is
    absent. The ports of a schema's instance are labels of its binding: two instances of one entry wired to other facts
    are two bindings, whatever their roles and parameters (a sentence shown for one is not thereby shown for the
    other)."""
    if a is None or b is None:
        return True
    return _planner.nearness(_planner.binding_context(a), _planner.binding_context(b)) > 0.0


def _range(values: Sequence[float]) -> list[float] | None:
    return [min(values), max(values)] if values else None


def scope(rows: Iterable[Mapping[str, Any]], x: Any, *, prior: Sequence[float] = PRIOR, rho: float = 1.0, width: float = 1.0) -> dict[str, Any]:
    """Whether the binding ``x`` is inside what the rows of a claim tried, and on what numbers.

    ``position``: ``inside`` (every number of ``x`` within the range the rows of its roles and labels cover, widened by
    the floor), ``edge`` (not inside, within one width of an executed binding), ``beyond`` (neither). ``status``, from
    the rows near ``x``: ``supported``, ``contradicted``, ``mixed``, ``untested``. ``nearest``, ``support``, ``against``
    (how near the nearest row is, and the rows for and against weighted by nearness alone), ``all`` (``[S, C]``),
    ``estimate``, ``sd``, ``prior``, ``rows`` (the nearest, at most 8), ``by_number`` (for each number of ``x``: its
    value, the range tried, the range supported, the width), ``rho``, ``width``.
    """
    rows = [row for row in rows if row.get("outcome") in (SUPPORTED, CONTRADICTED)]
    point = _pair(x)
    records = _records(rows)
    covered = _planner.covered_ranges(item[0] for item in records)
    found = _planner.posterior(records, point, prior=prior, rho=rho, factor=width)
    near = [(_planner.nearness(point, item[0], covered, width), position) for position, item in enumerate(records)]
    alike = [(item, row) for item, row in zip(records, rows, strict=True) if item[0][1] == point[1] and item[0][0].keys() == point[0].keys()]
    by_number: dict[str, Any] = {}
    inside = bool(alike)
    for name, value in point[0].items():
        tried = [item[0][0][name] for item, _row in alike]
        for_it = [item[0][0][name] for item, _row in alike if item[1]]
        floor = _planner.number_width(value, value)
        inside = inside and bool(tried) and min(tried) - floor <= value <= max(tried) + floor
        by_number[name] = {"value": value, "tried": _range(tried), "supported": _range(for_it), "width": _planner.number_width(value, value, covered.get(name, 0.0), width)}
    support, against = found["near_support"], found["near_against"]
    status = "mixed" if support > 0 and against > 0 else "supported" if support > 0 else "contradicted" if against > 0 else "untested"
    return {
        "position": "inside" if inside else "edge" if found["nearest"] > 0 else "beyond", "status": status, "nearest": found["nearest"], "support": support,
        "against": against, "all": [int(found["all_support"]), int(found["all_against"])], "estimate": found["mean"], "sd": found["sd"],
        "prior": [float(prior[0]), float(prior[1])], "rows": [rows[position]["id"] for k, position in sorted(near, key=lambda item: (-item[0], item[1])) if k > 0][:LISTED],
        "by_number": by_number, "rho": rho, "width": width,
    }


def conflicts(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The pairs of rows of one claim and identity that say otherwise of one binding: ``{"claim", "identity", "supported":
    id, "contradicted": id, "same_situation"}``, one for each contradicted row that has a supported row of its binding.
    Two such rows say that something the binding does not carry decides the outcome: a condition or a parameter is missing."""
    by_claim: dict[tuple[str, Any], list[Mapping[str, Any]]] = {}
    for row in rows:
        if row.get("outcome") in (SUPPORTED, CONTRADICTED):
            by_claim.setdefault((label(row), row.get("identity")), []).append(row)
    told = []
    for (name, identity), listed in by_claim.items():
        for_it = [(row, _planner.binding_context(row["context"])) for row in listed if row["outcome"] == SUPPORTED]
        for row in listed:
            if row["outcome"] != CONTRADICTED:
                continue
            point = _planner.binding_context(row["context"])
            other = next((item for item, at in for_it if _planner.nearness(point, at) > 0.0), None)
            if other is not None:
                told.append({"claim": name, "identity": identity, "supported": other["id"], "contradicted": row["id"], "same_situation": other.get("situation") == row.get("situation")})
    return told


def scopes(rows: Iterable[Mapping[str, Any]], *, identities: Mapping[str, Any] | None = None, prior: Sequence[float] = PRIOR) -> dict[str, dict[str, Any]]:
    """For each claim of ``rows`` (``<skill>/<kind>/<name>``): what was tried and how it came out.

    ``identity``, ``identity_scheme``, ``situations``, ``support``, ``against``, ``undetermined``, ``unguarded`` (rows for
    it beside a monitor whose every check raised), ``estimate``, ``numbers`` (for each number of the bindings: the range
    tried, supported, contradicted, and the width of one row), ``labels`` (for each label: ``{value: [S, C]}``),
    ``conflicts`` and ``other_identities`` (rows of the claim under another identity, which are not read). The identity
    read is the one ``identities`` names for the claim, else that of its last row."""
    by_claim: dict[str, list[Mapping[str, Any]]] = {}
    for row in rows:
        by_claim.setdefault(label(row), []).append(row)
    told: dict[str, dict[str, Any]] = {}
    for name, listed in by_claim.items():
        identity = identities[name] if identities is not None and name in identities else listed[-1].get("identity")
        mine = [row for row in listed if row.get("identity") == identity]
        decided = [row for row in mine if row.get("outcome") in (SUPPORTED, CONTRADICTED)]
        records = _records(decided)
        covered = _planner.covered_ranges(item[0] for item in records)
        numbers: dict[str, Any] = {}
        for leaf in sorted({leaf for item, _y in records for leaf in item[0]}):
            tried = [item[0][leaf] for item, _y in records if leaf in item[0]]
            numbers[leaf] = {"tried": _range(tried), "supported": _range([item[0][leaf] for item, y in records if y and leaf in item[0]]),
                             "contradicted": _range([item[0][leaf] for item, y in records if not y and leaf in item[0]]),
                             "width": _planner.number_width(max(tried, key=abs), max(tried, key=abs), covered.get(leaf, 0.0))}
        labels: dict[str, dict[str, list[int]]] = {}
        for item, y in records:
            for leaf, value in item[1].items():
                labels.setdefault(leaf, {}).setdefault(str(value), [0, 0])[0 if y else 1] += 1
        support = sum(y for _item, y in records)
        told[name] = {
            "identity": identity, "identity_scheme": mine[-1].get("identity_scheme") if mine else None, "situations": len({row.get("situation") for row in mine}),
            "support": support, "against": len(records) - support, "undetermined": len(mine) - len(decided),
            "unguarded": sum(1 for row in decided if row["outcome"] == SUPPORTED and (row.get("guard") or {}).get("status") == "void"),
            "estimate": _planner.posterior(records, prior=prior)["mean"], "numbers": numbers, "labels": labels, "conflicts": len(conflicts(decided)),
            "other_identities": len(listed) - len(mine),
        }
    return told


def calibration(rows: Iterable[Mapping[str, Any]], *, prior: Any = PRIOR, rho: float = 1.0, width: float = 1.0, bins: int = 5,
                scored: Callable[[Mapping[str, Any]], bool] | None = None, admitted: Callable[[Mapping[str, Any]], bool] | None = None,
                within_run: bool = True) -> dict[str, Any]:
    """How well the estimate predicted each row from the rows before it (prequential): each decided row, in the order
    given, is predicted from the earlier rows of its claim and identity for its own binding, and then added to them.

    ``{"rows", "with_evidence", "brier", "log_loss", "auc", "reliability": [{"from", "to", "rows", "predicted", "observed"}]}``.
    ``auc``: how often a row that came out true was given a higher estimate than one that did not (a tie counts half;
    None when the rows came out one way only): what the estimate tells apart, whatever its level. ``prior``: ``(mean, weight)``, or ``"pooled"``: the share of the earlier rows of the same kind of the same task that
    came out true, whatever their identity (:func:`pooled`). ``scored``: which rows are predicted (default: all);
    ``admitted``: which rows become evidence for later ones (default: all), so that a rule of admission can be scored
    on every executed step and not only on the steps it admits. ``within_run``: whether a row is evidence for the later
    rows of its own run (what a planner holds within an episode); when not, a row is predicted from the rows of earlier
    runs alone (what a declaration can hold when a run starts), and the rows of one run are to follow one another.
    ``rows``: in the order of time; no estimate reads a row at or after its own.
    """
    earlier: dict[tuple[str, Any], list[tuple[Any, int]]] = {}
    pool: dict[tuple[Any, str], list[int]] = {}
    found: list[tuple[float, int]] = []
    held: list[tuple[tuple[str, Any], tuple[Any, str], Any, int]] = []  # the rows of the run being read, when they wait for its end
    informed = 0
    run: Any = None

    def add(key: tuple[str, Any], part: tuple[Any, str], point: Any, y: int) -> None:
        earlier.setdefault(key, []).append((point, y))
        pool.setdefault(part, [0, 0])[0 if y else 1] += 1

    for row in rows:
        if row.get("outcome") not in (SUPPORTED, CONTRADICTED):
            continue
        if not within_run and row.get("run") != run:
            for item in held:
                add(*item)
            held, run = [], row.get("run")
        y = 1 if row["outcome"] == SUPPORTED else 0
        key = (label(row), row.get("identity"))
        part = (row.get("task"), str(row.get("kind")))
        point = _planner.binding_context(row["context"])
        if scored is None or scored(row):
            seen = pool.get(part, (0, 0))
            used = ((1 + seen[0]) / (2 + seen[0] + seen[1]), PRIOR[1]) if prior == "pooled" else prior
            found.append((_planner.posterior(earlier.get(key, ()), point, prior=used, rho=rho, factor=width)["mean"], y))
            informed += bool(earlier.get(key))
        if admitted is None or admitted(row):
            if within_run:
                add(key, part, point, y)
            else:
                held.append((key, part, point, y))
    count = len(found)
    table = []
    for position in range(bins):
        low, high = position / bins, (position + 1) / bins
        inside = [(p, y) for p, y in found if low <= p < high or (position == bins - 1 and p == 1.0)]
        if inside:
            table.append({"from": low, "to": high, "rows": len(inside), "predicted": sum(p for p, _y in inside) / len(inside), "observed": sum(y for _p, y in inside) / len(inside)})
    return {
        "rows": count, "with_evidence": informed,
        "brier": None if not count else sum((p - y) ** 2 for p, y in found) / count,
        "log_loss": None if not count else -sum(math.log(max(1e-12, p if y else 1.0 - p)) for p, y in found) / count,
        "auc": auc(found),
        "reliability": table,
    }


def auc(found: Sequence[tuple[float, int]]) -> float | None:
    """The share of the pairs (a row that came out true, one that did not) in which the first was given the higher estimate; a tie counts half."""
    true = sum(y for _p, y in found)
    false = len(found) - true
    if not true or not false:
        return None
    ordered = sorted(found, key=lambda item: item[0])
    ranks, position = 0.0, 0
    while position < len(ordered):
        end = position
        while end < len(ordered) and ordered[end][0] == ordered[position][0]:
            end += 1
        mean_rank = (position + 1 + end) / 2.0  # the mean of the ranks position + 1 .. end
        ranks += mean_rank * sum(y for _p, y in ordered[position:end])
        position = end
    return (ranks - true * (true + 1) / 2.0) / (true * false)


# ------------------------------------------------------------------------------------------------ the ledger of a submission
def options_of(campaign: Any) -> dict[str, Any]:
    """The values of the options ``evidence.*`` in ``campaign`` (none: the defaults, Friday 1.0)."""
    if campaign is None:
        return dict(DEFAULTS)
    return {name: methods.value(campaign, f"evidence.{name}") for name in DEFAULTS}


class Runs(tuple):  # noqa: SLOT001 - a tuple of runs that says how they are read
    """The runs a submission's evidence is read from, with the campaign's rules of reading them (``options``: the values
    of ``evidence.*``), who reads (``reader``) and what the program is composed for (``purpose``: ``practice`` or a
    formal run). A plain sequence of runs is read by the rules of Friday 1.0."""

    options: dict[str, Any]
    reader: str
    purpose: str | None
    beside: tuple[str, ...]  # classes of run counted beside what the reader may know (:func:`admissible`); only :func:`hand` names any

    def __new__(cls, runs: Iterable[forms.FormalRun], *, options: Mapping[str, Any] | None = None, reader: str = "actor", purpose: str | None = None,
                beside: Sequence[str] = ()) -> Runs:
        made = super().__new__(cls, tuple(runs))
        made.options = {**DEFAULTS, **dict(options or {})}
        made.reader = reader
        made.purpose = purpose
        made.beside = tuple(beside)
        return made


def scheme_of(runs: Any, scheme: int | None = None) -> int:
    """The scheme a claim's identity is read under: ``scheme`` where the caller says one, else what the runs carry
    (:class:`Runs`: the campaign's ``evidence.identity_scheme``), else that of :data:`friday_one.forms.IDENTITY_SCHEME`."""
    return scheme if scheme is not None else _reading(runs)[0]["identity_scheme"]


def _reading(runs: Any) -> tuple[dict[str, Any], str, str | None]:
    return (dict(runs.options), runs.reader, runs.purpose) if isinstance(runs, Runs) else (dict(DEFAULTS), "actor", None)


def attribution_of(runs: Any) -> str:
    """The rule the evidence of ``runs`` is read by (``evidence.attribution``)."""
    return str(_reading(runs)[0]["attribution"])


def conversation_runs(verdict_runs: Sequence[forms.FormalRun], held: Mapping[str, Mapping[str, Any]], campaign: Any, *,
                      formal_run: Callable[[str, Any, Any], forms.FormalRun], purpose: str | None = None, met: Mapping[str, Any] | None = None) -> Sequence[forms.FormalRun]:
    """The runs an Actor's conversation reads its evidence from. With every option at its default: ``verdict_runs`` as
    given (Friday 1.0). Otherwise :class:`Runs`: the verdict runs, and under wider sources every other run the
    conversation holds whose program is known (``held``: its runs by name, each ``{"kind", "directory", "submission",
    "start", "valid"}``): its practice runs and the runs it was handed. Nothing the conversation does not hold is read. ``met``: of its verdict runs, by name,
    whether the registered verdict was met (read under ``evidence.attribution: staged``)."""
    options = options_of(campaign)
    if options == DEFAULTS:
        return verdict_runs
    found = [dataclasses.replace(run, source={**VERDICT_RUN, **_verdict((met or {}).get(run.name))}, start=(held.get(run.name) or {}).get("start")) for run in verdict_runs]
    if options["sources"] != "verdict":
        named = {run.name for run in found}
        for name, kept in held.items():
            kind, submission = kept.get("kind"), kept.get("submission") or kept.get("ran")
            which = "practice" if kind == "practice" else "trial" if kind == "handed" else None
            if name in named or which is None or not submission or not (Path(submission) / "actor_out" / "program.py").is_file():
                continue
            source = {"class": which, "role": "actor" if which == "practice" else "proposer", "handed": True if which == "trial" else None, "valid": kept.get("valid")}
            found.append(dataclasses.replace(formal_run(name, kept["directory"], Path(submission)), source=source, start=kept.get("start")))
    return Runs(found, options=options, reader="actor", purpose=purpose)


def _verdict(met: Any) -> dict[str, bool]:
    """What a run's source holds of its registered verdict: whether it was met, where that is known, and nothing else."""
    return {MET: met} if type(met) is bool else {}


def ledger(runs: Sequence[forms.FormalRun], program: str, model: Mapping[str, Any], *, monitor: tuple[str, Any] | None = None,
           environment: Mapping[str, Any] | None = None, scheme: int | None = None, rows_of: Callable[..., list[dict[str, Any]]] | None = None,
           force: bool = False, declaration: Mapping[str, Any] | str | None = None) -> dict[str, dict[str, Any]]:
    """Every claim of ``model`` with its identity now and the evidence of ``runs``, in the form of
    :func:`friday_one.forms.claim_ledger`, read by the rules ``runs`` carries (:class:`Runs`).

    By the rules of Friday 1.0 (a plain sequence, or every option that decides which rows count at its default) it
    **is** ``forms.claim_ledger``, call for call. Otherwise the same ledger read from the admissible rows
    (:func:`admissible`), each claim with ``rule`` (the values it was read by; ``attribution`` and ``host_change`` only where they are not the default) and ``left_out`` (the rows of its identity that do
    not count, with the reason of each). Under ``staged`` a condition also has ``as_predicted_left_out``: how many units of its identity went as
    predicted while it failed and are not against it, because their run missed (``run_missed``) or has no verdict here (``no_verdict``): its count against is of
    met runs alone, so the weight the planner gives it where it fails is a lower bound. ``force``: read from the rows also by the rules of 1.0 (the result is the
    same: a test compares the two). ``scheme``: :func:`scheme_of`; ``declaration``: under scheme 3 the complete one of ``program``.

    Under ``evidence.host_change: interrupted`` a row of a step the Host's own change of the scene came in (:data:`INTERRUPTED`) is in neither list: it is kept
    under ``interrupted``, a key a claim has only where such a row is. The reader of 1.0 is given verdict runs alone,
    which are made from the registered start and meet no change; every other run is read from its rows.
    """
    options, reader, _purpose = _reading(runs)
    scheme = scheme_of(runs, scheme)
    if not force and all(options[name] == DEFAULTS[name] for name in READING):
        return forms.claim_ledger(runs, program, model, monitor=monitor, environment=environment, scheme=scheme, declaration=declaration)
    told: dict[str, dict[str, Any]] = {}
    for skill_name, skill in forms._skills(model).items():
        for kind, key in (("condition", "conditions"), ("effect", "effects")):
            for item in skill.get(key) or ():
                if isinstance(item, Mapping) and isinstance(item.get("name"), str):
                    record = forms.claim_record(program, model, skill_name, kind, item["name"], monitor=monitor, environment=environment, scheme=scheme,
                                                declaration=declaration) or {}
                    told[f"{skill_name}/{kind}/{item['name']}"] = {**record, "support": [], "counterexamples": [], "not_credited": []}
    rule = {name: options[name] for name in (*READING, "host_change") if name not in ("attribution", "host_change") or options[name] != DEFAULTS[name]}
    extended = any(options[name] != DEFAULTS[name] for name in READING)
    if extended:
        for entry in told.values():
            entry.update(rule=dict(rule), left_out=[])
    # A skill taken from the library: a row counts for its claim in the version of the entry it was executed in, and in no other.
    mine = _identities(program, model, monitor, environment, scheme, declaration)
    versions = {skill_name: (mine.entry(skill_name) or {}).get("version") for skill_name in forms._skills(model)}
    # Every run's rows together, in the order of the runs: what counts once a situation is counted once over all of them.
    found = [row for run in runs for row in (rows_of or run_rows)(run, scheme=scheme, **_rows_by(options))]
    aside = [row for row in found if row.get("attribution") == STAGED and row["why"] in LEFT_OF_A_CONDITION]
    found = [row for row in found if row.get("attribution") != STAGED or row["why"] not in LEFT_OF_A_CONDITION]
    asked = {"sources": options["sources"], "reader": reader, "unguarded": options["unguarded_support"], "beside": getattr(runs, "beside", ())}
    counted = admissible(found, unit=options["count_unit"], **asked)
    kept: dict[str, dict[str, dict[str, Any]]] = {}
    for row in counted["rows"]:
        name = label(row)
        if row["kind"] == STEP or name not in told or row["outcome"] == UNDETERMINED:
            continue
        part = "support" if row["outcome"] == SUPPORTED else "counterexamples" if row["outcome"] == CONTRADICTED else INTERRUPTED if row["outcome"] == INTERRUPTED else None
        if part is None:
            continue
        same = row["identity"] is not None and row["identity"] == told[name].get("identity")
        version = versions.get(row["skill"])
        other_version = version is not None and (row.get("entry") or {}).get("version") != version
        if same and not other_version:
            told[name].setdefault(part, []).append(row["id"])  # ``interrupted`` is in a claim's entry only where a step of it was
            continue
        of_run = kept.setdefault(row["run"], {})
        if name not in of_run:
            of_run[name] = {"run": row["run"], "identity": row["identity"], "identity_basis": row["identity_basis"], "support": [], "counterexamples": []}
            if scheme != 1:
                parts = {key: row.get(key) for key in ("behaviour", "proposal")}
                of_run[name].update(parts, differs=[*(key for key, value in parts.items() if value is None or value != told[name].get(key)), *(["version"] if other_version else [])])
        of_run[name].setdefault(part, []).append(row["id"])
    for of_run in kept.values():
        for name, entry in of_run.items():
            told[name]["not_credited"].append(entry)
    if extended:
        claims = {(row["id"], row["kind"], row["name"]): (label(row), row.get("identity")) for row in found}
        for item in counted["left_out"]:
            name, identity = claims.get((item["id"], item["kind"], item["name"]), (None, None))
            if name in told and identity is not None and identity == told[name].get("identity"):
                told[name]["left_out"].append({"id": item["id"], "why": item["why"]})
    if options["attribution"] == STAGED:
        for name, entry in told.items():
            if name.split("/")[1] == "condition":
                entry["as_predicted_left_out"] = dict.fromkeys(LEFT_OF_A_CONDITION, 0)
        once: set[tuple[Any, ...]] = set()
        for row in admissible(aside, **asked)["rows"]:
            name, unit = label(row), row["attempt"]["at"] if options["count_unit"] == ONCE else row["situation"] if options["count_unit"] == "situation" else row["id"]
            if name in told and row["identity"] is not None and row["identity"] == told[name].get("identity") and (name, row["why"], unit) not in once:
                once.add((name, row["why"], unit))
                told[name]["as_predicted_left_out"][row["why"]] += 1
    return told


def planner_evidence(runs: Sequence[forms.FormalRun], program: str, model: Mapping[str, Any], *, monitor: tuple[str, Any] | None = None,
                     environment: Mapping[str, Any] | None = None, scheme: int | None = None,
                     rows_of: Callable[..., list[dict[str, Any]]] | None = None, declaration: Mapping[str, Any] | str | None = None) -> dict[str, Any] | None:
    """The evidence a declaration hands its planner under ``evidence.planner_score: steps``; None under ``claims`` (and
    for a plain sequence of runs): the declaration of Friday 1.0, which has no such entry.

    ``{"form": 1, "prior": [mean, weight], "rho", "width", "z", "epsilon", "rows": {skill: [[numbers, labels, 1 or 0],
    ...]}}``: for each skill of ``model`` the admissible step rows (:func:`admissible`, for the reader of ``runs``) of
    the identity the step has in ``program`` now, the most recent ``EVIDENCE_ROWS`` in the order of the runs. ``prior``:
    ``[0.5, 2]``, or under ``evidence.prior: pooled`` the share of all admissible step rows of these runs that went as
    predicted, whatever their identity. Under ``evidence.attribution: staged`` the rows are those of the attempts that went as predicted
    or failed, by the reading of :mod:`friday_one.attempt_reading`. ``z``: 0, or under ``evidence.risk: by_purpose`` +1 for a practice run and -1
    for any other. Nothing in it comes from a run the reader may not know of.
    """
    options, reader, purpose = _reading(runs)
    if options["planner_score"] != "steps":
        return None
    scheme = scheme_of(runs, scheme)
    found = [row for run in runs for row in (rows_of or run_rows)(run, scheme=scheme, **_rows_by(options)) if row["kind"] == STEP]
    steps = admissible(found, sources=options["sources"], reader=reader, unit=options["count_unit"], unguarded=options["unguarded_support"],
                       beside=getattr(runs, "beside", ()))["rows"]
    told: dict[str, list[list[Any]]] = {}
    for name in forms._skills(model):
        record = forms.step_record(program, model, name, monitor=monitor, environment=environment, scheme=scheme, declaration=declaration) or {}
        mine = [row for row in steps if row["skill"] == name and row["identity"] is not None and row["identity"] == record.get("identity")
                and row["outcome"] in (SUPPORTED, CONTRADICTED)]
        if mine:
            told[name] = [[row["context"]["numbers"], row["context"]["labels"], 1 if row["outcome"] == SUPPORTED else 0] for row in mine[-_planner.EVIDENCE_ROWS:]]
    prior = list(pooled(steps)) if options["prior"] == "pooled" else list(PRIOR)
    z = 0.0 if options["risk"] != "by_purpose" or purpose is None else 1.0 if purpose == "practice" else -1.0
    return {"form": _planner.EVIDENCE_FORM, "prior": prior, "rho": float(options["scope_rho"]), "width": float(options["scope_width"]), "z": z,
            "epsilon": _planner.EPSILON, "rows": told}


# ------------------------------------------------------------------------------------------------ handed at the start of a run
# Under ``evidence.handed_at: run`` the Host hands the planner of a formal run, beside the frozen program, what the runs
# on record say of that program's claims and steps: H(n) = f(the runs on record before run n, the program of run n).
# The bundle is not written and its hash is what it was; the part is named by its SHA-256 in the step's ``run_named``
# event, in the run's host summary and in the planner's ``start`` row, and :func:`handed_part` gives it again from the
# logs and the records they name.
HANDED_AT = ("submission", "run")
HANDING = {"handed_at": "submission", "accumulate": "none"}  # the two options of the handing and their defaults (Friday 1.0); no part of how a submission reads
# The classes a campaign may name beside those the Actor knows. The final verification is in none: its runs from the
# fresh starts are what a campaign holds out, and its figure is that of independent repetitions of one fixed program.
# ``trials``: every valid trial, whatever its outcome. Those the Actor knows, which count under every value, are the failing
# ones (a challenge revision is given the trials that show a sign and no other): a count of them is chosen by its outcome.
# ``gates``: of the Curator's runs those from the working starts of a gate, and no other (:func:`admissible`).
ACCUMULATE = {"none": (), "gates": GATE_RUNS, "given": ("evaluation",), "trials": ("trial",)}
GIVEN_STAGE = re.compile(r"given(-.*)?")  # the stage of a run of an evaluation of given programs (:mod:`friday_one.stage_given`)


def held_out_seeds(campaign: Any) -> frozenset[int]:
    """The starts a campaign holds out for its final figure (``seeds.final_fresh`` of its registration). A run from one
    of them is read by nothing that composes a part, whatever its class and whatever ``evidence.accumulate`` says: what
    a planner is handed never rests on a held-out start. (A run *from* such a start is handed a part like any other
    formal run: what the runs before it showed.)"""
    raw = getattr(campaign, "raw", None)
    seeds = raw.get("seeds") if isinstance(raw, Mapping) else None
    if not isinstance(seeds, Mapping):
        seeds = getattr(campaign, "seeds", None)
    fresh = seeds.get("final_fresh") if isinstance(seeds, Mapping) else None
    return frozenset(seed for seed in (fresh if isinstance(fresh, list | tuple) else ()) if type(seed) is int)


GATE_KINDS = ("gate", "adoption")  # the experiments whose working starts are those of a gate; a sweep, a regression and a reliance run name the start they ran from there too
GATES_READ = "gates_read"  # the event of a step whose part was composed under ``evidence.accumulate: gates``: the last experiment then registered


@dataclasses.dataclass(frozen=True)
class GateStarts:
    """The starts of a library's gates as the store names them (:func:`friday_one.curation.adapter.start_key`), up to the experiment ``last``."""

    working: frozenset[str] = frozenset()
    held_back: frozenset[str] = frozenset()
    last: str | None = None


def gate_starts(campaign: Any, *, last: str | None = "all") -> GateStarts:
    """The working and the held-back starts of the campaign's gates, from the experiments of its library, each of which
    names its starts when it is registered, before a copy runs, and never again. ``last``: the id of the last
    experiment to read (as an event :data:`GATES_READ` keeps it; None: there was none), by default all there are. A start is held
    back when any experiment holds it back: the gate of another entry may hold back what this one works on."""
    folder = Path(campaign.dir) / "store" / "experiments"
    told: list[tuple[int, dict[str, Any]]] = []
    for path in folder.glob("X*.json") if last is not None and folder.is_dir() else ():
        record = json.loads(path.read_text(encoding="utf-8"))
        told.append((int(record["id"][1:]), record))
    told = sorted((one for one in told if last == "all" or one[0] <= int(last[1:])), key=lambda one: one[0])
    named = {name: [(one["kind"], str(key)) for _n, one in told for key in (one.get("starts") or {}).get(name) or ()] for name in ("working", "confirmation")}
    return GateStarts(working=frozenset(key for kind, key in named["working"] if kind in GATE_KINDS), held_back=frozenset(key for _kind, key in named["confirmation"]),
                      last=told[-1][1]["id"] if told else None)


def gate_set_of(start: Any, starts: GateStarts) -> str:
    """What a gate made of the start of one of its runs: ``held_back`` where any gate holds it back, ``working`` where one works on
    it and none holds it back, else ``no_working_start`` (an original run before its gate chose its starts, an eligible start
    beyond the working ones, the start of a sweep). ``start``: as the log keeps it, ``{"task", "seed", "scene"}``."""
    from friday_one.curation.adapter import start_key

    told = start if isinstance(start, Mapping) else {}
    key = start_key(SimpleNamespace(task=told.get("task"), seed=told.get("seed"), scene=told.get("scene")))
    return HELD_BACK if key in starts.held_back else WORKING if key in starts.working else NO_WORKING_START


def handed_runs(events: Sequence[Mapping[str, Any]], sid: str | None, *, formal_run: Callable[[str, Any, Any], forms.FormalRun],
                before: int | None = None, held_out: Iterable[int] = (), gates: GateStarts | None = None) -> list[forms.FormalRun]:
    """The formal runs a task's log has on record before the step ``sid`` first started (None: all of them), in the
    order they were done, each with its class (:func:`source_of`; a run of an evaluation of given programs is of the
    class ``evaluation``) and its start. A trial counts as handed to the Actor only where an event of the log says of
    that run that it goes to the Actor (``evidence.accumulate: trials`` counts it whether it went there or not). A run whose program is not to be read (no session named, files gone) is left out.

    ``before``: a position of the campaign (the ``campaign_seq`` of a ``run_named`` event: where the campaign's log
    stood when a run was named). A run named at or after it is left out, and so is what the log says from there on of
    a trial that goes to the Actor. The log of a task goes on being written after the tasks that follow it have run
    (its final verification is); the Host takes one step at a time, so a run named before another is done or given up
    before the other is named, and with ``before`` the runs read are those that were on record at that position.

    ``held_out``: seeds (:func:`held_out_seeds`); a run that started from one is left out, whatever its class.
    ``gates``: the starts of the library's gates (:func:`gate_starts`); the source of a run of :data:`GATE_RUNS` then says
    which its start is (``gate_set``), and without them it does not, so that :func:`admissible` hands it to nobody."""
    held_out = frozenset(held_out)
    first = next((index for index, event in enumerate(events) if event.get("kind") == "step_started" and event.get("step") == sid), len(events))
    named: dict[str, Any] = {}
    went: set[str] = set()
    last = None
    for event in events[:first]:
        if event.get("kind") == "run_named":
            named[str(event.get("step") or "")] = last = event.get("campaign_seq")
        elif event.get("goes_to_the_actor") is True and isinstance(event.get("run"), str) and not (before is not None and type(last) is int and last >= before):
            went.add(event["run"])
    found: list[forms.FormalRun] = []
    for event in events[:first]:
        step = str(event.get("step") or "")
        outputs = event.get("outputs")
        if event.get("kind") != "step_done" or not step.startswith("run:") or not isinstance(outputs, Mapping) or not outputs.get("formal"):
            continue
        if before is not None and type(named.get(step)) is int and named[step] >= before:
            continue
        run, bundle = outputs.get("run"), outputs.get("bundle")
        if not isinstance(run, Mapping) or not isinstance(bundle, Mapping) or not run.get("directory") or not bundle.get("session_dir"):
            continue
        source = source_of(step, outputs, handed=True if run.get("name") in went else None)
        parts = step.split(":")
        if source is None and len(parts) > 2 and parts[1] == "host" and GIVEN_STAGE.fullmatch(parts[2]):
            source = {"class": "evaluation", "role": "host", "handed": None, "valid": outputs.get("valid") if type(outputs.get("valid")) is bool else None}
        if source is None:
            continue
        start = outputs.get("start")
        if held_out and isinstance(start, Mapping) and type(start.get("seed")) is int and start["seed"] in held_out:
            continue
        try:
            made = with_instances(formal_run(str(run.get("name")), run["directory"], bundle["session_dir"]), bundle["session_dir"])
        except (OSError, ValueError):
            continue
        of_a_gate = {GATE_SET: gate_set_of(start, gates)} if gates is not None and source["class"] in GATE_RUNS else {}
        found.append(dataclasses.replace(made, source={**source, **of_a_gate, **_verdict(outputs.get("met"))}, start=outputs.get("start")))
    return found


MONITOR_OUTPUTS = ("goal", "progress", "requests")  # what a monitor answers with at a check: a number of it shows in a record only through these
UNDECIDED = ("unknown", "None")


def monitor_ledger(runs: Sequence[forms.FormalRun]) -> list[dict[str, Any]]:
    """What the runs on record show of each monitor that ran beside them, by the monitor's identity
    (:func:`friday_one.forms.monitor_identity`), in the order first seen. Extracted from the declarations and the
    records alone: nobody is asked anything and nothing is handed over.

    **What each number was read from.** ``sources``: for each number and each choice of the declaration that needs a
    source, what the Host recorded when it completed the declaration at the submission (``parameter_sources``):
    ``shown`` with the run or frame the Actor cited for it among the runs it held (``run``: that run), or stated and
    not shown. ``shown``, ``stated_not_shown`` count them; ``read_from``: the runs cited. ``sources_recorded`` false:
    the declaration is not one the Host completed, and nothing is known of its sources.

    **Whether a run ever crossed one.** A monitor answers a check with a status of the goal, a status of the progress
    and a request, never with the number it compared: so what a record holds of a threshold is which answers it has
    given. ``runs``: the runs it ran beside, each with the facts of its checks (:data:`GUARD_FACTS`), the answers it
    gave (``goal``, ``progress``, ``requests``: how many checks gave each) and the deviations it reported, in its own
    words (the first :data:`LISTED`). ``seen``: the same answers over all the runs. ``both_sides``: for each of the
    three, whether two decided answers were ever given, in one run or in two: where it is false, no number that
    decides that answer has ever separated one recorded moment from another. ``acted_in``: the runs in which it asked
    for anything but to continue or reported a deviation; ``never_acted`` when there is none.

    Not in a record, and so not here: which of several numbers made a monitor answer as it did, and how near a run
    came to a threshold it did not cross. Both can be had by running the monitor again on a recorded run with the
    number moved (:func:`friday_one.monitor_dry.dry_run` runs a monitor on a record), which nothing does today."""
    found: dict[str, dict[str, Any]] = {}
    for run in runs:
        if run.monitor is None:
            continue
        identity = forms.monitor_identity(run.monitor)
        told = found.get(identity)
        if told is None:
            spec = run.monitor[1]
            if isinstance(spec, str | bytes):
                try:
                    spec = json.loads(spec)
                except ValueError:
                    spec = None
            spec = spec if isinstance(spec, Mapping) else {}
            recorded = spec.get("parameter_sources")
            sources: dict[str, dict[str, Any]] = {}
            for path, source in (recorded.items() if isinstance(recorded, Mapping) else ()):
                ref = str(source.get("ref") if isinstance(source, Mapping) else source)
                shown = ref.startswith(f"{forms.SHOWN}: ")
                sources[str(path)] = {"ref": ref, "shown": shown, "run": forms.cited_run(ref[len(forms.SHOWN) + 2:])[0] if shown else None}
            told = found[identity] = {
                "monitor": identity, "name": spec.get("name"), "sources_recorded": isinstance(recorded, Mapping), "sources": sources,
                "shown": sum(1 for source in sources.values() if source["shown"]), "stated_not_shown": sum(1 for source in sources.values() if not source["shown"]),
                "read_from": sorted({source["run"] for source in sources.values() if source["run"]}),
                "runs": [], "seen": {name: {} for name in MONITOR_OUTPUTS}, "both_sides": {name: False for name in MONITOR_OUTPUTS}, "acted_in": [], "never_acted": True}
        checks = _monitor_rows(run.record)
        health = monitor_dry.health(checks)
        said: list[str] = []
        for row in checks:
            for event in row.get("deviation_events") or ():
                text = event if isinstance(event, str) else json.dumps(event, sort_keys=True, default=str)
                if text not in said and len(said) < LISTED:
                    said.append(text)
        told["runs"].append({"run": run.name, "class": (run.source or VERDICT_RUN).get("class"), **{name: health[name] for name in GUARD_FACTS},
                             **{name: dict(health[name]) for name in MONITOR_OUTPUTS}, "deviations": said})
        for name in MONITOR_OUTPUTS:
            for answer, count in health[name].items():
                told["seen"][name][answer] = told["seen"][name].get(answer, 0) + count
            told["both_sides"][name] = len([answer for answer in told["seen"][name] if answer not in UNDECIDED]) > 1
        if health["acted"]:
            told["acted_in"].append(run.name)
            told["never_acted"] = False
    return list(found.values())


def with_instances(run: forms.FormalRun, session: Any) -> forms.FormalRun:
    """``run`` with the instances of schemas its declaration takes from the library written in, as the session's
    assembled declaration holds them (:func:`friday_one.forms.with_shared`): a reference names no claim, so without this
    a step of an instance is a row of nothing. A skill the task took as it is (no schema) stays a reference: its claims
    are those of the package, with the lists the release wrote. The run itself when its declaration takes no instance."""
    from friday_agent import development
    from friday_agent import skill_model as skill_models

    try:
        expanded = (Path(session) / development.ASSEMBLED_DIR / skill_models.MODEL_FILE).read_text(encoding="utf-8")
    except OSError:
        return run
    model = forms.with_shared(run.model, expanded, instances_only=True)
    return run if model is run.model else dataclasses.replace(run, model=model)


def handed_part(runs: Sequence[forms.FormalRun], program: str, model: Mapping[str, Any], *, options: Mapping[str, Any] | None = None, accumulate: str = "none",
                monitor: tuple[str, Any] | None = None, environment: Mapping[str, Any] | None = None, scheme: int | None = None,
                rows_of: Callable[..., list[dict[str, Any]]] | None = None, declaration: Mapping[str, Any] | str | None = None) -> dict[str, Any]:
    """What the planner of a formal run of ``program`` is handed at its start from ``runs`` (those on record before it).

    ``{"form": 1, "claims": {skill: {"conditions" | "effects": {name: [for, against]}}}}`` and, under
    ``evidence.planner_score: steps``, ``"evidence"`` in the form of :func:`planner_evidence`. A claim's two numbers
    are the rows of the identity it has in ``program`` now that count (:func:`admissible`) for the reader ``actor``
    under the campaign's ``evidence.*`` (``options``), and beside them the valid rows of the classes ``accumulate``
    names (:data:`ACCUMULATE`): by default nothing the Actor has not been told or may not know, and under ``gates`` no
    run but those from a gate's working starts. Every claim of
    ``model`` is named, with ``[0, 0]`` where no row of its identity counts: what the submission wrote into the
    declaration is not read by a planner that was handed this. ``scheme``, ``declaration``: as :func:`ledger` reads them.
    """
    if accumulate not in ACCUMULATE:
        raise ValueError(f"evidence.accumulate is one of {tuple(ACCUMULATE)}")
    reading = Runs(runs, options=options, reader="actor", purpose="formal", beside=ACCUMULATE[accumulate])
    found = ledger(reading, program, model, monitor=monitor, environment=environment, scheme=scheme, rows_of=rows_of, force=True, declaration=declaration)
    claims: dict[str, dict[str, dict[str, list[int]]]] = {}
    for name in sorted(found):
        skill, kind, claim = name.split("/", 2)
        claims.setdefault(skill, {}).setdefault("conditions" if kind == "condition" else "effects", {})[claim] = [len(found[name]["support"]), len(found[name]["counterexamples"])]
    part: dict[str, Any] = {"form": _planner.HANDED_FORM, "claims": claims}
    scoped = planner_evidence(reading, program, model, monitor=monitor, environment=environment, scheme=scheme, rows_of=rows_of, declaration=declaration)
    if scoped is not None:
        part["evidence"] = scoped
    return json.loads(json.dumps(part, sort_keys=True))


_ROWS: dict[tuple[Any, ...], list[dict[str, Any]]] = {}  # the rows of a run on record, kept for the life of the Host: a record is read once
_ROWS_KEPT = 4096


def _kept_rows(run: forms.FormalRun, *, scheme: int = forms.IDENTITY_SCHEME, **more: Any) -> list[dict[str, Any]]:
    """:func:`run_rows`, read once a run: a run on record, its program and what the log says of it do not change, and
    what the log comes to say otherwise (a trial that went to the Actor since) is part of the key."""
    key = (run.name, str(run.record), _digest(run.program), _digest(run.model), _digest([run.monitor, run.environment, run.source, run.start]), scheme,
           _digest(run.declaration) if scheme == 3 else None, *sorted(more.items()))
    if key not in _ROWS:
        if len(_ROWS) >= _ROWS_KEPT:
            _ROWS.pop(next(iter(_ROWS)))
        _ROWS[key] = run_rows(run, scheme=scheme, **more)
    return _ROWS[key]


def _events(path: Path) -> list[dict[str, Any]]:
    """The events of the log of a task before, read by the Host's own reader of a log (``events.EventLog``) and by no
    rule of this module's own. A line ends at a newline alone: the log holds its texts as they are, and an event
    whose text holds U+0085, U+2028 or U+2029 is one event. A last line a kill tore is left out. A line before it
    that is no event is the log's corruption and is told (``events.EventLogCorrupt``), never passed over: the run
    it recorded would be missing from every part composed after, and the part would be reproducible and wrong."""
    return EventLog(path).read()


def _gates_of(tc: Any, sid: str, events: Sequence[Mapping[str, Any]]) -> GateStarts:
    """The starts of the gates as they were registered when the part of the step ``sid`` was first composed: up to the
    experiment the step's event names, and where it has none all there are, which the event then names. Nothing is
    written into the log of a step that has named its run: composing its part again only reads."""
    said = next((event for event in events if event.get("kind") == GATES_READ and event.get("step") == sid), None)
    if said is not None:
        return gate_starts(tc.campaign, last=said.get("last"))
    found = gate_starts(tc.campaign)
    if not any(event.get("kind") == "run_named" and event.get("step") == sid for event in events):
        tc.log.append(GATES_READ, step=sid, last=found.last)
    return found


def hand(tc: Any, sid: str, inputs: Mapping[str, Any], run_root: Any, *, formal_run: Callable[[str, Any, Any], forms.FormalRun] | None = None) -> str | None:
    """Under ``evidence.handed_at: run``: compose what the planner of the formal run of the step ``sid`` is handed
    (:func:`handed_part`), write it as ``<run root>/host_only/handed/<sha256>.json`` and give its SHA-256. None under
    ``submission`` (Friday 1.0: nothing is composed, written or read), and where there is nothing to hand it to (no
    run root, no session named, no program with a declaration in it): the step then names no part.

    The runs read are those of the logs alone: of this task those done before ``sid`` first started, and of the tasks
    before, in the campaign's order, those named before this step named its first run (:func:`handed_runs`; the
    position is the ``campaign_seq`` of that ``run_named`` event, and before it is written where the campaign's log
    stands now, which is what it will say). Nothing of a task after this one is read, and no run from a start the
    campaign holds out (:func:`held_out_seeds`). Under ``evidence.accumulate: gates`` a run of the Curator is read only
    where it is from a working start of a gate and from none a gate holds back, by the gates registered when the part is first
    composed: the step's event :data:`GATES_READ` names the last of them. A step started again after a
    kill or a failure therefore composes the same bytes, whatever any log has gained since; the file is written whole
    under another name and renamed, so that a kill at any point leaves either nothing or the part."""
    campaign = tc.campaign
    if run_root is None or methods.value(campaign, "evidence.handed_at") != "run":
        return None
    bundle = inputs.get("bundle")
    session = bundle.get("session_dir") if isinstance(bundle, Mapping) else None
    if not session:
        return None
    if formal_run is None:
        from friday_one.submissions import formal_run
    from friday_one.task import task_dir

    try:
        mine = with_instances(formal_run("", "", session), session)
        model = json.loads(mine.model)
    except (OSError, ValueError):
        return None
    events = tc.log.read()
    position = next((event.get("campaign_seq") for event in events if event.get("kind") == "run_named" and event.get("step") == sid), None)
    if type(position) is not int:
        campaign_log = getattr(tc, "campaign_log", None)
        position = None if campaign_log is None else campaign_log.state().last_seq
    runs: list[forms.FormalRun] = []
    held_out = held_out_seeds(campaign)
    accumulate = methods.value(campaign, "evidence.accumulate")
    gates = _gates_of(tc, sid, events) if accumulate == "gates" else None
    for index in range(1, int(tc.index)):
        earlier = task_dir(campaign, index) / "events.jsonl"
        if earlier.is_file():
            runs.extend(handed_runs(_events(earlier), None, formal_run=formal_run, before=position if type(position) is int else None, held_out=held_out, gates=gates))
    runs.extend(handed_runs(events, sid, formal_run=formal_run, held_out=held_out, gates=gates))
    # The identity of the program is read as that of every run on record is: with the framework its session was handed
    # over under. Two runs of one session therefore always agree, whichever tree composes the part.
    part = handed_part(runs, mine.program, model, options=options_of(campaign), accumulate=accumulate,
                       monitor=mine.monitor, environment=mine.environment, rows_of=_kept_rows, declaration=mine.declaration)
    sha = _planner.handed_digest(part)
    place = Path(run_root) / "host_only" / "handed"
    place.mkdir(parents=True, exist_ok=True)
    final = place / f"{sha}.json"
    if not final.is_file():
        scratch = place / f".{sha}.{sid.replace(':', '-')}.part"
        scratch.write_text(json.dumps(part, sort_keys=True, separators=(",", ":")), encoding="utf-8")
        scratch.replace(final)
    return sha


def relinked(model: Any, authored: str, linked: str, *, monitor: tuple[str, Any] | None = None, then: Mapping[str, Any] | None = None,
             environment: Mapping[str, Any] | None = None, scheme: int = forms.IDENTITY_SCHEME,
             declarations: tuple[Mapping[str, Any] | str | None, Mapping[str, Any] | str | None] = (None, None)) -> dict[str, int]:
    """What the evidence a declaration hands its planner (:func:`planner_evidence`) keeps when its program is linked anew.

    The rows of a skill were observed of the step as the program was authored (``authored``, handed over under the
    environment ``then``). Where the step is another step in ``linked`` (under ``environment``: code it reaches changed
    in the library, or the framework did), they are not rows of what runs now: by the rule a claim's runs are credited
    by (:func:`friday_one.forms.step_record`, equal identities), they are removed from ``model`` in place. Returns
    ``{skill: rows removed}``. A model without the entry (Friday 1.0, and every campaign under ``evidence.planner_score:
    claims``) is left as it is. The session the program was relinked from keeps its declaration, so nothing is lost; a
    later relink of the *relinked* session that returns to the earlier code does not get the rows back (it has less
    evidence, never evidence of another step). ``declarations``: under scheme 3 the complete ones of ``authored`` and of ``linked``.
    """
    entry = model.get("evidence") if isinstance(model, Mapping) else None
    rows = entry.get("rows") if isinstance(entry, Mapping) else None
    if not isinstance(rows, dict):
        return {}
    removed: dict[str, int] = {}
    for name in list(rows):
        was = forms.step_record(authored, model, name, monitor=monitor, environment=then, scheme=scheme, declaration=declarations[0]) or {}
        now = forms.step_record(linked, model, name, monitor=monitor, environment=environment, scheme=scheme, declaration=declarations[1]) or {}
        if was.get("identity") is None or was.get("identity") != now.get("identity"):
            listed = rows.pop(name)
            removed[name] = len(listed) if isinstance(listed, list | tuple) else 0
    return removed


# ------------------------------------------------------------------------------------------------ quality (host-only)
QUALITY_KEPT = ("principle", "effect", "thing", "steps", "answer", "robust", "occurrence", "occurrences", "read_at_the_end")


def with_quality(rows: Iterable[Mapping[str, Any]], attribution: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The rows of one run with what an evaluation of it attributed to their steps (``quality``).

    **Host-only**, for the Host's report and for an analysis outside an experiment. A row's ``quality`` reaches a role or
    a planner only from a run whose verdict that role was told, and only what the verdict told it, which names no step:
    so nothing of it reaches either. :func:`admissible` gives it back to the Host and to ``offline`` alone, no function
    that prepares what a role or a planner reads takes it, and a row's ``outcome`` is never changed by it.

    ``attribution``: the rows of :func:`friday_one.quality_attribution.attribute` for the run (one for each occurrence
    of a finding that decides an answer which is not ``met``; the caller makes them, this module does not import that
    one). A finding belongs to the step whose control steps (``control_steps``) share one with the finding's: its
    ``steps`` where it arose in an interval of the execution, and where it was read at the end of the record its
    ``window`` (or its release's), when it has one: the last control step says where the record ends, not what made it
    so. ``quality``: ``{"findings": [...], "unplaced": n}``: for each finding that meets the step what
    :data:`QUALITY_KEPT` names, ``by`` (``steps`` or ``window``), ``within`` (whether it lies inside the step) and
    ``steps_met`` (how many steps of the run it meets); ``unplaced``: the findings of the run that meet no step or
    were read at the end without a window. None for a step whose control steps are not known.
    """
    rows = [dict(row) for row in rows]
    spans = {row["step"]: row["control_steps"] for row in rows if row.get("control_steps") is not None}
    placed: dict[Any, list[dict[str, Any]]] = {}
    unplaced = 0
    for item in attribution:
        if not isinstance(item, Mapping):
            continue
        release = item.get("release") if isinstance(item.get("release"), Mapping) else {}
        window = item.get("window") or release.get("window")
        interval, by = (window, "window") if item.get("read_at_the_end") else (item.get("steps"), "steps")
        if not (isinstance(interval, list | tuple) and len(interval) == 2 and all(type(value) is int for value in interval)):
            unplaced += 1
            continue
        met = [step for step, (first, last) in spans.items() if first <= interval[1] and last >= interval[0]]
        if not met:
            unplaced += 1
        for step in met:
            first, last = spans[step]
            placed.setdefault(step, []).append({**{name: item.get(name) for name in QUALITY_KEPT}, "by": by, "within": first <= interval[0] and interval[1] <= last,
                                                "steps_met": len(met)})
    for row in rows:
        row["quality"] = None if row.get("control_steps") is None else {"findings": placed.get(row["step"], []), "unplaced": unplaced}
    return rows


def quality_rows(rows: Iterable[Mapping[str, Any]], *, principle: int | None = None) -> list[dict[str, Any]]:
    """**Host-only.** The quality claim of each executed step among rows :func:`with_quality` filled: one row a step whose
    control steps are known, of kind ``quality`` and name ``no_finding``, ``supported`` when the evaluation attributed no
    finding to the step and ``contradicted`` when it attributed one (of ``principle``, when one is named). Its identity,
    binding, situation and source are the step's, so :func:`calibration`, :func:`estimate` and :func:`scopes` read it as
    they read any claim: whether the skill, the binding or the situation says beforehand that a step will be found at
    fault. Its outcome is the evaluation's: :func:`admissible` leaves it out for every reader but the Host and an
    analysis outside an experiment, and nothing that prepares what a role or a planner reads is given it."""
    told = []
    for row in rows:
        if row.get("kind") != STEP or not isinstance(row.get("quality"), Mapping):
            continue
        findings = [item for item in row["quality"].get("findings") or () if principle is None or item.get("principle") == principle]
        told.append({**row, "kind": QUALITY, "name": NO_FINDING, "outcome": CONTRADICTED if findings else SUPPORTED, "why": None})
    return told


# ------------------------------------------------------------------------------------------------ the quality outcome of a step, as told
# A step has two outcomes. The first is the claim's: did it go as predicted, which the planner observes in every run.
# The second is of quality: was a finding of the evaluation told of it. A role knows the second only from a verdict it
# was told, in the words that verdict used, and a verdict of Friday 1.0 names no step. Nothing below is given to a
# role, a planner or a tool by this module: it is the form the estimate takes when a campaign decides to use it.
TOLD_LEVELS = ("words", "consequence", "thing", "step")  # what a verdict tells of a finding: nothing but the word (Friday 1.0); its kind; the thing; the planner step
TOLD_FIELDS = ("told", "told_to", "quality_outcome", "quality_why", "quality_among", "quality_shared")
QUALITY_PRINCIPLE = "principle_2"  # how the things were handled; principle 1 is the goal, which is completion and not quality


def with_told(rows: Iterable[Mapping[str, Any]], told: Mapping[str, Any] | None, *, to: str = "actor", principle: str = QUALITY_PRINCIPLE) -> list[dict[str, Any]]:
    """The rows of one run with the second outcome of each step: whether a finding of quality was told of it to ``to``.

    ``told``: what the verdict of this run told that reader, in its own words, or None when it was told none (a practice
    run is not assessed; a run whose verdict went to another role). By level (:data:`TOLD_LEVELS`):

    * ``{"level": "words", "principles": {"principle_1": word, "principle_2": word}}``: the words of Friday 1.0;
    * ``"consequence"``: also ``"findings": [{"principle", "consequence"}, ...]``, the kind of each;
    * ``"thing"``: each finding also holds ``"thing"``, in the name the role itself gives it in a role of a binding;
    * ``"step"``: each finding also holds ``"step"``, the index of its planner step (None: it was not placed).

    Each step row gains ``quality_outcome`` with ``quality_why``, ``quality_among`` and ``quality_shared``, ``told``
    (what was given) and ``told_to``; the rows of claims are returned as they are. The steps that can carry a finding
    are those that moved something (``control_steps``). The word ``met`` says that none of them did: each is
    ``supported``. The word ``violated`` tells of findings, and each finding can be of some steps: the step it names
    (``step``), else the steps a role of whose binding is its thing (``thing``), else every step that moved something;
    a word with no finding listed is one finding that can be of every step. A step that is the only one a finding can
    be of is ``contradicted``; a step no finding can be of is ``supported``; any other is ``undetermined``
    (``shared``; ``quality_shared``: the steps of the smallest such finding, ``quality_among``: how many), and
    :func:`quality_records` divides the finding among them. No verdict told, or the word ``undetermined``:
    ``undetermined`` (``not_assessed``, ``undetermined``). Only ``told`` is read: a row holds nothing its reader was
    not told, whatever the Host knows of the run (a row's ``quality`` is not read here).
    """
    rows = [dict(row) for row in rows]
    word = None if told is None else (told.get("principles") or {}).get(principle)
    level = (told or {}).get("level")
    moved = [row for row in rows if row.get("kind") == STEP and row.get("control_steps") is not None]
    every = [row.get("step") for row in moved]
    can_be_of: list[list[Any]] = []
    for item in (told or {}).get("findings") or ():
        if not isinstance(item, Mapping) or item.get("principle") not in (principle, _number(principle)):
            continue
        found = every
        if level == "step" and item.get("step") in every:
            found = [item["step"]]
        elif level in ("thing", "step") and item.get("thing") is not None:
            found = [row.get("step") for row in moved if item["thing"] in _things(row)] or every
        can_be_of.append(found)
    if word == "violated" and not can_be_of:
        can_be_of.append(every)
    for row in rows:
        if row.get("kind") != STEP:
            continue
        outcome, why, among, shared = UNDETERMINED, None, None, None
        if told is None:
            why = "not_assessed"
        elif row.get("control_steps") is None:
            why = "moved_nothing"
        elif word == "met":
            outcome = SUPPORTED
        elif word == "violated":
            mine = sorted((found for found in can_be_of if row.get("step") in found), key=len)
            if not mine:
                outcome = SUPPORTED
            elif len(mine[0]) == 1:
                outcome = CONTRADICTED
            else:
                why, among, shared = "shared", len(mine[0]), list(mine[0])
        else:
            why = "undetermined"
        row.update(told=None if told is None else dict(told), told_to=to, quality_outcome=outcome, quality_why=why, quality_among=among, quality_shared=shared)
    return rows


def _things(row: Mapping[str, Any]) -> set[str]:
    roles = (row.get("binding") or {}).get("roles") or {}
    return {value for value in roles.values() if type(value) is str}


def _number(principle: str) -> int | None:
    match = re.fullmatch(r"principle_(\d+)", str(principle))
    return int(match.group(1)) if match else None


def fault_shares(trusted: Sequence[float]) -> list[float]:
    """Of one word ``violated`` that names no step among ``k`` steps: the share of each, given how far each was trusted
    to leave no finding before the run (``q_i``). With faults independent, ``r_i = (1 - q_i) / (1 - prod_j q_j)`` is the
    probability that step ``i`` was at fault given that at least one was; the shares add up to one or more, since more
    than one may have been. Where nothing tells the steps apart ``r = (1 - q) / (1 - q^k)``, which is ``1 / k`` when
    faults are rare; that is also the share when no step was thought able to fail."""
    trusted = [min(1.0, max(0.0, float(q))) for q in trusted]
    product = math.prod(trusted)
    if not trusted:
        return []
    if product >= 1.0:
        return [1.0 / len(trusted)] * len(trusted)
    return [(1.0 - q) / (1.0 - product) for q in trusted]


def quality_estimate(records: Iterable[tuple[Any, float]], x: Any = None, *, prior: Sequence[float] = PRIOR, rho: float = 1.0, width: float = 1.0) -> dict[str, float]:
    """How far a step is trusted to leave no finding at the binding ``x`` (none: whatever the binding):
    ``Beta(a, b)`` with ``a = k0 m0 + sum_i w_i (1 - r_i)`` and ``b = k0 (1 - m0) + sum_i w_i r_i``, where ``w_i`` is
    the weight :func:`estimate` gives the record for ``x`` (the planner's nearness of two bindings, ``rho`` and
    ``width`` as there) and ``r_i`` its share of a fault (``records``: ``(context, share)``, :func:`quality_records`).
    With every share 0 or 1 this is the estimate of a claim. A record's context is a row's ``context``, the pair of it,
    or a binding."""
    records = [(_planner.binding_context(at), share) for at, share in records]
    point = None if x is None else _pair(x)
    covered = _planner.covered_ranges(item[0] for item in records) if point is not None else {}
    support = against = 0.0
    for at, share in records:
        weight = 1.0 if point is None else rho + (1.0 - rho) * _planner.nearness(point, at, covered, width)
        support += weight * (1.0 - share)
        against += weight * share
    a, b = float(prior[1]) * float(prior[0]) + support, float(prior[1]) * (1.0 - float(prior[0])) + against
    total = a + b
    return {"support": support, "against": against, "a": a, "b": b, "mean": a / total, "sd": math.sqrt(a * b / (total * total * (total + 1.0)))}


def quality_records(rows: Iterable[Mapping[str, Any]], *, prior: Any = PRIOR, rho: float = 1.0, width: float = 1.0) -> dict[str, Any]:
    """One pass, in the order of time, over the step rows of runs that hold their quality outcome (:func:`with_told`;
    the rows of one run follow one another): what each says of the claim ``no finding at this step``.

    ``{"records": {(claim, identity): [(context, share), ...]}, "given": {(run, step): mean}}``. ``share``: 0.0 for a
    step known to be without a finding, 1.0 for one a finding was told of, and for a word that names no step the
    row's :func:`fault_shares` among the steps of its run, by what each was trusted at its binding before the run
    (:func:`quality_estimate` on the records so far: one step of expectation and one of counting, in the order the
    runs were made). A step that was not assessed gives no record. ``given``: the estimate of each step before its
    run, which is what could have been said of it beforehand. ``prior``: ``(mean, weight)``, or ``"pooled"``: the mean
    is the share of the records so far that were without a finding (their shares counted).
    """
    records: dict[tuple[str, Any], list[tuple[Any, float]]] = {}
    given: dict[tuple[Any, Any], float] = {}
    pool = [0.0, 0.0]
    held: list[Mapping[str, Any]] = []

    def close() -> None:
        steps = [(row, (label(row), row.get("identity")), _pair(row)) for row in held]
        before = (((1.0 + pool[0]) / (2.0 + pool[0] + pool[1]), PRIOR[1]) if prior == "pooled" else prior)
        trusted = [quality_estimate(records.get(key, ()), point, prior=before, rho=rho, width=width)["mean"] for _row, key, point in steps]
        for (row, _key, _point), mean in zip(steps, trusted, strict=True):
            given[(row.get("run"), row.get("step"))] = mean
        groups: dict[Any, list[int]] = {}  # the steps that share one finding, by the steps it can be of
        for position, (row, _key, _point) in enumerate(steps):
            if row.get("quality_outcome") == UNDETERMINED and row.get("quality_why") == "shared":
                groups.setdefault(tuple(row.get("quality_shared") or ()), []).append(position)
        shares: dict[int, float] = {}
        for sharing in groups.values():
            shares.update(zip(sharing, fault_shares([trusted[position] for position in sharing]), strict=True))
        for position, (row, key, point) in enumerate(steps):
            share = 0.0 if row.get("quality_outcome") == SUPPORTED else 1.0 if row.get("quality_outcome") == CONTRADICTED else shares.get(position)
            if share is not None:
                records.setdefault(key, []).append((point, share))
                pool[0] += 1.0 - share
                pool[1] += share

    run: Any = None
    for row in rows:
        if row.get("kind") != STEP or "quality_outcome" not in row:
            continue
        if row.get("run") != run and held:
            close()
            held = []
        run = row.get("run")
        held.append(row)
    if held:
        close()
    return {"records": records, "given": given}
