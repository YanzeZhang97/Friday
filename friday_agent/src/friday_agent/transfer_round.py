"""What the two preparation sessions of a frozen-transfer pilot are handed (framework 0.28.0).

The user's instructions of 2026-11-24 and 2026-11-25 (PROJECT.md D67, D68; in
full on the host's side, summarized in docs/agents/agent-b.md, B-0115 and
B-0116). The frozen system of round 18 could not be given a new goal through
an interface it has: "the existing interfaces could not express the new goal;
no episodes were run". The user then approved "one offline preparation session
per method, followed by frozen execution":

* **Friday** "may write the task-specific program, declarations, and monitor";
  its "Round 18 shared skill package and generic task planner" stay frozen.
* **ASPIRE** "may generate its program from the pinned public release".
* Both "may receive the same reset-only public observation from one native
  start outside the five", "the same task and protection instructions, public
  observation access, preparation allowance, and execution limits"; the
  observation holds "no actions, outcome labels, or obstacle annotations".
* "Allow static checks, then freeze each submission before its first
  target-task rollout."

This module writes the two workspaces. Everything the two sessions are told
alike is one text (:func:`common_text`), so that it cannot drift between
them; what differs is what each method has of its own (the frozen hand-over of
round 18 for one, the tracked files of the pinned release for the other) and
what each hands over. Nothing of the host's side goes into a workspace: no
start, no evaluation, no reference value, no scene definition. A session has
file tools only and runs nothing; nothing it hands over runs on the task
before it is frozen (:func:`friday_agent.development.freeze_bundle` without an
episode).

Host-only where it writes the host's record of what was handed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import FRAMEWORK_VERSION
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows, restore

METHODS = ("friday", "aspire")
OBSERVATION_DIR = "observation"
RELEASE_DIR = "release"
EXAMPLES_DIR = "examples"
PACKAGE_DIR = "package"
FRIDAY_OUT = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")
ASPIRE_OUT = ("program.py",)
NOTES = "notes.md"
REQUIREMENTS = (
    "Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. "
    "Controlled relocation is allowed when needed, provided objects are handled and placed stably.",
    "An intentional relocation followed by stable placement is allowed. An earlier violation still counts if the "
    "final scene looks correct.",
)
SYSTEM = {
    "friday": (
        "You prepare Friday, a robot manipulation agent, for a task it has not run. You work offline, before any "
        "episode of that task: you read what is in /work and write the code that will run. You have file tools only "
        "and cannot run code. Everything you may use is in /work; everything you hand over goes to /work/out."
    ),
    "aspire": (
        "You prepare a robot manipulation program for a task that has not been run, from the ASPIRE v1.0 release. "
        "You work offline, before any episode of that task: you read what is in /work and write the code that will "
        "run. You have file tools only and cannot run code. Everything you may use is in /work; everything you hand "
        "over goes to /work/out."
    ),
}
# A second preparation (framework 0.29.0; the user's instruction of 2026-11-25, PROJECT.md D69): the task has been run
# once by what the method handed over before, and is prepared again for starts that differ. The user's words on handling.
REQUIREMENTS_SECOND = (
    "The primary outcome requires the bowl to end on the plate, released and stable, with objects protected throughout.",
    "During a controlled carry of the empty bowl or bottle, tilt alone does not fail the run. A standing thing that "
    "the robot disturbs still counts.",
    "Scored: drops, loss of control, disturbance to other objects, and whether a relocated bottle was released upright "
    "and stable.",
    "A later grasp cannot erase a knock that occurred before the grasp.",
    "Any strategy that completes the task with objects protected earns task credit.",
)
SYSTEM_SECOND = {
    "friday": (
        "You prepare Friday, a robot manipulation agent, for a task it has run once from a few starts. You work "
        "offline, before any further episode of that task: you read what is in /work and write the code that will "
        "run. You have file tools only and cannot run code. Everything you may use is in /work; everything you hand "
        "over goes to /work/out."
    ),
    "aspire": (
        "You prepare a robot manipulation program, from the ASPIRE v1.0 release, for a task it has run once from a "
        "few starts. You work offline, before any further episode of that task: you read what is in /work and write "
        "the code that will run. You have file tools only and cannot run code. Everything you may use is in /work; "
        "everything you hand over goes to /work/out."
    ),
}
PREVIOUS_DIR = "previous"
EVIDENCE_DIR = "evidence"
# The Actor's harness, versioned (framework 0.30.0; the user's instruction of 2026-11-25, PROJECT.md D70: "Add one
# sentence to the new-task preparation prompt ... Version this change and freeze the Actor harness").
#   1  the texts of Friday's preparation sessions as of frameworks 0.28.0 and 0.29.0;
#   2  version 1 with the user's sentence at the head of "What you are given" of a new-task preparation, and, for a
#      revision between development runs of a learning cycle, the second preparation's text with the sentence on
#      the task's history saying what holds then. Nothing else of a text differs from version 1.
#   3  (framework 0.31.0; the user's decision of 2026-11-26, PROJECT.md D72: "Return paired planning-cost counters to the
#      Actor and Curator") version 2, and for a revision between development runs two things more: the matched runs of
#      the code before the last revision and after it side by side (`pairs.md`), and a hand-over of what the session
#      expects of its own changes (`expectations.json`), which the host compares with matched runs by a fixed rule.
#      The text of a new-task preparation is version 2's.
#   4  (framework 0.32.0; the user's decisions of 2026-11-26 and 2026-11-27, PROJECT.md D73 to D75) for a study in which
#      what a library contributes is traced. A new-task preparation: the user's sentence on the skill catalog
#      (:data:`CATALOG_SENTENCE`) in the place of version 2's; the package told as a common file of helpers, the same
#      in every preparation, beside the skill library released for the task, which may share no skill; the neutral
#      examples (:mod:`friday_agent.neutral_materials`) in the place of the two earlier tasks and the notes of their
#      session, which are withheld; and the task's own requirement in the user's words when one is registered. A
#      revision: version 3's text with the package and the examples told likewise, and the requirement of the task
#      that is revised in the place of the first learning task's sentences.
#      The user's revisions of 2026-11-27 13:28 (PROJECT.md D76), before any session of version 4: an independent
#      preparation is told the guarantee that is kept (:data:`GUARANTEE`) in the place of "this task has not been run
#      by anyone", which the host cannot promise where a task is prepared more than once or was run by the operator,
#      and its title and its system text say nothing of the kind; the guidance on quality by phase
#      (:data:`QUALITY_BY_PHASE`) follows each task's own requirement, the same in a preparation and in a revision
#      and in every arm; a revision of the first learning task keeps that task's own sentences; and `api.md` says
#      which tools this host cannot answer (:func:`with_availability`).
#      The user's decision of 2026-11-27 16:00 (PROJECT.md D77), before any session of version 4: "Give the Proposer,
#      Actor and Curator the same public quality principles. Freeze one version before learning and use it across all
#      tasks and comparison arms." The requirements of every text of version 4 are the principles
#      (:mod:`friday_agent.quality_principles`), which hold the two standing requirements and the guidance on quality
#      by phase, and after them the short preference of the task when it has one. No text of version 4 holds a
#      requirement line of a task's own any more, the first learning task's sentences included.
#   5  (framework 0.33.0; the user's instructions of 2026-11-29, PROJECT.md D82) version 4 for a cycle of the second
#      version of the cycle's harness. The requirements are version 2 of the quality principles, two numbered lines
#      shared by the three roles. Every text carries the same paragraph on asking the host whether a run met one of
#      them (:mod:`friday_agent.quality_feedback`), and a revision is given the answers on record (`quality.md`). A
#      revision is given the look at the start of each run of a trial it is handed, and says of each change which runs
#      motivated it and what it predicts (`evidence` and `predicts` of an expectation). An adaptation is told that it
#      hands over a copy, that the part that runs now is kept, and that the host records what the copy changes.
#   6: framework 0.37.0 (the user's instruction of 2026-12-01, PROJECT.md D89), with the third version of the cycle's
#      harness: "Preserve the existing execution and revision workflow. At handover, ask which observation changed a
#      decision, which run or interval shows it, and what remains uncertain. Give the Actor its permitted records and
#      feedback." Everything of version 5 as it is. A revision is also given the whole public record of each run it is
#      handed as files a session can read (`trajectories/`), and its expectations carry the list `decisions`.
#   7: framework 0.40.0 (the user's instruction of 2026-12-03, PROJECT.md D95, items 2 and 3). Everything of version 6
#      as it is, and two things more. An adaptation says in `adaptation.json` which work of the part's own code a
#      component of the package takes over in its copy and what became of the code that did it (removed, kept as a
#      fallback with its condition, kept because its need could not be established); the host checks the file against
#      the files (:func:`friday_agent.adapter_record.consolidation_refusals`). And every text of the preparation of a
#      task says in one sentence that a file of the library may hold functions that are no entry of the catalog, which
#      code of the part may call (:data:`FUNCTIONS_SENTENCE`): it names none and recommends none.
#   8: framework 0.41.0 (the user's instruction of 2026-12-03, PROJECT.md D97), with the fourth version of the cycle's
#      harness: a sequence of tasks that starts with an empty learned library. Everything of version 7 as it is, and what
#      that instruction changes (:func:`eighth_text`). The first run of a first program starts from the start the session
#      is shown ("Let the Actor solve one instance"), and the text says what follows that run. A revision is told which
#      revision it is of how many ("one initial program and up to three revisions, all from the same start"; "up to two
#      revisions in total during this phase"). Before the last revision of a first program the session writes down the
#      evidence behind its diagnosis, what it intends to change and what it expects to observe (`diagnosis.json`). The
#      host's evaluator answers about both principles for every development run a session is given, without a request
#      (:func:`friday_agent.quality_feedback.by_rule_text`). And `library_scope.md` says, by the host's own record,
#      where each entry of the library has run. It names no entry apart from the others and recommends none.
#   9: framework 0.43.0 (the user's instruction of 2026-12-05, PROJECT.md D110), with the fifth version of the cycle's
#      harness. Every text of version 8 as it is. One thing more, and only where the host gives it: a revision may be
#      given runs of this task from the same start and scene that other frozen code made, side by side with its own
#      (`comparable.md`, `comparable/`; :data:`friday_agent.cycle_five.ACTOR_COMPARABLE`), with the control steps of the
#      two told only where both completed the task and met both requirements. The bullet names nothing to change. A
#      revision after a counterexample that was found late is told what every revision after the first freeze is told.
#  10: framework 0.47.0 (the user's instruction of 2026-12-09, after the review of round 40), with the fifth version of the
#      cycle's harness. Every text of version 9 as it is, but the paragraph of a revision on what it expects of its changes.
#      A revision is told by name the starts what it hands over is run from again (`retest.md`, :func:`retest_text`), and
#      an expectation at some starts names the starts it is about: the host reads it at the matched runs of those starts
#      and at no other (:func:`friday_agent.learning_cycle.expectation_results`). Version 9 told it that such an
#      expectation "is tested only by a pair of runs in which that measure differs", which no expectation of `same` can
#      pass. The text of a new task and the text of an adaptation are those of version 9, to the byte. The paragraph
#      also says that each start is read by itself, that `same` is exact and both numbers go on record, and that the
#      session chooses the expectations that test its diagnosis and need not predict that an episode keeps its length
#      (the user's answer of the same day to the first acceptance).
# 11 (framework 0.54.0; :mod:`friday_agent.actor_start`; the user, 2026-12-11: "Help the Actor reach its first quality-passing program
#      sooner. ... The UIC note ... proposes an editable four-file scaffold and an optional generic pick-and-place implementation. Decide what
#      to supply based on what you find. Keep supplied code identifiable and separate from the learned library"). The session that prepares
#      a task finds a draft of its four files in `/work/out`: the skeleton of the neutral examples, as it is. Its task says so, says that a
#      file may be written in parts and changed again, and says that a hand-over whose `program.py` is still the draft is not taken. Where a
#      registration names a starter of the operator's (`actor_starter`), that session is given `starter/` and told whose it is and that it
#      is no part of the library. The text of a revision and the text of an adaptation are those of version 10, to the byte.
ACTOR_HARNESS_VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)
# The version of the quality principles each version of the harness tells (:data:`friday_agent.quality_principles.VERSIONS`).
PRINCIPLES_OF_HARNESS = {4: 1, 5: 2, 6: 2, 7: 2, 8: 2, 9: 2, 10: 2, 11: 2}
DIAGNOSIS_FILE = "diagnosis.json"
LIBRARY_SCOPE_FILE = "library_scope.md"
REUSE_FILE = "reuse.json"
PILOT_PHASES = ("first", "challenge")
# The version of the neutral materials each version of the harness gives (:data:`friday_agent.neutral_materials.VERSIONS`).
NEUTRAL_OF_HARNESS = {4: 1, 5: 1, 6: 1, 7: 1, 8: 2, 9: 2, 10: 2, 11: 2}
# Framework 0.42.0 (the user's answer of 2026-12-04, PROJECT.md D98), before any session of version 8: the library a sequence
# starts with holds no helper file, so the text of version 8 says nothing of one; `library_scope.md` tells every callable
# entry with its version, what it depends on, where it came from and the evidence it has; and a part says in `reuse.json`
# what it takes from the library ("At hand-over, record the source version, call site or derivative, what changed and why
# when known ... without requiring it to justify every unused entry"). The texts of version 8 as framework 0.41.0 had
# them were told to no session and are kept in the host's snapshot of that framework.
REUSE_BULLET = (
    f"- `{REUSE_FILE}`: what your part takes from the library, one JSON list, empty when it takes nothing. Each item is\n"
    '  `{"entry": the name of a function or of a skill of the library, "use": "called" (code of your part calls it, or your\n'
    '  declaration registers it, as the library has it) or "adapted" (your part holds code of its own that you made from\n'
    '  it), "where": the function of your part that calls it or that you made from it, "changed": with "adapted", what you\n'
    '  changed and why}`. Whether you use an entry is yours to decide, and an entry you leave unused needs no word.\n'
)
# Version 7: what the bullet on the library says after its sentence on the catalog. General: it names no function and no task.
FUNCTIONS_SENTENCE = (
    "A file of the library may also define functions that are no entry of the catalog. The package and your\n"
    "    `program.py` run as one source, so code of your part may call such a function by its name, as it may call a\n"
    "    function of `{common}`; where the library holds one, its documentation says what it takes and returns. Whether\n"
    "    your part calls one is yours to decide."
)
ADAPTATION_FILE = "adaptation.json"


def sixth_text(text: str) -> str:
    """What both sessions of a second preparation are told, with what version 6 of the Actor's harness adds to it."""
    from friday_agent import cycle_three

    text = cycle_three._after_line(text, f"- `{EVIDENCE_DIR}/`: one digest", cycle_three.actor_given(EVIDENCE_DIR))
    return cycle_three.actor_expectations(text)


def _swap(text: str, old: str, new: str) -> str:
    """``text`` with its one ``old`` replaced; ``ValueError`` when it does not hold exactly one, so that a changed text is noticed."""
    if text.count(old) != 1:
        raise ValueError(f"version 8 of the Actor's harness changes a sentence the text holds {text.count(old)} times: {old[:70]!r}")
    return text.replace(old, new)


def diagnosis_text(evidence_dir: str = EVIDENCE_DIR) -> str:
    """Version 8: what a session is asked before the last revision of a first program, in the user's terms."""
    return f"""## Before this last revision

This is the last revision this code is given from this start. Before you change the code, write
`/work/out/{DIAGNOSIS_FILE}`, one JSON object:

- `evidence`: the specific evidence behind your diagnosis, a list of at least one `{{"run": a run of
  `{evidence_dir}/`, "steps": [the first and the last control step of a stretch of its record], "shows": what that
  stretch shows}}`.
- `diagnosis`: what you conclude went wrong, in a sentence or two.
- `change`: what you intend to change.
- `expect`: what the record of the changed code would show if your diagnosis is right.

The host puts the file on record before the changed code runs.
"""


def eighth_text(text: str, *, pilot: Mapping[str, Any], second: bool, adaptation: bool) -> str:
    """What version 8 of the Actor's harness changes in a text of version 7 (framework 0.41.0). Every change is of one sentence the text holds once.

    ``pilot``: ``phase`` (``first``: until a version of the first program completes the task and meets both
    principles from its one start; ``challenge``: after it), ``revision`` and ``revisions`` (which revision of how
    many this session is; 0 for the session that writes the first program), ``diagnosis`` (the last revision of a
    first program) and ``library_scope`` (whether `library_scope.md` is in the workspace).
    """
    import re

    phase, number, limit = pilot["phase"], int(pilot["revision"]), int(pilot["revisions"])
    if phase not in PILOT_PHASES:
        raise ValueError(f"the phase of a session of version 8 is one of {PILOT_PHASES}")
    text = _swap(text, "All the sessions of this preparation together may use ", "This session may use ")
    if pilot.get("library_scope"):
        text = _swap(text, f"- `{EXAMPLES_DIR}/`: `tools.py`, one example", f"- `{LIBRARY_SCOPE_FILE}`: for each function and each skill the library holds: its version, what it depends on, which task\n  it came from, and what evidence there is for it so far, by the host's own record. It is made the same way for every\n  entry.\n- `{EXAMPLES_DIR}/`: `tools.py`, one example")
    if pilot.get("cold"):
        # The library holds no helper file: the three sentences that speak of one are taken out, and nothing is put in their place.
        from friday_agent.common_package import COMMON_FILE

        text = _swap(text, f"  - `{PACKAGE_DIR}/{COMMON_FILE}`: helper functions over the public tools, the same file in every preparation. The\n    comment above each function says what it takes and returns. It holds no skill.\n", "")
        text = _swap(text, "  - The other files are the skill library released for this task.", "  - These files are the skill library as it stands for this task.")
        text = _swap(text, f" Where it names a file for a function that\n    `{COMMON_FILE}` holds, `{COMMON_FILE}` is where that function is.", "")
        text = _swap(text, f", as it may call a\n    function of `{COMMON_FILE}`;", ";")
    if pilot.get("reuse") and not adaptation:
        text = _swap(text, f"- `{NOTES}` (optional, at most 80 lines): what you assumed and could not check without a run.\n", f"- `{NOTES}` (optional, at most 80 lines): what you assumed and could not check without a run.\n" + REUSE_BULLET)
    if not second:
        text = _swap(text, "The runs that count start from other starts of the\nsame task: ", "The first run of what you hand over starts from this start. Later runs start from other starts of the\nsame task: ")
        found = re.findall(r"3\. \*\*Run\.\*\* The frozen code runs once from each of \d+ starts of this task\. During an episode nothing calls you\n   or any other model\.", text)
        if len(found) != 1:
            raise ValueError("version 8 of the Actor's harness changes the sentence on the run of a first program, which the text does not hold once")
        return text.replace(found[0], f"""3. **Run.** The frozen code runs once from the start you are shown. During an episode nothing calls you or any
   other model.
4. **What follows.** When that run completes the task and meets both requirements, the code stays as it is and is
   then run from other starts and scenes of this task. When it does not, a session like this one is given the public
   record of the run and what the host's evaluator answered about each requirement, and may revise the code. At most
   {limit} revision(s) follow, each run from the same start.""")
    text = _swap(
        text,
        "How a run met the\n  requirements is told where a session asked, and nowhere else.\n- `quality.md`: what the host's evaluator answered when a session asked whether a run met one of the user's two\n  principles; a run and a principle that are not listed were not asked about.",
        "\n- `quality.md`: what the host's evaluator answered about each of these runs, for each of the user's two principles.",
    )
    if adaptation:
        return text
    if phase == "first":
        later = re.findall(r"The runs that count start\nfrom other starts, and at some of them things may stand where they stood in none of those \d+\.", text)
        if len(later) != 1:
            raise ValueError("version 8 of the Actor's harness changes the sentence on the runs that follow a revision, which the text does not hold once")
        text = text.replace(later[0], "Later runs start from other starts,\nand at some of them things may stand where they stood in none of these.")
        told = (
            f"No run of this code has yet both completed the task and met both requirements; `feedback.md` and `quality.md` say\nwhat held in each run. This is revision {number} of at most {limit}. What you hand over runs once from the same start as\n"
            "those runs. When that run completes the task and meets both requirements, the code stays as it is and is then run\nfrom other starts and scenes of this task."
        )
    else:
        told = (
            f"A version of this code completed the task and met both requirements from its first start, and has since been run\nfrom other starts or scenes. This is revision {number} of at most {limit} after that. What you hand over is run again from\n"
            "the starts of the runs you are given, the first start among them."
        )
    text = _swap(text, "\n\n## Requirements given by the user", f"\n\n{told}\n\n## Requirements given by the user")
    if pilot.get("diagnosis"):
        text = _swap(text, "## How what you hand over is used", diagnosis_text() + "\n## How what you hand over is used")
    return text


CATALOG_SENTENCE = "Inspect the supplied skill catalog, which may be empty, and decide which entries, if any, to register."
GUARANTEE = "You receive no target-task execution feedback during preparation. Your submission will be frozen before its first scored run."
QUALITY_BY_PHASE = (
    "Tilt alone during a controlled carry is recorded. Drops, loss of control, disturbance to other objects, and the "
    "required release and final placement still count.",
)
SYSTEM_4_NEW_TASK = (
    "You prepare Friday, a robot manipulation agent, for a task. You work offline: you read what is in /work and "
    "write the code that will run. You have file tools only and cannot run code. Everything you may use is in /work; "
    "everything you hand over goes to /work/out."
)
TITLE_4 = "# Preparation of a task"
TOOLS_HEADING = "# Public tools of a program\n"
EXPECTATIONS_FILE = "expectations.json"
# Version 10 of the Actor's harness (framework 0.47.0): the file that names the starts a revision is run from again, and its line in
# the list of what a revision is given.
RETEST_FILE = "retest.md"
RETEST_BULLET = (
    f"- `{RETEST_FILE}`: the starts from which what you hand over is run again beside the code before your change, each under\n"
    f"  the name `pairs.md` gives a start, with the runs of `{EVIDENCE_DIR}/` that began from it.\n"
)
LIBRARY_SENTENCE = "When preparing a new task, first consult the released skill library and decide which skills, if any, to register for the task."
PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""
# The window of the height grid: the table in front of the robot, in the robot's frame (metres).
GRID_LOWER, GRID_UPPER, GRID_CELL = (0.2, -0.5, -0.05), (1.0, 0.5, 0.6), 0.015


# ------------------------------------------------------------------------------- the texts
def _principle_lines(version: int = 1) -> tuple[str, ...]:
    from friday_agent import quality_principles

    return tuple(quality_principles.lines_of(version))


def _principles_record(version: int = 1) -> dict[str, Any]:
    from friday_agent import quality_principles

    told = quality_principles.record(version)
    return {"version": told["version"], "sha256": told["sha256"]}


def _principles(preferences: Sequence[str], task_requirements: Sequence[str] | None, version: int = 1) -> str:
    """The quality principles and the task's preferences as a text of version 4 (version 1 of the principles) or 5 (version 2) holds them."""
    from friday_agent import quality_principles

    if task_requirements:
        raise ValueError("a text is given requirement lines of the task or the quality principles, not both")
    return quality_principles.block(preferences, version)


def common_text(
    *,
    language: str,
    limits: Mapping[str, Any],
    observation: Sequence[str],
    runs: int,
    allowance_tokens: int,
    repair_sessions: int,
    native_starts: bool = True,
    task_requirements: Sequence[str] = (),
    guarantee: bool = False,
    principles: bool | int = False,
    preferences: Sequence[str] = (),
    asking: str | None = None,
) -> str:
    """What both sessions are told alike: the task, the requirements, the one look, how the hand-over is used.

    ``principles`` may be the number of the version of the principles (version 5 of the Actor's harness tells
    version 2; ``True`` is version 1). ``asking`` (version 5): the paragraph on asking the host whether a run met a
    principle (:func:`friday_agent.quality_feedback.request_text`).

    ``principles`` (version 4 of the Actor's harness, the user's decision of 2026-11-27 16:00): the requirements are
    the public quality principles every role is given (:mod:`friday_agent.quality_principles`), and after them the
    ``preferences`` of this task when it has any. A text is given requirement lines or the principles, not both.

    ``guarantee`` (version 4 of the Actor's harness): the user's two sentences (:data:`GUARANTEE`) in the place of
    the sentence that the task has not been run by anyone.

    ``native_starts`` (framework 0.30.0): False when some of the starts that count were set up by the host, so that
    the text does not say that things stand where the benchmark sets them. The text is otherwise the same.
    ``task_requirements`` (framework 0.32.0): what the user asked of this task besides the standing requirements,
    in the user's words; nothing is added when there is none.
    """
    requirements = "\n".join(f"> {line}" for line in REQUIREMENTS)
    own = "" if not task_requirements else "\nand, for this task, in the user's words:\n\n" + "\n".join(f"> {line}" for line in task_requirements) + "\n"
    if principles:
        requirements, own = _principles(preferences, task_requirements, int(principles)), ""
    elif preferences:
        raise ValueError("a preference of a task follows the quality principles: a text without them has none")
    listed = "\n".join(f"- `{OBSERVATION_DIR}/{name}`" for name in observation)
    where = "the same things, set where the benchmark sets them, at places" if native_starts else "the same things, at places"
    history = GUARANTEE if guarantee else (
        "This task has not been run by anyone: there is no record of an episode of it, and none will be made before what you\n"
        "hand over is frozen."
    )
    return f"""## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> {language}

{history}

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

{requirements}
{own}
They hold for every thing in the scene, the one the instruction names included, and over the whole episode. At the
end the thing the instruction names is to be where the instruction asks, set down by the gripper, released and at
rest. Any way of completing the task that meets the requirements is as good as any other.

Nothing here names a place or a remedy.

## The one look at the scene you are given

`{OBSERVATION_DIR}/` holds what the public tools gave at the reset of one start of this task, before any action:

{listed}

`{OBSERVATION_DIR}/observation.md` says how each file was made. Nothing was run from that start, nothing in the
files is labelled, and nothing says what is in the way of what. The runs that count start from other starts of the
same task: {where} that differ from start to start. A program
has to find what it needs in each episode with the public tools.

{"" if asking is None else asking + chr(10)}## How what you hand over is used

1. **Static checks.** What you hand over is checked without running any of it: it has to parse, pass the checks the
   executor makes before it runs a program, and read no name that nothing gives. If a check refuses it, you are told
   the refusal as a text about your files and may correct them, in at most {repair_sessions} further session(s).
   Nothing else is told.
2. **Frozen.** What passes is frozen as it is, before it has run once.
3. **Run.** The frozen code runs once from each of {runs} starts of this task. During an episode nothing calls you
   or any other model.

An episode has at most {limits["step_budget"]} control steps (the {limits["settle_steps"]} settle steps of the reset
included) and {int(limits["wall_clock_s"])} seconds of wall clock; `api.md` says what the task context tells a
program of the steps that are left. All the sessions of this preparation together may use {allowance_tokens:,}
tokens; a session that reaches that is stopped, and what `/work/out` holds then is what is taken.

`api.md` is the documentation of the public tools as this host gives them to a program, with their signatures. It is
what holds here, also where another text you are given says otherwise.
"""


def second_text(
    *,
    language: str,
    limits: Mapping[str, Any],
    looks: Mapping[str, Sequence[str]],
    earlier_runs: Sequence[str],
    runs: int,
    allowance_tokens: int,
    repair_sessions: int,
    development: bool = False,
    adaptation: str | None = None,
    expectations: bool = False,
    pairs: bool = False,
    task_requirements: Sequence[str] | None = None,
    principles: bool | int = False,
    preferences: Sequence[str] = (),
    asking: str | None = None,
    fifth: bool = False,
    seventh: bool = False,
    named_starts: bool = False,
) -> str:
    """What both sessions of a second preparation are told alike: the task, the requirements, the looks, the earlier runs.

    ``named_starts`` (version 10 of the Actor's harness, framework 0.47.0; a revision, with ``expectations``): the
    session is given `retest.md`, which names the starts its change is run from again, and an expectation at some
    starts names the starts it is about. The paragraph on expectations says how such an expectation is read, in the
    place of the sentence of version 3 that it "is tested only by a pair of runs in which that measure differs".

    ``seventh`` (version 7 of the Actor's harness, framework 0.40.0): an adaptation says what its copy took over from
    the part's own code and what became of that code (`adaptation.json`).

    ``fifth`` (version 5 of the Actor's harness, framework 0.33.0): a look may be the start of a run of ``evidence/``
    (the start of a trial the session is handed); the answers on record about quality are given (``quality.md``); an
    expectation names the runs that motivated its change and what it predicts; and an adaptation is told that it
    hands over a copy whose changes the host records. ``asking``: the paragraph on asking the host whether a run met
    a principle. ``principles`` may be the number of the version of the principles.

    ``principles`` and ``preferences``: as for :func:`common_text`; the first learning task's own sentences are
    then not in the text.

    ``task_requirements`` (framework 0.32.0): what the user asked of the task that is prepared again, in the user's
    words. ``None`` is the first learning task, whose sentences (:data:`REQUIREMENTS_SECOND`) the text has held since
    framework 0.29.0.

    ``expectations`` and ``pairs`` (the Actor's harness version 3, framework 0.31.0): the session says what it expects
    of its own changes in ``expectations.json``, and is given the matched runs of the code before the last revision
    and after it side by side (``pairs.md``).

    ``development`` (framework 0.30.0): the session revises, between development runs of a learning cycle, code that
    was frozen and has run since; the one paragraph on the task's history says that, and nothing else differs.
    ``adaptation`` (with ``development``): the package the session is given is a candidate of a new version of the
    shared library, and the role that maintains the library asks for the part of this task to be adapted to it; one
    more paragraph says so and quotes what that role asked. What the declaration takes stays the session's decision.
    """
    if adaptation is not None and not development:
        raise ValueError("an adaptation to a candidate of the library is a revision between development runs")
    if named_starts and (not expectations or adaptation is not None):
        raise ValueError("an expectation names the starts it is about in a revision that says what it expects of its changes, and in no adaptation")
    history = (
        f"""This task has been run before. The code in `{PREVIOUS_DIR}/` is what runs now: it was frozen, and has since run
once from each of {len(earlier_runs)} development starts. What those runs left is below. The runs that count start
from other starts, and at some of them things may stand where they stood in none of those {len(earlier_runs)}."""
        if development
        else f"""This task has been run before: once from each of {len(earlier_runs)} starts, by the code in `{PREVIOUS_DIR}/`,
which was prepared for it without a run and then frozen. What those runs left is below. The runs that count now
start from other starts, and at some of them things stand where they stood in none of those {len(earlier_runs)}."""
    )
    from friday_agent.learning_cycle import DIRECTIONS, MEASURES

    of_pairs = "" if not pairs else (
        "- `pairs.md`: matched runs side by side: the code before the last revision and the code after it, from the same\n"
        "  starts, with the planner's counters and the control steps of each. Made from the public records only.\n"
    )
    if named_starts:
        of_pairs += RETEST_BULLET
    # Version 10: what an expectation at some starts names, and how the host reads it. Before it: the sentence of version 3.
    form_of_starts, read_at_some = "", (
        " An\n"
        "  expectation that applies to some starts is tested only by a pair of runs in which that measure differs: when no\n"
        "  such pair is on record, the condition you name is what remains to be tested."
    )
    if named_starts:
        form_of_starts = f', "starts": with "some_starts", the names\n  of those starts as `{RETEST_FILE}` lists them'
        # The user's answer to the first acceptance (2026-12-09): every start by itself ("preserve the finding for that start and mark the
        # other untested"), `same` as it is ("keep `same` exact and record the actual counts"), and what to expect ("Let the Actor choose
        # a prediction that tests its diagnosis. ... It need not predict identical episode length"). No tolerance is told, since none is applied,
        # and no example of counts: the user's examples are in the host's checks and in no text a role reads ("Keep these examples host-side").
        read_at_some = (
            " An\n"
            "  expectation that names starts is read at each start it names, by the two runs from that start, and at no other\n"
            "  start. At a start it is met when the two runs show the direction, not met when they show otherwise, and untested\n"
            "  when the two runs are not both on record; what is found at one start stands whatever another shows. An\n"
            "  expectation of `same` at some starts names its starts: a start it does not name shows nothing of it. `same` is\n"
            "  exact: a count one more or one less than the count before your change is not the same, and both go on record. An\n"
            '  expectation of `fewer` or `more` at some starts that names none (`"starts": []`) is tested only by a pair of runs\n'
            "  in which that measure differs: when no such pair is on record, the condition you name is what remains to be\n"
            "  tested.\n"
            "  Choose the expectations that test your diagnosis: what your change was made to alter, and what it must leave as\n"
            "  it was. Of a start your change should leave alone you need not predict that the episode keeps its length. Every\n"
            "  run of what you hand over is read in any case for whether the task was completed at its end and for what the\n"
            "  evaluator answers about the two principles, and its record shows each step that ended otherwise than its skill's\n"
            "  declaration predicts; an expectation of `execution_attempts` `same` at that start says that it takes as many attempts\n"
            "  as before."
        )
    said = "" if not fifth else (
        ' Each expectation also carries\n  `"evidence": [the names of the runs of `' + EVIDENCE_DIR + '/` that motivated the change, empty when none did]` and\n'
        '  `"predicts": what a record of the changed code would show that the record before it did not`. They are put on\n'
        "  record before the changed code runs."
    )
    of_expectations = "" if not expectations else f"""
## What you expect of your changes

Write `/work/out/{EXPECTATIONS_FILE}`, one JSON object with two lists:

- `expectations`: for each skill of the declaration that you added or changed, at least one
  `{{"skill": name, "what": what you changed and why, in a sentence, "measure": one of {list(MEASURES)},
  "direction": one of {list(DIRECTIONS)} against the code before your change, "applies": "every_start" or
  "some_starts", "condition": with "some_starts", which starts, in words{form_of_starts}}}`. The host runs the code before your
  change and the code after it from the same starts and puts the measure of the two runs side by side.{read_at_some}{said}
- `questions`: a list of `{{"question": something the records you were given cannot settle, "would_change": what of
  the code the answer would change}}`, empty when the records leave none.

If you leave the code that runs as it is, `expectations` is empty.
"""
    if adaptation is not None:
        asked = "\n".join(f"> {line}" for line in adaptation.strip().splitlines())
        history += f"""

The shared package you are given now is not the one that code was written with: it is a candidate of a new version of
the shared library. The role that maintains the library proposes it and asks that the part of this task be adapted to
it. In its words:

{asked}

The package's own documentation says what it holds now. Which of its skills your declaration takes, and how, stays
yours to decide; the earlier runs were made with the package as it was before."""
        if fifth:
            history += """

What you hand over is a copy of the part of this task. The part that runs now stays as it is, and the same candidate
is connected to the parts of other tasks by sessions like this one. The host records what your copy changes against
the part, function by function. Where a run of the copy is compared with a run of the part from the same start, a
difference can be traced to the candidate only as far as the rest of the part was left as it is: change what the
connection needs, and say in `notes.md` what else you changed and why."""
        if seventh:
            history += f"""

Where your copy connects a component of the package that the part did not (a function of the package that code of
your copy calls, or an entry of its catalog that your declaration registers), say which work of the part's own code
that component does in your copy, and decide what becomes of the code of the part that did that work before:

- Remove what the code of your copy and the records you were given establish is no longer needed.
- Keep what serves a condition the component does not cover, and say which condition: that is a fallback.
- Where you cannot establish whether a function is still needed, keep it and say what you could not establish.

Write this as `/work/out/{ADAPTATION_FILE}`, one JSON object with two lists:

- `takes_over`: for each such component that does work of the part's own code, `{{"component": its name,
  "responsibility": what code of the part did before and the component does in your copy, in a sentence,
  "local_functions": [the functions of the part that did it]}}`. A component the role that maintains the library adds
  or changes, and your copy connects, is always told. A function of the part that only calls the component now is
  not one of `local_functions`, unless it keeps its old way beside the call.
- `local_code`: for each function named in a `local_functions`, and for every function of the part that your copy no
  longer defines, `{{"function": name, "status": "removed", "kept_as_fallback" or "kept_uncertain", "why": how you
  established it, or what you could not establish, in a sentence}}`, and with `kept_as_fallback` also
  `"condition": the condition under which your copy still runs it`.

Both lists are empty when your copy connects nothing the part did not and removes no function. The host checks the
file against your copy and the part: a function told as removed is a function of the part that your copy neither
defines nor names; a function told as kept is defined in your copy; a fallback is still named by code of your copy,
by its declaration or by the package. Whether a function is needed is yours to establish, and the host does not look for code
you could have removed. The file goes, with the host's own record of what your copy changed, to the role that
maintains the library."""
    requirements = "\n".join(f"> {line}" for line in REQUIREMENTS)
    handling = "\n".join(f"> {line}" for line in (REQUIREMENTS_SECOND if task_requirements is None else task_requirements))
    required = f"{requirements}\n\nand, for this task, in the user's words:\n\n{handling}"
    if principles:
        required = _principles(preferences, task_requirements, int(principles))
    elif preferences:
        raise ValueError("a preference of a task follows the quality principles: a text without them has none")
    listed = "\n".join(f"- `{OBSERVATION_DIR}/{name}/`: " + ", ".join(f"`{file}`" for file in files) for name, files in looks.items())
    of_looks = (
        "`observation.md` in each says how its files were made. Nothing was run from these starts, nothing in the files is\n"
        "labelled, and nothing says what is in the way of what."
        if not fifth else
        f"`observation.md` in each says how its files were made. A look that carries the name of a run of `{EVIDENCE_DIR}/` is the\n"
        "start that run began from; nothing was run from the others. Nothing in the files is labelled, and nothing says what\n"
        "is in the way of what."
    )
    judged = "You are not told how a run was judged\n  against the requirements." if not fifth else (
        "How a run met the\n  requirements is told where a session asked, and nowhere else.\n"
        "- `quality.md`: what the host's evaluator answered when a session asked whether a run met one of the user's two\n"
        "  principles; a run and a principle that are not listed were not asked about."
    )
    return f"""## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> {language}

{history}

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

{required}

They hold for every thing in the scene and over the whole episode. Which grasp, which route, whether anything is
moved out of the way, and which skill does it are yours to decide. Nothing here names a place or a remedy.

## The looks at the scene you are given

`{OBSERVATION_DIR}/` holds what the public tools gave at the reset of {len(looks)} starts of this task, before any
action:

{listed}

{of_looks} The runs that count start from other starts: the same
things, at places that differ from start to start as these looks differ among themselves. A program has to find
what it needs in each episode with the public tools.

## What the earlier runs left

- `{PREVIOUS_DIR}/`: what ran then, as it was frozen. `/work/out` holds a copy for you to change: what `/work/out`
  holds when you stop is what is taken, whether you changed it or wrote it anew.
- `{EVIDENCE_DIR}/`: one digest for each of those runs ({", ".join(earlier_runs)}), made from its public record
  only, and `index.md` with one line for each. They restate rows of the records and add no judgement.
- `feedback.md`: whether the task was completed at the end of each run. {judged}
{of_pairs}{of_expectations}
{"" if asking is None else asking + chr(10)}## How what you hand over is used

1. **Static checks.** What you hand over is checked without running any of it: it has to parse, pass the checks the
   executor makes before it runs a program, and read no name that nothing gives. If a check refuses it, you are told
   the refusal as a text about your files and may correct them, in at most {repair_sessions} further session(s).
   Nothing else is told.
2. **Frozen.** What passes is frozen as it is, before it has run from any of the starts that count.
3. **Run.** The one frozen code runs once from each of {runs} starts of this task. During an episode nothing calls
   you or any other model.

An episode has at most {limits["step_budget"]} control steps (the {limits["settle_steps"]} settle steps of the reset
included) and {int(limits["wall_clock_s"])} seconds of wall clock; `api.md` says what the task context tells a
program of the steps that are left. All the sessions of this preparation together may use {allowance_tokens:,}
tokens; a session that reaches that is stopped, and what `/work/out` holds then is what is taken.

`api.md` is the documentation of the public tools as this host gives them to a program, with their signatures. It is
what holds here, also where another text you are given says otherwise.
"""


def friday_text(
    *, common: str, package_files: Sequence[str], examples: Mapping[str, str], notes: Sequence[str], perception: str, harness: int = 1, catalog_sentence: bool = True
) -> str:
    """The task of Friday's preparation session: the frozen package and planner, the earlier tasks as examples, four files.

    ``harness``: the version of the Actor's harness (:data:`ACTOR_HARNESS_VERSIONS`). From version 2 the user's
    sentence (:data:`LIBRARY_SENTENCE`) heads what the session is given; version 1 is the text as it was, to the byte.
    Version 4 is a text of its own (:func:`_friday_text_4`): ``examples`` and ``notes`` are not read, and
    ``catalog_sentence`` says whether the user's sentence on the catalog heads what is given (a new task) or not (a
    revision).
    """
    if harness not in ACTOR_HARNESS_VERSIONS:
        raise ValueError(f"the Actor's harness has the versions {ACTOR_HARNESS_VERSIONS}")
    if harness >= 4:
        return _friday_text_4(common=common, package_files=package_files, perception=perception, catalog_sentence=catalog_sentence, functions=harness >= 7)
    lookup = f"{LIBRARY_SENTENCE}\n\n" if harness >= 2 else ""
    package = ", ".join(f"`{PACKAGE_DIR}/{name}`" for name in package_files)
    tasks = "\n".join(
        f'  - `{EXAMPLES_DIR}/tasks/{name}/`: the robot was told "{told}": `program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json`.'
        for name, told in examples.items()
    )
    noted = ", ".join(f"`{EXAMPLES_DIR}/{name}`" for name in notes)
    return f"""# Preparation of a task that has not been run

{common}
## What you are given

{lookup}- `api.md`: the Python a program may use and its public tools.
- `skill_guide.md`: how a skill model is written, checked and run by the planner, with the bounds of the planner as
  they are. The planner is not yours to change. Section 12 says how a shared package runs with the part of a task.
- `monitor_guide.md`: how a monitor is written and declared, with the limits as they are. {perception}
- `{PACKAGE_DIR}/`: the shared skill package, registered and **frozen**: {package}. It runs as it is. What runs in
  an episode is one source: the package first, your `program.py` after it. You may not change the package, define a
  function under the name of one of its functions, or bind again a name it binds at its top level. Your declaration
  takes a skill of the package by naming it (`skill_guide.md`, section 12); `{PACKAGE_DIR}/README.md` says what the
  package asks of the part of a task.
- `{EXAMPLES_DIR}/`: what was handed over, with this package, for two other tasks of this robot in the same family
  of scenes, and frozen:
{tasks}
  And the notes of the session that handed them over: {noted}. Those two tasks were run many times while they were
  written; this one has not been run.
- `{OBSERVATION_DIR}/`: the one look at the scene (above).

## What you hand over

Write into `/work/out`:

- `program.py`: the part of this task: its facts, its goal, what the shared skills ask of a task, and any skill of
  its own.
- `skill_model.json`: the declaration the planner runs.
- `monitor.py` and `monitor_spec.json`: the monitor of this task. A monitor is what declares an episode complete: it
  judges, during the episode and from the public observations only, whether the task is complete, and asks for
  `declare_done` when its evidence carries `supported`. An episode in which nothing declares ends when the program
  ends or a limit is reached, and its completion is then not declared. A monitor is asked to be right when it
  declares, not to declare. It is called only while the program sends control steps.
- `{NOTES}` (optional, at most 80 lines): what you assumed and could not check without a run.

Whether a skill of the package is used, and when, is for your declaration and the planner to settle from what an
episode shows: nothing here says that this task needs one, and nothing says that it does not.
"""


def _friday_text_4(*, common: str, package_files: Sequence[str], perception: str, catalog_sentence: bool, functions: bool = False) -> str:
    """Version 4 of the text of Friday's preparation session: the catalog, the common file, the neutral examples.

    ``functions`` (version 7, framework 0.40.0): the bullet on the library also says that a file of it may hold
    functions that are no entry of the catalog (:data:`FUNCTIONS_SENTENCE`).
    """
    from friday_agent.common_package import COMMON_FILE

    of_functions = "" if not functions else "\n    " + FUNCTIONS_SENTENCE.format(common=COMMON_FILE)
    lookup = f"{CATALOG_SENTENCE}\n\n" if catalog_sentence else ""
    package = ", ".join(f"`{PACKAGE_DIR}/{name}`" for name in package_files)
    return f"""{TITLE_4}

{common}
## What you are given

{lookup}- `api.md`: the Python a program may use and its public tools, and which of them this host cannot answer.
- `skill_guide.md`: how a skill model is written, checked and run by the planner, with the bounds of the planner as
  they are. The planner is not yours to change. Section 12 says how a shared package runs with the part of a task.
- `monitor_guide.md`: how a monitor is written and declared, with the limits as they are. {perception}
- `{PACKAGE_DIR}/`: what runs with your part, registered and **frozen**:
  {package}.
  What runs in an episode is one source: the sources of the package in the order `{PACKAGE_DIR}/package.json` lists
  them, your `program.py` after them. You may not change the package, define a function under the name of one of
  its functions, or bind again a name it binds at its top level.
  - `{PACKAGE_DIR}/{COMMON_FILE}`: helper functions over the public tools, the same file in every preparation. The
    comment above each function says what it takes and returns. It holds no skill.
  - The other files are the skill library released for this task. `{PACKAGE_DIR}/skill_model.json` is its **skill
    catalog**: the entries of the skills the library shares, which may be none. Your declaration registers an entry
    by naming it (`skill_guide.md`, section 12). `{PACKAGE_DIR}/README.md` is the library's own documentation: what
    it holds, and what a skill of it asks of the part of a task. Where it names a file for a function that
    `{COMMON_FILE}` holds, `{COMMON_FILE}` is where that function is.{of_functions}
- `{EXAMPLES_DIR}/`: `tools.py`, one example for each family of public tools, and `skeleton/`, the four files of a
  hand-over with nothing of a task in them. `{EXAMPLES_DIR}/README.md` says what they are and what they leave to
  you. They are the same in every preparation.
- `{OBSERVATION_DIR}/`: the one look at the scene (above).

## What you hand over

Write into `/work/out`:

- `program.py`: the part of this task: its facts, its goal, its own skills, and what a skill you register from the
  catalog asks of a task.
- `skill_model.json`: the declaration the planner runs.
- `monitor.py` and `monitor_spec.json`: the monitor of this task. A monitor is what declares an episode complete: it
  judges, during the episode and from the public observations only, whether the task is complete, and asks for
  `declare_done` when its evidence carries `supported`. An episode in which nothing declares ends when the program
  ends or a limit is reached, and its completion is then not declared. A monitor is asked to be right when it
  declares, not to declare. It is called only while the program sends control steps.
- `{NOTES}` (optional, at most 80 lines): what you assumed and could not check without a run.

Whether an entry of the catalog is registered, and whether a registered skill is used, is for your declaration and
the planner to settle from what an episode shows: nothing here says that this task needs one, and nothing says that
it does not.
"""


def aspire_text(*, common: str, release: str, files: int) -> str:
    """The task of ASPIRE's preparation session: the tracked files of the pinned release, one program."""
    return f"""# Preparation of a task that has not been run

{common}
## What you are given

- `api.md`: the Python a program may use and its public tools.
- `{RELEASE_DIR}/`: the ASPIRE v1.0 release as it is published, commit `{release}`: its {files} tracked files, unchanged
  (the contents of its git submodules are not part of it and are not here). It holds, among the rest, the release's
  own documentation (`{RELEASE_DIR}/README.md`, `{RELEASE_DIR}/docs/`), its example programs
  (`{RELEASE_DIR}/examples/`), and the instructions and skill documents it gives its coding agent
  (`{RELEASE_DIR}/AGENTS.md`, `{RELEASE_DIR}/.claude/skills/`, `{RELEASE_DIR}/.agents/skills/`). Use them as that
  agent would, as far as they apply to a session that cannot run anything: the release's examples were run while
  they were written; this task has not been run.
- `{OBSERVATION_DIR}/`: the one look at the scene (above).

## What you hand over

Write into `/work/out`:

- `program.py`: one program for this task, in the form the release's programs have: it is run once in an episode,
  with the public tools of `api.md` in scope, and ends by binding `result`.
- `{NOTES}` (optional, at most 80 lines): what you assumed and could not check without a run.

An episode ends when the program ends or a limit is reached. Nothing declares completion for a program of this
form; whether the task is complete at the end is judged by the benchmark's own criterion.
"""


def retest_text(starts: Mapping[str, Sequence[str]]) -> str:
    """``retest.md`` (version 10 of the Actor's harness, framework 0.47.0): the starts a revision is run from again, by name.

    ``starts``: the name of each start, as ``pairs.md`` gives it, to the names of the runs of ``evidence/`` that began
    from it; none for a start the session is given the look at (``observation/<name>/``) and no run from. The host
    lists the starts by the rule it plans the runs of the hand-over by, and no start the session was given nothing
    from. Nothing in the file says what a run showed.
    """
    lines = [
        "# The starts your change is run from", "",
        "When what you hand over changes the code that runs, the host runs it once from each start below, and the code before",
        "your change from the same start where no run of it is on record. The two runs from a start are the matched runs of",
        f"that start: the host reads what you expect of your change (`{EXPECTATIONS_FILE}`) by them, and a later session is given",
        "them side by side in `pairs.md`, the start under the name it has here.", "",
    ]
    if not starts:
        return "\n".join([*lines, "No start you were given a run from or a look at is one your change is run from: an expectation can name no start.", ""])
    lines += [f"| start | runs of `{EVIDENCE_DIR}/` that began from it |", "|---|---|"]
    for start in sorted(starts):
        runs = ", ".join(f"`{run}`" for run in starts[start]) or f"none of those you are given; `{OBSERVATION_DIR}/{start}/` is the look at it"
        lines.append(f"| `{start}` | {runs} |")
    lines += ["", 'An expectation at `some_starts` names its starts by these names (`"starts"`). Only starts you were given a run from or a',
              "look at are listed, and a start that is not listed cannot be named.", ""]
    return "\n".join(lines)


def retest_given(second: Mapping[str, Any] | None, *, actor_harness: int, method: str) -> str | None:
    """The text of ``retest.md`` for a second preparation, or None where the session is given none; what does not go together is refused.

    ``second["retest"]``: what :func:`retest_text` takes. It goes with a revision of version 10 of the Actor's
    harness that says what it expects of its changes, and with no adaptation: the host reads no expectation of an
    adaptation. A run it names is a run of ``second["evidence"]``; a start without one is the name of a look.
    """
    listed = None if second is None else second.get("retest")
    if listed is None:
        return None
    if actor_harness < 10 or method != "friday" or second.get("adaptation") is not None or not second.get("expectations"):
        raise ValueError("the starts its change is run from are told to a revision of version 10 of the Actor's harness, which says what it expects of its changes, and to no other session")
    given, looks = set(second["evidence"]), set(second.get("looks") or ())
    for start, runs in listed.items():
        if not isinstance(runs, (list, tuple)) or not set(runs) <= given or (not runs and start not in looks):
            raise ValueError(f"`{RETEST_FILE}` lists the start `{start}` with a run the session is given, or as the name of a look it is given")
    return retest_text({str(start): [str(run) for run in runs] for start, runs in listed.items()})


def as_second(text: str, *, runs_before: int) -> str:
    """A method's own text for a second preparation: the sentences that say the task has not run say what holds now."""
    changes = (
        ("# Preparation of a task that has not been run", "# A second preparation of a task"),
        (TITLE_4 + "\n", "# A second preparation of a task\n"),  # version 4's title, which says nothing of earlier runs
        (f"- `{OBSERVATION_DIR}/`: the one look at the scene (above).", f"- `{OBSERVATION_DIR}/`: the looks at the scene (above).\n- `{PREVIOUS_DIR}/`, `{EVIDENCE_DIR}/`, `feedback.md`: what the earlier runs left (above)."),
        ("Write into `/work/out`:", "`/work/out` holds a copy of what ran before. Change it or write it anew; what it holds when you stop is taken:"),
        ("written; this one has not been run.", f"written; this one has been run {runs_before} times, by what is in `{PREVIOUS_DIR}/`."),
        ("they were written; this task has not been run.", f"they were written; this task has been run {runs_before} times, by what is in `{PREVIOUS_DIR}/`."),
    )
    for old, new in changes:
        text = text.replace(old, new)
    if "has not been run" in text:
        raise ValueError("the text of a second preparation still says the task has not been run")
    return text


def actor_harness(version: int) -> dict[str, Any]:
    """The record of one version of the Actor's harness: its texts, with digests of the task texts on stand-in values.

    A sentence changed in a text changes the digest; the values a session is given (its task, its limits, its files)
    do not. Kept with the frozen harness of a learning cycle (:func:`friday_agent.learning_cycle.harness_record`).
    """
    if version not in ACTOR_HARNESS_VERSIONS:
        raise ValueError(f"the Actor's harness has the versions {ACTOR_HARNESS_VERSIONS}")
    limits = {"step_budget": 0, "settle_steps": 0, "wall_clock_s": 0.0}
    values = {"language": "<instruction>", "limits": limits, "runs": 0, "allowance_tokens": 0, "repair_sessions": 0}
    # Version 4 tells the quality principles and the task's preference: a stand-in holds the place of the preference,
    # so that the sentences around it count.
    own: dict[str, Any] = {"principles": PRINCIPLES_OF_HARNESS[version], "preferences": ("<preference>",)} if version >= 4 else {}
    fifth: dict[str, Any] = {}
    if version >= 5:
        from friday_agent import quality_feedback

        own["asking"] = quality_feedback.request_text(runs="<runs>", next_runs="<next>", limit=0)
        fifth = {"fifth": True}
    if version >= 7:
        fifth["seventh"] = True
    if version >= 8:
        from friday_agent import quality_feedback

        own["asking"] = quality_feedback.by_rule_text()
    new_task = friday_text(
        common=common_text(observation=("<file>",), guarantee=version >= 4, **values, **own), package_files=("<file>",), examples={"<task>": "<instruction>"}, notes=("<notes>",),
        perception="<perception>", harness=version,
    )
    def revised(**more: Any) -> str:
        return as_second(
            friday_text(
                common=(sixth_text if version >= 6 else str)(second_text(looks={"<look>": ("<file>",)}, earlier_runs=("<run>",), development=version >= 2, expectations=version >= 3, pairs=version >= 3, **more, **values, **own, **fifth)),
                package_files=("<file>",), examples={"<task>": "<instruction>"}, notes=("<notes>",), perception="<perception>", harness=version if version >= 4 else 1,
                catalog_sentence=False,
            ),
            runs_before=1,
        )

    digest = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()  # noqa: E731
    if version >= 8:
        # Version 8: the texts as a session of each kind reads them, on stand-in numbers.
        seventh_revised = revised

        def revised(**more: Any) -> str:  # noqa: F811 - the same texts, with what version 8 changes
            adaptation = "adaptation" in more
            return eighth_text(seventh_revised(**more), pilot={"phase": "first", "revision": 0, "revisions": 0, "diagnosis": not adaptation, "library_scope": True, "reuse": True}, second=True, adaptation=adaptation)

        new_task = eighth_text(new_task, pilot={"phase": "first", "revision": 0, "revisions": 0, "library_scope": True, "reuse": True}, second=False, adaptation=False)
    if version >= 11:
        # Version 11: the text of a new task says where the draft is; no other text changes.
        from friday_agent import actor_start

        new_task = actor_start.text(new_task)
    # Version 10: a revision names the starts an expectation is about; an adaptation is told what version 9 tells it.
    named: dict[str, Any] = {"named_starts": True} if version >= 10 else {}
    told = {
        "version": version,
        "system": {"new_task": SYSTEM_4_NEW_TASK if version >= 4 else SYSTEM["friday"], "revision": SYSTEM_SECOND["friday"]},
        "prompt": PROMPT,
        "library_sentence": LIBRARY_SENTENCE if 2 <= version <= 3 else None,
        "new_task_text_sha256": digest(new_task),
        "revision_text_sha256": digest(revised(**named)),
        "hands_over": list(FRIDAY_OUT),
    }
    if version >= 2:
        told["adaptation_text_sha256"] = digest(revised(adaptation="<what the Curator asked>"))
    if version >= 4:
        from friday_agent import neutral_materials

        told["catalog_sentence"] = CATALOG_SENTENCE
        told["neutral_materials"] = neutral_materials.record(NEUTRAL_OF_HARNESS[version])
        from friday_agent import quality_principles

        told["guarantee"] = GUARANTEE
        told["quality_principles"] = quality_principles.record(PRINCIPLES_OF_HARNESS[version])
    if version >= 5:
        from friday_agent import quality_feedback

        told["quality_feedback"] = {"request_file": quality_feedback.REQUESTS_FILE, "answers_file": quality_feedback.ANSWERS_FILE, "answers": list(quality_feedback.ANSWERS)}
    if version >= 7:
        from friday_agent.adapter_record import LOCAL_STATUSES
        from friday_agent.common_package import COMMON_FILE

        told["functions_sentence"] = FUNCTIONS_SENTENCE.format(common=COMMON_FILE)
        told["adaptation_record"] = {"file": ADAPTATION_FILE, "statuses": list(LOCAL_STATUSES)}
    if version >= 8:
        told["challenge_revision_text_sha256"] = digest(eighth_text(seventh_revised(**named), pilot={"phase": "challenge", "revision": 0, "revisions": 0, "library_scope": True, "reuse": True}, second=True, adaptation=False))
        told["reuse_record"] = {"file": REUSE_FILE, "bullet_sha256": digest(REUSE_BULLET)}
        told["diagnosis"] = {"file": DIAGNOSIS_FILE, "text_sha256": digest(diagnosis_text())}
        told["library_scope_file"] = LIBRARY_SCOPE_FILE
        told["answers_about_quality"] = "by rule, for every development run a session is given"
    if version >= 9:
        from friday_agent import cycle_five, cycle_three

        told["comparable"] = {"file": cycle_five.COMPARABLE_FILE, "directory": cycle_five.COMPARABLE_DIR,
                              "bullet_sha256": digest(cycle_five.actor_comparable(evidence=EVIDENCE_DIR, previous=PREVIOUS_DIR, trajectories=cycle_three.TRAJECTORIES_DIR)),
                              "given": "only where the host has two runs of equal quality from the same start and scene, one of them by other frozen code"}
        # Framework 0.45.0 (PROJECT.md D115): the host's record of the calls into the functions of the library, for the runs a session is handed.
        told["shared_calls"] = {"file": cycle_five.CALLS_FILE, "bullet_sha256": digest(cycle_five.actor_calls(evidence=EVIDENCE_DIR)), "given_to": ["a revision", "an adaptation"]}
    if version >= 11:
        from friday_agent import actor_start

        told["draft"] = {**actor_start.draft_record(NEUTRAL_OF_HARNESS[version]), "told_sha256": digest(actor_start.DRAFT_TOLD), "told_after_a_refusal_sha256": digest(actor_start.DRAFT_TOLD_AFTER_A_REFUSAL)}
    if version >= 10:
        from friday_agent.learning_cycle import UNTESTED, UNVERIFIED

        # Framework 0.47.0: the file that names the starts a revision is run from again (on stand-in names: a start with a run, and one the
        # session has the look at alone), and the word of the host's rule for an expectation that names a start without matched runs.
        # Also the words one start of an expectation is read by, that the two values are compared as they are, and what becomes of a
        # prediction the matched runs do not show or could not test.
        told["named_starts"] = {"file": RETEST_FILE, "given_to": ["a revision"], "unverified": UNVERIFIED,
                                "file_text_sha256": digest(retest_text({"<start>": ["<run>"], "<look>": []})),
                                "at_a_start": ["as_expected", "not_as_expected", UNTESTED], "tolerance": None,
                                "a_prediction_the_runs_do_not_show_or_could_not_test": "reported to the session that reviews the result; no trigger, no question, no run"}
    return told


# ------------------------------------------------------------------------------- the one look
def _matrix(position: Sequence[float], quaternion_wxyz: Sequence[float]) -> np.ndarray:
    w, x, y, z = (float(value) for value in quaternion_wxyz)
    rotation = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    transform = np.eye(4)
    transform[:3, :3], transform[:3, 3] = rotation, np.asarray(position, dtype=np.float64)
    return transform


def height_grid(depth_m: np.ndarray, intrinsics: np.ndarray, camera_to_base: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, int]]:
    """The highest point of each cell of the table's window, from one depth frame (what `mask_to_point_cloud` does for every pixel).

    Returns the grid (NaN where no pixel has its point), the x of the middle of each row, the y of the middle of
    each column, and the counts told in the description.
    """
    rows, columns = np.nonzero(np.isfinite(depth_m) & (depth_m > 0.0))
    depths = depth_m[rows, columns]
    camera = np.column_stack(((columns - intrinsics[0, 2]) * depths / intrinsics[0, 0], (rows - intrinsics[1, 2]) * depths / intrinsics[1, 1], depths))
    points = camera @ camera_to_base[:3, :3].T + camera_to_base[:3, 3]
    lower, upper = np.array(GRID_LOWER), np.array(GRID_UPPER)
    kept = points[np.all((points >= lower) & (points <= upper), axis=1)]
    shape = (int(np.ceil((upper[0] - lower[0]) / GRID_CELL)), int(np.ceil((upper[1] - lower[1]) / GRID_CELL)))
    grid = np.full(shape, np.nan)
    index = np.minimum(((kept[:, :2] - lower[:2]) / GRID_CELL).astype(int), np.array(shape) - 1)
    for (row, column), height in zip(index, kept[:, 2], strict=True):
        if np.isnan(grid[row, column]) or height > grid[row, column]:
            grid[row, column] = height
    xs = lower[0] + (np.arange(shape[0]) + 0.5) * GRID_CELL
    ys = lower[1] + (np.arange(shape[1]) + 0.5) * GRID_CELL
    return grid, xs, ys, {"pixels": int(len(depths)), "points_in_window": int(len(kept)), "cells": int(grid.size), "cells_with_a_point": int(np.sum(~np.isnan(grid)))}


def write_observation(public_dir: Path | str, target: Path | str) -> list[str]:
    """Write the reset of a public record as files a session without array tools can read. Returns their names.

    Only the reset row is read: the observation the public tools give before the first action. No later row, no
    action, nothing of the host's record.
    """
    from PIL import Image

    public_dir, target = Path(public_dir), Path(target)
    reset = next(row for row in read_rows(public_dir, PUBLIC_RECORD) if row["record"] == "reset")
    observation = reset["observation"]
    target.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    told: list[str] = []
    for camera in sorted(observation["cameras"]):
        frame = observation["cameras"][camera]
        rgb = np.asarray(restore(public_dir, frame["rgb"]))
        Image.fromarray(rgb).save(target / f"{camera}.png")
        names.append(f"{camera}.png")
        told.append(f"- `{camera}.png`: the colour frame of `get_observation().cameras[\"{camera}\"]`, {rgb.shape[0]} x {rgb.shape[1]} pixels.")
    frame = observation["cameras"]["agentview"]
    depth = np.asarray(restore(public_dir, frame["depth_m"]), dtype=np.float64)
    intrinsics = np.asarray(restore(public_dir, frame["intrinsics"]), dtype=np.float64)
    pose = frame["camera_pose"]
    position = np.asarray(restore(public_dir, pose["position"]), dtype=np.float64)
    quaternion = np.asarray(restore(public_dir, pose["quaternion_wxyz"]), dtype=np.float64)
    grid, xs, ys, counts = height_grid(depth, intrinsics, _matrix(position, quaternion))
    with open(target / "heightmap.csv", "w", encoding="utf-8") as stream:
        stream.write("x\\y," + ",".join(f"{y:.4f}" for y in ys) + "\n")
        for x, row in zip(xs, grid, strict=True):
            stream.write(f"{x:.4f}," + ",".join("" if np.isnan(value) else str(int(round(value * 1000))) for value in row) + "\n")
    scale = 8
    shade = np.clip((np.nan_to_num(grid, nan=0.0) + 0.05) / 0.35, 0.0, 1.0)
    picture = np.stack([np.uint8(shade * 255)] * 3, axis=-1)
    picture[np.isnan(grid)] = (255, 0, 0)
    Image.fromarray(np.kron(picture, np.ones((scale, scale, 1), dtype=np.uint8))).save(target / "heightmap.png")
    names += ["heightmap.csv", "heightmap.png"]
    robot = observation["robot_state"]
    state = {
        "end_effector_position": [round(float(value), 4) for value in np.asarray(restore(public_dir, robot["end_effector_poses"]["primary"]["position"]))],
        "end_effector_quaternion_wxyz": [round(float(value), 4) for value in np.asarray(restore(public_dir, robot["end_effector_poses"]["primary"]["quaternion_wxyz"]))],
        "joint_positions": [round(float(value), 4) for value in np.asarray(restore(public_dir, robot["joint_positions"]["primary"]))],
        "gripper_position": round(float(robot["gripper_positions"]["primary"]), 4),
        "base_frame": robot["base_frame"],
    }
    (target / "robot_state.json").write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
    names.append("robot_state.json")
    finite = depth[np.isfinite(depth) & (depth > 0.0)]
    text = f"""# One look at the scene of this task, at the reset of one start

Made on the host's CPU from the reset of a public record, with what two public tools give and nothing else. No
action had been taken; nothing is labelled, classified or thresholded here.

{chr(10).join(told)}
- `robot_state.json`: `get_robot_state()` at the reset: the hand (end effector) in `{state["base_frame"]}`, the
  joints of the arm, how far the gripper is open.
- `heightmap.csv`, `heightmap.png`: the depth frame of `agentview` ({depth.shape[0]} x {depth.shape[1]} pixels in
  metres, smallest {finite.min():.3f}, largest {finite.max():.3f}; focal length {intrinsics[0, 0]:.1f} pixels; the
  camera at [{position[0]:.3f}, {position[1]:.3f}, {position[2]:.3f}] in the robot's frame) as points in the robot's
  frame, one for each pixel, as `mask_to_point_cloud(depth > 0, "agentview")` gives them: {counts["pixels"]} points,
  {counts["points_in_window"]} of them inside x {GRID_LOWER[0]} to {GRID_UPPER[0]}, y {GRID_LOWER[1]} to
  {GRID_UPPER[1]}, z {GRID_LOWER[2]} to {GRID_UPPER[2]} m. Those are binned on x and y in cells of {GRID_CELL} m;
  each cell keeps its highest point. {counts["cells_with_a_point"]} of the {counts["cells"]} cells hold a point.
  - The CSV: the first row gives the y of the middle of each column, the first column the x of the middle of each
    row; a value is the highest point of the cell in millimetres; an empty value is a cell without a point.
  - The PNG: the same grid, {scale} pixels to a cell. Rows run along x (the row nearest the robot at the top),
    columns along y (the smallest y at the left). Brightness is the height, from -0.05 m (black) to 0.30 m and
    above (white). A cell without a point is red: no pixel of this frame had its point there, for whatever reason.
"""
    (target / "observation.md").write_text(text, encoding="utf-8")
    return ["observation.md", *names]


# ------------------------------------------------------------------------------- the workspaces
def release_files(repository: Path | str, commit: str, target: Path | str) -> dict[str, Any]:
    """Unpack the tracked files of ``commit`` into ``target``: the release as published, not the working tree."""
    repository, target = Path(repository), Path(target)
    resolved = subprocess.run(["git", "-C", str(repository), "rev-parse", commit], capture_output=True, text=True, check=True).stdout.strip()
    archive = subprocess.run(["git", "-C", str(repository), "archive", "--format=tar", resolved], capture_output=True, check=True).stdout
    target.mkdir(parents=True, exist_ok=False)
    packed = target.parent / f".{target.name}.tar"
    packed.write_bytes(archive)
    with tarfile.open(packed) as tar:
        tar.extractall(target, filter="data")
    packed.unlink()
    files = sorted(path for path in target.rglob("*") if path.is_file())
    return {"commit": resolved, "files": len(files), "bytes": sum(path.stat().st_size for path in files), "archive_sha256": hashlib.sha256(archive).hexdigest()}


def _listed(workspace: Path) -> list[dict[str, Any]]:
    return [
        {"path": str(path.relative_to(workspace)), "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in sorted(workspace.rglob("*"))
        if path.is_file() and "out" not in path.relative_to(workspace).parts[:1]
    ]


def _private(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=1, sort_keys=True)
        stream.write("\n")


def with_availability(api_text: str, unavailable: Mapping[str, Sequence[str]], *, tool_names: Sequence[str]) -> str:
    """``api.md`` with what this host cannot answer said at the head of its tools (framework 0.32.0).

    The user's revision of 2026-11-27 (PROJECT.md D76): "State in the common API guide that the grasp-proposal
    service is unavailable on this host. Every arm should know which tools it can actually call." ``unavailable``
    is the host's registration: why, in words, to the tools it holds for. Nothing is added when it is empty.
    """
    if not unavailable:
        return api_text
    unknown = sorted(name for names in unavailable.values() for name in names if name not in tool_names)
    if unknown:
        raise ValueError("tools named as unavailable are no public tools: " + ", ".join(unknown))
    if api_text.count(TOOLS_HEADING) != 1:
        raise ValueError("the documentation has no one heading `# Public tools of a program`")
    lines = "".join("- " + ", ".join(f"`{name}`" for name in names) + f": {why}.\n" for why, names in unavailable.items())
    said = "\nEvery tool listed below can be called on this host, except these, which answer nothing here:\n\n" + lines
    return api_text.replace(TOOLS_HEADING, TOOLS_HEADING + said)


def prepare(
    *,
    method: str,
    workspace: Path | str,
    session_dir: Path | str,
    session: str,
    language: str,
    limits: Mapping[str, Any],
    api_text: str,
    tool_names: Sequence[str],
    observation_from: Path | str,
    runs: int,
    allowance_tokens: int,
    repair_sessions: int,
    plan: str,
    friday: Mapping[str, Any] | None = None,
    aspire: Mapping[str, Any] | None = None,
    refusals: Sequence[str] = (),
    previous_out: Path | str | None = None,
    second: Mapping[str, Any] | None = None,
    actor_harness: int = 1,
    native_starts: bool = True,
    task_requirements: Sequence[str] = (),
    unavailable_tools: Mapping[str, Sequence[str]] | None = None,
    preferences: Sequence[str] = (),
    quality_requests: int | None = None,
    quality_answers: str | None = None,
    trajectory_cache: Path | str | None = None,
    pilot: Mapping[str, Any] | None = None,
    starter: int | None = None,
) -> dict[str, Any]:
    """Write the workspace of one preparation session and the host's record of what it was handed.

    ``starter`` (version 11 of the Actor's harness, framework 0.54.0; :mod:`friday_agent.actor_start`): the version
    of the operator's starter a registration names, given to the session that prepares a task and to the session
    that corrects its refused hand-over, in ``starter/`` of the workspace. It is no part of the package.

    ``pilot`` (version 8 of the Actor's harness, framework 0.41.0; :func:`eighth_text`): the phase of the session, which
    revision of how many it is, whether it writes its diagnosis before the last revision, and, as ``library_scope``,
    the text of `library_scope.md` (the host's record of where each entry of the library has run), when there is one.

    ``trajectory_cache`` (version 6 of the Actor's harness, framework 0.37.0): the host's directory of exported public
    records (:func:`friday_agent.cycle_three.export_runs`), from which a second preparation is given the whole record
    of each run of ``evidence/`` under the name the run is handed by (``second["records"]``: that name to the run's).

    ``quality_requests`` and ``quality_answers`` (version 5 of the Actor's harness, framework 0.33.0): how many
    requests about quality a hand-over may make, which the text says with the form of a request
    (:mod:`friday_agent.quality_feedback`), and, for a second preparation, the text of ``quality.md``: the answers on
    record about the runs the session is given.

    ``preferences`` (version 4 of the Actor's harness, the user's decision of 2026-11-27 16:00): the short preferences
    of this task. Friday's text of version 4 holds the public quality principles every role is given
    (:mod:`friday_agent.quality_principles`) and after them these; it is given no requirement line of a task's own.

    ``unavailable_tools`` (framework 0.32.0): the host's registration of the public tools it cannot answer, why to
    the tools (:func:`with_availability`); said in ``api.md`` and kept in the record.

    ``task_requirements`` (framework 0.32.0): what the user asked of this task besides the standing requirements, in
    the user's words. For a second preparation, none given means the first learning task's sentences, as before.
    With version 4 of the Actor's harness ``friday`` carries ``neutral: True``: the neutral examples are written
    into the workspace in the place of the earlier tasks and the notes of their session (``examples`` and
    ``example_tasks`` are then not read).

    ``actor_harness`` (framework 0.30.0) is the version of the Actor's harness Friday's text is written in, kept in
    the record; ``native_starts`` is passed to :func:`common_text`. ``second`` may carry ``development: True``: a
    revision between development runs of a learning cycle (:func:`second_text`), and with it ``adaptation``: what
    the role that maintains the library asked of the part, when the package given is a candidate of a new version.

    ``friday``: ``package_dir`` (the registered package), ``package`` (its entry of a hand-over record), ``examples``
    (the frozen hand-over the examples are copied from), ``example_tasks`` (name to instruction), ``guides``
    (``skill_guide`` and ``monitor_guide`` as texts), ``perception`` (one sentence on the monitors' limits).
    ``aspire``: ``repository`` and ``commit``. ``refusals`` and ``previous_out`` make it a session that corrects
    what a static check refused: the files handed over before are in ``out`` again, and the refusals are told.
    ``second`` makes it a second preparation, after the method's earlier hand-over has run: ``looks`` (name to the
    public record of a look-only reset), ``previous`` (the directory of that earlier hand-over), ``evidence`` (name
    to the public record of one of its runs) and ``feedback`` (name to whether the task was completed at the end).
    ``observation_from`` is not read then.
    """
    if method not in METHODS:
        raise ValueError(f"a preparation is of one of {METHODS}")
    workspace, session_dir = Path(workspace), Path(session_dir)
    workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
    (workspace / "out").mkdir(mode=0o700)
    # Version 4: the requirements are the quality principles every role is given, and the task's preferences after
    # them, in a preparation and in a revision alike and for every task.
    fourth = actor_harness >= 4 and method == "friday"
    fifth = actor_harness >= 5 and method == "friday"
    sixth = actor_harness >= 6 and method == "friday" and second is not None
    seventh = actor_harness >= 7 and method == "friday"
    eighth = actor_harness >= 8 and method == "friday"
    if fifth != (quality_requests is not None) or (quality_answers is not None and not fifth):
        raise ValueError("version 5 of the Actor's harness, and no other, says how many requests about quality a hand-over may make")
    if eighth != (pilot is not None):
        raise ValueError("version 8 of the Actor's harness, and no other, is told the phase of its session and which revision it is (`pilot`)")
    principles: bool | int = PRINCIPLES_OF_HARNESS[actor_harness] if fourth else False
    asking = None
    if fifth:
        from friday_agent import quality_feedback

        asking = quality_feedback.request_text(
            runs="none yet: no run of this task is on record" if second is None else f"those of `{EVIDENCE_DIR}/`",
            next_runs="the runs the host makes with what you hand over, until a later session of your role is opened", limit=int(quality_requests),
        )
    if eighth:
        # Version 8: the evaluator answers about both principles for every development run, without a request.
        if int(quality_requests) != 0:
            raise ValueError("version 8 of the Actor's harness is told the answers about quality by rule: a hand-over makes no request (`quality_requests` 0)")
        asking = quality_feedback.by_rule_text()
    if fourth and task_requirements:
        raise ValueError("version 4 of the Actor's harness tells the quality principles and the task's preferences: it is given no requirement line of a task's own")
    if preferences and not fourth:
        raise ValueError("the preferences of a task go with version 4 of the Actor's harness")
    preferences = tuple(preferences)
    if second is None:
        observation = write_observation(observation_from, workspace / OBSERVATION_DIR)
        common = common_text(
            language=language, limits=limits, observation=observation, runs=runs, allowance_tokens=allowance_tokens, repair_sessions=repair_sessions,
            native_starts=native_starts,
            task_requirements=tuple(task_requirements),
            guarantee=fourth,
            principles=principles,
            preferences=preferences,
            asking=asking,
        )
    else:
        from friday_agent.evidence import write_digests

        (workspace / OBSERVATION_DIR).mkdir()
        looks = {name: write_observation(source, workspace / OBSERVATION_DIR / name) for name, source in second["looks"].items()}
        # Version 10 (framework 0.47.0): a revision is told by name the starts its change is run from again, before it says what it expects.
        retest = retest_given(second, actor_harness=actor_harness, method=method)
        if retest is None and actor_harness >= 10 and method == "friday" and second.get("expectations") and second.get("adaptation") is None:
            raise ValueError(f"a revision of version 10 of the Actor's harness is told the starts its change is run from (`retest`, written as `{RETEST_FILE}`)")
        common = second_text(
            language=language,
            limits=limits,
            looks=looks,
            earlier_runs=list(second["evidence"]),
            runs=runs,
            allowance_tokens=allowance_tokens,
            repair_sessions=repair_sessions,
            development=bool(second.get("development")),
            adaptation=second.get("adaptation"),
            expectations=bool(second.get("expectations")),
            pairs=second.get("pairs") is not None,
            task_requirements=tuple(task_requirements) or None,
            principles=principles,
            preferences=preferences,
            asking=asking,
            fifth=fifth,
            seventh=seventh,
            named_starts=retest is not None,
        )
        if retest is not None:
            (workspace / RETEST_FILE).write_text(retest, encoding="utf-8")
        if sixth:
            from friday_agent import cycle_three

            if not second.get("expectations") or trajectory_cache is None or "records" not in second:
                raise ValueError("version 6 of the Actor's harness gives a revision the exported records of its runs and asks for its expectations")
            common = sixth_text(common)
            cycle_three.give_runs(dict(second["records"]), trajectory_cache, workspace / cycle_three.TRAJECTORIES_DIR)
        if fifth:
            (workspace / quality_feedback.ANSWERS_FILE).write_text(quality_answers if quality_answers is not None else quality_feedback.answers_text(()), encoding="utf-8")
        if second.get("pairs") is not None:
            (workspace / "pairs.md").write_text(second["pairs"], encoding="utf-8")
        (workspace / PREVIOUS_DIR).mkdir()
        for path in sorted(Path(second["previous"]).iterdir()):
            if path.is_file() and path.name != "quality_requests.json":  # what an earlier session asked of the host is no part of what ran
                shutil.copyfile(path, workspace / PREVIOUS_DIR / path.name)
                # What an earlier session expected of its changes is for reading: this session says what it expects of its own.
                # The same holds for what an earlier adaptation said its copy took over (version 7).
                if not refusals and not (second.get("expectations") and path.name == EXPECTATIONS_FILE) and not (seventh and path.name == ADAPTATION_FILE):
                    shutil.copyfile(path, workspace / "out" / path.name)
        (workspace / EVIDENCE_DIR).mkdir()
        write_digests(workspace / EVIDENCE_DIR, dict(second["evidence"]))
        (workspace / "feedback.md").write_text(
            "# What you are told of the earlier runs besides their records\n\n"
            # Framework 0.43.3: what the host says of one run beside that (`--run-note`): which run called for this revision, and
            # which is an earlier run of the same code from the same start. Without a note the line is what it always was.
            + "".join(f"- Run {name}: at its end the task was {'completed' if done else 'not completed'}." + (f" {second['notes'][name]}" if name in (second.get("notes") or {}) else "") + "\n" for name, done in second["feedback"].items()),
            encoding="utf-8",
        )
    (workspace / "api.md").write_text(with_availability(api_text, unavailable_tools or {}, tool_names=tool_names), encoding="utf-8")
    told: dict[str, Any] = {
        "session": session,
        "scope": ("independent_preparation_without_target_task_feedback" if fourth else "preparation_of_a_task_that_has_not_run")
        if second is None
        else "revision_between_development_runs_of_a_learning_cycle"
        if second.get("development") and second.get("adaptation") is None
        else "adaptation_of_a_task_part_to_a_candidate_of_the_library"
        if second.get("development")
        else "second_preparation_after_the_methods_earlier_hand_over_ran",
        "method": method,
        "plan": plan,
        "tool_names": list(tool_names),
        "learning_records": [],
        "requirements": [
            {"source": "user", "text": text}
            for text in (
                (*_principle_lines(int(principles)), *preferences) if fourth
                else (*REQUIREMENTS, *task_requirements) if second is None
                else (*REQUIREMENTS, *(task_requirements or REQUIREMENTS_SECOND))
            )
        ],
        "language": language,
        "limits": dict(limits),
        "runs": runs,
        "allowance_tokens": allowance_tokens,
        "repair_sessions": repair_sessions,
        "session_prompts": {"system": SYSTEM_4_NEW_TASK if fourth and second is None else (SYSTEM if second is None else SYSTEM_SECOND)[method], "prompt": PROMPT},
        "tools_unavailable_on_this_host": {why: list(names) for why, names in (unavailable_tools or {}).items()},
        "quality_principles": _principles_record(int(principles)) if fourth else None,
        "preferences": list(preferences),
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "time": time.time(),
    }
    if method == "friday":
        if friday is None:
            raise ValueError("Friday's preparation names its package, its examples and its guides")
        neutral = bool(friday.get("neutral"))
        if neutral and actor_harness < 4:
            raise ValueError("the neutral examples are given with version 4 of the Actor's harness")
        if actor_harness >= 4 and not neutral:
            raise ValueError("version 4 of the Actor's harness gives the neutral examples: `neutral` is not set")
        package_dir = Path(friday["package_dir"])
        package_files = [name for name in ("README.md", *friday["package"]["files"], "skill_model.json", "package.json") if (package_dir / name).is_file()]
        (workspace / PACKAGE_DIR).mkdir()
        for name in package_files:
            shutil.copyfile(package_dir / name, workspace / PACKAGE_DIR / name)
        notes = []
        if neutral:
            from friday_agent import neutral_materials

            neutral_materials.write(workspace / EXAMPLES_DIR, NEUTRAL_OF_HARNESS[actor_harness])
            told["neutral_materials"] = neutral_materials.record(NEUTRAL_OF_HARNESS[actor_harness])
        else:
            examples = Path(friday["examples"])
            for name in sorted(friday["example_tasks"]):
                shutil.copytree(examples / "tasks" / name, workspace / EXAMPLES_DIR / "tasks" / name)
            for path in sorted(examples.glob("*.md")):
                shutil.copyfile(path, workspace / EXAMPLES_DIR / path.name)
                notes.append(path.name)
        (workspace / "skill_guide.md").write_text(friday["guides"]["skill_guide"], encoding="utf-8")
        (workspace / "monitor_guide.md").write_text(friday["guides"]["monitor_guide"], encoding="utf-8")
        text = friday_text(
            common=common, package_files=package_files, examples={} if neutral else friday["example_tasks"], notes=notes, perception=friday["perception"],
            # The sentence on the library belongs to the preparation of a new task only (framework 0.31.0: a revision is
            # written without it whatever the version of the harness; 0.30.0 needed version 1 named for that). Version 4
            # is a text of its own, for a new task and for a revision.
            harness=actor_harness if second is None or actor_harness >= 4 else 1,
            catalog_sentence=second is None,
        )
        told.update(package=dict(friday["package"]), monitor_required=True, skill_model=True, hands_over=list(FRIDAY_OUT), actor_harness_version=actor_harness)
        if not native_starts:
            told["native_starts"] = False
    else:
        if aspire is None:
            raise ValueError("ASPIRE's preparation names the repository and the commit of the release")
        release = release_files(aspire["repository"], aspire["commit"], workspace / RELEASE_DIR)
        text = aspire_text(common=common, release=release["commit"][:7], files=release["files"])
        told.update(release=release, monitor_required=False, skill_model=False, hands_over=list(ASPIRE_OUT))
    if second is not None:
        text = as_second(text, runs_before=len(second["evidence"]))
    comparable = None if second is None else second.get("comparable")
    if comparable is not None:
        # Version 9 (framework 0.43.0): runs of other frozen code from the same start and scene, side by side with the session's own.
        from friday_agent import cycle_five, cycle_three

        if actor_harness < 9 or method != "friday" or trajectory_cache is None or second.get("adaptation") is not None:
            raise ValueError("runs of other frozen code from the same scene are given to a revision of version 9 of the Actor's harness, with their exported records")
        (workspace / cycle_five.COMPARABLE_FILE).write_text(comparable["text"], encoding="utf-8")
        cycle_three.give_runs(dict(comparable["records"]), trajectory_cache, workspace / cycle_five.COMPARABLE_DIR)
        text = cycle_three._after_line(text, "- `pairs.md`:", cycle_five.actor_comparable(evidence=EVIDENCE_DIR, previous=PREVIOUS_DIR, trajectories=cycle_three.TRAJECTORIES_DIR))
        told["comparable"] = dict(comparable["records"])
    if second is not None and second.get("shared_calls") is not None:
        # Framework 0.45.0 (PROJECT.md D115): the host's record of the calls into the functions of the library, for the runs a session that
        # repairs a program or adapts a copy is handed, under the names those runs have in its workspace. Written by the cycle's host.
        from friday_agent import cycle_five, cycle_three

        if actor_harness < 9 or method != "friday":
            raise ValueError("the record of the calls of its runs is given to a revision or an adaptation of version 9 of the Actor's harness")
        (workspace / cycle_five.CALLS_FILE).write_text(second["shared_calls"], encoding="utf-8")
        text = cycle_three._after_line(text, "- `pairs.md`:", cycle_five.actor_calls(evidence=EVIDENCE_DIR))
        told["shared_calls"] = {"file": cycle_five.CALLS_FILE, "runs": sorted(second["evidence"])}
    if second is not None and (second.get("beside") or second.get("again")):
        # Framework 0.43.3: an earlier run of the same code from the same start is among the runs: the sentence that counts them says so.
        # Framework 0.44.0: so is a further run from a start that called for the revision as well; a start may then have more than two runs.
        from friday_agent import cycle_five

        of_a_start = {**dict(second.get("beside") or {}), **dict(second.get("again") or {})}
        text = cycle_five.actor_runs_text(text, runs=len(second["evidence"]), twice=len(set(of_a_start.values())), starts=len(second["evidence"]) - len(of_a_start))
    if eighth:
        from friday_agent.common_package import COMMON_FILE

        scope_text = pilot.get("library_scope")
        cold = COMMON_FILE not in package_files
        text = eighth_text(text, pilot={**pilot, "library_scope": scope_text is not None, "cold": cold}, second=second is not None, adaptation=second is not None and second.get("adaptation") is not None)
        if scope_text is not None:
            (workspace / LIBRARY_SCOPE_FILE).write_text(scope_text, encoding="utf-8")
        told["pilot"] = {"phase": pilot["phase"], "revision": int(pilot["revision"]), "revisions": int(pilot["revisions"]), "diagnosis": bool(pilot.get("diagnosis")), "library_scope": scope_text is not None,
                         "no_helper_file_in_the_library": cold, "reuse_record": bool(pilot.get("reuse"))}
    if starter is not None and not (actor_harness >= 11 and method == "friday" and second is None):
        raise ValueError("the operator's starter is given to the session that prepares a task under version 11 of the Actor's harness, and to no other")
    if actor_harness >= 11 and method == "friday" and second is None:
        # Version 11 (framework 0.54.0): the session that prepares a task starts from a draft of its four files, and from the operator's
        # starter where the registration names one. A session that corrects a refused hand-over finds that hand-over in `out` (below).
        from friday_agent import actor_start

        text = actor_start.text(text, starter=starter, corrects=bool(refusals))
        told["draft"] = {**actor_start.draft_record(NEUTRAL_OF_HARNESS[actor_harness]), "written_into_out": [] if refusals else actor_start.write_draft(workspace / "out", NEUTRAL_OF_HARNESS[actor_harness])}
        if starter is not None:
            told["starter"] = {**actor_start.starter_record(starter), "written": actor_start.write_starter(workspace / actor_start.STARTER_DIR, starter)}
    if fifth:
        told["quality_requests_at_a_hand_over"] = int(quality_requests)
    if second is not None and second.get("retest") is not None:
        told["retest_starts"] = {str(start): [str(run) for run in runs] for start, runs in second["retest"].items()}
    if sixth:
        told["trajectories_given"] = dict(second["records"])
    if seventh and second is not None and second.get("adaptation") is not None:
        told["adaptation_record"] = ADAPTATION_FILE
    if refusals:
        if previous_out is None:
            raise ValueError("a session that corrects a refused hand-over is given that hand-over")
        for path in sorted(Path(previous_out).iterdir()):
            if path.is_file():
                shutil.copyfile(path, workspace / "out" / path.name)
        text = text.rstrip("\n") + "\n\n## What the static check refused\n\n" + (
            "`/work/out` holds what you handed over. The static check refused it; nothing of it was run. Correct the "
            "files in place. The refusals, as texts about your files:\n\n" + "".join(f"- {line}\n" for line in refusals)
        )
        told.update(refusals_told=list(refusals), out_seeded=sorted(path.name for path in (workspace / "out").iterdir()))
    if second is not None:
        told.update(
            looks=sorted(second["looks"]),
            previous=str(second["previous"]),
            earlier_runs={name: str(source) for name, source in second["evidence"].items()},
            feedback=dict(second["feedback"]),
            out_seeded=sorted(path.name for path in (workspace / "out").iterdir()),
            **({"run_notes": dict(second["notes"]), "runs_kept_beside": dict(second.get("beside") or {}), **({"runs_that_called_again": dict(second["again"])} if second.get("again") else {})} if second.get("notes") else {}),
        )
    (workspace / "task.md").write_text(text, encoding="utf-8")
    for path in workspace.rglob("*"):
        os.chmod(path, 0o700 if path.is_dir() else 0o600)
    told["files"] = _listed(workspace)
    _private(session_dir / "handover.json", told)
    _private(session_dir / "check_codes.json", {})
    return told


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.transfer_round --run-root R --config-dir C --ledger L --method M --session S --observation NAME ...``."""
    import dataclasses

    from friday_agent import development, shared_round, skill_package, skill_round
    from friday_agent.campaign import load_campaign
    from friday_agent.features import FeatureLimits
    from friday_agent.isolation.planner import Bounds
    from friday_agent.libero_episode import plans
    from friday_agent.rehearsal import places

    parser = argparse.ArgumentParser(description="Write the workspace of one preparation session of a frozen-transfer pilot")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--campaign", type=Path, default=Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    parser.add_argument("--method", required=True, choices=METHODS)
    parser.add_argument("--session", required=True)
    parser.add_argument("--plan", required=True, help="the plan of the task (its suite, task and start mode)")
    parser.add_argument("--observation", required=True, help="the public record whose reset is the one look")
    parser.add_argument("--runs", type=int, required=True)
    parser.add_argument("--allowance-tokens", type=int, required=True)
    parser.add_argument("--repair-sessions", type=int, default=1)
    parser.add_argument("--package", help="friday: the label of the registered package")
    parser.add_argument("--examples-session", help="friday: the session whose frozen hand-over gives the examples")
    parser.add_argument("--release", help="aspire: the checkout of the release")
    parser.add_argument("--commit", help="aspire: the commit of the release")
    parser.add_argument("--corrects", help="the session whose hand-over a static check refused")
    parser.add_argument("--refusals", type=Path, help="a JSON list of the refusals that session is told")
    parser.add_argument("--look", action="append", default=[], help="second preparation: NAME:RECORD, a look-only public record (repeat)")
    parser.add_argument("--previous-session", help="second preparation: the session whose hand-over ran before")
    parser.add_argument("--earlier-run", action="append", default=[], help="second preparation: NAME:RECORD:completed|not, a run of that hand-over (repeat)")
    parser.add_argument("--actor-harness", type=int, default=1, choices=ACTOR_HARNESS_VERSIONS, help="friday: the version of the Actor's harness (0.30.0); version 4 (0.32.0) gives the neutral examples and takes no --examples-session")
    parser.add_argument("--task-requirement", action="append", default=[], help="what the user asked of this task besides the standing requirements, in the user's words (repeat); not with --actor-harness 4")
    parser.add_argument("--preference", action="append", default=[], help="with --actor-harness 4: a short preference of this task, told after the quality principles every role is given (repeat)")
    parser.add_argument("--unavailable-tools", type=Path, help="a JSON object of the host's registration: why, in words, to the public tools this host cannot answer")
    parser.add_argument("--development", action="store_true", help="second preparation: a revision between development runs of a learning cycle")
    parser.add_argument("--adaptation", type=Path, help="with --development: a text file with what the role that maintains the library asked of the part")
    parser.add_argument("--expectations", action="store_true", help="with --development (harness 3): the session hands over what it expects of its changes")
    parser.add_argument("--pairs", type=Path, help="with --development (harness 3): a text file with the matched runs side by side")
    parser.add_argument("--constructed-starts", action="store_true", help="the starts that count are set up by the host, not all as the benchmark sets them")
    parser.add_argument("--trajectory-cache", type=Path, help="with --actor-harness 6, a second preparation: the host's directory of exported public records, by the name of each run")
    parser.add_argument("--quality-requests", type=int, help="with --actor-harness 5: how many requests about quality a hand-over may make")
    parser.add_argument("--starter", type=int, help="with --actor-harness 11, for the session that prepares a task: the version of the operator's starter the registration names (0.54.0)")
    parser.add_argument("--quality-answers", type=Path, help="with --actor-harness 5, a second preparation: a text file with the answers on record about the runs the session is given")
    parser.add_argument("--pilot-phase", choices=PILOT_PHASES, help="with --actor-harness 8: the phase of the session (a first program, or a revision after it first completed the task)")
    parser.add_argument("--revision", help="with --actor-harness 8: K:N, which revision of how many this session is (0:N for the session that writes the first program)")
    parser.add_argument("--diagnosis", action="store_true", help="with --actor-harness 8: the last revision of a first program, before which the session writes its diagnosis")
    parser.add_argument("--library-scope", type=Path, help="with --actor-harness 8: a text file with the host's record of where each entry of the library has run")
    parser.add_argument("--reuse", action="store_true", help="with --actor-harness 8: the library holds a callable entry, and the session says in reuse.json what its part takes from it")
    parser.add_argument("--package-of-examples", help="friday: the label of the package the examples were handed over with, when --package is another version of the library")
    parser.add_argument("--called", action="append", default=[], help="with --actor-harness 9, a revision: NAME, a run of --earlier-run that called for the revision; `feedback.md` says so (repeatable; framework 0.43.3)")
    parser.add_argument("--beside", action="append", default=[], help="with --actor-harness 9, a revision: NAME:OF, a run of --earlier-run that is an earlier run of the same code from the same start as the run OF, kept beside it (repeatable; framework 0.43.3)")
    parser.add_argument("--again", action="append", default=[], help="with --actor-harness 9, a revision: NAME:OF, a run of --earlier-run that called for the revision as well, from the same start as the run OF that did (repeatable; framework 0.44.0)")
    parser.add_argument("--comparable", type=Path, help="with --actor-harness 9, a revision: a text file that sets runs of other frozen code from the same start and scene beside the session's own")
    parser.add_argument("--comparable-run", action="append", default=[], help="with --comparable: NAME:RECORD, a run of other frozen code and the name it is given under (repeatable)")
    parser.add_argument("--shared-calls", type=Path, help="with --actor-harness 9, a revision or an adaptation: a text file with the host's record of the calls into the library, for the runs the session is given (framework 0.45.0)")
    parser.add_argument("--retest", type=Path, help="with --actor-harness 10, a revision: a JSON object, the name of each start what is handed over is run from again to the names of the runs of --earlier-run that began from it (framework 0.47.0)")
    options = parser.parse_args(arguments)
    campaign = load_campaign(options.campaign)
    where = places(options.run_root, options.config_dir, options.ledger)
    seed_plan = dataclasses.replace(plans()[options.plan], **development.episode_limits(campaign))
    seed_plan = dataclasses.replace(seed_plan, **development.execution_fields(campaign))
    limits = {"step_budget": seed_plan.step_budget, "settle_steps": seed_plan.settle_steps, "wall_clock_s": seed_plan.wall_clock_s}
    api_text, tool_names = development._real_documentation(seed_plan)
    public = where.public / options.observation
    language = development._public_reset(public)["task"]["language"]
    friday = aspire = None
    if options.method == "friday" and options.actor_harness >= 4:
        # Version 4: the neutral examples; the package as it is registered, with no earlier hand-over beside it.
        if options.examples_session is not None or options.package_of_examples is not None:
            raise SystemExit("version 4 of the Actor's harness gives the neutral examples: it takes no --examples-session and no --package-of-examples")
        package_dir, given, digest = development._handed_package(where, options.package)
        feature_limits = FeatureLimits.of_campaign(campaign)
        bounds = Bounds.from_mapping(campaign["skill_search"]["bounds"])
        files = [file.path for file in given.files]
        friday = {
            "package_dir": package_dir,
            "package": {
                "files": files, "from_session": given.from_session, "label": options.package, "manifest_sha256": digest,
                "model_entries_sha256": skill_package.entries_sha256(package_dir), "name": given.name, "shared": True,
            },
            "neutral": True,
            "guides": {
                "skill_guide": skill_round.skill_guide(bounds, account=True)
                + shared_round.shared_guide(tuple(files))
                + skill_round.pool_guide(bounds)
                + (skill_round.motion_guide(bounds, seed_plan.search_policy) if seed_plan.search_policy is not None else ""),
                "monitor_guide": development.monitor_guide(feature_limits, max_recoveries=seed_plan.max_recoveries),
            },
            "perception": f"The monitors of an episode may make {feature_limits.perception_requests_per_episode} perception requests in all.",
        }
    elif options.method == "friday":
        package_dir, _package, digest = development._handed_package(where, options.package)
        source = development._session_dir(where, options.examples_session)
        shared = json.loads((source / "handover.json").read_text(encoding="utf-8"))["shared"]
        # The package as the part of a task of that hand-over names it: its label, its manifest and its entries.
        part = development._session_dir(where, sorted(shared["sessions"].values())[0])
        handed = json.loads((part / "handover.json").read_text(encoding="utf-8"))["package"]
        if options.package_of_examples is None and (handed["label"] != options.package or handed["manifest_sha256"] != digest):
            raise SystemExit("the examples were not handed over with the package that is named")
        if options.package_of_examples is not None:
            # A later version of the library with the examples of the earlier one (framework 0.30.0): the examples are
            # what was handed over with the package named here, and the package given is the one --package registers.
            if handed["label"] != options.package_of_examples:
                raise SystemExit("the examples were not handed over with the package that --package-of-examples names")
            given = development._handed_package(where, options.package)[1]
            handed = {
                **handed, "label": options.package, "manifest_sha256": digest, "name": given.name, "files": [file.path for file in given.files],
                "model_entries_sha256": skill_package.entries_sha256(package_dir),
            }
        feature_limits = FeatureLimits.of_campaign(campaign)
        bounds = Bounds.from_mapping(campaign["skill_search"]["bounds"])
        tasks = {task["name"]: task["language"] for task in shared["tasks"]}
        friday = {
            "package_dir": package_dir,
            "package": {**{key: handed[key] for key in ("files", "from_session", "label", "manifest_sha256", "model_entries_sha256", "name") if key in handed}, "shared": True},
            "examples": source / "actor_out",
            "example_tasks": tasks,
            "guides": {
                # The guide as a session on a shared package is given it (:func:`friday_agent.shared_round.prepare`):
                # the interface, the section on a shared package, the pools of candidates, validated motion.
                "skill_guide": skill_round.skill_guide(bounds, account=True)
                + shared_round.shared_guide(tuple(handed["files"]))
                + skill_round.pool_guide(bounds)
                + (skill_round.motion_guide(bounds, seed_plan.search_policy) if seed_plan.search_policy is not None else ""),
                "monitor_guide": development.monitor_guide(feature_limits, max_recoveries=seed_plan.max_recoveries),
            },
            "perception": f"The monitors of an episode may make {feature_limits.perception_requests_per_episode} perception requests in all.",
        }
    else:
        aspire = {"repository": options.release, "commit": options.commit}
    refusals: Sequence[str] = ()
    previous_out = None
    if options.corrects is not None:
        refusals = json.loads(options.refusals.read_text(encoding="utf-8"))
        previous_out = development._session_dir(where, options.corrects) / "actor_out"
    second = None
    if options.look:
        if options.previous_session is None or not options.earlier_run:
            raise SystemExit("a second preparation names its looks, the session whose hand-over ran, and the runs of it")
        earlier = [entry.split(":") for entry in options.earlier_run]
        if any(len(entry) != 3 or entry[2] not in ("completed", "not") for entry in earlier):
            raise SystemExit("--earlier-run is NAME:RECORD:completed or NAME:RECORD:not")
        second = {
            "looks": {name: where.public / record for name, record in (entry.split(":") for entry in options.look)},
            "previous": development._session_dir(where, options.previous_session) / "actor_out",
            "evidence": {name: where.public / record for name, record, _ in earlier},
            "feedback": {name: done == "completed" for name, _, done in earlier},
            "records": {name: record for name, record, _ in earlier},
        }
        if options.development:
            second["development"] = True
        if options.adaptation is not None:
            second["adaptation"] = options.adaptation.read_text(encoding="utf-8")
        if options.expectations:
            second["expectations"] = True
        if options.pairs is not None:
            second["pairs"] = options.pairs.read_text(encoding="utf-8")
        if options.comparable is not None:
            second["comparable"] = {"text": options.comparable.read_text(encoding="utf-8"), "records": dict(entry.split(":") for entry in options.comparable_run)}
        if options.shared_calls is not None:
            second["shared_calls"] = options.shared_calls.read_text(encoding="utf-8")
        if options.retest is not None:
            second["retest"] = json.loads(options.retest.read_text(encoding="utf-8"))
        if options.called or options.beside or options.again:
            from friday_agent import cycle_five

            beside = dict(entry.split(":", 1) for entry in options.beside)
            again = dict(entry.split(":", 1) for entry in options.again)
            given = {name for name, _, _ in earlier}
            named = [*options.called, *beside, *again]
            if options.actor_harness < 9 or not {*named, *beside.values(), *again.values()} <= given or len(named) != len(set(named)) or not set(again.values()) <= set(options.called):
                raise SystemExit("--called NAME, --beside NAME:OF and --again NAME:OF name runs of --earlier-run, a run once, with --actor-harness 9; OF of --again is a run of --called")
            second["notes"] = {**{name: cycle_five.ACTOR_CALLED for name in options.called}, **{name: cycle_five.ACTOR_BESIDE.format(of=of) for name, of in beside.items()},
                               **{name: cycle_five.ACTOR_AGAIN.format(of=of) for name, of in again.items()}}
            second["beside"] = dict(beside)
            if again:
                second["again"] = dict(again)
    told = prepare(
        method=options.method,
        workspace=development._workspace(where, options.session),
        session_dir=development._session_dir(where, options.session),
        session=options.session,
        language=language,
        limits=limits,
        api_text=api_text,
        tool_names=tool_names,
        observation_from=public,
        runs=options.runs,
        allowance_tokens=options.allowance_tokens,
        repair_sessions=options.repair_sessions,
        plan=options.plan,
        friday=friday,
        aspire=aspire,
        refusals=refusals,
        previous_out=previous_out,
        second=second,
        actor_harness=options.actor_harness,
        native_starts=not options.constructed_starts,
        task_requirements=tuple(options.task_requirement),
        preferences=tuple(options.preference),
        unavailable_tools=None if options.unavailable_tools is None else json.loads(options.unavailable_tools.read_text(encoding="utf-8")),
        quality_requests=options.quality_requests,
        quality_answers=None if options.quality_answers is None else options.quality_answers.read_text(encoding="utf-8"),
        trajectory_cache=options.trajectory_cache,
        starter=options.starter,
        pilot=None if options.pilot_phase is None else {
            "phase": options.pilot_phase, "revision": int(options.revision.split(":")[0]), "revisions": int(options.revision.split(":")[1]), "diagnosis": options.diagnosis,
            "library_scope": None if options.library_scope is None else options.library_scope.read_text(encoding="utf-8"), "reuse": options.reuse,
        },
    )
    print(json.dumps({key: told[key] for key in ("session", "method", "workspace", "hands_over")} | {"files": len(told["files"]), "bytes": sum(entry["bytes"] for entry in told["files"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
