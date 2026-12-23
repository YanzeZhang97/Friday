"""What two pieces of program code share once names and constants are set aside: one implementation for every reader.

Friday 1.0 compared code by its tokens. Tokens say how much text two pieces have in common, not whether one function
could stand for both, nor what a caller would have to hand it. This module reads the syntax trees instead:

- :func:`generalise` computes the least general generalisation of two pieces (Plotkin 1970; Reynolds 1970): equal
  constructors are kept, two unequal leaves become a **hole**, and a statement or expression with no counterpart is
  **residual**. Statement lists of unequal length are aligned by the longest common run of shapes, what is left over
  between two such runs by the kind of statement alone (generous: an upper reading of what is shared).
- :func:`skeleton` is a function with its constants, names, attribute names and keyword names blanked. Two functions
  have one skeleton exactly when their generalisation leaves no residual, so the **families** of a campaign's
  functions are found by hashing, in one pass (:func:`table_of`, :func:`families`).

A hole has a kind, by what the two sides hold there:

``port``       a fact name of its task on both sides
``number``     a number on both sides
``word``       another string on both sides
``value``      another constant (a flag, none, values of two types), or a name of the program's top level that is not one of its functions
``procedure``  a function of the library or a built-in called at the same place, a function on one side only, an attribute or a keyword
``variable``   local names that are not one renaming (a name here stands for two names there)

One renaming of local names throughout is no hole. What a name of the program's top level holds is read where the
piece knows its program: two constants of equal value are no hole, two numbers are a ``number``. Two functions of the
two programs called at the same place are no hole either, since each is a piece to be compared for itself; they are
told (``own_calls``), because the callers are one function only if those are.

Everything here is a function of the code. Nothing is ranked, nothing names a task or an entry, and no answer says
that something should be tested: a generalisation nominates, a gate decides.
"""

from __future__ import annotations

import ast
import builtins
import dataclasses
import difflib
import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from . import units as units_module

SMALLEST = 30
"""Nodes a function has at least to be counted in a family: below it two functions share a skeleton by being short."""
MATCHED = 0.5
"""Two helpers of two pieces are taken for one another when their generalisation keeps this share of them at least."""
KINDS = ("port", "number", "word", "value", "procedure", "variable")
PLANNER_PARTS, EXECUTION_PARTS = ("candidates", "validate"), ("execute",)
_BUILTINS = frozenset(dir(builtins))
_POSITIONS = frozenset({"lineno", "col_offset", "end_lineno", "end_col_offset", "type_comment", "kind"})

Function = ast.FunctionDef | ast.AsyncFunctionDef


# ------------------------------------------------------------------------------------------------ one tree
def _size(node: Any) -> int:
    """The nodes of a tree (or of a list of trees); a load or a store is none, a parameter is one whatever its annotation."""
    if isinstance(node, list):
        return sum(_size(item) for item in node)
    if not isinstance(node, ast.AST) or isinstance(node, ast.expr_context):
        return 0
    known = getattr(node, "_one_size", None)
    if known is None:
        known = 1 if isinstance(node, ast.arg) else 1 + sum(_size(getattr(node, field, None)) for field in node._fields)
        node._one_size = known  # type: ignore[attr-defined]  # kept with the tree, gone with it
    return known


def _written(node: Any, *, shape: bool) -> str:
    """A tree as text. ``shape``: constants by their kind and names blanked, which is what two statements share to be
    aligned; otherwise the skeleton, where attribute names, keyword names and the kinds of constants are blank too."""
    if not isinstance(node, ast.AST):
        return repr(node) if shape or not isinstance(node, str) else ""
    if isinstance(node, ast.expr_context):
        return ""
    slot = "_one_shape" if shape else "_one_skeleton"
    known = getattr(node, slot, None)
    if known is not None:
        return known
    if isinstance(node, ast.Constant):
        held = node.value
        known = "c" if not shape else "S" if isinstance(held, str) else "0" if _number(held) else repr(held)
    elif isinstance(node, ast.Name | ast.arg):
        known = "n"
    else:
        parts = []
        for field in node._fields:
            value = getattr(node, field, None)
            if isinstance(value, list):
                parts.append("[" + ",".join(_written(item, shape=shape) for item in value) + "]")
            elif isinstance(value, ast.AST):
                parts.append(_written(value, shape=shape))
            elif shape and value is not None and field not in ("type_comment", "kind", "name"):
                parts.append(str(value))
        known = type(node).__name__ + "(" + ",".join(parts) + ")"
    setattr(node, slot, known)
    return known


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _bare(function: Function) -> ast.FunctionDef:
    """The function without its documentation, decorators and annotation of what it returns."""
    known = getattr(function, "_one_bare", None)
    if known is None:
        body = function.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            body = body[1:] or [ast.Pass()]
        known = ast.FunctionDef(name=function.name, args=function.args, body=body, decorator_list=[], returns=None, type_comment=None)
        function._one_bare = known  # type: ignore[union-attr]
    return known


def _bound(function: Function) -> frozenset[str]:
    """The names a function binds itself: its parameters, what it assigns, loops over, catches, imports or defines."""
    known = getattr(function, "_one_bound", None)
    if known is None:
        found: set[str] = set()
        outer: set[str] = set()
        for node in ast.walk(function):
            if isinstance(node, ast.arg):
                found.add(node.arg)
            elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                found.add(node.id)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                found.add(node.name)
            elif isinstance(node, ast.alias):
                found.add((node.asname or node.name).split(".")[0])
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and node is not function:
                found.add(node.name)
            elif isinstance(node, ast.Global):
                outer |= set(node.names)
        known = frozenset(found - outer)
        function._one_bound = known  # type: ignore[union-attr]
    return known


def _types(function: Function) -> Counter[str]:
    """How many nodes of each type a function has."""
    known = getattr(function, "_one_types", None)
    if known is None:
        known = Counter()
        waiting: list[ast.AST] = [_bare(function)]
        while waiting:
            node = waiting.pop()
            known[type(node).__name__] += 1
            if not isinstance(node, ast.arg):  # its annotation is documentation
                waiting += [item for item in ast.iter_child_nodes(node) if not isinstance(item, ast.expr_context)]
        function._one_types = known  # type: ignore[union-attr]
    return known


def most_kept(a: Function, b: Function) -> float:
    """The share of the two that a generalisation can keep at most: each common node is one of a type on both sides."""
    one, other = _types(a), _types(b)
    return 2 * sum(min(count, other[kind]) for kind, count in one.items()) / (one.total() + other.total())


def most_kept_of(a: Piece, b: Piece) -> float:
    """:func:`most_kept` of two groups of functions: what a comparison need not be made for."""
    one, other = (sum((_types(piece.program.functions[name]) for name in piece.functions()), Counter()) for piece in (a, b))
    total = one.total() + other.total()
    return 2 * sum(min(count, other[kind]) for kind, count in one.items()) / total if total else 0.0


def leaves(function: Function) -> list[tuple[str, int]]:
    """The statements of a function that hold no other statement, each with its shape and its nodes."""
    return [(_written(node, shape=True), _size(node)) for node in ast.walk(_bare(function))
            if isinstance(node, ast.stmt) and not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            and not any(isinstance(held, list) and held and isinstance(held[0], ast.stmt) for held in (getattr(node, field, None) for field in ("body", "orelse", "finalbody")))]


def skeleton_of(function: Function) -> str:
    return _written(_bare(function), shape=False)


def skeleton(source: str) -> str:
    """The skeleton of a source: that of its function, or those of its functions in the order of the source, a line each
    (empty: it defines none)."""
    return "\n".join(skeleton_of(node) for node in units_module.program_functions(source).values())


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]


# ------------------------------------------------------------------------------------------------ two trees
class Shared:
    """The least general generalisation of two functions: what is common, and every place where the two differ."""

    __slots__ = ("attributes", "binders", "called", "common", "constants", "names", "only_a", "only_b")

    def __init__(self) -> None:
        self.common = 0
        self.only_a: list[ast.AST] = []
        self.only_b: list[ast.AST] = []
        self.constants: Counter[tuple[str, str, str]] = Counter()  # (kind, a, b), the values as written
        self.names: Counter[tuple[str, str]] = Counter()  # every pair of names read or assigned at one place, equal ones too: a renaming is judged on all
        self.binders: Counter[tuple[str, str]] = Counter()  # and of parameters, caught errors and functions defined inside
        self.called: set[tuple[str, str]] = set()  # the pairs of names that are called
        self.attributes: Counter[tuple[str, str, str]] = Counter()  # (field, a, b): attributes, keywords, names listed

    @property
    def residual(self) -> int:
        return _size(self.only_a) + _size(self.only_b)

    def _miss(self, a: Any, b: Any) -> None:
        for side, kept in ((a, self.only_a), (b, self.only_b)):
            kept.extend(item for item in (side if isinstance(side, list) else [side]) if isinstance(item, ast.AST))
        for item in [*(a if isinstance(a, list) else ()), *(b if isinstance(b, list) else ())]:
            if isinstance(item, str):  # a name in a list of names (`global`) that the other side does not have
                self.attributes[("item", item, "")] += 1

    def node(self, a: ast.AST, b: ast.AST, *, head: bool = False) -> None:
        if type(a) is not type(b):
            self._miss(a, b)
            return
        if isinstance(a, ast.expr_context):
            return
        self.common += 1
        if isinstance(a, ast.Constant):
            if type(a.value) is not type(b.value) or a.value != b.value:  # type: ignore[attr-defined]
                self.constants[(_kind_of(a.value, b.value), repr(a.value), repr(b.value))] += 1  # type: ignore[attr-defined]
            return
        if isinstance(a, ast.Name):
            self.names[(a.id, b.id)] += 1  # type: ignore[attr-defined]
            return
        if isinstance(a, ast.arg):
            self.binders[(a.arg, b.arg)] += 1  # type: ignore[attr-defined]
            return
        if isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and isinstance(b.func, ast.Name):  # type: ignore[attr-defined]
            self.called.add((a.func.id, b.func.id))  # type: ignore[attr-defined]
        for field in a._fields:
            one, other = getattr(a, field, None), getattr(b, field, None)
            if isinstance(one, list) or isinstance(other, list):
                self._list(one or [], other or [])
            elif isinstance(one, ast.AST) and isinstance(other, ast.AST):
                self.node(one, other)
            elif isinstance(one, ast.AST) or isinstance(other, ast.AST):
                self._miss(one, other)
            elif field in _POSITIONS or head and field == "name":
                continue
            elif isinstance(one, str) and isinstance(other, str) and field == "name" and not isinstance(a, ast.alias):
                self.binders[(one, other)] += 1  # a caught error, a function defined inside
            elif one != other:
                self.attributes[(field, str(one), str(other))] += 1

    def _pairs(self, a: Sequence[Any], b: Sequence[Any]) -> None:
        for one, other in zip(a, b, strict=True):
            if isinstance(one, ast.AST) and isinstance(other, ast.AST):
                self.node(one, other)
            elif one != other:
                self.attributes[("item", str(one), str(other))] += 1

    def _list(self, a: list[Any], b: list[Any]) -> None:
        if len(a) == len(b) and all(type(one) is type(other) for one, other in zip(a, b, strict=True)):
            self._pairs(a, b)
            return
        shapes = [_written(item, shape=True) for item in a], [_written(item, shape=True) for item in b]
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, *shapes, autojunk=False).get_opcodes():
            if tag == "equal" or tag == "replace" and i2 - i1 == j2 - j1:
                self._pairs(a[i1:i2], b[j1:j2])
            elif tag == "replace":
                kinds = [type(item).__name__ for item in a[i1:i2]], [type(item).__name__ for item in b[j1:j2]]
                for part, k1, k2, m1, m2 in difflib.SequenceMatcher(None, *kinds, autojunk=False).get_opcodes():
                    if part == "equal":
                        self._pairs(a[i1 + k1:i1 + k2], b[j1 + m1:j1 + m2])
                    else:
                        self._miss(a[i1 + k1:i1 + k2], b[j1 + m1:j1 + m2])
            else:
                self._miss(a[i1:i2], b[j1:j2])


def _kind_of(a: Any, b: Any) -> str:
    return "number" if _number(a) and _number(b) else "word" if isinstance(a, str) and isinstance(b, str) else "value"


def shared(a: Function, b: Function) -> Shared:
    told = Shared()
    told.node(_bare(a), _bare(b), head=True)
    return told


# ------------------------------------------------------------------------------------------------ pieces of a program
class Program:
    """A program as the comparison reads it: its functions, what its other top-level names hold, the facts and skills its
    declaration names. ``library``: the functions of the library it runs with. ``facts``: fact names, where the text
    comes without its declaration. The kit's functions, which a kept program carries, are the same in every program: they
    are functions it calls, never its own."""

    def __init__(self, text: str, declaration: Any = None, *, library: Iterable[str] = (), facts: Iterable[str] | None = None) -> None:
        tree = ast.parse(text)
        functions: dict[str, Any] = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)}
        self.functions = {name: node for name, node in functions.items() if not name.startswith(units_module.KIT_PREFIX)}
        declared, skills, _roles = units_module._declared(declaration)
        self.facts = frozenset(declared or ()) if facts is None else frozenset(facts)
        self.skills = {str(skill["name"]): skill for skill in skills}
        self.library = (frozenset(library) | set(functions)) - set(self.functions)
        self.values: dict[str, ast.expr | None] = {}
        for node in tree.body:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign | ast.AugAssign) else []
            for target in targets:
                for item in ast.walk(target):
                    if isinstance(item, ast.Name):  # assigned once, by itself: what it holds is known
                        known = isinstance(target, ast.Name) and not isinstance(node, ast.AugAssign) and item.id not in self.values
                        self.values[item.id] = node.value if known else None

    def function(self, name: str) -> Piece:
        return Piece(self, (name,))

    def skill(self, name: str) -> Piece:
        return self.catalog(self.skills[name])

    def catalog(self, element: Mapping[str, Any]) -> Piece:
        """A skill by its element of a declaration or of a catalog: its functions by part and the helpers they reach."""
        return Piece(self, (), element)

    def whole(self) -> Piece:
        return Piece(self, tuple(self.functions))


@dataclasses.dataclass(frozen=True, eq=False)
class Piece:
    """What is compared: functions of a program, or a skill (``element``)."""

    program: Program
    names: tuple[str, ...]
    element: Mapping[str, Any] | None = None

    def functions(self) -> tuple[str, ...]:
        """Its functions, each once: the named ones, or a skill's by part and then the helpers they reach."""
        if self.element is None:
            return self.names
        told = self.parts()
        return tuple(dict.fromkeys([*told["roles"].values(), *told["conditions"], *told["effects"], *told["monitors"], *told["planner_helpers"], *told["execution_helpers"]]))

    def parts(self) -> dict[str, Any]:
        """A skill's functions: those its element names, by part, and the helpers they reach, of its planner side (what is
        read before it runs) and of its execution side."""
        element, functions = self.element or {}, self.program.functions
        checks = element.get("checks") if isinstance(element.get("checks"), Mapping) else {}
        progress = checks.get("progress")

        def named(*names: Any) -> list[str]:
            return list(dict.fromkeys(name for name in names if isinstance(name, str) and name in functions))

        roles = {role: element[role] for role in (*PLANNER_PARTS, *EXECUTION_PARTS) if named(element.get(role))}
        conditions = named(*(item.get("check") for item in element.get("conditions") or () if isinstance(item, Mapping)))
        effects = named(*(item.get("predict") for item in element.get("effects") or () if isinstance(item, Mapping)))
        monitors = named(checks.get("completion"), checks.get("deviation"), progress.get("by") if isinstance(progress, Mapping) else None)
        declared = {*roles.values(), *conditions, *effects, *monitors}
        planner = units_module._closure([*(roles[role] for role in PLANNER_PARTS if role in roles), *conditions, *effects], functions)
        execution = units_module._closure([*(roles[role] for role in EXECUTION_PARTS if role in roles), *monitors], functions)
        helpers = [name for name in planner if name not in declared]
        return {"roles": roles, "conditions": conditions, "effects": effects, "monitors": monitors, "planner_helpers": helpers,
                "execution_helpers": [name for name in execution if name not in declared and name not in helpers]}


@dataclasses.dataclass
class Generalisation:
    """Two pieces generalised: ``nodes`` of each, what is ``common``, the pairs of functions taken for one another, and
    the functions of one side that none of the other was taken for."""

    a: Program
    b: Program
    nodes: tuple[int, int] = (0, 0)
    pairs: list[tuple[str, str, Shared]] = dataclasses.field(default_factory=list)
    alone_a: list[str] = dataclasses.field(default_factory=list)
    alone_b: list[str] = dataclasses.field(default_factory=list)

    @property
    def common(self) -> int:
        return sum(told.common for _a, _b, told in self.pairs)

    @property
    def residual(self) -> int:
        return sum(told.residual for _a, _b, told in self.pairs) + sum(nodes_of(self.a, name) for name in self.alone_a) + sum(nodes_of(self.b, name) for name in self.alone_b)

    @property
    def kept(self) -> float | None:
        return 2 * self.common / sum(self.nodes) if sum(self.nodes) else None

    @property
    def residual_share(self) -> float | None:
        return self.residual / sum(self.nodes) if sum(self.nodes) else None

    def holes(self) -> tuple[list[dict[str, str]], list[tuple[str, str]]]:
        """The holes, one for each distinct pair of values (local names: within the two functions they are local to), and
        the functions of the two programs called at the same place (not those taken for one another here: they are compared)."""
        taken = {(one, other) for one, other, _told in self.pairs}
        found: dict[tuple[str, ...], dict[str, str]] = {}
        calls: dict[tuple[str, str], None] = {}

        def hole(kind: str, one: str, other: str, *place: str) -> None:
            found.setdefault((kind, one, other, *place), {"kind": kind, "a": one, "b": other})

        for name_a, name_b, told in self.pairs:
            for kind, one, other in told.constants:
                fact = kind == "word" and ast.literal_eval(one) in self.a.facts and ast.literal_eval(other) in self.b.facts
                hole("port" if fact else kind, one, other)
            for field, one, other in told.attributes:
                hole("procedure", *((f".{one}", f".{other}") if field == "attr" else (f"{one}=", f"{other}=") if field == "arg" else (one, other)))
            local_a, local_b = _bound(self.a.functions[name_a]), _bound(self.b.functions[name_b])
            forward: dict[str, set[str]] = {}
            backward: dict[str, set[str]] = {}
            for one, other in [*told.names, *told.binders]:
                if one in local_a and other in local_b:
                    forward.setdefault(one, set()).add(other)
                    backward.setdefault(other, set()).add(one)
            for one, other in dict.fromkeys([*told.names, *told.binders]):
                if one in local_a and other in local_b:
                    if len(forward[one]) > 1 or len(backward[other]) > 1:
                        if one != other:
                            hole("variable", one, other, name_a, name_b)
                    continue
                own = one in self.a.functions and one not in local_a, other in self.b.functions and other not in local_b
                if all(own):
                    if (one, other) not in taken:
                        calls.setdefault((one, other))
                elif any(own) or (one, other) in told.called or one in self.a.library or other in self.b.library:
                    if one != other or any(own):
                        hole("procedure", one, other)
                else:
                    kind = self._top_level(one, other, local_a, local_b)
                    if kind is not None:
                        hole(kind[0], kind[1], kind[2])
        return list(found.values()), list(calls)

    def _top_level(self, one: str, other: str, local_a: frozenset[str], local_b: frozenset[str]) -> tuple[str, str, str] | None:
        """Two names of which one at least is not local: compared by what they hold where the programs say it."""
        held_a, held_b = (None if one in local_a else self.a.values.get(one)), (None if other in local_b else self.b.values.get(other))
        if held_a is not None and held_b is not None:
            if ast.dump(held_a) == ast.dump(held_b):
                return None
            if isinstance(held_a, ast.Constant) and isinstance(held_b, ast.Constant):
                kind = _kind_of(held_a.value, held_b.value)
                fact = kind == "word" and held_a.value in self.a.facts and held_b.value in self.b.facts
                return "port" if fact else kind, repr(held_a.value), repr(held_b.value)
            return "value", f"{one} = {_line(held_a)}", f"{other} = {_line(held_b)}"
        if one == other and one not in local_a and other not in local_b:
            return None  # one name on both sides that neither program assigns: a module, a built-in
        return "procedure" if {one, other} <= _BUILTINS else "value", one, other

    def side(self, which: str) -> list[str]:
        """The statements and expressions only one side has, as text; a function none was taken for by its head."""
        program, alone = (self.a, self.alone_a) if which == "a" else (self.b, self.alone_b)
        told = [_line(node) for _a, _b, pair in self.pairs for node in (pair.only_a if which == "a" else pair.only_b)]
        return [*told, *(f"def {name}({ast.unparse(program.functions[name].args)}): ... ({nodes_of(program, name)} nodes)" for name in alone)]


def nodes_of(program: Program, name: str) -> int:
    """The nodes of a function without its documentation."""
    return _size(_bare(program.functions[name]))


LINE = 200


def _line(node: ast.AST) -> str:
    """A statement or an expression on one line, cut at :data:`LINE` signs."""
    try:
        text = " ".join(ast.unparse(node).split())
    except Exception:  # noqa: BLE001 - a piece of a tree that is no statement of its own
        text = type(node).__name__
    return text if len(text) <= LINE else text[:LINE] + " ..."


def _matched(a: Program, names_a: Sequence[str], b: Program, names_b: Sequence[str], floor: float) -> tuple[list[tuple[str, str, Shared]], list[str], list[str]]:
    """The functions of two groups taken for one another, the best kept pair first, each at most once."""
    scored = []
    for one in names_a:
        for other in names_b:
            if most_kept(a.functions[one], b.functions[other]) < floor:
                continue
            total = nodes_of(a, one) + nodes_of(b, other)
            told = shared(a.functions[one], b.functions[other])
            if 2 * told.common / total >= floor:
                scored.append((-2 * told.common / total, one, other, told))
    scored.sort(key=lambda item: item[:3])
    left_a, left_b = dict.fromkeys(names_a), dict.fromkeys(names_b)
    kept = []
    for _score, one, other, told in scored:
        if one in left_a and other in left_b:
            del left_a[one], left_b[other]
            kept.append((one, other, told))
    return kept, list(left_a), list(left_b)


def functions_generalised(a: Piece, b: Piece) -> Generalisation:
    """Two groups of functions. Two single functions are taken for one another whatever they share."""
    floor = MATCHED if len(a.names) > 1 and len(b.names) > 1 else 0.0
    pairs, alone_a, alone_b = _matched(a.program, a.names, b.program, b.names, floor)
    return Generalisation(a.program, b.program, (sum(nodes_of(a.program, name) for name in a.names), sum(nodes_of(b.program, name) for name in b.names)), pairs, alone_a, alone_b)


def skills_generalised(a: Piece, b: Piece) -> dict[str, Generalisation]:
    """Two skills: their planner sides, their execution sides and the whole. The functions of one part are taken for one
    another; conditions, effects, monitors and helpers by best match within their kind."""
    one, other = a.parts(), b.parts()
    told = {side: Generalisation(a.program, b.program) for side in ("planner", "execution")}
    for side, roles, groups in (("planner", PLANNER_PARTS, ("conditions", "effects", "planner_helpers")), ("execution", EXECUTION_PARTS, ("monitors", "execution_helpers"))):
        found = told[side]
        for role in roles:
            name_a, name_b = one["roles"].get(role), other["roles"].get(role)
            if name_a and name_b:
                found.pairs.append((name_a, name_b, shared(a.program.functions[name_a], b.program.functions[name_b])))
            found.alone_a += [name_a] if name_a and not name_b else []
            found.alone_b += [name_b] if name_b and not name_a else []
        for group in groups:
            pairs, alone_a, alone_b = _matched(a.program, one[group], b.program, other[group], MATCHED)
            found.pairs += pairs
            found.alone_a += alone_a
            found.alone_b += alone_b
        found.nodes = tuple(sum(nodes_of(piece.program, name) for name in [*(parts["roles"][role] for role in roles if role in parts["roles"]),  # type: ignore[assignment]
                                                                       *(name for group in groups for name in parts[group])]) for piece, parts in ((a, one), (b, other)))
    planner, execution = told["planner"], told["execution"]
    told["whole"] = Generalisation(a.program, b.program, (planner.nodes[0] + execution.nodes[0], planner.nodes[1] + execution.nodes[1]), [*planner.pairs, *execution.pairs],
                                   [*planner.alone_a, *execution.alone_a], [*planner.alone_b, *execution.alone_b])
    return told


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 3)


def generalise(a: str | Piece, b: str | Piece) -> dict[str, Any]:
    """What one piece of code standing for both would keep, and what a caller would have to supply for it to be either.

    ``a``, ``b``: a source, or a piece of a program (which knows its facts, its library and what its names hold).
    ``kept``: the share of the two sides the generalisation keeps; ``residual_share``: the share with no counterpart;
    ``holes``: one for each distinct pair of values, with its kind (:data:`KINDS`) and both values as written;
    ``own_calls``: functions of the two programs called at the same place; ``only_a``, ``only_b``: what one side has
    alone. ``one_function``: no residual, no hole that is a procedure or a variable and no function of its own called:
    one function with the holes as arguments is both by construction. For two skills, ``planner`` and ``execution`` give
    the share kept and the residual share of each side."""
    pieces = [Program(item).whole() if isinstance(item, str) else item for item in (a, b)]
    parts: dict[str, Generalisation] | None = None
    if all(piece.element is not None for piece in pieces):
        parts = skills_generalised(*pieces)
        found = parts["whole"]
    else:  # a skill against functions: its functions, whatever part they are of
        found = functions_generalised(*(piece if piece.element is None else Piece(piece.program, piece.functions()) for piece in pieces))
    holes, calls = found.holes()
    return {
        "kept": _round(found.kept), "residual_share": _round(found.residual_share), "nodes": list(found.nodes), "holes": holes,
        "own_calls": [list(pair) for pair in calls], "only_a": found.side("a"), "only_b": found.side("b"),
        "one_function": bool(found.pairs) and found.residual == 0 and not calls and not any(hole["kind"] in ("procedure", "variable") for hole in holes),
        **({} if parts is None else {side: {"kept": _round(parts[side].kept), "residual_share": _round(parts[side].residual_share)} for side in ("planner", "execution")}),
    }


# ------------------------------------------------------------------------------------------------ the families of a campaign
TABLE_FILE = "families.json"
"""``<store>/curation/families.json``, written by the Host: ``{task: {"program", "units": [{"ref", "name", "nodes", "skeleton", ...}]}}``."""


def table_of(task: str, program: Program) -> list[dict[str, Any]]:
    """The functions of a task's program that count for a family, in the order of the source, each with its skeleton's digest."""
    told = []
    for name in program.functions:
        nodes = nodes_of(program, name)
        if nodes >= SMALLEST:
            told.append({"ref": f"{task}:{name}", "name": name, "nodes": nodes, "skeleton": digest(skeleton_of(program.functions[name]))})
    return told


def differences(first: Program, name: str, other: Program, other_name: str) -> dict[str, Any]:
    """What a caller would supply for one function to be both of two functions of one skeleton: holes by kind, and how many
    functions of their own they call at the same place."""
    holes, calls = functions_generalised(first.function(name), other.function(other_name)).holes()
    return {"holes": dict(sorted(Counter(hole["kind"] for hole in holes).items())), "own_calls": len(calls)}


def families(table: Mapping[str, Mapping[str, Any]], tasks: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """The skeletons that functions of two tasks at least have, in the order in which their first function was written.

    ``members``: one function a task (the first by name), in the order of the tasks; ``also``: further functions of those
    tasks with the same skeleton; ``support``: the tasks. ``holes``: of each kind, the most that any member has
    against the first (rows that say so: ``against``); ``arity``: the most holes of one member; ``own_calls`` likewise.
    ``saves``: nodes one function would save, the calls and their arguments counted: ``(n - 1) nodes - n (1 + arity)``."""
    order = list(table) if tasks is None else [task for task in tasks if task in table]
    groups: dict[str, list[tuple[str, Mapping[str, Any]]]] = {}
    for task in order:
        for row in sorted(table[task]["units"], key=lambda item: item["name"]):
            groups.setdefault(row["skeleton"], []).append((task, row))
    found = []
    for key, rows in groups.items():
        members: dict[str, Mapping[str, Any]] = {}
        for task, row in rows:
            members.setdefault(task, row)
        if len(members) < 2:
            continue
        chosen = list(members.values())
        against = [row["against"] for row in chosen[1:] if row.get("against")]
        holes: dict[str, int] = {}
        for told in against:
            for kind, count in told["holes"].items():
                holes[kind] = max(holes.get(kind, 0), count)
        arity = max((sum(told["holes"].values()) for told in against), default=0)
        nodes = int(chosen[0]["nodes"])
        found.append({"skeleton": key, "members": [row["ref"] for row in chosen], "also": [row["ref"] for _task, row in rows if row not in chosen],
                      "tasks": list(members), "support": len(members), "nodes": nodes, "holes": dict(sorted(holes.items())), "arity": arity,
                      "own_calls": max((told["own_calls"] for told in against), default=0), "saves": (len(members) - 1) * nodes - len(members) * (1 + arity)})
    return found


def renew(table: Mapping[str, Mapping[str, Any]], tasks: Sequence[str], programs: Any, bundles: Mapping[str, str | None] | None = None) -> dict[str, Any]:
    """The table with the functions of ``tasks`` (in the campaign's order), a task's rows computed anew only when its
    program is another one. ``programs(task)``: the task's :class:`Program`. A row whose skeleton an earlier task has too
    says how it differs from the first of them (``against``)."""
    loaded: dict[str, Program] = {}

    def program(task: str) -> Program:
        if task not in loaded:
            loaded[task] = programs(task)
        return loaded[task]

    new: dict[str, Any] = {}
    first: dict[str, tuple[str, str]] = {}
    for task in tasks:
        bundle = (bundles or {}).get(task)
        known = table.get(task)
        rows = [dict(row) for row in known["units"]] if known is not None and bundle is not None and known.get("program") == bundle else table_of(task, program(task))
        for row in sorted(rows, key=lambda item: item["name"]):
            head = first.setdefault(row["skeleton"], (task, row["name"]))
            if head[0] == task:
                row.pop("against", None)
            elif (row.get("against") or {}).get("first") != f"{head[0]}:{head[1]}":
                row["against"] = {"first": f"{head[0]}:{head[1]}", **differences(program(head[0]), head[1], program(task), row["name"])}
        new[task] = {"program": bundle, "units": rows}
    return new


def read_table(store: Any) -> dict[str, Any]:
    from pathlib import Path

    path = Path(store.dir) / "curation" / TABLE_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def family_of(store: Any, ref: str) -> dict[str, Any]:
    """The family of a unit (``<task>:<name>``) among the programs the Host has read into the table: its members one a
    task, further units of those tasks with the same code, the tasks, the support and what differs. A unit whose code no
    other task has is a family of itself, with support 1; ``counted`` false: a skill, or a function too short to count."""
    table = read_table(store)
    task = str(ref).rsplit(":", 1)[0]
    row = next((row for row in (table.get(task) or {}).get("units") or () if row["ref"] == ref), None)
    if row is not None:
        held = next((item for item in families(table, [name for name in store.tasks() if name in table]) if item["skeleton"] == row["skeleton"]), None)
        if held is not None:
            return {**held, "counted": True}
    return {"skeleton": None if row is None else row["skeleton"], "members": [ref], "also": [], "tasks": [task], "support": 1, "nodes": None if row is None else row["nodes"],
            "holes": {}, "arity": 0, "own_calls": 0, "saves": 0, "counted": row is not None}
