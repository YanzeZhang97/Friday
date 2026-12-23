"""What another task's own skill showed since a decision brings that decision back (framework 0.56.0).

The user's instruction of 2026-12-14: "The Curator can compare actions across tasks. The gap is what brings an earlier
decision back for consideration. An action can receive a local-only decision in one task. A later task can then
demonstrate a similar effect under a different action name, while the earlier decision receives no new evidence
under its original task and action name. Both execution records may exist without the Curator recognizing that the
later one gives it a reason to revisit the earlier decision. Make that evidence available in a way the Curator can
use during normal curation. It should be able to inspect the relevant declarations, prior decisions, and executions,
compare the actions, and decide what is worth sharing. Leave candidate discovery to the Curator. Do not supply a
candidate name, a task pair, or a desired conclusion. A component, a complete planner-selectable action, or a decision
to keep both implementations local are all legitimate outcomes."

What stood before. A decision of a Curator about a skill of a task's own is kept with the library by the task and the
name of the skill, with the runs of that skill it was made on (:func:`friday_agent.learning_cycle.local_skills`). It
awaits a decision again when runs of *that* skill show an ending those records did not, or a revised part: the rule
looks under one task and one name. A later task's skill is listed as never considered, and the session that
considers it is given the parts, the runs and the decisions of every earlier task, so it can compare. Nothing told it
that the earlier decisions were made without the later skill on record, and nothing asked it about them: they read as
closed.

What a cycle does where its registration says so (:data:`TERM`):

- **A decision keeps what it was made on across the tasks** (:func:`horizon`, kept under :data:`FIELD`): for every
  skill of another task's own that had been executed in the runs the round was given, the endings those runs showed
  and the parts that had run.
- **A decision is open again on what another task showed since** (:func:`since`, :data:`AWAITS`): a skill of another
  task's own that was executed and that the decision was not made on, or one it was made on that runs since show
  with another ending or under a revised part. It is the rule that already holds under the skill's own name, read
  across the tasks. It is a fixed rule of the records: every skill of every other task counts alike, whatever it is
  called and whatever it does. The host compares no two skills, names no pair and no candidate, and says nothing of
  what should come of it. A decision made before the term has no such record; what it was made on is read from the
  records its session was given, where the host still holds them, and otherwise every skill of another task counts
  as new to it.
- **The Curator is told, and answers in the form it already has**: the trigger (:data:`TRIGGER`), the skill among
  those that await a decision, and ``considered`` with one of the dispositions it always had. To leave a decision as
  it was is to give it again, with why it stands beside what was recorded since. A decision that shared something
  names the entry it went into then, so in such a cycle an item may name an entry the published library holds and
  the hand-over leaves as it is (:func:`friday_agent.learning_cycle.considered_refusals`, ``standing``); before, an
  item that shared had to name an entry of the same hand-over, and a decision that stands would have been refused.
- **One file sets the skills of every task side by side** (:func:`text`, ``local_skills.md``): for each, what its
  declaration says it does and predicts, the runs by how they ended, the functions of the library the host recorded
  entries into while the planner executed it, the decision on record with its reason, and which skills of other
  tasks were recorded since that decision. Every line is copied or counted from what the session is given already.

A cycle that does not name the term is what it was.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

TERM = "evidence_across_tasks"      # the key of a registration under which what another task's own skill showed since a decision brings that decision back
FIELD = "across"                    # of a decision on record: what it was made on of the other tasks' own skills
AWAITS = "evidence_of_other_tasks"  # why a skill awaits a decision (:func:`friday_agent.learning_cycle.local_skills`)
TRIGGER = "evidence_of_other_tasks_on_a_decision"
TRIGGER_WORDS = (
    "Since an earlier decision of yours about a skill of a task's own, skills of other tasks' own were executed in runs on record that the decision was "
    "not made on: skills it had not seen, or skills it had seen that ended otherwise or ran under a revised part (`local_skills.md`)."
)
MARK = 'In the user\'s words: "It may share a whole skill, a condition, a check, or a supported scope restriction, or keep the\n'
TOLD = """A decision about a skill of a task's own was made on the runs there were, of every task. Where a line above says that
skills of other tasks' own were recorded since, the decision is open again for that reason alone: it was made without
them. Nothing here says that any of them does what the earlier skill does; under another name one may, and whether
one does is yours to judge. `local_skills.md` sets the skills of every task side by side: what each declaration says
the skill does and predicts, its runs by how they ended, the functions of the library that were entered while the
planner executed it, your decision with its reason, and what was recorded since. The declarations and the code are
in `tasks/<name>/part/`, the runs in `tasks/<name>/trajectories/`. Compare what you judge worth comparing. A complete
skill the planner can select, a smaller part, or both skills staying in their tasks are each a result; a decision
that stands is given again, with why it stands beside what was recorded since. Where the knowledge of a skill is in
an entry the published library holds already, because a decision that shared it stands or an earlier round put it
there, `entry` names that entry: one your package leaves as it is need not be listed in `entries` for it, and such an
item goes with `retain` as well.

"""
HEAD = (
    "# The skills of the tasks' own", "",
    "Made from the public records, the host's record of the calls into the library and the parts you are given. A skill here is declared",
    "by the part of one task and is not shared. For each: what its declaration says of it, the runs in which it was executed, by what the",
    "planner's rows show of it, the functions of the library the host recorded entries into while the planner executed it, and what a",
    "Curator decided of it, when one did. Where a decision is on record, the file says which skills of other tasks' own were executed in",
    "runs that decision was not made on. The file compares nothing: it does not say which of these skills do alike.", "",
)


def horizon(listed: Sequence[Mapping[str, Any]], task: str) -> dict[str, dict[str, Any]]:
    """What a decision about a skill of ``task`` is made on of the other tasks' own skills: by ``task/skill``, the endings on record and the parts that ran.

    ``listed``: :func:`friday_agent.learning_cycle.local_skills` of the runs the round was given.
    """
    return {f"{item['task']}/{item['skill']}": {"endings": sorted(item["endings"]), "parts": list(item["parts"]), "runs": len(item["runs"])} for item in listed if item["task"] != task}


def since(task: str, decision: Mapping[str, Any], listed: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The skills of other tasks' own that runs on record show and the decision was not made on, each with what is new of it.

    ``{"task", "skill", "first": True, "runs"}`` for a skill the decision had not seen executed, and ``{"task",
    "skill", "first": False, "endings", "parts"}`` for one it had seen that runs show with an ending, or under a
    part, it had not. A decision without a record of what it was made on (:data:`FIELD`) had seen none.
    """
    seen = decision.get(FIELD) or {}
    found = []
    for item in listed:
        if item["task"] == task:
            continue
        had = seen.get(f"{item['task']}/{item['skill']}")
        if had is None:
            found.append({"task": item["task"], "skill": item["skill"], "first": True, "runs": len(item["runs"])})
            continue
        endings = sorted(ending for ending in item["endings"] if ending not in had.get("endings", ()))
        parts = [part for part in item["parts"] if part not in had.get("parts", ())]
        if endings or parts:
            found.append({"task": item["task"], "skill": item["skill"], "first": False, "endings": endings, "parts": parts})
    return found


def _named(news: Sequence[Mapping[str, Any]]) -> str:
    by_task: dict[str, list[str]] = {}
    for item in news:
        by_task.setdefault(item["task"], []).append(item["skill"])
    return "; ".join(f"task `{task}`: " + ", ".join(f"`{skill}`" for skill in skills) for task, skills in by_task.items())


def why(decision: Mapping[str, Any], news: Sequence[Mapping[str, Any]]) -> str:
    """Why a skill awaits a decision on what other tasks showed (:func:`since`), in the words of the list a session is given."""
    first, other = [item for item in news if item["first"]], [item for item in news if not item["first"]]
    said = f"decided as `{decision.get('disposition')}` in session {decision.get('session')}; "
    if FIELD not in decision:
        return said + "no record was kept then of what it was made on of the other tasks, and skills of other tasks' own have been executed in runs on record: " + _named(news)
    told = []
    if first:
        told.append("skills of other tasks' own were executed that it was not made on: " + _named(first))
    if other:
        told.append("skills of other tasks' own that it was made on ended otherwise or ran under a revised part: " + _named(other))
    return said + "since then " + ", and ".join(told)


def declared(part: Path | str) -> dict[str, dict[str, Any]]:
    """The skills a part declares as its own, by name, as its ``skill_model.json`` holds them; empty when it cannot be read as a declaration."""
    path = Path(part) / "skill_model.json"
    try:
        model = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    skills = model.get("skills") if isinstance(model, Mapping) else None
    return {skill["name"]: skill for skill in skills or () if isinstance(skill, Mapping) and isinstance(skill.get("name"), str)}


def _one_line(value: Any, limit: int = 400) -> str:
    said = " ".join(str(value).split())
    return said if len(said) <= limit else said[: limit - 1].rstrip() + "…"


def _claims(items: Any) -> str:
    listed = [item for item in items or () if isinstance(item, Mapping)]
    return "; ".join(f"`{item.get('name')}`" + (f": {_one_line(item['claim'], 240)}" if isinstance(item.get("claim"), str) and item["claim"].strip() else "") for item in listed)


def text(listed: Sequence[Mapping[str, Any]], *, declarations: Mapping[str, Mapping[str, Mapping[str, Any]]], entered: Mapping[tuple[str, str], Mapping[str, Any]] | None = None) -> str:
    """``local_skills.md`` of a cycle that names the term: the skills of every task's own side by side (see the module's text).

    ``listed``: :func:`friday_agent.learning_cycle.local_skills` with ``across``. ``declarations``: by task, the
    skills the part that runs now declares (:func:`declared`). ``entered``: by ``(task, skill)``, ``{"runs": how many
    of its runs have the host's record of calls, "functions": {name: in how many of them it was entered while the
    planner executed the skill}}``; None when the cycle keeps no such record.
    """
    lines = list(HEAD)
    lines += ["## All of them", "", "| task | skill | what its declaration says it does | the effects it predicts | executed | decided |", "|---|---|---|---|---|---|"]
    for item in listed:
        entry = (declarations.get(item["task"]) or {}).get(item["skill"]) or {}
        effects = ", ".join(f"`{effect.get('name')}`" for effect in entry.get("effects") or () if isinstance(effect, Mapping)) or "-"
        ran = ", ".join(f"`{ending}` in {len(runs)}" for ending, runs in sorted(item["endings"].items()))
        decision = item.get("decision")
        decided = "no" if decision is None else f"`{decision.get('disposition')}` (session {decision.get('session')})" + (", open again" if item.get("awaits") else "")
        does = _one_line(entry.get("does"), 160).replace("|", "/") if entry.get("does") else "(not declared by the part that runs now)"
        lines.append(f"| `{item['task']}` | `{item['skill']}` | {does} | {effects} | {ran} | {decided} |")
    lines.append("")
    for item in listed:
        task, skill = item["task"], item["skill"]
        lines += [f"## task `{task}`, skill `{skill}`", ""]
        entry = (declarations.get(task) or {}).get(skill)
        if entry is None:
            lines.append(f"- The part of `{task}` that runs now declares no skill of this name (`tasks/{task}/part/skill_model.json`): the runs below are of an earlier part.")
        else:
            lines.append(f"- Declared in `tasks/{task}/part/skill_model.json`" + (f": {_one_line(entry['does'])}" if isinstance(entry.get("does"), str) and entry["does"].strip() else "") + ".")
            for name, what in (("roles", "Roles"), ("parameters", "Parameters")):
                if isinstance(entry.get(name), Mapping) and entry[name]:
                    lines.append(f"- {what}: " + "; ".join(f"`{key}`: {_one_line(value, 160)}" for key, value in entry[name].items()) + ".")
            if _claims(entry.get("conditions")):
                lines.append("- Conditions: " + _claims(entry.get("conditions")) + ".")
            if _claims(entry.get("effects")):
                lines.append("- Effects it predicts: " + _claims(entry.get("effects")) + ".")
            named = [f"`{entry[key]}` ({key})" for key in ("candidates", "validate", "execute") if isinstance(entry.get(key), str)]
            if named:
                lines.append("- Its functions in the part: " + ", ".join(named) + ".")
        lines += [f"- `{ending}` in {len(runs)} run(s): " + ", ".join(f"`{run}`" for run in runs) + "." for ending, runs in sorted(item["endings"].items())]
        calls = None if entered is None else entered.get((task, skill))
        if calls is not None:
            if not calls["runs"]:
                lines.append("- None of its runs has the host's record of calls: which functions of the library were entered under it is not on record.")
            elif calls["functions"]:
                lines.append(f"- Functions of the library entered while the planner executed it, of {calls['runs']} run(s) with the host's record of calls (`shared_calls.md`): "
                             + ", ".join(f"`{name}` in {count}" for name, count in sorted(calls["functions"].items())) + ".")
            else:
                lines.append(f"- No function of the library was entered while the planner executed it, in {calls['runs']} run(s) with the host's record of calls.")
        decision = item.get("decision")
        if decision is None:
            lines.append("- No decision about sharing it is on record.")
        else:
            lines.append(f"- Decided in session {decision.get('session')}: `{decision.get('disposition')}`" + (f", into the entry `{decision['entry']}`" if decision.get("entry") else "") + f". {decision.get('why') or ''}".rstrip())
            news = item.get("since") or ()
            if not news:
                lines.append("- Nothing of another task's own was recorded since that the decision was not made on.")
            elif FIELD not in decision:
                lines.append("- No record was kept of what that decision was made on of the other tasks. Skills of other tasks' own executed in runs on record: " + _named(news) + ".")
            else:
                first, other = [new for new in news if new["first"]], [new for new in news if not new["first"]]
                if first:
                    lines.append("- Executed in runs on record since, and not among what that decision was made on: " + _named(first) + ".")
                for new in other:
                    shown = ([f"ended as {', '.join(f'`{ending}`' for ending in new['endings'])}, which the runs of that decision did not show"] if new["endings"] else []) + (["ran under a revised part"] if new["parts"] else [])
                    lines.append(f"- Since that decision task `{new['task']}`, skill `{new['skill']}` " + " and ".join(shown) + ".")
        if item.get("awaits"):
            lines.append(f"- It awaits a decision of this session: {item['why']}.")
        lines.append("")
    return "\n".join(lines)


def curator_text(text: str) -> str:
    """A Curator's task with what the term adds, where the task lists the skills that await a decision. A task that lists none is what it was."""
    if MARK not in text:
        return text
    if text.count(MARK) != 1 or TOLD.splitlines()[0] in text:
        raise ValueError("a cycle that brings a decision back on what other tasks showed tells it once, where the task lists the skills that await a decision")
    return text.replace(MARK, TOLD + MARK)
