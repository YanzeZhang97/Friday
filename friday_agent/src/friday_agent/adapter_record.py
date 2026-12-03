"""What an adapted copy of a task's part changed, and where the boundary to a candidate of the library lies (framework 0.33.0).

The user's instruction of 2026-11-29 (PROJECT.md D82): "Allow the Actor to connect the same frozen candidate to two
isolated task copies, including an earlier task. Preserve both originals and record what changed in each adapter.
For each task, trace what the adapter supplies, what the candidate itself decides or executes, and which observation
establishes its predicted effect." And: "Even when both tasks succeed, we want to know whether the candidate
preserved quality, reduced task-specific logic, or changed a planning or execution decision. State any attribution
limits."

A task's part is the adapter between the task and the library: it declares the task's facts and goal, registers
entries of the library, and defines the functions an entry asks of a task. :func:`record` reads two versions of a
part (the one that runs now and a copy an Actor adapted) and the candidate package, statically, and tells:

* what the copy **changed**: the functions of its program that were removed, added or changed, the skills of its
  declaration likewise, the shared entries it registers, and how many lines of code the program holds before and
  after (comments and blank lines not counted): the measure of task-specific logic;
* what the adapter **supplies** to the candidate: the functions of the part that the candidate's code reads by name
  and does not define;
* what the candidate itself **decides or executes** for each entry the copy registers: the functions the entry names
  (its candidates, its conditions, its execution, the predictions of its effects, its checks), each told as a
  function of the candidate or of the part;
* which **observation** establishes a predicted effect: an effect is judged by the planner from the facts of the
  task, which the function the declaration names as ``observe`` produces. That function belongs to the part, so the
  confirmation of an effect is the program's own check through the adapter, and is told as such.

Nothing is run. What ran is in the record of each episode: the control steps of an executed skill by the functions
that sent them (:func:`friday_agent.skill_package.execution_record`), which the driver tells beside this record.

Framework 0.40.0 (the user's instruction of 2026-12-03, PROJECT.md D95, item 2: "When an Actor connects a shared
component in a task copy, have it identify which local responsibility the component takes over. Before freezing the
copy, the Actor should remove local code it can establish is redundant, retain fallbacks that serve a distinct
condition, and explain that condition. If it cannot establish whether a function is still needed, it can keep it and
record the uncertainty." and "The Curator should use the adaptation record and matched runs to explain what the shared
implementation took over, what remains local, and which paths actually ran."): the session that adapts a copy says so
itself, in ``adaptation.json`` (:data:`ADAPTATION_FILE`). The host checks what the file says against the two versions
of the part and the candidate (:func:`consolidation_refusals`: what is told as removed is gone and unnamed, what is
told as kept is there, a fallback is still named by the copy and names its condition) and decides nothing about what
is redundant. For each run of the copy, :func:`ran` tells which of the functions the file names the public record
shows on the call stack of a tool call. :func:`text` gives both to the Curator beside the host's own record.
"""

from __future__ import annotations

import ast
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library, skill_package

# Framework 0.40.0: what a session that adapts a copy says of what its copy took over (see the module's text).
ADAPTATION_FILE = "adaptation.json"
LOCAL_STATUSES = ("removed", "kept_as_fallback", "kept_uncertain")
RAN_LIMIT = "A function is shown as run by the tool calls made while it was on the call stack. A function that calls no tool leaves no such row: for it the record shows nothing, either way."

LIMITS = (
    "The confirmation of a predicted effect is the program's own check: the planner judges it from facts the part of the task observes.",
    "The evaluator's observations are of the whole episode: they are not joined to one step or one skill.",
    "A matched pair holds the start fixed. Whether the adapter around the candidate was held fixed is what the list of changed functions shows; nothing forces it.",
)


def _functions(source: str) -> dict[str, str]:
    return {node.name: ast.dump(node) for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}


def _names(source: str) -> set[str]:
    return {node.id for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Name)}


def code_lines(source: str) -> int:
    """The lines of a source that hold code: blank lines and lines that are a comment only are not counted."""
    return sum(1 for line in source.splitlines() if line.strip() and not line.strip().startswith("#"))


def program_changes(before_source: str, after_source: str) -> dict[str, Any]:
    """The functions of a program that a revision removed, added or changed, and its lines of code before and after."""
    before, after = _functions(before_source), _functions(after_source)
    return {
        "functions_before": len(before), "functions_after": len(after), "code_lines_before": code_lines(before_source), "code_lines_after": code_lines(after_source),
        "removed": sorted(set(before) - set(after)), "added": sorted(set(after) - set(before)), "changed": sorted(name for name in set(before) & set(after) if before[name] != after[name]),
    }


def _declared(directory: Path) -> tuple[dict[str, Any], dict[str, Any], Any]:
    model = json.loads((directory / "skill_model.json").read_text(encoding="utf-8"))
    own = {str(entry["name"]): entry for entry in model.get("skills") or () if isinstance(entry, Mapping) and skill_package.SHARED not in entry and "name" in entry}
    shared = {str(entry[skill_package.SHARED]): entry for entry in model.get("skills") or () if isinstance(entry, Mapping) and skill_package.SHARED in entry}
    return own, shared, model.get("observe")


def record(*, original_dir: Path | str, adapted_dir: Path | str, candidate_dir: Path | str) -> dict[str, Any]:
    """The record of one adapted copy against the part it was copied from and the candidate it was adapted to. Static."""
    original_dir, adapted_dir, candidate_dir = Path(original_dir), Path(adapted_dir), Path(candidate_dir)
    before_source, after_source = ((directory / "program.py").read_text(encoding="utf-8") for directory in (original_dir, adapted_dir))
    before, after = _functions(before_source), _functions(after_source)
    package = skill_package.load_package(candidate_dir)
    package_functions: dict[str, str] = {}
    package_names: set[str] = set()
    for file in package.files:
        package_functions.update({name: file.path for name in _functions(file.text)})
        package_names |= _names(file.text)
    own_before, shared_before, _ = _declared(original_dir)
    own_after, shared_after, observe = _declared(adapted_dir)
    entries = skill_package.shared_entries(candidate_dir)
    registered = {}
    for name in sorted(shared_after):
        entry = entries.get(name)
        if entry is None:
            registered[name] = {"in_the_candidate": False}
            continue
        named = library._entry_functions(entry)
        registered[name] = {
            "in_the_candidate": True, "newly_registered": name not in shared_before,
            "functions_of_the_candidate": sorted(function for function in named if function in package_functions),
            "functions_of_the_part": sorted(function for function in named if function not in package_functions and function in after),
            "effects": [
                {"effect": effect.get("name"), "predicted_by": effect.get("predict"), "prediction_is_code_of": "the candidate" if effect.get("predict") in package_functions else "the part" if effect.get("predict") in after else "neither"}
                for effect in entry.get("effects") or () if isinstance(effect, Mapping)
            ],
        }
    supplies = sorted(name for name in after if name in package_names and name not in package_functions)
    return {
        "program": program_changes(before_source, after_source),
        "declaration": {
            "own_skills_before": sorted(own_before), "own_skills_after": sorted(own_after), "own_skills_removed": sorted(set(own_before) - set(own_after)), "own_skills_added": sorted(set(own_after) - set(own_before)),
            "own_skills_changed": sorted(name for name in set(own_before) & set(own_after) if own_before[name] != own_after[name]),
            "shared_registered_before": sorted(shared_before), "shared_registered_after": sorted(shared_after),
        },
        "other_files_changed": sorted(
            name for name in ("monitor.py", "monitor_spec.json") if (adapted_dir / name).is_file() and (not (original_dir / name).is_file() or (adapted_dir / name).read_bytes() != (original_dir / name).read_bytes())
        ),
        "the_adapter_supplies": {"functions_the_candidate_reads_from_the_part": supplies, "of_them_new_or_changed_in_the_copy": sorted(name for name in supplies if before.get(name) != after[name])},
        "the_candidate": {"registered_entries": registered, "functions_of_the_candidate_the_part_calls": sorted(name for name in package_functions if name in _names(after_source) and name not in after)},
        "the_observation_behind_an_effect": {
            "the_facts_are_produced_by": observe, "which_is_code_of": "the candidate" if observe in package_functions else "the part" if observe in after else "neither",
            "changed_in_the_copy": bool(observe in after and before.get(observe) != after.get(observe)),
        },
        "limits": list(LIMITS),
    }


def _named_elsewhere(source: str, name: str) -> bool:
    """Whether code of ``source`` outside the definition of the function ``name`` itself names ``name``."""
    tree = ast.parse(source)
    inside = {id(node) for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == name for node in ast.walk(item)}
    return any(isinstance(node, ast.Name) and node.id == name and id(node) not in inside for node in ast.walk(tree))


def _strings(value: Any) -> set[str]:
    if isinstance(value, str):
        return {value}
    if isinstance(value, Mapping):
        return set().union(*(_strings(item) for item in value.values())) if value else set()
    if isinstance(value, list | tuple):
        return set().union(*(_strings(item) for item in value)) if value else set()
    return set()


def _sides(original_dir: Path, adapted_dir: Path, candidate_dir: Path) -> dict[str, Any]:
    before_source, after_source = ((directory / "program.py").read_text(encoding="utf-8") for directory in (original_dir, adapted_dir))
    package = skill_package.load_package(candidate_dir)
    package_functions = {name for file in package.files for name in _functions(file.text)}
    package_names = set().union(*(_names(file.text) for file in package.files)) if package.files else set()
    _, shared_before, _ = _declared(original_dir)
    _, shared_after, _ = _declared(adapted_dir)
    before, after = _functions(before_source), _functions(after_source)
    called_before = {name for name in package_functions if name in _names(before_source) and name not in before}
    called_after = {name for name in package_functions if name in _names(after_source) and name not in after}
    return {
        "before_source": before_source, "after_source": after_source, "before": before, "after": after, "package_functions": package_functions,
        "entries": set(skill_package.shared_entries(candidate_dir)), "called_after": called_after, "registered_after": set(shared_after),
        "newly_connected": sorted((called_after - called_before) | (set(shared_after) - set(shared_before))),
        # what besides the code of the copy itself may name a function of the copy: its declaration, and code of the package (the
        # functions a part supplies to the package are read by name there)
        "named_outside": _strings(json.loads((adapted_dir / "skill_model.json").read_text(encoding="utf-8"))) | package_names,
    }


def consolidation_refusals(handed: Any, *, original_dir: Path | str, adapted_dir: Path | str, candidate_dir: Path | str, entries: Sequence[str] = ()) -> list[str]:
    """Why ``adaptation.json`` of an adapted copy cannot be taken, as texts about the session's files; empty when it can. Static.

    ``takes_over``: for a component of the candidate that the copy connects and the part did not (a function of the
    package its code calls, an entry of the catalog its declaration registers), which work of the part's own code the
    component does in the copy, and the functions of the part that did it. ``local_code``: what became of each of those
    functions and of every function of the part the copy no longer defines: ``removed`` (gone from the copy, and nothing
    names it), ``kept_as_fallback`` (defined in the copy, still named by code of the copy, by its declaration or by the
    package, with the ``condition`` it serves that the component does not) or ``kept_uncertain`` (defined in the copy;
    ``why`` says what could not be established). The host checks what the file says against the files. Whether a
    function is redundant is the session's to establish: nothing here looks for code that could be removed.

    ``entries``: the names the candidate's hand-over lists as added or changed, which is what the adaptation was asked
    to connect. One of them that the copy newly connects has to be told in ``takes_over``; a helper of the package the
    copy happens to call for the first time need not be.
    """
    if not isinstance(handed, Mapping) or not isinstance(handed.get("takes_over"), list) or not isinstance(handed.get("local_code"), list):
        return [f"`{ADAPTATION_FILE}` is one object with the two lists `takes_over` and `local_code`"]
    sides = _sides(Path(original_dir), Path(adapted_dir), Path(candidate_dir))
    before, after = sides["before"], sides["after"]
    found: list[str] = []
    said: list[str] = []
    asked_of: list[str] = []
    for number, item in enumerate(handed["takes_over"], start=1):
        if not isinstance(item, Mapping) or not isinstance(item.get("component"), str) or not isinstance(item.get("responsibility"), str) or not item["responsibility"].strip() \
                or not isinstance(item.get("local_functions"), list) or not all(isinstance(name, str) for name in item["local_functions"]):
            found.append(f"`takes_over` {number}: each is `{{\"component\": name, \"responsibility\": text, \"local_functions\": [names]}}`")
            continue
        component = item["component"]
        if component in said:
            found.append(f"`takes_over` names `{component}` more than once: one object says what a component takes over")
        said.append(component)
        if component not in sides["package_functions"] and component not in sides["entries"]:
            found.append(f"`takes_over` names `{component}`, which is neither an entry of the package's catalog nor a function of the package")
        elif component not in sides["called_after"] and component not in sides["registered_after"]:
            found.append(f"`takes_over` names `{component}`, and your copy neither calls it nor registers it")
        for name in item["local_functions"]:
            if name not in before:
                found.append(f"`takes_over` of `{component}` names `{name}`, which is no function of the part in `previous/program.py`")
            asked_of.append(name)
    found += [f"your copy connects `{name}` of the candidate, which the part did not, and `takes_over` does not say what it takes over" for name in sides["newly_connected"] if name in entries and name not in said]
    statuses: dict[str, str] = {}
    for number, item in enumerate(handed["local_code"], start=1):
        if not isinstance(item, Mapping) or not isinstance(item.get("function"), str) or item.get("status") not in LOCAL_STATUSES or not isinstance(item.get("why"), str) or not item["why"].strip():
            found.append(f"`local_code` {number}: each is `{{\"function\": name, \"status\": one of {list(LOCAL_STATUSES)}, \"why\": text}}`, with `condition` for a fallback")
            continue
        name, status = item["function"], item["status"]
        if name in statuses:
            found.append(f"`local_code` names `{name}` more than once")
            continue
        statuses[name] = status
        if status == "removed":
            if name not in before:
                found.append(f"`local_code` says `{name}` was removed, and the part in `previous/program.py` defines no function of that name")
            elif name in after:
                found.append(f"`local_code` says `{name}` was removed, and your `program.py` still defines it")
            elif name in _names(sides["after_source"]) or name in sides["named_outside"]:
                found.append(f"`local_code` says `{name}` was removed, and " + ("your copy still names it" if name in _names(sides["after_source"]) else "the declaration of your copy or the package still names it"))
            continue
        if name not in after:
            found.append(f"`local_code` says `{name}` is kept, and your `program.py` defines no function of that name")
            continue
        if status == "kept_as_fallback":
            if not isinstance(item.get("condition"), str) or not item["condition"].strip():
                found.append(f"`local_code` says `{name}` is kept as a fallback: `condition` says which condition it serves that the component does not")
            if not _named_elsewhere(sides["after_source"], name) and name not in sides["named_outside"]:
                found.append(f"`local_code` says `{name}` is kept as a fallback, and nothing of your copy names it any more: nothing can reach it")
    found += [f"`takes_over` names the function `{name}` of the part, and `local_code` does not say what became of it" for name in dict.fromkeys(asked_of) if name in before and name not in statuses]
    found += [f"your copy no longer defines `{name}` of the part, and `local_code` does not say so" for name in sorted(set(before) - set(after)) if name not in statuses]
    return found


def consolidation_names(handed: Mapping[str, Any]) -> list[str]:
    """The functions an accepted ``adaptation.json`` names and the copy holds or calls: the components, and the local functions that were kept."""
    names = [item["component"] for item in handed.get("takes_over") or ()]
    names += [item["function"] for item in handed.get("local_code") or () if item["status"] != "removed"]
    return list(dict.fromkeys(names))


def ran(rows: Sequence[Mapping[str, Any]], source: str, names: Sequence[str]) -> dict[str, Any]:
    """Which of ``names`` the public record of one run shows on the call stack of a tool call (:data:`RAN_LIMIT`).

    ``rows`` and ``source`` as for :func:`friday_agent.skill_package.function_record`. By name: the tool calls and
    the control steps with the function on the stack. ``calls_with_an_origin`` is 0 for a record that tells no call
    stack, which then shows nothing of any function.
    """
    told: dict[str, Any] = {"calls_with_an_origin": sum(1 for row in rows if row.get("event") == "call_origin" and type(row.get("call_index")) is int), "functions": {}, "entries_only": []}
    defined = set(_functions(source))
    for name in names:
        if name not in defined:
            told["entries_only"].append(name)   # an entry of the catalog that is no function: the planner's rows tell of it, not a call stack
            continue
        found = skill_package.function_record(rows, source, name)
        told["functions"][name] = {"tool_calls": found["tool_calls"], "control_steps": found["control_steps"]}
    return told


def _consolidation_lines(told: Mapping[str, Any]) -> list[str]:
    handed = told.get("consolidation")
    if handed is None:
        return []
    lines = ["- What the session that adapted the copy says of it (`adaptation.json`; the host checked it against the files, and decided nothing of what is redundant):"]
    if not handed["takes_over"] and not handed["local_code"]:
        lines.append("  - It names no component that its copy connects and the part did not.")
    for item in handed["takes_over"]:
        local = ", ".join(f"`{name}`" for name in item["local_functions"]) or "none named"
        lines.append(f"  - `{item['component']}` takes over: {item['responsibility'].strip()} Functions of the part that did it: {local}.")
    for item in handed["local_code"]:
        word = {"removed": "removed", "kept_as_fallback": "kept as a fallback", "kept_uncertain": "kept, its need not established"}[item["status"]]
        condition = f" Condition it serves: {item['condition'].strip()}" if item["status"] == "kept_as_fallback" else ""
        lines.append(f"  - `{item['function']}`: {word}. {item['why'].strip()}{condition}")
    for run in told.get("ran") or ():
        if not run["calls_with_an_origin"]:
            lines.append(f"  - Run `{run['run']}`: its record tells no call stack, and shows nothing of these functions.")
            continue
        shown = "; ".join(f"`{name}` {entry['tool_calls']} tool call(s), {entry['control_steps']} control step(s)" for name, entry in run["functions"].items() if entry["tool_calls"])
        silent = ", ".join(f"`{name}`" for name, entry in run["functions"].items() if not entry["tool_calls"])
        entries = ", ".join(f"`{name}`" for name in run.get("entries_only") or ())
        lines.append(f"  - Run `{run['run']}`, on the call stack of a tool call: {shown or 'none of them'}." + (f" No tool call was made under: {silent}." if silent else "")
                     + (f" An entry of the catalog and no function ({entries}): the index of the runs says whether the planner executed it." if entries else ""))
    if told.get("ran"):
        lines.append(f"  - {RAN_LIMIT}")
    return lines


def text(adapters: Mapping[str, Mapping[str, Any]], *, executed: Mapping[str, Sequence[Mapping[str, Any]]] | None = None) -> str:
    """``verification/adapters.md``: for each task whose part was adapted, :func:`record` as a text a Curator reads.

    ``adapters``: by task, ``session`` (the copy), ``original`` (the part it was copied from) and ``record``; since
    framework 0.40.0 also ``consolidation`` (the session's ``adaptation.json`` as it was accepted) and ``ran`` (for
    runs of the copy, ``run`` and :func:`ran` of the functions that file names), when the copy was adapted under a
    harness that asks for them.
    ``executed``: by task, for runs of the copy, ``run``, ``skill``, ``control_steps`` and
    ``control_steps_by_package_functions_only`` of each executed entry of the candidate.
    """
    lines = [
        "# The adapted copies of the parts", "",
        "Made by the host from the files alone; nothing here was run. A part of a task is the adapter between the task and the",
        "library. For each task whose part a session of the Actor adapted to your candidate: what the copy changed against the part",
        "that runs now, what it supplies to the candidate, and what the candidate's own code holds. The part that runs now is kept",
        "as it was.", "",
    ]
    for task, told in adapters.items():
        item = told["record"]
        program, declaration, candidate = item["program"], item["declaration"], item["the_candidate"]
        show = lambda names: ", ".join(f"`{name}`" for name in names) or "none"  # noqa: E731
        lines += [
            f"## `{task}`: session {told['session']}, a copy of the part of session {told['original']}", "",
            f"- The program: {program['functions_before']} functions and {program['code_lines_before']} lines of code before, {program['functions_after']} and {program['code_lines_after']} after.",
            f"  Functions removed: {show(program['removed'])}. Added: {show(program['added'])}. Changed: {show(program['changed'])}.",
            f"- The declaration: skills of the task's own before: {show(declaration['own_skills_before'])}; after: {show(declaration['own_skills_after'])}; changed: {show(declaration['own_skills_changed'])}.",
            f"  Entries of the library registered before: {show(declaration['shared_registered_before'])}; after: {show(declaration['shared_registered_after'])}.",
            f"- Other files changed: {show(item['other_files_changed'])}.",
            f"- What the part supplies to the candidate (functions of the part the candidate's code reads): {show(item['the_adapter_supplies']['functions_the_candidate_reads_from_the_part'])}; of them new or changed in the copy: {show(item['the_adapter_supplies']['of_them_new_or_changed_in_the_copy'])}.",
            f"- Functions of the candidate the part calls itself: {show(candidate['functions_of_the_candidate_the_part_calls'])}.",
        ]
        for name, entry in candidate["registered_entries"].items():
            if not entry["in_the_candidate"]:
                lines.append(f"- Entry `{name}`: the copy registers it and your candidate shares no entry of that name.")
                continue
            effects = "; ".join(f"`{effect['effect']}`, predicted by `{effect['predicted_by']}` ({effect['prediction_is_code_of']})" for effect in entry["effects"]) or "none declared"
            lines.append(f"- Entry `{name}`" + (" (newly registered by the copy)" if entry["newly_registered"] else "") + f": functions of the candidate it names: {show(entry['functions_of_the_candidate'])}; functions of the part it names: {show(entry['functions_of_the_part'])}. Effects: {effects}.")
        observed = item["the_observation_behind_an_effect"]
        lines.append(f"- The facts an effect is judged from are produced by `{observed['the_facts_are_produced_by']}`, which is code of {observed['which_is_code_of']}" + (" and was changed in the copy." if observed["changed_in_the_copy"] else "."))
        for run in (executed or {}).get(task) or ():
            lines.append(f"- In run `{run['run']}`, `{run['skill']}` sent {run['control_steps']} control steps, {run['control_steps_by_package_functions_only']} of them by functions of the candidate only.")
        lines += _consolidation_lines(told)
        lines.append("")
    lines += ["## What this does not establish", "", *[f"- {line}" for line in LIMITS], ""]
    return "\n".join(lines)
