"""Lifting a unit of a frozen program into the library, the copies a gate runs, and linking a program to a library.

The merged design, section 8 ("the Host lifts mechanically, the Curator edits in-session"), C2 sections 4.2 and 9.3,
C1 section 6.5 (``apply``). Nothing here runs a program: sources are read and written.

**The library namespace.** A library is one package of the existing format (:mod:`friday_agent.skill_package`): one
source file, :data:`LIBRARY_FILE`, a catalog ``skill_model.json``, ``README.md`` and the manifest. The source of a
library and the program of a task run as one source, so a name the library binds is a name of that program too. Every
name the library binds therefore begins with :data:`PREFIX`, which no task's own code uses for a name of its own: a
program then cannot replace a function of the library by defining one of the same name, and an entry lifted from one
task cannot meet a helper of the same name lifted from another. A catalog skill is named the same way, which also
keeps :func:`friday_agent.skill_package.expand_declaration` from refusing a later program that has a skill of its own
under the source's name.

**Lifting** (:func:`lift`, :meth:`Workshop.lift`). The unit is a function or a skill of the frozen program. Its
task-local closure is every statement at the top level of the program that the unit reaches: the functions it names
(read with the rule of :func:`friday_agent.skill_package._reads_of_the_module`, so a local variable is not a use),
every statement that binds a name they read, every other binder of a name so bound, and every statement that binds
nothing, reads such a name and calls no function of the program (it changes state the closure keeps). Each name the
closure binds is given a fresh library name; an import is copied and not moved. The draft is the closure as it
stands in the program, comments and all, with the names changed where they refer to what was moved (scopes are read:
a parameter or a local of the same name is not changed). The copy of the source program is the program with the
lines of the moved statements taken out and every remaining reference to a moved name changed to its library name,
and nothing else; for a skill, its element of the declaration is replaced by the reference ``{"shared": <name>,
"needed_by": ...}`` in the same place, so that the declaration the planner reads is the original one with function
names changed. :func:`difference` checks this of every copy it makes: the copy with every library name changed back
is the original without the moved statements, syntax tree for syntax tree, and its expanded declaration is the
original's.

**Where a mechanical copy can fail** (each is told as a finding, never silently):

- two statements at the top level share a line: lines are moved whole, so the lift is refused;
- a statement that stays reads a moved name at load time before a moved statement that does something other than bind
  a literal: the library is loaded before the program, so the copy may run its load-time code in another order;
- the closure calls a tool while it is loaded, or reads a name nothing gives a library (the static checks of G1);
- a name of the closure is bound only inside a compound statement at the top level (an ``if`` around a ``def``): it
  is not seen as a binder and is left in the program, where the check of undefined names finds it;
- the copy differs from the original in more than the moved code (:func:`difference`); this would be a fault of
  this module and is told as one.

**The operator kit.** A frozen ``program.py`` begins with the kit's marked part (:func:`friday_one.submissions.with_kit`).
A lift and an adaptation work on the Actor's part only (:func:`split_kit`): a kit function is never a unit and never
library content, a draft may call the kit's names (given like the tools'), and the copy is the kit's part as it was
followed by the changed Actor's part (:func:`join_kit`).

**Adapting** (:func:`adapt`): a patch the Curator writes for a program at function level (C1 section 6.5): names
removed from the program, definitions added, and operations on its declaration (``register``, ``drop``, ``set``).
Every finding is returned at once: overlapping patches, removed names that are not there or are still bound, added
names that the library or the kit defines, names nothing gives, a copy that does not reach the entry, and what the
executor's check and the declaration's check say of the copy linked with the drafts.

**Disabling** (:func:`disable`): the sensitivity check of G3. A function returns its first declared not-ok value (the
draft's own; under ``curator.disabled_value: documented`` else the one its entry documents), or refuses
(``raise ValueError``) when there is none; a skill's ``execute`` is pointed at a new function that returns
``failed``, so that another skill of the program sharing the same function is not disabled with it.

**Linking** (:meth:`Workshop.link`): a bundle directory written from a program (a frozen one or a copy) and a library
package, in a scratch place, without changing either: ``program.py``, the declaration, the other files of the frozen
bundle as they are, and ``package/``, the library with the drafts added (a draft replaces the functions of the same
name, for a new version of an entry). That directory is what a run is made of.

**Versions** (:meth:`Workshop.version`): the existing identity of code (:func:`friday_agent.library.entry_identity`:
``function_sha256`` of a function, ``implementation_sha256`` of a catalog skill, which covers its whole catalog entry)
of the entry in a package that holds it, under :data:`IDENTITY`, the rule of literals ``named`` with
``bound_names``. With one source file the default rule (``all``) would make every constant of the library part of
every entry's identity, so that each release gave every entry a new version. Under ``named`` a statement of the file
that is not a function and not a value written out still counts for every entry: the library is written with one
import line, :data:`HEADER`, always, and G1 refuses any other such statement in a draft. The ledger reads a run's
rows under the same rule (:func:`identity`), or a row would not find its version. A release writes a catalog entry
as the draft has it, to the byte: a changed text is a changed version. The one exception is what no draft holds:
the records each condition and effect cites (:data:`EVIDENCE`). A lifted skill carries none of the source program's;
a release writes the records the Host credits to the version (:func:`with_evidence`), and every identity is read with
those lists empty (:func:`evidence_free`), so that what a planner is told of a version does not make another one.
"""

from __future__ import annotations

import ast
import contextlib
import copy as copying
import dataclasses
import functools
import hashlib
import inspect
import json
import os
import re
import shutil
import tempfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library as library_code
from friday_agent import skill_package
from friday_agent import skill_model as skill_models
from friday_agent.common_package import COLD_FILE, COLD_NAME
from friday_agent.isolation.loading import check_tree, executor_names, undefined_names

from friday_one import forms
from friday_one.curation.store import returns_findings

PREFIX = "lib_"
HEADER = "import math\n"  # the one import a program may make (upstream's validator); written at the top of every library
IDENTITY = ("named", True)  # the rule of literals and bound_names of every identity (see the module's text)
LIBRARY_FILE = COLD_FILE  # "library.py": the source file of a library, and the first part of one too large for a file
PART_BYTES = 900_000  # what a part holds at most: the framework reads no source file over 1 MiB (``skill_package.MAX_SOURCE_BYTES``)
_PART = re.compile(r"library(_\d+)?\.py")
MODEL_FILE = skill_package.MODEL_ENTRIES_FILE
PROGRAM_FILE = "program.py"
DECLARATION_FILE = skill_models.MODEL_FILE
PACKAGE_DIR = "package"
KIT_PREFIX = "kit_"
KIT_PREFIXES = ("kit_", "KIT_")  # friday_one.submissions.KIT_PREFIXES: the names of the operator kit
COPY_MECHANICAL = "copy_mechanical"
COPY_CURATOR = "copy_curator"
DEFINED_ANEW = "`{name}` is a unit the entry stands in for; the patch defines it anew"  # a note of an adapted copy; read again by ``source_copy``
KINDS = ("function", "skill")
DISABLED = "disabled by the host for a sensitivity run"
DISABLED_SUFFIX = "_disabled"
_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}")
_TOP_FUNCTIONS = ("observe", "finish", "conclude")
_SKILL_FUNCTIONS = ("candidates", "execute", "validate")
_CHECK_FUNCTIONS = ("completion", "deviation")
_SKILL_TEXTS = ("does",)
_CLAIM_TEXTS = ("claim", "scope", "support", "counterexamples")
EVIDENCE = ("support", "counterexamples")  # the records a claim cites: the Host's, never carried from a source program, no part of an identity
README = (
    "# The skill library\n\n"
    "Generated by the host from its store. Each entry's card says what it is for, what the host has on record of it, and\n"
    "how it is labelled; `lib_index`, `lib_card` and `lib_source` give the same.\n"
)


class LiftError(ValueError):
    """What keeps a lift or a patch from being made, with every finding."""

    def __init__(self, findings: Sequence[str]) -> None:
        self.findings = [str(item) for item in findings]
        super().__init__("; ".join(self.findings))


# ----------------------------------------------------------------------------------------------- the objects
@dataclasses.dataclass(frozen=True)
class FrozenProgram:
    """A task's frozen program as a lift or a link reads it; never changed here.

    ``program``: the task's own ``program.py`` (not assembled). ``declaration``: its ``skill_model.json`` as written,
    references ``{"shared": name}`` unexpanded; None for a program without one. ``package``: the library package it
    was linked against (None: the empty library). ``files``: the other files of the bundle (a monitor's spec and
    source), carried as they are. ``bundle``: the identity of the frozen bundle, for the record.
    """

    task: str
    program: str
    declaration: str | None = None
    package: Path | None = None
    files: Mapping[str, bytes] = dataclasses.field(default_factory=dict)
    bundle: str | None = None
    directory: Path | None = None  # the frozen bundle's own directory, when it was read from one: the original side runs from it

    @classmethod
    def read(cls, directory: Path | str, *, task: str, bundle: str | None = None) -> FrozenProgram:
        """A frozen program from a bundle directory: ``program.py``, optionally ``skill_model.json`` and ``package/``,
        and every other regular file at its top level."""
        directory = Path(directory)
        program = (directory / PROGRAM_FILE).read_text(encoding="utf-8")
        declaration_path = directory / DECLARATION_FILE
        declaration = declaration_path.read_text(encoding="utf-8") if declaration_path.is_file() else None
        package = directory / PACKAGE_DIR if (directory / PACKAGE_DIR / skill_package.PACKAGE_FILE).is_file() else None
        files = {
            path.name: path.read_bytes()
            for path in sorted(directory.iterdir())
            if path.is_file() and not path.is_symlink() and path.name not in (PROGRAM_FILE, DECLARATION_FILE)
        }
        return cls(task=task, program=program, declaration=declaration, package=package, files=files, bundle=bundle, directory=directory)

    def model(self) -> dict[str, Any] | None:
        return None if self.declaration is None else json.loads(self.declaration)


@dataclasses.dataclass(frozen=True)
class Draft:
    """Code for the library that no gate has passed yet, or a version the store holds.

    ``source``: the entry's own code as one text (its functions and the statements they need). ``catalog``: a skill's
    entry of the catalog, naming its functions by their library names. ``root``: the function a call enters (a
    function entry) or the skill's ``execute``. ``depends_on``: names of the library it reads and does not define.
    ``renamed``: for a lifted entry, each name of the source program and the library name it was given. ``returns``:
    a function's values as an edit or a repair declared them with the code, ``{"ok": [...], "not_ok": [...]}``; the ones
    the entry's documentation holds are the entry's, not the draft's. :func:`disable` reads both.
    """

    name: str
    kind: str
    source: str
    root: str
    catalog: Mapping[str, Any] | None = None
    functions: tuple[str, ...] = ()
    depends_on: tuple[str, ...] = ()
    lifted_from: str | None = None
    renamed: Mapping[str, str] = dataclasses.field(default_factory=dict)
    returns: Mapping[str, Any] | None = None
    disabled: bool = False

    def record(self) -> dict[str, Any]:
        """The draft as JSON, for the store."""
        return {
            "name": self.name, "kind": self.kind, "source": self.source, "root": self.root,
            "catalog": None if self.catalog is None else copying.deepcopy(dict(self.catalog)),
            "functions": list(self.functions), "depends_on": list(self.depends_on), "lifted_from": self.lifted_from,
            "renamed": dict(self.renamed), "returns": None if self.returns is None else copying.deepcopy(dict(self.returns)),
            "disabled": self.disabled, "source_sha256": hashlib.sha256(self.source.encode("utf-8")).hexdigest(),
        }

    @classmethod
    def from_record(cls, told: Mapping[str, Any]) -> Draft:
        return cls(
            name=told["name"], kind=told["kind"], source=told["source"], root=told["root"], catalog=told.get("catalog"),
            functions=tuple(told.get("functions") or ()), depends_on=tuple(told.get("depends_on") or ()), lifted_from=told.get("lifted_from"),
            renamed=dict(told.get("renamed") or {}), returns=told.get("returns"), disabled=bool(told.get("disabled")),
        )

    def bound(self) -> set[str]:
        """Every name the draft's source binds at its top level, imports left out."""
        return set(_bound_by(self.source))


@dataclasses.dataclass(frozen=True)
class Copy:
    """A program of a task changed to use library entries: by a lift (``copy_mechanical``) or a patch (``copy_curator``).

    ``removed``: names of the original's top-level statements taken out; ``added``: names its patch defined; ``drafts``:
    the entries it rests on; ``references``: for each statement that stayed, the moved names whose references in it
    were changed; ``findings``: what the static checks said when it was made (a copy with one is not run); ``notes``: what
    may make it run otherwise than its original and does not keep it from running; ``difference``: what :func:`difference`
    found (lifts only); ``displaced_lines``: lines of the original that the entry took over.
    """

    task: str
    role: str
    program: str
    declaration: str | None
    drafts: tuple[str, ...]
    base: Path | None = None
    files: Mapping[str, bytes] = dataclasses.field(default_factory=dict)
    removed: tuple[str, ...] = ()
    added: tuple[str, ...] = ()
    references: Mapping[str, tuple[str, ...]] = dataclasses.field(default_factory=dict)
    findings: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    difference: Mapping[str, Any] | None = None
    displaced_lines: int = 0
    source_bundle: str | None = None

    def record(self) -> dict[str, Any]:
        return {
            "task": self.task, "role": self.role, "program": self.program, "declaration": self.declaration, "drafts": list(self.drafts),
            "base": None if self.base is None else str(self.base), "files": sorted(self.files), "removed": list(self.removed), "added": list(self.added),
            "references": {key: list(value) for key, value in self.references.items()}, "findings": list(self.findings), "notes": list(self.notes),
            "difference": None if self.difference is None else dict(self.difference), "displaced_lines": self.displaced_lines,
            "source_bundle": self.source_bundle,
            "program_sha256": hashlib.sha256(self.program.encode("utf-8")).hexdigest(),
        }

    def model(self) -> dict[str, Any] | None:
        return None if self.declaration is None else json.loads(self.declaration)


# ----------------------------------------------------------------------------------------------- reading sources
def _parse(text: str, what: str) -> ast.Module:
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        raise LiftError([f"{what} does not parse: {error}"]) from error


def lines_of(text: str) -> list[str]:
    """The lines of a source as the parser numbers them, ends kept. ``str.splitlines`` also cuts at a form feed or U+2028, which
    a text inside a program may hold: every line after it was then another one than the parser's number names."""
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+", text)


def _is_import(node: ast.stmt) -> bool:
    return isinstance(node, ast.Import | ast.ImportFrom)


@functools.lru_cache(maxsize=8192)
def _bound_by(source: str) -> frozenset[str]:
    """What a source binds, read once: a release asks it of every draft against every other."""
    return frozenset(_bound_names(ast.parse(source).body))


def _bound_names(nodes: Iterable[ast.stmt]) -> set[str]:
    return {name for node in nodes if not _is_import(node) for name in skill_package._binds(node)}


def _reads(node: ast.stmt) -> set[str]:
    """What a statement at the top level reads of the module: a function's own locals are not uses."""
    return skill_package._reads_of_the_module(node) if isinstance(node, ast.FunctionDef) else skill_package._loads(node)


def _calls_a_function(node: ast.stmt, functions: set[str]) -> bool:
    return any(isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id in functions for item in ast.walk(node))


def _first_line(node: ast.stmt, lines: Sequence[str]) -> int:
    """The first line of a top-level statement with its decorators and the comment lines directly above it."""
    first = min([node.lineno, *(decorator.lineno for decorator in getattr(node, "decorator_list", ()))])
    while first > 1 and lines[first - 2].lstrip().startswith("#"):
        first -= 1
    return first


def closure(tree: ast.Module, roots: Iterable[str]) -> list[ast.stmt]:
    """The top-level statements of a program that the named functions reach, in program order (see the module text)."""
    body = tree.body
    binders: dict[str, list[ast.stmt]] = {}
    for node in body:
        for name in skill_package._binds(node):
            binders.setdefault(name, []).append(node)
    functions = {node.name for node in body if isinstance(node, ast.FunctionDef)}
    taken: dict[int, ast.stmt] = {}
    waiting: list[ast.stmt] = [binder for root in roots for binder in binders.get(root, ()) if isinstance(binder, ast.FunctionDef)]
    while waiting:
        while waiting:
            node = waiting.pop()
            if id(node) in taken:
                continue
            taken[id(node)] = node
            for name in sorted(_reads(node)):
                waiting.extend(binders.get(name, ()))
            if not _is_import(node):
                for name in sorted(skill_package._binds(node)):  # every binder of a moved name moves with it
                    waiting.extend(binders.get(name, ()))
        bound = _bound_names(taken.values())
        waiting.extend(
            other for other in body
            if id(other) not in taken and not skill_package._binds(other) and skill_package._loads(other) & bound and not _calls_a_function(other, functions)
        )
    return [node for node in body if id(node) in taken]


# ----------------------------------------------------------------------------------------------- renaming by scope
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


def _target_names(node: ast.AST) -> set[str]:
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}


def _function_locals(node: ast.FunctionDef | ast.Lambda) -> set[str]:
    """The names local to a function or a lambda: its parameters and every name bound in its own body."""
    arguments = node.args
    local = {argument.arg for argument in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)}
    local |= {argument.arg for argument in (arguments.vararg, arguments.kwarg) if argument is not None}
    stack: list[ast.AST] = list(node.body) if isinstance(node, ast.FunctionDef) else [node.body]
    while stack:
        item = stack.pop()
        if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store | ast.Del):
            local.add(item.id)
        elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            local.add(item.name)
            stack.extend(getattr(item, "decorator_list", ()))
            if not isinstance(item, ast.ClassDef):
                stack.extend([*item.args.defaults, *(default for default in item.args.kw_defaults if default is not None)])
            continue
        elif isinstance(item, ast.Lambda):
            stack.extend([*item.args.defaults, *(default for default in item.args.kw_defaults if default is not None)])
            continue
        elif isinstance(item, _COMPREHENSIONS):
            stack.append(item.generators[0].iter)
            local |= {sub.target.id for sub in ast.walk(item) if isinstance(sub, ast.NamedExpr) and isinstance(sub.target, ast.Name)}
            continue
        elif isinstance(item, ast.ExceptHandler) and item.name:
            local.add(item.name)
        elif isinstance(item, ast.Import | ast.ImportFrom):
            local |= {(alias.asname or alias.name).split(".")[0] for alias in item.names}
        stack.extend(ast.iter_child_nodes(item))
    return local


class _Renamer:
    """Collects the places where a name of the module is used, for each name of ``mapping``, by the scopes they stand in."""

    def __init__(self, mapping: Mapping[str, str], lines: Sequence[bytes]) -> None:
        self.mapping = mapping
        self.lines = lines
        self.edits: list[tuple[int, int, int, str]] = []
        self.used: dict[int, set[str]] = {}  # by the index of a top-level statement: the names changed in it
        self._statement = -1

    def module(self, tree: ast.Module) -> None:
        for index, node in enumerate(tree.body):
            self._statement = index
            self.visit(node, ())

    def _note(self, name: str) -> None:
        self.used.setdefault(self._statement, set()).add(name)

    def visit(self, node: ast.AST, scopes: tuple[set[str], ...]) -> None:
        if isinstance(node, ast.Name):
            if node.id in self.mapping and not any(node.id in scope for scope in scopes):
                self.edits.append((node.lineno, node.col_offset, node.end_col_offset, self.mapping[node.id]))
                self._note(node.id)
            return
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            for item in (*node.decorator_list, *node.args.defaults, *(default for default in node.args.kw_defaults if default is not None)):
                self.visit(item, scopes)
            for argument in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs, node.args.vararg, node.args.kwarg):
                if argument is not None and argument.annotation is not None:
                    self.visit(argument.annotation, scopes)
            if node.returns is not None:
                self.visit(node.returns, scopes)
            if not scopes and node.name in self.mapping:
                self._definition(node)
            inner = _function_locals(node)  # type: ignore[arg-type]
            for item in node.body:
                self.visit(item, (*scopes, inner))
            return
        if isinstance(node, ast.Lambda):
            for item in (*node.args.defaults, *(default for default in node.args.kw_defaults if default is not None)):
                self.visit(item, scopes)
            self.visit(node.body, (*scopes, _function_locals(node)))
            return
        if isinstance(node, _COMPREHENSIONS):
            generators = node.generators
            self.visit(generators[0].iter, scopes)
            inner = set().union(*(_target_names(generator.target) for generator in generators))
            within = (*scopes, inner)
            for position, generator in enumerate(generators):
                self.visit(generator.target, within)
                if position:
                    self.visit(generator.iter, within)
                for condition in generator.ifs:
                    self.visit(condition, within)
            for part in ((node.key, node.value) if isinstance(node, ast.DictComp) else (node.elt,)):
                self.visit(part, within)
            return
        for child in ast.iter_child_nodes(node):
            self.visit(child, scopes)

    def _definition(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        line = self.lines[node.lineno - 1]
        found = re.compile(rb"def\s+(" + re.escape(node.name.encode("utf-8")) + rb")\b").search(line, node.col_offset)
        if found is None:
            raise LiftError([f"line {node.lineno}: the definition of `{node.name}` is not written on one line with `def`; it cannot be renamed in place"])
        self.edits.append((node.lineno, found.start(1), found.end(1), self.mapping[node.name]))
        self._note(node.name)


def rename(text: str, mapping: Mapping[str, str]) -> tuple[str, dict[int, set[str]]]:
    """``text`` with every use of a module-level name of ``mapping`` changed, in place, and nothing else.

    Returns the text and, by the index of each top-level statement, the names changed in it. Comments and layout stay.
    """
    if not mapping:
        return text, {}
    tree = _parse(text, "the source to rename")
    raw = text.encode("utf-8").split(b"\n")
    renamer = _Renamer(mapping, raw)
    renamer.module(tree)
    by_line: dict[int, list[tuple[int, int, str]]] = {}
    for line, start, end, new in renamer.edits:
        by_line.setdefault(line, []).append((start, end, new))
    for line, edits in by_line.items():
        data = raw[line - 1]
        for start, end, new in sorted(set(edits), reverse=True):
            data = data[:start] + new.encode("utf-8") + data[end:]
        raw[line - 1] = data
    return b"\n".join(raw).decode("utf-8"), renamer.used


# ----------------------------------------------------------------------------------------------- declarations
def _rename_function_fields(element: dict[str, Any], functions: Mapping[str, str]) -> None:
    for key in _SKILL_FUNCTIONS:
        if isinstance(element.get(key), str) and element[key] in functions:
            element[key] = functions[element[key]]
    for item in element.get("conditions") or ():
        if isinstance(item, dict) and isinstance(item.get("check"), str) and item["check"] in functions:
            item["check"] = functions[item["check"]]
    for item in element.get("effects") or ():
        if isinstance(item, dict) and isinstance(item.get("predict"), str) and item["predict"] in functions:
            item["predict"] = functions[item["predict"]]
    checks = element.get("checks")
    if isinstance(checks, dict):
        for key in _CHECK_FUNCTIONS:
            if isinstance(checks.get(key), str) and checks[key] in functions:
                checks[key] = functions[checks[key]]


def _rename_target(target: Any, skills: Mapping[str, str]) -> Any:
    if not isinstance(target, str) or target == "goal":
        return target
    skill, dot, condition = target.partition(".")
    return f"{skills.get(skill, skill)}{dot}{condition}"


def rename_declaration(model: Mapping[str, Any], functions: Mapping[str, str], skills: Mapping[str, str] = {}) -> dict[str, Any]:  # noqa: B006
    """A declaration with every function it names and every skill a ``needed_by`` names changed by the two maps."""
    model = copying.deepcopy(dict(model))
    for key in _TOP_FUNCTIONS:
        if isinstance(model.get(key), str) and model[key] in functions:
            model[key] = functions[model[key]]
    goal = model.get("goal")
    if isinstance(goal, dict) and isinstance(goal.get("check"), str) and goal["check"] in functions:
        goal["check"] = functions[goal["check"]]
    for element in model.get("skills") or ():
        if not isinstance(element, dict):
            continue
        if skill_package.SHARED in element:
            needed = element.get("needed_by")
            if isinstance(needed, dict):
                element["needed_by"] = {effect: [_rename_target(target, skills) for target in targets] if isinstance(targets, list) else targets for effect, targets in needed.items()}
            continue
        _rename_function_fields(element, functions)
        for item in element.get("effects") or ():
            if isinstance(item, dict) and isinstance(item.get("needed_by"), list):
                item["needed_by"] = [_rename_target(target, skills) for target in item["needed_by"]]
    return model


def _dump(model: Mapping[str, Any]) -> str:
    return json.dumps(model, indent=1, ensure_ascii=False) + "\n"


def _drop_source_records(element: dict[str, Any]) -> None:
    """Empty the records (``support``, ``counterexamples``) every condition and effect of a skill's entry cites."""
    for part in ("conditions", "effects"):
        for item in element.get(part) or ():
            if isinstance(item, dict):
                item.update({key: [] for key in EVIDENCE if key in item})


def _in_a_releases_words(element: Mapping[str, Any]) -> dict[str, Any]:
    """A skill's declaration with the Host's own words of a condition as ``evidence.attribution: step`` writes them, where they are word for word
    those of ``staged`` (:data:`friday_one.forms.CLAIM_OF_A_CONDITION`): a release writes the lists of an entry by the rule of 1.0
    (:func:`friday_one.curation.ledger.credited`), and the words beside them say that rule. An Actor's own words stay; under ``step`` nothing is changed."""
    told = copying.deepcopy(dict(element))
    for item in told.get("conditions") or ():
        if isinstance(item, dict) and item.get("claim") == forms.CLAIM_OF_A_CONDITION["staged"].format(own=item.get("check")):
            item["claim"] = forms.CLAIM_OF_A_CONDITION["step"].format(own=item.get("check"))
    return told


def has_evidence(element: Any) -> bool:
    """Whether a condition or effect of a skill's catalog entry cites a record."""
    return isinstance(element, Mapping) and any(
        isinstance(item, Mapping) and any(item.get(key) for key in EVIDENCE) for part in ("conditions", "effects") for item in element.get(part) or ())


def with_evidence(element: Mapping[str, Any], credited: Mapping[str, Mapping[str, Mapping[str, Sequence[str]]]] | None) -> dict[str, Any]:
    """A skill's catalog entry with the records the Host credits to its version (``credited``: ``{"conditions" |
    "effects": {name: {"support": [...], "counterexamples": [...]}}}``, :func:`friday_one.curation.ledger.credited`)
    written into each condition and effect that has the lists; a claim the Host credits nothing gets empty lists. The
    inverse of :func:`_drop_source_records`, so that the identity (:func:`evidence_free`) does not change."""
    told = copying.deepcopy(dict(element))
    _drop_source_records(told)
    for part in ("conditions", "effects"):
        for item in told.get(part) or ():
            if isinstance(item, dict):
                found = ((credited or {}).get(part) or {}).get(str(item.get("name"))) or {}
                item.update({key: list(found.get(key) or ()) for key in EVIDENCE if key in item})
    return told


@contextlib.contextmanager
def evidence_free(package_dir: Path | str, *, names: Iterable[str] | None = None, scratch: Path | str | None = None) -> Iterator[Path]:
    """The package as an identity reads it: ``package_dir`` itself when no shared skill (of ``names``; None: any) cites
    a record, else a copy (in ``scratch``; the system's temporary place when None) whose catalog has every such list
    empty, removed afterwards. The records are the Host's account of a version (:func:`with_evidence`), not its code:
    an identity that covered them would change with every run credited to it."""
    package_dir = Path(package_dir)
    entries = skill_package.shared_entries(package_dir)
    wanted = set(entries) if names is None else set(names) & set(entries)
    if not any(has_evidence(entries[name]) for name in wanted):
        yield package_dir
        return
    if scratch is not None:
        Path(scratch).mkdir(parents=True, exist_ok=True)
    holder = Path(tempfile.mkdtemp(prefix="evidence-free-", dir=None if scratch is None else str(scratch)))
    try:
        plain = holder / package_dir.name
        for where, _dirs, files in os.walk(package_dir):  # the bytes, not the modes: a released package is read-only
            into = plain / Path(where).relative_to(package_dir)
            into.mkdir(parents=True, exist_ok=True)
            for name in files:
                shutil.copyfile(Path(where) / name, into / name)
        model = json.loads((plain / MODEL_FILE).read_text(encoding="utf-8"))
        for element in model.get("skills") or ():
            if isinstance(element, dict):
                _drop_source_records(element)
        (plain / MODEL_FILE).write_text(json.dumps(model, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        yield plain
    finally:
        shutil.rmtree(holder, ignore_errors=True)


def catalog_code(entry: Mapping[str, Any]) -> dict[str, Any]:
    """The parts of a catalog entry the planner reads as code: no text a reader reads, no record a claim cites."""
    told = copying.deepcopy(dict(entry))
    for key in _SKILL_TEXTS:
        told.pop(key, None)
    for key in ("roles", "parameters"):
        if isinstance(told.get(key), dict):
            told[key] = sorted(told[key])
    for part in ("conditions", "effects"):
        for item in told.get(part) or ():
            if isinstance(item, dict):
                for key in (*_CLAIM_TEXTS, "needed_by"):
                    item.pop(key, None)
    checks = told.get("checks")
    if isinstance(checks, dict):
        for item in checks.get("progress") or ():
            if isinstance(item, dict):
                item.pop("watch", None)
    return told


def skill_functions(entry: Mapping[str, Any]) -> list[str]:
    """The functions a skill's entry names (:func:`friday_agent.library._entry_functions`)."""
    return library_code._entry_functions(entry)


# ----------------------------------------------------------------------------------------------- the workshop
def _unit(unit: Any) -> tuple[str | None, str, str]:
    """``(task, kind, name)`` of a unit given as the store's unit (:mod:`friday_one.curation.units`), a mapping, or a ref
    ``"<task>:<kind>:<name>"``. A skill's name is its name in the declaration (a unit keeps it as ``skill``)."""
    if isinstance(unit, Mapping):
        task, kind = unit.get("task"), unit.get("kind")
        name = unit.get("skill") if kind == "skill" and unit.get("skill") else unit.get("name")
    elif isinstance(unit, str):
        parts = unit.split(":")
        task, kind, name = (parts[0], parts[1], parts[2]) if len(parts) == 3 else (None, None, unit)
    else:
        task, kind, name = getattr(unit, "task", None), getattr(unit, "kind", None), getattr(unit, "name", None)
    if kind not in KINDS or not isinstance(name, str):
        raise LiftError([f"a unit is a function or a skill with a name; this one is {kind!r} {name!r}"])
    return task, kind, name


class Workshop:
    """Where drafts, copies and links are made and checked.

    ``scratch``: a directory of the Host's for packages made only to be checked. ``tool_names``: the public tools a
    program has. ``kit``: the source of the kit part, which is loaded before the library and the program (its names
    are given to both).
    """

    def __init__(self, scratch: Path | str, *, tool_names: Sequence[str] = (), kit: str = "", kit_names: Sequence[str] = (), prefix: str = PREFIX) -> None:
        self.scratch = Path(scratch)
        self.tool_names = tuple(tool_names)
        self.kit = kit or ""
        self.prefix = prefix
        found = _bound_names(ast.parse(self.kit).body) if self.kit.strip() else set()
        self._kit_names = sorted({name for name in found if name.startswith(KIT_PREFIXES)} | set(kit_names))
        # ``observed(task)``: the forms the facts of a task were observed in, where the Host has them (its table of the
        # programs; Friday 1.0.1). A copy that takes a schema is then checked against them: a fact of another form
        # than the port it is wired to is a finding. None (1.0): no form is read.
        self.observed: Callable[[str], Mapping[str, Any] | None] | None = None

    def _with_program_kit(self, kit: str) -> Workshop:
        """This workshop for the Actor's part of a program whose ``program.py`` holds the kit's part: the kit is
        loaded ahead of what is checked, and its names are given."""
        made = Workshop(self.scratch, tool_names=self.tool_names, kit=kit, kit_names=self._kit_names, prefix=self.prefix)
        made.observed = self.observed
        return made

    def _forms(self, task: str | None) -> Mapping[str, Any] | None:
        return None if self.observed is None or task is None else self.observed(task)

    # -------------------------------------------------------------------------------- packages
    def _given(self) -> tuple[str, ...]:
        names = executor_names()
        return (*names["builtins"], *names["constructors"], *(name.split(".")[0] for name in self.tool_names), *self._kit_names)

    def _scratch_dir(self, what: str) -> Path:
        self.scratch.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=f"{what}-", dir=self.scratch))

    @staticmethod
    def library_text(base: Path | None) -> tuple[str, list[dict[str, Any]], str, str | None]:
        """The source, catalog, name and README of a library package; the empty library for None."""
        if base is None:
            return "", [], COLD_NAME, None
        package = skill_package.load_package(base)
        others = [file.path for file in package.files if not is_part(file.path)]
        if others:
            raise LiftError([f"the library package has files besides {LIBRARY_FILE} and its further parts: {', '.join(others)}; a library of this design has none"])
        return joined([file.text for file in package.files]), list(skill_package.shared_entries(base).values()), package.name, package.readme

    def compose(self, base: Path | None, drafts: Sequence[Draft], *, replace: bool = True) -> tuple[str, list[dict[str, Any]], list[str], list[str]]:
        """The source and catalog of ``base`` with ``drafts`` added; what was replaced; what collides (``replace`` False).

        The source begins with :data:`HEADER` and holds no other import: an import is a statement of the file that
        counts in the identity of every function of it, so it is written once and always (see :func:`version_in`).
        """
        text, catalog, _name, _readme = self.library_text(base)
        text = _imports_out(text)
        replaced: list[str] = []
        collisions: list[str] = []
        known = _bound_names(ast.parse(text).body) if text.strip() else set()  # every name the text binds (and may no longer)
        for draft in drafts:
            mine = draft.bound()
            # The text is read again only where a name may be bound twice: read at every draft, a release cost the square of its entries.
            clash = [node for node in ast.parse(text).body if not _is_import(node) and skill_package._binds(node) & mine] if mine & known else []
            known |= mine
            if clash:
                names = sorted({name for node in clash for name in skill_package._binds(node) & mine})
                if replace:
                    replaced += names
                    lines = lines_of(text)
                    drop: set[int] = set()
                    for node in clash:
                        drop |= set(range(_first_line(node, [line.rstrip("\n") for line in lines]), int(node.end_lineno) + 1))
                    text = "".join(line for number, line in enumerate(lines, start=1) if number not in drop)
                else:
                    collisions += [f"`{name}` is defined by the library already" for name in names]
            text = (text.rstrip() + "\n\n\n" if text.strip() else text) + _imports_out(draft.source).strip("\n") + "\n"
            if draft.catalog is not None:
                position = next((index for index, entry in enumerate(catalog) if entry.get("name") == draft.catalog.get("name")), None)
                if position is None:
                    catalog.append(copying.deepcopy(dict(draft.catalog)))
                elif replace:
                    catalog[position] = copying.deepcopy(dict(draft.catalog))
                    replaced.append(str(draft.catalog.get("name")))
                else:
                    collisions.append(f"the catalog has a skill `{draft.catalog.get('name')}` already")
        return HEADER + "\n\n" + text.lstrip("\n"), catalog, replaced, collisions

    def write_package(self, into: Path | str, source: str, catalog: Sequence[Mapping[str, Any]], *, name: str = COLD_NAME, readme: str | None = None) -> Path:
        """A package of the existing format in ``into`` (which must not exist), with every digest in its manifest."""
        into = Path(into)
        into.mkdir(parents=True, exist_ok=False)
        parts = in_parts(source if source.strip() else "# The library defines nothing.\n")
        for name_of_part, text in parts.items():
            (into / name_of_part).write_text(text, encoding="utf-8")
        (into / MODEL_FILE).write_text(json.dumps({"schema": 1, "skills": list(catalog)}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (into / skill_package.README_FILE).write_text(readme or README, encoding="utf-8")
        package = skill_package.load_package(_manifest(into, name, list(parts)))
        _manifest(into, name, package.manifest()["files"])
        return into

    def package(self, into: Path | str, base: Path | None, drafts: Sequence[Draft], *, replace: bool = True, readme: str | None = None) -> dict[str, Any]:
        """Write ``base`` with ``drafts`` added (or replacing what they redefine) to ``into``; what the package check says."""
        if base is not None and not drafts and readme is None:
            shutil.copytree(base, into)  # the library as it is, to the byte
            path, replaced, collisions = Path(into), [], []
        else:
            source, catalog, replaced, collisions = self.compose(base, drafts, replace=replace)
            _text, _catalog, name, base_readme = self.library_text(base)
            path = self.write_package(into, source, catalog, name=name, readme=readme or base_readme)
        checked = skill_package.check_package(path, tool_names=(*self.tool_names, *self._kit_names))
        return {"path": path, "replaced": replaced, "collisions": collisions, "problems": list(checked["problems"]), "snapshot_sha256": library_code.snapshot_sha256(path)}

    # -------------------------------------------------------------------------------- checks
    def assembled(self, package_dir: Path, program: str) -> str:
        text = skill_package.assemble(package_dir, program)
        return f"{self.kit.rstrip()}\n\n\n{text}" if self.kit.strip() else text

    def check_program(self, package_dir: Path, program: str, declaration: str | None, *, forms: Mapping[str, Any] | None = None) -> list[str]:
        """What the executor's check (and, with a declaration, the declaration's check) says of a program linked with a
        package. ``forms``: the forms the task's facts were observed in, for a declaration that takes a schema."""
        from friday_agent import development

        found: list[str] = []
        try:
            source = self.assembled(package_dir, program)
        except ValueError as error:
            return [f"the package cannot be assembled: {error}"]
        if declaration is None:
            refused = development.program_refusal(source, (*self.tool_names, *self._kit_names))
            if refused is not None:
                found.append(skill_package.relocate(refused, source))
            return found
        try:
            expanded, _told = expanded_declaration(declaration, package_dir, forms)
        except ValueError as error:
            return [f"the declaration cannot be read against the library: {error}"]
        found += [skill_package.relocate(text, source) for text in skill_models.check(expanded, source, (*self.tool_names, *self._kit_names))]
        return found

    def check_draft(self, draft: Draft, base: Path | None, *, new_entry: bool = True) -> list[str]:
        """G1: the draft parses and is what a program may be, reads no name nothing gives it, and redefines nothing."""
        found: list[str] = []
        try:
            tree = ast.parse(draft.source)
        except (SyntaxError, ValueError) as error:
            return [f"the draft `{draft.name}` does not parse: {error}"]
        try:
            check_tree(tree)
        except (ValueError, SyntaxError) as error:
            found.append(f"the draft `{draft.name}` is not what a program may be: {error}")
        defined = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
        shared = [node for node in tree.body if not isinstance(node, ast.FunctionDef) and not _is_import(node) and library_code._plain(node) is None]
        if shared:
            found.append(
                f"the draft has statements at its top level that are neither a function, an import nor a value written out ({', '.join(f'line {node.lineno}' for node in shared)}): "
                "in the library's one file such a statement is part of the identity of every entry, so it cannot be offered"
            )
        twice = sorted({name for name in defined if defined.count(name) > 1})
        if twice:
            found.append(f"the draft defines {', '.join(f'`{name}`' for name in twice)} more than once")
        bound = draft.bound()
        foreign = sorted(name for name in bound if not name.startswith(self.prefix))
        if foreign:
            found.append(f"every name the library binds begins with `{self.prefix}`; the draft binds {', '.join(f'`{name}`' for name in foreign)}")
        kit = sorted(name for name in bound if name.startswith(KIT_PREFIXES) or name in self._kit_names)
        if kit:
            found.append(f"the draft binds {', '.join(f'`{name}`' for name in kit)}, a name of the kit")
        if draft.kind == "function" and draft.root not in defined:
            found.append(f"the draft defines no function `{draft.root}`")
        text, catalog, _name, _readme = self.library_text(base)
        library_bound = _bound_names(ast.parse(text).body) if text.strip() else set()
        if new_entry:
            clash = sorted(bound & library_bound)
            if clash:
                found.append(f"the draft redefines {', '.join(f'`{name}`' for name in clash)}, which the library defines")
            if draft.catalog is not None and any(entry.get("name") == draft.catalog.get("name") for entry in catalog):
                found.append(f"the catalog has a skill `{draft.catalog.get('name')}` already")
        together = (text.rstrip() + "\n\n\n" if text.strip() else "") + draft.source
        try:
            missing = undefined_names(together, self._given())
        except SyntaxError as error:
            missing = ()
            found.append(f"the library with the draft does not parse: {error}")
        if missing:
            found.append(f"the draft reads names nothing gives a library: {', '.join(f'`{name}`' for name in missing)} (a library has its own names, the kit's, the tools' and the executor's)")
        found += skill_models.calls_while_loaded(together, self.tool_names)
        if draft.catalog is not None:
            found += _catalog_findings(draft.catalog, together)
        return found

    # -------------------------------------------------------------------------------- lift
    def _fresh(self, wanted: str, taken: set[str]) -> str:
        base = wanted if wanted.startswith(self.prefix) else self.prefix + wanted
        name, number = base, 2
        while name in taken:
            name, number = f"{base}_{number}", number + 1
        return name

    def lift(self, frozen: FrozenProgram, unit: Any, *, name: str | None = None, library: Path | None = None, reserved: Iterable[str] = ()) -> tuple[Draft, Copy]:
        """Move a unit and its task-local closure into the library; derive the copy of the program that uses it.

        ``library``: the package of the library the draft will join (for its free names); ``reserved``: names other
        drafts hold. Raises :class:`LiftError` when no lift can be made; otherwise every finding is on the copy.
        A ``program.py`` that begins with the operator kit's part is lifted from in its Actor's part only: a kit
        function is never moved, the draft may call the kit's names, and the copy keeps the kit's part as it is.
        """
        kit, own = split_kit(frozen.program)
        if kit is None:
            return self._lift(frozen, unit, name=name, library=library, reserved=reserved)
        draft, copied = self._with_program_kit(kit).lift(dataclasses.replace(frozen, program=own), unit, name=name, library=library, reserved=reserved)
        return draft, dataclasses.replace(copied, program=join_kit(kit, copied.program))

    def _lift(self, frozen: FrozenProgram, unit: Any, *, name: str | None, library: Path | None, reserved: Iterable[str]) -> tuple[Draft, Copy]:
        task, kind, unit_name = _unit(unit)
        if task is not None and task != frozen.task:
            raise LiftError([f"the unit is of the task `{task}`, and the program is of `{frozen.task}`"])
        program = frozen.program
        tree = _parse(program, "the frozen program")
        lines = [line.rstrip("\r\n") for line in lines_of(program)]
        model = frozen.model()
        element: dict[str, Any] | None = None
        if kind == "skill":
            if model is None:
                raise LiftError([f"the program has no declaration, so it has no skill `{unit_name}`"])
            element = next((item for item in model.get("skills") or () if isinstance(item, dict) and item.get("name") == unit_name and skill_package.SHARED not in item), None)
            if element is None:
                raise LiftError([f"the declaration has no skill of its own named `{unit_name}`"])
            roots = skill_functions(element)
        else:
            if not any(isinstance(node, ast.FunctionDef) and node.name == unit_name for node in tree.body):
                raise LiftError([f"the program defines no function `{unit_name}` at its top level"])
            roots = [unit_name]
        shared = _shared_lines(tree)
        if shared:
            raise LiftError([f"line {line} holds more than one statement at the top level; a lift moves whole lines" for line in shared])
        taken = closure(tree, roots)
        if not taken and kind == "function":
            raise LiftError([f"the function `{unit_name}` reaches nothing that can be moved"])
        moved_names = sorted(_bound_names(taken))
        library_text, catalog, _pkg_name, _readme = self.library_text(library if library is not None else frozen.package)
        library_bound = _bound_names(ast.parse(library_text).body) if library_text.strip() else set()
        catalog_names = {str(entry.get("name")) for entry in catalog}
        occupied = set(library_code.identifiers_in(program)) | library_bound | catalog_names | set(reserved) | set(self._kit_names)
        if frozen.declaration is not None:
            occupied |= {str(item.get("name")) for item in (model or {}).get("skills") or () if isinstance(item, dict) and item.get("name")}
        mapping: dict[str, str] = {}
        if name is not None:
            wanted = self._fresh(name, set())
            if not _NAME.fullmatch(wanted):
                raise LiftError([f"`{name}`: a library name is lower-case letters, digits and `_`, at most 60"])
            if wanted in occupied - set(moved_names):
                raise LiftError([f"`{wanted}` is taken in the library or the program; give another name"])
        for old in moved_names:
            wanted = name if (kind == "function" and old == unit_name and name is not None) else old
            new = self._fresh(wanted, occupied | set(mapping.values()))
            mapping[old] = new
        skills: dict[str, str] = {}
        entry_name = mapping[unit_name] if kind == "function" else self._fresh(name or unit_name, occupied | set(mapping.values()))
        if kind == "skill":
            skills[unit_name] = entry_name
            if not _NAME.fullmatch(entry_name):
                raise LiftError([f"`{entry_name}`: a skill of the catalog is named with lower-case letters, digits and `_`, at most 60"])
        # ---- the draft: the closure as it stands, renamed
        source, _used = rename(skill_package._written(lines, taken), mapping) if taken else ("", {})
        catalog_entry = None
        if element is not None:
            catalog_entry = rename_declaration({"skills": [_in_a_releases_words(element)]}, mapping, skills)["skills"][0]
            catalog_entry["name"] = entry_name
            for effect in catalog_entry.get("effects") or ():
                if isinstance(effect, dict) and effect.get("needed_by"):
                    effect["needed_by"] = []
            # A lifted copy is another implementation until a run of it shows otherwise: the source program's records
            # (``support``, ``counterexamples``) stay with the source; the library version's evidence is the ledger's rows
            # of its own runs. The claim and its scope travel.
            _drop_source_records(catalog_entry)
        functions = tuple(node.name for node in ast.parse(source).body if isinstance(node, ast.FunctionDef))
        root = mapping[unit_name] if kind == "function" else (catalog_entry or {}).get("execute", "")
        free = set(undefined_names(source, self._given()))
        depends = tuple(sorted(free & library_bound))
        draft = Draft(
            name=entry_name, kind=kind, source=source, root=str(root), catalog=catalog_entry, functions=functions, depends_on=depends,
            lifted_from=f"{frozen.task}:{unit_name}", renamed=dict(mapping),
        )
        # ---- the copy: the program without the moved lines, references renamed
        moved = [node for node in taken if not _is_import(node)]
        remaining_text = _without(program, tree, moved)
        copy_program, used = rename(remaining_text, mapping)
        remaining_nodes = [node for node in tree.body if node not in moved]
        references = {_label(remaining_nodes[index]): tuple(sorted(names)) for index, names in sorted(used.items()) if index < len(remaining_nodes)}
        copy_declaration = None
        if model is not None:
            renamed_model = rename_declaration(model, mapping, skills)
            if element is not None:
                position = next(index for index, item in enumerate(model["skills"]) if item is element)
                original_effects = {item.get("name"): item.get("needed_by") for item in element.get("effects") or () if isinstance(item, dict)}
                needed = {effect: [_rename_target(target, skills) for target in targets] for effect, targets in original_effects.items() if targets}
                reference: dict[str, Any] = {skill_package.SHARED: entry_name}
                if needed:
                    reference["needed_by"] = needed
                renamed_model["skills"][position] = reference
            copy_declaration = _dump(renamed_model)
        findings = self.check_draft(draft, library if library is not None else frozen.package)
        notes = _order_findings(tree, moved)
        copied = Copy(
            task=frozen.task, role=COPY_MECHANICAL, program=copy_program, declaration=copy_declaration, drafts=(draft.name,),
            base=frozen.package, files=dict(frozen.files), removed=tuple(sorted(_bound_names(moved))), references=references,
            displaced_lines=sum(skill_package._lines(node) for node in moved), source_bundle=frozen.bundle,
        )
        findings += self.check_copy(copied, [draft])
        told = difference(frozen, copied, draft, base=frozen.package, workshop=self)
        if not told["same_apart_from_the_moved_code"]:
            findings.append("the copy differs from the original in more than the moved code: " + "; ".join(told["why"]))
        return draft, dataclasses.replace(copied, findings=tuple(findings), notes=tuple(notes), difference=told)

    def rechecked(self, frozen: FrozenProgram, draft: Draft, copy: Copy, *, library: Path | None = None) -> Copy:
        """A lift's mechanical copy with its findings and its identity check made anew, after the Host wrote the lifted
        skill as a schema and the copy's reference as its instance (Friday 1.0.1): the same checks as :meth:`lift`
        ends with, on the same parts of the program."""
        kit, own = split_kit(frozen.program)
        if kit is not None:
            _kit, mine = split_kit(copy.program)
            made = self._with_program_kit(kit).rechecked(dataclasses.replace(frozen, program=own), draft, dataclasses.replace(copy, program=mine), library=library)
            return dataclasses.replace(made, program=join_kit(kit, made.program))
        findings = self.check_draft(draft, library if library is not None else frozen.package)
        findings += self.check_copy(copy, [draft])
        told = difference(frozen, copy, draft, base=frozen.package, workshop=self)
        if not told["same_apart_from_the_moved_code"]:
            findings.append("the copy differs from the original in more than the moved code: " + "; ".join(told["why"]))
        return dataclasses.replace(copy, findings=tuple(findings), difference=told)

    # -------------------------------------------------------------------------------- copies
    def check_copy(self, copy: Copy, drafts: Sequence[Draft], *, base: Path | None = None) -> list[str]:
        """The executor's check of a copy linked with its base library and ``drafts`` (a draft replaces what it redefines)."""
        where = self._scratch_dir("check")
        try:
            made = self.package(where / PACKAGE_DIR, base if base is not None else copy.base, drafts)
            found = [f"package: {text}" for text in made["problems"]]
            found += self.check_program(made["path"], copy.program, copy.declaration, forms=self._forms(copy.task))
            return found
        finally:
            shutil.rmtree(where, ignore_errors=True)

    def adapt(self, frozen: FrozenProgram, drafts: Draft | Sequence[Draft], patches: Mapping[str, Any] | Sequence[Mapping[str, Any]], *, base: Path | None = None,
              replaces: Sequence[str] = ()) -> Copy:
        """A copy of ``frozen`` built from the Curator's function-level patches (C1 section 6.5 ``apply``); every finding at once.

        ``replaces``: the units of this program the entries are meant to stand in for (a hypothesis's anchors in this
        task), by name or by ref. One the copy still defines is a finding, or a note when the patch defined it anew (a caller that
        supplies what the entry leaves to it).
        """
        kit, own = split_kit(frozen.program)
        if kit is not None:
            made = self._with_program_kit(kit).adapt(dataclasses.replace(frozen, program=own), drafts, patches, base=base, replaces=replaces)
            return dataclasses.replace(made, program=join_kit(kit, made.program))
        drafts = [drafts] if isinstance(drafts, Draft) else list(drafts)
        patches = [patches] if isinstance(patches, Mapping) else list(patches)
        findings: list[str] = []
        tree = _parse(frozen.program, "the frozen program")
        shared = _shared_lines(tree)
        findings += [f"line {line} holds more than one statement at the top level; a patch removes whole lines" for line in shared]
        removed: list[str] = []
        added_texts: list[str] = []
        added_names: list[str] = []
        operations: list[Mapping[str, Any]] = []
        touched: dict[str, int] = {}
        for index, patch in enumerate(patches):
            unknown = sorted(set(patch) - {"remove", "add", "declaration"})
            if unknown:
                findings.append(f"patch {index}: it has `remove`, `add` and `declaration`, not {', '.join(unknown)}")
            remove = patch.get("remove") or []
            if not isinstance(remove, list) or not all(isinstance(item, str) for item in remove):
                findings.append(f"patch {index}: `remove` is a list of names of the program")
                remove = []
            add = patch.get("add") or ""
            if not isinstance(add, str):
                findings.append(f"patch {index}: `add` is the source of the definitions it adds")
                add = ""
            names_added: set[str] = set()
            if add.strip():
                try:
                    names_added = _bound_names(ast.parse(add).body)
                except SyntaxError as error:
                    findings.append(f"patch {index}: `add` does not parse: {error}")
            for item in remove:
                key = f"name `{item}`"
                if key in touched:
                    findings.append(f"patches {touched[key]} and {index} both remove `{item}`: patches of one copy are disjoint")
                touched.setdefault(key, index)
            for item in names_added - set(remove):
                key = f"name `{item}`"
                if key in touched and touched[key] != index:
                    findings.append(f"patches {touched[key]} and {index} both touch `{item}`: patches of one copy are disjoint")
                touched.setdefault(key, index)
            ops = patch.get("declaration") or []
            if not isinstance(ops, list) or not all(isinstance(item, Mapping) for item in ops):
                findings.append(f"patch {index}: `declaration` is a list of operations")
                ops = []
            for op in ops:
                key = f"declaration {_op_key(op)}"
                if key in touched and touched[key] != index:
                    findings.append(f"patches {touched[key]} and {index} both change {_op_key(op)} of the declaration: patches of one copy are disjoint")
                touched.setdefault(key, index)
            removed += remove
            if add.strip():
                added_texts.append(add.strip("\n") + "\n")
            added_names += sorted(names_added)
            operations += ops
        top_bound = {name: [node for node in tree.body if name in skill_package._binds(node)] for name in removed}
        for name, nodes in top_bound.items():
            if not nodes:
                findings.append(f"`{name}` is removed, and the program binds no such name at its top level")
        moved = [node for nodes in top_bound.values() for node in nodes]
        moved = [node for node in tree.body if node in moved]
        notes: list[str] = []
        kept_bound = _bound_names([node for node in tree.body if node not in moved])
        for name in (str(item).rsplit(":", 1)[-1] for item in replaces):  # a name, or a unit's ref `<task>:<name>`
            if name in kept_bound:
                findings.append(f"`{name}` is a unit the entry stands in for, and the copy still defines it as the original does")
            elif name in added_names:
                notes.append(DEFINED_ANEW.format(name=name))
        text, catalog, _name, _readme = self.library_text(base if base is not None else frozen.package)
        library_bound = _bound_names(ast.parse(text).body) if text.strip() else set()
        draft_bound = set().union(*(draft.bound() for draft in drafts)) if drafts else set()
        foreign = sorted(name for name in added_names if name.startswith(self.prefix) or name in library_bound or name in draft_bound)
        if foreign:
            findings.append(f"added definitions take names of the library: {', '.join(f'`{name}`' for name in foreign)}; a program defines no name of the library")
        kit = sorted(name for name in added_names if name.startswith(KIT_PREFIXES) or name in self._kit_names)
        if kit:
            findings.append(f"added definitions take names of the kit: {', '.join(f'`{name}`' for name in kit)}")
        program = _without(frozen.program, tree, moved)
        program = _insert(program, "\n\n".join(added_texts)) if added_texts else program
        declaration = frozen.declaration
        if operations:
            if frozen.declaration is None:
                findings.append("the program has no declaration: a patch of one has nothing to change")
            else:
                model, op_findings = apply_operations(json.loads(frozen.declaration), operations, [*catalog, *(draft.catalog for draft in drafts if draft.catalog is not None)])
                findings += op_findings
                declaration = _dump(model)
        copied = Copy(
            task=frozen.task, role=COPY_CURATOR, program=program, declaration=declaration, drafts=tuple(draft.name for draft in drafts),
            base=base if base is not None else frozen.package, files=dict(frozen.files), removed=tuple(sorted(set(removed))), added=tuple(added_names),
            displaced_lines=sum(skill_package._lines(node) for node in moved), source_bundle=frozen.bundle, notes=tuple(notes),
        )
        try:
            names = library_code.named_in(program, json.loads(declaration) if declaration else None)
        except (SyntaxError, ValueError):
            names = set()
        for draft in drafts:
            if draft.name not in names and not ({draft.root, *draft.functions} & names):
                findings.append(f"the copy neither calls nor registers the entry `{draft.name}`")
        findings += self.check_copy(copied, drafts)
        return dataclasses.replace(copied, findings=tuple(findings))

    # -------------------------------------------------------------------------------- links and versions
    def link(self, program: FrozenProgram | Copy, into: Path | str, *, library: Path | None = None, drafts: Sequence[Draft] = (), replace: bool = True) -> dict[str, Any]:
        """A bundle directory of ``program`` linked with ``library`` (default: the one it was made with) and ``drafts``.

        Nothing of ``program`` or of the library is changed; ``into`` must not exist. Returns the path, the package's
        problems and what the executor's check says of the linked program.
        """
        into = Path(into)
        into.mkdir(parents=True, exist_ok=False)
        base = library if library is not None else program.package if isinstance(program, FrozenProgram) else program.base
        made = self.package(into / PACKAGE_DIR, base, drafts, replace=replace)
        (into / PROGRAM_FILE).write_text(program.program, encoding="utf-8")
        if program.declaration is not None:
            (into / DECLARATION_FILE).write_text(program.declaration, encoding="utf-8")
        for name, data in sorted(program.files.items()):
            if "/" in name or name in (PROGRAM_FILE, DECLARATION_FILE, PACKAGE_DIR):
                continue
            (into / name).write_bytes(data)
        findings = [f"package: {text}" for text in made["problems"]] + self.check_program(made["path"], program.program, program.declaration, forms=self._forms(getattr(program, "task", None)))
        return {"path": into, "package": made["path"], "snapshot_sha256": made["snapshot_sha256"], "replaced": made["replaced"], "findings": findings}

    def version(self, draft: Draft, base: Path | None = None) -> str:
        """The version of a draft: the identity of its code in a package with ``base`` (see the module text)."""
        where = self._scratch_dir("version")
        try:
            made = self.package(where / PACKAGE_DIR, base, [draft])
            return version_in(made["path"], draft)
        finally:
            shutil.rmtree(where, ignore_errors=True)

    def edit(self, draft: Draft, *, source: str | None = None, remove: Sequence[str] = (), add: str | None = None,
             catalog: Mapping[str, Any] | None = None, returns: Mapping[str, Any] | None = None, base: Path | None = None) -> tuple[Draft, list[str]]:
        """A new draft from ``draft`` with the Curator's change, and G1's findings on it (the source copy is not changed)."""
        findings: list[str] = []
        text = draft.source if source is None else source
        if remove:
            tree = _parse(text, "the draft")
            gone = [node for node in tree.body if skill_package._binds(node) & set(remove)]
            missing = sorted(set(remove) - _bound_names(gone))
            if missing:
                findings.append(f"the draft binds no {', '.join(f'`{name}`' for name in missing)}")
            text = _without(text, tree, gone)
        if add:
            text = text.rstrip() + "\n\n\n" + add.strip("\n") + "\n"
        try:
            functions = tuple(node.name for node in ast.parse(text).body if isinstance(node, ast.FunctionDef))
        except SyntaxError:
            functions = ()
        new_catalog = draft.catalog if catalog is None else copying.deepcopy(dict(catalog))
        if new_catalog is not None and catalog is not None:
            new_catalog["name"] = draft.name
        root = draft.root if draft.kind == "function" else str((new_catalog or {}).get("execute", draft.root))
        malformed = returns_findings(returns)  # asked for in the form the documentation takes: the first not-ok value is what the disabled function returns
        findings += malformed
        edited = dataclasses.replace(draft, source=text, functions=functions, catalog=new_catalog, root=root,
                                     returns=draft.returns if returns is None or malformed else dict(returns))
        library_text, _catalog, _name, _readme = self.library_text(base)
        library_bound = _bound_names(ast.parse(library_text).body) if library_text.strip() else set()
        try:
            free = set(undefined_names(text, self._given()))
        except SyntaxError:
            free = set()
        edited = dataclasses.replace(edited, depends_on=tuple(sorted(free & library_bound)))
        findings += self.check_draft(edited, base, new_entry=not (library_bound & edited.bound()))
        return edited, findings


def identity() -> contextlib.AbstractContextManager[None]:
    """The rule every identity of an entry is computed under (:data:`IDENTITY`): the ledger's reading of a run must
    enter it as well, so that a row and the version it belongs to are one identity."""
    return library_code.identity_rule(IDENTITY[0], bound_names=IDENTITY[1])


def version_in(package_dir: Path | str, draft: Draft, *, scratch: Path | str | None = None) -> str:
    """The identity of a draft's code in a package that holds it: :func:`friday_agent.library.entry_identity` (a
    function's ``function_sha256``; a skill's ``implementation_sha256``, which covers its catalog entry) under
    :data:`IDENTITY`, of the package with no record cited (:func:`evidence_free`; ``scratch`` for its copy). With
    :data:`HEADER` written once and no statement but functions, imports and values written out (G1), the other entries
    of the library are no part of it: only what the draft reaches."""
    with identity(), evidence_free(package_dir, names=[draft.name] if draft.kind == "skill" else [], scratch=scratch) as plain:
        return library_code.entry_identity(plain, draft.root if draft.kind == "function" else draft.name)


def is_part(path: str) -> bool:
    return bool(_PART.fullmatch(path))


def in_parts(source: str) -> dict[str, str]:
    """The files a library's source is written as: ``library.py`` alone up to :data:`PART_BYTES`, else it and ``library_2.py``, ...,
    cut between two statements of the top level. Only the first holds :data:`HEADER`: the parts are read as one text wherever a
    package is assembled, and an identity counts the import once (a second one would make a function that reaches across
    two parts another version)."""
    if len(source.encode("utf-8")) <= PART_BYTES:
        return {LIBRARY_FILE: source}
    lines = lines_of(source)
    starts = [min([node.lineno, *(item.lineno for item in getattr(node, "decorator_list", ()))]) for node in ast.parse(source).body]
    parts, begin, size = [], 0, 0
    for at, start in enumerate(starts):
        until = starts[at + 1] - 1 if at + 1 < len(starts) else len(lines)
        length = len("".join(lines[(0 if at == 0 else start - 1):until]).encode("utf-8"))
        if size and size + length > PART_BYTES:
            parts.append("".join(lines[begin:start - 1]))
            begin, size = start - 1, 0
        size += length
    parts.append("".join(lines[begin:]))
    return {LIBRARY_FILE if number == 1 else f"library_{number}.py": text for number, text in enumerate(parts, start=1)}


def joined(texts: Sequence[str]) -> str:
    """The source :func:`in_parts` cut."""
    return "".join(texts)


def library_source(package_dir: Path | str) -> str | None:
    """The whole source of a library package, every part of it; None when the directory holds no library."""
    directory = Path(package_dir)
    if not (directory / LIBRARY_FILE).is_file():
        return None
    number, texts = 1, [(directory / LIBRARY_FILE).read_text(encoding="utf-8")]
    while (directory / f"library_{number + 1}.py").is_file():
        number += 1
        texts.append((directory / f"library_{number}.py").read_text(encoding="utf-8"))
    return joined(texts)


def read_library(package_dir: Path | str) -> dict[str, Any]:
    """A library package as a reader outside the curation needs it, in however many parts it is kept:
    ``{parts: [{path, text}], functions: [{name, part, first, last, text}], skills: [{name, functions: {role: function}}]}``.

    ``first`` and ``last`` are the lines within the part, decorators included; ``skills`` are the shared skills of the
    catalog with the functions they name. ``FileNotFoundError`` when the directory holds no library."""
    directory = Path(package_dir)
    if not (directory / LIBRARY_FILE).is_file():
        raise FileNotFoundError(f"{directory} holds no library ({LIBRARY_FILE})")
    parts, functions = [], []
    names = sorted((path.name for path in directory.iterdir() if is_part(path.name)), key=lambda name: 1 if name == LIBRARY_FILE else int(name[len("library_"):-len(".py")]))
    for name in names:
        text = (directory / name).read_text(encoding="utf-8")
        parts.append({"path": name, "text": text})
        lines = lines_of(text)
        for node in ast.parse(text).body:
            if isinstance(node, ast.FunctionDef):
                first = min([node.lineno, *(item.lineno for item in node.decorator_list)])
                functions.append({"name": node.name, "part": name, "first": first, "last": int(node.end_lineno), "text": "".join(lines[first - 1:int(node.end_lineno)])})
    model = directory / MODEL_FILE
    catalog = (json.loads(model.read_text(encoding="utf-8")).get("skills") or []) if model.is_file() else []
    skills = [{"name": skill["name"], "functions": {role: skill[role] for role in _SKILL_FUNCTIONS if skill.get(role)}} for skill in catalog if skill.get("name")]
    return {"parts": parts, "functions": functions, "skills": skills}


def split_kit(program: str) -> tuple[str | None, str]:
    """The operator kit's part of a ``program.py`` and the Actor's own part (:func:`friday_one.submissions.split_kit`)."""
    from friday_one.submissions import split_kit as split

    return split(program)


def join_kit(kit: str, own: str) -> str:
    """A ``program.py`` of the kit's part, as :func:`split_kit` gave it, and an Actor's part: the inverse of the split."""
    from friday_one.submissions import ACTOR_MARK

    return f"{kit[:-1] if kit.endswith(chr(10)) else kit}\n\n{ACTOR_MARK}\n{own}"


def _imports_out(text: str) -> str:
    """``text`` without its top-level imports."""
    if not text.strip():
        return text
    tree = ast.parse(text)
    gone = [node for node in tree.body if _is_import(node)]
    return _without(text, tree, gone) if gone else text


def _catalog_findings(entry: Mapping[str, Any], source: str) -> list[str]:
    """A catalog entry against the functions of the library: its name, and each function it names, with its arity."""
    found: list[str] = []
    name = entry.get("name")
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        found.append("the catalog entry's name is lower-case letters, digits and `_`")
    functions = skill_models._functions(source) or {}
    checker = skill_models._Checker(functions)
    where = f"skill `{name}`"
    checker.function(entry.get("candidates"), "candidates", f"{where}.candidates")
    checker.function(entry.get("execute"), "execute", f"{where}.execute")
    if "validate" in entry:
        checker.function(entry.get("validate"), "validate", f"{where}.validate")
    for item in entry.get("conditions") or ():
        if isinstance(item, Mapping):
            checker.function(item.get("check"), "check", f"{where}, condition `{item.get('name')}`.check")
    for item in entry.get("effects") or ():
        if isinstance(item, Mapping):
            checker.function(item.get("predict"), "predict", f"{where}, effect `{item.get('name')}`.predict")
    checks = entry.get("checks") if isinstance(entry.get("checks"), Mapping) else {}
    for key in _CHECK_FUNCTIONS:
        checker.function(checks.get(key), key, f"{where}.checks.{key}", optional=True)
    return found + checker.found


def _manifest(directory: Path, name: str, files: Sequence[Mapping[str, Any] | str] | None = None) -> Path:
    told = {"schema": skill_package.SCHEMA, "name": name, "files": list(files) if files is not None else [LIBRARY_FILE]}
    (directory / skill_package.PACKAGE_FILE).write_text(json.dumps(told, indent=1) + "\n", encoding="utf-8")
    return directory


def _shared_lines(tree: ast.Module) -> list[int]:
    seen: dict[int, int] = {}
    shared: set[int] = set()
    for index, node in enumerate(tree.body):
        for line in range(node.lineno, int(node.end_lineno) + 1):
            if line in seen and seen[line] != index:
                shared.add(line)
            seen[line] = index
    return sorted(shared)


def _without(text: str, tree: ast.Module, nodes: Sequence[ast.stmt]) -> str:
    """``text`` without the lines of ``nodes`` (top-level statements, with decorators and the comments directly above)."""
    if not nodes:
        return text
    lines = lines_of(text)
    bare = [line.rstrip("\r\n") for line in lines]
    drop: set[int] = set()
    for node in nodes:
        drop |= set(range(_first_line(node, bare), int(node.end_lineno) + 1))
    kept: list[str] = []
    previous_dropped = False
    for number, line in enumerate(lines, start=1):
        if number in drop:
            previous_dropped = True
            continue
        if previous_dropped and not line.strip() and (not kept or not kept[-1].strip()):
            continue  # a run of blank lines left at the seam is not doubled
        previous_dropped = previous_dropped and not line.strip()
        kept.append(line)
    return "".join(kept).rstrip() + "\n"


def _insert(text: str, added: str) -> str:
    """``text`` with ``added`` before its first top-level statement that runs code at load, or at the end."""
    tree = ast.parse(text)
    lines = lines_of(text)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.Import | ast.ImportFrom):
            continue
        if any(isinstance(item, ast.Call) for item in ast.walk(node)):
            at = _first_line(node, [line.rstrip("\r\n") for line in lines]) - 1
            return "".join(lines[:at]) + added.rstrip("\n") + "\n\n\n" + "".join(lines[at:])
    return text.rstrip("\n") + "\n\n\n" + added.rstrip("\n") + "\n"


def _label(node: ast.stmt) -> str:
    return node.name if isinstance(node, ast.FunctionDef) else f"line {node.lineno}"


def _order_findings(tree: ast.Module, moved: Sequence[ast.stmt]) -> list[str]:
    """Statements that stay, read a moved name at load and stand before moved load-time code that does more than bind a literal."""
    moved_ids = {id(node) for node in moved}
    names = _bound_names(moved)
    effects = [node for node in moved if not isinstance(node, ast.FunctionDef) and library_code._plain(node) is None]
    if not effects:
        return []
    last = max(node.lineno for node in effects)
    found = []
    for node in tree.body:
        if id(node) in moved_ids or isinstance(node, ast.FunctionDef) or _is_import(node) or node.lineno > last:
            continue
        if skill_package._loads(node) & names:
            found.append(f"line {node.lineno} stays in the program, reads a moved name at load and stands before moved code that runs at load: "
                         "the library is loaded first, so the copy may run its load-time code in another order")
    return found


# ----------------------------------------------------------------------------------------------- declaration operations
def _op_key(op: Mapping[str, Any]) -> str:
    kind = op.get("op")
    if kind == "register":
        return f"skill `{op.get('replaces') or op.get('entry')}`"
    if kind == "drop":
        return f"skill `{op.get('skill')}`"
    if kind == "set":
        return f"`{op.get('skill') + '.' if op.get('skill') else ''}{op.get('field')}`"
    return f"operation {kind!r}"


_SET_TOP = {"observe": ("observe",), "finish": ("finish",), "conclude": ("conclude",), "goal.check": ("goal", "check")}
_SET_SKILL = {"candidates", "execute", "validate", "checks.completion", "checks.deviation"}


def apply_operations(model: dict[str, Any], operations: Sequence[Mapping[str, Any]], catalog: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """The declaration with the operations of a patch applied, and every finding.

    ``{"op": "register", "entry": <catalog skill>, "replaces": <own skill> | None, "needed_by": {...}}`` puts the
    reference in the place of the skill it replaces (or at the end); for an entry that is a schema it also takes
    ``"ports": {<port>: <fact of the task>}`` and ``"parameters": {<name>: <value>}``; ``{"op": "drop", "skill": <own skill>}``;
    ``{"op": "set", "field": "observe" | "finish" | "conclude" | "goal.check", "function": <name>}`` and
    ``{"op": "set", "skill": <own skill>, "field": "execute" | "candidates" | "validate" | "checks.completion" |
    "checks.deviation" | "conditions.<name>.check" | "effects.<name>.predict" | "effects.<name>.needed_by", "value": ...}``.
    """
    model = copying.deepcopy(model)
    found: list[str] = []
    skills = model.get("skills") if isinstance(model.get("skills"), list) else []
    names = {str(entry.get("name")) for entry in catalog}
    for index, op in enumerate(operations):
        kind = op.get("op")
        where = f"declaration operation {index} ({kind})"
        own = {item.get("name"): position for position, item in enumerate(skills) if isinstance(item, dict) and skill_package.SHARED not in item}
        if kind == "register":
            entry = op.get("entry")
            if entry not in names:
                found.append(f"{where}: the library and the drafts have no catalog skill `{entry}`")
                continue
            reference: dict[str, Any] = {skill_package.SHARED: entry}
            if any(item.get("name") == entry and isinstance(item.get("schema"), Mapping) for item in catalog):
                # A schema is taken by an instance (Friday 1.0.1): the operation says which fact of the task each port
                # is and may give a parameter a value. For an entry without a schema the two keys are not read, as in 1.0.
                for key in ("ports", "parameters"):
                    if op.get(key) is not None:
                        reference[key] = copying.deepcopy(op[key])
            if op.get("needed_by"):
                reference["needed_by"] = copying.deepcopy(op["needed_by"])
            replaces = op.get("replaces")
            if replaces is None:
                skills.append(reference)
            elif replaces not in own:
                found.append(f"{where}: the declaration has no skill of its own named `{replaces}`")
            else:
                skills[own[replaces]] = reference
        elif kind == "drop":
            if op.get("skill") not in own:
                found.append(f"{where}: the declaration has no skill of its own named `{op.get('skill')}`")
            else:
                skills.pop(own[op["skill"]])
        elif kind == "set" and op.get("skill") is None:
            path = _SET_TOP.get(str(op.get("field")))
            if path is None or not isinstance(op.get("function"), str):
                found.append(f"{where}: `field` is one of {', '.join(_SET_TOP)} and `function` names a function")
                continue
            target = model
            for key in path[:-1]:
                target = target.setdefault(key, {})
            target[path[-1]] = op["function"]
        elif kind == "set":
            skill = op.get("skill")
            if skill not in own:
                found.append(f"{where}: the declaration has no skill of its own named `{skill}`")
                continue
            element = skills[own[skill]]
            field = str(op.get("field"))
            value = op.get("value")
            if field in _SET_SKILL:
                if "." in field:
                    element.setdefault("checks", {})[field.split(".", 1)[1]] = value
                else:
                    element[field] = value
                continue
            part, _dot, rest = field.partition(".")
            label, _dot, key = rest.partition(".")
            allowed = {"conditions": ("check",), "effects": ("predict", "needed_by")}
            if part not in allowed or key not in allowed[part]:
                found.append(f"{where}: `field` is one of {', '.join(sorted(_SET_SKILL))}, `conditions.<name>.check`, `effects.<name>.predict` or `effects.<name>.needed_by`")
                continue
            item = next((entry for entry in element.get(part) or () if isinstance(entry, dict) and entry.get("name") == label), None)
            if item is None:
                found.append(f"{where}: the skill `{skill}` has no {part[:-1]} `{label}`")
                continue
            item[key] = value
        else:
            found.append(f"{where}: an operation is `register`, `drop` or `set`")
    model["skills"] = skills
    return model, found


# ----------------------------------------------------------------------------------------------- the difference
def difference(frozen: FrozenProgram, copy: Copy, draft: Draft, *, base: Path | None = None, workshop: Workshop | None = None) -> dict[str, Any]:
    """Whether a mechanical copy is the original without the moved statements and with library names for moved names.

    The copy's program with every library name changed back must define the same functions and have the same
    statements at its top level as the original without the moved statements (syntax trees without positions); its
    declaration, expanded against a library with the draft and with names changed back, must be the original's as
    it ran: expanded against the library it was frozen with. (Friday 1.0 compared with the original's as written, in
    which a skill taken from the library is a reference: no unit of such a program could be lifted without the finding.)
    """
    why: list[str] = []
    back = {new: old for old, new in draft.renamed.items()}
    tree = ast.parse(frozen.program)
    moved_names = set(draft.renamed)
    kept = [node for node in tree.body if _is_import(node) or not (skill_package._binds(node) & moved_names) and not _moved_without_binding(node, tree, draft)]
    expected = ast.unparse(ast.Module(body=kept, type_ignores=[])) if kept else ""
    restored, _used = rename(copy.program, back)
    same = skill_package.same_definitions(expected or "pass\n", restored if restored.strip() else "pass\n")
    if not same["same"]:
        why.append(f"program: {json.dumps({key: value for key, value in same.items() if key != 'same' and value})}")
    if frozen.declaration is not None:
        if workshop is None or copy.declaration is None:
            why.append("declaration: the copy has none")
        else:
            where = workshop._scratch_dir("difference")
            try:
                made = workshop.package(where / PACKAGE_DIR, base, [draft])
                expanded, _told = skill_package.expand_declaration(copy.declaration, made["path"])
                skills_back = {draft.name: draft.lifted_from.split(":", 1)[1]} if draft.kind == "skill" and draft.lifted_from else {}
                restored_model = rename_declaration(json.loads(expanded), back, skills_back)
                for element in restored_model.get("skills") or ():
                    if isinstance(element, dict) and element.get("name") in skills_back:
                        element["name"] = skills_back[element["name"]]
                        _drop_identity_instance(element)
                original = json.loads(skill_package.expand_declaration(frozen.declaration, frozen.package)[0])
                if skills_back:  # the lifted skill carries the claims, not the source program's records, and the Host's words of its release (see lift)
                    original = copying.deepcopy(original)
                    original["skills"] = [_in_a_releases_words(element) if isinstance(element, dict) and element.get("name") in set(skills_back.values()) else element
                                          for element in original.get("skills") or ()]
                    for model in (restored_model, original):
                        for element in model.get("skills") or ():
                            if isinstance(element, dict) and element.get("name") in set(skills_back.values()):
                                _drop_source_records(element)
                if restored_model != original:
                    why.append("declaration: expanded and with names changed back, it is not the original")
            except (ValueError, KeyError) as error:
                why.append(f"declaration: {error}")
            finally:
                shutil.rmtree(where, ignore_errors=True)
    return {"same_apart_from_the_moved_code": not why, "why": why, "moved": sorted(moved_names), "renamed": dict(draft.renamed)}


def expanded_declaration(declaration: str, package_dir: Path | str | None, forms: Mapping[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    """The kit's expansion of a declaration against a package; with the forms the task's facts were observed in where the
    caller has them and the kit reads them (a kit that expands the instance of a schema: Friday 1.0.1)."""
    if forms is not None and "forms" in inspect.signature(skill_package.expand_declaration).parameters:
        return skill_package.expand_declaration(declaration, package_dir, forms)
    return skill_package.expand_declaration(declaration, package_dir)


def _drop_identity_instance(element: dict[str, Any]) -> None:
    """The lifted skill as the copy's expansion wrote it, when it is a schema taken with every port wired to the fact of
    its own name and every parameter at its default: its functions then read and predict the facts they read and
    predicted in the original (a port is a name the code reads by; see :mod:`friday_one.curation.schema`), and the two
    keys the expansion added say nothing the original does not. Any other instance stays, and is a difference."""
    from friday_agent import skill_instance as instance

    told, made = element.get(instance.SCHEMA), element.get(instance.WIRED)
    if not isinstance(told, Mapping) or not isinstance(made, Mapping):
        return
    ports = {name: name for name in told.get(instance.PORTS) or {}}
    defaults = {name: (item or {}).get("default") for name, item in (told.get(instance.PARAMETERS) or {}).items()}
    if made.get(instance.PORTS) == ports and (made.get(instance.PARAMETERS) or {}) == defaults:
        del element[instance.SCHEMA], element[instance.WIRED]


def _moved_without_binding(node: ast.stmt, tree: ast.Module, draft: Draft) -> bool:
    """A statement that binds nothing and was moved with the closure (it changes state the closure keeps)."""
    if skill_package._binds(node) or _is_import(node):
        return False
    functions = {item.name for item in tree.body if isinstance(item, ast.FunctionDef)}
    return bool(skill_package._loads(node) & set(draft.renamed)) and not _calls_a_function(node, functions)


# ----------------------------------------------------------------------------------------------- disabling
def disable(draft: Draft, to: Mapping[str, Any] | None = None) -> Draft:
    """The draft as the sensitivity run uses it: a function returns its declared not-ok value or refuses; a skill's
    ``execute`` is a new function that returns ``failed``. The name, the catalog name and every other function stay.

    ``to``: what is in force for the draft's version, ``{"returns": value}`` or ``{"raises": True}``
    (:func:`friday_one.curation.disabled.in_force`; Friday 1.0.1, register N-72); None: what the draft declares itself, as in
    1.0. Given here and not where a draft is read from the code store: an edit carries the draft's own values into the next
    version, and a documented value (``curator.disabled_value: documented``) would become one of them and outlive its
    documentation."""
    if draft.kind == "skill":
        catalog = copying.deepcopy(dict(draft.catalog or {}))
        taken = draft.bound()
        name, number = f"{draft.root}{DISABLED_SUFFIX}", 2
        while name in taken:
            name, number = f"{draft.root}{DISABLED_SUFFIX}_{number}", number + 1
        catalog["execute"] = name
        added = f"\n\ndef {name}(facts, binding):\n    return {{\"status\": \"failed\", \"evidence\": {DISABLED!r}}}\n"
        return dataclasses.replace(draft, source=draft.source.rstrip("\n") + "\n" + added, catalog=catalog, root=name, functions=(*draft.functions, name), disabled=True)
    tree = _parse(draft.source, "the draft")
    node = next((item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == draft.root), None)
    if node is None:
        raise LiftError([f"the draft defines no function `{draft.root}` to disable"])
    not_ok = list((draft.returns or {}).get("not_ok") or ()) if to is None else [to["returns"]] if "returns" in to else []
    body = f"return {_literal(not_ok[0])}" if not_ok else f"raise ValueError({DISABLED!r})"
    bare = copying.deepcopy(node)
    bare.body, bare.decorator_list, bare.returns = [ast.Pass()], [], None
    signature = ast.unparse(ast.fix_missing_locations(bare))
    replacement = signature.rsplit("\n", 1)[0] + f"\n    {body}"
    lines = lines_of(draft.source)
    first = min([node.lineno, *(item.lineno for item in node.decorator_list)])
    text = "".join(lines[: first - 1]) + replacement + "\n" + "".join(lines[int(node.end_lineno):])
    return dataclasses.replace(draft, source=text, disabled=True)


def catalog_control(catalog: Mapping[str, Any] | None) -> dict[str, Any]:
    """A skill's catalog entry as a bundle holds it once the Host has disabled the skill: what the planner reads as code
    (:func:`catalog_code`), without the name of its ``execute``."""
    told = catalog_code(catalog or {})
    told.pop("execute", None)
    return told


def control_part(draft: Draft, to: Mapping[str, Any] | None = None) -> str:
    """A digest of what a run can still enter of ``draft`` once the Host has disabled it (:func:`disable`).

    A disabled function is its signature and the value it returns: nothing of its body, whatever the version. A disabled
    skill loses its ``execute`` and what only ``execute`` reaches; its candidates, conditions, effects and checks, and the
    code they reach, stay for the planner to call. Two versions with the same control part leave the same program behind
    the disabled entry, so one run with the entry disabled says the same of both; where the parts differ, a control of
    one is no control of the other (:func:`friday_one.curation.states.controls_stand`). ``to``: what is in force for the
    draft's version (:func:`disable`), which is not always written in the draft."""
    if draft.kind != "skill":
        off = disable(draft, to)
        stub = [ast.unparse(node) for node in closure(_parse(off.source, "the draft"), [off.root]) if isinstance(node, ast.FunctionDef) and node.name == off.root]
        return hashlib.sha256(json.dumps(["function", stub], sort_keys=True).encode("utf-8")).hexdigest()
    catalog = dict(draft.catalog or {})
    kept = [name for name in skill_functions({key: value for key, value in catalog.items() if key != "execute"})]
    code = sorted(ast.unparse(node) for node in closure(_parse(draft.source, "the draft"), kept))
    return hashlib.sha256(json.dumps(["skill", catalog_control(catalog), code], sort_keys=True).encode("utf-8")).hexdigest()


def _literal(value: Any) -> str:
    """A JSON value written as the literal of the executor's language."""
    if value is None or isinstance(value, bool | int | float | str):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_literal(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_literal(str(key))}: {_literal(item)}" for key, item in value.items()) + "}"
    raise LiftError([f"a declared value is a JSON value, not {type(value).__name__}"])


# ----------------------------------------------------------------------------------------------- the code of drafts and copies
def _content_digest(base: str | None) -> str | None:
    """SHA-256 of a directory's files (each relative path and its bytes), or None for no directory."""
    if base is None:
        return None
    root = Path(base)
    if not root.is_dir():
        return str(base)
    hasher = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        hasher.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return hasher.hexdigest()


class CodeStore:
    """The code of every draft version and every copy, by content, beside the store (``<store>/code/``).

    The store keeps a version by its identity, functions and catalog; the library a later Actor runs is generated from
    the code kept here (:mod:`friday_one.curation.view`), and a gate that resumes finds its copies here. Written once
    per content; a second write of the same content is a no-op.
    """

    def __init__(self, directory: Path | str) -> None:
        self.dir = Path(directory)

    def _write(self, path: Path, value: Any) -> None:
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.tmp")
        temporary.write_text(json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(temporary, path)

    def put_draft(self, draft: Draft, version: str) -> str:
        self._write(self.dir / "versions" / f"{version}.json", {"version": version, **draft.record()})
        return version

    def draft(self, version: str) -> Draft:
        return Draft.from_record(json.loads((self.dir / "versions" / f"{version}.json").read_text(encoding="utf-8")))

    def has_draft(self, version: str) -> bool:
        return (self.dir / "versions" / f"{version}.json").is_file()

    def put_copy(self, copy: Copy) -> str:
        told = copy.record()
        # The base package by its content, not its path: the same copy of a campaign in another directory has the same id.
        named = {**{k: told[k] for k in ("task", "role", "program", "declaration", "drafts")}, "base": _content_digest(told["base"])}
        ident = "C" + hashlib.sha256(json.dumps(named, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        where = self.dir / "copies" / ident
        for name, data in sorted(copy.files.items()):
            path = where / "files" / name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        self._write(where / "copy.json", {"id": ident, **told})
        return ident

    def copy(self, ident: str) -> Copy:
        where = self.dir / "copies" / ident
        told = json.loads((where / "copy.json").read_text(encoding="utf-8"))
        files = {path.name: path.read_bytes() for path in sorted((where / "files").glob("*")) if path.is_file()} if (where / "files").is_dir() else {}
        return Copy(
            task=told["task"], role=told["role"], program=told["program"], declaration=told["declaration"], drafts=tuple(told["drafts"]),
            base=None if told["base"] is None else Path(told["base"]), files=files, removed=tuple(told["removed"]), added=tuple(told["added"]),
            references={key: tuple(value) for key, value in told["references"].items()}, findings=tuple(told["findings"]), notes=tuple(told.get("notes") or ()),
            difference=told["difference"], displaced_lines=int(told["displaced_lines"]), source_bundle=told.get("source_bundle"),
        )


# ----------------------------------------------------------------------------------------------- module-level forms
def _workshop(scratch: Path | str | None, tool_names: Sequence[str], kit: str) -> Workshop:
    return Workshop(scratch if scratch is not None else Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "friday-one-lift", tool_names=tool_names, kit=kit)


def lift(frozen_program: FrozenProgram, unit: Any, *, name: str | None = None, library: Path | None = None, reserved: Iterable[str] = (),
         tool_names: Sequence[str] = (), kit: str = "", scratch: Path | str | None = None) -> tuple[Draft, Copy]:
    """:meth:`Workshop.lift` with a workshop of its own."""
    return _workshop(scratch, tool_names, kit).lift(frozen_program, unit, name=name, library=library, reserved=reserved)


def adapt(frozen_program: FrozenProgram, draft: Draft | Sequence[Draft], patch: Mapping[str, Any] | Sequence[Mapping[str, Any]], *, base: Path | None = None,
          tool_names: Sequence[str] = (), kit: str = "", scratch: Path | str | None = None) -> Copy:
    """:meth:`Workshop.adapt` with a workshop of its own."""
    return _workshop(scratch, tool_names, kit).adapt(frozen_program, draft, patch, base=base)
