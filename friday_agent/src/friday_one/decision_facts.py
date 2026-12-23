"""The facts at the decision points of the runs an Actor holds, on its demand (option ``actor.decision_facts``, Friday 1.0.1).

The planner opens a step on the facts it last read. Those facts are the program's own perception, they are in the run's
public record, and no part of ``run_view`` gave them. Under ``on_demand`` one more part does (:data:`PART`), in two forms:
of one run the conversation holds, and of one skill over every opened step of it in every run the conversation holds.

One row a step (:func:`rows`), every field but one copied from the record: the run, the step's index, the skill, the binding,
each declared condition with the status the planner last gave it before the step, the execution status and the judgement of
the step's closing, and every fact of the ``observation`` row last read before the step opened, by the program's own name
with its value, and every name that was looked for and not found, with ``null``. The one is the version that ran: the number
``status`` gives it (:func:`friday_one.run_texts.table`), which goes by the files as the Actor wrote them: the evidence the
Host writes into a declaration makes no other version. A run the Host handed over has no number there and none here: the
words it was handed with say which program it ran. What the Host found out about it beside them (which session that was,
whether the run is valid) differs with the class of the run, and would tell it.

**The Host selects nothing and concludes nothing.** Every step a run opened is there, also one the Host itself would set
aside (the episode ended in it, its call raised, the scene was changed during it): a row left out would tell. Rows come in
the order of the record, runs in the order the conversation was given them; no outcome and no quantity has a say in it.
Nothing is counted, compared, marked or grouped, no function of a program is called, and nothing is said about a row.
What the Host knows and the record does not hold is not here, and not read either: the reader opens the run's public record.

``not_told`` is a status the record does not give (the search lists a bounded number of candidates). A step without a
closing has ``null`` for both of its words.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from friday_one import forms, run_texts

PART = "facts"
NOT_TOLD = "not_told"
SENTENCE = ("facts[:a-b]: one row for each step started, with the version that ran, the binding, each condition's status, the execution status, the judgement "
            "and the facts last observed before it (`null`: not known or not given); of one run (`run`), or of one skill in every run you hold (`skill` in place of `run`).")
SKILL_FORM = "`skill` goes with the part `facts` and stands in place of `run`."


def offered(description: str, schema: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """The description and the schema of ``run_view`` with the part in both of its forms."""
    kept = {key: value for key, value in schema.items() if key != "required"}  # a skill stands in place of a run; neither is told as a run not held
    return f"{description} {SENTENCE}", {**kept, "properties": {**schema["properties"], "skill": {"type": "string", "maxLength": 200}}}


# ------------------------------------------------------------------------------------------------ the rows
def _facts(observation: Mapping[str, Any]) -> dict[str, Any]:
    """Every fact of an ``observation`` row with its value, and None for every name looked for and not found: one the program gave as
    not known (``unknown``), one a second look was made for (``focus``) that it did not give at all. By name, as the record orders them."""
    looked_for = dict.fromkeys([*(observation.get("unknown") or ()), *(observation.get("focus") or ())])
    known = {name: fact["value"] for name, fact in (observation.get("facts") or {}).items()}
    return dict(sorted({**looked_for, **known}.items()))


def rows(run: str, version: int | None, planner: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One row for each step the planner of ``run`` opened, in the order of its rows ``planner`` (:func:`friday_one.forms.planner_rows`).

    A step is read as :func:`friday_one.forms.step_rows` reads one, at its opening and not at its closing, so that one
    without a closing is there too. ``facts`` is None where the record has no observation before the step."""
    begun = {row.get("index") for row in planner if row.get("kind") == "step_start"}
    closed = {row.get("index"): row for row in planner if row.get("kind") == "step"}
    declared: dict[str, list[str]] = {}
    observed: dict[str, Any] | None = None
    before: dict[Any, dict[str, Any] | None] = {}
    opening: list[Mapping[str, Any]] = []
    for row in planner:
        kind, index = row.get("kind"), row.get("index")
        if kind == "step" and index in begun:
            continue  # its closing: read below, beside its opening
        opening.append(row)
        if kind == "start":
            declared = {str(skill.get("name")): [str(condition.get("name")) for condition in skill.get("conditions") or ()] for skill in row.get("skills") or ()}
        elif kind == "observation":
            observed = _facts(row)
        elif kind == "step_start":
            before[index] = observed
            opening.append({**row, "kind": "step"})
    told = []
    for step in forms.step_rows(opening):
        index, skill = step.get("index"), str(step.get("skill"))
        given = {str(condition.get("name")): condition.get("status") for condition in step["conditions_at_choice"]}
        closing = closed.get(index) or {}
        told.append({"run": run, "index": index, "version": version, "skill": skill, "binding": step["binding"],
                     "conditions": {name: given.get(name) or NOT_TOLD for name in declared.get(skill) or given},
                     "execution": (closing.get("execution") or {}).get("status"), "judgement": closing.get("judgement"), "facts": before.get(index)})
    return told


def of_runs(held: Sequence[tuple[str, Mapping[str, Any]]], *, run: str | None = None, skill: str | None = None) -> list[dict[str, Any]]:
    """The rows of the runs a conversation holds (``held``: in the order it was given them), of ``run`` or of ``skill`` where one is named."""
    versions = {name: told.get("version") for name, told in run_texts.table(held).items()}
    found = [row for name, kept in held if run is None or name == run for row in rows(name, versions[name], forms.planner_rows(kept["directory"]))]
    return [row for row in found if skill is None or row["skill"] == skill]


# ------------------------------------------------------------------------------------------------ a page of them
def page(of: str, shown: Sequence[Mapping[str, Any]], first: int, count: int, room: int) -> str:
    """The rows ``shown`` (from number ``first`` of ``count``) as the other parts of ``run_view`` are paged, as many of them as fit
    whole in ``room`` characters: the head names those that are there, so the next page begins where this one ends. A row
    longer than a page stands alone on it and is cut like any text; its facts come last."""
    def head(rows_: int) -> str:
        return f"{PART} of {of}: items {first}-{max(first, first + rows_ - 1)} of {count} (ask `{PART}:<from>-<to>` for others)\n"

    lines: list[str] = []
    left = room - len(head(len(shown)))
    for row in shown:
        line = json.dumps(row, separators=(",", ":"))
        left -= len(line) + 1
        if lines and left < -1:  # the last line has no line break after it
            break
        lines.append(line)
    return head(len(lines)) + "\n".join(lines)
