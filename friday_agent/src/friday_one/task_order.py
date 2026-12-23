"""Which task of a campaign comes next, out of the ones it registered and has not taken yet (``infra.next_task``).

``tasks`` of a campaign.json is the registered pool. Under ``list`` (the default, the 1.0 rule) it is the order as well: nothing
here writes or reads anything. Under the two other rules the pool is taken in an order that is settled one task at a time:

``draw``     the pool in the order of a digest of the campaign's draw salt (:func:`friday_one.identity.draw_salt`) and each task's
             name: known from the registration alone, no session, no token. The control of a chosen order.
``curator``  the first task is the first of ``tasks``; every later one is chosen by the Curator, in one more turn of the round of
             the task before it, once that round is closed (:func:`ask`), from the instructions of the tasks that are left and
             from what the round's own tools show it. One task left is taken by rule. A round that ends without a choice (its
             turns are used, or it makes no progress) leaves it to the registered order, on record as such.

The choice is a step of the campaign's log, ``T<k>:chosen``, written before anything of task k exists: ``{index, task, by, of}``
(``of``: the tasks it was chosen from). Whatever proposes a task that is not one of these is refused. A Host that dies after the
step reads it again (:func:`met`, by :meth:`friday_one.config.Campaign.load`) and opens that task; one that dies before it makes
the same choice again from the same records (the Curator's is the step ``curate:next_task`` of the task before).

What a choice is made from is the campaign's own training: the pool, the library, the records the Curator reads in every round.
No start of the final verification and nothing of an evaluation is named in it. The reasons stay with the Host: no role of a
later task is told them.

**A chosen order is a part of the method and is confounded with what the tasks are.** Two arms are compared task by task on one
order only: :func:`told` (``python -m friday_one.task_order CAMPAIGN_DIR``) gives the order that was met, to be registered as
``tasks`` under ``list`` for the arm it is held against.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import identity, methods

OPTION = "infra.next_task"
LISTED, DRAWN, CHOSEN = "list", "draw", "curator"  # as `chosen_by` of a campaign.json has them
STAGE = "next_task"
ASKED = "curate:next_task"
TOOL = "choose_next_task"

DESCRIPTION = (
    "Chooses the task that comes after this one. It is called once, when the Host asks for it after the round is closed; the "
    "Host's message lists the tasks that are left."
)
_TEXT = {"type": "string", "minLength": 1}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["task", "keeps", "changes", "reason", "others"],
    "properties": {
        "task": {**_TEXT, "description": "One name of the Host's list."},
        "keeps": {**_TEXT, "description": "What it keeps of the work so far."},
        "changes": {**_TEXT, "description": "What it changes that is worth testing."},
        "reason": {**_TEXT, "description": "Why you choose it, in a few sentences."},
        "others": {
            "type": "array",
            "minItems": 1,
            "description": "The other tasks you weighed, at least one.",
            "items": {"type": "object", "additionalProperties": False, "required": ["task", "why_not"], "properties": {"task": _TEXT, "why_not": _TEXT}},
        },
    },
}
MESSAGE = (
    "The round is closed. One thing is left: which task comes next. {count} tasks of the campaign's list have not been taken yet "
    "(the order they stand in here means nothing):\n\n{tasks}\n\nChoose one of them with `choose_next_task`. Prefer a task that preserves "
    "something meaningful from the work so far while changing something worth testing; if all of them are distant from the work so "
    "far, say so and choose all the same. The task you choose begins with the library as this round leaves it, and the others stay on "
    "the list. What you write of your reasons stays with the Host: no role of the next task is told it."
)
AGAIN = "The next task is not chosen yet. `choose_next_task` takes one name of this list:\n\n{tasks}"
NOT_NOW = "The next task is chosen after the round is closed, when the Host asks for it."
NOT_LEFT = "`{task}` is not one of the tasks that are left; the Host's message lists them."
ONLY_ONCE = "The next task is chosen already."


def rule(campaign: Any) -> str:
    return str(methods.value(campaign, OPTION))


def problems(raw: Mapping[str, Any]) -> list[str]:
    """What keeps ``chosen_by`` and ``methods.infra.next_task`` of a campaign.json from saying one thing."""
    told = rule(raw)
    if raw.get("chosen_by") == told:
        return []
    if told == LISTED:
        return ["`chosen_by` is \"list\": the tasks are taken in the order listed, and no session chooses (another rule is registered in `methods.infra.next_task`)"]
    return [f"`chosen_by` is \"{told}\", as `methods.infra.next_task` says"]


def step(k: int) -> str:
    return f"T{k}:chosen"


def met(raw: Mapping[str, Any], events: Iterable[Mapping[str, Any]]) -> list[str]:
    """The registered pool in the order the campaign takes it: the tasks chosen by now (``T<k>:chosen`` of its log), then the
    rest as registered. ``ValueError`` for a log whose choices are not the pool's."""
    pool = list(raw.get("tasks") or ())
    if raw.get("chosen_by", LISTED) == LISTED:
        return pool
    outputs = {event["step"]: event.get("outputs") or {} for event in events if event.get("kind") == "step_done" and str(event.get("step")).endswith(":chosen")}
    taken: list[str] = []
    while (told := outputs.get(step(len(taken) + 1))) is not None:
        if told.get("task") not in pool or told["task"] in taken:
            raise ValueError(f"the log's {step(len(taken) + 1)} names {told.get('task')!r}, which is not a task of the registered pool that was left")
        taken.append(told["task"])
    return [*taken, *(task for task in pool if task not in taken)]


def left_after(campaign: Any, k: int) -> list[str]:
    """The tasks of the pool that are not among the first ``k`` taken, as registered."""
    taken = campaign.tasks[:k]
    return [task for task in campaign.raw["tasks"] if task not in taken]


def drawn(campaign: Any, tasks: Sequence[str]) -> list[str]:
    """``tasks`` in the order of the campaign's draw."""
    salt = identity.draw_salt(campaign)
    return sorted(tasks, key=lambda task: hashlib.sha256(f"{salt}|{STAGE}|{task}".encode()).hexdigest())


# ------------------------------------------------------------------------------------------------ the machine's part
def take(machine: Any, k: int) -> None:
    """Settle which task is number ``k`` (the step ``T<k>:chosen`` of the campaign's log). Under ``list``: nothing."""
    campaign = machine.campaign
    if rule(campaign) == LISTED:
        return
    left = left_after(campaign, k - 1)

    def effect() -> dict[str, Any]:
        found = _next(machine, k, left)
        if found["task"] not in left:
            raise ValueError(f"task number {k} is one of the {len(left)} registered tasks that are left, not {found['task']!r}")
        return {"index": k, **found, "of": left}

    machine._once(machine.log, step(k), effect)
    campaign.take_order(met(campaign.raw, machine.log.read()))


def _next(machine: Any, k: int, left: Sequence[str]) -> dict[str, Any]:
    if rule(machine.campaign) == DRAWN:
        return {"task": drawn(machine.campaign, left)[0], "by": DRAWN}
    if k == 1:
        return {"task": left[0], "by": "the_first_listed"}
    if len(left) == 1:
        return {"task": left[0], "by": "the_one_left"}
    asked = machine.tc(k - 1).log.state().outputs(ASKED) or {"why": "it was not asked"}
    if asked.get("task") is None:
        return {"task": left[0], "by": "the_registered_order", "why": f"the Curator chose none: {asked.get('why')}"}
    return {"task": asked["task"], "by": CHOSEN}


# ------------------------------------------------------------------------------------------------ the Curator's part
def offer(round_: Any, tools: Any) -> None:
    """Under ``curator``: the tool of the choice, among the round's own from its first turn on, so that the last turn finds the
    conversation's tools as they were."""
    if rule(round_.campaign) != CHOSEN:
        return
    from friday_one.channel import Refusal

    def choose(arguments: dict[str, Any], _call: Any) -> str:
        left = getattr(round_, "next_of", None)
        if left is None:
            raise Refusal(NOT_NOW, spent=False)
        if round_.tc.log.state().is_done(ASKED):
            raise Refusal(ONLY_ONCE, spent=False)
        for name in [arguments["task"], *(other["task"] for other in arguments["others"])]:
            if name not in left:
                raise Refusal(NOT_LEFT.format(task=str(name)[:80]), spent=False)
        round_.tc.log.once(ASKED, lambda: {**arguments, "why": None})
        return json.dumps({"next_task": arguments["task"]})

    from friday_one.curation import told

    # Through the table of the Curator's texts, as every other tool of the round: one test then holds every tool text a
    # Curator session reads. No option names this tool, so the description is the constant above.
    tools.register(TOOL, told.tool_description(TOOL, DESCRIPTION, methods.effective(round_.campaign)), SCHEMA, choose)


def ask(round_: Any) -> None:
    """Under ``curator``, after the round's own turns: the turn in which the next task is chosen, and what became of it (the step
    ``curate:next_task`` of the task's log). With one task left, or none, there is nothing to ask."""
    from friday_one import stage_curate
    from friday_one.task import TurnsUsed

    tc = round_.tc
    if rule(tc.campaign) != CHOSEN:
        return
    left = drawn(tc.campaign, left_after(tc.campaign, tc.index))
    if len(left) < 2:
        return
    chosen = lambda: tc.log.state().is_done(ASKED)  # noqa: E731
    role, why = stage_curate.ROLE, None
    round_.next_of = left
    tasks = "\n".join(f"- `{task}`: \"{tc.campaign.instruction(task)}\"" for task in left)
    while tc.turn_unfinished(role, STAGE) or not chosen():
        if not tc.turn_unfinished(role, STAGE) and tc.no_progress(role, STAGE):
            why = "no_progress"
            break
        text = MESSAGE.format(count=len(left), tasks=tasks) if tc._next_turn(role, STAGE) == 1 else AGAIN.format(tasks=tasks)
        try:
            tc.turn(role, STAGE, text, round_.toolset(), system_prompt=stage_curate.system_prompt(round_.campaign),
                    case=stage_curate.dossier(tc, STAGE, round_=round_))
        except TurnsUsed as used:
            why = f"turns_used: {used}"
            break
    if not chosen():
        tc.log.once(ASKED, lambda: {"task": None, "why": why})


# ------------------------------------------------------------------------------------------------ reading
def told(campaign_dir: Path | str) -> dict[str, Any]:
    """The order a campaign met, for a report and for another campaign's registration: ``{chosen_by, taken, tasks, choices}``;
    the first ``taken`` of ``tasks`` are settled, the rest stand as registered. Reads the campaign's folder and nothing else."""
    folder = Path(campaign_dir)
    raw = json.loads((folder / "campaign.json").read_text(encoding="utf-8"))
    events = []
    for line in (folder / "events.jsonl").read_text(encoding="utf-8").split("\n"):  # a line ends at a newline alone
        try:
            events.append(json.loads(line))
        except ValueError:  # the last line of a running campaign may be half a line
            break
    choices = [event["outputs"] for event in events if event.get("kind") == "step_done" and str(event.get("step")).endswith(":chosen")]
    listed = raw.get("chosen_by", LISTED) == LISTED
    return {"chosen_by": raw.get("chosen_by", LISTED), "taken": len(raw["tasks"]) if listed else len(choices), "tasks": met(raw, events),
            "choices": [{key: choice.get(key) for key in ("index", "task", "by", "why") if key in choice} for choice in choices]}


if __name__ == "__main__":
    print(json.dumps(told(sys.argv[1]), indent=1))
