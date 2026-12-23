"""The slim forms an Actor writes, and the full ones the framework reads: what the Host completes, from what.

Rule (design §6; A §4.2): a field stays the Actor's if and only if the planner or the monitor reads it, or it is the
only statement of a learned claim. Everything else the Host writes, by a fixed rule, and says that it did
(``filled``). Confirmed at the lines the framework reads them:

Skill model (``friday_agent.skill_model``; the planner reads :func:`skill_model.runtime_form`, lines 412-467):

========================================  ==========  ==========================================================
field                                     who         why
========================================  ==========  ==========================================================
``schema``                                Host        a constant (``_Checker.model``, line 143)
``task``                                  Host        the benchmark's instruction, word for word (line 145)
``facts``                                 Host*       names checked against ``observe`` lists (line 148); text
                                                      never read. The Actor's names and texts are kept
``observe``, ``goal.check``, ``finish``   Actor       read by the planner (``runtime_form``)
``goal.meaning``                          Host*       text, never read (line 158)
``conclude``                              Host*       read when named; the kit's ``kit_conclude`` when not
skill ``name``, ``candidates``,           Actor       read by the planner
``execute``, ``pool``, ``validate``,
``cost_steps``
skill ``does``, ``roles``,                Host*       texts, never read (lines 180-185)
``parameters``
``checks.completion``/``deviation``       Actor       read (``runtime_form``, lines 449-450)
``checks.progress[].on_cancel``           Actor       read as ``after_cancel`` (line 451)
``checks.progress[].watch``/``by``        Host*       texts (line 267)
condition ``name``, ``kind``, ``basis``,  Actor       read (lines 427-435)
``check``, ``observe``
effect ``name``, ``predict``,             Actor       read (lines 439-445)
``tolerance``
``scope``                                 Actor       the only statement of where a learned claim holds; the
                                                      Host writes it for a condition on a basis of
                                                      ``geometry``, ``solver`` or ``definition``
``claim``, ``needed_by``                  Host*       texts and references never read by the planner
``support``, ``counterexamples``          Host        counted by the planner (lines 433-434, 443-444;
                                                      ``isolation/planner.py:295``): step rows of formal runs
========================================  ==========  ==========================================================

``Host*``: the Actor may write it, and what it writes is kept and checked as today; the Host writes it only where
the Actor did not.

Monitor declaration (``friday_agent.monitoring.MonitorSpec``, lines 141-158): the Actor writes the nine fields a run
reads (``MonitorRunner``, lines 333-438: ``name``, ``required_inputs``, ``feature_pipeline``, ``check_schedule``,
``validity_and_freshness``, ``progress_window_steps``, ``recovery_map``; and ``target_binding`` and
``window_and_conditions``, handed to the monitor by ``parameters()``, line 268). The Host fills the five that are
only validated or recorded: ``parameter_sources`` (every path ``_check_sources`` asks for, lines 242-261: ``shown``
with the Actor's reference when its optional ``citations`` names a run it holds for that path, else ``stated, not
shown``; design §15, amendment 2), ``api_and_code_versions``, ``evidence_refs``, ``counterexamples`` and ``validation_status``
(read by ``versions.validation_state`` only, and left out of the content hash, lines 280-289). Of the nine, those
that are an empty structure when absent (``name``, ``feature_pipeline``, ``target_binding``,
``window_and_conditions``, ``recovery_map``) are filled; no number is.

``support`` and ``counterexamples`` come from the planner's rows of formal runs only (never a practice run), and only
from runs whose claim had the identity the claim has now (:func:`claim_record`): evidence belongs to what the claim
computes, not to its name. Evidence of another identity is kept, under the identity it was given, and not credited
(:func:`claim_ledger`, recorded in ``forms.json``). The identity has two parts (scheme 2, Friday 1.0.1): the
*behaviour* (what executes a binding, observes and judges it: the 1.0 identity) and the *proposal* (what constructs
the bindings of the skill: its generator and what validates a step, :func:`proposal_record`). A count that does not
say for which binding a step was executed is a record of both. An effect is supported by a step of its skill whose predicted facts of that effect were all confirmed, and
contradicted by one in which any was contradicted (``isolation/planner.py:1286-1300``). A condition is supported by
a step of its skill that it was judged to hold for when the step was chosen and whose judgement was
``as_predicted``, and contradicted by such a step judged ``failed`` (lines 1318-1329).
"""

from __future__ import annotations

import ast
import builtins
import copy
import dataclasses
import functools
import hashlib
import json
import symtable
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION, skill_instance
from friday_agent import skill_model as skill_models
from friday_agent.isolation.loading import FORMAT_ATTRIBUTES, INTERPRETER_ATTRIBUTES, is_plain_format
from friday_agent.isolation.planner import HARD_BASES
from friday_agent.monitoring import _CHOICE_FIELDS, _THRESHOLD_FIELDS, FEATURE_INPUT, _numeric_paths  # the rule of _check_sources
from friday_agent.run import PLANNER_EVENT

from friday_one import VERSION

KIT_CONCLUDE = "kit_conclude"
SHARED = "shared"  # a skill of the library taken by name (``skill_package.SHARED``)
_SLIM_SKILL = ("completion", "deviation", "on_cancel", "progress")  # slim entries the Host moves into ``checks``
MONITOR_ACTOR = ("name", "required_inputs", "feature_pipeline", "target_binding", "validity_and_freshness", "window_and_conditions",
                 "check_schedule", "progress_window_steps", "recovery_map")
MONITOR_HOST = ("parameter_sources", "api_and_code_versions", "evidence_refs", "counterexamples", "validation_status")
_MONITOR_EMPTY = {"name": "monitor", "feature_pipeline": [], "target_binding": {}, "window_and_conditions": {}, "recovery_map": {}}
CITATIONS = "citations"  # the slim declaration's optional {path: run or frame} (not a field of the full one)
SHOWN, STATED = "shown", "stated, not shown"


# ------------------------------------------------------------------------------------------------ evidence
@dataclasses.dataclass(frozen=True)
class FormalRun:
    """A formal run whose planner rows may support or contradict a claim: its public name and record, and what ran."""

    name: str
    record: Path  # the run's public record directory (holds record.jsonl)
    program: str  # the program that ran: the package's files when one was given, the kit's part and the Actor's
    model: str  # the declaration that ran, as ``actor_out/skill_model.json`` held it
    monitor: tuple[str, Any] | None = None  # the monitor that ran: its source and its declaration
    environment: Mapping[str, Any] | None = None  # the framework the run was handed over under (``handover.json``)
    source: Mapping[str, Any] | None = None  # ``{"class", "role", "handed", "valid"}`` (:mod:`friday_one.applicability`); None: a valid verdict run of the Actor
    start: Mapping[str, Any] | None = None  # where it started: ``{"task", "seed", "scene"}``
    # The declaration ``program`` ran under with every skill of the library written out from the package that very program was
    # assembled with (scheme 3 of the identity reads it, :func:`live_record`); None: not known, and nothing is concluded from it.
    declaration: str | None = None


def planner_rows(record: Path | str) -> list[dict[str, Any]]:
    """The rows of the planner's trace in a public record (``record.jsonl``), each with the control step it was written at."""
    path = Path(record) / "record.jsonl"
    rows: list[dict[str, Any]] = []
    if not path.is_file():
        return rows
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            if PLANNER_EVENT not in line:
                continue
            row = json.loads(line)
            if row.get("event") == PLANNER_EVENT and isinstance(row.get("planner"), Mapping):
                rows.append({"step_index": row.get("step_index"), **row["planner"]})
    return rows


def binding_of(binding: Any) -> dict[str, Any] | None:
    """A step's binding as a row keeps it: its roles and parameters, and the ports of a schema's instance where it has
    them (port to the name of the fact it was wired to). The wiring is the third part of a binding: it says which facts
    of its task an instance was tried on, and two steps wired to other facts are two bindings
    (:func:`friday_agent.isolation.planner.binding_context` reads it as labels; the identity of a claim never reads it)."""
    if not isinstance(binding, Mapping):
        return None
    kept: dict[str, Any] = {"roles": binding.get("roles") or {}, "parameters": binding.get("parameters") or {}}
    if isinstance(binding.get("ports"), Mapping):
        kept["ports"] = dict(binding["ports"])
    return kept


def step_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The executed steps of a planner trace, each with the conditions it was chosen under (empty when the trace does not say).

    The conditions of a step are those of the step of the same skill and key in the plan the last search before it
    chose, as that search's passes list them; a pass lists at most a bounded number of candidates, so a step can
    have none told. ``binding``: the roles and parameters the step was executed for (:func:`binding_of`), and ``began_at`` the control step
    it began at (its ``step_start`` row; None where a trace has none), ``step_index`` being the one it was judged at.
    """
    steps: list[dict[str, Any]] = []
    chosen: dict[tuple[str, str], list[dict[str, Any]]] = {}
    begun: dict[Any, Mapping[str, Any]] = {}
    for row in rows:
        kind = row.get("kind")
        if kind == "step_start":
            begun[row.get("index")] = row
        elif kind == "step":
            start = begun.get(row.get("index")) or {}
            steps.append({**dict(row), "conditions_at_choice": chosen.get((row.get("skill"), row.get("key")), []),
                          "binding": binding_of(start.get("binding")), "began_at": start.get("step_index")})
            continue
        if kind == "search":
            considered = {item.get("id"): item for told in row.get("passes") or () for item in told.get("considered") or () if isinstance(item, Mapping)}
            chosen = {}
            plan = row.get("chosen") or {}
            for step in plan.get("steps") or ():
                found = considered.get(step.get("id")) or {}
                chosen[(step.get("skill"), step.get("key"))] = [dict(item) for item in found.get("conditions") or () if isinstance(item, Mapping)]
    return steps


# ------------------------------------------------------------------------------------------------ the Host's own change of a scene
# A trial's scene may ask the Host for one change during the episode (``friday_agent.perturbation``), and a retest, a
# gate run or a practice run from that scene meets it again. The step the change comes in was chosen, and its
# conditions were read, in a scene the Host then changed. What that step says of the claims of its skill is the option
# ``evidence.host_change``: ``as_closed`` (Friday 1.0): what its closing gave, as any other step; ``interrupted``: how it
# closed is what the world did after an intervention, and it is kept as a row of its own kind, which supports nothing and
# contradicts nothing. What the program did after the change is evidence as any other under both: of the skills that ran
# then, whose conditions were read in the changed scene. Every reader takes the step and the value from here: the rows
# of ``friday_one.applicability`` and the library's ledger (``friday_one.curation.ledger``).
HOST_CHANGE = "the_hosts_change"
HOST_CHANGE_READINGS = AS_CLOSED, SET_APART = "as_closed", "interrupted"  # the values of ``evidence.host_change``
INTERRUPTED = "interrupted_by_the_host"  # the reading of a row of the library's ledger for the step the change came in
STEP_CLAIMS = ("enclosing_step", "returns")  # the claims of the library's ledger that are of one step's closing, beside ``effect(...)`` and ``condition(...)``


def _applied(summary: Any) -> Mapping[str, Any] | None:
    record = summary.get("perturbation") if isinstance(summary, Mapping) else None
    applied = record.get("applied") if isinstance(record, Mapping) else None
    return applied if isinstance(applied, Mapping) else None


def host_change(summary: Any, charged: Any) -> dict[str, Any] | None:
    """The change the Host made in the scene of a run, from the Host's summary of the run: ``{"kind", "after_step"}``,
    ``after_step`` the control step of the public record after which it was made (the Host's native step less the
    steps the record charges at its reset, ``charged``; None when either is not on record). None: the Host made none."""
    applied = _applied(summary)
    if applied is None:
        return None
    native = applied.get("native_step")
    return {"kind": applied.get("kind"), "after_step": max(0, native - charged) if type(native) is int and type(charged) is int else None}


def interrupted_step(steps: Sequence[Mapping[str, Any]], after_step: Any) -> Any:
    """The index of the step the Host's change came in: of ``steps`` (as :func:`step_rows` gives them, in the order they
    were judged) the one whose control steps hold ``after_step``: it began before it and was judged at or after it. A
    trace that does not say where a step began is read by where the step before it was judged, and its first step as
    begun before the change. None when the change came in no step (between two, before the first, after the last) and
    when ``after_step`` is not known."""
    if type(after_step) is not int:
        return None
    previous = None
    for step in steps:
        ended = step.get("step_index")
        if type(ended) is not int:
            continue
        began = step.get("began_at") if type(step.get("began_at")) is int else previous
        previous = ended
        if ended >= after_step:
            return step.get("index") if began is None or began < after_step else None
    return None


def interruption(summary: Any, public_rows: Iterable[Mapping[str, Any]] | None) -> dict[str, Any] | None:
    """``{"kind", "after_step", "index"}`` of the Host's change in a run (:func:`host_change`) with the step it came in
    (:func:`interrupted_step`; None: in none), from the Host's summary of the run and the rows of its public record.
    None when the Host made no change."""
    if _applied(summary) is None:
        return None
    charged, planner = None, []
    for row in public_rows or ():
        if not isinstance(row, Mapping):
            continue
        if charged is None and type(row.get("steps_charged_at_reset")) is int:
            charged = row["steps_charged_at_reset"]
        if row.get("event") == PLANNER_EVENT and isinstance(row.get("planner"), Mapping):
            planner.append({"step_index": row.get("step_index"), **row["planner"]})
    change = host_change(summary, charged) or {}
    return {**change, "index": interrupted_step(step_rows(planner), change.get("after_step"))}


def host_change_of(record: Path | str) -> dict[str, Any] | None:
    """:func:`host_change` of the run whose public record lies in ``record``, the Host's summary read from where a run
    root keeps it (``host_only/<run>/summary.json`` beside ``public/<run>/``). None also where that is not the layout
    or the summary is not there: nothing is then known of a change, and the run is read as one without."""
    directory = Path(record)
    if directory.parent.name != "public":
        return None
    try:
        summary = json.loads((directory.parent.parent / "host_only" / directory.name / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if _applied(summary) is None:
        return None
    charged = None
    try:
        with open(directory / "record.jsonl", encoding="utf-8") as stream:
            for line in stream:
                if "steps_charged_at_reset" in line:
                    charged = json.loads(line).get("steps_charged_at_reset")
                    break
    except (OSError, ValueError):
        charged = None
    return host_change(summary, charged)


def host_change_reading(by: Any) -> str:
    """``by`` when it is a value of ``evidence.host_change``; ``ValueError`` otherwise."""
    if by not in HOST_CHANGE_READINGS:
        raise ValueError(f"evidence.host_change is one of {HOST_CHANGE_READINGS}, not {by!r}")
    return by


def read_by(row: Mapping[str, Any], by: str) -> dict[str, Any]:
    """A row of the library's ledger as ``evidence.host_change`` ``by`` reads it, whichever value it was entered under:
    one of the step the Host's change came in bears that in ``detail.host_change`` (:func:`with_the_hosts_change`), and
    any other row is the same under both. So one store gives a report both readings side by side."""
    apart = host_change_reading(by) != AS_CLOSED
    came = (row.get("detail") or {}).get("host_change")
    if not isinstance(came, Mapping):
        return dict(row)
    return {**row, "polarity": "0" if apart else came["closed"], "reading": INTERRUPTED if apart else "reading"}


def with_the_hosts_change(rows: list[dict[str, Any]], summary: Any, public_rows: Iterable[Mapping[str, Any]] | None, *, by: str) -> list[dict[str, Any]]:
    """The rows the library's ledger read of one run, as ``evidence.host_change`` ``by`` enters them (:func:`read_by`).
    ``as_closed``: each with the polarity its closing gave (Friday 1.0). ``interrupted``: those of the step the Host's
    change came in with polarity ``0`` and ``reading`` :data:`INTERRUPTED`. Under both, for the Host and its report
    alone, those rows have in ``detail.host_change`` the kind of change, the control step after which it was made and
    the polarity the step's closing gave (``closed``); no tool of a role prints a row's detail. Of one step's
    closing are a skill's ``effect(...)`` and ``condition(...)`` rows
    and a function's ``enclosing_step`` and ``returns`` rows. What a search evaluated, what was selected and entered
    and what the run met are not the step's closing and stay as read, and so does every row of every other step: what
    a program did after the change is evidence of the skills that ran then. The rows as given when the Host made no
    change, or made it in no step. A row that says neither opens no conflict and counts for no rule."""
    host_change_reading(by)
    cut = interruption(summary, public_rows)
    if cut is None or cut["index"] is None:
        return rows
    told = []
    for row in rows:
        locus = row.get("locus") if isinstance(row.get("locus"), Mapping) else {}
        claim = str(row.get("claim"))
        of_the_step = "step" in locus and locus["step"] == cut["index"] and (claim.startswith(("effect(", "condition(")) or claim in STEP_CLAIMS)
        if of_the_step and row.get("reading", "reading") == "reading":
            came = {"kind": cut["kind"], "after_step": cut["after_step"], "closed": row.get("polarity")}
            row = read_by({**row, "detail": {**(row.get("detail") or {}), "host_change": came}}, by)
        told.append(row)
    return told


def _functions(program: str) -> dict[str, ast.FunctionDef]:
    try:
        tree = ast.parse(program)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return {}
    return {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


# ------------------------------------------------------------------------------------------------ the identity of code
IDENTITY_RULE = "claim-closure-2"  # what the identity of code covers (:func:`closure_record`); scheme 1 of a claim's identity (Friday 1.0)
PROPOSAL_RULE = "proposal-closure-1"  # what the identity of a skill's proposal covers (:func:`proposal_record`)
LIVE_RULE, LIVE_PROPOSAL_RULE = "claim-closure-3", "proposal-closure-2"  # the same two under scheme 3 (:func:`live_record`)
IDENTITY_SCHEMES = {1: IDENTITY_RULE, 2: f"{IDENTITY_RULE}+{PROPOSAL_RULE}", 3: f"{LIVE_RULE}+{LIVE_PROPOSAL_RULE}"}
"""The schemes of a claim's identity, each with the rule recorded with an identity made under it (:func:`claim_record`).

1 (Friday 1.0): the behaviour only. 2 (Friday 1.0.1): the behaviour and the proposal. The behaviour of scheme 2 is the
identity of scheme 1, digest for digest, so a record written under scheme 1 is read as it was written, and what the
two schemes credit can be compared on the same records (``scheme=`` of :func:`claim_ledger`). 3 (option
``evidence.identity_scheme``): both parts, read on what a run of the program can enter, as the declaration it ran under
says (:func:`live_record`); no identity of scheme 3 is one of another scheme."""
IDENTITY_SCHEME = 2  # the scheme a submission's evidence is read under where its campaign says nothing
STATIC, CONSERVATIVE = "static", "conservative"
# Identifiers through which a source may reach a name it does not write out, or change code or a binding behind the
# reader's back: a module that holds one is read whole (conservative). ``getattr``/``hasattr`` with a literal name are
# an attribute read, and ``setattr``/``delattr`` with a literal name a store into their first argument; with any other
# name they are dynamic. A text is a way to a name as well: a field of ``str.format`` reads attributes and items by the
# names written in it (``'{0.__globals__[TABLE]}'.format(f)``), and so do the keywords of a class pattern of ``match``.
DYNAMIC_IDENTIFIERS = frozenset({
    "globals", "locals", "vars", "eval", "exec", "compile", "__import__", "__dict__", "__globals__", "__builtins__", "__getattribute__",
    "__setattr__", "__delattr__", "__code__", "__defaults__", "__kwdefaults__", "__closure__", "__doc__", "modules", "_getframe", "breakpoint",
    *INTERPRETER_ATTRIBUTES})
DYNAMIC_MODULES = frozenset({"importlib", "inspect", "ctypes", "gc", "builtins", "sys"})
_NAMED_READ, _NAMED_STORE = ("getattr", "hasattr"), ("setattr", "delattr")
ENVIRONMENT = {"framework_version": FRAMEWORK_VERSION, "friday_one": VERSION}  # the framework a submission is handed over under now


def _without_docstrings(node: ast.AST) -> ast.AST:
    node = copy.deepcopy(node)
    for item in ast.walk(node):
        if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Module) and item.body:
            first = item.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                item.body = item.body[1:] or [ast.Pass()]
    return node


def _dump(node: ast.AST) -> str:
    """A statement as its syntax tree: no comment, no layout, no docstring; every name as written."""
    return ast.dump(_without_docstrings(node), include_attributes=False)


def _immutable(value: Any) -> bool:
    if isinstance(value, tuple | frozenset):
        return all(_immutable(item) for item in value)
    return value is None or value is Ellipsis or isinstance(value, bool | int | float | complex | str | bytes)


def _keeps_state(node: ast.stmt) -> bool:
    """Whether a function statement makes an object that may hold state of its own between two calls: one with a decorator
    (what the decorator returned runs in its place), or with a default that is no immutable literal (one object for every
    call). A default that is a plain name is the object of that name, which the statement reads and the closure follows."""
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return False
    for default in (*node.args.defaults, *(item for item in node.args.kw_defaults if item is not None)):
        if isinstance(default, ast.Name):
            continue
        try:
            if not _immutable(ast.literal_eval(default)):
                return True
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return True
    return bool(node.decorator_list)


def _root(node: ast.AST) -> str | None:
    while isinstance(node, ast.Attribute | ast.Subscript | ast.Starred):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


@dataclasses.dataclass(frozen=True)
class _Statement:
    """One statement at the top of a module, as the identity reads it."""

    index: int
    dump: str
    kind: str  # def, class, import, literal (names bound to an immutable literal), other
    defines: str | None  # the name a def or class statement defines
    binds: frozenset[str]  # names it binds in the module: when the module is loaded, or through `global` when its code runs
    reads: frozenset[str]  # names of the module it reads: when loaded, or when any code it holds runs
    load_reads: frozenset[str]  # names it reads when the module is loaded (a value, a default, a decorator, a base)
    stores: frozenset[str]  # names of the module whose object it stores into or deletes from (x[k] = v, x.a = v, del x[k])
    escapes: frozenset[str]  # names of the module it uses as a value (not only called, or read through an attribute)
    dynamic: tuple[str, ...]
    keeps_state: bool = False  # a function whose object may hold state between two calls (:func:`_keeps_state`)


LAMBDA_MARK = "scope_{}_of_the_reader"


def _marked(text: str) -> str:
    """``text`` with one more parameter in every ``lambda``, each of another name: the symbol table tells a scope by its
    name and its line, and every lambda of a statement is named ``lambda`` and stands on the statement's one line. By
    its own parameter each is found as what it is. The parameter is read by nothing."""
    tree = ast.parse(text)
    found = [node for node in ast.walk(tree) if isinstance(node, ast.Lambda)]
    if not found:
        return text
    for number, node in enumerate(found):
        node.args.kwonlyargs.append(ast.arg(arg=LAMBDA_MARK.format(number)))
        node.args.kw_defaults.append(None)
    return ast.unparse(tree)


class _Reader(ast.NodeVisitor):
    """What one top-level statement reads, stores into and lets escape, scope by scope (``symtable`` decides what is global).
    The statement is read as :func:`_marked` wrote it."""

    def __init__(self, table: symtable.SymbolTable) -> None:
        self.scopes = [table]
        self.nested: dict[tuple[str, Any], list[symtable.SymbolTable]] = {}
        waiting = list(table.get_children())
        while waiting:
            child = waiting.pop(0)
            name, told = child.get_name(), child.get_lineno()
            if name == "lambda" and isinstance(child, symtable.Function) and child.get_parameters():
                told = next((item for item in child.get_parameters() if item.startswith(LAMBDA_MARK.split("{", 1)[0])), told)
            self.nested.setdefault((name, told), []).append(child)
            waiting += child.get_children()
        self.reads: set[str] = set()
        self.stores: set[str] = set()
        self.escapes: set[str] = set()
        self.dynamic: list[str] = []
        self.parents: list[ast.AST] = []

    def is_global(self, name: str) -> bool:
        scope = self.scopes[-1]
        if scope.get_type() == "module":
            return True
        try:
            return scope.lookup(name).is_global()
        except KeyError:
            return True  # a name the scope does not hold is looked up in the module

    def visit(self, node: ast.AST) -> Any:
        self.parents.append(node)
        try:
            return super().visit(node)
        finally:
            self.parents.pop()

    def _scope(self, node: ast.AST, name: str, outside: list[ast.AST], inside: list[ast.AST], told: Any = None) -> None:
        for item in outside:  # evaluated where the definition stands
            self.visit(item)
        tables = self.nested.get((name, node.lineno if told is None else told)) or []
        if not tables:
            self.dynamic.append(f"a scope at line {node.lineno} that the symbol table does not hold")
            return
        self.scopes.append(tables.pop(0))
        try:
            for item in inside:
                self.visit(item)
        finally:
            self.scopes.pop()

    def _arguments(self, args: ast.arguments) -> list[ast.AST]:
        return [*args.defaults, *[item for item in args.kw_defaults if item is not None],
                *[item.annotation for item in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg) if item is not None and item.annotation is not None]]

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._scope(node, node.name, [*node.decorator_list, *self._arguments(node.args), *([node.returns] if node.returns else [])], list(node.body))

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._scope(node, "lambda", self._arguments(node.args), [node.body], node.args.kwonlyargs[-1].arg)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scope(node, node.name, [*node.decorator_list, *node.bases, *node.keywords], list(node.body))

    def visit_Import(self, node: ast.Import | ast.ImportFrom) -> None:
        modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
        if any(alias.name == "*" for alias in node.names):
            self.dynamic.append(f"a star import at line {node.lineno}")
        for module in modules:
            if module.split(".")[0] in DYNAMIC_MODULES:
                self.dynamic.append(f"an import of {module} at line {node.lineno}")

    visit_ImportFrom = visit_Import

    def visit_Name(self, node: ast.Name) -> None:
        if node.id in DYNAMIC_IDENTIFIERS:
            self.dynamic.append(f"`{node.id}` at line {node.lineno}")
        if not self.is_global(node.id):
            return
        if isinstance(node.ctx, ast.Load):
            self.reads.add(node.id)
            parent = self.parents[-2] if len(self.parents) > 1 else None
            called = isinstance(parent, ast.Call) and parent.func is node
            through = isinstance(parent, ast.Attribute) and parent.value is node
            named = isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name) and parent.func.id in _NAMED_READ and parent.args[:1] == [node]
            if not (called or through or named):
                self.escapes.add(node.id)

    def visit_Expr(self, node: ast.Expr) -> None:
        if not isinstance(node.value, ast.Constant):  # a text that stands alone (a docstring) is read by nothing but `__doc__`
            self.visit(node.value)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str | bytes) and ("__" if isinstance(node.value, str) else b"__") in node.value:
            self.dynamic.append(f"a text with a double underscore at line {node.lineno}")

    def visit_MatchClass(self, node: ast.MatchClass) -> None:
        self.dynamic.extend(f"`{name}=` in a pattern at line {node.lineno}" for name in node.kwd_attrs
                            if name.startswith("__") or name in DYNAMIC_IDENTIFIERS or name in FORMAT_ATTRIBUTES)
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in DYNAMIC_IDENTIFIERS:
            self.dynamic.append(f"`.{node.attr}` at line {node.lineno}")
        if node.attr in FORMAT_ATTRIBUTES and not is_plain_format(node):
            self.dynamic.append(f"`.{node.attr}` of a text that is not written out, or whose fields read an attribute or an item, at line {node.lineno}")
        self._target(node)
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        self._target(node)
        self.generic_visit(node)

    def _target(self, node: ast.Attribute | ast.Subscript) -> None:
        if isinstance(node.ctx, ast.Store | ast.Del):
            root = _root(node)
            if root is not None and self.is_global(root):
                self.stores.add(root)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in (*_NAMED_READ, *_NAMED_STORE):
            literal = len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str)
            if not literal or node.args[1].value in DYNAMIC_IDENTIFIERS:
                self.dynamic.append(f"`{node.func.id}` with a name that is not written out, at line {node.lineno}")
            elif node.func.id in _NAMED_STORE:
                root = _root(node.args[0])
                if root is not None and self.is_global(root):
                    self.stores.add(root)
        self.generic_visit(node)


def _statement(index: int, node: ast.stmt) -> _Statement:
    text = _marked(ast.unparse(node))
    tree = ast.parse(text)
    table = symtable.symtable(text, "<statement>", "exec")
    reader = _Reader(table)
    for item in tree.body:
        reader.visit(item)
    load_reads = {symbol.get_name() for symbol in table.get_symbols() if symbol.is_referenced()}
    binds = {symbol.get_name() for symbol in table.get_symbols() if symbol.is_assigned() or symbol.is_imported()}
    waiting = list(table.get_children())
    while waiting:
        child = waiting.pop()
        binds |= {symbol.get_name() for symbol in child.get_symbols() if symbol.is_declared_global() and (symbol.is_assigned() or symbol.is_imported())}
        waiting += child.get_children()
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        kind = "def"
    elif isinstance(node, ast.ClassDef):
        kind = "class"
    elif isinstance(node, ast.Import | ast.ImportFrom):
        kind = "import"
    else:
        kind = "other"
        value = node.value if isinstance(node, ast.Assign | ast.AnnAssign) else None
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        plain = all(isinstance(item, ast.Name) or (isinstance(item, ast.Tuple) and all(isinstance(part, ast.Name) for part in item.elts)) for item in targets)
        if value is not None and targets and plain:
            try:
                kind = "literal" if _immutable(ast.literal_eval(value)) else "other"
            except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                kind = "other"
    defines = node.name if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) else None
    return _Statement(index=index, dump=_dump(node), kind=kind, defines=defines, binds=frozenset(binds), reads=frozenset(reader.reads | load_reads),
                      load_reads=frozenset(load_reads), stores=frozenset(reader.stores), escapes=frozenset(reader.escapes), dynamic=tuple(reader.dynamic),
                      keeps_state=_keeps_state(node))


@dataclasses.dataclass(frozen=True)
class _Module:
    statements: tuple[_Statement, ...]
    effects: tuple[frozenset[str], ...]  # by statement: the names whose value or object it may set, when loaded or when its code runs
    on_load: tuple[frozenset[str], ...]  # by statement: the names it may set while the module is loaded, in the order of the source
    bound: frozenset[str]
    why: tuple[str, ...]  # why the module is read whole (empty: it is read statically)
    whole: tuple[str, ...]  # the normalised module, in order (what a conservative identity covers)
    mutable: frozenset[str] = frozenset()  # names whose value may be changed in place or rebound when code runs


@functools.lru_cache(maxsize=64)
def _module(program: str) -> _Module:
    try:
        tree = ast.parse(program)
        statements = tuple(_statement(index, node) for index, node in enumerate(tree.body))
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        digest = hashlib.sha256(program.encode("utf-8", "surrogatepass")).hexdigest()
        return _Module((), (), (), frozenset(), (f"the program does not parse ({type(error).__name__})",), (digest,))
    return _linked(statements)


def _binders(statements: Iterable[_Statement]) -> dict[str, list[_Statement]]:
    binders: dict[str, list[_Statement]] = {}
    for statement in statements:
        for name in statement.binds:
            binders.setdefault(name, []).append(statement)
    return binders


def _linked(statements: tuple[_Statement, ...]) -> _Module:
    """What the statements of a module do to one another: which names are changeable, and what running each may set."""
    why = tuple(sorted({item for statement in statements for item in statement.dynamic}))
    whole = tuple(statement.dump for statement in statements)
    binders = _binders(statements)
    stored = {name for statement in statements for name in statement.stores}
    escaped = {name for statement in statements for name in statement.escapes}
    runtime = {name for statement in statements if statement.kind in ("def", "class") for name in statement.binds if name != statement.defines}
    mutable = set(stored)
    for name, found in binders.items():
        if name in runtime or any(item.kind in ("class", "other") or item.keeps_state for item in found):
            mutable.add(name)  # a value that may be changed in place or rebound when code runs, or a function that holds state of its own
        elif name in escaped and any(item.kind in ("def", "import") for item in found):
            mutable.add(name)  # a function or a module used as a value: an alias of it may be changed
    # What running each statement's code may set: its stores and `global` bindings, a mutable name it reads, and what
    # running anything it reads may set (a function it calls, a callable a name it reads holds), to a fixed point.
    runs: dict[int, set[str]] = {}
    for statement in statements:
        own = set(statement.stores) | (set(statement.reads) & mutable)
        if statement.kind in ("def", "class"):
            own |= set(statement.binds) - {statement.defines}
        runs[statement.index] = own if statement.kind != "import" else set()
    changed = True
    while changed:
        changed = False
        for statement in statements:
            if statement.kind == "import":
                continue
            reached = set().union(*(runs[item.index] for name in statement.reads for item in binders.get(name, ())))
            if not reached <= runs[statement.index]:
                runs[statement.index] |= reached
                changed = True
    effects = tuple(frozenset(set(statement.binds) | runs[statement.index]) for statement in statements)
    on_load: list[frozenset[str]] = []
    for statement in statements:
        if statement.kind in ("def", "class"):  # its name, and what a decorator or a default it calls may set
            called = set().union(*(runs[item.index] for name in statement.load_reads if name != statement.defines for item in binders.get(name, ())))
            on_load.append(frozenset({statement.defines, *called}))
        elif statement.kind in ("import", "literal"):
            on_load.append(statement.binds)
        else:
            on_load.append(effects[statement.index])
    return _Module(statements, effects, tuple(on_load), frozenset(binders), why, whole, frozenset(mutable))


def _reach(module: _Module, roots: Iterable[str]) -> tuple[list[_Statement], set[str]]:
    """The statements the code of ``roots`` needs, in the order of the source, and the names it needs (:func:`closure_record`)."""
    needed = set(roots)
    included: set[int] = set()
    changed = True
    while changed:
        changed = False
        for statement in module.statements:
            if statement.index not in included and module.effects[statement.index] & needed:
                included.add(statement.index)
                needed |= statement.reads
                changed = True
    return [module.statements[index] for index in sorted(included)], needed


def _covered(module: _Module, chosen: Sequence[_Statement], needed: set[str]) -> dict[str, Any]:
    """What an identity covers of the statements the code needs: the statements, whether their order counts, the names nothing binds.

    The order of the statements counts when a name the code needs is set by more than one of them while the module is
    loaded (an identical import, definition or literal twice is one), or when one reads, as the module is loaded, a
    builtin another sets. Code that runs later sets names in the order it is called, which the source does not fix."""
    setters: dict[str, set[str]] = {}
    for statement in chosen:
        for name in module.on_load[statement.index] & needed:
            setters.setdefault(name, set()).add(statement.dump if statement.kind in ("def", "class", "import", "literal") else f"{statement.index}:{statement.dump}")
    shadowed = set(dir(builtins)) & set().union(*(module.on_load[statement.index] for statement in chosen))
    ordered = any(len(found) > 1 for found in setters.values()) or any(statement.load_reads & shadowed for statement in chosen)
    return {"order": "source" if ordered else "free", "statements": [statement.dump for statement in chosen] if ordered else sorted({statement.dump for statement in chosen}),
            "outside": sorted(needed - module.bound)}


def closure_record(program: str, roots: Iterable[str | None]) -> dict[str, Any]:
    """The identity of the code ``roots`` reach in ``program``, and how it was read.

    Static (``identity_basis: static``): every statement at the top of the module that may set a name the code needs,
    from the roots on: a function or class read by name (its body, defaults, decorators, nested functions and class
    attributes), the constants and tables it reads, transitively; every statement that rebinds such a name or changes its
    object in place, and every function that may run such a statement (it calls one, or holds one in a table); for a name
    bound to a mutable value (a dict, a list, a call's result) or to a function that holds state of its own (a decorator, a
    default that is an object), every function that reads it, since any of them may change it. A name the module never binds (a builtin, the environment's interface) is listed by name. Comments, layout,
    docstrings and the order of statements that bind different names are no part of it; the names of local variables
    are (an identity is never told equal by renaming).

    Conservative (``identity_basis: conservative``): a module that holds anything through which code may reach a name it
    does not write out (``globals()``, ``exec``, ``getattr`` with a computed name, a star import, a format text that reads an
    attribute, a text with a double underscore, ...) or that does not parse is read whole: its normalised statements in order. ``why`` says what was found.
    """
    module = _module(program)
    names = sorted({name for name in roots if isinstance(name, str)})
    if module.why:
        payload = {"rule": IDENTITY_RULE, "basis": CONSERVATIVE, "roots": names, "module": list(module.whole)}
        return {"identity": _digest(payload), "identity_basis": CONSERVATIVE, "why": list(module.why), "statements": len(module.whole)}
    chosen, needed = _reach(module, names)
    payload = {"rule": IDENTITY_RULE, "basis": STATIC, "roots": names, **_covered(module, chosen, needed)}
    return {"identity": _digest(payload), "identity_basis": STATIC, "why": [], "statements": len(chosen)}


def closure_identity(program: str, roots: Iterable[str | None]) -> str:
    """The digest of the code ``roots`` reach in ``program`` (:func:`closure_record`)."""
    return closure_record(program, roots)["identity"]


# ------------------------------------------------------------------------------------------------ what a run can enter (scheme 3)
@dataclasses.dataclass(frozen=True)
class _Declared:
    """A complete declaration as scheme 3 reads it."""

    texts: frozenset[str]  # every text in it
    places: tuple[tuple[str | None, str, str], ...]  # where the planner calls a function from: the skill (None: the program's own), the place, the function


def places_of(model: Mapping[str, Any]) -> list[tuple[str | None, str, str]]:
    """Every function of a program the planner calls by a declaration, with the place it is named at: the references of
    :func:`friday_agent.skill_model.runtime_form`, which is all a planner has of a program."""
    goal = model.get("goal")
    found: list[tuple[str | None, str, Any]] = [
        (None, "observe", model.get("observe")), (None, "goal", goal.get("check") if isinstance(goal, Mapping) else goal),
        (None, "finish", model.get("finish")), (None, "conclude", model.get("conclude"))]
    for name, skill in _skills(model).items():
        checks = skill.get("checks") if isinstance(skill.get("checks"), Mapping) else {}
        found += [(name, place, skill.get(place)) for place in ("candidates", "validate", "execute")]
        found += [(name, place, checks.get(place)) for place in ("completion", "deviation")]
        found += [(name, f"{kind}:{item.get('name')}", item.get(key)) for kind, key, listed in (("condition", "check", "conditions"), ("effect", "predict", "effects"))
                  for item in skill.get(listed) or () if isinstance(item, Mapping)]
    return [(skill, place, function) for skill, place, function in found if isinstance(function, str)]


def _texts(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _texts(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _texts(item)


@functools.lru_cache(maxsize=256)
def _declared_by(text: str) -> _Declared | None:
    try:
        model = json.loads(text)
    except ValueError:
        return None
    skills = model.get("skills") if isinstance(model, dict) else None
    if not isinstance(skills, list) or not isinstance(model.get("observe"), str) or len(_skills(model)) != len(skills):
        return None
    if not all(isinstance(skill.get("candidates"), str) and isinstance(skill.get("execute"), str) for skill in skills):
        return None  # a skill of the library taken by name: which functions it has is not said here
    return _Declared(frozenset(_texts(model)), tuple(places_of(model)))


def _declaration(module: _Module, declaration: Mapping[str, Any] | str | None) -> _Declared | None:
    """The declaration as given, where it is a complete one of this very module: every skill of it says its functions, and the
    module binds each function it names. None otherwise: a declaration that is not the program's says nothing of it."""
    if declaration is None:
        return None
    told = _declared_by(declaration if isinstance(declaration, str) else json.dumps(declaration, sort_keys=True, default=str))
    return told if told is not None and all(function in module.bound for _skill, _place, function in told.places) else None


@functools.lru_cache(maxsize=64)
def _live(program: str, named: frozenset[str]) -> _Module:
    """The module without the bodies of the functions no run can enter, where a declaration names ``named`` of its names.

    Every statement at the top is executed when the module is loaded. The body of a function is executed only when its
    object is called, and the object is had by reading its name, from a decorator it was handed to, or by the planner
    under a name of the declaration. So a function can be entered when the declaration names it, a statement executed
    at loading reads it, a decorator was handed it, or a function that can be entered reads it. The body of every other
    is read as ``pass``; its decorators and defaults, which loading executes, stay. A run of the program is a run of the
    module so read. A module that is read whole (``why``) is given as it is."""
    module = _module(program)
    if module.why:
        return module
    nodes = ast.parse(program).body
    binders = _binders(module.statements)
    live = {statement.index for statement in module.statements if statement.kind != "def" or getattr(nodes[statement.index], "decorator_list", None)}
    waiting = [*named, *(name for statement in module.statements for name in (statement.reads if statement.index in live else statement.load_reads))]
    while waiting:
        for statement in binders.get(waiting.pop(), ()):
            if statement.index not in live:
                live.add(statement.index)
                waiting += statement.reads
    if len(live) == len(module.statements):
        return module
    statements = list(module.statements)
    for index in set(range(len(nodes))) - live:
        nodes[index].body = [ast.Pass()]
        statements[index] = _statement(index, nodes[index])
    return _linked(tuple(statements))


KIT_LOG = ("KIT_NOTES", "KIT_NOTES_LIMIT", "kit_plain", "kit_note", "kit_notes")
# The kits' logs that keep copies, hand out copies and answer nothing (``kit_copies/telemetry.py``), each by the digest of its statements.
KIT_LOGS_KEPT_APART = frozenset({"62e40d179db686ccb7c67d51c11f68549671867055c0d39e5bcda5d704f184c4"})


@functools.lru_cache(maxsize=64)
def _noted(program: str, named: frozenset[str] | None) -> _Module | None:
    """The module (``named``: as :func:`_live` reads it) in which a call of ``kit_note`` is no write, or None where it may be one.

    Under ``actor.kit_log: copies`` the kit keeps a copy of what it is given, gives out copies and answers nothing whatever
    it holds, and nothing but ``kit_note`` writes to it. Then what a function notes is seen by the code that calls
    ``kit_notes`` and by no other, and ``kit_note`` is read as a function without effect: its own text counts, the log does
    not. It holds only where the module has exactly these statements of the kit (:data:`KIT_LOGS_KEPT_APART`), binds each
    name of them once and none of the built-in names they use, and no other statement of it names the log."""
    module = _module(program) if named is None else _live(program, named)
    binders = _binders(module.statements)
    if module.why or any(len(binders.get(name, ())) != 1 for name in KIT_LOG):
        return None
    log = [binders[name][0] for name in KIT_LOG]
    if _digest([statement.dump for statement in log]) not in KIT_LOGS_KEPT_APART:
        return None
    own = {statement.index for statement in log}
    if (set().union(*(statement.reads for statement in log)) - set(KIT_LOG)) & module.bound:
        return None
    if any("KIT_NOTES" in statement.reads | statement.stores | statement.binds for statement in module.statements if statement.index not in own):
        return None
    writes = binders["kit_note"][0].index
    return _linked(tuple(dataclasses.replace(statement, reads=frozenset(), stores=frozenset(), escapes=frozenset()) if statement.index == writes else statement
                         for statement in module.statements))


def _crossed(module: _Module, needed: set[str], places: Iterable[tuple[str | None, str, str]], skill: str | None) -> bool:
    """Whether a function the planner enters for another skill, the goal or ``finish`` can change something the code needs.

    ``observe`` is the claim's own (or, for an instance of a schema, a writer whose place is told); ``conclude`` is
    called once, after the last step."""
    changeable = needed & module.mutable
    if not changeable:
        return False
    outside = ("conclude",) if skill is None else ("observe", "conclude")
    entered = {function for owner, place, function in places if place not in outside and (skill is None or owner != skill)}
    binders = _binders(module.statements)
    return any(module.effects[statement.index] & changeable for function in entered for statement in binders.get(function, ()))  # what running it may set, through all it calls


def live_record(program: str, roots: Iterable[str | None], declaration: Mapping[str, Any] | str | None = None, *, skill: str | None = None) -> dict[str, Any]:
    """The identity of the code ``roots`` reach in ``program`` as a run of it under ``declaration`` can execute it (scheme 3).

    The closure of :func:`closure_record` with two things a declaration tells:

    * **what can be entered** (:func:`_live`): a function no run can enter ties no claim to what its body does. A library
      that grows by a function the task does not take changes no claim of the task;
    * **where the planner calls from**. A function of the closure is called by the planner at the places the declaration
      names it at; the places of ``skill`` and of ``observe`` are part of the identity (``called_from``). And where a
      function entered for another skill, the goal or ``finish`` can change something changeable the code needs
      (:func:`_crossed`), what the code finds there depends on what that skill does with its own binding: the claim is
      then read as one of the whole declared program (``read_as: program``): the closure of every function the declaration names
      but ``conclude``, with all their places.

    A function that keeps a note writes to the kit's log, and is part of every claim whose code does, unless the kit is the
    one whose log keeps copies and nothing the claim needs reads it (:func:`_noted`).

    ``declaration`` is the one the program ran under, with every skill of the library written out from the package this
    very program was assembled with. It is the caller's to give, with the program it belongs to: nothing here keeps one,
    looks one up or takes ``model`` of a claim for it. Without one, or with one that is not complete or names a function
    the program does not bind, nothing is left out and nothing is said of the places (``declared`` false); such an
    identity is never one read with a declaration. ``skill``: whose claim it is (None: of the program's own)."""
    module = _module(program)
    names = sorted({name for name in roots if isinstance(name, str)})
    told = _declaration(module, declaration)
    named = None if told is None else told.texts & module.bound
    if named is not None:
        module = _live(program, named)
    payload: dict[str, Any] = {"rule": LIVE_RULE, "roots": names, "declared": told is not None}
    ends = [] if told is None else [place for place in told.places if place[1] != "conclude"]
    if module.why:
        payload.update(basis=CONSERVATIVE, module=list(module.whole), read_as="program", called_from=sorted(map(list, ends), key=str))
        return {"identity": _digest(payload), "identity_basis": CONSERVATIVE, "why": list(module.why), "statements": len(module.whole), "declared": told is not None, "read_as": "program"}
    for read in (_noted(program, named), module):  # the kit's log is no part of the claim where nothing the claim needs reads it
        if read is not None:
            chosen, needed = _reach(read, names)
            whole = told is not None and _crossed(read, needed, told.places, skill)
            if whole:
                chosen, needed = _reach(read, {*names, *(function for _skill, _place, function in ends)})
            if not needed & {"KIT_NOTES", "kit_notes"}:
                module = read
                break
    if not whole:
        held = {statement.defines for statement in chosen}
        ends = [(None, place, function) for owner, place, function in ends if function in held and (owner == skill or place == "observe")]
    read_as = "program" if whole else "claim"
    payload.update(basis=STATIC, read_as=read_as, called_from=sorted(map(list, ends), key=str), **_covered(module, chosen, needed))
    return {"identity": _digest(payload), "identity_basis": STATIC, "why": [], "statements": len(chosen), "declared": told is not None, "read_as": read_as}


def _code(program: str, roots: Iterable[str | None], scheme: int, declaration: Mapping[str, Any] | str | None, skill: str | None) -> dict[str, Any]:
    """The code ``roots`` reach, read by ``scheme``: :func:`live_record` under 3, else :func:`closure_record`, which reads no declaration."""
    return live_record(program, roots, declaration, skill=skill) if scheme == 3 else closure_record(program, roots)


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def monitor_identity(monitor: tuple[str, Any] | None) -> str | None:
    """The monitor a run reads: its source (normalised) and the fields of its declaration a run reads (``MONITOR_ACTOR``,
    as :func:`complete_monitor` completes them, so that the slim form and the full one are one)."""
    if monitor is None:
        return None
    source, spec = monitor
    try:
        code: Any = [_dump(node) for node in ast.parse(source).body]
    except (SyntaxError, ValueError, RecursionError, MemoryError, TypeError):
        code = hashlib.sha256(str(source).encode("utf-8", "surrogatepass")).hexdigest()
    if isinstance(spec, str | bytes):
        try:
            spec = json.loads(spec)
        except ValueError:
            spec = {"unreadable": hashlib.sha256(spec if isinstance(spec, bytes) else spec.encode("utf-8")).hexdigest()}
    if isinstance(spec, dict):
        full = complete_monitor(spec)[0]
        spec = {key: full.get(key) for key in MONITOR_ACTOR}
    return _digest({"code": code, "spec": spec})


def _skills(model: Any) -> dict[str, Mapping[str, Any]]:
    skills = model.get("skills") if isinstance(model, Mapping) else None
    return {skill["name"]: skill for skill in skills or () if isinstance(skill, Mapping) and isinstance(skill.get("name"), str)}


def _fields(item: Any, keys: Sequence[str]) -> dict[str, Any]:
    return {key: item.get(key) for key in keys} if isinstance(item, Mapping) else {}


INSTANCE_RULE = "entry-over-ports-1"  # what the identity of a claim covers when its skill is an instance of a schema (:func:`entry_of`)


def instance_of(entry: Any) -> dict[str, Any] | None:
    """The instance a skill of a declaration is, where an expansion wrote one (``wired``, with the schema it is an instance
    of: :func:`friday_agent.skill_instance.written`): ``{"ports": {port: fact}, "parameters": {name: value}}``. None for
    every other skill, and for an entry of that name an expansion did not write."""
    if not isinstance(entry, Mapping) or skill_instance.WIRED not in entry:
        return None
    try:
        if not skill_instance.written(entry):
            return None
        made = entry[skill_instance.WIRED]
        return {skill_instance.PORTS: dict(made[skill_instance.PORTS]), skill_instance.PARAMETERS: copy.deepcopy(dict(made[skill_instance.PARAMETERS]))}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def entry_of(entry: Any) -> tuple[Any, dict[str, Any] | None]:
    """A skill of a declaration as its entry was written, and the instance it is.

    For an instance of a schema: the entry in the names of its ports, which is its own text. An expansion writes two
    things of an entry by the wiring, the facts a condition asks to be observed and the facts an effect's tolerance
    names (:func:`friday_agent.skill_instance.expand`); both are written back here, and the wiring is left out. The
    wiring names each fact once, so this is the entry the package holds, whatever the task wired it to. For every other
    skill: the skill itself and None."""
    instance = instance_of(entry)
    if instance is None:
        return entry, None
    port = {fact: name for name, fact in instance[skill_instance.PORTS].items()}
    own = copy.deepcopy(dict(entry))
    del own[skill_instance.WIRED]
    for item in own.get("conditions") or ():
        if isinstance(item, dict) and isinstance(item.get("observe"), list):
            item["observe"] = [port.get(name, name) if isinstance(name, str) else name for name in item["observe"]]
    for item in own.get("effects") or ():
        if isinstance(item, dict) and isinstance(item.get("tolerance"), dict):
            item["tolerance"] = {port.get(name, name): value for name, value in item["tolerance"].items()}
    return own, instance


def _instance_names(instance: Mapping[str, Any]) -> dict[str, Any]:
    """What of a schema is part of the identity of its claims: which names its functions read as ports and as parameters
    (they decide what the functions see); never the facts the ports are wired to, nor a parameter's value."""
    return {"rule": INSTANCE_RULE, "ports": sorted(instance[skill_instance.PORTS]), "parameters": sorted(instance[skill_instance.PARAMETERS])}


def proposal_record(program: str, model: Mapping[str, Any], skill: str, *, scheme: int = IDENTITY_SCHEME,
                    declaration: Mapping[str, Any] | str | None = None) -> dict[str, Any] | None:
    """The identity of what constructs the bindings of ``skill``: which steps there are to execute. None when the model
    has no such skill.

    The code the skill's ``candidates`` reaches (:func:`closure_record`): the generator, the helpers that compute the
    numbers it hands over in a binding, the constants and tables they read, a function of the library by its content;
    and the code its ``validate`` reaches, which says whether a step may be executed. Of the declaration: the two
    names, and whether the generator returns a whole ``pool`` for the planner to restrict (the planner then asks it for
    another number of candidates). No part of it: what only ranks the steps there are (``cost_steps``, the conditions,
    the evidence itself) and what describes them (texts): which of the constructed bindings a step was executed for is
    told by its row, with the binding whole. Under ``scheme`` 3 the code is read as :func:`live_record` reads it.
    """
    entry = _skills(model).get(skill)
    if entry is None:
        return None
    declared = {"candidates": entry.get("candidates"), "validate": entry.get("validate"), "pool": entry.get("pool") is True}
    code = _code(program, [entry.get("candidates"), entry.get("validate")], scheme, declaration, skill)
    rule = LIVE_PROPOSAL_RULE if scheme == 3 else PROPOSAL_RULE
    payload = {"rule": rule, "skill": skill, "declared": declared, "code": code["identity"]}
    return {"identity": _digest(payload), "identity_basis": code["identity_basis"], "why": code["why"], "rule": rule}


def claim_record(program: str, model: Mapping[str, Any], skill: str, kind: str, name: str, *, monitor: tuple[str, Any] | None = None,
                 environment: Mapping[str, Any] | None = None, scheme: int = IDENTITY_SCHEME,
                 declaration: Mapping[str, Any] | str | None = None) -> dict[str, Any] | None:
    """The identity of one claim: what can change whether it comes out true. None when the model has no such claim.

    Two parts. The **behaviour**: what a step does with a binding and how it is judged. An effect (``effect``): the code
    its ``predict``, its skill's ``execute`` and the model's ``observe`` reach (:func:`closure_record`), its tolerance.
    A condition (``condition``): the code its ``check`` reaches and everything the judgement of its step reads, which is
    what decides its evidence: the skill's ``execute``, ``observe``, the completion and deviation checks, every
    effect's ``predict`` and tolerance, what a cancellation is taken as; and the condition's ``kind``, ``basis`` and
    ``observe``. Both: the monitor that runs beside the step (it may cancel it), and the framework the program was
    handed over under. Texts (``claim``, ``scope``, ...) are no part of it. The **proposal**: what constructs the
    bindings the skill is executed for (:func:`proposal_record`), the same for every claim of a skill.

    The line between the two is the binding: ``execute(facts, binding)`` reads nothing of the generator but what the
    binding hands over, so the behaviour fixes what a given binding does in a given scene, and the proposal fixes which
    bindings there are. A count of records that does not say for which binding each step was executed is a record of
    both: under ``scheme`` 2 the identity is the two together, and a pull commanded at another length is another claim.
    Under ``scheme`` 1 (Friday 1.0) it is the behaviour alone. Under ``scheme`` 3 it is the two together, the code of
    each read by :func:`live_record`: as a run under ``declaration`` can execute it, ``declaration`` being the complete
    one the program ran under (``model`` may hold references; it is never read as that). No other scheme reads it.

    **An instance of a schema** (a skill of the library that reads the task through ports; :func:`entry_of`). A closed
    skill reads the facts of its task by their names, and nothing says which of the task's surroundings it depends on,
    so all of them are part of what its claim says: how the task observes, the monitor beside the step. A schema says
    what its skill depends on: its ports and its parameters, and nothing else of the task is visible to its functions.
    The claim of an instance is therefore a claim of the entry: the identity is computed on the entry's own text, in
    the names of its ports (the same code reached from the same roots, the declared claim as the package wrote it, the
    names of the ports and parameters), with the framework of the hand-over. No part of it: the wiring and the values
    of the parameters, which are in the binding of every step (``ports``, ``parameters``); the task's ``observe`` and
    its monitor, which are where the entry was tried and not what it is. One entry wired in two tasks is one claim
    with two bindings; a task whose program sets a name the entry's code needs has changed the entry, and the closure
    says so. Every skill that is no instance has the identity it had, to the byte.

    ``{"identity", "identity_basis", "why", "rule"}``, and under scheme 2 ``"identity_scheme"``, ``"behaviour"`` (the
    identity of scheme 1) and ``"proposal"``; under 3 the same (the behaviour is no identity of scheme 1), with ``"declared"``
    (whether a declaration of this program was given) and ``"read_as"`` (``claim``, or ``program`` where another skill
    can change what the claim's code needs). ``identity_basis`` is ``conservative`` when the program's code was read
    whole (``why``), else ``static``.
    """
    if scheme not in IDENTITY_SCHEMES:
        raise ValueError(f"the scheme of a claim's identity is one of {sorted(IDENTITY_SCHEMES)}, not {scheme!r}")
    entry = _skills(model).get(skill)
    if entry is None:
        return None
    entry, instance = entry_of(entry)
    listed = entry.get("conditions" if kind == "condition" else "effects") or ()
    claim = next((item for item in listed if isinstance(item, Mapping) and item.get("name") == name), None)
    if claim is None:
        return None
    observe = model.get("observe") if isinstance(model, Mapping) and instance is None else None
    declared: dict[str, Any] = {"execute": entry.get("execute"), "observe": observe}
    if instance is not None:
        declared["instance"] = _instance_names(instance)
        monitor = None
    if kind == "effect":
        declared["claim"] = {**_fields(claim, ("name", "predict")), "tolerance": claim.get("tolerance", 0)}
        roots: list[Any] = [entry.get("execute"), observe, claim.get("predict")]
    else:
        checks = entry.get("checks") if isinstance(entry.get("checks"), Mapping) else {}
        effects = [{**_fields(item, ("name", "predict")), "tolerance": item.get("tolerance", 0)} for item in entry.get("effects") or () if isinstance(item, Mapping)]
        progress = checks.get("progress") if isinstance(checks.get("progress"), list) else []
        declared.update(claim=_fields(claim, ("name", "kind", "basis", "check", "observe")), completion=checks.get("completion"), deviation=checks.get("deviation"),
                        on_cancel=[item.get("on_cancel") for item in progress if isinstance(item, Mapping)], effects=effects)
        roots = [entry.get("execute"), observe, claim.get("check"), checks.get("completion"), checks.get("deviation"), *(item.get("predict") for item in effects)]
    code = _code(program, roots, scheme, declaration, skill)
    payload = {"rule": LIVE_RULE if scheme == 3 else IDENTITY_RULE, "kind": kind, "skill": skill, "name": name, "declared": declared, "code": code["identity"],
               "monitor": monitor_identity(monitor), "environment": dict(environment) if environment else None}
    behaviour = {"identity": _digest(payload), "identity_basis": code["identity_basis"], "why": code["why"], "rule": payload["rule"]}
    if scheme == 1:
        return behaviour
    proposal = proposal_record(program, model, skill, scheme=scheme, declaration=declaration) or {"identity": None, "identity_basis": STATIC, "why": []}
    rule = IDENTITY_SCHEMES[scheme]
    return {"identity": _digest({"rule": rule, "behaviour": behaviour["identity"], "proposal": proposal["identity"]}),
            "identity_basis": CONSERVATIVE if CONSERVATIVE in (behaviour["identity_basis"], proposal["identity_basis"]) else STATIC,
            "why": sorted({*behaviour["why"], *proposal["why"]}), "rule": rule, "identity_scheme": scheme,
            "behaviour": behaviour["identity"], "proposal": proposal["identity"],
            **({key: code[key] for key in ("declared", "read_as")} if scheme == 3 else {})}


def claim_identity(program: str, model: Mapping[str, Any], skill: str, kind: str, name: str, *, monitor: tuple[str, Any] | None = None,
                   environment: Mapping[str, Any] | None = None, scheme: int = IDENTITY_SCHEME,
                   declaration: Mapping[str, Any] | str | None = None) -> str | None:
    """The identity of one claim (:func:`claim_record`); None when the model has no such claim."""
    told = claim_record(program, model, skill, kind, name, monitor=monitor, environment=environment, scheme=scheme, declaration=declaration)
    return None if told is None else told["identity"]


STEP_RULE = "step-claims-1"  # what the identity of "a step of this skill goes as predicted" covers (:func:`step_record`)


def step_record(program: str, model: Mapping[str, Any], skill: str, *, monitor: tuple[str, Any] | None = None, environment: Mapping[str, Any] | None = None,
                scheme: int = IDENTITY_SCHEME, declaration: Mapping[str, Any] | str | None = None) -> dict[str, Any] | None:
    """The identity of the claim that a step of ``skill`` goes as predicted: every claim of the skill, by its identity
    (:func:`claim_record`), and the code the judgement of a step reaches when the skill declares no claim (``execute``,
    ``observe``, the completion and deviation checks). None when the model has no such skill. The form of a claim's
    record, ``rule`` :data:`STEP_RULE` with the scheme's."""
    entry = _skills(model).get(skill)
    if entry is None:
        return None
    records = [(kind, item["name"], claim_record(program, model, skill, kind, item["name"], monitor=monitor, environment=environment, scheme=scheme,
                                                  declaration=declaration))
               for kind, key in (("condition", "conditions"), ("effect", "effects"))
               for item in entry.get(key) or () if isinstance(item, Mapping) and isinstance(item.get("name"), str)]
    instance = instance_of(entry)  # an instance of a schema: the entry's step, whatever the task observes and monitors (:func:`claim_record`)
    checks = entry.get("checks") if isinstance(entry.get("checks"), Mapping) else {}
    observe = model.get("observe") if isinstance(model, Mapping) and instance is None else None
    code = _code(program, [entry.get("execute"), observe, checks.get("completion"), checks.get("deviation")], scheme, declaration, skill)
    rule = f"{STEP_RULE}+{IDENTITY_SCHEMES[scheme]}"
    payload: dict[str, Any] = {"rule": rule, "skill": skill, "code": code["identity"], "monitor": monitor_identity(None if instance is not None else monitor),
                               "environment": dict(environment) if environment else None}
    if instance is not None:
        payload["instance"] = _instance_names(instance)

    def digest(part: str) -> str:
        return _digest({**payload, "claims": [[kind, name, None if record is None else record.get(part)] for kind, name, record in records]})

    bases = [code["identity_basis"], *(record["identity_basis"] for _kind, _name, record in records if record is not None)]
    told = {"identity": digest("identity"), "identity_basis": CONSERVATIVE if CONSERVATIVE in bases else STATIC,
            "why": sorted({*code["why"], *(reason for _kind, _name, record in records if record is not None for reason in record["why"])}), "rule": rule}
    if scheme != 1:
        proposal = proposal_record(program, model, skill, scheme=scheme, declaration=declaration) or {"identity": None}
        told.update(identity_scheme=scheme, behaviour=digest("behaviour"), proposal=proposal["identity"])
    return told


def package_claims(package_source: str, catalog: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]], *, scheme: int = IDENTITY_SCHEME) -> dict[str, str]:
    """The identity of every claim of the skills a package shares, keyed ``<skill>/<kind>/<name>``, read on the package's
    own source by ``scheme``: no program of a task, no monitor and no framework, so that it is the same wherever the
    package is taken, and no declaration: a package is run by no program of its own, so nothing of it is left out. ``catalog``: the entries the package holds for its shared skills
    (``skill_package.shared_entries``), by name or as a list."""
    entries = [entry for entry in (catalog.values() if isinstance(catalog, Mapping) else catalog) if isinstance(entry, Mapping) and isinstance(entry.get("name"), str)]
    model = {"observe": None, "skills": entries}
    told: dict[str, str] = {}
    for entry in entries:
        for kind, key in (("condition", "conditions"), ("effect", "effects")):
            for item in entry.get(key) or ():
                if isinstance(item, Mapping) and isinstance(item.get("name"), str):
                    record = claim_record(package_source, model, entry["name"], kind, item["name"], scheme=scheme)
                    if record is not None:
                        told[f"{entry['name']}/{kind}/{item['name']}"] = record["identity"]
    return told


ENTRY_RULE = "entry-version-1"  # what the version of a library skill by its content covers (:func:`entry_version`)


def entry_version(program: str, model: Mapping[str, Any], skill: str, *, scheme: int = IDENTITY_SCHEME) -> str | None:
    """The version of a skill by its content, for a skill a task took from the library: every claim of the entry by its
    identity, its proposal and the code the judgement of its step reaches (:func:`step_record`), read on the entry's own
    text (:func:`entry_of`) with no ``observe`` of a task, no monitor and no framework, and the names of the ports and
    parameters of its schema where it has one. The same wherever the entry is
    taken and whatever it is wired to, as long as the program that takes it sets no name its code needs; another
    version of the entry is another digest. None when the model has no such skill.

    ``scheme`` 3 reads the claims by :func:`live_record` **without a declaration**, so nothing is left out: read with the
    task's, the version of an entry would say which other skills the task takes; read with the entry alone as the
    declaration, it would be blind to a skill of the task that changes the entry's table."""
    entry = _skills(model).get(skill)
    if entry is None:
        return None
    own, _instance = entry_of(entry)
    record = step_record(program, {"observe": None, "skills": [{key: value for key, value in own.items() if key != SHARED}]}, skill, scheme=scheme)
    if record is None:
        return None
    schema = own.get(skill_instance.SCHEMA) if isinstance(own, Mapping) else None
    names = None if not isinstance(schema, Mapping) else {part: sorted(map(str, schema.get(part) or ())) for part in (skill_instance.PORTS, skill_instance.PARAMETERS)}
    return _digest({"rule": ENTRY_RULE, "step": record["identity"], "schema": names})


def with_shared(declared: str, expanded: str | None, *, instances_only: bool = False) -> str:
    """The declaration of a session as evidence reads it: ``declared`` (``actor_out/skill_model.json``) with every skill
    it takes from the library (``{"shared": "<name>"}``, which names no claim) written in as the session's assembled
    declaration holds it (``expanded``: what the kit expanded with the package the session was handed), the key
    ``shared`` kept so that a reader can tell whose skill it is. ``instances_only``: only the instances of schemas
    (:func:`instance_of`). The text itself, unchanged, when it takes none or when either cannot be read."""
    if not expanded:
        return declared
    try:
        model, full = json.loads(declared), json.loads(expanded)
    except ValueError:
        return declared
    skills = model.get("skills") if isinstance(model, dict) else None
    entries = {skill.get("name"): skill for skill in (full.get("skills") if isinstance(full, dict) else None) or () if isinstance(skill, dict)}
    if not isinstance(skills, list):
        return declared
    changed = False
    for index, skill in enumerate(skills):
        if not (isinstance(skill, dict) and isinstance(skill.get(SHARED), str)):
            continue
        entry = entries.get(skill[SHARED])
        if entry is None or (instances_only and instance_of(entry) is None):
            continue
        skills[index] = {**copy.deepcopy(entry), SHARED: skill[SHARED]}
        changed = True
    return json.dumps(model, sort_keys=True) if changed else declared


VERSION_DOES_NOT_COVER_CLAIM = "version_does_not_cover_claim"


def versions_cover(releases: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Whether the version of a shared skill says everything its claims depend on. ``releases``: for each release of each
    shared skill ``{"entry", "version", "claims"}``, ``claims`` being :func:`package_claims` of the package it was
    released in (the claims of other skills are passed over). A finding ``version_does_not_cover_claim`` for each claim
    that has two identities under one version: a scope sentence read by the version would then be read for code that is
    not the code its rows are of. Empty when every version covers its claims."""
    seen: dict[tuple[str, str, str], dict[str, list[Any]]] = {}
    for position, release in enumerate(releases):
        entry, version = str(release.get("entry")), str(release.get("version"))
        for label, identity in (release.get("claims") or {}).items():
            if str(label).split("/", 1)[0] == str(release.get("skill") or entry):
                seen.setdefault((entry, version, str(label)), {}).setdefault(str(identity), []).append(release.get("release", position))
    return [{"finding": VERSION_DOES_NOT_COVER_CLAIM, "entry": entry, "version": version, "claim": label, "identities": {identity: where for identity, where in sorted(found.items())}}
            for (entry, version, label), found in sorted(seen.items()) if len(found) > 1]


def record_id(run: str, step: Mapping[str, Any]) -> str:
    """How a step row of a run is named in ``support`` and ``counterexamples``."""
    return f"{run}#step{step.get('index')}"


def claim_ledger(runs: Sequence[FormalRun], program: str, model: Mapping[str, Any], *, monitor: tuple[str, Any] | None = None,
                 environment: Mapping[str, Any] | None = None, scheme: int = IDENTITY_SCHEME,
                 declaration: Mapping[str, Any] | str | None = None) -> dict[str, dict[str, Any]]:
    """Every claim of ``model`` with its identity now and the evidence of ``runs``, keyed ``<skill>/<kind>/<name>``.

    ``support`` and ``counterexamples``: the steps of runs in which the claim had the identity it has now (credited).
    ``not_credited``: the evidence of every other run, by run, under the identity the claim had in it (kept, not
    credited: the code it computes is not the code it computes now, or that could not be shown). Under scheme 2 each
    such entry says which part is another (``differs``: ``behaviour``, ``proposal``, or both), with the two parts the
    claim had in the run: a record whose behaviour is the behaviour now is of the same execution of a binding the
    program no longer constructs in the same way. ``scheme`` 1 reads the same runs by the 1.0 rule, in the 1.0 form.
    ``declaration``: under scheme 3 the complete declaration of ``program``; each run has its own (:class:`FormalRun`).
    """
    told: dict[str, dict[str, Any]] = {}
    for skill_name, skill in _skills(model).items():
        for kind, key in (("condition", "conditions"), ("effect", "effects")):
            for item in skill.get(key) or ():
                if isinstance(item, Mapping) and isinstance(item.get("name"), str):
                    record = claim_record(program, model, skill_name, kind, item["name"], monitor=monitor, environment=environment, scheme=scheme, declaration=declaration) or {}
                    told[f"{skill_name}/{kind}/{item['name']}"] = {**record, "support": [], "counterexamples": [], "not_credited": []}
    for run in runs:
        try:
            ran_model = json.loads(run.model)
        except ValueError:
            continue
        identities: dict[str, dict[str, Any] | None] = {}
        kept: dict[str, dict[str, Any]] = {}

        def put(label: str, kind: str, name: str, part: str, step: Mapping[str, Any]) -> None:
            if label not in identities:
                identities[label] = claim_record(run.program, ran_model, str(step.get("skill")), kind, name, monitor=run.monitor, environment=run.environment,
                                                 scheme=scheme, declaration=run.declaration)
            ran = identities[label]
            if ran is not None and ran["identity"] == told[label].get("identity"):
                told[label][part].append(record_id(run.name, step))
                return
            if label not in kept:
                kept[label] = {"run": run.name, "identity": None if ran is None else ran["identity"],
                               "identity_basis": None if ran is None else ran["identity_basis"], "support": [], "counterexamples": []}
                if scheme != 1:
                    parts = {key: None if ran is None else ran.get(key) for key in ("behaviour", "proposal")}
                    kept[label].update(parts, differs=[key for key, value in parts.items() if value is None or value != told[label].get(key)])
            kept[label][part].append(record_id(run.name, step))

        for step in step_rows(planner_rows(run.record)):
            skill_name = step.get("skill")
            effects: dict[str, list[str]] = {}
            for item in step.get("effects") or ():
                if isinstance(item, Mapping) and isinstance(item.get("effect"), str):
                    effects.setdefault(item["effect"], []).append(str(item.get("verdict")))
            for effect, verdicts in effects.items():
                label = f"{skill_name}/effect/{effect}"
                if label not in told:
                    continue
                if "contradicted" in verdicts:
                    put(label, "effect", effect, "counterexamples", step)
                elif verdicts and all(verdict == "confirmed" for verdict in verdicts):
                    put(label, "effect", effect, "support", step)
            for condition in step.get("conditions_at_choice") or ():
                label = f"{skill_name}/condition/{condition.get('name')}"
                if label not in told or condition.get("status") != "holds":
                    continue
                if step.get("judgement") == "as_predicted":
                    put(label, "condition", str(condition.get("name")), "support", step)
                elif step.get("judgement") == "failed":
                    put(label, "condition", str(condition.get("name")), "counterexamples", step)
        for label, entry in kept.items():
            told[label]["not_credited"].append(entry)
    return told


def claim_evidence(runs: Sequence[FormalRun], program: str, model: Mapping[str, Any], *, monitor: tuple[str, Any] | None = None,
                   environment: Mapping[str, Any] | None = None, scheme: int = IDENTITY_SCHEME,
                   declaration: Mapping[str, Any] | str | None = None) -> dict[str, dict[str, list[str]]]:
    """``support`` and ``counterexamples`` for every claim of ``model`` (the credited part of :func:`claim_ledger`)."""
    ledger = claim_ledger(runs, program, model, monitor=monitor, environment=environment, scheme=scheme, declaration=declaration)
    return {label: {"support": entry["support"], "counterexamples": entry["counterexamples"]} for label, entry in ledger.items()}


# ------------------------------------------------------------------------------------------------ the skill model
def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _fact_names(program: str, observe: Any) -> list[str]:
    """The keys of the dictionaries ``observe`` returns as literals in ``program``, in the order they are written."""
    node = _functions(program).get(observe) if isinstance(observe, str) else None
    found: list[str] = []
    if node is None:
        return found
    for item in ast.walk(node):
        if isinstance(item, ast.Return) and isinstance(item.value, ast.Dict):
            for key in item.value.keys:
                if isinstance(key, ast.Constant) and isinstance(key.value, str) and key.value not in found:
                    found.append(key.value)
    return found


def _named_texts(value: Any, filled: str) -> Any:
    """A list of names as a mapping of each to ``filled``; a mapping as it is, its empty texts filled; anything else as it is."""
    if isinstance(value, list) and all(isinstance(name, str) for name in value):
        return {name: filled for name in value}
    if isinstance(value, dict):
        return {key: (text if _text(text) else filled) for key, text in value.items()}
    return value


CLAIM_OF_A_CONDITION = {  # the Host's words of a condition the Actor gave none, by ``evidence.attribution``: what its two lists are for and against
    "step": "where `{own}` holds for a binding, the step goes as predicted",
    "staged": "where `{own}` fails, the step does not go as predicted",
}


def complete_model(slim: Any, *, task: str, program: str, evidence: Mapping[str, Mapping[str, list[str]]] | None = None,
                   scoped: Mapping[str, Any] | None = None, because: bool = False, attribution: str = "step") -> tuple[Any, list[str]]:
    """The full declaration from the Actor's slim one, and the dotted paths the Host wrote.

    ``program`` is the source the declaration names functions of (the kit's part and the Actor's); ``evidence``: what
    :func:`claim_evidence` found (none: every list empty). A value of a wrong type is left as it is, for
    ``skill_model.check`` to say what is wrong with it in today's words. ``scoped``: the records of the skills' steps
    with their bindings, which the planner scores steps by (``applicability.planner_evidence``; None: no such entry,
    the declaration of Friday 1.0). The entry is the Host's: one the Actor's file names is never read, and is refused
    as the unknown entry it is. ``because`` (option ``actor.library_because``): a skill may hold a text of that name, which
    is left out here, so that what runs is the same with it and without it (``library_use.said`` reads it from the
    Actor's file); without the option, and when it is no text, it is refused as the unknown entry it is. ``attribution``: the
    rule ``evidence`` was read by (``evidence.attribution``), which the words of a condition name (:data:`CLAIM_OF_A_CONDITION`).
    """
    if not isinstance(slim, dict):
        return slim, []
    model = copy.deepcopy(slim)
    if because and isinstance(model.get("skills"), list):
        for skill in model["skills"]:
            if isinstance(skill, dict) and _text(skill.get("because")):
                del skill["because"]
    filled: list[str] = []
    evidence = evidence or {}
    if skill_models.EVIDENCE in model:
        if skill_models.host_evidence(model[skill_models.EVIDENCE]):
            model[skill_models.EVIDENCE] = {"named_by": "the Actor", "entry": model[skill_models.EVIDENCE]}  # not the Host's form: the check refuses it
    elif scoped is not None:
        model[skill_models.EVIDENCE] = copy.deepcopy(dict(scoped))
        filled.append(skill_models.EVIDENCE)

    def fill(where: str) -> None:
        filled.append(where)

    if model.get("schema") != skill_models.SCHEMA:
        model["schema"] = skill_models.SCHEMA
        fill("schema")
    if model.get("task") != task:
        model["task"] = task
        fill("task")
    facts = _named_texts(model.get("facts"), "named by the Actor")
    if facts is None:
        facts = {}
    if isinstance(facts, dict):
        observed = [name for skill in model.get("skills") or () if isinstance(skill, dict)
                    for item in skill.get("conditions") or () if isinstance(item, dict) and isinstance(item.get("observe"), list)
                    for name in item["observe"] if isinstance(name, str)]
        for name in [*_fact_names(program, model.get("observe")), *observed]:
            if name not in facts and skill_models._NAME.fullmatch(name):
                facts[name] = "returned by `observe`; the Actor gave no text"
        if not facts:
            facts = {"observed": "what `observe` returns; no fact is named by the Actor or found in `observe`"}
        if facts != model.get("facts"):
            fill("facts")
        model["facts"] = facts
    goal = model.get("goal")
    if isinstance(goal, str):
        model["goal"] = {"check": goal, "meaning": f"judged by `{goal}` from the facts it reads"}
        fill("goal.meaning")
    elif isinstance(goal, dict) and not _text(goal.get("meaning")):
        model["goal"] = {**goal, "meaning": f"judged by `{goal.get('check')}` from the facts it reads"}
        fill("goal.meaning")
    if model.get("conclude") is None:
        model["conclude"] = KIT_CONCLUDE
        fill("conclude")
    skills = model.get("skills")
    if not isinstance(skills, list):
        return model, filled
    for index, skill in enumerate(skills):
        if not isinstance(skill, dict) or SHARED in skill:
            continue  # a skill of the library is written in from the package (``declaration_of_session``)
        if skill_instance.WIRED in skill:  # the Host's entry for a library skill's instance: one the Actor's file names is refused as the unknown entry it is
            skill[skill_instance.WIRED] = {"named_by": "the Actor", "entry": skill[skill_instance.WIRED]}
        name = skill.get("name") if isinstance(skill.get("name"), str) else f"skills[{index}]"
        at = f"skills.{name}"
        if not _text(skill.get("does")):
            skill["does"] = f"the skill `{name}`, executed by `{skill.get('execute')}`"
            fill(f"{at}.does")
        for part in ("roles", "parameters"):
            value = _named_texts(skill.get(part, {}), "named by the Actor")
            if value != skill.get(part):
                fill(f"{at}.{part}")
            skill[part] = value
        checks = skill.get("checks")
        slim_checks = {key: skill.pop(key) for key in _SLIM_SKILL if key in skill}
        if checks is None or slim_checks:
            checks = dict(checks) if isinstance(checks, dict) else {}
            if "completion" in slim_checks:
                checks["completion"] = slim_checks["completion"]
            if "deviation" in slim_checks:
                checks["deviation"] = slim_checks["deviation"]
            progress = list(checks.get("progress") or []) if isinstance(checks.get("progress", []), list) else checks.get("progress")
            if "progress" in slim_checks:
                progress = slim_checks["progress"]
            cancel = slim_checks.get("on_cancel")
            if isinstance(cancel, dict) and isinstance(progress, list):
                for reason, then in cancel.items():
                    progress.append({"watch": f"the monitor cancels the step with the reason `{reason}`", "by": "monitor", "on_cancel": {"reason": reason, "then": then}})
            elif cancel is not None:
                checks["on_cancel"] = cancel  # refused by the check as an unknown entry, in its words
            checks["progress"] = progress
            checks.setdefault("completion", None)
            checks.setdefault("deviation", None)
            skill["checks"] = checks
            fill(f"{at}.checks")
        if isinstance(skill["checks"], dict) and isinstance(skill["checks"].get("progress"), list):
            for position, item in enumerate(skill["checks"]["progress"]):
                if isinstance(item, dict) and isinstance(item.get("on_cancel"), dict):
                    if not _text(item.get("watch")):
                        item["watch"] = f"the monitor cancels the step with the reason `{item['on_cancel'].get('reason')}`"
                        fill(f"{at}.checks.progress[{position}].watch")
                    if "by" not in item:
                        item["by"] = "monitor"
                        fill(f"{at}.checks.progress[{position}].by")
        for kind, key in (("condition", "conditions"), ("effect", "effects")):
            listed = skill.get(key)
            if not isinstance(listed, list):
                continue
            for position, item in enumerate(listed):
                if not isinstance(item, dict):
                    continue
                label = item.get("name") if isinstance(item.get("name"), str) else f"[{position}]"
                where = f"{at}.{key}.{label}"
                if not _text(item.get("claim")):
                    own = item.get("check") if kind == "condition" else item.get("predict")
                    item["claim"] = (CLAIM_OF_A_CONDITION[attribution].format(own=own) if kind == "condition"
                                     else f"after the step, what `{own}` predicts is observed within the tolerance")
                    fill(f"{where}.claim")
                if kind == "condition" and not _text(item.get("scope")) and item.get("basis") in HARD_BASES:
                    item["scope"] = f"holds by its basis `{item['basis']}`; no learned scope"
                    fill(f"{where}.scope")
                found = evidence.get(f"{name}/{kind}/{label}") or {"support": [], "counterexamples": []}
                for part in ("support", "counterexamples"):
                    if item.get(part) != found[part]:
                        fill(f"{where}.{part}")
                    item[part] = list(found[part])
    return model, filled


def model_notes(slim: Any) -> list[str]:
    """What of a slim declaration the Host will replace, as notes (never refusals)."""
    notes: list[str] = []
    if not isinstance(slim, dict):
        return notes
    if "task" in slim:
        notes.append("skill_model.json: `task` is written by the Host (the benchmark's instruction, word for word); yours is replaced")
    for skill in slim.get("skills") or ():
        if not isinstance(skill, dict):
            continue
        for key in ("conditions", "effects"):
            for item in skill.get(key) or ():
                if isinstance(item, dict) and (item.get("support") or item.get("counterexamples")):
                    notes.append(f"skill `{skill.get('name')}`, {key[:-1]} `{item.get('name')}`: `support` and `counterexamples` are written by the Host from formal runs; yours are replaced")
    return notes


# ------------------------------------------------------------------------------------------------ the monitor
def source_paths(spec: Mapping[str, Any]) -> list[str]:
    """Every path ``MonitorSpec._check_sources`` asks ``parameter_sources`` for (``monitoring.py:242-250``)."""
    required = list(_CHOICE_FIELDS)
    for name in _THRESHOLD_FIELDS:
        value = spec.get(name)
        value = _tupled(value)
        required.extend(_numeric_paths(value, name))
    for entry in spec.get("feature_pipeline") or ():
        if isinstance(entry, Mapping) and isinstance(entry.get("name"), str):
            required.append(f"feature_pipeline.{entry['name']}")
            if "max_requests" in entry:
                required.append(f"feature_pipeline.{entry['name']}.max_requests")
    return required


def _tupled(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _tupled(item) for key, item in value.items()}
    if isinstance(value, list):
        return tuple(_tupled(item) for item in value)
    return value


def cited_run(citation: Any) -> tuple[str | None, str | None]:
    """The run a citation names and the reference as written: a run's name, a frame ``run:<name>@<step>``, or
    ``{"run", "step"?}`` / ``{"frame"}``. ``(None, None)`` for anything else."""
    if isinstance(citation, Mapping):
        if isinstance(citation.get("frame"), str):
            citation = citation["frame"]
        elif isinstance(citation.get("run"), str) and citation["run"].strip():
            step = citation.get("step")
            return citation["run"].strip(), citation["run"].strip() if step is None else f"run:{citation['run'].strip()}@{step}"
        else:
            return None, None
    if isinstance(citation, str) and citation.strip():
        text = citation.strip()
        return (text[4:].split("@", 1)[0], text) if text.startswith("run:") else (text, text)
    return None, None


def complete_monitor(slim: Any, *, held_runs: Iterable[str] = ()) -> tuple[Any, list[str], dict[str, Any]]:
    """The full monitor declaration from the Actor's slim one, the fields the Host wrote, and the sources of its numbers.

    Each path ``_check_sources`` asks for is recorded as ``shown`` with the reference when the slim form's optional
    ``citations`` names, for that path, a run of ``held_runs`` (or a frame of one), and as ``stated, not shown``
    otherwise. The third value: ``{"shown": n, "stated_not_shown": m, "notes": [...]}`` (the counts a task reports).
    Not a mapping: as it is, with no source counted.
    """
    if not isinstance(slim, dict):
        return slim, [], {"shown": 0, "stated_not_shown": 0, "notes": []}
    spec = copy.deepcopy(slim)
    filled: list[str] = []
    notes: list[str] = []
    citations = spec.pop(CITATIONS, None)
    if citations is not None and not isinstance(citations, Mapping):
        notes.append(f"`{CITATIONS}` is a mapping of a path to a run or frame; it was not read")
        citations = None
    citations = dict(citations or {})
    for key, empty in _MONITOR_EMPTY.items():
        if key not in spec:
            spec[key] = copy.deepcopy(empty)
            filled.append(key)
    # feature.<name> inputs follow from the features asked of the host: the Actor may leave them out of required_inputs.
    inputs = spec.get("required_inputs")
    if isinstance(inputs, list) and isinstance(spec.get("feature_pipeline"), list):
        for entry in spec["feature_pipeline"]:
            if isinstance(entry, Mapping) and isinstance(entry.get("name"), str) and f"{FEATURE_INPUT}{entry['name']}" not in inputs:
                inputs.append(f"{FEATURE_INPUT}{entry['name']}")
                filled.append(f"required_inputs.{FEATURE_INPUT}{entry['name']}")
    if "parameter_sources" in spec:
        notes.append(f"`parameter_sources` is written by the Host; yours was replaced (cite a run for a number with `{CITATIONS}`)")
    held = {str(name) for name in held_runs}
    paths = source_paths(spec)
    sources: dict[str, dict[str, str]] = {}
    counts = {"shown": 0, "stated_not_shown": 0}
    for path in paths:
        run, reference = cited_run(citations.get(path))
        if run is not None and run in held:
            sources[path] = {"origin": "actor", "ref": f"{SHOWN}: {reference}"}
            counts["shown"] += 1
        else:
            if run is not None:
                notes.append(f"`{CITATIONS}.{path}` names {reference!r}, which is no run you hold: recorded as {STATED}")
            sources[path] = {"origin": "actor", "ref": STATED}
            counts["stated_not_shown"] += 1
        filled.append(f"parameter_sources.{path}")
    unknown = sorted(set(citations) - set(paths))
    if unknown:
        notes.append(f"`{CITATIONS}` names what the declaration does not hold: {', '.join(unknown[:8])}")
    spec["parameter_sources"] = sources
    host = {
        "api_and_code_versions": {"friday_agent": FRAMEWORK_VERSION, "friday_one": VERSION},
        "evidence_refs": [],
        "counterexamples": [],
        "validation_status": {"state": "unvalidated"},
    }
    for key, value in host.items():
        if key == "validation_status" or key not in spec:
            if spec.get(key) != value:
                filled.append(key)
            spec[key] = value
    return spec, filled, {**counts, "notes": notes}


# ------------------------------------------------------------------------------------------------ what changed
def _declared(skill: Mapping[str, Any]) -> str:
    """A skill's declaration without what the Host writes, as a canonical text."""
    kept = copy.deepcopy(dict(skill))
    for key in ("conditions", "effects"):
        for item in kept.get(key) or ():
            if isinstance(item, dict):
                item.pop("support", None)
                item.pop("counterexamples", None)
    return json.dumps(kept, sort_keys=True, default=str)


def skill_functions(skill: Mapping[str, Any]) -> list[str]:
    """The functions of the program one skill's declaration names."""
    names = [skill.get("candidates"), skill.get("execute"), skill.get("validate")]
    checks = skill.get("checks") if isinstance(skill.get("checks"), Mapping) else {}
    names += [checks.get("completion"), checks.get("deviation")]
    names += [item.get("check") for item in skill.get("conditions") or () if isinstance(item, Mapping)]
    names += [item.get("predict") for item in skill.get("effects") or () if isinstance(item, Mapping)]
    return [name for name in names if isinstance(name, str)]


def changed_skills(before_program: str, before_model: Any, after_program: str, after_model: Any) -> dict[str, Any]:
    """The skills of two versions told apart: added, removed, changed (with what changed), unchanged. Static; nothing runs."""
    before, after = _skills(before_model), _skills(after_model)
    changed: dict[str, list[str]] = {}
    unchanged: list[str] = []
    for name in sorted(set(before) & set(after)):
        what: list[str] = []
        if _declared(before[name]) != _declared(after[name]):
            what.append("declaration")
        for function in sorted(set(skill_functions(before[name])) | set(skill_functions(after[name]))):
            if closure_identity(before_program, (function,)) != closure_identity(after_program, (function,)):
                what.append(f"code of `{function}`")
        if what:
            changed[name] = what
        else:
            unchanged.append(name)
    model_level: list[str] = []
    if isinstance(before_model, Mapping) and isinstance(after_model, Mapping):
        model_level = [key for key in ("observe", "goal", "finish", "conclude", "facts") if before_model.get(key) != after_model.get(key)]
        for key in ("observe", "finish", "conclude"):
            ran, now = before_model.get(key), after_model.get(key)
            if isinstance(now, str) and closure_identity(before_program, (ran,)) != closure_identity(after_program, (now,)):
                model_level.append(f"code of `{now}`")
        ran_goal = before_model.get("goal", {}).get("check") if isinstance(before_model.get("goal"), Mapping) else None
        now_goal = after_model.get("goal", {}).get("check") if isinstance(after_model.get("goal"), Mapping) else None
        if isinstance(now_goal, str) and closure_identity(before_program, (ran_goal,)) != closure_identity(after_program, (now_goal,)):
            model_level.append(f"code of `{now_goal}`")
    return {
        "added": sorted(set(after) - set(before)),
        "removed": sorted(set(before) - set(after)),
        "changed": changed,
        "unchanged": unchanged,
        "model_level": model_level,
    }
