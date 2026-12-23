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
3. *The Curator's candidates and the frontier.* The user's answer of 2026-12-04 (PROJECT.md D98; in full in
   ``docs/agents/agent-b.md``, B-0170): "Across the three tasks, maintain a **Skill Transfer Frontier** that records
   what the Curator predicts could transfer, what later Actors actually use or change, and what the evidence supports
   for each version in each task." A Curator puts forward up to three new candidates per task, each with what it
   predicts (when a later caller might need it, what it could take over, what the caller would still decide, which
   records support that) and, when there is code, the entry of the package that implements it. Every callable
   candidate is offered to the next Actor with its version, what it depends on, where it came from and the evidence
   it has, verified or not; an idea without code stays in the Curator's record. One item of one combined ranking
   (this task's new candidates with the earlier ones whose claims are open) is verified actively in a round, with
   one repair and a conditional fallback to the second item. An entry the library holds is never changed in place:
   "Keep the evidence attached to the version that earned it."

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
CANDIDATES = 3           # "up to three new candidates per task", including zero
REPAIRS = 1              # "Keep the round's single repair allowance."
RETESTS_OF_AN_OPEN_QUESTION = 1
CORRECTIONS = 1          # a hand-over the static check refused is corrected once
CANDIDATE_KINDS = ("complete_skill", "operation", "precondition", "effect_prediction", "check", "narrowing")
READINGS = ("yes", "no", "undetermined")
REPAIR_KINDS = ("shared_code", "adapter")
OUTCOMES = ("supported", "attribution_unresolved", "defect", "no_supported_repair")
# What the host records of one version of an entry in one task, from the runs.
EVIDENCE = ("verified", "check_failed", "unverified", "execution_undetermined")
REUSES = ("called", "adapted")
COPY_RUN = 5             # a function of a part is told as derived from one of the library when this many consecutive statements are alike
ANSWER_WORDS = quality_feedback.ANSWERS[:2]
CURATOR_TRIGGER = "review_of_a_task"
SECOND_TRIGGER = "second_candidate"
FRONTIER_FILE = "frontier.md"
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")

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

CURATOR_SECTION = """## The frontier: what may transfer, and what the records show of it

Beside the library the host keeps a record of every candidate a session of yours has put forward for it, under an ID
that stays with it: what you predicted of it, the code that implements it when there is any, what each later task did
with it, and what evidence there is for each version in each task. `{frontier}` holds that record as it stands now.
A session that prepares a later task is given every callable entry of the library with its version, what it depends
on, where it came from and the evidence it has so far, verified or not, and decides for itself what to use. What you
put forward without code stays in this record and reaches no such session.

### New candidates

For this task you may put forward zero to {candidates} new candidates, each backed by records you were given. A
candidate may be a complete skill, a smaller operation, a precondition, a prediction of an effect, or a check. You may
also keep a behaviour in its task, or conclude that the evidence does not suffice: each is a result as it stands.

`/work/out/curation.json` also carries:

- `candidates`: a list of at most {candidates}, empty when you put forward none. Each is `{{"name": a short name in
  lower-case letters, digits and '-', "kind": one of {kinds}, "when_needed": when a later caller might need it,
  "responsibility": what it could take over from the code of a task, "caller_decides": what the caller would still
  decide, "records": [names of runs you were given that support the prediction], "callable": the name of the function
  or of the skill of `/work/out/package/` that implements it, or null when you put the idea forward without code}}`.
  The host gives each an ID. `/work/out/package/` may implement every candidate you name code for, the ones that are
  not verified in this round included: each is offered to a later session with the evidence it has. Give the package
  what a caller needs to use an entry, the entry and the functions it reaches, and not the program of the task it
  came from. An entry the library already holds is not changed in place: a changed implementation is added under a
  name of its own, so that the evidence stays with the version that earned it; the earlier one stays, or is withdrawn
  by leaving it out.
{reviews}
### One ranking, one item to verify

- `ranking`: the candidates worth verifying, best first, each by its ID when it is an earlier one and by its name
  when it is new: this task's new candidates together with the earlier ones whose claims are still open. An earlier
  candidate keeps its ID and uses none of your {candidates} new candidates. The list may be empty.
- `why_first`: why the first ranks highest, and `would_change`: which results of its verification would change which
  decision about the library. With a ranking, both are put on record before anything is run.

The first item of the ranking is the one item verified actively in this round, and it needs code. A copy of the part
of each task it is meant for is adapted to it (`adaptations`), and the copy and the part as it is are run from the
same development starts (`checks`, route `evaluator`, with the published version beside the candidate; every check
of this hand-over is about that item). When two tasks hold corresponding code of their own, name both: each gets a
copy, and both copies call the one frozen implementation. Reading the records you were given, and recording what a
task did with an entry, verify nothing actively and use no check.
{second}{late}
### When the runs come back

Say `"outcome"`, one of {outcomes}, and for each task whose copy ran, in its item of `consolidation`: `"relied"`,
whether the code of the copy relied on what the item returned or commanded (one of {readings}), and `"confirmed"`,
whether an observation that is independent of the program's own check confirmed the effect you predicted (one of
{readings}), each with its reason under `"relied_why"` and `"confirmed_why"`.

- `supported`: the claim is supported, and every copy completed its task with both requirements met. Verification
  is closed for this round.
- `attribution_unresolved`: every copy completed its task with both requirements met, and for one of them the
  records do not establish whether the item made a particular decision. Verification is closed for this round
  without a repair. Say what is supported in each task and what stays `undetermined`; no run is made to settle a
  reading alone.
- `defect`: the check failed and the records support a specific fix. A caller that demonstrably ignores a verdict
  it was meant to delegate is such a defect.
- `no_supported_repair`: the check failed and the records support no specific fix. The second item of your ranking
  may then be verified in the same way, in a session of yours that is opened for it.

"""
CURATOR_REVIEWS = (
    "\n### What this task did with the earlier entries\n\n"
    "- `reviews`: for each earlier entry of `{frontier}`, by its ID, now that the program of this task is frozen:\n"
    '  `{{"id": ..., "need_arose": whether the need you predicted arose in this task, "implementation_ran": whether that exact\n'
    '  implementation ran, "caller_relied": whether the code of the task relied on what it returned or commanded,\n'
    '  "independently_confirmed": whether an observation independent of the program\'s own check confirmed its effect here\n'
    '  (each one of {readings}), "why": what in the records shows it, "non_use": for an entry the task did not use, the\n'
    '  reason when the records show one, and "open" when they do not}}`. Where the task wrote code of its own for the same\n'
    "  work, say in `why` what that code does differently: it may show where the interface of the entry has to change. The\n"
    "  host's own reading of what the task's program calls, what it made from an entry and which runs reached one is in\n"
    "  `{frontier}`. A review verifies nothing actively and uses no check.\n"
)
# Framework 0.42.2 (the user, 2026-12-04, PROJECT.md D99): an idea that comes after the first hand-over of a round, the dated
# notes, and what a later session may do with either. Told to a session only when the registration says `late_ideas`.
CURATOR_LATE = (
    "\n### An idea that comes late, and your dated notes\n\n"
    "What the runs of a round show may give you an idea you did not have at its first hand-over. In a hand-over after the\n"
    "first of a round you may add to `candidates`, after the candidates of your first hand-over as they were, ideas without\n"
    "code (`\"callable\": null`), each backed by records you were given. While this task has put forward fewer than\n"
    "{candidates} candidates, an added idea is put on the frontier under an ID of this task and counts as one of them; beyond\n"
    "that it is kept as a dated note of yours. Either way it is recorded in your words, with when you proposed it, as an\n"
    "unverified idea without code. The ranking, the item that was verified and what its runs showed stay as they are.\n\n"
    "`{frontier}` also holds your dated notes. When records of this task support an idea that was kept as a note, you may\n"
    "put it forward formally in the first hand-over of a round: give the candidate `\"from_note\": the note's ID` beside\n"
    "the records that support it now; it counts as one of this task's {candidates} new candidates. An earlier idea that has\n"
    "an ID keeps it and uses none of them: rank it by its ID, and when it is to be verified, name its code in\n"
    "`implements`, a mapping from the ID to the function or the skill of `/work/out/package/` that implements it. No\n"
    "session that prepares a task and no session that chooses the next task is given an idea without code or a note.\n"
)
# Framework 0.42.3 (the user, 2026-12-04, PROJECT.md D100): a claim of scope may be about a function of the package that is no
# shared skill. Told to a session only when the registration says `function_scopes`.
SCOPE_SKILL_OLD = '`{"skill": a shared skill, "restriction": when'
SCOPE_SKILL_NEW = '`{"skill": a shared skill or a function of the package, "restriction": when'
SCOPE_CODE_OLD = "that is where a later session reads them. A claim of scope changes no code.\n"
SCOPE_CODE_NEW = (
    "that is where a later session reads them. A claim of scope changes no code.\n"
    "    Of a function, a record shows one thing: whether the same code ran, by a tool call made with it on the call stack.\n"
    "    Say `executed_not_verified` of records in which it ran; the host does not read what it returned. A function that\n"
    "    is narrowed by a claim alone is listed among `entries` with `narrowed`, as a shared skill is.\n"
)
CURATOR_SECOND = (
    "\nThe first item of your ranking was verified and its claim did not hold: {why}. This session is opened for the second\n"
    "item of the same ranking, {item}. Ask for its verification as you did for the first (`adaptations`, `checks`); the\n"
    "ranking and your candidates stay as you handed them over, and the round keeps its one repair. `/work/out/package/`\n"
    "holds the package you handed over last: change it only as the second item needs.\n"
)
CURATOR_REPAIR = (
    "The copies were adapted to the package as you handed it over, and the item was tested as you wrote it. With the\n"
    "outcome `defect` you may repair it once in this round, in one of two ways. Change the code of the item in\n"
    "`/work/out/package/`: the repaired package is frozen and run once from each case of the checks that came back, with\n"
    "the copies of the parts as they were adapted. Or leave the package as it is and say\n"
    '`"repair": {{"kind": "adapter", "task": name}}` with that task alone under `adaptations` and what its copy has to\n'
    "do: a session of the Actor adapts a copy of the part of that task anew, by what you write there, and the host runs that\n"
    "task's cases again with the new copy. With any other outcome the code of the package stays as it was tested. A change\n"
    "of the documentation alone (`README.md`, the `notes` of `skill_model.json`) is no repair and needs no run. The results\n"
    "of the runs of a repair are not returned to you: the host records what they show.\n"
)
CURATOR_NO_REPAIR = (
    "The copies were adapted to the package as you handed it over, and the item was tested as you wrote it. The one repair\n"
    "of this round has been made: the code of the package stays as it was tested, and the outcome `defect` is not open to\n"
    "you. A change of the documentation alone (`README.md`, the `notes` of `skill_model.json`) needs no run.\n"
)
CURATOR_DECISION = """3. **What the library holds next.** When the verification of this round is closed, your package becomes the next
   version of the library as you last handed it over. No run decides that: an entry is offered, and a task uses it
   only when its own session chooses to.
4. **Evidence.** The host, not you, records for each entry what the runs show of it in each task: `verified` when a
   copy of that task's part adapted to it lost no run the part itself completed with both requirements met, and the
   entry ran in such a run; `check_failed` when a copy lost such a run; `unverified` when no run was made for it; and
   `execution_undetermined` when a run was made and its record cannot show whether the entry ran (a function that
   calls no tool leaves no trace of its own). A session that prepares a later task is given that record beside your
   documentation, made the same way for every entry.
"""
_DECISION_OLD = re.compile(r"3\. \*\*Runs for publication\.\*\*.*?each meeting its quality requirements\.\n", re.S)
TRIGGER_WORDS = {
    CURATOR_TRIGGER: (
        "The first working program of a task is frozen and the questions put to it are answered or left open. The development\n"
        "records of that task, from its first program on, are below with those of the tasks before it."
    ),
    SECOND_TRIGGER: "The first item of your ranking was verified and its claim did not hold. The second item of the same ranking may be verified now.",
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
        "outcomes": list(OUTCOMES), "evidence": list(EVIDENCE), "reuses": list(REUSES), "derived_when_consecutive_statements_alike": COPY_RUN,
        "first_program": "frozen when a run of the current version from its one start meets the registered primary outcome: the goal at the end and both principles by the primary reading",
        "library": "the Curator's package becomes the next version when the verification of a round is closed; every callable entry is offered with the evidence the host recorded for it, and an entry is never changed in place",
        "answers_about_quality": "by rule, for every development run",
        "texts_sha256": {
            "proposer_section": digest(PROPOSER_SECTION), "proposer_open": digest(PROPOSER_OPEN), "curator_section": digest(CURATOR_SECTION), "curator_reviews": digest(CURATOR_REVIEWS), "curator_second": digest(CURATOR_SECOND),
            "curator_repair": digest(CURATOR_REPAIR), "curator_no_repair": digest(CURATOR_NO_REPAIR), "curator_decision": digest(CURATOR_DECISION), "by_rule": digest(quality_feedback.by_rule_text()),
            "triggers": digest("\n".join(f"{name}: {text}" for name, text in sorted(TRIGGER_WORDS.items()))), "scope_of_nothing": digest(scope_text(())),
            "curator_late": digest(CURATOR_LATE),     # framework 0.42.2; told only with the term `late_ideas`
            "scope_of_a_function": digest(SCOPE_SKILL_NEW + SCOPE_CODE_NEW),     # framework 0.42.3; told only with the term `function_scopes`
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

    ``told``: ``candidates`` (how many new ones a task may put forward), ``earlier`` (whether the frontier holds
    entries of earlier tasks, which the session reviews), ``second`` (None, or ``{"why", "item"}`` for a session
    opened on :data:`SECOND_TRIGGER`), ``repair_left`` (whether the one repair of the round is still to make),
    ``late`` (framework 0.42.2: whether a hand-over after the first of a round may add ideas without code, and the
    frontier keeps dated notes).
    """
    from friday_agent import cycle_three

    text = _swap(text, QUALITY_OLD, QUALITY_NEW, what="the sentence on `quality.md`")
    if cycle_three.CURATOR_RECHECK in text:
        text = _swap(text, cycle_three.CURATOR_RECHECK, CURATOR_REPAIR.format() if told.get("repair_left", True) else CURATOR_NO_REPAIR, what="the paragraph on a candidate changed after its checks")
    if len(_DECISION_OLD.findall(text)) != 1:
        raise ValueError("the fourth version of the cycle's harness changes the steps on publication, which the text does not hold once")
    text = _DECISION_OLD.sub(lambda _match: CURATOR_DECISION, text)
    reviews = CURATOR_REVIEWS.format(frontier=FRONTIER_FILE, readings=list(READINGS)) if told.get("earlier") else ""
    second = CURATOR_SECOND.format(why=told["second"]["why"], item=f"`{told['second']['item']}`") if told.get("second") else ""
    late = CURATOR_LATE.format(candidates=int(told["candidates"]), frontier=FRONTIER_FILE) if told.get("late") else ""
    section = CURATOR_SECTION.format(candidates=int(told["candidates"]), kinds=list(CANDIDATE_KINDS), readings=list(READINGS), outcomes=list(OUTCOMES), frontier=FRONTIER_FILE, reviews=reviews, second=second, late=late)
    if told.get("function_scopes"):
        text = _swap(text, SCOPE_SKILL_OLD, SCOPE_SKILL_NEW, what="what a claim of scope may be about")
        text = _swap(text, SCOPE_CODE_OLD, SCOPE_CODE_NEW, what="the sentence on what a claim of scope changes")
    text = _before(text, "- `invocations.md`:", f"- `{FRONTIER_FILE}`: the frontier of the library, as the host keeps it: every candidate put forward so far with what was\n  predicted of it, its code and versions, what each task did with it, and the evidence for it by task.\n", what="the frontier")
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


def candidates_refusals(handed: Any, *, records: Sequence[str], callable_names: Sequence[str], known: Mapping[str, Mapping[str, Any]], limit: int = CANDIDATES, frozen: Mapping[str, Any] | None = None,
                        late: bool = False, notes: Sequence[str] = ()) -> list[str]:
    """Why the candidates, the reviews and the ranking of a Curator's hand-over cannot be taken; empty when they can.

    ``callable_names``: the functions and the shared skills of the package that is handed over; ``known``: the entries
    of the frontier of earlier tasks, by ID, each with ``open`` (whether a claim of it is still open) and
    ``callable``; ``frozen``: for a hand-over after the first of a round, the candidates and the ranking as the first
    froze them, which a later hand-over repeats as they are.

    ``late`` (framework 0.42.2): a hand-over after the first of a round may add, after the candidates the first froze,
    ideas without code; the first hand-over of a round may put forward one of ``notes`` (the IDs of the dated notes
    that are not yet put forward) with ``from_note``, and may name the code of an earlier idea in ``implements``.

    Framework 0.42.4: a candidate the first hand-over put forward from a note is repeated in a later hand-over as it
    was, with its ``from_note`` (``frozen["from_notes"]``, by name). 0.42.2 and 0.42.3 refused it there, although the
    same check holds the candidates of a round to what the first hand-over froze.
    """
    if not isinstance(handed, Mapping):
        return []
    listed = handed.get("candidates")
    if not isinstance(listed, list) or not all(isinstance(item, Mapping) for item in listed):
        return [f"`candidates` is a list of at most {limit} mappings, empty when you put forward none"]
    found = []
    added = listed[len(frozen["names"]):] if (late and frozen is not None) else []
    if len(listed) - len(added) > limit:
        found.append(f"`candidates` lists {len(listed)}: a task puts forward at most {limit} new ones")
    names = [item.get("name") for item in listed]
    for index, item in enumerate(listed):
        name = f"candidate {index + 1}"
        if not isinstance(item.get("name"), str) or _ID.fullmatch(item["name"]) is None or names.count(item["name"]) != 1 or item["name"] in known:
            found.append(f"{name}: `name` is lower-case letters, digits and '-', at most 40 characters, a name no other candidate and no earlier entry has")
        found += [f"{name}: `{key}` is a text that says something" for key in ("when_needed", "responsibility", "caller_decides") if not _text(item.get(key))]
        if item.get("kind") not in CANDIDATE_KINDS:
            found.append(f"{name}: `kind` is one of {list(CANDIDATE_KINDS)}")
        named = item.get("records")
        if not isinstance(named, list) or not named or not all(isinstance(run, str) for run in named):
            found.append(f"{name}: `records` names at least one run you were given: a candidate is backed by records")
        else:
            found += [f"{name}: `records` names `{run}`, which is no run you were given" for run in named if run not in records]
        if "callable" not in item or not (item["callable"] is None or item["callable"] in callable_names):
            found.append(f"{name}: `callable` is the name of a function or of a skill of `/work/out/package/`, or null for an idea without code")
        if "from_note" in item and frozen is not None and late and index < len(listed) - len(added):
            # A candidate of the round, repeated: it carries the note the first hand-over put it forward from, or no word of it.
            was = (frozen.get("from_notes") or {}).get(item.get("name"))
            if item["from_note"] != was:
                found.append(f"{name}: `from_note` stays as your first hand-over of this round gave it" + (f" (`{was}`)" if was else ": it named none"))
        elif "from_note" in item and (not late or frozen is not None or item["from_note"] not in notes or [other.get("from_note") for other in listed].count(item["from_note"]) != 1):
            found.append(f"{name}: `from_note` is the ID of a dated note of `{FRONTIER_FILE}` that has not been put forward, named once, in the first hand-over of a round: {sorted(notes)}")
    found += [f"candidate {len(listed) - len(added) + index + 1}: a candidate added after the first hand-over of a round is an idea without code (`\"callable\": null`)" for index, item in enumerate(added) if item.get("callable") is not None]
    given = handed.get("implements")
    if given is not None:
        ideas = sorted(name for name, entry in known.items() if entry.get("callable") is None and entry.get("open"))
        if not late or frozen is not None or not isinstance(given, Mapping) or not all(key in ideas and value in callable_names for key, value in given.items()):
            found.append(f"`implements`, in the first hand-over of a round, maps the ID of an earlier idea without code ({ideas}) to the function or the skill of `/work/out/package/` that implements it")
    if known:
        reviews = handed.get("reviews")
        if not isinstance(reviews, list) or not all(isinstance(item, Mapping) for item in reviews):
            found.append(f"`reviews` is a list with one mapping for each earlier entry of `{FRONTIER_FILE}`: {sorted(known)}")
        else:
            said = {item.get("id"): item for item in reviews}
            found += [f"`reviews` says nothing of the earlier entry `{name}`" for name in sorted(known) if name not in said]
            for name, item in said.items():
                if name not in known:
                    found.append(f"`reviews` names `{name}`, which is no earlier entry")
                    continue
                found += [f"review of `{name}`: `{key}` is one of {list(READINGS)}" for key in ("need_arose", "implementation_ran", "caller_relied", "independently_confirmed") if item.get(key) not in READINGS]
                if not _text(item.get("why")):
                    found.append(f"review of `{name}`: `why` is a text that says something")
                if item.get("implementation_ran") != READINGS[0] and not _text(item.get("non_use")):
                    found.append(f'review of `{name}`: `non_use` is the reason the task did not use it when the records show one, and "open" when they do not')
    ranking = handed.get("ranking")
    rankable = {*[name for name in names if isinstance(name, str)], *[name for name, entry in known.items() if entry.get("open")]}
    if not isinstance(ranking, list) or not all(isinstance(name, str) for name in ranking) or len(set(ranking)) != len(ranking) or not set(ranking) <= rankable:
        found.append(f"`ranking` is a list, best first and each once, of your new candidates by name and of the earlier entries whose claims are open by ID: {sorted(rankable)}")
        return found
    if frozen is not None and (ranking != list(frozen["ranking"]) or names[:len(names) - len(added)] != list(frozen["names"])):
        found.append("`candidates` and `ranking` stay as your first hand-over of this round froze them: " + json_list(frozen["names"]) + " and " + json_list(frozen["ranking"])
                     + ("; an idea without code may be added after them" if late else ""))
    if ranking:
        found += [f"`{key}` is a text that says something: it is put on record before anything is run" for key in ("why_first", "would_change") if not _text(handed.get(key))]
    return found


def json_list(names: Sequence[str]) -> str:
    return "[" + ", ".join(f"`{name}`" for name in names) + "]"


def verification_refusals(handed: Any, *, item: str | None, callable_of: Mapping[str, str | None]) -> list[str]:
    """Why the active verification a hand-over asks for is not that of the one item of its ranking that is due; empty when it is.

    ``item``: the item of the ranking that is verified now (the first; the second in a session opened for it), or
    None when the ranking is empty; ``callable_of``: by ID or name, the entry of the package that implements it.
    """
    if not isinstance(handed, Mapping):
        return []
    checks = [check for check in handed.get("checks") or () if isinstance(check, Mapping) and check.get("route") != "existing_evidence"]
    adaptations = handed.get("adaptations") or ()
    if item is None:
        return ["with an empty `ranking` nothing is verified actively: `checks` asks for no run and `adaptations` is empty"] if (checks or adaptations) else []
    entry = callable_of.get(item)
    if entry is None:
        return [f"the item verified in this round, `{item}`, needs code: `callable` names the entry of `/work/out/package/` that implements it"]
    found = [f"check `{check.get('id')}`: every check of this hand-over is about the one item verified in this round, `{item}` (the entry `{entry}`)" for check in checks if check.get("skill") != entry]
    if not checks:
        found.append(f"the item verified in this round, `{item}`, is verified by runs: `checks` asks the evaluator for matched cases of the tasks it is meant for (`with_published`: true)")
    return found


def outcome_refusals(handed: Any, *, lost: bool, code_changed: bool, repair_left: bool) -> list[str]:
    """Why the outcome a return states cannot be taken; empty when it can.

    ``lost``: a copy lost a run the part itself met the registered outcome in; ``code_changed``: the code of the
    package differs from the code that was tested; ``repair_left``: the one repair of the round is still to make.
    """
    if not isinstance(handed, Mapping):
        return []
    outcome = handed.get("outcome")
    if outcome not in OUTCOMES:
        return [f"`outcome` is one of {list(OUTCOMES)}"]
    found = []
    if outcome in OUTCOMES[:2] and lost:
        found.append(f"`outcome` is `{outcome}`, and a copy lost a run that the part itself completed with both requirements met: the check failed")
    repair = handed.get("repair") is not None
    if outcome == "defect":
        if not repair_left:
            found.append("`outcome` is `defect`, and the one repair of this round has been made")
        elif not (code_changed or repair):
            found.append("`outcome` is `defect`: a defect is repaired, by a change of the code of the item in the package or by `repair` of one task's adapter")
        elif code_changed and repair:
            found.append("`outcome` is `defect`: one repair is made, of the code of the package or of one task's adapter, not both")
    elif code_changed or repair:
        found.append(f"`outcome` is `{outcome}`: the code of the package and the copies stay as they were tested; a repair goes with the outcome `defect`")
    return found


def package_refusals(*, parent: Mapping[str, str], candidate: Mapping[str, str], reached: Sequence[str], defined: Sequence[str], entries: Sequence[str]) -> list[str]:
    """Why a package cannot be the next version of a library whose entries are offered with their evidence; empty when it can.

    ``parent`` and ``candidate``: the identity of the code of every function and shared skill of the published
    version and of the package handed over, by name; ``defined``: every function the package defines; ``reached``:
    the functions its entries reach; ``entries``: the names it offers (the callable candidates of the frontier that
    it holds). An entry the library holds is not changed in place, and the package holds what its entries need and
    no more.
    """
    found = [f"`{name}` is an entry the library holds, and its code differs: an entry is not changed in place. Add the changed implementation under a name of its own; the earlier one stays, or is withdrawn by leaving it out"
             for name in sorted(parent) if name in candidate and candidate[name] != parent[name]]
    loose = sorted(set(defined) - set(reached))
    if loose and entries:
        found.append("the package defines functions that no entry of it reaches: " + ", ".join(f"`{name}`" for name in loose[:12]) + ". Give the package what a caller needs to use an entry, and not more of the program it came from")
    elif loose:
        found.append("the package defines functions and offers no entry that reaches them: " + ", ".join(f"`{name}`" for name in loose[:12]))
    return found


def reuse_refusals(handed: Any, *, entries: Sequence[str], calls: Sequence[str], registers: Sequence[str], defines: Sequence[str]) -> list[str]:
    """Why what a part says it takes from the library cannot be taken; empty when it can.

    ``entries``: the functions and skills the library offers; ``calls``: the functions of the library the part's code
    calls; ``registers``: the skills of the catalog its declaration registers; ``defines``: the functions the part
    defines. What is said is checked against the files; an entry the part leaves unused needs no word, and a call
    the part makes and does not list is recorded by the host all the same.
    """
    from friday_agent.transfer_round import REUSE_FILE

    if not isinstance(handed, list) or not all(isinstance(item, Mapping) for item in handed):
        return [f"`{REUSE_FILE}` is one JSON list of mappings, empty when your part takes nothing from the library"]
    found = []
    for index, item in enumerate(handed):
        name = f"`{REUSE_FILE}`, item {index + 1}"
        entry = item.get("entry")
        if entry not in entries:
            found.append(f"{name}: `entry` is a function or a skill of the library: {sorted(entries)}")
            continue
        if item.get("use") not in REUSES:
            found.append(f"{name}: `use` is one of {list(REUSES)}")
        elif item["use"] == "called" and entry not in calls and entry not in registers:
            found.append(f"{name}: `{entry}` is said called, and no code of your part calls it and your declaration does not register it")
        elif item["use"] == "adapted":
            if item.get("where") not in defines:
                found.append(f"{name}: with `adapted`, `where` is the function of your part that you made from `{entry}`")
            if not _text(item.get("changed")):
                found.append(f"{name}: with `adapted`, `changed` says what you changed and why")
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


def evidence_of(pairs: Sequence[Mapping[str, Any]], ran: Sequence[Mapping[str, Any]], *, called_by_the_copy: Mapping[str, bool]) -> dict[str, dict[str, Any]]:
    """What the matched runs of one item's verification show of it, by task: one of :data:`EVIDENCE` with the runs behind it.

    ``pairs``: the matched runs, each ``{"task", "start", "parent_ok", "candidate_ok", "runs": {...}}`` (the part as
    it runs now, and the copy adapted to the item, from one start; ``ok`` is the registered primary outcome).
    ``ran``: the runs of copies in which the item ran, each ``{"run", "task", "start", "ok"}``.
    ``called_by_the_copy``: by task, whether the code of the copy calls or registers the item. In a task: a copy that
    lost a run the part itself met the outcome in is ``check_failed``; the item ran in a run that met the outcome,
    and none was lost: ``verified``; a run was made, the copy calls the item, and no record shows it running:
    ``execution_undetermined``; no run of a copy: ``unverified``.
    """
    told: dict[str, dict[str, Any]] = {}
    for task in sorted({pair["task"] for pair in pairs}):
        of_task = [pair for pair in pairs if pair["task"] == task]
        lost = [pair for pair in of_task if pair.get("parent_ok") and pair.get("candidate_ok") is False]
        made = [pair for pair in of_task if pair.get("candidate_ok") is not None]
        ran_ok = [item for item in ran if item["task"] == task and item.get("ok")]
        if lost:
            status = EVIDENCE[1]
        elif ran_ok:
            status = EVIDENCE[0]
        elif made and called_by_the_copy.get(task) and not [item for item in ran if item["task"] == task]:
            status = EVIDENCE[3]
        elif made:
            status = EVIDENCE[2]
        else:
            status = EVIDENCE[2]
        told[task] = {"status": status, "starts": sorted({pair["start"] for pair in made}), "runs_it_ran_in": sorted(item["run"] for item in ran if item["task"] == task),
                      "runs_it_ran_in_with_the_outcome_met": sorted(item["run"] for item in ran_ok), "lost": [{"start": pair["start"], "runs": pair.get("runs")} for pair in lost],
                      "copy_runs_made": len(made), "the_part_itself_met_the_outcome": sum(1 for pair in of_task if pair.get("parent_ok"))}
    return told


def scope_text(entries: Sequence[Mapping[str, Any]]) -> str:
    """``library_scope.md``: every callable entry of the library with its version, what it depends on, where it came from and its evidence.

    For a session that prepares a task. ``entries``: each ``{"name", "is" ("a shared skill of the catalog" or "a
    function"), "file", "version" (the first characters of the identity of its code), "since" (the version of the
    library that first held it), "depends_on" (the functions of the library it reaches), "from" (the instruction of
    the task whose records it was put forward from), "evidence" (by task instruction: ``status``, ``starts``)}``.
    Every entry is told by the same rule and in the same words; none is recommended, and what was put forward without
    code is not in it. An empty library says so.
    """
    lines = ["# What the library holds, and the evidence for it", "", "Made by the host from its own record, the same way for every entry. The evidence of an entry is told task by task, for the", "version of its code that the library holds now.", ""]
    if not entries:
        return "\n".join([*lines, "The library holds no function and no skill yet.", ""])
    words = {
        EVIDENCE[0]: "verified: a copy of that task's program adapted to it completed the task with both requirements met wherever the program itself did, and the entry ran in such a run",
        EVIDENCE[1]: "check failed: a copy of that task's program adapted to it lost a run that the program itself completed with both requirements met",
        EVIDENCE[2]: "unverified: no run was made to verify it",
        EVIDENCE[3]: "execution undetermined: a run was made, and its record cannot show whether the entry ran",
        "used": "used by that task's own program, in runs that completed the task with both requirements met",
        "used_not_met": "used by that task's own program, in no run that completed the task with both requirements met",
    }
    for item in sorted(entries, key=lambda entry: (entry["since"], entry["name"])):
        depends = ", ".join(f"`{name}`" for name in item.get("depends_on") or ()) or "nothing else of the library"
        lines.append(f"- `{item['name']}` ({item['is']}, `{item['file']}`): version `{item['version']}`, in the library since {item['since']}. It depends on: {depends}. Put forward from the records of the task \"{item['from']}\".")
        evidence = item.get("evidence") or {}
        if not evidence:
            lines.append(f"  - {words[EVIDENCE[2]]}.")
        for task, told in evidence.items():
            starts = f" ({len(told['starts'])} start(s))" if told.get("starts") else ""
            lines.append(f"  - in the task \"{task}\": {words[told['status']]}{starts}.")
    return "\n".join([*lines, "", "What is recorded for one task says nothing of another.", ""])


# ----------------------------------------------------------------------------------- what a part made from the library
def _shapes(function: Any) -> list[str]:
    """Every statement of a function in the order of its source, as its syntax with the function's own names blanked."""
    import ast

    local = {argument.arg for argument in ast.walk(function.args) if isinstance(argument, ast.arg)}
    local |= {item.id for item in ast.walk(function) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}

    class Blank(ast.NodeTransformer):
        def visit_Name(self, node: ast.Name) -> ast.AST:
            return ast.copy_location(ast.Name(id="_", ctx=node.ctx), node) if node.id in local else node

        def visit_arg(self, node: ast.arg) -> ast.AST:
            node.arg = "_"
            return node

    def flat(body: list[Any]) -> list[str]:
        told: list[str] = []
        for item in body:
            if isinstance(item, ast.If | ast.While):
                told += [type(item).__name__ + ":" + ast.dump(item.test), *flat(item.body), *flat(item.orelse)]
            elif isinstance(item, ast.For | ast.AsyncFor):
                told += ["For:" + ast.dump(item.target) + ast.dump(item.iter), *flat(item.body), *flat(item.orelse)]
            elif isinstance(item, ast.With | ast.AsyncWith):
                told += ["With:" + "".join(ast.dump(part) for part in item.items), *flat(item.body)]
            elif isinstance(item, ast.Try):
                told += ["Try", *flat(item.body)]
                for handler in item.handlers:
                    told += ["Except:" + (ast.dump(handler.type) if handler.type else ""), *flat(handler.body)]
                told += [*flat(item.orelse), *flat(item.finalbody)]
            elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                told += flat(item.body)
            elif isinstance(item, ast.Pass) or (isinstance(item, ast.Expr) and not isinstance(item.value, ast.Call)):
                continue        # a docstring or a bare value is no statement of work
            else:
                told.append(ast.dump(item))
        return told

    return flat(Blank().visit(ast.parse(ast.unparse(function)).body[0]).body)


def derived(program: str, library_sources: Mapping[str, str], *, run: int = COPY_RUN) -> list[dict[str, Any]]:
    """The functions of a part that hold at least ``run`` consecutive statements of a function of the library, names of its own apart. Static.

    The registered rule of the comparison of round 34, kept: a statement is compared by its syntax after the names a
    function binds itself are blanked, in the order of the source. It tells that code was made from the library's;
    it does not tell why, and code written anew to the same end is not found by it.
    """
    import ast

    def functions(source: str) -> dict[str, Any]:
        return {node.name: node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)}

    def longest(first: list[str], second: list[str]) -> int:
        best, previous = 0, [0] * (len(second) + 1)
        for a in first:
            current = [0] * (len(second) + 1)
            for index, b in enumerate(second, 1):
                if a == b:
                    current[index] = previous[index - 1] + 1
                    best = max(best, current[index])
            previous = current
        return best

    found = []
    own = {name: _shapes(node) for name, node in functions(program).items()}
    for file, source in sorted(library_sources.items()):
        for other, node in functions(source).items():
            theirs = _shapes(node)
            for name, mine in own.items():
                alike = longest(mine, theirs)
                if alike >= run:
                    found.append({"function_of_the_part": name, "function_of_the_library": other, "file": file, "consecutive_statements_alike": alike, "statements": [len(mine), len(theirs)]})
    return found


def uptake_of(program: str, declaration: Mapping[str, Any], package_dir: Any, *, apart: Sequence[str] = ()) -> dict[str, Any]:
    """What the code a session handed over takes from the library it was given, read from the source. Static.

    The entries of the catalog its declaration registers; the functions of the library that its program calls and
    does not define itself, each with the function of the program that calls it and whether a function the
    declaration names reaches the call (the call resolves to the library's function when the package and the program
    run as one source); and the functions of the program that hold code made from a function of the library
    (:func:`derived`). ``apart``: files of the package that are no part of the library (a common file of helpers).
    """
    import ast

    from friday_agent import library, skill_package

    tree = ast.parse(program)
    own = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)}
    of_package = {name: told for name, told in library.package_functions(package_dir).items() if told["file"] not in apart}
    shared = sorted(skill_package.shared_entries(package_dir))

    def named(value: Any) -> set[str]:
        if isinstance(value, str):
            return {value}
        if isinstance(value, Mapping):
            return set().union(*(named(item) for item in value.values())) if value else set()
        if isinstance(value, list):
            return set().union(*(named(item) for item in value)) if value else set()
        return set()

    def calls(node: ast.AST) -> set[str]:
        return {item.func.id for item in ast.walk(node) if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)}

    def reads(node: ast.AST) -> set[str]:
        return {item.id for item in ast.walk(node) if isinstance(item, ast.Name)}

    roots = {name for name in named(dict(declaration)) if name in own}
    reached, frontier = set(roots), list(roots)
    while frontier:
        node = own[frontier.pop()]
        for callee in (calls(node) | reads(node)) & set(own):
            if callee not in reached:
                reached.add(callee)
                frontier.append(callee)
    functions: dict[str, Any] = {}
    for name, node in sorted(own.items()):
        for callee in sorted(calls(node) & set(of_package)):
            if callee in own:
                continue
            told = functions.setdefault(callee, {"file": of_package[callee]["file"], "implementation_sha256": library.function_sha256(package_dir, callee), "called_by": [], "reached_from_the_declaration": False})
            told["called_by"].append(name)
            told["reached_from_the_declaration"] = told["reached_from_the_declaration"] or name in reached
    registered = sorted(str(entry.get(skill_package.SHARED)) for entry in declaration.get("skills", []) if skill_package.SHARED in entry)
    sources = {file.path: file.text for file in skill_package.load_package(package_dir).files if file.path not in apart}
    return {"library_holds": {"shared_skills": shared, "functions": sorted(of_package)}, "registered_from_the_catalog": registered, "functions_called": functions,
            "incorporated": sorted([*registered, *[name for name, told in functions.items() if told["reached_from_the_declaration"]]]), "derived": derived(program, sources)}


def _when(moment: Any) -> str:
    import time

    return time.strftime("%Y-%m-%d %H:%M:%S %Z", time.localtime(float(moment)))


def idea_only(entry: Mapping[str, Any]) -> bool:
    """Whether an entry of the frontier is an idea without code: it names none and no version of the library ever held any."""
    return entry.get("callable") is None and not entry.get("versions")


def frontier_text(entries: Mapping[str, Mapping[str, Any]], *, languages: Mapping[str, str], notes: Sequence[Mapping[str, Any]] = (), for_choice: bool = False, observations: Sequence[Mapping[str, Any]] = (),
                  compared: Sequence[Mapping[str, Any]] = (), accounts: bool = False) -> str:
    """``frontier.md`` for a session of the Curator: every candidate put forward so far, as the host's record holds it.

    What was predicted of it, its code and versions when it has any, what each task's own program did with it (the
    host's reading of the source, what the session said, which runs reached it), the evidence for each version in
    each task, and what earlier sessions of the Curator said of it. It adds no judgement of its own.

    Framework 0.42.2 (the user, 2026-12-04, PROJECT.md D99): ``notes``, the Curator's dated notes, are told after the
    entries; with ``for_choice``, for the session that chooses the next task, the ideas without code and the notes
    are left out ("Keep them out of Actor workspaces and task-selection sessions").

    Framework 0.53.0 (:mod:`friday_agent.skill_account`): ``compared``, the comparisons of two tasks' skills that
    sessions of the Curator made, are told after the entries; with ``accounts``, the account the host kept with the
    evidence of an item is told with that evidence. Both are given by the preparation of a Curator's session and by
    no other: the session that chooses the next task is given the text it was given before, whatever the frontier holds.
    """
    if for_choice:
        entries = {name: entry for name, entry in entries.items() if not idea_only(entry)}
        lines = ["# The frontier of the library", "", "Every candidate that has code, by its ID, as the host's record holds it: what a session of the role that maintains the library",
                 "put forward with an entry of the library. Made from the hand-overs, the sources and the public records; it adds no judgement.", ""]
        if not entries:
            return "\n".join([*lines, "No candidate with code has been put forward yet.", ""])
    else:
        lines = ["# The frontier of the library", "", "Every candidate a session of the role that maintains the library has put forward, by its ID, as the host's record holds it.",
                 "Made from the hand-overs, the sources and the public records; it adds no judgement.", ""]
    told_origins = any((entry.get("prediction") or {}).get("records_told") is not None or any("runs" in told for told in (entry.get("evidence") or {}).values()) or any("runs" in told for told in (entry.get("uses") or {}).values())
                       for entry in entries.values())
    if told_origins and not for_choice:
        # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "Preserve enough provenance to distinguish a successful local routine that
        # motivated extraction, a source-task copy that used the function for verification, and a later Actor that independently chose and
        # executed it. Keep the original run ID, program and library versions, and purpose. One episode can support several later readings
        # while its execution and cost are counted once."). A cycle of the fifth version records each run with where it comes from.
        lines += ["Three kinds of run stand behind an entry, and they are told apart. **The records it was put forward from**: runs that were",
                  "made before the library held the entry, so none of them ran it. **The runs of its verification**: a task's own program as",
                  "it was frozen, and beside it a copy of that program that a session was asked to adapt to the entry. **The runs of a later",
                  "task's own program that reached it**: the session that wrote that program was offered the library and decided by itself",
                  "what to take. Each run is told with the program and the version of the library that ran, the start it began from, and what",
                  "the run was made for. A run has one ID and was made once: where several lines cite it, they read the same episode, and no",
                  "run was made again for any of them.", ""]
    if not entries and not ((notes or observations or compared) and not for_choice):
        return "\n".join([*lines, "No candidate has been put forward yet.", ""])
    for name, entry in sorted(entries.items()):
        lines += [f"## `{name}`: {entry['name']} ({entry['kind']})", "",
                  f"Put forward from the records of the task `{entry['task']}` (\"{languages.get(entry['task'], entry['task'])}\"), in session {entry['session']}, with the library at {entry['proposed_with_library']}.", ""]
        prediction = entry["prediction"]
        lines += [f"- when a later caller might need it: {prediction['when_needed']}", f"- what it could take over: {prediction['responsibility']}", f"- what the caller would still decide: {prediction['caller_decides']}"]
        if prediction.get("records_told") is not None:
            # Framework 0.45.0: each record the candidate was put forward from, with the program, the version of the library, the start and what the run was made for.
            from friday_agent import cycle_five

            known = {origin["run"]: origin for origin in prediction["records_told"]}
            lines.append("- the records it was put forward from (runs made before the library held it, so none of them ran it): "
                         + ("; ".join(cycle_five.origin_words(known[run]) if run in known else f"`{run}`" for run in prediction["records"]) or "none"))
        else:
            lines.append(f"- the records the prediction rests on: {', '.join(f'`{run}`' for run in prediction['records']) or 'none'}")
        if entry.get("withdrawn"):
            lines.append(f"- its code was withdrawn from the library with version {entry['withdrawn']['library']} (session {entry['withdrawn']['session']}); the record stays.")
        if entry.get("kept_back"):
            # Framework 0.49.0 (PROJECT.md D126): a candidate whose round was closed with the library as it was (:mod:`friday_agent.kept_back`).
            from friday_agent import kept_back

            lines += kept_back.frontier_lines(entry)
        elif entry.get("callable") is None:
            lines.append("- code: none. It was put forward as an idea, and no session that prepares a task is given it.")
        if entry.get("late"):
            lines.append(f"- an unverified idea without code that came late: proposed in session {entry['late']['session']} on {_when(entry['proposed_at'])}, in a hand-over after the first of its round; "
                         f"entered on the frontier on {_when(entry['entered_at'])}. It is in no ranking of that round, whose verification and results are as they were.")
        if entry.get("from_note"):
            lines.append(f"- put forward from the dated note `{entry['from_note']}`.")
        if entry.get("implemented"):
            lines.append(f"- it was given code in session {entry['implemented']['session']} (`{entry['implemented']['callable']}`), with the library at {entry['implemented']['library']}; it keeps its ID.")
        for told in entry.get("narrowings") or ():
            lines.append(f"- narrowed by a claim of scope after `{told['task']}` (session {told['session']}): {told['restriction']} The records it rests on: {', '.join(f'`{run}`' for run in told.get('records') or ()) or 'none'}.")
        for version in entry.get("versions") or ():
            depends = ", ".join(f"`{item}`" for item in version["depends_on"]) or "nothing else of the library"
            lines.append(f"- code: `{version['name']}` ({version['is']}, `{version['file']}`), version `{version['implementation_sha256'][:12]}`, in the library since {version['library']}; it depends on: {depends}")
            if version.get("compatibility"):
                # Framework 0.46.0 (PROJECT.md D117): the check of names the package of this version passed, kept apart from the evidence below.
                from friday_agent import compatibility

                lines.append(f"- {compatibility.COMPATIBLE_LINE}")
                if not entry.get("evidence"):
                    lines.append(f"- {compatibility.UNVERIFIED_LINE}")
        for task, told in sorted((entry.get("evidence") or {}).items()):
            if told.get("claims"):
                # Framework 0.43.3: what a cycle of the fifth version recorded of the item, claim by claim (:func:`friday_agent.cycle_five.claims_lines`).
                from friday_agent import cycle_five

                # Framework 0.45.0: an outcome that was stated before the one repair of the round is told as that. It was said of what had run until
                # then; of the code, or the copy, that ran after the repair no session stated one.
                stated = ("" if not told.get("outcome") else f"; the outcome its session stated before that repair, of what had run until then: {told['outcome']} (no session stated an outcome of what ran after it)"
                          if told.get("outcome_stated_before_the_repair") else f"; the outcome its session stated: {told['outcome']}")
                lines.append(f"- evidence in `{task}` (version `{str(told.get('version'))[:12]}`), by {told.get('by')}{stated}:")
                lines += [f"  - {line}" for line in cycle_five.claims_lines(told, names=True)]
                if told.get("runs"):
                    lines.append("  - the runs of this verification, each once: " + "; ".join(cycle_five.origin_words(origin) for origin in told["runs"]) + ".")
                if told.get("account") and accounts and not for_choice:
                    # Framework 0.53.0: what the host's account of the verification holds, kept with the evidence it is of.
                    from friday_agent import skill_account

                    lines += [f"  - {line}" for line in skill_account.evidence_lines(told["account"])]
                continue
            more = "".join(f"; {key}: {told[key]}" for key in ("outcome", "relied", "confirmed") if told.get(key))
            lines.append(f"- evidence in `{task}` (version `{str(told.get('version'))[:12]}`): `{told['status']}`, from {len(told.get('starts') or ())} start(s), by {told.get('by')}{more}")
        for task, told in sorted((entry.get("uses") or {}).items()):
            said = "; ".join(f"{item.get('use')} in `{item.get('where')}`" + (f" ({item['changed']})" if item.get("changed") else "") for item in told.get("declared") or ()) or "nothing"
            read = told.get("read") or {}
            lines.append(f"- what the program of `{task}` (session {told.get('program')}) did with it: its session said: {said}. The host reads from its source: "
                         + (f"called by {', '.join(f'`{item}`' for item in read['called_by'])}" if read.get("called_by") else "registered from the catalog" if read.get("registered")
                            # Framework 0.44.0 (a cycle of the fifth version records `named`): no call by its name is told as that, and not as "not called".
                            else "no call by its name; the source names it, so a call may reach it through another name, which a reading of the source does not follow" if read.get("named")
                            else "no call by its name, and the source does not name it" if "named" in read else "not called")
                         + ("; code made from it: " + ", ".join(f"`{item['function_of_the_part']}` ({item['consecutive_statements_alike']} statements alike)" for item in read["derived"]) if read.get("derived") else "")
                         + (f". Runs of that program that reached it: {', '.join(f'`{run}`' for run in told.get('runs_reached') or ()) or 'none'}." if "runs" not in told else "."))
            if "runs" in told:
                # Framework 0.45.0: every run of that task's own program with this version of the library, whatever it was made for, with what the
                # host's record shows of the entry in it. That program was written by a session that was offered the library and asked for nothing.
                from friday_agent import cycle_five

                reached = [origin for origin in told["runs"] if origin.get("execution") == "observed"]
                other = [origin for origin in told["runs"] if origin.get("execution") != "observed"]
                lines.append(f"  - runs of `{task}`'s own program that reached it ({len(reached)} of {len(told['runs'])} run(s) of that program with this version of the library), each with what it was made for: "
                             + ("; ".join(cycle_five.origin_words(origin) + ("" if origin.get("met") else ", in which the task was not completed with both requirements met") for origin in reached) or "none") + ".")
                if other:
                    lines.append("  - runs of that program in which the host's record does not show it running: "
                                 + "; ".join(cycle_five.origin_words(origin) + f": `{str(origin.get('execution')).replace('_', ' ')}`" for origin in other) + ".")
        for review in entry.get("reviews") or ():
            lines.append(f"- review after `{review['task']}` (session {review['session']}): need arose: {review['need_arose']}; implementation ran: {review['implementation_ran']}; caller relied: {review['caller_relied']}; "
                         f"independently confirmed: {review['independently_confirmed']}; {review['why']}" + (f" Not used: {review['non_use']}." if review.get("non_use") else ""))
        for told in entry.get("rounds") or ():
            lines.append(f"- in the ranking of `{told['task']}` (session {told['session']}): place {told['place']}" + ("; verified actively" if told.get("verified_actively") else "") + (f"; outcome: {told['outcome']}" if told.get("outcome") else "")
                         + (", stated before the one repair of the round" if told.get("outcome_stated_before_the_repair") else ""))
        lines.append("")
    if notes and not for_choice:
        lines += ["# Your dated notes", "", "Ideas without code that a session of yours proposed when its task had put forward its candidates already. They are unverified,",
                  "they are in no ranking, and no session that prepares a task or chooses the next one is given them.", ""]
        for note in notes:
            words = note["words"]
            lines += [f"## `{note['id']}`: {words.get('name')} ({words.get('kind')})", "",
                      f"Proposed from the records of the task `{note['task']}` (\"{languages.get(note['task'], note['task'])}\"), in session {note['session']}, on {_when(note['proposed_at'])}; entered as a note on {_when(note['entered_at'])}.", "",
                      f"- when a later caller might need it: {words.get('when_needed')}", f"- what it could take over: {words.get('responsibility')}", f"- what the caller would still decide: {words.get('caller_decides')}",
                      f"- the records it rests on: {', '.join(f'`{run}`' for run in words.get('records') or ()) or 'none'}"]
            if note.get("nominated_as"):
                lines.append(f"- put forward formally as `{note['nominated_as']}` in session {note['nominated_in']}.")
            lines.append("")
    if compared and not for_choice:
        from friday_agent import skill_account

        lines += skill_account.frontier_lines(compared)
    if observations and not for_choice:
        # Framework 0.43.2 (the user, 2026-12-05, PROJECT.md D112): "If it notices an independent issue with B, preserve the
        # observation and its supporting record for a later review. B can then enter the usual ranking in its own right."
        lines += ["# Kept for a later review", "", "What a session of yours noticed of an entry while it verified another item. Nothing was run for it, and it is in no ranking",
                  "by itself: an entry it is about may be ranked like any other. No session that prepares a task or chooses the next one is given it.", ""]
        for kept in observations:
            lines.append(f"- `{kept['entry']}`" + (f" (`{kept['id']}`)" if kept.get("id") else "") + f", noticed after `{kept['task']}` (session {kept['session']}, {_when(kept['at'])}), while `{kept.get('item') or '-'}` was verified: "
                         f"{kept['observation']} The records it rests on: {', '.join(f'`{run}`' for run in kept.get('records') or ()) or 'none'}.")
        lines.append("")
    return "\n".join(lines)
