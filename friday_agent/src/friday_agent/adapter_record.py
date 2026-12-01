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
"""

from __future__ import annotations

import ast
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library, skill_package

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


def text(adapters: Mapping[str, Mapping[str, Any]], *, executed: Mapping[str, Sequence[Mapping[str, Any]]] | None = None) -> str:
    """``verification/adapters.md``: for each task whose part was adapted, :func:`record` as a text a Curator reads.

    ``adapters``: by task, ``session`` (the copy), ``original`` (the part it was copied from) and ``record``.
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
        lines.append("")
    lines += ["## What this does not establish", "", *[f"- {line}" for line in LIMITS], ""]
    return "\n".join(lines)
