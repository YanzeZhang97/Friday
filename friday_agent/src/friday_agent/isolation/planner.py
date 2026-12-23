"""The planner: a bounded local search over a skill model, and the loop that executes what it chooses.

A skill model is what an actor hands over in place of a fixed program: a few
skills, each with the candidates it can be bound to (generated from the facts
observed in this episode), the conditions under which it is expected to work,
the effects it is expected to have, the code that executes it and the checks
that say afterwards what it did. This module is the generic part. It knows no
task, no thing in a scene and no number of a skill: every candidate,
condition, effect and check is a function of the model.

One episode: observe; while the goal is not observed, search from the
observed facts for a short sequence of skills whose predicted effects reach
the goal, execute its first step, observe again and judge the step against
what it predicted. The search is repeated after every executed step, so that
a binding always comes from the newest observation. A new plan that is not
the remainder of the last one, or that follows a step that failed, is a
revision; revisions are bounded.

Predicted facts never become observed facts. A search works on the observed
facts overlaid with predictions, each marked with the step that predicted
it. After a step only what ``observe`` returned counts: every prediction of
the step is compared with it (confirmed, contradicted, not observed), and the
conditions of later steps that had read a prediction which did not come true
are listed as invalidated before the next search starts from the observation.

How experience enters. Every condition and every effect of a model carries
the records that support its claim and the records that speak against it.
The planner turns the two counts into a reliability, ``(for + 1) / (for +
against + 2)``, and a sequence into an estimate: the product, over its
steps' conditions, of 1 (holds on observed facts), the reliability of the
effect that predicted what the condition read (holds on predicted facts),
``1 - r`` (fails) or ``1 - r / 2`` (unknown), times the reliability of the
effects the goal rests on. A step of this episode that did what it predicted
counts as one more record for the effects of its skill, one that failed or
deviated as one more against them. Under the ordering ``guided`` the sequence
with the best estimate is chosen (within ``tie_margin``: the cheapest, then
the shortest). Under ``neutral`` the estimates and the order in which a model
lists its candidates are not used: the shortest complete sequence is taken,
candidates in the order of their keys, and one that starts with the skill
that just failed comes last. Both orderings have the same skills, candidates,
bounds and execution checks, and neither chooses again a sequence that failed
in this episode with the same bindings while another is complete.

Only a ``required`` condition whose basis is geometry, a solver or a
definition excludes a candidate, and only when it fails. A learned or
hypothetical condition never excludes: it lowers the estimate. A condition
that is unknown on the observed facts can name facts to observe again, which
is done before anything is executed, and a best estimate below
``widen_below`` has the candidate lists asked for once more, longer.

Bounds (:class:`Bounds`): the depth of a sequence, the candidates a generator
is asked for, the generator calls of one pass of a search, the solver calls
and the perception calls made while observing and searching, the executed
steps of an episode, the revisions, the observations made for an unknown
condition. :class:`ToolGate` refuses a tool that sends control steps outside a
skill's ``execute`` (and ``finish``), and every tool while the source is loaded.

The model's own account (framework 0.12.0). A model may name a function
``conclude``. When it does, the planner calls it once at every ending of an
episode -- the goal observed, a bound reached, no sequence found, the episode
over -- with the last observed facts, the history of the executed steps and
the planner's own summary of the end, in a phase in which no tool that sends
control steps is available. What it returns is recorded as a row of kind
``conclusion`` and under ``conclusion`` in the result: what the model says of
the complete task (``complete``, ``incomplete``, ``unknown``), of each
requirement it was given (``held``, ``violated``, ``unknown``, with its
evidence), and, when it has one, a request for a revision with pointers to
the evidence. It is an account and nothing more: it declares nothing, it
repeats nothing, it starts nothing, and no decision of the episode reads it.
A model without the function runs exactly as before, row for row.

How the episode ended (framework 0.14.0). When the episode ends while the
program runs, the truncated result of the tool that met the end names the
public reason, for instance ``declared_done`` or ``step_budget``, and the
gate keeps the first reason it is shown. The row of kind ``end`` and the
result tell it under ``episode_end`` -- ``None`` when the planner ended by
itself -- and a model's ``conclude`` receives it in ``end``.

A pool of candidates (framework 0.18.0). A skill may declare ``pool``. Its
generator is then asked for ``max_candidates`` in every pass and returns its
whole bounded pool, in the order the model prefers, and the planner makes
the restriction of a pass: the first ``limit`` of the pool in the model's
order under ``guided``, the first ``limit`` in the order of the keys under
``neutral``. So the two orderings have the same pool, and what the model
prefers decides nothing under ``neutral``: neither which candidates a pass
sees nor in which order. A candidate of a pool may carry ``cost_steps`` of
its own, which is used for it in place of the skill's; an entry with
``rejected`` (a text: why) is a candidate the generator made and turned
down, recorded and never considered. Every call of such a generator is
recorded in the pass that made it (``generation``): what was asked, what was
returned, the pool with the rank of each candidate, what was rejected and
why, what was cut beyond the bound, and the solver and perception calls the
call made. A skill without the entry is asked for the limit of a pass and
restricts itself, and a model without a pool runs as before, row for row.

Search policy 2 (framework 0.19.0; versioned by itself: the entry ``policy``
of the options, apart from the bounds and from anything a model has learned).
A search chooses a sequence; it does not certify that its first step can be
carried out. A skill may declare ``validate``: a function of the facts and a
binding that says whether the motions the step needs are ``validated``,
``refused`` or ``unknown``, with its evidence. Under policy 2 the planner
calls it for the first step of the sequence it chose, before anything is
executed and in a phase in which no tool sends a control step. A step that
is refused is set aside and the choice is made again among the complete
sequences of the same pass that start otherwise; when none is left and the
pass was restricted, the candidate lists are widened once, whatever the
estimates say, so that a candidate deferred by the restriction can still be
taken. ``unknown`` (a timeout, a bound, a function that failed) is not a
refusal: such a step is set aside for this search only, is asked again at the
next, and is taken without a validation when nothing else was validated. A
refusal, and a validation, hold until a fact the function read changes or a
step is executed; after an executed step everything is validated again on
the new observation. The validations of an episode are bounded
(``max_validations``); beyond the bound a step is taken without one and told
as such. The validation of the first step is all that is asked: no later
step of a sequence is validated before its turn. Without the entry, or with
``{"version": 1}``, a search is what it was, row for row, also for a model
that declares ``validate``.

Evidence at a binding (framework 1.0.1; apart from the bounds, the policy and
the ordering). A model may hand over ``evidence``: for each skill the records
of its executed steps, each with the binding it was executed for (its numbers
and its labels) and whether the step went as predicted. The planner then
scores a sequence by its steps: the estimate is the product, over the steps,
of how far each is trusted to go as predicted for its binding (``step_score``)
and of what an advisory condition that fails or is unknown takes from it.
What an effect predicted is not weighed again where a later condition or the
goal reads it: the step's own factor says that its effects come true. A step
executed in this episode is a record like the others, and a binding that has
just failed is scored last, never at nothing: nothing learned excludes a
candidate. The same model, start and evidence give the same episode. Without
the entry a search is what it was, row for row.

An instance of a schema (framework 1.0.1; :mod:`.instance`). A skill may be
``wired``: its functions read the facts of the task through the wiring of its
ports and its parameters as known values, what they predict about a port is a
prediction about the fact it is wired to, and the rows tell the facts of the
task (with the ``port`` a fact was read by). Its bindings are recorded with
``ports`` and with its parameters among the ``parameters``; its functions, and
the history, hold the binding as its generator made it, and its key is made
from that. A skill without the entry is run as it was, row for row.

The module imports nothing of Friday outside this package and runs in the
program worker. The rows it hands to ``note`` are plain data.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, fields
from typing import Any

import numpy as np

from . import instance

STATUSES = ("holds", "fails", "unknown")
KINDS = ("required", "advisory")
HARD_BASES = ("geometry", "solver", "definition")
SOFT_BASES = ("learned", "hypothesis")
ORDERINGS = ("guided", "neutral")
EXECUTION_STATUSES = ("done", "failed", "cancelled")
VALIDATION_STATUSES = ("validated", "refused", "unknown")  # what a skill's `validate` says of the motions of a step (0.19.0)
SEARCH_POLICIES = (1, 2)  # 1: a search as it was up to 0.18.0; 2: the first step of what is chosen is validated first
AFTER_CANCEL = ("check", "failed")
ENTRY_POINT = "run_skill_model"
TASK_ACCOUNTS = ("complete", "incomplete", "unknown")  # what a model's `conclude` says of the complete task
REQUIREMENT_ACCOUNTS = ("held", "violated", "unknown")  # and of each requirement it was given

# The tools of a program by what they do. A contract test compares the first tuple with the
# motion tools of the public API and all three with the tools a program is given.
MOTION_TOOLS = (
    "step",
    "execute_trajectory",
    "set_gripper",
    "set_grippers",
    "move_to_joints",
    "move_to_pose",
    "move_synchronized",
    "open_gripper",
    "close_gripper",
    "go_home",
    "execute_release",
)
SOLVER_TOOLS = ("solve_ik", "plan_motion", "plan_synchronized_motion", "check_motion", "check_release")
# The public tools that are Friday's and not upstream's: the check of a path a program proposes (framework 0.23.0),
# the check of a release and the release that was checked (framework 0.35.0).
# Upstream's registry makes public only the names of upstream's shared tools, so a registry is told these as well.
FRIDAY_TOOLS = ("check_motion", "check_release", "execute_release")
PERCEPTION_TOOLS = ("segment_text", "segment_points", "localize_object", "generate_grasps")

TEXT = 400  # characters of a text in a row of the trace
ACCOUNT_TEXT = 1200  # characters of a text of a model's own account at the end of an episode
LISTED = 80  # candidates listed in the row of one pass of a search
_DEPTH = 12


class ToolRefused(RuntimeError):
    """A tool was called in a phase of the planner that may not call it, or beyond a bound."""


@dataclass(frozen=True)
class Bounds:
    """What one episode's search and execution may use. Every value is the campaign's."""

    max_depth: int = 3
    initial_candidates: int = 3
    max_candidates: int = 6
    max_expansions: int = 24
    max_solver_calls: int = 60
    max_perception_calls: int = 120
    max_execution_attempts: int = 4
    max_revisions: int = 2
    max_focus_observations: int = 2
    widen_below: float = 0.5
    tie_margin: float = 0.05

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            if field.name in ("widen_below", "tie_margin"):
                if type(value) not in (int, float) or not 0.0 <= value <= 1.0:
                    raise ValueError(f"{field.name} is a number from 0 to 1")
            elif type(value) is not int or value < (0 if field.name in ("max_revisions", "max_focus_observations") else 1):
                raise ValueError(f"{field.name} is a non-negative integer (at least 1 unless it bounds revisions or focus observations)")
        if self.initial_candidates > self.max_candidates:
            raise ValueError("initial_candidates is at most max_candidates")

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> Bounds:
        names = {field.name for field in fields(cls)}
        if not isinstance(mapping, Mapping) or set(mapping) != names:
            raise ValueError(f"the bounds of a search are exactly: {', '.join(sorted(names))}")
        return cls(**dict(mapping))

    def to_mapping(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SearchPolicy:
    """How a search settles on what is executed. Versioned by itself (framework 0.19.0).

    Version 1 is the search of every framework up to 0.18.0. Version 2 has the first step of the chosen sequence
    validated before it is executed, at most ``max_validations`` times in an episode.
    """

    version: int = 1
    max_validations: int = 0

    @classmethod
    def from_mapping(cls, mapping: Any) -> SearchPolicy:
        if mapping is None:
            return cls()
        wrong = ValueError('the search policy is {"version": 1} or {"version": 2, "max_validations": N} with N an integer of at least 1')
        if not isinstance(mapping, Mapping) or type(mapping.get("version")) is not int or mapping["version"] not in SEARCH_POLICIES:
            raise wrong
        if mapping["version"] == 1:
            if set(mapping) != {"version"}:
                raise wrong
            return cls()
        bound = mapping.get("max_validations")
        if set(mapping) != {"version", "max_validations"} or type(bound) is not int or bound < 1:
            raise wrong
        return cls(version=2, max_validations=bound)

    def to_mapping(self) -> dict[str, Any]:
        return {"version": 1} if self.version == 1 else {"version": self.version, "max_validations": self.max_validations}


# ------------------------------------------------------------------------------ plain data
def plain(value: Any, depth: int = 0) -> Any:
    """``value`` as plain data: what a fact, a binding and a row of the trace hold. ``ValueError`` otherwise."""
    if depth > _DEPTH:
        raise ValueError("nested too deeply")
    if value is None or type(value) in (bool, int, str):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("a number that is not finite")
        return value
    if isinstance(value, np.generic):
        return plain(value.item(), depth)
    if isinstance(value, np.ndarray):
        return plain(value.tolist(), depth)
    if isinstance(value, Mapping):
        if not all(type(key) is str for key in value):
            raise ValueError("a mapping whose keys are not all strings")
        return {key: plain(item, depth + 1) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [plain(item, depth + 1) for item in value]
    raise ValueError(f"a value of type {type(value).__name__} is not plain data")


def _rounded(value: Any) -> Any:
    if type(value) is float:
        return round(value, 4)
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_rounded(item) for item in value]
    return value


def key_of(skill: str, binding: Mapping[str, Any]) -> str:
    """The key of a candidate: its skill, roles and parameters, numbers to four decimals."""
    told = {"skill": skill, "roles": _rounded(binding.get("roles", {})), "parameters": _rounded(binding.get("parameters", {}))}
    return hashlib.sha256(json.dumps(told, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


def _text(value: Any) -> str:
    text = value if isinstance(value, str) else ("" if value is None else repr(value))
    return " ".join(text.split())[:TEXT]


def reliability(support: Any, counterexamples: Any) -> float:
    """How far a claim is trusted, from the records for it and against it (lists of them, or their numbers)."""
    favourable, against = _count(support), _count(counterexamples)
    return (favourable + 1) / (favourable + against + 2)


# --------------------------------------------------------------------------- evidence at a binding (1.0.1)
# A record is ``(context, y)``: the binding a step was executed for, as its numbers and its labels by the path of each
# leaf, and whether the claim came out true (1) or not (0). For a binding ``x`` the claim is ``Beta(a, b)`` with
#
#     w_i = rho + (1 - rho) * k(x, x_i)
#     a = weight * mean + sum w_i y_i          b = weight * (1 - mean) + sum w_i (1 - y_i)
#
# ``(mean, weight)`` is the prior (``(0.5, 2)``: one record for and one against, as in :func:`reliability`); ``rho`` is
# what a record counts whatever its binding; ``k`` says how near two bindings are: 0 when a role or a label differs,
# else 1 minus the largest difference of a number in units of that number's width, never below 0. The width of a
# number is ``factor`` times the range the records themselves cover, at least 1 % of the value and at least 0.001: a
# number that never varied supports its own value and nothing else. With ``rho = 1`` and the prior ``(0.5, 2)`` the
# mean is :func:`reliability`. Nothing here reads a clock, a random number or a file.
EVIDENCE_FORM = 1
EVIDENCE_PRIOR = (0.5, 2.0)
EVIDENCE_ROWS = 64  # records of one skill a model hands over at most
FLOOR_SHARE = 0.01  # a number's width is at least this share of its value
FLOOR = 0.001  # and at least this much
EPSILON = 0.02  # what is left of a step's score for a binding that has just failed in the episode


def _leaves(value: Any, path: str, numbers: dict[str, float], labels: dict[str, Any]) -> None:
    if isinstance(value, Mapping):
        for name in sorted(value, key=str):
            _leaves(value[name], f"{path}.{name}" if path else str(name), numbers, labels)
    elif isinstance(value, list | tuple):
        for index, item in enumerate(value):
            _leaves(item, f"{path}[{index}]", numbers, labels)
    elif isinstance(value, bool) or value is None or isinstance(value, str):
        labels[path] = value
    elif isinstance(value, int | float) and math.isfinite(value):
        numbers[path] = float(value)
    else:
        labels[path] = repr(value)


def binding_context(binding: Any) -> tuple[dict[str, float], dict[str, Any]]:
    """The numbers and the labels of a binding's roles and parameters, by the path of each leaf (its ``evidence`` text is
    no part of it), and, for a step of a schema's instance, its ``ports`` as labels: which facts of its task the
    instance was wired to is part of where the step was tried. A context (the pair, or ``{"numbers", "labels"}``) is
    returned as it is. A binding without ``ports`` reads as it did."""
    if isinstance(binding, list | tuple) and len(binding) == 2 and isinstance(binding[0], Mapping) and isinstance(binding[1], Mapping):
        return dict(binding[0]), dict(binding[1])
    if isinstance(binding, Mapping) and set(binding) == {"numbers", "labels"}:
        return dict(binding["numbers"] or {}), dict(binding["labels"] or {})
    numbers: dict[str, float] = {}
    labels: dict[str, Any] = {}
    if isinstance(binding, Mapping):
        _leaves({"roles": binding.get("roles") or {}, "parameters": binding.get("parameters") or {}}, "", numbers, labels)
        if isinstance(binding.get("ports"), Mapping):
            _leaves({"ports": dict(binding["ports"])}, "", numbers, labels)
    return numbers, labels


def covered_ranges(contexts: Any) -> dict[str, float]:
    """The range each number covers over ``contexts``."""
    low: dict[str, float] = {}
    high: dict[str, float] = {}
    for numbers, _labels in contexts:
        for name, value in numbers.items():
            low[name] = min(low.get(name, value), value)
            high[name] = max(high.get(name, value), value)
    return {name: high[name] - low[name] for name in low}


def number_width(a: float, b: float, covered: float = 0.0, factor: float = 1.0) -> float:
    return max(factor * covered, FLOOR_SHARE * max(abs(a), abs(b)), FLOOR)


def nearness(x: Any, y: Any, covered: Mapping[str, float] | None = None, factor: float = 1.0) -> float:
    """How near two contexts are, from 0 to 1. ``covered``: the range of each number over the records (none: the floor alone)."""
    if x[1] != y[1] or x[0].keys() != y[0].keys():
        return 0.0
    worst = 0.0
    for name, value in x[0].items():
        other = y[0][name]
        worst = max(worst, abs(value - other) / number_width(value, other, (covered or {}).get(name, 0.0), factor))
        if worst >= 1.0:
            return 0.0
    return 1.0 - worst


def posterior(records: Any, x: Any = None, *, prior: Any = EVIDENCE_PRIOR, rho: float = 1.0, factor: float = 1.0) -> dict[str, float]:
    """``Beta(a, b)`` of a claim at the context ``x`` (none: every record counts whole) from ``records`` (``(context, y)``):
    ``a``, ``b``, ``mean``, ``sd``; the weighted records for and against (``support``, ``against``), those near alone
    (``near_support``, ``near_against``), all of them (``all_support``, ``all_against``) and the nearest (``nearest``)."""
    records = list(records)
    covered = covered_ranges(item[0] for item in records) if x is not None else {}
    told = {"support": 0.0, "against": 0.0, "near_support": 0.0, "near_against": 0.0, "all_support": 0.0, "all_against": 0.0, "nearest": 0.0}
    for context, y in records:
        k = 1.0 if x is None else nearness(x, context, covered, factor)
        weight = 1.0 if x is None else rho + (1.0 - rho) * k
        which = ("support", "near_support", "all_support") if y else ("against", "near_against", "all_against")
        told[which[0]] += weight
        told[which[1]] += k
        told[which[2]] += 1.0
        told["nearest"] = max(told["nearest"], k)
    mean, weight = float(prior[0]), float(prior[1])
    a = weight * mean + told["support"]
    b = weight * (1.0 - mean) + told["against"]
    total = a + b
    told.update(a=a, b=b, mean=a / total, sd=math.sqrt(a * b / (total * total * (total + 1.0))))
    return told


def evidence_digest(entry: Any) -> str:
    """The SHA-256 of the evidence a model hands over, as the planner and the Host both take it."""
    return hashlib.sha256(json.dumps(entry, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


HANDED_FORM = 1  # what the Host hands the planner at the start of a run, beside the program (1.0.1)


def handed_digest(part: Any) -> str:
    """The SHA-256 of what the Host hands the planner at the start of a run, as the planner and the Host both take it."""
    return hashlib.sha256(json.dumps(part, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def with_handed(model: Any, handed: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """``model`` as the planner reads it once the Host has handed ``handed`` at the start of the run, and what the
    ``start`` row says of it (``{"form", "sha256", "claims", "evidence"}``).

    ``handed`` (its JSON text, or the mapping): ``{"form": 1, "claims": {"<skill>": {"conditions": {"<name>": [for,
    against]}, "effects": {...}}}, "evidence": <as a model's entry ``evidence``, or null>}``. The two numbers of a
    named claim take the place of the model's ``support`` and ``counterexamples``, and the entry ``evidence``, where
    the key is there, the place of the model's. Nothing else of the model is read or changed: the program, its
    functions, its bounds and its options are what the bundle holds. ``ValueError`` says what is wrong.
    """
    if type(handed) is str:
        handed = json.loads(handed)
    if not isinstance(handed, Mapping) or type(handed.get("form")) is not int or handed.get("form") != HANDED_FORM or set(handed) - {"form", "claims", "evidence"}:
        raise ValueError(f"what a run is handed at its start is a mapping of form {HANDED_FORM} with `claims` and `evidence` at most")
    if not isinstance(model, Mapping):
        raise ValueError("what a run is handed at its start is applied to a skill model given as a mapping")
    told = dict(model)
    claims = handed.get("claims")
    counted = 0
    if claims is not None:
        if not isinstance(claims, Mapping):
            raise ValueError("what a run is handed at its start: `claims` is a mapping by skill")
        skills: list[Any] = []
        for entry in model.get("skills") or ():
            mine = claims.get(entry.get("name")) if isinstance(entry, Mapping) else None
            if isinstance(mine, Mapping):
                entry = dict(entry)
                for key in ("conditions", "effects"):
                    numbers = mine.get(key)
                    if not isinstance(numbers, Mapping) or not isinstance(entry.get(key), list | tuple):
                        continue
                    items: list[Any] = []
                    for item in entry[key]:
                        pair = numbers.get(item.get("name")) if isinstance(item, Mapping) else None
                        if pair is not None:
                            if not isinstance(pair, list | tuple) or len(pair) != 2 or any(type(number) is not int or number < 0 for number in pair):
                                raise ValueError("what a run is handed at its start: a claim is given two counts, for and against")
                            item = {**item, "support": pair[0], "counterexamples": pair[1]}
                            counted += 1
                        items.append(item)
                    entry[key] = items
            skills.append(entry)
        told["skills"] = skills
    if "evidence" in handed:
        told["evidence"] = handed["evidence"]
    return told, {"form": HANDED_FORM, "sha256": handed_digest(handed), "claims": counted, "evidence": handed.get("evidence") is not None}


def read_evidence(entry: Any) -> dict[str, Any] | None:
    """The evidence a model hands over (``EVIDENCE_FORM``), checked; None when it hands none. ``ValueError`` says what is wrong."""
    if entry is None:
        return None
    if not isinstance(entry, Mapping) or type(entry.get("form")) is not int or entry.get("form") != EVIDENCE_FORM:
        raise ValueError(f"skill model: `evidence` is a mapping of form {EVIDENCE_FORM}")
    if set(entry) - {"form", "prior", "rho", "width", "z", "epsilon", "rows"}:
        raise ValueError("skill model: `evidence` has: form, prior, rho, width, z, epsilon, rows")
    prior = entry.get("prior", EVIDENCE_PRIOR)
    if not (isinstance(prior, list | tuple) and len(prior) == 2 and all(type(item) in (int, float) for item in prior) and 0.0 < prior[0] < 1.0 and prior[1] > 0.0):
        raise ValueError("skill model: evidence.prior is a mean between 0 and 1 and a positive weight")
    told: dict[str, Any] = {"form": EVIDENCE_FORM, "prior": (float(prior[0]), float(prior[1]))}
    for name, default, low, high in (("rho", 1.0, 0.0, 1.0), ("width", 1.0, 0.0, 100.0), ("z", 0.0, -3.0, 3.0), ("epsilon", EPSILON, 0.0, 1.0)):
        value = entry.get(name, default)
        if type(value) not in (int, float) or not low <= value <= high or (name in ("width", "epsilon") and value <= 0.0):
            raise ValueError(f"skill model: evidence.{name} is a number from {low} to {high}")
        told[name] = float(value)
    rows = entry.get("rows", {})
    if not isinstance(rows, Mapping):
        raise ValueError("skill model: evidence.rows maps a skill to its records")
    told["rows"] = {}
    for skill, listed in rows.items():
        if type(skill) is not str or not isinstance(listed, list | tuple) or len(listed) > EVIDENCE_ROWS:
            raise ValueError(f"skill model: evidence.rows maps the name of a skill to at most {EVIDENCE_ROWS} records")
        records = []
        for item in listed:
            if not (isinstance(item, list | tuple) and len(item) == 3 and isinstance(item[0], Mapping) and isinstance(item[1], Mapping) and type(item[2]) is int and item[2] in (0, 1)):
                raise ValueError(f"skill model: a record of evidence.rows.{skill} is [numbers, labels, 0 or 1]")
            if not all(type(name) is str and type(value) in (int, float) and math.isfinite(value) for name, value in item[0].items()):
                raise ValueError(f"skill model: the numbers of a record of evidence.rows.{skill} are finite numbers by name")
            records.append(((dict(item[0]), dict(item[1])), item[2]))
        told["rows"][skill] = records
    told["sha256"] = evidence_digest(entry)
    return told


def step_score(evidence: Mapping[str, Any], skill: str, binding: Any, episode: Any = (), failed: Any = ()) -> dict[str, float]:
    """What a step of ``skill`` with ``binding`` multiplies the estimate of its sequence by (``q``), and what it rests on.

    ``evidence``: :func:`read_evidence`. ``episode``: ``(binding, 1 or 0)`` of the steps of this skill executed in this
    episode, records like the others. ``failed``: the bindings of this skill that failed since the scene last changed:
    the nearer ``binding`` is to one of them (within the floor of each number), the less is left of its score, down to
    ``epsilon`` of it. ``q`` is the mean of the posterior moved by ``z`` standard deviations, between ``epsilon`` and 1,
    times that; it is never 0.
    """
    x = binding_context(binding)
    records = [*evidence["rows"].get(skill, ()), *((binding_context(done), y) for done, y in episode)]
    told = posterior(records, x, prior=evidence["prior"], rho=evidence["rho"], factor=evidence["width"])
    epsilon = evidence["epsilon"]
    again = max((nearness(x, binding_context(item)) for item in failed), default=0.0)
    bound = min(1.0, max(epsilon, told["mean"] + evidence["z"] * told["sd"]))
    told.update(again=again, q=bound * (1.0 - (1.0 - epsilon) * again))
    return told


# ----------------------------------------------------------------------------------- facts
class Facts:
    """The facts of one moment by name: observed in this episode, or predicted by a step of a sequence under search.

    A model reads them and cannot change them. ``get`` returns the value of a
    fact or the default when it is not known; ``source`` says ``observed`` or
    ``predicted`` (``None``: not known); ``evidence`` is the text it came with.
    """

    __slots__ = ("_records", "_reads", "_wired")

    def __init__(self, records: Mapping[str, Mapping[str, Any]] | None = None, wired: Mapping[str, Any] | None = None) -> None:
        self._records = dict(records or {})
        self._reads: set[str] | None = None
        self._wired = wired  # the instance whose view of a task's facts these are (:mod:`.instance`); None: the facts themselves

    def _touch(self, name: Any) -> Mapping[str, Any] | None:
        if self._reads is not None and isinstance(name, str):
            self._reads.add(name)
        return self._records.get(name) if isinstance(name, str) else None

    def get(self, name: str, default: Any = None) -> Any:
        record = self._touch(name)
        return default if record is None else copy.deepcopy(record["value"])

    def known(self, name: str) -> bool:
        return self._touch(name) is not None

    def source(self, name: str) -> str | None:
        record = self._touch(name)
        return None if record is None else record["source"]

    def evidence(self, name: str) -> str:
        record = self._touch(name)
        return "" if record is None else record["evidence"]

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._records))


def _overlaid(facts: Facts, predicted: Mapping[str, Mapping[str, Any] | None]) -> Facts:
    records = dict(facts._records)
    for name, record in predicted.items():
        if record is None:
            records.pop(name, None)  # predicted to be unknown afterwards
        else:
            records[name] = record
    return Facts(records)


def _given(skill: _Skill, binding: Mapping[str, Any]) -> dict[str, Any]:
    """A copy of ``binding`` as the functions of ``skill`` are called with it: whole, or, for an instance of a schema, as its generator made it."""
    return copy.deepcopy(dict(binding) if skill.wired is None else instance.given(binding, skill.wired))


def _fingerprint(record: Mapping[str, Any] | None) -> str:
    """What a function that read a fact saw of it: whether it is known, where it came from, its value."""
    if record is None:
        return "unknown"
    return record["source"] + ":" + json.dumps(record["value"], sort_keys=True, separators=(",", ":"))


def _told(facts: Facts) -> dict[str, Any]:
    return {name: {"value": record["value"], "evidence": record["evidence"]} for name, record in sorted(facts._records.items())}


# ------------------------------------------------------------------------------- the gate
def _end_reason(result: Any) -> str | None:
    """The public reason of the end of the episode as a truncated result names it; ``None`` when it names none.

    An action names it under ``error.details["reason"]``, a single step under ``diagnostics["episode_end"]``.
    """
    details = getattr(getattr(result, "error", None), "details", None)
    for holder, key in ((details, "reason"), (getattr(result, "diagnostics", None), "episode_end")):
        reason = holder.get(key) if isinstance(holder, Mapping) else None
        if isinstance(reason, str) and reason:
            return _text(reason)
    return None


class ToolGate:
    """Which tools the present phase of the planner may call, and the count of what was called."""

    def __init__(self, bounds: Bounds | None = None) -> None:
        self.bounds = bounds if bounds is not None else Bounds()  # the planner sets the bounds of its options
        self.phase = "load"
        self.over = False
        self.ended: str | None = None  # the public reason of the end of the episode: the first a truncated result named
        self.planning = {"solver": 0, "perception": 0}
        self.execution = {"solver": 0, "perception": 0, "motion": 0}

    def before(self, name: str) -> None:
        phase = self.phase
        if phase == "load":
            raise ToolRefused(
                f"{name}: no tool is available while the source is loaded; tools are called by the functions of the "
                "skill model, when the planner calls them"
            )
        leaf = name.rsplit(".", 1)[-1]
        acting = phase in ("execute", "finish")
        if leaf in MOTION_TOOLS:
            if not acting:
                raise ToolRefused(
                    f"{name}: a tool that sends control steps is called by a skill's `execute` or by `finish` only; "
                    f"this call came while the planner was in its `{phase}` phase"
                )
            self.execution["motion"] += 1
            return
        for kind, tools, bound in (
            ("solver", SOLVER_TOOLS, self.bounds.max_solver_calls),
            ("perception", PERCEPTION_TOOLS, self.bounds.max_perception_calls),
        ):
            if leaf in tools:
                if acting:
                    self.execution[kind] += 1
                elif self.planning[kind] >= bound:
                    raise ToolRefused(
                        f"{name}: the bound on {kind} calls made while observing and searching is reached ({bound} in an episode)"
                    )
                else:
                    self.planning[kind] += 1

    def after(self, name: str, result: Any) -> None:
        if name.rsplit(".", 1)[-1] in MOTION_TOOLS and getattr(result, "truncated", False) is True:
            self.over = True  # the episode ended: no further control step is sent
            if self.ended is None:
                self.ended = _end_reason(result)


# ------------------------------------------------------------------------------ the model
@dataclass(frozen=True)
class _Condition:
    name: str
    kind: str  # as the planner uses it: `required` only with a hard basis
    declared_kind: str
    basis: str
    check: Callable[..., Any]
    observe: tuple[str, ...]
    reliability: float


@dataclass(frozen=True)
class _Effect:
    name: str
    predict: Callable[..., Any]
    tolerance: Any
    supported: int
    contradicted: int


@dataclass(frozen=True)
class _Skill:
    name: str
    candidates: Callable[..., Any]
    conditions: tuple[_Condition, ...]
    effects: tuple[_Effect, ...]
    execute: Callable[..., Any]
    completion: Callable[..., Any] | None
    deviation: Callable[..., Any] | None
    after_cancel: Mapping[str, str]
    cost_steps: float
    pool: bool = False  # its generator returns a whole bounded pool and the planner restricts a pass (0.18.0)
    validate: Callable[..., Any] | None = None  # says whether the motions of a step are validated (0.19.0, search policy 2)
    wired: Mapping[str, Any] | None = None  # the instance of a schema this skill is (1.0.1): :mod:`.instance`


@dataclass(frozen=True)
class _Model:
    observe: Callable[..., Any]
    goal: Callable[..., Any]
    finish: Callable[..., Any] | None
    skills: tuple[_Skill, ...]
    conclude: Callable[..., Any] | None = None  # the model's own account at the end of an episode (0.12.0)
    evidence: Mapping[str, Any] | None = None  # the records of its skills' steps with their bindings (1.0.1): :func:`read_evidence`


def _count(value: Any) -> int:
    """The number of records of a claim: given as a number, or as the list of the records."""
    if type(value) is int and value >= 0:
        return value
    return len(value) if isinstance(value, list | tuple) else 0


def _function(value: Any, where: str, optional: bool = False) -> Any:
    if value is None and optional:
        return None
    if not callable(value):
        raise ValueError(f"skill model: {where} is not a function")
    return value


def _name(value: Any, where: str) -> str:
    if type(value) is not str or not value:
        raise ValueError(f"skill model: {where} is not a name")
    return value


def read_model(mapping: Any) -> _Model:
    """The model as the planner runs it, from the mapping the composed program hands over."""
    if not isinstance(mapping, Mapping):
        raise ValueError("skill model: not a mapping")
    skills: list[_Skill] = []
    entries = mapping.get("skills")
    if not isinstance(entries, list | tuple) or not entries:
        raise ValueError("skill model: `skills` is a list of at least one skill")
    for index, entry in enumerate(entries):
        if not isinstance(entry, Mapping):
            raise ValueError(f"skill model: skills[{index}] is not a mapping")
        name = _name(entry.get("name"), f"skills[{index}].name")
        conditions: list[_Condition] = []
        for position, item in enumerate(entry.get("conditions") or ()):
            where = f"{name}.conditions[{position}]"
            declared, basis = item.get("kind"), item.get("basis")
            if declared not in KINDS or basis not in HARD_BASES + SOFT_BASES:
                raise ValueError(f"skill model: {where} needs a kind ({', '.join(KINDS)}) and a basis ({', '.join(HARD_BASES + SOFT_BASES)})")
            conditions.append(
                _Condition(
                    name=_name(item.get("name"), f"{where}.name"),
                    kind="required" if declared == "required" and basis in HARD_BASES else "advisory",
                    declared_kind=declared,
                    basis=basis,
                    check=_function(item.get("check"), f"{where}.check"),
                    observe=tuple(fact for fact in (item.get("observe") or ()) if type(fact) is str),
                    reliability=reliability(item.get("support"), item.get("counterexamples")),
                )
            )
        effects = tuple(
            _Effect(
                name=_name(item.get("name"), f"{name}.effects[{position}].name"),
                predict=_function(item.get("predict"), f"{name}.effects[{position}].predict"),
                tolerance=item.get("tolerance"),
                supported=_count(item.get("support")),
                contradicted=_count(item.get("counterexamples")),
            )
            for position, item in enumerate(entry.get("effects") or ())
        )
        after_cancel = dict(entry.get("after_cancel") or {})
        if any(then not in AFTER_CANCEL for then in after_cancel.values()):
            raise ValueError(f"skill model: {name}.after_cancel maps a reason to one of: {', '.join(AFTER_CANCEL)}")
        cost = entry.get("cost_steps", 0)
        if type(cost) not in (int, float) or cost < 0:
            raise ValueError(f"skill model: {name}.cost_steps is a non-negative number")
        pool = entry.get("pool", False)
        if type(pool) is not bool:
            raise ValueError(f"skill model: {name}.pool is true or false")
        skills.append(
            _Skill(
                name=name,
                candidates=_function(entry.get("candidates"), f"{name}.candidates"),
                conditions=tuple(conditions),
                effects=effects,
                execute=_function(entry.get("execute"), f"{name}.execute"),
                completion=_function(entry.get("completion"), f"{name}.completion", optional=True),
                deviation=_function(entry.get("deviation"), f"{name}.deviation", optional=True),
                after_cancel=after_cancel,
                cost_steps=float(cost),
                pool=pool,
                validate=_function(entry.get("validate"), f"{name}.validate", optional=True),
                wired=instance.read_wired(entry.get("wired"), f"{name}.wired"),
            )
        )
    if len({skill.name for skill in skills}) != len(skills):
        raise ValueError("skill model: two skills have one name")
    return _Model(
        observe=_function(mapping.get("observe"), "observe"),
        goal=_function(mapping.get("goal"), "goal"),
        finish=_function(mapping.get("finish"), "finish", optional=True),
        skills=tuple(skills),
        conclude=_function(mapping.get("conclude"), "conclude", optional=True),
        evidence=read_evidence(mapping.get("evidence")),
    )


# --------------------------------------------------------------------------- the planner
@dataclass
class _Node:
    steps: tuple[dict[str, Any], ...]
    facts: Facts
    estimate: float
    cost: float
    order: int = 0
    goal_evidence: str = ""

    @property
    def signature(self) -> tuple[str, ...]:
        return tuple(step["skill"] for step in self.steps)

    @property
    def identity(self) -> tuple[tuple[str, str], ...]:
        return tuple((step["skill"], step["key"]) for step in self.steps)


def _status(value: Any) -> tuple[str, str]:
    """A judgement of a model's function as a status and its evidence; what is not one is ``unknown``."""
    if isinstance(value, Mapping):
        status, evidence = value.get("status"), _text(value.get("evidence"))
    else:
        status, evidence = value, ""
    if status is True:
        status = "holds"
    elif status is False:
        status = "fails"
    if status not in STATUSES:
        return "unknown", evidence or "the function returned no status"
    return status, evidence


def _agrees(predicted: Any, observed: Any, tolerance: float) -> bool:
    if isinstance(predicted, bool) or isinstance(observed, bool) or isinstance(predicted, str) or isinstance(observed, str):
        return predicted == observed
    if isinstance(predicted, int | float) and isinstance(observed, int | float):
        return abs(predicted - observed) <= tolerance
    if isinstance(predicted, list) and isinstance(observed, list):
        return len(predicted) == len(observed) and all(_agrees(a, b, tolerance) for a, b in zip(predicted, observed, strict=True))
    if isinstance(predicted, dict) and isinstance(observed, dict):
        return all(key in observed and _agrees(item, observed[key], tolerance) for key, item in predicted.items())
    return predicted == observed


def _long(value: Any) -> str:
    text = value if isinstance(value, str) else ("" if value is None else repr(value))
    return " ".join(text.split())[:ACCOUNT_TEXT]


def account(value: Any) -> dict[str, Any]:
    """What a model's ``conclude`` returned, as the bounded plain data that is recorded.

    The form is checked lightly: a status that is not one of the form is
    recorded as ``unknown`` and told under ``problems``; texts are cut;
    what is not a mapping is kept as the text of its evidence. Nothing here
    judges whether the account is right.
    """
    problems: list[str] = []
    if not isinstance(value, Mapping):
        return {
            "task": "unknown",
            "requirements": [],
            "revision_request": None,
            "evidence": _long(value),
            "problems": ["`conclude` returned no mapping: kept as the text of its evidence"],
        }
    task = value.get("task")
    if task not in TASK_ACCOUNTS:
        problems.append(f"task is one of: {', '.join(TASK_ACCOUNTS)}")
        task = "unknown"
    requirements: list[dict[str, Any]] = []
    listed = value.get("requirements")
    if listed is not None and not isinstance(listed, list | tuple):
        problems.append("requirements is a list")
        listed = ()
    for index, item in enumerate((listed or ())[:LISTED]):
        if not isinstance(item, Mapping):
            problems.append(f"requirements[{index}] is not a mapping")
            continue
        status = item.get("status")
        if status not in REQUIREMENT_ACCOUNTS:
            problems.append(f"requirements[{index}].status is one of: {', '.join(REQUIREMENT_ACCOUNTS)}")
            status = "unknown"
        requirements.append({"name": _text(item.get("name")), "status": status, "evidence": _long(item.get("evidence"))})
    request = value.get("revision_request")
    told_request: dict[str, Any] | None = None
    if isinstance(request, Mapping):
        pointers = request.get("evidence")
        if isinstance(pointers, str):
            pointers = [pointers]
        elif not isinstance(pointers, list | tuple):
            pointers = []
        told_request = {
            "what": _long(request.get("what")),
            "why": _long(request.get("why")),
            "evidence": [_text(item) for item in pointers[:LISTED]],
        }
    elif request is not None:
        problems.append("revision_request is a mapping or nothing")
    return {
        "task": task,
        "requirements": requirements,
        "revision_request": told_request,
        "evidence": _long(value.get("evidence")),
        "problems": problems[:LISTED],
    }


class Planner:
    """One episode of a skill model: observation, bounded search, execution, checks and bounded revision."""

    def __init__(
        self,
        model: Any,
        options: Mapping[str, Any],
        *,
        gate: ToolGate | None = None,
        note: Callable[[dict[str, Any]], None] | None = None,
        handed: Mapping[str, Any] | None = None,
    ) -> None:
        self.model = read_model(model)
        self.handed = None if handed is None else dict(handed)  # what `with_handed` says of what the Host handed at the start (1.0.1)
        ordering = options.get("ordering") if isinstance(options, Mapping) else None
        if ordering not in ORDERINGS:
            raise ValueError(f"the ordering of a search is one of: {', '.join(ORDERINGS)}")
        self.ordering: str = ordering
        self.bounds = Bounds.from_mapping(options.get("bounds"))
        self.policy = SearchPolicy.from_mapping(options.get("policy"))
        self.gate = gate if gate is not None else ToolGate()
        self.gate.bounds = self.bounds
        self._note = note if note is not None else (lambda row: None)
        self.counters = {
            "observations": 0,
            "focus_observations": 0,
            "searches": 0,
            "passes": 0,
            "generator_calls": 0,
            "generator_reuses": 0,
            "candidates": 0,
            "condition_evaluations": 0,
            "sequences_complete": 0,
            "execution_attempts": 0,
            "revisions": 0,
        }
        self.history: list[dict[str, Any]] = []
        self.failed: set[tuple[tuple[str, str], ...]] = set()  # the sequences, with their bindings, that failed in this episode
        self.failed_skill: str | None = None  # the skill of the last executed step, when it failed or deviated
        self.in_episode: dict[str, list[int]] = {}  # per skill: steps of this episode that did, and did not, do what was predicted
        # A model with evidence (1.0.1): per skill, the steps of this episode with their bindings, and the bindings that
        # failed since the scene last changed.
        self.evidence = self.model.evidence
        self.episode_steps: dict[str, list[tuple[Any, int]]] = {}
        self.episode_failed: dict[str, list[Any]] = {}
        self.plans: list[list[str]] = []
        self._order = 0
        self._focused: set[str] = set()  # facts asked for since the last executed step
        self._goal_in_focus = False  # whether the last focused look of a search showed the goal
        self._generated: dict[tuple[str, int], list[tuple[dict[str, str], list[dict[str, Any]], str | None]]] = {}
        # A model with a pool (0.18.0): what the calls of its generators returned and cost, told in the pass that made them.
        self._pools = any(skill.pool for skill in self.model.skills)
        self._generation: list[dict[str, Any]] = []
        if self._pools:
            self.counters.update(
                {"pool_generator_calls": 0, "pool_candidates": 0, "candidates_rejected": 0, "solver_calls_generation": 0, "perception_calls_generation": 0}
            )
        # Search policy 2 (0.19.0): what the validations of first steps said, kept until a fact they read changes or a
        # step is executed. An unknown validation is never kept.
        self._validated: dict[tuple[str, str], dict[str, Any]] = {}
        self._no_plan_why: str | None = None
        if self.policy.version >= 2:
            self.counters.update(
                {
                    "validations": 0,
                    "validation_reuses": 0,
                    "validations_refused": 0,
                    "validations_unknown": 0,
                    "alternatives_after_validation": 0,
                    "widened_after_validation": 0,
                    "chosen_without_validation": 0,
                    "solver_calls_validation": 0,
                }
            )

    # ---- calling the model
    def _call(self, phase: str, function: Callable[..., Any], *arguments: Any) -> tuple[Any, str | None]:
        self.gate.phase = phase
        try:
            return function(*arguments), None
        except Exception as error:  # noqa: BLE001 - a function of the model that fails is told in the trace
            return None, _text(f"{type(error).__name__}: {error}")
        finally:
            self.gate.phase = "idle"

    def _read(self, phase: str, function: Callable[..., Any], facts: Facts, *arguments: Any) -> tuple[Any, list[dict[str, Any]], str | None]:
        """Call ``function(facts, ...)`` and tell which facts it read, each with its source."""
        facts._reads = set()
        try:
            value, error = self._call(phase, function, facts, *arguments)
        finally:
            reads, facts._reads = facts._reads, None
        told = []
        for name in sorted(reads):
            record = facts._records.get(name)
            told.append(
                {"fact": name, "source": "unknown" if record is None else record["source"], "by": None if record is None else record.get("by")}
            )
        return value, told if facts._wired is None else instance.reads(told, facts._wired), error

    def _seen(self, skill: _Skill, facts: Facts) -> Facts:
        """``facts`` as the functions of ``skill`` read them: themselves, or, for an instance of a schema, its view of them."""
        return facts if skill.wired is None else Facts(instance.view(facts._records, skill.wired), skill.wired)

    def tell(self, row: dict[str, Any]) -> None:
        self._note(row)

    # ---- observation
    def observe(self, previous: Facts | None, focus: list[str] | None) -> Facts:
        index = self.counters["observations"]
        self.counters["observations"] += 1
        value, error = self._call("observe", self.model.observe, previous, None if focus is None else list(focus))
        records: dict[str, dict[str, Any]] = {}
        unknown: list[str] = []
        problems: list[str] = []
        if error is None and not isinstance(value, Mapping):
            error = "observe returned no mapping of facts"
        if error is None:
            for name, item in value.items():
                if type(name) is not str or not name:
                    problems.append("a fact without a name")
                    continue
                if isinstance(item, Mapping) and "value" in item and set(item) <= {"value", "evidence"}:
                    content, evidence = item["value"], _text(item.get("evidence"))
                else:
                    content, evidence = item, ""
                if content is None:
                    unknown.append(name)
                    continue
                try:
                    content = plain(content)
                except ValueError as refusal:
                    problems.append(f"{name}: {refusal}")
                    continue
                records[name] = {"value": content, "source": "observed", "evidence": evidence, "by": None, "observation": index}
        facts = Facts(records)
        self.tell(
            {
                "kind": "observation",
                "index": index,
                "focus": focus,
                "facts": _told(facts),
                "unknown": sorted(unknown),
                "problems": problems[:LISTED],
                "error": error,
            }
        )
        return facts

    # ---- one candidate
    def _candidates(self, skill: _Skill, facts: Facts, limit: int, after: tuple[str, ...] = ()) -> tuple[list[dict[str, Any]], str | None]:
        """The candidates of ``skill`` on ``facts``. Within one search a generator is called once for the facts it read.

        A skill with a pool is asked for ``max_candidates`` whatever the limit of the pass, and the planner makes
        the restriction: the first ``limit`` of what it returned, which is in the model's order under ``guided``
        and in the order of the keys under ``neutral``.
        """
        asked = self.bounds.max_candidates if skill.pool else limit
        for snapshot, found, error in self._generated.get((skill.name, asked), ()):
            if all(_fingerprint(facts._records.get(name)) == mark for name, mark in snapshot.items()):
                self.counters["generator_reuses"] += 1
                return (found[:limit] if skill.pool else found), error
        self.counters["generator_calls"] += 1
        before = dict(self.gate.planning)
        value, reads, error = self._read("search", skill.candidates, self._seen(skill, facts), asked, copy.deepcopy(self.history))
        snapshot = {read["fact"]: _fingerprint(facts._records.get(read["fact"])) for read in reads}
        found: list[dict[str, Any]] = []
        seen: set[str] = set()
        rejected: list[dict[str, Any]] = []
        turned_down = dropped = 0
        if error is None and not isinstance(value, list | tuple):
            error = "the generator returned no list"
        for item in () if error is not None else (value if skill.pool else value[:asked]):
            if not isinstance(item, Mapping):
                continue
            try:
                binding = {
                    "roles": plain(item.get("roles") or {}),
                    "parameters": plain(item.get("parameters") or {}),
                    "evidence": _text(item.get("evidence")),
                }
            except ValueError:
                continue
            if not isinstance(binding["roles"], dict) or not isinstance(binding["parameters"], dict):
                continue
            if skill.pool and item.get("rejected") is not None:
                # A candidate the generator made and turned down: recorded with its reason, never considered.
                turned_down += 1
                if len(rejected) < LISTED:
                    kept = {"roles": binding["roles"], "parameters": binding["parameters"]}
                    rejected.append({"binding": kept if skill.wired is None else instance.recorded(kept, skill.wired), "why": _text(item.get("rejected"))})
                continue
            key = key_of(skill.name, binding)
            if skill.wired is not None:
                taken = sorted(set(binding["parameters"]) & set(skill.wired["parameters"]))
                if taken:  # one name for two values: which of them the step ran with could not be told from its binding
                    error = error or f"a candidate has a parameter named {', '.join(taken)}, which is a parameter of the skill's schema: it is left out"
                    continue
                binding = instance.recorded(binding, skill.wired)
            if key in seen:
                continue
            if skill.pool and len(found) >= asked:
                dropped += 1  # beyond the bound of a pool: cut in the model's order, under both orderings
                continue
            seen.add(key)
            candidate: dict[str, Any] = {"key": key, "binding": binding}
            if skill.pool:
                candidate["rank"] = len(found)  # where the model put it: the order a guided restriction takes
                cost = item.get("cost_steps")
                if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0:
                    candidate["cost_steps"] = float(cost)
            found.append(candidate)
        self.counters["candidates"] += len(found)
        if skill.pool:
            spent = {kind: self.gate.planning[kind] - before[kind] for kind in ("solver", "perception")}
            self.counters["pool_generator_calls"] += 1
            self.counters["pool_candidates"] += len(found)
            self.counters["candidates_rejected"] += turned_down
            self.counters["solver_calls_generation"] += spent["solver"]
            self.counters["perception_calls_generation"] += spent["perception"]
            self._generation.append(
                {
                    "skill": skill.name,
                    "after": list(after),
                    "asked": asked,
                    "returned": len(value) if isinstance(value, list | tuple) else 0,
                    "pool": [
                        {"key": candidate["key"], "rank": candidate["rank"], "cost_steps": candidate.get("cost_steps"), "binding": candidate["binding"]}
                        for candidate in found
                    ],
                    "rejected": rejected,
                    "rejected_omitted": turned_down - len(rejected),
                    "dropped_beyond_the_pool": dropped,
                    "solver_calls": spent["solver"],
                    "perception_calls": spent["perception"],
                    "error": error,
                }
            )
        if self.ordering == "neutral":
            found.sort(key=lambda candidate: candidate["key"])
        self._generated.setdefault((skill.name, asked), []).append((snapshot, found, error))
        return (found[:limit] if skill.pool else found), error

    def _conditions(self, skill: _Skill, facts: Facts, binding: Mapping[str, Any]) -> tuple[list[dict[str, Any]], float, str | None]:
        rows: list[dict[str, Any]] = []
        factor = 1.0
        excluded: str | None = None
        seen = self._seen(skill, facts)
        for condition in skill.conditions:
            self.counters["condition_evaluations"] += 1
            value, reads, error = self._read("search", condition.check, seen, _given(skill, binding))
            status, evidence = ("unknown", f"the check raised {error}") if error is not None else _status(value)
            if status == "holds":
                resting = [facts._records[read["fact"]]["reliability"] for read in reads if read["source"] == "predicted"]
                # With evidence (1.0.1) the factor of the step that predicted a fact says that its effects come true: not weighed again.
                weight = 1.0 if self.evidence is not None else min(resting, default=1.0)
            elif status == "fails":
                weight = 1.0 - condition.reliability
                if condition.kind == "required" and excluded is None:
                    excluded = condition.name
            else:
                weight = 1.0 - condition.reliability / 2.0
            factor *= weight
            rows.append(
                {
                    "name": condition.name,
                    "kind": condition.kind,
                    "declared_kind": condition.declared_kind,
                    "basis": condition.basis,
                    "status": status,
                    "evidence": evidence,
                    "reads": reads,
                    "reliability": round(condition.reliability, 4),
                    "weight": round(weight, 4),
                    "observe": list(condition.observe),
                }
            )
        return rows, factor, excluded

    def _predicted(self, skill: _Skill, facts: Facts, binding: Mapping[str, Any], step: str) -> tuple[dict[str, Any], list[str]]:
        predicted: dict[str, Any] = {}
        problems: list[str] = []
        seen = self._seen(skill, facts)
        for effect in skill.effects:
            value, error = self._call("search", effect.predict, seen, _given(skill, binding))
            if error is not None or not isinstance(value, Mapping):
                problems.append(f"{effect.name}: {error or 'the prediction is no mapping of facts'}")
                continue
            if skill.wired is not None:
                value, loose = instance.predicted(value, skill.wired)
                problems.extend(f"{effect.name}: {problem}" for problem in loose)
            for name, content in value.items():
                if type(name) is not str or not name:
                    continue
                if content is None:
                    predicted[name] = None
                    continue
                try:
                    content = plain(content)
                except ValueError as refusal:
                    problems.append(f"{effect.name}.{name}: {refusal}")
                    continue
                tolerance = effect.tolerance.get(name) if isinstance(effect.tolerance, Mapping) else effect.tolerance
                predicted[name] = {
                    "value": content,
                    "source": "predicted",
                    "evidence": f"effect `{effect.name}` of `{skill.name}`",
                    "by": step,
                    "effect": effect.name,
                    "reliability": self.effect_reliability(skill, effect),
                    "tolerance": float(tolerance) if type(tolerance) in (int, float) else 0.0,
                }
        return predicted, problems

    def effect_reliability(self, skill: _Skill, effect: _Effect) -> float:
        """The reliability of an effect: the model's records, and what the steps of this episode added to them."""
        did, did_not = self.in_episode.get(skill.name, (0, 0))
        return reliability(effect.supported + did, effect.contradicted + did_not)

    def _goal(self, facts: Facts) -> tuple[str, str, float, list[dict[str, Any]]]:
        value, reads, error = self._read("search", self.model.goal, facts)
        status, evidence = ("unknown", f"the goal check raised {error}") if error is not None else _status(value)
        resting = [facts._records[read["fact"]]["reliability"] for read in reads if read["source"] == "predicted"]
        return status, evidence, min(resting, default=1.0), reads

    # ---- one pass of a search
    def _pass(self, facts: Facts, limit: int, search: int, index: int) -> tuple[list[_Node], dict[str, Any]]:
        self.counters["passes"] += 1
        bounds = self.bounds
        frontier = [_Node(steps=(), facts=facts, estimate=1.0, cost=0.0)]
        complete: list[_Node] = []
        considered: list[dict[str, Any]] = []
        omitted = expansions = number = 0
        stopped: str | None = None
        focus: set[str] = set()
        self._generation = []
        for depth in range(1, bounds.max_depth + 1):
            if self.ordering == "guided":
                frontier.sort(key=lambda node: -node.estimate)  # stable: equal estimates keep their order
            children: list[_Node] = []
            for node in frontier:
                taken = {(step["skill"], step["key"]) for step in node.steps}
                for skill in self.model.skills:
                    if expansions >= bounds.max_expansions:
                        stopped = "max_expansions"
                        break
                    expansions += 1
                    candidates, error = self._candidates(skill, node.facts, limit, tuple(step["id"] for step in node.steps))
                    if error is not None:
                        considered.append({"depth": depth, "after": [step["id"] for step in node.steps], "skill": skill.name, "generator_error": error})
                    for candidate in candidates:
                        if (skill.name, candidate["key"]) in taken:
                            continue
                        number += 1
                        step_id = f"p{search}.{index}.{number}"
                        binding = candidate["binding"]
                        rows, factor, excluded = self._conditions(skill, node.facts, binding)
                        if depth == 1:
                            # Unknown about the present state, not about a prediction: looking again can settle it.
                            focus.update(fact for condition in rows if condition["status"] == "unknown" for fact in condition["observe"])
                        row: dict[str, Any] = {
                            "id": step_id,
                            "depth": depth,
                            "after": [step["id"] for step in node.steps],
                            "skill": skill.name,
                            "key": candidate["key"],
                            "binding": binding,
                            "conditions": rows,
                            "excluded_by": excluded,
                        }
                        if skill.pool:
                            row["pool_rank"] = candidate["rank"]
                            if "cost_steps" in candidate:
                                row["cost_steps"] = candidate["cost_steps"]
                        if excluded is None:
                            predicted, problems = self._predicted(skill, node.facts, binding, step_id)
                            after = _overlaid(node.facts, predicted)
                            status, evidence, resting, reads = self._goal(after)
                            if self.evidence is not None:
                                score = step_score(self.evidence, skill.name, binding, self.episode_steps.get(skill.name, ()), self.episode_failed.get(skill.name, ()))
                                factor *= score["q"]
                                resting = 1.0
                                row["score"] = {name: round(score[name], 4) for name in ("q", "mean", "sd", "support", "against", "nearest", "again")}
                            estimate = node.estimate * factor
                            step = {
                                "id": step_id,
                                "skill": skill.name,
                                "key": candidate["key"],
                                "binding": binding,
                                "conditions": rows,
                                "predicted": predicted,
                            }
                            # A candidate of a pool that carries a cost of its own costs that; every other the skill's.
                            child = _Node(steps=(*node.steps, step), facts=after, estimate=estimate, cost=node.cost + candidate.get("cost_steps", skill.cost_steps))
                            row.update(
                                predicted={name: None if record is None else record["value"] for name, record in predicted.items()},
                                prediction_problems=problems,
                                goal={"status": status, "evidence": evidence, "reads": reads},
                                estimate=round(estimate * (resting if status == "holds" else 1.0), 4),
                            )
                            if status == "holds":
                                child.estimate = estimate * resting
                                child.goal_evidence = evidence
                                child.order = self._order
                                self._order += 1
                                complete.append(child)
                            else:
                                children.append(child)
                        if len(considered) < LISTED:
                            considered.append(row)
                        else:
                            omitted += 1
                if stopped is not None:
                    break
            frontier = children
            if stopped is not None or not frontier:
                break
        self.counters["sequences_complete"] += len(complete)
        told = {
            "limit": limit,
            "considered": considered,
            "considered_omitted": omitted,
            "expansions": expansions,
            "stopped_by": stopped,
            "complete": [self._told_plan(node) for node in complete[:LISTED]],
            "unknown_names_to_observe": sorted(focus),
        }
        if self._pools:
            # The calls of the generators of pools that this pass made (a call that was reused is not listed again).
            told["generation"] = self._generation[:LISTED]
            told["generation_omitted"] = max(0, len(self._generation) - LISTED)
        return complete, told

    def _told_plan(self, node: _Node) -> dict[str, Any]:
        return {
            "steps": [{"id": step["id"], "skill": step["skill"], "key": step["key"], "binding": step["binding"]} for step in node.steps],
            "estimate": round(node.estimate, 4),
            "cost_steps": node.cost,
            "goal_evidence": node.goal_evidence,
        }

    def _choose(self, complete: list[_Node]) -> tuple[_Node | None, str]:
        if not complete:
            return None, "no sequence within the bounds is predicted to reach the goal"
        fresh = [node for node in complete if node.identity not in self.failed]
        note = ""
        if not fresh:
            fresh, note = complete, "; every complete sequence repeats one that failed in this episode"
        if self.ordering == "neutral":
            # No estimate is used. What the last step showed is: a sequence that starts with the skill
            # that just failed comes after those that do not.
            chosen = min(fresh, key=lambda node: (node.steps[0]["skill"] == self.failed_skill, len(node.steps), node.order))
            return chosen, "neutral ordering: the shortest complete sequence, candidates in the order of their keys" + note
        best = max(node.estimate for node in fresh)
        near = [node for node in fresh if node.estimate >= best - self.bounds.tie_margin]
        chosen = min(near, key=lambda node: (node.cost, len(node.steps), node.order))
        why = f"guided ordering: best estimate {best:.3f}"
        if len(near) > 1:
            why += f"; {len(near)} sequences within {self.bounds.tie_margin} of it, the cheapest taken"
        return chosen, why + note

    def search(self, facts: Facts) -> tuple[_Node | None, list[str]]:
        """One search from ``facts``: a first pass, and a second with longer candidate lists when the first leaves doubt.

        Returned with what was chosen: the facts that conditions which are unknown on the observed facts ask to be observed.
        """
        search = self.counters["searches"]
        self.counters["searches"] += 1
        self._generated.clear()
        bounds = self.bounds
        before = dict(self.gate.planning)
        complete, told = self._pass(facts, bounds.initial_candidates, search, 0)
        passes = [told]
        chosen, why = self._choose(complete)
        listed, widened = complete, False
        if (chosen is None or chosen.estimate < bounds.widen_below) and bounds.max_candidates > bounds.initial_candidates:
            wider, told = self._pass(facts, bounds.max_candidates, search, 1)
            passes.append(told)
            widened = True
            again, why_again = self._choose(wider)
            if again is not None:
                chosen, why = again, why_again + " (after the candidate lists were widened)"
                listed = wider
        row: dict[str, Any] = {"kind": "search", "index": search, "ordering": self.ordering, "passes": passes}
        self._no_plan_why = None
        if self.policy.version >= 2:
            chosen, why, row["validations"] = self._settle(facts, chosen, why, listed, passes, widened, search)
            if chosen is None:
                self._no_plan_why = why
        row.update(
            {
                "chosen": None if chosen is None else self._told_plan(chosen),
                "why": why,
                "solver_calls": self.gate.planning["solver"] - before["solver"],
                "perception_calls": self.gate.planning["perception"] - before["perception"],
            }
        )
        self.tell(row)
        return chosen, sorted({name for told in passes for name in told["unknown_names_to_observe"]})

    # ---- search policy 2: the first step of what is chosen is validated before it is executed
    def _validation(self, skill: _Skill, step: Mapping[str, Any], facts: Facts) -> tuple[str | None, dict[str, Any] | None]:
        """What ``skill.validate`` says of ``step`` on ``facts``; ``(None, None)`` when the bound on validations is reached.

        A validation and a refusal are kept and told again, without a call, while every fact the function read is
        what it was. ``unknown`` is never kept: it is asked again whenever the step is chosen again.
        """
        identity = (skill.name, step["key"])
        kept = self._validated.get(identity)
        if kept is not None and all(_fingerprint(facts._records.get(name)) == mark for name, mark in kept["snapshot"].items()):
            self.counters["validation_reuses"] += 1
            return kept["row"]["status"], {**kept["row"], "reused": True}
        if self.counters["validations"] >= self.policy.max_validations:
            return None, None
        self.counters["validations"] += 1
        before = dict(self.gate.planning)
        value, reads, error = self._read("validate", skill.validate, self._seen(skill, facts), _given(skill, step["binding"]))
        motions: Any = None
        if error is not None:
            status, evidence = "unknown", f"`validate` raised {error}"
        elif isinstance(value, Mapping) and value.get("status") in VALIDATION_STATUSES:
            status, evidence = value["status"], _text(value.get("evidence"))
            listed = value.get("motions")
            if isinstance(listed, list | tuple):
                try:
                    motions = plain(list(listed[:LISTED]))
                except ValueError:
                    motions = None  # what is not plain data is not kept
        else:
            status, evidence = "unknown", f"`validate` returned no status of a validation ({', '.join(VALIDATION_STATUSES)})"
        spent = {kind: self.gate.planning[kind] - before[kind] for kind in ("solver", "perception")}
        self.counters["solver_calls_validation"] += spent["solver"]
        if status != "validated":
            self.counters[f"validations_{status}"] += 1
        row = {
            "skill": skill.name,
            "key": step["key"],
            "binding": step["binding"],
            "status": status,
            "evidence": evidence,
            "motions": motions,
            "reads": [read["fact"] for read in reads],
            "solver_calls": spent["solver"],
            "perception_calls": spent["perception"],
            "reused": False,
        }
        if status != "unknown":
            snapshot = {read["fact"]: _fingerprint(facts._records.get(read["fact"])) for read in reads}
            self._validated[identity] = {"snapshot": snapshot, "row": row}
        else:
            self._validated.pop(identity, None)
        return status, row

    def _settle(
        self, facts: Facts, chosen: _Node | None, why: str, listed: list[_Node], passes: list[dict[str, Any]], widened: bool, search: int
    ) -> tuple[_Node | None, str, list[dict[str, Any]]]:
        """Have the first step of ``chosen`` validated; on a refusal take the next complete sequence, widening once.

        Returns what is executed next (``None``: nothing), why, and what every validation of this search said.
        """
        bounds = self.bounds
        told: list[dict[str, Any]] = []
        aside: dict[tuple[str, str], str] = {}  # first steps set aside in this search: refused or unknown
        waiting: list[_Node] = []  # complete sequences whose first step's validation was unknown
        while chosen is not None:
            step = chosen.steps[0]
            skill = next(item for item in self.model.skills if item.name == step["skill"])
            if skill.validate is None:
                break  # the skill declares no validation: its step is taken as before
            status, row = self._validation(skill, step, facts)
            if status is None:
                self.counters["chosen_without_validation"] += 1
                why += f"; the bound on validations is reached ({self.policy.max_validations} in an episode): taken without one"
                break
            told.append(row)
            if status == "validated":
                break
            aside[(skill.name, step["key"])] = status
            if status == "unknown":
                waiting.append(chosen)
            remaining = [node for node in listed if (node.steps[0]["skill"], node.steps[0]["key"]) not in aside]
            chosen, why_next = self._choose(remaining)
            if chosen is None and not widened and bounds.max_candidates > bounds.initial_candidates:
                # A candidate the restriction deferred stays recoverable: a complete sequence in the restricted pass
                # is no reason to stop when none of its first steps has a validated motion.
                listed, told_pass = self._pass(facts, bounds.max_candidates, search, len(passes))
                passes.append(told_pass)
                widened = True
                self.counters["widened_after_validation"] += 1
                remaining = [node for node in listed if (node.steps[0]["skill"], node.steps[0]["key"]) not in aside]
                chosen, why_next = self._choose(remaining)
                if chosen is not None:
                    why_next += " (the candidate lists were widened because no complete sequence of the restricted pass was left)"
            if chosen is not None:
                self.counters["alternatives_after_validation"] += 1
                refused = sum(1 for said in aside.values() if said == "refused")
                why = why_next + f"; {len(aside)} first step(s) set aside by a validation ({refused} refused, {len(aside) - refused} unknown)"
        if chosen is None and aside:
            if waiting:
                # Unknown is not refused: with nothing validated, the best of those is taken, and its `execute`
                # still asks for every motion it sends.
                chosen, why_kept = self._choose(waiting)
                self.counters["chosen_without_validation"] += 1
                why = why_kept + "; no first step was validated, and this one's validation was unknown, not a refusal: taken without a validation"
            else:
                why = "no complete sequence has a first step with a validated motion: every one was refused"
        return chosen, why, told

    def plan(self, facts: Facts) -> tuple[_Node | None, Facts]:
        """Search; while a condition of a first step is unknown and names facts not yet looked for, observe them and search again.

        Looking comes before acting: an unknown about the present state is settled by an observation where one
        can settle it, not by a preparation. The same facts are not asked for twice before a step is executed.
        When the second look shows the goal, nothing is searched for: no node, and the facts that show it.
        """
        self._goal_in_focus = False
        while True:
            chosen, named = self.search(facts)
            focus = [name for name in named if name not in self._focused]
            if not focus or self.counters["focus_observations"] >= self.bounds.max_focus_observations:
                return chosen, facts
            self.counters["focus_observations"] += 1
            self._focused.update(focus)
            facts = self.observe(facts, focus)
            if self._goal(facts)[0] == "holds":
                self._goal_in_focus = True
                return None, facts

    # ---- one executed step
    def execute(self, node: _Node, facts: Facts) -> tuple[str, Facts]:
        step = node.steps[0]
        skill = next(item for item in self.model.skills if item.name == step["skill"])
        binding = step["binding"]
        index = self.counters["execution_attempts"]
        self.counters["execution_attempts"] += 1
        self._focused.clear()
        self._validated.clear()  # the scene is another one after a step: everything is validated again (search policy 2)
        self.tell({"kind": "step_start", "index": index, "skill": skill.name, "key": step["key"], "binding": binding})
        before = self._seen(skill, facts)  # what `execute` and the two checks read, through the wiring of an instance
        value, error = self._call("execute", skill.execute, before, _given(skill, binding))
        if error is not None:
            status, evidence, reason = "failed", f"`execute` raised {error}", None
        elif isinstance(value, Mapping) and value.get("status") in EXECUTION_STATUSES:
            status, evidence, reason = value["status"], _text(value.get("evidence")), value.get("reason")
        else:
            status, evidence, reason = "done", "`execute` returned no status: taken as done, the checks decide", None
        after = self.observe(facts, None)
        now = self._seen(skill, after)

        effects: list[dict[str, Any]] = []
        for name, record in step["predicted"].items():
            seen = after._records.get(name)
            if record is None:
                verdict = "confirmed" if seen is None else "contradicted"
            elif seen is None:
                verdict = "not_observed"
            else:
                verdict = "confirmed" if _agrees(record["value"], seen["value"], record["tolerance"]) else "contradicted"
            effects.append(
                {
                    "fact": name,
                    "effect": None if record is None else record["effect"],
                    "predicted": None if record is None else record["value"],
                    "observed": None if seen is None else seen["value"],
                    "tolerance": None if record is None else record["tolerance"],
                    "verdict": verdict,
                }
            )
        completion: dict[str, Any] | None = None
        if skill.completion is not None:
            judged, failure = self._call("check", skill.completion, before, now, _given(skill, binding))
            told_status, told_evidence = ("unknown", f"the check raised {failure}") if failure is not None else _status(judged)
            completion = {"status": told_status, "evidence": told_evidence}
        deviations: list[dict[str, Any]] = []
        if skill.deviation is not None:
            judged, failure = self._call("check", skill.deviation, before, now, _given(skill, binding))
            if failure is not None:
                deviations.append({"what": "the deviation check raised", "evidence": failure})
            elif isinstance(judged, list | tuple):
                for item in judged[:LISTED]:
                    if isinstance(item, Mapping):
                        deviations.append({"what": _text(item.get("what")), "evidence": _text(item.get("evidence"))})
                    elif item:
                        deviations.append({"what": _text(item), "evidence": ""})

        contradicted = {effect["fact"] for effect in effects if effect["verdict"] == "contradicted"}
        unobserved = {effect["fact"] for effect in effects if effect["verdict"] == "not_observed"}
        after_cancel = skill.after_cancel.get(reason, "failed") if status == "cancelled" else None
        if status == "failed" or after_cancel == "failed":
            judgement = "failed"
        elif deviations:
            judgement = "deviated"
        elif contradicted or (completion is not None and completion["status"] == "fails"):
            judgement = "failed"
        elif unobserved or (completion is not None and completion["status"] == "unknown"):
            judgement = "unconfirmed"
        else:
            judgement = "as_predicted"
        # The conditions of later steps that had read what this step predicted and that did not come true.
        invalidated = [
            {"step": later["id"], "skill": later["skill"], "condition": condition["name"], "fact": read["fact"]}
            for later in node.steps[1:]
            for condition in later["conditions"]
            for read in condition["reads"]
            if read["by"] == step["id"] and read["fact"] in contradicted | unobserved
        ]
        self.history.append(
            {
                "skill": skill.name,
                "key": step["key"],
                "binding": _given(skill, binding),
                "execution": status,
                "reason": reason if isinstance(reason, str) else None,
                "judgement": judgement,
            }
        )
        record = self.in_episode.setdefault(skill.name, [0, 0])
        if judgement in ("failed", "deviated"):
            self.failed.add(node.identity)
            self.failed_skill = skill.name
            record[1] += 1
            if self.evidence is not None:
                self.episode_steps.setdefault(skill.name, []).append((copy.deepcopy(binding), 0))
                self.episode_failed.setdefault(skill.name, []).append(copy.deepcopy(binding))
        else:
            # The scene is another one now: what failed before this step says nothing about it.
            self.failed.clear()
            self.failed_skill = None
            self.episode_failed.clear()
            if judgement == "as_predicted":
                record[0] += 1
                if self.evidence is not None:
                    self.episode_steps.setdefault(skill.name, []).append((copy.deepcopy(binding), 1))
        self.tell(
            {
                "kind": "step",
                "index": index,
                "skill": skill.name,
                "key": step["key"],
                "execution": {"status": status, "evidence": evidence, "reason": reason if isinstance(reason, str) else None, "after_cancel": after_cancel},
                "effects": effects,
                "completion": completion,
                "deviations": deviations,
                "invalidated": invalidated,
                "judgement": judgement,
                "episode_over": self.gate.over,
            }
        )
        return judgement, after

    # ---- the episode
    def run(self) -> dict[str, Any]:
        bounds = self.bounds
        self.tell(
            {
                "kind": "start",
                "ordering": self.ordering,
                "bounds": bounds.to_mapping(),
                **({"search_policy": self.policy.to_mapping()} if self.policy.version >= 2 else {}),
                **(
                    {"evidence": {**{name: self.evidence[name] for name in ("form", "rho", "width", "z", "epsilon", "sha256")}, "prior": list(self.evidence["prior"]),
                                  "rows": {name: len(records) for name, records in self.evidence["rows"].items()}}}
                    if self.evidence is not None
                    else {}
                ),
                **({"handed": dict(self.handed)} if self.handed is not None else {}),
                "skills": [
                    {
                        "name": skill.name,
                        "conditions": [
                            {"name": condition.name, "kind": condition.kind, "declared_kind": condition.declared_kind, "basis": condition.basis, "reliability": round(condition.reliability, 4)}
                            for condition in skill.conditions
                        ],
                        "effects": [{"name": effect.name, "reliability": round(self.effect_reliability(skill, effect), 4)} for effect in skill.effects],
                        "cost_steps": skill.cost_steps,
                    }
                    for skill in self.model.skills
                ],
            }
        )
        facts = self.observe(None, None)
        remainder: tuple[str, ...] | None = None
        judgement: str | None = None
        goal_observed = False
        while True:
            if self.gate.over:
                why = "the episode ended"
                break
            status, evidence, _resting, _reads = self._goal(facts)
            if status == "holds":
                goal_observed = True
                why = "the goal is observed"
                finish_error = None
                if self.model.finish is not None:
                    _value, finish_error = self._call("finish", self.model.finish, facts)
                self.tell({"kind": "goal_observed", "evidence": evidence, "finish": self.model.finish is not None, "finish_error": finish_error})
                break
            if self.counters["execution_attempts"] >= bounds.max_execution_attempts:
                why = f"the bound on executed steps is reached ({bounds.max_execution_attempts})"
                break
            node, facts = self.plan(facts)
            if self._goal_in_focus:
                continue  # observed after a focused look: the goal is asked at the top of the loop, as after any observation
            if node is None:
                why = self._no_plan_why or "no sequence within the bounds is predicted to reach the goal"
                break
            names = node.signature
            if remainder is not None and (names != remainder or judgement in ("failed", "deviated")):
                if self.counters["revisions"] >= bounds.max_revisions:
                    why = f"the bound on revisions is reached ({bounds.max_revisions})"
                    break
                self.counters["revisions"] += 1
                self.tell(
                    {
                        "kind": "revision",
                        "index": self.counters["revisions"],
                        "after_judgement": judgement,
                        "remainder_of_last_plan": list(remainder),
                        "new_plan": list(names),
                    }
                )
            self.plans.append(list(names))
            judgement, facts = self.execute(node, facts)
            remainder = names[1:]
        counters = {**self.counters, "solver_calls_planning": self.gate.planning["solver"], "perception_calls_planning": self.gate.planning["perception"]}
        counters.update({f"{kind}_calls_execution": count for kind, count in self.gate.execution.items()})
        told = {"kind": "end", "goal_observed": goal_observed, "why": why, "episode_end": self.gate.ended, "plans": self.plans, "counters": counters}
        self.tell(told)
        result = {key: value for key, value in told.items() if key != "kind"}
        if self.model.conclude is not None:
            # The model's own account of the episode. No decision reads it: the episode is at its end.
            value, error = self._call("conclude", self.model.conclude, facts, copy.deepcopy(self.history), copy.deepcopy(result))
            concluded = {**account(value), "error": error} if error is None else {**account(None), "problems": [], "error": error}
            self.tell({"kind": "conclusion", **concluded})
            result["conclusion"] = concluded
        return result


def run_skill_model(
    model: Any,
    options: Mapping[str, Any],
    *,
    gate: ToolGate | None = None,
    note: Callable[[dict[str, Any]], None] | None = None,
    handed: Any = None,
) -> dict[str, Any]:
    """Run one episode of ``model`` under ``options`` (``ordering``, ``bounds`` and, since 0.19.0, optionally ``policy``); the result is a short summary.

    ``handed`` (1.0.1): what the Host hands at the start of this run beside the program (:func:`with_handed`); None: the model as the program holds it."""
    if handed is None:
        return Planner(model, options, gate=gate, note=note).run()
    model, told = with_handed(model, handed)
    return Planner(model, options, gate=gate, note=note, handed=told).run()
