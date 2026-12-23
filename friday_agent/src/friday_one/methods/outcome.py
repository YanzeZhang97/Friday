"""The options of track U (`outcome.*`): what is kept of a task that ended without an accepted program, whether the Host
goes on with it, and whether its program may be evaluated. Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`.

None of them changes whether a task's development succeeded: that is decided where 1.0 decides it (``machine:first_judged``,
the first program accepted within its verdict runs), and nothing later sets it (:mod:`friday_one.outcome`)."""

from __future__ import annotations

import re

from friday_one.methods import Option


def _criteria(value: object) -> bool:
    return isinstance(value, str) and (value == "" or re.fullmatch(r"[0-9a-f]{64}", value) is not None)


OPTIONS: list[Option] = [
    Option(
        name="outcome.kept_program",
        default="none",
        changes="method",
        also_changes=("conditions",),
        summary=("The program the Host keeps of a task that ended without an accepted one. none (1.0): no program stands for such a task. last: the "
                 "program of its last valid verdict run. latest_completing: the latest program whose valid verdict run brought the goal about, and the "
                 "last one when none did. The choice reads the verdict runs of the first program from the registered start and nothing else; every "
                 "candidate and what the other rule would keep are on record. A kept program is run from the ordinary start once, as an accepted one is. "
                 "The task stays unresolved, and nothing is lifted, copied or adopted from it."),
        allowed=("none", "last", "latest_completing"),
        objectives=(1, 2),
        costs=("no session and no token; one episode from the ordinary start for each task without an accepted program that has an executable one "
               "(two when the first is not valid); measured on stand-ins, not live"),
        recommended="latest_completing",
    ),
    Option(
        name="outcome.unresolved_learning",
        default="closed",
        changes="conditions",
        summary=("What follows when the kept program of an unresolved task shows a sign from the ordinary start. closed (1.0 has no such run): the run "
                 "stays on record and nothing follows. repair: that run goes to the Actor in the late revision the campaign registers "
                 "(budgets.challenge.late_revisions, the quotas and ceiling of a challenge revision); the revision is kept in the place of the "
                 "program only when the Host's retests from the registered and the ordinary start show no sign. The task stays unresolved either way."),
        allowed=("closed", "repair"),
        objectives=(1, 2),
        costs=("repair: for each unresolved task whose kept program shows a sign from the ordinary start, one revision of the Actor under the "
               "challenge revision's ceiling and two retest episodes (measured on stand-ins; not measured live for such a task)"),
    ),
    Option(
        name="outcome.evaluation",
        default="accepted",
        changes="conditions",
        summary=("Which programs the final verification and an evaluation of given programs run. accepted (1.0): the final program of a resolved task; "
                 "an unresolved task runs nothing. kept: the kept program of an unresolved task as well, from the same starts, every row saying "
                 "`development: unresolved` and `program: kept`; no figure counts such a row with those of accepted programs."),
        allowed=("accepted", "kept"),
        objectives=(1,),
        costs=("no session and no token; for each unresolved task with a kept program one episode from each start of the final verification "
               "(2 + the number of fresh starts), or from each registered start of an evaluation"),
        recommended="kept",
        zero_tokens=True,
    ),
    Option(
        name="outcome.criteria",
        default="",
        changes="conditions",
        summary=("The primary reporting criteria of a comparison, fixed before it starts: the SHA-256 of the campaign's reporting-criteria.json "
                 "(friday_one.outcome_metrics). Empty (1.0): none is registered. It changes no run: the report reads the file, holds it to this "
                 "digest, names it, and tells the figures it defines as primary beside all the others."),
        allowed=_criteria,
        allowed_told="\"\" or the SHA-256 of reporting-criteria.json (64 hexadecimal digits)",
        objectives=(),
        costs="none",
        zero_tokens=True,
    ),
]
