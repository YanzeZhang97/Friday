"""States, rule V and labels: what the Host derives from the store. No session writes a state.

Design: ``FRIDAY-1.0-DESIGN.md`` §8 (the merge decides) and ``C2-curator-algorithm.md`` §2.2-2.4, §5.1.

**Rule V** (design §8 items 2-4 and "Routes to verified"), for one version ``v`` of an entry:

(a) the source gate passed in at least one task (a passed ``gate`` or ``adoption`` experiment of ``v``; or ``v`` is a
    function that was entered in every counted run of another entry's passed gate: *gate-covered*);
(b) a second, distinct task, by either route, carried on the label:
    *controlled*: a copy of that task's program adapted to ``v`` passed the gate, with at least
    ``min_confirmation_for_controlled`` held-back starts read ``preserved`` from valid runs (planned starts count for
    nothing);
    *independent*: a frozen program a later task's Actor wrote (not a source task of the entry) entered ``v`` in at
    least ``n_ind`` runs from at least two distinct starts, each meeting completion and both principles, and a Host
    reliance run of that program with the entry disabled did not meet;
(c) no open conflict on ``v``.

For a catalog skill, additionally: in each of the two tasks at least ``n_ind`` runs (of frozen programs or copies)
show the planner selecting it, opening its step and entering its ``execute``, every predicted effect of that step
confirmed, and the run meeting. Component rows never count for a skill (they are rows of other entries).

A passed experiment is read only with its evidence: a ``passed`` gate or adoption with at least one ``preserved``
pair of its own, a ``passed`` regression with at least one ``preserved`` pair of its own (the gate writes ``passed``
only for a verified phase; ``insufficient:*`` and ``failed*`` never count). A new version starts without evidence; a
version published by a passed regression from an earlier one inherits that version's reading (C2 §3.5, "re-run on n
pairs in k tasks"); a regression that settled nothing leaves the version unpublished and owed, never rejected. Once a version is verified it stays verified: a later
conflict puts it ``under_review`` until disposed of; a disposition makes it ``revised`` (narrowed, repaired) or
withdraws it.

**States** (the PI's six, with sub-states; C2 §2.2), one per item per round, with one reason code
(:data:`REASONS`): ``unexamined``; ``held`` / ``ready`` / ``provisional`` (promising, awaiting verification);
``rejected``; ``verified_component``; ``verified_skill``; ``revised``. Items: every entry, every hypothesis, every unit.
A unit or hypothesis that a disposition points at an entry (or a hypothesis) takes that item's state and names it in
``represented_by``; :func:`counts` counts it once, as that item.
"""

from __future__ import annotations

import dataclasses
import hashlib
import inspect
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import carried, conflicts, credit, source_copy
from . import store as st

STATES = ("unexamined", "held", "ready", "provisional", "rejected", "verified_component", "verified_skill", "revised")
PI_STATE = {
    "unexamined": "not yet examined", "held": "promising, awaiting verification", "ready": "promising, awaiting verification",
    "provisional": "promising, awaiting verification", "rejected": "examined and rejected", "verified_component": "verified reusable component",
    "verified_skill": "verified planner-selectable skill", "revised": "accepted, later revised",
}
OFFERED = ("provisional", "verified_component", "verified_skill", "revised")
VERIFIED = ("verified_component", "verified_skill")
ROUTES = ("independent", "controlled", "both")
REASONS = {
    # unexamined
    "awaiting_disposition": "a skill of a finished task with no disposition yet",
    "not_examined": "a function no one has examined",
    # held / ready
    "needs_unmet": "what its test needs is not met",
    "needs_met": "what its test needs is met",
    "no_needs": "it needs nothing to be tested",
    "reopened": "its reopen condition is met",
    "no_code": "an entry without code yet",
    "gate_not_run": "its gate has not run",
    "gate_insufficient": "its gate ran; its valid runs were too few to settle it",
    "repair_left": "its gate failed; one repair is left",
    "regression_owed": "a new version whose regression has not run",
    "control_owed": "a repair changed what still runs with the entry disabled; the run with this version disabled is owed",
    "not_gated": "code the Host met in a run that never passed a gate",
    # provisional
    "open_conflict": "an open conflict blocks promotion",
    "no_second_task": "no other task yet",
    "answered_only": "in a task its gates passed in it only answered a call: a task in which it acts is still needed",
    "second_task_not_met": "another task entered it, in no run that met",
    "second_task_runs_short": "another task's runs that met are fewer than required, or from one start",
    "awaiting_reliance": "another task's program entered it; the run with the entry disabled is still owed",
    "reliance_cannot_run": "another task's program entered it; the host cannot run that program with the entry disabled",
    "reliance_not_decided": "another task's program entered it; the host tried that program with the entry disabled more than once and has no result",
    "reliance_not_shown": "another task's program met with the entry disabled too",
    "no_confirmation_start": "a controlled copy passed with no held-back start",
    "skill_planner_short": "the planners' selection, execution and confirmed effects are not on record in two tasks",
    # rejected
    "keep_local_shown": "kept local; a run or the code shows why",
    "keep_local_judged": "kept local by judgement",
    "withdrawn": "withdrawn",
    "gate_failed": "its gate failed after the repair",
    "regression_lost": "its regression lost a pair",
    # verified
    "rule_v_independent": "verified through another task's own program",
    "rule_v_controlled": "verified through a controlled copy in another task",
    "rule_v_both": "verified through another task's own program and a controlled copy",
    # revised
    "narrowed": "verified, scope narrowed later",
    "repaired": "verified, a repaired version re-run on what the earlier one showed",
    "withdrawn_after_verified": "verified, then withdrawn",
    # represented
    "via_entry": "its state is the entry's that represents it",
    "via_hypothesis": "its state is the hypothesis's that represents it",
}
_RANK = {"unexamined": 0, "held": 1, "ready": 2, "provisional": 3, "rejected": -1, "verified_component": 4, "verified_skill": 4, "revised": 4}
_NEED_RANK = {"provisional": 3, "verified": 4}
NEED_STATES = tuple(_NEED_RANK)  # the states a need `entry_state` can ask for (`at_least`); any other text is never met


@dataclasses.dataclass(frozen=True)
class Params:
    """The registered parameters (design §8 "Parameters")."""

    n_ind: int = 2
    tasks_for_verified: int = 2
    min_confirmation_for_controlled: int = 1
    repairs: int = 1
    n_gap: int = conflicts.N_GAP


@dataclasses.dataclass
class RuleV:
    ok: bool
    kind: str  # component | skill
    entry: str
    version: str | None
    gate_tasks: list[str]
    covered_within: dict[str, str]  # task -> the entry whose gate covered this one
    controlled_tasks: list[str]
    independent_tasks: list[str]
    pair: tuple[str, str] | None
    route: str | None
    tasks: list[str]  # the tasks the verification rests on
    open_conflicts: list[str]
    skill_tasks: list[str]  # tasks with planner evidence (skills)
    reason: str | None  # the first condition that fails (a code of REASONS), None when ok
    inherited_from: str | None = None
    detail: dict[str, Any] = dataclasses.field(default_factory=dict)
    # Friday 1.0.1 (register C-19): what ``ok`` rests on. ``exact``: rows of this very version (its own gate, adoption
    # and use, and the pairs a regression re-ran with it entered). ``inherited``: the version it inherits from was
    # verified and this one passed its regression; its own rows do not give the rule (the reading of 1.0, kept so that
    # a 1.0 record reads as it did; ``detail["exact"]`` holds what its own rows give). None when not ``ok``, but for a
    # version made by a repair that only an open conflict keeps from ``ok``: it stands on what it stood on.
    standing: str | None = None
    # Task -> direct | reverified | inherited | not_exercised (:mod:`friday_one.curation.evidence`), for every task the
    # verification of this version or of the one it inherits from rests on.
    task_grades: dict[str, str] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class Derived:
    item: str
    kind: str  # entry | hypothesis | unit
    state: str
    substate: str | None
    reason: str
    route: str | None = None
    version: str | None = None
    flags: list[str] = dataclasses.field(default_factory=list)
    represented_by: str | None = None
    label: str | None = None
    detail: dict[str, Any] = dataclasses.field(default_factory=dict)

    @property
    def pi_state(self) -> str:
        return PI_STATE[self.state]

    def to_dict(self) -> dict[str, Any]:
        return {**dataclasses.asdict(self), "pi_state": self.pi_state}


# ----------------------------------------------------------------------------------- readings of the store
class _Reading:
    """What rule V reads of a store, read once per derivation."""

    def __init__(self, store: st.Store) -> None:
        self.store = store
        self.marks = store.marks()
        self.experiments = store.experiments()
        self._rows: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self._able: tuple[Any, ...] | None = None

    def no_control_to_come(self, entry: Mapping[str, Any], task: str, *, n_ind: int) -> str | None:
        """The reason (:data:`REASONS`) where the Host will make no control of the entry's current version in a program of
        ``task``, as it decides which it makes (:func:`friday_one.curation.reliance.unable`): it tried and has no result, or it
        cannot. None where it will, or where the store keeps no task's final program or no code of any version, so that what
        can be run is not on record (a store made by hand)."""
        from . import lift, reliance

        if self._able is None:
            code = Path(self.store.dir) / "code"
            self._able = (reliance.finals_of(self.store) if (code / "versions").is_dir() else None, reliance.known_starts(Path(self.store.dir) / "curation" / reliance.FILE), lift.CodeStore(code).has_draft)
        finals, known, has_draft = self._able
        current = self.store.current_version(entry["id"])
        if finals is None or current is None:
            return None
        starts: dict[str, list[tuple[str, Any]]] = {}
        for row in _met_runs(self, entry["id"], current["version"], task, ("own_frozen",)):
            starts.setdefault(str(row.get("program")), []).append((row["run"], row.get("start")))
        enough = {program: {start for _run, start in told} for program, told in starts.items() if len({run for run, _start in told}) >= n_ind and len({start for _run, start in told}) >= 2}
        stopped = [reliance.unable(version=current["version"], task=task, program=program, keys=keys, final=finals.get(task), known=known, has_draft=has_draft,
                                   controls=reliance.of_program(self.experiments, entry["id"], task, program)) for program, keys in enough.items()]
        return None if None in stopped else "reliance_not_decided" if any(told[0] == "closed" for told in stopped) else "reliance_cannot_run"

    def rows(self, eid: str, version: str) -> list[dict[str, Any]]:
        key = (eid, version)
        if key not in self._rows:
            self._rows[key] = [{**row, "effective": self.store.effective_polarity(row, self.marks)} for row in self.store.rows(eid, version)]
        return self._rows[key]

    def counted(self, eid: str, version: str) -> list[dict[str, Any]]:
        return [row for row in self.rows(eid, version) if row["program_role"] in st.COUNTED_ROLES]

    def passed(self, eid: str, version: str) -> list[dict[str, Any]]:
        """Gates and adoptions of ``version`` whose outcome is ``passed`` and which hold a ``preserved`` pair of their own."""
        return [item for item in self.experiments if item["kind"] in ("gate", "adoption") and item["entry"] == eid and item["version"] == version
                and item["outcome"] == "passed" and self.preserved(item)]

    def preserved(self, item: Mapping[str, Any], set_: str | None = None) -> int:
        """The ``preserved`` pairs an experiment wrote (of ``set_``: working, confirmation, regression), as the rows read them."""
        return sum(1 for row in self.rows(item["entry"], item["version"]) if row["claim"].startswith("replaces(") and row.get("experiment") == item["id"]
                   and (set_ is None or row.get("set") == set_) and row["effective"] == "+" and (row.get("detail") or {}).get("reading") in ("preserved", "improved"))

    def insufficient(self, eid: str, version: str, kinds: tuple[str, ...]) -> dict[str, Any] | None:
        """The last finished experiment of ``version`` of these kinds, when it settled nothing (``readings.verdict``
        ``insufficient``; its stored outcome stays empty): its id and reason."""
        found = [item for item in self.experiments if item["kind"] in kinds and item["entry"] == eid and item["version"] == version
                 and (item.get("outcome") is not None or (item.get("readings") or {}).get("verdict") == "insufficient")
                 and not (item.get("readings") or {}).get("not_started")]  # a gate refused before it ran (budget) is no gate that ran
        last = found[-1] if found else None
        if last is None or last.get("outcome") is not None:
            return None
        return {"experiment": last["id"], "insufficient": (last.get("readings") or {}).get("insufficient")}


def _covered(reading: _Reading, eid: str, version: str) -> dict[str, str]:
    """Tasks in which ``v`` was entered in every counted run of another entry's passed gate: task -> that entry's id."""
    told: dict[str, str] = {}
    entered = {row["run"] for row in reading.counted(eid, version) if row["claim"] == "executes" and row["effective"] == "+"}
    for item in reading.experiments:
        if item["kind"] not in ("gate", "adoption") or item["outcome"] != "passed" or item["entry"] == eid:
            continue
        counted = [run["run"] for run in item["runs"] if run.get("set") in ("working", "confirmation")]
        if counted and all(run in entered for run in counted):
            told.setdefault(item["task"], item["entry"])
    return told


def _met_runs(reading: _Reading, eid: str, version: str, task: str, roles: tuple[str, ...]) -> list[dict[str, Any]]:
    return [row for row in reading.rows(eid, version) if row["task"] == task and row["claim"] == "met_with" and row["effective"] == "+" and row["program_role"] in roles]


def _planner_runs(reading: _Reading, eid: str, version: str, task: str) -> list[str]:
    """Runs of ``task`` (frozen programs and copies) in which the planner selected the skill, opened its step, entered its
    ``execute``, confirmed every predicted effect of that step, and the run met."""
    rows = [row for row in reading.counted(eid, version) if row["task"] == task]
    met = {row["run"] for row in rows if row["claim"] == "met_with" and row["effective"] == "+"}
    found = set()
    for row in rows:
        if row["claim"] != "selected" or row["effective"] != "+" or row["run"] not in met:
            continue
        step = row["locus"].get("step")
        effects = [other for other in rows if other["run"] == row["run"] and other["claim"].startswith("effect(") and other["locus"].get("step") == step]
        if effects and all(other["effective"] == "+" for other in effects):
            found.add(row["run"])
    return sorted(found)


def later_controls_carry(experiments: Sequence[Mapping[str, Any]], eid: str, version: str) -> bool:
    """Whether the run the Host makes after a later task with an *earlier* version disabled is read for ``version`` too, where
    the disabled bundles are the same program: under ``curator.disabled_run: on_record`` alone, which the version's own
    experiments say (their ``rules``), so that every reader of a store sees the rule its campaign ran under. At the default the
    run is of the exact version, as in 1.0, and a repaired version owes its own."""
    return any(item["entry"] == eid and item["version"] == version and ((item.get("readings") or {}).get("rules") or {}).get("disabled_run") == "on_record" for item in experiments)


def _independent(reading: _Reading, entry: Mapping[str, Any], version: str, params: Params, *, controls_of: Sequence[str] | None = None,
                 without_sets: tuple[str, ...] = ()) -> tuple[list[str], dict[str, str]]:
    """Tasks that give the independent route, and for other tasks why not (a code of REASONS).

    ``controls_of``: the versions whose disabled-entry control of a program stands for this version (default: this
    version alone; rule V on exact records passes those it inherits from whose control part is its own,
    :func:`controls_stand`: the disabled bundles are then the same program, so the control says the same of each). Read
    only under the option that reuses such a run (:func:`later_controls_carry`).
    ``without_sets``: runs of these sets are not read (``("regression",)``: what the version shows without the pairs a
    regression re-ran)."""
    store = reading.store
    controls = {version, *(controls_of if controls_of and later_controls_carry(reading.experiments, entry["id"], version) else ())}
    tasks = sorted({row["task"] for row in reading.rows(entry["id"], version) if row["program_role"] == "own_frozen"} - set(entry.get("source_tasks") or ()), key=store.task_index)
    ok: list[str] = []
    why: dict[str, str] = {}
    for task in tasks:
        met = [row for row in _met_runs(reading, entry["id"], version, task, ("own_frozen",)) if row.get("set") not in without_sets]
        by_program: dict[str, list[dict[str, Any]]] = {}
        for row in met:
            by_program.setdefault(str(row.get("program")), []).append(row)
        if not met:
            why[task] = "second_task_not_met"
            continue
        enough = [program for program, rows in by_program.items() if len({row["run"] for row in rows}) >= params.n_ind and len({row.get("start") for row in rows}) >= 2]
        if not enough:
            why[task] = "second_task_runs_short"
            continue
        reliance = [item for item in reading.experiments if item["kind"] == "reliance" and item["entry"] == entry["id"] and item["version"] in controls
                    and item["task"] == task and str(item.get("program")) in enough]
        if any(item["outcome"] == "not_met" for item in reliance):
            ok.append(task)
        elif any(item["outcome"] == "met" for item in reliance):
            why[task] = "reliance_not_shown"
        else:
            why[task] = reading.no_control_to_come(entry, task, n_ind=params.n_ind) or "awaiting_reliance"
    return ok, why


def controls_stand(store: st.Store, entry: Mapping[str, Any], version: str, others: Sequence[str], *, experiments: Sequence[Mapping[str, Any]] | None = None,
                   rule: str | None = None) -> list[str]:
    """Those of ``others`` (versions of ``entry``) whose run with the entry disabled says of ``version`` what it said of
    them: the two disabled bundles are the same program (:func:`friday_one.curation.lift.control_part`).

    A function: always, unless both codes are kept and their disabled forms differ: its parameters changed, or the not-ok
    value it returns, declared with the code or, under ``curator.disabled_value: documented``, in the documentation
    (:func:`friday_one.curation.disabled.shown`: an earlier version's is the one its runs with the entry disabled returned,
    whatever was documented since). ``rule``: that option's value; None: as the version's own experiments say.
    A skill: where both codes are kept, when their control parts are equal; where one is not (a hand-built store, a
    version the Host only met in a run), when the catalog entries of the two version records agree in everything but
    ``execute``, the texts and the records (the most a store without code can show). Friday 1.0 and the first reading
    of 1.0.1 took every earlier control ("with the entry disabled no code of any version runs"), which holds for a
    function and not for a skill: its candidates, conditions, effects and checks stay in the disabled bundle."""
    from . import disabled, lift

    code = lift.CodeStore(Path(store.dir) / "code")
    skill = entry["kind"] == "skill"
    ran = store.experiments() if experiments is None else experiments
    under = disabled.rule_of(ran, entry["id"], version) if rule is None else rule

    def part(one: str) -> str | None:
        if not code.has_draft(one):
            return None
        try:
            draft = code.draft(one)
            return lift.control_part(draft, disabled.shown(store, entry["id"], one, draft, rule=under, experiments=ran))
        except (lift.LiftError, SyntaxError, ValueError, KeyError, TypeError):
            return None

    def catalog(one: str) -> str | None:
        try:
            return json.dumps(lift.catalog_control(store.version(entry["id"], one).get("catalog")), sort_keys=True)
        except KeyError:
            return None

    mine = part(version)
    found = []
    for other in others:
        theirs = part(other)
        if mine is not None and theirs is not None:
            same = mine == theirs
        elif not skill:
            same = True
        else:
            same = catalog(version) is not None and catalog(version) == catalog(other)
        if same:
            found.append(other)
    return found


def _lineage(store: st.Store, eid: str, version: str) -> list[str]:
    """The versions ``version`` inherits from, nearest first."""
    found: list[str] = []
    seen = {version}
    while True:
        try:
            version = store.version(eid, version).get("inherits")
        except KeyError:
            break
        if not version or version in seen:
            break
        seen.add(version)
        found.append(version)
    return found


def _rerun(reading: _Reading, entry: Mapping[str, Any], version: str, earlier: Sequence[str], before: RuleV, params: Params, *, independent: bool,
           controls: Sequence[str] | None = None) -> dict[str, dict[str, Any]]:
    """What the pairs a regression re-ran show of ``version`` in each task the earlier verification rests on (register
    C-19, C-20): task -> ``{pairs, met, shown, shown_held_back, held_back, control, controlled, independent, planner_runs}``.

    ``controls``: those of ``earlier`` whose disabled-entry control stands for ``version`` (:func:`controls_stand`;
    None: all of them). Where one of ``earlier`` does not stand, a task counts as ``controlled`` only with a control that
    does (``control``): a passed gate or adoption there of ``version`` or of a version that stands, or the run of the
    copy with ``version`` disabled that its regression made (``readings.controls``) and that did not meet.

    A pair is *shown* when it reads preserved and the version ran in the run that counted (the pair's own record says
    so, or the ledger holds an ``executes`` row of the version for that run: a 1.0 record has the row and not the
    field). ``controlled``: copies of the task show at least ``min_confirmation_for_controlled`` pairs from starts an
    earlier version's passed gate or adoption had held back there (any shown pair of a copy where none was held back).
    ``independent``: the task's own frozen program shows the version in ``n_ind`` met runs from two starts, and a
    disabled-entry control of that program for this version (under :func:`later_controls_carry` or an earlier one) did not
    meet."""
    eid = entry["id"]
    rows = reading.rows(eid, version)
    entered = {row["run"] for row in rows if row["claim"] == "executes" and row["effective"] == "+"}
    pairs = [row for row in rows if row["claim"].startswith("replaces(") and row.get("set") == "regression"]
    lineage = set(earlier)
    held: dict[str, set[str]] = {}
    for item in reading.experiments:
        if item["kind"] in ("gate", "adoption") and item["entry"] == eid and item["version"] in lineage and item["outcome"] == "passed":
            held.setdefault(item["task"], set()).update(str(start) for start in (item.get("starts") or {}).get("confirmation") or ())
    standing = list(earlier) if controls is None else list(controls)
    every = set(standing) == lineage  # every earlier control stands: nothing more is asked (a function; a skill whose planner side no repair changed)
    natural = set(_independent(reading, entry, version, params, controls_of=standing)[0]) if independent else set()
    shown_off = {item["task"] for told in reading.experiments if told["entry"] == eid and told["version"] == version and told["kind"] == "regression"
                 for item in (told.get("readings") or {}).get("controls") or () if item.get("met") is False}
    gated = {item["task"] for item in reading.experiments if item["kind"] in ("gate", "adoption") and item["entry"] == eid and item["outcome"] == "passed"
             and item["version"] in {version, *standing}}
    told: dict[str, dict[str, Any]] = {}
    for task in sorted({*before.gate_tasks, *before.controlled_tasks, *before.independent_tasks}, key=reading.store.task_index):
        of_task = [row for row in pairs if row["task"] == task]
        control = every or task in gated or task in shown_off

        def shown(row: Mapping[str, Any]) -> bool:
            detail = row.get("detail") or {}
            return row["effective"] == "+" and detail.get("reading") in ("preserved", "improved") and (row["run"] in entered or detail.get("entered") is True)

        copies = [row for row in of_task if row["program_role"] in st.COPY_ROLES and shown(row)]
        back = [row for row in copies if str(row.get("start")) in held.get(task, set())]
        controlled = control and (len(back) >= params.min_confirmation_for_controlled if held.get(task) else bool(copies))
        told[task] = {
            "pairs": len(of_task), "met": sum(1 for row in of_task if (row.get("detail") or {}).get("met") is True or (row.get("detail") or {}).get("reading") in ("preserved", "improved")),
            "shown": sum(1 for row in of_task if shown(row)), "shown_held_back": len(back), "held_back": len(held.get(task, ())), "control": control, "controlled": controlled,
            "independent": task in natural, "entered_runs": len({row["run"] for row in rows if row["task"] == task and row["run"] in entered}),
            "planner_runs": len(_planner_runs(reading, eid, version, task)) if entry["kind"] == "skill" else None,
        }
    return told


def _rule(reading: _Reading, entry: Mapping[str, Any], version: str, open_: list[str], *, independent: bool, params: Params, rerun: Mapping[str, Mapping[str, Any]] | None = None,
          before: RuleV | None = None, earlier: Sequence[str] = (), controls: Sequence[str] | None = None) -> RuleV:
    """Rule V on the rows of one exact version. ``rerun`` (with ``before``, the reading of the version it inherits
    from, and ``earlier``, its lineage): a task of the earlier verification counts for this version where a regression
    re-ran it with the version shown (:func:`_rerun`)."""
    store, eid = reading.store, entry["id"]
    kind = "skill" if entry["kind"] == "skill" else "component"
    passed = reading.passed(eid, version)
    covered = _covered(reading, eid, version) if kind == "component" else {}
    again = dict(rerun or {})
    # (a) the source gate: a passed gate (not an adoption at another task), or the coverage within another entry's passed gate
    gate = sorted({item["task"] for item in passed if item["kind"] == "gate"} | set(covered)
                  | ({task for task in before.gate_tasks if again.get(task, {}).get("controlled")} if before is not None else set()), key=store.task_index)
    counts = credit.read(reading.experiments, eid, version) if kind == "component" else credit.NOTHING  # nothing but under ``curator.credit: exercised``
    heard = [item for item in passed if item["id"] not in counts.silent]
    controlled = sorted({item["task"] for item in heard if reading.preserved(item, "confirmation") >= params.min_confirmation_for_controlled}
                        | ({task for task in before.controlled_tasks if again.get(task, {}).get("controlled")} if before is not None else set()), key=store.task_index)
    unconfirmed = sorted({item["task"] for item in heard} - set(controlled), key=store.task_index)
    independent_tasks, why_not = _independent(reading, entry, version, params, controls_of=earlier if controls is None else controls) if independent else ([], {})
    # The tasks in which the version only answered a call: none of those a verification rests on.
    acted = {item["task"] for item in heard if item["kind"] == "gate"} | set(controlled) | set(covered)
    only = {item["task"] for item in passed if item["id"] in counts.silent} - acted
    barred = set(counts.barred)
    if before is not None:  # what the version it inherits from only answered in, a regression does not make a task in which it acts
        only |= set(before.detail.get(credit.ONLY_ANSWERED) or ()) - {item["task"] for item in heard}
        barred |= {task for task, code in (before.detail.get("why_not_independent") or {}).items() if code == credit.ONLY_ANSWERED}
    if barred & set(independent_tasks):
        why_not = {**why_not, **{task: credit.ONLY_ANSWERED for task in independent_tasks if task in barred}}
        independent_tasks = [task for task in independent_tasks if task not in barred]
    skill_tasks: list[str] = []
    if kind == "skill":
        skill_tasks = [task for task in sorted(set(gate) | set(controlled) | set(independent_tasks), key=store.task_index) if len(_planner_runs(reading, eid, version, task)) >= params.n_ind]
        gate_p = [task for task in gate if task in skill_tasks]
        controlled_p = [task for task in controlled if task in skill_tasks]
        independent_p = [task for task in independent_tasks if task in skill_tasks]
    else:
        gate_p, controlled_p, independent_p = gate, controlled, independent_tasks
    pair, route, tasks = None, None, []
    for first in gate_p:
        others_c = [task for task in controlled_p if task != first]
        others_i = [task for task in independent_p if task != first]
        resting = [*([] if first in only else [first]), *[task for task in sorted(set(others_c) | set(others_i), key=store.task_index)]]
        if len(resting) >= params.tasks_for_verified:
            pair = (resting[0], resting[1])
            route = "both" if others_c and others_i else "controlled" if others_c else "independent"
            tasks = resting
            break
    ok = pair is not None and not open_
    reason = None
    if not ok:
        if not gate:
            reason = "gate_not_run"
        elif open_ and pair is not None:
            reason = "open_conflict"
        elif kind == "skill" and not gate_p:
            reason = "skill_planner_short"
        else:
            first = gate_p[0]
            waiting = set(why_not.values())
            if kind == "skill" and (set(controlled) | set(independent_tasks)) - {first}:
                reason = "skill_planner_short"
            elif set(unconfirmed) - {first}:
                reason = "no_confirmation_start"
            else:
                reason = next((code for code in ("awaiting_reliance", "reliance_not_decided", "reliance_cannot_run", "reliance_not_shown", "second_task_runs_short", "second_task_not_met") if code in waiting), "no_second_task")
                if only or credit.ONLY_ANSWERED in waiting:
                    reason = credit.ONLY_ANSWERED
            if open_:
                reason = "open_conflict"
    return RuleV(ok, kind, eid, version, gate, covered, controlled, independent_tasks if independent else [], pair, route if ok else None, tasks if ok else [],
                 open_, skill_tasks, reason, detail={"why_not_independent": why_not, "gate_without_confirmation": unconfirmed, **({credit.ONLY_ANSWERED: sorted(only, key=store.task_index)} if only else {})},
                 standing="exact" if ok else None, task_grades={task: "direct" for task in tasks} if ok else {})


def _grades(reading: _Reading, entry: Mapping[str, Any], version: str, before: RuleV, own: RuleV, direct: RuleV, rerun: Mapping[str, Mapping[str, Any]], params: Params) -> dict[str, str]:
    """Task -> what the exact version has there (:data:`friday_one.curation.evidence.GRADES`), for every task the earlier
    verification or this version's own rests on. ``direct``: the rule's clause for the task holds on rows no regression
    made. ``reverified``: it holds with the pairs a regression re-ran. ``not_exercised``: a regression re-ran the task,
    a run met, and no row shows the version entered there. ``inherited``: otherwise."""
    skill = entry["kind"] == "skill"
    tasks = sorted({*before.gate_tasks, *before.controlled_tasks, *before.independent_tasks, *before.tasks, *own.tasks}, key=reading.store.task_index)
    told: dict[str, str] = {}
    for task in tasks:
        planner = (not skill) or task in own.skill_tasks
        if task in {*direct.gate_tasks, *direct.controlled_tasks, *direct.independent_tasks} and ((not skill) or task in direct.skill_tasks):
            told[task] = "direct"
        elif task in {*own.gate_tasks, *own.controlled_tasks, *own.independent_tasks} and planner:
            told[task] = "reverified"
        elif rerun.get(task, {}).get("met") and not rerun.get(task, {}).get("entered_runs"):
            told[task] = "not_exercised"
        else:
            told[task] = "inherited"
    return told


def rule_v(store: st.Store, eid: str, version: str | None = None, *, independent: bool = True, params: Params = Params(), _reading: _Reading | None = None) -> RuleV:
    """Rule V for one version of an entry (see the module's text). ``independent=False``: the independent route is not used.

    A version published by a passed regression (Friday 1.0.1; register C-19): the rule is read on the rows of that
    exact version, where a task of the earlier verification counts when the regression re-ran it with the version
    shown (:func:`_rerun`). When that gives the rule, ``standing`` is ``exact``. When it does not and the version it
    inherits from is verified, the reading of 1.0 is returned (the earlier version's tasks, ``ok``), marked
    ``standing = "inherited"``, with what the exact rows give in ``detail["exact"]`` and the grade of every task in
    ``task_grades``: nothing reads such a version as shown in a task where it did not run.

    An open conflict on such a version, or on one it inherits from, takes ``ok`` and nothing else: ``standing`` and the
    tasks, grades and route it rests on are those it has with the conflict set aside, so that no label and no count reads
    it as standing on more than before (register N-66)."""
    reading = _reading or _Reading(store)
    told = _rule_v(store, eid, version, independent=independent, params=params, reading=reading)
    if told.ok or told.inherited_from is None or not conflicts.open_events(store, entry=eid, blocking=True):
        return told
    aside = _rule_v(store, eid, version, independent=independent, params=params, reading=reading, aside=True)
    if not aside.ok:
        return told
    aside.ok, aside.reason, aside.open_conflicts = False, "open_conflict", told.open_conflicts
    aside.detail = {**aside.detail, "exact": told.detail["exact"], "earlier": told.detail["earlier"]}  # what the rows give with the conflict open
    return aside


def _rule_v(store: st.Store, eid: str, version: str | None, *, independent: bool, params: Params, reading: _Reading, aside: bool = False, seen: frozenset[str] = frozenset()) -> RuleV:
    """:func:`rule_v` as the records have it; ``aside``: with every open conflict of the entry set aside."""
    entry = store.entry(eid)
    if version is None:
        current = store.current_version(eid)
        version = None if current is None else current["version"]
    kind = "skill" if entry["kind"] == "skill" else "component"
    if version is None:
        return RuleV(False, kind, eid, None, [], {}, [], [], None, None, [], [], [], "no_code")
    record = store.version(eid, version)
    open_ = [] if aside else [event["id"] for event in conflicts.open_conflicts(store, eid, version)]
    if record.get("inherits") and record["inherits"] not in seen:
        regression = [item for item in reading.experiments if item["kind"] == "regression" and item["entry"] == eid and item["version"] == version
                      and item.get("from_version") == record["inherits"] and item["outcome"] == "passed" and reading.preserved(item)]
        if regression:
            before = _rule_v(store, eid, record["inherits"], independent=independent, params=params, reading=reading, aside=aside, seen=seen | {version})
            earlier = _lineage(store, eid, version)
            standing = controls_stand(store, entry, version, earlier, experiments=reading.experiments)
            rerun = _rerun(reading, entry, version, earlier, before, params, independent=independent, controls=standing)
            own = _rule(reading, entry, version, open_, independent=independent, params=params, rerun=rerun, before=before, earlier=earlier, controls=standing)
            direct = _rule(reading, entry, version, open_, independent=False, params=params)
            natural = _independent(reading, entry, version, params, without_sets=("regression",))[0] if independent else []
            direct.independent_tasks = natural
            if kind == "skill":
                direct.skill_tasks = sorted({*direct.skill_tasks, *[task for task in natural if len(_planner_runs(reading, eid, version, task)) >= params.n_ind]}, key=store.task_index)
            grades = _grades(reading, entry, version, before, own, direct, rerun, params)
            pairs = [row for row in reading.rows(eid, version) if row["claim"].startswith("replaces(") and row.get("experiment") in {item["id"] for item in regression}]
            regressed = {"regressed_pairs": len(pairs), "regressed_tasks": len({row["task"] for row in pairs})}
            exact = {"ok": own.ok, "reason": own.reason, "gate_tasks": own.gate_tasks, "controlled_tasks": own.controlled_tasks, "independent_tasks": own.independent_tasks,
                     "skill_tasks": own.skill_tasks, "tasks": own.tasks, "route": own.route, "rerun": rerun}
            earlier_told = {"version": record["inherits"], "ok": before.ok, "tasks": list(before.tasks), "skill_tasks": list(before.skill_tasks), "route": before.route}
            if own.ok:
                own.inherited_from, own.task_grades = record["inherits"], grades
                own.detail = {**own.detail, **regressed, "exact": exact, "earlier": earlier_told}
                return own
            if record["inherits"] not in standing:
                # The reading of 1.0 is not given: the controls it rests on are runs of another program than this
                # version's disabled bundle. The version stands on its own records, and what it lacks is its control.
                own.inherited_from, own.task_grades = record["inherits"], grades
                own.detail = {**own.detail, **regressed, "exact": exact, "earlier": earlier_told, "control": {"stands": False, "of": record["inherits"]}}
                if before.ok and own.reason not in ("open_conflict",):
                    own.reason = "control_owed"
                return own
            told = before
            told.version, told.inherited_from, told.open_conflicts = version, record["inherits"], open_
            told.detail = {**told.detail, **regressed, "exact": exact, "earlier": earlier_told}
            told.task_grades = grades
            if told.ok and open_:
                told.ok, told.reason = False, "open_conflict"
            told.standing = "inherited" if told.ok else None
            return told
    return _rule(reading, entry, version, open_, independent=independent, params=params)


# ----------------------------------------------------------------------------------- entries
def _verified_before(entry: Mapping[str, Any], version: str | None = None, routes: tuple[str, ...] = ROUTES) -> dict[str, Any] | None:
    for item in entry.get("state_history") or ():
        if item.get("state") in (*VERIFIED, "revised") and (version is None or item.get("version") == version) and (item.get("route") in routes or item.get("state") == "revised"):
            return item
    return None


def failed_gates(experiments: Sequence[Mapping[str, Any]], eid: str) -> Counter[str]:
    """The gates of ``eid`` that failed after episodes ran, by task: what uses up the repairs. Those of the entry's source
    copy alone (kind ``gate``), of any version; a static failure (G1) ran none. The gate refuses a further one by this
    count (:meth:`friday_one.curation.gate.Gate.attempts`) and :func:`derive_entry` says ``rejected`` by it, so that an
    entry is never said to be rejected while its gate still takes the repaired version."""
    return Counter(str(told["task"]) for told in experiments if told["kind"] == "gate" and told["entry"] == eid and str(told.get("outcome") or "").startswith("failed") and told["outcome"] != "failed:G1")


def _failures(reading: _Reading, eid: str) -> list[dict[str, Any]]:
    """The experiments of any copy of ``eid`` that failed after episodes ran: a repair is owed while there is one."""
    return [item for item in reading.experiments if item["entry"] == eid and item["kind"] in ("gate", "adoption") and str(item["outcome"] or "").startswith("failed:")
            and item["outcome"] != "failed:G1"]


def derive_entry(store: st.Store, eid: str, *, independent: bool = True, params: Params = Params(), sticky: bool = True, _reading: _Reading | None = None) -> Derived:
    """The state of an entry, from its rows, experiments, events and dispositions (see the module's text)."""
    reading = _reading or _Reading(store)
    entry = store.entry(eid)
    current = store.current_version(eid)
    version = None if current is None else current["version"]
    open_ = [] if version is None else [event["id"] for event in conflicts.open_conflicts(store, eid, version)]
    flags = ["under_review"] if open_ else []
    routes = ROUTES if independent else ("controlled", "both")
    ever = _verified_before(entry, routes=routes) if sticky else None

    def done(state: str, substate: str | None, reason: str, route: str | None = None, **detail: Any) -> Derived:
        derived = Derived(eid, "entry", state, substate, reason, route, version, list(flags), None, None, dict(detail))
        derived.label = label(store, eid, derived, _reading=reading)
        return derived

    if current is None:
        return done("ready", "draft", "no_code")
    if entry.get("withdrawn"):
        flags.clear()
        return done("revised", "withdrawn", "withdrawn_after_verified") if ever else done("rejected", "withdrawn", "withdrawn")
    if current["status"] != "published":
        failures = _failures(reading, eid)
        covered = _covered(reading, eid, version) if entry["kind"] != "skill" else {}
        if max(failed_gates(reading.experiments, eid).values(), default=0) > params.repairs:
            return done("rejected", "gate_failed", "gate_failed", gate=failures[-1]["outcome"])
        if covered:
            told = rule_v(store, eid, version, independent=independent, params=params, _reading=reading)
            if told.ok:
                return done(*_verified_state(entry, told), told.route, rule=dataclasses.asdict(told))
            return done("provisional", "gate_covered", told.reason or "no_second_task", covered_within=covered, rule=dataclasses.asdict(told))
        if failures:
            return done("ready", "repair_left", "repair_left", gate=failures[-1]["outcome"])
        if current.get("inherits"):
            lost = [item for item in reading.experiments if item["kind"] == "regression" and item["entry"] == eid and item["version"] == version and item["outcome"] == "failed"]
            if lost:
                return done("rejected", "regression_lost", "regression_lost")
            return done("ready", "regression_owed", "regression_owed", **(reading.insufficient(eid, version, ("regression",)) or {}))
        if current["status"] == "observed":
            return done("ready", "not_gated", "not_gated")
        short = reading.insufficient(eid, version, ("gate",))
        if short is not None:
            return done("ready", "draft", "gate_insufficient", **short)
        return done("ready", "draft", "gate_not_run")
    told = rule_v(store, eid, version, independent=independent, params=params, _reading=reading)
    this_version = _verified_before(entry, version, routes) if sticky else None
    if told.ok or this_version is not None:
        route = told.route if told.ok else this_version.get("route")
        state, _ = _verified_state(entry, told)
        if current.get("inherits") and _verified_before(entry, current["inherits"], routes) is not None:
            return done("revised", "repaired", "repaired", route, base=state, rule=dataclasses.asdict(told))
        first = _verified_before(entry, routes=routes)
        narrowed = [item for item in entry["scope"] if item.get("narrows") and not item.get("withdrawn_in") and first is not None and str(item.get("added_at")) > str(first.get("at"))]
        if narrowed:
            return done("revised", "narrowed", "narrowed", route, base=state, scope=narrowed[-1]["id"], rule=dataclasses.asdict(told))
        return done(state, told.route or route, f"rule_v_{route}", route, rule=dataclasses.asdict(told))
    substate = "gate_covered" if not any(item["task"] for item in reading.passed(eid, version)) and told.covered_within else "gated"
    return done("provisional", substate, told.reason or "no_second_task", rule=dataclasses.asdict(told))


def _verified_state(entry: Mapping[str, Any], told: RuleV) -> tuple[str, str]:
    return ("verified_skill" if entry["kind"] == "skill" else "verified_component"), str(told.route)


# ----------------------------------------------------------------------------------- hypotheses and units
def _need_met(store: st.Store, need: Mapping[str, Any], anchors: list[str], entry_states: Mapping[str, Derived]) -> bool:
    what = need.get("what")
    if what == "entry_state":
        derived = entry_states.get(str(need.get("entry")))
        return derived is not None and _RANK.get(derived.state, -1) >= _NEED_RANK.get(str(need.get("at_least")), 99)
    if what == "eligible_starts":
        return len(store.eligible_starts(str(need.get("task")))) >= int(need.get("at_least", 1))
    if what == "anchors_in_tasks":
        return len({ref.rpartition(":")[0] for ref in anchors}) >= int(need.get("at_least", 2))
    if what == "executed":
        try:
            return len(store.unit(str(need.get("unit"))).get("executed_in") or ()) >= int(need.get("runs_at_least", 1))
        except KeyError:
            return False
    return False  # `other`: never satisfied by the Host


def derive_hypothesis(store: st.Store, hid: str, *, entry_states: Mapping[str, Derived] | None = None) -> Derived:
    told = store.hypothesis(hid)
    if entry_states is None:
        reading = _Reading(store)
        entry_states = {entry["id"]: derive_entry(store, entry["id"], _reading=reading) for entry in store.entries()}
    needs = list(told.get("needs") or ())
    if told["status"] == "realised" and told.get("realised_as") in entry_states:
        base = entry_states[told["realised_as"]]
        return Derived(hid, "hypothesis", base.state, base.substate, "via_entry", base.route, base.version, list(base.flags), told["realised_as"], base.label)
    if told["status"] == "withdrawn":
        reopen = told.get("reopen_if")
        if isinstance(reopen, list) and reopen and all(_need_met(store, need, told["anchors"], entry_states) for need in reopen):
            return Derived(hid, "hypothesis", "ready", "reopened", "reopened")
        return Derived(hid, "hypothesis", "rejected", "withdrawn", "withdrawn")
    unmet = [need for need in needs if not _need_met(store, need, told["anchors"], entry_states)]
    if unmet:
        return Derived(hid, "hypothesis", "held", None, "needs_unmet", detail={"unmet": unmet})
    return Derived(hid, "hypothesis", "ready", None, "needs_met" if needs else "no_needs")


def derive_unit(store: st.Store, ref: str, *, entry_states: Mapping[str, Derived] | None = None, hypothesis_states: Mapping[str, Derived] | None = None) -> Derived:
    unit = store.unit(ref)
    disposition = unit.get("disposition")
    if disposition is None:
        return Derived(ref, "unit", "unexamined", unit["kind"], "awaiting_disposition" if unit["kind"] == "skill" else "not_examined")
    what = disposition["what"]
    if what == "keep_local":
        return Derived(ref, "unit", "rejected", "keep_local", f"keep_local_{disposition.get('ground')}", detail={"why": disposition.get("why")})
    target = disposition.get("ref")
    if what in ("covered_by", "lifted"):
        base = (entry_states or {}).get(target) or derive_entry(store, target)
        return Derived(ref, "unit", base.state, base.substate, "via_entry", base.route, base.version, list(base.flags), target, base.label)
    base = (hypothesis_states or {}).get(target) or derive_hypothesis(store, target, entry_states=entry_states)
    return Derived(ref, "unit", base.state, base.substate, "via_hypothesis", base.route, base.version, list(base.flags), target, base.label)


def derive_all(store: st.Store, *, write: bool = True, params: Params = Params()) -> list[Derived]:
    """Every item's state: entries (written to the store when ``write``), hypotheses (an ``unblock`` event when a held
    hypothesis's needs are all met), units. One state and one reason code per item."""
    reading = _Reading(store)
    entry_states = {entry["id"]: derive_entry(store, entry["id"], params=params, _reading=reading) for entry in store.entries()}
    if write:
        for eid, derived in entry_states.items():
            store.set_state(eid, {"state": derived.state, "substate": derived.substate, "reason": derived.reason, "route": derived.route, "version": derived.version,
                                  "flags": derived.flags, "label": derived.label, "computed_in": store.round})
    hypothesis_states = {}
    for told in store.hypotheses():
        derived = derive_hypothesis(store, told["id"], entry_states=entry_states)
        hypothesis_states[told["id"]] = derived
        if write and derived.state == "ready" and told.get("needs") and told["status"] == "open":
            digest = hashlib.sha256(json.dumps(told["needs"], sort_keys=True).encode("utf-8")).hexdigest()[:16]
            key = f"unblock|{told['id']}|{digest}"
            if not any(event.get("key") == key for event in store.events()):
                store.append_event({"kind": "unblock", "key": key, "item": told["id"], "needs": told["needs"], "blocking": False})
    unit_states = [derive_unit(store, unit["ref"], entry_states=entry_states, hypothesis_states=hypothesis_states) for task in store.tasks() for unit in store.units(task)]
    return [*entry_states.values(), *hypothesis_states.values(), *unit_states]


def counts(store: st.Store, independent: bool = True, *, params: Params = Params()) -> dict[str, Any]:
    """Items by state, counted once each (a unit or hypothesis represented by another item is not counted again);
    ``verified`` with or without the independent route (design §8: the report gives both)."""
    reading = _Reading(store)
    entry_states = {entry["id"]: derive_entry(store, entry["id"], independent=independent, params=params, _reading=reading) for entry in store.entries()}
    hypothesis_states = {told["id"]: derive_hypothesis(store, told["id"], entry_states=entry_states) for told in store.hypotheses()}
    units = [derive_unit(store, unit["ref"], entry_states=entry_states, hypothesis_states=hypothesis_states) for task in store.tasks() for unit in store.units(task)]
    items = [*entry_states.values(), *[item for item in hypothesis_states.values() if item.represented_by is None], *[item for item in units if item.represented_by is None]]
    by_state = Counter(item.state for item in items)
    entries_by = Counter(item.state for item in entry_states.values())
    revised = [item for item in entry_states.values() if item.state == "revised" and item.substate != "withdrawn"]
    revised_kinds = Counter((store.entry(item.item)["kind"] == "skill") for item in revised)
    # Friday 1.0.1 (register C-19): a revised entry whose version reads verified on its own records, against one that
    # reads so because the version it inherits from did. ``verified_total`` is the count of 1.0; ``verified_exact_total``
    # leaves the inherited ones out.
    inherited = sum(1 for item in revised if (item.detail.get("rule") or {}).get("standing") == "inherited")
    # Register N-66: a version once verified stays verified while a conflict on it is open (its flag ``under_review``), and the
    # totals count it as any other. Beside each total: how many of the entries it counts are under review.
    counted = [item for item in entry_states.values() if item.state in ("verified_component", "verified_skill")] + revised
    exact = [item for item in counted if item not in revised or (item.detail.get("rule") or {}).get("standing") != "inherited"]
    return {
        "independent_route": independent,
        "verified_component": entries_by["verified_component"], "verified_skill": entries_by["verified_skill"],
        "revised_offered": sum(revised_kinds.values()), "verified_total": entries_by["verified_component"] + entries_by["verified_skill"] + sum(revised_kinds.values()),
        "revised_exact": len(revised) - inherited, "revised_inherited": inherited,
        "verified_exact_total": entries_by["verified_component"] + entries_by["verified_skill"] + len(revised) - inherited,
        "verified_under_review": sum("under_review" in item.flags for item in counted), "verified_exact_under_review": sum("under_review" in item.flags for item in exact),
        "by_state": dict(sorted(by_state.items())), "entries_by_state": dict(sorted(entries_by.items())),
        "by_reason": dict(sorted(Counter(f"{item.state}:{item.reason}" for item in items).items())),
    }


# ----------------------------------------------------------------------------------- scope sentences
SHOWN_EARLIER = "shown on an earlier version"  # the words of the card (friday_one.curation.view) for the same mark


def scope_of(store: st.Store, eid: str, version: str | None = None) -> list[dict[str, Any]]:
    """The scope sentences of an entry as they read for ``version``. A store that reads a sentence for a version (the
    library's ``Store.scope(version=...)``: ``shown`` only where that version's own rows show it, ``shown_earlier`` where
    an earlier version's do) is asked for that version, so that a label and a card of one version say one thing; a
    store that reads a sentence for the entry (1.0) is asked as before."""
    if version is not None and "version" in inspect.signature(store.scope).parameters:
        return store.scope(eid, version=version)
    return store.scope(eid)


# ----------------------------------------------------------------------------------- labels (C2 §5.1, fixed wording)
def _gate_readings(reading: _Reading, eid: str, version: str) -> dict[str, Any] | None:
    passed = [item for item in reading.passed(eid, version) if item["kind"] == "gate"] or reading.passed(eid, version)
    if not passed:
        return None
    item = passed[0]
    pairs = [row for row in reading.rows(eid, version) if row["claim"].startswith("replaces(") and row.get("experiment") == item["id"]]
    working = [row for row in pairs if row.get("set") == "working"]
    confirmation = [row for row in pairs if row.get("set") == "confirmation"]
    return {"task": item["task"], "a": sum(1 for row in working if row["effective"] == "+"), "b": len(item["starts"]["working"]),
            "c": sum(1 for row in confirmation if row["effective"] == "+"), "d": len(item["starts"]["confirmation"])}


def _reused(reading: _Reading, eid: str, version: str) -> list[str]:
    """Tasks where a passed gate of the version confirmed on held-back starts an earlier confirmation had used (a repair
    whose pool had none left): the label says so."""
    return sorted({item["task"] for item in reading.passed(eid, version) if (item.get("readings") or {}).get("confirmation_reused")},
                  key=reading.store.task_index)


def _shown_before(reading: _Reading, eid: str, version: str) -> dict[str, int]:
    """Task -> how many of the held-back starts of a passed gate of the version a session had read before, as a working
    start of an earlier experiment of the task (``transfer.adoption``, a gate whose original is a copy put in its task's
    place: ``readings.confirmation_shown_before``, :meth:`friday_one.curation.gate.Gate.split`). The label says so, with
    the number and no start. Empty wherever no gate's record has the field: the label is then what it was."""
    found = {item["task"]: len(told) for item in reading.passed(eid, version) if (told := (item.get("readings") or {}).get("confirmation_shown_before"))}
    return dict(sorted(found.items(), key=lambda pair: reading.store.task_index(pair[0])))


def _steps(rows: list[dict[str, Any]], without: frozenset[str] = frozenset()) -> tuple[int, int]:
    steps = [row for row in rows if row["claim"] == "enclosing_step" and row["effective"] in ("+", "-") and row["program_role"] in st.COUNTED_ROLES and row["run"] not in without]
    return sum(1 for row in steps if row["effective"] == "+"), len(steps)


def _schema_words(store: st.Store, eid: str, version: str, counted: Sequence[Mapping[str, Any]]) -> str:
    """For a skill that is a schema (Friday 1.0.1, ``curator.skill_form: ports``): how many ports and parameters it has,
    and how many of its parameters no counted step ran with another value than the default: such a parameter was
    shown at one value. Nothing for a skill without a schema: its label is that of Friday 1.0."""
    told = (store.version(eid, version).get("catalog") or {}).get("schema")
    if not isinstance(told, Mapping):
        return ""
    from friday_one.curation import schema

    ports, parameters = len(told.get("ports") or {}), len(told.get("parameters") or {})
    if not parameters:
        return f" · schema: {ports} ports"
    never = len(schema.never_varied(told, [(row.get("detail") or {}).get("binding") for row in counted if row["claim"] == "selected"]))
    return f" · schema: {ports} ports, {parameters} parameters ({never} never set to another value)"


def label(store: st.Store, eid: str, derived: Derived | None = None, *, _reading: _Reading | None = None) -> str:
    """The Host's label of an entry, in fixed wording (C2 §5.1). Every verified label carries its route."""
    reading = _reading or _Reading(store)
    derived = derived or derive_entry(store, eid, _reading=reading)
    entry = store.entry(eid)
    version = derived.version
    # A label that says "not offered" says where the entry comes from too, as every other label does (a carried entry
    # that was withdrawn, or that has a draft of this campaign: Friday 1.0.1).
    if version is None:
        return "not offered · " + REASONS[derived.reason] + carried.words(entry, version)
    rows = reading.rows(eid, version)
    counted = [row for row in rows if row["program_role"] in st.COUNTED_ROLES]
    rule = derived.detail.get("rule") or {}
    if derived.state in ("unexamined", "held", "ready", "rejected"):
        short = derived.detail.get("insufficient")
        return f"not offered · {derived.state} · {REASONS[derived.reason]}" + (f" · insufficient:{short}" if short else "") + carried.words(entry, version)
    text = ""
    if derived.state in (*VERIFIED, "revised") and derived.substate != "withdrawn":
        tasks = rule.get("tasks") or []
        independent = [task for task in tasks if task in (rule.get("independent_tasks") or [])]
        controlled = [task for task in tasks if task not in independent]
        # A version that reads verified because the version it inherits from was (register C-19): the label says what
        # the earlier version showed and in how many of those tasks this one ran, and never "verified ... N tasks".
        inherited = rule.get("standing") == "inherited"
        ran_in = sum(1 for task in tasks if (rule.get("task_grades") or {}).get(task) in ("direct", "reverified"))
        routes = f"({len(independent)} by another task's own program, {len(controlled)} by controlled replacement)"
        if entry["kind"] == "skill":
            effects = [row for row in counted if row["claim"].startswith("effect(")]
            declared = [item.get("name") for item in (store.version(eid, version).get("catalog") or {}).get("conditions") or () if isinstance(item, Mapping)]
            evaluations: dict[str, int] = {}
            for row in counted + [row for row in rows if row.get("reading") == "evaluations"]:
                if row.get("reading") == "evaluations" and row["claim"].startswith("condition("):
                    name = row["claim"][len("condition("):-1]
                    evaluations[name] = evaluations.get(name, 0) + int((row.get("detail") or {}).get("fails", 0))
            never = sum(1 for name in declared if evaluations.get(name, 0) == 0)
            shown = (f"effects confirmed {sum(1 for row in effects if row['effective'] == '+')} of {len(effects)} · "
                     f"conditions: {never} of {len(declared)} never observed to fail")
            if inherited:
                text = (f"revised skill · planners of {len(tasks)} tasks {routes} selected and executed an earlier version · "
                        f"planners of {ran_in} of them selected and executed this version · {shown}")
            else:
                text = f"verified skill · planners of {len(tasks)} tasks {routes} selected and executed it · {shown}"
        else:
            counts = credit.read(reading.experiments, eid, version)
            x, y = _steps(rows, counts.runs)
            if inherited:
                text = f"revised component · an earlier version was verified in {len(tasks)} tasks {routes} · this version ran in {ran_in} of them · steps as predicted {x} of {y}"
            else:
                text = f"verified component · {len(tasks)} tasks {routes} · steps as predicted {x} of {y}" + credit.words(counts, tasks)
        if derived.state == "revised" and derived.substate == "narrowed":
            scope = next((item for item in scope_of(store, eid, version) if item["id"] == derived.detail.get("scope")), None)
            if scope is not None:
                mark = f"shown, {len(scope['rows'])} runs" if scope["type"] == "shown" else SHOWN_EARLIER if scope["type"] == "shown_earlier" else "stated, not shown"
                text += f" · scope revised at task {scope['added_in']}: {scope['text']} ({mark})"
        elif derived.state == "revised" and derived.substate == "repaired":
            added = store.version(eid, version).get("added_in")
            text += f" · version of task {added}, re-run on {rule.get('detail', {}).get('regressed_pairs', 0)} pairs in {rule.get('detail', {}).get('regressed_tasks', 0)} tasks"
    elif derived.state == "revised" and derived.substate == "withdrawn":
        return f"not offered · withdrawn after verification at task {(entry.get('withdrawn') or {}).get('round')}" + carried.words(entry, version)
    elif derived.state == "provisional":
        gate = _gate_readings(reading, eid, version)
        covered = rule.get("covered_within") or {}
        others = sorted({row["task"] for row in counted if row["claim"] == "executes"} - set(rule.get("gate_tasks") or []), key=store.task_index)
        tail = "no other task yet" if not others else f"entered by {len(others)} other task(s) · not yet verified: {REASONS.get(derived.reason, derived.reason)}"
        if entry["kind"] == "utility" and gate is None and covered:
            task, within = next(iter(covered.items()))
            met = len({row["run"] for row in counted if row["claim"] == "met_with" and row["effective"] == "+"})
            entered = len({row["task"] for row in counted if row["claim"] == "executes"})
            text = f"utility · entered in {entered} tasks, {met} runs that met · gate-covered within {store.entry(within)['name']}"
        elif gate is None and covered:
            task, within = next(iter(covered.items()))
            text = f"provisional · gate-covered within {store.entry(within)['name']} at its source {task} · {tail}"
        elif gate is not None and not gate["d"]:
            # A gate whose task gave no start to hold back (register C-23): said plainly, never as "0 of 0 held-back starts".
            text = f"provisional · reproduces its source {gate['task']} in {gate['a']} of {gate['b']} matched starts · no start was held back · {tail}"
        elif gate is not None:
            text = f"provisional · reproduces its source {gate['task']} in {gate['a']} of {gate['b']} matched starts and {gate['c']} of {gate['d']} held-back starts · {tail}"
        else:
            text = f"provisional · {tail}"
    if text and entry["kind"] == "skill":
        text += _schema_words(store, eid, version, counted)
    reused = _reused(reading, eid, version)
    if reused and text:
        text += f" · held-back starts reused at {', '.join(reused)}"
    before = _shown_before(reading, eid, version)
    if before and text:
        text += " · held-back starts a session had read before: " + ", ".join(f"{count} at {task}" for task, count in before.items())
    if "under_review" in derived.flags:
        open_ = conflicts.open_conflicts(store, eid, version)
        if len(open_) == 1:
            event = open_[0]
            words = {"effect_contradicted": "one contradicted effect", "failed_with_conditions_holding": "one failed step with its conditions holding",
                     "lost_pair": "one lost start", "tried_dropped": "one program that dropped it after a failing run", "challenged": "one challenge that changed its call"}
            text += f" · {words.get(event['kind'], event['kind'])} at task {event.get('task')}, open"
        elif open_:
            text += f" · {len(open_)} open conflicts, the first at task {open_[0].get('task')}"
    return text + source_copy.words(store, reading.experiments, eid, version) + carried.words(entry, version)
