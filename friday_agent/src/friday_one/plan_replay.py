"""The search of a program made again on facts its own runs observed, without an episode (Friday 1.0.1, track A).

A practice run costs minutes of a simulator and one of a bounded number of runs. Whether the planner finds a sequence at
all from facts already on record costs neither: the planner is a function of the declaration, the program and the facts.
:func:`replay` runs the planner an episode has (the same module, the same bounds, ordering and policy) on the composed
program, in the sandbox a program runs in, once for each given state, and executes nothing.

What it answers for a state, and what it does not:

* ``found``: the sequence chosen. What asks a tool is left open (it counts as unknown, as the planner counts a check that
  raises), so ``found`` is necessary for an episode to act from this state, and not sufficient.
* ``none``: no sequence, with the diagnosis (:mod:`friday_one.plan_diagnosis`). Two searches more say which correction
  would change it: one in which each generator is told the steps before it as executed (a generator that waits for
  ``history``), and one with wider bounds.
* ``undecided``: no sequence, and the answer rests on something the replay does not have: a generator asked for a tool, a
  function answered after its tool was refused, a function read a fact the record does not hold, or the search reads a
  value of the module that ``observe`` (after an executed step: that step as well) may leave there. A record holds the
  facts of a moment, not the module of the program that observed them. Undecided too, whatever a search would choose, when
  the record does not say what the planner had kept from the steps before (below).

Between two searches of an episode the planner keeps more than ``history``: which sequences failed since a step last did
not, the skill of the last step when it failed, how often each skill did what it predicted in this episode (with their
bindings, for a model with evidence), and how many validations were made. A ``search`` row says none of it. All of it
follows from the rows before (:func:`memory_of`), and the search is made with it. Not kept: what the validations of an
earlier search on the same facts said; they are asked again.

The states are the observations of runs the Actor holds. No service is asked, no episode is run, no model is called.
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import skill_model as skill_models
from friday_agent.isolation.planner import Bounds, SearchPolicy

from friday_one import plan_diagnosis

INSIDE, MEMORY = (Path(__file__).resolve().with_name(name) for name in ("plan_replay_inside.py", "replay_memory.py"))
FOUND, NONE, UNDECIDED = "found", "none", "undecided"
CPU_S, WALL_S, MEMORY_BYTES = 20, 40.0, 2 * 1024**3
DEEPER, WIDER = 3, 4  # the search with wider bounds: this many steps more, this many times the expansions
MAX_STATES = 6
JUDGEMENTS = ("as_predicted", "unconfirmed", "failed", "deviated")  # those of the planner


class ReplayFailed(RuntimeError):
    """The replay gave no answer (the sandbox did not start, a limit was reached): nothing is said of the program."""


@dataclasses.dataclass(frozen=True)
class State:
    """Facts a run observed: ``<run>#<index of the observation>``, the facts as its row tells them, the names it told as
    unknown, the steps executed before it (what ``history`` held), and the ``(skill, key)`` sequence the run chose from it.
    ``plans``: for each of those steps the sequence it was the first of (None, or no entry: not on record); ``validations``:
    how many first steps had been validated before; ``searched``: whether the run had made a search before this one."""

    name: str
    facts: Mapping[str, Any]
    unknown: tuple[str, ...] = ()
    history: tuple[Mapping[str, Any], ...] = ()
    chosen: tuple[tuple[str, str], ...] | None = None
    plans: tuple[tuple[tuple[str, str], ...] | None, ...] = ()
    validations: int = 0
    searched: bool = False


def memory_of(state: State) -> tuple[dict[str, Any], list[str]]:
    """What the planner of the run kept from the steps before ``state``, as it keeps it (the end of ``Planner.execute``), and in
    words what of it the record does not say."""
    failed: list[Any] = []
    failed_skill, in_episode, steps, failing = None, {}, [], []
    unjudged = unbound = False
    for index, step in enumerate(state.history):
        skill, binding, judgement = step.get("skill"), step.get("binding"), step.get("judgement")
        plan = state.plans[index] if index < len(state.plans) else None
        if judgement not in JUDGEMENTS or not isinstance(skill, str):
            unjudged = True
            continue
        unbound = unbound or binding is None
        count = in_episode.setdefault(skill, [0, 0])
        if judgement in ("failed", "deviated"):
            count[1] += 1
            failed, failed_skill, failing = [*failed, plan], skill, [*failing, [skill, binding]]
            steps.append([skill, binding, 0])
        else:  # the scene is another one: what failed before says nothing about it
            failed, failed_skill, failing = [], None, []
            if judgement == "as_predicted":
                count[0] += 1
                steps.append([skill, binding, 1])
    missing = [what for what, lost in (("the sequence of a step that failed", None in failed), ("how a step was judged", unjudged), ("the binding of a step", unbound)) if lost]
    return {"failed": [plan for plan in failed if plan is not None], "failed_skill": failed_skill, "in_episode": in_episode, "episode_steps": steps, "episode_failed": failing,
            "validations": state.validations}, missing


def _holds_array(value: Any) -> bool:
    if isinstance(value, Mapping):
        return "$array" in value or any(_holds_array(item) for item in value.values())
    return isinstance(value, list) and any(_holds_array(item) for item in value)


def states_of(name: str, rows: Sequence[Mapping[str, Any]]) -> list[State]:
    """The states the searches of a run started from, in order, one per number of executed steps. Where the planner looked
    again before it acted, the state is the last observation (the one it acted on)."""
    found: dict[int, State] = {}
    history: list[dict[str, Any]] = []
    plans: list[tuple[tuple[str, str], ...] | None] = []
    chosen: tuple[tuple[str, str], ...] | None = None  # of the last search
    begun: tuple[tuple[str, str], ...] | None = None  # the sequence of the step that runs
    started: dict[str, Any] = {}
    observed: Mapping[str, Any] | None = None
    validations, searched = 0, False
    for row in rows:
        kind = row.get("kind")
        if kind == "observation":
            observed = row if row.get("error") is None and not _holds_array(row.get("facts")) else None
        elif kind == "step_start":
            started = {key: row.get(key) for key in ("skill", "key", "binding")}
            begun = chosen if chosen and chosen[0] == (str(row.get("skill")), str(row.get("key"))) else None
        elif kind == "step":
            execution = row.get("execution") or {}
            history.append({"skill": row.get("skill"), "key": row.get("key"), **started, "execution": execution.get("status"), "reason": execution.get("reason"), "judgement": row.get("judgement")})
            plans.append(begun)
            started, begun = {}, None  # a step whose start is not on record has none of another's
        elif kind == "search":
            plan = (row.get("chosen") or {}).get("steps")
            chosen = None if plan is None else tuple((str(step.get("skill")), str(step.get("key"))) for step in plan)
            if observed is not None:
                found[len(history)] = State(name=f"{name}#{observed.get('index')}", facts=dict(observed.get("facts") or {}), unknown=tuple(observed.get("unknown") or ()),
                                            history=tuple(dict(item) for item in history), chosen=chosen, plans=tuple(plans), validations=validations, searched=searched)
            searched = True
            validations += sum(item.get("reused") is False for item in row.get("validations") or ())
    return [found[steps] for steps in sorted(found)]


def inside(text: Path) -> str:
    """What the sandbox is started with for the part of a replay in the file ``text``: the way to the packages there, the
    function that puts back what a planner had kept (``remember``), and that part."""
    return "import sys; sys.path.insert(0, '/site')\n" + MEMORY.read_text(encoding="utf-8") + "\n\n" + text.read_text(encoding="utf-8")


def replay(program: str, model_text: str, states: Sequence[State], *, tools: Sequence[Sequence[str]], bounds: Bounds, ordering: str = "guided",
           policy: SearchPolicy | None = None, sandbox: Any = None) -> list[dict[str, Any]]:
    """One answer per state (at most :data:`MAX_STATES`): ``{state, answer, chosen, as_recorded, diagnosis, tools_asked, facts_not_on_record, module_values,
    memory_not_on_record, error}``.

    ``program``: the program that would run (the kit's part and a package's files included); ``model_text``: its full
    declaration; ``tools``: ``(name, layer, capability)`` of the program's public tools. :class:`ReplayFailed` when the
    sandbox gave no answer.
    """
    states = list(states)[:MAX_STATES]
    if not states:
        return []
    if sandbox is None:
        from friday_agent.sandbox import verified_sandbox

        sandbox = verified_sandbox()
    source = skill_models.compose(program, model_text, ordering=ordering, bounds=bounds, policy=policy)
    request = {"source": source, "tools": [list(item) for item in tools], "memory_bytes": MEMORY_BYTES, "cpu_seconds": CPU_S, "deeper": DEEPER, "wider": WIDER,
               "states": [{"name": state.name, "facts": dict(state.facts), "history": [dict(item) for item in state.history], "memory": memory_of(state)[0]} for state in states]}
    try:
        done = subprocess.run(sandbox.argv(inside(INSIDE)), input=json.dumps(request), capture_output=True, text=True, timeout=WALL_S, check=False, env={}, cwd="/")  # noqa: S603
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReplayFailed(f"the replay did not end: {type(error).__name__}") from None
    try:
        answers = json.loads(done.stdout)["answers"]
    except (ValueError, KeyError, TypeError):
        raise ReplayFailed(f"the replay gave no answer (exit {done.returncode}): {done.stderr[-300:]}") from None
    model = json.loads(model_text)
    before = [(bool(state.history), state.searched) for state in states]
    left = {when: plan_diagnosis.left_in_the_module(program, model, executed=when[0], searched=when[1]) for when in set(before)}  # the text's, whatever the state
    return [_answer(state, told, program, model, bounds, left[when]) for state, told, when in zip(states, answers, before, strict=True)]


def _facts_read(search: Mapping[str, Any]) -> tuple[set[str], set[str]]:
    """The facts any function of a replayed search read, and those a step of it predicted."""
    considered = [item for row in search["rows"] if row.get("kind") == "search" for one in row.get("passes") or () for item in one.get("considered") or ()]
    read = {fact for call in search["calls"] for fact in call["reads"]} | {item["fact"] for item in search["goal"]["reads"]}
    for item in considered:
        read |= {part["fact"] for condition in item.get("conditions") or () for part in condition.get("reads") or ()}
        read |= {part["fact"] for part in (item.get("goal") or {}).get("reads") or ()}
    return read, {fact for item in considered for fact in item.get("predicted") or {}}


def _answer(state: State, told: Mapping[str, Any], program: str, model: Mapping[str, Any], bounds: Bounds, left: Sequence[str]) -> dict[str, Any]:
    result: dict[str, Any] = {"state": state.name, "answer": UNDECIDED, "chosen": None, "as_recorded": None, "diagnosis": None, "tools_asked": [],
                              "facts_not_on_record": [], "module_values": list(left),
                              "memory_not_on_record": memory_of(state)[1], "error": told.get("error")}
    search = told.get("search")
    if search is None:
        return result
    read, predicted = _facts_read(search)
    result["facts_not_on_record"] = sorted(read - set(state.facts) - set(state.unknown) - predicted)
    result["tools_asked"] = sorted({tool for item in search["asked"] for tool in item["tools"]})
    if search["goal"]["status"] == "holds":
        result.update(answer=FOUND, chosen=[])
        return result
    if result["memory_not_on_record"]:
        return result  # what the run chose hung on it: no choice is given for one, and none is called missing
    if search["chosen"] is not None:
        chosen = [(step["skill"], step["key"]) for step in search["chosen"]]
        result.update(answer=FOUND, chosen=[skill for skill, _key in chosen], as_recorded=tuple(chosen) == state.chosen)
        return result
    result["as_recorded"] = state.chosen is None
    asked = any(call["tools"] for call in search["calls"]) or any(item["answered"] for item in search["asked"])
    entry = {"row": search["rows"][-1], "observation": {"facts": dict(state.facts), "unknown": list(state.unknown)}, "after_steps": len(state.history),
             "bounds": bounds.to_mapping(), "skills": [str(skill.get("name")) for skill in model.get("skills") or ()]}
    diagnosis = plan_diagnosis.diagnose_search(entry, program=program, model=model, calls=search["calls"]) or {}
    causes = list(diagnosis.get("causes") or ())
    if told.get("assuming_history") is not None:
        waiting = [item for item in causes if item["cause"] in ("no_candidate", "waits_for_execution")]
        causes = [{"cause": "waits_for_history", "skill": item["skill"], "facts": item.get("facts")} for item in waiting] + [item for item in causes if item not in waiting]
    if told.get("beyond_bounds") is not None:
        causes = [{"cause": "beyond_bounds", "length": len(told["beyond_bounds"]), "skills": [step["skill"] for step in told["beyond_bounds"]]},
                  *[item for item in causes if item["cause"] != "search_bound"]]
    diagnosis.update(causes=causes, kind=plan_diagnosis.KIND_OF[causes[0]["cause"]] if causes else "undecided")
    result.update(answer=UNDECIDED if asked or result["facts_not_on_record"] or result["module_values"] else NONE, diagnosis=diagnosis)
    return result


def text(answers: Sequence[Mapping[str, Any]]) -> str:
    """What the answers say, one line per state (and the lines of a diagnosis below it)."""
    lines = []
    for told in answers:
        run, _, index = str(told["state"]).rpartition("#")
        head = f"- a search on the facts of observation {index} of {run}: "
        if told["memory_not_on_record"] and told["answer"] == UNDECIDED and not told["error"]:
            lines.append(head + f"not decided: the record does not say {' or '.join(told['memory_not_on_record'])}")
        elif told["diagnosis"] is None and told["answer"] == UNDECIDED:
            lines.append(head + f"not made ({told['error'] or 'no answer'})")
        elif told["answer"] == FOUND:
            same = " (the sequence that run chose)" if told["as_recorded"] else ""
            lines.append(head + (" -> ".join(f"`{name}`" for name in told["chosen"]) + same if told["chosen"] else "the goal check holds already"))
            if told["tools_asked"]:
                lines.append(f"  what asks {', '.join(told['tools_asked'])} was left open")
            if told["module_values"] and not told["as_recorded"]:
                lines.append(f"  made without what `observe` or an earlier search leaves in the module: {', '.join(told['module_values'])}")
        elif told["answer"] == NONE:
            lines.append(head + "no sequence")
            lines += ["  " + line for line in plan_diagnosis.text(told["diagnosis"]).splitlines()]
        else:
            missing = [f"it asks {', '.join(told['tools_asked'])}"] if told["tools_asked"] else []
            missing += [f"it reads what that run did not observe: {', '.join(told['facts_not_on_record'])}"] if told["facts_not_on_record"] else []
            missing += [f"it reads what `observe`, a step or an earlier search leaves in the module: {', '.join(told['module_values'])}"] if told["module_values"] else []
            lines.append(head + "no sequence, and not decided: " + "; ".join(missing))
    return "\n".join(lines)
