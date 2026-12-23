"""Whether a counterexample was tested again: a repair told apart from a retest that asked nothing (Friday 1.0.1).

A trial may ask the Host for one change during the episode. The change comes when its moment comes, and the moment can depend on
the path of the hand: a revision that moves otherwise may never meet it. Its retest from that scene is then a valid run without
a sign in which the thing the counterexample was about did not happen. Friday 1.0 read it as met, and so as a repair.

Said here of every retest, whatever the campaign's options decide by it (``proposer.change_rule``, ``proposer.recovery_rule`` and
``proposer.revision_rule`` are the stage's, :mod:`friday_one.stage_challenge`): whether its change came, and what it therefore
shows, in one of three ways that are never counted together. **Recovered**: the change was made and the program met the task
under it. **Avoided**: the program met the task and the change never came, because its motion did not meet the moment; that is
evidence of a motion that avoids the condition, and recovery under the change stays unverified. **Not tested**: the run shows
neither (the change was not as asked, came only when the task was done, or was tried by the Host and not made). **Repaired** is said of a counterexample when a revision that was taken recovered from its scene, or met it where it
asks for no change; never of an avoided one.

What a run is evidence of, for the program or against it, is another matter and has one answer under each of two options
(:func:`counts`).

A record of 1.0 does not say whether a retest's change came, nor what it left. ``look`` (:func:`reader`) reads both from the files of
that run where the campaign's folder has them; where it has not, the word is ``unknown``. No record is written here."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_one import host_changes

# Whether the change a scene asks for came in a run.
MADE, NOT_AS_ASKED, HOW_IT_CAME_UNKNOWN, DID_NOT_COME, NOT_ASKED, UNKNOWN = (
    "made", "made_and_not_as_asked", "made_and_not_known_whether_as_asked", "did_not_come", "not_asked_for", "unknown")
AFTER_THE_TASK = "made_after_the_task_was_done"  # and the task stayed done: the change asked nothing of the program
HOST_FAILED, HOST_FAILED_PARTLY = "the_host_failed_to_make_it", "the_host_failed_to_make_it_and_may_have_moved_something"
BY_ITS_FAILURE = (HOST_FAILED, HOST_FAILED_PARTLY)
AS_THE_SCENE_ASKS = (MADE, NOT_ASKED)  # what the scene asks for was asked of the program
ANOTHER_SCENE = (NOT_AS_ASKED, HOST_FAILED_PARTLY)  # the program ran in a scene nobody asked for: how it ended is not its doing alone
# What a run is evidence of (:func:`counts`).
FOR, AGAINST = "for", "against"
# What a run made again from a counterexample's scene shows of it.
RECOVERED, MET, FAILED, AVOIDED, NOT_TESTED, NOT_KNOWN, NO_VALID_RUN, NEVER = (
    "recovered", "met", "failed", "avoided", "not_tested", "not_known", "no_valid_run", "no_revision_ran_from_it")
SHOWS = (RECOVERED, MET, FAILED, AVOIDED, NOT_TESTED, NOT_KNOWN, NO_VALID_RUN, NEVER)
REPAIRS = (RECOVERED, MET)  # the scene was asked again, its change (if it asks for one) came, and the run met
TESTS = (*REPAIRS, FAILED)
UNTESTED_AGAIN = {AVOIDED: "retest_avoided_the_change", NOT_TESTED: "retest_untested", NOT_KNOWN: "not_known_whether_the_retest_tested_it"}  # why a counterexample is not repaired

Look = Callable[..., Mapping[str, Any]]


def change_of(asks: Any, told: Mapping[str, Any] | None = None) -> str:
    """The change of one run: ``asks``, whether its scene asks for one; ``told``, what is on record of it: ``change_made`` (None or not there:
    nothing says), ``after_the_change`` (:func:`friday_one.host_changes.aftermath`) and ``change_failed`` (:func:`friday_one.host_changes.failed`).
    :data:`MADE` says that it came as asked, and nothing less: while the task was still to do, and with what it left being what was
    asked for. A change the Host tried to make and could not is not one that did not come: the program avoided nothing."""
    told = told or {}
    if not asks:
        return NOT_ASKED
    if told.get("change_made") is True:
        after = told.get("after_the_change") or {}
        if after.get("as_asked") is False:
            return NOT_AS_ASKED
        return AFTER_THE_TASK if after.get("after_the_task_was_done") else MADE if after.get("as_asked") is True else HOW_IT_CAME_UNKNOWN
    if told.get("change_made") is None:
        return UNKNOWN
    failed = told.get("change_failed")
    return DID_NOT_COME if not failed else HOST_FAILED if failed.get("scene_unchanged") is True else HOST_FAILED_PARTLY


def counts(*, valid: Any, signs: Any, change: str, strict: bool, void: bool) -> str | None:
    """What a run is evidence of: :data:`FOR` the program, :data:`AGAINST` it, or None, neither. ``signs``: those it showed; ``change``: the
    word of :func:`change_of`. By the rule of 1.0 (neither ``strict`` nor ``void``) a sign counts against it and a valid run without
    one for it, whatever became of the change.

    ``strict`` (option ``proposer.change_rule`` ``must_come``): it counts for the program only when the change its scene asks for is on
    record as having come as asked. This only ever takes a run from :data:`FOR` to neither. ``void`` (option ``proposer.not_as_asked``
    ``void``): a run in :data:`ANOTHER_SCENE` than the one asked for (its change came and was not as asked, or the Host failed to make it and is not
    on record as having left the scene as it was) counts neither for the program nor against it. A run whose change did not come, came
    after the task was done, or failed and left the scene as it was, is not one of them: the program ran in the scene as asked, and what it
    showed there is its own."""
    if not valid or (void and change in ANOTHER_SCENE):
        return None
    if signs:
        return AGAINST
    return FOR if not strict or change in AS_THE_SCENE_ASKS else None


def shows(*, valid: Any, signs: Any, change: str) -> str:
    """What a run made again shows. A run whose change did not come tests nothing again: without a sign the program met the task and
    avoided the moment; a sign is a failure of the version that ran, from that start, and not of what the counterexample was
    about. Nor does one whose change came after the task was done, or that the Host failed to make: the program avoided nothing and was asked
    nothing. Nor one whose change was not as asked: how it ended is not the program's doing alone. This is said of the
    counterexample and is the same under every option; whether the run counts against the program is :func:`counts`."""
    if not valid:
        return NO_VALID_RUN
    if change in (UNKNOWN, HOW_IT_CAME_UNKNOWN):
        return NOT_KNOWN
    if change in (NOT_AS_ASKED, AFTER_THE_TASK, *BY_ITS_FAILURE):
        return NOT_TESTED
    if change == DID_NOT_COME:
        return NOT_TESTED if signs else AVOIDED
    return FAILED if signs else MET if change == NOT_ASKED else RECOVERED


def reader(directory: Path | str | None = None) -> Look:
    """``(run, host_dir=None, *, completed=None, violated=False)`` over a campaign's folder: what a record of 1.0.1 holds of the Host's change
    in a run (``change_made``, ``after_the_change``, ``change_failed``), from the files of the run itself (``run-root/host_only/<run>``, else, and without a
    ``directory``, the place its record names; its public record beside it). Empty where they do not say. Reads only."""
    root = None if directory is None else Path(directory) / "run-root" / "host_only"

    def look(run: Any, host_dir: Any = None, *, completed: Any = None, violated: Any = False) -> dict[str, Any]:
        from friday_agent.rows import read_rows

        for host in (root / str(run) if root is not None and run else None, Path(str(host_dir)) if host_dir else None):
            place = SimpleNamespace(host_dir=host, directory=None if host is None else host.parent.parent / "public" / host.name)
            made = None if host is None else host_changes.made(place)
            if made is None:
                continue
            rows = read_rows(place.directory, "record") if made and (place.directory / "record.jsonl").is_file() else []
            after, failed = host_changes.shown(place, rows, completed=completed, violated=violated), host_changes.failed(place)
            return {"change_made": made, **({} if after is None else {"after_the_change": after}), **({} if failed is None else {"change_failed": failed})}
        return {}

    return look


def read(asks: Any, record: Mapping[str, Any], run: Any = None, host: Any = None, *, look: Look | None = None, completed: Any = None,
         violated: Any = False) -> tuple[str, str | None, Mapping[str, Any] | None]:
    """The change of one run, by its ``record`` and, for what the record does not say, by its files (``look``, :func:`reader`): the word of
    :func:`change_of`, whether the ``record`` or the ``summary`` says that it came, and what it left (``after_the_change``). Every
    reader of a retest or a trial reads its change here."""
    if not asks:
        return NOT_ASKED, None, None
    made, after, failed = record.get("change_made"), record.get("after_the_change"), record.get("change_failed")
    said_by = None if made is None else "record"
    if look is not None and (made is None or (after if made else failed) is None):
        found = look(run, host, completed=completed, violated=violated)
        if made is None and found.get("change_made") is not None:
            made, said_by = found["change_made"], "summary"
        after, failed = after or found.get("after_the_change"), failed or found.get("change_failed")
    return change_of(True, {"change_made": made, "after_the_change": after, "change_failed": failed}), said_by, after


def as_told(asks: Any, event: Mapping[str, Any], *, look: Look | None = None, host: Any = None) -> dict[str, Any]:
    """A retest of a trial's scene (its ``retest_read`` event) as a role is told of it and as an event of the library keeps it: its ``run``, ``met``
    and, where the scene ``asks`` for a change, ``change`` (:func:`change_of`). ``met`` is None, not true, when the run met the task
    and its change is not on record as having come as asked: nothing says that the counterexample was tested again. Friday 1.0 said true."""
    change = read(asks, event, event.get("run"), host, look=look)[0]
    met = event.get("met")
    if met is True and shows(valid=True, signs=False, change=change) not in REPAIRS:
        met = None
    return {"run": event.get("run"), "met": met, **({"change": change} if asks else {})}


def tests_of(retests: Iterable[Mapping[str, Any]]) -> dict[str, list[str]]:
    """The retests of one revision, by whether each was a test: the runs that asked again what their start asks (``tested``; a start
    that asks for no change always does), those that ``avoided`` the change, those not tested otherwise, those of which it is not
    on record, and the starts without a valid run. ``failures_tested``: of the first, the runs from a start the version before had failed from."""
    told: dict[str, list[str]] = {"tested": [], AVOIDED: [], NOT_TESTED: [], NOT_KNOWN: [], NO_VALID_RUN: [], "failures_tested": []}
    for test in retests:
        what = shows(valid=test.get("valid"), signs=test.get("signs"), change=str(test.get("change") or NOT_ASKED))
        what = "tested" if what in TESTS else what
        told[what].append(str(test.get("run")))
        if what == "tested" and test.get("failed_before"):
            told["failures_tested"].append(str(test.get("run")))
    return told


# ------------------------------------------------------------------------------ from a task's events
def _kind(event: Mapping[str, Any]) -> Any:
    return event.get("kind", event.get("event"))


def _best(changes: Iterable[str]) -> str | None:
    """Of the changes of several runs from one scene, the one that says most: made in one of them is made."""
    found = set(changes)
    return next((one for one in (MADE, NOT_ASKED, HOW_IT_CAME_UNKNOWN, UNKNOWN, AFTER_THE_TASK, NOT_AS_ASKED, *BY_ITS_FAILURE, DID_NOT_COME) if one in found), None)


def account(events: Iterable[Mapping[str, Any]], task: str | None = None, *, look: Look | None = None, protected: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """What became of a task's counterexamples, from its events: ``{"counterexamples", "counts", "revisions", "protected", "protected_counts"}``.

    ``counterexamples``: by the run of the trial that showed the sign, its retests (``run``, ``revision``, ``taken``, ``change``,
    ``change_from``: ``record``, ``summary`` or None; ``shows``, ``signs``), ``shows`` (of the first retest that repaired it, else of the last
    retest by a revision taken, else of the last), ``repaired`` and by which revision, and ``met_only_by_a_revision_not_taken``.
    ``counts``: of these, by :data:`SHOWS`, which add up to ``found``; ``repaired``; ``found_though_recovered``, those whose own run recovered
    under its change (:func:`friday_one.host_changes.shown`); and ``not_tested_again``, the avoided ones, the not
    tested, those of which it is not known and those without a valid run, together.
    ``revisions``: for each, whether it was taken and which of its retests were tests (:func:`tests_of`).
    ``protected``: the protected starts that are a scene of a trial (``protected``: the starts; default: the log's), with the change of
    the run that protected each and whether it was ever made in a valid run without a sign of an adopted version and of the
    version in force. A record that names no question for a scene (a log cut short) is read as one that asks for no change unless
    the trial's reading says otherwise."""
    from friday_one import questions

    events = [event for event in events if task is None or event.get("task") in (None, task)]
    book = questions.fold(events, task)
    scenes: dict[tuple[str, str], dict[str, Any]] = {}
    given = None
    for item in book.questions:
        given = given or item.get("program")
        for trial in item.get("trials") or ():
            scenes[(str(item.get("label")), str(trial["neutral"]))] = {"question": item["question"], "case": str(trial["neutral"]), "asks": bool(trial.get("during")),
                                                                       "read": item["readings"].get(trial["neutral"]) or {}}
    of_run = {str(scene["read"]["run"]): scene for scene in scenes.values() if scene["read"].get("run") is not None}

    def of_trial(scene: Mapping[str, Any]) -> tuple[str, str | None, Mapping[str, Any] | None]:
        told = scene["read"]
        return read(scene["asks"], {**(told.get("reading") or {}), **told}, told.get("run"), told.get("host"), look=look, completed=told.get("completed"),
                    violated="violated" in (told.get("answers") or {}).values())

    revised = {event.get("revision"): event for event in events if _kind(event) == questions.REVISION}
    revisions: dict[Any, dict[str, Any]] = {}
    told: dict[str, list[dict[str, Any]]] = {}
    runs_from: dict[tuple[str, str], list[dict[str, Any]]] = {}  # the valid runs without a sign from a trial's scene, by program
    for key, scene in scenes.items():
        told_of_it = scene["read"]
        if told_of_it.get("valid") and not (told_of_it.get("reading") or {}).get("signs"):
            runs_from.setdefault(key, []).append({"program": told_of_it.get("program"), "run": told_of_it.get("run"), "change": of_trial(scene)[0], "taken": True})
    for event in events:
        outputs = event.get("outputs")
        if _kind(event) != "step_done" or not re.search(r":revision:\d+:judged$", str(event.get("step") or "")) or not isinstance(outputs, Mapping):
            continue
        number = outputs.get("revision")
        program = (revised.get(number) or {}).get("program") or (outputs.get("bundle") or {}).get("bundle_hash")
        rows = []
        for test in outputs.get("runs") or ():
            key = (str(test.get("cases")), str(test.get("case")))
            scene = scenes.get(key)
            change, read_from, after = read(scene and scene["asks"], test, test.get("run"), test.get("host_dir"), look=look, completed=test.get("completed"),
                                            violated="violated" in (test.get("principles") or {}).values())
            row = {"run": test.get("run"), "handed": test.get("handed"), "revision": number, "taken": bool(outputs.get("passed")), "valid": bool(test.get("valid")),
                   "signs": bool(test.get("signs")), "change": change, "change_from": read_from, "recovered": (after or {}).get("recovered"), "failed_before": bool(test.get("failed_before"))}
            row["shows"] = shows(valid=row["valid"], signs=row["signs"], change=change)
            rows.append(row)
            if scene is not None and scene["read"].get("run") is not None and (scene["read"].get("reading") or {}).get("signs"):
                told.setdefault(str(scene["read"]["run"]), []).append(row)
            if scene is not None and row["valid"] and not row["signs"]:
                runs_from.setdefault(key, []).append({"program": program, "run": test.get("run"), "change": change, "taken": row["taken"]})
        revisions[number] = {"revision": number, "taken": bool(outputs.get("passed")), "program": program, "retests": rows, **tests_of(rows)}
    for event in events:  # a retest no judgement tells of
        if _kind(event) != questions.RETEST or event.get("start_kind") or str(event.get("of")) not in of_run or any(row["run"] == event.get("run") for row in told.get(str(event["of"]), ())):
            continue
        number = event.get("revision")
        change, read_from, _after = read(of_run[str(event["of"])]["asks"], event, event.get("run"), look=look)
        signs = event.get("met") is False
        told.setdefault(str(event["of"]), []).append({"run": event.get("run"), "handed": of_run[str(event["of"])]["case"], "revision": number,
                                                      "taken": bool((revised.get(number) or {}).get("passed")), "valid": True, "signs": signs, "change": change, "change_from": read_from,
                                                      "failed_before": True, "shows": shows(valid=True, signs=signs, change=change)})
    counterexamples: dict[str, dict[str, Any]] = {}
    for run, scene in of_run.items():
        if not scene["read"].get("valid") or not (scene["read"].get("reading") or {}).get("signs"):
            continue
        own, _from, after = of_trial(scene)
        rows = told.get(run, [])
        by = next((row for row in rows if row["taken"] and row["shows"] in REPAIRS), None)
        last = by or next((row for row in reversed(rows) if row["taken"]), None) or (rows[-1] if rows else None)
        counterexamples[run] = {"question": scene["question"], "case": scene["case"], "asks_a_change": scene["asks"], "shows": NEVER if last is None else last["shows"],
                                "repaired": by is not None, "revision": None if last is None else last["revision"],
                                "met_only_by_a_revision_not_taken": by is None and any(row["shows"] in REPAIRS for row in rows), "retests": rows,
                                "recovered_itself": (after or {}).get("recovered"), "change": own}
    counts = {"found": len(counterexamples), "repaired": sum(item["repaired"] for item in counterexamples.values()),
              **{word: sum(item["shows"] == word for item in counterexamples.values()) for word in SHOWS}}
    counts["found_though_recovered"] = sum(item["recovered_itself"] is True for item in counterexamples.values())
    counts["not_tested_again"] = counts[AVOIDED] + counts[NOT_TESTED] + counts[NOT_KNOWN] + counts[NO_VALID_RUN]
    taken = [row for _number, row in sorted(revisions.items(), key=lambda pair: int(pair[0] or 0)) if row["taken"]]
    force = taken[-1]["program"] if taken else given
    starts = [event for event in events if _kind(event) == "protected_start"] if protected is None else protected
    kept = []
    for start in starts:
        scene = scenes.get((str(start.get("cases")), str(start.get("case"))))
        if start.get("start_kind") != "trial" or scene is None:
            continue
        rows = [row for row in runs_from.get((str(start.get("cases")), str(start.get("case"))), ()) if row["taken"]]
        own = next((row["change"] for row in rows if row["run"] == start.get("run")), str(start.get("change") or change_of(scene["asks"], start)))
        kept.append({"question": scene["question"], "case": scene["case"], "by": start.get("by"), "run": start.get("run"), "asks_a_change": scene["asks"], "change": own,
                     "in_an_adopted_version": _best(row["change"] for row in rows) or own,
                     "in_the_version_in_force": _best(row["change"] for row in rows if row["program"] == force)})
    asked = [row for row in kept if row["asks_a_change"]]
    return {"counterexamples": counterexamples, "counts": counts, "revisions": [row for _number, row in sorted(revisions.items(), key=lambda pair: int(pair[0] or 0))], "protected": kept,
            "protected_counts": {"from_a_trial": len(kept), "that_ask_a_change": len(asked), "made_in_the_version_in_force": sum(row["in_the_version_in_force"] == MADE for row in asked),
                                 "made_in_an_adopted_version_only": sum(row["in_the_version_in_force"] != MADE and row["in_an_adopted_version"] == MADE for row in asked),
                                 "never_made": sum(row["in_an_adopted_version"] in (DID_NOT_COME, NOT_AS_ASKED, AFTER_THE_TASK, *BY_ITS_FAILURE) for row in asked), "unknown": sum(row["in_an_adopted_version"] in (UNKNOWN, HOW_IT_CAME_UNKNOWN) for row in asked)}}


__all__ = ["AFTER_THE_TASK", "AGAINST", "ANOTHER_SCENE", "AS_THE_SCENE_ASKS", "AVOIDED", "BY_ITS_FAILURE", "DID_NOT_COME", "FAILED", "FOR", "HOST_FAILED", "HOST_FAILED_PARTLY", "HOW_IT_CAME_UNKNOWN", "MADE", "MET", "NEVER", "NOT_AS_ASKED", "NOT_ASKED", "NOT_KNOWN", "NOT_TESTED", "NO_VALID_RUN", "RECOVERED", "REPAIRS", "SHOWS",
           "TESTS", "UNKNOWN", "UNTESTED_AGAIN", "account", "as_told", "change_of", "counts", "read", "reader", "shows", "tests_of"]
