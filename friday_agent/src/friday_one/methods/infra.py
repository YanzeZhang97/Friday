"""The options of track G (`infra.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`."""

from __future__ import annotations

import re

from friday_one.methods import Option


def _salt(value: object) -> bool:
    """None, or a name of 8 to 64 letters, digits, dots, hyphens and underscores (no separator of the digest's text)."""
    return value is None or (isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._-]{8,64}", value) is not None)


OPTIONS: list[Option] = [
    Option(
        name="infra.depth_archive",
        default="as_computed",
        changes="conditions",
        summary="how the depth maps of a run's record are stored: in double precision as 1.0 stores them, or as the integers of the renderer's buffer they were "
                "computed from (friday_agent.depth_form). Every reader gets the same map in every bit, checked by its digest; a tool of an earlier "
                "framework cannot read the second form. A record takes much less space (measured on a recorded run)",
        allowed=("as_computed", "integers"),
        objectives=(),
        costs="",
        recommended="integers",
        zero_tokens=True,
    ),
    Option(
        name="infra.draw_salt",
        default=None,
        changes="conditions",
        summary=("what fixes the order in which a gate or a regression draws a task's starts from the registered pool, beside the task and the start itself. "
                 "None (1.0): the digest of campaign.json, so two campaigns that differ in any line of it draw in different orders. A registered text: that "
                 "text, so the arms of a paired contrast that register the same one draw in the same order. It is registered before the first start and "
                 "says nothing of the starts; which of the drawn ones are eligible is still decided by each arm's own program"),
        allowed=_salt,
        allowed_told="None, or a text of 8 to 64 letters, digits, '.', '_' and '-'",
        objectives=(),
        costs="",
    ),
    Option(
        name="infra.next_task",
        default="list",
        changes="method",
        also_changes=("conditions",),
        summary="which of the registered tasks comes next: the next one listed, as 1.0 takes them; the next one of a draw fixed by the draw salt; or the one the "
                "Curator chooses among those that are left, in one more turn of the round before it (friday_one.task_order). `chosen_by` of the campaign.json "
                "says the same word. A chosen order is part of the method and is confounded with what the tasks are: arms are compared on one order, "
                "and the order that was met can be registered as a list. The message that asks the Curator says what to prefer: that is advice, so `curator` stays off unless an "
                "experiment is about it",
        allowed=("list", "draw", "curator"),
        objectives=(2, 3),
        costs="`draw`: nothing. `curator`: one turn more in each round but the last two (no episode); not yet measured live",
    ),
    Option(
        name="infra.grasp_proposals",
        default="",
        changes="conditions",
        summary="the grasp-proposal service a program's `generate_grasps` is answered by; its address is `services.grasp` of the campaign.json. The service is the "
                "operator's: a start is refused while nothing listens there, and the Host never starts or stops it. Empty: none, as 1.0 is registered, and the "
                "tool answers that its backend is absent. Arms of one contrast have it alike",
        allowed=("", "contact-graspnet"),
        objectives=(1,),
        costs="no token and no episode of the Host's; one service more on the card, and its answers inside the episodes that ask it",
        zero_tokens=True,
    ),
    Option(
        name="infra.checkpoints",
        default=0,
        changes="conditions",
        summary="after every so many recorded tasks, whatever their outcome, the system as it stands is written once, read-only and hashed, beside the campaign's folder "
                "(friday_one.checkpoints): programs, versions, library, store, registration, environment, sources, and each accepted program linked with that library. 0: none, as in 1.0. "
                "It changes nothing a role or an "
                "episode is given, and one that fails stops nothing",
        allowed=lambda value: type(value) is int and value >= 0,
        allowed_told="a whole number of tasks, or 0 for none",
        objectives=(3,),
        costs="no token and no episode; a short wait between two tasks and the space of the files, which grow with the tasks (measured on a recorded campaign)",
        recommended=5,
    ),
]
