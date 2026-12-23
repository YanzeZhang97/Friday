"""The units of a task's frozen program: its top-level functions and its own skills, each with its interface, size and runs.

Design: ``C2-curator-algorithm.md`` §2.1, §2.5. The Host parses every frozen program and lists its units completely, in
program order (the functions in the order of the source, then the skills in the order of the declaration), each with:

- ``interface``: ``parameters``; ``facts_read`` (names given as the first argument of ``get``, ``known``, ``source``,
  ``evidence`` or as a subscript, restricted to the facts the declaration names when it is given); ``facts_written``
  (the text keys of the dictionaries the function returns, restricted the same way); ``tools_called`` (the tools of
  the episode it calls by name); ``calls`` (the functions it calls: ``<task>:<name>`` for the program's own,
  ``lib:<name>`` for the library's, ``kit:<name>`` for the kit's);
- ``lines`` and ``source_sha256`` (of the function as :func:`ast.unparse` writes it: comments and layout apart);
- ``executed_in``: the runs in which the unit is shown to have run. A function is shown to have run when it was on the
  stack of a tool call (the public record's ``call_origin`` rows) or of an entry into the library (the Host's record
  of calls); a skill when the planner opened a step of it. A function that calls neither a tool nor the library leaves
  no such trace: ``executed_in`` is what the records show, not everything that ran.

A skill's unit has its five parts (``candidates`` with ``pool`` and ``validate``, ``conditions``, ``effects``,
``execute``, ``checks``), the program functions they name and the task-local closure of those
(``own_functions``); its size is the lines of that closure.

Nothing is compared across tasks here; nothing is ranked.
"""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from friday_agent import skill_package

FACT_READERS = ("get", "known", "source", "evidence")
KIT_PREFIX = "kit_"
SKILL_PARTS = ("candidates", "conditions", "effects", "execute", "checks")


def tool_names() -> frozenset[str]:
    """The tools an episode's program may call by name (upstream's shared tools and Friday's own); empty when not importable."""
    names: set[str] = set()
    try:
        from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES

        names |= set(SHARED_PUBLIC_TOOL_NAMES)
    except Exception:  # noqa: BLE001 - outside the episode's interpreter the list is not there
        pass
    try:
        from friday_agent.isolation import planner

        names |= set(planner.FRIDAY_TOOLS)
    except Exception:  # noqa: BLE001
        pass
    return frozenset(names)


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def _parameters(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    arguments = node.args
    names = [item.arg for item in [*arguments.posonlyargs, *arguments.args]]
    if arguments.vararg is not None:
        names.append("*" + arguments.vararg.arg)
    names += [item.arg for item in arguments.kwonlyargs]
    if arguments.kwarg is not None:
        names.append("**" + arguments.kwarg.arg)
    return names


def _facts_read(node: ast.AST, parameters: Sequence[str], declared: frozenset[str] | None) -> list[str]:
    found: set[str] = set()
    plain = {name.lstrip("*") for name in parameters}
    for item in ast.walk(node):
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute) and item.func.attr in FACT_READERS and item.args:
            first = item.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                receiver = item.func.value
                if declared is not None or (isinstance(receiver, ast.Name) and receiver.id in plain):
                    found.add(first.value)
        elif isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Constant) and isinstance(item.slice.value, str):
            if isinstance(item.value, ast.Name) and item.value.id in plain:
                found.add(item.slice.value)
    return sorted(found if declared is None else found & declared)


def _facts_written(node: ast.AST, declared: frozenset[str] | None, *, named_as_fact_source: bool) -> list[str]:
    if declared is None and not named_as_fact_source:
        return []
    found: set[str] = set()
    returned: set[str] = set()

    def keys(value: ast.AST) -> set[str]:
        return {key.value for key in value.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)} if isinstance(value, ast.Dict) else set()

    for item in ast.walk(node):
        if isinstance(item, ast.Return) and item.value is not None:
            found |= keys(item.value)
            if isinstance(item.value, ast.Name):
                returned.add(item.value.id)
    for item in ast.walk(node):  # a dictionary built under a name and returned: its literal keys and the keys assigned into it
        if isinstance(item, ast.Assign):
            for target in item.targets:
                if isinstance(target, ast.Name) and target.id in returned:
                    found |= keys(item.value)
                elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and target.value.id in returned:
                    if isinstance(target.slice, ast.Constant) and isinstance(target.slice.value, str):
                        found.add(target.slice.value)
    return sorted(found if declared is None else found & declared)


def _lines(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    first = min([node.lineno, *[item.lineno for item in node.decorator_list]])
    return int(node.end_lineno or node.lineno) - first + 1


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def program_functions(program_text: str) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """The functions a program defines at its top level, in the order of the source (a later definition of a name replaces an earlier one)."""
    found: dict[str, Any] = {}
    for node in ast.parse(program_text).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found.pop(node.name, None)
            found[node.name] = node
    return found


def _declared(declaration: Any) -> tuple[frozenset[str] | None, list[dict[str, Any]], dict[str, str]]:
    """The facts a declaration names, its own skills (not those it takes from the library), and the functions it names by role."""
    if declaration is None:
        return None, [], {}
    model = json.loads(declaration) if isinstance(declaration, str) else dict(declaration)
    facts = model.get("facts")
    declared = frozenset(facts) if isinstance(facts, Mapping) else None
    skills = [skill for skill in model.get("skills") or () if isinstance(skill, Mapping) and skill_package.SHARED not in skill and isinstance(skill.get("name"), str)]
    roles: dict[str, str] = {}
    for key in ("observe", "finish", "conclude"):
        if isinstance(model.get(key), str):
            roles[model[key]] = key
    goal = model.get("goal")
    if isinstance(goal, Mapping) and isinstance(goal.get("check"), str):
        roles[goal["check"]] = "goal"
    return declared, skills, roles


def _named_functions(skill: Mapping[str, Any]) -> dict[str, list[str]]:
    """The functions a skill's five parts name, by part."""
    named: dict[str, list[str]] = {part: [] for part in SKILL_PARTS}
    for key in ("candidates", "validate"):
        if isinstance(skill.get(key), str):
            named["candidates"].append(skill[key])
    for item in skill.get("conditions") or ():
        if isinstance(item, Mapping) and isinstance(item.get("check"), str):
            named["conditions"].append(item["check"])
    for item in skill.get("effects") or ():
        if isinstance(item, Mapping) and isinstance(item.get("predict"), str):
            named["effects"].append(item["predict"])
    if isinstance(skill.get("execute"), str):
        named["execute"].append(skill["execute"])
    checks = skill.get("checks")
    if isinstance(checks, Mapping):
        for key in ("completion", "deviation"):
            if isinstance(checks.get(key), str):
                named["checks"].append(checks[key])
        progress = checks.get("progress")
        if isinstance(progress, Mapping) and isinstance(progress.get("by"), str):
            named["checks"].append(progress["by"])
    return named


def _closure(roots: Iterable[str], functions: Mapping[str, ast.AST]) -> list[str]:
    """The program functions reached from ``roots`` (a function is reached when one already reached reads its name)."""
    reached: list[str] = []
    waiting = [name for name in roots if name in functions]
    while waiting:
        name = waiting.pop(0)
        if name in reached:
            continue
        reached.append(name)
        waiting += [item.id for item in ast.walk(functions[name]) if isinstance(item, ast.Name) and item.id in functions and item.id not in reached]
    return reached


def parse(
    task: str, program_text: str, *, declaration: Any = None, library_names: Iterable[str] = (), tools: Iterable[str] | None = None,
    executed: Mapping[str, Mapping[str, Iterable[str]]] | None = None,
) -> list[dict[str, Any]]:
    """The units of one frozen program (see the module's text).

    ``program_text``: the program's own part (``program.py``), without the library or the kit. ``declaration``: its
    ``skill_model.json`` (text or mapping). ``library_names``: the functions of the library it ran with.
    ``executed``: by run, ``{"functions": names, "skills": names}`` as :func:`executed_names` reads them.
    """
    functions = program_functions(program_text)
    declared, skills, roles = _declared(declaration)
    library = set(library_names)
    toolset = tool_names() if tools is None else frozenset(tools)
    executed = executed or {}
    fact_sources = set(roles) | {name for skill in skills for name in _named_functions(skill)["effects"]}

    def refs(node: ast.AST) -> tuple[list[str], list[str]]:
        calls: list[str] = []
        called_tools: set[str] = set()
        for item in ast.walk(node):
            if not isinstance(item, ast.Call):
                continue
            name = _call_name(item)
            if name is None:
                continue
            if isinstance(item.func, ast.Name):
                if name in functions:
                    ref = f"{task}:{name}"
                elif name.startswith(KIT_PREFIX):
                    ref = f"kit:{name}"
                elif name in library:
                    ref = f"lib:{name}"
                else:
                    ref = None
                if ref is not None and ref not in calls:
                    calls.append(ref)
            if name in toolset:
                called_tools.add(name)
        return calls, sorted(called_tools)

    units: list[dict[str, Any]] = []
    for name, node in sorted(functions.items(), key=lambda item: item[1].lineno):
        parameters = _parameters(node)
        calls, called_tools = refs(node)
        units.append({
            "ref": f"{task}:{name}", "task": task, "kind": "function", "name": name, "line": node.lineno, "lines": _lines(node),
            "source_sha256": _sha(ast.unparse(node)),
            "interface": {"parameters": parameters, "facts_read": _facts_read(node, parameters, declared),
                          "facts_written": _facts_written(node, declared, named_as_fact_source=name in fact_sources), "tools_called": called_tools, "calls": calls},
            "role_in_declaration": roles.get(name),
            "executed_in": sorted(run for run, told in executed.items() if name in set(told.get("functions") or ())),
            "disposition": None,
        })
    taken = {unit["name"] for unit in units}
    for skill in skills:
        named = _named_functions(skill)
        roots = [name for part in SKILL_PARTS for name in named[part]]
        own = _closure(roots, functions)
        facts_read: set[str] = set()
        facts_written: set[str] = set()
        calls: list[str] = []
        called_tools: set[str] = set()
        for name in own:
            node = functions[name]
            facts_read |= set(_facts_read(node, _parameters(node), declared))
            if name in named["effects"]:
                facts_written |= set(_facts_written(node, declared, named_as_fact_source=True))
            more, tools_of = refs(node)
            calls += [ref for ref in more if ref not in calls]
            called_tools |= set(tools_of)
        for item in skill.get("conditions") or ():
            if isinstance(item, Mapping):
                facts_read |= {name for name in item.get("observe") or () if isinstance(name, str)}
        for name in roots:
            if name not in functions:
                ref = f"kit:{name}" if name.startswith(KIT_PREFIX) else f"lib:{name}" if name in library else None
                if ref is not None and ref not in calls:
                    calls.append(ref)
        body = json.dumps(skill, sort_keys=True, ensure_ascii=False) + "".join(ast.unparse(functions[name]) for name in own)
        unit_name = skill["name"] if skill["name"] not in taken else f"{skill['name']}.skill"
        units.append({
            "ref": f"{task}:{unit_name}", "task": task, "kind": "skill", "name": unit_name, "skill": skill["name"], "line": None,
            "lines": sum(_lines(functions[name]) for name in own), "source_sha256": _sha(body),
            "parts": {part: list(named[part]) for part in SKILL_PARTS}, "own_functions": own,
            "interface": {
                "parameters": [*[f"role:{role}" for role in (skill.get("roles") or ())], *[f"parameter:{p}" for p in (skill.get("parameters") or ())]],
                "facts_read": sorted(facts_read if declared is None else facts_read & declared), "facts_written": sorted(facts_written),
                "tools_called": sorted(called_tools), "calls": calls,
            },
            "executed_in": sorted(run for run, told in executed.items() if skill["name"] in set(told.get("skills") or ())),
            "disposition": None,
        })
    return units


def executed_names(public_rows: Sequence[Mapping[str, Any]] | None, call_rows: Sequence[Mapping[str, Any]] | None, *, source: str | None, program_names: Iterable[str]) -> dict[str, list[str]]:
    """What one run's records show of the program's own units running: functions on the stack of a tool call or of an
    entry into the library, and skills the planner opened a step of. ``source``: the assembled source that ran, to tell
    a line of the program from a line of the library or the kit; without it a name the program defines is taken as the
    program's (the program's definition is the one that runs)."""
    program = set(program_names)
    parts = skill_package.parts_of(source) if source is not None else None

    def mine(name: Any, line: Any) -> bool:
        if not isinstance(name, str) or name not in program:
            return False
        if parts is None or type(line) is not int:
            return True
        return skill_package.part_of_line(parts, line) == skill_package.PART_PROGRAM

    functions: set[str] = set()
    skills: set[str] = set()
    for row in public_rows or ():
        if row.get("event") == "call_origin":
            for frame in row.get("by") or ():
                if isinstance(frame, (list, tuple)) and len(frame) == 2 and mine(frame[0], frame[1]):
                    functions.add(frame[0])
        elif row.get("event") == "skill_search" and isinstance(row.get("planner"), Mapping) and row["planner"].get("kind") == "step_start":
            if isinstance(row["planner"].get("skill"), str):
                skills.add(row["planner"]["skill"])
    for row in call_rows or ():
        if row.get("kind") == "entered":
            for frame in row.get("by") or ():
                if isinstance(frame, (list, tuple)) and len(frame) == 2 and mine(frame[0], frame[1]):
                    functions.add(frame[0])
    return {"functions": sorted(functions), "skills": sorted(skills)}
