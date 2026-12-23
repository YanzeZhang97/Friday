"""How the runs a conversation holds are told, short and complete (Friday 1.0.1, track A). Read from public reports only.

**Frames** (:func:`spans`, :func:`frames_told`). The frames of a run are named ``run:<name>@<step>``, one name a step the record keeps
images of, several hundred in a long run. Written one by one they are most of the text of a long run's result and are what a text
over the cap loses. The same steps written as progressions (``0-1760 every 5, 1763``) say the same: :func:`steps_of_spans` reads them back.

**Steps across runs** (:func:`steps_of`, :func:`across`). The planner judges each step against what the skill predicted. Kept with the
version of the files that ran and the start, these judgements say of a new run two things that no single run says:

* *held before*: a step (a skill with its roles) did what it predicted in an earlier run from this start, and not in this one. What changed
  for that skill between the two versions is read from the files (:func:`friday_one.forms.changed_skills`); "nothing" is an answer too:
  then the difference lies in what came before the step, or in the run.
* *not yet*: a step has not done what it predicted in several versions in a row from this start.

They are facts of the program's own checks, not a judgement of the program, and nothing is concluded from them: a second or a third
attempt at one step is no sign that its approach is wrong.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

HELD = "as_predicted"
ACCOUNT = 160  # characters of a step's own account kept with a run
_SPAN = re.compile(r"(\d+)(?:-(\d+)(?: every (\d+))?)?")


# ------------------------------------------------------------------------------------------------ frames
def spans(steps: Iterable[int]) -> str:
    """Control steps as progressions, in order: ``0-1760 every 5, 1763, 1801-1803``. A progression has at least three members."""
    left = sorted(set(steps))
    told = []
    at = 0
    while at < len(left):
        end = at + 1
        if end < len(left):
            stride = left[end] - left[at]
            while end + 1 < len(left) and left[end + 1] - left[end] == stride:
                end += 1
        if end - at >= 2 and end < len(left):
            told.append(f"{left[at]}-{left[end]}" + ("" if stride == 1 else f" every {stride}"))
            at = end + 1
        else:
            told.append(str(left[at]))
            at += 1
    return ", ".join(told)


def steps_of_spans(text: str) -> list[int]:
    """The control steps :func:`spans` wrote."""
    found: list[int] = []
    for part in filter(None, (item.strip() for item in text.split(","))):
        first, last, stride = _SPAN.fullmatch(part).groups()  # type: ignore[union-attr]
        found.extend([int(first)] if last is None else range(int(first), int(last) + 1, int(stride or 1)))
    return found


def frames_told(ids: Sequence[str] | None) -> Any:
    """The frames of a run in one entry, ``{"id": "run:<name>@<step>", "steps": spans}``; frames not named so are given back as they are."""
    named = [str(item).rpartition("@") for item in ids or ()]
    if not named or len({name for name, _at, _step in named}) != 1 or not all(at and step.isdigit() for _name, at, step in named):
        return ids
    return {"id": f"{named[0][0]}@<step>", "steps": spans(int(step) for _name, _at, step in named)}


# ------------------------------------------------------------------------------------------------ steps across runs
def steps_of(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The planner's steps of a run in short: ``{skill, roles, facts, judgement, status, account}``. ``facts``: those the step predicted."""
    plan = report.get("plan")
    rows = (plan.get("rows") if isinstance(plan, Mapping) else None) or ()
    roles = {row.get("index"): (row.get("binding") or {}).get("roles") or {} for row in rows if row.get("kind") == "step_start"}
    told = []
    for row in rows:
        if row.get("kind") == "step":
            execution = row.get("execution") or {}
            told.append({"skill": str(row.get("skill")), "roles": roles.get(row.get("index")) or {}, "facts": sorted({str(effect.get("fact")) for effect in row.get("effects") or ()}),
                         "judgement": row.get("judgement"), "status": execution.get("status"), "account": " ".join(str(execution.get("evidence") or "").split())[:ACCOUNT]})
    return told


def _key(step: Mapping[str, Any]) -> str:
    return json.dumps([step["skill"], step["roles"] or step["facts"]], sort_keys=True, default=str)


def named(step: Mapping[str, Any]) -> str:
    """A step as a text names it: its skill, and the roles it was bound to."""
    roles = ", ".join(f"{key}={value}" for key, value in sorted((step.get("roles") or {}).items()))
    return f"`{step['skill']}`" + (f" ({roles})" if roles else "")


def across(name: str, runs: Mapping[str, Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """What run ``name`` says together with the runs held before it from the same start (``runs``: name -> ``{start, files, steps}``,
    ``files``: the Actor's files of the version that ran, in the order they were made): ``held_before`` rows ``{step, run}`` and ``not_yet`` rows ``{step, versions, runs}``."""
    this = runs[name]
    before = []
    for other, held in runs.items():
        if other == name:
            break
        if held.get("start") == this.get("start") and held.get("steps"):
            before.append((other, held))
    done = {_key(step) for step in this.get("steps") or () if step["judgement"] == HELD}
    found: dict[str, list[dict[str, Any]]] = {"held_before": [], "not_yet": []}
    seen = set()
    for step in this.get("steps") or ():
        key = _key(step)
        if key in done or key in seen:
            continue
        seen.add(key)
        tried = [(other, held, [item for item in held["steps"] if _key(item) == key]) for other, held in before]
        tried = [item for item in tried if item[2]]
        good = next((other for other, _held, steps in reversed(tried) if any(item["judgement"] == HELD for item in steps)), None)
        if good is not None:
            if runs[good].get("files") != this.get("files"):
                found["held_before"].append({"step": step, "run": good})
            continue
        names = [other for other, _held, _steps in tried] + [name]
        versions = {str(runs[other].get("files")) for other in names}
        if len(versions) > 1:
            found["not_yet"].append({"step": step, "versions": len(versions), "runs": names})
    return found


def table(runs: Iterable[tuple[str, Mapping[str, Any]]]) -> dict[str, dict[str, Any]]:
    """The held runs in the order they were made, one short row each: kind, which version of the files ran (numbered as they first
    ran), whether the planner observed the goal, and each step with its judgement."""
    versions: dict[str, int] = {}
    told = {}
    for name, held in runs:
        row: dict[str, Any] = {"kind": held.get("kind")}
        if held.get("files"):
            row["version"] = versions.setdefault(str(held["files"]), len(versions) + 1)
        if held.get("steps") is not None:
            row.update(goal_observed=held.get("goal_observed"), steps=[f"{named(step)}: {step['judgement']}" for step in held["steps"]])
        told[name] = row
    return told
