"""One learning cycle of three offline roles (framework 0.30.0, revised in 0.31.0): the Proposer, the Actor and the Curator.

The user's instruction of 2026-11-25 (PROJECT.md D70) and the design it names
(docs/research/2026-11-25-friday-proposer-actor-curator-design.md). Three decisions, one for each role, all made
between episodes: which development trial is worth running next (the Proposer), how the experience of the task
changes what runs (the Actor), and what merits sharing among tasks (the Curator). An episode runs a frozen snapshot
and calls no model. The host checks every hand-over, runs every trial, and alone publishes a version of the library
(:mod:`friday_agent.library`).

What is new here is small, because the Actor's side exists: its sessions, its workspaces, the public records it is
handed, the static checks and the freeze (:mod:`friday_agent.development`, :mod:`friday_agent.transfer_round`). This
module adds

- the **scene operations** a Proposer may ask for, as a text for the role and as checks on the host (the host's
  simulator realises one through the small interface :class:`World`; nothing of the simulator's names reaches a role);
- the **Proposer**: its texts, its workspace, and the checks of its ``proposal.json`` (a proposal can be refused);
- the **Curator**: its texts, its workspace, and the checks of its ``curation.json`` and candidate package;
- the **hand-off rules**: what of a trial reaches the Actor (the public record under a neutral name, and nothing of
  the Proposer's question, explanations or expectations), and a scan of a workspace for what must not be in it;
- the **triggers and the stopping rules** as one fixed function (:func:`next_step`), and the host's **record of the
  cycle** (who chose each trial, on which evidence each change rests, and every researcher input);
- a **record of the frozen harness** of the three roles (:func:`harness_record`).

Mechanisms taken from work that was read for this (recorded in the README of the framework): a per-decision record
of what the evidence covers and what was picked (ASPIRE's coordinator), the target given as a direction while the
proposer's reasoning stays out of the solver's hand-off (RSIAgent), admission of a shared entry by checks the
proposer of the entry does not run, and "validated" against "candidate" as release labels (CoEvoSkills, ASPIRE).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
import re
import shutil
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

from friday_agent import FRAMEWORK_VERSION, library, shared_calls, side_by_side, skill_package

PROPOSAL_FILE = "proposal.json"
CURATION_FILE = "curation.json"
ROLES = ("proposer", "actor", "curator")
PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""
# Framework 0.38.0 (the user's instruction of 2026-12-02 13:42 CST, PROJECT.md D93): a session of the Curator that continues
# from a hand-over of an earlier session is asked one question by the user and answers it in its own words before it opens
# the task. The form of the hand-over is in the workspace all the while (one prompt opens a session): the order is asked
# for here, and the session's own stream shows whether it was kept.
CONTINUATION_PROMPT = """Read /work/question.md first and do what it asks before you open /work/task.md.
Then read /work/task.md and follow it. The files they name are in /work.
When /work/out holds what the task asks for, stop.
"""
QUESTION_FILE = "question.md"
ANSWER_FILE = "answer.md"
OBSERVATIONS_FILE = "observations.md"  # framework 0.39.0, below `verification/`: what the host established independently about the runs that come back
# The user's question, word for word (2026-12-02 13:42 CST).
CONTINUATION_QUESTION = (
    "Given the evidence available to you and the opportunity to test an idea in two source tasks, what, if anything, would you take "
    "forward for verification? Identify the tasks, describe what you would test, and give your reason. If you would keep the behavior "
    "local, explain why."
)
PROPOSER_SYSTEM = (
    "You are the Proposer of Friday, a robot manipulation agent. You work between episodes: you read the public "
    "records of finished episodes and decide which development trial, if any, is worth running next. You write no "
    "code and change no skill. You have file tools only and cannot run code. Everything you may use is in /work; "
    "what you hand over goes to /work/out."
)
CURATOR_SYSTEM = (
    "You are the Curator of Friday, a robot manipulation agent. You work between episodes: you read the public "
    "records of several tasks and maintain the skill library those tasks share. You have file tools only and cannot "
    "run code. Everything you may use is in /work; what you hand over goes to /work/out."
)
# The user's words on what a Proposer may decide (PROJECT.md D70, decision 2) and on what a Curator may propose.
PROPOSER_CHOICES = "A harder case, a simpler control, or stopping can all be reasonable choices."
# Framework 0.32.0 (the user's decision of 2026-11-26, PROJECT.md D73): "During development, let the Proposer compare the
# published library's documented scope with what the Actor registered and what the task planner selected. If public
# evidence suggests an overlooked capability could affect quality or cost, it may propose a bounded trial. Skipping a
# skill can be the right decision, so non-use alone is insufficient. The Actor receives the permitted execution evidence
# and diagnoses it independently." The two sentences that say what the Proposer may do are quoted to it as they are.
SCOPE_QUOTED = (
    "If public evidence suggests an overlooked capability could affect quality or cost, it may propose a bounded trial.",
    "Skipping a skill can be the right decision, so non-use alone is insufficient.",
)
SCOPE_WORDS = " ".join(SCOPE_QUOTED)
# Framework 0.32.0 (the user's decision of 2026-11-27, PROJECT.md D75: "apply the same cleaned common package to all arms"):
# what a Curator is told of the common file when the package it revises holds one.
COMMON_FILE_WORDS = (
    "  `{file}` in it is not part of the library: it holds helper functions that every preparation is given, with the\n"
    "  library or without it. Leave it as it is, to the byte: a package that changes it is refused. What the library is\n"
    "  to share goes into its other sources.\n"
)
CURATOR_CHOICES = (
    "It can propose an executable template, narrow its scope, split it, or recommend withdrawal. Each proposal "
    "should identify its supporting records, expected effect, and tested limits."
)
PROPOSER_TRIGGERS = (
    "no_experience", "contradicted_prediction", "task_not_completed", "untested_assumption", "competing_explanations", "open_question", "curator_request",
    "review_after_success",
)
# Framework 0.33.0 (the user's instruction of 2026-11-29, PROJECT.md D82): "Give it an opportunity to review a successful
# development block even when every prediction held and the Actor left no open question. It decides which generalization or
# quality claim is worth testing, what observations would distinguish plausible explanations, and whether to propose a trial,
# a control, or a reasoned stop." The last trigger of the list is that opportunity: it holds, in a cycle of the second
# version of this harness (``cycle_harness: 2``), when the code that runs now has runs on record and no other trigger holds.
# What the Proposer may decide is said to it whatever called it (:data:`PROPOSER_LATITUDE`).
REVIEW_TRIGGER = "review_after_success"
# Framework 0.47.0 (the user, 2026-12-09: "If a revision prediction misses, report what the Actor predicted, at which start, and what was
# measured. Reserve 'a skill ended otherwise than its declaration predicted' for an actual discrepancy between a skill's predicted effect
# and the execution evidence. If both happened, report both. This lets the Proposer decide what deserves investigation from an accurate
# account."): what a session of the Proposer is told, after the reason it is called, of the predictions of the last revision that the
# matched runs do not show or could not test (:func:`prediction_lines`). In a cycle whose Actor is registered with version 10 of its harness.
PREDICTIONS_TOLD = (
    "\n\nBefore its change ran, the session that last revised the code said what it predicted the change would do. Of those\n"
    "predictions the matched runs of the code before the change and after it do not show the following, or could not test\n"
    "it. Each line says what was predicted, at which start, and what was measured; `current/expectations.md` has every\n"
    "prediction, and `pairs.md` the runs side by side. These are predictions of a session about its own change, not what a\n"
    "skill's declaration predicts of a step, and none of them is the reason you are called:\n\n"
)
PROPOSER_LATITUDE = (
    "Whatever called you, what to investigate is yours to choose: which claim about how far the success of the frozen code\n"
    "reaches, or about the quality of its runs, is worth testing; what observation would tell plausible explanations apart;\n"
    "and whether to propose a trial, a control, or to stop with reasons."
)
# What may open a second pass from the Proposer to the Actor (the user's decision of 2026-11-25, PROJECT.md D71: "Start the
# second only if the first leaves a specific question whose answer could change the skill model"): a trigger that names one run
# or one skill of the code the first pass left, never the general ones (no experience, notes that name an assumption).
# Framework 0.31.0 (the user's decision of 2026-11-26, PROJECT.md D72: "Open a second pass only when a decision-relevant
# condition remains untested or the evidence still cannot distinguish explanations. Identical execution with less search can
# already answer a cost question"): an expectation the Actor stated for its revision under a condition no matched run met is
# an untested assumption, an expectation the matched runs contradict is a contradicted prediction, and a question the Actor
# says its records cannot settle (with what the answer would change) is an open question.
SECOND_PASS_TRIGGERS = ("contradicted_prediction", "task_not_completed", "untested_assumption", "open_question")
# What makes a trial of a pass a counterexample (framework 0.33.0, the same instruction: "If the trial exposes a
# counterexample, give the Actor the permitted initial observation and public execution record while keeping the Proposer's
# diagnosis out of its handoff ... If the original program already handles the case, record what that establishes about its
# scope"). By a fixed rule, from what a role may know: the task was not completed at the end of the run, a step of it ended
# otherwise than its skill's declaration predicts, or an answer on record about the run says a principle was violated.
COUNTEREXAMPLE_SIGNS = ("task_not_completed", "a_step_ended_otherwise_than_predicted", "a_principle_answered_violated")
# The Curator's triggers, the specific before the general. `task_skill_not_considered` and `new_evidence_on_a_decision` are
# the neutral trigger of the user's decision of 2026-11-26 (PROJECT.md D72): "gives the Curator an opportunity to review a
# task-local skill when it has execution evidence and has not yet been considered for sharing, or when new evidence could
# change an earlier decision".
CURATOR_TRIGGERS = (
    "continuation",
    # Framework 0.41.0, the fourth version of the cycle's harness (:mod:`friday_agent.cycle_four`): the Curator's review of a
    # task whose first working program is frozen and whose questions are answered or left open, and its second candidate
    # when the first was verified and did not enter the library. They come first of the triggers that hold then.
    "review_of_a_task", "second_candidate",
    "local_revision_may_transfer", "task_skill_not_considered", "new_evidence_on_a_decision",
    # Framework 0.56.0 (the user, 2026-12-14; :mod:`friday_agent.across_tasks`): what another task's own skill showed since a decision. It holds
    # only in a cycle whose registration names the term (`evidence_across_tasks`).
    "evidence_of_other_tasks_on_a_decision",
    "evidence_challenges_a_shared_skill",
    "common_behaviour_in_different_tasks", "verification_results",
)
CURATOR_DECISIONS = ("template", "narrow", "split", "withdraw", "retain")
# Framework 0.33.0 (the user's instruction of 2026-11-29, PROJECT.md D82: "Give an untested candidate an explicit status"):
# what a Curator says of an entry it adds or changes, and what the host says of it in its own records. `untested`: no run on
# record executed this code; the entry is a hypothesis of the Curator's until one does.
# What an answer about quality is an answer about, in the user's words (2026-11-29 23:54, PROJECT.md D84).
ANSWERS_ARE_OF_RUNS = "A run-level violation alone does not identify which skill caused it."
ENTRY_STATUS = ("untested", "supported")
ENTRY_CHANGES = ("added", "changed", "narrowed", "split", "withdrawn", "unchanged")
# What a Curator may do with a skill of a task's own (D72: "It may share a whole skill, a condition, a check, or a supported
# scope restriction, or keep the knowledge local").
DISPOSITIONS = ("share_skill", "share_condition", "share_check", "share_scope", "keep_local")
# What a public record shows of one skill, in four words a role can name and the host can read from the planner's rows.
ENDINGS = ("verified", "executed_not_verified", "selected_not_executed", "not_selected")
# What the host returns of two matched runs side by side (D72: "Return paired planning-cost counters to the Actor and Curator").
MEASURES = ("candidates", "condition_evaluations", "solver_calls_planning", "execution_attempts", "control_steps")
DIRECTIONS = ("fewer", "same", "more")
# The Curator's self-verification loop (the user's instruction of 2026-11-25, PROJECT.md D71), in the user's words: who owns
# what, and the routing rule of a check, one sentence group for each route.
CURATOR_OWNERSHIP = (
    "The Curator owns the claim about a skill and decides how to revise it. The independent evaluator executes checks and "
    "scores the evidence. The Proposer designs a new experiment when one is needed."
)
ROUTING_RULE: Mapping[str, str] = {
    "existing_evidence": (
        "Use existing evidence when records from the same frozen implementation already answer the Curator's question. "
        "Identify the records, the behavior actually exercised, and the scope they support."
    ),
    "evaluator": (
        "Call the evaluator directly when an existing development case can answer the question. This includes checking a "
        "revised candidate, reproducing a failure, or running a source-task regression. If the result already gives the "
        "Curator enough evidence to act, return it directly."
    ),
    "proposer": (
        "Ask the Proposer for a counterexample or control when existing cases leave competing explanations that would lead "
        "to different decisions about the skill. The Curator states what is uncertain and what result would change its "
        "decision. The Proposer designs a bounded trial within the allowed scene operations. The host checks feasibility, "
        "and the independent evaluator runs and scores the frozen candidate, with the parent version where applicable. If "
        "the question cannot be resolved within the available cases or budget, record the uncertainty and limit the claim "
        "accordingly."
    ),
}
CURATOR_AFTER = (
    "The Curator then records whether it will retain, narrow, revise, or withdraw the skill and why. A revision may be "
    "checked again within the registered budget."
)
CURATOR_ABSTRACTION = "Let the evidence determine the level of abstraction."
# Framework 0.39.0 (the user, 2026-12-03 00:54 CST, PROJECT.md D94: "Keep the tested candidate frozen. Bring any proposed code
# change, retest plan, and cost back for approval."): what a session that is returned results is told of a candidate it
# changes now, in a cycle whose registration leaves a revision to the user (``revision_after_checks``).
# Framework 0.40.0 (the user, 2026-12-03 04:20 CST, PROJECT.md D95, item 2: "The Curator should use the adaptation record and matched
# runs to explain what the shared implementation took over, what remains local, and which paths actually ran."): what a session
# that is returned results is told, and the field of its form, when a copy that came back says what it took over.
CONSOLIDATION_TOLD = (
    "`verification/adapters.md` also holds, for {tasks}, what the session that adapted the copy said of it: which work of the\n"
    "part's own code your candidate does in the copy, and what became of the code that did it (removed, kept as a fallback with\n"
    "the condition it serves, kept because its need could not be established). For each run of the copy that came back it says\n"
    "which of those functions the public record shows on the call stack of a tool call. Use both to say in `consolidation`\n"
    "(below) what your candidate took over, what remains code of the part, and which of these paths the runs show to have run.\n"
)
CONSOLIDATION_FORM = (
    '  - `consolidation`: for each task whose copy says what it took over ({tasks}): `{{"task": name, "took_over": what your\n'
    '    candidate does in the copy that code of the part did before, "remains_local": what of that work is still code of the\n'
    '    part in the copy and why (a fallback and its condition, a function kept because its need was not established), or\n'
    '    that nothing remains, "ran": which of these paths the runs that came back show to have run, and which they do not\n'
    '    show, "records": [names of those runs]}}`. It is your reading of `verification/adapters.md` and of the runs; the\n'
    "    host checks that it is there and names runs of the copy, and nothing else of it.\n"
)


def consolidation_refusals(curation: Any, asked: Mapping[str, Sequence[str]] | None) -> list[str]:
    """Why the ``consolidation`` of a Curator's return cannot be taken; empty when it can, and when none is asked. Static.

    ``asked``: by task, the runs of its adapted copy that came back, for the tasks whose copy says what it took over
    (framework 0.40.0). The form says for each of them what the candidate took over, what remains code of the part and
    which paths the runs show (three texts that say something), and names runs of that copy. What the texts say is the
    Curator's reading: the host checks that it is there and what it names.
    """
    if not asked:
        return []
    said = curation.get("consolidation") if isinstance(curation, Mapping) else None
    if not isinstance(said, list) or not all(isinstance(item, Mapping) for item in said):
        return [f"`consolidation` is a list with one mapping for each task whose copy says what it took over: {sorted(asked)}"]
    found: list[str] = []
    by_task = {item.get("task"): item for item in said}
    found += [f"`consolidation` names the task `{task}`: no copy of it says what it took over" for task in by_task if task not in asked]
    for task, runs in sorted(asked.items()):
        item = by_task.get(task)
        if item is None:
            found.append(f"`consolidation` says nothing of the task `{task}`, whose copy says what it took over (`verification/adapters.md`)")
            continue
        found += [f"`consolidation` of `{task}`: `{key}` is a text that says something" for key in ("took_over", "remains_local", "ran") if not isinstance(item.get(key), str) or not item[key].strip()]
        named = item.get("records")
        if not isinstance(named, list) or not all(isinstance(run, str) for run in named):
            found.append(f"`consolidation` of `{task}`: `records` is a list of names of runs of the copy that came back")
            continue
        found += [f"`consolidation` of `{task}`: `records` names `{run}`, which is no run of the copy that came back" for run in named if run not in runs]
        if runs and not named:
            found.append(f"`consolidation` of `{task}`: `records` names the runs of the copy your reading rests on: {sorted(runs)}")
    return found


REVISION_AWAITS_APPROVAL = (
    "The copies were adapted to the candidate as you handed it over, and that candidate stays frozen as it was tested. If you\n"
    "change `/work/out/package/` now, the host records what you hand over as a proposal: it runs none of it and adapts no\n"
    "part to it in this cycle, and the change, its retest and its cost go to the user for approval. Say in `summary` what you\n"
    "changed and what a retest of it would have to show.\n"
)
VERDICTS = ("retain", "narrow", "revise", "withdraw")
EVALUATOR_PURPOSES = ("check_candidate", "reproduce_failure", "regression")
NAME_LENGTH = 40  # stated in every text that asks for a name (framework 0.30.0 bounded names at 24 characters and said so nowhere)
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,%d}" % (NAME_LENGTH - 1))


def ending_of(entry: Mapping[str, Any] | None) -> str:
    """What a public record shows of one skill (its trace, :func:`friday_agent.library.skill_trace`), as one of :data:`ENDINGS`."""
    entry = entry or {}
    if entry.get("executed", 0) > 0:
        return ENDINGS[0] if entry.get("verified", 0) >= entry["executed"] else ENDINGS[1]
    return ENDINGS[2] if entry.get("selected", 0) > 0 else ENDINGS[3]


# ----------------------------------------------------------------------------------- matched runs side by side
def run_measures(digest: Mapping[str, Any]) -> dict[str, Any]:
    """What one run cost, read from its digest (:func:`friday_agent.evidence.evidence_digest`): the planner's counters at
    its end, the control steps of the program, the sequences the planner chose and how each executed skill was judged."""
    counters = (digest.get("planner_end") or {}).get("counters") or {}
    told: dict[str, Any] = {name: counters.get(name) for name in MEASURES if name != "control_steps"}
    told["control_steps"] = (digest.get("end") or {}).get("control_steps")
    told["plans"] = [list(plan) for plan in digest.get("plans") or ()]
    told["steps"] = [[step.get("skill"), step.get("judgement"), step.get("at_step")] for step in digest.get("steps") or ()]
    return told


def pair_of(parent: Mapping[str, Any], revised: Mapping[str, Any]) -> dict[str, Any]:
    """Two matched runs side by side (the same start; the code before a change and after it), from :func:`run_measures`.

    ``same_execution``: the same skills were executed in the same order, each judged alike and ended at the same
    control step, over the same number of control steps. ``differs``: the measures that are not the same.
    """
    told = {name: [parent.get(name), revised.get(name)] for name in MEASURES}
    return {
        **told,
        "same_plans": parent.get("plans") == revised.get("plans"),
        "same_execution": parent.get("steps") == revised.get("steps") and parent.get("control_steps") == revised.get("control_steps"),
        "differs": [name for name in MEASURES if parent.get(name) != revised.get(name)],
    }


def pairs_text(pairs: Sequence[Mapping[str, Any]], *, what: str = "the code before the last revision and the code after it") -> str:
    """``pairs.md``: matched runs side by side. Each pair is :func:`pair_of` with ``start`` (a name a role may read),
    ``parent`` and ``revised`` (the names of the two runs) and ``completed`` (whether each completed the task)."""
    lines = [
        "# Matched runs side by side", "",
        f"Made from the public records only. Each line is two runs from the same start: {what}. Each cell gives the",
        "two values in that order. `candidates`, `condition evaluations` and `solver calls in planning` are the planner's own",
        "counters at its end; `control steps` are those of the program. `completed`: whether the task was completed at the end.", "",
    ]
    if not pairs:
        return "\n".join([*lines, "No matched runs are on record.", ""])
    lines += ["| start | runs | completed | candidates | condition evaluations | solver calls in planning | execution attempts | control steps | plans | execution |", "|---|---|---|---|---|---|---|---|---|---|"]
    for pair in pairs:
        cell = lambda name: " and ".join("-" if value is None else f"{value:,}" for value in pair[name])  # noqa: E731
        done = " and ".join("-" if value is None else ("yes" if value else "no") for value in pair.get("completed") or (None, None))
        lines.append(
            f"| `{pair['start']}` | `{pair['parent']}` and `{pair['revised']}` | {done} | {cell('candidates')} | {cell('condition_evaluations')} | {cell('solver_calls_planning')} | "
            f"{cell('execution_attempts')} | {cell('control_steps')} | {'the same' if pair['same_plans'] else 'differ'} | {'the same' if pair['same_execution'] else 'differs'} |"
        )
    return "\n".join([*lines, ""])


# ----------------------------------------------------------------------------------- what a revision is expected to change
EXPECTATIONS_FILE = "expectations.json"
# Framework 0.47.0 (the user's instruction of 2026-12-09, after the review of round 40: "The Actor should be able to identify
# those starts before the retest. Judge the prediction against the matched before-and-after records for the starts it actually
# named. An unrelated unchanged start cannot establish the prediction, and a missing pair should remain unverified."): what the
# matched runs show of an expectation that names its starts when the two runs from one of them are not both on record.
UNVERIFIED = "no_matched_run_at_a_named_start"
RETEST_FILE = "retest.md"      # what a revision of version 10 of the Actor's harness is given: the starts its change is run from, by name
# The user's answer to the first acceptance (2026-12-09): "If `d51` has an original run but no revised run, record the prediction there as
# untested. ... If the Actor named two starts and only one has a usable pair, preserve the finding for that start and mark the other
# untested." What is read at one start of an expectation: `as_expected`, `not_as_expected`, or this word, with the side that is missing.
UNTESTED = "untested"
SIDES = ("original", "revised")      # the two runs from one start: the code before the change, and the changed code
SIDE_WORDS = {"original": "the run of the code before the change", "revised": "the run of the changed code"}
DIRECTION_WORDS = {"fewer": "fewer", "same": "the same", "more": "more"}
SIGN_WORDS = {"task_not_completed": "the task was not completed at its end", "a_step_ended_otherwise_than_predicted": "a step ended otherwise than its skill's declaration predicts",
              "a_principle_answered_violated": "a principle was answered `violated`"}


def expectation_refusals(expectations: Any, *, revised_skills: Sequence[str], said: bool = False, runs: Sequence[str] = (), starts: Sequence[str] | None = None) -> list[str]:
    """Why what an Actor says it expects of its revision cannot be taken, as texts about the file; empty when it can.

    ``starts`` (version 10 of the Actor's harness, framework 0.47.0): the names of the starts the session was told its
    change is run from (``retest.md``). An expectation at ``some_starts`` may then name the starts it is about
    (``starts``, names of that list, each once), and one of the direction ``same`` has to: the matched runs can show
    that a measure stayed the same only at a start that is named (:func:`expectation_results`). ``None`` is a session
    of an earlier version, which is asked for no name and whose file is read as it was. A refusal about ``starts``
    says what to write and lists the names that can be written: the session that corrects the hand-over is told it.

    ``said`` (version 5 of the Actor's harness, framework 0.33.0; the user: "Before retesting, record what the Actor
    changed, which evidence motivated the change, and what difference it predicts"): every expectation also names the
    runs that motivated the change (``evidence``, names of ``runs``, the runs the session was given; empty when none
    did) and says what a record of the changed code would show that the record before it did not (``predicts``).

    ``expectations.json`` is one object: ``expectations``, a list of ``{"skill", "what", "measure", "direction",
    "applies", "condition"}``, and ``questions``, a list of ``{"question", "would_change"}`` (may be empty). Every
    skill the revision added or changed (``revised_skills``) has at least one expectation. ``measure`` is one of
    :data:`MEASURES`, ``direction`` one of :data:`DIRECTIONS` against the code before the revision, ``applies`` is
    ``"every_start"`` or ``"some_starts"``; with ``"some_starts"`` the ``condition`` says in words which starts.
    """
    if not isinstance(expectations, Mapping):
        return [f"`{EXPECTATIONS_FILE}` is one JSON object with `expectations` and `questions`"]
    found: list[str] = []
    listed = expectations.get("expectations")
    if not isinstance(listed, list) or not all(isinstance(item, Mapping) for item in listed):
        return [f"`{EXPECTATIONS_FILE}`: `expectations` is a list of mappings"]
    for index, item in enumerate(listed):
        name = f"expectation {index + 1}"
        if not isinstance(item.get("skill"), str) or not item["skill"]:
            found.append(f"{name}: `skill` names a skill of the declaration")
        if not isinstance(item.get("what"), str) or not item["what"].strip():
            found.append(f"{name}: `what` says what was changed and why, in a sentence")
        if item.get("measure") not in MEASURES:
            found.append(f"{name}: `measure` is one of {list(MEASURES)}")
        if item.get("direction") not in DIRECTIONS:
            found.append(f"{name}: `direction` is one of {list(DIRECTIONS)}, against the code before the revision")
        if item.get("applies") not in ("every_start", "some_starts"):
            found.append(f'{name}: `applies` is "every_start" or "some_starts"')
        elif item["applies"] == "some_starts" and (not isinstance(item.get("condition"), str) or not item["condition"].strip()):
            found.append(f"{name}: with `some_starts`, `condition` says which starts, in words")
        if starts is not None:
            # The user (2026-12-09): "Show the available names. If it omits them, use its existing correction opportunity and say exactly
            # what it needs to supply." Every refusal about `starts` lists the names that can be written.
            named = item.get("starts")
            listed_names = ", ".join(f"`{start}`" for start in sorted(starts))
            if named is not None and (not isinstance(named, list) or not all(isinstance(start, str) and start for start in named) or len(set(named)) != len(named)):
                found.append(f"{name}: `starts` is a list of names of starts `{RETEST_FILE}` lists ({listed_names or 'it lists none'}), each once")
            elif named and item.get("applies") == "every_start":
                found.append(f'{name}: `starts` goes with `some_starts`: an expectation at `every_start` is read at every start, so leave `starts` out or write `"applies": "some_starts"`')
            elif named:
                found += [f"{name}: `starts` names `{start}`, which is no start `{RETEST_FILE}` lists (it lists {listed_names or 'none'})" for start in named if start not in starts]
            elif item.get("applies") == "some_starts" and item.get("direction") == "same" and not starts:
                found.append(f"{name}: `{RETEST_FILE}` lists no start, so an expectation of `same` at `some_starts` has no start it could name and cannot be read: state it at `every_start`, "
                             "or state another expectation of this skill")
            elif item.get("applies") == "some_starts" and item.get("direction") == "same":
                found.append(f'{name}: with `"direction": "same"` and `"applies": "some_starts"`, add `"starts"`: a list of at least one of the names `{RETEST_FILE}` lists ({listed_names}), the starts at which '
                             f"you predict that `{item.get('measure')}` stays the same. The expectation is read at the starts it names and at no other. If you predict it of every start, write "
                             '`"applies": "every_start"` in its place')
        if said:
            evidence = item.get("evidence")
            if not isinstance(evidence, list) or not all(isinstance(run, str) for run in evidence):
                found.append(f"{name}: `evidence` is a list of names of the runs that motivated the change, empty when none did")
            else:
                found += [f"{name}: `evidence` names `{run}`, which is no run you were given" for run in evidence if run not in runs]
            if not isinstance(item.get("predicts"), str) or not item["predicts"].strip():
                found.append(f"{name}: `predicts` says what a record of the changed code would show that the record before it did not")
    named = {item.get("skill") for item in listed}
    found += [f"`{EXPECTATIONS_FILE}`: the revision added or changed the skill `{skill}`, and no expectation names it" for skill in sorted(set(revised_skills) - named)]
    questions = expectations.get("questions", [])
    if not isinstance(questions, list) or not all(isinstance(item, Mapping) and all(isinstance(item.get(key), str) and item[key].strip() for key in ("question", "would_change")) for item in questions):
        found.append(f"`{EXPECTATIONS_FILE}`: `questions` is a list of `{{question, would_change}}`, empty when the records leave none")
    return found


def expectation_results(expectations: Mapping[str, Any], pairs: Sequence[Mapping[str, Any]], *, named: bool = False, sides: Mapping[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """What the matched runs show of each expectation of a revision. A fixed rule; no judgement of a role is read.

    For an expectation that ``applies`` to ``every_start``: ``as_expected`` when every matched pair shows the
    direction it names, ``not_as_expected`` when one does not, ``no_matched_run`` without a pair. For one that
    applies to ``some_starts``: ``exercised`` when at least one matched pair differs in its measure (``as_expected``
    or ``not_as_expected`` by the pairs that differ), and ``condition_not_met_by_any_run`` otherwise: the runs do
    not test it. So a revision whose runs execute exactly as before with less search answers an expectation of less
    search, and leaves open one that holds only under a condition no run met.

    ``named`` (framework 0.47.0; the file of a session of version 10 of the Actor's harness, which was told the names
    of the starts its change is run from): an expectation at ``some_starts`` that names starts (``starts``) is read at
    the matched pairs of those starts and at no other. ``as_expected`` when every start it names has a matched pair
    that shows the direction; ``not_as_expected`` when the pair of one of them shows otherwise, whatever the others
    show; :data:`UNVERIFIED` when none shows otherwise and a start it names has no matched pair with both values of
    the measure. A start it does not name shows nothing of it: one that stayed the same cannot establish it, and one
    that changed cannot contradict it. The result then also tells ``named`` (the starts as the session named them),
    ``unmatched`` (those without a matched pair) and ``otherwise`` (those whose pair shows otherwise); ``starts`` are
    the named starts that were read. An expectation that names none is read by the rule above.

    The rule above could not read ``same`` at ``some_starts`` as met: it looks at the pairs in which the measure
    differs, and none of those shows ``same``. In the nine cycles of rounds 35, 39 and 40 twenty such expectations were
    read, none as ``as_expected`` (``records/2026-12-09-round-40-closeout/harness-review.md``). Without ``named`` the
    rule is what it was, for the file of a session that was told no name.

    With ``named`` every result also tells ``at``, what was read at each start by itself, and ``otherwise`` (the
    user, 2026-12-09: "keep `same` exact and record the actual counts"; "preserve the finding for that start and mark
    the other untested"). One entry for each start an expectation names, in the order it names them; for an
    expectation that names none, one for each pair the rule above read. A start with both values:
    ``{"start", "reading": "as_expected" or "not_as_expected", "before", "after", "original", "revised"}`` (the two
    values of the measure and the names of the two runs), with what the pair holds beside its measures of
    ``completed``, ``execution_attempts``, ``same_plans``, ``signs`` (the signs of a counterexample in the run of the
    changed code) and ``answers`` (what the principles were answered for the two runs). A named start without both
    values: ``{"start", "reading": "untested", "missing", "original", "revised"}``, where ``missing`` are the
    :data:`SIDES` whose value is not on record and the two names are those of the runs that are (None otherwise), with
    ``not_valid`` when the host tells which runs were made and are not valid. ``sides``: by start, what the host
    holds of the two runs from it (``original``, ``revised``, ``not_valid``); a named start it does not tell of has
    neither. No tolerance is applied: a reading is the comparison of two numbers.
    """
    def shows(pair: Mapping[str, Any], measure: str, direction: str) -> bool | None:
        before, after = pair[measure]
        if before is None or after is None:
            return None
        return {"fewer": after < before, "same": after == before, "more": after > before}[direction]

    told = []
    for item in expectations.get("expectations") or ():
        measure, direction = item["measure"], item["direction"]
        seen = [(pair, shows(pair, measure, direction)) for pair in pairs]
        seen = [(pair, value) for pair, value in seen if value is not None]
        chosen = [str(start) for start in item.get("starts") or ()] if named and item["applies"] == "some_starts" and isinstance(item.get("starts"), list) else []
        if chosen:
            shown: dict[str, list[tuple[Mapping[str, Any], bool]]] = {}
            for pair, value in seen:
                shown.setdefault(str(pair["start"]), []).append((pair, bool(value)))
            used = [start for start in chosen if start in shown]
            unmatched = [start for start in chosen if start not in shown]
            otherwise = [start for start in used if not all(value for _pair, value in shown[start])]
            status = "not_as_expected" if otherwise else UNVERIFIED if unmatched else "as_expected"
            at = []
            for start in chosen:
                if start in shown:
                    # Two pairs under one name are read as one start: the one that shows otherwise decides and is the one told.
                    pair, value = next(((pair, value) for pair, value in shown[start] if not value), shown[start][0])
                    at.append(_read_at(pair, measure, value))
                    continue
                valueless = next((pair for pair in pairs if str(pair["start"]) == start), None)
                if valueless is not None:
                    # A pair in which a run gives no value of the measure: the runs are named, and the value is what is missing.
                    at.append({"start": start, "reading": UNTESTED, "missing": [side for side, value in zip(SIDES, valueless[measure]) if value is None], "original": valueless["parent"], "revised": valueless["revised"]})
                    continue
                known = (sides or {}).get(start) or {}
                entry = {"start": start, "reading": UNTESTED, "missing": [side for side in SIDES if not known.get(side)], "original": known.get("original"), "revised": known.get("revised")}
                if known.get("not_valid"):
                    entry["not_valid"] = {side: list(runs) for side, runs in known["not_valid"].items()}
                at.append(entry)
            told.append({"skill": item["skill"], "what": item["what"], "measure": measure, "direction": direction, "applies": item["applies"], "condition": item.get("condition"), "status": status, "starts": used,
                         "named": chosen, "unmatched": unmatched, "otherwise": otherwise, "at": at})
            continue
        if item["applies"] == "every_start":
            status = "no_matched_run" if not seen else "as_expected" if all(value for _pair, value in seen) else "not_as_expected"
            used = [pair["start"] for pair, _value in seen]
            looked = seen
        else:
            moved = [(pair, value) for pair, value in seen if measure in pair["differs"]]
            status = "condition_not_met_by_any_run" if not moved else "as_expected" if all(value for _pair, value in moved) else "not_as_expected"
            used = [pair["start"] for pair, _value in moved]
            looked = moved
        result = {"skill": item["skill"], "what": item["what"], "measure": measure, "direction": direction, "applies": item["applies"], "condition": item.get("condition"), "status": status, "starts": used}
        if named:
            # The pairs the rule read, each with its two counts; a cycle of an earlier version is told the keys it was told.
            result.update(otherwise=[str(pair["start"]) for pair, value in looked if not value], at=[_read_at(pair, measure, bool(value)) for pair, value in looked])
        told.append(result)
    return told


def _read_at(pair: Mapping[str, Any], measure: str, shown: bool) -> dict[str, Any]:
    """One start of an expectation with both values: the reading, the two counts, the two runs, and what the pair holds beside its measures."""
    before, after = pair[measure]
    entry = {"start": str(pair["start"]), "reading": "as_expected" if shown else "not_as_expected", "before": before, "after": after, "original": pair.get("parent"), "revised": pair.get("revised")}
    for key in ("completed", "execution_attempts", "same_plans", "signs", "answers"):
        if pair.get(key) is not None:
            entry[key] = [dict(value) if isinstance(value, Mapping) else value for value in pair[key]] if isinstance(pair[key], (list, tuple)) else pair[key]
    return entry


def _difference(before: Any, after: Any) -> str:
    if after == before:
        return "the same"
    return f"{abs(after - before):,} {'more' if after > before else 'fewer'}"


def _beside(entry: Mapping[str, Any]) -> str:
    """What the records hold beside the two counts of a start, from the same two runs; empty when the pair carries nothing of it."""
    parts = []
    completed = entry.get("completed")
    if completed is not None and None not in completed:
        parts.append({(True, True): "both completed the task", (False, False): "neither completed the task", (True, False): "the code before the change completed the task and the changed code did not",
                      (False, True): "the code before the change did not complete the task and the changed code did"}[(bool(completed[0]), bool(completed[1]))])
    if entry.get("same_plans") is not None:
        parts.append("the planner chose the same plans" if entry["same_plans"] else "the plans the planner chose differ")
    attempts = entry.get("execution_attempts")
    if attempts is not None and None not in attempts:
        parts.append(f"execution attempts {attempts[0]:,} and {attempts[1]:,}")
    answers = entry.get("answers")
    if answers and any(answers):
        said = [", ".join(f"{principle} `{word}`" for principle, word in sorted(side.items())) or "nothing" for side in answers]
        parts.append(f"the principles were answered {said[0]} before the change and {said[1]} after it")
    if entry.get("signs") is not None:
        parts.append("the run of the changed code shows no sign of a counterexample" if not entry["signs"] else "the run of the changed code shows: " + ", ".join(SIGN_WORDS.get(sign, sign) for sign in entry["signs"]))
    return "Beside it, from the same two runs: " + "; ".join(parts) + "." if parts else ""


def prediction_account(result: Mapping[str, Any]) -> list[str]:
    """What was read at each start of one expectation, a sentence for each: the two counts and what they show, or which run is missing.

    The user (2026-12-09): "If a revision prediction misses, report what the Actor predicted, at which start, and what
    was measured." A start that does not show the prediction is told with what the same two runs hold beside the
    counts ("Use the existing records for this distinction"): whether both completed the task, the plans, the
    execution attempts, what the principles were answered, and the signs of a counterexample in the run of the changed
    code. Empty for a reading of a cycle of an earlier version, which tells no start by itself.
    """
    told = []
    for entry in result.get("at") or ():
        if entry["reading"] == UNTESTED:
            parts = []
            for side in SIDES:
                run, tried = entry.get(side), (entry.get("not_valid") or {}).get(side) or []
                if side not in entry["missing"]:
                    parts.append(f"{SIDE_WORDS[side]} is `{run}`")
                elif run:
                    parts.append(f"{SIDE_WORDS[side]} (`{run}`) gives no value of `{result['measure']}`")
                else:
                    parts.append(f"{SIDE_WORDS[side]} is not on record" + (f" ({', '.join(f'`{name}`' for name in tried)} {'was' if len(tried) == 1 else 'were'} not valid)" if tried else ""))
            told.append(f"Untested at `{entry['start']}`: of the two runs from that start, " + "; ".join(parts) + ".")
            continue
        shown = entry["reading"] == "as_expected"
        sentence = (f"Measured at `{entry['start']}`: {entry['before']:,} with the code before the change (`{entry['original']}`) and {entry['after']:,} with the changed code (`{entry['revised']}`), "
                    f"{_difference(entry['before'], entry['after'])}: {'as predicted' if shown else 'not as predicted'}.")
        told.append(sentence if shown or not _beside(entry) else f"{sentence} {_beside(entry)}")
    return told


def prediction_lines(results: Sequence[Mapping[str, Any]]) -> list[str]:
    """The predictions of the last revision that the matched runs do not show or could not test, a line for each: what a review is told of them.

    One line for an expectation read ``not_as_expected``, :data:`UNVERIFIED` or ``no_matched_run`` in a cycle that
    reads every start by itself: what was predicted, at which start, and what was measured there. An expectation that
    names its starts is told with every start it names, so that what was found at one stands beside another that is
    untested; one that names none with the starts that show otherwise. Nothing for a prediction the runs show, nor
    for one under a condition in words that no matched run met, which the records tell as an untested assumption as
    they did (PROJECT.md D72). None of these lines is a trigger: :func:`proposer_triggers` with
    ``predictions_reported`` raises nothing from them.
    """
    lines = []
    for result in results:
        if "at" not in result or result.get("status") not in ("not_as_expected", UNVERIFIED, "no_matched_run"):
            continue
        account = prediction_account(result)
        if result.get("named"):
            scope = ", ".join(f"`{start}`" for start in result["named"])
        else:
            scope = "every start" if result["applies"] == "every_start" else "some starts"
            shown = [entry["start"] for entry in result["at"] if entry["reading"] == "as_expected"]
            account = [sentence for sentence, entry in zip(account, result["at"]) if entry["reading"] != "as_expected"]
            if shown:
                account.append(f"At the other matched starts ({', '.join(f'`{start}`' for start in shown)}) the runs show it.")
            if result["status"] == "no_matched_run":
                account.append("Untested: no matched runs are on record.")
        untested = result["status"] == "no_matched_run" or any(entry["reading"] == UNTESTED for entry in result["at"])
        lines.append(f"- Predicted of `{result['skill']}`: `{result['measure']}` {DIRECTION_WORDS[result['direction']]} at {scope}. " + " ".join(account) + (" No run is planned to test it." if untested else ""))
    return lines


# ----------------------------------------------------------------------------------- scene operations
@dataclasses.dataclass(frozen=True)
class Operations:
    """The scene operations of one learning task, as registered: what may be set where before an episode.

    ``starts`` are the names of the development starts a trial may begin from (the host knows which saved state each
    is); ``movable`` the things an operation may set, ``references`` the things a place may be given by, both under
    the names the public tools give them. Lengths are in metres, in the robot's frame (x away from the robot, y to
    its left).
    """

    starts: tuple[str, ...]
    movable: tuple[str, ...]
    references: tuple[str, ...]
    max_offset_m: float = 0.30
    max_operations: int = 2
    max_trials_per_proposal: int = 2
    # Framework 0.52.0 (the second version of what a Proposer is given; :mod:`friday_agent.cycle_five`): ``account`` 2 says that a placement is
    # realised by the outline of a thing and told with its rules; ``surfaces`` are the surfaces of fixtures that `on` may name beside the
    # references; ``during`` says that a trial may carry one change the host makes during the episode. A registration that names none of them is
    # read, told and recorded as before.
    surfaces: tuple[str, ...] = ()
    account: int = 1
    during: bool = False

    def __post_init__(self) -> None:
        for name, value in (("starts", self.starts), ("movable", self.movable), ("references", self.references)):
            if not value or len(set(value)) != len(value) or not all(isinstance(item, str) and item for item in value):
                raise ValueError(f"{name}: a non-empty list of different names")
        if not (0 < self.max_offset_m <= 1.0) or self.max_operations < 1 or self.max_trials_per_proposal < 1:
            raise ValueError("the bounds of the scene operations are positive")
        if self.account not in (1, 2) or type(self.during) is not bool or (self.account == 1 and (self.surfaces or self.during)):
            raise ValueError("the account of the scene operations is 1 or 2, and surfaces and a change during the episode go with 2")

    def told(self) -> dict[str, Any]:
        told = dataclasses.asdict(self)
        if self.account == 1:
            for key in ("surfaces", "account", "during"):
                del told[key]       # a registration of the first account is recorded as it always was
        return told


OPERATION_FIELDS: Mapping[str, tuple[str, ...]] = {
    "set_on": ("op", "thing", "on", "offset_m"),
    "set_beside": ("op", "thing", "of", "offset_m"),
    "set_between": ("op", "thing", "from", "to", "fraction", "aside_m"),
}


def bounds_of(box: Sequence[Sequence[float]], centres: Mapping[str, Sequence[float]]) -> dict[str, list[list[float]]]:
    """Where a thing set on the table stays inside the part of the table the task uses, by the offset from each reference.

    ``box`` is that part of the table as the host's simulator has it (two corners, ``[[x, y], [x, y]]``), ``centres``
    the centre of each thing a place may be given by, in the same frame. Returned for each reference: the range of
    ``dx`` and of ``dy`` (metres, cut inward to the centimetre), which is what an operation gives. No absolute place of
    the host's frame is told.
    """
    (x0, y0), (x1, y1) = box
    cut = lambda low, high: [math.ceil(low * 100.0 - 1e-9) / 100.0, math.floor(high * 100.0 + 1e-9) / 100.0]  # noqa: E731
    return {name: [cut(x0 - centre[0], x1 - centre[0]), cut(y0 - centre[1], y1 - centre[1])] for name, centre in centres.items()}


def bounds_text(bounds: Mapping[str, Mapping[str, Sequence[Sequence[float]]]] | None, operations: Operations) -> str:
    """The paragraph of :func:`operations_text` that makes the feasible places visible; empty without ``bounds``."""
    if not bounds:
        return ""
    lines = [
        "", "Where a thing may be set on the table. The host holds a thing set on the table (`set_beside`, `set_between`) to the part of",
        "the table the task uses, which is one box, the same at every start. The table below gives that box as offsets from the",
        "centre of each thing a place may be given by, as the scene stands at each start before any operation: a thing set at",
        f"`[dx, dy]` from that centre is inside the box when both lie in the ranges given (and the offset is at most {operations.max_offset_m:g} m long).",
        "When an earlier operation of the trial moved the thing a place is given by, the box stays where it was. A thing set on",
        "another thing (`set_on`) is not held to the box: it has to come to rest on that thing.", "",
        "| start | offset from the centre of | dx from | dx to | dy from | dy to |", "|---|---|---|---|---|---|",
    ]
    for start in operations.starts:
        for name in operations.references:
            if name in (bounds.get(start) or {}):
                (dx0, dx1), (dy0, dy1) = bounds[start][name]
                lines.append(f"| `{start}` | {name} | {dx0:+.2f} | {dx1:+.2f} | {dy0:+.2f} | {dy1:+.2f} |")
    return "\n".join(lines) + "\n"


def operations_text(operations: Operations, bounds: Mapping[str, Mapping[str, Sequence[Sequence[float]]]] | None = None) -> str:
    """What a Proposer is told of the scene operations: their forms, their bounds, and what the host checks.

    ``bounds`` (framework 0.33.0, the user's instruction of 2026-11-29: "Make feasible scene operations and bounds
    visible"): by start and reference, where a thing set on the table stays inside the part of the table the task uses
    (:func:`bounds_of`). Without it the text is what it was.
    """
    things = ", ".join(f'"{name}"' for name in operations.movable)
    references = ", ".join(f'"{name}"' for name in operations.references)
    starts = ", ".join(f"`{name}`" for name in operations.starts)
    return f"""## The scene operations you may ask for

A trial begins from one of the development starts ({starts}): saved starts of this task as the benchmark has them,
whose looks are in `starts/`. Before the episode the host may set things, by at most {operations.max_operations}
operation(s) for a trial, applied in the order you give them. A trial without an operation runs from the start as it
is. Nothing changes during an episode.

Things an operation may set: {things}. Things a place may be given by: {references}. A thing is always set upright,
at rest, and nothing else is moved by the host. Lengths are metres in the robot's frame (x away from the robot, y to
its left), the frame the public tools use.

- `{{"op": "set_on", "thing": T, "on": R, "offset_m": [dx, dy]}}`: T stands on top of R, at R's centre moved by the
  offset (the offset may be left out).
- `{{"op": "set_beside", "thing": T, "of": R, "offset_m": [dx, dy]}}`: T stands on the table, at R's centre moved by
  the offset.
- `{{"op": "set_between", "thing": T, "from": A, "to": B, "fraction": f, "aside_m": s}}`: T stands on the table on
  the straight line from A's centre to B's centre, at the fraction f of the way (0 at A, 1 at B), moved s to the left
  of the direction from A to B (negative: to the right; `aside_m` may be left out).

No offset or `aside_m` is larger than {operations.max_offset_m:g} m in size. The host then lets the scene come to rest
without the robot and refuses a trial whose scene it cannot stand behind: a set thing that does not stand upright and
at rest, another thing that moved while the scene came to rest, a thing off the table or out of the robot's reach as
the task has it, or a scene in which the task is already complete. A refusal is told to you as a text about your
proposal, and a refused trial uses none of the trials that are left.
{bounds_text(bounds, operations)}"""


def operation_refusals(operation: Any, operations: Operations) -> list[str]:
    """Why one operation is not one of the registered forms within their bounds; empty when it is."""
    if not isinstance(operation, Mapping) or operation.get("op") not in OPERATION_FIELDS:
        return [f"an operation is a mapping whose `op` is one of {sorted(OPERATION_FIELDS)}"]
    kind = operation["op"]
    found = [f"`{key}` is not a field of `{kind}`" for key in sorted(set(operation) - set(OPERATION_FIELDS[kind]))]
    if operation.get("thing") not in operations.movable:
        found.append(f"`thing` is one of {list(operations.movable)}")
    for key in {"set_on": ("on",), "set_beside": ("of",), "set_between": ("from", "to")}[kind]:
        if operation.get(key) not in operations.references:
            found.append(f"`{key}` is one of {list(operations.references)}")
        elif operation.get(key) == operation.get("thing"):
            found.append(f"`{key}` names the thing that is set: a place is given by another thing")
    if kind == "set_between":
        fraction, aside = operation.get("fraction"), operation.get("aside_m", 0.0)
        if operation.get("from") == operation.get("to"):
            found.append("`from` and `to` are two different things")
        if not _number(fraction) or not 0.0 <= fraction <= 1.0:
            found.append("`fraction` is a number from 0 to 1")
        if not _number(aside) or abs(aside) > operations.max_offset_m:
            found.append(f"`aside_m` is a number of at most {operations.max_offset_m:g} in size")
    else:
        offset = operation.get("offset_m", [0.0, 0.0])
        if kind == "set_beside" and "offset_m" not in operation:
            found.append("`set_beside` gives `offset_m`: where beside the other thing")
        if not (isinstance(offset, Sequence) and not isinstance(offset, str) and len(offset) == 2 and all(_number(value) for value in offset)):
            found.append("`offset_m` is two numbers")
        elif math.hypot(*offset) > operations.max_offset_m:
            found.append(f"`offset_m` is at most {operations.max_offset_m:g} m long")
    return found


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class World(Protocol):
    """What the host's simulator gives the realisation of a trial. Names are the public names of the things."""

    def restore(self, start: str) -> None: ...
    def centre(self, thing: str) -> tuple[float, float]: ...
    def set_on(self, thing: str, support: str, xy: tuple[float, float]) -> None: ...
    def set_on_table(self, thing: str, xy: tuple[float, float]) -> None: ...
    def settle(self) -> None: ...
    def facts(self) -> dict[str, Any]: ...


def realise(world: World, trial: Mapping[str, Any]) -> dict[str, Any]:
    """Set up the scene of one trial in the host's simulator and tell what the simulator says of it.

    The start is restored, each operation is applied in turn (places are taken from the scene as it then is), and
    the scene is left to come to rest without the robot. Returns ``{"placed": {thing: [x, y]}, "facts": ...}`` with
    the world's own account (``world.facts()``), which :func:`feasibility_refusals` reads.
    """
    world.restore(trial["start"])
    placed: dict[str, list[float]] = {}
    for operation in trial.get("operations") or ():
        kind, thing = operation["op"], operation["thing"]
        if kind == "set_between":
            start, end = world.centre(operation["from"]), world.centre(operation["to"])
            along = (end[0] - start[0], end[1] - start[1])
            length = math.hypot(*along) or 1.0
            left = (-along[1] / length, along[0] / length)
            aside = float(operation.get("aside_m", 0.0))
            xy = (start[0] + operation["fraction"] * along[0] + aside * left[0], start[1] + operation["fraction"] * along[1] + aside * left[1])
            world.set_on_table(thing, xy)
        else:
            reference = world.centre(operation["on" if kind == "set_on" else "of"])
            offset = operation.get("offset_m", [0.0, 0.0])
            xy = (reference[0] + float(offset[0]), reference[1] + float(offset[1]))
            if kind == "set_on":
                world.set_on(thing, operation["on"], xy)
            else:
                world.set_on_table(thing, xy)
        placed[thing] = [round(xy[0], 4), round(xy[1], 4)]
    world.settle()
    return {"placed": placed, "facts": world.facts()}


def feasibility_refusals(trial: Mapping[str, Any], realised: Mapping[str, Any]) -> list[str]:
    """Why the host cannot stand behind the scene of a trial, as texts about the proposal; empty when it can.

    ``realised["facts"]`` is the world's account after the scene came to rest: ``things`` (by public name:
    ``upright``, ``at_rest``, ``on_the_table_or_a_support``, ``within_reach``, ``moved_while_settling_m``),
    ``goal_holds`` and ``moved_limit_m``. Nothing of it is told beyond these texts.
    """
    facts = realised["facts"]
    name = trial.get("name")
    set_things = [operation["thing"] for operation in trial.get("operations") or ()]
    found: list[str] = []
    for thing, told in sorted(facts["things"].items()):
        if thing in set_things:
            if not (told["upright"] and told["at_rest"]):
                found.append(f"trial `{name}`: the {thing} does not stand upright and at rest where it is set")
            if not told["on_the_table_or_a_support"]:
                found.append(f"trial `{name}`: the {thing} is not on the table or on the thing it is set on")
            if not told["within_reach"]:
                found.append(f"trial `{name}`: the {thing} is set outside the part of the table the task uses")
        elif told["moved_while_settling_m"] > facts["moved_limit_m"] or not told["upright_as_at_the_start"]:
            found.append(f"trial `{name}`: the {thing} moved while the scene came to rest: the operations disturb it")
    if facts["goal_holds"]:
        found.append(f"trial `{name}`: the task is already complete in this scene before the robot moves")
    return found


# ----------------------------------------------------------------------------------- the Proposer
def proposer_text(
    *,
    language: str,
    requirements: Sequence[str],
    operations: Operations,
    records: Sequence[str],
    covered: Mapping[str, str],
    trigger: str,
    trials_left: int,
    allowance_tokens: int,
    refusals: Sequence[str] = (),
    request: Mapping[str, Any] | None = None,
    cases: Mapping[str, Sequence[str]] | None = None,
    retained: bool = False,
    expectations: bool = False,
    scope: bool = False,
    quality: str | None = None,
    second: bool = False,
    bounds: Mapping[str, Mapping[str, Sequence[Sequence[float]]]] | None = None,
    asking: str | None = None,
    predictions: Sequence[str] = (),
) -> str:
    """The task of one Proposer session: the goal, what has been run, the operations, the budget and the hand-over.

    ``predictions`` (framework 0.47.0, :data:`PREDICTIONS_TOLD`): the lines of :func:`prediction_lines`, told after
    the reason the session is called, whatever that reason is. A session called because a skill ended otherwise than
    its declaration predicted reads that sentence and these lines, each for what it is. Without a line the text is
    what it was.

    ``second`` (framework 0.33.0, a cycle of the second version of this harness; the user's instruction of
    2026-11-29, PROJECT.md D82): the session is told that what to investigate is its choice whatever called it
    (:data:`PROPOSER_LATITUDE`), may be called to review a success (:data:`REVIEW_TRIGGER`), may leave questions it
    cannot express with the limitation that stops each (``unexpressed``), and is told that the Actor is called for a
    counterexample only and that its question reaches the Curator's history and never the Actor. ``bounds`` makes
    the feasible places visible (:func:`operations_text`); ``asking`` is the paragraph on asking the host whether a
    run met a principle (:func:`friday_agent.quality_feedback.request_text`), with ``quality.md`` in the workspace.

    ``quality`` (framework 0.32.0, the user's decision of 2026-11-27 16:00): the public quality principles every role
    is given, with the preference of this task when it has one, as :func:`friday_agent.quality_principles.block`
    renders them. They stand where the requirement lines stood, and ``requirements`` is then empty.

    ``scope`` (framework 0.32.0): the workspace holds ``use.md`` (:func:`use_text`), and the text says, in the user's
    words, that the Proposer may compare what the library documents with what the task registered and what the
    planner selected. Without it the text is what it was.

    ``cases`` (framework 0.31.0): by task, the cases of the catalog (``cases.md``) a trial of this session may name in
    place of a scene it sets up. ``retained``: the request comes from a Curator that keeps the library as it is, so
    that the published version alone is run. ``expectations``: the workspace holds what the Actor expected of its
    last revision and what the matched runs show of it (``current/expectations.md``, ``pairs.md``).

    With ``request`` (the trigger ``curator_request``) the trial is one the Curator asked for, to tell apart the
    explanations it names of what a shared skill does: the frozen candidate of the library is run from it, and the
    published version beside it, and the records go back to the Curator. No Actor session follows such a trial.
    """
    if trigger not in PROPOSER_TRIGGERS:
        raise ValueError(f"a Proposer session is opened on one of {PROPOSER_TRIGGERS}")
    if (trigger == "curator_request") != (request is not None):
        raise ValueError("a request of the Curator is what opens a session on `curator_request`, and nothing else does")
    if quality is not None and requirements:
        raise ValueError("a text is given requirement lines of the task or the quality principles, not both")
    required = "\n".join(f"> {line}" for line in requirements) if quality is None else quality
    listed = "\n".join(f"- `{name}`: {covered[name]}" for name in records) or "- (none)"
    why = {
        "no_experience": "The code that runs now has no development run of this task on record.",
        "contradicted_prediction": "In a run on record a skill ended otherwise than its declaration predicted (the planner's rows say which).",
        "task_not_completed": "A run on record of the code that runs now did not complete the task at its end.",
        "curator_request": (
            "The Curator, the role that maintains the skill library the tasks share, asks for a trial. The cases on record leave it "
            "more than one explanation of what a shared skill does, and the explanations would lead it to different decisions about "
            "the skill. What it asks is in `request.md`: what is uncertain, the explanations, and what result would change its decision."
        ),
        "untested_assumption": (
            "A skill the task registers, or one its last revision added or changed, has been selected in no run on record of the code that "
            "runs now; or the notes of that code name an assumption no run has checked; or the session that last revised the code expected "
            "a change under a condition that no matched run met (`current/expectations.md`)."
        ),
        "competing_explanations": "The runs on record leave more than one explanation of what was seen.",
        "open_question": "A question was left for a trial to answer (`questions.md`).",
        REVIEW_TRIGGER: (
            "The runs on record of the code that runs now completed the task, every skill in them ended as its declaration predicted, "
            "and the session that wrote the code left no question. Nothing on record calls for a trial: you are given the opportunity "
            "to review that success."
        ),
    }[trigger]
    if predictions:
        if request is not None:
            raise ValueError("what the last revision predicted is told to a session of a task's own, not to one that answers a request of the Curator")
        why += PREDICTIONS_TOLD + "\n".join(predictions)
    if second and request is None:
        why += "\n\n" + PROPOSER_LATITUDE
    if (trigger == REVIEW_TRIGGER or bounds is not None or asking is not None) and not second:
        raise ValueError("a review of a success, the visible bounds and the request about quality belong to the second version of the cycle's harness")
    given_for_a_request = "" if request is None else (
        "- `request.md`: the Curator's request, in its own words.\n"
        + (
            "- The Curator keeps the library as it is published (`current/library/`) and asks about that version.\n"
            if retained
            else "- `candidate/`: what the candidate of the library the Curator proposes says of itself (`README.md` and\n"
            "  `skill_model.json`). `current/library/` is the version published now.\n"
        )
    )
    if expectations:
        given_for_a_request += (
            "- `current/expectations.md`: what the session that last revised the code expected its changes to do, and what the\n"
            "  matched runs show of each expectation by a fixed rule. `pairs.md`: those matched runs side by side.\n"
        )
    selectable = {task: list(names) for task, names in (cases or {}).items() if names}
    catalog = "" if cases is None else (
        "- `cases.md`: the catalog of development cases the host can run again, by task, each with the scene it begins from\n"
        "  and the runs on record that began from it."
        + (" A trial of yours may name one of these in place of a scene you set up: " + "; ".join(f"task `{task}`: " + ", ".join(f"`{name}`" for name in names) for task, names in selectable.items()) + ".\n" if selectable else " None of them can be a trial of this session.\n")
    )
    use = "" if not scope else (
        "- `use.md`: for each run on record, which skills the library offered, which the task registered, and how often\n"
        "  the planner selected, executed and verified each. Made from the public records only.\n"
    )
    quoted = "\n".join(f"> {line}" for line in SCOPE_QUOTED)
    of_scope = "" if not scope else f"""## The library and what this task takes from it

`current/library/` says what each skill of the published library does and where it has been seen to hold.
`current/skill_model.json` says which of them this task registers, and `use.md` what the planner selected in each run
on record. You may compare the three. In the user's words, where "it" is you:

{quoted}

A trial of this kind is asked for like any other and within the same budget.

"""
    kind_of_trial = "development" if request is None else "verification"
    of_answers = "" if asking is None else (
        "- `quality.md`: what the host's evaluator answered when a session asked whether a run met one of the user's two\n"
        "  principles; a run and a principle that are not listed were not asked about.\n"
    )
    unexpressed = "" if not second else (
        "- `unexpressed` (may be left out): questions worth a trial that the operations above cannot set up, each\n"
        "  `{\"question\": ..., \"limitation\": what a trial of it would need that you may not ask for}`. They are kept on\n"
        "  record with the limitation, whatever you decide, and use no trial.\n"
    )
    used_second = (
        "The host checks that each trial is one you may ask for and that its scene can be stood behind, and runs the frozen\n"
        "code once from each, before anything is revised. A run is a counterexample when the task was not completed at its end,\n"
        "when a skill in it ended otherwise than its declaration predicts, or when the evaluator answered `violated` to a\n"
        "request about it. When a run of your trials is one, or a run on record that the Actor has not yet been given is one,\n"
        "the Actor is given the task, the look at the start of each run of your trials and the public records, under names of\n"
        "the host's, and diagnoses them without your question, your explanations or your expectations; its revision is frozen\n"
        "and run from the same trials and from the development starts. When no run is a counterexample, the frozen code has\n"
        "handled your trials: no Actor session follows, and what they establish about the scope of that code is put on\n"
        "record. Your proposal is part of the development history the role that maintains the shared library is given;\n"
        "nothing of it reaches the Actor. You will be given the records in turn if you are called again."
    )
    used = (
        "The host checks that each trial is one you may ask for and that its scene can be stood behind, and runs the frozen\n"
        "code once from each. The Actor is then given the task and the public record of each run, under a name of the host's,\n"
        "and diagnoses it without your question, your explanations or your expectations: what you write is kept on the host\n"
        "and reaches no other role. You will be given the records in turn if you are called again."
        if request is None and not second
        else used_second
        if request is None
        else "The host checks that each trial is one you may ask for and that its scene can be stood behind. It then runs the task's\n"
        + ("frozen code from each trial with the published version of the library, which the Curator keeps. The public\n" if retained else "frozen code from each trial with the candidate of the library, and with the published version beside it. The public\n")
        + "records of those runs go back to the Curator with your proposal, and the Curator decides what they mean for the skill.\n"
        "No Actor session is opened for a trial of this kind, and nothing of it reaches the Actor. If no trial you may ask for\n"
        "would tell the explanations apart, say so and stop: the Curator then limits its claim."
    )
    text = f"""# Choosing the next development trial

## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> {language}

Every episode has to meet these requirements, given by the user:

{required}

The code that runs is frozen between sessions: a declaration of skills, the programs behind them and a monitor. A
planner chooses and binds the skills in each episode from what it observes. No model is called during an episode.
Another role, the Actor, reads the public records of the runs and revises that code. You do not: you decide what is
run next, so that what is run is worth learning from.

## Why you are called now

{why}

## What you are given

- `current/`: what the code that runs now declares: `skill_model.json` (the skills the task registers, with their
  conditions and predicted effects), `notes.md` when the session that wrote it left one (what it assumed and could
  not check), and `library/` (the shared skill library the task takes skills from: `README.md` and
  `skill_model.json`). The programs themselves are not given.
- `records/`: one digest for each run on record, made from its public record only, and `index.md` with one line for
  each. They restate rows of the records and add no judgement.
- `feedback.md`: whether the task was completed at the end of each run. You are not told how a run was judged
  against the requirements.
- `starts/`: one look at each development start, as the public tools gave it at a reset, before any action.
{use}{catalog}{given_for_a_request}{of_answers}
The runs on record, and the scene each began from:

{listed}

{operations_text(operations, bounds)}
{of_scope}## The budget

{trials_left} {kind_of_trial} trial(s) are left in this cycle; a proposal asks for at most
{operations.max_trials_per_proposal}, for instance a case and its control. This session may use
{allowance_tokens:,} tokens; a session that reaches that is stopped, and what `/work/out` holds then is what is taken.

## What you hand over

Write `/work/out/{PROPOSAL_FILE}`, one JSON object:

- `decision`: `"trial"` or `"stop"`. In the user's words: "{PROPOSER_CHOICES}" Stopping is right when no trial you
  may ask for would tell something the records do not already tell.
- `question`: what the trial is to settle, in a sentence or two.
- `evidence`: the names of the runs on record your question rests on (may be empty when there is none).
- `explanations`: the different accounts the trial would tell apart, at least one.
- `trials`: for `"trial"`, a list of `{{"name": ..., "start": ..., "operations": [...], "kind": "case" or "control"}}`.
  A name is lower-case letters, digits and `-`, at most {NAME_LENGTH} characters. A trial that runs a case of the
  catalog as it is registered names it in place of a start and operations:
  `{{"name": ..., "case": {{"task": ..., "case": ...}}, "kind": ...}}`.
- `expected`: for each trial and each explanation, what that explanation predicts would be seen in the public record
  of that trial, as `{{"trial": name, "if": the number of the explanation in `explanations` (1 for the first),
  "observable": what the record would show}}`. With more than one explanation, at least one trial has to show
  something different under two of them: a trial every explanation predicts alike tells none apart.
- `reason`: why this is the most informative use of a trial now, or why to stop.
{unexpressed}
{"" if asking is None else asking + chr(10)}## How your proposal is used

{used}
"""
    if refusals:
        text = text.rstrip("\n") + "\n\n## What the host refused\n\nYour last proposal was refused; nothing of it was run. The refusals, as texts about your proposal:\n\n" + "".join(f"- {line}\n" for line in refusals)
    return text


def proposal_refusals(proposal: Any, *, operations: Operations, records: Sequence[str], trials_left: int, cases: Mapping[str, Sequence[str]] | None = None) -> list[str]:
    """Why a proposal cannot be taken, as texts about the proposal only; empty when it can. Static: nothing is run.

    ``cases``: by task, the cases of the catalog a trial of this session may name (framework 0.31.0). Since 0.31.0
    ``expected`` says for every trial what every explanation predicts, and with more than one explanation at least
    one trial is predicted differently by two of them.
    """
    if not isinstance(proposal, Mapping):
        return [f"`{PROPOSAL_FILE}` is one JSON object"]
    found: list[str] = []
    decision = proposal.get("decision")
    if decision not in ("trial", "stop"):
        found.append('`decision` is "trial" or "stop"')
    for key in ("question", "reason"):
        if not isinstance(proposal.get(key), str) or not proposal[key].strip():
            found.append(f"`{key}` is a text that says something")
    evidence = proposal.get("evidence")
    if not isinstance(evidence, list) or not all(isinstance(name, str) for name in evidence):
        found.append("`evidence` is a list of names of runs on record")
    else:
        found += [f"`evidence` names `{name}`, which is no run on record" for name in evidence if name not in records]
    explanations = proposal.get("explanations")
    if not isinstance(explanations, list) or not explanations or not all(isinstance(item, str) and item.strip() for item in explanations):
        found.append("`explanations` is a list of at least one account")
    found += unexpressed_refusals(proposal.get("unexpressed"))
    trials = proposal.get("trials")
    if decision == "stop":
        if trials:
            found.append("a proposal to stop asks for no trial")
        return found
    if not isinstance(trials, list) or not trials:
        return [*found, "a proposal of a trial lists at least one under `trials`"]
    if len(trials) > operations.max_trials_per_proposal:
        found.append(f"a proposal asks for at most {operations.max_trials_per_proposal} trial(s)")
    if len(trials) > trials_left:
        found.append(f"{trials_left} trial(s) are left in this cycle")
    names: list[str] = []
    for index, trial in enumerate(trials):
        if not isinstance(trial, Mapping):
            found.append(f"trial {index + 1} is a mapping")
            continue
        name = trial.get("name")
        if not isinstance(name, str) or not _NAME.fullmatch(name) or name in names:
            found.append(f"trial {index + 1}: `name` is lower-case letters, digits and '-', at most {NAME_LENGTH} characters, and no two trials share one")
        names.append(name if isinstance(name, str) else "")
        found += [f"trial `{name}`: `{key}` is not a field of a trial" for key in sorted(set(trial) - {"name", "start", "operations", "kind", "case"})]
        if trial.get("kind") not in ("case", "control"):
            found.append(f'trial `{name}`: `kind` is "case" or "control"')
        if "case" in trial:
            asked_case = trial["case"]
            if "start" in trial or trial.get("operations"):
                found.append(f"trial `{name}`: a trial names a case of the catalog, or a start with operations, not both")
            if not isinstance(asked_case, Mapping) or asked_case.get("case") not in ((cases or {}).get(asked_case.get("task")) or ()):
                found.append(f"trial `{name}`: `case` is `{{task, case}}`, a case of the catalog a trial of this session may name (`cases.md`)")
            continue
        if trial.get("start") not in operations.starts:
            found.append(f"trial `{name}`: `start` is one of {list(operations.starts)}")
        asked = trial.get("operations", [])
        if not isinstance(asked, list) or len(asked) > operations.max_operations:
            found.append(f"trial `{name}`: `operations` is a list of at most {operations.max_operations}")
            continue
        for operation in asked:
            found += [f"trial `{name}`: {text}" for text in operation_refusals(operation, operations)]
    expected = proposal.get("expected")
    count = len(explanations) if isinstance(explanations, list) else 0
    if not isinstance(expected, list) or not all(
        isinstance(item, Mapping) and item.get("trial") in names and isinstance(item.get("observable"), str) and item["observable"].strip()
        and type(item.get("if")) is int and 1 <= item["if"] <= count
        for item in expected
    ):
        found.append("`expected` is a list of `{trial, if, observable}`: `trial` one of the trials, `if` the number of an explanation (1 for the first), `observable` what the record would show")
        return found
    said = {(item["trial"], item["if"]): " ".join(item["observable"].lower().split()) for item in expected}
    found += [f"`expected`: nothing says what explanation {number} predicts for trial `{name}`" for name in names for number in range(1, count + 1) if (name, number) not in said]
    if count >= 2 and not found and not any(len({said[(name, number)] for number in range(1, count + 1)}) > 1 for name in names):
        found.append("`expected`: every explanation predicts the same observable for every trial, so no trial would tell them apart")
    return found


def unexpressed_refusals(unexpressed: Any) -> list[str]:
    """Why the questions a proposal says it cannot express are not in the form asked for; empty when they are (or none is given)."""
    if unexpressed is None:
        return []
    if not isinstance(unexpressed, list) or not all(
        isinstance(item, Mapping) and set(item) <= {"question", "limitation"} and all(isinstance(item.get(key), str) and item[key].strip() for key in ("question", "limitation"))
        for item in unexpressed
    ):
        return ["`unexpressed` is a list of `{question, limitation}`, each a text that says something"]
    return []


def proposal_words(proposal: Mapping[str, Any]) -> list[str]:
    """The texts of a proposal that reach no other role: its question, explanations, expectations, reason and trial names."""
    words = [proposal.get("question"), proposal.get("reason"), *(proposal.get("explanations") or ())]
    for item in proposal.get("unexpressed") or ():
        words += [item.get("question"), item.get("limitation")] if isinstance(item, Mapping) else []
    words += [item.get("observable") for item in proposal.get("expected") or () if isinstance(item, Mapping)]
    words += [item.get("if") for item in proposal.get("expected") or () if isinstance(item, Mapping)]
    words += [trial.get("name") for trial in proposal.get("trials") or () if isinstance(trial, Mapping)]
    return sorted({text.strip() for text in words if isinstance(text, str) and len(text.strip()) >= 4})


def leaks(workspace: Path | str, forbidden: Sequence[str], *, but: Sequence[str] = ()) -> list[str]:
    """The files of a workspace that hold one of the ``forbidden`` texts, with the text found. Read as bytes.

    The check before a session starts: of an Actor's workspace against the words of the Proposer
    (:func:`proposal_words`), and of every role's workspace against what is sealed (the follow-up goal, the names
    only the host uses). Case is ignored; a text shorter than four characters is not looked for.

    ``but`` (framework 0.46.1): the SHA-256 of files whose content is not looked into, because they are copies, to
    the byte, of what the role of the workspace wrote itself. The name of such a file is looked at as any other.

    Framework 0.59.3: the files are read by a few threads side by side (:func:`friday_agent.side_by_side.in_order`)
    instead of one after another. Every file is read whole, as it was, and what is found is gathered in the order
    of the files, so what is returned is what :func:`_leaks_in_turn`, the code of 0.59.2, returns, in the same
    order; a file that cannot be read raises what it raised, and it is the first such file in that order. Nothing of
    a reading is kept: whoever closes the workspace afterwards (:func:`_close`) reads every file again, as before,
    and finds in memory what was read here a moment ago. With no threads to use (``FRIDAY_HOST_WORKERS=0``) the
    files are read by :func:`_leaks_in_turn`.
    """
    count = side_by_side.workers()
    if not count:
        return _leaks_in_turn(workspace, forbidden, but=but)
    needles = [(text, text.lower().encode("utf-8")) for text in forbidden if isinstance(text, str) and len(text.strip()) >= 4]
    own = set(but)
    root = Path(workspace)
    below = _below(root)

    def one(path: Path) -> list[str]:
        with open(path, "rb") as stream, side_by_side.room(os.fstat(stream.fileno()).st_size):
            raw = stream.read()
            name = below(path) if needles else ""
            hits: list[str] = []
            if needles and not (own and hashlib.sha256(raw).hexdigest() in own):
                hits = _texts_in(raw, name, needles)
            del raw
        if needles:
            named = name.lower().encode("utf-8")
            hits += [f"{name} (its name): {text!r}" for text, needle in needles if needle in named]
        return hits

    found: list[str] = []
    for hits in side_by_side.in_order(sorted(item for item in root.rglob("*") if item.is_file()), one, count=count):
        found += hits
    return found


def _texts_in(raw: bytes, name: str, needles: Sequence[tuple[str, bytes]]) -> list[str]:
    """The texts of ``needles`` that the bytes of a file hold, case ignored, as :func:`leaks` tells them."""
    data = raw.lower()
    return [f"{name}: {text!r}" for text, needle in needles if needle in data]


def _leaks_in_turn(workspace: Path | str, forbidden: Sequence[str], *, but: Sequence[str] = ()) -> list[str]:
    """:func:`leaks` as 0.59.2 ran it: one file after another, in this thread. The code is left as it was, to compare with and to fall back on."""
    needles = [(text, text.lower().encode("utf-8")) for text in forbidden if isinstance(text, str) and len(text.strip()) >= 4]
    own = set(but)
    found: list[str] = []
    root = Path(workspace)
    below = _below(root)
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        raw = path.read_bytes()
        # Framework 0.59.2: the name of a file below the workspace is made once for the file (0.59.1 made it again for every text looked for).
        name = below(path) if needles else ""
        if not (own and hashlib.sha256(raw).hexdigest() in own):
            data = raw.lower()
            found += [f"{name}: {text!r}" for text, needle in needles if needle in data]
        if needles:
            named = name.lower().encode("utf-8")
            found += [f"{name} (its name): {text!r}" for text, needle in needles if needle in named]
    return found


def neutral_names(trials: Sequence[Mapping[str, Any]], *, taken: Sequence[str] = (), prefix: str = "d") -> dict[str, str]:
    """The names under which the runs of the trials are handed on: by their order in the cycle, never the Proposer's."""
    count = len(taken)
    return {trial["name"]: f"{prefix}{count + index + 1:02d}" for index, trial in enumerate(trials)}


# ----------------------------------------------------------------------------------- the Curator
def curator_text(
    *,
    version: str,
    package_files: Sequence[str],
    tasks: Mapping[str, Mapping[str, Any]],
    trigger: str,
    history: Sequence[str],
    allowance_tokens: int,
    refusals: Sequence[str] = (),
    limits: Mapping[str, int] | None = None,
    returned: Sequence[str] = (),
    used_ids: Sequence[str] = (),
    triggers: Mapping[str, Sequence[str]] | None = None,
    local: Sequence[Mapping[str, Any]] = (),
    retained: bool = False,
    quality: str | None = None,
    second: bool = False,
    asking: str | None = None,
    answers_back: int = 0,
    continues: bool = False,
    asked: bool = False,
    observations: bool = False,
    restored_answers: int = 0,
    revision_awaits_approval: bool = False,
    consolidation: Sequence[str] = (),
) -> str:
    """The task of one Curator session: the library, the tasks that use it, their records, the checks, the hand-over.

    Framework 0.39.0, for a session that is returned results: ``asked`` (the user asks something of it, which
    ``question.md`` holds, and it answers in ``out/answer.md`` before it opens this text); ``observations`` (the host
    gives it what it established independently about the runs, ``verification/observations.md``);
    ``restored_answers`` (answers about quality that were on record before its last session and were not given to
    it); ``revision_awaits_approval`` (a candidate changed now is recorded and not run: the registration leaves a
    change, its retest and its cost to the user). An entry and a check may name a function of the package that is
    no shared skill, which the form says to every session.

    ``continues`` (framework 0.38.0): the session continues from a hand-over of an earlier session of the Curator, which
    it is given as ``previous/`` with the package of that hand-over to change or to leave, and answers the user's
    question (``question.md``) before it opens this text. It is opened on ``continuation`` and on nothing else.

    ``second`` (framework 0.33.0, a cycle of the second version of this harness; the user's instruction of
    2026-11-29, PROJECT.md D82): the session is given the development history (``history.md``) and the answers on
    record about quality (``quality.md``); an entry no record ran is named ``untested`` and says what would change
    the Curator's mind; the same frozen candidate can be connected to an isolated copy of the part of any task
    listed, one session of the Actor for each; and what comes back of a check tells the program's own check of an
    effect apart from what the independent evaluator observed. ``asking`` is the paragraph on asking the host
    whether a run met a principle (:func:`friday_agent.quality_feedback.request_text`).

    ``quality`` (framework 0.32.0, the user's decision of 2026-11-27 16:00): the public quality principles every role
    is given (:func:`friday_agent.quality_principles.block` with no preference). The text then says them once, as
    what every episode of every task has to meet, and names with each task the preference it adds (a task's
    ``preferences``). Without it the text is what it was.

    Framework 0.31.0: ``triggers`` are all the triggers that hold now, each with what it rests on (the session is
    told every one, and ``trigger`` names the first by the fixed order); ``local`` are the skills of the tasks' own
    that await a decision of this session (``task``, ``skill``, ``why``), which ``local_skills.md`` lists with their
    records; ``retained`` says that the checks which came back were asked about the published version, kept as it is.

    ``limits`` is what this session may still ask of the host: ``runs`` (runs of the evaluator), ``proposer_requests``,
    ``sessions_after_this`` (further sessions of the Curator that can return results to it) and ``adaptations``
    (sessions of the Actor that adapt the part of a task to a candidate). ``returned`` are the checks whose results
    this session is returned (``verification/``); ``used_ids`` the names of checks it may not use again.
    """
    if trigger not in CURATOR_TRIGGERS:
        raise ValueError(f"a Curator session is opened on one of {CURATOR_TRIGGERS}")
    if answers_back and not second:
        raise ValueError("answers about quality come back in the second version of the cycle's harness")
    if (trigger == "verification_results") != bool(returned or answers_back):
        raise ValueError("results that are returned are what opens a session on `verification_results`, and nothing else does")
    if asking is not None and not second:
        raise ValueError("the request about quality belongs to the second version of the cycle's harness")
    if (trigger == "continuation") != bool(continues):
        raise ValueError("a hand-over that is continued is what opens a session on `continuation`, and nothing else does")
    if (asked or observations or restored_answers or revision_awaits_approval or consolidation) and trigger != "verification_results":
        raise ValueError("a question of the user, the host's own observations, restored answers, a revision that awaits approval and what a copy took over belong to a session that is returned results")
    of_tasks = ", ".join(f"`{name}`" for name in consolidation)
    consolidation_form = "" if not consolidation else CONSOLIDATION_FORM.format(tasks=of_tasks)
    limits = {"runs": 0, "proposer_requests": 0, "sessions_after_this": 0, "adaptations": 0, **(limits or {})}
    package = ", ".join(f"`library/{name}`" for name in package_files)
    from friday_agent.common_package import COMMON_FILE

    of_common = COMMON_FILE_WORDS.format(file=COMMON_FILE) if COMMON_FILE in package_files else ""
    listed = "\n".join(
        f'- `tasks/{name}/`: the robot is told "{task["language"]}".'
        + ("".join(f' For this task the user adds: "{line}"' for line in task.get("preferences") or ()) if quality is not None else "")
        + " `part/` is the part of the task that runs now with the library"
        + (f"; `earlier/` holds {len(task['earlier'])} earlier version(s) of that part, oldest first ({', '.join(task['earlier'])})" if task.get("earlier") else "")
        + f"; `records/` holds one digest for each of {len(task['records'])} run(s) on record and `index.md`; `feedback.md` says whether the task was completed at the end of each."
        for name, task in tasks.items()
    )
    from friday_agent import across_tasks, cycle_four

    why = {
        "continuation": (
            f"This session continues from the hand-over of your last session (`previous/{CURATION_FILE}`). When you made it, no further session\n"
            "of yours could be opened, so nothing that needed a run could be asked for. That has changed: this session may ask for\n"
            "the parts of two tasks to be adapted and for runs of the evaluator, within the limits this text names, and the results\n"
            f"come back to you in a further session of yours. `{QUESTION_FILE}` holds the question the user asks of this session, and\n"
            f"`/work/out/{ANSWER_FILE}` the answer you wrote before you opened this file."
        ),
        "local_revision_may_transfer": "The part of a task was revised on its own records since the library was last published: a local revision may hold for other tasks.",
        "task_skill_not_considered": "A skill of a task's own has been executed in runs on record, and no session of yours has yet decided whether it, or something of it, belongs in the shared library (`local_skills.md`).",
        "new_evidence_on_a_decision": "Runs on record since an earlier decision of yours about a skill of a task's own show that skill in a way the records of that decision did not: another ending, or a revised part (`local_skills.md`).",
        across_tasks.TRIGGER: across_tasks.TRIGGER_WORDS,
        "common_behaviour_in_different_tasks": "Runs of different tasks on record move the arm through the same functions of the library without a shared skill naming what they do (`invocations.md`).",
        "evidence_challenges_a_shared_skill": "In a run on record a shared skill ended otherwise than its entry predicts (`invocations.md` and the planner's rows in the digests).",
        "verification_results": "The checks you asked for in your last session have come back (`verification/`).",
    }
    why.update(cycle_four.TRIGGER_WORDS)
    also = [name for name in CURATOR_TRIGGERS if name in (triggers or {}) and name != trigger]
    why = why[trigger] + ("".join(f"\n\nThis holds as well: {why[name]}" for name in also) if also else "")
    awaiting = "\n".join(f"  - task `{item['task']}`, skill `{item['skill']}`: {item['why']}" for item in local)
    of_local = "" if not local else f"""
## The skills of the tasks' own

A task's part declares skills of its own beside the ones it takes from the library. `local_skills.md` lists them with
the runs in which each was executed and what the records show of it. These await a decision of this session:

{awaiting}

In the user's words: "It may share a whole skill, a condition, a check, or a supported scope restriction, or keep the
knowledge local." Say for each which it is (`considered`). To keep the knowledge local is a decision like the others.
The parts of the tasks stay as they are either way: what you share is written into the package.
"""
    back_version = (
        "You kept the library as it is, so the runs were made with the published version, and `/work/out/package/` holds a copy of it for you to change or to leave."
        if retained
        else "`/work/out/package/` holds the candidate you handed over, for you to change or to leave."
    )
    told = "\n".join(f"- {line}" for line in history) or "- (this is the first version)"
    after = (
        f"After this session {limits['sessions_after_this']} more session(s) of yours can be opened to return results to you."
        if limits["sessions_after_this"] > 0
        else "No further session of yours can be opened after this one, so a check of the kinds `evaluator` or `proposer` asked for now is "
        "not run: record what is uncertain in `tested_limits` and limit the claim accordingly."
    )
    came_back_second = "" if not second else (
        "For each run the index tells the program's own check of the skill (`verified`) apart from what the independent evaluator\n"
        "observed (`completed`, and each of the two principles as `met`, `violated` or `undetermined`), names every skill the run\n"
        "executed, and says whether the part that ran is the one that runs now or a copy adapted to your candidate.\n"
        "`verification/adapters.md` says for each adapted copy what changed and what the part supplies to the candidate.\n"
        + ("" if not limits.get("revised_candidate") else REVISION_AWAITS_APPROVAL if revision_awaits_approval else
           "The copies were adapted to the candidate as you handed it over. If you change `/work/out/package/` now, no run has\n"
           "executed what you hand over: the host records that version as awaiting validation, runs none of it and adapts no part\n"
           "to it in this cycle, and whether it is validated is decided after the cycle. Say in `summary` what a validation of it\n"
           "would have to show.\n")
        + ("" if not consolidation else CONSOLIDATION_TOLD.format(tasks=of_tasks))
        + ("" if not observations else
           "`verification/observations.md` holds what the host established about each run of the checks independently of what the\n"
           "program concluded, and says how. It is feedback for this session, beside the public records.\n")
        + ("" if not restored_answers else
           f"`quality.md` holds {restored_answers} answer(s) that were on record before your last session and were not in the `quality.md` that\n"
           "session was given: a fault of the host. Each is marked there with the time it was put on record.\n")
    )
    asked_first = "" if not asked else (
        f"`{QUESTION_FILE}` holds what the user asks of this session and what the host has to tell you of your last hand-over, and\n"
        f"`/work/out/{ANSWER_FILE}` the answer you wrote before you opened this file. Leave it as you wrote it. Where what you hand over\n"
        "differs from that answer, say in `summary` how and why.\n"
    )
    # Framework 0.33.2 (the user, 2026-11-29 23:54: "Give the Curator all 30 answers in the usual public format, linked to their
    # runs and principles. Keep the host's diagnosis private and leave the comparison between tasks to the Curator. A run-level
    # violation alone does not identify which skill caused it."): the answers to what the session before this one asked about
    # quality come back with whatever else comes back, and by themselves when nothing else does.
    answers_came = "" if not answers_back else (
        f"You asked the host in your last session whether runs met a principle. The {answers_back} answer(s) are in `quality.md`, each with\n"
        "its run and its principle, beside the answers that were on record before. An answer is about a whole run. In the user's\n"
        f'words: "{ANSWERS_ARE_OF_RUNS}" What an answer means for a claim of yours is yours to work out from the public records.\n'
    )
    back = ""
    if answers_back and not returned:
        back = f"""
## What came back

`previous/{CURATION_FILE}` is what you handed over in your last session. {back_version}
{answers_came}
The decision is yours: the host tells you what its evaluator answered, not what to conclude.
"""
    if returned:
        ids = ", ".join(f"`{name}`" for name in returned)
        back = f"""
## What came back

You asked for checks in your last session. `previous/{CURATION_FILE}` is what you handed over then.
{back_version} `verification/index.md` says
for each check ({ids}): the version it was run with, the prediction you put under test, what was run and what each
run showed, with the published version beside a candidate where it was run, what the records you named show against
what you said they show, which runs were not valid, and what could not be run and why.
`verification/records/` holds one digest for each run, made from its public record only, and `verification/feedback.md`
whether the task was completed at the end of each. A trial the Proposer designed for you comes with its proposal
(`verification/proposals/`).
{came_back_second}{answers_came}{asked_first}
In the user's words: "{CURATOR_AFTER}" Say so for every check that came back (`verdicts`). The decision is yours: the
host tells you what the runs showed, not what to conclude.
"""
    if continues:
        back = f"""
## What you continue from

`previous/{CURATION_FILE}` is what you handed over in your last session, as you wrote it, and `/work/out/package/` holds the
package you handed over with it, for you to change or to leave. The checks of that hand-over and of the one before it
were answered then: the runs that were made for them are among the records of their tasks (`tasks/`), and what you
concluded from them is in that hand-over. What you hand over now is a hand-over of its own, in the form this text
describes.

Leave `/work/out/{ANSWER_FILE}` as you wrote it. Where what you hand over differs from that answer, say in `summary` how and why.
"""
    of_history = "" if not second else (
        "- `history.md`: the development history, rebuilt at each of your sessions from the host's records: for every task, the\n"
        "  versions of its part and every development run on record with the scene it began from, the code and the version of\n"
        "  the library that ran, and what its public record shows; every question a session of the Proposer, of the Actor or of\n"
        "  yours put to a trial or a check, with what became of it (run, refused by the host, not valid, not run); every revision\n"
        "  of a part with what its session expected and what matched runs showed; and every candidate of the library with its\n"
        "  checks, the adaptations made for it and the host's decision. `history/proposals/` holds the Proposer's proposals in\n"
        "  full. The runs the host makes for its own decision on a candidate, and sealed tests, are no part of it.\n"
        "- `quality.md`: what the host's evaluator answered when a session asked whether a run met one of the user's two\n"
        "  principles; a run and a principle that are not listed were not asked about.\n"
    )
    beyond = "`feedback.md`" if not second else "`feedback.md` and the answers of `quality.md`"
    template = "share something executable that the records support: a skill, a condition, a check, or a part of one." if not second else (
        "share something executable: a skill, a condition, a check, or a part of one. It may be code that no record\n"
        "  has run yet. Say so (`status`): it is then an explicitly untested candidate, a hypothesis of yours, and the checks you\n"
        "  ask for are what tests it. To conclude that a behaviour is better kept in its task is as good an outcome."
    )
    # Framework 0.33.1 (the user, 2026-11-29 19:36): "Before testing, record what effect the candidate is expected to produce in
    # each task." The expectation is the Curator's, said for each task before anything is run, and kept from the Actor.
    adaptations_form = '  - `adaptations`: a list of `{"task": name, "what": text}`, empty when no part has to change.' if not second else (
        '  - `adaptations`: a list of `{"task": name, "what": text, "expected_effect": text}`, empty when no part has to change.\n'
        "    `what` is what the Actor is given. `expected_effect` is put on record before anything is run and is not given to\n"
        "    the Actor: what your candidate is expected to do in that task once the part is connected to it, which of its\n"
        "    entries the planner should select there and from what kind of start, and what in a record would show its effect."
    )
    adapting = (
        f"which and how (`adaptations`): the Actor makes that change as a session of its own, and {limits['adaptations']} such\n"
        "session(s) can be opened in this cycle. A skill that no part registers is executed by no run."
        if not second else
        f"which and how (`adaptations`): the Actor makes that change as a session of its own, one session for one task, and\n"
        f"{limits['adaptations']} such session(s) can be opened in this cycle, for any of the tasks listed above. Each session connects\n"
        "the same frozen candidate to a copy of the part of its task; the part that runs now stays as it is, and the host records\n"
        "what the copy changed. A claim about two tasks is tested by connecting the candidate to both. A skill that no part\n"
        "registers is executed by no run."
    )
    evaluator_more = "" if not second else (
        " With the published version beside it, the same case is\n  run by the part as it runs now with the published library, and by the copy of the part that was adapted to your candidate\n"
        "  (or the part as it is, where none was) with the candidate: a matched pair from one start."
    )
    comes_back = "" if not second else """
What comes back of a run of a check tells apart two kinds of evidence. From the public record: whether the skill under
test was selected and executed, and whether its predicted effect was confirmed, which is the program's own check, made
by the planner from the facts the part of the task observes. From the independent evaluator: whether the task was
completed at the end, and whether the episode met each of the user's two principles. For a task whose part was adapted,
`verification/adapters.md` says what the adaptation changed, what the part supplies to your candidate and which of the
control steps of the skill were sent by the candidate's own functions.
"""
    status_field = "" if not second else (
        ' "status": "supported" when a record you were given ran this code and "untested" when none did,\n'
        '    "would_change": what evidence would change your mind about the entry,'
    )
    package_rule = "" if not second else (
        "\nThe package is read by sessions of the Actor, which are given none of the Proposer's words: no file of\n"
        "`/work/out/package` may repeat a sentence of a proposal or the name the Proposer gave a trial. A package that does is\n"
        "refused.\n"
    )
    level_untested = "" if not second else "`untested` while no run on record has executed the code behind it, "
    of_quality = "" if quality is None else f"""
## Requirements given by the user

Besides its instruction, every episode of every task has to meet these requirements, given by the user:

{quality}

Where a task adds a preference of its own, it is told with the task below.
"""
    text = f"""# Maintaining the shared skill library

## What the library is

Friday's tasks share a skill library: one package of code with a declaration of the skills it shares and its own
usage documentation. A task registers a shared skill by naming it in its declaration; in an episode a planner
chooses and binds the registered skills from what it observes, and the code runs frozen, with no model call. When a
new task is prepared, the session that prepares it is given the library as it is published ({package}), and decides
from that what to register. What a later task can take from the library is therefore what the package and its own
documentation say and do.

The version published now is `{version}`. Its history:

{told}
{of_quality}
## Why you are called now

{why}

## What you are given

- `library/`: version `{version}`, as published. It is for reading.
- `/work/out/package/`: {"the package you handed over last" if continues else "the candidate you handed over last" if (returned or answers_back) else "a copy of it"}, for you to change.
{of_common}{listed}
- `invocations.md`: for each run on record, which skills were registered, selected, executed and verified, and which
  functions of the library sent the control steps of each executed skill. Made from the public records only.
- `cases.md`: the catalog of development cases the host can run again, by task, each with the scene it begins from
  and the runs on record that began from it.
- `pairs.md`: matched runs side by side (the same start, the code before a change and after it), with the planner's
  counters and the control steps of each.
{of_history}- `skill_guide.md`: how a skill model is written, checked and run by the planner; section 12 says how the package
  runs with the part of a task.

The records are development records. Nothing here says how a run was judged against its requirements beyond
{beyond}.
{back}{of_local}
## What you may decide

In the user's words: "{CURATOR_CHOICES}" Keeping the library as it is is a decision like the others.

- `template`: {template}
- `narrow`: keep a shared skill and narrow what it is said to hold for. A narrowing can be executable (a condition in
  its entry, which is then a changed implementation and is run again), or a claim of scope that leaves the code and
  the entry as they are (`scopes`), which the host checks against the records you cite and nothing else.
- `split`: make of one shared skill several with different scopes.
- `withdraw`: take a shared skill out, with the records that speak against it.
- `retain`: leave the library as it is.

"{CURATOR_ABSTRACTION}" How general an entry is said to be is your decision, and the records decide it: an entry the
records support for one kind of thing only is as good an outcome as a wider one.

The parts of the tasks are not yours to change. If a change of the library needs the part of a task to change, say
{adapting}
{package_rule}
## Your claims and how they are checked

In the user's words: "{CURATOR_OWNERSHIP}" You are the Curator. The evaluator is the host: it runs frozen code and
returns to you what the public records show.

A claim about a shared skill is what its entry and the documentation say it does and holds for. For each question
your claim leaves open, say which of three ways answers it (`checks`):

- `existing_evidence`. "{ROUTING_RULE["existing_evidence"]}" The host compares the code behind the skill in the
  package that produced each record you name with the code behind it in `/work/out/package`: a record of other code
  does not answer for yours, and is told to you as such. You say what the records show of the skill (`shows`), and
  the host reads the same from the planner's rows: when a record shows otherwise, the check comes back to you.
- `evaluator`. "{ROUTING_RULE["evaluator"]}" You name cases of `cases.md`. The host runs the frozen code of the task
  from each with `/work/out/package`, and with the published version beside it when you ask for that.{evaluator_more}
- `proposer`. "{ROUTING_RULE["proposer"]}" You do not design the trial.
{comes_back}
A check is about the package you hand over. With `retain` that is the published version: you can keep the library as
it is and still ask the evaluator or the Proposer about it, and the result comes back to you. A run that is not valid
(a fault of the simulator or of a service, not of the code) is made once more and is told to you as not valid.

This session may ask for at most {limits["runs"]} run(s) of the evaluator in all (a case run with the published
version beside the candidate counts twice) and for at most {limits["proposer_requests"]} trial request(s) to the
Proposer. {after}

## What you hand over

- `/work/out/package/`: the package as you propose it, with its `README.md` and `skill_model.json` saying what a
  session that prepares a new task has to know to use it. For `retain` the host takes the published version, whatever
  this directory holds.
- `/work/out/{CURATION_FILE}`, one JSON object:
  - `decision`: one of {", ".join(f'`"{name}"`' for name in CURATOR_DECISIONS)}.
  - `summary`: what you propose and why, in a few sentences.
  - `entries`: for each shared skill your proposal adds, changes, narrows, splits or withdraws:
    `{{"skill": name, "change": one of {list(ENTRY_CHANGES[:-1])}, "supporting_records": [names of runs on record],
    "expected_effect": what a run would show if the proposal is right, "tested_limits": what the records did and did
    not cover, "scope": what the entry is said to hold for{"," if second else ""}{status_field}}}`. For `retain` the list may be empty.
    An entry may also name a function of the package that is no shared skill: something a skill of a task's own calls,
    which the planner does not select. It is listed the same way. A record shows such a function by the tool calls made
    while it was on the call stack, not by the planner's rows.
  - `scopes`: a list, empty when you make no claim of scope. Each is `{{"skill": a shared skill, "restriction": when
    the skill applies or does not, in a sentence a session that prepares a new task can act on, "shows": what the
    records you cite show of the skill, one of {list(ENDINGS)}, "records": [names of runs on record]}}`. Write the same
    objects, each with `"scope_of"` in the place of `"skill"`, as the list `notes` at the top level of
    `/work/out/package/skill_model.json`: that is where a later session reads them. A claim of scope changes no code.
  - `considered`: for each skill of a task's own that awaits a decision (listed above when there is one):
    `{{"task": name, "skill": name, "disposition": one of {list(DISPOSITIONS)}, "why": text, "records": [names of
    runs on record], "entry": the shared skill the knowledge goes into}}`; `entry` is left out for `keep_local`.
{adaptations_form}
  - `checks`: a list, empty when you ask for none. Each is `{{"id": a short name in lower-case letters, digits and
    '-', at most {NAME_LENGTH} characters, that you have not used before, "skill": the shared skill it is about (or a
    function of the package that is no shared skill; a check about one is put to the `evaluator`), "question": what is uncertain,
    "prediction": what a record would show if your claim holds, "would_change": which result would change your
    decision about the skill and to what, "route": "existing_evidence", "evaluator" or "proposer"}}` and, by route:
    - `existing_evidence`: `"records": [names of runs on record], "shows": what those records show of the skill, one
      of {list(ENDINGS)} (`verified`: executed, with every predicted effect confirmed; `executed_not_verified`:
      executed, and it ended otherwise, which is what a declared failure ending looks like), "behaviour_exercised":
      what the skill did in them, "scope_supported": what they support and no more`.
    - `evaluator`: `"purpose": one of {list(EVALUATOR_PURPOSES)}, "cases": [{{"task": name, "case": name}}],
      "with_published": true or false`.
    - `proposer`: `"explanations": [the accounts the cases on record leave, at least two]`.
  - `verdicts`: when checks came back, for each of them `{{"check": id, "decision": one of {list(VERDICTS)},
    "why": text}}`: whether you retain, narrow, revise or withdraw the skill as the candidate has it.
{consolidation_form}
## How your proposal is used

1. **Static checks.** The package has to pass the checks of every shared package, each `supporting_records` has to
   name runs you were given, and the entries you list have to be the entries that differ from version `{version}`
   (an entry you narrow by a claim of scope alone is listed with `narrowed` and does not differ).
   A refusal is told to you as a text about your files.
2. **Your checks.** The host answers each check by its route and returns the results to you in a session like this
   one. A hand-over that asks for no check of the kinds `evaluator` or `proposer`, and whose records show what you
   said they show, is final.
3. **Runs for publication.** The host runs the parts of the tasks with your final package: acceptance runs of the task
   the change comes from, and regression runs of every task that uses the library. You do not choose them, and their
   judgement is not returned to you.
4. **Decision.** The host publishes a new version, keeps your package as a candidate beside the library, or rejects
   it, by rules fixed before this session. A candidate that loses a run the published version completed is rejected.
   A candidate is published when it loses none and every skill it adds or changes was executed, with its predicted
   effects confirmed, in at least one of those runs that met its requirements; otherwise it is kept as a candidate.
   A candidate that changes no code and no entry is published on its claims of scope alone: each has to cite at least
   one record of the same frozen implementation, and every record it cites has to show what you said it shows.
   Earlier versions stay as they are.
5. **Evidence level.** The host, not you, marks each shared skill: {level_untested}a `candidate` while runs of one task support it,
   `validated across two goals` once the same frozen implementation was executed with its predicted effects in runs
   of two different tasks, each meeting its quality requirements.

{"" if asking is None else asking + chr(10)}This session may use {allowance_tokens:,} tokens; a session that reaches that is stopped, and what `/work/out` holds
then is what is taken.
"""
    if used_ids:
        text = text.rstrip("\n") + "\n\nNames of checks you have used and may not use again: " + ", ".join(f"`{name}`" for name in used_ids) + ".\n"
    if refusals:
        text = text.rstrip("\n") + "\n\n## What the host refused\n\n`/work/out` holds what you handed over. It was refused and nothing of it was run. The refusals, as texts about your files:\n\n" + "".join(f"- {line}\n" for line in refusals)
    return text


def question_text(*, tasks: Sequence[str], second: bool = False, third: bool = False) -> str:
    """``question.md`` of a Curator session that continues from a hand-over (framework 0.38.0): what has changed, the user's question, where the evidence is.

    The user (2026-12-02 13:42 CST, PROJECT.md D93): "Tell the Curator that two source-task adaptations, matched runs,
    and feedback are available. A single neutral question is enough"; "Keep researcher hypotheses, examples, and
    candidate-type suggestions out of that question." The text names no kind of candidate, no task and no skill; the
    list of what `/work` holds is the list of the task's own, by the names of the files.
    """
    from friday_agent import cycle_three, quality_feedback

    per_run = f", the whole public record of each run (`{cycle_three.TRAJECTORIES_DIR}/`)" if third else ""
    laid_out = ["`local_skills.md`", "`invocations.md`", "`pairs.md`", "`cases.md`"]
    if second:
        laid_out = ["`history.md`", *laid_out, f"`{quality_feedback.ANSWERS_FILE}`"]
    if third:
        laid_out += [f"`{cycle_three.CHALLENGES_FILE}`", f"`{cycle_three.SENDING_FILE}`"]
    return f"""# Before you open the task

This session continues from the hand-over of your last session, which `/work/previous/{CURATION_FILE}` holds as you wrote it.
When you made it, no further session of yours could be opened, so nothing that needed a run could be asked for. That
has changed. In this session you may have the parts of two source tasks adapted to what you propose, each on a copy of
its own, and matched runs made from development starts, each start run by the task as it is and by its adapted copy.
What the runs show comes back to you in a further session of yours.

The user asks:

> {CONTINUATION_QUESTION}

Write your answer to `/work/out/{ANSWER_FILE}`, in your own words, before you open `/work/task.md`. Its form is yours.
Then read `/work/task.md` and follow it: it says how what you propose is handed over and checked.

The evidence is in `/work`, and all of it is yours to read for the answer:

- `previous/{CURATION_FILE}`: your last hand-over.
- `tasks/<task>/` for each of {", ".join(f"`{name}`" for name in tasks)}: the part of the task that runs now (`part/`), earlier versions of it where there are
  any (`earlier/`), a digest of each run on record (`records/`){per_run} and whether the task was completed at the
  end of each (`feedback.md`).
- `library/`: the shared library as it is published. `skill_guide.md`: how a skill model is written, checked and run.
- {", ".join(laid_out)}: what the host laid out from the public records and from the answers on record.
"""


def curation_refusals(
    curation: Any,
    *,
    parent_dir: Path | str,
    candidate_dir: Path | str,
    records: Sequence[str],
    tasks: Sequence[str],
    package_refusals: Sequence[str],
    cases: Mapping[str, Sequence[str]] | None = None,
    returned: Sequence[str] = (),
    used_ids: Sequence[str] = (),
    limits: Mapping[str, int] | None = None,
    previous_dir: Path | str | None = None,
    local: Sequence[Mapping[str, Any]] = (),
    second: bool = False,
    function_scopes: bool = False,
    standing: bool = False,
    optional: Collection[tuple[str, str]] = (),
    settled: bool = False,
    facts: dict[str, Any] | None = None,
) -> list[str]:
    """Why a Curator's hand-over cannot go to the runs, as texts about its files only; empty when it can.

    ``facts`` (framework 0.59.4; :mod:`friday_agent.correction_account`): a mapping the caller keeps, in which the checks of the
    claims of scope put what they read where they refuse (:func:`scope_refusals`, :func:`considered_refusals`), with what both
    were read against (``scope``: the decision, the skills the claims of ``scopes`` are about, the claims the published library
    makes and which of them the package still makes word for word). What was not read is put there as None, apart from what
    was read and found empty: ``claims`` when ``scopes`` is no list, ``kept_scoped`` when the package was itself refused and
    its ``notes`` were therefore not set against the published library's. What is refused is the same with it and without it.
    Since the user's message of 2026-12-19 on the twenty-third task of the first campaign, the two refusals here that read two
    fields under one text (the form of ``adaptations``; the ``skill`` and the ``change`` of an entry) also put there what each
    field was asked and the form of what it holds (``fields``; :func:`friday_agent.correction_account.asked`).

    ``standing`` (framework 0.56.0; a cycle that brings a decision back on what other tasks showed,
    :mod:`friday_agent.across_tasks`): what ``considered`` says of a skill may name an entry the published library
    holds already and the hand-over leaves as it is (:func:`considered_refusals`). A decision that shared something
    in an earlier round can only be given again so.

    ``function_scopes`` (framework 0.42.3): a claim of scope may be about a function of the package that is no
    shared skill, and such a function may be listed as ``narrowed`` by a claim alone.

    ``second`` (framework 0.33.0): an entry that is not withdrawn says its ``status`` (one of :data:`ENTRY_STATUS`)
    and what would change the Curator's mind (``would_change``), and an adaptation is asked once for a task.

    Framework 0.31.0: ``local`` are the skills of the tasks' own that await a decision of this session (``task`` and
    ``skill``): ``considered`` says for each what becomes of it (:func:`considered_refusals`). ``scopes`` are claims
    of scope that change no code (:func:`scope_refusals`); a shared skill that is narrowed by such a claim alone is
    listed among the entries with ``narrowed`` although its implementation is the published one, and a package that
    differs from the published version in its claims of scope alone can be handed over.

    With ``retain`` the host takes the published version whatever ``candidate_dir`` holds (pass the published
    version as ``candidate_dir`` then). ``cases``, ``returned``, ``used_ids`` and ``limits`` are those of
    :func:`check_refusals`; ``previous_dir`` is the candidate the returned checks were run with: a verdict to narrow,
    revise or withdraw a skill has to change it.

    ``package_refusals`` are the refusals of the candidate package by the checks of every shared package
    (:func:`friday_agent.shared_round.package_refusals`). Beyond them: the object is what the task asks for, the
    supporting records are records the session was given, ``retain`` leaves the package byte for byte, and the
    entries listed are the entries that differ from the parent (by the identity of their implementation,
    :func:`friday_agent.library.implementation_sha256`, and by their being there at all).
    """
    if not isinstance(curation, Mapping):
        return [f"`{CURATION_FILE}` is one JSON object"]
    found: list[str] = []
    decision = curation.get("decision")
    if decision not in CURATOR_DECISIONS:
        found.append(f"`decision` is one of {list(CURATOR_DECISIONS)}")
    if not isinstance(curation.get("summary"), str) or not curation["summary"].strip():
        found.append("`summary` is a text that says something")
    entries = curation.get("entries")
    if not isinstance(entries, list) or not all(isinstance(item, Mapping) for item in entries):
        return [*found, "`entries` is a list of mappings"]
    adaptations = curation.get("adaptations")
    if not isinstance(adaptations, list) or not all(isinstance(item, Mapping) and item.get("task") in tasks and isinstance(item.get("what"), str) for item in adaptations):
        found.append(f"`adaptations` is a list of `{{task, what}}`, each task one of {list(tasks)}")
        if facts is not None:
            # Framework 0.59.4 (the user, 2026-12-19; :func:`friday_agent.correction_account.asked`): which of the things this text reads together was not met, by the comparisons above.
            from friday_agent import correction_account as told_fields

            told_fields.asked(facts, found[-1], lambda: [("adaptations", told_fields.LIST, told_fields.held(curation, "adaptations"), False)] if not isinstance(adaptations, list) else [
                one for at, item in enumerate(adaptations) if not (isinstance(item, Mapping) and item.get("task") in tasks and isinstance(item.get("what"), str))
                for one in ([(f"adaptations[{at}]", told_fields.OBJECT, item, False)] if not isinstance(item, Mapping) else [
                    (f"adaptations[{at}].task", f"one of {list(tasks)}", told_fields.one_of(told_fields.held(item, "task")), item.get("task") in tasks),
                    (f"adaptations[{at}].what", told_fields.STRING, told_fields.held(item, "what"), isinstance(item.get("what"), str))])])
    elif second and len({item["task"] for item in adaptations}) != len(adaptations):
        found.append("`adaptations` names a task once: one session of the Actor adapts the part of one task")
    elif second:
        found += [f"adaptation of `{item['task']}`: `expected_effect` says what the candidate is expected to do in that task, before anything is run"
                  for item in adaptations if not isinstance(item.get("expected_effect"), str) or not item["expected_effect"].strip()]
    before, after = library.implementations(parent_dir), ({} if package_refusals else library.implementations(candidate_dir))
    # Framework 0.39.0: an entry, and a check, may name a function of the package that is no shared skill (what a skill of a
    # task's own calls). It is identified as a shared skill is, by its own code and what that reaches.
    functions_before = library.package_functions(parent_dir)
    functions_after = {} if package_refusals else library.package_functions(candidate_dir)
    found += check_refusals(curation, skills=sorted(set(before) | set(after)), records=records, cases=cases or {}, returned=returned, used_ids=used_ids, limits=limits,
                            functions=sorted((set(functions_before) | set(functions_after)) - set(before) - set(after)))
    identical = library.snapshot_sha256(parent_dir) == library.snapshot_sha256(candidate_dir)
    scopes = curation.get("scopes", [])
    found += scope_refusals(scopes, skills=sorted(after or before), records=records, package_dir=None if (package_refusals or decision == "retain") else candidate_dir,
                            functions=sorted(set(functions_after or functions_before) - set(after or before)) if function_scopes else (), **({"facts": facts} if facts is not None else {}))
    scoped = {item.get("skill") for item in scopes if isinstance(item, Mapping)} if isinstance(scopes, list) else set()
    kept: set[str] = set()
    kept_scoped: set[str] = set()
    if standing and not package_refusals:
        # Framework 0.56.0: the entries the published library holds that this hand-over leaves as they are, by the identity of their code, among
        # the ones `considered` names; and the skills a claim of scope of the published library is about that the package still makes word for word.
        named = sorted({item.get("entry") for item in curation.get("considered") or () if isinstance(item, Mapping) and isinstance(item.get("entry"), str)})
        kept = {name for name in named if name in before and after.get(name) == before[name]}
        for name in named:
            if name in before or name in after or name not in functions_before or name not in functions_after:
                continue
            try:
                same = library.function_sha256(parent_dir, name) == library.function_sha256(candidate_dir, name)
            except (KeyError, ValueError, SyntaxError):
                same = False
            if same:
                kept.add(name)
        claims = [[json.dumps(note, sort_keys=True, ensure_ascii=False) for note in _scope_notes(directory)] for directory in (parent_dir, candidate_dir)]
        kept_scoped = {json.loads(note)["scope_of"] for note in claims[0] if note in claims[1] and isinstance(json.loads(note)["scope_of"], str)}
    if facts is not None:
        facts["scope"] = {"decision": decision, "claims": [item.get("skill") for item in scopes if isinstance(item, Mapping)] if isinstance(scopes, list) else None,
                          "published": _scope_notes(parent_dir), "standing": bool(standing), "kept_scoped": sorted(kept_scoped) if (standing and not package_refusals) else None}
    found += considered_refusals(curation.get("considered", []), local=local, records=records, decision=decision, entries=entries, scoped=scoped,
                                 **({"standing": True, "kept": kept, "kept_scoped": kept_scoped} if standing else {}), **({"optional": optional} if optional else {}),
                                 **({"settled": True} if settled and optional else {}), **({"facts": facts} if facts is not None else {}))
    if decision == "retain":
        if scopes:
            found.append("`retain` leaves the library as it is: a claim of scope is a change of what the package says (`narrow`)")
        return found
    if previous_dir is not None and returned and not package_refusals and library.snapshot_sha256(previous_dir) == library.snapshot_sha256(candidate_dir):
        changing = sorted(item.get("check") for item in curation.get("verdicts") or () if isinstance(item, Mapping) and item.get("decision") in VERDICTS[1:] and isinstance(item.get("check"), str))
        found += [f"verdict on `{name}`: to narrow, revise or withdraw the skill changes the package, and `out/package` is the candidate that was checked, byte for byte" for name in changing]
    if identical:
        return [*found, f"`{decision}` changes the package: `out/package` is the published version, byte for byte"]
    found += [f"package: {text}" for text in package_refusals]
    if package_refusals:
        return found
    differing = {name for name in set(before) | set(after) if before.get(name) != after.get(name)}
    named: set[str] = set()
    of_functions: set[str] = set()
    for item in entries:
        skill, change = item.get("skill"), item.get("change")
        if not isinstance(skill, str) or change not in ENTRY_CHANGES[:-1]:
            found.append(f"an entry names a `skill` and a `change` that is one of {list(ENTRY_CHANGES[:-1])}")
            if facts is not None:
                # Framework 0.59.4 (:func:`friday_agent.correction_account.asked`): which entry, and which of the two.
                from friday_agent import correction_account as told_fields

                def read_entry(item: Mapping[str, Any] = item, skill: Any = skill, change: Any = change) -> list[tuple[str, str, Any, bool]]:
                    at = next(place for place, one in enumerate(entries) if one is item)
                    return [(f"entries[{at}].skill", told_fields.STRING, told_fields.held(item, "skill"), isinstance(skill, str)),
                            (f"entries[{at}].change", f"one of {list(ENTRY_CHANGES[:-1])}", told_fields.one_of(told_fields.held(item, "change")), change in ENTRY_CHANGES[:-1])]

                told_fields.asked(facts, found[-1], read_entry)
            continue
        named.add(skill)
        for key in ("expected_effect", "tested_limits", "scope", *(("would_change",) if second and change != "withdrawn" else ())):
            if not isinstance(item.get(key), str) or not item[key].strip():
                found.append(f"entry `{skill}`: `{key}` is a text that says something")
        if second and change != "withdrawn" and item.get("status") not in ENTRY_STATUS:
            found.append(f"entry `{skill}`: `status` is one of {list(ENTRY_STATUS)}")
        supporting = item.get("supporting_records")
        if not isinstance(supporting, list) or not supporting or not all(isinstance(name, str) for name in supporting):
            found.append(f"entry `{skill}`: `supporting_records` names at least one run on record")
        else:
            found += [f"entry `{skill}`: `supporting_records` names `{name}`, which is no run you were given" for name in supporting if name not in records]
        if change == "withdrawn" and skill in after:
            found.append(f"entry `{skill}`: it is said withdrawn and the package still shares it")
        if change == "added" and skill in before:
            found.append(f"entry `{skill}`: it is said added and version of the library before already shares it")
        if skill not in before and skill not in after and (skill in functions_before or skill in functions_after):
            of_functions.add(skill)
            if change == "withdrawn" and skill in functions_after:
                found.append(f"entry `{skill}`: it is said withdrawn and the package still defines the function")
            if change == "added" and skill in functions_before:
                found.append(f"entry `{skill}`: it is said added and version of the library before already defines a function of that name")
            if change != "withdrawn" and skill not in functions_after:
                found.append(f"entry `{skill}`: the package defines no function of that name")
        elif change != "withdrawn" and skill not in after:
            found.append(f"entry `{skill}`: the package shares no skill and defines no function of that name")
    found += [f"the shared skill `{name}` differs from the published version and `entries` does not list it" for name in sorted(differing - named)]
    differing |= {name for name in of_functions if (library.function_sha256(parent_dir, name) if name in functions_before else None) != (library.function_sha256(candidate_dir, name) if name in functions_after else None)}
    by_scope_alone = {item.get("skill") for item in entries if item.get("change") == "narrowed"} & scoped
    found += [f"entry `{name}`: it is listed and is the published version's, unchanged" for name in sorted(named - differing - by_scope_alone)]
    if not differing and not scoped and not found:
        found.append("the package differs from the published version in no shared skill and makes no claim of scope: say what the change is for, or `retain`")
    return found


def entry_status(skill: str, *, identity: str | None, traces: Mapping[str, Mapping[str, Any]]) -> str:
    """What the records say of the code behind one shared skill of a candidate: one of :data:`ENTRY_STATUS`. A fixed rule.

    ``supported`` when a run on record of the same frozen implementation (``identity``,
    :func:`friday_agent.library.implementation_sha256`) executed the skill; ``untested`` when none did."""
    ran = any((told.get("implementations") or {}).get(skill) == identity and ((told.get("skills") or {}).get(skill) or {}).get("executed", 0) > 0 for told in traces.values())
    # Framework 0.39.0: an entry that names a function of the package that is no shared skill. A trace then tells the identity of
    # that function in the package that produced the run (``function_implementations``) and the tool calls the record shows
    # with the function on the call stack (``function_calls``); the planner's rows tell nothing of it.
    ran = ran or any((told.get("function_implementations") or {}).get(skill) == identity and (told.get("function_calls") or {}).get(skill, 0) > 0 for told in traces.values())
    return ENTRY_STATUS[1] if identity is not None and ran else ENTRY_STATUS[0]


def status_refusals(entries: Sequence[Mapping[str, Any]], *, candidate: Mapping[str, str], traces: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Why what a hand-over says of the status of its entries cannot be taken: an entry is said supported and no record
    it was given ran its code. To call an entry untested is always taken: it is then tested as a hypothesis."""
    return [
        f"entry `{item['skill']}`: it is said `supported`, and no run you were given executed the code your package holds for it: an entry no record ran is `untested`"
        for item in entries
        if item.get("change") != "withdrawn" and item.get("status") == ENTRY_STATUS[1] and entry_status(item["skill"], identity=candidate.get(item["skill"]), traces=traces) != ENTRY_STATUS[1]
    ]


def cited_records(curation: Mapping[str, Any], known: Sequence[str]) -> dict[str, list[str]]:
    """Which of the runs a Curator was given its hand-over cites: host-only, for the report (framework 0.33.0).

    The user (PROJECT.md D82): "distinguish evidence available to the Curator from evidence it actually cited."
    ``named``: the runs in the fields that take names of runs (supporting records, records of a claim of scope, of a
    decision about a skill of a task's own, of a check on existing evidence). ``mentioned``: the runs whose name
    stands in a text of the hand-over (its summary, an entry, a check, a verdict, an adaptation) and in no such field.
    """
    known = set(known)
    named: set[str] = set()
    for key, field in (("entries", "supporting_records"), ("scopes", "records"), ("considered", "records"), ("checks", "records")):
        for item in curation.get(key) or ():
            if isinstance(item, Mapping):
                named |= {name for name in item.get(field) or () if isinstance(name, str)}
    text = json.dumps(curation, ensure_ascii=False)
    mentioned = {name for name in known - named if len(name) >= 4 and re.search(r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])", text)}
    return {"named": sorted(named & known), "mentioned": sorted(mentioned)}


def scope_refusals(scopes: Any, *, skills: Sequence[str], records: Sequence[str], package_dir: Path | str | None, functions: Sequence[str] = (),
                   facts: dict[str, Any] | None = None) -> list[str]:
    """Why the claims of scope of a hand-over cannot be taken; empty when they can. Static.

    ``functions`` (framework 0.42.3; the user, 2026-12-04, PROJECT.md D100): the functions of the package that are no
    shared skills, which a claim may be about as well. Without them a claim names a shared skill, as before.

    A claim of scope names a shared skill, says when it applies or does not (``restriction``), what the records it
    cites show of the skill (``shows``, one of :data:`ENDINGS`) and those records. The package says the same to a
    later session: the list ``notes`` at the top level of its ``skill_model.json`` holds the same objects, each with
    ``scope_of`` in the place of ``skill`` (``package_dir`` None: not compared).

    ``facts`` (framework 0.59.4; :mod:`friday_agent.correction_account`): a mapping the caller keeps. Where the two lists are
    found not to be the same, what was compared is put there (``notes``: the objects the package holds and the object each
    claim stands for); ``notes_compared`` says whether the two lists were compared at all. It changes nothing of what is refused.
    """
    if facts is not None:
        facts["notes_compared"] = False
    if not isinstance(scopes, list) or not all(isinstance(item, Mapping) for item in scopes):
        return ["`scopes` is a list of mappings"]
    found: list[str] = []
    for index, item in enumerate(scopes):
        name = f"claim of scope {index + 1}"
        if item.get("skill") not in skills and item.get("skill") not in functions:
            found.append(f"{name}: `skill` is a shared skill of the package" + (" or a function it defines" if functions else ""))
        if not isinstance(item.get("restriction"), str) or not item["restriction"].strip():
            found.append(f"{name}: `restriction` is a text that says when the skill applies or does not")
        if item.get("shows") not in ENDINGS:
            found.append(f"{name}: `shows` is one of {list(ENDINGS)}")
        named = item.get("records")
        if not isinstance(named, list) or not named or not all(isinstance(run, str) for run in named):
            found.append(f"{name}: `records` names at least one run on record")
        else:
            found += [f"{name}: `records` names `{run}`, which is no run you were given" for run in named if run not in records]
    if package_dir is not None and not found:
        try:
            model = json.loads((Path(package_dir) / skill_package.MODEL_ENTRIES_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            model = None
        notes = model.get("notes") if isinstance(model, Mapping) else None
        written = [note for note in notes if isinstance(note, Mapping) and "scope_of" in note] if isinstance(notes, list) else []
        wanted = [{"scope_of": item["skill"], "restriction": item["restriction"], "shows": item["shows"], "records": list(item["records"])} for item in scopes]
        key = lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False)  # noqa: E731
        if facts is not None:
            facts["notes_compared"] = True
        if sorted(map(key, written)) != sorted(map(key, wanted)):
            if facts is not None:
                facts["notes"] = {"written": written, "wanted": wanted}
            found.append(
                f"the claims of scope of `{CURATION_FILE}` and the list `notes` of `package/{skill_package.MODEL_ENTRIES_FILE}` are not the same: "
                "`notes` holds one object for each claim, `{scope_of, restriction, shows, records}`, and no other object with `scope_of`"
            )
    return found


def _scope_notes(package_dir: Path | str) -> list[Mapping[str, Any]]:
    """The claims of scope a package makes (the objects with ``scope_of`` among the ``notes`` of its catalog); none when the catalog cannot be read."""
    try:
        model = json.loads((Path(package_dir) / skill_package.MODEL_ENTRIES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    notes = model.get("notes") if isinstance(model, Mapping) else None
    return [note for note in notes if isinstance(note, Mapping) and "scope_of" in note] if isinstance(notes, list) else []


STANDS = {      # framework 0.56.0: what a refusal adds in a cycle whose hand-over may name an entry the library holds already
    "entry": ", or an entry the published library holds that your package leaves as it is",
    "scope": ", or one a claim of scope of the published library is about, which your package still makes word for word",
    "retain": "; an item that names an entry the published library holds changes nothing and goes with `retain`",
}


def considered_refusals(considered: Any, *, local: Sequence[Mapping[str, Any]], records: Sequence[str], decision: Any, entries: Sequence[Mapping[str, Any]], scoped: set[Any],
                        standing: bool = False, kept: Collection[str] = (), kept_scoped: Collection[str] = (), optional: Collection[tuple[str, str]] = (), settled: bool = False,
                        facts: dict[str, Any] | None = None) -> list[str]:
    """Why what a hand-over says of the skills of the tasks' own cannot be taken; empty when it can. Static.

    Every skill that awaits a decision (``local``) is named once, with one of :data:`DISPOSITIONS` and why. To share
    something is to change the package: the ``entry`` it goes into is an entry the hand-over lists (or, for
    ``share_scope``, a skill a claim of scope names), and the decision is not ``retain``.

    ``standing`` (framework 0.56.0; a cycle that brings a decision back on what other tasks showed): the knowledge of
    a skill may be in the library already. An item that shares may then also name an entry the published library
    holds and the hand-over leaves as it is (``kept``; with ``share_scope``, a skill a claim of scope of the published
    library is about, ``kept_scoped``). A decision that shared something in an earlier round is given again so, and
    so is said of a skill whose knowledge an earlier round put there. Such an item changes nothing of the package,
    and goes with ``retain`` as with any other decision. Without it the rule is what it was, word for word.

    ``optional`` (framework 0.57.0; :mod:`friday_agent.selective_review`): the skills with an earlier decision that
    the session may look at again and that no completed look of its hand-over names. Such a decision is not given
    again: it stands as it is, with what it was made on. (One that a completed look names is among ``local``.)
    ``settled`` (framework 0.58.0; :mod:`friday_agent.look_evidence`): the looks that count are the ones that settled
    their question, and the refusal says so.

    ``facts`` (framework 0.59.4; :mod:`friday_agent.correction_account`): a mapping the caller keeps. Where what a
    ``share_scope`` item names is refused, the item is put there (``share_scope``: its task, its skill and its ``entry``).
    It changes nothing of what is refused.
    """
    if not isinstance(considered, list) or not all(isinstance(item, Mapping) for item in considered):
        return ["`considered` is a list of mappings"]
    found: list[str] = []
    waiting = {(item["task"], item["skill"]) for item in local}
    seen: set[tuple[Any, Any]] = set()
    listed = {item.get("skill") for item in entries if isinstance(item, Mapping)}
    for item in considered:
        key = (item.get("task"), item.get("skill"))
        name = f"`considered`, task `{key[0]}`, skill `{key[1]}`"
        if key in optional and key not in waiting:
            found.append(f"{name}: an earlier decision is given again only with the completed look that examined it (`reconsideration`): record the look and what it cited, or leave the item out, and the decision stands as it is"
                         if not settled else
                         f"{name}: an earlier decision is given again only by a look that settled a question about it (`reconsideration`: `holds` or `does_not_hold`, on what it read of every task the question concerns): "
                         "leave the item out, and the decision stands as it is; a question that stays open is kept for a later session")
            continue
        if key not in waiting or key in seen:
            found.append(f"{name}: it names, once, a skill that awaits a decision: one of {sorted(f'{task}/{skill}' for task, skill in waiting)}")
            continue
        seen.add(key)
        disposition = item.get("disposition")
        if disposition not in DISPOSITIONS:
            found.append(f"{name}: `disposition` is one of {list(DISPOSITIONS)}")
            continue
        if not isinstance(item.get("why"), str) or not item["why"].strip():
            found.append(f"{name}: `why` is a text that says something")
        named = item.get("records")
        if not isinstance(named, list) or not all(isinstance(run, str) for run in named):
            found.append(f"{name}: `records` is a list of names of runs on record")
        else:
            found += [f"{name}: `records` names `{run}`, which is no run you were given" for run in named if run not in records]
        if disposition == "keep_local":
            continue
        if standing and isinstance(item.get("entry"), str) and item["entry"] in (kept_scoped if disposition == "share_scope" else kept):
            continue      # the knowledge is in an entry the library holds already, which this hand-over leaves as it is: nothing of the package changes for it
        # A value that cannot be a name (a list of names, say) is no entry; read as it was, it ended the step with an error in the place of a refusal.
        entry = item.get("entry") if isinstance(item.get("entry"), (str, int, float, bool, type(None))) else object()
        if decision == "retain":
            found.append(f"{name}: to share something changes the package, and the decision is `retain`" + (STANDS["retain"] if standing else ""))
        elif disposition == "share_scope" and entry not in scoped:
            if facts is not None:
                facts.setdefault("share_scope", []).append({"task": key[0], "skill": key[1], "entry": item.get("entry")})
            found.append(f"{name}: `entry` names the shared skill a claim of scope (`scopes`) is about" + (STANDS["scope"] if standing else ""))
        elif disposition != "share_scope" and entry not in listed:
            found.append(f"{name}: `entry` names the shared skill of `entries` the knowledge goes into" + (STANDS["entry"] if standing else ""))
    found += [f"`considered` says for every skill that awaits a decision what becomes of it: task `{task}`, skill `{skill}` is missing" for task, skill in sorted(waiting - seen)]
    return found


def check_refusals(
    curation: Mapping[str, Any],
    *,
    skills: Sequence[str],
    records: Sequence[str],
    cases: Mapping[str, Sequence[str]],
    returned: Sequence[str] = (),
    used_ids: Sequence[str] = (),
    limits: Mapping[str, int] | None = None,
    functions: Sequence[str] = (),
) -> list[str]:
    """Why the checks and the verdicts of a Curator's hand-over cannot be taken; empty when they can. Static.

    ``functions`` (framework 0.39.0): the functions of the candidate and of the published version that are no shared
    skill. A check may be about one; it is put to the evaluator or the Proposer, because the planner's rows, which a
    check on existing evidence is read from, tell nothing of a function.

    ``skills``: the shared skills of the candidate and of the published version; ``cases``: by task, the names of the
    development cases the host can run again; ``returned``: the checks whose results the session was returned (each
    needs a verdict); ``used_ids``: names of earlier checks; ``limits``: ``runs``, ``proposer_requests`` and
    ``sessions_after_this``. A check that will not be run because no session can return its result is not refused:
    :func:`route_checks` records it as not run.
    """
    limits = {"runs": 0, "proposer_requests": 0, "sessions_after_this": 0, **(limits or {})}
    checks = curation.get("checks", [])
    if not isinstance(checks, list) or not all(isinstance(item, Mapping) for item in checks):
        return ["`checks` is a list of mappings"]
    found: list[str] = []
    ids: list[str] = []
    runs = requests = 0

    def said(item: Mapping[str, Any], key: str) -> bool:
        return isinstance(item.get(key), str) and bool(item[key].strip())

    for index, item in enumerate(checks):
        name = item.get("id")
        if not isinstance(name, str) or not _NAME.fullmatch(name) or name in ids or name in used_ids:
            found.append(f"check {index + 1}: `id` is lower-case letters, digits and '-', at most {NAME_LENGTH} characters, and a name no other check has or had")
            name = name if isinstance(name, str) else f"({index + 1})"
        ids.append(name)
        if item.get("skill") not in skills and item.get("skill") not in functions:
            found.append(f"check `{name}`: `skill` is a shared skill of the package or of the published version, or a function one of them defines")
        elif item.get("skill") not in skills and item.get("route") == "existing_evidence":
            found.append(f"check `{name}`: `{item.get('skill')}` is a function of the package and no shared skill. The planner's rows, which `existing_evidence` is read from, tell nothing of a function: put the check to the `evaluator`")
        found += [f"check `{name}`: `{key}` is a text that says something" for key in ("question", "prediction", "would_change") if not said(item, key)]
        route = item.get("route")
        if route == "existing_evidence":
            named = item.get("records")
            if not isinstance(named, list) or not named or not all(isinstance(run, str) for run in named):
                found.append(f"check `{name}`: `records` names at least one run on record")
            else:
                found += [f"check `{name}`: `records` names `{run}`, which is no run you were given" for run in named if run not in records]
            found += [f"check `{name}`: `{key}` is a text that says something" for key in ("behaviour_exercised", "scope_supported") if not said(item, key)]
            if item.get("shows") not in ENDINGS:
                found.append(f"check `{name}`: `shows` says what the records named show of the skill, one of {list(ENDINGS)}")
        elif route == "evaluator":
            if item.get("purpose") not in EVALUATOR_PURPOSES:
                found.append(f"check `{name}`: `purpose` is one of {list(EVALUATOR_PURPOSES)}")
            asked = item.get("cases")
            if not isinstance(asked, list) or not asked or not all(isinstance(case, Mapping) for case in asked):
                found.append(f"check `{name}`: `cases` is a list of at least one `{{task, case}}`")
                continue
            found += [
                f"check `{name}`: `{case.get('task')}`/`{case.get('case')}` is no case the host can run again (`cases.md`)"
                for case in asked if case.get("case") not in (cases.get(case.get("task")) or ())
            ]
            if not isinstance(item.get("with_published"), bool):
                found.append(f"check `{name}`: `with_published` is true or false")
            runs += len(asked) * (2 if item.get("with_published") is True else 1)
        elif route == "proposer":
            explanations = item.get("explanations")
            if not isinstance(explanations, list) or len(explanations) < 2 or not all(isinstance(text, str) and text.strip() for text in explanations):
                found.append(f"check `{name}`: `explanations` lists at least two accounts the cases on record leave")
            requests += 1
        else:
            found.append(f"check `{name}`: `route` is one of {list(ROUTING_RULE)}")
    if limits["sessions_after_this"] > 0:
        if runs > limits["runs"]:
            found.append(f"the checks ask for {runs} run(s) of the evaluator, and {limits['runs']} can be run")
        if requests > limits["proposer_requests"]:
            found.append(f"the checks ask the Proposer for {requests} trial request(s), and {limits['proposer_requests']} can be made")
    verdicts = curation.get("verdicts", [])
    if not isinstance(verdicts, list) or not all(isinstance(item, Mapping) for item in verdicts):
        return [*found, "`verdicts` is a list of mappings"]
    if verdicts and not returned:
        found.append("`verdicts` is for checks that came back, and none did")
    seen: set[str] = set()
    for item in verdicts if returned else ():
        if item.get("check") not in returned or item.get("check") in seen:
            found.append(f"a verdict names one check that came back, once: one of {list(returned)}")
            continue
        seen.add(item["check"])
        if item.get("decision") not in VERDICTS:
            found.append(f"verdict on `{item['check']}`: `decision` is one of {list(VERDICTS)}")
        if not said(item, "why"):
            found.append(f"verdict on `{item['check']}`: `why` is a text that says something")
    found += [f"`verdicts` says for every check that came back what you decide: `{name}` is missing" for name in returned if name not in seen]
    return found


def route_checks(
    curation: Mapping[str, Any],
    *,
    candidate: Mapping[str, str],
    published: Mapping[str, str],
    traces: Mapping[str, Mapping[str, Any]],
    limits: Mapping[str, int] | None = None,
    retained: bool = False,
) -> list[dict[str, Any]]:
    """What the host does with each check of an accepted hand-over, by its route. A fixed rule; nothing is run here.

    Framework 0.31.0. ``retained``: the hand-over keeps the library as it is, so the package under check is the
    published version and a run of the evaluator is made with that version alone. A check of the route
    ``existing_evidence`` says what the records show of the skill (``shows``): each record of the same frozen
    implementation is ``consistent`` or ``contradicting`` by what the planner's rows show (:func:`ending_of`), and
    the check is ``consistent_with_the_records_named``, ``contradicted_by_a_record_named`` (which is returned to
    the Curator) or ``not_supported_by_the_records_named`` (no record of the same implementation). An ending that
    was predicted, a declared failure among them, is consistent.

    ``candidate`` and ``published``: the identity of the code behind each shared skill of the two packages
    (:func:`friday_agent.library.implementations`). ``traces``: by run on record, ``skills`` (its trace) and
    ``implementations`` (the identity of the code behind each shared skill of the package that produced the run).

    - ``existing_evidence``: the records named are sorted into those of the same frozen implementation in which the
      skill was executed, those of another implementation, and those in which it was not executed. The check is
      ``supported_by_records_of_the_same_implementation`` when the first list is not empty, and
      ``not_supported_by_the_records_named`` otherwise. For a skill the candidate withdraws, the implementation is
      the published one.
    - ``evaluator``: ``to_run``, with one run for each case and version, or ``not_run`` with the reason.
    - ``proposer``: ``to_design`` or ``not_run`` with the reason.
    """
    limits = {"runs": 0, "proposer_requests": 0, "sessions_after_this": 0, **(limits or {})}
    routed: list[dict[str, Any]] = []
    for item in curation.get("checks") or ():
        skill, route = item["skill"], item["route"]
        told: dict[str, Any] = {key: item.get(key) for key in ("id", "skill", "route", "question", "prediction", "would_change")}
        if route == "existing_evidence":
            told.update(evidence_of(skill, item["records"], item["shows"], identity=candidate.get(skill, published.get(skill)), traces=traces))
            told.update(behaviour_exercised=item.get("behaviour_exercised"), scope_supported=item.get("scope_supported"))
        elif limits["sessions_after_this"] <= 0:
            told.update(status="not_run", why_not="no session of the Curator is left to return a result to: the uncertainty stays on record with the claim")
        elif route == "evaluator":
            versions = ("published",) if retained else ("candidate", "published") if item.get("with_published") else ("candidate",)
            told.update(status="to_run", purpose=item["purpose"], runs=[{"task": case["task"], "case": case["case"], "version": version} for case in item["cases"] for version in versions])
        else:
            told.update(status="to_design", explanations=list(item["explanations"]))
        routed.append(told)
    return routed


def evidence_of(skill: str, records: Sequence[str], shows: str, *, identity: str | None, traces: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """What the records named show of a skill against what was said of them (``shows``). A fixed rule.

    ``identity``: the implementation of the skill the claim is about. A record of another implementation answers
    for nothing. A record of the same implementation is consistent when the planner's rows show the ending that
    was said, and contradicting otherwise, with the ending they show.
    """
    same, other, consistent, contradicting = [], [], [], []
    for run in records:
        entry = traces[run]["skills"].get(skill) or {}
        if (traces[run].get("implementations") or {}).get(skill) != identity:
            other.append(run)
            continue
        same.append(run)
        ending = ending_of(entry)
        if ending == shows:
            consistent.append(run)
        else:
            contradicting.append({"run": run, "shows": ending})
    status = "not_supported_by_the_records_named" if not same else "contradicted_by_a_record_named" if contradicting else "consistent_with_the_records_named"
    return {
        "status": status, "shows": shows, "same_implementation": same, "another_implementation": other, "consistent": consistent, "contradicting": contradicting,
        "verified_in": [run for run in same if ending_of(traces[run]["skills"].get(skill)) == ENDINGS[0]],
        "skill_not_executed": [run for run in same if not (traces[run]["skills"].get(skill) or {}).get("executed")],
    }


def function_evidence_of(function: str, records: Sequence[str], shows: str, *, identity: str | None, traces: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """What the records named show of a function of a package that is no shared skill, against what was said of them (framework 0.42.3). A fixed rule.

    The planner selects no function and confirms no effect of one, so a record shows of a function one thing: whether
    the same code ran, by a tool call made with it on the call stack (``function_implementations`` and
    ``function_calls`` of a trace, :meth:`friday_agent.cycle_core.Core.with_functions`). A record of another
    implementation answers for nothing. A record of the same implementation is consistent with ``verified`` or
    ``executed_not_verified`` when the function ran in it, and with ``not_selected`` when it did not; what a function
    returned is not read, and ``verified`` is taken as said of a function that ran.
    """
    same, other, consistent, contradicting, undetermined = [], [], [], [], []
    by_record = False
    for run in records:
        if (traces[run].get("function_implementations") or {}).get(function) != identity or identity is None:
            other.append(run)
            continue
        same.append(run)
        told = (traces[run].get("function_execution") or {}).get(function)
        if told is not None:
            # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115): "An observed entry into the exact implementation, including a positive
            # identification on an older tool-call stack, establishes execution. Complete monitoring of that implementation with zero entries
            # establishes non-execution. Missing or incomplete coverage without positive evidence leaves execution `undetermined`."
            by_record = True
            if told.get("state") not in ("observed", "not_executed"):
                undetermined.append({"run": run, "why": told.get("why") or "the record does not show whether it ran"})
                continue
            ran = told["state"] == "observed"
        else:
            ran = int((traces[run].get("function_calls") or {}).get(function, 0)) > 0
        ending = ENDINGS[1] if ran else ENDINGS[3]
        if (ran and shows in ENDINGS[:2]) or (not ran and shows == ENDINGS[3]):
            consistent.append(run)
        else:
            contradicting.append({"run": run, "shows": ending})
    status = "not_supported_by_the_records_named" if (not same or (undetermined and not contradicting)) else "contradicted_by_a_record_named" if contradicting else "consistent_with_the_records_named"
    return {
        "status": status, "shows": shows, "same_implementation": same, "another_implementation": other, "consistent": consistent, "contradicting": contradicting,
        "verified_in": [], "skill_not_executed": [run for run in same if not int((traces[run].get("function_calls") or {}).get(function, 0))],
        "of_a_function": True,
        **({"undetermined": undetermined,
            "the_host_establishes": "whether the same code ran in each record named: by the host's record of the run's calls into the library where it kept one, and by a tool call made with the function on the call "
                                    "stack; a record that shows neither that it ran nor, by a watch of the whole run, that it did not, supports no claim; what it returned is not read"} if by_record else
           {"the_host_establishes": "that the same code ran in each record named, by a tool call with it on the call stack; what it returned is not read"}),
    }


def scope_results(scopes: Sequence[Mapping[str, Any]], *, implementations: Mapping[str, str], traces: Mapping[str, Mapping[str, Any]], functions: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """What the records cited by each claim of scope show (:func:`evidence_of`), and whether they support it.

    A claim is ``supported`` when at least one record it cites is of the same frozen implementation and every record
    it cites is of that implementation and shows what was said. A matching digest of the code establishes where a
    record comes from; that the record exercised the claimed condition is read from what it shows of the skill.

    ``functions`` (framework 0.42.3): the identity of the code of each function of the package a claim may be about;
    a claim about one is read by :func:`function_evidence_of`.
    """
    told = []
    for item in scopes:
        if item["skill"] not in implementations and item["skill"] in (functions or {}):
            seen = function_evidence_of(item["skill"], item["records"], item["shows"], identity=functions[item["skill"]], traces=traces)
        else:
            seen = evidence_of(item["skill"], item["records"], item["shows"], identity=implementations.get(item["skill"]), traces=traces)
        told.append({"skill": item["skill"], "restriction": item["restriction"], **seen, "supported": seen["status"] == "consistent_with_the_records_named" and not seen["another_implementation"]})
    return told


def request_of(check: Mapping[str, Any]) -> dict[str, Any]:
    """What of a check of the route ``proposer`` the Proposer is given: the Curator's own words, and nothing else."""
    # Framework 0.43.2: a request about another entry than the item verified carries what ties the two, in the Curator's words.
    return {**{key: check[key] for key in ("id", "skill", "question", "explanations", "prediction", "would_change")}, **({"connection": dict(check["connection"])} if isinstance(check.get("connection"), Mapping) else {})}


def verification_text(results: Sequence[Mapping[str, Any]], *, second: bool = False) -> str:
    """``verification/index.md``: for each check that comes back, what was asked, what was run and what it showed.

    ``second`` (framework 0.33.0, the user's instruction of 2026-11-29: "Return selection, execution, effect, and
    whole-episode quality to the Curator, identifying program self-checks and independent observations separately"):
    each run tells the part that ran (``part``), the program's own check of the skill beside the independent
    evaluator's observations (``completed`` and ``quality``, a principle to its answer), and every skill the run
    executed (``skills``).

    Each result is a routed check (:func:`route_checks`) with ``candidate`` (``label`` and ``snapshot_sha256``) and,
    once the host ran it, ``runs`` (``name``, ``task``, ``case``, ``scene``, ``version``, ``completed``, the trace
    of the skill under test as ``skill``, ``contradicted``, or ``not_run`` with why), ``trials`` (a trial the
    Proposer designed, with ``refused`` when the host could not stand behind its scene) and ``why_not``. Only what
    the public records show is told: nothing of how a run was judged against its requirements.
    """
    lines = [
        "# What came back of your checks", "",
        "Made from the public records only. `completed`: whether the task was completed at the end of the run. `selected`, `executed`,",
        "`verified`: how often the skill under test was in a plan the planner chose, was run, and ended done with every predicted",
        "effect confirmed. `otherwise than predicted`: whether a step of any skill in the run ended otherwise than its entry predicts.", "",
    ] if not second else [
        "# What came back of your checks", "",
        "Two kinds of evidence are told apart. **The program's own check**, from the public record: `selected`, `executed` and",
        "`verified` say how often the skill under test was in a plan the planner chose, was run, and ended done with every predicted",
        "effect confirmed by the planner from the facts the part of the task observes; `otherwise than predicted` says whether a step",
        "of any skill in the run ended otherwise than its entry predicts. **The independent evaluator**, from the host's own record",
        "of the run: `completed` (the task at the end), and `principle 1` and `principle 2` (`met`, `violated`, or `undetermined`",
        "when it could not tell; nothing else of its record is told). `the part that ran`: the part of the task as it runs now, or",
        "a copy of it that a session of the Actor adapted to your candidate (`adapters.md`).", "",
    ]
    if any(run.get("function") for result in results for run in result.get("runs") or ()):
        # Framework 0.39.0: a check about a function of the package that is no shared skill.
        lines += [
            "A check may be about **a function of the package that is no shared skill**: something a skill of a task's own calls. The",
            "planner's rows tell nothing of a function, so `selected`, `executed` and `verified` do not apply to it. What the public",
            "record shows of it is told instead: the tool calls that were made while the function was on the call stack, the control",
            "steps those calls sent, the executed skill of the task they were made under with how the planner judged that step, and",
            "which file of which package the function ran from, with the identity of its code.", "",
        ]
    for result in results:
        candidate = result.get("candidate") or {}
        of_function = any(run.get("function") for run in result.get("runs") or ())
        lines += [
            f"## Check `{result['id']}`: " + (f"function `{result['skill']}` of the package (no shared skill)" if of_function else f"skill `{result['skill']}`") + f", route `{result['route']}`", "",
            f"- The version it was put to: `{candidate.get('label', '-')}` (package {str(candidate.get('snapshot_sha256', '-'))[:12]})" + (", which is the published version, kept as it is." if candidate.get("published") else "."),
            f"- What was uncertain: {result.get('question')}",
            f"- The prediction under test: {result.get('prediction')}",
            f"- What would change your decision: {result.get('would_change')}",
            f"- State: `{result['status']}`." + (f" {result['why_not']}" if result.get("why_not") else ""), "",
        ]
        if result["route"] == "existing_evidence":
            lines += [
                f"You said the records named show the skill as `{result.get('shows')}`.",
                "Records of the same frozen implementation: " + (", ".join(f"`{run}`" for run in result.get("same_implementation") or ()) or "none") + ".",
                "Of them, records that show what you said: " + (", ".join(f"`{run}`" for run in result.get("consistent") or ()) or "none") + ".",
                "Of them, records that show otherwise (the record, and what its planner rows show of the skill): "
                + (", ".join(f"`{item['run']}` (`{item['shows']}`)" for item in result.get("contradicting") or ()) or "none") + ".",
                "Records of another implementation of the skill (they do not answer for this one): " + (", ".join(f"`{run}`" for run in result.get("another_implementation") or ()) or "none") + ".", "",
            ]
        for trial in result.get("trials") or ():
            operations = json.dumps(trial.get("operations") or [], ensure_ascii=False)
            lines.append(f"Trial `{trial['name']}` ({trial.get('kind')}): from start `{trial.get('start')}`, operations {operations}." + ("".join(f" Refused: {text}." for text in trial.get("refused") or ())))
        if result.get("trials"):
            lines.append("")
        runs = result.get("runs") or ()
        if runs and second and of_function:
            lines += [
                "| run | task | case | the scene it began from | version of the library | the part that ran | tool calls with the function on the call stack | control steps those calls sent | otherwise than predicted (any skill of the run) | completed (the evaluator) | principle 1 (the evaluator) | principle 2 (the evaluator) |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|",
            ]
            executed_lines = []
            for run in runs:
                if run.get("not_run") or run.get("valid") is False:
                    why = f"not run: {run['not_run']}" if run.get("not_run") else f"not valid, and not assessed: {run.get('why_not_valid') or 'the run does not count'}"
                    lines.append(f"| {'-' if run.get('not_run') else '`' + run['name'] + '`'} | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | | {why} | | | | | |")
                    continue
                told, quality = run.get("function") or {}, run.get("quality") or {}
                lines.append(
                    f"| `{run['name']}` | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | {run.get('part', '')} | {told.get('tool_calls', 0)} | {told.get('control_steps', 0)} | "
                    f"{'yes' if run.get('contradicted') else 'no'} | {'yes' if run['completed'] else 'no'} | {quality.get('1', '-')} | {quality.get('2', '-')} |"
                )
                ran = ", ".join(f"`{name}` ({item.get('verified', 0)} of {item.get('executed', 0)} verified{', from the library' if item.get('available') else ''})" for name, item in sorted((run.get("skills") or {}).items()) if item.get("executed"))
                executed_lines.append(f"- `{run['name']}`: skills executed: {ran or 'none'}. {function_line(told)}")
            lines += ["", *executed_lines, ""]
        elif runs and second:
            lines += [
                "| run | task | case | the scene it began from | version of the library | the part that ran | selected | executed | verified (the program's own check) | otherwise than predicted | completed (the evaluator) | principle 1 (the evaluator) | principle 2 (the evaluator) |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
            ]
            executed_lines = []
            for run in runs:
                if run.get("not_run") or run.get("valid") is False:
                    why = f"not run: {run['not_run']}" if run.get("not_run") else f"not valid, and not assessed: {run.get('why_not_valid') or 'the run does not count'}"
                    lines.append(f"| {'-' if run.get('not_run') else '`' + run['name'] + '`'} | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | | {why} | | | | | | |")
                    continue
                entry, quality = run.get("skill") or {}, run.get("quality") or {}
                lines.append(
                    f"| `{run['name']}` | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | {run.get('part', '')} | {entry.get('selected', 0)} | {entry.get('executed', 0)} | "
                    f"{entry.get('verified', 0)} | {'yes' if run.get('contradicted') else 'no'} | {'yes' if run['completed'] else 'no'} | {quality.get('1', '-')} | {quality.get('2', '-')} |"
                )
                ran = ", ".join(f"`{name}` ({told.get('verified', 0)} of {told.get('executed', 0)} verified{', from the library' if told.get('available') else ''})" for name, told in sorted((run.get("skills") or {}).items()) if told.get("executed"))
                executed_lines.append(f"- `{run['name']}`: skills executed: {ran or 'none'}." + (f" Control steps of the skill under test: {entry.get('control_steps', 0)}, of them sent by functions of the library only: {entry.get('control_steps_by_package_functions_only', 0)}." if entry.get("executed") else ""))
            lines += ["", *executed_lines, ""]
        elif runs:
            lines += ["| run | task | case | the scene it began from | version of the library | completed | selected | executed | verified | otherwise than predicted |", "|---|---|---|---|---|---|---|---|---|---|"]
            for run in runs:
                if run.get("not_run"):
                    lines.append(f"| - | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | not run: {run['not_run']} | | | | |")
                    continue
                if run.get("valid") is False:
                    lines.append(f"| `{run['name']}` | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | not valid: {run.get('why_not_valid') or 'the run does not count'} | | | | |")
                    continue
                entry = run.get("skill") or {}
                lines.append(
                    f"| `{run['name']}` | {run['task']} | `{run['case']}` | {run.get('scene', '')} | {run['version']} | {'yes' if run['completed'] else 'no'} | "
                    f"{entry.get('selected', 0)} | {entry.get('executed', 0)} | {entry.get('verified', 0)} | {'yes' if run.get('contradicted') else 'no'} |"
                )
            lines.append("")
        if any(run.get("cited") for run in runs):
            # Framework 0.46.0 (the user, 2026-12-07, PROJECT.md D117): a run on record that is cited for the original side of a check is told
            # as that, with what it was made as. A result without one is told as it was.
            from friday_agent import cited_runs

            lines += [*[cited_runs.told_line(run) for run in runs if run.get("cited")], ""]
    return "\n".join(lines)


def function_line(told: Mapping[str, Any]) -> str:
    """What one run shows of a function of the package that is no shared skill, as a sentence of ``verification/index.md``
    (framework 0.39.0). ``told``: what :meth:`friday_agent.cycle_core.Core.function_use` reads of the run."""
    name = told.get("function")
    if not told.get("defined_in_the_package"):
        return f"The package that ran (`{told.get('package')}`) defines no function `{name}`."
    where = f"`{told.get('file')}` (sha256 {str(told.get('file_sha256'))[:12]}) of the package `{told.get('package')}`; the identity of its code is {str(told.get('implementation_sha256'))[:12]}"
    # Framework 0.44.0: where the host kept its own record of the run's calls into the library, what that record shows of the function
    # (``recorded``, in a cycle of the fifth version). It shows a function that calls no tool as well; without it the sentences are what they were.
    recorded = told.get("recorded") or {}
    entries = int(recorded.get("entries") or 0)
    seen = (f" The host recorded {entries} entr{'y' if entries == 1 else 'ies'} into its code in this run (`shared_calls.md`)." if recorded.get("state") == "observed"
            else " The host watched its code through the whole run and recorded no entry into it (`shared_calls.md`)." if recorded.get("state") == "not_executed" else "")
    if not told.get("calls_with_an_origin"):
        return f"`{name}` is defined in {where}. The record names no call stack, so it does not show whether the function ran.{seen}"
    if not told.get("tool_calls"):
        other = "" if not told.get("defined_again_by_the_part") else " The part of the task defines a function of that name again, and that definition is the one that ran."
        if seen:
            return f"`{name}` is defined in {where}. No tool call of the run was made with it on the call stack.{seen}{other}"
        return f"`{name}` is defined in {where}. No tool call of the run was made with it on the call stack: the record does not show it running.{other}"
    under = "; ".join(
        (f"under `{item['skill']}`" if item.get("skill") else "outside an executed skill") + f": {item['tool_calls']} tool call(s), {item['control_steps']} control step(s)"
        + (f", and the planner closed that step `{item.get('status')}`, judged `{item.get('judgement')}`" if item.get("skill") else "")
        for item in told.get("under") or ()
    )
    tools = ", ".join(f"`{tool}` {count}" for tool, count in (told.get("by_tool") or {}).items())
    same = "" if told.get("file_that_ran_sha256") in (None, told.get("file_sha256")) else " The source that ran names another digest for that file."
    return (f"`{name}` ran from {where}.{same} Tool calls with it on the call stack: {told['tool_calls']} ({tools}), sending {told['control_steps']} control step(s), "
            f"from control step {told.get('first_step')} to {told.get('last_step')}; {under}.{seen}")


def return_question_text(*, question: str, notes: Sequence[str] = (), observations: bool = False, restored_answers: int = 0, second: bool = False, third: bool = False) -> str:
    """``question.md`` of a session of the Curator that is returned results and is asked something by the user (framework 0.39.0).

    The user (2026-12-03 00:54 CST, PROJECT.md D94): "In its return, let the Curator explain which predictions held,
    which were contradicted, what scope the evidence supports, and whether it would propose a repair. If it proposes
    one, ask what it would change and what observable result it predicts on the failing start." ``question`` is what
    the registration (an addendum to it) says the user asks; ``notes`` are facts of the process the session is told,
    registered with it. The text adds no account of what the runs showed: it names where that is.
    """
    from friday_agent import cycle_three, quality_feedback

    told = "".join(f"- {line}\n" for line in notes)
    of_notes = "" if not notes else f"""
What the host has to tell you of your last hand-over:

{told}"""
    given = ["- `verification/index.md`: for each check, what was run and what the public record of each run shows, with what the host's independent\n  evaluator answered (`completed`, and the two principles)."]
    if second:
        given.append("- `verification/adapters.md`: what each adapted copy of a part changed against the part that runs now.")
    if observations:
        given.append("- `verification/observations.md`: what the host established about each run of the checks independently of what the program\n  concluded. It is feedback for this session; how it was arrived at is said there.")
    given.append("- `verification/records/`" + (f" and `verification/{cycle_three.TRAJECTORIES_DIR}/`" if third else "") + ": the public record of each run that came back" + (", as a digest and in full" if third else "") + ".")
    if second:
        given.append(f"- `{quality_feedback.ANSWERS_FILE}`: every answer of the evaluator on record about a run you are given"
                     + (f", among them {restored_answers} that were on record before your last session and were not in the `{quality_feedback.ANSWERS_FILE}` it was given (each is marked)." if restored_answers else "."))
    given.append(f"- `previous/{CURATION_FILE}`: the hand-over that asked for the checks, with what you predicted.")
    listed = "\n".join(given)
    return f"""# Before you open the task

The checks you asked for in your last session have come back.
{of_notes}
The user asks:

> {question}

Write your answer to `/work/out/{ANSWER_FILE}`, in your own words, before you open `/work/task.md`. Its form is yours.
Then read `/work/task.md` and follow it: it says what else `/work` holds and how your decision is handed over.

What came back is in `/work`, and all of it is yours to read for the answer:

{listed}
"""


def cases_text(cases: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> str:
    """``cases.md``: by task, the development cases the host can run again (``scene`` in words a role may read, ``runs``).

    Framework 0.43.2 (the user, 2026-12-05, PROJECT.md D112: "Please mark the eligible development starts before the
    Curator selects its matched replacement checks."): a case that carries ``eligible`` is marked. ``eligible`` is
    None, with ``missing`` (which evidence is missing), or the run that makes the case eligible (``run``) with where
    it comes from (``source``). A catalog none of whose cases carries the key is told as it always was.
    """
    marked = any("eligible" in told for listed in cases.values() for told in listed.values())
    lines = [
        "# The catalog of development cases the host can run again", "",
        "A case is a start of a task as the host can set it up again, with whatever the host does during the episode when that is part",
        "of the case. Every development case registered for a task whose frozen part is on record is listed, by the same rule for all.", "",
    ]
    if marked:
        lines += [
            "Each case is marked as eligible for a replacement check or not, by one rule for every task: it is eligible when the program of",
            "its task, as it is frozen, has a run on record from it that completed the task with both principles answered `met`, with what",
            "that program takes from the library as the library holds it now. A check you put to the evaluator names eligible cases. Where a",
            "case is not eligible, the line says which evidence is missing.", "",
        ]
    for task, listed in cases.items():
        lines += [f"## {task}", ""]
        for name, told in listed.items():
            line = f"- `{name}`: {told['scene']}" + (" Runs on record: " + ", ".join(f"`{run}`" for run in told["runs"]) + "." if told.get("runs") else " No run on record.")
            if "eligible" in told:
                line += (f" **Eligible**: the frozen program completed the task with both principles met from it (`{told['eligible']['run']}`, {told['eligible']['source']})." if told["eligible"]
                         else f" **Not eligible**: {told.get('missing')}.")
            lines.append(line)
        if marked and not any(told.get("eligible") for told in listed.values()):
            lines.append("- No case of this task is eligible: its replacement verification is on record as pending.")
        lines.append("")
    return "\n".join(lines)


def local_skills(traces: Mapping[str, Mapping[str, Any]], decisions: Mapping[str, Mapping[str, Any]] | None = None, *, across: bool = False, selective: bool = False) -> list[dict[str, Any]]:
    """The skills of the tasks' own that the records show executed, each with its runs and what a Curator decided of it.

    ``traces``: by run, ``task``, ``skills`` (:func:`friday_agent.library.skill_trace`) and ``part`` (the session
    whose part ran). ``decisions``: by ``task/skill``, an earlier decision of a Curator: ``disposition``, ``session``,
    ``records`` (the runs it was given), ``endings`` (what those showed of the skill) and ``parts`` (the parts that
    had run). A skill ``awaits`` a decision when none is on record (``not_considered``), or when a run since the
    decision shows an ending its records did not, or is a run of a part they did not hold (``new_evidence``).

    ``across`` (framework 0.56.0; :mod:`friday_agent.across_tasks`): a decision is open again as well on what a
    skill of another task's own showed that it was not made on (``evidence_of_other_tasks``), and every skill that
    has a decision carries ``since``, what was recorded of other tasks since it. Without it the list is what it was.

    ``selective`` (framework 0.57.0; :mod:`friday_agent.selective_review`), with ``across``: such a decision awaits
    nothing. It is ``optional``: whether the session looks at it again is its own choice, and it answers for the ones
    it looked at. What awaits a decision is then what awaited one before 0.56.0.
    """
    from friday_agent import across_tasks

    found: dict[tuple[str, str], dict[str, Any]] = {}
    for run, told in traces.items():
        for skill, entry in told["skills"].items():
            if entry.get("available") or not entry.get("executed"):
                continue
            item = found.setdefault((told["task"], skill), {"task": told["task"], "skill": skill, "runs": [], "endings": {}, "parts": []})
            item["runs"].append(run)
            item["endings"].setdefault(ending_of(entry), []).append(run)
            if told.get("part") is not None and told["part"] not in item["parts"]:
                item["parts"].append(told["part"])
    listed = []
    for (task, skill), item in sorted(found.items()):
        decision = (decisions or {}).get(f"{task}/{skill}")
        awaits = why = None
        if decision is None:
            awaits, why = "not_considered", "it has been executed in runs on record, and no decision about sharing it is on record"
        else:
            since = [run for run in item["runs"] if run not in decision.get("records", ())]
            endings = sorted(ending for ending, runs in item["endings"].items() if ending not in decision.get("endings", ()) and any(run in since for run in runs))
            parts = [part for part in item["parts"] if part not in decision.get("parts", ())]
            if endings or parts:
                awaits = "new_evidence"
                why = f"decided as `{decision.get('disposition')}` in session {decision.get('session')}; since then " + " and ".join(
                    ([f"runs show it as {', '.join(f'`{ending}`' for ending in endings)}, which the records of that decision did not"] if endings else [])
                    + (["its part was revised and has run"] if parts else [])
                )
        more: dict[str, Any] = {}
        if across and decision is not None:
            more["since"] = across_tasks.since(task, decision, [found[key] for key in sorted(found)])
            if awaits is None and more["since"] and selective:
                more["optional"] = True
            elif awaits is None and more["since"]:
                awaits, why = across_tasks.AWAITS, across_tasks.why(decision, more["since"])
        listed.append({**item, "decision": decision, "awaits": awaits, "why": why, **more})
    return listed


def local_skills_text(listed: Sequence[Mapping[str, Any]]) -> str:
    """``local_skills.md``: the skills of the tasks' own, their runs, and what was decided of each (:func:`local_skills`)."""
    lines = [
        "# The skills of the tasks' own", "",
        "Made from the public records only. A skill here is declared by the part of one task and is not shared. For each: the runs in",
        "which it was executed, by what the planner's rows show of it, and what a Curator decided of it, when one did.", "",
    ]
    for item in listed:
        lines.append(f"## task `{item['task']}`, skill `{item['skill']}`")
        lines.append("")
        lines += [f"- `{ending}` in {len(runs)} run(s): " + ", ".join(f"`{run}`" for run in runs) + "." for ending, runs in sorted(item["endings"].items())]
        decision = item.get("decision")
        lines.append("- No decision about sharing it is on record." if decision is None else f"- Decided in session {decision.get('session')}: `{decision.get('disposition')}`. {decision.get('why') or ''}".rstrip())
        if item.get("awaits"):
            lines.append(f"- It awaits a decision of this session: {item['why']}.")
        lines.append("")
    return "\n".join(lines)


def invocations_text(traces: Mapping[str, Mapping[str, Any]]) -> str:
    """``invocations.md``: for each run, the trace of its skills and the functions of the library behind them."""
    lines = ["# What ran in the runs on record", "", "Made from the public records only. `registered`: named by the task's declaration from the library; `selected`: in a", "plan the planner chose; `executed`: run by the planner; `verified`: ended done with every predicted effect confirmed.", ""]
    for name, told in traces.items():
        lines.append(f"## {told.get('task', '')}: run `{name}`")
        lines.append("")
        lines.append("| skill | from the library | registered | selected | executed | verified | control steps | of them by library functions only |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for skill, entry in told["skills"].items():
            lines.append(
                f"| `{skill}` | {'yes' if entry['available'] else 'no'} | {'yes' if entry['registered'] else 'no'} | {entry['selected']} | {entry['executed']} | "
                f"{entry['verified']} | {entry.get('control_steps', 0)} | {entry.get('control_steps_by_package_functions_only', 0)} |"
            )
        functions = told.get("library_functions") or {}
        if functions:
            lines += ["", "Functions of the library on the call stack of control steps: " + ", ".join(f"`{function}` ({steps})" for function, steps in sorted(functions.items())) + "."]
        lines.append("")
    return "\n".join(lines)


def use_text(traces: Mapping[str, Mapping[str, Any]]) -> str:
    """``use.md`` of a Proposer: for each run, what became of each skill. No function of the library is named."""
    lines = [
        "# What became of each skill in the runs on record", "",
        "Made from the public records only. `from the library`: an entry of the published library; `registered`: named by the",
        "task's declaration; `selected`: how often it was in a plan the planner chose; `executed`: how often the planner ran",
        "it; `verified`: how often it ended with every predicted effect confirmed.", "",
    ]
    for name, told in traces.items():
        lines += [f"## {told.get('task', '')}: run `{name}`", "", "| skill | from the library | registered | selected | executed | verified | control steps |", "|---|---|---|---|---|---|---|"]
        for skill, entry in told["skills"].items():
            lines.append(
                f"| `{skill}` | {'yes' if entry['available'] else 'no'} | {'yes' if entry['registered'] else 'no'} | {entry['selected']} | {entry['executed']} | "
                f"{entry['verified']} | {entry.get('control_steps', 0)} |"
            )
        lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------- triggers and stopping rules
def next_step(state: Mapping[str, Any]) -> dict[str, Any]:
    """Which step comes next in a cycle, on which trigger, or why the cycle stops. A fixed rule: no model decides it.

    ``state`` is what the host knows from its record of the cycle:

    - ``candidate_awaiting_checks``: a final hand-over of the Curator awaits the runs of the publication rule;
    - ``verification``: an accepted hand-over of the Curator whose checks are not all answered: ``adaptations`` (the
      tasks whose part the candidate needs changed, not yet changed), ``to_run`` (checks of the route ``evaluator``
      not yet run), ``to_design`` (checks of the route ``proposer`` without a trial) and ``unreturned`` (checks whose
      results the Curator has not been returned);
    - ``unseen_runs``: runs of trials of a pass the Actor has not been handed (the runs that test a revision are
      handed on with the trials of the next pass, and open no session by themselves);
    - ``trials_left``, ``passes_left``, ``verification_trials_left``, ``sessions_left`` (by role), ``proposer_stopped``;
    - ``proposer_triggers`` and ``curator_triggers``: the triggers that hold now, each with what it rests on;
    - ``tokens_left`` with ``reserve_tokens`` (kept for what comes after the cycle), ``estimates`` (by role) and
      ``later`` (what a step leaves for the steps its result needs: ``pass_proposer`` and ``pass_actor`` for the two
      sessions of a pass, which leave the Curator its session, an adaptation and one return of results;
      ``adaptation`` and ``request`` for an adaptation by the Actor and a trial the Proposer designs for the Curator,
      which leave the return of the result to the Curator).

    The order: the host's publication runs first; then the Curator's own loop, to its end (an adaptation of a part
    by the Actor, the evaluator's runs, a trial the Proposer designs for the Curator, the return of the results to
    the Curator), which opens no session of the Actor for a trial; then the Actor, when there is a trial it has not
    seen; then the Proposer, while passes and trials are left and a trigger holds; then the Curator, when a trigger
    holds; otherwise the cycle stops, and says why. A session is not opened when what is left after its estimate,
    and after what it has to leave for later, would be less than the reserve.
    """
    later = state.get("later") or {}
    # Framework 0.33.0 (the user's instruction of 2026-11-29, PROJECT.md D82: "Ring-fence 0.90M of the remaining formal budget
    # for the independent Proposer round and a possible Actor revision"): with ``ring_fence_left`` in the state, the two
    # sessions of a pass are opened within what the ring still holds and nothing else, and every other session leaves
    # the ring untouched.
    ring = state.get("ring_fence_left")
    # Framework 0.37.0: a registration may keep the ring for the Actor's revision alone (``ring_fence.sessions: ["actor"]``;
    # the user, 2026-11-30 and 2026-12-01: 900,000 tokens reserved for Friday's validation). The Proposer's session is then
    # opened by the ordinary rule, which leaves the ring untouched.
    ring_kinds = tuple(state.get("ring_fence_kinds") or ("pass_proposer", "pass_actor"))

    # Framework 0.37.0: a session that corrects a refused hand-over of its role is given that hand-over and the refusals, and is
    # opened on the estimate registered for a correction (``estimates.correction``) when there is one. Without it a refusal of
    # form could leave a revision without the session that mends it, because a whole session no longer fits.
    correcting = state.get("correcting")

    def estimate(role: str) -> int:
        if correcting == role and "correction" in state["estimates"]:
            return int(state["estimates"]["correction"])
        return int(state["estimates"][role])

    def affordable(role: str, kind: str | None = None) -> bool:
        if ring is not None and kind in ring_kinds:
            return min(ring, state["tokens_left"]) >= estimate(role)
        return state["tokens_left"] - estimate(role) - later.get(kind, 0) >= state["reserve_tokens"] + (ring or 0)

    left = state["sessions_left"]
    if state.get("candidate_awaiting_checks"):
        return {"step": "host_checks", "why": "a candidate of the library awaits the host's acceptance and regression runs"}
    verification = state.get("verification")
    if verification:
        if verification.get("adaptations"):
            if left["actor"] > 0 and state.get("adaptations_left", 0) > 0 and affordable("actor", "adaptation"):
                return {"step": "session", "role": "actor", "trigger": "adaptation_to_a_candidate", "records": [], "tasks": list(verification["adaptations"])}
            return {"step": "adaptation_not_made", "tasks": list(verification["adaptations"]), "why": "the candidate needs the part of a task changed, and no session of the Actor is left or affordable: it is run with the parts as they are"}
        if verification.get("to_run"):
            return {"step": "evaluator_runs", "checks": list(verification["to_run"])}
        if verification.get("to_design"):
            if left["proposer"] > 0 and state.get("verification_trials_left", 0) > 0 and affordable("proposer", "request"):
                return {"step": "session", "role": "proposer", "trigger": "curator_request", "records": [], "checks": [verification["to_design"][0]]}
            return {"step": "check_unresolved", "checks": list(verification["to_design"]), "why": "no session of the Proposer or no verification trial is left or affordable: the question stays open and the claim is limited accordingly"}
        # Framework 0.33.2: answers to what the Curator asked about quality that no session of its own was given are returned
        # like the results of its checks, also when no check has a result to return (``answers``).
        if verification.get("unreturned") or verification.get("answers"):
            if left["curator"] > 0 and affordable("curator_return" if "curator_return" in state["estimates"] else "curator"):
                return {"step": "session", "role": "curator", "trigger": "verification_results", "records": [], "checks": list(verification["unreturned"])}
            return {"step": "results_not_returned", "checks": list(verification["unreturned"]), "why": "no session of the Curator is left or affordable to return the results to: the candidate goes to the publication rule as it stands"}
    blocked: list[str] = []
    if state.get("unseen_runs"):
        if left["actor"] > 0 and affordable("actor", "pass_actor"):
            return {"step": "session", "role": "actor", "trigger": "new_development_evidence", "records": list(state["unseen_runs"])}
        blocked.append("runs the Actor has not seen, and no Actor session left or affordable")
    proposer = state.get("proposer_triggers") or {}
    if proposer and not state.get("proposer_stopped") and state["trials_left"] > 0 and state.get("passes_left", 1) > 0:
        if left["proposer"] > 0 and affordable("proposer", "pass_proposer"):
            trigger = next(name for name in PROPOSER_TRIGGERS if name in proposer)
            if state.get("review_first") and REVIEW_TRIGGER in proposer:
                trigger = REVIEW_TRIGGER  # framework 0.37.0: a success is reviewed as such, whatever else the records hold
            return {"step": "session", "role": "proposer", "trigger": trigger, "records": list(proposer[trigger])}
        blocked.append("a trigger of the Proposer holds, and no Proposer session left or affordable")
    curator = state.get("curator_triggers") or {}
    if curator:
        if left["curator"] > 0 and affordable("curator", "curator"):
            trigger = next(name for name in CURATOR_TRIGGERS if name in curator)
            return {"step": "session", "role": "curator", "trigger": trigger, "records": list(curator[trigger]), "triggers": {name: list(curator[name]) for name in CURATOR_TRIGGERS if name in curator}}
        blocked.append("a trigger of the Curator holds, and no Curator session left or affordable")
    why = blocked or (
        ["the Proposer proposed to stop and no trigger of the Curator holds"]
        if state.get("proposer_stopped")
        else ["no development trial or pass is left and no trigger holds"]
        if state["trials_left"] <= 0 or state.get("passes_left", 1) <= 0
        else ["no trigger holds: nothing on record calls for a trial, a revision or a change of the library"]
    )
    return {"step": "stop", "why": why}


def proposer_triggers(
    *,
    traces: Mapping[str, Mapping[str, Any]],
    runs_of_current_code: Sequence[str],
    notes: str | None,
    questions: Sequence[str] = (),
    second_pass: bool = False,
    revised_skills: Sequence[str] = (),
    expectations: Sequence[Mapping[str, Any]] = (),
    review: bool = False,
    review_first: bool = False,
    predictions_reported: bool = False,
) -> dict[str, list[str]]:
    """The Proposer's triggers that hold, from the records alone, each with the runs (or the source) it rests on.

    ``traces`` are the traces of the runs on record (``skills`` from :func:`friday_agent.library.skill_trace`,
    ``contradicted``: whether a planner row of the run has an effect contradicted or a step that did not end as
    predicted, and ``completed``: whether the task was completed at the end). ``competing_explanations`` is never
    raised by this function: it is a judgement, left to the roles' questions.

    ``second_pass``: the rule of the second pass from the Proposer to the Actor (the user's decision of 2026-11-25:
    "Start the second only if the first leaves a specific question whose answer could change the skill model"). Only
    a trigger that names a run or a skill of the code the first pass left holds then (:data:`SECOND_PASS_TRIGGERS`):
    a run of that code in which a skill ended otherwise than predicted, a run of it that did not complete the task,
    or a skill the last revision added or changed (``revised_skills``) that no run of it selected.

    Framework 0.31.0 (the user's decision of 2026-11-26, PROJECT.md D72): ``expectations`` are what the matched runs
    show of what the Actor expected of its last revision (:func:`expectation_results`). One whose condition no
    matched run met is an untested assumption; one the matched runs contradict is a contradicted prediction; one
    they show as expected opens nothing, so runs that execute exactly as before with less search answer the
    question of cost by themselves. ``questions`` (what the Actor says its records cannot settle, with what the
    answer would change) open a pass in the second pass as in the first.

    ``predictions_reported`` (framework 0.47.0, a cycle whose Actor is registered with version 10 of its harness; the
    user, 2026-12-09: "the step-count prediction was missed by one. Make that finding available in the ordinary
    review. That discrepancy alone should neither open an extra Proposer pass nor consume a question. Keep
    independent evidence actionable, such as repeated failed attempts, a contradicted skill effect, or a quality
    violation. Use the existing records for this distinction"; "A missing pair alone should neither consume a
    question nor automatically schedule a run"; "Reserve 'a skill ended otherwise than its declaration predicted'
    for an actual discrepancy between a skill's predicted effect and the execution evidence"): what the matched runs
    show of a prediction of the last revision is reported to the session that reviews the result
    (:func:`prediction_lines`) and is no trigger. ``contradicted_prediction`` then names runs in which a skill ended
    otherwise than its declaration predicted and nothing else, and a start an expectation names from which the two
    runs are not both on record raises nothing. What the records hold independently of a prediction raises what it
    raised: a run in which a skill ended otherwise than predicted, a run that did not complete the task, a skill the
    revision changed that no run selected, a question the session left. An expectation under a condition in words
    that no matched run met stays an untested assumption (PROJECT.md D72), since no start by itself is read for it.
    Without the argument the rule is that of framework 0.46.1, for a cycle registered with an earlier version.

    ``review`` (framework 0.33.0, :data:`REVIEW_TRIGGER`): in the first pass, when the code that runs now has runs on
    record and nothing else holds, the Proposer is given the opportunity to review that success.

    ``review_first`` (framework 0.37.0, the third version of the cycle's harness; the user, 2026-12-01: "An unused
    skill gave the Proposer a clearer reason to investigate than a successful episode whose handling quality had
    barely been tested"): in the first pass the review of a success holds whenever the runs of the code that runs now
    completed the task and no skill in them ended otherwise than predicted, also when a registered skill was never
    selected or the notes name an assumption. Those then hold beside it, and the fixed rule calls the session on the
    review (:func:`next_step`): they are facts of the records it is told, not the reason it is called.
    """
    found: dict[str, list[str]] = {}
    if not runs_of_current_code:
        found["no_experience"] = []
    contradicted = [name for name in runs_of_current_code if traces[name].get("contradicted")]
    if not predictions_reported:
        contradicted += [f"an expectation of the last revision that the matched runs do not show: {item['what']}" for item in expectations if item.get("status") == "not_as_expected"]
    if contradicted:
        found["contradicted_prediction"] = contradicted
    not_completed = [name for name in runs_of_current_code if traces[name].get("completed") is False]
    if not_completed:
        found["task_not_completed"] = not_completed
    selected = {skill for name in runs_of_current_code for skill, entry in traces[name]["skills"].items() if entry["selected"]}
    unmet = [f"expected of the last revision under a condition no matched run met: {item['what']} (when: {item.get('condition')})" for item in expectations if item.get("status") == "condition_not_met_by_any_run"]
    if questions:
        found["open_question"] = list(questions)
    if second_pass:
        untested = sorted(set(revised_skills) - selected) if runs_of_current_code else []
        if untested or unmet:
            found["untested_assumption"] = [f"added or changed by the last revision and selected in no run of it: {name}" for name in untested] + unmet
        return {name: found[name] for name in SECOND_PASS_TRIGGERS if name in found}
    registered = {skill for name in runs_of_current_code for skill, entry in traces[name]["skills"].items() if entry["registered"]}
    never = sorted(registered - selected)
    if never or unmet or (notes or "").strip():
        found["untested_assumption"] = [f"registered and never selected: {name}" for name in never] + unmet + (["notes.md of the code that runs now"] if (notes or "").strip() else [])
    if review_first and runs_of_current_code and "contradicted_prediction" not in found and "task_not_completed" not in found:
        found[REVIEW_TRIGGER] = list(runs_of_current_code)
    elif review and runs_of_current_code and not found:
        found[REVIEW_TRIGGER] = list(runs_of_current_code)
    return found


def counterexample_signs(*, completed: bool, contradicted: bool, answers: Sequence[str] = ()) -> list[str]:
    """Which of :data:`COUNTEREXAMPLE_SIGNS` one valid run of a trial shows; empty when the frozen code handled it.

    ``answers``: the answers on record about the run (the words a role may be given)."""
    found = []
    if not completed:
        found.append(COUNTEREXAMPLE_SIGNS[0])
    if contradicted:
        found.append(COUNTEREXAMPLE_SIGNS[1])
    if "violated" in answers:
        found.append(COUNTEREXAMPLE_SIGNS[2])
    return found


def curator_triggers(
    *, traces: Mapping[str, Mapping[str, Any]], revised_since_curation: Sequence[str], shared: Sequence[str], decisions: Mapping[str, Mapping[str, Any]] | None = None, across: bool = False,
    selective: bool = False,
) -> dict[str, list[str]]:
    """The Curator's triggers that hold, from the records alone, each with what it rests on.

    Framework 0.31.0: a skill of a task's own that was executed in a run on record and that no Curator has decided
    about (``decisions``, :func:`local_skills`) holds ``task_skill_not_considered``; one decided about that later
    runs show otherwise, or whose part was revised and has run, holds ``new_evidence_on_a_decision``. Neither names
    a skill or a remedy: every skill of every task's own is listed by the same rule.

    ``revised_since_curation``: the tasks whose part was revised since the library was last published or a Curator
    last decided. A shared skill is challenged by a run in which it was executed and not verified. A common
    behaviour is a function of the library that sent control steps for skills of two different tasks' own (skills
    that are not shared): the tasks do the same thing through the library without a shared skill naming it.
    """
    found: dict[str, list[str]] = {}
    if revised_since_curation:
        found["local_revision_may_transfer"] = sorted(revised_since_curation)
    by_function: dict[str, set[str]] = {}
    for told in traces.values():
        for function in told.get("own_skill_library_functions") or ():
            by_function.setdefault(function, set()).add(told["task"])
    common = sorted(function for function, tasks in by_function.items() if len(tasks) >= 2)
    if common:
        found["common_behaviour_in_different_tasks"] = common
    challenged = sorted(name for name, told in traces.items() if any(entry["executed"] > entry["verified"] for skill, entry in told["skills"].items() if skill in shared))
    if challenged:
        found["evidence_challenges_a_shared_skill"] = challenged
    from friday_agent import across_tasks

    # Framework 0.56.0: with `across`, a decision is open again as well on what a skill of another task's own showed since (:mod:`friday_agent.across_tasks`).
    # Framework 0.57.0: with `selective`, such a decision awaits nothing and is no trigger (:mod:`friday_agent.selective_review`).
    listed = local_skills(traces, decisions, across=across, selective=selective)
    for awaits, trigger in (("not_considered", "task_skill_not_considered"), ("new_evidence", "new_evidence_on_a_decision"), (across_tasks.AWAITS, across_tasks.TRIGGER)):
        named = [f"{item['task']}/{item['skill']}" for item in listed if item["awaits"] == awaits]
        if named:
            found[trigger] = named
    return found


# ----------------------------------------------------------------------------------- the record of the cycle
STEPS = (
    "cycle_opened", "trigger", "session", "proposal_refused", "proposal_accepted", "trial_refused", "trial_run", "actor_hand_over",
    "curation_refused", "candidate", "candidate_settled", "researcher_input", "stop",
    "check_routed", "check_run", "check_unresolved", "results_returned", "verdict", "adaptation_not_made", "host_input",
    "revision_test_run", "publication_run", "adaptation_hand_over", "hand_over_refused",
    # framework 0.31.0
    "run_not_valid", "run_again", "expectations_read", "considered", "scope_checked", "digest_checked", "publication_refused", "launch_refused", "host_scripts",
    # Framework 0.32.0, a study of several tasks: what the part a cycle starts from was written with, the boundary after a
    # task, the lock of the branch of the sealed comparison, and the one change a conditional ablation withdraws.
    "part_at_the_start", "boundary", "branch_locked", "ablation_target", "no_runnable_submission", "provenance", "preferences_at_the_start",
    # Framework 0.33.0, the second version of the cycle's harness: a request about quality and its answer, a trial the frozen
    # code handled and a counterexample, a question a Proposer could not express, what an adapted copy of a part changed,
    # the status of an entry, what a Curator was given and what it cited, and what an Actor said of its revision before a retest.
    "quality_requested", "quality_answered", "trial_handled", "counterexample", "question_not_expressible", "adapter_recorded", "entry_status", "history_given", "revision_recorded",
    # Framework 0.33.1: what the independent round left of its allocation, released to the rest of the cycle; and a candidate the
    # Curator revised after the adaptations of the cycle, which awaits validation.
    "ring_fence_released", "candidate_awaiting_validation",
    # Framework 0.37.0, the third version of the cycle's harness: what a session could open, opened and cited; the runs that
    # challenge a shared skill as they were laid out for the Curator; and the recheck of a candidate revised after its checks.
    "access_recorded", "challenges_given", "recheck_planned", "recheck_run", "recheck_not_run", "candidate_rechecked",
    # Framework 0.59.1: the runs of a recheck that were planned in a form the launcher refuses, launched as the runs they recheck were.
    "recheck_launch_corrected",
    # Framework 0.33.2: answers about quality that a hand-over of the Curator left undelivered, and their return to it.
    "answers_to_return", "answers_returned",
    # Framework 0.38.0: a cycle that continues from a hand-over of the Curator of an earlier cycle.
    "continuation",
    # Framework 0.39.0: a file of a hand-over restored from the record of its session; answers about quality of the cycle that
    # is continued, given to this one; and what the host established independently about the runs of a Curator's checks.
    "hand_over_recovered", "answers_restored", "observations_given",
    # Framework 0.41.0, the fourth version of the cycle's harness: the judgement of a first program by the registered primary
    # outcome, its freeze or its stop; a question of the Proposer with what it predicts, and what each run of its trials says of
    # the prediction and of the question; the diagnosis before a last revision; the candidates a Curator ranks, its one repair
    # and the retest of a repaired adapter; and the host's record of where each entry of the library has run.
    "first_program_judged", "first_program_frozen", "first_program_stopped", "question_recorded", "trial_read", "question_open", "diagnosis_recorded",
    "candidates_recorded", "repair_recorded", "retest_planned", "retest_run", "candidate_archived", "scope_recorded", "second_candidate_due",
    # Framework 0.42.0, the frontier of a library whose entries are offered with their evidence: the ranking a Curator freezes
    # before anything is verified, its reviews of earlier entries, the outcome it states of a round's verification, what the
    # host records of an entry from the runs, the version that is offered next, and what a part says it takes from the library.
    "ranking_frozen", "reviews_recorded", "outcome_recorded", "evidence_recorded", "library_offered", "reuse_recorded", "uses_read",
    # Framework 0.42.2: an idea without code that comes after the first hand-over of a round, the Curator's dated notes, and
    # what a later session does with either.
    "idea_recorded", "note_recorded", "note_nominated", "idea_implemented", "idea_entered", "hand_over_retaken",
    # Framework 0.43.0, the fifth version of the cycle's harness: the ordinary development start the host drew and its run; a
    # counterexample to the program of a task as it was frozen that a run of a Curator's check shows, which program a failure of
    # such a run belongs to, and what the retest of the Actor's revision shows of both versions; the one request of a Curator to
    # the Proposer; a paired test from its proposal to its frozen pair or to `unanswered`; and two runs from the same scene that
    # are given to the Actor, with a revision made on them that is not kept.
    "ordinary_start_planned", "ordinary_run", "ordinary_handled", "late_counterexample", "attribution_recorded", "late_revision_tested",
    "request_recorded", "request_answered", "pair_recorded", "pair_attempt", "pair_looks_taken", "pair_qualified", "pair_frozen", "pair_unanswered", "pair_read",
    "comparison_recorded", "comparison_given", "revision_not_kept",
    # Framework 0.43.1: a counterexample to the program of an earlier task, on record as a repair that is pending; what the
    # Curator of the cycle that found it says of it; and what a Curator concludes of its one request, with what stays uncertain.
    "repair_pending", "repair_accounted", "request_concluded",
    # Framework 0.43.2 (PROJECT.md D112): the cases of a hand-over's checks that are not eligible for a replacement check, and the
    # correction of them alone; a task whose replacement verification is pending; what the matched runs of a replacement check
    # show of the entry and of the episode, apart; what a Curator keeps of another entry for a later review; the starts of a pair
    # chosen again; a further run from the ordinary start after a revision, what it shows, and what still fails when no revision
    # is left.
    "starts_flagged", "starts_corrected", "replacement_pending", "replacement_read", "observation_kept", "pair_reselection_open", "pair_reselected", "answers_carried",
    "ordinary_rerun_planned", "ordinary_rerun_not_made", "ordinary_rerun_read", "ordinary_still_fails",
    # Framework 0.43.3 (PROJECT.md D113): what the scenes of a request to the Proposer show, read by the rule of a replacement check and
    # told as a challenge; and a later version of a program that completes the ordinary start an earlier version still failed from.
    "challenge_read", "ordinary_later_version_passes",
    # Framework 0.44.0 (PROJECT.md D114): what a revision of the program did from the scenes of a pair that was frozen with the version before it.
    "pair_revised_read",
    # framework 0.52.0: one change the host makes during the episode of a trial, registered with its case before anything runs
    "change_registered",
    # The recorded quality feedback a session that adapts a copy is given for the runs it is handed.
    "quality_given_to_an_adaptation",
    # Framework 0.45.0: a session of the Actor that repairs a program or adapts a copy is handed the host's record of the calls of its runs into the library.
    "calls_given_to_an_actor",
    # Framework 0.45.1: a run of a check that was planned under a name the host's registry of cases does not hold and left no record, planned
    # again under the name the case is registered under.
    "check_runs_replanned",
    # Framework 0.46.0 (PROJECT.md D117): a Curator's candidate package read for the names it reads before it is taken (a static check, kept
    # apart from every reading of behaviour); and the decision whether the original side of a matched check cites a run on record.
    "compatibility_checked", "original_side_decided",
    # Framework 0.47.0 (the user's instruction of 2026-12-09): the starts a revision of version 10 of the Actor's harness is told its
    # change is run from, by name, before its session runs.
    "starts_told",
    # Framework 0.49.0 (PROJECT.md D126; :mod:`friday_agent.kept_back`): the hand-over that states the outcome of a round's verification keeps
    # the library as it was; the package as it was tested, the check that failed and the Curator's reason stay on record.
    "library_kept_after_verification",
    # Framework 0.50.0 (PROJECT.md D127; :mod:`friday_agent.repair_fallback`): the hand-over that makes the one repair of a round says that the
    # library is kept as it was if the repair still fails; and what the host read of the runs of that repair when it closed the round
    # (`check_failed`: the word is honoured; anything else, `undetermined` told as itself: it does not apply).
    "repair_fallback_recorded", "repair_fallback_read",
    # Framework 0.51.0 (PROJECT.md D128; :mod:`friday_agent.carried_forward`): how the host read what a hand-over after the first of a round
    # says of the candidates and the ranking that hand-over froze, and what it took of them.
    "round_carried_forward",
    # Framework 0.53.0 (the user, 2026-12-11; :mod:`friday_agent.skill_account`): the comparisons of two tasks' skills part by part that the first
    # hand-over of a round carried, and the host's account of the item a round verified, made at its close from the records the cycle keeps.
    "whole_skills_compared", "account_recorded", "starter_recorded",
    # Framework 0.57.0 (the user, 2026-12-14; :mod:`friday_agent.selective_review`): the questions a hand-over raised about earlier decisions and the
    # looks it took, with the host's account of them (what the rule counts with, and the decisions that were and were not looked at).
    "reconsideration_recorded",
    # Framework 0.58.0 (the user, 2026-12-14; :mod:`friday_agent.look_evidence`): what a hand-over did to the questions on record that no look settled:
    # the ones it opened, took up and closed.
    "questions_kept",
    # Framework 0.59.4 (the user, 2026-12-18; :mod:`friday_agent.correction_account`): what the host put on record of a refused hand-over of the Curator beside
    # its refusals (what the refusals read together, and what the checks of the next stage find in the same files), and the account of the correction so
    # far that the session which corrects it was given.
    "correction_account_recorded", "correction_account_given",
    # The same version, after the user's review of 2026-12-19: a session the term held for that was given nothing (which is no session that was given an
    # account), whether the stream of a session that was given one shows its lines, and what of the account could not be made or read.
    "correction_account_not_given", "correction_account_shown", "correction_account_failed",
    # The same version, after the user's second message of 2026-12-19: what a hand-over that changes the package does with the claims of scope the
    # published library makes (how many it makes again, and of the others what stands in the files), read where the registration holds the term.
    "correction_account_published_claims",
)


class CycleLog:
    """The host's record of one learning cycle: one line for each thing that happened, in order, never rewritten.

    Every line says who chose (``chosen_by``: a role with its session, the fixed rule, the host, or the researcher)
    and on what (``evidence``: names of public records, or a file). ``researcher_input`` lines carry the minutes the
    researcher spent (for instance on designing scene operations), so that they can be added up.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def add(self, step: str, *, chosen_by: str, evidence: Sequence[str] = (), **told: Any) -> dict[str, Any]:
        if step not in STEPS:
            raise ValueError(f"a step of the cycle is one of {STEPS}")
        entry = {"index": len(self.entries()), "time": time.time(), "step": step, "chosen_by": chosen_by, "evidence": list(evidence), **told}
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return entry

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def researcher_minutes(self) -> float:
        return float(sum(entry.get("minutes", 0.0) for entry in self.entries() if entry["step"] == "researcher_input"))

    def trials(self) -> list[dict[str, Any]]:
        """The trials that ran, each with who chose it and under which name its run was handed on."""
        return [entry for entry in self.entries() if entry["step"] == "trial_run"]


# ----------------------------------------------------------------------------------- the frozen harness
def harness_record(
    *, campaign: Mapping[str, Any], actor: Mapping[str, Any], operations: Operations, limits: Mapping[str, Any], criteria: Mapping[str, Any], host: Mapping[str, Any] | None = None,
    quality: bool = False, scope: bool = False, second: bool = False, requests: int = 0, third: bool = False, fourth: bool = False, fifth: bool = False,
    correction_account: bool = False,
) -> dict[str, Any]:
    """What is frozen of the three roles before formal collection, with one digest over all of it.

    ``correction_account`` (framework 0.59.4; the user, 2026-12-19: "Under the same 0.59.4 framework and otherwise identical
    settings, enabling and disabling `correction_account` currently produces the same `harness_sha256`."): the cycle is opened
    under that term. What the term adds is recorded by the module that holds it (:func:`friday_agent.correction_account.record`),
    so that the digest of the harness tells a cycle opened under it from one opened without it; without it the record is what
    it was.

    ``fifth`` (framework 0.43.0): the cycle is registered with the fifth version of this harness, which builds on the
    fourth; what it adds is recorded by the module that holds it (:func:`friday_agent.cycle_five.record`).

    ``second`` (framework 0.33.0): the cycle is registered with the second version of this harness. The texts of the
    Proposer and the Curator are rendered as such a cycle tells them (the review of a success, the visible bounds, the
    request about quality with ``requests`` at a hand-over, the development history, the untested status), the
    principles are version 2, and the record names the version of the harness, the form of a request and the signs of
    a counterexample; without it the record is what it was.

    ``quality`` and ``scope`` (framework 0.32.0): the cycle is registered with the public quality principles every
    role is given, and with the Proposer's comparison of what a library documents with what was registered and
    selected. The texts of the Proposer and the Curator are then rendered as such a cycle tells them, with a stand-in
    for the preference of a task, and the record names the version of the principles; without either the record is
    what it was.

    The texts of each role (system text, prompt, and the task text rendered on fixed stand-in values, so that a
    change of a sentence changes the digest), the tools, the model and effort of the campaign, the scene operations,
    the stopping rules and budgets (``limits``) and the scoring criteria (``criteria``). ``actor`` gives the Actor's
    own record (:func:`friday_agent.transfer_round.actor_harness`). ``host`` (framework 0.31.0): the digests of the
    host's own logic for routing, publication and version pairing, and of the scripts that start its runs
    (:func:`friday_agent.cycle_host.host_record`), so that a changed script is a changed harness.
    """
    from friday_agent.roles import FILE_TOOLS

    from friday_agent import quality_principles

    from friday_agent import quality_feedback

    if second and not quality:
        raise ValueError("the second version of the cycle's harness tells the quality principles: a cycle that uses it registers them")
    principles = quality_feedback.PRINCIPLES_VERSION if second else quality_principles.VERSION
    stand_in: dict[str, Any] = {"language": "<instruction>", "requirements": ("<requirement>",), "allowance_tokens": 0}
    if quality:
        stand_in = {**stand_in, "requirements": (), "quality": quality_principles.block(("<preference>",), principles)}
    if scope:
        stand_in = {**stand_in, "scope": True}
    asking = quality_feedback.request_text(runs="<runs>", next_runs="<next>", limit=requests) if second else None
    if second:
        stand_in = {**stand_in, "second": True, "asking": asking, "bounds": {start: {name: [[0.0, 0.0], [0.0, 0.0]] for name in operations.references} for start in operations.starts}}
    proposer = proposer_text(operations=operations, records=("<run>",), covered={"<run>": "<scene>"}, trigger="no_experience", trials_left=0, **stand_in)
    asked = proposer_text(
        operations=operations, records=("<run>",), covered={"<run>": "<scene>"}, trigger="curator_request", trials_left=0,
        request={"id": "<check>", "skill": "<skill>", "question": "<question>", "explanations": ["<a>", "<b>"], "prediction": "<prediction>", "would_change": "<change>"}, **stand_in,
    )
    of_curator: dict[str, Any] = {"version": "<version>", "package_files": ("README.md",), "tasks": {"<task>": {"language": "<instruction>", "records": ["<run>"], "earlier": []}}, "history": (), "allowance_tokens": 0}
    if quality:
        of_curator["tasks"]["<task>"]["preferences"] = ["<preference>"]
        of_curator["quality"] = quality_principles.block((), principles)
    if second:
        of_curator.update(second=True, asking=quality_feedback.request_text(runs="<runs>", next_runs=None, limit=requests))
    curator = curator_text(trigger="local_revision_may_transfer", **of_curator)
    returned = curator_text(trigger="verification_results", returned=("<check>",), **of_curator)
    with_local = curator_text(trigger="task_skill_not_considered", local=({"task": "<task>", "skill": "<skill>", "why": "<why>"},), **of_curator)
    kept = curator_text(trigger="verification_results", returned=("<check>",), retained=True, **of_curator)
    with_catalog = proposer_text(operations=operations, records=("<run>",), covered={"<run>": "<scene>"}, trigger="untested_assumption", trials_left=0, cases={"<task>": ["<case>"]}, expectations=True, **stand_in)
    told = {
        "framework_version": FRAMEWORK_VERSION,
        "model": campaign["experiment"]["model"],
        "effort": campaign["experiment"]["effort"],
        "tools": list(FILE_TOOLS),
        "roles": {
            "proposer": {
                "system": PROPOSER_SYSTEM, "prompt": PROMPT, "task_text_sha256": _sha(proposer), "task_text_for_a_request_of_the_curator_sha256": _sha(asked),
                "task_text_with_the_catalog_sha256": _sha(with_catalog),
                "triggers": [name for name in PROPOSER_TRIGGERS if second or name != REVIEW_TRIGGER], "second_pass_triggers": list(SECOND_PASS_TRIGGERS), "hands_over": [PROPOSAL_FILE],
            },
            "actor": dict(actor),
            "curator": {
                "system": CURATOR_SYSTEM, "prompt": PROMPT, "task_text_sha256": _sha(curator), "task_text_when_results_are_returned_sha256": _sha(returned),
                "task_text_with_skills_of_the_tasks_own_sha256": _sha(with_local), "task_text_when_results_return_to_a_retained_library_sha256": _sha(kept),
                "dispositions": list(DISPOSITIONS), "endings": list(ENDINGS),
                "triggers": list(CURATOR_TRIGGERS), "hands_over": [CURATION_FILE, "package/"], "decisions": list(CURATOR_DECISIONS), "verdicts": list(VERDICTS),
            },
        },
        "routing": {"ownership": CURATOR_OWNERSHIP, "routes": dict(ROUTING_RULE), "after": CURATOR_AFTER, "evaluator_purposes": list(EVALUATOR_PURPOSES)},
        "order_of_steps": (next_step.__doc__ or "").strip(),
        "scene_operations": operations.told(),
        "limits": dict(limits),
        "criteria": dict(criteria),
        "measures_returned_side_by_side": list(MEASURES),
        "host": None if host is None else dict(host),
    }
    if quality:
        told["quality_principles"] = quality_principles.record(principles)
    if scope:
        told["scope_comparison"] = True
    if second:
        told["cycle_harness"] = 2
        told["roles"]["proposer"]["task_text_for_a_review_of_a_success_sha256"] = _sha(
            proposer_text(operations=operations, records=("<run>",), covered={"<run>": "<scene>"}, trigger=REVIEW_TRIGGER, trials_left=0, **stand_in)
        )
        told["roles"]["proposer"]["latitude"] = PROPOSER_LATITUDE
        told["roles"]["curator"]["entry_status"] = list(ENTRY_STATUS)
        told["quality_feedback"] = {
            "request_file": quality_feedback.REQUESTS_FILE, "answers_file": quality_feedback.ANSWERS_FILE, "answers": list(quality_feedback.ANSWERS),
            "not_assessed": quality_feedback.NOT_ASSESSED, "requests_at_a_hand_over": requests, "request_text_sha256": _sha(asking or ""),
            "answers_text_sha256": _sha(quality_feedback.answers_text(())), "reading_told_to_a_role": "primary", "reading_kept_on_the_host_beside_it": "sensitivity",
        }
        told["counterexample_signs"] = list(COUNTEREXAMPLE_SIGNS)
        told["returned_of_a_check_run"] = {"the_programs_own_check": ["selected", "executed", "verified", "otherwise_than_predicted"], "the_independent_evaluator": ["completed", "principle_1", "principle_2"]}
    if third:
        # Framework 0.37.0: the third version builds on the second; what it adds is recorded by the module that holds it.
        from friday_agent import cycle_three

        if not second:
            raise ValueError("the third version of the cycle's harness builds on the second")
        told["cycle_harness"] = 3
        told["third"] = cycle_three.record()
        told["roles"]["proposer"]["task_text_for_a_review_of_a_success_with_the_third_version_sha256"] = _sha(cycle_three.proposer_text(
            proposer_text(operations=operations, records=("<run>",), covered={"<run>": "<scene>"}, trigger=REVIEW_TRIGGER, trials_left=0, **stand_in)
        ))
        told["roles"]["curator"]["task_text_with_the_third_version_sha256"] = _sha(cycle_three.curator_text(curator))
        # Framework 0.38.0: a session that continues from a hand-over of an earlier session of the Curator (the user, 2026-12-02).
        told["roles"]["curator"]["continuation"] = {
            "prompt": CONTINUATION_PROMPT, "question": CONTINUATION_QUESTION, "question_file": QUESTION_FILE, "answer_file": ANSWER_FILE,
            "question_text_sha256": _sha(question_text(tasks=("<task>",), second=True, third=True)),
            "task_text_sha256": _sha(cycle_three.curator_text(curator_text(trigger="continuation", continues=True, **of_curator))),
        }
        # Framework 0.39.0: what a session that is returned results may be given beside them (the user, 2026-12-03), and the
        # sentence it is told of a candidate it changes when the registration leaves a revision to the user.
        told["roles"]["curator"]["return"] = {
            "prompt_when_the_user_asks_something": CONTINUATION_PROMPT, "question_file": QUESTION_FILE, "answer_file": ANSWER_FILE, "observations_file": f"verification/{OBSERVATIONS_FILE}",
            "question_text_sha256": _sha(return_question_text(question="<question>", notes=("<note>",), observations=True, restored_answers=1, second=True, third=True)),
            "revision_awaits_approval": REVISION_AWAITS_APPROVAL, "function_line_of_nothing_sha256": _sha(function_line({"function": "<function>", "package": "<package>"})),
            # Framework 0.40.0: what a return is told and asked when a copy that came back says what it took over.
            "consolidation": {"told": CONSOLIDATION_TOLD, "form": CONSOLIDATION_FORM},
        }
    if fourth:
        # Framework 0.41.0: the fourth version builds on the third; what it adds is recorded by the module that holds it.
        from friday_agent import cycle_four

        if not third:
            raise ValueError("the fourth version of the cycle's harness builds on the third")
        told["cycle_harness"] = 4
        told["fourth"] = cycle_four.record()
    if fifth:
        from friday_agent import cycle_five

        if not fourth:
            raise ValueError("the fifth version of the cycle's harness builds on the fourth")
        told["cycle_harness"] = 5
        told["fifth"] = cycle_five.record()
    if correction_account:
        from friday_agent import correction_account as account_term

        told[account_term.TERM] = account_term.record()
    return {**told, "sha256": _sha(json.dumps(told, sort_keys=True, ensure_ascii=False))}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------------- workspaces
def _private_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=False)
        stream.write("\n")


def _below(root: Path) -> Callable[[Path], str]:
    """For a path that a walk of ``root`` returned: its name below ``root``, as ``str(path.relative_to(root))`` gives it (framework 0.59.2).

    A walk returns every path as the root with the names below it joined on, so the text of the path begins with the
    text of the root and a separator, and what follows is the name. That is read off the text; where a path does not
    begin so (a root that is the directory a process stands in, written `.`), the name is made as it always was.
    0.59.1 made it from the parts of both paths for every file, which took half of the time of closing a workspace
    of a hundred and ninety thousand files.
    """
    text = str(root)
    prefix = text if text.endswith(os.sep) else text + os.sep
    cut = len(prefix)

    def below(path: Path) -> str:
        whole = str(path)
        return whole[cut:] if text != "." and whole.startswith(prefix) and len(whole) > cut else str(path.relative_to(root))

    return below


def _close(workspace: Path) -> list[dict[str, Any]]:
    listed = []
    below = _below(workspace)
    for path in sorted(workspace.rglob("*")):
        os.chmod(path, 0o700 if path.is_dir() else 0o600)
        if path.is_file():
            listed.append({"path": below(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size})
    return listed


def _feedback(path: Path, feedback: Mapping[str, bool]) -> None:
    path.write_text(
        "# What you are told of the runs besides their records\n\n" + "".join(f"- Run {name}: at its end the task was {'completed' if done else 'not completed'}.\n" for name, done in feedback.items()),
        encoding="utf-8",
    )


@side_by_side.during      # framework 0.59.3: the digests of the runs are made by a few processes, which are ended when this returns or raises
def prepare_proposer(
    *,
    workspace: Path | str,
    session_dir: Path | str,
    session: str,
    language: str,
    requirements: Sequence[str],
    operations: Operations,
    current: Mapping[str, Path | str],
    quality: str | None = None,
    library_dir: Path | str,
    records: Mapping[str, Path | str],
    covered: Mapping[str, str],
    feedback: Mapping[str, bool],
    starts: Mapping[str, Path | str],
    trigger: str,
    trials_left: int,
    allowance_tokens: int,
    questions: Sequence[str] = (),
    refusals: Sequence[str] = (),
    forbidden: Sequence[str] = (),
    request: Mapping[str, Any] | None = None,
    candidate_dir: Path | str | None = None,
    cases: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None,
    selectable: Mapping[str, Sequence[str]] | None = None,
    retained: bool = False,
    expectations: str | None = None,
    pairs: Sequence[Mapping[str, Any]] | None = None,
    traces: Mapping[str, Mapping[str, Any]] | None = None,
    second: bool = False,
    bounds: Mapping[str, Mapping[str, Sequence[Sequence[float]]]] | None = None,
    asking: str | None = None,
    answers: Sequence[Mapping[str, Any]] | None = None,
    third: bool = False,
    trajectory_cache: Path | str | None = None,
    part_note: str | None = None,
    also: Sequence[str] = (),
    fourth: Mapping[str, Any] | None = None,
    fifth: Mapping[str, Any] | None = None,
    predictions: Sequence[str] = (),
    refused: Path | str | None = None,
) -> dict[str, Any]:
    """Write the workspace of one Proposer session and the host's record of what it was handed.

    ``refused`` (framework 0.51.0; :mod:`friday_agent.carried_forward`): the file of the proposal the host refused,
    for a session that corrects it. It is given beside the refusals, for reading (``previous/``), and the task says
    so. It goes with ``refusals``.

    ``predictions`` (framework 0.47.0): the lines of :func:`prediction_lines` the text tells after the reason of the
    call (:func:`proposer_text`); they are kept in the host's record of what the session was handed.

    ``fifth`` (framework 0.43.0, the fifth version of the cycle's harness; :mod:`friday_agent.cycle_five`): the session
    is told the scenes it may ask for by relations in the place of the scene operations and their table of offsets
    (``bounds`` is then not given), a paired test, and the comparison of two runs from the same scene; with a request
    of the Curator, that how to answer it is its choice. For a task's own question it holds what ``fourth`` holds, and
    ``retries``.

    ``fourth`` (framework 0.41.0, the fourth version of the cycle's harness): which question of how many this session
    pursues and the questions of earlier proposals that are still open (:func:`friday_agent.cycle_four.proposer_text`).

    Framework 0.33.0 (``second``, the second version of the cycle's harness): ``bounds`` and ``asking`` as
    :func:`proposer_text` takes them, and ``answers`` (what ``quality.md`` tells,
    :func:`friday_agent.quality_feedback.answers_text`), written when ``asking`` is given.

    Framework 0.32.0: ``traces`` (by run, what :func:`friday_agent.library.skill_trace` tells) writes ``use.md`` and
    makes the text say that the Proposer may compare the library's documented scope with what was registered and
    selected (:data:`SCOPE_WORDS`).

    Framework 0.31.0: ``cases`` is the catalog (``cases.md``, :func:`cases_text`) and ``selectable`` the cases of it
    a trial of this session may name; ``retained`` says that the Curator that asks keeps the library as it is
    (``candidate_dir`` is then the published version, and no ``candidate/`` is written); ``expectations`` is the
    text of ``current/expectations.md`` and ``pairs`` what ``pairs.md`` tells (:func:`pairs_text`).

    ``request`` with ``candidate_dir`` makes it a session the Curator asked for (:func:`request_of`): the request
    is written as ``request.md`` in the Curator's own words, and what the candidate of the library says of itself
    goes to ``candidate/``.

    ``current``: ``skill_model`` (the declaration that runs now) and optionally ``notes`` (the notes of the session
    that wrote it). ``records``: name to the public record of a run; ``covered``: name to one line on the scene the
    run began from, in words a role may read; ``starts``: name of a development start to the public record of a
    look-only reset from it. ``forbidden``: texts that may be in no file of the workspace (:func:`leaks`);
    ``ValueError`` when one is, and nothing is left behind.
    """
    from friday_agent.evidence import write_digests
    from friday_agent.transfer_round import write_observation

    workspace, session_dir = Path(workspace), Path(session_dir)
    if set(starts) != set(operations.starts) or set(covered) != set(records) or set(feedback) != set(records):
        raise ValueError("every development start has its look, and every run on record its scene and its feedback")
    workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
    (workspace / "out").mkdir(mode=0o700)
    (workspace / "current" / "library").mkdir(parents=True)
    shutil.copyfile(current["skill_model"], workspace / "current" / "skill_model.json")
    if current.get("notes") and Path(current["notes"]).is_file():
        shutil.copyfile(current["notes"], workspace / "current" / "notes.md")
    # Framework 0.43.1: the frozen source of the task's program, beside its declaration (``current["source"]``: name to file). Copies
    # for reading: the session hands over a proposal and nothing of them.
    source_given = {}
    for name, source in sorted((current.get("source") or {}).items()):
        if Path(source).is_file():
            shutil.copyfile(source, workspace / "current" / name)
            source_given[name] = hashlib.sha256(Path(source).read_bytes()).hexdigest()
    if fifth is not None and "program.py" not in source_given:
        shutil.rmtree(workspace)
        raise ValueError("a Proposer of the fifth version of the cycle's harness is given the frozen source of the task's program (`current/program.py`)")
    for name in (skill_package.README_FILE, "skill_model.json"):
        if (Path(library_dir) / name).is_file():
            shutil.copyfile(Path(library_dir) / name, workspace / "current" / "library" / name)
    (workspace / "records").mkdir()
    if records:
        write_digests(workspace / "records", dict(records))
    else:
        (workspace / "records" / "index.md").write_text("# The runs on record\n\nNone.\n", encoding="utf-8")
    _feedback(workspace / "feedback.md", feedback)
    for name, source in starts.items():
        write_observation(source, workspace / "starts" / name)
    if questions:
        (workspace / "questions.md").write_text("# Questions left for a trial to answer\n\n" + "".join(f"- {line}\n" for line in questions), encoding="utf-8")
    if (request is None) != (candidate_dir is None):
        shutil.rmtree(workspace)
        raise ValueError("a request of the Curator comes with the candidate it is about, and a candidate with a request")
    if cases is not None:
        (workspace / "cases.md").write_text(cases_text(cases), encoding="utf-8")
    if expectations is not None:
        (workspace / "current" / "expectations.md").write_text(expectations, encoding="utf-8")
        (workspace / "pairs.md").write_text(pairs_text(pairs or ()), encoding="utf-8")
    if traces is not None:
        (workspace / "use.md").write_text(use_text(traces), encoding="utf-8")
    if asking is not None:
        from friday_agent import quality_feedback

        # Framework 0.43.2: in a cycle of the fifth version the heading says what the file holds, a verdict for each run by rule.
        (workspace / quality_feedback.ANSWERS_FILE).write_text(quality_feedback.answers_text(answers or (), by_rule=fifth is not None), encoding="utf-8")
    if request is not None:
        if not retained:
            (workspace / "candidate").mkdir()
            for name in (skill_package.README_FILE, "skill_model.json"):
                if (Path(candidate_dir) / name).is_file():
                    shutil.copyfile(Path(candidate_dir) / name, workspace / "candidate" / name)
        (workspace / "request.md").write_text(
            "# The Curator's request\n\nIn the Curator's own words.\n\n"
            f"- The shared skill it is about: `{request['skill']}`\n- What is uncertain: {request['question']}\n"
            + "- The explanations the cases on record leave:\n" + "".join(f"  - {line}\n" for line in request["explanations"])
            + f"- What the Curator predicts a record would show if its claim holds: {request['prediction']}\n"
            f"- What result would change its decision about the skill: {request['would_change']}\n"
            # Framework 0.43.2: the item the Curator verifies in this round, and what ties another entry to it, in the Curator's words.
            + (f"- The entry the Curator verifies in this round: `{request['item']}`." + (" The request is about that entry.\n" if request["item"] == request["skill"] else " The request is about another entry.\n") if request.get("item") else "")
            + (f"- Why that other entry bears on its decision, in its words: {request['connection'].get('matters')}\n- The runs it names as pointing to that entry: "
               + (", ".join(f"`{run}`" for run in request["connection"].get("trace") or ()) or "-") + ".\n" if request.get("connection") else ""),
            encoding="utf-8",
        )
    text = proposer_text(
        language=language, requirements=requirements, operations=operations, records=list(records), covered=covered, trigger=trigger,
        trials_left=trials_left, allowance_tokens=allowance_tokens, refusals=refusals, request=request,
        cases=None if cases is None else dict(selectable or {}), retained=retained, expectations=expectations is not None, scope=traces is not None, quality=quality,
        second=second, bounds=bounds, asking=asking, **({"predictions": list(predictions)} if predictions else {}),
    )
    if third:
        # Framework 0.37.0 (the third version of the cycle's harness): what a success has and has not tested, and the whole
        # public record of each run on record as files a session can read.
        from friday_agent import cycle_three

        if not second or trajectory_cache is None:
            shutil.rmtree(workspace)
            raise ValueError("the third version of the cycle's harness builds on the second and gives the exported records of the runs")
        text = cycle_three.proposer_text(text, also=also if trigger == REVIEW_TRIGGER else ())
        cycle_three.give_runs(list(records), trajectory_cache, workspace / cycle_three.TRAJECTORIES_DIR)
        (workspace / cycle_three.SENDING_FILE).write_text(cycle_three.sending_text({"the runs on record": {name: cycle_three.followed(source) for name, source in records.items()}}, note=part_note), encoding="utf-8")
    if fourth is not None:
        from friday_agent import cycle_four

        if not third or request is not None:
            shutil.rmtree(workspace)
            raise ValueError("the fourth version of the cycle's harness builds on the third, and its questions are those of a task, not of a check")
        text = cycle_four.proposer_text(text, fourth)
    if fifth is not None:
        from friday_agent import cycle_five

        if not third or fourth is not None or bounds is not None:
            shutil.rmtree(workspace)
            raise ValueError("the fifth version of the cycle's harness builds on the third, tells its own questions of a task, and gives no table of offsets")
        history = fifth.get("history")
        if history is not None:
            # Framework 0.52.0: the history of the campaign's questions up to this session, for reading (:mod:`friday_agent.question_history`).
            from friday_agent import question_history

            (workspace / question_history.DIRECTORY).mkdir()
            (workspace / question_history.DIRECTORY / question_history.FILE_TEXT).write_text(history["text"], encoding="utf-8")
            (workspace / question_history.DIRECTORY / question_history.FILE_DATA).write_text(json.dumps(history["data"], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        text = (cycle_five.request_text(text, operations=operations, retries=int(fifth.get("retries", cycle_five.PAIR_RETRIES)), scene_account=fifth.get("scene_account"), history=history is not None) if request is not None
                else cycle_five.proposer_text(text, {**fifth, "history": history is not None}, operations=operations))
    if refused is not None:
        # Framework 0.51.0: the session that corrects a refused proposal is given that proposal as it was handed over.
        from friday_agent import carried_forward

        if not refusals or not Path(refused).is_file():
            shutil.rmtree(workspace)
            raise ValueError("a refused proposal is given to the session that corrects it, with the refusals, and is a file on record")
        (workspace / "previous").mkdir()
        shutil.copyfile(refused, workspace / "previous" / PROPOSAL_FILE)
        text = text.rstrip("\n") + "\n" + carried_forward.REFUSED_PROPOSAL.format(file=PROPOSAL_FILE)
    (workspace / "task.md").write_text(text, encoding="utf-8")
    found = leaks(workspace, forbidden)
    if found:
        shutil.rmtree(workspace)
        raise ValueError("the workspace of the Proposer would hold what it may not: " + "; ".join(found))
    told = {
        **({"refused_proposal_given": hashlib.sha256(Path(refused).read_bytes()).hexdigest()} if refused is not None else {}),
        "session": session, "role": "proposer", "scope": "choice_of_a_development_trial" if request is None else "trial_for_a_check_of_the_curator", "trigger": trigger,
        "request": None if request is None else dict(request), "candidate_snapshot_sha256": None if candidate_dir is None else library.snapshot_sha256(candidate_dir), "language": language,
        "requirements": [{"source": "user", "text": line} for line in requirements], "operations": operations.told(), "records": {name: str(source) for name, source in records.items()},
        "covered": dict(covered), "feedback": dict(feedback), "trials_left": trials_left, "allowance_tokens": allowance_tokens, "questions": list(questions),
        "refusals_told": list(refusals), "session_prompts": {"system": PROPOSER_SYSTEM, "prompt": PROMPT}, "framework_version": FRAMEWORK_VERSION,
        "selectable_cases": None if cases is None else {task: list(names) for task, names in (selectable or {}).items()}, "retained": retained,
        "scope_comparison": traces is not None, "quality_told": quality,
        "workspace": str(workspace), "time": time.time(), "files": _close(workspace),
    }
    if second:
        told.update(cycle_harness=2, bounds=None if bounds is None else {start: dict(listed) for start, listed in bounds.items()}, quality_answers_told=list(answers or ()), asking=asking is not None)
    if third:
        told.update(cycle_harness=3, trajectories_given=sorted(records))
    if fourth is not None:
        told.update(cycle_harness=4, fourth=dict(fourth))
    if fifth is not None:
        told.update(cycle_harness=5, fifth={key: value for key, value in fifth.items() if key != "history"}, bounds=None, scene_requests="relations in words; no place, distance or bound of the host's is told",
                    source_given=source_given)      # framework 0.43.1: the files of the frozen program the session was given, each with its digest
        if fifth.get("history") is not None:
            # Framework 0.52.0: the history the session was given is in its workspace; the host's record of the hand-over keeps how many questions it held and what was chosen so far.
            told.update(proposer_harness=2, scene_requests="relations in words, realised by the outline of a thing; the rules and the gaps are told, no place of the host's is",
                        question_history={"questions": len(fifth["history"]["data"]["questions"]), "not_expressible": len(fifth["history"]["data"]["not_expressible"]), "chosen_so_far": fifth["history"]["counts"],
                                          "sha256": hashlib.sha256(fifth["history"]["text"].encode("utf-8")).hexdigest()})
    if predictions:
        told["predictions_told"] = list(predictions)      # framework 0.47.0: what the text told of the predictions of the last revision
    _private_json(session_dir / "handover.json", told)
    return told


@side_by_side.during      # framework 0.59.3: the digests of the runs are made by a few processes, which are ended when this returns or raises
def prepare_curator(
    *,
    workspace: Path | str,
    session_dir: Path | str,
    session: str,
    version: str,
    library_dir: Path | str,
    tasks: Mapping[str, Mapping[str, Any]],
    traces: Mapping[str, Mapping[str, Any]],
    skill_guide: str,
    trigger: str,
    history: Sequence[str],
    allowance_tokens: int,
    refusals: Sequence[str] = (),
    previous_out: Path | str | None = None,
    forbidden: Sequence[str] = (),
    cases: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None,
    limits: Mapping[str, int] | None = None,
    used_ids: Sequence[str] = (),
    verification: Mapping[str, Any] | None = None,
    triggers: Mapping[str, Sequence[str]] | None = None,
    local: Sequence[Mapping[str, Any]] | None = None,
    pairs: Sequence[Mapping[str, Any]] | None = None,
    retained: bool = False,
    quality: str | None = None,
    second: bool = False,
    asking: str | None = None,
    answers: Sequence[Mapping[str, Any]] | None = None,
    development_history: str | None = None,
    proposals: Mapping[str, Any] | None = None,
    adapters: str | None = None,
    answers_back: int = 0,
    third: bool = False,
    trajectory_cache: Path | str | None = None,
    challenges: str | None = None,
    part_note: str | None = None,
    fourth: Mapping[str, Any] | None = None,
    continues_from: Path | str | None = None,
    question: str | None = None,
    host_notes: Sequence[str] = (),
    observations: str | None = None,
    restored_answers: int = 0,
    revision_awaits_approval: bool = False,
    consolidation: Mapping[str, Sequence[str]] | None = None,
    fifth: Mapping[str, Any] | None = None,
    api_text: str | None = None,
    correction: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Write the workspace of one Curator session and the host's record of what it was handed.

    ``correction`` (framework 0.59.4; the user, 2026-12-18; :mod:`friday_agent.correction_account`): for a session that corrects
    a refused hand-over in a cycle whose registration says so, the host's account of the correction so far: ``text`` (the
    section that follows the refusals in the task; None when the host has nothing to add to them) and ``told`` (what the
    record of the session keeps of it). No file is added to the workspace; the row of ``decisions/sizes.md`` that tells the size
    of the task tells the size it has with the section, as it does of any task. Without it the task is what it was. A task
    the section cannot be added to (it tells no refusal, or not once) is written as it was, without the section: the record
    of the session then says that no account was given and why (``given``, ``failed`` of ``correction_account_told``), and
    where one was given, which lines of the task it is (``lines``).

    ``api_text`` (framework 0.46.0; the user, 2026-12-07, PROJECT.md D117: "Give the Curator an accurate account of the
    available interfaces and built-ins before it writes code."): the text a session that prepares a task is given of
    what every program has. It is written as ``api.md``, and the task names it with the check of the names a
    package reads (:func:`friday_agent.compatibility.curator_text`). Without it the workspace and the task are what
    they were.

    ``fifth`` (framework 0.43.0, the fifth version of the cycle's harness; :mod:`friday_agent.cycle_five`):
    ``request_left`` (whether the one request of this task to the Proposer is still to make), and, for a session that
    is returned results, ``attribution`` and ``original_program``: the texts of ``verification/attribution.md`` (which
    program a failure of a run of its checks belongs to, by the fixed rule) and of
    ``verification/original_program.md`` (what became of a counterexample to the program of a task as it was frozen:
    both versions side by side).

    Framework 0.39.0, for a session that is returned results (``verification``): ``question`` is what the user asks
    of it and ``host_notes`` facts of the process it is told, both from the registration; they are written as
    ``question.md`` (:func:`return_question_text`), and the session is opened with :data:`CONTINUATION_PROMPT`, which
    asks for the answer (``out/answer.md``) before the task is opened. ``observations`` is the text of
    ``verification/observations.md``: what the host established independently about the runs that come back.
    ``restored_answers`` counts the answers of ``answers`` that were on record before the session's last one and
    were not given to it. ``revision_awaits_approval``: as :func:`curator_text` takes it.

    Framework 0.40.0: ``consolidation`` names, by task, the runs of an adapted copy that come back, for the tasks whose
    copy says what it took over from the part's own code (``adapters`` then holds that and which of it ran): the task
    text asks the session to say what the candidate took over, what remains local and which paths ran, and the form
    carries the field (:data:`CONSOLIDATION_FORM`, checked by :func:`consolidation_refusals`).

    ``continues_from`` (framework 0.38.0): the hand-over of an earlier session of the Curator that this session
    continues from (the directory that holds its file and its package). The session is given the file as
    ``previous/``, the package as ``/work/out/package`` to change or to leave, and ``question.md``
    (:func:`question_text`), and is opened with :data:`CONTINUATION_PROMPT`. A session that corrects a refused
    hand-over of such a session is given what it handed over, as every correction is, with the same ``previous/``.

    Framework 0.33.0 (``second``, the second version of the cycle's harness): ``development_history`` is the text of
    ``history.md`` (:func:`friday_agent.history.text`) and ``proposals`` the proposals it names, by the name of
    their file under ``history/proposals/``; ``asking`` and ``answers`` as for :func:`prepare_proposer`;
    ``adapters`` the text of ``verification/adapters.md`` when results come back
    (:func:`friday_agent.adapter_record.text`).

    ``quality`` (framework 0.32.0): the public quality principles every role is given, as :func:`curator_text` takes
    them; each task of ``tasks`` then carries its ``preferences``.

    Framework 0.31.0: ``triggers`` are all the triggers that hold; ``local`` the skills of the tasks' own
    (:func:`local_skills`), written as ``local_skills.md``, of which those that await a decision are named in the
    task; ``pairs`` what ``pairs.md`` tells; ``retained`` says that the last hand-over kept the library as it is,
    so that the session is handed a copy of the published version to change or to leave.

    ``cases``: by task, the development cases the host can run again (:func:`cases_text`). ``limits`` and
    ``used_ids``: those of :func:`curator_text`. ``verification`` makes it the session that is returned the results
    of the checks its last session asked for (with ``previous_out``, that session's hand-over): ``results`` (what
    :func:`verification_text` tells), ``records`` (run to public record), ``feedback`` (run to whether the task was
    completed at the end), ``proposals`` (check to the proposal of the trial the Proposer designed for it) and
    optionally ``asked`` (the file of the hand-over that asked for the checks, when ``previous_out`` is a later,
    refused one).

    ``tasks``: name to ``language``, ``part`` (the directory of the part that runs now), ``earlier`` (name to the
    directory of an earlier version of the part, oldest first), ``records`` (name to public record) and ``feedback``
    (name to whether the task was completed at the end). Only records registered for the Curator are passed here.
    ``traces``: by run, what :func:`invocations_text` tells. ``previous_out`` with ``refusals`` makes it a session
    that corrects a refused hand-over.
    """
    from friday_agent.evidence import write_digests

    workspace, session_dir, library_dir = Path(workspace), Path(session_dir), Path(library_dir)
    workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
    shutil.copytree(library_dir, workspace / "library")
    (workspace / "out").mkdir(mode=0o700)
    if (refusals or verification) and previous_out is None:
        shutil.rmtree(workspace)
        raise ValueError("a session that corrects a refused hand-over, or is returned results, is given the hand-over it made")
    if continues_from is not None and (verification or not (Path(continues_from) / CURATION_FILE).is_file() or not (Path(continues_from) / "package").is_dir()):
        shutil.rmtree(workspace)
        raise ValueError("a session continues from a hand-over on record, its file and its package, and is no session that is returned results")
    if (question or host_notes or observations or restored_answers or revision_awaits_approval or consolidation) and not verification:
        shutil.rmtree(workspace)
        raise ValueError("a question of the user, the host's observations, restored answers and a revision that awaits approval belong to a session that is returned results")
    if refusals:
        shutil.copytree(Path(previous_out), workspace / "out", dirs_exist_ok=True)
    elif continues_from is not None:
        # The package of the hand-over that is continued, to change or to leave; its file is for reading (below).
        shutil.copytree(Path(continues_from) / "package", workspace / "out" / "package")
    elif verification and not retained:
        # The candidate as it was handed over, to change or to leave; the file of the hand-over is for reading.
        shutil.copytree(Path(previous_out) / "package", workspace / "out" / "package")
    else:
        shutil.copytree(library_dir, workspace / "out" / "package")
    returned: list[str] = []
    if verification:
        # The file of the hand-over that asked for the checks, for reading (``asked``; by default the last hand-over's).
        (workspace / "previous").mkdir()
        shutil.copyfile(Path(verification.get("asked") or Path(previous_out) / CURATION_FILE), workspace / "previous" / CURATION_FILE)
        base = workspace / "verification"
        (base / "records").mkdir(parents=True)
        if verification.get("records"):
            write_digests(base / "records", dict(verification["records"]))
        _feedback(base / "feedback.md", verification.get("feedback") or {})
        for name, proposal in (verification.get("proposals") or {}).items():
            (base / "proposals").mkdir(exist_ok=True)
            (base / "proposals" / f"{name}.json").write_text(json.dumps(proposal, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        (base / "index.md").write_text(verification_text(verification["results"], second=second), encoding="utf-8")
        if second:
            (base / "adapters.md").write_text(adapters or "# The adapted copies of the parts\n\nNo part was adapted for these checks.\n", encoding="utf-8")
        if observations:
            (base / OBSERVATIONS_FILE).write_text(observations, encoding="utf-8")
        if question:
            (workspace / QUESTION_FILE).write_text(return_question_text(question=question, notes=host_notes, observations=bool(observations), restored_answers=restored_answers, second=second, third=third), encoding="utf-8")
        returned = [result["id"] for result in verification["results"]]
    if continues_from is not None:
        (workspace / "previous").mkdir()
        shutil.copyfile(Path(continues_from) / CURATION_FILE, workspace / "previous" / CURATION_FILE)
        (workspace / QUESTION_FILE).write_text(question_text(tasks=list(tasks), second=second, third=third), encoding="utf-8")
    if second:
        from friday_agent import quality_feedback

        (workspace / "history.md").write_text(development_history or "# The development history\n\nNothing is on record.\n", encoding="utf-8")
        for name, proposal in (proposals or {}).items():
            (workspace / "history" / "proposals").mkdir(parents=True, exist_ok=True)
            (workspace / "history" / "proposals" / f"{name}.json").write_text(json.dumps(proposal, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        (workspace / quality_feedback.ANSWERS_FILE).write_text(quality_feedback.answers_text(answers or (), by_rule=fifth is not None), encoding="utf-8")      # framework 0.43.2
    (workspace / "cases.md").write_text(cases_text(cases or {}), encoding="utf-8")
    (workspace / "pairs.md").write_text(pairs_text(pairs or (), what="the code or the version of the library before a change and after it"), encoding="utf-8")
    (workspace / "local_skills.md").write_text(local_skills_text(local or ()), encoding="utf-8")
    awaiting = [{"task": item["task"], "skill": item["skill"], "why": item["why"]} for item in local or () if item.get("awaits")]
    for name, task in tasks.items():
        base = workspace / "tasks" / name
        # Framework 0.33.2: what a session of the Actor asked of the host about quality, with its reasons, is no part of the part
        # (the user, 2026-11-29: "Keep the requester's rationale ... host-side"). 0.33.0 and 0.33.1 copied the file with the part.
        without_requests = shutil.ignore_patterns("quality_requests.json")
        shutil.copytree(task["part"], base / "part", ignore=without_requests)
        for label, source in (task.get("earlier") or {}).items():
            shutil.copytree(source, base / "earlier" / label, ignore=without_requests)
        (base / "records").mkdir(parents=True, exist_ok=True)
        if task["records"]:
            write_digests(base / "records", dict(task["records"]))
        _feedback(base / "feedback.md", task["feedback"])
    (workspace / "invocations.md").write_text(invocations_text(traces), encoding="utf-8")
    (workspace / "skill_guide.md").write_text(skill_guide, encoding="utf-8")
    package_files = sorted(str(path.relative_to(library_dir)) for path in library_dir.rglob("*") if path.is_file())
    told_tasks = {name: {"language": task["language"], "records": list(task["records"]), "earlier": list(task.get("earlier") or {})} for name, task in tasks.items()}
    if quality is not None:
        for name, task in tasks.items():
            told_tasks[name]["preferences"] = list(task.get("preferences") or ())
    text = curator_text(
        version=version, package_files=package_files, tasks=told_tasks, trigger=trigger, history=history, allowance_tokens=allowance_tokens, refusals=refusals,
        limits=limits, returned=returned, used_ids=used_ids, triggers=triggers, local=awaiting, retained=retained, quality=quality,
        second=second, asking=asking, **({"answers_back": answers_back} if answers_back else {}), **({"continues": True} if continues_from is not None else {}),
        **({"asked": True} if question else {}), **({"observations": True} if observations else {}), **({"restored_answers": restored_answers} if restored_answers else {}),
        **({"revision_awaits_approval": True} if revision_awaits_approval else {}), **({"consolidation": sorted(consolidation)} if consolidation else {}),
    )
    if third:
        # Framework 0.37.0 (the third version of the cycle's harness): the comparison of two tasks, the whole public record
        # of each run as files a session can read, and the runs that challenge a shared skill laid out by a fixed rule.
        from friday_agent import cycle_three

        if not second or trajectory_cache is None:
            shutil.rmtree(workspace)
            raise ValueError("the third version of the cycle's harness builds on the second and gives the exported records of the runs")
        text = cycle_three.curator_text(text, comparing=sum(1 for task in tasks.values() if task["records"]) >= 2)
        if revision_awaits_approval and cycle_three.CURATOR_RECHECK in text:
            shutil.rmtree(workspace)
            raise ValueError("the text says a revised candidate is run again, and the registration leaves a revision to the user")
        for name, task in tasks.items():
            cycle_three.give_runs(list(task["records"]), trajectory_cache, workspace / "tasks" / name / cycle_three.TRAJECTORIES_DIR)
        if verification and verification.get("records"):
            cycle_three.give_runs(list(verification["records"]), trajectory_cache, workspace / "verification" / cycle_three.TRAJECTORIES_DIR)
        (workspace / cycle_three.CHALLENGES_FILE).write_text(challenges or cycle_three.challenges_text(()), encoding="utf-8")
        sent = {name: {run: cycle_three.followed(source) for run, source in task["records"].items()} for name, task in tasks.items()}
        if verification and verification.get("records"):
            sent["the runs of the checks that came back"] = {run: cycle_three.followed(source) for run, source in verification["records"].items()}
        (workspace / cycle_three.SENDING_FILE).write_text(cycle_three.sending_text(sent, note=part_note), encoding="utf-8")
    if fourth is not None:
        # Framework 0.41.0 (the fourth version of the cycle's harness): the candidates of a task, the one repair of a candidate,
        # the rule by which a candidate enters the library, and the host's record of where each entry of the library has run.
        from friday_agent import cycle_four
        from friday_agent.transfer_round import LIBRARY_SCOPE_FILE

        if not third:
            shutil.rmtree(workspace)
            raise ValueError("the fourth version of the cycle's harness builds on the third")
        text = cycle_four.curator_text(text, fourth)
        (workspace / cycle_four.FRONTIER_FILE).write_text(str(fourth["frontier"]), encoding="utf-8")
        if fourth.get("library_scope") is not None:
            (workspace / LIBRARY_SCOPE_FILE).write_text(str(fourth["library_scope"]), encoding="utf-8")
            text = cycle_four._before(text, "- `invocations.md`:", f"- `{LIBRARY_SCOPE_FILE}`: what a session that prepares a task is given of the published library: every callable entry\n  with its version, what it depends on, where it came from and its evidence.\n", what="the record of scope")
    if fifth is not None:
        # Framework 0.43.0 (the fifth version of the cycle's harness): the one request of a task to the Proposer, and which
        # program a failure of a run of the checks belongs to.
        from friday_agent import cycle_five

        if fourth is None:
            shutil.rmtree(workspace)
            raise ValueError("the fifth version of the cycle's harness builds on the fourth")
        text = cycle_five.curator_text(text, fifth)
        if fifth.get("cites"):
            # Framework 0.46.0 (PROJECT.md D117): the original side of a replacement check may cite a run on record (:mod:`friday_agent.cited_runs`).
            from friday_agent import cited_runs

            text = cited_runs.curator_text(text)
        if fifth.get("keeps"):
            # Framework 0.49.0 (PROJECT.md D126): the hand-over that states the outcome of a verification may keep the library as it was (:mod:`friday_agent.kept_back`).
            from friday_agent import kept_back

            text = kept_back.curator_text(text)
        if fifth.get("keeps_if_repair_fails"):
            # Framework 0.50.0 (PROJECT.md D127): the hand-over that makes the one repair of a round may say that the library is kept as it was if the
            # repair still fails (:mod:`friday_agent.repair_fallback`). Told where the repair is told, and nowhere else.
            from friday_agent import repair_fallback

            text = repair_fallback.curator_text(text)
        if fifth.get("carried"):
            # Framework 0.51.0 (PROJECT.md D128): the host carries the candidates and the ranking of a round forward, and a hand-over that follows
            # the runs leaves them out (:mod:`friday_agent.carried_forward`). Told where the task speaks of that hand-over.
            from friday_agent import carried_forward

            text = carried_forward.curator_text(text)
        if fifth.get("whole_skills"):
            # Framework 0.53.0 (the user, 2026-12-11; :mod:`friday_agent.skill_account`): the comparison of two tasks' skills part by part, told before
            # the ranking, and the host's account of the item that was verified, told where the task speaks of the runs that come back.
            from friday_agent import skill_account

            # Framework 0.58.0: where the registration says so, the smaller part of a comparison may be one the published library holds already.
            text = skill_account.curator_text(text, tasks=int(fifth["whole_skills"]["tasks"]), already=bool(fifth["whole_skills"].get("already")))
            if verification:
                (workspace / "verification" / skill_account.ACCOUNT_FILE).write_text(str(fifth["whole_skills"].get("account") or skill_account.text(())), encoding="utf-8")
        if fifth.get("evidence_across_tasks"):
            # Framework 0.56.0 (the user, 2026-12-14; :mod:`friday_agent.across_tasks`): the skills of every task's own side by side, with what was recorded
            # of other tasks since each decision, and the task says why such a decision is open again where it lists the skills that await one.
            from friday_agent import across_tasks

            if not fifth.get("selective_review"):
                text = across_tasks.curator_text(text)
                (workspace / "local_skills.md").write_text(str(fifth["evidence_across_tasks"]["local_skills"]), encoding="utf-8")
        if fifth.get("selective_review"):
            # Framework 0.57.0 (the user, 2026-12-14; :mod:`friday_agent.selective_review`): what is new is told once, the earlier decisions are an
            # archive that can be searched, and which of them the session looks at again is its own choice by the rule the task tells. Written
            # here, with the parts and the runs in place: the archive says where the code of each skill is, by lines, and how much there is to read.
            from friday_agent import selective_review

            if not fifth.get("evidence_across_tasks"):
                shutil.rmtree(workspace)
                raise ValueError("a Curator chooses which earlier decisions it looks at again in a cycle that keeps what a decision was made on across the tasks")
            text = selective_review.curator_text(text)
            if fifth["selective_review"].get("evidence") is not None:
                # Framework 0.58.0 (the user, 2026-12-14; :mod:`friday_agent.look_evidence`): a look settles a question on what it read of every task
                # the question concerns, and a question no look settled is kept for a later session. How a question is opened is what it was.
                from friday_agent import look_evidence

                text = look_evidence.curator_text(text)
        # Framework 0.44.0: the host's record of the calls into the functions of the library, for the runs the session is given.
        (workspace / cycle_five.CALLS_FILE).write_text(str(fifth.get("shared_calls") or shared_calls.text(())), encoding="utf-8")
        if verification:
            (workspace / "verification" / cycle_five.ATTRIBUTION_FILE).write_text(str(fifth.get("attribution") or cycle_five.attribution_text(())), encoding="utf-8")
            (workspace / "verification" / cycle_five.ORIGINAL_FILE).write_text(str(fifth.get("original_program") or cycle_five.original_text(())), encoding="utf-8")
            if fifth.get("request"):
                # Framework 0.43.1: the way from the session's own request to each run that answers it.
                (workspace / "verification" / cycle_five.REQUEST_FILE).write_text(str(fifth["request"]), encoding="utf-8")
    if api_text is not None:
        # Framework 0.46.0: what every program has, and the check of the names a package reads.
        from friday_agent import compatibility

        (workspace / compatibility.API_FILE).write_text(api_text, encoding="utf-8")
        text = compatibility.curator_text(text)
    correction_told: dict[str, Any] | None = None if correction is None else {**dict(correction.get("told") or {}), "given": False}
    if correction is not None and correction.get("text") is not None:
        # Framework 0.59.4 (the user, 2026-12-18): after the refusals of the hand-over the session is given back, what the host adds to them: what
        # those refusals read together, what the checks of the next stage find in the same files, and what the hand-overs before it were refused for.
        # The user, 2026-12-19: "ensure that a failure in optional diagnostic generation does not unnecessarily block the existing correction path":
        # a task the section cannot be added to is the task it was, and the record says that nothing was given.
        from friday_agent import correction_account

        try:
            if not refusals:
                raise ValueError("the account of a correction is given to a session that corrects a refused hand-over, and this task tells no refusal")
            text, account_lines = correction_account.curator_text(text, str(correction["text"]))
        except ValueError as error:
            correction_told.update(failed=str(error)[:400])
        else:
            correction_told.update(given=True, lines=list(account_lines))
    (workspace / "task.md").write_text(text, encoding="utf-8")
    selective_given: dict[str, Any] | None = None
    if fifth is not None and fifth.get("selective_review"):
        # Framework 0.57.0: written last, with every other file in place, so that the sizes told are the sizes of what the session is given.
        from friday_agent import selective_review

        selective_given = selective_review.write(workspace, languages={name: task["language"] for name, task in tasks.items()}, allowance_tokens=allowance_tokens, **fifth["selective_review"])
    found = leaks(workspace, forbidden)
    if found:
        shutil.rmtree(workspace)
        raise ValueError("the workspace of the Curator would hold what it may not: " + "; ".join(found))
    told = {
        "session": session, "role": "curator", "scope": "curation_of_the_shared_library", "trigger": trigger, "version": version,
        "library_snapshot_sha256": library.snapshot_sha256(library_dir), "tasks": told_tasks,
        "records": {name: {run: str(source) for run, source in task["records"].items()} for name, task in tasks.items()},
        "allowance_tokens": allowance_tokens, "refusals_told": list(refusals),
        "session_prompts": {"system": CURATOR_SYSTEM, "prompt": CONTINUATION_PROMPT if ((continues_from is not None or question) and not refusals) else PROMPT},
        "cases": {task: list(listed) for task, listed in (cases or {}).items()}, "limits": dict(limits or {}), "used_ids": list(used_ids), "returned": returned,
        "triggers": {name: list(value) for name, value in (triggers or {}).items()}, "local_awaiting": awaiting, "retained": retained, "quality_told": quality,
        "returned_records": {name: str(source) for name, source in ((verification or {}).get("records") or {}).items()},
        "framework_version": FRAMEWORK_VERSION, "workspace": str(workspace), "time": time.time(), "files": _close(workspace),
    }
    if second:
        told.update(cycle_harness=2, quality_answers_told=list(answers or ()), history_bytes=len((development_history or "").encode("utf-8")), proposals_given=sorted(proposals or {}), asking=asking is not None)
    if continues_from is not None:
        told.update(continues_from={"directory": str(continues_from), "curation_sha256": hashlib.sha256((Path(continues_from) / CURATION_FILE).read_bytes()).hexdigest(),
                                    "package_snapshot_sha256": library.snapshot_sha256(Path(continues_from) / "package")}, question=CONTINUATION_QUESTION)
    if third:
        told.update(cycle_harness=3, trajectories_given={name: sorted(task["records"]) for name, task in tasks.items()}, challenges_bytes=len((challenges or "").encode("utf-8")))
    if question or host_notes or observations or restored_answers or revision_awaits_approval:
        told.update(return_extras={"question": question, "host_notes": list(host_notes), "observations_sha256": hashlib.sha256(observations.encode("utf-8")).hexdigest() if observations else None,
                                   "restored_answers": restored_answers, "revision_awaits_approval": revision_awaits_approval})
    if consolidation:
        told.update(consolidation_asked={task: sorted(runs) for task, runs in consolidation.items()})
    if api_text is not None:
        told.update(api_given_sha256=hashlib.sha256(api_text.encode("utf-8")).hexdigest())
    if correction_told is not None:
        # Framework 0.59.4: which hand-overs the account told of, its digest and the lines of `task.md` it is; `given` is true when it was added to the task.
        told.update(correction_account_told=correction_told)
    if fourth is not None:
        told.update(cycle_harness=4, fourth={key: value for key, value in fourth.items() if key not in ("library_scope", "frontier")}, library_scope_given=fourth.get("library_scope") is not None,
                    frontier_sha256=hashlib.sha256(str(fourth["frontier"]).encode("utf-8")).hexdigest())
    if fifth is not None:
        told.update(cycle_harness=5, fifth={"request_left": bool(fifth.get("request_left")), **({"starts_only": True} if fifth.get("starts_only") else {}),
                                            **{f"{key}_sha256": hashlib.sha256(str(fifth[key]).encode("utf-8")).hexdigest() for key in ("attribution", "original_program", "request", "shared_calls") if fifth.get(key)}},
                    # Framework 0.43.2: which cases the session was told are eligible for a replacement check.
                    eligible_cases={task: sorted(case for case, entry in listed.items() if entry.get("eligible")) for task, listed in (cases or {}).items()})
        if selective_given is not None:
            # Framework 0.57.0: what the session was shown of the earlier decisions (the IDs of the archive, and which of them it may look at again),
            # apart from what its hand-over will say it looked at; and the file of the balance its launcher keeps.
            told.update(selective_review=selective_given)
    _private_json(session_dir / "handover.json", told)
    return told


def read_hand_over(directory: Path | str, name: str) -> tuple[Any, list[str]]:
    """The JSON object a role handed over as ``name`` below ``directory``, or None with why it cannot be read."""
    path = Path(directory) / name
    if not path.is_file():
        return None, [f"`{name}` is missing: nothing was handed over"]
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except (ValueError, UnicodeDecodeError) as refused:
        return None, [f"`{name}` cannot be read as JSON: {refused}"]


# ----------------------------------------------------------------------------------- sessions
PROPOSER_WALL_CLOCK_S = 2400.0
CURATOR_WALL_CLOCK_S = 3600.0


def run_role(where: Any, campaign: Mapping[str, Any], *, session: str, role: str, ledger: Any, estimate_tokens: int, wall_clock_s: float, home: Any = None, stop_margin_tokens: int = 0, account: str | None = None) -> dict[str, Any]:
    """Run the Proposer's or the Curator's session of ``session`` and take what it wrote. Returns the host's summary.

    The session is started with the texts its hand-over record names, with file tools only, in the development
    phase of the ledger (a round is opened by a reset or an Actor session, as before; these roles do not open one).
    What ``/work/out`` holds at the end is copied to the host's record of the session, as for an Actor
    (:func:`friday_agent.development.take_output`).
    """
    from friday_agent import development
    from friday_agent.ledger import LedgerRefusal
    from friday_agent.roles import RoleHome, RoleRefused, RoleRequest, run_role_session

    if role not in ("proposer", "curator"):
        raise ValueError("this starts a session of the Proposer or of the Curator; an Actor's session is started as before")
    directory, workspace = development._session_dir(where, session), development._workspace(where, session)
    handed = json.loads((directory / "handover.json").read_text(encoding="utf-8"))
    if handed.get("role") != role:
        raise ValueError(f"session {session} was prepared for the role {handed.get('role')!r}")
    home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
    told: dict[str, Any] = {"session": session, "role": role, "workspace": str(workspace)}
    try:
        result = run_role_session(
            RoleRequest(
                role=role, phase="development", prompt=handed["session_prompts"]["prompt"], system_prompt=handed["session_prompts"]["system"],
                workspace=workspace, wall_clock_s=wall_clock_s, estimate_tokens=estimate_tokens, stop_margin_tokens=stop_margin_tokens,
                # Framework 0.41.0: the account of the ledger the session is charged to, when it is not the campaign's own allowance
                # (a registered diagnostic, or a scoped account that has no token ceiling).
                **({} if account is None else {"diagnostic": account}),
                # Framework 0.57.0 (:mod:`friday_agent.selective_review`): where the session was prepared with a file of its balance, the launcher keeps it.
                **({"balance_file": balance["file"], "balance_reserve_tokens": int(balance["reserve_tokens"])} if (balance := (handed.get("selective_review") or {}).get("balance")) else {}),
            ),
            campaign=campaign, ledger=ledger, home=home,
        )
    except (RoleRefused, LedgerRefusal) as refused:
        told.update(status="not_started", reasons=list(refused.reasons))
        development._private_json(directory / "session.json", told)
        return told
    told.update(
        status=result.status, ledger_session=result.ledger_session, model_reported=result.model_reported, models_used=list(result.models_used),
        effort_sent=result.effort_sent, usage=None if result.usage is None else dict(result.usage), reconciled=result.reconciled,
        permission_denials=list(result.permission_denials), stream=str(result.stream_path), ledger=ledger.summary(),
    )
    told["handed_over"] = development.take_output(where, session)
    development._private_json(directory / "session.json", told)
    return told


def task_session(where: Any, *, session: str, parent: str, task: str, plan: str, part_dir: Path | str, package_label: str, tool_names: Sequence[str], requirements: Sequence[Any] = (), account_required: bool = False) -> dict[str, Any]:
    """Pair the part of a task with a registered package, as a session directory the existing checks and runs take.

    The acceptance and regression runs of a candidate of the library are runs of the tasks' parts, unchanged, with
    the candidate's package: this writes the session directory of one such pairing (as
    :func:`friday_agent.shared_round.split_hand_over` does for the parts a shared session handed over). From there
    the part goes through the static check, the freeze before any run and the runs like every other.
    """
    from friday_agent import development, skill_round

    target, read_package, manifest_digest = development._handed_package(where, package_label)
    directory = development._session_dir(where, session)
    (directory / "actor_out").mkdir(parents=True, mode=0o700)  # FileExistsError: a pairing is written once
    for name in skill_round.SEEDED_CODE:
        development._private_bytes(directory / "actor_out" / name, (Path(part_dir) / name).read_bytes())
    told = {
        "session": session, "parent_session": parent, "scope": "task_part_with_a_version_of_the_library", "task": task, "plan": plan,
        "framework_version": FRAMEWORK_VERSION, "tool_names": list(tool_names), "monitor_required": True, "skill_model": True,
        "account_required": account_required, "requirements": list(requirements), "learning_records": [],
        "package": {
            "label": package_label, "name": read_package.name, "from_session": parent, "manifest_sha256": manifest_digest,
            "model_entries_sha256": skill_package.entries_sha256(target), "files": [file.path for file in read_package.files], "shared": True,
        },
        "exported": {},
    }
    development._private_json(directory / "handover.json", told)
    return told
