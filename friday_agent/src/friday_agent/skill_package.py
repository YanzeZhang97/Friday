"""A skill package: reusable skill code selected from a hand-over, and the program assembled from it (framework 0.12.0).

Since framework 0.14.0 a package can be shared by several tasks and revised
by an actor (the user's instruction of 2026-11-16, about 11:52 CST, items 3,
4 and 6; the last part of this text).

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

A package shared by several tasks (framework 0.14.0). ``skill_model.json``
of a package holds the entries of a declaration for the skills the package
is meant to share (``{"skills": [...]}``). The declaration of a task takes
one by its name, ``{"shared": "<name>"}`` in the place of a skill, and
:func:`expand_declaration` writes the entry of the package there as it is:
the conditions, effects and checks of a shared skill are then the same for
every task that takes it, by construction and not by comparison. The one
thing a task may say of a shared skill is which of its own conditions, or
its goal, rest on an effect of it (``needed_by``): that is about the task.
A task may not define a skill under the name of an entry of the package.

:func:`remainder` is the counterpart of a selection: a program without what
a package holds of it identically, so that the package and the remainder
assemble to the functions the program had. :func:`package_diff` tells what
became of each function of an earlier package in a revised one.

:func:`execution_record` reads reuse from execution and not from a count of
calls: for every skill the planner executed in an episode, which functions
were on the call stack when each control step was sent (the ``call_origin``
rows of the public record), and whether each of them is a function of the
package or of the task's own program. A skill of a task that calls helpers
of a package is told apart, by this, from a skill of the package.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


from friday_agent import skill_instance
from friday_agent.isolation.loading import SOURCE_FILE, check_tree, executor_names, undefined_names
from friday_agent.isolation.planner import MOTION_TOOLS
from friday_agent.skill_model import MARK as MARK_COMPOSED
from friday_agent.skill_model import calls_while_loaded

SCHEMA = 1
PACKAGE_FILE = "package.json"
README_FILE = "README.md"
MODEL_ENTRIES_FILE = "skill_model.json"
MAX_SOURCE_BYTES = 1024 * 1024
MARK_PACKAGE = "# ---- Friday: skill package"
MARK_PROGRAM = "# ---- Friday: the program of the session; what it defines replaces a definition of the same name above"
AGAINST = ("identical", "changed", "new")
SHARED = "shared"  # in the declaration of a task: the name of an entry of the package, in the place of a skill
_SHARED_REFERENCE = (SHARED, "needed_by")
_ENTRIES = ("schema", "skills", "notes")
PART_PROGRAM = "program.py"  # the part of an assembled source that is the session's own
PART_PACKAGE = "package/"  # and the prefix of a part that is a file of the package
GRIPPER_TOOLS = ("set_gripper", "set_grippers", "open_gripper", "close_gripper")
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
            check_tree(tree)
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


# ------------------------------------------------------------- a package shared by several tasks (0.14.0)
def shared_entries(directory: Path | str) -> dict[str, dict[str, Any]]:
    """The entries of a declaration a package holds for the skills it shares, by the name of the skill.

    Empty for a package without ``skill_model.json``. ``ValueError`` when the
    file is not ``{"skills": [...]}`` (or the list alone) with one object for
    each skill, each with a name of its own. Whether an entry is a valid
    skill is checked where a declaration that takes it is checked.
    """
    path = Path(directory) / MODEL_ENTRIES_FILE
    if not path.is_file() or path.is_symlink():
        return {}
    try:
        given = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"package/{MODEL_ENTRIES_FILE} is not JSON: {error}") from error
    if isinstance(given, dict):
        extra = sorted(set(given) - set(_ENTRIES))
        if extra:
            raise ValueError(f"package/{MODEL_ENTRIES_FILE}: unknown {'entry' if len(extra) == 1 else 'entries'} {', '.join(extra)}; it has: {', '.join(_ENTRIES)}")
        given = given.get("skills")
    if not isinstance(given, list) or not all(isinstance(skill, dict) and isinstance(skill.get("name"), str) and skill["name"] for skill in given):
        raise ValueError(f"package/{MODEL_ENTRIES_FILE}: `skills` is a list of the skills the package shares, each an object with a `name`")
    names = [skill["name"] for skill in given]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ValueError(f"package/{MODEL_ENTRIES_FILE}: {', '.join(twice)}: a shared skill is entered once")
    return {skill["name"]: skill for skill in given}


def entries_sha256(directory: Path | str) -> str | None:
    """The digest of ``skill_model.json`` of a package, or None when it has none."""
    path = Path(directory) / MODEL_ENTRIES_FILE
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() and not path.is_symlink() else None


def expand_declaration(model_text: str, package_dir: Path | str | None, forms: Mapping[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    """The declaration that runs for a task that takes skills of a package, and what was taken.

    Every element of ``skills`` that is ``{"shared": "<name>"}`` is replaced
    by the entry of that name in the package, as it is. A reference may add
    ``needed_by``: a mapping from an effect of the shared skill to the
    conditions of the task's skills, or ``goal``, that rest on it; it is
    written into that effect and replaces what the package said there,
    because which condition rests on an effect is a matter of the task.
    Nothing else of a shared entry can be changed from a task.

    An entry that holds a ``schema`` (framework 1.0.1) reads its facts through
    ports (:mod:`friday_agent.skill_instance`). A reference to it says, under
    ``ports``, which of the task's facts each port is, and may set, under
    ``parameters``, another value than a default. The entry is then written
    with the instance (``wired``), and the facts its conditions ask to be
    observed and its tolerances name are the task's, by the wiring; a target
    of ``needed_by`` names no fact and is written as it is. ``forms``: the
    task's facts as they were observed, where the caller has observations; a
    fact of another form than its port's is then refused.

    A declaration without a reference is returned as it is, to the byte. A
    declaration that cannot be read as one is returned as it is too: the
    check of a declaration says what is wrong with it. ``ValueError`` when a
    reference names no entry of the package, has another key, names an
    effect the entry has not, is no instance of the entry's schema, or when the task defines a skill of its own
    under the name of an entry of the package.
    """
    told: dict[str, Any] = {"shared": [], "own": [], "entries_sha256": None if package_dir is None else entries_sha256(package_dir)}
    try:
        model = json.loads(model_text)
    except ValueError:
        return model_text, told
    skills = model.get("skills") if isinstance(model, dict) else None
    if not isinstance(skills, list):
        return model_text, told
    entries = {} if package_dir is None else shared_entries(package_dir)
    own = [skill.get("name") for skill in skills if isinstance(skill, dict) and SHARED not in skill]
    told["own"] = [name for name in own if isinstance(name, str)]
    shadowed = sorted(name for name in told["own"] if name in entries)
    if shadowed:
        raise ValueError(
            f"{MODEL_ENTRIES_FILE}: {', '.join(shadowed)}: the package shares a skill of this name. A task takes it as it is "
            f'(`{{"{SHARED}": "<name>"}}` in the place of the skill) or gives its own skill another name'
        )
    if not any(isinstance(skill, dict) and SHARED in skill for skill in skills):
        return model_text, told
    expanded: list[Any] = []
    for index, skill in enumerate(skills):
        if not (isinstance(skill, dict) and SHARED in skill):
            expanded.append(skill)
            continue
        name = skill[SHARED]
        where = f"{MODEL_ENTRIES_FILE}: skills[{index}]"
        extra = sorted(set(skill) - set(_SHARED_REFERENCE))
        schema = isinstance(name, str) and skill_instance.SCHEMA in entries.get(name, {})
        if schema:
            extra = [key for key in extra if key not in skill_instance.REFERENCE_KEYS]
            if extra:
                raise ValueError(
                    f"{where}: a reference to `{name}` has `{SHARED}`, `{skill_instance.PORTS}`, and optionally `{skill_instance.PARAMETERS}` and `needed_by`; "
                    f"{', '.join(extra)} cannot be set from a task: change the entry of the package"
                )
        if extra:
            raise ValueError(
                f"{where}: a skill taken from the package is written `{{\"{SHARED}\": \"<name>\"}}`, optionally with `needed_by`; "
                f"{', '.join(extra)} cannot be set from a task: change the entry of the package"
            )
        if not isinstance(name, str) or name not in entries:
            listed = ", ".join(sorted(entries)) or "none"
            raise ValueError(f"{where}: the package shares no skill `{name}`; its `{MODEL_ENTRIES_FILE}` has: {listed}")
        if name in told["shared"]:
            raise ValueError(f"{where}: `{name}` is taken twice")
        if schema:
            facts = model.get("facts")
            try:
                entry = skill_instance.expand(entries[name], skill, facts if isinstance(facts, dict) else None, forms)
            except ValueError as problem:
                raise ValueError(f"{where}: `{name}`: {problem}") from None
        else:
            entry = copy.deepcopy(entries[name])
        needed = skill.get("needed_by", {})
        if not isinstance(needed, dict) or not all(isinstance(targets, list) for targets in needed.values()):
            raise ValueError(f"{where}: `needed_by` maps an effect of `{name}` to a list of `goal` and `<skill>.<condition>`")
        effects = {item.get("name"): item for item in entry.get("effects") or () if isinstance(item, dict)}
        unknown = sorted(effect for effect in needed if effect not in effects)
        if unknown:
            raise ValueError(f"{where}: `{name}` has no effect {', '.join(unknown)}; it has: {', '.join(sorted(map(str, effects))) or 'none'}")
        for effect, targets in needed.items():
            effects[effect]["needed_by"] = list(targets)
        expanded.append(entry)
        told["shared"].append(name)
    return json.dumps({**model, "skills": expanded}, indent=1, ensure_ascii=False) + "\n", told


def _written(lines: Sequence[str], nodes: Sequence[ast.stmt]) -> str:
    """The statements ``nodes`` of a source as they stand in it, each with the comment lines directly above it."""
    text = ""
    for node in nodes:
        first = min([node.lineno, *(decorator.lineno for decorator in getattr(node, "decorator_list", ()))])
        while first > 1 and lines[first - 2].lstrip().startswith("#"):
            first -= 1
        part = "\n".join(lines[first - 1 : int(node.end_lineno)])
        separator = "" if not text else ("\n\n\n" if isinstance(node, ast.FunctionDef) or text.rstrip().splitlines()[-1].startswith((" ", "\t")) else "\n")
        text += separator + part
    return text + "\n" if text else ""


def remainder(program_text: str, package_dir: Path | str) -> tuple[str, dict[str, Any]]:
    """A program without what a package holds of it identically, and what was left out.

    Left out are the functions at the top level that the package defines
    under the same name and identically (the syntax tree without positions
    and docstrings), and the statements at the top level that the package
    has identically, each as often as the package has it. Everything else
    stays as it stands, with the comment lines directly above it, in the
    order of the program. A function the package defines otherwise stays
    and is told (``differing``): assembled after the package it replaces
    the function of the package, as it did before.

    The package and the remainder then assemble to the functions the
    program had (:func:`assemble`): what was one hand-over becomes a shared
    part and a part of its task, and nothing of it is rewritten.
    """
    tree = _parse(program_text, "the program a remainder is taken of")
    package = load_package(package_dir)
    held: dict[str, str] = {}
    statements: dict[str, int] = {}
    for file in package.files:
        for node in ast.parse(file.text).body:
            if isinstance(node, ast.FunctionDef):
                held.setdefault(node.name, _normalised(node))
            else:
                key = _normalised(node)
                statements[key] = statements.get(key, 0) + 1
    kept: list[ast.stmt] = []
    left_out: list[str] = []
    differing: list[str] = []
    statements_left_out = 0
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            if held.get(node.name) == _normalised(node):
                left_out.append(node.name)
                continue
            if node.name in held:
                differing.append(node.name)
        else:
            key = _normalised(node)
            if statements.get(key, 0) > 0:
                statements[key] -= 1
                statements_left_out += 1
                continue
        kept.append(node)
    text = _written(program_text.splitlines(), kept)
    told = {
        "package": package.name,
        "functions_left_out": left_out,
        "statements_left_out": statements_left_out,
        "functions_kept": [node.name for node in kept if isinstance(node, ast.FunctionDef)],
        "statements_kept": sum(1 for node in kept if not isinstance(node, ast.FunctionDef)),
        "differing": differing,
        "lines": len(text.splitlines()),
    }
    return text, told


def same_definitions(first_text: str, second_text: str) -> dict[str, Any]:
    """Whether two sources define the same functions and have the same statements at their top level, in whatever order.

    For each: the names of the functions only it defines, the functions both
    define otherwise, and the number of statements at the top level that
    only it has. ``same`` when there is none of these. The comparison is of
    syntax trees without positions and docstrings.
    """
    trees = [_parse(text, "a source that is compared") for text in (first_text, second_text)]
    functions = [{name: _normalised(node) for name, node in _functions(tree).items()} for tree in trees]
    counts: list[dict[str, int]] = []
    for tree in trees:
        found: dict[str, int] = {}
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                key = _normalised(node)
                found[key] = found.get(key, 0) + 1
        counts.append(found)
    only = [sorted(name for name in functions[index] if name not in functions[1 - index]) for index in (0, 1)]
    otherwise = sorted(name for name in functions[0] if name in functions[1] and functions[0][name] != functions[1][name])
    statements_only = [sum(max(0, number - counts[1 - index].get(key, 0)) for key, number in counts[index].items()) for index in (0, 1)]
    return {
        "same": not (only[0] or only[1] or otherwise or statements_only[0] or statements_only[1]),
        "functions_only_in_the_first": only[0],
        "functions_only_in_the_second": only[1],
        "functions_defined_otherwise": otherwise,
        "statements_only_in_the_first": statements_only[0],
        "statements_only_in_the_second": statements_only[1],
    }


def _assigned(tree: ast.Module) -> set[str]:
    """The names the statements at the top level of a source bind, other than by a definition of a function or an import."""
    return {
        item.id
        for node in tree.body
        if not isinstance(node, ast.FunctionDef | ast.Import | ast.ImportFrom)
        for item in ast.walk(node)
        if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)
    }


def rebound_names(package_dir: Path | str, actor_program_text: str) -> list[str]:
    """The constants and the state of a package that the program of a session binds again at its top level. Static.

    A package binds names at its top level: its constants, its tables, the
    state its functions keep. A program that is loaded after it and assigns
    one of these names again changes what every function of the package
    reads. For a session that may replace what it likes that is its own
    affair; for the part of a task that runs with a shared package it is a
    second version of what is shared. An import is not counted: it binds the
    same module wherever it stands. ``ValueError`` when the package cannot be
    used or the program does not parse.
    """
    package = load_package(package_dir)
    bound: set[str] = set()
    for file in package.files:
        bound |= _assigned(ast.parse(file.text))
    return sorted(bound & _assigned(_parse(actor_program_text, "the program of the session")))


def package_diff(earlier_dir: Path | str, revised_dir: Path | str) -> dict[str, Any]:
    """What became of each function of an earlier package in a revised one. Static: nothing is run.

    ``identical``, ``changed`` (the same name, another body) and ``removed``
    are functions of the earlier package; ``new`` are functions only the
    revised one defines. Lines are counted for each, and the statements at
    the top level are counted as in both, only earlier, only revised. It
    tells what was kept and what was not; whether a changed function was
    generalised or replaced is said by whoever changed it, and read against
    this.
    """
    packages = [load_package(directory) for directory in (earlier_dir, revised_dir)]
    functions: list[dict[str, ast.FunctionDef]] = []
    statements: list[dict[str, int]] = []
    for package in packages:
        found: dict[str, ast.FunctionDef] = {}
        counted: dict[str, int] = {}
        for file in package.files:
            for node in ast.parse(file.text).body:
                if isinstance(node, ast.FunctionDef):
                    found.setdefault(node.name, node)
                else:
                    key = _normalised(node)
                    counted[key] = counted.get(key, 0) + 1
        functions.append(found)
        statements.append(counted)
    earlier, revised = functions
    identical = sorted(name for name in earlier if name in revised and _normalised(earlier[name]) == _normalised(revised[name]))
    changed = sorted(name for name in earlier if name in revised and name not in identical)
    removed = sorted(name for name in earlier if name not in revised)
    new = sorted(name for name in revised if name not in earlier)
    both = sum(min(number, statements[1].get(key, 0)) for key, number in statements[0].items())
    return {
        "earlier": packages[0].name,
        "revised": packages[1].name,
        "files": {"earlier": [file.path for file in packages[0].files], "revised": [file.path for file in packages[1].files]},
        "identical": identical,
        "changed": changed,
        "removed": removed,
        "new": new,
        "lines": {
            "identical": sum(_lines(earlier[name]) for name in identical),
            "changed_earlier": sum(_lines(earlier[name]) for name in changed),
            "changed_revised": sum(_lines(revised[name]) for name in changed),
            "removed": sum(_lines(earlier[name]) for name in removed),
            "new": sum(_lines(revised[name]) for name in new),
            "earlier_in_all": sum(len(file.text.splitlines()) for file in packages[0].files),
            "revised_in_all": sum(len(file.text.splitlines()) for file in packages[1].files),
        },
        "statements_at_the_top_level": {
            "in_both": both,
            "earlier_only": sum(statements[0].values()) - both,
            "revised_only": sum(statements[1].values()) - both,
        },
    }


def parts_of(source: str) -> list[tuple[int, str]]:
    """The parts of a source that ran, each as the line its text starts at and its name, in the order of the source.

    The parts of an assembled source are the files of its package
    (``package/<file>``) and the session's own program (``program.py``),
    read from the comment lines :func:`assemble` wrote; what the framework
    composed after them (the call of the planner) is the part ``planner``.
    A source that was not assembled is ``program.py`` from its first line.
    """
    parts: list[tuple[int, str]] = []
    for number, line in enumerate(source.splitlines(), start=1):
        if line.startswith(MARK_PACKAGE):
            found = _PART.search(line)
            parts.append((number + 1, f"{PART_PACKAGE}{found.group(1)}" if found else PART_PACKAGE.rstrip("/")))
        elif line == MARK_PROGRAM:
            parts.append((number + 1, PART_PROGRAM))
        elif line == MARK_COMPOSED:
            parts.append((number, "planner"))
    if not parts or parts[0][0] > 2:
        parts.insert(0, (1, PART_PROGRAM))
    return parts


def part_of_line(parts: Sequence[tuple[int, str]], line: int) -> str:
    """The name of the part of a source that ``line`` is in (:func:`parts_of`)."""
    name = parts[0][1] if parts else PART_PROGRAM
    for first, part in parts:
        if line >= first:
            name = part
    return name


def execution_record(rows: Sequence[Mapping[str, Any]], source: str, shared_skills: Sequence[str] = ()) -> dict[str, Any]:
    """Which functions sent the control steps of each executed skill of an episode, by the part of the source they are in.

    ``rows`` are the rows of the public record of an episode, in its order;
    ``source`` is the source that ran (what the plan of the episode names as
    its program, composed with the declaration or not: lines are the same up
    to the call of the planner). ``shared_skills`` are the names of the
    skills whose entries the declaration took from the package
    (:func:`expand_declaration`).

    Read from the record: the planner's rows that open and close an
    executed skill (``step_start``, ``step``), the rows ``call_origin`` that
    name the functions on the call stack of each tool call
    (framework 0.14.0), and the control steps with the call each was sent
    in. For every executed skill: the function the planner called (the
    outermost frame) with its part; the tool calls that send control steps
    and the control steps they sent, in all and those for which every
    function on the stack is a function of the package; each function with
    the calls and steps it was on the stack for; and the gripper commands
    with their stacks. Control steps sent outside an executed skill (in
    ``finish``) are told apart. Steps the host itself sent (the hold before
    a declaration stands) belong to no function and are not counted.

    A record made before the rows existed has no origin for any call:
    ``calls_with_an_origin`` is 0 then and nothing is claimed.
    """
    parts = parts_of(source)
    steps_of_call: dict[int, int] = {}
    for row in rows:
        if row.get("record") == "step" and row.get("phase") != "hold" and type(row.get("call_index")) is int:
            steps_of_call[row["call_index"]] = steps_of_call.get(row["call_index"], 0) + 1

    def fresh(index: int | None, skill: str | None, key: str | None) -> dict[str, Any]:
        return {
            "index": index,
            "skill": skill,
            "key": key,
            "shared_entry": None if skill is None else skill in shared_skills,
            "execute_function": None,
            "execute_part": None,
            "status": None,
            "judgement": None,
            "motion_calls": 0,
            "control_steps": 0,
            "motion_calls_by_package_functions_only": 0,
            "control_steps_by_package_functions_only": 0,
            "motion_calls_without_an_origin": 0,
            "functions": {},
            "gripper": [],
        }

    executed: list[dict[str, Any]] = []
    outside = fresh(None, None, None)
    current: dict[str, Any] | None = None
    origins = 0
    seen: set[int] = set()

    def count(entry: dict[str, Any], tool: str, index: int | None, chain: list[tuple[str, str]]) -> None:
        sent = steps_of_call.get(index, 0) if index is not None else 0
        entry["motion_calls"] += 1
        entry["control_steps"] += sent
        if not chain:
            entry["motion_calls_without_an_origin"] += 1
        elif all(part.startswith(PART_PACKAGE) for _name, part in chain):
            entry["motion_calls_by_package_functions_only"] += 1
            entry["control_steps_by_package_functions_only"] += sent
        if chain and entry["execute_function"] is None:
            entry["execute_function"], entry["execute_part"] = chain[0]
        for name, part in dict.fromkeys(chain):
            told = entry["functions"].setdefault(f"{part}:{name}", {"function": name, "part": part, "motion_calls": 0, "control_steps": 0})
            told["motion_calls"] += 1
            told["control_steps"] += sent
        if tool in GRIPPER_TOOLS:
            entry["gripper"].append({"tool": tool, "call_index": index, "control_steps": sent, "by": [[name, part] for name, part in chain]})

    by_call: dict[int, list[tuple[str, str]]] = {}
    for row in rows:
        if row.get("event") == "call_origin" and type(row.get("call_index")) is int:
            origins += 1
            by_call[row["call_index"]] = [
                (str(item[0]), part_of_line(parts, int(item[1])))
                for item in row.get("by") or ()
                if isinstance(item, list | tuple) and len(item) == 2 and type(item[1]) is int
            ]
    for row in rows:
        planner = row.get("planner") if row.get("event") == "skill_search" else None
        if isinstance(planner, Mapping) and planner.get("kind") == "step_start":
            current = fresh(planner.get("index"), planner.get("skill"), planner.get("key"))
            executed.append(current)
            continue
        if isinstance(planner, Mapping) and planner.get("kind") == "step" and current is not None:
            execution = planner.get("execution") if isinstance(planner.get("execution"), Mapping) else {}
            current["status"], current["judgement"] = execution.get("status"), planner.get("judgement")
            current = None
            continue
        index = row.get("call_index")
        tool = None
        if row.get("event") == "call_origin":
            tool = row.get("tool")
        elif row.get("record") == "step" and row.get("phase") != "hold" and type(index) is int and index not in by_call:
            tool = row.get("action")  # a record without origins, or a call without one: counted, with no stack
        if not isinstance(tool, str) or tool.rsplit(".", 1)[-1] not in MOTION_TOOLS or type(index) is not int or index in seen:
            continue
        seen.add(index)
        count(current if current is not None else outside, tool.rsplit(".", 1)[-1], index, by_call.get(index, []))
    for entry in (*executed, outside):
        entry["functions"] = sorted(entry["functions"].values(), key=lambda told: (-told["control_steps"], told["part"], told["function"]))
    return {
        "calls_with_an_origin": origins,
        "parts": [name for _first, name in parts],
        "executed": executed,
        "outside_an_executed_skill": outside,
    }


def function_record(rows: Sequence[Mapping[str, Any]], source: str, function: str) -> dict[str, Any]:
    """What the public record of an episode shows of one function of the source that ran (framework 0.39.0).

    A function of a package that is no shared skill is no step of the planner: no row of the planner names it. What
    the record does show is every tool call that was made while the function was on the call stack (the rows
    ``call_origin``, which name the functions on the stack of each tool call with their lines) and the control steps
    those calls sent. ``rows`` and ``source`` as for :func:`execution_record`. Returns the tool calls and the control
    steps with the function on the stack, in all, by tool and by the part of the source its frame was in (a file of
    the package, or the session's own program when that defines a function of the name again); the first and the
    last control step of those calls; and the same by the executed skill of the planner the calls were made under
    (``skill`` None for calls outside an executed skill). A record without ``call_origin`` rows shows nothing of a
    function: ``calls_with_an_origin`` is 0 then and nothing is claimed.
    """
    parts = parts_of(source)
    steps_of_call: dict[int, int] = {}
    for row in rows:
        if row.get("record") == "step" and row.get("phase") != "hold" and type(row.get("call_index")) is int:
            steps_of_call[row["call_index"]] = steps_of_call.get(row["call_index"], 0) + 1

    def fresh(skill: str | None, index: Any) -> dict[str, Any]:
        return {"skill": skill, "index": index, "status": None, "judgement": None, "tool_calls": 0, "control_steps": 0}

    told: dict[str, Any] = {"function": function, "calls_with_an_origin": 0, "tool_calls": 0, "control_steps": 0, "by_tool": {}, "by_part": {}, "first_step": None, "last_step": None}
    under: list[dict[str, Any]] = []
    outside = fresh(None, None)
    current: dict[str, Any] | None = None
    for row in rows:
        planner = row.get("planner") if row.get("event") == "skill_search" else None
        if isinstance(planner, Mapping) and planner.get("kind") == "step_start":
            current = fresh(planner.get("skill"), planner.get("index"))
            continue
        if isinstance(planner, Mapping) and planner.get("kind") == "step" and current is not None:
            execution = planner.get("execution") if isinstance(planner.get("execution"), Mapping) else {}
            current["status"], current["judgement"] = execution.get("status"), planner.get("judgement")
            if current["tool_calls"]:
                under.append(current)
            current = None
            continue
        if row.get("event") != "call_origin" or type(row.get("call_index")) is not int:
            continue
        told["calls_with_an_origin"] += 1
        frames = [part_of_line(parts, int(item[1])) for item in row.get("by") or () if isinstance(item, list | tuple) and len(item) == 2 and type(item[1]) is int and str(item[0]) == function]
        if not frames:
            continue
        sent = steps_of_call.get(row["call_index"], 0)
        tool = str(row.get("tool")).rsplit(".", 1)[-1]
        told["tool_calls"] += 1
        told["control_steps"] += sent
        told["by_tool"][tool] = told["by_tool"].get(tool, 0) + 1
        for part in dict.fromkeys(frames):
            told["by_part"][part] = told["by_part"].get(part, 0) + 1
        if type(row.get("step_index")) is int:
            told["first_step"] = row["step_index"] if told["first_step"] is None else told["first_step"]
            told["last_step"] = row["step_index"] + sent
        entry = current if current is not None else outside
        entry["tool_calls"] += 1
        entry["control_steps"] += sent
    if current is not None and current["tool_calls"]:
        under.append(current)  # a skill the record never closed
    if outside["tool_calls"]:
        under.append(outside)
    return {**told, "by_tool": dict(sorted(told["by_tool"].items())), "under": under}


def part_digest(source: str, file: str) -> str | None:
    """The digest of a file of a package as the assembled source that ran names it (:func:`assemble`); None when it names no such file."""
    found = re.search(re.escape(MARK_PACKAGE) + r" `[^`\n]*`, file " + re.escape(file) + r", sha256 ([0-9a-f]{64})", source)
    return found.group(1) if found else None
