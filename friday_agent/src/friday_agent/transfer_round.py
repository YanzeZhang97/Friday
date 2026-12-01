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
ACTOR_HARNESS_VERSIONS = (1, 2, 3)
EXPECTATIONS_FILE = "expectations.json"
LIBRARY_SENTENCE = "When preparing a new task, first consult the released skill library and decide which skills, if any, to register for the task."
PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""
# The window of the height grid: the table in front of the robot, in the robot's frame (metres).
GRID_LOWER, GRID_UPPER, GRID_CELL = (0.2, -0.5, -0.05), (1.0, 0.5, 0.6), 0.015


# ------------------------------------------------------------------------------- the texts
def common_text(
    *,
    language: str,
    limits: Mapping[str, Any],
    observation: Sequence[str],
    runs: int,
    allowance_tokens: int,
    repair_sessions: int,
    native_starts: bool = True,
) -> str:
    """What both sessions are told alike: the task, the requirements, the one look, how the hand-over is used.

    ``native_starts`` (framework 0.30.0): False when some of the starts that count were set up by the host, so that
    the text does not say that things stand where the benchmark sets them. The text is otherwise the same.
    """
    requirements = "\n".join(f"> {line}" for line in REQUIREMENTS)
    listed = "\n".join(f"- `{OBSERVATION_DIR}/{name}`" for name in observation)
    where = "the same things, set where the benchmark sets them, at places" if native_starts else "the same things, at places"
    return f"""## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> {language}

This task has not been run by anyone: there is no record of an episode of it, and none will be made before what you
hand over is frozen.

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

{requirements}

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

## How what you hand over is used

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
) -> str:
    """What both sessions of a second preparation are told alike: the task, the requirements, the looks, the earlier runs.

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
    of_expectations = "" if not expectations else f"""
## What you expect of your changes

Write `/work/out/{EXPECTATIONS_FILE}`, one JSON object with two lists:

- `expectations`: for each skill of the declaration that you added or changed, at least one
  `{{"skill": name, "what": what you changed and why, in a sentence, "measure": one of {list(MEASURES)},
  "direction": one of {list(DIRECTIONS)} against the code before your change, "applies": "every_start" or
  "some_starts", "condition": with "some_starts", which starts, in words}}`. The host runs the code before your
  change and the code after it from the same starts and puts the measure of the two runs side by side. An
  expectation that applies to some starts is tested only by a pair of runs in which that measure differs: when no
  such pair is on record, the condition you name is what remains to be tested.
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
    requirements = "\n".join(f"> {line}" for line in REQUIREMENTS)
    handling = "\n".join(f"> {line}" for line in REQUIREMENTS_SECOND)
    listed = "\n".join(f"- `{OBSERVATION_DIR}/{name}/`: " + ", ".join(f"`{file}`" for file in files) for name, files in looks.items())
    return f"""## The task

The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in its hand
(`robot0_eye_in_hand`). The robot is told:

> {language}

{history}

## Requirements given by the user

Besides its instruction, every episode has to meet these requirements, given by the user:

{requirements}

and, for this task, in the user's words:

{handling}

They hold for every thing in the scene and over the whole episode. Which grasp, which route, whether anything is
moved out of the way, and which skill does it are yours to decide. Nothing here names a place or a remedy.

## The looks at the scene you are given

`{OBSERVATION_DIR}/` holds what the public tools gave at the reset of {len(looks)} starts of this task, before any
action:

{listed}

`observation.md` in each says how its files were made. Nothing was run from these starts, nothing in the files is
labelled, and nothing says what is in the way of what. The runs that count start from other starts: the same
things, at places that differ from start to start as these looks differ among themselves. A program has to find
what it needs in each episode with the public tools.

## What the earlier runs left

- `{PREVIOUS_DIR}/`: what ran then, as it was frozen. `/work/out` holds a copy for you to change: what `/work/out`
  holds when you stop is what is taken, whether you changed it or wrote it anew.
- `{EVIDENCE_DIR}/`: one digest for each of those runs ({", ".join(earlier_runs)}), made from its public record
  only, and `index.md` with one line for each. They restate rows of the records and add no judgement.
- `feedback.md`: whether the task was completed at the end of each run. You are not told how a run was judged
  against the requirements.
{of_pairs}{of_expectations}
## How what you hand over is used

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


def friday_text(*, common: str, package_files: Sequence[str], examples: Mapping[str, str], notes: Sequence[str], perception: str, harness: int = 1) -> str:
    """The task of Friday's preparation session: the frozen package and planner, the earlier tasks as examples, four files.

    ``harness``: the version of the Actor's harness (:data:`ACTOR_HARNESS_VERSIONS`). From version 2 the user's
    sentence (:data:`LIBRARY_SENTENCE`) heads what the session is given; version 1 is the text as it was, to the byte.
    """
    if harness not in ACTOR_HARNESS_VERSIONS:
        raise ValueError(f"the Actor's harness has the versions {ACTOR_HARNESS_VERSIONS}")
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


def as_second(text: str, *, runs_before: int) -> str:
    """A method's own text for a second preparation: the sentences that say the task has not run say what holds now."""
    changes = (
        ("# Preparation of a task that has not been run", "# A second preparation of a task"),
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
    new_task = friday_text(
        common=common_text(observation=("<file>",), **values), package_files=("<file>",), examples={"<task>": "<instruction>"}, notes=("<notes>",),
        perception="<perception>", harness=version,
    )
    def revised(**more: Any) -> str:
        return as_second(
            friday_text(
                common=second_text(looks={"<look>": ("<file>",)}, earlier_runs=("<run>",), development=version >= 2, expectations=version >= 3, pairs=version >= 3, **more, **values),
                package_files=("<file>",), examples={"<task>": "<instruction>"}, notes=("<notes>",), perception="<perception>", harness=1,
            ),
            runs_before=1,
        )

    digest = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()  # noqa: E731
    told = {
        "version": version,
        "system": {"new_task": SYSTEM["friday"], "revision": SYSTEM_SECOND["friday"]},
        "prompt": PROMPT,
        "library_sentence": LIBRARY_SENTENCE if version >= 2 else None,
        "new_task_text_sha256": digest(new_task),
        "revision_text_sha256": digest(revised()),
        "hands_over": list(FRIDAY_OUT),
    }
    if version >= 2:
        told["adaptation_text_sha256"] = digest(revised(adaptation="<what the Curator asked>"))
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
) -> dict[str, Any]:
    """Write the workspace of one preparation session and the host's record of what it was handed.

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
    if second is None:
        observation = write_observation(observation_from, workspace / OBSERVATION_DIR)
        common = common_text(
            language=language, limits=limits, observation=observation, runs=runs, allowance_tokens=allowance_tokens, repair_sessions=repair_sessions,
            native_starts=native_starts,
        )
    else:
        from friday_agent.evidence import write_digests

        (workspace / OBSERVATION_DIR).mkdir()
        looks = {name: write_observation(source, workspace / OBSERVATION_DIR / name) for name, source in second["looks"].items()}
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
        )
        if second.get("pairs") is not None:
            (workspace / "pairs.md").write_text(second["pairs"], encoding="utf-8")
        (workspace / PREVIOUS_DIR).mkdir()
        for path in sorted(Path(second["previous"]).iterdir()):
            if path.is_file():
                shutil.copyfile(path, workspace / PREVIOUS_DIR / path.name)
                # What an earlier session expected of its changes is for reading: this session says what it expects of its own.
                if not refusals and not (second.get("expectations") and path.name == EXPECTATIONS_FILE):
                    shutil.copyfile(path, workspace / "out" / path.name)
        (workspace / EVIDENCE_DIR).mkdir()
        write_digests(workspace / EVIDENCE_DIR, dict(second["evidence"]))
        (workspace / "feedback.md").write_text(
            "# What you are told of the earlier runs besides their records\n\n"
            + "".join(f"- Run {name}: at its end the task was {'completed' if done else 'not completed'}.\n" for name, done in second["feedback"].items()),
            encoding="utf-8",
        )
    (workspace / "api.md").write_text(api_text, encoding="utf-8")
    told: dict[str, Any] = {
        "session": session,
        "scope": "preparation_of_a_task_that_has_not_run"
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
        "requirements": [{"source": "user", "text": text} for text in (REQUIREMENTS if second is None else (*REQUIREMENTS, *REQUIREMENTS_SECOND))],
        "language": language,
        "limits": dict(limits),
        "runs": runs,
        "allowance_tokens": allowance_tokens,
        "repair_sessions": repair_sessions,
        "session_prompts": {"system": (SYSTEM if second is None else SYSTEM_SECOND)[method], "prompt": PROMPT},
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "time": time.time(),
    }
    if method == "friday":
        if friday is None:
            raise ValueError("Friday's preparation names its package, its examples and its guides")
        package_dir, examples = Path(friday["package_dir"]), Path(friday["examples"])
        package_files = [name for name in ("README.md", *friday["package"]["files"], "skill_model.json", "package.json") if (package_dir / name).is_file()]
        (workspace / PACKAGE_DIR).mkdir()
        for name in package_files:
            shutil.copyfile(package_dir / name, workspace / PACKAGE_DIR / name)
        notes = []
        for name in sorted(friday["example_tasks"]):
            shutil.copytree(examples / "tasks" / name, workspace / EXAMPLES_DIR / "tasks" / name)
        for path in sorted(examples.glob("*.md")):
            shutil.copyfile(path, workspace / EXAMPLES_DIR / path.name)
            notes.append(path.name)
        (workspace / "skill_guide.md").write_text(friday["guides"]["skill_guide"], encoding="utf-8")
        (workspace / "monitor_guide.md").write_text(friday["guides"]["monitor_guide"], encoding="utf-8")
        text = friday_text(
            common=common, package_files=package_files, examples=friday["example_tasks"], notes=notes, perception=friday["perception"],
            # The sentence on the library belongs to the preparation of a new task only (framework 0.31.0: a revision is
            # written without it whatever the version of the harness; 0.30.0 needed version 1 named for that).
            harness=actor_harness if second is None else 1,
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
    parser.add_argument("--actor-harness", type=int, default=1, choices=ACTOR_HARNESS_VERSIONS, help="friday: the version of the Actor's harness (0.30.0)")
    parser.add_argument("--development", action="store_true", help="second preparation: a revision between development runs of a learning cycle")
    parser.add_argument("--adaptation", type=Path, help="with --development: a text file with what the role that maintains the library asked of the part")
    parser.add_argument("--expectations", action="store_true", help="with --development (harness 3): the session hands over what it expects of its changes")
    parser.add_argument("--pairs", type=Path, help="with --development (harness 3): a text file with the matched runs side by side")
    parser.add_argument("--constructed-starts", action="store_true", help="the starts that count are set up by the host, not all as the benchmark sets them")
    parser.add_argument("--package-of-examples", help="friday: the label of the package the examples were handed over with, when --package is another version of the library")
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
    if options.method == "friday":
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
        }
        if options.development:
            second["development"] = True
        if options.adaptation is not None:
            second["adaptation"] = options.adaptation.read_text(encoding="utf-8")
        if options.expectations:
            second["expectations"] = True
        if options.pairs is not None:
            second["pairs"] = options.pairs.read_text(encoding="utf-8")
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
    )
    print(json.dumps({key: told[key] for key in ("session", "method", "workspace", "hands_over")} | {"files": len(told["files"]), "bytes": sum(entry["bytes"] for entry in told["files"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
