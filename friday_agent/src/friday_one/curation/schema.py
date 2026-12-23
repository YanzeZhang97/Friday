"""The schema of a lifted skill: which facts its functions read and predict, and in what form (Friday 1.0.1).

Under ``curator.skill_form: ports`` a catalog skill is lifted as a schema (:mod:`friday_agent.skill_instance`): its
functions read the planner's facts through *ports*, and a task that takes it says which of its own facts each port is.
This module is the Host's part of the lift. It reads the code; it runs nothing.

**Which facts are ports** (:func:`reads`). The planner hands a skill's functions its facts at fixed places
(``skill_model.SIGNATURES``: ``facts``, ``before``, ``after``). Every name such a mapping is read by, in the functions
the entry names and in every function they hand the mapping to (the entry's own and the library's), is a fact the
skill reads; every name a prediction function writes is one it predicts; every fact a condition asks to be observed
or a tolerance names is one too. Of these, the facts the source task declares are the ports.

**What the code cannot tell** makes no schema: a name computed while the program runs, a mapping of facts used whole
(counted, listed, copied into something else, handed to a function this module cannot read), a prediction that is not
written out by name. The lift is then the closed lift of Friday 1.0, and the reasons are told. Under the view of an
instance such a function would read something else than it read in its source task.

**The form of a port** is the *read form* (:func:`read_form`): what the code is known to read of the fact, with the
kind of value the source task's runs observed there. A fact read by member alone asks for those members; a fact whose
value is handed on whole asks for its kind (a number, a mapping, a list) and nothing of its inside. The whole observed
form is the wrong demand: a mapping carries what its own task happened to measure, and whole forms would have
refused later uses of catalog skills that ran (seen in a replay over archived records). A form here is a check of what
cannot serve, not a way to find what would. A port whose fact no run observed has the form ``any``.

**Parameters** are the Curator's (:func:`with_parameters`): a parameter is a value the code reads by its name, as it
reads a fact, in the place of a literal; the Host checks that each declared parameter is read and is no fact of the
source. A parameter is a value (a number, a truth value, a text, a list of numbers), never code.

Nothing here names a task, a skill or a fact of any campaign: the names are those of the program it is given.
"""

from __future__ import annotations

import ast
import inspect
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from friday_agent import skill_instance as instance
from friday_agent import skill_model as skill_models

from . import units as units_module

FACT_ARGUMENTS = ("facts", "before", "after")
"""The names, in the kit's signatures, of the places at which the planner hands a function its facts."""
NEVER_OBSERVED = "the fact `{name}` of the source task, which none of its runs observed"
AS_OBSERVED = "the fact `{name}` as the source task observed it"


KIT_NOT_READY = ("curator.skill_form is `ports`, and the kit of this tree does not expand the instance of a schema "
                 "(friday_agent.skill_package.expand_declaration takes no forms): the option cannot act here")


def kit_ready() -> bool:
    """Whether the kit reads a reference with ports: its expansion of a declaration takes the forms of a task's facts."""
    from friday_agent import skill_package

    return "forms" in inspect.signature(skill_package.expand_declaration).parameters


def fact_places(role: str) -> tuple[int, ...]:
    """At which positions the planner hands the function of ``role`` its facts."""
    names = [name.strip() for name in skill_models.SIGNATURES[role].split("(", 1)[1].rstrip(")").split(",")]
    return tuple(index for index, name in enumerate(names) if name in FACT_ARGUMENTS)


def named_functions(entry: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The functions a catalog entry names, each with the role it is called in (a key of ``skill_model.SIGNATURES``)."""
    found: list[tuple[str, str]] = []
    for role in ("candidates", "validate", "execute"):
        if isinstance(entry.get(role), str):
            found.append((entry[role], role))
    for item in entry.get("conditions") or ():
        if isinstance(item, Mapping) and isinstance(item.get("check"), str):
            found.append((item["check"], "check"))
    for item in entry.get("effects") or ():
        if isinstance(item, Mapping) and isinstance(item.get("predict"), str):
            found.append((item["predict"], "predict"))
    checks = entry.get("checks")
    for role in ("completion", "deviation"):
        if isinstance(checks, Mapping) and isinstance(checks.get(role), str):
            found.append((checks[role], role))
    return found


def _text(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _nothing(node: ast.AST) -> bool:
    """A literal that holds nothing: what ``x or {}`` puts in the place of a fact that is not known."""
    return (isinstance(node, ast.Constant) and not node.value) or (isinstance(node, ast.Dict | ast.List | ast.Tuple | ast.Set) and not (getattr(node, "keys", None) or getattr(node, "elts", None)))


class _Reader:
    """One reading of a skill's functions: the names their facts are read by, and what cannot be told."""

    def __init__(self, functions: Mapping[str, ast.FunctionDef | ast.AsyncFunctionDef]) -> None:
        self.functions = functions
        self.done: set[tuple[str, tuple[int, ...]]] = set()
        self.members: dict[str, set[str] | None] = {}  # fact -> the members read of it; None: the whole value is used
        self.predicted: set[str] = set()
        self.unknown: list[str] = []

    # ---- one fact
    def _fact(self, name: str, members: set[str] | None) -> None:
        if name not in self.members:
            self.members[name] = None if members is None else set(members)
        elif self.members[name] is not None:
            self.members[name] = None if members is None else self.members[name] | members

    def _use(self, node: ast.AST, parents: Mapping[ast.AST, ast.AST], function: ast.AST, depth: int = 0) -> set[str] | None:
        """The members read of the value ``node`` stands for; None when the value is used whole."""
        parent = parents.get(node)
        if isinstance(parent, ast.BoolOp) and isinstance(parent.op, ast.Or) and parent.values[0] is node and all(_nothing(other) for other in parent.values[1:]):
            return self._use(parent, parents, function, depth)
        if isinstance(parent, ast.Subscript) and parent.value is node:
            return {parent.slice.value} if _text(parent.slice) is not None and isinstance(parent.ctx, ast.Load) else None
        if isinstance(parent, ast.Attribute) and parent.value is node and parent.attr == "get":
            call = parents.get(parent)
            if isinstance(call, ast.Call) and call.func is parent and call.args and _text(call.args[0]) is not None:
                return {call.args[0].value}
            return None
        if isinstance(parent, ast.Compare) and all(isinstance(op, ast.Is | ast.IsNot) for op in parent.ops):
            return set()  # compared with nothing by identity: whether it is known
        if isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.Not):
            return set()
        if isinstance(parent, ast.If | ast.While | ast.IfExp) and parent.test is node:
            return set()
        if isinstance(parent, ast.Assign) and parent.value is node and len(parent.targets) == 1 and isinstance(parent.targets[0], ast.Name) and depth < 3:
            return self._uses_of(parent.targets[0].id, parents, function, depth + 1)
        return None

    def _uses_of(self, name: str, parents: Mapping[ast.AST, ast.AST], function: ast.AST, depth: int) -> set[str] | None:
        bound = sum(1 for item in ast.walk(function) if isinstance(item, ast.Name) and item.id == name and isinstance(item.ctx, ast.Store))
        if bound != 1 or any(isinstance(item, ast.arg) and item.arg == name for item in ast.walk(function)):
            return None  # bound more than once: which value a use reads is not told by the text
        found: set[str] = set()
        for item in ast.walk(function):
            if isinstance(item, ast.Name) and item.id == name and isinstance(item.ctx, ast.Load):
                told = self._use(item, parents, function, depth)
                if told is None:
                    return None
                found |= told
        return found

    # ---- one function
    def read(self, name: str, places: Iterable[int]) -> None:
        key = (name, tuple(sorted(set(places))))
        if key in self.done or name not in self.functions or not key[1]:
            return
        self.done.add(key)
        function = self.functions[name]
        parameters = [item.arg for item in [*function.args.posonlyargs, *function.args.args]]
        held = {parameters[index] for index in key[1] if index < len(parameters)}
        parents = {child: parent for parent in ast.walk(function) for child in ast.iter_child_nodes(parent)}
        grew = True
        while grew:  # another name for the same mapping, or a copy of it
            grew = False
            for item in ast.walk(function):
                if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name) and item.targets[0].id not in held and self._same(item.value, held):
                    held.add(item.targets[0].id)
                    grew = True
        for item in ast.walk(function):
            if isinstance(item, ast.Name) and item.id in held and isinstance(item.ctx, ast.Load):
                self._name(item, name, held, parents, function)

    @staticmethod
    def _same(value: ast.AST, held: set[str]) -> bool:
        if isinstance(value, ast.Name):
            return value.id in held
        if isinstance(value, ast.Call) and not value.keywords:
            if isinstance(value.func, ast.Name) and value.func.id == "dict" and len(value.args) == 1:
                return isinstance(value.args[0], ast.Name) and value.args[0].id in held
            if isinstance(value.func, ast.Attribute) and value.func.attr == "copy" and not value.args:
                return isinstance(value.func.value, ast.Name) and value.func.value.id in held
        return False

    def _name(self, node: ast.Name, where: str, held: set[str], parents: Mapping[ast.AST, ast.AST], function: ast.AST) -> None:
        parent = parents.get(node)
        line = f"`{where}`, line {node.lineno} of the entry's code"
        if isinstance(parent, ast.Attribute) and parent.value is node:
            call = parents.get(parent)
            if parent.attr in units_module.FACT_READERS and isinstance(call, ast.Call) and call.func is parent and call.args:
                fact = _text(call.args[0])
                if fact is None:
                    self.unknown.append(f"{line}: a fact is read by a name computed while the program runs")
                else:  # `get` hands its value on; the others say whether it is known, where it is from, on what evidence
                    self._fact(fact, self._use(call, parents, function) if parent.attr == "get" else set())
                return
            if parent.attr == "copy" and isinstance(call, ast.Call) and isinstance(parents.get(call), ast.Assign):
                return
            self.unknown.append(f"{line}: the facts are used whole (`.{parent.attr}`)")
            return
        if isinstance(parent, ast.Subscript) and parent.value is node:
            fact = _text(parent.slice)
            if fact is None or not isinstance(parent.ctx, ast.Load):
                self.unknown.append(f"{line}: " + ("a fact is read by a name computed while the program runs" if isinstance(parent.ctx, ast.Load) else "the facts it was handed are written into"))
            else:
                self._fact(fact, self._use(parent, parents, function))
            return
        if isinstance(parent, ast.Compare) and node in parent.comparators and len(parent.ops) == 1 and isinstance(parent.ops[0], ast.In | ast.NotIn):
            fact = _text(parent.left)
            if fact is None:
                self.unknown.append(f"{line}: a fact is looked for by a name computed while the program runs")
            else:
                self._fact(fact, set())
            return
        if isinstance(parent, ast.Compare) and all(isinstance(op, ast.Is | ast.IsNot) for op in parent.ops):
            return
        if isinstance(parent, ast.Assign) and parent.value is node and len(parent.targets) == 1 and isinstance(parent.targets[0], ast.Name):
            return
        if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name):
            called = parent.func.id
            if called == "dict" and isinstance(parents.get(parent), ast.Assign) and len(parent.args) == 1:
                return
            if called in self.functions:
                target = self.functions[called]
                names = [item.arg for item in [*target.args.posonlyargs, *target.args.args]]
                places = [index for index, value in enumerate(parent.args) if value is node]
                places += [names.index(keyword.arg) for keyword in parent.keywords if keyword.value is node and keyword.arg in names]
                if places and not any(isinstance(value, ast.Starred) for value in parent.args):
                    self.read(called, places)
                    return
            self.unknown.append(f"{line}: the facts are handed to `{called}`, whose code is not the entry's nor the library's")
            return
        self.unknown.append(f"{line}: the facts are used whole")

    # ---- predictions
    def predictions(self, name: str) -> None:
        function = self.functions.get(name)
        if function is None:
            return
        returned: set[str] = set()
        for item in ast.walk(function):
            if not isinstance(item, ast.Return) or item.value is None or (isinstance(item.value, ast.Constant) and item.value.value is None):
                continue
            if isinstance(item.value, ast.Dict):
                self._keys(item.value, name)
            elif isinstance(item.value, ast.Name):
                returned.add(item.value.id)
            else:
                self.unknown.append(f"`{name}`, line {item.lineno} of the entry's code: what is predicted is not written out by name")
        for item in ast.walk(function):
            if not isinstance(item, ast.Assign):
                continue
            for target in item.targets:
                if isinstance(target, ast.Name) and target.id in returned:
                    if isinstance(item.value, ast.Dict):
                        self._keys(item.value, name)
                    else:
                        self.unknown.append(f"`{name}`, line {item.lineno} of the entry's code: what is predicted is not written out by name")
                elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and target.value.id in returned:
                    if _text(target.slice) is None:
                        self.unknown.append(f"`{name}`, line {item.lineno} of the entry's code: a fact is predicted under a name computed while the program runs")
                    else:
                        self.predicted.add(target.slice.value)

    def _keys(self, value: ast.Dict, name: str) -> None:
        for key in value.keys:
            if key is None or _text(key) is None:
                self.unknown.append(f"`{name}`, line {value.lineno} of the entry's code: a fact is predicted under a name computed while the program runs")
            else:
                self.predicted.add(key.value)


def reads(entry: Mapping[str, Any], source: str, library: str = "") -> dict[str, Any]:
    """What the functions of a catalog entry read and predict of the planner's facts, from the code alone.

    ``source``: the entry's own code; ``library``: the code of the library it rests on (a function of it that is handed
    the facts is read too). ``{"read": {fact: [members] | None}, "predicted": [fact], "named": [fact], "unknown":
    [sentence]}``: ``read`` with the members read of each fact, None where its whole value is used; ``named``: the facts
    a condition asks to be observed or a tolerance names; ``unknown``: what keeps the code from telling."""
    functions = {**units_module.program_functions(library), **units_module.program_functions(source)} if library.strip() else units_module.program_functions(source)
    reader = _Reader(functions)
    for name, role in named_functions(entry):
        reader.read(name, fact_places(role))
        if role == "predict":
            reader.predictions(name)
    named = {str(name) for item in entry.get("conditions") or () if isinstance(item, Mapping) for name in item.get("observe") or ()}
    named |= {str(name) for item in entry.get("effects") or () if isinstance(item, Mapping) and isinstance(item.get("tolerance"), Mapping) for name in item["tolerance"]}
    return {"read": {name: (None if members is None else sorted(members)) for name, members in sorted(reader.members.items())},
            "predicted": sorted(reader.predicted), "named": sorted(named), "unknown": list(dict.fromkeys(reader.unknown))}


def kind_of(form: Any) -> Any:
    """A form without what is inside it: a truth value, a number, a text; a mapping, whatever its members; a list,
    whatever its length and items."""
    if isinstance(form, Mapping):
        if "members" in form or "table" in form:
            return {"members": {}}
        if "list" in form or "items" in form:
            return {"list": None, "length": None}
    return form


def read_form(observed: Any, members: Sequence[str] | None) -> Any:
    """The form a port asks of a fact: what the code is known to read of it, and no more.

    A fact read by member alone asks for those members, each of the kind it was observed with. A fact whose value is
    used whole asks for the kind it was observed with (a number, a mapping, a list): what the code does with the inside
    the text does not tell, and a demand it does not make would refuse a task the skill serves. ``any`` for a fact no
    run observed."""
    if observed is None:
        return instance.ANY
    if members is None or not (isinstance(observed, Mapping) and isinstance(observed.get("members"), Mapping)):
        return kind_of(observed)
    return {"members": {name: kind_of(observed["members"][name]) for name in members if name in observed["members"]}}


def infer(entry: Mapping[str, Any], source: str, *, library: str = "", facts: Any = None, forms: Mapping[str, Any] | None = None,
          parameters: Mapping[str, Any] | None = None, means: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The schema of a catalog entry lifted from a task that declares ``facts`` and whose runs observed them as ``forms``.

    ``parameters``: those the Curator declared (a name the code reads that is one of them is no port). ``means``: the
    Curator's sentence for a port, where it gave one. ``{"schema": schema | None, "why_closed": [sentence], "notes":
    [sentence], "arity": ports + parameters}``: no schema when the code cannot tell what the skill reads."""
    told = reads(entry, source, library)
    parameters = {str(name): dict(value) for name, value in (parameters or {}).items() if isinstance(value, Mapping)}
    declared = {str(name): (text if isinstance(text, str) else None) for name, text in facts.items()} if isinstance(facts, Mapping) else {str(name): None for name in facts or ()}
    notes: list[str] = []
    why = list(told["unknown"])
    touched = (set(told["read"]) | set(told["predicted"]) | set(told["named"])) - set(parameters)
    beside = sorted(name for name in touched if name not in declared)
    if beside:
        notes.append(f"read or predicted, and no fact of the source task: {', '.join(beside)}. An instance sees no such name, as the source saw none")
    clash = sorted(name for name in parameters if name in declared)
    if clash:
        why.append(f"{', '.join(clash)}: a parameter has the name of a fact of the source task")
    unread = sorted(name for name in parameters if name not in told["read"])
    if unread:
        why.append(f"{', '.join(unread)}: a parameter is a value the entry's code reads by its name, as it reads a fact; no function reads this one")
    ports: dict[str, Any] = {}
    for name in sorted(touched & set(declared)):
        whole = name in told["predicted"] or name in told["named"] or told["read"].get(name, ()) is None
        observed = (forms or {}).get(name)
        if observed is None:
            notes.append(f"port `{name}`: no run of the source observed it, so any form is taken")
        sentence = (means or {}).get(name) or declared[name] or (AS_OBSERVED if observed is not None else NEVER_OBSERVED).format(name=name)
        ports[name] = {"form": read_form(observed, None if whole else told["read"].get(name)), "means": " ".join(str(sentence).split())}
    schema = {instance.PORTS: ports, instance.PARAMETERS: {name: {"default": value.get("default"), "means": " ".join(str(value.get("means") or "").split())} for name, value in sorted(parameters.items())}}
    why += instance.schema_problems(schema, entry) if not why else []
    return {"schema": None if why else schema, "why_closed": why, "notes": notes, "arity": len(ports) + len(parameters)}


def reference(name: str, schema: Mapping[str, Any], needed_by: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The reference with which the source task takes its own lifted skill: every port the fact of its own name."""
    from friday_agent import skill_package

    return {skill_package.SHARED: name, **instance.identity(schema), **({"needed_by": dict(needed_by)} if needed_by else {})}


def rewired(declaration: str, name: str, schema: Mapping[str, Any] | None) -> str:
    """A copy's declaration in which the reference to ``name`` is the identity instance of ``schema`` (or, with None, the
    closed reference of Friday 1.0); every other element as it was."""
    import json

    from friday_agent import skill_package

    model = json.loads(declaration)
    for position, item in enumerate(model.get("skills") or ()):
        if isinstance(item, dict) and item.get(skill_package.SHARED) == name:
            kept = {key: value for key, value in item.items() if key not in instance.REFERENCE_KEYS}
            model["skills"][position] = kept if schema is None else {skill_package.SHARED: name, **instance.identity(schema), **{key: value for key, value in kept.items() if key != skill_package.SHARED}}
    return json.dumps(model, indent=1, ensure_ascii=False) + "\n"  # as a lift writes a copy's declaration


def never_varied(schema: Mapping[str, Any], bindings: Iterable[Mapping[str, Any] | None]) -> list[str]:
    """The parameters of a schema that no recorded step ran with another value than the default."""
    varied: set[str] = set()
    for binding in bindings:
        for name, value in ((binding or {}).get("parameters") or {}).items():
            if name in schema.get(instance.PARAMETERS, {}) and value != schema[instance.PARAMETERS][name].get("default"):
                varied.add(name)
    return sorted(name for name in schema.get(instance.PARAMETERS, {}) if name not in varied)
