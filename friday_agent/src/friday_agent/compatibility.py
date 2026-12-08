"""Whether the code of a shared library can be loaded with the program of any task (framework 0.46.0).

The user's instruction of 2026-12-07 (PROJECT.md D117): "Check shared-library
compatibility before publication. ... Give the Curator an accurate account of
the available interfaces and built-ins before it writes code. At hand-over,
check the entire candidate package under the same compatibility rules a
downstream Actor faces. If a dependency is unavailable, tell the Curator which
library function references which missing name, so it can correct the code at
its source. Keep compatibility and behavioral verification separate. A
compatible candidate may enter the frontier with its actual evidence and
scope, including `behavior unverified` where appropriate."

What a downstream Actor faces. The files of the library and the program of a
task are loaded as one source, and that source is checked before any episode
(:func:`friday_agent.development.program_refusal`): a name it reads that
neither it nor the executor nor the tools give is refused. A name a function
of the library reads and the library does not define is therefore a name every
later task has to define, whether or not its program calls that function, and
the refusal reaches the Actor of that task, who did not write the function.
In the first sequence that ran with the fifth version of the cycle's harness a
candidate read ``isinstance``, which no program was given then; the host
computed the open name when the candidate was handed over
(:func:`friday_agent.skill_package.check_package`, ``open_names``) and did not
use it, the Curator was given no text that says which names a program has, and
both sessions that adapted a copy of a part to the candidate were refused for
a name of the library.

This module is that check, made where the code is written. :func:`missing_names`
reads the package by itself, by the rule of the Actor's check, and tells each
missing name with the function that reads it; :func:`refusals` are the texts a
Curator is given; :func:`record` is what the host keeps. The check reads
names and runs nothing: it says nothing of what the code does, and the record
of it is kept apart from the evidence of an entry.

A cycle runs with it only where its registration, or an addendum of it, says
so (:data:`TERM`): a cycle that does not name it is what it was.
"""

from __future__ import annotations

import ast
import hashlib
import json
import symtable
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION, skill_package
from friday_agent.isolation.loading import SOURCE_FILE, executor_names

TERM = "library_compatibility"      # the key of a registration under which a cycle runs with this check and its texts
API_FILE = "api.md"                 # in a Curator's workspace: the text a session that prepares a task is given of what a program has
RULE = "friday_agent.compatibility.missing_names"

# The line of a Curator's task that names `api.md`, put before the line on `skill_guide.md`.
GIVEN_MARK = "- `skill_guide.md`: how a skill model is written, checked and run by the planner; section 12"
GIVEN_LINE = (
    f"- `{API_FILE}`: what every program has, as a session that prepares a task is told it: the names of the language (the built-in\n"
    "  names, the data classes, the one import) and the public tools, with the tools this host cannot answer. The functions\n"
    "  of the package run under the same rules as a program, because the program of a task is loaded together with the whole\n"
    "  package. Before your hand-over is taken the host reads every function of your package: a function that reads a name\n"
    f"  the package does not define and `{API_FILE}` does not list is refused, with the function and the name, and you correct\n"
    "  it in the package. That check reads names and runs nothing, so it says nothing of what your code does: an entry that\n"
    "  passes it and that no run has checked is offered as compatible, with its behaviour unverified.\n"
)
# What section 12 of the guide says of a name the shared code leaves to a task, in the copy a Curator is given.
GUIDE_SWAPS = (
    ("from a task: what a task needs to be different is a role or a parameter of the binding, a fact the task's\n"
     "  `observe` returns, or a function the task defines under a name of its own that the shared code calls.",
     "from a task: what a task needs to be different is a role or a parameter of the binding, or a fact the task's\n"
     "  `observe` returns.",
     "what a task may set of a shared skill"),
    ("  shared is the same in every task that uses it. A function the package calls and does not define has to be\n"
     "  defined by every task.",
     "  shared is the same in every task that uses it. A function of the package reads only names the package defines\n"
     f"  and the names every program has (`{API_FILE}`): a later task's program is loaded with the whole package, so the\n"
     "  host refuses a package in which a function reads another name, and says which function and which name.",
     "the sentence on a name the package does not define"),
    ("it is loaded, every function its entries name is there) and each task's part is checked with it as in section 9.",
     "it is loaded, every function its entries name is there, no function of it reads a name that nothing gives it)\n"
     "and each task's part is checked with it as in section 9.",
     "the sentence on the check of the package by itself"),
)
# What `library_scope.md` and `frontier.md` say of an entry whose package passed the check, and of one no run has checked.
COMPATIBLE_LINE = (
    "compatibility: its package passed the host's check of names when it was handed over (every name its code reads is defined by the "
    "library or given to every program). That check runs nothing and says nothing of what the code does."
)
UNVERIFIED_LINE = "behaviour unverified: no run was made to check it in any task."


def _given(tool_names: Sequence[str]) -> frozenset[str]:
    names = executor_names()
    return frozenset((*names["builtins"], *names["constructors"], *(name.split(".")[0] for name in tool_names)))


def missing_names(directory: Path | str, tool_names: Sequence[str] = ()) -> dict[str, Any]:
    """The names the sources of a package read that neither they, the executor nor the tools give, each with the function that reads it. Static.

    The rule is the one of :func:`friday_agent.isolation.loading.undefined_names`, which the check of a program
    uses, applied to the package by itself: a name is bound at the top level of the package (an assignment, a
    ``def``, an ``import``) or it is given (the built-in names, the data classes, the tools); a name a function reads
    that is neither is missing, wherever in the function it is read (a nested function, a lambda, a comprehension).
    ``functions``: by the name of a function defined at the top level, its file, the line of its ``def`` and each
    missing name with the line of the file it is first read at. ``top_level``: the same for a statement outside
    every function. ``names``: every missing name. ``read`` is False, with ``problems``, for a package that cannot be
    read or parsed (:func:`friday_agent.skill_package.check_package` says why, and refuses it).
    """
    package, problems = skill_package._read(directory)
    told: dict[str, Any] = {"read": False, "problems": list(problems), "functions": {}, "top_level": [], "names": [], "functions_read": 0}
    if package is None or problems:
        return told
    together = "\n\n".join(file.text.rstrip() + "\n" for file in package.files)
    starts: list[tuple[int, str]] = []      # the line of the sources read together that a file starts at
    line = 1
    for file in package.files:
        starts.append((line, file.path))
        line += len(file.text.rstrip().splitlines()) + 2

    def placed(number: int) -> tuple[str, int]:
        part, first = starts[0][1], starts[0][0]
        for start, name in starts:
            if number >= start:
                part, first = name, start
        return part, number - first + 1

    try:
        tree = ast.parse(together)
        module = symtable.symtable(together, SOURCE_FILE, "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        return {**told, "problems": [f"the sources of the package do not parse together: {error}"]}
    given = _given(tool_names)
    bound = {symbol.get_name() for symbol in module.get_symbols() if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()}

    def reads(table: symtable.SymbolTable) -> set[str]:
        """The global names a scope reads, with the scopes inside it."""
        found = {symbol.get_name() for symbol in table.get_symbols() if symbol.is_referenced() and symbol.is_global()}
        for child in table.get_children():
            found |= reads(child)
        return found

    def first_line(node: ast.AST, name: str, default: int) -> int:
        lines = [item.lineno for item in ast.walk(node) if isinstance(item, ast.Name) and item.id == name and isinstance(item.ctx, ast.Load)]
        return min(lines) if lines else default

    defs = {(node.name, node.lineno): node for node in tree.body if isinstance(node, ast.FunctionDef)}
    outside = [node for node in tree.body if not isinstance(node, ast.FunctionDef)]
    top = {symbol.get_name() for symbol in module.get_symbols() if symbol.is_referenced()}
    functions: dict[str, Any] = {}
    for child in module.get_children():
        node = defs.get((child.get_name(), child.get_lineno())) if child.get_type() == "function" else None
        if node is None:
            top |= reads(child)      # a lambda or a comprehension of a statement outside every function
            continue
        missing = sorted(reads(child) - bound - given)
        if missing and node.name not in functions:
            file, at = placed(node.lineno)
            functions[node.name] = {"file": file, "line": at, "missing": [{"name": name, "line": placed(first_line(node, name, node.lineno))[1]} for name in missing]}
    top_level = []
    for name in sorted(top - bound - given):
        lines = [first_line(node, name, 0) for node in outside]
        lines += [first_line(part, name, 0) for node in defs.values() for part in (*node.decorator_list, *node.args.defaults, *[item for item in node.args.kw_defaults if item is not None])]
        at = min((number for number in lines if number), default=1)
        file, where = placed(at)
        top_level.append({"file": file, "line": where, "name": name})
    names = sorted({item["name"] for told_of in functions.values() for item in told_of["missing"]} | {item["name"] for item in top_level})
    return {"read": True, "problems": [], "functions": functions, "top_level": top_level, "names": names, "functions_read": len(defs)}


def program_check(directory: Path | str, tool_names: Sequence[str] = ()) -> str | None:
    """What the check of a program says of the package loaded with a program that defines nothing: its refusal, or None. Static.

    It is the check a hand-over of an Actor is put to (:func:`friday_agent.development.program_refusal`), made on the
    source a later task would run with nothing of its own in it. Where it refuses, every later task is refused for
    the package alone. :func:`missing_names` reads the same names by the same rule and tells which function reads
    each; this is that check itself, made beside it, so that the two cannot say different things unnoticed. None
    for a package that cannot be read: the package's own check refuses that.
    """
    from friday_agent import development

    try:
        assembled = skill_package.assemble(directory, "result = None\n")
    except ValueError:
        return None
    refused = development.program_refusal(assembled, tuple(tool_names))
    return None if refused is None else skill_package.relocate(refused, assembled)


def refusals(found: Mapping[str, Any], program: str | None = None) -> list[str]:
    """Why a package cannot be the library of a later task, as texts about the package only: each function with the names it reads that nothing gives it. Empty when there is none.

    ``program``: what :func:`program_check` said of the package. Where it refuses and no name was found missing, its
    refusal is told as it is: the package is not taken on the word of one reading while the check every later task
    is put to refuses it.
    """
    lines = []
    for name, told in sorted((found.get("functions") or {}).items(), key=lambda item: (item[1]["file"], item[1]["line"])):
        read = ", ".join(f"`{item['name']}` (line {item['line']})" for item in told["missing"])
        fix = " or ".join(f"define `{item['name']}` in the package" for item in told["missing"])
        lines.append(
            f"package/{told['file']}: the function `{name}` (line {told['line']}) reads {read}, which the package does not define and no program is given "
            f"(`{API_FILE}` lists the names a program has). The program of every later task is loaded together with the whole package and is refused when a function of the "
            f"package reads such a name, whether or not that task calls the function. Correct it in `{name}`: {fix}, or write the function without it"
        )
    for told in found.get("top_level") or ():
        lines.append(
            f"package/{told['file']}, line {told['line']}: a statement outside every function reads `{told['name']}`, which the package does not define and no program is given "
            f"(`{API_FILE}` lists the names a program has): the package could not be loaded with the program of any task"
        )
    if program is not None and not lines:
        lines.append(f"package: loaded with a program that defines nothing, the package is refused by the check the program of every task is put to: {program}")
    return lines


def record(found: Mapping[str, Any], tool_names: Sequence[str] = (), program: str | None = None) -> dict[str, Any]:
    """What the host keeps of one check: that it was made, by which rule and against which names, and what it found. Nothing of what the code does.

    ``program``: what :func:`program_check` said of the package, kept beside what was found of its functions.
    """
    names = executor_names()
    given = {"builtins": list(names["builtins"]), "data_classes": list(names["constructors"]), "tools": sorted({name.split(".")[0] for name in tool_names})}
    return {
        "checked": bool(found.get("read")), "compatible": bool(found.get("read")) and not found.get("names") and program is None, "rule": RULE, "framework_version": FRAMEWORK_VERSION,
        "the_check_of_a_program_on_the_package_with_a_program_that_defines_nothing": "passes" if program is None else program,
        "what": "a static reading of names: every name a function of the package reads is defined by the package or given to every program; nothing was run, and it says nothing of behaviour",
        "names_given_sha256": hashlib.sha256(json.dumps(given, sort_keys=True).encode("utf-8")).hexdigest(), "names_added_by_the_framework": list(names.get("added") or ()),
        "functions_read": int(found.get("functions_read") or 0),
        "missing": [{"function": name, "file": told["file"], "line": told["line"], "names": [item["name"] for item in told["missing"]]} for name, told in sorted((found.get("functions") or {}).items())]
        + [{"function": None, "file": told["file"], "line": told["line"], "names": [told["name"]]} for told in found.get("top_level") or ()],
    }


def _swap(text: str, old: str, new: str, *, what: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"the check of a library's compatibility changes {what}, which the text holds {text.count(old)} times")
    return text.replace(old, new)


def guide_text(text: str) -> str:
    """The guide a Curator is given, with what section 12 says of a name the shared code does not define told by the rule of this check."""
    for old, new, what in GUIDE_SWAPS:
        text = _swap(text, old, new, what=what)
    return text


def curator_text(text: str) -> str:
    """A Curator's task with the line on ``api.md`` and the check of names, put where the task lists what the session is given."""
    if text.count(GIVEN_MARK) != 1:
        raise ValueError(f"the check of a library's compatibility puts the line on `{API_FILE}` before the line on `skill_guide.md`, which the text holds {text.count(GIVEN_MARK)} times")
    return text.replace(GIVEN_MARK, GIVEN_LINE + GIVEN_MARK)
