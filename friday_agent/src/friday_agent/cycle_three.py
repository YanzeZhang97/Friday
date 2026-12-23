"""The third version of the cycle's harness (framework 0.37.0, ``cycle_harness: 3``).

The user's instruction of 2026-12-01 (PROJECT.md D89), after the pilot of round 30 and its retrospective review: "Give
the Proposer and Curator clearer mandates." The earlier harness directed attention by what stood out in a summary: an
unused skill gave the Proposer a clearer reason to investigate than a successful episode whose handling had barely
been tested, and the Curator could complete its review of the library by narrowing an entry without opening the
program of a second task. This version changes what each role is asked and what it can look at. It changes nothing of
how a run is scored and nothing of what an episode does.

What it adds, and nothing else:

- **The Proposer** is asked, of the runs on record, which claim about generalization or quality is least well tested
  and worth investigating, and says so in its proposal (``claims``, ``chosen``, ``means``). What answers the question
  is its choice: a record it has, a question to the evaluator, a trial, a control, or stopping.
- **The Actor** says at its hand-over which observation changed a decision, which run and stretch of it shows it, and
  what remains uncertain (``decisions`` of its expectations).
- **The Curator** is asked to select two related tasks and to compare their own code and stretches of their runs
  (``comparison``), to say of an entry it adds or changes what kind of thing it is and what it returns to its caller,
  and to say of a behaviour it keeps local what difference in the records supports that.
- **Stretches of runs.** Every role is given the whole public record of each run it is handed, as files a session can
  read (:func:`friday_agent.trajectory.export_trajectory`), with a table of which skill ran over which control steps
  (:func:`timeline`). Which stretch to open is the role's choice.
- **What a session opened** is read from its own stream after it ends (:func:`tool_reads`) and put on record beside
  what it could open and what its hand-over cites (:func:`access_record`).
- **A run that challenges a shared skill** is laid out for the Curator by a fixed rule from the public records
  (:func:`challenges`): whether the skill ran, what the program's own check said, the first step that ended otherwise
  than predicted, and what ran after it. The file tells where to look, not what to conclude.

Every text of this module is told to a role. None of it names a task, a thing, a skill or a run of any cycle: what is
compared, extracted or kept local is decided by the role from its records.
"""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

VERSION = 3
TRAJECTORIES_DIR = "trajectories"
TIMELINE_FILE = "timeline.md"
CHALLENGES_FILE = "challenges.md"
SENDING_FILE = "sending.md"
FRAME_STRIDE = 40
MEANS = ("existing_record", "evaluator_query", "trial", "control", "stop")
ABOUT = ("generalization", "quality")
KINDS = ("check", "action", "operation")
RETURNS = ("success", "failure", "uncertain")
CAUSES = ("shared_implementation", "task_binding", "applicability_limit", "later_action", "undetermined", "none")
# The user's instruction of 2026-12-01 10:50 CST (PROJECT.md D90): a Curator may record that the records show a divergence
# whose cause they do not settle, or that they do not suffice to share. What a comparison found, and on what ground a
# behaviour is kept in its task.
FINDINGS = ("shared", "kept_local", "cause_undetermined", "insufficient_evidence")
GROUNDS = ("difference", "cause_undetermined", "insufficient_evidence")

# ------------------------------------------------------------------------------------------------------- what a role is given
EXPORT_WORDS = (
    "`INDEX.md` lists every tool call of the program with its result, its control steps and its images; `{timeline}` says which\n"
    "  skill the planner ran over which control steps and how each step ended; `episode/steps.csv` has one row for each control\n"
    "  step (the command that was sent and the joints, the gripper and the hand as they were measured); `trace/calls/` holds what\n"
    "  each tool call was given and what it returned; `media/keyframes/` holds camera frames before and after every motion and\n"
    "  every {stride} control steps inside a long one; `media/overlays/` what each segmentation call found. `README.md` in each\n"
    "  says how every file was made. All of it is made from the public record of the run and from nothing else."
).format(timeline=TIMELINE_FILE, stride=FRAME_STRIDE)

PROPOSER_GIVEN = (
    f"- `{TRAJECTORIES_DIR}/`: the whole public record of each run on record, one directory for each, as files you can read.\n"
    f"  {EXPORT_WORDS}\n"
    "  A digest of `records/` is a summary of the same record.\n"
)

SENDING_GIVEN = (
    f"- `{SENDING_FILE}`: how the host sent the motions of each run on record. The host has sent a program's joint paths in two\n"
    "  ways, and a run was made with one of them; the file says which, from the first row of each public record. Where two runs\n"
    "  of the same code from the same start differ, look there first: the code may be the same and the way its motions were\n"
    "  sent not.\n"
)

PROPOSER_SECTION = """## What the runs on record have and have not tested

A run that completed its task shows that one sequence of actions worked from one start. It does not show how far that
success reaches, and an episode can end well after something happened in it that the requirements do not allow. Before
you choose, ask which claim about how far the success of the frozen code reaches, or about the quality of its runs, is
least well tested and worth investigating. Consider:

- the phases of the task: each thing the robot has to reach, take, move, open or release, and which of them a run on
  record exercised under conditions that could have made it fail;
- the roles of the things in the scene: what is handled, what it is put on or into, what stands near the path of the arm
  or of the thing carried, and what the instruction does not name;
- the spatial relations between them, at the start and while the robot works;
- events that a completed episode could conceal: what happened to a thing on the way, whatever its place at the end.

Several different starts may exercise essentially the same situation: for a claim, runs from them count once, not once
each. The registered evaluator decides how a run is scored, by the user's requirements above. You may derive from those
requirements a concrete risk to investigate; you do not set a criterion of your own.

What answers your question is also yours to choose: a record you already have; a question to the evaluator about runs
on record; a new trial; a control for a trial; or stopping with reasons.

"""

PROPOSER_FIELDS = f"""
## The claims behind your proposal

`/work/out/proposal.json` also carries:

- `claims`: at least two claims you weighed, each `{{"claim": what is claimed of the frozen code, "about": one of
  {list(ABOUT)}, "phase": the part of the task it concerns, "exercised_by": [names of runs on record that put it to
  a test, may be empty], "situations": how many essentially different situations those runs are, and what makes them
  alike or different, "could_conceal": what a completed episode could conceal about it, or "nothing"}}`.
- `chosen`: the number of the claim in `claims` (1 for the first) that this proposal investigates: the one you find
  least well tested and worth investigating.
- `means`: one of {list(MEANS)}. `existing_record`: a record you were given already answers the question; say so in
  `answer` as `{{"run": name, "from_step": n, "to_step": m, "shows": what those control steps show}}`.
  `evaluator_query`: you ask the evaluator about runs on record (`quality_requests.json`, above) and propose no trial.
  `trial` and `control`: the kind of the trial the question needs most. With `existing_record`, `evaluator_query` and
  `stop` the `decision` is `"stop"`.
"""

ACTOR_GIVEN = (
    "- `{trajectories}/`: the whole public record of each run of `{evidence}/`, one directory for each, as files you can read.\n"
    "  {words}\n"
    "  A file of `{evidence}/` is a summary of the same record. Which stretch of which run to open is yours to choose.\n"
)

ACTOR_FIELDS = """- `decisions`: which observation changed a decision of yours. At least one entry when you change the code, each
  `{"observation": what you saw in the records, "run": the name of the run that shows it, "from_step": n, "to_step": m
  (the control steps that show it), "decision": what you changed, or kept as it is, because of it, "uncertain": what
  remains uncertain about it, or "nothing"}`. When what you saw is not a stretch of one run, name the file in the place
  of the run and its steps: `"file": a file you were given`.
"""

CURATOR_GIVEN = (
    f"- `tasks/<name>/{TRAJECTORIES_DIR}/`: the whole public record of each run of `tasks/<name>/records/`, one directory for\n"
    "  each, as files you can read.\n"
    f"  {EXPORT_WORDS}\n"
    f"  When checks came back, `verification/{TRAJECTORIES_DIR}/` holds the same for their runs.\n"
    f"- `{CHALLENGES_FILE}`: for each run on record in which a shared skill was executed and something went otherwise than\n"
    "  expected (the skill ended otherwise than its entry predicts, the task was not completed at the end of the run, or the\n"
    "  evaluator answered `violated` about the run): whether the skill ran, what the program's own check said of its effect,\n"
    "  which step of the run was the first to end otherwise than predicted and over which control steps, and what ran after\n"
    "  it. Made from the public records and the answers on record. It tells you where to look, not what to conclude.\n"
)

CURATOR_SECTION = f"""## Comparing two tasks

The library grows from what the tasks do alike, and a digest tells how a run ended, not how the code of a task got
there. When at least two of the tasks above have runs on record, select two that you judge related and compare them
where it counts: the code of each task's own part (`tasks/<name>/part/`) and what that code actually did in stretches
of its runs (`tasks/<name>/{TRAJECTORIES_DIR}/`). Which two tasks, which code and which stretches is yours to choose.
The records you may use are the development records of every stage: the runs made when a part was first written, the
trials the Proposer chose with the runs of the code revised after them, and the runs of checks you asked for.

What you extract is yours to decide, and so is its size: a reusable check, an executable action, or an operation of
several stages. A shared precondition, a shared prediction of an effect, or a shared function that checks one is a
worthwhile result in its own right; a complete shared skill is as welcome. Picking a thing up and placing it somewhere
illustrates how far one abstraction may reach; it is an illustration of scale and not a suggestion. Of what the two
tasks do, ask:

- which behaviour can carry across objects or across goals;
- which choices a shared implementation can make by itself from what it observes of the object and the scene;
- which requirements the caller, the part of a task, has to supply;
- where the two tasks behave differently: whether something that could be observed at the time would let one shared
  implementation choose appropriately in both.

How far the evidence supports reuse is yours to say. An entry you add or change says what effect it is expected to
produce and what state it returns to its caller when it succeeded, when it failed, and when it cannot tell which. If
you keep a behaviour in its task, say what difference in the records supports that: a difference you can point to in
the code or in a stretch of a run. That two tasks hold their code apart is where every shared entry starts, and is no
such difference.

The records may not settle it. When they show the two tasks, or two runs, going differently and do not show why, say
so: a divergence observed, its cause undetermined. When they do not suffice to decide whether a behaviour can be
shared, say so: insufficient evidence to share. Each is a result your hand-over may carry as it stands; neither asks
you for a cause or a difference the records do not show. Say what you saw and what record would settle it.

## When a run challenges a shared skill

`{CHALLENGES_FILE}` lists the runs on record that speak against a shared skill, or seem to. For each, establish from
the records whether the skill ran, whether the effect its entry claims occurred, and where the first observable
divergence appeared. A failure may come from the shared implementation, from what the part of a task binds it to, from
a limit of where the skill applies, or from a later action that has nothing to do with it. The records you are given
may contradict what the session that revised a part said of its own change (`history.md` tells what it expected and
what matched runs showed): where they do, the records decide.

"""

CURATOR_FIELDS = f"""
## The comparison behind your hand-over

`/work/out/curation.json` also carries:

- `comparison` (when at least two tasks have runs on record): `{{"tasks": [the two tasks you compared], "behaviour":
  what both do that you compared, "code": [{{"task": name, "file": a file below `tasks/<name>/`, "functions": [names]}},
  at least one for each of the two tasks], "intervals": [{{"task": name, "run": a run of that task you were given,
  "from_step": n, "to_step": m, "shows": what those control steps show}}, at least one for each of the two tasks],
  "carries_across": which behaviour can carry across objects or goals, or "none", "from_observation": which choices
  a shared implementation can make from observations of the object and the scene, "caller_supplies": which requirements
  the caller must supply, "differences": what differs between the two tasks in the code or in the records, "finding":
  one of {list(FINDINGS)}}}`. `shared`: something of the behaviour goes into the library with this hand-over.
  `kept_local`: it stays in the tasks, for the difference you named. `cause_undetermined`: the records show the two
  going differently and do not show why; add `"open"`, the explanations the records leave open. `insufficient_evidence`:
  the records do not suffice to decide; add `"lacking"`, what evidence is lacking and what record would supply it.
- in `entries`, each entry whose `change` is `added` or `changed`: `"kind"`, one of {list(KINDS)} (a check, an
  executable action, or an operation of several stages), and `"returns": {{"success": ..., "failure": ...,
  "uncertain": ...}}`, the state it returns to its caller in each case.
- in `considered`, each item with `keep_local`: `"ground"`, one of {list(GROUNDS)}. With `difference`:
  `"difference"`, what difference in the records supports keeping it local; its `records` then name at least one run.
  With `cause_undetermined`: `"divergence"`, what the records show going differently, with at least one run in
  `records`, and `"open"`, the explanations the records leave open. With `insufficient_evidence`: `"lacking"`, what
  evidence is lacking and what record would supply it.
- in `verdicts`, each verdict: `"cause"`, one of {list(CAUSES)}: where what the check found comes from (`none` when
  nothing went otherwise than you predicted; `undetermined` when the record departs from what the entry predicts and
  the records do not settle where that comes from), and with any other cause `"divergence": {{"run": name, "step": the
  control step at which the record first departs from what the entry predicts}}`. A verdict `revise` covers a repair
  of the entry and a split of it.
"""

CURATOR_RECHECK_OLD = (
    "The copies were adapted to the candidate as you handed it over. If you change `/work/out/package/` now, no run has\n"
    "executed what you hand over: the host records that version as awaiting validation, runs none of it and adapts no part\n"
    "to it in this cycle, and whether it is validated is decided after the cycle. Say in `summary` what a validation of it\n"
    "would have to show.\n"
)
CURATOR_RECHECK = (
    "The copies were adapted to the candidate as you handed it over, and that candidate was tested as you wrote it. If you\n"
    "change `/work/out/package/` now, what you hand over is frozen as a candidate of its own. The host runs it once from each\n"
    "case of the checks that came back, the ones that went otherwise than you predicted and the ones that passed, with the\n"
    "copies of the parts as they were adapted, and puts on record what each run shows beside the run of the candidate before\n"
    "your change. No part is adapted again in this cycle: when your change needs the part of a task to change with it, say so\n"
    "in `summary`, and the two are then judged together. The results of those runs are not returned to you in this cycle.\n"
)


def record() -> dict[str, Any]:
    """What this version adds, for the frozen record of a cycle's harness: its vocabularies and a digest of each text."""
    import hashlib

    texts = {
        "proposer_section": PROPOSER_SECTION, "proposer_given": PROPOSER_GIVEN, "proposer_fields": PROPOSER_FIELDS, "actor_given": actor_given("<evidence>"), "actor_fields": ACTOR_FIELDS,
        "curator_section": CURATOR_SECTION, "curator_given": CURATOR_GIVEN, "curator_fields": CURATOR_FIELDS, "curator_recheck": CURATOR_RECHECK,
        "sending_given": SENDING_GIVEN, "sending_of_nothing": sending_text({}), "review_first": REVIEW_FIRST, "review_also": REVIEW_ALSO + "".join(ALSO.values()),
        "challenges_of_nothing": challenges_text(()), "timeline_of_nothing": timeline_text(()),
    }
    return {
        "version": VERSION, "frame_stride": FRAME_STRIDE, "means": list(MEANS), "about": list(ABOUT), "kinds": list(KINDS), "returns": list(RETURNS), "causes": list(CAUSES),
        "findings": list(FINDINGS), "grounds": list(GROUNDS),
        "reading_tools_recorded": list(READING_TOOLS), "texts_sha256": {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in texts.items()},
    }


def _before(text: str, heading: str, block: str) -> str:
    if text.count(heading) != 1:
        raise ValueError(f"the text has the heading {heading!r} {text.count(heading)} times: a section is put before exactly one")
    return text.replace(heading, block + heading, 1)


def _after_line(text: str, start: str, block: str) -> str:
    """``block`` after the list item that begins with ``start`` (to the next item or the next blank line)."""
    at = text.index(start)
    end = len(text)
    for mark in ("\n- ", "\n\n"):
        found = text.find(mark, at + len(start))
        if found != -1:
            end = min(end, found + 1)
    return text[:end] + block + text[end:]


REVIEW_OLD = (
    "The runs on record of the code that runs now completed the task, every skill in them ended as its declaration predicted, "
    "and the session that wrote the code left no question. Nothing on record calls for a trial: you are given the opportunity "
    "to review that success."
)
REVIEW_FIRST = (
    "The runs on record of the code that runs now completed the task, and every skill in them ended as its declaration\n"
    "predicted. You are called to review that success: what it has tested and what it has not (the next section)."
)
REVIEW_ALSO = (
    "\n\nThe records also hold the following. Each is a fact like any other in your records, to weigh with the rest; none of\n"
    "them is the reason you are called:\n\n"
)
ALSO = {
    "untested_assumption": "a skill the task registers has been selected in no run on record of the code that runs now, or the notes of that code\n  (`current/notes.md`) name an assumption no run has checked, or the session that last revised the code expected a change\n  under a condition no matched run met (`current/expectations.md`, when it is given);",
    "open_question": "a question was left for a trial to answer (`questions.md`);",
    "competing_explanations": "the runs on record leave more than one explanation of what was seen;",
}


def proposer_text(text: str, *, also: Sequence[str] = ()) -> str:
    """The Proposer's task of the second version of the harness with what the third adds.

    ``also``: the other triggers that hold when the session is called to review a success. They are told as facts of
    the records, after the reason it is called, and the sentence of the second version that nothing else holds is
    replaced by one that claims no such thing.
    """
    if REVIEW_OLD in text:
        facts = [ALSO[name] for name in also if name in ALSO]
        listed = ";\n".join(f"- {fact.rstrip(';')}" for fact in facts) + "."
        text = text.replace(REVIEW_OLD, REVIEW_FIRST + (REVIEW_ALSO + listed if facts else ""), 1)
    text = _before(text, "## What you are given", PROPOSER_SECTION)
    text = _after_line(text, "- `starts/`:", PROPOSER_GIVEN + SENDING_GIVEN)
    return _before(text, "## How your proposal is used", PROPOSER_FIELDS.lstrip("\n") + "\n")


def curator_text(text: str, *, comparing: bool = True) -> str:
    """The Curator's task of the second version of the harness with what the third adds."""
    text = _before(text, "## What you may decide", CURATOR_SECTION)
    text = _after_line(text, "- `pairs.md`:", CURATOR_GIVEN + SENDING_GIVEN)
    if CURATOR_RECHECK_OLD in text:
        text = text.replace(CURATOR_RECHECK_OLD, CURATOR_RECHECK, 1)
    fields = CURATOR_FIELDS if comparing else CURATOR_FIELDS.replace("- `comparison` (when at least two tasks have runs on record)", "- `comparison` (left out here: fewer than two tasks have runs on record)", 1)
    return _before(text, "## How your proposal is used", fields.lstrip("\n") + "\n")


def actor_expectations(text: str) -> str:
    """The Actor's section on its expectations with the list of observations that changed a decision."""
    mark = "- `questions`: a list of"
    if text.count(mark) != 1:
        raise ValueError("the text of the Actor's expectations has changed: the list `decisions` has no place in it")
    return text.replace(mark, ACTOR_FIELDS + mark, 1)


def actor_given(evidence_dir: str) -> str:
    return ACTOR_GIVEN.format(trajectories=TRAJECTORIES_DIR, evidence=evidence_dir, words=EXPORT_WORDS)


# --------------------------------------------------------------------------------------------------- what a role hands over
def _text(value: Any) -> bool:
    return type(value) is str and bool(value.strip())


def _stretch(item: Mapping[str, Any], runs: Mapping[str, int | None], what: str) -> list[str]:
    """Why a stretch of a run (``run``, ``from_step``, ``to_step``) is not one of ``runs`` (name to its last control step)."""
    run = item.get("run")
    if run not in runs:
        return [f"{what}: `{run}` is not a run you were given"]
    first, last = item.get("from_step"), item.get("to_step")
    if type(first) is not int or type(last) is not int or first < 0 or last < first:
        return [f"{what}: `from_step` and `to_step` are control steps of the run, the first not after the second"]
    if runs[run] is not None and last > runs[run]:
        return [f"{what}: `{run}` has {runs[run]} control steps; a stretch ends within them"]
    return []


def claims_refusals(proposal: Any, *, records: Mapping[str, int | None], requested: bool) -> list[str]:
    """Why what a proposal says of its claims is not in form. ``requested``: the session left requests about quality."""
    if not isinstance(proposal, Mapping):
        return []
    refusals: list[str] = []
    claims = proposal.get("claims")
    if not isinstance(claims, list) or len(claims) < 2:
        return ["`claims`: at least two claims you weighed, each an object"]
    for index, claim in enumerate(claims, 1):
        if not isinstance(claim, Mapping):
            refusals.append(f"claim {index}: an object")
            continue
        for field in ("claim", "phase", "situations", "could_conceal"):
            if not _text(claim.get(field)):
                refusals.append(f"claim {index}: `{field}` is a text")
        if claim.get("about") not in ABOUT:
            refusals.append(f"claim {index}: `about` is one of {list(ABOUT)}")
        exercised = claim.get("exercised_by")
        if not isinstance(exercised, list) or any(name not in records for name in exercised):
            refusals.append(f"claim {index}: `exercised_by` names runs on record (it may be empty)")
    chosen = proposal.get("chosen")
    if type(chosen) is not int or not 1 <= chosen <= len(claims):
        refusals.append("`chosen`: the number of the claim in `claims` that the proposal investigates, 1 for the first")
    means, decision = proposal.get("means"), proposal.get("decision")
    if means not in MEANS:
        return [*refusals, f"`means`: one of {list(MEANS)}"]
    if (means in ("trial", "control")) != (decision == "trial"):
        refusals.append(f"`means` is `{means}` and `decision` is `{decision}`: a trial or a control is proposed with the decision `trial`, anything else with `stop`")
    if means in ("trial", "control") and decision == "trial":
        kinds = {trial.get("kind") for trial in proposal.get("trials") or () if isinstance(trial, Mapping)}
        if ("control" if means == "control" else "case") not in kinds:
            refusals.append(f"`means` is `{means}`: `trials` holds no trial of that kind")
    if means == "evaluator_query" and not requested:
        refusals.append("`means` is `evaluator_query`: the question to the evaluator is asked in `quality_requests.json`, and none was handed over")
    if means == "existing_record":
        answer = proposal.get("answer")
        if not isinstance(answer, Mapping) or not _text(answer.get("shows")):
            refusals.append("`answer`: with `existing_record`, an object that says what the record shows (`shows`)")
        else:
            refusals += _stretch(answer, records, "`answer`")
    return refusals


def decisions_refusals(expectations: Any, *, runs: Mapping[str, int | None], files: Sequence[str], changed: bool) -> list[str]:
    """Why the list of observations that changed a decision is not in form. ``changed``: the hand-over changes the code."""
    if not isinstance(expectations, Mapping):
        return []
    decisions = expectations.get("decisions")
    if not isinstance(decisions, list):
        return ["`decisions`: a list (empty only when you leave the code as it is)"]
    if changed and not decisions:
        return ["`decisions`: you changed the code; say which observation changed a decision, at least one"]
    refusals: list[str] = []
    for index, item in enumerate(decisions, 1):
        if not isinstance(item, Mapping):
            refusals.append(f"decision {index}: an object")
            continue
        for field in ("observation", "decision", "uncertain"):
            if not _text(item.get(field)):
                refusals.append(f"decision {index}: `{field}` is a text")
        if "file" in item:
            if item["file"] not in files:
                refusals.append(f"decision {index}: `{item['file']}` is not a file you were given")
        else:
            refusals += _stretch(item, runs, f"decision {index}")
    return refusals


def runs_given(by_task: Mapping[str, Any], results: Sequence[Mapping[str, Any]], *, returned: Sequence[str], last: Mapping[str, int | None]) -> dict[str, dict[str, int | None]]:
    """For each task, the runs of it a session of the Curator was given, each with its last control step or None.

    ``by_task``: the runs below ``tasks/<name>/``. ``results``: the results of the checks that came back to the
    session; ``returned``: the runs given with them below ``verification/``. Framework 0.37.1: a run that came back
    is a run of its task that the session was given. Until then only the runs below ``tasks/`` were counted, and a
    comparison that named a stretch of a run returned to the session was refused as "not a run you were given" (the
    return of round 32; PROJECT.md D90, the user's decision of 2026-12-01 22:02 CST).
    """
    runs = {name: {run: last.get(run) for run in (listed or ())} for name, listed in by_task.items()}
    for result in results:
        for run in result.get("runs") or ():
            if run.get("name") in returned and run.get("task") in runs:
                runs[run["task"]][run["name"]] = last.get(run["name"])
    return runs


def _asked(facts: dict[str, Any] | None, refusal: str, make: Callable[[], Sequence[tuple[str, str, Any, bool]]]) -> None:
    """Framework 0.59.4 (:func:`friday_agent.correction_account.asked`): of a refusal that was made, what the check asked of each field it read. Nothing without ``facts``."""
    if facts is not None:
        from friday_agent import correction_account

        correction_account.asked(facts, refusal, make)


def comparison_refusals(curation: Any, *, tasks: Mapping[str, Mapping[str, Any]], facts: dict[str, Any] | None = None) -> list[str]:
    """Why what a hand-over of the Curator adds in this version is not in form.

    ``tasks``: for each task the session was given, ``files`` (the files below ``tasks/<name>/``, as paths from the
    workspace) and ``runs`` (the runs of the task it was given, each with its last control step or None).

    ``facts`` (framework 0.59.4; :mod:`friday_agent.correction_account`; the user, 2026-12-19: "Where several fields are
    currently checked together, identify which individual requirement failed whenever the existing validator can establish
    that deterministically"): a mapping the caller keeps. Where a refusal is made for the form of what was read, what was
    asked of each field, the form of what the hand-over holds there and whether that met it are put there (``fields``), each
    by the comparison the refusal was made on. The refusals are the same with it and without it, word for word, and no form
    is taken that was not taken before.
    """
    if not isinstance(curation, Mapping):
        return []
    if facts is not None:      # the words of what a check asks and the reading of a form: read by the lines below only where a refusal is put on record
        from friday_agent.correction_account import FILLED_LIST, OBJECT, SOME, TEXT, WHOLE, held, one_of
    refusals: list[str] = []
    with_runs = sorted(name for name, task in tasks.items() if task.get("runs"))
    comparison = curation.get("comparison")
    if len(with_runs) >= 2:
        if not isinstance(comparison, Mapping):
            refusals.append("`comparison`: at least two tasks have runs on record; select two and compare their own code and stretches of their runs")
            _asked(facts, refusals[-1], lambda: [("comparison", OBJECT, held(curation, "comparison"), False)])
            return refusals
        pair = comparison.get("tasks")
        if not isinstance(pair, list) or len(pair) != 2 or len(set(pair)) != 2 or any(name not in with_runs for name in pair):
            refusals.append(f"`comparison.tasks`: two different tasks with runs on record, of {with_runs}")
            _asked(facts, refusals[-1], lambda pair=pair: [
                ("comparison.tasks", "a list of two items", held(comparison, "tasks"), isinstance(pair, list) and len(pair) == 2),
                *([("comparison.tasks", "two items that differ", held(comparison, "tasks"), len(set(pair)) == 2)] if isinstance(pair, list) and len(pair) == 2 else []),
                *([(f"comparison.tasks[{at}]", f"one of {with_runs}", one_of(name), name in with_runs) for at, name in enumerate(pair)] if isinstance(pair, list) else [])])
            pair = []
        for field in ("behaviour", "carries_across", "from_observation", "caller_supplies", "differences"):
            if not _text(comparison.get(field)):
                refusals.append(f"`comparison.{field}` is a text")
                _asked(facts, refusals[-1], lambda field=field: [(f"comparison.{field}", TEXT, held(comparison, field), False)])
        finding = comparison.get("finding")
        if finding not in FINDINGS:
            refusals.append(f"`comparison.finding` is one of {list(FINDINGS)}")
            _asked(facts, refusals[-1], lambda: [("comparison.finding", f"one of {list(FINDINGS)}", one_of(held(comparison, "finding")), False)])
        elif finding == "cause_undetermined" and not _text(comparison.get("open")):
            refusals.append("`comparison.open`: with the finding `cause_undetermined`, the explanations the records leave open")
            _asked(facts, refusals[-1], lambda: [("comparison.open", TEXT, held(comparison, "open"), False)])
        elif finding == "insufficient_evidence" and not _text(comparison.get("lacking")):
            refusals.append("`comparison.lacking`: with the finding `insufficient_evidence`, what evidence is lacking and what record would supply it")
            _asked(facts, refusals[-1], lambda: [("comparison.lacking", TEXT, held(comparison, "lacking"), False)])
        code = comparison.get("code") if isinstance(comparison.get("code"), list) else []
        stretches = comparison.get("intervals") if isinstance(comparison.get("intervals"), list) else []
        for index, item in enumerate(code, 1):
            if not isinstance(item, Mapping) or item.get("task") not in tasks or not isinstance(item.get("functions"), list) or not item.get("functions"):
                refusals.append(f"`comparison.code` {index}: `{{\"task\": a task you were given, \"file\": ..., \"functions\": [at least one name]}}`")
                _asked(facts, refusals[-1], lambda index=index, item=item: [(f"comparison.code[{index - 1}]", OBJECT, item, False)] if not isinstance(item, Mapping) else [
                    (f"comparison.code[{index - 1}].task", "a task you were given", one_of(held(item, "task")), item.get("task") in tasks),
                    (f"comparison.code[{index - 1}].functions", FILLED_LIST, held(item, "functions"), isinstance(item.get("functions"), list) and bool(item.get("functions")))])
            elif item.get("file") not in tasks[item["task"]]["files"]:
                refusals.append(f"`comparison.code` {index}: `{item.get('file')}` is not a file below `tasks/{item['task']}/` that you were given")
        for index, item in enumerate(stretches, 1):
            if not isinstance(item, Mapping) or item.get("task") not in tasks or not _text(item.get("shows")):
                refusals.append(f"`comparison.intervals` {index}: `{{\"task\": a task you were given, \"run\": ..., \"from_step\": n, \"to_step\": m, \"shows\": text}}`")
                _asked(facts, refusals[-1], lambda index=index, item=item: [(f"comparison.intervals[{index - 1}]", OBJECT, item, False)] if not isinstance(item, Mapping) else [
                    (f"comparison.intervals[{index - 1}].task", "a task you were given", one_of(held(item, "task")), item.get("task") in tasks),
                    (f"comparison.intervals[{index - 1}].shows", TEXT, held(item, "shows"), _text(item.get("shows")))])
            else:
                refusals += _stretch(item, tasks[item["task"]]["runs"], f"`comparison.intervals` {index}")
        for name in pair:
            if not any(isinstance(item, Mapping) and item.get("task") == name for item in code):
                refusals.append(f"`comparison.code` names no code of `{name}`: the comparison is of the own code of both tasks")
            if not any(isinstance(item, Mapping) and item.get("task") == name for item in stretches):
                refusals.append(f"`comparison.intervals` names no stretch of a run of `{name}`: the comparison is of what the code of both tasks actually did")
    for index, entry in enumerate(curation.get("entries") or (), 1):
        if isinstance(entry, Mapping) and entry.get("change") in ("added", "changed"):
            if entry.get("kind") not in KINDS:
                refusals.append(f"entry {index} (`{entry.get('skill')}`): `kind` is one of {list(KINDS)}")
                _asked(facts, refusals[-1], lambda index=index, entry=entry: [(f"entries[{index - 1}].kind", f"one of {list(KINDS)}", one_of(held(entry, "kind")), False)])
            returns = entry.get("returns")
            if not isinstance(returns, Mapping) or any(not _text(returns.get(field)) for field in RETURNS):
                refusals.append(f"entry {index} (`{entry.get('skill')}`): `returns` says what state it returns on each of {list(RETURNS)}")
                _asked(facts, refusals[-1], lambda index=index, entry=entry, returns=returns: [(f"entries[{index - 1}].returns", OBJECT, held(entry, "returns"), False)] if not isinstance(returns, Mapping) else [
                    (f"entries[{index - 1}].returns.{field}", TEXT, held(returns, field), _text(returns.get(field))) for field in RETURNS])
    for index, item in enumerate(curation.get("considered") or (), 1):
        if isinstance(item, Mapping) and item.get("disposition") == "keep_local":
            name, ground = f"considered {index} (`{item.get('task')}`/`{item.get('skill')}`)", item.get("ground")
            at = f"considered[{index - 1}]"
            if ground not in GROUNDS:
                refusals.append(f"{name}: to keep it local, `ground` is one of {list(GROUNDS)}")
                _asked(facts, refusals[-1], lambda at=at, item=item: [(f"{at}.ground", f"one of {list(GROUNDS)}", one_of(held(item, "ground")), False)])
            elif ground == "difference" and (not _text(item.get("difference")) or not item.get("records")):
                refusals.append(f"{name}: to keep it local, say what `difference` in the records supports that, and name the runs (`records`)")
                _asked(facts, refusals[-1], lambda at=at, item=item: [(f"{at}.difference", TEXT, held(item, "difference"), _text(item.get("difference"))), (f"{at}.records", SOME, held(item, "records"), bool(item.get("records")))])
            elif ground == "cause_undetermined" and (not _text(item.get("divergence")) or not _text(item.get("open")) or not item.get("records")):
                refusals.append(f"{name}: with the ground `cause_undetermined`, say what the records show going differently (`divergence`), name the runs that show it (`records`) and the explanations the records leave open (`open`)")
                _asked(facts, refusals[-1], lambda at=at, item=item: [(f"{at}.divergence", TEXT, held(item, "divergence"), _text(item.get("divergence"))), (f"{at}.records", SOME, held(item, "records"), bool(item.get("records"))),
                                                                       (f"{at}.open", TEXT, held(item, "open"), _text(item.get("open")))])
            elif ground == "insufficient_evidence" and not _text(item.get("lacking")):
                refusals.append(f"{name}: with the ground `insufficient_evidence`, say what evidence is lacking and what record would supply it (`lacking`)")
                _asked(facts, refusals[-1], lambda at=at, item=item: [(f"{at}.lacking", TEXT, held(item, "lacking"), False)])
    for index, verdict in enumerate(curation.get("verdicts") or (), 1):
        if not isinstance(verdict, Mapping):
            continue
        cause = verdict.get("cause")
        if cause not in CAUSES:
            refusals.append(f"verdict {index} (`{verdict.get('check')}`): `cause` is one of {list(CAUSES)}")
            _asked(facts, refusals[-1], lambda index=index, verdict=verdict: [(f"verdicts[{index - 1}].cause", f"one of {list(CAUSES)}", one_of(held(verdict, "cause")), False)])
        elif cause != "none":
            divergence = verdict.get("divergence")
            if not isinstance(divergence, Mapping) or not _text(divergence.get("run")) or type(divergence.get("step")) is not int:
                refusals.append(f"verdict {index} (`{verdict.get('check')}`): with the cause `{cause}`, `divergence` names the run and the control step")
                _asked(facts, refusals[-1], lambda index=index, verdict=verdict, divergence=divergence: [(f"verdicts[{index - 1}].divergence", OBJECT, held(verdict, "divergence"), False)] if not isinstance(divergence, Mapping) else [
                    (f"verdicts[{index - 1}].divergence.run", TEXT, held(divergence, "run"), _text(divergence.get("run"))),
                    (f"verdicts[{index - 1}].divergence.step", WHOLE, held(divergence, "step"), type(divergence.get("step")) is int)])
    return refusals


# ----------------------------------------------------------------------------------------------- stretches of a public record
def timeline(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Which skill the planner ran over which control steps, and how each step ended: from the planner's own rows."""
    began: dict[Any, int] = {}
    found: list[dict[str, Any]] = []
    for row in rows:
        if row.get("event") != "skill_search":
            continue
        planner = row.get("planner") or {}
        if planner.get("kind") == "step_start":
            began[planner.get("index")] = int(row.get("step_index") or 0)
        elif planner.get("kind") == "step":
            end = int(row.get("step_index") or 0)
            execution = planner.get("execution") or {}
            found.append({
                "index": planner.get("index"), "skill": planner.get("skill"), "from_step": began.get(planner.get("index"), end), "to_step": end,
                "judgement": planner.get("judgement"), "evidence": str(execution.get("evidence") or "")[:300],
                "completion": str((planner.get("completion") or {}).get("status") or ""),
            })
    return found


def timeline_of(public: str) -> list[dict[str, Any]]:
    """:func:`timeline` of the public record in one directory (a function of the module, of one record and of nothing else, so that a process can be given it)."""
    from friday_agent.rows import read_rows

    return timeline(read_rows(Path(public), "record"))


def timelines(records: Mapping[str, Path | str]) -> dict[str, list[dict[str, Any]]]:
    """:func:`timeline` of each public record of ``records`` (the name a run is given under to its directory), in the order given.

    Framework 0.59.3: 0.59.2 read and parsed the records one after another where this is called; here they are read by
    a few processes side by side (:class:`friday_agent.side_by_side.Ahead`) and each timeline is taken when the turn of
    its run comes. A record that cannot be read raises what it raised, at its turn.
    """
    from friday_agent import side_by_side

    with side_by_side.Ahead(timeline_of, [str(path) for path in records.values()]) as ahead:
        return {name: ahead.of(str(path)) for name, path in records.items()}


def last_step(rows: Sequence[Mapping[str, Any]]) -> int:
    return max((int(row.get("step_index") or 0) for row in rows), default=0)


def timeline_text(steps: Sequence[Mapping[str, Any]]) -> str:
    lines = ["# Which skill ran when in this episode", "", "From the planner's own rows of the public record: one line for each step of the plan that was executed. `judgement`",
             "is the planner's, from the facts the program observed: `as_predicted` when the step ended as the skill's declaration", "predicts. The control steps are those of `episode/steps.csv`.", ""]
    if not steps:
        return "\n".join([*lines, "The record holds no step of a planner (the program that ran is not a skill model, or no step was executed).", ""])
    lines += ["| step | skill | control steps | judgement | goal after it | what the program said of its execution |", "| --- | --- | --- | --- | --- | --- |"]
    for step in steps:
        said = str(step["evidence"]).replace("|", "/").replace("\n", " ")
        lines.append(f"| {step['index']} | `{step['skill']}` | {step['from_step']}-{step['to_step']} | `{step['judgement']}` | {step['completion'] or '-'} | {said} |")
    return "\n".join([*lines, ""])


def _export_one(job: tuple[str, str, int]) -> str:
    public, out, stride = job
    from friday_agent import trajectory
    from friday_agent.rows import read_rows

    target = Path(out)
    scratch = target.with_name(target.name + f".part-{os.getpid()}")
    if scratch.exists():
        shutil.rmtree(scratch)
    trajectory.export_trajectory(Path(public), scratch, program_source=None, frame_stride=stride, check_key=None)
    rows = read_rows(Path(public), "record")
    (scratch / TIMELINE_FILE).write_text(timeline_text(timeline(rows)), encoding="utf-8")
    (scratch / "last_step.json").write_text(json.dumps({"last_step": last_step(rows)}), encoding="utf-8")
    scratch.rename(target)
    return target.name


def _record_digest(public: Path) -> str:
    """The digest of a public record's rows: two runs with the same rows are the same episode, whatever they are named."""
    import hashlib

    told = hashlib.sha256()
    for path in sorted(item for item in public.glob("*.jsonl") if item.is_file()):
        told.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return told.hexdigest()[:24]


def export_runs(runs: Mapping[str, Path | str], cache: Path | str, *, frame_stride: int = FRAME_STRIDE, workers: int = 8) -> dict[str, int]:
    """Export each public record of ``runs`` once below ``cache`` (run name to directory) and tell the last control step of each.

    An export is made from the public record alone, so the one made first serves every workspace that is given the
    run, and every run that holds the same record under another name: the exports are kept by the digest of the
    record's rows (``by-record/``), and a run's name is a link to its own. ``last_step.json`` beside an export is the
    host's and is left out of a workspace.
    """
    cache = Path(cache)
    store = cache / "by-record"
    store.mkdir(parents=True, exist_ok=True, mode=0o700)
    digests = {name: _record_digest(Path(public)) for name, public in runs.items() if not (cache / name).exists()}
    jobs = sorted({(str(runs[name]), str(store / digest), frame_stride) for name, digest in digests.items() if not (store / digest).is_dir()}, key=lambda job: job[1])
    seen: set[str] = set()
    jobs = [job for job in jobs if not (job[1] in seen or seen.add(job[1]))]
    if jobs:
        if workers > 1 and len(jobs) > 1:
            with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as pool:
                list(pool.map(_export_one, jobs))
        else:
            for job in jobs:
                _export_one(job)
    for name, digest in digests.items():
        if not (cache / name).exists():
            os.symlink(Path("by-record") / digest, cache / name)
    return {name: int(json.loads((cache / name / "last_step.json").read_text(encoding="utf-8"))["last_step"]) for name in runs}


def give_runs(runs: Sequence[str] | Mapping[str, str], cache: Path | str, target: Path | str) -> list[str]:
    """Put the exports of ``runs`` below ``target`` (hard links where the file system allows, copies where not).

    A mapping gives the name a run is handed by (the directory below ``target``) and the name of the run (the directory
    below ``cache``); a sequence hands each run by its own name. An export a workspace is given is never written to:
    the files are the cache's own.
    """
    cache, target = Path(cache), Path(target)
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    named = dict(runs) if isinstance(runs, Mapping) else {name: name for name in runs}
    for name, run in named.items():
        source = (cache / run).resolve()
        if not source.is_dir():
            raise ValueError(f"the public record of {run} has not been exported: nothing of it can be given")
        try:
            shutil.copytree(source, target / name, copy_function=os.link, ignore=shutil.ignore_patterns("last_step.json"))
        except OSError:
            shutil.rmtree(target / name, ignore_errors=True)
            shutil.copytree(source, target / name, ignore=shutil.ignore_patterns("last_step.json"))
    return sorted(named)


# ------------------------------------------------------------------------------------------- how a run's motions were sent
SENDINGS = {
    True: "every joint path cut to the pace of the arm and followed by the measured joints; a check of a release offered to the program",
    False: "a joint path sent one waypoint for each control step, without following the measured joints",
}


def followed(public_dir: Path | str) -> bool:
    """Whether the host followed the joint paths of a run by measurement: its first public row says so (`motion_tracking`)."""
    for path in sorted(Path(public_dir).glob("record*.jsonl")):
        with open(path, encoding="utf-8") as stream:
            first = stream.readline()
        if first.strip():
            return "motion_tracking" in json.loads(first)
    raise ValueError(f"{public_dir} holds no public record")


def sending_text(runs: Mapping[str, Mapping[str, bool]], *, note: str | None = None) -> str:
    """``sending.md``: by task (or under one heading), each run with the way its motions were sent. ``note``: what the registration says of a part entered again."""
    lines = ["# How the host sent the motions of each run on record", "",
             "From the first row of each public record (it holds `motion_tracking` when paths were followed). The two ways:", "",
             f"- **followed**: {SENDINGS[True]}.", f"- **a waypoint a step**: {SENDINGS[False]}.", ""]
    if note:
        lines += [note, ""]
    if not any(runs.values()):
        return "\n".join([*lines, "No run is on record.", ""])
    for heading, listed in runs.items():
        if not listed:
            continue
        lines += [f"## `{heading}`", "", "| run | how its motions were sent |", "| --- | --- |"]
        lines += [f"| `{run}` | {'followed' if sent else 'a waypoint a step'} |" for run, sent in sorted(listed.items())]
        lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------- a run that challenges a skill
def challenges(
    traces: Mapping[str, Mapping[str, Any]],
    timelines: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    shared: Sequence[str],
    answers: Sequence[Mapping[str, Any]] = (),
) -> list[dict[str, Any]]:
    """The runs in which a shared skill was executed and something went otherwise than expected, by a fixed rule.

    ``traces``: by run, what :meth:`friday_agent.cycle_core.Core.trace` tells. ``timelines``: by run, :func:`timeline`.
    ``shared``: the names of the shared skills in question (the published ones and the candidate's). ``answers``: the
    answers on record about quality (``run``, ``principle``, ``answer``).
    """
    violated: dict[str, list[int]] = {}
    for item in answers:
        if item.get("answer") == "violated":
            violated.setdefault(str(item["run"]), []).append(int(item["principle"]))
    found: list[dict[str, Any]] = []
    for run in sorted(traces):
        trace, steps = traces[run], list(timelines.get(run) or ())
        ran = [name for name in shared if (trace.get("skills") or {}).get(name, {}).get("executed")]
        if not ran:
            continue
        first = next((step for step in steps if step["judgement"] != "as_predicted"), None)
        signs = [sign for sign, holds in (("a_step_ended_otherwise_than_predicted", first is not None), ("task_not_completed", not trace.get("completed")), ("a_principle_answered_violated", run in violated)) if holds]
        if not signs:
            continue
        for name in ran:
            own = [step for step in steps if step["skill"] == name]
            told = (trace.get("skills") or {}).get(name, {})
            found.append({
                "run": run, "task": trace.get("task"), "skill": name, "signs": signs, "selected": int(told.get("selected", 0)), "executed": int(told.get("executed", 0)),
                "verified": int(told.get("verified", 0)), "steps_of_the_skill": [{key: step[key] for key in ("index", "from_step", "to_step", "judgement")} for step in own],
                "first_otherwise": None if first is None else {key: first[key] for key in ("index", "skill", "from_step", "to_step", "judgement")},
                "after_it": [] if first is None else [{key: step[key] for key in ("index", "skill", "judgement")} for step in steps if step["index"] is not None and first["index"] is not None and step["index"] > first["index"]],
                "principles_answered_violated": sorted(violated.get(run, [])), "completed": bool(trace.get("completed")),
            })
    return found


def challenges_text(found: Sequence[Mapping[str, Any]]) -> str:
    lines = ["# Runs that challenge a shared skill, or seem to", "",
             "By a fixed rule from the public records and the answers on record: every run in which a shared skill was executed and a step",
             "ended otherwise than its skill's declaration predicts, or the task was not completed at the end, or the evaluator answered",
             "`violated` about the run. An answer is about a whole run. The file says where to look; what a run means for a skill is yours",
             "to establish from its records.", ""]
    if not found:
        return "\n".join([*lines, "No run on record is of this kind.", ""])
    for item in found:
        own = ", ".join(f"step {step['index']} over control steps {step['from_step']}-{step['to_step']} (`{step['judgement']}`)" for step in item["steps_of_the_skill"]) or "no step of a planner names it"
        first = item["first_otherwise"]
        lines += [
            f"## `{item['run']}` (task `{item['task']}`), skill `{item['skill']}`", "",
            f"- why it is listed: {', '.join(item['signs'])}" + (f" (principle {', '.join(str(n) for n in item['principles_answered_violated'])})" if item["principles_answered_violated"] else ""),
            f"- the skill: selected {item['selected']}, executed {item['executed']}, its predicted effects confirmed by the program's own check {item['verified']} time(s); {own}",
            "- the first step of the run that ended otherwise than predicted: " + ("none" if first is None else f"step {first['index']}, `{first['skill']}`, control steps {first['from_step']}-{first['to_step']} (`{first['judgement']}`)"),
            "- what ran after it: " + (", ".join(f"step {step['index']} `{step['skill']}` (`{step['judgement']}`)" for step in item["after_it"]) or "nothing"),
            f"- the task at the end of the run: {'completed' if item['completed'] else 'not completed'}", "",
        ]
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------ what a session opened
READING_TOOLS = ("Read", "Grep", "Glob")


def tool_reads(stream_path: Path | str, *, workspace: str = "/work") -> list[dict[str, Any]]:
    """Every call of a reading tool in a session's stream, in order: the tool, the path from the workspace, and what was asked."""
    found: list[dict[str, Any]] = []
    with open(stream_path, encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
            for block in content if isinstance(content, list) else ():
                if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in READING_TOOLS:
                    given = block.get("input") or {}
                    path = str(given.get("file_path") or given.get("path") or "")
                    entry = {"tool": block["name"], "path": path.removeprefix(workspace).lstrip("/")}
                    for key in ("offset", "limit", "pattern", "glob"):
                        if given.get(key) is not None:
                            entry[key] = given[key]
                    found.append(entry)
    return found


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _strings(item)]
    return []


def access_record(*, files: Sequence[str], reads: Sequence[Mapping[str, Any]], handed: Any, runs: Sequence[str] = ()) -> dict[str, Any]:
    """What a session could open, what it opened, and what its hand-over cites: three lists a reader can set side by side.

    ``files``: the files of the workspace as the session was given it (paths from the workspace). ``reads``:
    :func:`tool_reads`. ``handed``: the object the session handed over. ``runs``: the names of the runs it was given.
    A file counts as opened when a `Read` named it; a search (`Grep`, `Glob`) is told apart, with the directory it ran in.
    A file or a run counts as cited when the hand-over holds its path or its name.
    """
    given = set(files)
    opened: dict[str, int] = {}
    searches: list[dict[str, Any]] = []
    for read in reads:
        if read["tool"] == "Read":
            opened[read["path"]] = opened.get(read["path"], 0) + 1
        else:
            searches.append(dict(read))
    written = "\n".join(_strings(handed))
    cited_files = sorted(path for path in given if path and path in written)
    cited_runs = sorted(run for run in runs if run in written)
    runs_opened = sorted(run for run in runs if any(f"/{run}/" in f"/{path}" or path.rsplit("/", 1)[-1].startswith(run + ".") for path in opened))

    def kind(path: str) -> str:
        if f"/{TRAJECTORIES_DIR}/" in f"/{path}":
            return "stretch_of_a_run"
        if path.endswith(".py"):
            return "code"
        return "digest" if "/records/" in f"/{path}" or "/evidence/" in f"/{path}" else "other"

    by_kind: dict[str, int] = {}
    for path in opened:
        by_kind[kind(path)] = by_kind.get(kind(path), 0) + 1
    return {
        "could_open": {"files": len(given), "runs": len(runs)},
        "opened": {"files": sorted(opened), "reads": sum(opened.values()), "by_kind": by_kind, "not_given": sorted(path for path in opened if path not in given and not path.startswith("out/")),
                   "own_files_read_again": sorted(path for path in opened if path.startswith("out/")), "runs": runs_opened, "searches": searches},
        "cited": {"files": cited_files, "runs": cited_runs, "files_cited_and_not_opened": [path for path in cited_files if path not in opened], "runs_cited_and_not_opened": [run for run in cited_runs if run not in runs_opened]},
    }
