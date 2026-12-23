"""What one practice run newly showed, read from its public report alone (Friday 1.0.1, track A).

A practice run is worth its minutes when it shows something the runs before it did not. The Host can say when it did not,
without judging why: the *signature* of a run is how it ended, and for each step the planner executed the skill, the
judgement, what the step said of itself with its numbers left out, and the predicted facts that were contradicted or not
observed. Two runs from one start with one signature ended alike in everything the planner tells.

``progress`` of a run is the number of different skills that did what they predicted, plus one when the planner observed
the goal: a quantity of the program's own checks, not of an evaluation.

``counts`` of a run are three facts of what its program gave the planner to choose from and asked twice, from the rows of its
public record: steps that failed as an earlier one did, requests to a solver that repeated an earlier one, searches in which a
skill of the chosen sequence had one candidate (option ``actor.repeats``).

Nothing here reads an evaluation, a verdict or a file of the host.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from friday_agent.isolation.planner import SOLVER_TOOLS

_NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
BAD = ("failed", "deviated")


def _plain(text: Any) -> str:
    """A text with its numbers left out: two accounts that differ in a measurement only are the same account."""
    return _NUMBER.sub("#", " ".join(str(text or "").split()))


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")).hexdigest()


def signature(report: Mapping[str, Any]) -> dict[str, Any]:
    """The signature of a run from its report (:func:`friday_one.report.practice_report`): ``sha256``, ``met`` (the planner
    observed the goal), ``progress``, ``failing`` (the first step that failed or deviated: its place and skill, or None)
    and ``repeated_steps`` (steps that failed as an earlier step of the run with the same binding did)."""
    ended = report.get("ended") or {}
    plan = (report.get("plan") or {}) if isinstance(report.get("plan"), Mapping) else {}
    rows = plan.get("rows") or ()
    steps = [row for row in rows if row.get("kind") == "step"]
    end = next((row for row in reversed(rows) if row.get("kind") == "end"), {})
    told, seen, repeated, failing = [], set(), 0, None
    for index, row in enumerate(steps):
        execution = row.get("execution") or {}
        account = _plain(execution.get("evidence"))
        effects = {verdict: sorted(str(effect.get("fact")) for effect in row.get("effects") or () if effect.get("verdict") == verdict) for verdict in ("contradicted", "not_observed")}
        told.append([row.get("skill"), row.get("judgement"), execution.get("status"), execution.get("reason"), account, effects])
        if row.get("judgement") in BAD:
            failing = {"step": index, "skill": row.get("skill")} if failing is None else failing
            repeated += (row.get("skill"), row.get("key"), account) in seen
            seen.add((row.get("skill"), row.get("key"), account))
    error = ended.get("error") or {}
    met = end.get("goal_observed") is True
    return {"sha256": _digest([ended.get("how"), error.get("type"), _plain(error.get("message")), met, end.get("why"), told]), "met": met,
            "progress": len({row.get("skill") for row in steps if row.get("judgement") == "as_predicted"}) + int(met), "failing": failing, "repeated_steps": repeated}


# What a row of a check or a plan says of the request; the rest of it is the answer, but for what says neither. The things a request was
# given (``carried``, ``absent``, ``support``) are on record by their number and by the points of the frame they took away.
_ASKED = ("targets", "descent_targets", "withdrawal_targets", "carried", "absent", "support", "goal", "start", "hold_orientation",
          "absent_points_removed", "carried_points_removed", "support_points", "robot_points_removed", "scene_points")
_NEITHER = ("record", "event", "seq", "time_s", "step_index", "call_index", "trajectory_sha256")
_VERDICTS = ("motion_check", "motion_plan", "release_check")
_NO_ANSWER = ("provider_error", "provider_unavailable", "timeout", "internal")  # the codes with which a service gave none


def _solver_calls(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Each call a function of the program made to a solver: ``{asked, answer, unknown}``. ``call_origin`` stands before the rows of its call."""
    calls: list[dict[str, Any]] = []
    call: dict[str, Any] | None = None
    for row in rows:
        event = row.get("event")
        if event == "call_origin":
            call = {"asked": [row["tool"], row.get("step_index")], "answer": [], "unknown": False} if row.get("tool") in SOLVER_TOOLS else None
            calls += [] if call is None else [call]
        elif call is not None and event == "provider_call":
            result = row.get("result") if isinstance(row.get("result"), Mapping) else {}
            call["asked"].append([row.get("provider"), row.get("method"), row.get("request")])
            call["answer"].append([row.get("ok"), row.get("raised"), result.get("joint_positions"), result.get("trajectory"), result.get("error")])
            call["unknown"] = call["unknown"] or row.get("raised") is not None or (result.get("error") or {}).get("code") in _NO_ANSWER
        elif call is not None and event in _VERDICTS:  # what the call was told, which holds for all its requests to services
            call["asked"].append({name: row.get(name) for name in _ASKED})
            call["answer"] = {name: value for name, value in row.items() if name not in _ASKED and name not in _NEITHER}
            call["unknown"] = row.get("status") == "unknown"
            call = None
    return calls


def asked_again(rows: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Of the requests a program's functions made to a solver, from the rows of the public record: ``{requests, repeated, after_unknown}``.

    *The same frame*: no control step was sent between the two (one ``step_index``). *The same arguments*: the same tool, the same requests
    to the services (poses, joints, the points of a path and the scene, by value or digest), the same number of things carried, absent and
    supporting, and the same points taken away for them. The record does not hold the shapes of those things, nor joint positions given to
    ``check_release``; so a request that agrees in all of that and was answered otherwise is another request, and is not counted.
    ``after_unknown``: a request made again when the last answer to it was ``unknown``. It is counted there and not in ``repeated``."""
    calls = _solver_calls(rows)
    seen: dict[str, tuple[bool, set[str]]] = {}  # by request: whether its last answer was `unknown`, and the others it had
    told = {"requests": len(calls), "repeated": 0, "after_unknown": 0}
    for call in calls:
        asked, answer = _digest(call["asked"]), _digest(call["answer"])
        unknown_before, answers = seen.get(asked, (False, set()))
        told["after_unknown"] += unknown_before
        told["repeated"] += not unknown_before and answer in answers
        seen[asked] = (call["unknown"], answers if call["unknown"] else answers | {answer})
    return told


def one_candidate(planner_rows: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Of the searches that chose a sequence, from the rows of the planner's trace: ``{searches, one}``, ``one`` those in which the planner
    had exactly one candidate for a skill of that sequence, where the skill's turn came. A candidate a condition excluded is one it had;
    one the program turned down itself (``rejected``) is not. Not counted, for the record does not say: a list it cut, and a skill that
    already stands earlier in the sequence, whose binding there is left out of its list."""
    told = {"searches": 0, "one": 0}
    for row in planner_rows:
        steps = ((row.get("chosen") or {}).get("steps") or ()) if row.get("kind") == "search" else ()
        if not steps:
            continue
        told["searches"] += 1
        listed: list[tuple[Any, ...]] = []  # what each candidate considered was one of: its pass, the steps before it, its skill
        cut, of = set(), {}
        for index, searched in enumerate(row.get("passes") or ()):
            for item in searched.get("considered") or ():
                if "id" in item:
                    of[item["id"]] = (index, tuple(item.get("after") or ()), item.get("skill"))
                    listed.append(of[item["id"]])
            if searched.get("considered_omitted") and listed:
                cut.add(listed[-1])  # the rows stand in the order of the search: only the last list can have lost some
        held = [of.get(step.get("id")) for index, step in enumerate(steps) if step.get("skill") not in [earlier.get("skill") for earlier in steps[:index]]]
        told["one"] += any(group is not None and group not in cut and listed.count(group) == 1 for group in held)
    return told


def counts(report: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], planner_rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """The sentences the option ``actor.repeats`` tells of one run, each only where its count is not zero: from the run's report, the rows of
    its public record, and those of its planner."""
    steps, asked, searches = signature(report)["repeated_steps"], asked_again(rows), one_candidate(planner_rows)
    return [text for count, text in (
        (steps, f"Steps that failed or deviated as an earlier step of this run with the same binding did, with the same account, numbers aside: {steps}."),
        (asked["repeated"], f"Requests to a solver that repeated an earlier one of this run on the same frame, with the same arguments as far as the record holds them and the same answer: {asked['repeated']} of {asked['requests']}."),
        (searches["one"], f"Searches in which, as far as the record shows, a skill of the chosen sequence had exactly one candidate: {searches['one']} of {searches['searches']}."),
    ) if count]


def alike(found: Mapping[str, Any], start: Mapping[str, Any], earlier: Iterable[tuple[str, Mapping[str, Any]]]) -> list[str]:
    """The names of the ``earlier`` runs ``(name, held)`` from the same ``start`` with the same signature."""
    return [name for name, held in earlier if held.get("start") == start and (held.get("signature") or {}).get("sha256") == found["sha256"]]


def advanced(signatures: Sequence[Mapping[str, Any]]) -> bool:
    """Whether the last of the runs got further than every run before it: a skill more did what it predicted, or the goal
    was observed for the first time. The first run of a stage advances nothing: there is nothing to compare it with."""
    if len(signatures) < 2:
        return False
    return int(signatures[-1]["progress"]) > max(int(item["progress"]) for item in signatures[:-1])


GRANTED = "practice_granted"  # the event of a practice run granted beyond the registered ones: {stage, runs, steps, run}


def granted(events: Iterable[Mapping[str, Any]], stage: str) -> dict[str, int]:
    """The practice runs and control steps granted in ``stage``, from the task's log: the one count, for the tools and the machine."""
    found = [event for event in events if event.get("kind") == GRANTED and event.get("stage") == stage]
    return {"runs": sum(int(event.get("runs") or 0) for event in found), "steps": sum(int(event.get("steps") or 0) for event in found)}


def refusals_digest(refusals: Sequence[str]) -> str:
    """The digest of a check's refusals as a set: their order and their line numbers are not what they say."""
    return _digest(sorted({re.sub(r"line \d+", "line #", item) for item in refusals}))
