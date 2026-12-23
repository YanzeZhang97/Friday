"""The released skill library (framework 0.30.0): the versions of the shared skill package, each kept as published.

The user's instruction of 2026-11-25 (PROJECT.md D70): "Save the initial library as `L0`. ... Save the resulting
library as `L1`. Retaining the original version is a valid outcome", and of a proposal of the Curator: "The host runs
acceptance and source-task regression checks before publishing a new version."

A version is a directory ``<root>/<version>/`` on the host: ``package/`` (the files of the shared package as they
run, with the usage documentation the package itself carries) and ``release.json`` (the host's record: the parent
version, who proposed it and on which records, what the host checked, what it decided, and what each shared skill is
supported by). A version is written once and never changed. A candidate the host does not publish is kept beside the
versions, under ``<root>/candidates/<name>/``, with the decision that kept it out.

Three things are computed here and nowhere judged by a role:

- **the identity of an implementation** (:func:`implementation_sha256`): the entry of a shared skill and the source
  of every function of the package its functions reach. Two versions hold "the same frozen implementation" of a skill
  when this digest is the same, whatever else of the package changed. Framework 0.39.0: a module added beside a skill,
  whose constants nothing of the skill names, is such a change of something else; and a function of a package that is
  no shared skill has an identity by the same rule (:func:`function_sha256`);
- **the evidence level of a skill** (:func:`evidence_levels`): ``validated_across_two_goals`` once the same
  implementation was executed with its predicted effects confirmed in runs of two different goals, each of which met
  its quality requirements by the host's evaluation; ``candidate`` with fewer (the user: "A finding supported by one
  task can remain a candidate. Mark it as validated across two goals once the same frozen implementation has produced
  the expected effect in both and each meets its quality requirements");
- **the decision on a candidate** (:func:`decide`): from the static checks, the paired acceptance and regression
  runs, and whether each added or changed skill produced its expected effect, by criteria fixed before the
  candidate existed.

:func:`skill_trace` reads, from the rows of one public record, what became of each skill: available in the library,
registered by the task's declaration, selected in a plan the planner chose, executed, and verified (executed with
every predicted effect confirmed).
"""

from __future__ import annotations

import ast
import contextlib
import copy
import hashlib
import json
import os
import re
import shutil
import time
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION, read_once, skill_package

RELEASE_FILE = "release.json"
PACKAGE_DIR = "package"
CANDIDATES_DIR = "candidates"
LEVELS = ("candidate", "validated_across_two_goals")
DECISIONS = ("publish", "keep_as_candidate", "reject", "retain")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,39}")


# ----------------------------------------------------------------------------------- digests
def snapshot_sha256(package_dir: Path | str) -> str:
    """The digest of a package directory as it is: every file below it, by its path and its bytes."""
    root = Path(package_dir)
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        digest.update(str(path.relative_to(root)).encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _entry_functions(entry: Mapping[str, Any]) -> list[str]:
    named: list[Any] = [entry.get("candidates"), entry.get("execute"), entry.get("validate")]
    named += [item.get("check") for item in entry.get("conditions") or () if isinstance(item, Mapping)]
    named += [item.get("predict") for item in entry.get("effects") or () if isinstance(item, Mapping)]
    checks = entry.get("checks")
    if isinstance(checks, Mapping):
        named += [checks.get("completion"), checks.get("deviation")]
    return sorted({item for item in named if isinstance(item, str)})


def _plain(node: ast.stmt) -> set[str] | None:
    """The names a statement at the top level of a file binds when it does nothing else: an assignment of a literal to
    names, or a text that stands by itself. None for any other statement: what it does is not read."""
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
        return set()
    if not isinstance(node, ast.Assign) or not all(isinstance(target, ast.Name) for target in node.targets):
        return None
    try:
        ast.literal_eval(node.value)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None
    return {target.id for target in node.targets}  # type: ignore[union-attr]


def _names(node: ast.AST) -> set[str]:
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name)}


# Framework 0.42.2 (the user, 2026-12-04, PROJECT.md D99): which assignments of a literal count for the identity of code in the
# file that holds it. `all` is the rule of 0.39.0 and the default: every one of them. `named`: one counts only when the code
# reached, or a statement that counts, names what it binds, which is the rule 0.39.0 already has for the other files of a
# package. With `all`, a constant added to a file for a new function changed the identity of every function of that file,
# although nothing those functions read had changed. A cycle says in its registration which rule it runs with, and the host
# enters it for the length of a step (:func:`identity_rule`); nothing else changes the rule.
IDENTITY_RULES = ("all", "named")
_OWN_LITERALS = IDENTITY_RULES[0]
# Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "check whether changing a helper reached through an alias can change a shared
# function's behavior while the host still treats it as the same implementation"). It could: a function was reached only when a function
# already reached read its name, so a helper that an entry reaches through a name the file binds at its top level (`counting = helper`, a
# table of functions) was no part of the entry's identity, and a change of that helper alone left the identity as it was. With
# `bound_names` a function that a counted statement names is reached as well, and so is what it reaches. The language a program is written
# in has no other way to a function than a name: it has no `getattr`, `globals`, `eval` or `exec`, no class, and no name or attribute that
# begins with an underscore (the upstream executor's own validation; :func:`friday_agent.isolation.loading.executor_names`). A cycle of the
# fifth version of the harness enters the rule with it; every earlier version tells an identity as it always did.
_BOUND_NAMES = False


@contextlib.contextmanager
def identity_rule(own_literals: str, *, bound_names: bool = False) -> Iterator[None]:
    """For the length of the block, the identity of code counts the assignments of a literal in a function's own file by this rule; with ``bound_names`` it also follows a function through a name a counted statement binds (framework 0.45.0)."""
    global _OWN_LITERALS, _BOUND_NAMES
    if own_literals not in IDENTITY_RULES:
        raise ValueError(f"the rule of an identity is one of {list(IDENTITY_RULES)}, not {own_literals!r}")
    before, _OWN_LITERALS = _OWN_LITERALS, own_literals
    before_names, _BOUND_NAMES = _BOUND_NAMES, bool(bound_names)
    try:
        yield
    finally:
        _OWN_LITERALS = before
        _BOUND_NAMES = before_names


def identity_rule_now() -> str:
    return _OWN_LITERALS


def bound_names_now() -> bool:
    return _BOUND_NAMES


def _identity_anew(package_dir: Path | str, roots: Sequence[str]) -> tuple[dict[str, str], list[str], dict[str, Any]]:
    """What the identity of code of a package covers, from the functions it starts at (``roots``). Static.

    Returns the source of every function reached (a function is reached when a function already reached reads its
    name), the statements at the top level of the package that count, and what a reader should review.

    Which statements count (framework 0.39.0). Every statement that is not a function, of every file that holds a
    function reached: a changed constant of such a file is a changed implementation. Of a file that holds no function
    reached, a statement is left out only when it is an assignment of a literal to names that neither the functions
    reached nor a counted statement names; a statement that binds such a name counts (``depends_on``), and so does
    every statement that is anything else than an assignment of a literal (``uncertain``: what it does to the rest of
    the package is not read, so it is not assumed to do nothing). Until 0.39.0 every statement of every file counted,
    so that a module added beside a skill changed the identity of the skill although nothing the skill runs had
    changed. For a package in which every file holds a function reached, the two rules give the same statements.
    """
    functions: dict[str, ast.FunctionDef] = {}
    where: dict[str, str] = {}
    statements: dict[str, list[ast.stmt]] = {}
    for file in skill_package.load_package(package_dir).files:
        statements[file.path] = []
        for node in ast.parse(file.text).body:
            if isinstance(node, ast.FunctionDef):
                if node.name not in functions:
                    functions[node.name], where[node.name] = node, file.path
            else:
                statements[file.path].append(node)
    reached: dict[str, str] = {}

    def reach(names: Sequence[str]) -> None:
        waiting = [name for name in names if name in functions]
        while waiting:
            name = waiting.pop()
            if name in reached:
                continue
            reached[name] = ast.dump(functions[name])
            waiting += [node.id for node in ast.walk(functions[name]) if isinstance(node, ast.Name) and node.id in functions and node.id not in reached]

    reach(roots)
    # With the rule `named` (framework 0.42.2) an assignment of a literal to names in a file that holds a function reached is
    # weighed like one of any other file: it counts when what it binds is named. Every other statement of such a file counts.
    weighed = (lambda node: bool(_plain(node))) if _OWN_LITERALS == "named" else (lambda node: False)
    through: set[str] = set()
    while True:
        home = {where[name] for name in reached}
        counted: list[tuple[str, ast.stmt]] = [(path, node) for path, nodes in statements.items() if path in home for node in nodes if not weighed(node)]
        needed: set[str] = set()
        for name in reached:
            needed |= _names(functions[name])
        for _path, node in counted:
            needed |= _names(node)
        review: list[dict[str, Any]] = []
        left = [(path, node) for path, nodes in statements.items() for node in nodes if path not in home or weighed(node)]
        changed = True
        while changed:
            changed = False
            for item in list(left):
                path, node = item
                bound = _plain(node)
                if bound is not None and not (bound & needed):
                    continue
                if path not in home:
                    review.append({"file": path, "line": node.lineno, "kind": "uncertain" if bound is None else "depends_on",
                                   "why": "a statement that is not an assignment of a literal to names: what it does to the rest of the package is not read" if bound is None
                                   else f"it binds {', '.join(sorted(bound & needed))}, which the code reached names"})
                left.remove(item)
                counted.append(item)
                needed |= _names(node)
                changed = True
        # Framework 0.45.0: a function that a counted statement names is reached through the name that statement binds (`counting = helper`,
        # a table of functions), and what it reaches with it. The statements are then counted anew, until nothing more is reached.
        more = sorted({name for _path, node in counted for name in _names(node) if name in functions and name not in reached}) if _BOUND_NAMES else []
        if not more:
            break
        through |= set(more)
        reach(more)
    told = {
        "files_with_a_function_reached": sorted(home), "files_with_none": sorted(set(statements) - home),
        "statements_counted": len(counted), "statements_left_out": len(left), "left_out_by_file": {path: sum(1 for other, _node in left if other == path) for path in sorted(set(statements) - home)},
        **({"rule_for_literals_of_a_function_s_own_file": "named", "left_out_of_files_with_a_function_reached": {path: sum(1 for other, _node in left if other == path) for path in sorted(home) if any(other == path for other, _node in left)}} if _OWN_LITERALS == "named" else {}),
        "counted_from_files_with_no_function_reached": sorted(review, key=lambda item: (item["file"], item["line"])),
        # A function a counted statement names and no function reached reads (a table of functions, say) is not followed: its
        # source is no part of the identity. The rule has been so since framework 0.30.0; it is told here for a reader.
        "functions_named_by_a_counted_statement_and_not_reached": sorted({name for _path, node in counted for name in _names(node) if name in functions and name not in reached}),
        # Framework 0.45.0, with `bound_names`: the functions that were reached through a name a counted statement binds, and so are part of the identity.
        **({"functions_reached_through_a_counted_statement": sorted(through)} if _BOUND_NAMES else {}),
    }
    return dict(sorted(reached.items())), sorted(ast.dump(node) for _path, node in counted), told


def _implementation_sha256_anew(package_dir: Path | str, skill: str) -> str:
    """The identity of the implementation of one shared skill of a package. Static: nothing is run.

    It covers the entry of the skill in the package's ``skill_model.json``, the source of every function of the
    package reached from the functions the entry names (a function is reached when a function already reached reads
    its name), and the statements at the top level of the package that are not functions and that the skill depends
    on or may depend on (:func:`_identity`: all of them in a file that holds a function reached, so that a changed
    constant is a changed implementation). Comments and layout are not part of it. ``KeyError`` when the package
    shares no skill of that name.
    """
    entry = skill_package.shared_entries(package_dir)[skill]
    reached, top, _review = _identity_anew(package_dir, _entry_functions(entry))
    told = {"entry": entry, "functions": reached, "top_level": top}
    return hashlib.sha256(json.dumps(told, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _package_functions_anew(package_dir: Path | str) -> dict[str, dict[str, str]]:
    """Every function a package defines at the top level of a file, with the file that holds it and that file's digest."""
    found: dict[str, dict[str, str]] = {}
    for file in skill_package.load_package(package_dir).files:
        for node in ast.parse(file.text).body:
            if isinstance(node, ast.FunctionDef) and node.name not in found:
                found[node.name] = {"file": file.path, "file_sha256": file.sha256}
    return found


def _function_sha256_anew(package_dir: Path | str, function: str) -> str:
    """The identity of one function of a package that is no shared skill (framework 0.39.0). Static.

    The same rule as for a shared skill, begun at the function itself: its source, the source of every function of
    the package it reaches, and the statements at the top level that count for them. ``KeyError`` when the package
    defines no function of that name.
    """
    if function not in _package_functions_anew(package_dir):
        raise KeyError(function)
    reached, top, _review = _identity_anew(package_dir, [function])
    told = {"function": function, "functions": reached, "top_level": top}
    return hashlib.sha256(json.dumps(told, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def dependencies(package_dir: Path | str, name: str) -> dict[str, Any]:
    """What the identity of a shared skill, or of a function, of a package rests on, for a reader to review (:func:`_identity`)."""
    entries = skill_package.shared_entries(package_dir)
    roots = _entry_functions(entries[name]) if name in entries else [name]
    if name not in entries and name not in package_functions(package_dir):
        raise KeyError(name)
    reached, _top, told = _identity(package_dir, roots)
    return {"name": name, "is": "shared_skill" if name in entries else "function", "functions_reached": len(reached), **told}


def entry_identity(package_dir: Path | str, name: str) -> str:
    """The identity of the code of one entry of a package, a shared skill or a function (framework 0.42.0); ``KeyError`` when it holds neither."""
    if name in skill_package.shared_entries(package_dir):
        return implementation_sha256(package_dir, name)
    return function_sha256(package_dir, name)


def reaches(package_dir: Path | str, name: str) -> list[str]:
    """The functions of a package that one entry of it reaches, itself included when it is a function (framework 0.42.0). Static."""
    entries = skill_package.shared_entries(package_dir)
    if name not in entries and name not in package_functions(package_dir):
        raise KeyError(name)
    reached, _top, _told = _identity(package_dir, _entry_functions(entries[name]) if name in entries else [name])
    return sorted(reached)


# Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114): "For older records, a static scan that misses a possible call is insufficient
# evidence of non-execution or unchanged dependencies." A name of these in a source means that the source may reach a name it does not
# write out, so that no reading of it can list what it reaches.
DYNAMIC_NAMES = frozenset({"globals", "locals", "vars", "dir", "eval", "exec", "compile", "getattr", "setattr", "delattr", "__dict__", "__globals__", "__builtins__", "__import__", "__getattribute__", "f_globals", "f_locals"})


def _identifiers_in_anew(program: str) -> set[str]:
    """Every identifier a program's source holds: what it reads, binds, defines or calls, an argument, an attribute, a keyword of a call, an imported name. Static.

    No text is among them (framework 0.53.0). A text that spells a name is a value: a key a program keeps a number
    under, a word it compares with. It reaches a name only through one of the identifiers of :data:`DYNAMIC_NAMES`,
    and a source that holds such an identifier is read as reaching everything, by that identifier.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(program)):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.keyword | ast.arg) and node.arg:
            found.add(node.arg)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            found.add(node.name)
        elif isinstance(node, ast.alias):
            found |= {node.name.split(".")[0], *([node.asname] if node.asname else [])}
    return found


def _named_in_anew(program: str, declaration: Any = None) -> set[str]:
    """Every name a program's source holds, however it uses it, and every text of its declaration. Static.

    An identifier that is read, bound, defined or called, an argument, an attribute, a keyword of a call, and a text that could be a name.
    A function that is reached through another name (``check = f`` and then ``check(x)``), kept in a list, passed on
    or looked up by a text is named somewhere in the source that does so: this reads names, and no call.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(program)):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.keyword | ast.arg) and node.arg:
            found.add(node.arg)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            found.add(node.name)      # a definition of the same name stands in the place of the package's for everything loaded with it
        elif isinstance(node, ast.alias):
            found |= {node.name.split(".")[0], *([node.asname] if node.asname else [])}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.isidentifier():
            found.add(node.value)

    def texts(value: Any) -> None:
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, Mapping):
            for key, item in value.items():
                texts(key)
                texts(item)
        elif isinstance(value, list | tuple):
            for item in value:
                texts(item)

    texts(declaration)
    return found


def _may_take_anew(package_dir: Path | str, program: str, declaration: Any = None) -> dict[str, str]:
    """What a program may take from a package, by name, each with the identity of its code in that package (framework 0.44.0). Static, and on the safe side.

    A function or a shared skill of the package is taken when the program's source or its declaration names it
    (:func:`named_in`), whether or not a call by that name is found; its identity covers what it reaches inside
    the package (:func:`entry_identity`). A name the package binds at the top level of a file to something else is
    taken the same way, with the statements that bind it. A source that holds one of :data:`DYNAMIC_NAMES` as an
    identifier (:func:`identifiers_in`) may reach any of them, and takes them all. Framework 0.53.0: a text that
    spells such a name is no use of it. 0.44.0 read the texts too, so a program that keeps a value under a key
    spelled like one of them was read as taking every name of the library, every addition to the library stood as a
    change behind that program, and none of its runs made a start eligible afterwards. A text that spells a name of
    the package still takes that name, as before. A statement at the top level of a file that is neither a function nor an
    assignment of a literal runs when the package is loaded, whoever names what: all such statements count, under
    one key. Two packages in which this is the same put the same code behind the program; an addition that the
    program does not name leaves it as it was. What is not here the program cannot reach by a name.
    """
    names = _named_in_anew(program, declaration)
    functions, shared = _package_functions_anew(package_dir), skill_package.shared_entries(package_dir)
    bound: dict[str, list[str]] = {}
    at_load: list[str] = []
    for file in skill_package.load_package(package_dir).files:
        for node in ast.parse(file.text).body:
            if isinstance(node, ast.FunctionDef):
                continue
            plain = _plain(node)
            if plain is None:
                at_load.append(ast.dump(node))
                plain = {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)} | ({node.name} if isinstance(node, ast.AsyncFunctionDef | ast.ClassDef) else set())
            for name in plain:
                bound.setdefault(name, []).append(ast.dump(node))
    everything = bool(_identifiers_in_anew(program) & DYNAMIC_NAMES)
    digest = lambda dumped: hashlib.sha256(json.dumps(dumped, ensure_ascii=False).encode("utf-8")).hexdigest()  # noqa: E731
    told = {name: _entry_identity_anew(package_dir, name) for name in sorted({*functions, *shared}) if everything or name in names}
    told.update({f"{name} (a name the package binds)": digest(dumped) for name, dumped in sorted(bound.items()) if (everything or name in names) and name not in told})
    if at_load:
        told["(statements that run when the package is loaded)"] = digest(sorted(at_load))
    return told


def implementations(package_dir: Path | str) -> dict[str, str]:
    """:func:`implementation_sha256` of every skill the package shares, by the name of the skill."""
    return {name: implementation_sha256(package_dir, name) for name in sorted(skill_package.shared_entries(package_dir))}


def same_code(first_dir: Path | str, second_dir: Path | str) -> bool:
    """Whether two packages run the same frozen implementation: the same files of code, byte for byte, and the same
    entry for every shared skill. What may still differ is what a package says of its skills (``README.md`` and the
    ``notes`` of ``skill_model.json``, which are part of no entry)."""
    first, second = (skill_package.load_package(directory) for directory in (first_dir, second_dir))
    code = [{file.path: hashlib.sha256(file.text.encode("utf-8")).hexdigest() for file in package.files} for package in (first, second)]
    return code[0] == code[1] and skill_package.shared_entries(first_dir) == skill_package.shared_entries(second_dir)


# ----------------------------------------------------------------------------------- the same readings, each file read once (framework 0.59.2)
# The functions above whose names end in ``_anew`` are the rule as 0.39.0 to 0.53.0 wrote it: each loads the package and parses its files when it is
# called. They stay as they are, and they are what the functions below are held to. A step of the host asks them thousands of times about the
# same few packages (0.59.1, one workspace of a Curator at the fifteenth task of a campaign: 13,141 loads of a package and 26,790 parsings of
# the library's file, 484 of the step's 873 seconds). Below, a package is loaded once while its directory stands as it was read
# (:mod:`friday_agent.read_once`), a file is parsed once for the bytes it holds, and what was computed of a package is kept under the paths and
# the digests of its files, in their order, with the rule of the identity it was computed under. Every public function returns what its
# ``_anew`` twin returns and raises what it raises; with ``FRIDAY_READ_ONCE=0`` the twin itself runs, and with ``FRIDAY_READ_ONCE=check`` both
# run and a difference is an error. Nothing is kept between two processes.


class _Top:
    """One statement at the top level of a file of a package, with what the readings of this module take of it. It is told from every other by itself, as a node of a syntax tree is."""

    __slots__ = ("function", "_dump", "_node", "names", "ids", "plain", "lineno", "binds")

    def __init__(self, node: ast.stmt) -> None:
        self.function: str | None = node.name if isinstance(node, ast.FunctionDef) else None
        # The statement written out (``ast.dump``). One that cannot be written out (an expression nested deeper than the interpreter follows)
        # is kept as it is, and asking for it raises what writing it out raises, where the rule as it was written would have raised it.
        self._node: ast.stmt | None = None
        try:
            self._dump: str | None = ast.dump(node)
        except Exception:  # noqa: BLE001
            self._dump, self._node = None, node
        walked = [item.id for item in ast.walk(node) if isinstance(item, ast.Name)]
        self.names: frozenset[str] = frozenset(walked)                 # :func:`_names`
        self.ids: tuple[str, ...] = tuple(walked)                       # the same, in the order a walk of the node meets them
        self.lineno: int = node.lineno
        self.plain: frozenset[str] | None = None
        self.binds: frozenset[str] = frozenset()
        if self.function is None:
            plain = _plain(node)
            self.plain = None if plain is None else frozenset(plain)
            # What :func:`may_take` reads a statement that is no assignment of a literal as binding.
            self.binds = frozenset({item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)} | ({node.name} if isinstance(node, ast.AsyncFunctionDef | ast.ClassDef) else set()))

    @property
    def dump(self) -> str:
        return self._dump if self._dump is not None else ast.dump(self._node)  # type: ignore[arg-type]


class _Static:
    """What is read of the files of one package without running anything: its functions, where each is defined, its other statements, and what was computed from them."""

    def __init__(self, package: skill_package.Package) -> None:
        self.functions: dict[str, _Top] = {}
        self.where: dict[str, str] = {}
        self.file_sha256: dict[str, str] = {file.path: file.sha256 for file in package.files}
        self.statements: dict[str, list[_Top]] = {}
        for file in package.files:
            self.statements[file.path] = []
            for top in _tops(file):
                if top.function is not None:
                    if top.function not in self.functions:
                        self.functions[top.function], self.where[top.function] = top, file.path
                else:
                    self.statements[file.path].append(top)
        self.identities: dict[tuple[Any, ...], tuple[dict[str, str], list[str], dict[str, Any]]] = {}
        self.digests: dict[tuple[Any, ...], str] = {}

    def identity(self, roots: Sequence[str]) -> tuple[dict[str, str], list[str], dict[str, Any]]:
        """:func:`_identity_anew`, of the statements as they were read once. The steps are the same, in the same order."""
        key = (tuple(roots), _OWN_LITERALS, _BOUND_NAMES)
        if key not in self.identities:
            self.identities[key] = self._identity(roots)
        reached, top, told = self.identities[key]
        return dict(reached), list(top), copy.deepcopy(told)

    def _identity(self, roots: Sequence[str]) -> tuple[dict[str, str], list[str], dict[str, Any]]:
        functions, where, statements = self.functions, self.where, self.statements
        reached: dict[str, str] = {}

        def reach(names: Sequence[str]) -> None:
            waiting = [name for name in names if name in functions]
            while waiting:
                name = waiting.pop()
                if name in reached:
                    continue
                reached[name] = functions[name].dump
                waiting += [item for item in functions[name].ids if item in functions and item not in reached]

        reach(roots)
        weighed = (lambda node: bool(node.plain)) if _OWN_LITERALS == "named" else (lambda node: False)
        through: set[str] = set()
        while True:
            home = {where[name] for name in reached}
            counted: list[tuple[str, _Top]] = [(path, node) for path, nodes in statements.items() if path in home for node in nodes if not weighed(node)]
            needed: set[str] = set()
            for name in reached:
                needed |= functions[name].names
            for _path, node in counted:
                needed |= node.names
            review: list[dict[str, Any]] = []
            left = [(path, node) for path, nodes in statements.items() for node in nodes if path not in home or weighed(node)]
            changed = True
            while changed:
                changed = False
                for item in list(left):
                    path, node = item
                    bound = node.plain
                    if bound is not None and not (bound & needed):
                        continue
                    if path not in home:
                        review.append({"file": path, "line": node.lineno, "kind": "uncertain" if bound is None else "depends_on",
                                       "why": "a statement that is not an assignment of a literal to names: what it does to the rest of the package is not read" if bound is None
                                       else f"it binds {', '.join(sorted(bound & needed))}, which the code reached names"})
                    left.remove(item)
                    counted.append(item)
                    needed |= node.names
                    changed = True
            more = sorted({name for _path, node in counted for name in node.names if name in functions and name not in reached}) if _BOUND_NAMES else []
            if not more:
                break
            through |= set(more)
            reach(more)
        told = {
            "files_with_a_function_reached": sorted(home), "files_with_none": sorted(set(statements) - home),
            "statements_counted": len(counted), "statements_left_out": len(left), "left_out_by_file": {path: sum(1 for other, _node in left if other == path) for path in sorted(set(statements) - home)},
            **({"rule_for_literals_of_a_function_s_own_file": "named", "left_out_of_files_with_a_function_reached": {path: sum(1 for other, _node in left if other == path) for path in sorted(home) if any(other == path for other, _node in left)}} if _OWN_LITERALS == "named" else {}),
            "counted_from_files_with_no_function_reached": sorted(review, key=lambda item: (item["file"], item["line"])),
            "functions_named_by_a_counted_statement_and_not_reached": sorted({name for _path, node in counted for name in node.names if name in functions and name not in reached}),
            **({"functions_reached_through_a_counted_statement": sorted(through)} if _BOUND_NAMES else {}),
        }
        return dict(sorted(reached.items())), sorted(node.dump for _path, node in counted), told


_PACKAGES = read_once.Kept()                                # by the directory of a package: the package as :func:`friday_agent.skill_package.load_package` read it
_TOPS: dict[str, list[_Top]] = {}                           # by the digest of a file's bytes: its statements at the top level
_STATICS: dict[tuple[tuple[str, str], ...], _Static] = {}   # by the files of a package, each by its path and its digest, in their order
_SOURCES: dict[str, tuple[frozenset[str], frozenset[str]]] = {}   # by the digest of a program's source: what :func:`named_in` and :func:`identifiers_in` find in it


def _tops(file: skill_package.PackageFile) -> list[_Top]:
    if file.sha256 not in _TOPS:
        _TOPS[file.sha256] = [_Top(node) for node in ast.parse(file.text).body]
    return _TOPS[file.sha256]


def _static(package_dir: Path | str) -> _Static:
    """The package of a directory, loaded as :func:`friday_agent.skill_package.load_package` loads it (and refused as it refuses it), with what is read of its files."""
    directory = os.fspath(package_dir)
    package = _PACKAGES.get(directory, lambda: read_once.directory_signature(directory), lambda: skill_package.load_package(directory))
    key = tuple((file.path, file.sha256) for file in package.files)
    if key not in _STATICS:
        _STATICS[key] = _Static(package)
    return _STATICS[key]


def _held(what: str, once: Any, anew: Any) -> Any:
    if once != anew:
        raise read_once.Stale(f"{what}: what was computed from files read once is not what the rule computes when it reads them anew")
    return once


def _identity(package_dir: Path | str, roots: Sequence[str]) -> tuple[dict[str, str], list[str], dict[str, Any]]:
    """What the identity of code of a package covers, from the functions it starts at (:func:`_identity_anew`, which says the rule)."""
    if read_once.OFF:
        return _identity_anew(package_dir, roots)
    told = _static(package_dir).identity(roots)
    return _held("_identity", told, _identity_anew(package_dir, roots)) if read_once.CHECK else told


def implementation_sha256(package_dir: Path | str, skill: str) -> str:
    """The identity of the implementation of one shared skill of a package. Static: nothing is run.

    It covers the entry of the skill in the package's ``skill_model.json``, the source of every function of the
    package reached from the functions the entry names (a function is reached when a function already reached reads
    its name), and the statements at the top level of the package that are not functions and that the skill depends
    on or may depend on (:func:`_identity_anew`: all of them in a file that holds a function reached, so that a
    changed constant is a changed implementation). Comments and layout are not part of it. ``KeyError`` when the
    package shares no skill of that name.
    """
    if read_once.OFF:
        return _implementation_sha256_anew(package_dir, skill)
    entry = skill_package.shared_entries(package_dir)[skill]
    roots = _entry_functions(entry)       # before the package is loaded, as the rule has it: what an entry that cannot be read raises comes first
    static = _static(package_dir)
    key = ("implementation", json.dumps(entry, sort_keys=True, ensure_ascii=False), _OWN_LITERALS, _BOUND_NAMES)
    if key not in static.digests:
        reached, top, _review = static.identity(roots)
        told = {"entry": entry, "functions": reached, "top_level": top}
        static.digests[key] = hashlib.sha256(json.dumps(told, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return _held("implementation_sha256", static.digests[key], _implementation_sha256_anew(package_dir, skill)) if read_once.CHECK else static.digests[key]


def package_functions(package_dir: Path | str) -> dict[str, dict[str, str]]:
    """Every function a package defines at the top level of a file, with the file that holds it and that file's digest."""
    if read_once.OFF:
        return _package_functions_anew(package_dir)
    static = _static(package_dir)
    found = {name: {"file": static.where[name], "file_sha256": static.file_sha256[static.where[name]]} for name in static.functions}
    return _held("package_functions", found, _package_functions_anew(package_dir)) if read_once.CHECK else found


def function_sha256(package_dir: Path | str, function: str) -> str:
    """The identity of one function of a package that is no shared skill (framework 0.39.0). Static.

    The same rule as for a shared skill, begun at the function itself: its source, the source of every function of
    the package it reaches, and the statements at the top level that count for them. ``KeyError`` when the package
    defines no function of that name.
    """
    if read_once.OFF:
        return _function_sha256_anew(package_dir, function)
    static = _static(package_dir)
    if function not in static.functions:
        raise KeyError(function)
    key = ("function", function, _OWN_LITERALS, _BOUND_NAMES)
    if key not in static.digests:
        reached, top, _review = static.identity([function])
        told = {"function": function, "functions": reached, "top_level": top}
        static.digests[key] = hashlib.sha256(json.dumps(told, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return _held("function_sha256", static.digests[key], _function_sha256_anew(package_dir, function)) if read_once.CHECK else static.digests[key]


def _source(program: str) -> tuple[frozenset[str], frozenset[str]]:
    """What :func:`_named_in_anew` (without a declaration) and :func:`_identifiers_in_anew` find in a program's source, by the digest of the source."""
    key = hashlib.sha256(program.encode("utf-8", "surrogatepass")).hexdigest()
    if key not in _SOURCES:
        _SOURCES[key] = (frozenset(_named_in_anew(program)), frozenset(_identifiers_in_anew(program)))
    return _SOURCES[key]


def identifiers_in(program: str) -> set[str]:
    """Every identifier a program's source holds: what it reads, binds, defines or calls, an argument, an attribute, a keyword of a call, an imported name. Static.

    No text is among them (framework 0.53.0). A text that spells a name is a value: a key a program keeps a number
    under, a word it compares with. It reaches a name only through one of the identifiers of :data:`DYNAMIC_NAMES`,
    and a source that holds such an identifier is read as reaching everything, by that identifier.
    """
    if read_once.OFF or not isinstance(program, str):
        return _identifiers_in_anew(program)
    found = set(_source(program)[1])
    return _held("identifiers_in", found, _identifiers_in_anew(program)) if read_once.CHECK else found


def named_in(program: str, declaration: Any = None) -> set[str]:
    """Every name a program's source holds, however it uses it, and every text of its declaration. Static.

    An identifier that is read, bound, defined or called, an argument, an attribute, a keyword of a call, and a text that could be a name.
    A function that is reached through another name (``check = f`` and then ``check(x)``), kept in a list, passed on
    or looked up by a text is named somewhere in the source that does so: this reads names, and no call.
    """
    if read_once.OFF or not isinstance(program, str):
        return _named_in_anew(program, declaration)
    found = set(_source(program)[0])

    def texts(value: Any) -> None:
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, Mapping):
            for key, item in value.items():
                texts(key)
                texts(item)
        elif isinstance(value, list | tuple):
            for item in value:
                texts(item)

    texts(declaration)
    return _held("named_in", found, _named_in_anew(program, declaration)) if read_once.CHECK else found


def _entry_identity_anew(package_dir: Path | str, name: str) -> str:
    if name in skill_package.shared_entries(package_dir):
        return _implementation_sha256_anew(package_dir, name)
    return _function_sha256_anew(package_dir, name)


def may_take(package_dir: Path | str, program: str, declaration: Any = None) -> dict[str, str]:
    """What a program may take from a package, by name, each with the identity of its code in that package (framework 0.44.0). Static, and on the safe side.

    A function or a shared skill of the package is taken when the program's source or its declaration names it
    (:func:`named_in`), whether or not a call by that name is found; its identity covers what it reaches inside
    the package (:func:`entry_identity`). A name the package binds at the top level of a file to something else is
    taken the same way, with the statements that bind it. A source that holds one of :data:`DYNAMIC_NAMES` as an
    identifier (:func:`identifiers_in`) may reach any of them, and takes them all. Framework 0.53.0: a text that
    spells such a name is no use of it. 0.44.0 read the texts too, so a program that keeps a value under a key
    spelled like one of them was read as taking every name of the library, every addition to the library stood as a
    change behind that program, and none of its runs made a start eligible afterwards. A text that spells a name of
    the package still takes that name, as before. A statement at the top level of a file that is neither a function nor an
    assignment of a literal runs when the package is loaded, whoever names what: all such statements count, under
    one key. Two packages in which this is the same put the same code behind the program; an addition that the
    program does not name leaves it as it was. What is not here the program cannot reach by a name.
    (:func:`_may_take_anew` is the rule as it was written; this reads the package once.)
    """
    if read_once.OFF or not isinstance(program, str):
        return _may_take_anew(package_dir, program, declaration)
    names = named_in(program, declaration)
    functions, shared = package_functions(package_dir), skill_package.shared_entries(package_dir)
    static = _static(package_dir)
    bound: dict[str, list[str]] = {}
    at_load: list[str] = []
    for nodes in static.statements.values():
        for node in nodes:
            plain = node.plain
            if plain is None:
                at_load.append(node.dump)
                plain = node.binds
            for name in plain:
                bound.setdefault(name, []).append(node.dump)
    everything = bool(identifiers_in(program) & DYNAMIC_NAMES)
    digest = lambda dumped: hashlib.sha256(json.dumps(dumped, ensure_ascii=False).encode("utf-8")).hexdigest()  # noqa: E731
    told = {name: entry_identity(package_dir, name) for name in sorted({*functions, *shared}) if everything or name in names}
    told.update({f"{name} (a name the package binds)": digest(dumped) for name, dumped in sorted(bound.items()) if (everything or name in names) and name not in told})
    if at_load:
        told["(statements that run when the package is loaded)"] = digest(sorted(at_load))
    return _held("may_take", told, _may_take_anew(package_dir, program, declaration)) if read_once.CHECK else told


# ----------------------------------------------------------------------------------- the trace of one record
def skill_trace(rows: Sequence[Mapping[str, Any]], *, available: Sequence[str], registered: Sequence[str]) -> dict[str, dict[str, Any]]:
    """What became of each skill in one episode, from the rows of its public record.

    ``available`` are the skills the library shares; ``registered`` the shared skills the task's declaration took
    (:func:`friday_agent.skill_package.expand_declaration`). Read from the planner's rows: ``selected`` counts the
    chosen plans a skill is a step of, ``executed`` the steps the planner closed for it, ``done`` those whose
    execution ended ``done``, and ``verified`` those that ended ``done`` with every predicted effect confirmed (the
    planner's judgement ``as_predicted``). A skill of the task's own that was executed is listed too, as neither
    available nor registered.
    """
    found: dict[str, dict[str, Any]] = {
        name: {"available": True, "registered": name in registered, "selected": 0, "executed": 0, "done": 0, "verified": 0}
        for name in sorted(available)
    }

    def of(name: str) -> dict[str, Any]:
        return found.setdefault(name, {"available": False, "registered": name in registered, "selected": 0, "executed": 0, "done": 0, "verified": 0})

    for row in rows:
        told = row.get("planner") if row.get("event") == "skill_search" else None
        if not isinstance(told, Mapping):
            continue
        if told.get("kind") == "search" and isinstance(told.get("chosen"), Mapping):
            for name in sorted({step.get("skill") for step in told["chosen"].get("steps") or () if isinstance(step.get("skill"), str)}):
                of(name)["selected"] += 1
        elif told.get("kind") == "step" and isinstance(told.get("skill"), str):
            entry = of(told["skill"])
            entry["executed"] += 1
            done = (told.get("execution") or {}).get("status") == "done"
            entry["done"] += int(done)
            entry["verified"] += int(done and told.get("judgement") == "as_predicted")
    return found


# ----------------------------------------------------------------------------------- evidence levels
def evidence_levels(current: Mapping[str, str], uses: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """The evidence level of each shared skill of a version, from the uses the host has on record.

    ``current`` gives the implementation digest of each skill of the version (:func:`implementations`). A use is one
    run: ``skill``, ``implementation`` (the digest of what ran), ``goal`` (the instruction of the task), ``record``
    (the name of its public record), ``verified`` (the skill was executed and ended done with its predicted effects
    confirmed, :func:`skill_trace`) and ``quality_met`` (the run met the quality requirements of its task by the
    host's evaluation). Only uses of the same implementation count. A goal supports a skill when at least one of its
    runs has both ``verified`` and ``quality_met``.
    """
    told: dict[str, dict[str, Any]] = {}
    for skill, digest in sorted(current.items()):
        same = [use for use in uses if use.get("skill") == skill and use.get("implementation") == digest]
        goals: dict[str, list[str]] = {}
        for use in same:
            if use.get("verified") and use.get("quality_met"):
                goals.setdefault(str(use["goal"]), []).append(str(use["record"]))
        told[skill] = {
            "implementation_sha256": digest,
            "level": LEVELS[1] if len(goals) >= 2 else LEVELS[0],
            "supported_by": {goal: sorted(records) for goal, records in sorted(goals.items())},
            "runs_of_this_implementation": len(same),
            "runs_of_another_implementation": sum(1 for use in uses if use.get("skill") == skill and use.get("implementation") != digest),
        }
    return told


# ----------------------------------------------------------------------------------- the decision on a candidate
def decide(
    *,
    identical: bool,
    static_refusals: Sequence[str],
    acceptance: Sequence[Mapping[str, Any]],
    regression: Sequence[Mapping[str, Any]],
    effects: Mapping[str, Sequence[str]],
    required: Sequence[Mapping[str, Any]] = (),
    unsupported: Sequence[str] = (),
    documentation_only: bool = False,
) -> dict[str, Any]:
    """What becomes of a candidate version, by criteria fixed before it existed.

    ``identical``: the candidate's package is byte for byte the parent's (the Curator retained it). ``acceptance``
    (runs of the task the change comes from) and ``regression`` (runs of every task that uses the library) are
    paired runs, each ``{"task", "start", "parent_ok", "candidate_ok"}``, where ``ok`` is the registered primary
    outcome of the run (goal reached with objects protected throughout); ``candidate_ok`` is None for a run that was
    not made, and ``parent_ok`` is None where the parent version has no way to run the task. ``effects`` gives, for
    each shared skill the proposal adds, changes or splits off, the acceptance runs of the candidate in which that
    skill was executed with its predicted effects confirmed and the run met its primary outcome.

    - ``retain``: the candidate is the parent; nothing is published and nothing has to be run.
    - ``reject``: a static check refuses it, or a run of the candidate fails where the parent's passed (acceptance
      or regression: a candidate that loses a run is rejected).
    - ``keep_as_candidate``: nothing was lost, but a run is missing, or a skill the proposal adds or changes
      produced its expected effect in no acceptance run that met its primary outcome.
    - ``publish``: no refusal, no run lost, no run missing, and every added or changed skill produced its expected
      effect in at least one acceptance run that met its primary outcome. A run that both versions fail is told in
      the record and does not decide.

    Since framework 0.31.0 a changed package is never published on nothing. ``required`` are the comparisons
    registered before the candidate existed, each ``{"kind": "acceptance" or "regression", "task", "start"}``: one
    that is not among the runs, or whose candidate's or parent's side has no valid run, keeps the package a
    candidate. A pair whose parent's side should exist and does not (no run, or a run that is not valid) carries
    ``parent_missing``; ``parent_ok`` None without it still means that the parent version has no way to run the
    task. A changed package with no acceptance and no regression pair at all is kept as a candidate.
    ``unsupported`` are the claims of scope the records the proposal cites do not support
    (:func:`friday_agent.learning_cycle.scope_results`): any of them keeps the package a candidate.
    ``documentation_only``: every file of code and every entry of the candidate is the parent's, so that the same
    frozen implementation runs (a matching digest of the code establishes provenance); what differs is what the
    package says a skill holds for. No run is asked of such a candidate: it is published when it states at least
    one claim of scope and the records support every one.
    """
    if identical:
        return {"decision": "retain", "reasons": ["the candidate is the parent version, byte for byte"]}
    reasons: list[str] = [f"static check: {text}" for text in static_refusals]
    for kind, runs in (("acceptance", acceptance), ("regression", regression)):
        reasons += [
            f"{kind}: task {run['task']}, start {run['start']}: the parent version met the primary outcome and the candidate did not"
            for run in runs
            if run.get("parent_ok") and run.get("candidate_ok") is False
        ]
    if reasons:
        return {"decision": "reject", "reasons": reasons}
    reasons = [f"claim of scope not supported by the records it cites: {text}" for text in unsupported]
    if documentation_only:
        if reasons:
            return {"decision": "keep_as_candidate", "reasons": reasons}
        return {"decision": "publish", "reasons": ["no static refusal; the code and the entries are the parent version's (the same frozen implementation); every claim of scope is supported by the records it cites"]}
    if not acceptance and not regression:
        reasons.append("no comparison was run: a changed package is not published without its acceptance and regression runs")
    pairs = {("acceptance", run["task"], run["start"]): run for run in acceptance} | {("regression", run["task"], run["start"]): run for run in regression}
    for item in required:
        if (item["kind"], item["task"], item["start"]) not in pairs:
            reasons.append(f"required comparison missing: {item['kind']}, task {item['task']}, start {item['start']}")
    reasons += [f"not run: task {run['task']}, start {run['start']}" for run in (*acceptance, *regression) if run.get("candidate_ok") is None]
    reasons += [f"not run by the parent version (no valid run): task {run['task']}, start {run['start']}" for run in (*acceptance, *regression) if run.get("parent_ok") is None and run.get("parent_missing")]
    reasons += [f"the shared skill `{skill}` produced its expected effect in no acceptance run that met the primary outcome" for skill, runs in sorted(effects.items()) if not runs]
    if reasons:
        return {"decision": "keep_as_candidate", "reasons": reasons}
    both = [f"task {run['task']}, start {run['start']}" for run in (*acceptance, *regression) if run.get("candidate_ok") is False]
    told = ["no static refusal; no run lost against the parent version; every added or changed skill produced its expected effect in a run that met the primary outcome"]
    if both:
        told.append("failed by the candidate and not passed by the parent either (told, not deciding): " + "; ".join(both))
    return {"decision": "publish", "reasons": told}


# ----------------------------------------------------------------------------------- versions on disk
def _private(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=False)
        stream.write("\n")


def _checked(name: str) -> str:
    if not _NAME.fullmatch(name) or name == CANDIDATES_DIR:
        raise ValueError(f"a version of the library is named with letters, digits and '-': {name!r}")
    return name


def versions(root: Path | str) -> list[dict[str, Any]]:
    """The published versions below ``root``, oldest first, each with its record."""
    root = Path(root)
    found = [json.loads((path / RELEASE_FILE).read_text(encoding="utf-8")) for path in root.iterdir() if (path / RELEASE_FILE).is_file()] if root.is_dir() else []
    return sorted(found, key=lambda record: (record["time"], record["version"]))


def read_version(root: Path | str, version: str) -> dict[str, Any]:
    """The record of one published version; ``ValueError`` when what is on disk is not what was published."""
    directory = Path(root) / _checked(version)
    record = json.loads((directory / RELEASE_FILE).read_text(encoding="utf-8"))
    if snapshot_sha256(directory / PACKAGE_DIR) != record["snapshot_sha256"]:
        raise ValueError(f"version {version} of the library is not what was published: its files changed")
    return record


def _write(directory: Path, package_dir: Path, record: dict[str, Any]) -> dict[str, Any]:
    directory.mkdir(parents=True, mode=0o700)  # FileExistsError: a version is written once
    shutil.copytree(package_dir, directory / PACKAGE_DIR)
    for path in (directory / PACKAGE_DIR).rglob("*"):
        os.chmod(path, 0o700 if path.is_dir() else 0o400)
    record = {
        **record,
        "snapshot_sha256": snapshot_sha256(directory / PACKAGE_DIR),
        "implementations": implementations(directory / PACKAGE_DIR),
        "shared_skills": sorted(skill_package.shared_entries(directory / PACKAGE_DIR)),
        "framework_version": FRAMEWORK_VERSION,
        "time": time.time(),
    }
    _private(directory / RELEASE_FILE, record)
    return record


def release_initial(root: Path | str, version: str, package_dir: Path | str, *, label: str, by: str, note: str, uses: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """Keep a registered package as the first version of the library. Written once; ``FileExistsError`` otherwise."""
    package_dir = Path(package_dir)
    record = {
        "version": _checked(version),
        "parent": None,
        "decision": "initial",
        "package_label": label,
        "by": by,
        "note": note,
        "proposal": None,
        "checks": None,
        "evidence": evidence_levels(implementations(package_dir), uses),
    }
    return _write(Path(root) / version, package_dir, record)


def settle_candidate(
    root: Path | str,
    *,
    name: str,
    version: str,
    parent: str,
    package_dir: Path | str,
    proposal: Mapping[str, Any],
    proposed_by: Mapping[str, Any],
    static_refusals: Sequence[str],
    acceptance: Sequence[Mapping[str, Any]],
    regression: Sequence[Mapping[str, Any]],
    effects: Mapping[str, Sequence[str]],
    uses: Sequence[Mapping[str, Any]] = (),
    label: str | None = None,
    required: Sequence[Mapping[str, Any]] = (),
    unsupported: Sequence[str] = (),
    documentation_only: bool = False,
) -> dict[str, Any]:
    """Decide on a candidate (:func:`decide`) and write what follows: a new version, or the candidate kept out.

    ``publish`` writes ``<root>/<version>/`` with the parent named; every other decision writes
    ``<root>/candidates/<name>/`` with the package as proposed and the decision, and no version: the library stays
    at ``parent``. The record names the supporting records, the expected effect and the tested limits as the
    proposal gives them, and the evidence level the host computes for each skill of the candidate.
    """
    root, package_dir = Path(root), Path(package_dir)
    parent_record = read_version(root, parent)
    identical = snapshot_sha256(package_dir) == parent_record["snapshot_sha256"]
    decision = decide(
        identical=identical, static_refusals=static_refusals, acceptance=acceptance, regression=regression, effects=effects,
        required=required, unsupported=unsupported, documentation_only=documentation_only,
    )
    try:
        evidence: dict[str, Any] | None = evidence_levels(implementations(package_dir), uses)
    except (ValueError, KeyError, SyntaxError):
        evidence = None  # a package the static checks refuse may not be readable as one
    record = {
        "version": _checked(version) if decision["decision"] == "publish" else None,
        "candidate": _checked(name),
        "parent": parent,
        "decision": decision["decision"],
        "reasons": decision["reasons"],
        "package_label": label,
        "by": dict(proposed_by),
        "proposal": dict(proposal),
        "checks": {
            "static_refusals": list(static_refusals),
            "acceptance": [dict(run) for run in acceptance],
            "regression": [dict(run) for run in regression],
            "expected_effect_seen_in": {skill: list(runs) for skill, runs in sorted(effects.items())},
            "required": [dict(item) for item in required],
            "claims_of_scope_not_supported": list(unsupported),
            "documentation_only": bool(documentation_only),
        },
        "evidence": evidence,
    }
    if decision["decision"] == "publish":
        return _write(root / version, package_dir, record)
    directory = root / CANDIDATES_DIR / name
    directory.mkdir(parents=True, mode=0o700)  # FileExistsError: a candidate is settled once
    if evidence is not None:
        shutil.copytree(package_dir, directory / PACKAGE_DIR)
        record.update(snapshot_sha256=snapshot_sha256(directory / PACKAGE_DIR), implementations=implementations(directory / PACKAGE_DIR))
    record.update(framework_version=FRAMEWORK_VERSION, time=time.time())
    _private(directory / RELEASE_FILE, record)
    return record


def release_offered(root: Path | str, *, version: str, parent: str, package_dir: Path | str, label: str, proposed_by: Mapping[str, Any], record: Mapping[str, Any]) -> dict[str, Any]:
    """Write the next version of a library whose entries are offered with the evidence they have (framework 0.42.0). Written once.

    The user's answer of 2026-12-04 (PROJECT.md D98): "Give the next Actor each verified callable implementation with
    its exact version, dependencies, provenance, and tested scope ... Make callable but unverified code available
    for optional use too ... Label its evidence status". Nothing decides here whether an entry is good: the package
    is the Curator's as it last handed it over, an entry is used only by a task that chooses to, and ``record``
    holds what the host established of each entry (its version, what it depends on, its provenance, its evidence by
    task). The existing rule (:func:`settle_candidate`) stays what it is for a library whose versions replace one
    another for every task that uses them.
    """
    root, package_dir = Path(root), Path(package_dir)
    parent_record = read_version(root, parent)
    if snapshot_sha256(package_dir) == parent_record["snapshot_sha256"]:
        raise ValueError("the package is the parent version, byte for byte: no version is written for it")
    told = {"version": _checked(version), "parent": parent, "decision": "offered_with_its_evidence", "package_label": label, "by": dict(proposed_by), "proposal": None, "checks": None,
            "evidence": None, "offered": dict(record)}
    return _write(root / version, package_dir, told)


def current(root: Path | str) -> dict[str, Any]:
    """The newest published version: what a new task is prepared with."""
    found = versions(root)
    if not found:
        raise ValueError("the library has no version")
    return found[-1]
