"""Why a planner's search found no sequence, read from the planner's own rows (Friday 1.0.1, track A).

The planner (``friday_agent.isolation.planner``) says of a search without a result only that "no sequence within the
bounds is predicted to reach the goal". Four different things look alike behind that sentence, and each asks for another
correction: a skill that waits for a value only an executed step can give, conditions that need each other, a condition
no skill can change, and a goal no effect speaks of. This module tells them apart.

What a planning problem holds, and when each part is known:

==========================  ================================================  ==========================================
part                        known                                             in the rows
==========================  ================================================  ==========================================
observed fact               before the search (``observe``)                   ``observation.facts``
predicted effect            during the search, as an overlay that never       ``considered[].predicted``, a read with the
                            becomes an observation                            source ``predicted``
candidate binding           during the search; of every step after the        ``considered[].binding``
                            first it is provisional: the search is made
                            again after each executed step
execution-time value        only after the step that measures it ran: as a    in no row of a search; a module value that
                            fact of the next ``observe``, or as a value of    only an executed step writes
                            the module the step wrote
run-time validation         ``validate`` of the first step, the step's own    ``search.validations``, ``step``
                            ``execute``, the comparison with the prediction
==========================  ================================================  ==========================================

The rule. Let ``S`` be the skills, ``U`` those of which the search used a candidate (its conditions did not exclude it),
``B = S - U`` the blocked ones, ``P(s)`` the facts skill ``s`` predicts, ``N(s)`` the facts read by what blocks ``s``.
A blocked skill is one of: its generator raised; its generator gave no candidate on any state the search reached; a
condition excluded every candidate. Then

* a generator without a candidate that reads a value of the module which only an executed step writes: *unavailable
  binding* (a search executes nothing, so the value is what it was when the source was loaded);
* a set of at least two skills of ``B``, each with an excluding condition whose facts other skills predict and all of
  those skills in the set (:func:`_deadlocks`): *circular*. What a generator read does not count: it says nothing of
  why the generator gave nothing;
* an excluding condition whose facts no other skill predicts: *impossible precondition* (for the candidates tried, no
  step before it changes what it read);
* an excluding condition that also read a fact neither ``observe`` names nor a skill predicts: *representation*;
* ``U`` not empty and no skill predicts a fact the goal reads: *representation* (the goal cannot be predicted);
* a bound of the search was reached: *bounds*; else what was observed decides: *world*.

A diagnosis states what the rows hold and what the text of the program says. It refuses nothing, and it is computed from
the program's own record alone: no evaluation, no outcome and no file of the host is read. Nothing here runs a program.
"""

from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

KINDS = ("unavailable_binding", "circular", "impossible_precondition", "representation", "bounds", "world", "undecided")
KIND_OF = {
    "waits_for_execution": "unavailable_binding",
    "waits_for_history": "unavailable_binding",
    "circular": "circular",
    "condition_no_skill_changes": "impossible_precondition",
    "generator_raised": "representation",
    "fact_never_given": "representation",
    "goal_not_predicted": "representation",
    "no_candidate": "representation",
    "search_bound": "bounds",
    "beyond_bounds": "bounds",
    "first_steps_refused": "world",
    "condition_fails": "world",
    "goal_not_met": "world",
    "listing_cut": "undecided",
}
MUTATORS = frozenset({"append", "add", "update", "setdefault", "extend", "insert", "pop", "popitem", "clear", "remove", "discard", "sort", "reverse",
                      "difference_update", "intersection_update", "symmetric_difference_update", "appendleft", "extendleft", "popleft", "rotate"})
"""Every public method by which a list, dict, set, bytearray or deque is changed in its place; those of the language itself
(``__setitem__``) count as well (:func:`_written`)."""
LOOKS = frozenset({"get", "items", "keys", "values", "copy", "index", "count", "union", "intersection", "difference", "symmetric_difference", "issubset", "issuperset", "isdisjoint"})
"""Methods of these that change nothing."""
COPIES = frozenset({"list", "tuple", "set", "dict", "str", "len", "sorted", "min", "max", "sum", "enumerate", "zip", "range"})
"""Builtins that copy or read a list, tuple, set or dict they are given and keep none of it: a value handed to one is not
handed on (:func:`_constants`)."""
EVIDENCE = 200


# ------------------------------------------------------------------------------------------------ the text of a program
def _functions(program: str | None) -> tuple[ast.Module | None, dict[str, ast.FunctionDef]]:
    if not program:
        return None, {}
    try:
        tree = ast.parse(program)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None, {}
    return tree, {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


def _reached(names: Sequence[str | None], functions: Mapping[str, ast.AST]) -> set[str]:
    """The functions of the module that ``names`` reach by naming them, themselves included."""
    waiting, found = [name for name in names if name in functions], set()
    while waiting:
        name = waiting.pop()
        if name in found:
            continue
        found.add(name)
        waiting += [node.id for node in ast.walk(functions[name]) if isinstance(node, ast.Name) and node.id in functions and node.id not in found]
    return found


def _values(expression: ast.expr | None) -> list[ast.expr]:
    """The expressions one of which an expression gives back as it is."""
    if isinstance(expression, ast.BoolOp):
        return [value for part in expression.values for value in _values(part)]
    if isinstance(expression, ast.IfExp):
        return [*_values(expression.body), *_values(expression.orelse)]
    return [] if expression is None else [expression]


def _root(node: ast.AST) -> str | None:
    while isinstance(node, ast.Attribute | ast.Subscript | ast.Starred):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _local(function: ast.AST) -> set[str]:
    shared = {name for node in ast.walk(function) if isinstance(node, ast.Global) for name in node.names}
    named = {arg.arg for arg in ast.walk(function) if isinstance(arg, ast.arg)}
    return (named | {node.id for node in ast.walk(function) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}) - shared


def _written(function: ast.AST, module: set[str]) -> set[str]:
    """The names of the module ``function`` assigns (``global``) or whose object it changes."""
    found: set[str | None] = {node.id for node in ast.walk(function) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    for node in ast.walk(function):
        if isinstance(node, ast.Attribute | ast.Subscript) and isinstance(node.ctx, ast.Store | ast.Del):
            found.add(_root(node))
        elif isinstance(node, ast.Attribute) and (node.attr in MUTATORS or node.attr.startswith("__")):  # called there, or handed on to be called
            found |= {_root(value) for value in _values(node.value)}
    return {name for name in found if name in module} - _local(function)


def _constants(tree: ast.Module) -> tuple[set[str], set[str]]:
    """The names the module binds once and to a literal list, tuple, set or dict of numbers and strings, and the builtins of
    :data:`COPIES` that mean the builtin in this program. Such a value handed to such a builtin can be changed by nobody there:
    what the builtin gives back is another object, and what is in it cannot be changed."""
    bound: Counter[str] = Counter()
    literal = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        bound.update(name.id for name in ast.walk(node) if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store))
        target = node.targets[0] if isinstance(node, ast.Assign) and len(node.targets) == 1 else node.target if isinstance(node, ast.AnnAssign) else None
        if not isinstance(target, ast.Name) or node.value is None:
            continue
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, TypeError, RecursionError, MemoryError):
            continue
        if isinstance(value, list | tuple | set | dict) and all(item is None or isinstance(item, int | float | str) for item in [*value, *(value.values() if isinstance(value, dict) else ())]):
            literal.add(target.id)
    renamed = set(bound)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            renamed.add(node.name)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            renamed |= COPIES if any(item.name == "*" for item in node.names) else {(item.asname or item.name).split(".")[0] for item in node.names}
        elif isinstance(node, ast.Global):
            renamed |= set(node.names)
    return {name for name in literal if bound[name] == 1}, set(COPIES) - renamed


def _only_read(call: ast.Call, copies: set[str], local: set[str]) -> list[ast.expr]:
    """The arguments of a call that it copies or reads and does not give back: with ``min``, ``max`` and ``sum`` the one thing they go through
    (one of several, or what they start from, may be the answer itself), and nothing given by name."""
    if not isinstance(call.func, ast.Name) or call.func.id not in copies - local:
        return []
    if call.func.id in ("min", "max"):
        return call.args if len(call.args) == 1 else []
    return call.args[:1] if call.func.id == "sum" else call.args


def _read(function: ast.AST, module: set[str], constants: tuple[set[str], set[str]] = (set(), set())) -> tuple[set[str], set[str]]:
    """The names of the module ``function`` reads, and those of them it hands on whole (to a call, a return, a new name). A
    literal of numbers and strings that a builtin only copies or reads (``constants``: :func:`_constants`) is not handed on."""
    reads = {node.id for node in ast.walk(function) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
    local = _local(function)
    literal, copies = constants
    handed = set()
    for node in ast.walk(function):
        values: list[ast.AST] = []
        if isinstance(node, ast.Call):
            kept = _only_read(node, copies, local)
            values = [value for value in [*node.args, *[item.value for item in node.keywords]] if not (value in kept and isinstance(value, ast.Name) and value.id in literal)]
        elif isinstance(node, ast.Assign | ast.AnnAssign | ast.Return) and node.value is not None:
            values = [node.value]
        handed |= {value.id for value in values if isinstance(value, ast.Name)}
    return (reads & module) - local, (handed & module) - local


def _callables(tree: ast.Module, functions: Mapping[str, ast.FunctionDef]) -> dict[str, ast.AST]:
    """What runs when a name of the module is used: a function; the methods of a class; what a value is made of or holds of these."""
    found: dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            found[node.name] = node
        elif isinstance(node, ast.Assign | ast.AnnAssign) and node.value is not None and any(isinstance(part, ast.Lambda) or isinstance(part, ast.Name) and (part.id in functions or part.id in found) for part in ast.walk(node.value)):
            found |= {name.id: node.value for target in (node.targets if isinstance(node, ast.Assign) else [node.target]) for name in ast.walk(target) if isinstance(name, ast.Name)}
    return {**found, **functions}


def _handled(part: ast.AST, module: set[str], constants: tuple[set[str], set[str]]) -> set[str]:
    """The names of the module that ``part`` of the text names at a place that does not only look at them: a place that may change
    the value, or keep it under another name. An element of a value that is taken out of it is not followed."""
    local = _local(part)
    literal, copies = constants
    looked: set[int] = set()
    for node in ast.walk(part):
        found: list[ast.expr | None] = []
        if isinstance(node, ast.Subscript | ast.Starred) and isinstance(node.ctx, ast.Load):
            found = [node.value]
        elif isinstance(node, ast.For | ast.comprehension):
            found = [node.iter, *(node.ifs if isinstance(node, ast.comprehension) else [])]
        elif isinstance(node, ast.If | ast.While | ast.IfExp | ast.Assert):
            found = [node.test]
        elif isinstance(node, ast.Compare):
            found = [node.left, *node.comparators]
        elif isinstance(node, ast.BinOp):
            found = [node.left, node.right]
        elif isinstance(node, ast.UnaryOp):
            found = [node.operand]
        elif isinstance(node, ast.AugAssign | ast.FormattedValue):
            found = [node.value]
        elif isinstance(node, ast.Call):
            kept = [value for item in _only_read(node, copies, local) for value in _values(item)]
            looked |= {id(value) for value in kept if isinstance(value, ast.Name) and value.id in literal}
            found = [node.func.value] if isinstance(node.func, ast.Attribute) and node.func.attr in LOOKS else []
        looked |= {id(value) for item in found for value in _values(item)}
    return {node.id for node in ast.walk(part) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in module and id(node) not in looked} - local


def _consulted(part: ast.AST, module: set[str]) -> set[str]:
    """The names of the module ``part`` reads for more than to write to them: a note that is only put down is not consulted."""
    changing = [node for node in ast.walk(part) if isinstance(node, ast.Subscript | ast.Attribute) and isinstance(node.ctx, ast.Store | ast.Del)]
    changing += [node.value.func for node in ast.walk(part) if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr in MUTATORS]
    written_to = set()
    for node in changing:
        while isinstance(node, ast.Attribute | ast.Subscript):
            node = node.value
        written_to.add(id(node))
    return {node.id for node in ast.walk(part) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in module and id(node) not in written_to} - _local(part)


def _module(tree: ast.Module, constants: tuple[set[str], set[str]]) -> tuple[set[str], set[str], list[set[str]]]:
    """The names a program binds at its top, those of them whose value may be changed in its place, and those that may mean one
    value or hold it: what a statement binds, with what it hands to it."""
    module: set[str] = set()
    mutable: set[str] = set()
    together: list[set[str]] = []
    for node in tree.body:
        if not isinstance(node, ast.Assign | ast.AnnAssign):
            continue
        names = {name.id for target in (node.targets if isinstance(node, ast.Assign) else [node.target]) for name in ast.walk(target) if isinstance(name, ast.Name)}
        handed = set() if node.value is None else _handled(node.value, module, constants) & mutable
        module |= names
        if handed or isinstance(node.value, ast.Dict | ast.List | ast.Set | ast.Call | ast.ListComp | ast.DictComp | ast.SetComp | ast.BinOp):
            mutable |= names
        if handed or isinstance(node, ast.Assign) and len(node.targets) > 1:
            together.append(handed | names)
    return module, mutable, together


def _and_others(names: set[str], together: Sequence[set[str]]) -> set[str]:
    """``names`` with every name that may mean the value of one of them or hold it (:func:`_module`)."""
    while more := {name for group in together if group & names for name in group} - names:
        names = names | more
    return names


def _entries(model: Mapping[str, Any]) -> dict[str, dict[str, list[Any]]]:
    """By skill of a declaration (slim or full): the names of its functions by when the planner calls them."""
    found: dict[str, dict[str, list[Any]]] = {}
    for skill in model.get("skills") or ():
        if not isinstance(skill, Mapping) or not isinstance(skill.get("name"), str):
            continue
        checks = skill.get("checks") if isinstance(skill.get("checks"), Mapping) else {}
        conditions = [item.get("check") for item in skill.get("conditions") or () if isinstance(item, Mapping)]
        effects = [item.get("predict") for item in skill.get("effects") or () if isinstance(item, Mapping)]
        after = [skill.get("execute"), checks.get("completion"), checks.get("deviation"), skill.get("completion"), skill.get("deviation")]
        found[skill["name"]] = {"candidates": [skill.get("candidates")], "search": [skill.get("candidates"), *conditions, *effects, skill.get("validate")],
                                "effects": effects, "after": after}
    return found


def _predicted_names(names: Sequence[Any], functions: Mapping[str, ast.FunctionDef]) -> set[str]:
    """The facts the text of the effects ``names`` writes out as keys (what a skill the search never used would predict)."""
    found = set()
    for name in names:
        for node in ast.walk(functions[name]) if name in functions else ():
            if isinstance(node, ast.Dict):
                found |= {key.value for key in node.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)}
            elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                found.add(node.slice.value)
    return found


def _named_facts(name: Any, functions: Mapping[str, ast.FunctionDef]) -> set[str]:
    """The facts the text of the generator ``name`` asks its first argument for by name."""
    if name not in functions or not functions[name].args.args:
        return set()
    facts = functions[name].args.args[0].arg
    return {node.args[0].value for node in ast.walk(functions[name])
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and _root(node.func) == facts and node.args
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)}


def written_by_execution_only(program: str | None, model: Mapping[str, Any] | None) -> dict[str, list[dict[str, Any]]]:
    """By skill: the values of the module its generator reads and that only functions of an executed step write.

    ``{skill: [{"name", "read_in", "written_in"}]}``. A value that a function of the search or ``observe`` writes as well,
    or hands on whole (where the text no longer says who writes it), is left out: the statement is made only where the
    text bears it.
    """
    tree, functions = _functions(program)
    if tree is None or not isinstance(model, Mapping):
        return {}
    constants = _constants(tree)
    module, mutable, together = _module(tree, constants)
    functions = _callables(tree, functions)
    entries = _entries(model)
    goal = model.get("goal") if isinstance(model.get("goal"), Mapping) else {}
    before = _reached([model.get("observe"), goal.get("check"), *[name for told in entries.values() for name in told["search"]]], functions)
    after = _reached([model.get("finish"), model.get("conclude"), *[name for told in entries.values() for name in told["after"]]], functions) - before
    unsure = {name for function in before for name in (_written(functions[function], module) | _read(functions[function], module, constants)[1] | (_handled(functions[function], module, constants) & mutable))}
    unsure = _and_others(unsure, together)
    writers: dict[str, list[str]] = {}
    for function in sorted(after):
        for name in _written(functions[function], module) - unsure:
            writers.setdefault(name, []).append(function)
    found: dict[str, list[dict[str, Any]]] = {}
    for skill, told in entries.items():
        for function in sorted(_reached(told["candidates"], functions)):
            for name in sorted(_read(functions[function], module)[0] & set(writers)):
                found.setdefault(skill, []).append({"name": name, "read_in": function, "written_in": writers[name]})
    return found


def left_in_the_module(program: str | None, model: Mapping[str, Any] | None, *, executed: bool = False, searched: bool = False) -> list[str]:
    """The values of the module the functions of a search read and that ``observe`` (with ``executed``: an executed step as
    well) may have written: what a search made without them does not have. A mutable value counts as written wherever it is not
    only looked at (:func:`_handled`); a literal of numbers and strings that no function changes and that a builtin copies or
    reads is looked at (:func:`_constants`).

    ``searched``, as after every executed step: the run had made a search before, by the same functions in the same module.
    What they themselves write there and also consult was left by it. That they hand a value on counts for nothing here: a
    search that gives a constant list of the module to a function would be left undecided for it. Not found by this test: a
    function of a search that changes what it was handed, and a change of an element that was taken out of a value before."""
    tree, functions = _functions(program)
    if tree is None or not isinstance(model, Mapping):
        return []
    literal, copies = _constants(tree)
    module, mutable, together = _module(tree, (literal, copies))
    functions = _callables(tree, functions)
    entries = _entries(model)
    goal = model.get("goal") if isinstance(model.get("goal"), Mapping) else {}
    constants = (literal - _and_others({name for function in functions.values() for name in _written(function, module)}, together), copies)
    writers = _reached([model.get("observe"), *([name for told in entries.values() for name in told["after"]] if executed else [])], functions)
    written = {name for function in writers for name in (_written(functions[function], module) | (_handled(functions[function], module, constants) & mutable))}
    readers = _reached([goal.get("check"), *[name for told in entries.values() for name in told["search"]]], functions)
    left = _and_others(written, together) & {name for function in readers for name in _read(functions[function], module)[0]}
    if executed or searched:
        left |= _and_others({name for function in readers for name in _written(functions[function], module)}, together) & {name for function in readers for name in _consulted(functions[function], module)}
    return sorted(left)


# ------------------------------------------------------------------------------------------------ the rows
def searches(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Each search of a run with the observation it started from and the number of steps executed before it."""
    found: list[dict[str, Any]] = []
    observed: Mapping[str, Any] | None = None
    steps, bounds, names = 0, {}, []
    for row in rows:
        kind = row.get("kind")
        if kind == "start":
            bounds, names = dict(row.get("bounds") or {}), [str(skill.get("name")) for skill in row.get("skills") or ()]
        elif kind == "observation":
            observed = row
        elif kind == "step":
            steps += 1
        elif kind == "search":
            found.append({"row": row, "observation": observed, "after_steps": steps, "bounds": bounds, "skills": names})
    return found


def _cycles(edges: Mapping[str, set[str]]) -> list[list[str]]:
    """The groups of skills that reach each other (a skill that reaches itself is one), in the order of the declaration."""
    def reach(start: str) -> set[str]:
        waiting, seen = list(edges.get(start, ())), set()
        while waiting:
            item = waiting.pop()
            if item not in seen:
                seen.add(item)
                waiting += edges.get(item, ())
        return seen

    reached = {name: reach(name) for name in edges}
    found: list[list[str]] = []
    for name in edges:
        if name in reached[name] and not any(name in group for group in found):
            found.append([other for other in edges if other == name or (other in reached[name] and name in reached[other])])
    return found


def _short(value: Any) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= EVIDENCE else text[:EVIDENCE] + "..."


def _deadlocks(waits: Mapping[str, Sequence[tuple[set[Any], set[str]]]]) -> list[tuple[set[str], set[Any]]]:
    """The groups of at least two skills that wait for each other and for nobody else, each with the facts it waits for.

    ``waits``: per skill without a usable candidate, for each condition that excluded one, the facts it read that another
    skill predicts and those skills. A skill waits inside a set when one of its conditions has predictors and all of them
    are in the set; the greatest such set is what is left after taking out, until nothing changes, each skill that does
    not. A skill that is blocked for a reason of its own (a condition no other skill changes) is taken out, and with it
    whoever only waits for that skill: its own reason is the one to tell."""
    left = set(waits)
    while True:
        inside = {name for name in left if any(others and others <= left for _facts, others in waits[name])}
        if inside == left:
            break
        left = inside
    held = {name: [(facts, others) for facts, others in waits[name] if others and others <= left] for name in left}
    edges = {name: set().union(*(others for _facts, others in held[name])) for name in left}
    return [(set(group), set().union(*(facts for name in group for facts, others in held[name] if others <= set(group))))
            for group in _cycles(edges) if len(group) > 1 and all(any(others <= set(group) for _facts, others in held[name]) for name in group)]


def diagnose_search(told: Mapping[str, Any], *, program: str | None = None, model: Mapping[str, Any] | None = None,
                    calls: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any] | None:
    """The diagnosis of one entry of :func:`searches`; None when the search chose a sequence.

    ``calls``: what a replay saw of each generator call (:mod:`friday_one.plan_replay`), for the facts a generator read.
    """
    row = told["row"]
    if row.get("chosen") is not None:
        return None
    last = (row.get("passes") or [{}])[-1]
    considered = [item for item in last.get("considered") or () if isinstance(item, Mapping)]
    whole = not last.get("considered_omitted")
    order = list(told.get("skills") or ()) or list(dict.fromkeys(str(item.get("skill")) for item in considered))
    _tree, functions = _functions(program)
    entries = _entries(model) if isinstance(model, Mapping) else {}
    late = written_by_execution_only(program, model)
    by_skill = {name: [item for item in considered if item.get("skill") == name] for name in order}
    used = {name: [item for item in items if "generator_error" not in item and item.get("excluded_by") is None] for name, items in by_skill.items()}
    predicts = {name: {fact for item in used[name] for fact in item.get("predicted") or {}} or _predicted_names((entries.get(name) or {}).get("effects") or (), functions)
                for name in order}

    def changed_by(fact: Any) -> list[str]:
        return [name for name in order if fact in predicts[name]]

    observed = told.get("observation") or {}
    named = {*(observed.get("facts") or {}), *(observed.get("unknown") or ())}
    causes: list[dict[str, Any]] = []
    needs: dict[str, set[Any]] = {}
    waits: dict[str, list[tuple[set[Any], set[str]]]] = {}  # per skill: what an excluding condition read, and the other skills that predict it
    for name in order:
        if used[name]:
            continue
        errors = [item["generator_error"] for item in by_skill[name] if "generator_error" in item]
        tried = [item for item in by_skill[name] if "generator_error" not in item]
        if errors:
            causes.append({"cause": "generator_raised", "skill": name, "times": len(errors), "evidence": _short(errors[-1])})
        elif not tried and not whole:
            causes.append({"cause": "listing_cut", "skill": name})
        elif not tried:
            generator = ((entries.get(name) or {}).get("candidates") or [None])[0]
            read = sorted({fact for call in calls if call.get("skill") == name for fact in call.get("reads") or ()} or _named_facts(generator, functions))
            needs[name] = set(read)
            if late.get(name):
                causes.append({"cause": "waits_for_execution", "skill": name, "values": late[name], "facts": read})
            else:
                causes.append({"cause": "no_candidate", "skill": name, "facts": read,
                               "changed_by": sorted({other for fact in read for other in changed_by(fact)} - {name}, key=order.index)})
        else:
            needs[name] = set()
            waits[name] = []
            for condition in dict.fromkeys(item.get("excluded_by") for item in tried):
                parts = [part for item in tried if item.get("excluded_by") == condition for part in item.get("conditions") or () if part.get("name") == condition]
                facts = {read.get("fact"): read.get("source") for part in parts for read in part.get("reads") or ()}
                needs[name] |= set(facts)
                changers = sorted({other for fact in facts for other in changed_by(fact)} - {name}, key=order.index)
                waits[name].append(({fact for fact in facts if set(changed_by(fact)) - {name}}, set(changers)))
                causes.append({"cause": "condition_fails" if changers else "condition_no_skill_changes", "skill": name, "condition": condition, "times": len(parts),
                               "facts": facts, "changed_by": changers, "evidence": _short(parts[-1].get("evidence") if parts else "")})
                never = sorted(fact for fact in facts if fact not in named and not changed_by(fact))
                if never and changers:  # beside facts a skill predicts, one that nothing gives: its default decides
                    causes.append({"cause": "fact_never_given", "skill": name, "reader": condition, "facts": never})
    for group, facts in _deadlocks(waits):
        causes.append({"cause": "circular", "skills": sorted(group, key=order.index), "facts": sorted(facts)})
    goals = [item.get("goal") or {} for items in used.values() for item in items]
    if goals:
        reads = {read.get("fact"): read.get("source") for goal in goals for read in goal.get("reads") or ()}
        if reads and not any(changed_by(fact) for fact in reads):
            causes.append({"cause": "goal_not_predicted", "facts": reads, "evidence": _short(goals[-1].get("evidence"))})
        elif not any(set(reads) & predicts[name] for name in needs):
            causes.append({"cause": "goal_not_met", "facts": reads, "evidence": _short(goals[-1].get("evidence"))})
    bounds = told.get("bounds") or {}
    deepest = max((int(item.get("depth") or 0) for items in used.values() for item in items), default=0)
    if last.get("stopped_by") or (bounds.get("max_depth") is not None and deepest >= int(bounds["max_depth"])):
        bound = last.get("stopped_by") or "max_depth"
        causes.append({"cause": "search_bound", "bound": bound, "value": bounds.get(bound)})
    refused = [item for item in row.get("validations") or () if item.get("status") == "refused"]
    if refused and any(item.get("complete") for item in row.get("passes") or ()):
        causes = [{"cause": "first_steps_refused", "steps": [{"skill": item.get("skill"), "evidence": _short(item.get("evidence"))} for item in refused]}]
    causes.sort(key=lambda item: KINDS.index(KIND_OF[item["cause"]]))  # stable: the declaration's order within a kind
    return {
        "kind": KIND_OF[causes[0]["cause"]] if causes else "undecided",
        "search": row.get("index"),
        "after_steps": told.get("after_steps"),
        "observed": sorted(observed.get("facts") or {}),
        "unknown": sorted(observed.get("unknown") or ()),
        "observe_error": observed.get("error"),
        "candidates": {name: {"considered": sum("generator_error" not in item for item in by_skill[name]), "used": len(used[name])} for name in order},
        "causes": causes,
    }


def diagnose(rows: Sequence[Mapping[str, Any]], *, program: str | None = None, model: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    """The diagnosis of a run whose planner ended without a sequence, from its rows; None when its last search chose one."""
    found = searches(rows)
    return diagnose_search(found[-1], program=program, model=model) if found else None


# ------------------------------------------------------------------------------------------------ in words
def _list(names: Any) -> str:
    return ", ".join(f"`{name}`" for name in names)


def sentence(cause: Mapping[str, Any]) -> str:
    """One cause in words. The sentences are constant; what they name is the program's own."""
    kind, skill = cause["cause"], cause.get("skill")
    if kind == "waits_for_execution":
        told = "; ".join(f"`{item['read_in']}` reads `{item['name']}`, which is written in {_list(item['written_in'])} only, during an executed step" for item in cause["values"])
        return f"`{skill}`: its generator gave no candidate on any state the search reached. {told}. A search executes nothing: it sees the value from loading until an executed step has written it."
    if kind == "waits_for_history":
        return (f"`{skill}`: its generator gave no candidate until `history` held the steps before it. A search executes nothing: "
                "`history` holds executed steps only.")
    if kind == "no_candidate":
        read = f" It read {_list(cause['facts'])}" if cause.get("facts") else ""
        read += f"; predicted by {_list(cause['changed_by'])}." if read and cause.get("changed_by") else "." if read else ""
        return f"`{skill}`: its generator gave no candidate on any state the search reached.{read}"
    if kind == "generator_raised":
        return f"`{skill}`: its generator raised {cause['times']} time(s): {cause['evidence']}"
    if kind == "circular":
        return f"{_list(cause['skills'])}: each waits for a fact only the skills of this list predict ({_list(cause['facts'])})."
    if kind in ("condition_no_skill_changes", "condition_fails"):
        facts = ", ".join(f"`{name}` ({source})" for name, source in cause["facts"].items()) or "no fact"
        changed = "no other skill predicts what it read" if kind == "condition_no_skill_changes" else f"predicted by {_list(cause['changed_by'])}"
        return f"`{skill}`: `{cause['condition']}` excluded every candidate ({cause['times']}); it read {facts}; {changed}. Last evidence: {cause['evidence']}"
    if kind == "fact_never_given":
        return f"`{skill}`: `{cause['reader']}` read {_list(cause['facts'])}, which `observe` does not name and no skill predicts."
    if kind == "goal_not_predicted":
        return f"The goal check read {_list(cause['facts'])}; no skill predicts any of them."
    if kind == "goal_not_met":
        return f"Sequences were built and the goal check held on none of them. Last evidence: {cause['evidence']}"
    if kind == "search_bound":
        return f"The search stopped at a bound of its own: {cause['bound']} ({cause['value']})."
    if kind == "beyond_bounds":
        return f"A sequence of {cause['length']} steps exists beyond the bounds of the search ({_list(cause['skills'])})."
    if kind == "first_steps_refused":
        return "Every complete sequence starts with a step its `validate` refused: " + "; ".join(f"`{item['skill']}`: {item['evidence']}" for item in cause["steps"])
    return f"`{skill}`: the rows of the search are cut; whether it had a candidate is not on record."


HEADS = {
    "unavailable_binding": "a skill waits for a value that only an executed step gives",
    "circular": "skills wait for each other",
    "impossible_precondition": "a condition excludes a skill and no other skill changes what it read",
    "representation": "the model does not let the search reach the goal",
    "bounds": "a bound of the search was reached",
    "world": "what was observed or predicted does not meet a condition or the goal",
    "undecided": "the rows do not decide it",
}


def text(diagnosis: Mapping[str, Any]) -> str:
    """A diagnosis as the lines a report carries."""
    lines = [f"No sequence was found after {diagnosis['after_steps']} executed step(s): {HEADS[diagnosis['kind']]}."]
    return "\n".join(lines + [f"- {sentence(cause)}" for cause in diagnosis["causes"]])


def compact_search(row: Mapping[str, Any]) -> dict[str, Any]:
    """A ``search`` row for a reader: of every pass what was considered with each condition's status, the evidence of a
    condition that does not hold, the goal's status and the estimate; what was chosen and why."""
    passes = []
    for told in row.get("passes") or ():
        items = []
        for item in told.get("considered") or ():
            if "generator_error" in item:
                items.append({"skill": item.get("skill"), "depth": item.get("depth"), "generator_error": item["generator_error"]})
                continue
            binding = item.get("binding") or {}
            short: dict[str, Any] = {"id": item.get("id"), "after": item.get("after"), "skill": item.get("skill"), "roles": binding.get("roles"), "parameters": binding.get("parameters"),
                                     "conditions": {part.get("name"): part.get("status") if part.get("status") == "holds" else f"{part.get('status')}: {part.get('evidence')}"
                                                    for part in item.get("conditions") or ()}}
            if item.get("excluded_by") is not None:
                short["excluded_by"] = item["excluded_by"]
            else:
                short.update(goal=(item.get("goal") or {}).get("status"), estimate=item.get("estimate"))
            items.append(short)
        passes.append({"limit": told.get("limit"), "considered": items, "omitted": told.get("considered_omitted"), "stopped_by": told.get("stopped_by")})
    chosen = row.get("chosen")
    return {"kind": "search", "index": row.get("index"), "passes": passes, "why": row.get("why"),
            "chosen": None if chosen is None else [{"id": step.get("id"), "skill": step.get("skill")} for step in chosen.get("steps") or ()],
            **({"validations": [{key: item.get(key) for key in ("skill", "status", "evidence")} for item in row["validations"]]} if row.get("validations") else {})}
