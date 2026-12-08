"""A skill package shared by two tasks and revised by an actor: what a session is handed and what is made of its hand-over (framework 0.14.0).

The user's instruction of 2026-11-16, about 11:52 CST (PROJECT.md D55; in
full in docs/agents/agent-b.md, B-0088), items 2 to 8. Round 8 gave a fresh
actor a package selected from another task; it completed the new task and
did not use the skill of the package. This round lets the agent find out
why and change it: "Ask it to identify assumptions that limit applicability,
explain their consequences, and propose revisions with predicted outcomes.
Do not supply our diagnosis, a prescribed abstraction, replacement formulas,
thresholds, or a repair sequence." Then: "The agent may revise parameters,
candidate generation, conditions, predicted effects, execution logic, and
checks where evidence supports doing so. It should determine what can be
shared and what genuinely belongs to an individual task. ... After revision,
freeze the shared implementation for validation across tasks. Task goals
and parameter bindings may differ."

What is generic here, and the host's:

- A session of this scope works on several tasks at once. Its workspace
  holds, for each task, the records of that task and the last hand-over for
  it, and ``out`` starts with one package (``out/package``) and one part
  for each task (``out/tasks/<task>``): :func:`prepare_shared_workspace`.
- What it hands over is split by the host (:func:`split_hand_over`): the
  package is checked and registered once, under a label, and each task's
  part becomes a session directory of its own that names that package. From
  there every episode, freezing and check is the machinery of the earlier
  rounds, one task at a time, and both tasks run the one registered
  package: its sources by the digest of its manifest, its entries of the
  declaration by the digest of their file.
- A task cannot replace a function of a shared package or bind one of its
  constants again, and takes a shared skill by its name
  (:func:`friday_agent.skill_package.expand_declaration`): what is shared
  is the same for both tasks by construction.
  :func:`friday_agent.development.shared_refusals` refuses a hand-over that
  is otherwise.

The texts (:func:`shared_text`, :func:`shared_guide`) say what a session is
given, how a shared package runs with the parts of the tasks, what the
framework changed since the actor's last session, and what is handed over.
They name no thing of a scene, no assumption of the package, no cause of
anything in a record and no way to revise anything. That two tasks are to
share a skill, and that the same skill has to do in both what they have in
common, is the user's requirement of the round and is stated as such.
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
import os
import re
import shutil
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION, development, skill_package, skill_round
from friday_agent import evidence as evidence_digests
from friday_agent.features import FeatureLimits
from friday_agent.isolation.planner import Bounds
from friday_agent.rehearsal import Places
from friday_agent.skill_model import MODEL_FILE
from friday_agent.trajectory import export_trajectory

TASKS_DIR = "tasks"
PACKAGE_DIR = "package"
REFERENCE_DIR = "reference"  # material from outside the project that the user allows as a reference (0.18.0)
_REFERENCE_FILE = re.compile(r"reference/[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
# Further evidence the operator made from public records with the public tools (0.18.0): files below `evidence/`.
_EVIDENCE_FILE = re.compile(r"evidence/(?:[A-Za-z0-9][A-Za-z0-9_-]{0,39}/){0,2}[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
# What a session of this scope hands over with its code: the assumptions first, then what became of the package,
# what it expects and what it would use again.
SHARED_RECORDS = ("assumptions.md", "revision.md", "expected_outcomes.md", "lessons.md")
REVISION_HEADINGS = ("Retained", "Generalized", "Replaced", "Added")
ASSUMPTION_FIELDS = ("What is assumed", "Where", "What follows", "Revision", "Prediction")
_TASK = re.compile(r"[a-z][a-z0-9_]{0,23}")


@dataclasses.dataclass(frozen=True)
class SharedTask:
    """One of the tasks a shared package is revised for, as a session is handed it.

    ``name`` is the short name the task has in the workspace; ``language`` its
    instruction, word for word; ``plan`` the plan its episodes are of.
    ``episodes`` maps the name an episode has for the actor to its public
    record and the program that ran. ``previous_out`` is the last hand-over
    for this task (shown under ``tasks/<name>/previous``); ``own`` says
    whether the actor of this session wrote it. ``seed`` are the files the
    task's part of ``out`` starts with, by their names there. ``same_start``
    names groups of episodes that started from one start; ``digest_only``
    are further episodes that are handed as compact evidence alone.
    """

    name: str
    language: str
    plan: str
    episodes: Mapping[str, tuple[Path, str | None]]
    previous_out: Path | None = None
    own: bool = False
    seed: Mapping[str, Path] = dataclasses.field(default_factory=dict)
    same_start: Sequence[Sequence[str]] = ()
    digest_only: Mapping[str, Path] = dataclasses.field(default_factory=dict)


def _named(task: str, names: Sequence[str]) -> str:
    quoted = [f"`{TASKS_DIR}/{task}/episodes/{name}/`" for name in names]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1]


def derived_session(session: str, task: str, taken: Sequence[str] = ()) -> str:
    """The name of the session directory that holds one task's part of what ``session`` handed over."""
    name = f"{session}{task[0]}"
    if name in taken:
        name = f"{session}{task[:2]}"
    return name


# ----------------------------------------------------------------------------------- texts
def shared_guide(package_files: Sequence[str]) -> str:
    """The section of the guide on a shared skill package: how it runs with the part of a task, and what is checked.

    Added to the guide of a session of this scope after the sections of
    :func:`friday_agent.skill_round.skill_guide`. It is about the interface
    only.
    """
    listed = ", ".join(f"`{name}`" for name in package_files)
    return f"""
## 12. A skill package shared by several tasks (framework {FRAMEWORK_VERSION})

A shared package is a directory: its sources ({listed} now; `package.json` lists them in the order in which
they are loaded), `README.md`, and `{MODEL_FILE}` with the entries of the declaration for the skills it shares:

```
{{"schema": 1, "skills": [ <skill>, ... ]}}
```

Each `<skill>` is a skill as in section 4, complete: its roles, parameters, `candidates`, conditions, effects,
`execute`, checks and `cost_steps`. Every function such an entry names has to be a function of the package.

How it runs with the part of a task:

- For an episode of a task, the sources of the package are loaded first, in the order of `package.json`, and
  the `program.py` of that task after them, as one source. Every function and constant of the package is then
  there under its name: the task's code calls it, and it is not copied.
- The declaration of a task takes a shared skill by its name. In the place of a skill it writes

  ```
  {{"shared": "<name>"}}
  ```

  and the entry of the package is used there as it is. The one thing a task may add is `"needed_by"`: a mapping
  from an effect of the shared skill to the conditions of this task's skills, or `"goal"`, that rest on it, for
  instance `{{"shared": "<name>", "needed_by": {{"<effect>": ["goal"]}}}}`. Nothing else of a shared skill can be set
  from a task: what a task needs to be different is a role or a parameter of the binding, a fact the task's
  `observe` returns, or a function the task defines under a name of its own that the shared code calls.
- A task's `program.py` may not define a function under the name of a function of the package, and may not
  assign, at its top level, a name the package assigns at its top level (a constant, a table, the state its
  functions keep); a task's declaration may not define a skill under the name of a shared skill. What is
  shared is the same in every task that uses it. A function the package calls and does not define has to be
  defined by every task.
- The facts a shared skill reads are facts of the task that takes it: each task's `facts` and `observe` have to
  provide them under the names the shared code uses.

Before an episode the package is checked by itself (it parses, nothing is defined twice, no tool is called while
it is loaded, every function its entries name is there) and each task's part is checked with it as in section 9.
A hand-over that is refused does not run.

The record of an episode names, for every tool call, the functions of the source that were on the call stack
when it was made (`trace/other-events.jsonl`, rows `call_origin`: `by` lists them, the outermost first, each
with its line in `source/program.py`, which is the package followed by the task's `program.py`). Which function
sent the control steps of a skill is read from these rows.
"""


def _limits_lines(limits: Mapping[str, Any], feature_limits: FeatureLimits | None, limit_changes: Sequence[Sequence[Any]]) -> list[str]:
    lines = [
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run."
        + ("" if feature_limits is None else f" The monitors of an episode may make {feature_limits.perception_requests_per_episode} perception requests in all.")
        + " The bounds of the planner are in `skill_guide.md`.",
    ]
    if limit_changes:
        lines += ["", "Since the hand-overs you are given were written, these limits were raised:", ""]
        lines += [f"- {what}: {now} (it was {before})." for what, before, now in limit_changes]
        lines += [
            "",
            "The limits are fixed for an episode: nothing extends them while it runs. What a monitor declares of its own",
            "requests (`max_requests` of a feature) and its schedule are parts of its declaration, and the host does not",
            "change them when a limit changes: bring them in line with the limits as they are now, the check that",
            "confirms a declaration included (`monitor_guide.md` says when a request is made and what follows from a",
            "request beyond a limit).",
        ]
    return lines


def shared_text(
    *,
    tasks: Sequence[Mapping[str, Any]],
    limits: Mapping[str, Any],
    package_files: Sequence[str],
    package_origin: str,
    feature_limits: FeatureLimits | None = None,
    limit_changes: Sequence[Sequence[Any]] = (),
    requirements: Sequence[str] = (),
    feedback: Sequence[str] = (),
    earlier_episodes: Sequence[str] = (),
    revision: bool = False,
    framework_changes: Sequence[str] = (),
    refused: bool = False,
    round_focus: Sequence[str] = (),
    read_against_requirements: bool = False,
    limit_notes: Sequence[str] = (),
    interface_gaps: bool = False,
    interface_notes: Sequence[str] = (),
    references: Sequence[Mapping[str, Any]] = (),
    executed: Sequence[str] = (),
    extra_evidence: Sequence[Mapping[str, Any]] = (),
    focus_names_things: bool = False,
) -> str:
    """The task of a session that revises a skill package shared by several tasks.

    ``tasks`` describes each task as the session is handed it: ``name``,
    ``language``, ``episodes`` (the names of its exported episodes),
    ``digest_only`` (names handed as compact evidence alone), ``own``
    (whether the last hand-over for it is this actor's), ``previous``
    (whether one is shown), ``seeded`` (the files its part of ``out`` starts
    with), ``seed_note`` (how the host made that part when it is not a
    hand-over as it was) and ``same_start``. ``package_origin`` says, as a
    fact, where the registered package comes from. ``revision`` is a later
    session of this scope: the session is handed the runs of what it handed
    over and revises it. ``framework_changes`` are the changes of the
    interfaces since the actor's last session, each one sentence of the
    operator about the framework and nothing else. ``refused`` is a later
    session whose last hand-over did not pass the check before an episode:
    nothing of it ran, and ``refusals.md`` holds the texts of that check.
    ``round_focus`` are the user's own sentences on what the round is for;
    they are quoted, with one line that says what "harness" and "agent" are
    here. ``read_against_requirements`` asks a later session whose hand-over
    ran to read every run against what the user requires as well as against
    its own predictions, and to name the observations that justify each
    change (framework 0.15.0; the user's instruction of 2026-11-16, about
    19:25 CST, item 3). ``limit_notes`` are sentences of the operator about
    the limits as they are and nothing else: what a limit counts and what it
    does not, each one line under the limits. ``interface_gaps`` asks the
    session to work with the interfaces as the guides describe them and,
    where something it has reason to want cannot be done with them, to say
    exactly what is missing and the smallest general extension that would
    provide it, instead of working around it (framework 0.16.0; the user's
    instruction of 2026-11-17, 01:28 CST, item 6). ``interface_notes`` are
    sentences of the operator about the interfaces as they are and nothing
    else: what a call takes and what it reads, each one line after the
    limits (framework 0.17.0; the user's instruction of 2026-11-18, 00:16
    CST, item 3: "accurate interface documentation"). ``references`` is
    material from outside this project that the user allows a session as a
    reference: each with the ``file`` it is handed as (under
    ``reference/``), ``what`` it is and its ``source``. The text names them
    under a heading of their own, says that they are no requirement and that
    whether and how anything of them is adapted is the session's, and asks
    for what was adapted to be told with its source (framework 0.18.0; the
    user's instruction of 2026-11-19, item 2: "Give the actor the relevant
    excerpts as reference material and record this external assistance").
    ``executed`` names skills whose executions the compact evidence lists in
    a table of their own (:func:`friday_agent.evidence.executed_rows`).
    ``extra_evidence`` are files the operator made from the public records
    with the public tools, each with the ``file`` it is handed as (below
    ``evidence/``) and ``what`` it is; they restate public observations
    (the user's instruction of 2026-11-19, item 3: "Audit the public inputs
    first"). ``focus_names_things`` says that a sentence of ``round_focus``
    names a thing of the tasks; the line under the quoted sentences then
    says that, in place of saying that no thing is named.

    The text gives no assumption, no cause, no abstraction, no value and no
    order of repairs. It states the user's requirement of the round: one
    shared skill does in both tasks what they have in common.
    """
    if read_against_requirements and (not revision or refused):
        raise ValueError("a session reads the runs of its own hand-over against what the user requires: a later session whose hand-over ran")
    if any(type(text) is not str or not text.strip() for text in limit_notes):
        raise ValueError("a note on the limits is a sentence of the operator about the limits as they are")
    if any(type(text) is not str or not text.strip() for text in interface_notes):
        raise ValueError("a note on the interfaces is a sentence of the operator about the interfaces as they are")
    for reference in references:
        if (
            not isinstance(reference, Mapping)
            or _REFERENCE_FILE.fullmatch(str(reference.get("file"))) is None
            or any(type(reference.get(part)) is not str or not reference[part].strip() for part in ("what", "source"))
        ):
            raise ValueError(f"a reference is a file under `{REFERENCE_DIR}/`, with what it is and its source, each a text")
    for extra in extra_evidence:
        if not isinstance(extra, Mapping) or _EVIDENCE_FILE.fullmatch(str(extra.get("file"))) is None or type(extra.get("what")) is not str or not extra["what"].strip():
            raise ValueError("further evidence is a file below `evidence/`, with what it is, a text")
    if focus_names_things and not round_focus:
        raise ValueError("what is said of the user's sentences on a round needs those sentences")
    listed = ", ".join(f"`{PACKAGE_DIR}/{name}`" for name in package_files)
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f"its hand (`robot0_eye_in_hand`). This session is about {len(tasks)} tasks of this robot in one family of scenes, and",
        "about the skill package they share:",
        "",
        *(f'- task `{task["name"]}`: the robot is told "{task["language"]}";' for task in tasks),
        "",
        f"`{PACKAGE_DIR}/` is the shared skill package as it is registered now. {package_origin}",
        "",
        "What you hand over now is **one shared package** and, **for each task, what belongs to that task alone**. The",
        "package is frozen as you hand it over, and every task runs with it, unchanged, from several starts of that",
        "task, among them starts that are in none of the records you are given. Where things stand in a scene differs",
        "from start to start, and by more than in the records: a thing can stand at a place where no record shows it.",
        "The number of things in a scene and how they are arranged can differ from start to start as well. A start can",
        "therefore call for another sequence of actions than any record shows. During an episode nothing calls you or",
        "any other model.",
        "",
        "A scene can also change while the robot works: a thing can come to stand somewhere else during an episode",
        "without the robot having moved it. It can happen at any time, also while an action of the robot is under way.",
        "This is so in some of the records you are given, and it will be so in some of the runs of what you hand over.",
        "Nothing tells a program when it happens: it shows only in what the cameras and the gripper show.",
        "",
        "## What this session is for",
        "",
    ]
    if revision and refused:
        lines += [
            "What you handed over in your last session, the shared package and the part of each task, was refused by the",
            "check that is made before an episode, and none of it has run. `refusals.md` says why, in texts about the",
            "hand-over only. The records you are given are those you were given before. In this session you put right",
            "what was refused; everything else of your last hand-over is still a hypothesis that no run has tested.",
            "",
            "1. **Read `refusals.md` against what you handed over** (`previous/`), and find for each text the file and the",
            "   place it speaks of. A text names what the check found; it does not say what you meant to write.",
            "2. **Revise the shared package and the parts of the tasks** so that the check passes, and bring",
            "   `assumptions.md` up to date where putting a refusal right changes what you assume or predict.",
        ]
    elif revision:
        lines += [
            "What you handed over in your last session, the shared package and the part of each task, has since been run,",
            "unchanged. The records you are given now are those runs. In this session you diagnose that evidence and",
            "revise what you handed over.",
            "",
            "1. **Read the runs against what you predicted.** `previous/assumptions.md` and `previous/expected_outcomes.md`",
            "   say what you assumed and what you expected. For each prediction: what the record shows, and whether it",
            "   speaks for the assumption, against it, or leaves it open. For everything that went otherwise than you said,",
            "   find out what it concerns: what was perceived, which thing a role was bound to, a condition, a predicted",
            "   effect, how skills were composed, how a skill was executed, what the monitor judged, or an assumption of",
            "   the shared package you had not named. Nothing here says which. Where the records do not decide, say so.",
        ]
        if read_against_requirements:
            lines += [
                "   **Read every run against what the user requires as well**, whether or not it ended as you predicted: the",
                "   sections below on what this round is for and on the requirements. Where a run does not meet what is",
                "   required, say what its record shows: what was observed, by what and at which control step; what the skill",
                "   model, the program and the monitor each did with it, and when; and which assumption of what you handed",
                "   over it rests on, whether you had named it or not. Nothing here says which runs these are, what is not",
                "   met in them, or how it is to be put right.",
                "2. **Revise the shared package and the parts of the tasks** where the evidence supports it: the skill model,",
                "   the code that executes a skill and the monitors are all yours to change. Bring `assumptions.md` up to",
                "   date: an assumption a run confirmed, one a run contradicted, one you add. For every revision say which",
                "   observations justify it and what you predict it changes in a run.",
            ]
        else:
            lines += [
                "2. **Revise the shared package and the parts of the tasks** where the evidence supports it, and bring",
                "   `assumptions.md` up to date: an assumption a run confirmed, one a run contradicted, one you add.",
            ]
    else:
        lines += [
            "1. **Say which assumptions limit where the shared package applies.** The package was written for one task and",
            "   has since met a second. Read its code and its README against the records of the tasks and against what was",
            "   handed over for each. For every assumption you find that limits where a skill or a helper of the package",
            "   can be used, say: what is assumed; where (the function, the constant, the entry, or the sentence of the",
            "   README); what follows from it (what cannot be done, or goes wrong, in which task and in which situation,",
            "   with the record that shows it, or that no record shows it yet); what you would revise; and what you",
            "   predict the next runs will show if the revision is right, and what they would show if it is not. Nothing",
            "   here says which assumptions these are, how many there are, or how any of them is to be revised.",
            "2. **Revise the shared package** where the evidence supports it. It is yours to change now: its parameters,",
            "   how candidates are generated, its conditions, its predicted effects, how a skill is executed, its checks,",
            "   its README. A change that rests on no record says so and is a hypothesis.",
        ]
    lines += [
        "3. **Decide what is shared and what belongs to one task.** What the tasks have in common has to be done, in",
        "   every task, by the same skill of the shared package: the same entry of the declaration and the same code.",
        "   A skill of one task that calls helpers of the package is a skill of that task: it shares helpers, not the",
        "   skill. Nothing asks you to use a function that does not fit a task: change the function, or say why a",
        "   thing belongs to one task. The goal of a task, and what a role or a parameter is bound to, may differ",
        "   from task to task.",
        "4. **Keep what worked.** From a start like those of the records each task should come to do what it did",
        "   there, unless the records give a reason to do otherwise: the completion of the task, what the monitor",
        "   declares, and what is required about the other things of the scene.",
        "",
        "Everything runs as code on the public observations, the public tools and the fixed perception modules.",
        "",
        "## What you are given",
        "",
        "- `api.md`: the Python a program may use and its public tools, with their signatures and descriptions.",
        "- `skill_guide.md`: how a skill model is written, checked and run, with the bounds of the planner as they are",
        "  now. Its section 12 says how a shared package runs with the part of a task.",
        "- `monitor_guide.md`: how a monitor is written and declared, with the limits as they are now. Every task has",
        "  a monitor of its own; a monitor is required.",
        f"- `{PACKAGE_DIR}/`: the registered package: `README.md` and the code in {listed}. It is for reading; what you",
        f"  change is `out/{PACKAGE_DIR}/`.",
    ]
    if revision:
        lines.append("- `previous/`: everything you handed over in your last session: the package, the part of each task, your documents.")
    if refused:
        lines.append("- `refusals.md`: what the check before an episode said of your last hand-over.")
    for task in tasks:
        name = task["name"]
        lines.append(f"- Task `{name}`:")
        if task.get("previous"):
            whose = "what you handed over for this task before this scope" if task.get("own") else "what another actor handed over for this task"
            lines.append(f"  - `{TASKS_DIR}/{name}/previous/`: {whose}: its skill model, its monitor and its documents.")
        if task.get("episodes"):
            lines.append(
                f"  - {_named(name, task['episodes'])}: finished episode{'s' if len(task['episodes']) != 1 else ''} of this task, each exported "
                "from its public record. Read `README.md` there first. `digest.md` gives the planner's trace and what the monitor judged in a "
                "few lines; `trace/search.jsonl` is the planner's trace in full; `source/program.py` is the program that ran."
            )
        for group in task.get("same_start") or ():
            # By their names alone: an episode of a group can be one that is handed as compact evidence only.
            lines.append(f"  - Episodes {', '.join(group[:-1])} and {group[-1]} started from the same start.")
        if task.get("digest_only"):
            lines.append(
                f"  - {', '.join(task['digest_only'])}: further episodes of this task, handed as compact evidence alone (`evidence/digest/`)."
            )
        if task.get("notes"):
            lines += [f"  - {note}" for note in task["notes"]]
    lines += [
        "- `evidence/digest/index.md`: every episode at a glance, one line each, and `evidence/digest/<episode>.json` the",
        "  same episode step by step, each entry with its control step. They are made from the public records and",
        "  restate them. Start there. The images of an exported episode are PNG files: your Read tool shows them to you.",
    ]
    for skill in executed:
        lines += [
            f"- `evidence/digest/{evidence_digests.EXECUTED_PREFIX}{skill}.csv`: every execution of the skill `{skill}` in these episodes, one line each:",
            "  the parameters of the binding that was executed, the control steps at which it started and ended, how its",
            "  execution ended, how the planner judged it, and each predicted fact with its verdict and, for numbers, the",
            "  largest difference between what was predicted and what was observed. It restates rows of the planner's traces.",
        ]
    for extra in extra_evidence:
        lines.append(f"- `{extra['file']}`: {extra['what']}.")
    if extra_evidence:
        lines.append("  These files were made by the operator from the public records with the public tools; they restate public observations and add nothing to them.")
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
        if earlier_episodes:
            lines.append(f"  It speaks of {', '.join(earlier_episodes)}: episodes you were given under these names.")
    lines += ["", *_limits_lines(limits, feature_limits, limit_changes), ""]
    if limit_notes:
        lines += ["About these limits:", "", *(f"- {text}" for text in limit_notes), ""]
    if interface_notes:
        lines += ["About the interfaces as they are:", "", *(f"- {text}" for text in interface_notes), ""]
    if interface_gaps:
        lines += [
            "Work with the interfaces as the guides describe them. If something you have reason to want cannot be done with",
            "them, do not work around it: write in `out/revision.md`, under the heading **Missing interface**, exactly what",
            "cannot be done and the smallest general extension that would provide it, and hand over what the interfaces as",
            "they are support.",
            "",
        ]
    if framework_changes:
        lines += [
            "## What changed in the framework since the hand-overs you are given were written",
            "",
            "These are changes of the interfaces, made by the framework. They say nothing about any record.",
            "",
            *(f"- {text}" for text in framework_changes),
            "",
        ]
    if round_focus:
        lines += [
            "## What this round is for, in the user's words",
            "",
            *(f"> {text}" for text in round_focus),
            "",
            "The harness is the framework. The agent-generated artifacts are what you hand over: the skill model, the",
            "program and the monitor of each task. "
            + (
                "Where a sentence names a thing, it names it as the tasks do; nothing here names a place in a scene or a remedy."
                if focus_names_things
                else "Nothing here names a thing in a scene, a place or a remedy."
            ),
            "",
        ]
    if requirements:
        single = len(requirements) == 1
        lines += [
            f"## {'A requirement' if single else 'Requirements'} given by the user",
            "",
            f"Besides its instruction, every episode of every task has to meet {'this requirement' if single else 'these requirements'}, given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            "Nothing here names a thing in a scene, a place or a remedy.",
            "",
        ]
    if references:
        lines += [
            "## Reference material from outside this project",
            "",
            "The user allows you material that was not made in this project, as a reference:",
            "",
            *(f"- `{reference['file']}`: {reference['what']}. Source: {reference['source']}." for reference in references),
            "",
            "It is not a requirement. Nothing in it was written for these tasks, and nothing in it was measured in these",
            "scenes under this framework: its numbers, its names and its constants are its own. Whether and how any of it",
            "is adapted to the observations and the records you have is yours to decide. Where what you hand over takes",
            "something from it, say so in `out/revision.md` under the heading **Adapted from the reference**: what you",
            "took, from which part, and what you changed; a function that follows it says so in a comment.",
            "",
        ]
    lines += [
        "## The monitor and the end of an episode",
        "",
        "A monitor is what declares an episode complete. It judges, during the episode and from the public",
        "observations only, whether the task is complete, and asks for `declare_done` when its evidence carries",
        "`supported`. An episode in which nothing declares ends when the program ends or a limit is reached, and its",
        "completion is then not declared. `unknown` is a judgement: a monitor is not asked to claim that the task is",
        "complete; it is asked to be right when it does. A monitor is called only while the program sends control",
        "steps: a program has to keep sending control steps while its monitor needs to look, and keep in view what the",
        "monitor looks at. A monitor is not told which skill is running. Checks for an effect on something else in the",
        "scene that is not wanted are part of what you hand over.",
        "",
        "## What `out` holds, and what you hand over",
        "",
        "`/work/out` already holds a package and a part for each task: change the files in place with your Edit tool. A",
        "file you leave as it is is handed over as it is.",
        "",
        f"- `out/{PACKAGE_DIR}/`: "
        + (
            "the package as you handed it over last."
            if revision
            else "a copy of the registered package."
        ),
    ]
    for task in tasks:
        seeded = ", ".join(f"`{name}`" for name in task.get("seeded") or ()) or "nothing"
        lines.append(f"- `out/{TASKS_DIR}/{task['name']}/`: {seeded}. {task.get('seed_note') or ''}".rstrip())
    lines += [
        "",
        "Write, in this order:",
        "",
        "1. `out/assumptions.md`, before you change any code, at most 150 lines: one entry for each assumption, with",
        f"   these five parts: **{ASSUMPTION_FIELDS[0]}**; **{ASSUMPTION_FIELDS[1]}**; **{ASSUMPTION_FIELDS[2]}**; **{ASSUMPTION_FIELDS[3]}**;",
        f"   **{ASSUMPTION_FIELDS[4]}** (what a run will show if the revision is right, and what it will show if it is not).",
        "   It is what your revision is read against.",
        f"2. `out/{PACKAGE_DIR}/`: the sources (functions and the constants they need, and nothing that runs by itself);",
        "   `package.json` with `name` and `files` (the sources in the order in which they are loaded; the host",
        f"   computes every digest); `README.md`; and `{MODEL_FILE}` with the entries of the skills the package shares",
        "   (`skill_guide.md`, section 12). The README says, for each shared skill and each helper a task calls: what",
        "   it does, how it is called and what it returns, what it reads and changes of the shared state, which claims",
        "   about it have evidence in which task and which are hypotheses, and what it was never tried on.",
        f"3. For each task, `out/{TASKS_DIR}/<task>/`: `program.py` (the functions of this task alone), `{MODEL_FILE}` (the",
        "   declaration; it takes the shared skills from the package by name), `monitor.py` and `monitor_spec.json`.",
        "   The declaration of each task names a function `conclude` (`skill_guide.md`, section 11): the model's own",
        "   account of every episode is part of what you hand over.",
        f"4. `out/revision.md`: for the shared package, four parts under these headings, each apart: **{REVISION_HEADINGS[0]}** (what",
        f"   stays as it was); **{REVISION_HEADINGS[1]}** (what does the same and now applies more widely: what was added to its",
        f"   roles, parameters, conditions or checks); **{REVISION_HEADINGS[2]}** (what was removed or written again, and why the old one",
        f"   could not stay); **{REVISION_HEADINGS[3]}** (what the package did not have). One line for each function and each entry, with",
        "   the assumption of `assumptions.md` it answers and its evidence. Then, for each task, **What belongs to this",
        "   task alone**, with the reason. Changes of how a skill is executed are marked as such."
        + (
            " For every change, name the observations that justify it: the record (task, episode, control step, value) that shows what the change answers."
            if read_against_requirements
            else ""
        ),
        "5. `out/expected_outcomes.md`: for each task, for a start like each of the records and for starts and changes",
        "   of the scene that differ from them in ways you can think of: which sequence you expect the planner to",
        "   choose and bound to what, which function will send the control steps of each skill, what the record of that",
        "   run will show, and where you expect a part to fail. Write each expectation so that the record of the run can",
        "   show it right or wrong.",
        "6. `out/lessons.md`: what you learned in this session that you would use again, each as a rule with the",
        "   conditions under which it applies, the evidence it comes from and what would refute it.",
        "",
        "The session is bounded in time and in what it may use. What is in `/work/out` when it ends is what is taken.",
        "After `assumptions.md`, have the files that run complete for every task before you write the other documents,",
        "and keep the documents short. A part that does not pass the check before an episode does not run.",
        "",
        "In every document keep apart what the records show and what you suppose. Mark a statement **verified** when a",
        "record shows it, and name the record (task, episode, step, value, or image with its check code). Mark it",
        "**hypothesis** when the records agree with it and do not show it, and say what observation would confirm or",
        "refute it. You cannot run code in this session: how what you write now will behave is a hypothesis until a",
        "run shows it.",
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is there,",
        "and nothing else in `/work` says it: do not guess it. Report what the record shows. You are not told how an",
        "episode is judged against what the user requires either.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------------- prepare
def _copy_package(source: Path, target: Path, files: Sequence[str]) -> None:
    for name in (*files, skill_package.README_FILE, skill_package.PACKAGE_FILE, skill_package.MODEL_ENTRIES_FILE):
        if (source / name).is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target / name, follow_symlinks=False)


def prepare_shared_workspace(
    where: Places,
    *,
    session: str,
    tasks: Sequence[SharedTask],
    package: str,
    package_origin: str,
    api_text: str,
    tool_names: Sequence[str],
    limits: Mapping[str, Any],
    feature_limits: FeatureLimits,
    search_bounds: Bounds,
    requirements: Sequence[str] = (),
    max_recoveries: int | None = None,
    limit_changes: Sequence[Sequence[Any]] = (),
    framework_changes: Sequence[str] = (),
    previous_out: Path | None = None,
    feedback: Sequence[str] = (),
    earlier_episodes: Sequence[str] = (),
    task_notes: Mapping[str, Sequence[str]] | None = None,
    seed_notes: Mapping[str, str] | None = None,
    refusals: Sequence[str] = (),
    check_key: bytes | None = None,
    frame_stride: int = 20,
    round_focus: Sequence[str] = (),
    read_against_requirements: bool = False,
    limit_notes: Sequence[str] = (),
    interface_gaps: bool = False,
    interface_notes: Sequence[str] = (),
    references: Sequence[Mapping[str, Any]] = (),
    candidate_pools: bool = False,
    executed: Sequence[str] = (),
    extra_evidence: Sequence[Mapping[str, Any]] = (),
    focus_names_things: bool = False,
    validated_motion: Any = None,
) -> development.Handover:
    """Write the workspace of a session that revises a shared skill package, and the host's record of what was handed.

    ``package`` is the label of the registered package that is the shared
    one now: the workspace gets a copy under ``package/`` for reading.
    ``out/package`` starts with that package, or, with ``previous_out`` (the
    host's copy of what this actor handed over in its last session of this
    scope), with the package it handed over then; ``out/tasks/<task>`` starts
    with each task's ``seed`` files, or with the part it handed over then.
    The episodes of each task are exported under ``tasks/<task>/episodes``
    and all of them are in the compact evidence. ``refusals`` are the texts
    of the check before an episode about the actor's last hand-over, when it
    was refused: they are about that hand-over only and go back to its
    writer as ``refusals.md``. ``round_focus``,
    ``read_against_requirements``, ``limit_notes``, ``interface_gaps`` and
    ``interface_notes`` are those of :func:`shared_text`. ``references`` are
    those of :func:`shared_text`, each with the ``path`` of the host's file,
    which is copied to the place the task names; the host's record keeps its
    digest, what it is, its source and that the operator gave it.
    ``candidate_pools`` adds the section of the guide on a pool of candidates
    (:func:`friday_agent.skill_round.pool_guide`), and ``executed`` the
    tables of the executions of the skills it names. ``extra_evidence`` are
    those of :func:`shared_text`, each with the ``path`` of the file the
    operator made; the host's record keeps its digest and that the operator
    made it from public records. Nothing of the host's side is written into
    the workspace.
    """
    if refusals and previous_out is None:
        raise ValueError("what a check refused is told to the session that follows the refused hand-over: it is given that hand-over")
    if read_against_requirements and (previous_out is None or refusals):
        raise ValueError("a session reads the runs of its own hand-over against what the user requires: a later session whose hand-over ran")
    if len(tasks) < 2:
        raise ValueError("a shared package is revised for at least two tasks")
    names = [task.name for task in tasks]
    if len(set(names)) != len(names) or any(_TASK.fullmatch(name) is None for name in names):
        raise ValueError("each task has a short lower-case name of its own (letters, digits, `_`)")
    all_episodes = [name for task in tasks for name in (*task.episodes, *task.digest_only)]
    if len(set(all_episodes)) != len(all_episodes):
        raise ValueError("an episode has one name in the workspace, whichever task it is of")
    package_dir, read_package, manifest_digest = development._handed_package(where, package)
    package_files = [file.path for file in read_package.files]
    directory, workspace = development._session_dir(where, session), development._workspace(where, session)
    workspace.mkdir(parents=True)  # FileExistsError: a session is prepared once
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = check_key if check_key is not None else os.urandom(16)
    out = workspace / "out"
    out.mkdir()
    _copy_package(package_dir, workspace / PACKAGE_DIR, package_files)
    seeded: dict[str, list[str]] = {}
    if previous_out is not None:
        # Every file of the package it handed over, as it is: a package that was refused may not be one that can be read.
        if (previous_out / PACKAGE_DIR).is_dir():
            for path in development._own_files(previous_out / PACKAGE_DIR):
                target = out / PACKAGE_DIR / path.relative_to(previous_out / PACKAGE_DIR)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target, follow_symlinks=False)
        (out / PACKAGE_DIR).mkdir(parents=True, exist_ok=True)
        for path in development._own_files(previous_out):
            target = workspace / "previous" / path.relative_to(previous_out)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target, follow_symlinks=False)
    else:
        _copy_package(package_dir, out / PACKAGE_DIR, package_files)
        # The manifest a session edits names its files and nothing the session cannot compute: the host writes the digests.
        short = {"schema": skill_package.SCHEMA, "name": read_package.name, "files": package_files}
        (out / PACKAGE_DIR / skill_package.PACKAGE_FILE).write_text(json.dumps(short, indent=1) + "\n", encoding="utf-8")
    seeded[PACKAGE_DIR] = sorted(path.name for path in (out / PACKAGE_DIR).iterdir() if path.is_file())
    told_tasks: list[dict[str, Any]] = []
    codes: dict[str, str] = {}
    exported: dict[str, Any] = {}
    digest_sources: dict[str, Path] = {}
    derived: dict[str, str] = {}
    for task in tasks:
        part = out / TASKS_DIR / task.name
        part.mkdir(parents=True)
        started: list[str] = []
        if previous_out is not None:
            for name in skill_round.SEEDED_CODE:
                source = previous_out / TASKS_DIR / task.name / name
                if source.is_file():
                    shutil.copyfile(source, part / name, follow_symlinks=False)
                    started.append(name)
        else:
            for name, source in task.seed.items():
                if name not in skill_round.SEEDED_CODE:
                    raise ValueError(f"the part of a task starts with its code ({', '.join(skill_round.SEEDED_CODE)}); `{name}` is none of it")
                shutil.copyfile(source, part / name, follow_symlinks=False)
                started.append(name)
        seeded[f"{TASKS_DIR}/{task.name}"] = sorted(started)
        if task.previous_out is not None:
            for path in development._own_files(task.previous_out):
                target = workspace / TASKS_DIR / task.name / "previous" / path.relative_to(task.previous_out)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target, follow_symlinks=False)
        for name, (public_dir, program) in task.episodes.items():
            own_key = hmac.new(key, f"episode:{name}".encode(), hashlib.sha256).digest()
            done = export_trajectory(
                public_dir,
                workspace / TASKS_DIR / task.name / "episodes" / name,
                program_source=program,
                frame_stride=frame_stride,
                check_key=own_key,
            )
            codes.update({f"{TASKS_DIR}/{task.name}/episodes/{name}/{path}": code for path, code in done.codes.items()})
            exported[name] = {"task": task.name, "public_record": str(public_dir), "linking": done.index["linking"], "keyframes": done.index["keyframes"]}
            digest_sources[name] = workspace / TASKS_DIR / task.name / "episodes" / name
        for name, public_dir in task.digest_only.items():
            exported[name] = {"task": task.name, "public_record": str(public_dir), "digest_only": True}
            digest_sources[name] = Path(public_dir)
        derived[task.name] = derived_session(session, task.name, tuple(derived.values()))
        told_tasks.append(
            {
                "name": task.name,
                "language": task.language,
                "plan": task.plan,
                "episodes": list(task.episodes),
                "digest_only": list(task.digest_only),
                "own": bool(task.own),
                "previous": task.previous_out is not None,
                "seeded": sorted(started),
                "seed_note": (seed_notes or {}).get(task.name, ""),
                "same_start": [list(group) for group in task.same_start],
                "notes": list((task_notes or {}).get(task.name, ())),
                "session": derived[task.name],
            }
        )
    written = evidence_digests.write_digests(workspace / development.DIGEST_DIR, digest_sources, executed=tuple(executed))
    handed_references: list[dict[str, Any]] = []
    for reference in references:
        told_reference = {part: reference.get(part) for part in ("file", "what", "source")}
        if _REFERENCE_FILE.fullmatch(str(told_reference["file"])) is None or not Path(str(reference.get("path"))).is_file():
            raise ValueError(f"a reference is a file under `{REFERENCE_DIR}/` that the host holds, with what it is and its source")
        data = Path(reference["path"]).read_bytes()
        target = workspace / told_reference["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        handed_references.append({**told_reference, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "given_by": "operator"})
    handed_evidence: list[dict[str, Any]] = []
    for extra in extra_evidence:
        told_extra = {part: extra.get(part) for part in ("file", "what")}
        if _EVIDENCE_FILE.fullmatch(str(told_extra["file"])) is None or not Path(str(extra.get("path"))).is_file():
            raise ValueError("further evidence is a file below `evidence/` that the operator made and the host holds, with what it is")
        data = Path(extra["path"]).read_bytes()
        target = workspace / told_extra["file"]
        if target.exists():
            raise ValueError(f"{told_extra['file']} is already in the workspace: further evidence replaces nothing")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        handed_evidence.append({**told_extra, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "made_by": "operator", "from": "public records"})
    told_task = shared_text(
        tasks=told_tasks,
        limits=limits,
        package_files=package_files,
        package_origin=package_origin,
        feature_limits=feature_limits,
        limit_changes=limit_changes,
        requirements=tuple(requirements),
        feedback=feedback,
        earlier_episodes=tuple(earlier_episodes),
        revision=previous_out is not None,
        framework_changes=tuple(framework_changes),
        refused=bool(refusals),
        round_focus=tuple(round_focus),
        read_against_requirements=read_against_requirements,
        limit_notes=tuple(limit_notes),
        interface_gaps=interface_gaps,
        interface_notes=tuple(interface_notes),
        references=tuple({part: reference[part] for part in ("file", "what", "source")} for reference in handed_references),
        executed=tuple(executed),
        extra_evidence=tuple({part: extra[part] for part in ("file", "what")} for extra in handed_evidence),
        focus_names_things=focus_names_things,
    )
    (workspace / "task.md").write_text(told_task, encoding="utf-8")
    if refusals:
        (workspace / "refusals.md").write_text(
            "# What the check before an episode said of your last hand-over\n\n" + "".join(f"- {text}\n" for text in refusals), encoding="utf-8"
        )
    (workspace / "api.md").write_text(api_text, encoding="utf-8")
    (workspace / "skill_guide.md").write_text(
        skill_round.skill_guide(search_bounds, account=True)
        + shared_guide(package_files)
        + (skill_round.pool_guide(search_bounds) if candidate_pools else "")
        # The section on validated motion (framework 0.19.0): for a round under search policy 2 with the planner that checks collisions.
        + (skill_round.motion_guide(search_bounds, validated_motion) if validated_motion is not None else ""),
        encoding="utf-8",
    )
    (workspace / "monitor_guide.md").write_text(development.monitor_guide(feature_limits, max_recoveries=max_recoveries), encoding="utf-8")
    if feedback:
        (workspace / "feedback.md").write_text(
            "# What you are told of earlier episodes besides their records\n\n" + "".join(f"- {line}\n" for line in feedback),
            encoding="utf-8",
        )
    files = [
        {"path": str(path.relative_to(workspace)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    ]
    manifest = {
        "session": session,
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "scope": "shared_package_revision",
        "shared": {"tasks": told_tasks, "sessions": derived, "revision": previous_out is not None},
        "episodes": list(exported),
        "exported": exported,
        "feedback": list(feedback),
        "earlier_episodes": list(earlier_episodes),
        "previous": previous_out is not None,
        "files": files,
        "images": len(codes),
        "tool_names": list(tool_names),
        "monitor_required": True,
        "requirements": [{"text": text, "source": "user"} for text in requirements],
        "round_focus": [{"text": text, "source": "user"} for text in round_focus],
        "read_against_requirements": bool(read_against_requirements),
        "limit_notes": [{"text": text, "source": "operator"} for text in limit_notes],
        "interface_gaps": bool(interface_gaps),
        "interface_notes": [{"text": text, "source": "operator"} for text in interface_notes],
        # Material from outside the project that the user allows as a reference, as it was handed (framework 0.18.0).
        "references": handed_references,
        "candidate_pools": bool(candidate_pools),
        "validated_motion": None if validated_motion is None else validated_motion.to_mapping(),
        "executed": list(executed),
        "extra_evidence": handed_evidence,
        "learning_records": list(SHARED_RECORDS),
        # The registered package the session is given to read. What it hands over is another package (`out/package`).
        "package": {
            "label": package,
            "name": read_package.name,
            "from_session": read_package.from_session,
            "manifest_sha256": manifest_digest,
            "files": package_files,
        },
        "reuse": False,
        "evidence_digest": [f"{development.DIGEST_DIR}/{name}" for name in written],
        "account_interface": True,
        "account_required": True,
        "scene_changes_told": True,
        "skill_model": True,
        "skill_model_revision": previous_out is not None,
        "limit_changes": [list(change) for change in limit_changes],
        "framework_changes": list(framework_changes),
        "refusals_told": list(refusals),
        "out_seeded": seeded,
        "search_bounds": search_bounds.to_mapping(),
    }
    development._private_json(directory / "handover.json", manifest)
    development._private_json(directory / "check_codes.json", codes)
    development._private_json(directory / "check_key.json", {"key_hex": key.hex()})
    return development.Handover(workspace=workspace, manifest=manifest, codes=codes)


# ----------------------------------------------------------------------------------- split
def entry_functions(entries: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    """The functions each shared entry names, by the name of the skill."""
    found: dict[str, list[str]] = {}
    for name, skill in entries.items():
        named: list[Any] = [skill.get("candidates"), skill.get("execute")]
        named += [item.get("check") for item in skill.get("conditions") or () if isinstance(item, Mapping)]
        named += [item.get("predict") for item in skill.get("effects") or () if isinstance(item, Mapping)]
        checks = skill.get("checks")
        if isinstance(checks, Mapping):
            named += [checks.get("completion"), checks.get("deviation")]
        found[name] = sorted({item for item in named if isinstance(item, str)})
    return found


def package_refusals(directory: Path | str, tool_names: Sequence[str] = (), *, may_share_none: bool = False) -> list[str]:
    """Why a package a session handed over cannot be the shared one, as texts about the package only; empty when it can.

    The checks of every package (:func:`friday_agent.skill_package.check_package`),
    and those of a shared one: its ``skill_model.json`` can be read, it
    shares at least one skill, and every function an entry names is a
    function of the package.
    """
    checked = skill_package.check_package(directory, None, tuple(tool_names))
    found = list(checked["problems"])
    try:
        entries = skill_package.shared_entries(directory)
    except ValueError as refused:
        return [*found, str(refused)]
    if not entries and not may_share_none:
        # Framework 0.41.0 (``may_share_none``): the library of a sequence that starts empty may hold functions and share no
        # skill, so a candidate of it is not refused for an empty catalog.
        found.append(
            f"package/{MODEL_FILE}: the package shares no skill. A shared package has the entries of the skills it shares "
            "(skill_guide.md, section 12)"
        )
    defined = set(checked["functions"])
    for name, functions in entry_functions(entries).items():
        missing = [function for function in functions if function not in defined]
        if missing:
            found.append(
                f"package/{MODEL_FILE}: the shared skill `{name}` names {', '.join(f'`{function}`' for function in missing)}, which "
                "the package does not define: every function a shared entry names is a function of the package"
            )
    return found


def split_hand_over(where: Places, session: str, *, label: str, by: str, note: str) -> dict[str, Any]:
    """Make of what ``session`` handed over one registered package and one session directory for each task. Done once.

    The package under ``actor_out/package`` is checked
    (:func:`package_refusals`) and registered under ``label``
    (:func:`friday_agent.development.register_package`); a package that is
    refused is not registered, nothing is split, and what is wrong is
    returned under ``refusals`` as texts about the hand-over only. Each
    task's part under ``actor_out/tasks/<task>`` becomes the ``actor_out`` of
    a session directory of its own (the names are in the manifest of the
    session), whose manifest names the registered package by the digest of
    its manifest and of its entries: an episode of that directory runs the
    registered package with that part, and a part cannot replace a function
    of the package. Beside the split the host keeps what became of each
    function of the package the session was given
    (:func:`friday_agent.skill_package.package_diff`).
    """
    directory = development._session_dir(where, session)
    manifest = json.loads((directory / "handover.json").read_text(encoding="utf-8"))
    if manifest.get("scope") != "shared_package_revision":
        raise ValueError(f"session {session} was not prepared to revise a shared package: there is nothing to split")
    kept = directory / "actor_out"
    record = directory / "split.json"
    if record.exists():
        raise FileExistsError(f"what session {session} handed over was split before: it is split once")
    tool_names = tuple(manifest.get("tool_names") or ())
    handed = kept / PACKAGE_DIR
    refusals = package_refusals(handed, tool_names) if (handed / skill_package.PACKAGE_FILE).is_file() else [f"out/{PACKAGE_DIR}/package.json is missing: no package was handed over"]
    missing_parts = [
        f"out/{TASKS_DIR}/{task['name']}/{name} is missing"
        for task in manifest["shared"]["tasks"]
        for name in skill_round.SEEDED_CODE
        if not (kept / TASKS_DIR / task["name"] / name).is_file()
    ]
    refusals += missing_parts
    if refusals:
        return {"entry": "shared_hand_over_refused", "session": session, "refusals": refusals}
    registered = development.register_package(where, label, handed, by=by, note=note, tool_names=tool_names)
    target, read_package, manifest_digest = development._handed_package(where, label)
    base_dir, _base, _digest = development._handed_package(where, manifest["package"]["label"])
    named = {
        "label": label,
        "name": read_package.name,
        "from_session": session,
        "manifest_sha256": manifest_digest,
        "model_entries_sha256": skill_package.entries_sha256(target),
        "files": [file.path for file in read_package.files],
        "shared": True,
    }
    sessions: dict[str, str] = {}
    for task in manifest["shared"]["tasks"]:
        own = task["session"]
        own_dir = development._session_dir(where, own)
        (own_dir / "actor_out").mkdir(parents=True, mode=0o700)  # FileExistsError: a task's part is taken once
        for name in skill_round.SEEDED_CODE:
            development._private_bytes(own_dir / "actor_out" / name, (kept / TASKS_DIR / task["name"] / name).read_bytes())
        development._private_json(
            own_dir / "handover.json",
            {
                "session": own,
                "parent_session": session,
                "scope": "task_part_of_a_shared_hand_over",
                "task": task["name"],
                "plan": task["plan"],
                "framework_version": FRAMEWORK_VERSION,
                "tool_names": list(tool_names),
                "monitor_required": True,
                "skill_model": True,
                "account_required": bool(manifest.get("account_required")),
                "requirements": manifest.get("requirements") or [],
                "learning_records": [],
                "package": named,
                # The records of this task the actor was handed: a development episode may start from their starts.
                "exported": {name: entry for name, entry in (manifest.get("exported") or {}).items() if entry.get("task") == task["name"]},
            },
        )
        sessions[task["name"]] = own
    told = {
        "entry": "shared_hand_over_split",
        "session": session,
        "package": named,
        "sessions": sessions,
        "shared_skills": sorted(skill_package.shared_entries(target)),
        "against_the_package_it_was_given": skill_package.package_diff(base_dir, target),
        "registration": {key: registered[key] for key in ("label", "name", "manifest_sha256", "files")},
        "by": by,
        "note": note,
        "time": time.time(),
        "framework_version": FRAMEWORK_VERSION,
    }
    development._private_json(record, told)
    return told
