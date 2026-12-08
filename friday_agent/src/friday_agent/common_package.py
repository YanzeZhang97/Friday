"""The common package (framework 0.32.0): helper functions every preparation is given, apart from the skill library.

The user's decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73, decision 3, and D75, decision 2): "Basic utilities
can be common; learned retry, recovery, and selection policies belong to the learned package", and of the common
part: "strip comments and docstrings that recount earlier episodes, failures, tuned choices, or remedies from the
common package supplied to every arm. Keep the API contracts, including units, coordinate frames, return values, and
cancellation semantics. Preserve the original source for provenance and apply the same cleaned common package to all
arms."

What is done here, by rule and without running any of the code:

- :func:`cut` takes a registered list of functions out of the one source file of a released library: those
  functions and the statements at the top level that bind a name they read, each as it stands. The cut has to be
  closed (a cut function reads no function outside the cut). Two tables the helpers write to (:data:`TABLES`) stay
  with the library, whose own code keeps much more in them.
- :func:`without_comments` removes every comment, and nothing else: the syntax tree is the same.
- :func:`common_text` writes ``common.py``: the cleaned code in the order of the source, each function under a
  comment that states its contract. The contracts are given by the operator (a registered text) and are comments,
  so that the code of a function is what it was.
- :func:`relayout` writes a released library as two files, ``common.py`` and its own source without what moved, and
  refuses unless every shared skill keeps its identity by the library's own rule
  (:func:`friday_agent.library.implementation_sha256`): the same functions and the same statements, in two files.
- :func:`empty_library` writes the package of a preparation without a library: the same ``common.py``, an empty
  catalog, and a file that binds the two tables with the keys the helpers read.

The released library itself is never changed: it is the record of where every line came from.
"""

from __future__ import annotations

import ast
import builtins
import hashlib
import io
import json
import shutil
import tokenize
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library, skill_package

COMMON_FILE = "common.py"
STATE_FILE = "state.py"
TABLES = ("report", "STATE")
EMPTY_NAME = "empty_library"
HEADER = """# Common helper functions over the public tools. This file is the same in every preparation and holds no skill.
# Lengths are metres and angles radians unless a name says degrees; positions and poses are in the robot's base
# frame; a quaternion is (w, x, y, z). The comment above a function says what it takes, what it returns and what
# it keeps. Three tables carry what the helpers keep during an episode: FLAGS (below), and `report` and `STATE`,
# which another file of the package binds.
"""
STATE_HEADER = "# The two tables the helpers of common.py write to, with the keys those helpers read.\n"
EMPTY_README = """# The skill library of this preparation

This library shares no skill: `skill_model.json`, the skill catalog, lists none.

`common.py` holds the common helper functions; the comment above each says what it takes and returns. `state.py`
binds the two tables those helpers write to (`report`, `STATE`).
"""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _bound(node: ast.stmt) -> list[str]:
    """The names a statement at the top level binds."""
    if isinstance(node, ast.Import | ast.ImportFrom):
        return [(alias.asname or alias.name).split(".")[0] for alias in node.names]
    return [item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)]


def _loads(node: ast.AST) -> set[str]:
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Load)}


def cut(source: str, names: Sequence[str]) -> dict[str, Any]:
    """The named functions of ``source`` and the statements they read, as they stand, and the source without them.

    ``as_it_stands``: the cut, with its comments. ``library``: the source with the lines of what was cut taken out
    and nothing else changed (a run of more than two empty lines becomes two). ``functions`` and ``statements``:
    what moved, in the order of the source. ``tables``: for each of :data:`TABLES`, the keys the cut functions read
    by subscript, and ``table_entries`` the source's own entries under those keys. ``ValueError`` when a name is not
    a function of the source, when the cut is not closed, when a cut function has a docstring (a text nobody ruled
    on), or when a statement that moves reads a name that does not.
    """
    tree = ast.parse(source)
    lines = source.splitlines()
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    missing = [name for name in names if name not in functions]
    if missing:
        raise ValueError(f"not a function of the source: {', '.join(missing)}")
    chosen = set(names)
    told = [name for name in names if ast.get_docstring(functions[name]) is not None]
    if told:
        raise ValueError(f"a cut function has a docstring, which the rule on comments does not cover: {', '.join(told)}")
    read: set[str] = set()
    for name in names:
        read |= _loads(functions[name])
    outside = sorted(read & set(functions) - chosen)
    if outside:
        raise ValueError(f"the cut is not closed: it reads {', '.join(outside)}")
    statements = [node for node in tree.body if not isinstance(node, ast.FunctionDef) and set(_bound(node)) & read and not set(_bound(node)) & set(TABLES)]
    moving = {name for node in statements for name in _bound(node)}
    for node in statements:
        open_reads = sorted(_loads(node) - moving - set(dir(builtins)))
        if open_reads:
            raise ValueError(f"a statement that moves (line {node.lineno}) reads {', '.join(open_reads)}, which does not move")
    moved = sorted([*statements, *(functions[name] for name in names)], key=lambda node: node.lineno)
    starts = [node.lineno for node in tree.body]
    if len(set(starts)) != len(starts):
        raise ValueError("two statements at the top level share a line")
    gone: set[int] = set()
    for node in moved:
        gone |= set(range(node.lineno, node.end_lineno + 1))
    kept: list[str] = []
    for number, line in enumerate(lines, start=1):
        if number in gone:
            continue
        if not line.strip() and len(kept) >= 2 and not kept[-1].strip() and not kept[-2].strip():
            continue
        kept.append(line)
    pieces = []
    for node in moved:
        text = "\n".join(lines[node.lineno - 1 : node.end_lineno])
        pieces.append(("\n\n" if isinstance(node, ast.FunctionDef) else "") + text)
    tables: dict[str, list[str]] = {}
    entries: dict[str, dict[str, str]] = {}
    for table in TABLES:
        keys = sorted(
            {
                item.slice.value
                for name in names
                for item in ast.walk(functions[name])
                if isinstance(item, ast.Subscript) and isinstance(item.ctx, ast.Load) and isinstance(item.value, ast.Name) and item.value.id == table
                and isinstance(item.slice, ast.Constant) and isinstance(item.slice.value, str)
            }
        )
        if table not in read:
            continue
        literal = next((node.value for node in tree.body if isinstance(node, ast.Assign) and table in _bound(node) and isinstance(node.value, ast.Dict)), None)
        if literal is None:
            raise ValueError(f"the source does not bind `{table}` to a table at its top level")
        given = {key.value: ast.unparse(value) for key, value in zip(literal.keys, literal.values, strict=True) if isinstance(key, ast.Constant)}
        absent = [key for key in keys if key not in given]
        if absent:
            raise ValueError(f"`{table}` of the source has no entry {', '.join(absent)}, which a cut function reads")
        tables[table] = keys
        entries[table] = {key: given[key] for key in given if key in keys}
    return {
        "as_it_stands": "\n".join(pieces).lstrip("\n") + "\n",
        "library": "\n".join(kept).rstrip("\n") + "\n",
        "functions": [node.name for node in moved if isinstance(node, ast.FunctionDef)],
        "statements": [name for node in moved if not isinstance(node, ast.FunctionDef) for name in _bound(node)],
        "tables": tables,
        "table_entries": entries,
        "_moved": [(node, "\n".join(lines[node.lineno - 1 : node.end_lineno])) for node in moved],
    }


def without_comments(text: str) -> str:
    """``text`` without its comments; a line that held a comment only is dropped. The syntax tree is the same."""
    lines = text.splitlines()
    cuts: dict[int, int] = {}
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT:
            cuts[token.start[0]] = token.start[1]
    kept = []
    for number, line in enumerate(lines, start=1):
        if number in cuts:
            line = line[: cuts[number]].rstrip()
            if not line.strip():
                continue
        kept.append(line)
    cleaned = "\n".join(kept) + "\n"
    if ast.dump(ast.parse(cleaned)) != ast.dump(ast.parse(text)):
        raise ValueError("taking the comments out changed the code")
    return cleaned


def common_text(cut_of_source: Mapping[str, Any], contracts: Mapping[str, Sequence[str]]) -> str:
    """``common.py``: the cut without its comments, each function under the comment that states its contract.

    ``contracts``: the name of a cut function, or of a name a moved statement binds, to the lines of its comment.
    Every function has one; a statement may. ``ValueError`` when a function has none or a contract names nothing.
    """
    names = set(cut_of_source["functions"]) | set(cut_of_source["statements"])
    unknown = sorted(set(contracts) - names)
    if unknown:
        raise ValueError(f"a contract for what is not in the cut: {', '.join(unknown)}")
    without = [name for name in cut_of_source["functions"] if not contracts.get(name)]
    if without:
        raise ValueError(f"a cut function without a contract: {', '.join(without)}")
    parts = [HEADER.rstrip("\n")]
    for node, text in cut_of_source["_moved"]:
        function = isinstance(node, ast.FunctionDef)
        keys = [node.name] if function else _bound(node)
        comment = [f"# {line}" for key in keys for line in contracts.get(key, ())]
        code = without_comments(text + "\n").rstrip("\n")
        parts.append(("\n\n" if function else "") + "\n".join([*comment, code]))
    return "\n".join(parts) + "\n"


def state_text(cut_of_source: Mapping[str, Any]) -> str:
    """``state.py`` of an empty library: the tables with the keys the cut functions read, as the source binds them."""
    lines = [STATE_HEADER.rstrip("\n")]
    for table, entries in cut_of_source["table_entries"].items():
        lines.append(f"{table} = {{" + ", ".join(f"{json.dumps(key)}: {value}" for key, value in entries.items()) + "}")
    return "\n".join(lines) + "\n"


def _one_source(source_dir: Path | str) -> tuple[skill_package.Package, skill_package.PackageFile]:
    package = skill_package.load_package(source_dir)
    if len(package.files) != 1:
        raise ValueError("the common part is cut out of a library of one source file")
    return package, package.files[0]


def relayout(source_dir: Path | str, target_dir: Path | str, *, names: Sequence[str], contracts: Mapping[str, Sequence[str]], tool_names: Sequence[str] = ()) -> dict[str, Any]:
    """Write a released library as ``common.py`` and its own source without what moved; return the record of it.

    Refuses (``ValueError``, nothing usable written) unless the package passes its static check, every function is
    the function it was, and every shared skill has the identity it had in the release.
    """
    source_dir, target_dir = Path(source_dir), Path(target_dir)
    package, file = _one_source(source_dir)
    if file.path == COMMON_FILE:
        raise ValueError(f"the library's own source is named {COMMON_FILE}")
    taken = cut(file.text, names)
    common = common_text(taken, contracts)
    target_dir.mkdir(parents=True, exist_ok=False)
    (target_dir / COMMON_FILE).write_text(common, encoding="utf-8")
    (target_dir / file.path).write_text(taken["library"], encoding="utf-8")
    for name in (skill_package.README_FILE, skill_package.MODEL_ENTRIES_FILE):
        if (source_dir / name).is_file():
            shutil.copyfile(source_dir / name, target_dir / name)
    manifest: dict[str, Any] = {"schema": skill_package.SCHEMA, "name": package.name, "files": [COMMON_FILE, file.path]}
    if package.from_session is not None:
        manifest["from_session"] = package.from_session
    if package.notes is not None:
        manifest["notes"] = package.notes
    (target_dir / skill_package.PACKAGE_FILE).write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    problems = skill_package.check_package(target_dir, tool_names=tool_names)["problems"]
    if problems:
        raise ValueError("the library laid out in two files is not a usable package: " + "; ".join(problems))
    before = {node.name: ast.dump(node) for node in ast.parse(file.text).body if isinstance(node, ast.FunctionDef)}
    after = {node.name: ast.dump(node) for part in skill_package.load_package(target_dir).files for node in ast.parse(part.text).body if isinstance(node, ast.FunctionDef)}
    if before != after:
        raise ValueError("a function is not what it was in the release")
    identities = library.implementations(target_dir)
    if identities != library.implementations(source_dir):
        raise ValueError("a shared skill does not keep the identity it has in the release")
    return {
        "source_snapshot_sha256": library.snapshot_sha256(source_dir),
        "snapshot_sha256": library.snapshot_sha256(target_dir),
        "common_sha256": sha256_text(common),
        "as_it_stands_sha256": sha256_text(taken["as_it_stands"]),
        "library_file": file.path,
        "library_file_sha256": sha256_text(taken["library"]),
        "functions": {"common": list(taken["functions"]), "library": [name for name in before if name not in set(taken["functions"])]},
        "statements_moved": list(taken["statements"]),
        "tables": dict(taken["tables"]),
        "implementations": identities,
        "every_function_is_the_same": True,
        "lines": {"as_it_stands": len(taken["as_it_stands"].splitlines()), "common": len(common.splitlines()), "library_before": len(file.text.splitlines()), "library_after": len(taken["library"].splitlines())},
    }


def empty_library(source_dir: Path | str, target_dir: Path | str, *, names: Sequence[str], contracts: Mapping[str, Sequence[str]], tool_names: Sequence[str] = ()) -> dict[str, Any]:
    """Write the package of a preparation without a library: the same ``common.py``, the tables, an empty catalog.

    ``tool_names``: the public tools a program has. The package may read no other name that it does not define: with
    no library behind it, nothing else would give one.
    """
    source_dir, target_dir = Path(source_dir), Path(target_dir)
    _package, file = _one_source(source_dir)
    taken = cut(file.text, names)
    common, state = common_text(taken, contracts), state_text(taken)
    target_dir.mkdir(parents=True, exist_ok=False)
    (target_dir / COMMON_FILE).write_text(common, encoding="utf-8")
    (target_dir / STATE_FILE).write_text(state, encoding="utf-8")
    (target_dir / skill_package.MODEL_ENTRIES_FILE).write_text(json.dumps({"schema": 1, "skills": []}, indent=1) + "\n", encoding="utf-8")
    (target_dir / skill_package.README_FILE).write_text(EMPTY_README, encoding="utf-8")
    (target_dir / skill_package.PACKAGE_FILE).write_text(json.dumps({"schema": skill_package.SCHEMA, "name": EMPTY_NAME, "files": [COMMON_FILE, STATE_FILE]}, indent=1) + "\n", encoding="utf-8")
    checked = skill_package.check_package(target_dir, tool_names=tool_names)
    if checked["problems"] or checked["open_names"]:
        raise ValueError("the package of an empty library is not usable: " + "; ".join([*checked["problems"], *checked["open_names"]]))
    return {
        "snapshot_sha256": library.snapshot_sha256(target_dir),
        "common_sha256": sha256_text(common),
        "state_sha256": sha256_text(state),
        "functions": list(taken["functions"]),
        "tables": dict(taken["tables"]),
        "shared_skills": [],
    }


COLD_NAME = "cold_start_library"
COLD_FILE = "library.py"
COLD_SOURCE = "# The learned library of a sequence of tasks, as it stands before the first task: it defines nothing.\n"
COLD_README = """# The skill library

This library holds nothing yet: `skill_model.json`, the skill catalog, lists no skill, and `library.py` defines no
function.
"""


def cold_library(target_dir: Path | str, *, tool_names: Sequence[str] = ()) -> dict[str, Any]:
    """Write the package of a library that starts cold (framework 0.42.0): no skill, no function, no helper.

    The user's answer of 2026-12-04 (PROJECT.md D98): "Start task 1 with an empty learned library ... Omit the 42
    historical `common.py` helpers and their helper-specific tables, previous task programs and notes, and
    previously learned skills." A package runs as sources before the part of a task, so it holds one source file,
    which defines nothing; its catalog lists no skill. Nothing of the common file is in it.
    """
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=False)
    (target_dir / COLD_FILE).write_text(COLD_SOURCE, encoding="utf-8")
    (target_dir / skill_package.MODEL_ENTRIES_FILE).write_text(json.dumps({"schema": 1, "skills": []}, indent=1) + "\n", encoding="utf-8")
    (target_dir / skill_package.README_FILE).write_text(COLD_README, encoding="utf-8")
    (target_dir / skill_package.PACKAGE_FILE).write_text(json.dumps({"schema": skill_package.SCHEMA, "name": COLD_NAME, "files": [COLD_FILE]}, indent=1) + "\n", encoding="utf-8")
    checked = skill_package.check_package(target_dir, tool_names=tool_names)
    if checked["problems"] or checked["open_names"] or checked["functions"]:
        raise ValueError("the package of a cold library is not usable: " + "; ".join([*checked["problems"], *checked["open_names"], *checked["functions"]]))
    return {"snapshot_sha256": library.snapshot_sha256(target_dir), "functions": [], "shared_skills": [], "files": [COLD_FILE]}


def common_unchanged(package_dir: Path | str, sha256: str) -> bool:
    """Whether a package holds the registered ``common.py``, byte for byte."""
    path = Path(package_dir) / COMMON_FILE
    return path.is_file() and not path.is_symlink() and sha256_text(path.read_text(encoding="utf-8")) == sha256


def common_refusals(package_dir: Path | str, sha256: str | None) -> list[str]:
    """Why a candidate of the library cannot be taken for what it did to the common file, as texts about the package.

    Empty when the candidate holds the registered file, and when no common file is registered (``sha256`` is None).
    """
    if sha256 is None or common_unchanged(package_dir, sha256):
        return []
    return [f"`{COMMON_FILE}` is not the file every preparation is given: a candidate of the library leaves it as it is, to the byte"]
