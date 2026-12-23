"""The source gate and every other experiment of the Curator's round that makes episodes (Host).

The merged design, section 8 ("Publication is gated", "Gate strength: C2's G1-G5", the registered parameters), C2
sections 4.1-4.3 and 9.2, C1 section 10 (``read_start``). A session asks for a gate; the Host draws the starts, builds
the bundles, runs them through ``episodes.formal``, reads what the records show of the entry, decides, and publishes
or does not. No session decides a state.

**Starts.** The pool of a task (``pool(task)``: the campaign's development starts beyond the registered and the
ordinary ones) is put in an order fixed by a digest of the campaign's salt, the task and the start, so that one task
has one draw whatever entry is gated on it. A start is eligible when the task's frozen original met completion and
both principles from it; where nothing is on record the original is run first (zero tokens, charged to the episodes
of the round), and what was found is kept (``put_eligible_starts`` and ``<store>/gate/originals.json``). The split
is made only once ``n_w + n_c`` eligible starts are known or the pool is exhausted, so it never changes: the first
eligible starts in the order are the working starts (whose results the session sees), the next the confirmation
starts (seen only as counts). With E eligible starts: working ``min(n_w, E - 1)`` (1 when E is 1), confirmation the
rest up to ``n_c``. A repair after a confirmation that ran keeps the working starts and is confirmed on held-back
starts no earlier confirmation of the entry on that task used, where the pool has any (it is read further for them);
where it has too few, starts used before fill the set, and the experiment records that they were reused
(``readings.confirmation_reused``), which the label says.

**One start of a copy** (C1 ``read_start`` for one item): the copy is run; met, the reading is ``preserved`` when the
entry was entered (for a skill: selected, step opened, ``execute`` entered) and ``not_tested`` when it was not;
not met, the run is repeated once before it counts: met then is ``undetermined``; two valid runs that do not meet
read ``lost`` (``not_tested`` when the entry was not entered); no valid run is ``undetermined``. A start whose one
valid run did not meet and whose repeat was not made (no episode left) or was not valid is ``undetermined`` and
unresolved: it settles nothing either way. The reading is made of the valid runs of the bound copy (Friday 1.0.1):
an invalid run is never a run that did not meet, so an invalid run followed by a run that met is one valid run that
met (``preserved``; the invalid run stays on the record, ``invalid_runs``), and a start with a run of another bundle
is unresolved whatever else it gave.

**Three outcomes** (:func:`phase_verdict`), wherever a phase of a gate, an adoption or a regression is read:
``verified`` (no start failed, none unresolved, the entry entered in every valid run, and at least the registered
number of ``preserved`` starts); ``failed`` (a valid run demonstrates it: a ``lost`` start, the entry not entered in a
valid run, for a skill a part of the planner's use shown false); ``insufficient`` (anything else: no valid run, too
few preserved, a start unresolved, what the record does not settle, the round's episodes gone, a run of another copy).

**A start that settles nothing** (Friday 1.0.1, register C-22). Two readings of a start are neither a failure nor
unresolved by their record: no valid run after its repeat (``invalid``), and not met then met (``undetermined``).
1.0 passed such a start over, so a phase verified on its other starts. Now a phase with such a start is
``insufficient`` (``no_valid_run``, ``not_met_then_met``) while it has no failure, no unresolved start and its
preserved starts; nothing fails, no repair is used, nothing is published. ``GateParams.open_starts`` ``"ignored"`` is
the rule as 1.0 coded it; every experiment keeps the open starts it had (``readings.open_starts``) and the rule values
it was read under (``readings.rules``), so a record can be read again under either rule
(:mod:`friday_one.curation.evidence`). **The third run** (the option ``curator.third_run``; 1.0: off): a start two
runs left open is run once more: met, it is ``preserved`` (met twice after one run that did not meet, or its first
valid run met); not met, it is unresolved (``met_once_in_three``: neither preserved nor lost, never a failure); with no
episode left for it, unresolved (``budget``).

**No held-back start** (register C-23). A task whose original met from one gate start gives one working start and
none to hold back; the registered rule lets such a gate pass ("at least one preserved start where any were drawn").
Its record says so (``readings.confirmation_empty``), the session is told so, and the label says that no start was
held back. With the option ``curator.confirmation_floor`` at 1 such a task is not gated.
Publication, adoption, regression and the inheritance of a state need ``verified``. ``insufficient`` is recorded with
its reason (``readings.verdict`` and ``readings.insufficient``; the stored outcome stays empty): it uses no repair,
rejects nothing and publishes nothing. Running out of episodes never gives positive evidence. A gate the round cannot
pay for is still recorded: refused before it opens, one experiment per copy with ``readings.phase`` ``not_started``,
``verdict`` ``insufficient``, ``insufficient`` ``budget`` and ``not_started`` (what it needed, what was left); a final
refused, on the experiment that awaits it (which keeps awaiting it). Nothing runs, nothing is charged, no state changes.

**The gate** (:meth:`Gate.open`, then :meth:`Gate.final`): G1 static (the draft and every copy, findings at once);
G2 on the working starts (no ``lost``, no ``not_tested``, at least one ``preserved``); G3, one working start with the
entry disabled (:func:`friday_one.curation.lift.disable`): if the copy still meets, the test could not have failed,
every row of the gate is ``not_tested`` and the gate does not pass; G5 for a skill, in every counted run (working and
confirmation) the planner selected it, opened its step, entered ``execute`` and confirmed every predicted effect;
G4 on the confirmation starts, after the session declares the draft final (no ``lost``, no ``not_tested``, at least
one ``preserved`` where held-back starts were drawn). Pass: the Host publishes the version (``provisional``). Fail:
the draft stays ``ready``; one repair is allowed (a new version, attempt 2, on the same starts); a second failure
rejects the version. Every experiment is registered with its statement and its starts before its first episode; the
eligibility runs of the original come before it and belong to the task, not to the experiment. A gate whose minimum
of episodes does not fit what is left of ``B_e`` is not started.

**Binding.** Each experiment is bound, before its first episode, to its version and its copy (``readings.bound``:
version, copy id, a digest of the copy); its first run of the copy binds the bundle hash the machine froze. A run of
another bundle counts for nothing (it is not ingested; its start is unresolved); a later phase whose frozen bundle
differs is not run. :meth:`Gate.final` reads only the experiment of the same version and copy; asked again, it gives
the recorded result and runs, writes and charges nothing. A source whose version already passed its gate is reused,
not run again; publishing is idempotent.

**Copies of other tasks** (controlled adoption, X3) are gated the same way in the same call; they give rows of grade
``controlled`` and independence ``other_task_curator`` and publish nothing.

**Host-only, zero tokens:** :meth:`Gate.regress` (a new version re-run on what the old one had shown, R_max pairs,
controlled first then natural, newest first, at least one per task), :meth:`Gate.reliance` (a later task's own
program with the entry disabled: the independent route), :meth:`Gate.sweep` (frozen programs and copies from starts
not on record, in the order of the index, while episodes are left; off in rc1: ``GateParams.sweeps`` is 0), and
:meth:`Gate.after_session` (reliance runs first, then at most ``sweeps`` sweeps).

Interfaces this module assumes of others (injected, so tests use stand-ins): ``episodes.formal(bundle, start,
purpose) -> (Run, Verdict)`` with ``bundle`` the directory :meth:`friday_one.curation.lift.Workshop.link` writes;
``Start`` objects with ``task``, ``seed`` and ``scene``; the store of :mod:`friday_one.curation.store`;
``ingest(run, verdict, **where)`` of the ledger for every run that counts.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one.curation import allocation, call_check, credit, disabled, gate_end, run_facts, same_control, source_copy
from friday_one.curation.copies_told import CopiesTold, label_of
from friday_one.curation.lift import Copy, Draft, FrozenProgram, Workshop, disable
from friday_one.curation.store import episode_runs

READINGS = ("preserved", "lost", "not_tested", "undetermined")
VERDICTS = ("verified", "failed", "insufficient")
# Why a phase failed: a valid run demonstrates it.
FAILURES = ("lost", "entry_not_entered", "not_selected", "step_not_opened", "execute_not_entered", "effects_not_confirmed", "sensitivity", source_copy.NOT_CARRYING)
# Why a phase is insufficient: nothing demonstrates a failure and the valid evidence is too little to verify.
INSUFFICIENT = ("budget", "invalid_repeat", "copy_mismatch", "entry_not_on_record", "planner_not_on_record", "invalid", "too_few_valid", "sensitivity_invalid",
                "no_valid_run", "not_met_then_met", "met_once_in_three", "entry_not_entered")
# The Host runs a regression that ended insufficient again at the start of a later round only for an entry that reads
# ``regression_owed`` (``stage_curate.Round.phase_host``): none of its versions is published, and no gate or adoption of it failed.
# Where an earlier version is published the entry is read by that one: the repaired version stays a draft and its
# regression is not run again. Never for these reasons, which a re-run of the same pairs cannot settle (Friday 1.0.1: the
# new version ran in none of the pairs that met).
REGRESSION_NOT_RUN_AGAIN = ("entry_not_entered",)
# What a start that settles nothing is called when it is why a phase is insufficient (Friday 1.0.1): by its kind.
OPEN_CODES = {"invalid": "no_valid_run", "undetermined": "not_met_then_met"}
OPEN_RULES = ("insufficient", "ignored")
# The purpose each kind of run is asked under. ``Episodes.formal`` knows two purposes; every run of a curation
# experiment is a check of a frozen bundle. A machine that registers purposes of its own passes them (``purposes``).
PURPOSES = {name: "frozen_check" for name in ("original", "copy", "disabled", "try", "regression", "reliance", "sweep")}
# What a session is told of a gate whose task gave no start to hold back (the registered rule lets it pass: "at least
# one preserved start where any were drawn"), so that no reader takes its working starts for a confirmation.
NO_START_HELD_BACK = "no start was held back: the working starts are all the evidence of this gate"

# What a session is told of the run with the entry disabled where its evaluation settled nothing (``curator.disabled_undetermined``);
# the record of the experiment holds which part was left open.
LEFT_OPEN = "the evaluation left the run with the entry disabled undetermined, so it shows nothing"


@dataclasses.dataclass(frozen=True)
class GateParams:
    """The registered parameters of the design (section 8): starts, repairs, regression pairs, ``n_ind``."""

    n_w: int = 3
    n_c: int = 3
    repairs: int = 1
    regression_max: int = 12
    n_ind: int = 2
    sweeps: int = 0  # sweeps after a session, at most; off in rc1
    working_min: int = 1  # preserved working starts G2 needs ("at least one preserved")
    confirmation_min: int = 1  # preserved held-back starts G4 needs where any were drawn ("at least 1")
    # Friday 1.0.1. A start that settles nothing (no valid run after its repeat; not met, then met): "insufficient", the
    # phase is not verified while one is open; "ignored", the rule as 1.0 coded it (such a start is passed over).
    open_starts: str = "insufficient"
    # An option (``curator.third_run``; 1.0: off): a start still open after two runs is run a third time.
    third_run: bool = False
    # An option (``curator.confirmation_floor``; 1.0: off): a gate needs a held-back start; a task whose original met
    # from one start only is not gated.
    confirmation_required: bool = False
    # Options of the allocation of episodes (:mod:`friday_one.curation.allocation`); the first value of each is 1.0's rule.
    rerun: str = "all"
    disabled_run: str = "each_version"
    skill_episodes: str = "round"
    # An option (``curator.disabled_undetermined``; 1.0: not_met): what a gate's or a regression's own run with the entry
    # disabled shows where the evaluation leaves it undetermined; ``no_outcome``: nothing (:meth:`Gate._disabled`).
    disabled_undetermined: str = "not_met"
    # An option (``curator.disabled_value``; 1.0: declared): what a function returns once its entry is disabled (:mod:`friday_one.curation.disabled`).
    disabled_value: str = disabled.DECLARED
    # An option (``curator.call_check``; 1.0: off): a copy no run of which can enter the entry, by its code, is not run.
    call_check: str = call_check.OFF
    # An option (``curator.gate_end``; 1.0: all): what is not run once a start, or the source copy, has decided.
    gate_end: str = gate_end.ALL
    # An option (``curator.credit``; 1.0: root): what a run in which the entry only answered a call is counted for. Written on
    # each experiment, where the states read it.
    credit: str = credit.ROOT


class Allowance:
    """The episodes of a round (``B_e``; what is left carries over, up to ``2 * B_e``). Counted, never exceeded.

    ``extra``: episodes beyond the round's own (``curator.skill_episodes`` ``allowance``), which only a run made while
    :meth:`allocated` has them ``opened`` can take, after the round's own; what is spent above ``limit`` came from them."""

    held, extra, opened, skills = 0, 0, False, 0

    def __init__(self, limit: int, spent: int = 0) -> None:
        if type(limit) is not int or limit < 0:
            raise ValueError("an allowance of episodes is a whole number, zero or more")
        self.limit, self.spent = limit, spent

    @classmethod
    def for_round(cls, b_e: int, carried: int = 0) -> Allowance:
        return cls(min(b_e + max(0, carried), 2 * b_e))

    def left(self) -> int:
        return max(0, self.limit + (self.extra if self.opened else 0) - self.spent - self.held)

    @contextlib.contextmanager
    def allocated(self, *, held: int = 0, opened: bool = False, skills: bool = False) -> Any:
        """While one gate runs: ``held`` episodes are not its to take, ``opened`` lets it take from ``extra``, and with
        ``skills`` what it takes is counted as spent for a waiting skill."""
        before, spent = (self.held, self.opened), self.spent
        self.held, self.opened = held, opened
        try:
            yield self
        finally:
            self.held, self.opened = before
            if skills and self.spent != spent:
                self.skills += self.spent - spent

    def take(self, n: int = 1) -> bool:
        if n > self.left():
            return False
        self.spent += n
        return True

    def state(self) -> dict[str, int]:
        return {"limit": self.limit, "spent": self.spent, "left": self.left(), **({"beyond_the_round": self.spent - self.limit} if self.spent > self.limit else {})}


class OutOfEpisodes(RuntimeError):
    """No episode was run: the round has none left, or the machine refused the run (its reason is the text)."""


class CopyMismatch(OutOfEpisodes):
    """No episode was run: the bundle frozen for the run is not the one its experiment is bound to."""


@dataclasses.dataclass(frozen=True)
class NotTheBoundCopy:
    """The verdict a run is read with when the bundle it ran is not the one its experiment is bound to: it counts for nothing."""

    ran: str | None = None
    bound: str | None = None
    valid: bool = False
    completed: bool | None = None
    principles: Mapping[str, str] = dataclasses.field(default_factory=dict)


def _hash_of(made: Any) -> str | None:
    value = made.get("bundle_hash") if isinstance(made, Mapping) else getattr(made, "bundle_hash", None)
    return str(value) if value else None


def copy_digest(copy: Copy) -> str:
    """The identity of a copy an experiment is bound to: its task, role, program, declaration and the drafts it rests on."""
    return hashlib.sha256(json.dumps([copy.task, copy.role, copy.program, copy.declaration or "", list(copy.drafts)]).encode("utf-8")).hexdigest()


@dataclasses.dataclass(frozen=True)
class Reading:
    """What the records of one run show of one entry. None: the records do not settle it."""

    entered: bool | None
    selected: bool | None = None
    step_opened: bool | None = None
    execute_entered: bool | None = None
    effects_confirmed: bool | None = None
    why: str = ""

    def planner_ok(self) -> bool | None:
        """True: selected, step opened, ``execute`` entered and every predicted effect confirmed; False: one of them is
        shown false; None: the records do not settle it."""
        parts = (self.selected, self.step_opened, self.execute_entered, self.effects_confirmed)
        if any(part is False for part in parts):
            return False
        return True if all(part is True for part in parts) else None

    def told(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass(frozen=True)
class Subject:
    """One copy a gate runs: the copy, the frozen original of its task, and whether it is the source task's mechanical copy."""

    copy: Copy
    original: FrozenProgram
    source: bool
    copy_id: str | None = None
    in_place: source_copy.InPlace | None = None  # an adapted copy that is the source copy (``curator.source_copy``; 1.0: none)

    @property
    def task(self) -> str:
        return self.copy.task


def met(verdict: Any) -> bool:
    """Completion and both principles met, by the registered verdict."""
    principles = dict(getattr(verdict, "principles", None) or {})
    return bool(getattr(verdict, "valid", False) and getattr(verdict, "completed", False) and principles and all(value == "met" for value in principles.values()))


def undecided(verdict: Any) -> str | None:
    """Why a valid run is neither one that met nor one that did not, or None where it is one of them: it was not said to have
    failed the task, no principle is ``violated``, and it did not meet (:func:`friday_one.curation.ledger.met_of` reads it as
    undetermined). An invalid run is not read here."""
    principles = dict(getattr(verdict, "principles", None) or {})
    if not getattr(verdict, "valid", False) or met(verdict) or getattr(verdict, "completed", False) is False or "violated" in principles.values():
        return None
    open_ = [*([] if getattr(verdict, "completed", None) else ["completion"]), *sorted(name for name, value in principles.items() if value != "met")]
    return f"the evaluation left undetermined: {', '.join(open_) or 'both principles'}"


def start_key(start: Any) -> str:
    """The name of a start in the store, as the ledger names it (:func:`friday_one.curation.adapter.start_key`):
    ``<task>/seed<seed>``, or ``<task>/case:<label>:<case>`` for a registered case."""
    from friday_one.curation.adapter import start_key as key

    return str(key(start))


def entered(reading: Reading, draft: Draft) -> bool | None:
    """Whether the entry ran in the run, by the rule of its kind (a skill: selected, step opened, ``execute`` entered)."""
    if draft.kind != "skill":
        return reading.entered
    parts = (reading.selected, reading.step_opened, reading.execute_entered)
    if all(part is True for part in parts):
        return True
    if any(part is False for part in parts):
        return False
    return None


def not_entered(reading: Reading, draft: Draft) -> str:
    """Which part of the entry's use a run shows false: for a skill the first of selection (another way ran: the
    task's own fallback), the step, ``execute``; for a function the entry itself."""
    if draft.kind == "skill":
        for part, code in (("selected", "not_selected"), ("step_opened", "step_not_opened"), ("execute_entered", "execute_not_entered")):
            if getattr(reading, part) is False:
                return code
    return "entry_not_entered"


class RecordReader:
    """The default reading of a run (:func:`friday_agent.reuse_account.read`): the public record's planner rows and the
    Host's record of calls, against the package in the bundle that ran. Assumes ``run.directory`` holds ``record.jsonl``
    and ``run.host_dir`` holds the record of calls and ``summary.json``."""

    def __call__(self, run: Any, bundle: Path, draft: Draft) -> Reading:
        from friday_agent import reuse_account, shared_calls
        from friday_agent.rows import read_rows

        host = Path(run.host_dir)
        summary = getattr(run, "summary", None) or (json.loads((host / "summary.json").read_text(encoding="utf-8")) if (host / "summary.json").is_file() else {})
        program = Path(((summary or {}).get("plan") or {}).get("program") or "")
        declaration = bundle / "skill_model.json"
        told = reuse_account.read(
            run=str(run.name), task=str(getattr(run.start, "task", "")), rows=read_rows(Path(run.directory), "record"), calls=shared_calls.read(host / shared_calls.FILE),
            summary=summary, package_dir=bundle / "package", declaration=declaration.read_text(encoding="utf-8") if declaration.is_file() else None,
            source=program.read_text(encoding="utf-8") if program.is_file() else None,
        )
        watch = told["watch"]
        if draft.kind != "skill":
            names = {item["function"] for item in told["components"]}
            if draft.root in names:
                return Reading(entered=True, why="the Host's record of calls holds an entry into it")
            if watch.get("record") and watch.get("on") and watch.get("complete"):
                return Reading(entered=False, why="the Host's record of calls, kept until the program ended, holds no entry into it")
            return Reading(entered=None, why="the record of calls does not settle it")
        mine = [item for item in told["executions"] if item["entry"] == draft.name]
        chosen = [item for item in told["selections"] if item["entry"] == draft.name]
        execute = [item for item in mine if item["entered"] == reuse_account.ENTERED[0]]
        effects = None if not execute else all(item["effect"] == reuse_account.EFFECTS[0] for item in execute)
        return Reading(
            entered=bool(execute) if mine else (False if watch.get("complete") else None), selected=bool(chosen), step_opened=bool(mine),
            execute_entered=True if execute else (False if mine and all(item["entered"] == reuse_account.ENTERED[1] for item in mine) else None),
            effects_confirmed=effects, why="; ".join(sorted({item["why"] for item in mine})) or "the planner opened no step of it",
        )


@dataclasses.dataclass
class StartReading:
    start: str
    set: str
    reading: str
    runs: list[str]
    met: bool | None
    entered: bool | None
    planner_ok: bool | None
    why: str
    failed: str | None = None  # the part of the entry's use a valid run showed false (a code of FAILURES)
    unresolved: str | None = None  # why a start settles nothing: budget | invalid_repeat | copy_mismatch | met_once_in_three
    open: str | None = None  # Friday 1.0.1: "invalid" (no valid run) or "undetermined" (not met, then met) when :func:`settle` reads the start as open
    invalid_runs: int = 0  # Friday 1.0.1: its runs that were not valid (never a failure, never a run that did not meet)
    other_copy_runs: int = 0  # Friday 1.0.1: its runs that were of another bundle than the one the experiment is bound to

    def told(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def _reading_of(told: Mapping[str, Any]) -> StartReading:
    """A start's reading as its experiment holds it."""
    return StartReading(**{field.name: told[field.name] for field in dataclasses.fields(StartReading) if field.name in told})


def settle(reading: StartReading, *, skill: bool) -> tuple[str, str]:
    """What one start counts for: ``preserved``, ``failed`` / ``insufficient`` with a code, or ``open`` (a start that
    settles nothing and is not unresolved by its record: no valid run after its repeat, ``invalid``; not met and then
    met, ``undetermined``). What an open start does to its phase is :func:`phase_verdict`'s ``open_starts``."""
    if reading.unresolved:
        return "insufficient", reading.unresolved
    if reading.reading == "lost":
        return "failed", "lost"
    if reading.reading == "not_tested":
        return "failed", reading.failed or "entry_not_entered"
    if reading.met is None:
        return "open", "invalid"
    if reading.entered is False:
        return "failed", reading.failed or "entry_not_entered"
    if reading.entered is None:
        return "insufficient", "entry_not_on_record"
    if skill and reading.met is True:
        if reading.planner_ok is False:
            return "failed", "effects_not_confirmed"
        if reading.planner_ok is None:
            return "insufficient", "planner_not_on_record"
    if reading.reading == "preserved":
        return "preserved", ""
    return "open", "undetermined"


def open_starts(readings: Sequence[StartReading], *, skill: bool) -> list[dict[str, str]]:
    """The starts of ``readings`` that settle nothing and are not unresolved by their record (:func:`settle` reads them
    ``open``), in the order given: ``{start, set, open}`` with ``open`` ``invalid`` or ``undetermined``."""
    found = []
    for item in readings:
        what, code = settle(item, skill=skill)
        if what == "open":
            found.append({"start": item.start, "set": item.set, "open": code})
    return found


def phase_verdict(readings: Sequence[StartReading], *, skill: bool, minimum: int, open_starts: str = "insufficient") -> tuple[str, str]:
    """The three outcomes of a phase (see the module's text): ``(verified, "")``, ``(failed, code)`` or
    ``(insufficient, code)``. ``minimum``: the preserved starts the phase needs.

    ``open_starts``: what a start that settles nothing does to a phase that has no failure, no unresolved start and
    its preserved starts. ``"insufficient"`` (Friday 1.0.1): the phase is insufficient, with the code of the first such
    start (``no_valid_run``, ``not_met_then_met``). ``"ignored"``: the rule as 1.0 coded it, the start is passed over."""
    if open_starts not in OPEN_RULES:
        raise ValueError(f"open_starts is one of {OPEN_RULES}")
    settled = [settle(item, skill=skill) for item in readings]
    failed = [code for what, code in settled if what == "failed"]
    if failed:
        return "failed", failed[0]
    short = [code for what, code in settled if what == "insufficient"]
    if short:
        return "insufficient", short[0]
    if sum(1 for what, _ in settled if what == "preserved") < minimum:
        return "insufficient", "too_few_valid" if any(item.met is not None for item in readings) else "invalid"
    left_open = [code for what, code in settled if what == "open"]
    if left_open and open_starts == "insufficient":
        return "insufficient", OPEN_CODES[left_open[0]]
    return "verified", ""


def _stored_outcome(verdict: str, code: str, phase: str) -> str | None:
    """The outcome an experiment's record keeps: ``passed`` (verified); ``failed:G2/G3/G4/G5`` (``failed`` for a
    regression); None for evidence that settles nothing (``readings.verdict`` is ``insufficient``, ``readings.insufficient``
    its reason)."""
    if verdict == "verified":
        return "passed"
    if verdict == "failed":
        if phase == "regression":
            return "failed"
        if code == "sensitivity":
            return "failed:G3"
        if code == "effects_not_confirmed":
            return "failed:G5"
        return "failed:G2" if phase == "working" else "failed:G4"
    return None


GOES_ON = ("open", "unread")
"""The values of ``curator.rerun`` under which an experiment left insufficient goes on with what it settled."""


def holds_a_valid_run(readings: Mapping[str, Any], *, skill: bool) -> bool:
    """Whether a start that ``readings`` (an experiment's) did not settle holds a valid run of the copy.

    ``curator.rerun: unread`` rests on it. The reading of a start is a function of its valid runs in their order; an
    invalid run, or a run that no episode was left for, is evidence of nothing. So an experiment may go on with the
    starts nothing was read from without changing what it reads: it is the experiment it would have been without the
    interruption. A start that valid runs left open (not met, then met; one run that did not meet and no valid repeat; a
    run that met with the entry's use not on record) is another matter: to run it alone is to draw its reading a second
    time while the settled starts are not put at risk again, which verifies an unreliable copy more often (what
    ``open`` does). Such a record does not go on: the further gate is a new experiment. So is it where the run with the
    entry disabled was left undetermined (``curator.disabled_undetermined``)."""
    if (readings.get("sensitivity") or {}).get("undetermined"):
        return True
    for set_ in ("working", "confirmation"):
        for told in readings.get(set_) or ():
            item = _reading_of(told)
            if settle(item, skill=skill)[0] != "preserved" and item.met is not None:
                return True
    return False


def _allocated(phase: Callable[..., Any]) -> Callable[..., Any]:
    """A phase of a gate, run with the episodes that are its to take (:meth:`Gate.allocation`)."""

    @functools.wraps(phase)
    def run(self: Gate, *, entry: str, version: str, draft: Draft, subjects: Sequence[Subject], **more: Any) -> Any:
        with self.allocation(entry, version, draft, subjects):
            return phase(self, entry=entry, version=version, draft=draft, subjects=subjects, **more)

    return run


class Gate:
    """The Host's experiments of a round. See the module's text.

    ``store``: :class:`friday_one.curation.store.Store`; ``episodes``: has ``formal``; ``workshop``: links bundles;
    ``allowance``: the round's episodes; ``pool(task)``: the gate pool of a task; ``scratch``: where bundles are
    written; ``reader(run, bundle, draft)``: what a run shows of an entry; ``ingest(run, verdict, *, bundle,
    program_role, task, experiment, set, disabled=())``: the ledger's ingest of a run
    (:func:`friday_one.curation.ledger.ingest_run` of a ``RunInput`` the machine makes of it); ``salt``: fixes the order
    of draws for the campaign; ``bundle_of(directory, purpose)``: what ``episodes.formal`` runs of a linked directory
    (the machine freezes it: ``session_dir``, ``label``, ``bundle_hash``).
    """

    def __init__(
        self, *, store: Any, episodes: Any, workshop: Workshop, allowance: Allowance, pool: Callable[[str], Sequence[Any]], scratch: Path | str,
        reader: Callable[[Any, Path, Draft], Reading] | None = None, ingest: Callable[..., Any] | None = None, params: GateParams = GateParams(),
        salt: str = "", purposes: Mapping[str, str] | None = None, bundle_of: Callable[[Path, str], Any] | None = None,
        under: Mapping[str, Any] | None = None, second_tasks: Callable[[Any, Mapping[str, Any]], Sequence[str]] = allocation.second_tasks,
        facts: Callable[..., Mapping[str, Any]] | None = None, replaced: Callable[[str, Any], bool] | None = None,
    ) -> None:
        self.store, self.episodes, self.workshop, self.allowance, self.pool = store, episodes, workshop, allowance, pool
        self.scratch = Path(scratch)
        self.reader = reader or RecordReader()
        self.facts = facts or run_facts.Reader()  # what the records of a counted run show beside its reading, for the Host's record
        self.ingest = ingest
        self.params = params
        self.salt = salt
        self.purposes = {**PURPOSES, **dict(purposes or {})}
        self.bundle_of = bundle_of or (lambda directory, _what: directory)
        self.settled: Callable[[dict[str, Any]], None] | None = None  # told each copy whose working starts are settled, as the answer will hold it
        self.ran: dict[str, dict[str, Any]] = {}  # run -> the bundle hash it ran, and whether it is another than the one bound
        self.taken: list[dict[str, Any]] = []  # every run asked for and given, in order: ``{run, start, purpose, reused}`` (``run`` None: charged and not scored)
        self.under, self.under_digest = dict(under or {}), allocation.under_digest(under)  # the evaluator and environment its kept runs are of
        self.second_tasks = second_tasks  # the tasks a skill could be verified in: what makes it a waiting skill
        self.replaced = replaced  # ``transfer.adoption``: whether a task's original is a copy put in its place (:meth:`split`); None (1.0): no program is replaced

    # ------------------------------------------------------------------------------------------ whose the episodes are
    def allocation(self, entry: str, version: str, draft: Draft, subjects: Sequence[Subject]) -> Any:
        """The round's episodes as one gate may take them (``curator.skill_episodes``; the rules are
        :mod:`friday_one.curation.allocation`'s). ``round`` (1.0): all that are left, in the order the gates come."""
        mode, skill = self.params.skill_episodes, draft.kind == "skill"
        if mode == "allowance" and skill:
            return self.allowance.allocated(opened=self.may_take_extra(entry))
        if mode == "reserve" and skill:
            return self.allowance.allocated(skills=entry in allocation.waiting_skills(self.store, self.second_tasks))
        if mode == "reserve" and any(item.source and self._passed_source(entry, version, item.task) is None for item in subjects):
            return self.allowance.allocated(held=self.reserved())
        return contextlib.nullcontext()

    def reserved(self) -> int:
        """The episodes a component's source gate may not take now: one gate with its originals on file, less what the
        round spent on waiting skills already; 0 while no skill waits, and under every other rule."""
        if self.params.skill_episodes != "reserve" or not allocation.waiting_skills(self.store, self.second_tasks):
            return 0
        return max(0, self.params.n_w + self.params.n_c + 1 - int(self.allowance.skills))

    def may_take_extra(self, entry: str) -> bool:
        """Whether a gate of the skill ``entry`` may take episodes beyond the round's: it has a possible second task and
        is not verified yet."""
        from friday_one.curation import states

        return bool(self.second_tasks(self.store, self.store.entry(entry))) and states.derive_entry(self.store, entry).state not in states.VERIFIED

    def allocation_told(self) -> dict[str, Any]:
        """What the budget of the worklist says of it: nothing under the rule of 1.0."""
        if self.params.skill_episodes == "reserve":
            return {"reserved_for_a_skill": {"episodes": self.reserved(), "what": allocation.RESERVED}}
        if self.params.skill_episodes == "allowance":
            return {"beyond_the_round": {"episodes": self.allowance.limit + self.allowance.extra - max(self.allowance.spent, self.allowance.limit), "what": allocation.ALLOWED}}
        return {}

    def fits(self, first: int, total: int, *, skill: bool, entry: str | None) -> bool:
        """Whether a source gate of ``first`` episodes and what follows it, ``total`` in all, fit what the item may take."""
        left = self.allowance.left()
        if self.params.skill_episodes == "allowance" and skill and entry is not None and self.may_take_extra(entry):
            left = self.allowance.limit + self.allowance.extra - self.allowance.spent
        return total <= left and (skill or first <= max(0, left - self.reserved()))

    # ------------------------------------------------------------------------------------------ files and runs
    def _originals_path(self) -> Path:
        return Path(self.store.dir) / "gate" / "originals.json"

    def _originals(self) -> dict[str, dict[str, Any]]:
        path = self._originals_path()
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def _original_key(self, task: str, bundle: str) -> str:
        """What a kept run of an original is kept by: its task, its program bundle and, in a campaign, the evaluator and
        the environment it was read and made under (1.0 kept the first two only: a store continued under another
        evaluator took the readings of the earlier one for its own)."""
        return f"{task}|{bundle}" + (f"|{self.under_digest}" if self.under_digest else "")

    def _of_this(self, key: str, task: str, bundle: str | None) -> bool:
        parts = key.split("|")
        return parts[0] == task and (bundle is None or parts[1:2] == [bundle]) and (parts[2] if len(parts) > 2 else None) == self.under_digest

    def kept_originals(self, task: str, bundle: str | None = None) -> dict[str, dict[str, Any]]:
        """The readings on file of the task's original (of any of its bundles when none is named) that count here."""
        return {start: told for key, readings in self._originals().items() if self._of_this(key, task, bundle) for start, told in readings.items()}

    def eligible_on_record(self, task: str, bundle: str | None = None) -> set[str]:
        """The starts the store holds as eligible, without those whose only readings on file are of another program,
        evaluator or environment."""
        kept = self.kept_originals(task, bundle)
        others = {start for key, readings in self._originals().items() if key.split("|", 1)[0] == task and not self._of_this(key, task, bundle) for start in readings}
        return {start for start in self.store.eligible_starts(task) if start not in others or (kept.get(start) or {}).get("met") is True}

    def _keep_original(self, task: str, bundle: str, key: str, told: Mapping[str, Any]) -> None:
        found = self._originals()
        found.setdefault(self._original_key(task, bundle), {})[key] = {**dict(told), **({"under": self.under} if self.under else {})}
        path = self._originals_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(".originals.json.tmp")
        temporary.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(temporary, path)

    def _bundle_dir(self, what: str) -> Path:
        self.scratch.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=f"{what}-", dir=self.scratch)) / "bundle"

    def _link(self, program: FrozenProgram | Copy, drafts: Sequence[Draft], what: str, *, library: Path | None = None) -> Path:
        if isinstance(program, FrozenProgram) and not drafts and library is None and program.directory is not None:
            return Path(program.directory)  # the frozen bundle itself
        made = self.workshop.link(program, self._bundle_dir(what), library=library, drafts=drafts)
        if made["findings"]:
            raise ValueError("the bundle cannot run: " + "; ".join(made["findings"]))
        return Path(made["path"])

    def _run(self, bundle: Path, start: Any, purpose: str, *, ingest: Mapping[str, Any] | None = None, bind: dict[str, Any] | None = None) -> tuple[Any, Any]:
        """One formal run of a linked directory. ``bundle_of`` makes of the directory what ``episodes.formal`` runs (the
        machine freezes it); a run the machine refuses is no episode and is not charged.

        ``bind``: the experiment's binding. A frozen bundle other than its ``bundle_hash`` is not run (:class:`CopyMismatch`);
        the first run of a binding without one sets it. A run that reports another bundle than the one frozen for it (or
        bound) is read as :class:`NotTheBoundCopy` and is not ingested."""
        made = self.bundle_of(bundle, purpose)
        frozen, expected = _hash_of(made), (bind or {}).get("bundle_hash")
        if expected and frozen and frozen != expected:
            raise CopyMismatch(f"the bundle frozen for this run ({frozen[:12]}) is not the one the experiment is bound to ({str(expected)[:12]})")
        if not self.allowance.take(1):
            raise OutOfEpisodes("the round has no episode left")
        charged = self.allowance.spent
        try:
            run, verdict = self.episodes.formal(made, start, self.purposes[purpose])
        except Exception as refused:  # noqa: BLE001 - the machine's refusal (EpisodeRefused) or its failure
            if type(refused).__name__ != "ScoringIncomplete":  # a run that ran and is not scored yet stays charged
                self.allowance.spent -= 1
            else:
                self.taken.append({"run": None, "start": start_key(start), "purpose": purpose, "reused": False})
            raise OutOfEpisodes(f"the machine did not run it or has not scored it: {refused}") from refused
        self.taken.append({"run": str(run.name), "start": start_key(start), "purpose": purpose, "reused": self.allowance.spent < charged})  # reused: a control on file, its episode given back
        ran, wanted = _hash_of(getattr(run, "summary", None) or {}), expected or frozen
        mismatch = bool(wanted and ran and ran != wanted)
        self.ran[str(run.name)] = {"bundle_hash": ran or frozen, "mismatch": mismatch}
        if mismatch:
            return run, NotTheBoundCopy(ran=ran, bound=wanted)
        if bind is not None and not bind.get("bundle_hash") and (ran or frozen):
            bind["bundle_hash"] = ran or frozen
        if self.ingest is not None and ingest is not None:
            self.ingest(run, verdict, bundle=bundle, **dict(ingest))
        return run, verdict

    def _took(self, since: int, *, phase: str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """What an experiment took since ``since`` (a length of ``self.taken``): the runs its record names and what they cost.

        Every run it was charged for is named, also one whose start settled nothing because a later run of that start was
        refused; the count is the count of these runs. ``phase``: the phase of a gate (a copy's runs are of its set)."""
        taken = [item for item in self.taken[since:] if item["purpose"] != "original"]
        runs = [{"run": item["run"], "start": item["start"], "set": (phase or "working") if item["purpose"] == "copy" else item["purpose"], **({"reused": True} if item["reused"] else {})}
                for item in taken if item["run"] is not None]
        unscored = sum(1 for item in taken if item["run"] is None)
        episodes = len(episode_runs(runs)) + unscored  # the store's own count
        return runs, {"episodes": episodes, **({"episodes_unscored": unscored} if unscored else {}), **({"episodes_by_phase": {phase: episodes}} if phase else {})}

    @contextlib.contextmanager
    def _charged_to(self, xid: str) -> Any:
        """The runs of a Host experiment that is recorded once: when one is refused, those before it are kept on its record."""
        since = len(self.taken)
        try:
            yield since
        except OutOfEpisodes:
            runs, costs = self._took(since)
            if costs["episodes"]:
                self.store.record_experiment(xid, runs=runs, costs=costs, by="host")
            raise

    @staticmethod
    def _kinds(tries: Sequence[tuple[Any, Any]]) -> list[str]:
        """Each run of a start as what it is: ``other`` (a run of another bundle than the one bound), ``invalid``, ``met``
        or ``not_met`` (a valid run that did not meet). An invalid run is never a run that did not meet."""
        kinds = []
        for _, verdict in tries:
            if isinstance(verdict, NotTheBoundCopy):
                kinds.append("other")
            elif not getattr(verdict, "valid", False):
                kinds.append("invalid")
            else:
                kinds.append("met" if met(verdict) else "not_met")
        return kinds

    def _tries(self, bundle: Path, start: Any, purpose: str, *, ingest: Mapping[str, Any] | None, bind: dict[str, Any] | None = None) -> tuple[list[tuple[Any, Any]], bool]:
        """A run, and its one repeat when it did not meet. With ``params.third_run`` a start that two runs left open (no
        valid run; or not met, then met) is run a third time. The flag: a further run was owed and no episode was left
        for it."""
        tries = [self._run(bundle, start, purpose, ingest=ingest, bind=bind)]
        if met(tries[0][1]):
            return tries, False
        if self.allowance.left() < 1:
            return tries, True
        tries.append(self._run(bundle, start, purpose, ingest=ingest, bind=bind))
        if not self.params.third_run or self._kinds(tries) not in (["invalid", "invalid"], ["not_met", "met"]):
            return tries, False
        if self.allowance.left() < 1:
            return tries, True
        tries.append(self._run(bundle, start, purpose, ingest=ingest, bind=bind))
        return tries, False

    def _pattern(self, tries: Sequence[tuple[Any, Any]], short: bool) -> dict[str, Any]:
        """The registered reading of a start's runs, before the entry is read: ``reading`` (preserved | undetermined | lost),
        ``met``, ``at`` (the run whose reading of the entry counts), ``unresolved`` and ``why``; and what the runs were
        (``invalid``, ``other``: how many were not valid, how many of another bundle).

        The reading is made of the **valid runs of the bound copy**, in their order (Friday 1.0.1): an invalid run is
        never a failure and never a run that did not meet, so an invalid run followed by a run that met is one valid
        run that met (1.0 read it "did not meet, and met when it was run again"). A start with a run of another bundle
        is unresolved whatever its other runs gave. The first valid run met: ``preserved``. Not met, then not met:
        ``lost``. Not met, then met: ``undetermined``, and open (:func:`settle`); with a third run, met again:
        ``preserved``; not met again: unresolved (``met_once_in_three``: neither preserved nor lost). One valid run
        that did not meet and no valid repeat, or no episode for a run that was owed: unresolved. No valid run:
        ``undetermined``, and open."""
        kinds = self._kinds(tries)
        other, invalid = kinds.count("other"), kinds.count("invalid")
        valid = [index for index, kind in enumerate(kinds) if kind in ("met", "not_met")]
        seen = [kinds[index] for index in valid]
        told = {"invalid": invalid, "other": other}
        if other:
            return {**told, "reading": "undetermined", "met": (seen[0] == "met") if seen else None, "at": valid[0] if seen and not short else None, "unresolved": "copy_mismatch",
                    "why": "the run was not of the copy this experiment is bound to" if not seen else "a run from this start was not of the copy this experiment is bound to"}
        if not seen:
            if short:
                return {**told, "reading": "undetermined", "met": None, "at": None, "unresolved": "budget", "why": "the copy did not meet and no episode was left to repeat it"}
            return {**told, "reading": "undetermined", "met": None, "at": None, "unresolved": None, "why": "no valid run of the copy"}
        if seen[0] == "met":
            return {**told, "reading": "preserved", "met": True, "at": valid[0], "unresolved": None, "why": ""}
        if len(seen) == 1:
            if short:
                return {**told, "reading": "undetermined", "met": False, "at": None, "unresolved": "budget", "why": "the copy did not meet and no episode was left to repeat it"}
            return {**told, "reading": "undetermined", "met": False, "at": valid[0], "unresolved": "invalid_repeat",
                    "why": "the copy did not meet, and the run that repeated it was not valid"}
        if seen[1] == "not_met":
            return {**told, "reading": "lost", "met": False, "at": valid[1], "unresolved": None, "why": "the copy did not meet, twice, where the original met"}
        if len(seen) == 2:
            if short:
                return {**told, "reading": "undetermined", "met": True, "at": valid[1], "unresolved": "budget",
                        "why": "the copy did not meet, met when it was run again, and no episode was left for the third run"}
            return {**told, "reading": "undetermined", "met": True, "at": valid[1], "unresolved": None, "why": "the copy did not meet, and met when it was run again"}
        if seen[2] == "met":
            return {**told, "reading": "preserved", "met": True, "at": valid[2], "unresolved": None, "why": "the copy did not meet once and met twice where the original met"}
        return {**told, "reading": "undetermined", "met": False, "at": valid[2], "unresolved": "met_once_in_three",
                "why": "the copy met once in three runs: neither preserved nor lost"}

    # ------------------------------------------------------------------------------------------ starts
    def order(self, task: str) -> list[Any]:
        """The task's pool in the Host's fixed order of draws."""
        return sorted(self.pool(task), key=lambda start: hashlib.sha256(f"{self.salt}|{task}|{start_key(start)}".encode("utf-8")).hexdigest())

    def eligibility(self, task: str, original: FrozenProgram, need: int, *, run: bool = True) -> dict[str, Any]:
        """The eligible starts of a task in draw order, running the original where nothing is on record (while ``run``).

        ``exhausted``: the pool was gone through; ``unknown``: starts in the order before ``need`` eligible ones are
        found that have no reading and were not run (no episode left, or ``run`` False).
        """
        bundle = original.bundle or hashlib.sha256(original.program.encode("utf-8")).hexdigest()
        known = self.kept_originals(task, bundle)
        on_record = self.eligible_on_record(task, bundle)
        eligible: list[Any] = []
        unknown: list[str] = []
        ran: list[dict[str, Any]] = []
        order = self.order(task)
        for start in order:
            if len(eligible) >= need:
                break
            key = start_key(start)
            if key in on_record or (known.get(key) or {}).get("met") is True:
                eligible.append(start)
                continue
            if key in known:
                continue
            if not run or self.allowance.left() < 1:
                unknown.append(key)
                continue
            where = {"program_role": "own_frozen", "task": task, "experiment": None, "set": "original"}
            try:
                first, verdict = self._run(self._link(original, [], "original"), start, "original", ingest=where)
                runs = [first]
                if not getattr(verdict, "valid", False) and self.allowance.left() >= 1:
                    again, verdict = self._run(self._link(original, [], "original"), start, "original", ingest=where)
                    runs.append(again)
            except OutOfEpisodes:
                unknown.append(key)
                break
            told = {"met": met(verdict) if getattr(verdict, "valid", False) else None, "runs": [str(item.name) for item in runs]}
            ran.append({"start": key, **told})
            if told["met"] is not None:
                self._keep_original(task, bundle, key, told)
                known[key] = told
            if told["met"]:
                eligible.append(start)
        keys = [start_key(start) for start in eligible]
        if set(keys) - on_record:
            ordered = [start_key(item) for item in order]
            self.store.put_eligible_starts(task, [key for key in ordered if key in on_record or key in keys] + sorted(on_record - set(ordered)), by="host")
        exhausted = not unknown and len(eligible) < need
        return {"eligible": eligible, "keys": keys, "unknown": unknown, "exhausted": exhausted, "original_runs": ran}

    def split(self, task: str, original: FrozenProgram, *, run: bool = True, used: Sequence[str] = (), working: Sequence[str] | None = None) -> dict[str, Any]:
        """The working and confirmation starts of a task, or why there are none yet (see the module's text).

        ``used``: confirmation starts an earlier gate of the entry on this task ran (a repair is confirmed on others where
        the pool has them); ``working``: that gate's working starts, which a repair keeps. ``reused``: the starts of
        ``used`` the confirmation set holds again because the pool had too few others."""
        used = [key for key in dict.fromkeys(used)]
        need = self.params.n_w + self.params.n_c + len(used)
        found = self.eligibility(task, original, need, run=run)
        eligible = found["eligible"]
        if len(eligible) < need and not found["exhausted"]:
            return {"ready": False, "why": "not every start needed has been read; the round has no episode left to run the original", **found}
        count = len(eligible)
        if count == 0:
            return {"ready": False, "why": "the frozen original met from none of the task's gate starts", "working": [], "confirmation": [], **found}
        if count == 1 and self.params.confirmation_required:
            return {"ready": False, "why": "the frozen original met from one of the task's gate starts only: no start can be held back", "working": [], "confirmation": [], **found}
        if self.replaced is not None and self.replaced(task, original):
            # ``transfer.adoption``. The original is the copy that took the task's place: another program than the earlier gates of
            # the task read, which need not meet from the starts they took. Every division of its starts goes by these lines: a
            # later gate of an entry, the first gate of another entry (``working`` None) and a try. The working starts of the
            # entry's earlier gate that it meets from are kept, as many as a first gate takes (one eligible start is left to hold
            # back), and the others are drawn from the starts no experiment of the task has held back, a first gate's all of them:
            # a start held back from the Curator never becomes one it is told of.
            # A start whose runs a session has read (``shown``: a working start of an experiment of the task) is taken for a
            # working start before one it has not, and held back only after every other: where it stands among the held-back
            # starts the record names it (``shown_before``), and it is none that a campaign's floor asks for.
            most = min(self.params.n_w, count - 1) if count > 1 else 1
            told = [item for item in self.store.experiments() if item.get("task") == task]
            hidden = {key for item in told for key in (item.get("starts") or {}).get("confirmation") or ()}
            shown = {key for item in told for key in (item.get("starts") or {}).get("working") or ()}
            kept = [start for start in eligible if start_key(start) in set(working or ())][:most]
            kept += sorted((start for start in eligible if start not in kept and start_key(start) not in hidden), key=lambda start: start_key(start) not in shown)[:most - len(kept)]
            if not kept:
                return {"ready": False, "why": "the frozen original meets now from no gate start of the task but starts that were held back: none is left for a working start",
                        "working": [], "confirmation": [], **found}
            rest = sorted((start for start in eligible if start not in kept), key=lambda start: (start_key(start) in shown, start_key(start) in set(used)))
            confirmation = rest[:min(self.params.n_c, len(rest))]
            before = [start_key(start) for start in confirmation if start_key(start) in shown]
            if self.params.confirmation_required and len(before) == len(confirmation):
                return {"ready": False, "why": "of the task's gate starts the frozen original meets from now, each one left to hold back is a start whose runs a session has read: "
                                               "no start is held back", "working": [], "confirmation": [], **found}
            return {"ready": True, "working": kept, "confirmation": confirmation, "reused": [start_key(start) for start in confirmation if start_key(start) in set(used)],
                    "shown_before": before, **found}
        if working:
            kept = [start for start in eligible if start_key(start) in set(working)]
        else:
            kept = eligible[:min(self.params.n_w, count - 1) if count > 1 else 1]
        rest = [start for start in eligible if start not in kept]
        if not used:
            confirmation = rest[:min(self.params.n_c, len(rest))]
            return {"ready": True, "working": kept, "confirmation": confirmation, "reused": [], **found}
        fresh = [start for start in rest if start_key(start) not in set(used)]
        again = [start for start in rest if start_key(start) in set(used)]
        size = min(self.params.n_c, len(rest))
        confirmation = fresh[:size] + again[:max(0, size - len(fresh))]
        return {"ready": True, "working": kept, "confirmation": confirmation, "reused": [start_key(start) for start in confirmation if start_key(start) in set(used)], **found}

    def earlier(self, entry: str, task: str) -> tuple[list[str], list[str] | None]:
        """The confirmation starts earlier gates of ``entry`` on ``task`` ran, and the working starts of the last of them."""
        done = [told for told in self.store.experiments() if told["kind"] in ("gate", "adoption") and told["entry"] == entry and told["task"] == task
                and ((told.get("readings") or {}).get("phase") == "done" or "confirmation" in (told.get("readings") or {}))]
        used = [key for told in done for key in told["starts"]["confirmation"] if key not in gate_end.unspent(told)]
        return used, (list(done[-1]["starts"]["working"]) if done else None)

    # ------------------------------------------------------------------------------------------ one start of a copy
    def read_start(self, subject: Subject, drafts: Sequence[Draft], draft: Draft, start: Any, set_: str, *, xid: str | None, count: bool = True,
                   bind: dict[str, Any] | None = None, facts: dict[str, Any] | None = None, purpose: str | None = None) -> StartReading:
        """C1 ``read_start`` for one item: the copy run, a lost run repeated once before it counts. ``bind``: the
        experiment's binding (a run of another bundle counts for nothing). ``facts``: takes, by run, what the records of
        each valid run show beside its reading (:mod:`friday_one.curation.run_facts`), for the Host's record.
        ``purpose``: a key of ``purposes`` other than the set's own (a caller that registered one; ``friday_one.inquiry``)."""
        bundle = self._link(subject.copy, drafts, set_)
        where = {"program_role": subject.copy.role, "task": subject.task, "experiment": xid, "set": set_} if count else None
        tries, short = self._tries(bundle, start, purpose or ("copy" if set_ != "try" else "try"), ingest=where, bind=bind)
        runs = [str(run.name) for run, _ in tries]
        told = self._pattern(tries, short)
        if facts is not None:
            facts.update(self._facts_of(subject, bundle, draft, start, tries))
        skill = draft.kind == "skill"
        counts = {"invalid_runs": told["invalid"], "other_copy_runs": told["other"]}

        def read(reading: StartReading) -> StartReading:
            if subject.in_place is not None:
                reading = subject.in_place.read(reading, [run for (run, _), kind in zip(tries, self._kinds(tries), strict=True) if kind in ("met", "not_met")], self._original_run(subject, start))
            what, code = settle(reading, skill=skill)
            return dataclasses.replace(reading, open=code if what == "open" else None)

        if told["at"] is None:
            return read(StartReading(start_key(start), set_, told["reading"], runs, told["met"], None, None, told["why"], unresolved=told["unresolved"], **counts))
        run, _ = tries[told["at"]]
        reading = self.reader(run, bundle, draft)
        state = entered(reading, draft)
        planner = reading.planner_ok() if skill else None
        failed = not_entered(reading, draft) if state is False else None
        if told["reading"] == "preserved":
            name = "preserved" if state is True else "not_tested" if state is False else "undetermined"
            why = {"preserved": told["why"] or "the copy met where the original met", "not_tested": "the copy met and the entry did not run",
                   "undetermined": "the copy met; whether the entry ran is not on record"}[name]
            return read(StartReading(start_key(start), set_, name, runs, True, state, planner, why, failed=failed, **counts))
        if told["reading"] == "lost":
            return read(StartReading(start_key(start), set_, "not_tested" if state is False else "lost", runs, False, state, planner,
                                     told["why"] + (" (the entry did not run)" if state is False else ""), failed=failed, **counts))
        return read(StartReading(start_key(start), set_, told["reading"], runs, told["met"], state, planner, told["why"], failed=failed, unresolved=told["unresolved"], **counts))

    # ------------------------------------------------------------------------------------------ rows and records
    def _rows(self, xid: str, entry: str, version: str, subject: Subject, readings: Sequence[StartReading], *, sensitivity_failed: bool = False) -> list[str]:
        """One ``replaces(<task>)`` row per start (:func:`friday_one.curation.ledger.add_pair`, which also opens the
        conflict of a lost pair). With the sensitivity check failed every row reads ``not_tested``."""
        from friday_one.curation import ledger

        originals = self.kept_originals(subject.task, subject.original.bundle or hashlib.sha256(subject.original.program.encode("utf-8")).hexdigest())
        written = []
        for item in readings:
            reading = "not_tested" if sensitivity_failed else item.reading
            unlaid = None if subject.in_place is None else subject.in_place.attribution(reading, item.runs, held_back=item.set == "confirmation")
            before = (originals.get(item.start) or {}).get("runs") or []
            written.append(ledger.add_pair(
                self.store, entry=entry, version=version, task=subject.task, start=item.start, run_original=before[-1] if before else None, run_copy=item.runs[-1],
                reading="undetermined" if unlaid else reading, experiment=xid, program_role=subject.copy.role, program=subject.copy_id or subject.copy.task, set=item.set,
                detail={"why": "the copy still met with the entry disabled: the test could not have failed" if sensitivity_failed else item.why,
                        "runs": list(item.runs), "met": item.met, "entered": item.entered, "planner_ok": item.planner_ok,
                        **({"unresolved": item.unresolved} if item.unresolved else {}), **({"failed": item.failed} if item.failed else {}),
                        **({"open": item.open} if item.open else {}), **({"invalid_runs": item.invalid_runs} if item.invalid_runs else {}),
                        **({"attribution": unlaid} if unlaid else {})},
            ))
        return written

    def attempts(self, entry: str, task: str) -> int:
        """Gates of ``entry`` on ``task`` that failed after episodes ran (any version; a static failure, G1, ran none and
        uses no attempt): a repair makes the next one attempt 2. The count :func:`friday_one.curation.states.derive_entry` reads too."""
        from friday_one.curation import states

        return states.failed_gates(self.store.experiments(), entry)[task]

    def minimum(self, subjects: Sequence[Subject], splits: Mapping[str, Mapping[str, Any]]) -> int:
        """The fewest episodes a gate takes: every working and confirmation start once, and one disabled run per copy."""
        return sum(len(splits[item.task]["working"]) + len(splits[item.task]["confirmation"]) + 1 for item in subjects)

    # ------------------------------------------------------------------------------------------ what a record already decides
    def goes_on(self, entry: str, version: str, task: str, subject: Subject | None = None, *, kinds: Sequence[str] = ("gate", "adoption")) -> dict[str, Any] | None:
        """The gate of ``version`` on ``task`` that a further one goes on with (``curator.rerun`` ``open`` or ``unread``):
        the last one, while it has no outcome, ran something and was read under this evaluator and environment. None
        under ``all`` (1.0), where every further gate is a new one; and after a run of another bundle, which no re-run
        mends. Under ``unread`` also None when a start it did not settle holds a valid run (:func:`holds_a_valid_run`):
        a start is run alone only when nothing was read from it, so that no reading is drawn a second time."""
        if self.params.rerun not in GOES_ON:
            return None
        found = [told for told in self.store.experiments() if told["kind"] in kinds and told["entry"] == entry and told["version"] == version and told["task"] == task
                 and (subject is None or self._bound(told, version, subject))]  # a copy goes on with its own experiment, whatever another copy of its task ran since
        last = found[-1] if found else None
        readings = (last or {}).get("readings") or {}
        if last is None or last.get("outcome") is not None or not last["runs"] or readings.get("insufficient") == "copy_mismatch":
            return None
        if (readings.get("rules") or {}).get("under") != self.under_digest:
            return None
        if self.params.rerun == "unread" and holds_a_valid_run(readings, skill=self.store.entry(entry)["kind"] == "skill"):
            return None
        return last

    def stands(self, record: Mapping[str, Any] | None, set_: str, *, skill: bool) -> dict[str, StartReading]:
        """The starts of a phase that ``record`` settles, by their key: they are not run again."""
        if self.params.rerun not in GOES_ON or record is None:
            return {}
        told = [_reading_of(item) for item in (record.get("readings") or {}).get(set_) or ()]
        return {item.start: item for item in told if settle(item, skill=skill)[0] == "preserved"}

    def owed_by(self, record: Mapping[str, Any], *, skill: bool) -> dict[str, int]:
        """The episodes an experiment that goes on still takes, each start run once: by phase."""
        starts, sensitivity = record["starts"], (record.get("readings") or {}).get("sensitivity") or {}
        return {"working": len(starts["working"]) - len(self.stands(record, "working", skill=skill)), "disabled": 0 if sensitivity.get("met") is False else 1,
                "confirmation": len(starts["confirmation"]) - len(self.stands(record, "confirmation", skill=skill))}

    # ------------------------------------------------------------------------------------------ the gate
    @_allocated
    def open(self, *, entry: str, version: str, draft: Draft, subjects: Sequence[Subject], statement: str, by: str = "curator",
             static: Sequence[str] = ()) -> dict[str, Any]:
        """G1, then the working phase of every copy (G2, G3, G5). Returns what the session may see: per working start;
        no confirmation start, run or reading."""
        subjects = gate_end.source_first(self.params.gate_end, subjects)
        told, asked = CopiesTold(subjects, settled=self.settled), subjects  # a report a copy: a call may have two copies of one task
        reused = {item.task: self._passed_source(entry, version, item.task) for item in subjects if item.source}
        for item in subjects:
            if item.source and (record := reused[item.task]) is not None:  # the version already passed its source gate there: reused, not run again
                self._publish_owed(entry, version, record)
                told.put(item, {"outcome": "passed", "reused": record["id"]})
        subjects = [item for item in subjects if not (item.source and reused.get(item.task) is not None)]
        findings = [*static, *(f"{label_of(item, asked)}: {text}" for item in subjects for text in item.copy.findings)]
        sources = [item for item in subjects if item.source]
        if len(sources) > 1:
            findings.append("a gate has one mechanical copy of the entry's source")
        if not subjects and not told:
            findings.append("a gate runs at least one copy")
        attempts = {item.task: self.attempts(entry, item.task) for item in subjects}
        over = sorted(task for task, failed in attempts.items() if failed > self.params.repairs)
        if over:
            return {"outcome": "refused", "why": f"the gate has failed {self.params.repairs + 1} times on {', '.join(over)}: no further repair", "experiments": []}
        xids: list[str] = []
        if findings:
            for item in subjects:
                record = self.store.register_experiment({"kind": "gate" if item.source else "adoption", "entry": entry, "version": version, "task": item.task, "statement": statement,
                                                         "copies": [item.copy_id] if item.copy_id else [], "starts": {"working": [], "confirmation": []},
                                                         "attempt": attempts[item.task] + 1}, by=by)
                self.store.record_experiment(record["id"], outcome="failed:G1", readings={"G1": list(findings)}, by="host")
                xids.append(record["id"])
            return {"outcome": "failed:G1", "findings": list(findings), "experiments": xids}
        read = [call_check.of_copy(self.workshop, item.copy, draft, [draft]) for item in subjects] if self.params.call_check == call_check.PROVEN else []
        if any(item.shut for item in read):
            return call_check.refuse(self.store, read, subjects, entry=entry, version=version, statement=statement, by=by, episodes_left=self.allowance.left())
        unfit = call_check.notes(read, subjects) if read else []
        skill = draft.kind == "skill"
        going_on = {n: record for n, item in enumerate(subjects) if (record := self.goes_on(entry, version, item.task, item)) is not None}  # by copy, not by task
        owed = sum(sum(self.owed_by(record, skill=skill).values()) for record in going_on.values())
        every, subjects = subjects, [item for n, item in enumerate(subjects) if n not in going_on]
        splits = {}
        for item in subjects:
            used, working = self.earlier(entry, item.task)
            splits[item.task] = self.split(item.task, item.original, used=used, working=working)
        waiting = {task: told["why"] for task, told in splits.items() if not told["ready"]}
        if waiting:
            if any(splits[task].get("unknown") for task in waiting):  # starts left unread for want of episodes
                self._not_started(entry, version, subjects, splits, statement, attempts, by=by, needed=None)
            return {"outcome": "not_started", "why": waiting, "experiments": [], "episodes_left": self.allowance.left()}
        needed = self.minimum(subjects, splits) + owed
        if self.allowance.left() < needed:
            self._not_started(entry, version, subjects, splits, statement, attempts, by=by, needed=needed)
            return {"outcome": "not_started:budget", "why": f"the gate takes at least {needed} episodes and {self.allowance.left()} are left", "experiments": []}
        for n, item in enumerate(every):
            before = going_on.get(n)
            if (failed := self._failed_source(entry, version, every)) is not None and not item.source:
                xid = None if before is not None else self._not_owed(entry, version, item, statement, failed, by=by)
                xids.extend([xid] if xid else [])
                told.put(item, {"outcome": gate_end.NOT_STARTED, "why": gate_end.WHY_NOT}, experiment=xid)
                continue
            if item.in_place is not None:  # the source program's own copy, which this one stands in for, is told and recorded as not run
                own, report, xid = source_copy.own_copy_not_run(self.store, item, entry=entry, version=version, statement=statement, by=by, episodes_left=self.allowance.left())
                xids.append(xid)
                told.put(own, report, experiment=xid)
            stand = self.stands(before, "working", skill=skill)
            split = splits[item.task] if before is None else {name: [start for start in self.order(item.task) if start_key(start) in set(before["starts"][name])] for name in ("working", "confirmation")}
            record = before or self.store.register_experiment({
                "kind": "gate" if item.source else "adoption", "entry": entry, "version": version, "task": item.task, "statement": statement,
                "copies": [item.copy_id] if item.copy_id else [], "attempt": attempts[item.task] + 1,
                "starts": {"working": [start_key(start) for start in split["working"]], "confirmation": [start_key(start) for start in split["confirmation"]]},
            }, by=by)
            xid = record["id"]
            xids.append(xid)
            bind = {"version": version, "copy": item.copy_id, "copy_digest": copy_digest(item.copy), "bundle_hash": ((before or {}).get("readings") or {}).get("bound", {}).get("bundle_hash")}
            self.store.record_experiment(xid, readings={"bound": dict(bind), **({"confirmation_reused": list(split["reused"]),
                                                        "why_reused": "the pool holds too few eligible starts no earlier confirmation of this entry on this task ran"} if split.get("reused") else {}),
                                                        **({"confirmation_shown_before": list(split["shown_before"])} if split.get("shown_before") else {})},
                                         by="host")
            since = len(self.taken)
            readings: list[StartReading] = []
            sensitivity: dict[str, Any] | None = None
            settled = ((before or {}).get("readings") or {}).get("sensitivity") or {}
            stopped = ended = None
            facts: dict[str, Any] = {}
            try:
                ended = gate_end.phase(self.params.gate_end, "working", split["working"], lambda start: stand.get(start_key(start)) or self.read_start(
                    item, [draft], draft, start, "working", xid=xid, bind=bind, facts=facts), settle=functools.partial(settle, skill=skill), facts=facts, key=start_key, readings=readings)
                verdict, code = phase_verdict(readings, skill=skill, minimum=self.params.working_min, open_starts=self.params.open_starts)
                if verdict == "verified":
                    met_from = [start for start, r in zip(split["working"], readings, strict=True) if r.reading == "preserved"]
                    sensitivity = {**settled, "stands": xid} if settled.get("met") is False else self.sensitivity(item, draft, met_from[0], xid, entry=entry, others=met_from[1:])
            except OutOfEpisodes as out:
                stopped = "copy_mismatch" if isinstance(out, CopyMismatch) else "budget"
            verdict, code = phase_verdict(readings, skill=skill, minimum=self.params.working_min, open_starts=self.params.open_starts)
            if stopped and verdict != "failed":
                verdict, code = "insufficient", stopped
            elif verdict == "verified" and sensitivity is not None and sensitivity["met"] is not False:
                verdict, code = ("failed", "sensitivity") if sensitivity["met"] is True else ("insufficient", "sensitivity_invalid")
            failed_g3 = code == "sensitivity"
            outcome = None if verdict == "verified" else _stored_outcome(verdict, code, "working")  # verified working starts: the held-back starts decide
            phase = "awaiting_final" if verdict == "verified" else "failed" if verdict == "failed" else "insufficient"
            made = [r for r in readings if r.start not in stand]
            rows = self._rows(xid, entry, version, item, made, sensitivity_failed=failed_g3)
            runs, costs = self._took(since, phase="working")
            g5 = None if not skill else not (verdict == "failed" and code == "effects_not_confirmed")
            if before is not None:
                said = before["readings"]
                self.store.record_experiment(xid, readings={"insufficient": None, "failure": None, "not_started": None, "went_on": [*(said.get("went_on") or ()), {
                    "round": self.store.round, "after": said.get("insufficient"), "phase": "confirmation" if "confirmation" in said else "working", "stood": len(stand), "run_again": len(made)}]}, by="host")
            self.store.record_experiment(xid, runs=runs, results=rows, outcome=outcome, costs=costs,
                                         readings={"phase": phase, "working": [r.told() for r in readings], "sensitivity": sensitivity, "verdict": verdict,
                                                   **({"insufficient": code} if verdict == "insufficient" else {"failure": code} if verdict == "failed" else {}),
                                                   "bound": dict(bind), "G2": verdict == "verified" or code in ("sensitivity", "effects_not_confirmed"), "G5_working": g5,
                                                   "open_starts": open_starts(readings, skill=skill), "rules": self._rules(), **self._facts(before, facts), **self._in_place(before, item),
                                                   **({"ended_early": ended} if ended else {})}, by="host")
            told.put(item, {
                "outcome": "working starts passed; declare the draft final for the held-back starts" if phase == "awaiting_final" else outcome if verdict == "failed" else f"insufficient:{code}",
                **({"failure": code} if verdict == "failed" else {}),
                "working": [{"start": r.start, "reading": r.reading, "met": r.met, "entered": r.entered, "runs": r.runs, **({"planner": r.planner_ok} if skill else {}), "why": r.why} for r in readings],
                "sensitivity": None if sensitivity is None else {"start": sensitivity["start"], "met_with_the_entry_disabled": sensitivity["met"], "runs": sensitivity["runs"],
                                                                 **({"why": LEFT_OPEN} if sensitivity.get("undetermined") else {})},
                **({"ended_early": gate_end.told(ended)} if ended else {}),
                "confirmation_starts": len(split["confirmation"]),
                **({"confirmation_starts_reused": len(split["reused"])} if split.get("reused") else {}),
                **({"confirmation_starts_shown_before": len(split["shown_before"])} if split.get("shown_before") else {}),
                **({"note": allocation.STAND} if before is not None else {}),
            }, experiment=xid)
            if verdict == "failed" and item.source:
                self._after_failure(entry, version, item.task)
        return {"outcome": "working_phase_done", "experiments": xids, "by_task": told.by_task(), "episodes_left": self.allowance.left(),
                **({"calls_that_do_not_fit": unfit} if unfit else {})}

    def _not_started(self, entry: str, version: str, subjects: Sequence[Subject], splits: Mapping[str, Mapping[str, Any]], statement: str, attempts: Mapping[str, int], *,
                     by: str, needed: int | None) -> list[str]:
        """A gate refused before it opens because the round cannot pay for it: one record per copy (entry, version, task,
        its planned starts) whose reading says so (``verdict`` ``insufficient``, ``insufficient`` ``budget``, ``not_started``).
        Nothing runs, nothing is charged, no state changes."""
        made = []
        for item in subjects:
            split = splits.get(item.task) or {}
            record = self.store.register_experiment({
                "kind": "gate" if item.source else "adoption", "entry": entry, "version": version, "task": item.task, "statement": statement,
                "copies": [item.copy_id] if item.copy_id else [], "attempt": attempts.get(item.task, 0) + 1,
                "starts": {"working": [start_key(start) for start in split.get("working") or ()], "confirmation": [start_key(start) for start in split.get("confirmation") or ()]},
            }, by=by)
            self.store.record_experiment(record["id"], costs={"episodes": 0}, readings={
                "phase": "not_started", "verdict": "insufficient", "insufficient": "budget", "bound": {"version": version, "copy": item.copy_id, "copy_digest": copy_digest(item.copy)},
                "not_started": {"phase": "working", "needed": needed, "episodes_left": self.allowance.left(), "round": self.store.round,
                                **({"starts_unread": len(split.get("unknown") or ())} if split.get("unknown") else {})}}, by="host")
            made.append(record["id"])
        return made

    def sensitivity(self, subject: Subject, draft: Draft, start: Any, xid: str, *, entry: str | None = None, others: Sequence[Any] = ()) -> dict[str, Any]:
        """G3: one working start with the entry disabled. ``met`` None when no valid run was made, or none that settles it
        (:meth:`_disabled`). The run is ingested with the entry named as disabled (its code did not run: it gets no row from it).

        ``control``: the digest of what can run of the bundle with the entry disabled. With ``params.disabled_run``
        ``on_record``, a valid run of the same control in an earlier gate of ``entry`` on this task, from ``start`` or one
        of ``others`` (the preserved working starts), stands whatever it gave: ``stands`` names its experiment. The control is
        the same by its digest, or by the proof of :mod:`friday_one.curation.same_control`, for which ``program`` is kept.
        Both read what the disabled function returns; ``disabled_to`` says what that was (:mod:`friday_one.curation.disabled`)."""
        off, to = self._disabled_form(draft, xid)
        bundle = self._link(subject.copy, [off], "disabled")
        control, program = allocation.control_digest(bundle), dict(to)
        if self.params.disabled_run == "on_record" and entry is not None:
            mine = same_control.read(bundle, draft, kit=self.workshop.kit)
            program = {"program": mine, **to}
            keys = [start_key(item) for item in (start, *others)]
            for told in self.store.experiments():
                known = (told.get("readings") or {}).get("sensitivity") or {}
                if (told["kind"] in ("gate", "adoption") and told["entry"] == entry and told["task"] == subject.task and (known.get("control") == control or same_control.stands(mine, known.get("program")))
                        and known.get("met") is not None
                        and known["start"] in keys and ((told["readings"].get("rules") or {}).get("under")) == self.under_digest):
                    return {"start": known["start"], "met": known["met"], "runs": list(known["runs"]), "control": control, **program, "stands": known.get("stands") or told["id"]}
        where = {"program_role": subject.copy.role, "task": subject.task, "experiment": xid, "set": "disabled", "disabled": sorted({draft.name, *draft.bound()})}
        runs: list[str] = []
        return {"start": start_key(start), **self._disabled(bundle, start, where, runs), "runs": runs, "control": control, **program}

    def _disabled_form(self, draft: Draft, xid: str) -> tuple[Draft, dict[str, Any]]:
        """``draft`` with its entry disabled (:func:`friday_one.curation.lift.disable`) to what is in force for the version the
        experiment ``xid`` is of (``params.disabled_value``), and :meth:`_disabled_to` of it."""
        told = self._disabled_to(draft, xid)
        return disable(draft, told.get(disabled.DISABLED_TO)), told

    def _disabled_to(self, draft: Draft, xid: str) -> dict[str, Any]:
        """What the function ``draft`` returns once it is disabled, as the record of the experiment ``xid`` of its version keeps
        it (:mod:`friday_one.curation.disabled`); nothing for a skill, which returns ``failed`` whatever is declared."""
        record = self.store.experiment(xid)
        to = disabled.in_force(self.store, record["entry"], record["version"], draft, rule=self.params.disabled_value)
        return {} if to is None else {disabled.DISABLED_TO: to}

    def _disabled(self, bundle: Path, start: Any, where: Mapping[str, Any], runs: list[str]) -> dict[str, Any]:
        """One run of a gate's or a regression's own with the entry disabled, repeated once when it was not valid: ``met``, None
        where no run was valid. Under ``params.disabled_undetermined`` ``no_outcome`` a valid run that is undetermined
        (:func:`undecided`) is repeated once too, and where none of the two settles it ``met`` is None and ``undetermined`` says
        what was left open; under ``not_met`` (1.0) it is one that did not meet. ``runs`` takes the names of the runs made."""
        def one() -> tuple[Any, str | None]:
            run, verdict = self._run(bundle, start, "disabled", ingest=where)
            runs.append(str(run.name))
            return verdict, undecided(verdict) if self.params.disabled_undetermined == "no_outcome" else None

        verdict, left_open = one()
        if (left_open or not getattr(verdict, "valid", False)) and self.allowance.left() >= 1:
            verdict, again = one()
            left_open = again or (left_open if not getattr(verdict, "valid", False) else None)
        if left_open:
            return {"met": None, "undetermined": left_open}
        return {"met": met(verdict) if getattr(verdict, "valid", False) else None}

    @_allocated
    def final(self, *, entry: str, version: str, draft: Draft, subjects: Sequence[Subject], publish: bool = True) -> dict[str, Any]:
        """G4 (and G5) on the held-back starts of every copy whose working phase passed; publication when the source copy passes.

        What it returns holds counts only: no start, run or per-start reading of a confirmation start. Asked again for the
        same version and copy, it gives what was recorded and runs, writes and charges nothing.
        """
        told = CopiesTold()
        published = None
        skill = draft.kind == "skill"
        subjects = gate_end.source_first(self.params.gate_end, subjects)
        for item in subjects:
            record = self._open_experiment(entry, version, item)
            if record is not None and not item.source and (failed := self._failed_source(entry, version, subjects)) is not None:  # it still awaits its held-back starts: none is spent
                self.store.record_experiment(record["id"], readings=gate_end.not_owed(failed, self.store.round), by="host")
                told.put(item, {"outcome": gate_end.NOT_STARTED, "why": gate_end.WHY_NOT}, experiment=record["id"])
                continue
            if record is None:
                closed = self._closed_experiment(entry, version, item)
                if closed is None:
                    told.put(item, {"outcome": "no gate of this version on this task awaits its final runs"})
                    continue
                told.put(item, self._told_final(closed, skill), experiment=closed["id"])
                if item.source and closed["outcome"] == "passed" and publish:
                    published = self._publish_owed(entry, version, closed) or published
                continue
            xid = record["id"]
            starts = [start for start in self.order(item.task) if start_key(start) in set(record["starts"]["confirmation"])]
            since = len(self.taken)
            stand = self.stands(record, "confirmation", skill=skill)
            to_run = len(starts) - len(stand)
            if self.allowance.left() < to_run:  # the experiment still awaits its final runs; why they were not run is kept on it
                self.store.record_experiment(xid, readings={"verdict": "insufficient", "insufficient": "budget", "failure": None,
                                                            "not_started": {"phase": "confirmation", "needed": to_run, "episodes_left": self.allowance.left(), "round": self.store.round}},
                                             by="host")
                told.put(item, {"outcome": "not_started:budget", "confirmation_starts": len(starts), "episodes_left": self.allowance.left()}, experiment=xid)
                continue
            bind = dict((record.get("readings") or {}).get("bound") or {})
            readings: list[StartReading] = []
            stopped = ended = None
            facts: dict[str, Any] = {}
            try:
                ended = gate_end.phase(self.params.gate_end, "confirmation", starts, lambda start: stand.get(start_key(start)) or self.read_start(
                    item, [draft], draft, start, "confirmation", xid=xid, bind=bind, facts=facts), settle=functools.partial(settle, skill=skill), facts=facts, key=start_key, readings=readings)
            except OutOfEpisodes as out:
                stopped = "copy_mismatch" if isinstance(out, CopyMismatch) else "budget"
            verdict, code = phase_verdict(readings, skill=skill, minimum=min(self.params.confirmation_min, len(starts)), open_starts=self.params.open_starts)
            if stopped and verdict != "failed":
                verdict, code = "insufficient", stopped
            outcome = _stored_outcome(verdict, code, "confirmation")
            made = [r for r in readings if r.start not in stand]
            rows = self._rows(xid, entry, version, item, made)
            g5 = None if not skill else not (verdict == "failed" and code == "effects_not_confirmed")
            runs, costs = self._took(since, phase="confirmation")  # this phase's: the store adds them to the working phase's
            working_open = [dict(found) for found in (record.get("readings") or {}).get("open_starts") or () if found.get("set") != "confirmation"]
            self.store.record_experiment(xid, runs=runs, results=rows, outcome=outcome, costs=costs,
                                         readings={"phase": "done" if verdict != "insufficient" else "insufficient", "confirmation": [r.told() for r in readings], "verdict": verdict,
                                                   "insufficient": code if verdict == "insufficient" else None, "failure": code if verdict == "failed" else None, "not_started": None,
                                                   "G4": verdict == "verified" or code == "effects_not_confirmed", "G5_confirmation": g5,
                                                   "open_starts": [*working_open, *open_starts(readings, skill=skill)], "rules": self._rules(),
                                                   "confirmation_empty": not starts, **self._facts(record, facts), **self._in_place(record, item), **({"ended_early": ended} if ended else {})}, by="host")
            told.put(item, self._told_final(self.store.experiment(xid), skill), experiment=xid)
            if item.source:
                if verdict == "verified" and publish:
                    published = self._publish_owed(entry, version, self.store.experiment(xid))
                elif verdict == "failed":
                    self._after_failure(entry, version, item.task)
        return {"by_task": told.by_task(), "published": published, "episodes_left": self.allowance.left()}

    @staticmethod
    def _told_final(record: Mapping[str, Any], skill: bool) -> dict[str, Any]:
        """What a session is told of a finished confirmation: its outcome and counts (no start, run or per-start reading)."""
        told = record.get("readings") or {}
        readings = list(told.get("confirmation") or ())
        counts = {state: sum(1 for item in readings if item.get("reading") == state) for state in READINGS}
        outcome = f"insufficient:{told.get('insufficient')}" if told.get("verdict") == "insufficient" else record.get("outcome")
        empty = not readings and not ((record.get("starts") or {}).get("confirmation") or ())
        ended = told.get("ended_early") or {}
        # Of an adapted source copy no cause is told here, whatever it is: that it is one of the two causes only such a copy has would say more than the counts.
        return {"outcome": outcome, **({"failure": told["failure"]} if told.get("failure") and source_copy.FIELD not in told else {}),
                "confirmation": {"starts": len(readings), **counts, **({"starts_not_run": len(ended["not_run"])} if ended.get("phase") == "confirmation" else {})},
                **({"held_back": NO_START_HELD_BACK} if empty else {}),
                **({"confirmation_starts_shown_before": len(told["confirmation_shown_before"])} if told.get("confirmation_shown_before") else {}),
                **({"planner_confirmed_in_all": told.get("G5_confirmation")} if skill else {})}

    def _rules(self) -> dict[str, Any]:
        """The rule values a phase is read under, kept on its experiment so that a record says by which rule it was read."""
        return {"open_starts": self.params.open_starts, "third_run": bool(self.params.third_run), "confirmation_required": bool(self.params.confirmation_required),
                "rerun": self.params.rerun, "disabled_run": self.params.disabled_run, "skill_episodes": self.params.skill_episodes,
                **({"gate_end": self.params.gate_end} if self.params.gate_end != gate_end.ALL else {}), **credit.rule(self.params.credit),
                **({"disabled_undetermined": self.params.disabled_undetermined} if self.params.disabled_undetermined != "not_met" else {}),
                **({disabled.RULE: self.params.disabled_value} if self.params.disabled_value != disabled.DECLARED else {}),
                **({"under": self.under_digest} if self.under_digest else {})}

    def _bound(self, record: Mapping[str, Any], version: str, subject: Subject) -> bool:
        """Whether an experiment is bound to this version and this copy (an experiment without a binding is bound to none)."""
        bound = (record.get("readings") or {}).get("bound") or {}
        return (record["version"] == version and bound.get("version") == version and bound.get("copy_digest") == copy_digest(subject.copy)
                and (not subject.copy_id or record.get("copies") == [subject.copy_id]))

    def _of(self, entry: str, version: str, subject: Subject) -> list[dict[str, Any]]:
        kind = "gate" if subject.source else "adoption"
        return [told for told in self.store.experiments() if told["kind"] == kind and told["entry"] == entry and told["task"] == subject.task and self._bound(told, version, subject)]

    def _open_experiment(self, entry: str, version: str, subject: Subject) -> dict[str, Any] | None:
        found = [told for told in self._of(entry, version, subject) if told.get("outcome") is None and (told.get("readings") or {}).get("phase") == "awaiting_final"]
        return found[-1] if found else None

    def _closed_experiment(self, entry: str, version: str, subject: Subject) -> dict[str, Any] | None:
        """The last experiment of this version and copy whose held-back starts were run (the result a repeated ``final`` gives)."""
        found = [told for told in self._of(entry, version, subject) if "confirmation" in (told.get("readings") or {})]
        return found[-1] if found else None

    def _failed_source(self, entry: str, version: str, subjects: Sequence[Subject]) -> str | None:
        """The last gate of the source copy among ``subjects``, when it failed and ``curator.gate_end`` keeps the other copies
        from starting then; None under ``all`` (1.0)."""
        if self.params.gate_end == gate_end.ALL:
            return None
        ran = [told for item in subjects if item.source for told in self._of(entry, version, item) if told["runs"]]
        return ran[-1]["id"] if ran and str(ran[-1].get("outcome") or "").startswith("failed") else None

    def _not_owed(self, entry: str, version: str, subject: Subject, statement: str, source: str, *, by: str) -> str:
        """The record of a copy that is not started because the source copy failed: no start, no run, no attempt."""
        record = self.store.register_experiment({"kind": "adoption", "entry": entry, "version": version, "task": subject.task, "statement": statement, "copies": [subject.copy_id] if subject.copy_id else [],
                                                 "starts": {"working": [], "confirmation": []}}, by=by)
        self.store.record_experiment(record["id"], costs={"episodes": 0}, by="host", readings={
            "phase": "not_started", "bound": {"version": version, "copy": subject.copy_id, "copy_digest": copy_digest(subject.copy)}, **gate_end.not_owed(source, self.store.round)})
        return str(record["id"])

    def _facts_of(self, subject: Subject, bundle: Path, draft: Draft, start: Any, tries: Sequence[tuple[Any, Any]]) -> dict[str, Any]:
        """What the records of each valid run of the copy show beside its reading, by run."""
        kinds, original = self._kinds(tries), self._original_run(subject, start)
        return {str(run.name): self.facts(run, bundle, draft, original=original, met=kind == "met") for (run, _), kind in zip(tries, kinds, strict=True) if kind in ("met", "not_met")}

    def _original_run(self, subject: Subject, start: Any) -> str | None:
        """The name of the last run of the original from a start; None where none is on file."""
        return ((self.kept_originals(subject.task, self._bundle_of(subject.original)).get(start_key(start)) or {}).get("runs") or [None])[-1]

    @staticmethod
    def _in_place(record: Mapping[str, Any] | None, subject: Subject) -> dict[str, Any]:
        """What an experiment keeps of an adapted source copy, with what the runs of ``record`` it goes on from showed; nothing of any other copy."""
        if subject.in_place is None:
            return {}
        told = subject.in_place.record()
        earlier = (((record or {}).get("readings") or {}).get(source_copy.FIELD) or {}).get("runs") or {}
        return {source_copy.FIELD: {**told[source_copy.FIELD], "runs": {**earlier, **told[source_copy.FIELD]["runs"]}}}

    @staticmethod
    def _facts(record: Mapping[str, Any] | None, facts: Mapping[str, Any]) -> dict[str, Any]:
        """The facts an experiment keeps: those of the runs of ``record`` it goes on from, and these."""
        return {run_facts.KEY: {**(((record or {}).get("readings") or {}).get(run_facts.KEY) or {}), **facts}}

    @staticmethod
    def _bundle_of(original: FrozenProgram) -> str:
        return original.bundle or hashlib.sha256(original.program.encode("utf-8")).hexdigest()

    def _passed_source(self, entry: str, version: str, task: str) -> dict[str, Any] | None:
        """The source gate of ``version`` on ``task`` that passed, if there is one."""
        found = [told for told in self.store.experiments() if told["kind"] == "gate" and told["entry"] == entry and told["version"] == version and told["task"] == task
                 and told.get("outcome") == "passed"]
        return found[-1] if found else None

    def _publish_owed(self, entry: str, version: str, record: Mapping[str, Any]) -> dict[str, str] | None:
        """Publish a version whose source gate passed, once: a version already published is left as it is."""
        status = self.store.version(entry, version)["status"]
        if status in ("draft", "observed"):
            self.store.publish_version(entry, version, experiment=record["id"], by="host")
            return {"entry": entry, "version": version}
        return {"entry": entry, "version": version} if status == "published" else None

    def _after_failure(self, entry: str, version: str, task: str) -> None:
        """A failed gate leaves the draft ready; the failure after the one repair rejects the version."""
        if self.attempts(entry, task) > self.params.repairs:
            self.store.reject_version(entry, version, why=f"the source gate failed on {task} after the one repair", by="host")

    # ------------------------------------------------------------------------------------------ try
    def try_run(self, *, entry: str, version: str, draft: Draft, subject: Subject, statement: str, by: str = "curator") -> dict[str, Any]:
        """One run of a copy on the task's first working start; charged to the round; never evidence for a label (not ingested)."""
        if self.params.call_check == call_check.PROVEN and (read := call_check.of_copy(self.workshop, subject.copy, draft, [draft])).shut:
            return call_check.refuse(self.store, [read], [subject], entry=entry, version=version, statement=statement, by=by, episodes_left=self.allowance.left(), kind="try")
        split = self.split(subject.task, subject.original)
        if not split["ready"] or not split["working"]:
            return {"outcome": "not_started", "why": split.get("why"), "episodes_left": self.allowance.left()}
        if self.allowance.left() < 1:
            return {"outcome": "not_started:budget", "episodes_left": 0}
        record = self.store.register_experiment({"kind": "try", "entry": entry, "version": version, "task": subject.task, "statement": statement,
                                                 "copies": [subject.copy_id] if subject.copy_id else [], "starts": {"working": [start_key(split["working"][0])], "confirmation": []}}, by=by)
        bundle = self._link(subject.copy, [draft], "try")
        with self._charged_to(record["id"]) as since:
            run, verdict = self._run(bundle, split["working"][0], "try")
        reading = self.reader(run, bundle, draft)
        runs, costs = self._took(since)
        self.store.record_experiment(record["id"], runs=runs, outcome="done",
                                     costs=costs, readings={"met": met(verdict), "valid": bool(getattr(verdict, "valid", False)), "entry": reading.told()}, by="host")
        return {"outcome": "done", "experiment": record["id"], "start": start_key(split["working"][0]), "run": str(run.name), "valid": bool(getattr(verdict, "valid", False)),
                "met": met(verdict), "entered": entered(reading, draft), **({"planner": reading.planner_ok()} if draft.kind == "skill" else {}), "evidence": "none: a try is not evidence for a label",
                "episodes_left": self.allowance.left()}

    # ------------------------------------------------------------------------------------------ Host only, zero tokens
    def regress(self, *, entry: str, old_version: str, new_version: str, new_draft: Draft, pairs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        """X4: the new version on (program, start) pairs that carry "+" rows for the old one. ``pairs``: each ``{task, start,
        grade ("controlled" | "natural"), at, program (FrozenProgram | Copy), drafts (the other drafts it rests on), library}``
        and, where the caller knows it, ``held_back`` (the start was a held-back start of the earlier version's gate).

        Friday 1.0.1 (register C-19, C-20). The run that counts is read for the entry, as a gate's is: a pair reads
        ``preserved`` when the program met and the new version ran in that run; a run that met without it reads
        ``not_tested`` and counts for nothing (1.0 read ``preserved`` on the verdict alone); whether it ran not being on
        record leaves the pair unresolved. Each pair's row keeps ``entered`` and ``planner_ok``. The pairs are chosen
        so that each task can show what rule V asks of it for the new version (:func:`regression_needs`)."""
        skill = new_draft.kind == "skill"
        chosen = select_regression(pairs, self.params.regression_max, needs=regression_needs(pairs, skill=skill, n_ind=self.params.n_ind))
        if not chosen:
            return {"outcome": "not_started", "why": "the earlier version has no start it met on record: the new version is gated as a draft", "pairs": 0}
        before, stand = self._regression_goes_on(entry, old_version, new_version, new_draft, pairs)
        if before is not None:
            chosen = [pair for pair, _told in stand]
        settled = [told for _pair, told in stand if told["reading"] != "undetermined"]
        if self.allowance.left() < len(chosen) - len(settled):
            return {"outcome": "not_started:budget", "pairs": len(chosen)}
        record = before or self.store.register_experiment({"kind": "regression", "entry": entry, "version": new_version, "task": chosen[0]["task"],
                                                 "statement": "the new version loses none of the starts the old one had met", "from_version": old_version,
                                                 "starts": {"working": [start_key(pair["start"]) for pair in chosen], "confirmation": []}}, by="host")
        results: list[dict[str, Any]] = []
        since = len(self.taken)
        stopped = None
        for number, pair in enumerate(chosen):
            key = start_key(pair["start"])
            if before is not None and stand[number][1]["reading"] != "undetermined":
                results.append(stand[number][1])
                continue
            told: dict[str, Any] = {"task": pair["task"], "start": key, "grade": pair.get("grade"), "runs": []}
            if stopped is not None:
                results.append({**told, "reading": "undetermined", "unresolved": stopped})
                continue
            bundle = self._link(pair["program"], [*pair.get("drafts", ()), new_draft], "regression", library=pair.get("library"))
            told["bundle"] = allocation.tree_digest(bundle)
            role = pair["program"].role if isinstance(pair["program"], Copy) else "own_frozen"
            where = {"program_role": role, "task": pair["task"], "experiment": record["id"], "set": "regression"}
            try:
                tries, short = self._tries(bundle, pair["start"], "regression", ingest=where)
            except OutOfEpisodes as out:
                stopped = "copy_mismatch" if isinstance(out, CopyMismatch) else "budget"
                results.append({**told, "reading": "undetermined", "unresolved": stopped})
                continue
            pattern = self._pattern(tries, short)
            names = [str(run.name) for run, _ in tries]
            item = {**told, "reading": pattern["reading"], "met": pattern["met"], "runs": names, **({"unresolved": pattern["unresolved"]} if pattern["unresolved"] else {}),
                    **({"invalid_runs": pattern["invalid"]} if pattern.get("invalid") else {})}
            if pattern["at"] is not None:
                # What the run that counts shows of the new version (a gate reads its copies the same way).
                seen = self.reader(tries[pattern["at"]][0], bundle, new_draft)
                state = entered(seen, new_draft)
                item.update(entered=state, planner_ok=seen.planner_ok() if skill else None)
                if pattern["reading"] == "preserved" and state is False:
                    item.update(reading="not_tested", why="the program met and the new version did not run", failed=not_entered(seen, new_draft))
                elif pattern["reading"] == "preserved" and state is None:
                    item.update(reading="undetermined", unresolved="entry_not_on_record", why="the program met; whether the new version ran is not on record")
                if (place := source_copy.again(self.store.experiments(), entry, pair["program"])) is not None:  # read as in its gate
                    valid = [run for (run, _), kind in zip(tries, self._kinds(tries), strict=True) if kind in ("met", "not_met")]
                    original = ((self.kept_originals(pair["task"]).get(key) or {}).get("runs") or [None])[-1]
                    item.update(place.changes(item["reading"], item.get("unresolved"), valid, original))
                    item.update({source_copy.FIELD: dict(place.runs), **({"attribution": unlaid} if (unlaid := place.attribution(item["reading"], names)) else {})})
            results.append(item)
        verdict, code = regression_verdict(results, open_starts=self.params.open_starts)
        # The run with the new version disabled, where the earlier one's is no control of it (a skill whose repair
        # changed what still runs once its ``execute`` is taken away; a function whose parameters or whose not-ok value in
        # force are others): one run of each copy, from a start it met.
        controls = [dict(item) for item in ((before or {}).get("readings") or {}).get("controls") or () if item.get("met") is not None]
        owed = verdict == "verified" and self._control_owed(entry, old_version, new_version)
        if owed:
            for task in dict.fromkeys(pair["task"] for pair, item in zip(chosen, results, strict=True) if pair.get("grade") == "controlled" and item["reading"] == "preserved"):
                if any(item["task"] == task for item in controls):
                    continue
                pair = next(pair for pair, item in zip(chosen, results, strict=True) if pair["task"] == task and pair.get("grade") == "controlled" and item["reading"] == "preserved")
                made_control = self._control(pair, new_draft, record["id"])
                controls.append(made_control)  # its runs are named on the record with every other the experiment took (``_took``)
            if any(item["met"] is None for item in controls):
                verdict, code = "insufficient", "control_owed"
        outcome = _stored_outcome(verdict, code, "regression")
        made = [(pair, item) for pair, item in zip(chosen, results, strict=True) if not any(item is told for told in settled)]
        rows = self._regression_rows(record["id"], entry, new_version, [pair for pair, _item in made], [item for _pair, item in made])
        if before is not None:
            said = before["readings"]
            self.store.record_experiment(record["id"], readings={"insufficient": None, "failure": None, "went_on": [*(said.get("went_on") or ()), {
                "round": self.store.round, "after": said.get("insufficient"), "phase": "regression", "stood": len(settled), "run_again": len(made)}]}, by="host")
        runs, costs = self._took(since)
        self.store.record_experiment(record["id"], runs=runs, results=rows, outcome=outcome, costs=costs,
                                     readings={"pairs": results, "verdict": verdict, **({"insufficient": code} if verdict == "insufficient" else {"failure": code} if verdict == "failed" else {}),
                                               "open_starts": open_pairs(results), "rules": self._rules(),
                                               **({"controls": controls} if owed else self._disabled_to(new_draft, record["id"]) if verdict == "verified" else {})},
                                     by="host")
        lost = [item for item in results if item["reading"] == "lost"]
        if verdict == "failed":
            self.store.reject_version(entry, new_version, why=f"regression lost {len(lost)} of {len(results)} pairs the earlier version had met", by="host")
        elif verdict == "verified":
            self.store.publish_version(entry, new_version, experiment=record["id"], by="host")
        shown = sorted({item["task"] for item in results if item["reading"] == "preserved"})
        return {"outcome": f"insufficient:{code}" if verdict == "insufficient" else outcome, "experiment": record["id"], "pairs": len(results), "tasks": len({item["task"] for item in results}), "lost": len(lost),
                "note": f"re-run on {len(results)} pairs in {len({item['task'] for item in results})} tasks",
                "ran_in": {"pairs": sum(1 for item in results if item["reading"] == "preserved"), "tasks": len(shown)},
                **({"controls": {"owed": len(controls), "not_met": sum(1 for item in controls if item["met"] is False), "met": sum(1 for item in controls if item["met"] is True)}} if owed else {})}

    def _control_owed(self, entry: str, old_version: str, new_version: str) -> bool:
        """Whether the disabled-entry control of ``old_version`` is no control of ``new_version``
        (:func:`friday_one.curation.states.controls_stand`)."""
        from friday_one.curation import states

        return old_version not in states.controls_stand(self.store, self.store.entry(entry), new_version, [old_version], rule=self.params.disabled_value)

    def _control(self, pair: Mapping[str, Any], draft: Draft, xid: str) -> dict[str, Any]:
        """One run of a pair's program with ``draft`` disabled, from the pair's start (:meth:`_disabled`): ``{task, start,
        met, runs, control}``, ``met`` None when no run settled it or no episode was left."""
        told: dict[str, Any] = {"task": pair["task"], "start": start_key(pair["start"]), "met": None, "runs": []}
        if self.allowance.left() < 1:
            return {**told, "unresolved": "budget"}
        off, to = self._disabled_form(draft, xid)
        told.update(to)
        bundle = self._link(pair["program"], [*pair.get("drafts", ()), off], "disabled", library=pair.get("library"))
        role = pair["program"].role if isinstance(pair["program"], Copy) else "own_frozen"
        where = {"program_role": role, "task": pair["task"], "experiment": xid, "set": "disabled", "disabled": sorted({draft.name, *draft.bound()})}
        try:
            shown = self._disabled(bundle, pair["start"], where, told["runs"])
        except OutOfEpisodes:
            return {**told, "unresolved": "budget"}
        return {**told, **shown, "control": allocation.control_digest(bundle)}

    def _regression_goes_on(self, entry: str, old_version: str, new_version: str, new_draft: Draft,
                            pairs: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any] | None, list[tuple[Mapping[str, Any], dict[str, Any]]]]:
        """The regression that a further one goes on with (``curator.rerun`` ``open``), and its pairs, each with what is on
        record of it: the last one of these versions, while it ended insufficient. A pair stands only while it is still
        offered and its bundle links to the same bytes; when one is not, the regression is a new one."""
        if self.params.rerun not in GOES_ON:
            return None, []
        found = [told for told in self.store.experiments() if told["kind"] == "regression" and told["entry"] == entry and told["version"] == new_version and told.get("from_version") == old_version]
        last = found[-1] if found else None
        readings = (last or {}).get("readings") or {}
        if last is None or last.get("outcome") is not None or readings.get("verdict") != "insufficient" or not last["runs"] or readings.get("insufficient") == "copy_mismatch":
            return None, []
        if (readings.get("rules") or {}).get("under") != self.under_digest:
            return None, []
        if self.params.rerun == "unread" and (any(item.get("reading") != "preserved" and item.get("met") is not None for item in readings.get("pairs") or ())
                                              or any(item.get("undetermined") for item in readings.get("controls") or ())):
            return None, []  # a pair, or a run with the entry disabled, that valid runs left unsettled: every pair is drawn again, as under ``all``
        chosen = []
        for item in readings.get("pairs") or ():
            for pair in pairs:
                if (pair["task"], start_key(pair["start"]), pair.get("grade")) != (item["task"], item["start"], item.get("grade")):
                    continue
                if not item["runs"] or allocation.tree_digest(self._link(pair["program"], [*pair.get("drafts", ()), new_draft], "regression", library=pair.get("library"))) == item.get("bundle"):
                    chosen.append((pair, dict(item)))
                    break
            else:
                return None, []
        return last, chosen

    def _regression_rows(self, xid: str, entry: str, version: str, chosen: Sequence[Mapping[str, Any]], results: Sequence[Mapping[str, Any]]) -> list[str]:
        """One ``replaces(<task>)`` row per pair that ran: the new version's reading of a start the earlier one had met."""
        from friday_one.curation import ledger

        written = []
        for pair, item in zip(chosen, results, strict=True):
            if not item["runs"]:
                continue
            program = pair["program"]
            written.append(ledger.add_pair(
                self.store, entry=entry, version=version, task=item["task"], start=item["start"], run_original=pair.get("run"), run_copy=item["runs"][-1], reading="undetermined" if item.get("attribution") else item["reading"],
                experiment=xid, program_role=program.role if isinstance(program, Copy) else "own_frozen", program=str(pair.get("program_id") or getattr(program, "bundle", None) or program.task),
                set="regression",
                detail={"runs": list(item["runs"]), "met": item.get("met"), "entered": item.get("entered"), "planner_ok": item.get("planner_ok"),
                        **({"unresolved": item["unresolved"]} if item.get("unresolved") else {}), **({"why": item["why"]} if item.get("why") else {}),
                        **({"failed": item["failed"]} if item.get("failed") else {}), **({"invalid_runs": item["invalid_runs"]} if item.get("invalid_runs") else {}),
                        **({"attribution": item["attribution"]} if item.get("attribution") else {}),
                        **({"held_back": True} if pair.get("held_back") else {})},
            ))
        return written

    def reliance(self, *, entry: str, version: str, draft: Draft, program: FrozenProgram, start: Any, drafts: Sequence[Draft] = (),
                 entry_on: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """The independent route's reliance run: a later task's own frozen program with the entry disabled, one start.
        ``entry_on``: in how many of its runs from that start the program met with the entry on, kept with the outcome
        (:func:`friday_one.curation.reliance.entry_on`).

        A control that ends without an outcome says why on its own record and in what is returned (``status``, ``why``;
        Friday 1.0.1): ``refused``, the machine did not run it; ``not_scored``, it ran and its scoring is not complete;
        ``cannot_run``, the program does not link with the entry disabled; ``not_decided``, its run is neither one that met
        nor one that did not (:func:`undecided`), which shows nothing either way. None of them is raised: the round's
        other controls are made all the same (:meth:`after_session`). A run that was not valid or not decided is
        repeated once."""
        if self.allowance.left() < 1:
            return {"outcome": "not_started:budget"}
        record = self.store.register_experiment({"kind": "reliance", "entry": entry, "version": version, "task": program.task, "program": program.bundle or program.task,
                                                 "statement": "the program does not meet with the entry disabled", "starts": {"working": [start_key(start)], "confirmation": []}}, by="host")
        on = {"entry_on": dict(entry_on)} if entry_on else {}
        try:
            off, to = self._disabled_form(draft, record["id"])
            on.update(to)
            bundle = self._link(program, [*drafts, off], "reliance")
        except ValueError as found:  # what the link finds, or the lift (:class:`friday_one.curation.lift.LiftError` is one)
            return self._no_control(record["id"], "cannot_run", found)
        try:
            with self._charged_to(record["id"]) as since:
                run, verdict = self._run(bundle, start, "reliance")
                left_open = undecided(verdict)
                if (left_open or not getattr(verdict, "valid", False)) and self.allowance.left() >= 1:
                    run, verdict = self._run(bundle, start, "reliance")
                    left_open = undecided(verdict) or (left_open if not getattr(verdict, "valid", False) else None)
        except OutOfEpisodes as stopped:
            return self._no_control(record["id"], "not_scored" if type(stopped.__cause__).__name__ == "ScoringIncomplete" else "refused", stopped)
        runs, costs = self._took(since)
        if left_open:
            self.store.record_experiment(record["id"], runs=runs, costs=costs, readings=on, by="host")
            return self._no_control(record["id"], "not_decided", left_open)
        if not getattr(verdict, "valid", False):
            self.store.record_experiment(record["id"], runs=runs, costs=costs, readings={"valid": False, **on}, by="host")
            return {"outcome": None, "experiment": record["id"], "why": "no valid run"}
        outcome = "met" if met(verdict) else "not_met"
        own = sorted({row["run"] for row in self.store.rows(entry, version) if row["program_role"] == "own_frozen" and row["task"] == program.task and row["claim"] == "met_with"
                      and row["polarity"] == "+" and str(row.get("program")) == str(program.bundle or program.task)})  # the runs this control is of: what of the entry ran in each
        self.store.record_experiment(record["id"], runs=runs, outcome=outcome, costs=costs, by="host", readings={
            "met": met(verdict), **on, run_facts.KEY: self.facts.of_program(run, own, program.directory, draft), **({"rules": told} if (told := credit.rule(self.params.credit)) else {})})
        return {"outcome": outcome, "experiment": record["id"], "relied": outcome == "not_met"}

    def _no_control(self, xid: str, status: str, why: Any) -> dict[str, Any]:
        """A control that ended without an outcome, with its reason (:data:`friday_one.curation.reliance.ENDED_WITHOUT`)."""
        self.store.record_experiment(xid, readings={status: str(why)}, by="host")
        return {"outcome": None, "experiment": xid, "status": status, "why": str(why)}

    def sweep(self, candidates: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
        """X2 in the order given (the index's), while episodes are left and the index is above zero. Each candidate:
        ``{index, entry, version, task, program, drafts, start, library}``; its run is ingested for every entry it executes."""
        done: list[dict[str, Any]] = []
        for item in candidates:
            if float(item.get("index", 0)) <= 0 or self.allowance.left() < 1:
                break
            record = self.store.register_experiment({"kind": "sweep", "entry": item["entry"], "version": item["version"], "task": item["task"],
                                                     "statement": "a run from a start not on record: its rows say what they say", "starts": {"working": [start_key(item["start"])], "confirmation": []}}, by="host")
            program = item["program"]
            role = program.role if isinstance(program, Copy) else "own_frozen"
            bundle = self._link(program, list(item.get("drafts") or ()), "sweep", library=item.get("library"))
            with self._charged_to(record["id"]) as since:
                run, verdict = self._run(bundle, item["start"], "sweep", ingest={"program_role": role, "task": item["task"], "experiment": record["id"], "set": "sweep"})
            runs, costs = self._took(since)
            self.store.record_experiment(record["id"], runs=runs, outcome="done", costs=costs,
                                         readings={"met": met(verdict), "valid": bool(getattr(verdict, "valid", False))}, by="host")
            done.append({"experiment": record["id"], "run": str(run.name), "met": met(verdict)})
        return done

    def after_session(self, reliance: Iterable[Mapping[str, Any]], sweeps: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
        """With the episodes left: the reliance runs rule V waits on, each whatever became of the one before it, then sweeps in
        index order."""
        relied = [self.reliance(**dict(item)) for item in reliance if self.allowance.left() >= 1]
        swept = self.sweep(list(sweeps)[:max(0, int(self.params.sweeps))]) if self.params.sweeps > 0 else []
        return {"reliance": relied, "sweeps": swept, "episodes_left": self.allowance.left()}

    def clean(self) -> None:
        """Remove the bundles this gate wrote."""
        shutil.rmtree(self.scratch, ignore_errors=True)


def open_pairs(results: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    """The pairs of a regression that settle nothing and are not unresolved by their record: ``{task, start, open}``
    with ``open`` ``invalid`` (no valid run) or ``undetermined`` (not met, then met)."""
    return [{"task": str(item["task"]), "start": str(item["start"]), "open": "invalid" if item.get("met") is None else "undetermined"}
            for item in results if item["reading"] == "undetermined" and not item.get("unresolved")]


def regression_verdict(results: Sequence[Mapping[str, Any]], *, open_starts: str = "insufficient") -> tuple[str, str]:
    """The three outcomes of a regression: ``failed`` when a pair is ``lost``; ``insufficient`` when a pair is unresolved
    or a task it re-ran shows no ``preserved`` pair; ``verified`` otherwise. ``open_starts`` as :func:`phase_verdict`'s:
    ``"insufficient"`` (Friday 1.0.1), a pair that settles nothing leaves the regression insufficient; ``"ignored"``,
    the rule as 1.0 coded it."""
    if open_starts not in OPEN_RULES:
        raise ValueError(f"open_starts is one of {OPEN_RULES}")
    if any(item["reading"] == "lost" for item in results):
        return "failed", "lost"
    short = [item["unresolved"] for item in results if item.get("unresolved")]
    if short:
        return "insufficient", short[0]
    tasks = dict.fromkeys(item["task"] for item in results)
    if not tasks:
        return "insufficient", "invalid"
    for task in tasks:
        of_task = [item for item in results if item["task"] == task]
        if not any(item["reading"] == "preserved" for item in of_task):
            if any(item["reading"] == "not_tested" for item in of_task):
                continue  # the task's program met without the new version: nothing is lost there and nothing is shown (Friday 1.0.1)
            return "insufficient", "too_few_valid" if any(item.get("met") is not None for item in of_task) else "invalid"
    if not any(item["reading"] == "preserved" for item in results):
        return "insufficient", "entry_not_entered"  # the new version ran in no pair that met: it has shown nothing
    left_open = open_pairs(results)
    if left_open and open_starts == "insufficient":
        return "insufficient", OPEN_CODES[left_open[0]["open"]]
    return "verified", ""


def regression_runs_again(code: str | None) -> bool:
    """Whether ``code``, for which a regression ended insufficient, lets the Host run it again in a later round. It is asked only
    of an entry that reads ``regression_owed``, none of whose versions is published (:data:`REGRESSION_NOT_RUN_AGAIN`)."""
    return code not in REGRESSION_NOT_RUN_AGAIN


def regression_needs(pairs: Sequence[Mapping[str, Any]], *, skill: bool, n_ind: int) -> dict[str, int]:
    """Task -> the pairs a regression re-runs there so that the new version can show what rule V asks of that task:
    ``n_ind`` where the task's own program carries the evidence or the entry is a skill (the rule counts ``n_ind`` runs,
    from two starts), one where a copy does (a held-back start, taken first)."""
    told: dict[str, int] = {}
    for pair in pairs:
        need = int(n_ind) if skill or pair.get("grade") != "controlled" else 1
        told[pair["task"]] = max(told.get(pair["task"], 0), need)
    return told


def select_regression(pairs: Sequence[Mapping[str, Any]], limit: int, *, needs: Mapping[str, int] | None = None) -> list[Mapping[str, Any]]:
    """Controlled pairs first, then natural; among them a held-back start first, then newest; one per task before a
    second of any; ``limit`` in all, unless there are more tasks than that (each task keeps its one).

    ``needs`` (Friday 1.0.1): task -> the pairs the task is given before any other pair is added, from different starts
    (:func:`regression_needs`); None: one, as 1.0 chose. 1.0 knew no held-back start: its order is this one without it."""
    ordered = sorted(pairs, key=lambda pair: (0 if pair.get("grade") == "controlled" else 1, 0 if pair.get("held_back") else 1, -float(pair.get("at") or 0)))
    chosen: list[Mapping[str, Any]] = []
    for task in dict.fromkeys(pair["task"] for pair in ordered):
        chosen.append(next(pair for pair in ordered if pair["task"] == task))
    for task, need in (needs or {}).items():
        for pair in ordered:
            have = [item for item in chosen if item["task"] == task]
            if len(have) >= int(need) or len(chosen) >= limit:
                break
            if pair["task"] == task and not any(pair is item for item in chosen) and all(start_key(pair["start"]) != start_key(item["start"]) for item in have):
                chosen.append(pair)
    for pair in ordered:
        if len(chosen) >= limit:
            break
        if not any(pair is item for item in chosen):
            chosen.append(pair)
    return chosen
