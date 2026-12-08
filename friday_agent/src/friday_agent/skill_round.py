"""What an actor is handed in a round that asks for a skill model, and the cases such a round is run on.

The task of the session (:func:`task_text`) and the guide to the interface
(:func:`skill_guide`) are generic: they say how a skill model is written and
how the planner uses it, and nothing of what the model of a task should
contain. No thing of a scene, no cause and no remedy is named. The example
of the guide is about three joints of an arm (:mod:`friday_agent.skill_model`).

The cases of a round (:func:`register_cases`) are the host's: the starts on
which what is handed over is developed and the starts that are kept for
validation, each a seed and, where the scene is varied, the registered
variation of the task definition. They are registered once, before any
episode of the round, with the variation of the scene and what each
situation is meant to test. No role is handed that record.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION
from friday_agent.isolation.planner import (
    ACCOUNT_TEXT,
    AFTER_CANCEL,
    HARD_BASES,
    MOTION_TOOLS,
    PERCEPTION_TOOLS,
    SOFT_BASES,
    SOLVER_TOOLS,
    Bounds,
    SearchPolicy,
)
from friday_agent.interface_fault import load_spec as load_fault
from friday_agent.perturbation import load_spec
from friday_agent.skill_model import EXAMPLE_PROGRAM, MODEL_FILE, example_model

# What a session that hands over a skill model hands over with it (the user's instruction of 2026-11-14,
# about 20:55 CST, items 2 and 8): its explanations of what the records leave open, its changes, what it
# expects of the next runs and what it would use again.
LEARNING_RECORDS = ("diagnosis.md", "changes.md", "expected_outcomes.md", "lessons.md")
# The code of the last hand-over that a session finds in `/work/out` and changes in place: the declaration of
# the skill model with it when the last hand-over had one (framework 0.9.0).
SEEDED_CODE = ("program.py", MODEL_FILE, "monitor.py", "monitor_spec.json")
GROUPS = ("development", "validation", "spare")


def _named(names: Sequence[str]) -> str:
    quoted = [f"`episodes/{name}/`" for name in names]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1]


def task_text(
    *,
    language: str,
    episodes: Sequence[str],
    limits: Mapping[str, Any],
    previous: bool,
    feedback: Sequence[str],
    requirements: Sequence[str] = (),
    same_bundle: Sequence[Sequence[str]] = (),
    same_start: Sequence[Sequence[str]] = (),
    earlier_episodes: Sequence[str] = (),
    out_seeded: bool = False,
    revision: bool = False,
    limit_changes: Sequence[Sequence[Any]] = (),
    judgement: bool = False,
    scene_changes: bool = False,
    account_required: bool = False,
) -> str:
    """The task of an actor session that hands over a skill model.

    It says what a skill model is for, what the session is given and what it
    hands over. ``same_start`` names groups of handed episodes that started
    from one start (the host knows it; the frames show it). The task names no
    thing of the scene, no cause of anything in a record, no skill, no
    condition and no value.

    ``revision`` is the scope of the round after the first skill model (the
    user's instruction of 2026-11-15, item 5): the session is handed the
    records of its model's own runs, diagnoses them and revises the model
    (:func:`revision_text`). ``limit_changes`` are the limits of an episode
    that were raised since the last session, each as (what, before, now).

    ``judgement`` is the scope of the session after that (the user's
    follow-up instruction of 2026-11-15, item 5): the session is handed the
    runs of the bundle it revised, examines what its monitor judged in them
    and revises the monitoring (:func:`judgement_text`).
    """
    if judgement:
        return judgement_text(
            language=language,
            episodes=episodes,
            limits=limits,
            previous=previous,
            feedback=feedback,
            requirements=requirements,
            same_bundle=same_bundle,
            same_start=same_start,
            earlier_episodes=earlier_episodes,
            out_seeded=out_seeded,
        )
    if revision:
        return revision_text(
            language=language,
            episodes=episodes,
            limits=limits,
            previous=previous,
            feedback=feedback,
            requirements=requirements,
            same_bundle=same_bundle,
            same_start=same_start,
            earlier_episodes=earlier_episodes,
            out_seeded=out_seeded,
            limit_changes=limit_changes,
            scene_changes=scene_changes,
            account_required=account_required,
        )
    one = len(episodes) == 1
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f'its hand (`robot0_eye_in_hand`). It is told: "{language}".',
        "",
        f"You are given the records of {len(episodes)} finished episode{'' if one else 's'} of this task. What you hand over now will be run,",
        "unchanged, from several starts of this task, among them starts that are in none of the records you are",
        "given. Where things stand in the scene differs from start to start, and by more than in the records: a",
        "thing can stand at a place where no record shows it. A start can therefore call for other actions, or",
        "for fewer, than the records show. During an episode nothing calls you or any other model.",
        "",
        "## What is new in this session",
        "",
        "Until now you handed over a program: one sequence of actions, fixed when you wrote it. From now on you",
        "hand over a **skill model**. Its skills are represented apart from each other, each with the things and",
        "the parameters it can be bound to at run time, the conditions under which you expect it to work, the",
        "effects you expect of it, and its checks. A planner that is part of the framework, the same for every",
        "task, is what runs: it observes through your functions, searches over the candidates, conditions and",
        "effects of your skills for a short sequence that is predicted to reach the goal, executes it one skill at",
        "a time and compares each skill with what you predicted. `skill_guide.md` describes all of it and gives a",
        "complete example. Read it before you write.",
        "",
        "- Which skills there are is for you to decide, from your records. The planner can only decide what your",
        "  model lets it decide. An action that some starts need and others do not, or that can be bound to",
        "  different things or with different parameters, can be chosen at run time only if it is a skill of its",
        "  own, with a condition or an effect that tells the cases apart. One skill that does everything leaves the",
        "  planner nothing to choose, and so does one fixed sequence cut into pieces that always run in one order.",
        "- A condition that you learned from records, or that you suppose, ranks candidates and never excludes",
        "  one. For every claim of the model say which records support it, which speak against it, and where it",
        "  was never tried: the planner counts them.",
        "- Everything runs as code on the public observations, the public tools and the fixed perception modules.",
        "",
        "## What you are given",
        "",
        "- `api.md`: the Python a program may use and its public tools, with their signatures and descriptions.",
        "- `skill_guide.md`: how a skill model is written, checked and run, with an example.",
        "- `monitor_guide.md`: how a monitor is written and declared. A monitor stays required.",
        f"- {_named(episodes)}: the finished episode{'' if one else 's'}, each exported from its public record. Read `README.md`",
        "  there first. `digest.md` is a short table of what the monitor judged: start there. `source/program.py` is",
        "  the program that ran. The images are PNG files: your Read tool shows them to you.",
    ]
    for group in same_bundle:
        lines.append(f"- {_named(group)} ran the same program and the same monitor, unchanged.")
    for group in same_start:
        lines.append(f"- {_named(group)} started from the same start.")
    if previous:
        lines.append("- `previous/`: what you handed over in your last session (your documents, your program, your monitor).")
    if out_seeded:
        lines += [
            f"- `/work/out` already holds the code of your last hand-over ({', '.join(f'`{name}`' for name in SEEDED_CODE)}). Change these",
            "  files in place with your Edit tool; a file you leave as it is is handed over as it is.",
        ]
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
        if earlier_episodes:
            lines += [
                f"  It speaks of {', '.join(earlier_episodes)}: episodes you were given in earlier sessions under these names.",
                "  Their records are not handed again; what you wrote about them is in `previous/`.",
            ]
    lines += [
        "",
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run. The bounds of the planner are in",
        "`skill_guide.md`.",
        "",
    ]
    if requirements:
        single = len(requirements) == 1
        lines += [
            f"## {'A requirement' if single else 'Requirements'} given by the user",
            "",
            f"Besides the instruction, every episode has to meet {'this requirement' if single else 'these requirements'}, given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            "Nothing here names a thing in the scene, a place or a remedy.",
            "",
        ]
    lines += [
        "## What to do",
        "",
        "1. Read the records as evidence. Start from each `digest.md`. Where a run went otherwise than the other runs",
        "   of its bundle, or otherwise than you expected in your last session (`previous/expected_outcomes.md`), do",
        "   not settle on one cause: give the explanations you consider, the evidence for and against each, and the",
        "   observation in a later record that would tell them apart. Nothing here says which is right. If the",
        "   records do not decide, say so; a change you make then names the explanation it rests on.",
        "2. Write the skill model: `program.py` with the functions and `skill_model.json` with the declaration",
        "   (`skill_guide.md`). The roles and parameters that stay open until run time, the candidates, the",
        "   conditions (those you cannot judge from an observation say `unknown`), the predicted effects and what",
        "   depends on them, and the checks of progress, completion and deviation are yours to derive from the",
        "   records. What worked in the records has to keep working: from a start like those of the records the",
        "   model should come to do what your last program did, unless the records give a reason to do otherwise.",
        "3. Keep what the model claims apart from what it has seen: an effect is a prediction until an observation",
        "   confirms it, and the scope of every claim says where it was never tried.",
        "4. The monitor keeps its contract (`monitor_guide.md`): it judges from the public observations and is not",
        "   told which skill is running. Keep your monitor as it is unless the records, or the fact that the",
        "   sequence of actions is now chosen at run time, require a change; give the evidence for each change.",
        "   Checks for an effect on something else in the scene that is not wanted stay part of what you hand over.",
        "5. Write into `/work/out`, the files that run first:",
        "   - `program.py`: the functions of the skill model and nothing that runs by itself: no tool is called",
        "     while the file is loaded. The planner is the only entry.",
        f"   - `{MODEL_FILE}`: the declaration. It is checked against `program.py` before an episode, and a hand-over",
        "     that is refused does not run: compare it field by field with the guide.",
        "   - `monitor.py` and `monitor_spec.json`: required, checked as before.",
        "   - `diagnosis.md`: item 1. The runs you looked at, the explanations you considered for what differs, the",
        "     evidence for and against each (steps, recorded values, images with their check codes: four characters",
        "     at the right end of the strip below the image), what would tell them apart, and what you could not explain.",
        "   - `changes.md`: what became of your last program (which part is now which skill, what was dropped, what",
        "     is new) and every change of the monitor and its declaration, each with its evidence.",
        "   - `expected_outcomes.md`: what you expect when the model runs. For a start like those of the records and",
        "     for starts that differ from them in ways you can think of: which sequence you expect the planner to",
        "     choose and why, what `trace/search.jsonl` and `digest.md` of that run will show, and which conditions",
        "     you expect to be `unknown`. Say where you expect the model to fail. Write each expectation so that the",
        "     record of the run can show it right or wrong.",
        "   - `lessons.md`: what you learned in this session that you would use again, each as a rule with the",
        "     conditions under which it applies, the evidence it comes from and what would refute it.",
        "",
        "The session is bounded in time and in what it may use, and it is the only one before the model runs. What",
        "is in `/work/out` when it ends is what is taken: have the files that run complete before you write the",
        "documents, and keep the documents short.",
        "",
        "In every document keep apart what the records show and what you suppose. Mark a statement **verified**",
        "when a record shows it, and name the record (file, step, value, or image with its check code). Mark it",
        "**hypothesis** when the records agree with it and do not show it, and say what observation would confirm",
        "or refute it. You cannot run code in this session: how what you write now will behave is a hypothesis",
        "until a run shows it.",
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
        "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
    ]
    if requirements:
        lines.append("You are not told how an episode is judged against what the user requires either.")
    lines.append("")
    return "\n".join(lines)


def revision_text(
    *,
    language: str,
    episodes: Sequence[str],
    limits: Mapping[str, Any],
    previous: bool,
    feedback: Sequence[str],
    requirements: Sequence[str] = (),
    same_bundle: Sequence[Sequence[str]] = (),
    same_start: Sequence[Sequence[str]] = (),
    earlier_episodes: Sequence[str] = (),
    out_seeded: bool = False,
    limit_changes: Sequence[Sequence[Any]] = (),
    scene_changes: bool = False,
    account_required: bool = False,
) -> str:
    """The task of a session that is handed the runs of its own skill model and revises it.

    The user's instruction of 2026-11-15, item 5: the actor is given the
    permitted public records, its existing model and its learning records,
    and is told truthfully that the number of things and their arrangement
    can vary; it is asked to diagnose the evidence and to revise the model.
    The text gives no cause, no formula, no representation and no action to
    take: what a discrepancy concerns (what was perceived, which thing a role
    was bound to, a condition, a predicted effect, the composition of a
    sequence, the execution of a skill) is for the actor to find. Changes of
    the model and changes of the execution are asked for apart.

    ``scene_changes`` (framework 0.12.0; the user's instruction of the
    evening of 2026-11-15, item 4) is for a session whose records hold runs
    in which the scene changed while the robot worked, and whose hand-over
    will meet such runs: the task then says so, truthfully and in general.
    It does not say in which record, what changed, when, or by whom, and it
    gives no reading of what the bundle did. The records are then no longer
    the first runs of the model the session sees, and the text says that
    too. ``account_required`` makes the model's own account at the end of an
    episode (``conclude``; :func:`account_guide`) part of what is handed
    over.
    """
    one = len(episodes) == 1
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f'its hand (`robot0_eye_in_hand`). It is told: "{language}".',
        "",
        f"You are given the records of {len(episodes)} finished episode{'' if one else 's'} of this task. What you hand over now will be run,",
        "unchanged, from several starts of this task, among them starts that are in none of the records you are",
        "given. Where things stand in the scene differs from start to start, and by more than in the records: a",
        "thing can stand at a place where no record shows it. The number of things in the scene and how they are",
        "arranged can differ from start to start as well. A start can therefore call for another sequence of",
        "actions than any record shows. During an episode nothing calls you or any other model.",
    ]
    if scene_changes:
        lines += [
            "",
            "A scene can also change while the robot works: a thing can come to stand somewhere else during an episode",
            "without the robot having moved it. This is so in some of the records you are given, and it will be so in",
            "some of the runs of what you hand over. Nothing tells a program when it happens: it shows only in what the",
            "cameras and the gripper show afterwards.",
        ]
    lines += [
        "",
        "## What this session is for",
        "",
        *(
            (
                "What you handed over in your last session, the skill model and the monitor, has since been run by the",
                "planner, unchanged. The records you are given are those runs.",
            )
            if scene_changes
            else (
                "In your last session you handed over a skill model. It has since been run by the planner, unchanged. The",
                "records you are given are runs of it: for the first time you see what the planner did with your model.",
            )
        ),
        "Each record shows what was observed through your functions, which candidates and bindings your generators",
        "offered, how each condition was judged and on which facts, what your effects predicted and what was observed",
        "after each skill, which sequence was chosen and why, and how each executed skill was judged. In this session",
        "you diagnose that evidence and revise the model.",
        "",
        "- A prediction that an observation contradicted is evidence about the model, also when the episode went on",
        "  and ended well. So is a skill that was judged failed or deviated, a revision of a plan, a search that found",
        "  no sequence, and a bound or a limit that was reached.",
        "- For everything that went otherwise than your model said, find out what it concerns: what was perceived,",
        "  which thing a role was bound to, a condition under which a skill applies, a predicted effect, how skills",
        "  were composed into a sequence, or how a skill was executed. Nothing here says which. The records decide;",
        "  where they do not, say so.",
        "- Revise the model so that what it claims holds for what the records show and for starts that differ from",
        "  them in the ways the first paragraph names. How the model represents the scene, its skills and its claims",
        "  is yours to decide.",
        "- Keep the motions of your skills (what `execute` does) as they are unless a record gives a reason to change",
        "  one. A change of the model (its facts, roles, parameters, candidates, conditions, effects, checks and the",
        "  declaration) and a change of how a skill is executed are reported apart, each with its evidence, so that",
        "  what each of them did can be told from the next runs.",
        "- The planner can only decide what your model lets it decide. A condition that you learned from records, or",
        "  that you suppose, ranks candidates and never excludes one. For every claim of the model say which records",
        "  support it, which speak against it, and where it was never tried: the planner counts them. The runs you are",
        "  given now are such records.",
        "- Everything runs as code on the public observations, the public tools and the fixed perception modules.",
        "",
        "## What you are given",
        "",
        "- `api.md`: the Python a program may use and its public tools, with their signatures and descriptions.",
        "- `skill_guide.md`: how a skill model is written, checked and run, with an example, and the bounds of the",
        "  planner as they are now.",
        "- `monitor_guide.md`: how a monitor is written and declared, with the limits as they are now. A monitor stays",
        "  required.",
        f"- {_named(episodes)}: the finished episode{'' if one else 's'}, each exported from its public record. Read `README.md`",
        "  there first. `digest.md` gives the planner's trace and what the monitor judged in a few lines: start there.",
        "  `trace/search.jsonl` is the planner's trace in full. `source/program.py` is the program that ran. The images",
        "  are PNG files: your Read tool shows them to you.",
    ]
    for group in same_bundle:
        lines.append(f"- {_named(group)} ran the same skill model and the same monitor, unchanged.")
    for group in same_start:
        lines.append(f"- {_named(group)} started from the same start.")
    if previous:
        lines.append("- `previous/`: what you handed over in your last session (your documents, your skill model, your monitor).")
    if out_seeded:
        lines += [
            f"- `/work/out` already holds the code of your last hand-over ({', '.join(f'`{name}`' for name in SEEDED_CODE)}). Change these",
            "  files in place with your Edit tool; a file you leave as it is is handed over as it is.",
        ]
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
        if earlier_episodes:
            lines += [
                f"  It speaks of {', '.join(earlier_episodes)}: episodes you were given in earlier sessions under these names.",
                "  Their records are not handed again; what you wrote about them is in `previous/`.",
            ]
    lines += [
        "",
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run. The bounds of the planner are in",
        "`skill_guide.md`.",
    ]
    if limit_changes:
        lines += [
            "",
            "Since your last session these limits were raised. What you handed over then was written under the earlier",
            "values, and the runs you are given may have been made under either: each record states its own.",
            "",
            *(f"- {what}: {now} (it was {before})." for what, before, now in limit_changes),
        ]
    lines.append("")
    if requirements:
        single = len(requirements) == 1
        lines += [
            f"## {'A requirement' if single else 'Requirements'} given by the user",
            "",
            f"Besides the instruction, every episode has to meet {'this requirement' if single else 'these requirements'}, given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            "Nothing here names a thing in the scene, a place or a remedy.",
            "",
        ]
    lines += [
        "## What to do",
        "",
        "1. Read the records as evidence. Start from each `digest.md`, then read `trace/search.jsonl`. Compare each run",
        "   with what your model predicted in it and with what you expected in your last session",
        "   (`previous/expected_outcomes.md`). Where they differ, do not settle on one cause: give the explanations you",
        "   consider, the evidence for and against each, and the observation in a later record that would tell them",
        "   apart. Nothing here says which is right. If the records do not decide, say so; a change you make then names",
        "   the explanation it rests on.",
        "2. Revise the skill model: `program.py` with the functions and `skill_model.json` with the declaration",
        "   (`skill_guide.md`). What worked in the records has to keep working: from a start like those of the records",
        "   the model should come to do what it did there, unless the records give a reason to do otherwise.",
        "3. Keep what the model claims apart from what it has seen: an effect is a prediction until an observation",
        "   confirms it. Bring the support, the counterexamples and the scope of every claim up to date with the runs",
        "   you are given: a step that did what was predicted is a record for the claim, one that did not is a record",
        "   against it.",
        "4. The monitor keeps its contract (`monitor_guide.md`): it judges from the public observations and is not",
        "   told which skill is running. Keep your monitor as it is unless the records, the limits of an episode as",
        "   they are now, or the revised model require a change; give the evidence for each change. Checks for an",
        "   effect on something else in the scene that is not wanted stay part of what you hand over.",
        "5. Write into `/work/out`, the files that run first:",
        "   - `program.py`: the functions of the skill model and nothing that runs by itself: no tool is called",
        "     while the file is loaded. The planner is the only entry.",
        f"   - `{MODEL_FILE}`: the declaration. It is checked against `program.py` before an episode, and a hand-over",
        "     that is refused does not run: compare it field by field with the guide.",
        "   - `monitor.py` and `monitor_spec.json`: required, checked as before.",
        "   - `diagnosis.md`: item 1. For each thing that went otherwise than the model said: where it is in the",
        "     records (file, step, value, or image with its check code: four characters at the right end of the strip",
        "     below the image), what it concerns (what was perceived, a binding, a condition, a predicted effect, the",
        "     composition, the execution), the explanations you considered with the evidence for and against each,",
        "     what would tell them apart, and what you could not explain.",
        "   - `changes.md`, in three parts. **Model**: every change of a fact, role, parameter, candidate generator,",
        "     condition, effect or check and of the declaration. **Execution**: every change of what a skill's `execute`",
        "     or `finish` does. **Monitor**: every change of the monitor and its declaration. Each change with the",
        "     evidence it rests on and with what you expect it to change in the next runs. A part without a change says so.",
        "   - `expected_outcomes.md`: what you expect when the revised model runs. For a start like each of the records",
        "     and for starts that differ from them in ways you can think of: which sequence you expect the planner to",
        "     choose and why, bound to what, what `trace/search.jsonl` and `digest.md` of that run will show, and which",
        "     conditions you expect to be `unknown`. Say where you expect the model to fail. Write each expectation so",
        "     that the record of the run can show it right or wrong.",
        "   - `lessons.md`: what you learned in this session that you would use again, each as a rule with the",
        "     conditions under which it applies, the evidence it comes from and what would refute it.",
    ]
    if account_required:
        lines += [
            "6. Give your model its own account of every episode: name a function `conclude` in the declaration",
            "   (`skill_guide.md`, section 11). It is called once at every ending of an episode, also when no sequence",
            "   was found or a bound was reached, and what it returns is recorded: what your model says of the complete",
            "   task, of each requirement, and, when it has grounds, what of the model it would have revised and on",
            "   which evidence of the episode. It decides nothing in the episode and starts nothing. In this session it",
            "   is part of what you hand over: a declaration that names no `conclude` is refused.",
        ]
    lines += [
        "",
        "The session is bounded in time and in what it may use, and it is the only one before the model runs. What",
        "is in `/work/out` when it ends is what is taken: have the files that run complete before you write the",
        "documents, and keep the documents short.",
        "",
        "In every document keep apart what the records show and what you suppose. Mark a statement **verified**",
        "when a record shows it, and name the record (file, step, value, or image with its check code). Mark it",
        "**hypothesis** when the records agree with it and do not show it, and say what observation would confirm",
        "or refute it. You cannot run code in this session: how what you write now will behave is a hypothesis",
        "until a run shows it.",
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
        "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
    ]
    if requirements:
        lines.append("You are not told how an episode is judged against what the user requires either.")
    lines.append("")
    return "\n".join(lines)


def judgement_text(
    *,
    language: str,
    episodes: Sequence[str],
    limits: Mapping[str, Any],
    previous: bool,
    feedback: Sequence[str],
    requirements: Sequence[str] = (),
    same_bundle: Sequence[Sequence[str]] = (),
    same_start: Sequence[Sequence[str]] = (),
    earlier_episodes: Sequence[str] = (),
    out_seeded: bool = False,
) -> str:
    """The task of a session that examines what its monitor judged in the runs of its bundle and revises the monitoring.

    The user's follow-up instruction of 2026-11-15, item 5: the actor is given
    relevant public records, its own previous artifacts and the feedback the
    protocol permits; it is asked to diagnose cancel requests that the
    observations do not support and to improve the monitoring while it stays
    sensitive to real adverse events; evidence, proposed changes and expected
    outcomes are required before anything is executed. The text says which
    kinds of thing a judgement can concern and gives no finding: it does not
    say which events of the records are supported, what produced any of them,
    or how a monitor should decide. A monitor that raises fewer events
    because it stopped watching has not done the task, and the text says so.
    """
    one = len(episodes) == 1
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f'its hand (`robot0_eye_in_hand`). It is told: "{language}".',
        "",
        f"You are given the records of {len(episodes)} finished episode{'' if one else 's'} of this task. What you hand over now will be run,",
        "unchanged, from several starts of this task, among them starts that are in none of the records you are",
        "given. Where things stand in the scene differs from start to start, and so can the number of things and",
        "how they are arranged. During an episode nothing calls you or any other model.",
        "",
        "## What this session is for",
        "",
        "In your last sessions you handed over a skill model with a monitor. They have since been run, unchanged, from",
        "starts you had seen and from starts you had not. The records you are given are such runs. This session is",
        "about what your monitor judged in them.",
        "",
        "- A `cancel` of a monitor interrupts the action that is running. In the records your monitor raised deviation",
        "  events and asked for `cancel`. For every such event establish, from the record itself, whether what the",
        "  event names happened in the scene at that time: from the features the monitor was given at that check and",
        "  at the checks around it, the frames of those steps, the state of the robot and the planner's trace.",
        "- An event that the record does not support is a judgement error of the monitor. So is an effect on a thing",
        "  in the scene that the record shows and the monitor did not report. Diagnose each of them: what in the",
        "  monitor's inputs, in what it keeps from one check to the next, or in its rules produced the judgement.",
        "  Nothing here says which events are of which kind, or what the cause of any of them is. The records decide;",
        "  where they do not, say so.",
        "- Revise the monitoring so that it asks for `cancel` only where the observations support it, and so that it",
        "  still reports a real adverse effect on a thing in the scene: a thing that is toppled, dropped, or moved",
        "  from where it stood while the robot is not acting on it, whatever caused that. Both are required. Both are checked",
        "  after your hand-over: on the records you are given, where your revised monitor is run again step by step,",
        "  and in new runs from starts you have not seen, in some of which such an effect does happen. A monitor that",
        "  raises fewer events because it no longer watches for them has not done this task.",
        "- What your monitor judges of the goal, and its declaration, are to keep working as they do in the records.",
        "- Keep the skill model and the motions of your skills as they are unless a record gives a reason to change",
        "  one. A change of the monitor, a change of the model and a change of how a skill is executed are reported",
        "  apart, each with its evidence, so that what each of them did can be told from the next runs.",
        "- Everything runs as code on the public observations, the public tools and the fixed perception modules.",
        "  How the monitor decides is yours to design.",
        "",
        "## What you are given",
        "",
        "- `evidence.md`: every handed episode at a glance, one line each: how it ended and what its monitor raised and",
        "  asked for. Start here.",
        "- `evidence/<episode>.md`: every check of the monitor in that episode, one line each, with the monitor's own",
        "  evidence lines. These two are made from the same records as the exports below and add nothing to them;",
        "  they are there so that you can find what to open.",
        f"- {_named(episodes)}: the finished episode{'' if one else 's'}, each exported in full from its public record. Open what you",
        "  need: `README.md` there says what each file is. `trace/monitors.jsonl` has every check in full,",
        "  `trace/other-events.jsonl` every feature the monitor was given, `media/overlays/` the masks of each",
        "  segmentation request drawn over its frame, `media/keyframes/` the frames, `trace/search.jsonl` the planner's",
        "  trace, `source/program.py` the program that ran. The images are PNG files: your Read tool shows them to you.",
        "- `api.md`: the Python a program may use and its public tools.",
        "- `monitor_guide.md`: how a monitor is written and declared, with the limits as they are now. A monitor stays",
        "  required.",
        "- `skill_guide.md`: how a skill model is written, checked and run, and the bounds of the planner.",
    ]
    for group in same_bundle:
        lines.append(f"- {_named(group)} ran the same skill model and the same monitor, unchanged.")
    for group in same_start:
        lines.append(f"- {_named(group)} started from the same start.")
    if previous:
        lines.append("- `previous/`: what you handed over in your last session (your documents, your skill model, your monitor).")
    if out_seeded:
        lines += [
            f"- `/work/out` already holds the code of your last hand-over ({', '.join(f'`{name}`' for name in SEEDED_CODE)}). Change these",
            "  files in place with your Edit tool; a file you leave as it is is handed over as it is.",
        ]
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
        if earlier_episodes:
            lines += [
                f"  It speaks of {', '.join(earlier_episodes)}: episodes you were given in earlier sessions under these names.",
                "  Records that are not handed again are not in `/work`; what you wrote about them is in `previous/`.",
            ]
    lines += [
        "",
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run. What a monitor may ask for is in",
        "`monitor_guide.md`.",
        "",
    ]
    if requirements:
        single = len(requirements) == 1
        lines += [
            f"## {'A requirement' if single else 'Requirements'} given by the user",
            "",
            f"Besides the instruction, every episode has to meet {'this requirement' if single else 'these requirements'}, given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            "Nothing here names a thing in the scene, a place or a remedy.",
            "",
        ]
    lines += [
        "## What to do",
        "",
        "1. Collect the evidence. From `evidence.md` list every deviation event and every `cancel` of every record. For",
        "   each, read the checks around it in `evidence/<episode>.md`, then what you need of the full export: the",
        "   features of those checks, the overlays and the frames of those steps. Decide for each event whether the",
        "   record supports it, does not support it, or does not decide, and write down what shows it (file, step,",
        "   value, or image with its check code: four characters at the right end of the strip below the image).",
        "   Look also for the other error: an effect on a thing that a record shows and no event reported.",
        "2. Diagnose. For the events the records do not support, and for effects that went unreported, do not settle",
        "   on one cause: give the explanations you consider, the evidence for and against each, and the observation",
        "   that would tell them apart. If the records do not decide, say so; a change you make then names the",
        "   explanation it rests on.",
        "3. Propose and make the changes. Revise `monitor.py` and `monitor_spec.json` in `/work/out` within the contract",
        "   and the limits of `monitor_guide.md`. For every change say which evidence it rests on, what it is expected",
        "   to change, and what it must not change: which real effects it still reports, and how. Leave `program.py`",
        f"   and `{MODEL_FILE}` as they are unless a record gives a reason; a hand-over that is refused by the check",
        "   does not run.",
        "4. State the expected outcomes before anything runs. Your revised monitor is run again on every record you are",
        "   given, on the steps and with the features those records hold, before any new episode. This is open loop:",
        "   the recorded run does not change, so a request of the monitor changes nothing in it, and a check that asks",
        "   for a feature the record does not hold (another text, another camera, another step) cannot be judged again.",
        "   Write for every record what the revised monitor will report on it: which events at which steps, which",
        "   requests, and when it declares. Write what it will report in a run in which a thing is toppled, dropped or",
        "   moved while the robot is not acting on it. Say where you expect it to fail.",
        "5. Write into `/work/out`, the files that run first:",
        "   - `monitor.py` and `monitor_spec.json`: required, checked as before.",
        f"   - `program.py` and `{MODEL_FILE}`: the skill model, as you hand it over.",
        "   - `diagnosis.md`: items 1 and 2. A table of every event of every record with your reading of it (supported,",
        "     not supported, not decided) and what shows it; then the diagnosis, with the explanations you considered,",
        "     the evidence for and against each, what would tell them apart, and what you could not explain.",
        "   - `changes.md`, in three parts. **Monitor**: every change of the monitor and its declaration. **Model**:",
        "     every change of a fact, role, parameter, candidate generator, condition, effect or check and of the",
        "     declaration. **Execution**: every change of what a skill's `execute` or `finish` does. Each change with",
        "     the evidence it rests on and with what you expect it to change in the next runs. A part without a",
        "     change says so.",
        "   - `expected_outcomes.md`: item 4. Each expectation written so that the replay of a record, or the record of",
        "     a new run, can show it right or wrong.",
        "   - `lessons.md`: what you learned in this session that you would use again, each as a rule with the",
        "     conditions under which it applies, the evidence it comes from and what would refute it.",
        "",
        "The session is bounded in time and in what it may use, and it is the only one before the bundle runs. What",
        "is in `/work/out` when it ends is what is taken: have the files that run complete before you write the",
        "documents, and keep the documents short. You do not need to read every file of every export: read what the",
        "question in front of you needs.",
        "",
        "In every document keep apart what the records show and what you suppose. Mark a statement **verified**",
        "when a record shows it, and name the record (file, step, value, or image with its check code). Mark it",
        "**hypothesis** when the records agree with it and do not show it, and say what observation would confirm",
        "or refute it. You cannot run code in this session: how what you write now will behave is a hypothesis",
        "until a replay or a run shows it.",
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
        "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
    ]
    if requirements:
        lines.append("You are not told how an episode is judged against what the user requires either.")
    lines.append("")
    return "\n".join(lines)


def account_guide() -> str:
    """The section of the guide on a model's own account at the end of an episode (``conclude``; framework 0.12.0).

    It is added to the guide of a session that is told of the interface
    (:func:`skill_guide` with ``account``). A first version of the text: it
    says what the function is called with, what it returns and that nothing
    is decided by it; it names no thing, no requirement and no remedy.
    """
    return f"""
## 11. Your own account at the end of an episode (optional)

The declaration may name one more function at its top level, beside `finish`:

```
"conclude": "<function>" or null
```

`conclude(facts, history, end)` is called once at every ending of an episode: when the goal was observed
(after `finish`), when a bound was reached, when no sequence was found, when the episode was over. `facts` are
the facts of the last observation, `history` is the list a `candidates` function is given, and `end` is the
planner's own summary: `{{"goal_observed": true | false, "why": "...", "episode_end": "<reason>" or null,
"plans": [[...], ...], "counters": {{...}}}}`. `episode_end` is the public reason by which the episode ended when it
ended while the program ran (for instance `declared_done` or `step_budget`), and `null` when the planner ended
by itself. It may call every tool that sends no control step; the calls count like those of a search. It returns

```
{{"task": "complete" | "incomplete" | "unknown",
 "requirements": [{{"name": "...", "status": "held" | "violated" | "unknown", "evidence": "..."}}, ...],
 "revision_request": null or {{"what": "...", "why": "...", "evidence": ["<step, condition, prediction or event>", ...]}},
 "evidence": "..."}}
```

- `task` is what your model says of the complete task: the instruction and everything that was required with
  it, as far as the observations of this episode let it tell. It is not the declaration of your monitor and
  does not replace it.
- `requirements` has one entry for each requirement you were given, under a short name of your own: whether
  the observations of the episode show that it held throughout, that it was violated at some step, or
  neither. What was violated at a step stays violated when it was put right afterwards. Where the observations
  let you tell an effect of the robot's own action from a change that came about otherwise, say which it was.
- `revision_request` says what of the model you would revise after this episode and why, with pointers to
  what in this episode shows it. `null` when there is nothing. Nothing is started by it.

What is returned is recorded as it is (each text is cut at {ACCOUNT_TEXT} characters) and is part of the public
record of the episode. It is an account: it changes nothing in the episode and no decision reads it. A
function that raises is recorded with what it raised.
"""


def pool_guide(bounds: Bounds) -> str:
    """The section of the guide on a pool of candidates (``pool``; framework 0.18.0).

    It is added, after the section on a shared package, to the guide of a
    session that is told of the interface. It says what the planner does
    with a skill that declares a pool and what the trace then holds; it names
    no thing of a scene, no value and no way to order candidates.
    """
    return f"""
## 13. A pool of candidates (optional)

A skill may add `"pool": true` to its entry of the declaration, beside `candidates`. Four things are then
different for that skill, and nothing is for any other skill:

1. **Its `candidates` function returns its whole pool.** The planner calls it with `limit` = {bounds.max_candidates} in every pass
   and makes the restriction of a pass itself: a first pass takes the first {bounds.initial_candidates} of the pool, the wider pass
   of section 5 takes all of it. The order of the list is the order you prefer, your best first. What a list
   holds beyond {bounds.max_candidates} candidates is dropped, in the order of the list. Within one search the function is still
   called once for the facts it read: the wider pass uses the list the first pass got.
2. **Under the ordering `neutral` the order of the list decides nothing.** The pool is the same; the planner
   sorts it by the keys of the candidates, which is an arbitrary fixed order, and a first pass takes the first
   {bounds.initial_candidates} of that order. So what decides which candidates are in the pool is in both orderings, and what decides their
   order is in the guided one alone. (A function without `pool` is asked for `limit` candidates and restricts
   itself: its order then decides which candidates a pass sees under both orderings.)
3. **A candidate may carry a cost of its own**: `"cost_steps": <number>` beside `roles`, `parameters` and
   `evidence`, the control steps this candidate is expected to take. It is used for this candidate in place of
   the skill's `cost_steps` (section 5: among the sequences within {bounds.tie_margin} of the best estimate the one with the
   lowest sum is taken). It is not part of what identifies a candidate. The neutral ordering uses no cost.
4. **What the function made and turned down can be recorded**: an entry of the list with `"rejected": "<why>"`
   beside its `roles` and `parameters` is written into the trace with its reason and is never considered. It
   does not count against the {bounds.max_candidates}.

The trace then holds, for every call of the function, under `generation` in the pass of the search that made
the call: what was asked, how many entries came back, the pool with the rank and the cost of each candidate,
what was rejected and why, how many candidates were cut beyond the bound, and how many solver and perception
calls the call made. Those calls count against the bounds of section 7 like every call made while searching.
Every candidate that is considered says its rank in the pool (`pool_rank`).

Conditions, effects, checks, the estimate of a sequence and the choice among complete sequences are as in
sections 4 to 6. A `required` condition on a hard basis still excludes a candidate of a pool, whatever its
rank, and a candidate of a pool is judged after it ran like any other.
"""


def motion_guide(bounds: Bounds, policy: SearchPolicy) -> str:
    """The section of the guide on validated motion (``validate``, ``plan_motion``; framework 0.19.0).

    It is added to the guide of a session of a round that runs under search
    policy 2 with a planner that checks collisions. It says what the planner
    of motions answers, what the search does with a skill that declares a
    validation and what the records then hold. It names no thing of a scene,
    no value of a model and no remedy.
    """
    if policy.version < 2:
        raise ValueError("the section on validated motion belongs to a round under search policy 2")
    return f"""
## 14. Validated motion (optional)

The episodes of this round are built with a planner of motions that checks collisions against what the cameras
show (`api.md`, `plan_motion` and `execute_trajectory`), and their search runs under search policy 2. Both are
the framework's. Whether and where a skill uses them is yours to decide; a skill that uses neither runs as
before.

### 14.1 In `execute`: asking for a checked path and sending it

`plan_motion(goal, carried=[...], absent=[...], hold_orientation=True)` answers with a `PlanResult`. Its
`diagnostics["motion"]["status"]` is `validated`, `refused` or `unknown`, and the three are different things:

- `validated`: a path was found against the scene of this moment; `trajectory` holds it and
  `execute_trajectory(trajectory)` sends it, one control step at a time, behind the same gate and under the same
  monitors as every motion. The path is the planner's, cut into steps the arm can follow (no joint is asked to
  turn more than 0.005 rad in a control step; the planner's own waypoints are further apart than the arm turns
  in a step): `waypoints` is the number of control steps it is sent in, `planned_waypoints` what the planner
  returned.
- `refused`: the planner answered that it has no path, with a `kind`. Nothing moved.
- `unknown`: there is no answer about the motion (no answer in time, the service, a request it could not take),
  with a `kind`. Nothing moved and nothing was found out: it is not a refusal, and the same request may be
  answered when it is asked again.

A plan that is not `ok` sent no control step. That is another thing than a motion that was sent and ended short
of where it was sent: the result of `execute_trajectory` and of every tool that moves says how many control
steps were sent (`steps_executed`) and why it ended (`error.code`), and the arm's state afterwards is read with
`get_robot_state`. A function that reads only where the hand is cannot tell the two apart.

A trajectory the planner issued is sent at most once. When a monitor cancels it, when it fails or when the
episode ends, what was left of it is discarded; a second call with it is refused and sends nothing. What
follows a cancellation is a decision of your code, made on a new observation: a new plan is asked from where
the arm is then.

A plan can be asked for a state that is not the present one: `start_joints` names the configuration it starts
from, `carried` what the hand will hold then (where it will be at that start), `absent` what the frame still
shows and will not be there. Such a plan says something about that state and cannot be sent from the present
one. Every request counts as a solver call: while observing, searching and validating against the
{bounds.max_solver_calls} solver calls of an episode (section 7), inside `execute` without a bound of its own.

`check_motion(path, carried=[...], absent=[...])` (framework 0.23.0) asks about a path you propose and searches
nothing: `path` is one target or a short list of targets (a `Pose` or joint positions), and the path goes from
where the arm is now through them in straight pieces in joint space. Every point the arm would be asked to be at
is checked, with what the hand carries, against the scene of this moment, against the arm itself and against its
joint limits; nothing moves. The answer has the same three words: `validated` (its `trajectory` is that path and
is sent with `execute_trajectory`, once), `refused` (a point is not free: the `kind`, and how far along the path
the first such point is) and `unknown` (no answer about the path). It is another request than a plan and is
answered on its own: what a plan was told says nothing about what a check will be told. `api.md` says what is
checked and what is not. It can be called wherever `plan_motion` can, and counts as a solver call.

### 14.2 Before `execute`: a skill's `validate`

A skill may add `"validate": "<name of a function>"` to its entry of the declaration, beside `candidates`. The
function is called as `validate(facts, binding)` and returns
`{{"status": ..., "evidence": "<text>", "motions": [...]}}`, where the status is `validated`, `refused` or
`unknown` and `motions` (optional) is a short list of plain mappings, one for each motion it asked for, kept in
the trace as it is.

Under search policy 2 the planner calls it for the first step of the sequence it chose, before `execute`, in a
phase in which no tool sends a control step (a tool that would is refused, as in `candidates`):

1. `validated`: the step is executed.
2. `refused`: the step is set aside and the choice is made again among the complete sequences of the same pass
   that start otherwise: the next complete sequence in the order of section 5, under either ordering. When none
   is left and the pass was the restricted one, the candidate lists are widened once (section 5; for a pool,
   section 13), whatever the estimates say, and the choice is made among what that pass completes.
3. `unknown`: the step is set aside for this search only. It is not a refusal: it is asked again at the next
   search, and when nothing else was validated the best of the steps whose validation was unknown is executed
   without one. A function that raises, or that returns no such status, counts as `unknown`.
4. When every complete sequence starts with a refused step, nothing is executed and the episode ends there, with
   your `conclude`.

What a validation said holds until a fact the function read changes or a step is executed: a refusal and a
validation are not asked again for the same step while the facts the function read through `facts` are what
they were, and after every executed step everything is validated again on the new observation. An episode has
at most {policy.max_validations} validations; a step that is chosen after that is executed without one and the trace says so.
Only the first step of a sequence is validated: a later step is validated when its turn comes, on what is
observed then. A skill without the entry is executed as before, and so is every skill under the first policy.

### 14.3 What the records hold

- The trace: every search has `validations`, one entry for each validation it asked for or used again (`skill`,
  `key`, `binding`, `status`, `evidence`, `motions`, the facts the function read, the solver and perception calls
  it made, `reused`), and its `why` says how many first steps were set aside. The counters at the end of an
  episode count validations, refusals, unknowns, the sequences taken after a validation set another aside, the
  widenings that followed one, and the steps executed without one.
- The record of an episode: every request to the checking planner is a row `motion_plan` (what was asked, the
  verdict and its kind, the waypoints it is sent in, the waypoints the planner returned and the digest of the
  path) and every trajectory that was sent a row
  `motion_execution` (the digest, whether the checking planner issued it, whether it was checked at all, the
  steps sent, the waypoints not sent, how it ended: completed, cancelled, failed, the end of the episode). A
  motion that was planned without a check (a straight line between two configurations) is told as such.
  `duration_s` of a row is how long the path lasts when it is sent (its control steps times the control period),
  not the time the planner took to answer.
- Every call of `check_motion` is a row `motion_check` (framework 0.23.0): the targets, the verdict and its kind,
  the control steps the path is sent in, and for a refused path the first point that is not free. A path it
  validated is sent like one the planner issued; its `motion_execution` row and the row of its action say
  `checked_by` `check_motion`, so that a path the planner chose and a path you proposed are told apart.
- Every joint path that is sent is followed by what the joints are measured to do (framework 0.34.0; the tools that
  send one say how in `api.md`). The row of an action then has `tracking` (`followed`, `stalled`, `budget`,
  `interrupted`, `episode_ended`: how the last path it sent ended) and `tracking_waited_steps`, and every path is a
  row `motion_tracking` (its points, the control steps sent, the steps the arm was waited for, the largest lag).
  `tracking` stands beside `checked_path` and is another thing: whether the arm was on the path, not whether the
  path was free.
- Every call of `check_release` is a row `release_check` (framework 0.35.0): what was asked, the verdict, and for a
  refusal its phase, its kind, the part and how near. The descent it issues is sent like a checked path (its rows
  say `checked_by` `check_release`); every call of `execute_release` is a row `release_execution`, and the row of
  its action has `checked_release`.
- Every action is a row `action_execution`, written when it ends: one for each call of a tool that sends control
  steps (`move_to_pose`, `move_to_joints`, `execute_trajectory`, the gripper tools, `go_home`, `step`), with the
  tool, the control steps sent while it was open (its own, those of whatever it called underneath, and the steps
  the arm was held for after a declaration made during it), how it ended (`completed`,
  `cancelled`, `episode_ended`, `failed`, `raised`), for a cancelled or ended action whether the tool had reached
  its own end (`action_completed`), and `checked_path`: true only when what was sent is a path the checking
  planner issued or validated for `check_motion`. A servo of the joints (`move_to_joints`), the gripper and a
  single step send control steps that are not checked against the scene and that no trajectory row names: their
  action rows say so.
- Every call of the planning service is a row `provider_call` of the provider `curobo`, with the time it took.

### 14.4 What a validation is not

It is a check against what the cameras show at that moment. A surface no camera sees is not in the scene and
nothing is checked there. A carried thing is as large and as placed as the call says; the check covers it with
at most 4 spheres, and it says nothing about how firmly the thing is held or about what happens to it on the way.
The planner plans for the arm as its model has it; whether the arm follows the path is seen when it is sent.
A validated step can still fail, and what it did is judged afterwards by its effects and checks like every step.
"""


def skill_guide(bounds: Bounds, *, account: bool = False) -> str:
    """How a skill model is written and run: the interface, what the planner does with each part, the bounds, an example.

    With ``account`` the guide ends with the section on the model's own
    account at the end of an episode (:func:`account_guide`); without it the
    guide is the one of the earlier rounds, to the letter.
    """
    example = json.dumps(example_model(), indent=1)
    quoted = lambda names: ", ".join(f"`{name}`" for name in names)  # noqa: E731
    return _skill_guide(bounds, example, quoted) + (account_guide() if account else "")


def _skill_guide(bounds: Bounds, example: str, quoted: Any) -> str:
    return f"""# How a skill model is written and how it runs (framework {FRAMEWORK_VERSION})

A skill model is two files: `program.py` (functions) and `{MODEL_FILE}` (the declaration that names them).
Nothing in the declaration is a comment: every part is read by the planner and changes what runs.

## 1. What runs in an episode

The planner is the only entry of the episode. It is generic code of the framework and knows nothing of the
task. It calls your functions:

1. `observe` returns the facts of the scene as your code can tell them from the public observations.
2. If your `goal` check holds on these facts, `finish` runs once (when you declare one) and the planner ends.
3. Otherwise it searches. From the observed facts it asks every skill for candidates (bindings of its roles
   and parameters), judges each candidate by the skill's conditions, applies the skill's predicted effects,
   and goes on from the predicted facts, up to {bounds.max_depth} skills deep. A sequence whose predicted facts
   satisfy `goal` is complete.
4. It chooses one complete sequence (section 5) and executes its first skill only.
5. It observes again, compares what the skill predicted with what is observed (section 6), and goes back to 2.

Every search starts from the newest observation, so a binding is never older than the last executed skill.

What follows from this:

- Which skills run, in which order and bound to what is decided at run time, from the declaration.
- A skill is put before another only when it predicts a fact that a condition of the later skill, or the goal,
  reads, and that condition comes out better for it. A skill without a declared effect prepares nothing.
- A skill is left out when the conditions of the others already hold on the observed facts: a sequence
  without it then has the same or a better estimate and costs fewer steps.

## 2. `program.py`

Functions and constants only. No tool may be called while the file is loaded: the call is refused and the
program fails. Each function is called by the planner in one of its phases:

| function | called as | phase | may call |
| --- | --- | --- | --- |
| `observe` | `observe(previous, focus)` | observe | every tool that sends no control step |
| `goal.check` | `check(facts)` | search | the same |
| a skill's `candidates` | `candidates(facts, limit, history)` | search | the same |
| a condition's `check` | `check(facts, binding)` | search | the same |
| an effect's `predict` | `predict(facts, binding)` | search | the same |
| a skill's `execute` | `execute(facts, binding)` | execute | every tool |
| `checks.completion`, `checks.deviation` | `f(before, after, binding)` | check | every tool that sends no control step |
| `finish` | `finish(facts)` | finish | every tool |

- The tools that send control steps are {quoted(MOTION_TOOLS)}. Outside `execute` and `finish` a call of one
  raises an exception: looking and planning do not move the robot. An observation that needs the arm to move
  is a skill.
- While observing, searching and checking, the calls of {quoted(SOLVER_TOOLS)} are counted and at most
  {bounds.max_solver_calls} are served in an episode; the calls of {quoted(PERCEPTION_TOOLS)} likewise, at most
  {bounds.max_perception_calls}. One call more raises an exception. Inside `execute` and `finish` they are not bounded.
- A function that raises does not end the episode. `observe`: no facts. `candidates`: none. A `check`: `unknown`.
  `predict`: nothing predicted. `execute`: the skill counts as failed. The trace says what was raised.
- Within one search a `candidates` function is called once for the facts it read; when another point of the
  search has the same values for them, its result is used again. Work that is the same for every candidate
  belongs in `candidates`.
- The names of the module live for the whole episode: a dictionary at the top level keeps what one function
  wants another to find (as your programs did).
- `facts` is not a dictionary. `facts.get(name)` returns the value of a fact, or `None` when it is not known
  (`facts.get(name, default)` returns the default then); `facts.known(name)`; `facts.source(name)` is
  `"observed"`, `"predicted"` or `None`; `facts.evidence(name)`; `facts.names()`. You cannot change it.

## 3. Facts

`observe(previous, focus)` returns a dictionary: the name of a fact to its value, or to
`{{"value": ..., "evidence": "..."}}`. A value is plain data: numbers, texts, `True`/`False`, lists and dictionaries
of these (convert a `Pose` or an array). A value of `None`, or leaving the name out, means **not known**. Do
not fill in a remembered number for what was not observed in this episode: say `None`.

`previous` holds the facts of the last observation and is read like `facts` in section 2 (`None` at the first
observation); a fact you carry over from it says so in its evidence. `focus` is `None`, or a list of fact names the planner asks you to look at again (section 5);
return all facts, as always.

A fact is **observed** (returned by `observe` in this episode) or **predicted** (returned by an effect during a
search). Predicted facts exist inside a search only and never become observed ones.

## 4. The declaration `{MODEL_FILE}`

```
{{
 "schema": 1,
 "task": "<the instruction, word for word>",
 "facts": {{"<name>": "<what it means, frame and unit, how it is observed>", ...}},
 "observe": "<function>",
 "goal": {{"check": "<function>", "meaning": "<from which facts the goal is judged>"}},
 "finish": "<function>" or null,
 "skills": [ <skill>, ... ]
}}
```

`goal.check(facts)` returns `{{"status": "holds" | "fails" | "unknown", "evidence": "..."}}`. It judges the goal
of the task as you can observe it; it does not change the task. During a search it is called on predicted
facts too. `finish(facts)` runs once when the goal holds on observed facts: use it for whatever has to
happen then, for instance sending control steps while your monitor looks (a monitor is called only while
control steps are sent).

A skill:

```
{{
 "name": "<lower_case>",
 "does": "<what it does>",
 "roles": {{"<role>": "<which observed thing can fill it>", ...}},
 "parameters": {{"<parameter>": "<what is chosen at run time, and from what>", ...}},
 "candidates": "<function>",
 "conditions": [ <condition>, ... ],
 "effects": [ <effect>, ... ],
 "execute": "<function>",
 "checks": {{"progress": [ <watch>, ... ], "completion": "<function>" or null, "deviation": "<function>" or null}},
 "cost_steps": <the control steps it usually takes>
}}
```

- **`candidates(facts, limit, history)`** returns a list of at most `limit` bindings, your best first:
  `{{"roles": {{...}}, "parameters": {{...}}, "evidence": "..."}}`, plain data. `roles` binds each role to an observed
  thing (its name among the facts, or its values); `parameters` are the numbers and choices the execution will
  use. A candidate is identified by its roles and parameters, numbers to four decimals. `history` lists the
  skills executed so far in this episode, in the order in which they ran, each as
  `{{"skill": "<name>", "key": "<the key of its candidate>", "binding": {{...}},
  "execution": "done" | "failed" | "cancelled", "reason": "<the monitor's reason of a cancel>" or null,
  "judgement": "as_predicted" | "unconfirmed" | "deviated" | "failed"}}`: how its execution ended and how it was
  judged (section 6). The `evidence` text an `execute` returned is in the trace and is not in `history`. Use
  `history` to offer something else after a failure. Return an empty list when the skill has nothing to act on.
- **A condition** is a claim about when the skill works:

  ```
  {{"name": "...", "claim": "<what is claimed>", "kind": "required" | "advisory",
   "basis": {" | ".join(f'"{basis}"' for basis in HARD_BASES + SOFT_BASES)},
   "check": "<function>", "observe": ["<fact>", ...],
   "support": ["<record>", ...], "counterexamples": ["<record>", ...], "scope": "<where it was seen to hold, where it was never tried>"}}
  ```

  `check(facts, binding)` returns `{{"status": "holds" | "fails" | "unknown", "evidence": "..."}}`. Return `unknown`
  whenever the facts do not let you tell. Only a `required` condition whose basis is {quoted(HARD_BASES)}
  excludes a candidate, and only when it `fails` (not when it is `unknown`): use it for what cannot be
  otherwise, such as a pose the solver finds no joints for. A condition whose basis is {quoted(SOFT_BASES)}
  never excludes, whatever its `kind`: it lowers the estimate of the candidate (section 5). `support` and
  `counterexamples` list records ("0007 step 1340: ..."), one entry per record; their numbers set how much the
  condition weighs. `observe` (optional) names facts to look at again when the condition is `unknown`.
- **An effect** is a prediction of what is true after the skill:

  ```
  {{"name": "...", "claim": "...", "predict": "<function>", "tolerance": <number> or {{"<fact>": <number>}},
   "needed_by": ["goal", "<skill>.<condition>", ...],
   "support": [...], "counterexamples": [...], "scope": "..."}}
  ```

  `predict(facts, binding)` returns a dictionary of the facts it predicts with their values (`None`: the fact
  will not be known afterwards). Predict what the conditions of other skills and the goal read. After the
  skill ran, each predicted fact is compared with the observed one: numbers (also inside lists and
  dictionaries) agree within `tolerance`, everything else when equal. `needed_by` says which condition of
  which skill, or the goal, rests on the effect.
- **`execute(facts, binding)`** does the skill with the tools and returns
  `{{"status": "done" | "failed" | "cancelled", "evidence": "...", "reason": "<the monitor's reason when cancelled>"}}`.
  It deals with the results of its actions as a program does (`api.md`): an action the monitor cancelled, an
  episode that ended. When the episode has ended it returns; the planner then stops.
- **`checks`**. `progress` lists what is watched while the skill runs: `{{"watch": "<what, and what it shows>",
  "by": "monitor" | "program", "on_cancel": {{"reason": "<reason>", "then": {" | ".join(f'"{then}"' for then in AFTER_CANCEL)}}}}}`. When `execute`
  returns `cancelled` with a `reason`, the planner looks the reason up here: `check` means the skill is judged
  by its effects and checks like one that returned `done` (a cancel that is the normal end of the skill);
  `failed`, or a reason that is not listed, means it failed. `completion(before, after, binding)` returns a
  status like a condition, from the facts before and after the skill. `deviation(before, after, binding)`
  returns a list of `{{"what": "...", "evidence": "..."}}` for everything that changed and should not have (an
  empty list when nothing did); this is where a check for an unwanted effect on something else belongs.

## 5. How a sequence is chosen

Every claim has a reliability from its records: `(support + 1) / (support + counterexamples + 2)`. No record:
0.5. Two for and none against: 0.75. Eight for and one against: 0.82.

The estimate of a sequence is the product of one factor per condition of its steps, times one for the goal:

| the condition | factor |
| --- | --- |
| holds, judged on observed facts only | 1 |
| holds, and read a predicted fact | the reliability of the effect that predicted it |
| fails (and does not exclude) | 1 - its reliability |
| unknown | 1 - its reliability / 2 |
| the goal, reached through predicted facts | the reliability of the effects it read |

A step of this episode that did what it predicted counts as one more record for the effects of its skill; one
that failed or deviated counts as one more against them.

The complete sequence with the best estimate is chosen. Among sequences within {bounds.tie_margin} of the best, the
one with the lowest sum of `cost_steps` is taken, then the shorter one, then your order of candidates. A sequence
that failed in this episode with the same bindings is not chosen again while another is complete.

Unknown conditions do two things besides lowering an estimate. Before anything is executed, the facts that
unknown conditions of a first step name under `observe` are asked for (`observe(previous, focus)`), at most
{bounds.max_focus_observations} times in an episode, and the search is repeated. And when the best estimate stays below
{bounds.widen_below}, the search is repeated once with `limit` = {bounds.max_candidates} in place of {bounds.initial_candidates}.

**The same hand-over is also run with the ordering `neutral`**, as a comparison: the estimates and your order
of candidates are then not used; the shortest complete sequence is taken, candidates in an arbitrary fixed
order. Everything else is the same. `required` conditions and the checks after a skill are therefore all
that protects such a run.

## 6. After a skill ran

The planner observes and writes down, for the step:

- how `execute` ended;
- each predicted fact beside the observed one: `confirmed`, `contradicted`, or `not_observed`;
- the `completion` status and the list of `deviation`s;
- the judgement: `failed` (execution failed or was cancelled for a reason that means failure, a prediction
  was contradicted, or `completion` fails), `deviated` (a deviation), `unconfirmed` (a predicted fact was not
  observed, or `completion` is unknown), else `as_predicted`.

Then it searches again from the observed facts. When the new sequence is not the rest of the last one, or the
step failed or deviated, that is a revision.

## 7. Bounds of an episode

| | |
| --- | --- |
| skills in one sequence | {bounds.max_depth} |
| candidates asked of a generator | {bounds.initial_candidates}, then {bounds.max_candidates} |
| generator calls in one pass of a search | {bounds.max_expansions} |
| solver calls while observing, searching and checking | {bounds.max_solver_calls} |
| perception calls while observing, searching and checking | {bounds.max_perception_calls} |
| skills executed | {bounds.max_execution_attempts} |
| revisions | {bounds.max_revisions} |
| observations for unknown conditions | {bounds.max_focus_observations} |

When a bound on executed skills or revisions is reached the planner ends, whatever is observed. The step budget
and the wall clock of the episode are as before. `observe` runs once at the start and once after every executed
skill, so its perception calls add up: {bounds.max_perception_calls} in all.

## 8. What the record of an episode will show

`trace/search.jsonl` holds the planner's trace: the observations, every candidate that was considered with the
status and the evidence of each condition and the facts each check read, the predicted facts, the estimates,
the sequence that was chosen and why, each executed step with its predictions beside the observations, the
revisions and the counts. `digest.md` gives it in a few lines. You will be handed these records.

## 9. Before an episode

The hand-over is checked without running it: the declaration against this guide, every function it names
against `program.py` (defined at the top level, with the arguments it is called with), the source against the
Python a program may use (`api.md`), and that no tool is called at the top level. A hand-over that is refused
does not run.

## 10. An example

It is about three joints of an arm and nothing else: "pressing" (turning a joint) counts only while the arm
is "raised" (the first joint turned). From a start where the arm is down the planner chooses `raise_arm`, then
`press` with the joint the records speak for; from a start where it is already raised, `press` alone.

`{MODEL_FILE}`:

```json
{example}
```

`program.py`:

```python
{EXAMPLE_PROGRAM}```
"""


# --------------------------------------------------------------------------------- cases
def cases_path(host_only: Path, label: str) -> Path:
    if not isinstance(label, str) or not label or not all(part.isalnum() for part in label.split("-")):
        raise ValueError("the cases of a round are labelled by letters, digits and '-'")
    return Path(host_only) / "dev" / f"cases-{label}.json"


def register_cases(
    host_only: Path,
    label: str,
    *,
    situations: Mapping[str, Mapping[str, Any]],
    cases: Mapping[str, Mapping[str, Any]],
    by: str,
    note: str,
    clock: Any = time.time,
) -> dict[str, Any]:
    """Register the cases of a round, once, before any episode of it: the situations and the starts.

    ``situations`` maps a label to what the scene is (``variation``: a text),
    what it is meant to test (``intent``: a text) and the registered task
    definition it is built from (``scene``: a file of the host, or ``None``
    for the suite's own). A situation may also name a ``perturbation``: a file
    of the host that describes one thing the host does to the scene while the
    program runs (:mod:`friday_agent.perturbation`), and an ``interface_fault``
    (framework 0.20.0): a file of the host that describes one thing the host
    does to the answers of the planner that checks collisions
    (:mod:`friday_agent.interface_fault`). ``cases`` maps the name of a case to its
    ``situation``, its ``seed`` and its ``group``: ``development``,
    ``validation`` or ``spare``. A start (situation and seed) is in one group
    only: a start that is kept for validation cannot be developed on.
    """
    for name, value in (("by", by), ("note", note)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"the registration of cases needs {name}")
    told_situations: dict[str, Any] = {}
    for name, situation in situations.items():
        if not all(isinstance(situation.get(key), str) and situation[key].strip() for key in ("variation", "intent")):
            raise ValueError(f"situation {name}: a variation of the scene and an intent, each a text")
        scene = situation.get("scene")
        entry: dict[str, Any] = {"variation": situation["variation"], "intent": situation["intent"], "scene": None, "scene_sha256": None}
        if scene is not None:
            path = Path(scene)
            entry.update(scene=str(path), scene_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        if situation.get("perturbation") is not None:
            path = Path(situation["perturbation"])
            load_spec(path)  # ValueError: a file that is not a perturbation is not registered
            entry.update(perturbation=str(path), perturbation_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        if situation.get("interface_fault") is not None:
            path = Path(situation["interface_fault"])
            load_fault(path)  # ValueError: a file that is not a fault of an interface is not registered
            entry.update(interface_fault=str(path), interface_fault_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        told_situations[name] = entry
    starts: dict[tuple[str, int], str] = {}
    told_cases: dict[str, Any] = {}
    for name, case in cases.items():
        situation, seed, group = case.get("situation"), case.get("seed"), case.get("group")
        if situation not in told_situations or type(seed) is not int or seed < 0 or group not in GROUPS:
            raise ValueError(f"case {name}: a registered situation, a seed and a group ({', '.join(GROUPS)})")
        if (situation, seed) in starts:
            raise ValueError(f"case {name}: the start is already registered as {starts[(situation, seed)]}")
        starts[(situation, seed)] = name
        told_cases[name] = {"situation": situation, "seed": seed, "group": group}
    told = {
        "entry": "cases_registered",
        "label": label,
        "situations": told_situations,
        "cases": told_cases,
        "by": by,
        "note": note,
        "time": clock(),
        "framework_version": FRAMEWORK_VERSION,
    }
    path = cases_path(host_only, label)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # FileExistsError: registered once
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(told, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return told


def case_start(host_only: Path, label: str, name: str, *, groups: Sequence[str]) -> dict[str, Any]:
    """The start of a registered case as fields of an episode plan; ``ValueError`` when it is not one of ``groups``."""
    path = cases_path(host_only, label)
    if not path.is_file():
        raise ValueError(f"no cases are registered under {label}")
    registered = json.loads(path.read_text(encoding="utf-8"))
    case = registered["cases"].get(name)
    if case is None:
        raise ValueError(f"{name} is not a registered case of {label}")
    if case["group"] not in groups:
        raise ValueError(f"{name} is a {case['group']} case of {label}: it is not run as {' or '.join(groups)}")
    situation = registered["situations"][case["situation"]]
    start: dict[str, Any] = {"seed": case["seed"]}
    if situation["scene"] is not None:
        start.update(
            scene_variant=Path(situation["scene"]), scene_variant_sha256=situation["scene_sha256"], scene_variant_label=case["situation"]
        )
        if Path(situation["scene"]).suffix == ".npy":
            # Framework 0.41.0: a file of saved starts is restored by a plan that restores saved states, whatever the mode of the
            # plan the case is run under. A task whose native starts are placed for a seed (``init_mode`` ``seeded``) can so be
            # run from a start the host set up: the simulator is seeded with the case's seed and reset as for the native start,
            # and the row of the file is restored after it. For a plan that restores saved states this changes nothing.
            start["init_mode"] = "saved"
    if situation.get("perturbation") is not None:
        start.update(
            perturbation=Path(situation["perturbation"]),
            perturbation_sha256=situation["perturbation_sha256"],
            perturbation_label=case["situation"],
        )
    if situation.get("interface_fault") is not None:
        start.update(
            interface_fault=Path(situation["interface_fault"]),
            interface_fault_sha256=situation["interface_fault_sha256"],
            interface_fault_label=case["situation"],
        )
    return {"start": start, "situation": case["situation"], "group": case["group"]}
