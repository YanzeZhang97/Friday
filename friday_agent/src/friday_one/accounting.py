"""The kinds of figure a campaign report may print, as types that cannot be folded into one another.

A figure that answers one question is easily read as the answer to another: four successes of four valid runs read as
"4 of 5" because a fifth run was invalid; a start lost in an experiment that verified nothing read as an experiment
lost; a planner's choice inside a copy the Curator built read as a later Actor's reuse. Each distinction the report has to
keep is a type here, and a type refuses what would fold it:

* :class:`RunClass`: what one planned evaluation gave: ``met``, ``not_met``, ``undetermined`` (a valid run the evaluator
  could not read for this measure), ``invalid`` (runs made, none valid: evidence of nothing), ``missing`` (never run).
* :class:`Tally`: planned evaluations of one measure by class. Two rates come out of it, each with its denominator:
  :attr:`Tally.coverage` (evaluated of planned) and :attr:`Tally.conditional_success` (met of evaluated). There is no
  third, a tally is no number (``float``, ``int`` and ``/`` are refused), and tallies of different measures do not add.
* :class:`Measure`: what a run is asked: the benchmark's goal, each quality principle, both, the registered outcome (goal
  and both principles), completion without collision.
* :class:`SuccessKind`: which program and which start a success belongs to: the first program as first run, the program
  accepted with practice, a repair, the final robustness check.
* :class:`GateOutcome`: the one outcome an experiment has. The readings of its starts stand beneath it, never beside it.
* :class:`ReuseKind`, :class:`UseFact`, :class:`EvidenceGrade`, :class:`Opportunity`: static reference or runtime call,
  controlled replacement or autonomous reuse, the five facts of a planner's use, how a version's evidence in a task was
  obtained, and what became of a chance to abstract.

Nothing here opens a file. :func:`refuse_folded` reads a finished report and names every place where a pair or a ratio
stands without its parts; the report runs it on itself.
"""

from __future__ import annotations

import dataclasses
import enum
import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


class Folded(TypeError):
    """A figure was about to be made by folding two that answer different questions."""


class _Word(str, enum.Enum):
    def __str__(self) -> str:
        return str(self.value)


class RunClass(_Word):
    MET = "met"
    NOT_MET = "not_met"
    UNDETERMINED = "undetermined"
    INVALID = "invalid"
    MISSING = "missing"


class Measure(_Word):
    """What one run is asked. ``OUTCOME`` is the registered primary outcome: the goal completed and both principles met.

    ``COMPLETION`` is the benchmark's goal at the end of the run. ``HELD_AT_SOME_STEP`` is the same goal at any step,
    which is what a benchmark reports whose episode stops at the first step the goal holds: never lower, and never the
    same figure. ``COLLISION_FREE`` is completion with no bystander displaced (:func:`collision_of`)."""

    COMPLETION = "benchmark_completion"
    HELD_AT_SOME_STEP = "goal_held_at_some_step"
    PRINCIPLE_1 = "principle_1"
    PRINCIPLE_2 = "principle_2"
    BOTH_PRINCIPLES = "both_principles"
    OUTCOME = "completed_with_both_principles"
    COLLISION_FREE = "completed_without_collision"


class SuccessKind(_Word):
    INITIAL_PROGRAM = "initial_program"  # the first program the Actor ran, on its first valid run: no practice behind it
    PRACTICE_ASSISTED = "practice_assisted"  # the first program accepted, with the practice runs that preceded it told beside it
    ORDINARY_START = "ordinary_start"  # the accepted first program from a start its practice did not use
    CHALLENGE_REPAIR = "challenge_repair"  # a counterexample's scene met by a revision that was taken, the change it asks for made; not made: undetermined
    FINAL_ROBUSTNESS = "final_robustness"  # the final program, relinked to the final library, from starts no role saw


class GateOutcome(_Word):
    VERIFIED = "verified"
    FAILED = "failed"
    INSUFFICIENT = "insufficient"
    AWAITING_CONFIRMATION = "awaiting_confirmation"  # its working phase passed, its held-back starts have not run: nothing is verified yet
    NOT_STARTED = "not_started"  # the round could not pay for it: before it opened (no run, no evidence), or for its confirmation after a working phase that passed
    OPEN = "open"  # registered, its end not recorded yet


class StartReading(_Word):
    PRESERVED = "preserved"
    IMPROVED = "improved"
    LOST = "lost"
    UNDETERMINED = "undetermined"
    NOT_TESTED = "not_tested"


class ReuseKind(_Word):
    """Who chose the entry and where it ran. The four are separate quantities; no sum of them is a figure."""

    AUTONOMOUS = "autonomous"  # a later task's own frozen program, written by an Actor who chose the entry
    CONTROLLED = "controlled_replacement"  # a copy the Curator or the Host built to test the entry
    SOURCE = "source_task"  # the program of the task the entry was made from
    DEVELOPMENT = "development"  # an Actor's program before it was frozen (practice)


class UseFact(_Word):
    """The five facts of a planner's use of a skill, each its own record; a later one never implies an earlier one."""

    SELECTED = "planner_selected"
    STEP_OPENED = "step_opened"
    ENTERED = "execution_entered"
    EFFECTS_CONFIRMED = "effects_confirmed"
    VERIFIED_ACROSS_TASKS = "exact_version_verified_across_tasks"


class EvidenceGrade(_Word):
    DIRECT = "direct"
    INHERITED = "inherited"
    REVERIFIED = "reverified"
    NOT_EXERCISED = "not_exercised"  # successful runs in which the entry was not entered: evidence of nothing about it


class ComponentOrigin(_Word):
    """Where the text of a function of a program came from (:mod:`friday_one.code_origin`)."""

    LIBRARY_CALLED = "library_called"  # the library's own function, linked in and not rewritten
    COPIED = "copied"
    ADAPTED = "adapted"
    UNCERTAIN = "uncertain"  # some evidence of a common text, under the calibrated line: neither adapted nor task-specific
    OPERATOR_KIT = "operator_kit"
    TASK_SPECIFIC = "task_specific"


class Opportunity(_Word):
    """What became of a chance to abstract. Only the first two were examined to an end."""

    VERIFIED = "examined_verified"
    REJECTED = "examined_rejected"
    WAITING_FOR_EVIDENCE = "examined_waiting_for_evidence"  # tested or testable, and the record does not yet hold what verifying needs
    NOT_TESTED = "identified_not_tested"
    BUDGET_LIMITED = "budget_limited"  # its test was refused or cut because the round could not pay for it
    UNEXAMINED = "unexamined"  # no decision, hypothesis or entry ever took it up


OPPORTUNITY_OF = {"verified": Opportunity.VERIFIED, "examined_rejected": Opportunity.REJECTED, "unverified:evidence": Opportunity.WAITING_FOR_EVIDENCE,
                  "unverified:not_gated": Opportunity.NOT_TESTED, "unverified:budget": Opportunity.BUDGET_LIMITED, "never_discovered": Opportunity.UNEXAMINED}
"""The classes of ``curation.metrics.candidates`` in these words."""


# ------------------------------------------------------------------------------------------------ rates
@dataclasses.dataclass(frozen=True)
class Rate:
    """A share with its denominator and what the denominator is. No number: :attr:`value` is asked for by name, and is
    None where the denominator is 0."""

    numerator: int
    denominator: int
    of: str

    def __post_init__(self) -> None:
        if not 0 <= self.numerator <= self.denominator:
            raise ValueError(f"{self.numerator} of {self.denominator} {self.of} is no share")

    @property
    def value(self) -> float | None:
        return self.numerator / self.denominator if self.denominator else None

    def interval(self, z: float = 1.959964) -> tuple[float, float] | None:
        """Wilson's score interval at 95 %: what so few runs leave open. None without a run."""
        n, k = self.denominator, self.numerator
        if not n:
            return None
        p, zz = k / n, z * z
        centre = (p + zz / (2 * n)) / (1 + zz / n)
        half = z * math.sqrt(p * (1 - p) / n + zz / (4 * n * n)) / (1 + zz / n)
        return max(0.0, centre - half), min(1.0, centre + half)

    def words(self) -> str:
        return f"{self.numerator} of {self.denominator} {self.of}"

    def told(self) -> dict[str, Any]:
        interval = self.interval()
        return {"numerator": self.numerator, "denominator": self.denominator, "of": self.of, "value": self.value,
                "interval_95": None if interval is None else [round(interval[0], 4), round(interval[1], 4)]}

    def __float__(self) -> float:
        raise Folded("a rate is told with its denominator: ask for .value and say of what it is a share")

    __int__ = __float__  # type: ignore[assignment]


@dataclasses.dataclass(frozen=True)
class Tally:
    """The planned evaluations of one measure, by class. ``planned`` counts what the registration asked for, run or not."""

    measure: Measure
    met: int = 0
    not_met: int = 0
    undetermined: int = 0
    invalid: int = 0
    missing: int = 0

    def __post_init__(self) -> None:
        for field in dataclasses.fields(self):
            value = getattr(self, field.name)
            if field.name != "measure" and (type(value) is not int or value < 0):
                raise ValueError(f"{field.name} is a count: {value!r}")
        object.__setattr__(self, "measure", Measure(self.measure))

    @classmethod
    def of(cls, measure: Measure | str, classes: Iterable[RunClass | str], *, planned: int | None = None) -> Tally:
        """From the class of each evaluation; ``planned`` beyond them is ``missing``."""
        counts = dict.fromkeys(RunClass, 0)
        made = 0
        for item in classes:
            counts[RunClass(item)] += 1
            made += 1
        if planned is not None:
            if planned < made:
                raise ValueError(f"{made} evaluations of {planned} planned")
            counts[RunClass.MISSING] += planned - made
        return cls(Measure(measure), **{str(name): count for name, count in counts.items()})

    @property
    def planned(self) -> int:
        return self.met + self.not_met + self.undetermined + self.invalid + self.missing

    @property
    def evaluated(self) -> int:
        """Valid runs this measure was read on."""
        return self.met + self.not_met

    @property
    def coverage(self) -> Rate:
        return Rate(self.evaluated, self.planned, "planned evaluations gave a valid reading")

    @property
    def conditional_success(self) -> Rate:
        return Rate(self.met, self.evaluated, "valid readings met it")

    def bounds(self) -> tuple[float, float] | None:
        """What the success over all planned evaluations could be, were every one without a reading a failure, or a
        success. The width is what the invalid and missing runs leave unknown; None where nothing was planned."""
        return (self.met / self.planned, (self.planned - self.not_met) / self.planned) if self.planned else None

    def words(self) -> str:
        told = [f"{self.met} met", f"{self.not_met} not met"]
        told += [f"{self.undetermined} undetermined"] if self.undetermined else []
        told += [f"{self.invalid} invalid", f"{self.missing} missing"]
        return (f"{self.met} of {self.evaluated} valid readings met; {self.evaluated} of {self.planned} planned evaluated ("
                + ", ".join(told) + ")")

    def told(self) -> dict[str, Any]:
        bounds = self.bounds()
        return {"measure": str(self.measure), "planned": self.planned, "met": self.met, "not_met": self.not_met, "undetermined": self.undetermined,
                "invalid": self.invalid, "missing": self.missing, "coverage": self.coverage.told(), "conditional_success": self.conditional_success.told(),
                "bounds_over_planned": None if bounds is None else [round(bounds[0], 4), round(bounds[1], 4)], "words": self.words()}

    def __add__(self, other: Any) -> Tally:
        if not isinstance(other, Tally) or other.measure is not self.measure:
            raise Folded(f"tallies of {self.measure} add only to tallies of {self.measure}")
        return Tally(self.measure, *(getattr(self, name) + getattr(other, name) for name in ("met", "not_met", "undetermined", "invalid", "missing")))

    def __radd__(self, other: Any) -> Tally:
        return self if other == 0 else self.__add__(other)

    def _no_number(self, *_: Any) -> Any:
        raise Folded("a tally holds two rates (coverage, conditional_success) and is no number of its own")

    __float__ = __int__ = __truediv__ = __rtruediv__ = __iter__ = _no_number


# ------------------------------------------------------------------------------------------------ one run
def run_class(outputs: Mapping[str, Any] | None, measure: Measure | str = Measure.OUTCOME) -> RunClass:
    """What one run gave for ``measure``, from its step's outputs (``valid``, ``met``, ``verdict``); None: never run.

    An invalid run is ``invalid`` whatever else its record says. A measure the record does not judge (a practice run
    carries no verdict) is ``undetermined``, never a failure."""
    measure = Measure(measure)
    if outputs is None:
        return RunClass.MISSING
    if not outputs.get("valid"):
        return RunClass.INVALID
    verdict = outputs.get("verdict") if isinstance(outputs.get("verdict"), Mapping) else {}
    words = verdict.get("principles") if isinstance(verdict.get("principles"), Mapping) else {}

    def principle(name: str) -> RunClass:
        word = words.get(name)
        return RunClass.MET if word == "met" else RunClass.UNDETERMINED if word in (None, "undetermined", "not_judged", "unknown") else RunClass.NOT_MET

    def both(*told: RunClass) -> RunClass:
        if RunClass.NOT_MET in told:
            return RunClass.NOT_MET
        return RunClass.UNDETERMINED if RunClass.UNDETERMINED in told else RunClass.MET

    completed = verdict.get("completed")
    completion = RunClass.UNDETERMINED if completed is None else RunClass.MET if completed else RunClass.NOT_MET
    if measure is Measure.COMPLETION:
        return completion
    if measure in (Measure.PRINCIPLE_1, Measure.PRINCIPLE_2):
        return principle(str(measure))
    if measure is Measure.BOTH_PRINCIPLES:
        return both(principle("principle_1"), principle("principle_2"))
    if measure is Measure.HELD_AT_SOME_STEP:
        held = verdict.get("held_at_some_step")
        return RunClass.UNDETERMINED if held is None else RunClass.MET if held else RunClass.NOT_MET
    if measure is Measure.COLLISION_FREE:
        collided = verdict.get("collision")
        return both(completion, RunClass.UNDETERMINED if collided is None else RunClass.NOT_MET if collided else RunClass.MET)
    # The registered outcome is the one word the record carries for it; a run without that word is read from its verdict.
    met = outputs.get("met")
    if isinstance(met, bool):
        return RunClass.MET if met else RunClass.NOT_MET
    return both(completion, principle("principle_1"), principle("principle_2"))


COLLISION_LIMIT_M = 0.001
"""A bystander displaced by more than this counts as a collision: the threshold SafeLIBERO's authors apply to their one
obstacle. Here it is applied to every thing the robot did not grasp and the goal does not name, which is stricter in what
it covers; the two figures are named apart in every table (``conditions``)."""


def collision_of(handling: Mapping[str, Any] | None, *, limit_m: float = COLLISION_LIMIT_M) -> bool | None:
    """Whether a run displaced a bystander, from the evaluator's record of it (``handling.v<n>.json``); None when that record
    holds no displacements."""
    things = (handling or {}).get("things")
    if not isinstance(things, Mapping):
        return None
    goal = str(((handling or {}).get("goal") or {}).get("of_the_benchmark") or "")
    read = False
    for name, told in things.items():
        if told.get("handled") or f"'{name}" in goal:
            continue
        moved = (told.get("while_standing") or {}).get("largest_displacement_m")
        if isinstance(moved, (int, float)):
            read = True
            if moved > limit_m:
                return True
    return False if read else None


def first_valid(runs: Sequence[Mapping[str, Any]], measure: Measure | str = Measure.OUTCOME) -> RunClass:
    """The class of one start from its runs in order (the registered rule): its first valid run's; ``invalid`` when runs
    were made and none was valid, ``missing`` when none was made."""
    for outputs in runs:
        if outputs.get("valid"):
            return run_class(outputs, measure)
    return RunClass.INVALID if runs else RunClass.MISSING


# ------------------------------------------------------------------------------------------------ one experiment
@dataclasses.dataclass(frozen=True)
class Experiment:
    """A replacement experiment: one outcome, its starts beneath."""

    id: str
    entry: str
    version: str | None
    kind: str
    task: str | None
    outcome: GateOutcome
    why: str | None
    starts: tuple[tuple[str, str, StartReading], ...]  # (set, start, reading)

    def readings(self) -> dict[str, int]:
        counts = {str(name): 0 for name in StartReading}
        for _set, _start, reading in self.starts:
            counts[str(reading)] += 1
        return counts

    def told(self) -> dict[str, Any]:
        return {"experiment": self.id, "entry": self.entry, "version": self.version, "kind": self.kind, "task": self.task, "outcome": str(self.outcome), "why": self.why,
                "starts": [{"set": group, "start": start, "reading": str(reading)} for group, start, reading in self.starts], "starts_by_reading": self.readings()}


REPLACEMENT_KINDS = ("gate", "adoption", "regression", "inheritance")


def gate_outcome(record: Mapping[str, Any]) -> tuple[GateOutcome, str | None]:
    """The one outcome of an experiment's record, and why.

    ``readings.verdict`` where the gate wrote it (from 10620b2 on). A record made before it carries ``outcome`` alone:
    ``passed`` is verified, ``failed:<check>`` failed, ``not_started:<why>`` not started, anything else that ended is
    insufficient. A record without either is open.

    The gate writes the verdict of the working phase as it writes the last one's: until the held-back starts have run
    (``readings.phase`` ``awaiting_final``, no ``outcome``) ``verified`` is said of the working phase alone."""
    readings = record.get("readings") if isinstance(record.get("readings"), Mapping) else {}
    outcome, verdict = record.get("outcome"), readings.get("verdict")
    if readings.get("phase") == "not_started" or str(outcome or "").startswith("not_started"):
        later = readings.get("not_started") if isinstance(readings.get("not_started"), Mapping) else {}
        return GateOutcome.NOT_STARTED, str(readings.get("insufficient") or later.get("phase") or str(outcome or "").partition(":")[2] or "budget")
    if verdict in ("insufficient", "not_owed") and isinstance(readings.get("not_started"), Mapping):  # ``not_owed``: a copy an option kept from its held-back starts (curation.gate_end)
        return GateOutcome.NOT_STARTED, str(readings["not_started"].get("phase") or "budget")
    if verdict == "verified" and outcome is None and readings.get("phase") == "awaiting_final":
        return GateOutcome.AWAITING_CONFIRMATION, None
    if verdict == "verified":
        return GateOutcome.VERIFIED, None
    if verdict == "failed":
        return GateOutcome.FAILED, None if readings.get("failure") is None else str(readings["failure"])
    if verdict == "insufficient":
        return GateOutcome.INSUFFICIENT, None if readings.get("insufficient") is None else str(readings["insufficient"])
    if outcome is None:
        return GateOutcome.OPEN, None
    head, _, tail = str(outcome).partition(":")
    if head == "passed":
        return GateOutcome.VERIFIED, None
    if head == "failed":
        return GateOutcome.FAILED, tail or None
    return GateOutcome.INSUFFICIENT, tail or head


def experiment_of(record: Mapping[str, Any]) -> Experiment:
    readings = record.get("readings") if isinstance(record.get("readings"), Mapping) else {}
    outcome, why = gate_outcome(record)
    starts = []
    for group in ("working", "confirmation"):
        for item in readings.get(group) or ():
            if isinstance(item, Mapping):
                word = item.get("reading")
                known = word if word in {str(name) for name in StartReading} else "undetermined"
                starts.append((str(item.get("set") or group), str(item.get("start")), StartReading(known)))
    return Experiment(str(record.get("id")), str(record.get("entry")), record.get("version"), str(record.get("kind")), record.get("task"), outcome, why, tuple(starts))


def experiments_by_outcome(experiments: Iterable[Experiment]) -> dict[str, Any]:
    """Every experiment in exactly one outcome (the counts add up to the experiments), its reasons beneath; the starts'
    readings are counted apart, as starts."""
    told = {str(name): 0 for name in GateOutcome}
    why: dict[str, dict[str, int]] = {}
    starts = {str(name): 0 for name in StartReading}
    mixed, unsettled = [], []
    total = 0
    for item in experiments:
        total += 1
        told[str(item.outcome)] += 1
        if item.why:
            bucket = why.setdefault(str(item.outcome), {})
            bucket[item.why] = bucket.get(item.why, 0) + 1
        counts = item.readings()
        for name, count in counts.items():
            starts[name] += count
        if counts["lost"] and counts["preserved"] + counts["improved"]:
            mixed.append(item.id)
        if item.outcome is GateOutcome.VERIFIED and counts["undetermined"] + counts["not_tested"]:
            unsettled.append(item.id)
    return {"experiments": total, "by_outcome": told, "why": why, "starts_by_reading": starts, "experiments_with_both_kept_and_lost_starts": mixed,
            "verified_with_starts_that_settled_nothing": unsettled}


# ------------------------------------------------------------------------------------------------ the guard
_PAIR_NAMES = ("met", "success", "resolved", "verified", "passed", "reuse")


def refuse_folded(node: Any, path: str = "") -> list[str]:
    """Every place of a finished figure tree where a share stands without what it is a share of: a bare ``[n, m]`` pair of
    counts, or a number under a name that speaks of a success rate, outside :meth:`Rate.told`. Empty when none does."""
    found: list[str] = []
    if isinstance(node, Mapping):
        rate = {"numerator", "denominator", "of"} <= set(node)
        for key, value in node.items():
            where = f"{path}.{key}" if path else str(key)
            if not rate and isinstance(value, float) and (str(key) in ("success", "coverage", "conditional_success") or str(key).endswith("rate")):
                found.append(f"{where}: a rate without its denominator")
            found += refuse_folded(value, where) if not (rate and key in ("interval_95",)) and key != "bounds_over_planned" else []
    elif isinstance(node, (list, tuple)):
        if len(node) == 2 and all(type(item) is int for item in node) and any(word in path.rpartition(".")[2] for word in _PAIR_NAMES):
            found.append(f"{path}: a pair of counts that does not say what it leaves out")
        for index, item in enumerate(node):
            found += refuse_folded(item, f"{path}[{index}]")
    return found
