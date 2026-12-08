"""The fourth version of the cycle's harness (framework 0.41.0): one task of a sequence that starts with an empty learned library.

The user's instruction of 2026-12-03 (PROJECT.md D97; in full in ``docs/agents/agent-b.md``, B-0169): "The priority is
to complete the learning loop and see what Friday actually learns. We want to follow an experience from an Actor's
first working program, through a Proposer's challenge and any resulting repair, to a Curator's decision about what to
share. On the next task, we want to see whether a fresh Actor independently finds and uses what the previous task
contributed."

Everything here is behind one registration, ``cycle_harness: 4`` with ``actor_harness: 8``. A cycle that does not name
it runs as before. This module holds what the fourth version adds to the texts of the Proposer and the Curator (the
Actor's are :func:`friday_agent.transfer_round.eighth_text`), the static checks of what they hand over, and the fixed
rules the host applies: when a first program is frozen, what a trial's run says of the prediction and of the question
behind it, and what of a candidate enters the next version of the library. It runs nothing and opens no session.

**The task, in three stages.**

1. *A first working program.* The user: "For each task, select one native development start by a fixed rule before
   seeing the result ... Allow one initial program and up to three revisions, all from the same start ... As soon as
   one version completes the task and meets both quality principles, freeze it and hand it to the Proposer with the
   development records, including earlier failures ... If no version qualifies, record where the task stopped, retain
   it in the pilot results and continue the sequence." The host reads the registered primary outcome of each run of
   the current version from that start (:func:`first_judgement`): the benchmark's goal at the end and both principles
   by the primary reading of the registered evaluation. The first version that meets it is frozen.
2. *The Proposer's questions.* "The Proposer may pursue up to two distinct questions per task ... have it identify an
   assumption the successful run left untested, predict what should happen, and select a case and an appropriate
   control ... Run the frozen program first. Record every counterexample found. If an upstream failure prevents the
   intended behavior from executing, record both facts: the observed failure and the question that is still open.
   Retesting that question does not consume the second question slot. The Actor has up to two revisions in total
   during this phase". A proposal says which skills of the declaration the question is about (``exercises``) and what
   it predicts of each trial in the words the host can read (``predicts``); :func:`trial_reading` compares.
3. *The Curator's candidates.* "Allow zero to three evidence-backed candidates per task. Let the Curator rank them and
   prioritize complete verification of the first ... If the first candidate has a specific, repairable defect, allow
   one repair. Retest both source tasks when shared code changes and the affected task when only its adapter changes.
   If there is no supported repair or the retest still fails, the Curator may try the second candidate. Archive the
   remaining ideas." And of what enters the library: "A component exercised in one source task may be offered to the
   next Actor with that limited scope clearly recorded." :func:`release_inputs` turns the matched runs of a
   candidate's checks into what the existing decision rule reads (:func:`friday_agent.library.decide`), and
   :func:`scope_text` writes the host's record of where each entry has run for the next session that prepares a task.

No text of this module names a task, a thing or a skill.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import quality_feedback

VERSION = 4
FIRST_REVISIONS = 3      # "one initial program and up to three revisions, all from the same start"
QUESTIONS = 2            # "up to two distinct questions per task"
CHALLENGE_REVISIONS = 2  # "up to two revisions in total during this phase"
CANDIDATES = 3           # "zero to three evidence-backed candidates per task"
REPAIRS = 1              # "allow one repair"
RETESTS_OF_AN_OPEN_QUESTION = 1
CORRECTIONS = 1          # a hand-over the static check refused is corrected once
CANDIDATE_KINDS = ("complete_skill", "operation", "precondition", "effect_prediction", "check", "narrowing")
READINGS = ("yes", "no", "undetermined")
REPAIR_KINDS = ("shared_code", "adapter")
ANSWER_WORDS = quality_feedback.ANSWERS[:2]
CURATOR_TRIGGER = "review_of_a_task"
SECOND_TRIGGER = "second_candidate"

QUALITY_OLD = (
    "- `quality.md`: what the host's evaluator answered when a session asked whether a run met one of the user's two\n"
    "  principles; a run and a principle that are not listed were not asked about.\n"
)
QUALITY_NEW = "- `quality.md`: what the host's evaluator answered about each run you are given, for each of the user's two principles.\n"
PROPOSER_SIGN_OLD = "when the evaluator answered `violated` to a\nrequest about it."
PROPOSER_SIGN_NEW = "when the evaluator answered `violated` about\nit."
PROPOSER_QUERY_OLD = "`evaluator_query`: you ask the evaluator about runs on record (`quality_requests.json`, above) and propose no trial."
PROPOSER_QUERY_NEW = "`evaluator_query`: what the evaluator answered about runs on record (`quality.md`) settles the question, and you propose no trial."

PROPOSER_SECTION = """## The questions of this task

For this task you may pursue at most {questions} distinct question(s), one proposal for each; this is question {number}.
For a question, name an assumption the successful run left untested, say what you predict, and choose a case and,
where one helps, a control for it. A trial may start from another development start of the task or from a scene you set
up with the operations above; the goal of the task stays what it is.

`/work/out/proposal.json` also carries, with a proposal of a trial:

- `assumption`: the assumption the runs on record left untested that this question is about, in a sentence.
- `predicts`: for each trial, what you predict will be found when the frozen code runs from it:
  `{{"trial": name, "completed": true or false (whether the task is completed at the end), "principle_1": "met" or
  "violated", "principle_2": "met" or "violated", "because": why, in a sentence}}`. The host records for each run
  whether it and its evaluator found what you predicted.
- `exercises`: the skills of `current/skill_model.json` whose execution the question is about, a list of at least one
  name. When the frozen code fails in the run of a case before any of them was executed, the host records both
  facts: the failure that was observed, and that your question is still open.
{open}
"""
PROPOSER_OPEN = (
    "\nA question of an earlier proposal of yours is still open: the code failed before the behaviour the question is about\n"
    "was executed.\n\n{listed}\n\n"
    'You may test such a question again with this proposal: say `"retests": its name`. A proposal that does so uses none of\n'
    "your {questions} question(s); it can be made once for each open question.\n"
)

CURATOR_SECTION = """## The candidates of this task

For this task you may put forward zero to {candidates} candidates, each backed by records you were given, in the order
in which you would have them verified. A candidate may be a complete skill, a smaller operation, a precondition, a
prediction of an effect, or a check. You may also narrow an entry the library holds, keep a behaviour in its task, or
conclude that the evidence does not suffice: each is a result as it stands, and with no candidate the decision is
`retain`.

`/work/out/curation.json` also carries:

- `candidates`: a list of at most {candidates}, in your order of preference, each `{{"rank": 1 for the first, "name": a
  short name, "kind": one of {kinds}, "responsibility": what the successful stretches you chose have in common, in a
  sentence, "records": [names of runs you were given that show it], "shared": what of it belongs in shared code,
  "local": what of it depends on the object, the scene or the goal and stays with the part of a task}}`.
  `/work/out/package/` implements the first and no other; the others are described here and nowhere else. The list is
  empty when you put forward none.
{second}
The first candidate is verified completely before anything of the next. A copy of the part of each task it is meant for
is adapted to it (`adaptations`), and the copy and the part as it is are run from the same development starts (`checks`,
route `evaluator`, with the published version beside the candidate). When two tasks hold corresponding code of their
own, name both: each gets a copy, and both copies call the one frozen implementation.

When the runs come back, say for each task whose copy ran, in its item of `consolidation`: `"relied"`, whether the code
of the copy relied on what your candidate returned or commanded (one of {readings}), and `"confirmed"`, whether an
observation that is independent of the program's own check confirmed the effect you predicted (one of {readings}),
each with its reason under `"relied_why"` and `"confirmed_why"`. Where the runs do not settle it, `undetermined` is
the answer: no run is made to settle a reading alone.

"""
CURATOR_SECOND = (
    "\nThe first candidate of your earlier hand-over did not enter the library: {why}. You may hand over the next of your\n"
    "candidates now. `/work/out/package/` then implements it, starting from the published version, and `candidates` lists it\n"
    "first. What you do not hand over is archived as you described it. To hand over none is as good a result: the decision\n"
    "is then `retain`.\n"
)
CURATOR_REPAIR = (
    "The copies were adapted to the candidate as you handed it over, and that candidate was tested as you wrote it. If the\n"
    "runs show a specific defect that you can repair, you may repair it once, in one of two ways. Change the code of\n"
    "`/work/out/package/`: what you hand over is then frozen as a candidate of its own, and the host runs it once from each\n"
    "case of the checks that came back, with the copies of the parts as they were adapted. Or leave the package as it is and\n"
    'say `"repair": {{"kind": "adapter", "task": name}}` with that task alone under `adaptations` and what its copy has to\n'
    "do: a session of the Actor adapts a copy of the part of that task anew, by what you write there, and the host runs that\n"
    "task's cases again with the new copy. A change of the documentation alone (`README.md`, the `notes` of\n"
    "`skill_model.json`) is no repair and needs no run. The results of the runs of a repair are not returned to you: the host\n"
    "decides on them by the rule below.\n"
)
CURATOR_NO_REPAIR = (
    "The copies were adapted to the candidate as you handed it over, and that candidate was tested as you wrote it. Its one\n"
    "repair has been made: a change of the code of `/work/out/package/` now is not run. A change of the documentation alone\n"
    "(`README.md`, the `notes` of `skill_model.json`) needs no run.\n"
)
CURATOR_DECISION = """3. **Decision.** The host decides by a rule fixed before this session, from the runs of your checks. Your candidate
   becomes the next version of the library when a copy of the part of at least one task was adapted to it and run, no
   adapted copy lost a run that the part itself completed with both requirements met, and every entry you add or change
   ran in at least one such run of a copy. Otherwise it is kept beside the library, which stays as it is. Earlier
   versions stay as they are.
4. **Scope.** The host, not you, records for each entry of a version in which tasks it has run. A session that
   prepares a later task is given that record beside your documentation, made the same way for every entry: an entry
   that ran in one task is offered with that scope.
"""
_DECISION_OLD = re.compile(r"3\. \*\*Runs for publication\.\*\*.*?each meeting its quality requirements\.\n", re.S)
TRIGGER_WORDS = {
    CURATOR_TRIGGER: (
        "The first working program of a task is frozen and the questions put to it are answered or left open. The development\n"
        "records of that task, from its first program on, are below with those of the tasks before it."
    ),
    SECOND_TRIGGER: "The candidate of your earlier hand-over was verified and did not enter the library. You may hand over the next of your candidates.",
}


def record() -> dict[str, Any]:
    """What the fourth version adds to the frozen harness of a cycle: its limits, its words, and digests of its texts."""
    import hashlib

    digest = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()  # noqa: E731
    return {
        "version": VERSION,
        "limits": {"first_revisions": FIRST_REVISIONS, "questions": QUESTIONS, "challenge_revisions": CHALLENGE_REVISIONS, "candidates": CANDIDATES, "repairs": REPAIRS,
                   "retests_of_an_open_question": RETESTS_OF_AN_OPEN_QUESTION, "corrections_of_a_refused_hand_over": CORRECTIONS},
        "candidate_kinds": list(CANDIDATE_KINDS), "readings": list(READINGS), "repair_kinds": list(REPAIR_KINDS), "curator_triggers": [CURATOR_TRIGGER, SECOND_TRIGGER],
        "first_program": "frozen when a run of the current version from its one start meets the registered primary outcome: the goal at the end and both principles by the primary reading",
        "library": "a candidate enters the next version by friday_agent.library.decide on the matched runs of its checks; where each entry ran is recorded by the host",
        "answers_about_quality": "by rule, for every development run",
        "texts_sha256": {
            "proposer_section": digest(PROPOSER_SECTION), "proposer_open": digest(PROPOSER_OPEN), "curator_section": digest(CURATOR_SECTION), "curator_second": digest(CURATOR_SECOND),
            "curator_repair": digest(CURATOR_REPAIR), "curator_no_repair": digest(CURATOR_NO_REPAIR), "curator_decision": digest(CURATOR_DECISION), "by_rule": digest(quality_feedback.by_rule_text()),
            "triggers": digest("\n".join(f"{name}: {text}" for name, text in sorted(TRIGGER_WORDS.items()))), "scope_of_nothing": digest(scope_text((), common_file="<common>")),
        },
    }


def _swap(text: str, old: str, new: str, *, what: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"the fourth version of the cycle's harness changes {what}, which the text holds {text.count(old)} times")
    return text.replace(old, new)


def _before(text: str, mark: str, block: str, *, what: str) -> str:
    if text.count(mark) != 1:
        raise ValueError(f"the fourth version of the cycle's harness puts {what} before `{mark}`, which the text holds {text.count(mark)} times")
    return text.replace(mark, block + mark)


def proposer_text(text: str, told: Mapping[str, Any]) -> str:
    """The Proposer's task of the third version with what the fourth changes. ``told``: ``number`` (which question this is),
    ``questions`` (how many a task has) and ``open`` (the open questions of earlier proposals, each ``name``, ``question`` and ``run``)."""
    text = _swap(text, QUALITY_OLD, QUALITY_NEW, what="the sentence on `quality.md`")
    if PROPOSER_SIGN_OLD in text:
        text = _swap(text, PROPOSER_SIGN_OLD, PROPOSER_SIGN_NEW, what="the sentence on an answer `violated`")
    text = _swap(text, PROPOSER_QUERY_OLD, PROPOSER_QUERY_NEW, what="the sentence on a question to the evaluator")
    open_questions = list(told.get("open") or ())
    listed = "\n".join(f"- `{item['name']}`: \"{item['question']}\" (the run `{item['run']}`)" for item in open_questions)
    opened = PROPOSER_OPEN.format(listed=listed, questions=int(told["questions"])) if open_questions else ""
    section = PROPOSER_SECTION.format(questions=int(told["questions"]), number=int(told["number"]), open=opened)
    return _before(text, "## How your proposal is used", section.rstrip("\n") + "\n\n", what="the questions of a task")


def curator_text(text: str, told: Mapping[str, Any]) -> str:
    """The Curator's task of the third version with what the fourth changes.

    ``told``: ``candidates`` (how many a task may put forward), ``second`` (None, or why the first candidate of the
    earlier hand-over did not enter the library, for a session opened on :data:`SECOND_TRIGGER`), ``repair_left``
    (whether the one repair of the candidate that comes back is still to make).
    """
    from friday_agent import cycle_three

    text = _swap(text, QUALITY_OLD, QUALITY_NEW, what="the sentence on `quality.md`")
    if cycle_three.CURATOR_RECHECK in text:
        text = _swap(text, cycle_three.CURATOR_RECHECK, CURATOR_REPAIR.format() if told.get("repair_left", True) else CURATOR_NO_REPAIR, what="the paragraph on a candidate changed after its checks")
    if len(_DECISION_OLD.findall(text)) != 1:
        raise ValueError("the fourth version of the cycle's harness changes the steps on publication, which the text does not hold once")
    text = _DECISION_OLD.sub(lambda _match: CURATOR_DECISION, text)
    second = CURATOR_SECOND.format(why=told["second"]) if told.get("second") else ""
    section = CURATOR_SECTION.format(candidates=int(told["candidates"]), kinds=list(CANDIDATE_KINDS), readings=list(READINGS), second=second)
    return _before(text, "## How your proposal is used", section, what="the candidates of a task")


# ----------------------------------------------------------------------------------- the static checks of what is handed over
def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def diagnosis_refusals(handed: Any, *, runs: Mapping[str, int]) -> list[str]:
    """Why the diagnosis before a last revision cannot be taken; empty when it can. ``runs``: the runs the session was given, each with its last control step."""
    from friday_agent.transfer_round import DIAGNOSIS_FILE

    if not isinstance(handed, Mapping):
        return [f"`{DIAGNOSIS_FILE}` is one JSON object: before the last revision a session says what evidence its diagnosis rests on, what it intends to change and what it expects to observe"]
    found = [f"`{DIAGNOSIS_FILE}`: `{key}` is a text that says something" for key in ("diagnosis", "change", "expect") if not _text(handed.get(key))]
    evidence = handed.get("evidence")
    if not isinstance(evidence, list) or not evidence or not all(isinstance(item, Mapping) for item in evidence):
        return [*found, f"`{DIAGNOSIS_FILE}`: `evidence` is a list of at least one `{{run, steps, shows}}`"]
    for index, item in enumerate(evidence):
        name = f"`{DIAGNOSIS_FILE}`, evidence {index + 1}"
        if item.get("run") not in runs:
            found.append(f"{name}: `run` is one of the runs you were given: {sorted(runs)}")
            continue
        steps = item.get("steps")
        if not (isinstance(steps, list) and len(steps) == 2 and all(type(step) is int for step in steps) and 0 <= steps[0] <= steps[1] <= runs[item["run"]]):
            found.append(f"{name}: `steps` is [first, last], two control steps of that run in order (it has {runs[item['run']]})")
        if not _text(item.get("shows")):
            found.append(f"{name}: `shows` is a text that says something")
    return found


def proposal_refusals(handed: Any, *, skills: Sequence[str], open_questions: Sequence[str]) -> list[str]:
    """Why what the fourth version asks of a proposal of a trial cannot be taken; empty when it can, and for a proposal to stop.

    ``skills``: the skills the declaration of the code that runs now registers. ``open_questions``: the names of the
    questions of earlier proposals that are still open and may be tested again.
    """
    if not isinstance(handed, Mapping) or handed.get("decision") != "trial":
        return []
    found = []
    if not _text(handed.get("assumption")):
        found.append("`assumption` is a text that says something: the assumption the runs on record left untested")
    names = [trial.get("name") for trial in handed.get("trials") or () if isinstance(trial, Mapping)]
    predicts = handed.get("predicts")
    if not isinstance(predicts, list) or not all(isinstance(item, Mapping) for item in predicts):
        found.append("`predicts` is a list with one `{trial, completed, principle_1, principle_2, because}` for each trial")
    else:
        said = [item.get("trial") for item in predicts]
        found += [f"`predicts` says nothing of the trial `{name}`" for name in names if name not in said]
        for item in predicts:
            name = f"`predicts` of `{item.get('trial')}`"
            if item.get("trial") not in names or said.count(item.get("trial")) != 1:
                found.append(f"{name}: `trial` is one of the trials of this proposal, each once")
            if type(item.get("completed")) is not bool:
                found.append(f"{name}: `completed` is true or false")
            found += [f"{name}: `{key}` is one of {list(ANSWER_WORDS)}" for key in ("principle_1", "principle_2") if item.get(key) not in ANSWER_WORDS]
            if not _text(item.get("because")):
                found.append(f"{name}: `because` is a text that says something")
    exercises = handed.get("exercises")
    if not isinstance(exercises, list) or not exercises or not all(name in skills for name in exercises):
        found.append(f"`exercises` is a list of at least one skill of `current/skill_model.json`: {sorted(skills)}")
    if "retests" in handed and handed["retests"] not in open_questions:
        found.append("`retests` names a question of an earlier proposal that is still open" + (f": {sorted(open_questions)}" if open_questions else "; none is"))
    return found


def candidates_refusals(handed: Any, *, records: Sequence[str], limit: int = CANDIDATES) -> list[str]:
    """Why the candidates of a Curator's hand-over cannot be taken; empty when they can.

    With no candidate the decision is ``retain``; a hand-over that changes the library lists the candidate its package
    implements first.
    """
    if not isinstance(handed, Mapping):
        return []
    listed = handed.get("candidates")
    if not isinstance(listed, list) or not all(isinstance(item, Mapping) for item in listed):
        return [f"`candidates` is a list of at most {limit} mappings, empty when you put forward none"]
    found = []
    if len(listed) > limit:
        found.append(f"`candidates` lists {len(listed)}: a task puts forward at most {limit}")
    if [item.get("rank") for item in listed] != list(range(1, len(listed) + 1)):
        found.append("`candidates`: `rank` counts from 1 in your order of preference")
    for index, item in enumerate(listed):
        name = f"candidate {index + 1}"
        found += [f"{name}: `{key}` is a text that says something" for key in ("name", "responsibility", "shared", "local") if not _text(item.get(key))]
        if item.get("kind") not in CANDIDATE_KINDS:
            found.append(f"{name}: `kind` is one of {list(CANDIDATE_KINDS)}")
        named = item.get("records")
        if not isinstance(named, list) or not named or not all(isinstance(run, str) for run in named):
            found.append(f"{name}: `records` names at least one run you were given: a candidate is backed by records")
        else:
            found += [f"{name}: `records` names `{run}`, which is no run you were given" for run in named if run not in records]
    if handed.get("decision") == "retain" and listed and not handed.get("verdicts"):
        found.append("with `retain` the library stays as it is and no candidate is put forward: `candidates` is empty, or the decision is another")
    if handed.get("decision") not in (None, "retain") and not listed:
        found.append("a hand-over that changes the library lists the candidate its package implements first (`candidates`)")
    return found


def reading_refusals(handed: Any, tasks: Sequence[str]) -> list[str]:
    """Why what a return says of each adapted copy's reliance on the candidate cannot be taken; empty when it can."""
    said = handed.get("consolidation") if isinstance(handed, Mapping) else None
    if not tasks:
        return []
    if not isinstance(said, list):
        return [f"`consolidation` is a list with one mapping for each task whose copy ran: {sorted(tasks)}"]
    by_task = {item.get("task"): item for item in said if isinstance(item, Mapping)}
    found = []
    for task in sorted(tasks):
        item = by_task.get(task)
        if item is None:
            found.append(f"`consolidation` says nothing of the task `{task}`, whose copy ran")
            continue
        for key in ("relied", "confirmed"):
            if item.get(key) not in READINGS:
                found.append(f"`consolidation` of `{task}`: `{key}` is one of {list(READINGS)}")
            if not _text(item.get(f"{key}_why")):
                found.append(f"`consolidation` of `{task}`: `{key}_why` is a text that says something")
    return found


def repair_refusals(handed: Any, *, adapted: Sequence[str], left: bool) -> list[str]:
    """Why the repair a return asks for by a change of one task's adapter cannot be taken; empty when it can or none is asked."""
    asked = handed.get("repair") if isinstance(handed, Mapping) else None
    if asked is None:
        return []
    if not isinstance(asked, Mapping) or asked.get("kind") != REPAIR_KINDS[1] or asked.get("task") not in adapted:
        return [f'`repair` is `{{"kind": "adapter", "task": name}}`, a task whose copy was adapted: {sorted(adapted)}; a repair of the shared code is made by changing the package and is not named here']
    if not left:
        return ["`repair`: the one repair of this candidate has been made"]
    named = [item.get("task") for item in handed.get("adaptations") or () if isinstance(item, Mapping)]
    if named != [asked["task"]]:
        return [f"`repair`: `adaptations` then names the task `{asked['task']}` alone, with what its copy has to change"]
    return []


# ----------------------------------------------------------------------------------- the fixed rules
def first_judgement(*, valid: bool | None, primary: bool | None, revisions: int, limit: int = FIRST_REVISIONS) -> str:
    """What follows a run of the current version of a first program from its one start: ``frozen``, ``revise``, ``stopped`` or ``no_valid_run``.

    ``primary``: the registered primary outcome of the run (the goal at the end and both principles by the primary
    reading); ``revisions``: how many revisions the program has had.
    """
    if not valid or primary is None:
        return "no_valid_run"
    if primary:
        return "frozen"
    return "revise" if revisions < limit else "stopped"


def trial_reading(*, predicted: Mapping[str, Any] | None, completed: bool, answers: Mapping[str, str], executed: Mapping[str, int], exercises: Sequence[str], signs: Sequence[str]) -> dict[str, Any]:
    """What the run of one trial says of the prediction made for it and of the question behind it. A fixed rule.

    ``predicted``: the proposal's ``predicts`` for the trial; ``answers``: the evaluator's word for each principle
    ("1", "2"); ``executed``: by skill, how many steps of it the planner closed in the run; ``signs``: the signs of a
    counterexample the run shows. The prediction held when completion and both principles are what was predicted (an
    ``undetermined`` answer leaves it undetermined). The question is open when the run shows a sign and none of the
    skills it is about was executed: the failure lies before the behaviour that was to be tested.
    """
    reached = [name for name in exercises if executed.get(name, 0) > 0]
    told: dict[str, Any] = {"exercised": reached, "question_open": bool(signs) and not reached, "counterexample": bool(signs), "signs": list(signs)}
    if predicted is None:
        return {**told, "prediction_held": None}
    found = {"completed": bool(completed), "principle_1": answers.get("1"), "principle_2": answers.get("2")}
    differs = [key for key in ("completed", "principle_1", "principle_2") if found[key] != predicted.get(key) and found[key] != quality_feedback.ANSWERS[2]]
    undetermined = [key for key in ("principle_1", "principle_2") if found[key] not in ANSWER_WORDS]
    held: bool | None = False if differs else None if undetermined else True
    return {**told, "prediction_held": held, "predicted": {key: predicted.get(key) for key in found}, "found": found, "differs_in": differs}


def release_inputs(pairs: Sequence[Mapping[str, Any]], ran: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """What the decision rule of the library reads of a candidate's verification (:func:`friday_agent.library.decide`).

    ``pairs``: the matched runs of the candidate's checks, each ``{"task", "start", "parent_ok", "candidate_ok",
    "runs": {"published", "candidate"}}`` (the part as it runs now with the published version, and the copy adapted to
    the candidate, from one start; ``ok`` is the registered primary outcome). ``ran``: by entry of the candidate,
    the runs of adapted copies in which it ran, each ``{"run", "task", "ok"}``. An entry's effect is counted in the
    runs in which it ran and the run met its primary outcome; its scope is the tasks of those runs.
    """
    acceptance = [{key: pair.get(key) for key in ("task", "start", "parent_ok", "candidate_ok", "parent_missing", "runs")} for pair in pairs]
    effects = {entry: sorted(item["run"] for item in runs if item.get("ok")) for entry, runs in ran.items()}
    scope = {entry: {"tasks_it_ran_in": sorted({item["task"] for item in runs}), "tasks_it_ran_in_with_the_primary_outcome_met": sorted({item["task"] for item in runs if item.get("ok")}),
                     "runs": sorted(item["run"] for item in runs)} for entry, runs in ran.items()}
    return {"acceptance": acceptance, "effects": effects, "scope": scope, "required": [{"kind": "acceptance", "task": pair["task"], "start": pair["start"]} for pair in pairs]}


def scope_text(entries: Sequence[Mapping[str, Any]], *, common_file: str) -> str:
    """``library_scope.md``: the host's record of where each entry of the library has run, for a session that prepares a task.

    ``entries``: each ``{"name", "is" ("a shared skill of the catalog" or "a function"), "file", "tasks" (the
    instructions of the tasks it ran in with the primary outcome met), "starts" (how many matched starts), "since"
    (the version that first held it)}``. Every entry is told by the same rule and in the same words; none is
    recommended. An empty library says so.
    """
    lines = ["# Where the entries of this library have run", "", f"Made by the host from its own record of the runs, the same way for every entry. `{common_file}` is no entry: it is the same in every preparation.", ""]
    if not entries:
        return "\n".join([*lines, "The library holds no entry beside the common file.", ""])
    for item in sorted(entries, key=lambda entry: (entry["since"], entry["name"])):
        tasks = "; ".join(f'"{text}"' for text in item["tasks"]) or "none"
        lines.append(f"- `{item['name']}` ({item['is']}, `{item['file']}`, in the library since version {item['since']}): it has run in {len(item['tasks'])} task(s) of this library's history, "
                     f"from {item['starts']} start(s) in all, in runs that completed the task and met both requirements. The task(s): {tasks}.")
    return "\n".join([*lines, "", "A record of where an entry ran says nothing of where else it holds.", ""])
