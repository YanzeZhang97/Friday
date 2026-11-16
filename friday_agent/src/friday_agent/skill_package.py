"""A skill package: reusable skill code selected from a hand-over, and the program assembled from it (framework 0.12.0).

The user's instruction of 2026-11-15, about 19:28 CST, item 7: a fresh actor
on a nearby task "can receive the curated executable skill package and
interfaces, without the original whole-task solution or debugging history",
and what it "reused, parameterized, added, or rewrote" is recorded apart.
This module is the generic part of that. It knows no task and no skill.

A package is a directory:

``package.json``
    the manifest: ``name``, the ``files`` of the package in the order in
    which they are loaded, optionally the session whose hand-over they were
    selected from (``from_session``) and ``notes``. A file is named by its
    name alone, or as an object with ``path`` and, optionally, ``sha256`` and
    ``functions``: what is given is compared with the file and has to be so.
    Who writes a manifest with file tools only cannot compute a digest: the
    host does (:func:`check_package`), and the manifest of a registered
    package holds every digest and every function.
``*.py``
    the sources: functions and the constants they need, and nothing that
    runs by itself.
``README.md``
    what each skill does, its interface and what is known of it.
``skill_model.json`` (optional)
    entries of a declaration that go with the code. They are for a reader;
    nothing here runs them.

A file of a package can also be given as a selection: the names of functions
of a hand-over's program (``select``) in place of the file itself.
:func:`materialize` then writes the file: the selected functions, every
function of that program they reach, and every statement at its top level
that binds or changes a name they read, each as it is and in the order of
the program. Who selects so writes no code, and what is selected cannot
differ from what was handed over (:func:`materialize_package`).

:func:`check_package` looks at a package without running any of it: every
file is there and parses under the rules a program is held to, nothing is
defined twice, no tool is called while the sources are loaded, and -- when
the program of the hand-over it was selected from is given -- each function
is told as *identical* to the function of that name there, *changed*, or
*new*, by the syntax tree without positions and docstrings. A selection that
is meant to hand code on as it is can so be told from a rewriting.

:func:`assemble` makes the one source that runs: the files of the package
in the order of the manifest, then the program of the session, each part
under a comment line that names it. A later definition replaces an earlier
one of the same name, as in any Python source, so a function the session
defines again is the one that runs. A session that reuses a function does
not have to copy it.

:func:`reuse_record` says, from the sources alone, what became of each
function of the package: *reused unchanged* (not defined again, and reached
from the code of the session, from a function the declaration names, or
from the top level of the package, through other functions of the
package), *rewritten* (defined again by the session), or *unused*; which
functions only the session defines (*added*); and which functions of the
package the session's own code calls (the mechanical trace of what it
parameterised: a function called with arguments of the session's choosing).
It counts lines for each. It does not judge whether a reuse was right.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cap_harness import runtime as upstream_runtime

from friday_agent.isolation.loading import SOURCE_FILE, executor_names, undefined_names
from friday_agent.skill_model import calls_while_loaded

SCHEMA = 1
PACKAGE_FILE = "package.json"
README_FILE = "README.md"
MODEL_ENTRIES_FILE = "skill_model.json"
MAX_SOURCE_BYTES = 1024 * 1024
MARK_PACKAGE = "# ---- Friday: skill package"
MARK_PROGRAM = "# ---- Friday: the program of the session; what it defines replaces a definition of the same name above"
AGAINST = ("identical", "changed", "new")
_NAME = re.compile(r"[a-z][a-z0-9_-]{0,59}")
_FILE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,59}\.py")
_MANIFEST = ("schema", "name", "from_session", "files", "notes")
_FILE_ENTRY = ("path", "sha256", "functions", "select")
_LINE = re.compile(r"(program\.py|" + re.escape(SOURCE_FILE) + r"), line (\d+)")
_PART = re.compile(r", file ([A-Za-z0-9_]+\.py), sha256 ")


@dataclass(frozen=True)
class PackageFile:
    path: str
    text: str
    sha256: str
    functions: tuple[str, ...]


@dataclass(frozen=True)
class Package:
    """A package as it was read: its name, its files in the order of the manifest, and what goes with them."""

    name: str
    from_session: str | None
    files: tuple[PackageFile, ...]
    notes: str | None
    readme: str | None
    model_entries: Any

    def manifest(self) -> dict[str, Any]:
        """The manifest in full: every file with its digest and the functions it defines."""
        told: dict[str, Any] = {
            "schema": SCHEMA,
            "name": self.name,
            "from_session": self.from_session,
            "files": [{"path": file.path, "sha256": file.sha256, "functions": list(file.functions)} for file in self.files],
        }
        if self.notes is not None:
            told["notes"] = self.notes
        return told


def _functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    return {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


def _normalised(node: ast.AST) -> str:
    """A function or a statement as its syntax tree, without positions and without the docstring of a function."""
    if isinstance(node, ast.FunctionDef):
        node = copy.deepcopy(node)
        first = node.body[0] if node.body else None
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            node.body = node.body[1:] or [ast.Pass()]
    return ast.dump(node, include_attributes=False)


def _lines(node: ast.AST) -> int:
    return int(getattr(node, "end_lineno", node.lineno)) - int(node.lineno) + 1


def _loads(node: ast.AST) -> set[str]:
    """The names a piece of code reads."""
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Load)}


def _reads_of_the_module(node: ast.AST) -> set[str]:
    """The names a piece of code reads that are not its own local names (0.13.2).

    For a function: what it reads, less its parameters and every name it binds in its body, unless it declares the
    name ``global``. In Python a name a function assigns anywhere in its body is local to it throughout, so a local
    variable that has the name of a function of the module is not a use of that function. :func:`reuse_record`
    follows names; before 0.13.2 it took such a variable for a use (a session's ``carry_plan = ...`` counted the
    package's ``carry_plan``, and what that reaches, as reused). Names bound in a nested function or a
    comprehension are taken as local to the whole function: where that is too wide, a use is missed, not invented.
    For anything that is not a function: every name it reads.
    """
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return _loads(node)
    declared_global = {name for item in ast.walk(node) if isinstance(item, ast.Global) for name in item.names}
    arguments = node.args
    local = {a.arg for a in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)}
    local |= {a.arg for a in (arguments.vararg, arguments.kwarg) if a is not None}
    for item in ast.walk(node):
        if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store | ast.Del):
            local.add(item.id)
        elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and item is not node:
            local.add(item.name)
        elif isinstance(item, ast.ExceptHandler) and item.name:
            local.add(item.name)
        elif isinstance(item, ast.arg) and item is not None:
            local.add(item.arg)  # the parameters of a nested function or a lambda
    return _loads(node) - (local - declared_global)


def _parse(text: str, what: str) -> ast.Module:
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        raise ValueError(f"{what} does not parse: {error}") from error


def _read(directory: Path | str) -> tuple[Package | None, list[str]]:
    """The package in ``directory`` and what is wrong with it; no package when its manifest or a file cannot be read."""
    directory = Path(directory)
    problems: list[str] = []
    path = directory / PACKAGE_FILE
    if not path.is_file() or path.is_symlink():
        return None, [f"the package has no {PACKAGE_FILE}"]
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return None, [f"{PACKAGE_FILE} is not JSON: {error}"]
    if not isinstance(manifest, dict):
        return None, [f"{PACKAGE_FILE} must be a JSON object"]
    extra = sorted(set(manifest) - set(_MANIFEST))
    if extra:
        problems.append(f"{PACKAGE_FILE}: unknown {'entry' if len(extra) == 1 else 'entries'} {', '.join(extra)}; it has: {', '.join(_MANIFEST)}")
    if manifest.get("schema", SCHEMA) != SCHEMA:
        problems.append(f"{PACKAGE_FILE}: schema: {SCHEMA}")
    name = manifest.get("name")
    if not isinstance(name, str) or _NAME.fullmatch(name) is None:
        problems.append(f"{PACKAGE_FILE}: name: a lower-case name (letters, digits, `_`, `-`)")
        name = "unnamed"
    session = manifest.get("from_session")
    if session is not None and not (isinstance(session, str) and session.isalnum()):
        problems.append(f"{PACKAGE_FILE}: from_session: the name of the session the code was selected from (letters and digits), or nothing")
        session = None
    notes = manifest.get("notes")
    if notes is not None and not isinstance(notes, str):
        problems.append(f"{PACKAGE_FILE}: notes: a text, or nothing")
        notes = None
    listed = manifest.get("files")
    if not isinstance(listed, list) or not listed:
        return None, [*problems, f"{PACKAGE_FILE}: files: the sources of the package in the order in which they are loaded, at least one"]
    files: list[PackageFile] = []
    seen: set[str] = set()
    for index, entry in enumerate(listed):
        given = {"path": entry} if isinstance(entry, str) else entry
        if not isinstance(given, dict) or not isinstance(given.get("path"), str):
            problems.append(f"{PACKAGE_FILE}: files[{index}]: the name of a file, or an object with `path`")
            continue
        extra = sorted(set(given) - set(_FILE_ENTRY))
        if extra:
            problems.append(f"{PACKAGE_FILE}: files[{index}]: unknown {'entry' if len(extra) == 1 else 'entries'} {', '.join(extra)}; it has: {', '.join(_FILE_ENTRY)}")
        file = given["path"]
        if _FILE.fullmatch(file) is None:
            problems.append(f"{PACKAGE_FILE}: files[{index}]: `{file}` is not the name of a Python file in the package (letters, digits, `_`, ending in .py)")
            continue
        if file in seen:
            problems.append(f"{PACKAGE_FILE}: `{file}` is listed twice")
            continue
        seen.add(file)
        source = directory / file
        if not source.is_file() or source.is_symlink():
            problems.append(f"`{file}` is listed in {PACKAGE_FILE} and is not a file of the package")
            continue
        data = source.read_bytes()
        if len(data) > MAX_SOURCE_BYTES:
            problems.append(f"`{file}` is larger than a source of a package may be ({MAX_SOURCE_BYTES} bytes)")
            continue
        try:
            text = data.decode("utf-8")
            tree = ast.parse(text)
        except (UnicodeDecodeError, SyntaxError, ValueError, RecursionError, MemoryError) as error:
            problems.append(f"`{file}` does not parse: {error}")
            continue
        digest = hashlib.sha256(data).hexdigest()
        functions = tuple(_functions(tree))
        if given.get("sha256") is not None and given["sha256"] != digest:
            problems.append(f"`{file}` is not the file {PACKAGE_FILE} names by its sha256")
        if given.get("functions") is not None and (
            not isinstance(given["functions"], list) or sorted(map(str, given["functions"])) != sorted(functions)
        ):
            problems.append(
                f"`{file}` defines {', '.join(functions) or 'no function'} at its top level; {PACKAGE_FILE} says otherwise"
            )
        if given.get("select") is not None and (
            not isinstance(given["select"], list) or any(name not in functions for name in given["select"])
        ):
            problems.append(f"`{file}` does not define every function {PACKAGE_FILE} selects for it")
        files.append(PackageFile(path=file, text=text, sha256=digest, functions=functions))
    unlisted = sorted(item.name for item in directory.glob("*.py") if item.name not in seen)
    if unlisted:
        problems.append(f"{', '.join(unlisted)}: a Python file of the package that {PACKAGE_FILE} does not list")
    if not files:
        return None, problems
    readme_path, entries_path = directory / README_FILE, directory / MODEL_ENTRIES_FILE
    readme = readme_path.read_text(encoding="utf-8", errors="replace") if readme_path.is_file() and not readme_path.is_symlink() else None
    entries = None
    if entries_path.is_file() and not entries_path.is_symlink():
        try:
            entries = json.loads(entries_path.read_text(encoding="utf-8"))
        except ValueError as error:
            problems.append(f"{MODEL_ENTRIES_FILE} is not JSON: {error}")
    return Package(name=name, from_session=session, files=tuple(files), notes=notes, readme=readme, model_entries=entries), problems


def load_package(directory: Path | str) -> Package:
    """The package in ``directory``; ``ValueError`` with everything that is wrong when it cannot be used."""
    package, problems = _read(directory)
    if package is None or problems:
        raise ValueError("not a usable skill package: " + "; ".join(problems))
    return package


def assemble(package_dir: Path | str, actor_program_text: str) -> str:
    """The one source that runs: the files of the package in the order of the manifest, then the session's program.

    Deterministic: the same package and the same program give the same text
    to the byte, so the digest of what ran names both. Each part starts with
    a comment line that says what it is; the file of the package is named
    with its digest.
    """
    if not isinstance(actor_program_text, str):
        raise ValueError("the program of the session is a text")
    package = load_package(package_dir)
    parts = [f"{MARK_PACKAGE} `{package.name}`, file {file.path}, sha256 {file.sha256}\n{file.text.rstrip()}\n" for file in package.files]
    parts.append(f"{MARK_PROGRAM}\n{actor_program_text.rstrip()}\n")
    return "\n\n".join(parts)


def is_assembled(source: str) -> bool:
    """Whether ``source`` is one that :func:`assemble` made."""
    return isinstance(source, str) and source.startswith(MARK_PACKAGE)


def relocate(message: str, assembled_source: str) -> str:
    """``message`` with every line of ``assembled_source`` it names told as a line of the part it is in.

    A check of an assembled source speaks of ``program.py, line N``; its
    writer never saw that source. The line is told as a line of the file of
    the package it falls in, or of the session's own ``program.py``. The
    parts are read from the comment lines :func:`assemble` wrote.
    """
    parts: list[tuple[int, str]] = []  # the line the text of a part starts at, and the name of the part
    for number, line in enumerate(assembled_source.splitlines(), start=1):
        if line.startswith(MARK_PACKAGE):
            found = _PART.search(line)
            parts.append((number + 1, f"package/{found.group(1)}" if found else "package"))
        elif line == MARK_PROGRAM:
            parts.append((number + 1, "program.py"))
    if not parts:
        return message

    def told(match: re.Match[str]) -> str:
        line = int(match.group(2))
        start, part = parts[0]
        for first, name in parts:
            if line >= first:
                start, part = first, name
        return f"{part}, line {max(1, line - start + 1)}"

    return _LINE.sub(told, message)


def _binds(node: ast.stmt) -> set[str]:
    """The names a statement at the top level of a source binds."""
    if isinstance(node, ast.FunctionDef):
        return {node.name}
    if isinstance(node, ast.Import):
        return {(alias.asname or alias.name).split(".")[0] for alias in node.names}
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}


def materialize(source_program_text: str, select: Sequence[str]) -> tuple[str, dict[str, Any]]:
    """The part of a program that the functions named in ``select`` need, as it is; and what was taken.

    Taken are the selected functions, every function of the program they
    reach through the names they read, every statement at the top level
    that binds a name they read (a constant, a table, the state they keep,
    an import), and every statement at the top level that binds nothing and
    reads such a name (it changes that state). Each is written as it stands
    in the program, with the comment lines directly above it, in the order
    of the program. Nothing is rewritten, so every function of the result
    is the function of the program. ``ValueError`` when the program does
    not parse or a selected name is not a function at its top level.
    """
    tree = _parse(source_program_text, "the program a selection is made from")
    functions = _functions(tree)
    names = [name for name in select if isinstance(name, str)]
    missing = sorted({name for name in names if name not in functions})
    if not names or len(names) != len(list(select)) or missing:
        raise ValueError(
            "a selection names functions at the top level of the program"
            + (f"; it has no function {', '.join(missing)}" if missing else "")
        )
    binders: dict[str, list[ast.stmt]] = {}
    for node in tree.body:
        for name in _binds(node):
            binders.setdefault(name, []).append(node)
    taken: set[int] = set()  # by identity: the statements at the top level that are taken
    waiting: list[ast.stmt] = [functions[name] for name in names]
    while waiting:
        while waiting:
            node = waiting.pop()
            if id(node) in taken:
                continue
            taken.add(id(node))
            for name in sorted(_loads(node)):
                waiting.extend(binders.get(name, ()))
        # Statements that bind nothing and read a name that is taken: they change state the selection keeps.
        bound = {name for item in tree.body if id(item) in taken for name in _binds(item)}
        waiting.extend(other for other in tree.body if not _binds(other) and id(other) not in taken and _loads(other) & bound)
    lines = source_program_text.splitlines()
    parts: list[str] = []
    ordered = [node for node in tree.body if id(node) in taken]
    for node in ordered:
        first = min([node.lineno, *(decorator.lineno for decorator in getattr(node, "decorator_list", ()))])
        while first > 1 and lines[first - 2].lstrip().startswith("#"):
            first -= 1
        parts.append("\n".join(lines[first - 1 : int(node.end_lineno)]))
    text = ""
    for node, part in zip(ordered, parts, strict=True):
        separator = "" if not text else ("\n\n\n" if isinstance(node, ast.FunctionDef) or text.rstrip().splitlines()[-1].startswith((" ", "\t")) else "\n")
        text += separator + part
    told = {
        "selected": list(names),
        "functions": [node.name for node in ordered if isinstance(node, ast.FunctionDef)],
        "statements_at_the_top_level": sum(1 for node in ordered if not isinstance(node, ast.FunctionDef)),
        "functions_left_out": sorted(name for name in functions if id(functions[name]) not in taken),
        "lines": len(text.splitlines()),
    }
    return text + "\n", told


def materialize_package(directory: Path | str, source_program_text: str) -> dict[str, Any]:
    """Write every file of the package in ``directory`` that its manifest gives as a selection and that is not there.

    A file entry with ``select`` and no file beside the manifest is written
    by :func:`materialize` from ``source_program_text``. A file that is
    there is left as it is. Returns, per file written, what was taken;
    ``ValueError`` when the manifest cannot be read or a selection cannot be
    made. The manifest itself is not changed.
    """
    directory = Path(directory)
    try:
        manifest = json.loads((directory / PACKAGE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"the package has no {PACKAGE_FILE} that can be read: {error}") from error
    written: dict[str, Any] = {}
    for entry in manifest.get("files") or () if isinstance(manifest, dict) else ():
        if not isinstance(entry, dict) or entry.get("select") is None:
            continue
        path = entry.get("path")
        if not isinstance(path, str) or _FILE.fullmatch(path) is None:
            raise ValueError(f"a selection is written to a Python file of the package; `{path}` is not the name of one")
        if (directory / path).exists():
            continue
        if not isinstance(entry["select"], list):
            raise ValueError(f"`{path}`: select: a list of the names of functions")
        text, told = materialize(source_program_text, entry["select"])
        (directory / path).write_text(text, encoding="utf-8")
        written[path] = told
    return written


def check_package(directory: Path | str, source_program_text: str | None = None, tool_names: Sequence[str] = ()) -> dict[str, Any]:
    """What a package holds and what is wrong with it, told without running any of it.

    ``problems`` is empty for a package that can be used. With
    ``source_program_text`` -- the program of the hand-over the package was
    selected from -- every function is told as ``identical`` to the function
    of that name there, ``changed`` or ``new``, and the statements at the top
    level of the package are counted likewise. ``tool_names`` are the tools
    a program has: a call of one while the sources are loaded is a problem.
    ``open_names`` are names the sources read that neither they, the
    executor nor the tools give: the program of a session would have to
    define them.
    """
    package, problems = _read(directory)
    result: dict[str, Any] = {
        "name": None if package is None else package.name,
        "from_session": None if package is None else package.from_session,
        "files": [],
        "functions": {},
        "problems": problems,
        "against_source": None,
        "open_names": [],
        "readme": False,
        "model_entries": False,
    }
    if package is None:
        return result
    result["readme"] = package.readme is not None
    result["model_entries"] = package.model_entries is not None
    if package.readme is None:
        problems.append(f"the package has no {README_FILE}: what each skill does, its interface and what is known of it")
    source_functions: dict[str, str] | None = None
    source_statements: set[str] | None = None
    if source_program_text is not None:
        try:
            tree = ast.parse(source_program_text)
        except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
            problems.append(f"the program the package is compared with does not parse: {error}")
        else:
            source_functions = {name: _normalised(node) for name, node in _functions(tree).items()}
            source_statements = {_normalised(node) for node in tree.body if not isinstance(node, ast.FunctionDef)}
    counts = dict.fromkeys(AGAINST, 0)
    statements = {"identical": 0, "other": 0}
    defined: dict[str, str] = {}
    for file in package.files:
        tree = ast.parse(file.text)
        try:
            upstream_runtime._ProgramValidator().visit(tree)
            compile(tree, SOURCE_FILE, "exec")
        except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
            problems.append(f"`{file.path}` is not what a program may be: {error}")
        result["files"].append(
            {"path": file.path, "sha256": file.sha256, "bytes": len(file.text.encode("utf-8")), "lines": len(file.text.splitlines()), "functions": list(file.functions)}
        )
        for name, node in _functions(tree).items():
            if name in defined:
                problems.append(f"`{name}` is defined in `{defined[name]}` and again in `{file.path}`: a function of a package is defined once")
                continue
            defined[name] = file.path
            against = None
            if source_functions is not None:
                against = "new" if name not in source_functions else ("identical" if source_functions[name] == _normalised(node) else "changed")
                counts[against] += 1
            result["functions"][name] = {"file": file.path, "lines": _lines(node), "against_source": against}
        if source_statements is not None:
            for node in tree.body:
                if not isinstance(node, ast.FunctionDef):
                    statements["identical" if _normalised(node) in source_statements else "other"] += 1
    if source_functions is not None:
        result["against_source"] = {**counts, "statements_at_the_top_level": statements}
    together = "\n\n".join(file.text.rstrip() + "\n" for file in package.files)
    # Lines of the sources read together are told as lines of the file they are in.
    starts: list[tuple[int, str]] = []
    line = 1
    for file in package.files:
        starts.append((line, file.path))
        line += len(file.text.rstrip().splitlines()) + 2

    def placed(match: re.Match[str]) -> str:
        number = int(match.group(2))
        part, first = starts[0][1], starts[0][0]
        for start, name in starts:
            if number >= start:
                part, first = name, start
        return f"{part}, line {number - first + 1}"

    for found in calls_while_loaded(together, tool_names):
        problems.append(_LINE.sub(placed, found).replace("the planner is the only entry", "a package holds functions and the constants they need"))
    names = executor_names()
    given = (*names["builtins"], *names["constructors"], *(name.split(".")[0] for name in tool_names))
    try:
        result["open_names"] = list(undefined_names(together, given))
    except (SyntaxError, ValueError):
        result["open_names"] = []
    return result


def _model_references(model_text: str | None) -> set[str]:
    """The names of the functions a declaration of a skill model names; empty when there is none or it is not one."""
    if not model_text:
        return set()
    try:
        model = json.loads(model_text)
    except ValueError:
        return set()
    if not isinstance(model, dict):
        return set()
    found: set[Any] = {model.get("observe"), model.get("finish"), model.get("conclude")}
    goal = model.get("goal")
    if isinstance(goal, dict):
        found.add(goal.get("check"))
    for skill in model.get("skills") or ():
        if not isinstance(skill, dict):
            continue
        found.update((skill.get("candidates"), skill.get("execute")))
        for item in skill.get("conditions") or ():
            if isinstance(item, dict):
                found.add(item.get("check"))
        for item in skill.get("effects") or ():
            if isinstance(item, dict):
                found.add(item.get("predict"))
        checks = skill.get("checks")
        if isinstance(checks, dict):
            found.update((checks.get("completion"), checks.get("deviation")))
    return {name for name in found if isinstance(name, str)}


def reuse_record(package_dir: Path | str, actor_program_text: str, model_text: str | None = None) -> dict[str, Any]:
    """What became of each function of the package in the program of a session. Static: nothing is run.

    ``ValueError`` when the package cannot be used or the program does not
    parse. See the module documentation for what each class means.
    """
    package = load_package(package_dir)
    actor_tree = _parse(actor_program_text, "the program of the session")
    actor_functions = _functions(actor_tree)
    package_functions: dict[str, ast.FunctionDef] = {}
    file_of: dict[str, str] = {}
    top_level_reads: set[str] = set()
    package_lines = 0
    for file in package.files:
        tree = ast.parse(file.text)
        package_lines += len(file.text.splitlines())
        for name, node in _functions(tree).items():
            package_functions.setdefault(name, node)
            file_of.setdefault(name, file.path)
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                top_level_reads |= _loads(node)
    rewritten = sorted(name for name in package_functions if name in actor_functions)
    added = sorted(name for name in actor_functions if name not in package_functions)
    declared = _model_references(model_text)
    # What is reached: from the session's code, from the functions the declaration names, and from the top level
    # of the package, through the functions that run -- the session's own where it defined one again.
    reached: set[str] = set()
    # A function's own local names are not uses of a function of that name (:func:`_reads_of_the_module`, 0.13.2).
    actor_reads: set[str] = set()
    for node in actor_tree.body:
        actor_reads |= _reads_of_the_module(node)
    waiting = (actor_reads | declared | top_level_reads) & (set(package_functions) | set(actor_functions))
    while waiting:
        name = waiting.pop()
        if name in reached:
            continue
        reached.add(name)
        running = actor_functions.get(name, package_functions.get(name))
        waiting |= (_reads_of_the_module(running) & (set(package_functions) | set(actor_functions))) - reached
    reused = sorted(name for name in package_functions if name not in actor_functions and name in reached)
    unused = sorted(name for name in package_functions if name not in actor_functions and name not in reached)
    # Which functions of the package the session's own code calls, and from where.
    called: dict[str, dict[str, Any]] = {}
    for node in actor_tree.body:
        owner = node.name if isinstance(node, ast.FunctionDef) else "<top level>"
        for item in ast.walk(node):
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id in package_functions and item.func.id not in actor_functions:
                entry = called.setdefault(item.func.id, {"calls": 0, "by": []})
                entry["calls"] += 1
                if owner not in entry["by"]:
                    entry["by"].append(owner)

    def where(name: str) -> str:
        if name in actor_functions:
            return "rewritten" if name in package_functions else "added"
        return "package" if name in package_functions else "undefined"

    return {
        "package": package.name,
        "from_session": package.from_session,
        "reused_unchanged": reused,
        "rewritten": rewritten,
        "unused": unused,
        "added": added,
        "called_from_actor_code": {name: called[name] for name in sorted(called)},
        "functions_the_declaration_names": {name: where(name) for name in sorted(declared)},
        "file_of": {name: file_of[name] for name in sorted(file_of)},
        "lines": {
            "reused_unchanged": sum(_lines(package_functions[name]) for name in reused),
            "rewritten_in_the_package": sum(_lines(package_functions[name]) for name in rewritten),
            "rewritten_by_the_session": sum(_lines(actor_functions[name]) for name in rewritten),
            "added": sum(_lines(actor_functions[name]) for name in added),
            "unused": sum(_lines(package_functions[name]) for name in unused),
            "package_in_all": package_lines,
            "program_of_the_session_in_all": len(actor_program_text.splitlines()),
        },
    }
