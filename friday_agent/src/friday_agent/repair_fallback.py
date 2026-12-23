"""A Curator may say with its repair that the library is kept as it was if the repair still fails (framework 0.50.0).

The user's instruction of 2026-12-10 (PROJECT.md D127): "Today, after an initial verification failure, the Curator can
retain the prior library or submit a repaired candidate. If it submits a repair, the host receives the rerun results
after the Curator session ends. Let the Curator state at submission time, 'If this repair still fails verification,
retain the prior library.' When the Curator chooses that option and the result is explicitly `check_failed`, honor it.
Preserve the candidate, repair, run IDs, evidence and reason in the host record, and give the next Actor the prior
library unchanged. Keep `undetermined` distinct from failure. This decision should take no additional Curator session."

What stood before (framework 0.49.0, :mod:`friday_agent.kept_back`). The hand-over that states the outcome of a
round's verification may keep the library as it was with any outcome but ``defect``. With ``defect`` the Curator makes
the one repair of the round, and the runs of a repair are made after its session and are not returned to it. So a
repaired candidate whose check failed again was offered by the registered rule with the evidence ``check_failed``
(or the second item of the ranking was verified), and the Curator had no say in it.

What a cycle does where its registration says so (:data:`TERM`, which goes with the term of
:mod:`friday_agent.kept_back`). The hand-over that states ``defect`` and makes the repair may carry
``"if_repair_fails": {"decision": "retain", "why", "scope", "records"}``. The host keeps that word with the hand-over,
makes the repair and its runs as before, and reads them by its one fixed rule
(:func:`friday_agent.cycle_five.task_evidence`) when it closes the round, with no session:

- the record of the item in a task the repair was run again in is ``check_failed`` (a copy lost a run the program as
  it is frozen completed with both principles met): the word is honoured. The library stays at the version it had
  before the round, nothing
  of the package becomes a version, and the round is closed as :mod:`friday_agent.kept_back` closes one: every
  candidate of the package as it was tested is kept on the frontier with its code as it was tested, the check that
  failed with its runs, the Curator's reason and scope, and it names no code of the library from then on. Beside that
  the host keeps what is the repair's: its kind, the package before it and the package after it (or the copy before
  and after), and the runs before and after it;
- no such task is ``check_failed``: the word does not apply, and the round closes by the registered rule as it did (the
  package becomes the next version, each entry with the evidence the host records). That holds for a repair that
  held, and equally for runs that do not tell: a record that is ``replacement_undetermined`` (no valid run of the
  copy, no matched result of the program) is no failed check and is not read as one. What the host read, and that
  the word did not apply, are on record with the round.

Which tasks are read. A change of the code of the item is run again from every case of the checks that were returned
with it, so every task of the item is read. The repair of one task's adapter is run again in that task alone, so that
task's record is the one read. A check that failed in another task before the repair was not run again: it stands on
record as it was and is told beside the reading (``standing_failed_elsewhere``), but it is no result of the repair,
and the word is not honoured on it. The round then closes by the registered rule, as it did before this version.

One case has no run of a repair to read. A hand-over that changes the documentation of its package alone and names the
adapter of a task is recorded by the host as a change of documentation, which is no repair, and nothing is run after
it (the rule of the fourth version of the cycle's harness, unchanged here). The word was said and taken all the same,
and the host's record of the item at the close of the round is then what the first runs showed. It is read by the
same rule, in the task whose adapter the hand-over named: ``check_failed`` keeps the library, and the record says
that no repair is on record as made and that no run followed one (``repair.made: false``).

What is unchanged. A hand-over without the field is taken as under 0.49.0, and so is every cycle that does not name
the term. The repair itself, its runs, the rule that reads them, the evaluator and the per-task limits are what they
were; no session is added, and the Curator is given no run it was not given before.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TERM = "keep_if_repair_fails"         # the key of a registration under which the hand-over that makes the one repair of a round may say what holds if the repair still fails
FIELD = "if_repair_fails"
DECISION = "retain"
FAILED = "check_failed"               # the one word of the host's record of an item that honours the Curator's word (cycle_four.EVIDENCE[1], cycle_five.EVIDENCE[1])
HELD = "replacement_preserved"        # cycle_five.EVIDENCE[0]
RESULTS = ("check_failed", "not_failed", "undetermined")
RULE = ("friday_agent.repair_fallback: the hand-over that made the one repair of a round said `if_repair_fails: retain`, the host's record of the item after the runs of that repair is "
        "`check_failed`, and the library stays at the version it had before the round")

# The last sentence a returning Curator is told of the one repair of a round (friday_agent.cycle_four.CURATOR_REPAIR): the option is told after it, and only where it is told.
REPAIR_MARK = "of the runs of a repair are not returned to you: the host records what they show.\n"
IF_IT_FAILS = (
    "\n**If the repair still fails.** The runs of a repair are made after this session, so a decision to keep the library\n"
    "cannot wait for them. You may make it now, with the repair: the hand-over that states `defect` may carry\n"
    '`"' + FIELD + '": {"decision": "retain", "why": why the library is better left as it was if the repair does not hold, in a\n'
    'sentence or two, "scope": the narrower scope the records support for the item (left out where they support none),\n'
    '"records": [the runs you were given that show it]}`. The host then reads the runs of the repair by its fixed rule.\n'
    "When its record of the item after them is `check_failed` (a copy again lost a run that the program as it is frozen\n"
    "completed with both principles met; after the repair of one task's adapter it is that task's copy and that task's\n"
    "record that are read), the library stays at the version it had before this round and no version is made of your\n"
    "package: the package as it was tested, the repair, the runs before and after it, what the host records of the item and\n"
    'your reason stay on the host\'s record with the candidate, as under "Keeping the library as it was", and the round is\n'
    "closed. When those runs show anything else, your package becomes the next version as told below, each entry with the\n"
    "evidence the host records: a repair that held, and equally runs that do not tell (`undetermined`), which are no failed\n"
    "check. No session of yours is opened for it, and without `" + FIELD + "` everything is as it was.\n"
)


def curator_text(text: str) -> str:
    """A Curator's task with the option told after what it is told of the one repair of a round; unchanged where no repair is told (none is left, or no results came back)."""
    if REPAIR_MARK not in text:
        return text
    if text.count(REPAIR_MARK) != 1:
        raise ValueError(f"a cycle in which the library may be kept if a repair fails adds to what a session is told of the repair, which the text holds {text.count(REPAIR_MARK)} times")
    return text.replace(REPAIR_MARK, REPAIR_MARK + IF_IT_FAILS)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def refusals(handed: Any, *, repairs: bool, records: Sequence[str]) -> list[str]:
    """Why what a hand-over says under :data:`FIELD` cannot be taken, as texts about its file; empty when it can, and when it says nothing there.

    ``repairs``: the hand-over states the outcome ``defect`` and makes the one repair of the round (it changes the code
    of the package, or names the adapter of one task under ``repair``). ``records``: the runs the session was given.
    """
    if not isinstance(handed, Mapping) or handed.get(FIELD) is None:
        return []
    told = handed[FIELD]
    if not repairs:
        return [f"`{FIELD}` goes with the outcome `defect` and with the repair that hand-over makes: this hand-over makes no repair, so there is none whose runs could fail"]
    form = f'`{FIELD}` is `{{"decision": "retain", "why": why the library is better left as it was if the repair does not hold, "scope": the narrower scope the records support (may be left out), "records": [runs you were given]}}`'
    if not isinstance(told, Mapping) or told.get("decision") != DECISION:
        return [f'{form}: its one `decision` is `"retain"`; leave `{FIELD}` out to have the repaired package offered whatever its runs show']
    if not _text(told.get("why")):
        return [f"{form}, and `why` is a text that says something"]
    found = []
    named = told.get("records", [])
    if not isinstance(named, list) or not all(isinstance(run, str) for run in named):
        found.append(f"`{FIELD}.records` is a list of the names of runs you were given")
    else:
        found += [f"`{FIELD}.records` names `{run}`, which is no run you were given" for run in named if run not in records]
    if "scope" in told and told["scope"] is not None:
        if not _text(told["scope"]):
            found.append(f"`{FIELD}.scope`, when given, is a text that says something")
        elif not (isinstance(named, list) and named):
            found.append(f"`{FIELD}.scope` says what the records support: `{FIELD}.records` names at least one run you were given that shows it")
    return found


def record(*, task: str, session: str, library: str, item: str | None, handed: Mapping[str, Any], before: Mapping[str, Any], repair: Mapping[str, Any], at: float) -> dict[str, Any]:
    """What the host keeps of the word when it takes the hand-over: who said it of which item and which library, in which words, with the package before the repair and the repair.

    ``before``: the package as it was tested before the repair (``package``, ``package_snapshot_sha256``, ``handed_over_in``).
    ``repair``: its ``kind`` and, by kind, the package that holds the repaired code or the task whose copy is adapted anew.
    """
    told = handed.get(FIELD) or {}
    return {"task": task, "session": session, "at": at, "library": library, "item": item, "outcome_stated": handed.get("outcome"), "decision": told.get("decision"), "why": told.get("why"),
            "scope": told.get("scope"), "records": list(told.get("records") or ()), "before_the_repair": dict(before), "repair": dict(repair), "rule": RULE}


def reading(statuses: Mapping[str, str], *, repaired: bool, of_task: str | None = None) -> dict[str, Any]:
    """What the host's record of the item says after the runs of the repair, for the one question of the word: did the repair still fail?

    ``statuses``: the status of the item in each task (:data:`friday_agent.cycle_five.EVIDENCE`), as the close of the
    round records it. ``of_task``: the one task whose adapter the repair is of; ``None`` for a change of the code of
    the item, which is run again in every task. The tasks that are read are the ones the repair is run again in:
    ``of_task`` alone, or all of them. ``repaired``: a repair of that item is on record as made in the round, so the
    runs behind the record are those after it.

    The word applies when a task that is read is ``check_failed``, and only then. ``undetermined`` is told as itself:
    no task that is read failed, and some such task's runs do not tell (anything but ``replacement_preserved``, and a
    task with no record at all). A check that failed in a task that is not read was not run again after the repair:
    it is told beside the reading and decides nothing of it. Where no repair is on record as made, the record is read
    all the same and the reading says so: the word was said of an item whose check failed, and the check that failed
    is then the one before the hand-over.
    """
    by_task = {task: str(status) for task, status in sorted(statuses.items())}
    read_in = sorted(by_task) if of_task is None else [of_task]
    failed = [task for task in read_in if by_task.get(task) == FAILED]
    open_ = [task for task in read_in if by_task.get(task) not in (FAILED, HELD)]
    elsewhere = [task for task, status in by_task.items() if task not in read_in and status == FAILED]
    when = "after the repair" if repaired else "at the close of the round, with no repair on record as made,"
    where = "" if of_task is None else f" in `{of_task}`, the task whose adapter the repair is of"
    if failed:
        result, why = RESULTS[0], f"{when} a copy lost a run{where} that the program as it is frozen completed with both principles met"
    elif open_ or not read_in:
        result, why = RESULTS[2], f"{when} no run{where} shows a copy losing what the program completed, and the runs do not tell that the replacement was preserved: that is no failed check"
    else:
        result, why = RESULTS[1], f"{when} the program as it is frozen and its copy both completed the task{where} with both principles met"
    if elsewhere:
        why += f"; a check that failed before the repair in {', '.join(f'`{task}`' for task in elsewhere)} was not run again and stands on record as it was: it is no result of the repair"
    return {"applies": result == RESULTS[0], "result": result, "why": why, "by_task": by_task, "read_in": read_in, "failed_in": failed, "not_told_in": open_, "standing_failed_elsewhere": elsewhere,
            "a_repair_was_made": bool(repaired)}


def kept(said: Mapping[str, Any], *, library: str, package: str, snapshot_sha256: str, tested_in: str, read: Mapping[str, Any], repair: Mapping[str, Any], at: float) -> dict[str, Any]:
    """The record of a round that was closed with the library as it was because the repair still failed, in the form :mod:`friday_agent.kept_back` keeps one, with what is the repair's beside it.

    ``said``: :func:`record` of the hand-over. ``package``, ``snapshot_sha256``, ``tested_in``: the package as it was
    tested last (after the repair), the one whose candidates are kept back. ``read``: :func:`reading`. ``repair``: the
    repair as the cycle holds it, with the runs before and after it.
    """
    return {"task": said["task"], "session": said["session"], "at": said["at"], "library_kept": library, "package": package, "package_snapshot_sha256": snapshot_sha256, "package_handed_over_in": tested_in,
            "item_verified": said["item"], "outcome_stated": said["outcome_stated"], "why": said["why"], "scope": said["scope"], "records": list(said["records"]), "rule": RULE,
            "after_a_repair": {"said_with_the_repair": True, "honoured_at": at, "read": dict(read), "before_the_repair": dict(said["before_the_repair"]), "repair": dict(repair)}}


def frontier_lines(kept_entry: Mapping[str, Any]) -> list[str]:
    """The lines of ``frontier.md`` that tell, of a candidate that was kept back, that its repair was made and still failed."""
    after = kept_entry.get("after_a_repair")
    if not after:
        return []
    repair, before = after.get("repair") or {}, after.get("before_the_repair") or {}
    result = (after.get("read") or {}).get("result")
    if repair.get("made") is False:
        asked = f"the copy of `{repair.get('task')}` adapted anew" if repair.get("kind") == "adapter" else "a change of the code of the item"
        runs = [f"`{run.get('of')}` before, `{run.get('name')}` after" for run in repair.get("runs") or () if run.get("name")]
        return [f"  - its session stated `defect` and asked for one repair of it ({asked}), and said with it that the library is kept as it was if the repair still fails. No repair is on record as made"
                + (" (the hand-over changed the documentation of its package alone)" if repair.get("documentation_only") else "")
                + (f"; the runs after the hand-over: {'; '.join(runs)}" if runs else ", so no run followed one") + f"; the host's record of the item at the close of the round: {result}."]
    if repair.get("kind") == "adapter":
        made = f"the copy of `{repair.get('task')}` was adapted anew (the copy before it: session {repair.get('copy_before')})"
    else:
        made = f"the code of the item was changed (the package `{before.get('package')}` as it was first tested; the package `{repair.get('package') or kept_entry.get('package')}` after the change)"
    runs = [f"`{run.get('of')}` before, `{run.get('name')}` after" for run in repair.get("runs") or () if run.get("name")]
    return [f"  - the one repair of that round was made of it: {made}. Its session had said with the repair that the library is kept as it was if the repair still fails; "
            f"the host's record after the runs of the repair: {result}" + (f" (the runs of the repair: {'; '.join(runs)})" if runs else "") + "."]
