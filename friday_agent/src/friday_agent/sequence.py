"""A sequence of learning tasks on one library that starts empty (framework 0.41.0): the pool, the family, the draw, the order, the boundaries.

The user's instruction of 2026-12-03 (PROJECT.md D97; in full in ``docs/agents/agent-b.md``, B-0169):

    "Borrow the LIBERO-90 task pool and native initial-state setup used by ASPIRE. An initial state is the
    configuration of the objects and scene at the beginning of an episode. Friday owns the choice of the three tasks
    and their learning order. Prioritize learning one family of related tasks well. Define family membership from
    public task descriptions and benchmark metadata before seeing outcomes. Use a reproducible seeded draw for the
    first task from a family containing at least three distinct tasks. After each of the first two tasks, freeze the
    library and let Friday choose the next distinct task in that family. Record the reason before the next Actor
    session and keep it host-side so it cannot steer the Actor toward a particular skill. ... Start the learned
    library empty. ... Carry experience to each fresh Actor through the library produced by this pilot."

The user's answer of 2026-12-04 (PROJECT.md D98; in full in ``docs/agents/agent-b.md``, B-0170) replaced the fixed
families: "Please use **task similarity** to choose the three-task sequence. Tasks can be close in different ways, so
we do not need to partition LIBERO-90 into fixed families. Before the first draw, record the dimensions Friday will use
to compare tasks ... Draw the first task uniformly from all distinct LIBERO-90 instructions using a fixed, recorded seed
and stable ordering. Count an identical instruction repeated across scenes once. When a selected instruction has
multiple benchmark task IDs, choose its scene instance by a separate, preregistered seeded draw. After each of the
first two tasks, freeze the current library and let Friday choose the next distinct instruction. **Prefer a task that
preserves something meaningful from the work so far while changing something worth testing.** ... Before the next Actor
session, record which alternatives Friday considered, what the chosen task preserves and changes, and why Friday chose
it. Keep that reasoning host-side."

What is here, on the CPU and without a model call of its own:

- **The pool** (:func:`pool`): every task of a registered pool of the benchmark, from its own definition files, with
  the instruction the robot is told and the scene the benchmark names it by.
- **The first task** (:func:`distinct_instructions`, :func:`draw`): drawn uniformly from the distinct instructions of
  the pool in the order of their text, by a digest of a registered seed; an instruction that several tasks share
  counts once, and its scene is drawn apart, by a second registered seed. The same seeds and the same pool give the
  same task on any machine. No family is defined: a rule that groups the tasks (:func:`families`) is kept for a
  registration that names one, and a sequence does not need one.
- **The dimensions of a comparison** (:data:`DIMENSIONS`): what two tasks are compared by, registered before the
  first draw and told to the session that chooses.
- **The order** (:class:`Sequence`): each task is one cycle of the fourth version of the cycle's harness
  (:mod:`friday_agent.cycle_four`), registered by a fixed rule from the sequence's own registration, the host's sheet
  of the task and the library as it stands (:meth:`Sequence.cycle_registration`). After a task the library is frozen as
  it is (a version is written once), and the boundary is put on record with the frontier of the library as it then
  stands: what the task's fresh Actor took from the library it was given and what its runs executed of it
  (:meth:`Sequence.boundary`). The next task is chosen by a session of the role that maintains the library, from the
  instructions and scenes of the tasks that are left, the frozen library and the development history
  (:meth:`Sequence.choice_prepare`, :meth:`Sequence.choice_take`). The alternatives it weighed, what its choice
  preserves and changes, and why, are kept on the host: the preparation of the next task is given the task, its scene
  and the library, and its workspace is scanned for the sentences of the choice before a session starts.

Nothing here names a task, a thing or a skill.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from collections.abc import Mapping, Sequence as Listed
from pathlib import Path
from typing import Any

import friday_agent
from friday_agent import development, learning_cycle, library

FAMILY_RULES = ("scene",)
# What two tasks are compared by, in the user's words (2026-12-04): registered before the first draw, told to the session
# that chooses the next task, and weighed by that session; no number weighs them and no ranking of all pairs is made.
DIMENSIONS = (
    "the requested goal relation or final state",
    "the object being manipulated",
    "the functional role of the target or fixture",
    "any additional outcome explicitly required",
    "the scene",
)
PREFERENCE = "Prefer a task that preserves something meaningful from the work so far while changing something worth testing."
DISTINCT_TASKS = 3      # "a family containing at least three distinct tasks"
TASKS = 3               # "a three-task pilot"
CHOICE_FILE = "next_task.json"
STATE_FILE = "sequence.json"
LOG_FILE = "sequence.jsonl"
SHEET_FIELDS = ("task", "task_id", "plan", "language", "movable", "references", "moved_thing", "placed", "starts", "cases_label", "first_start")
_SCENE = re.compile(r"^([A-Z_]+_SCENE\d+)_")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
REASON_SENTENCE_LENGTH = 60   # a sentence of a reason of at least this length may be in no file of a later Actor's workspace

CHOICE_TEXT = """# Choosing the next task

Friday learns a sequence of tasks, one after another, with one skill library. A later task is prepared with the
library as it stands then: the session that prepares it is given the task, a look at its scene and the library, and
decides for itself what to use. You maintain that library. It is frozen now as version `{version}`, and you choose
which task is learned next.

## What you are given

- `library/`: version `{version}`, as it stands, and `library_scope.md`, what a session that prepares a task is told
  of each of its entries.
- `frontier.md`: every candidate put forward for the library so far, with what was predicted of it, its code and
  versions, what each task did with it, and the evidence for it.
- `history.md`: the development history of the task(s) learned so far: the versions of each part, every development
  run on record with the scene it began from, every question put to a trial and what became of it, and every candidate
  of the library with what became of it.
- `tasks.md`: the task(s) learned so far, and every instruction of the benchmark's pool that has not been learned,
  each once, with the task that stands for it and the scene that task is set in.

## How tasks are compared

Tasks can be close in different ways. Compare them by:

{dimensions}

A short comparison in words is enough: no weights, and no ranking of every pair. In the user's words:

> {preference}

Which likeness matters is yours to decide, in the light of what the development so far has shown. With two tasks
learned, consider both. If the tasks that are left are all rather distant from the work so far, say so and choose
all the same.

## What you hand over

Write `/work/out/{file}`, one JSON object:

- `task`: the name of one task of `tasks.md` whose instruction has not been learned. You choose the instruction;
  where the benchmark sets an instruction in several scenes, the scene is not yours to choose (`tasks.md` says how it
  was settled).
- `alternatives`: the other tasks you weighed, at least one, each `{{"task": name, "preserves": what it would keep of
  the work so far, "changes": what it would change, "why_not": why you did not choose it}}`.
- `preserves`: what the task you chose keeps of the work so far.
- `changes`: what it changes that is worth testing.
- `reason`: why you chose it, in a few sentences.
- `limitation` (may be left out): what limits the choice, for instance that the tasks that are left are distant.

What you write is kept on the host. The session that prepares the task is told the task and is given a look at its
scene and the library, and nothing of your comparison or your reasons.

This session may use {allowance:,} tokens; a session that reaches that is stopped, and what `/work/out` holds then is
what is taken.
"""
# Framework 0.42.2 (the user, 2026-12-04, PROJECT.md D99: "Keep them out of Actor workspaces and task-selection sessions"): with
# the term `late_ideas` the session that chooses is given the candidates that have code, and no idea without code or note.
CHOICE_FRONTIER_OLD = "- `frontier.md`: every candidate put forward for the library so far, with what was predicted of it, its code and\n  versions, what each task did with it, and the evidence for it.\n"
CHOICE_FRONTIER_NEW = "- `frontier.md`: every candidate put forward for the library so far that has code, with what was predicted of it, its\n  code and versions, what each task did with it, and the evidence for it.\n"
# Framework 0.46.0 adds one (the user, 2026-12-07, PROJECT.md D117): `library_compatibility` (:mod:`friday_agent.compatibility`). The other
# term of that version, `matched_runs: "cited"` (:mod:`friday_agent.cited_runs`), is one of the terms every task has (`terms`), as
# `matched_runs` always was.
SEQUENCE_ADDENDUM_TERMS = ("identity_rule", "late_ideas", "library_compatibility")


def cases_of_an_earlier_task(sheet: Mapping[str, Any], state: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The development cases a later cycle lists for an earlier task: its registered starts, and the scenes of its trials (CPU; nothing is run).

    ``sheet``: the host's sheet of the earlier task; ``state``: the state its cycle closed with. A scene of a trial
    is listed under the neutral name of its trial, with the label of its cases and the words of its scene, as before.
    Framework 0.46.0: the name the host registered the scene under is kept beside it (``registered_as``). Until 0.45.2
    it was left in the record of the earlier cycle, so a later cycle had no place to read it from: 0.45.1 planned a
    check from such a scene under the neutral name, which the host's registry of cases does not hold, and 0.45.2 found
    the name again from the runs on record (:meth:`friday_agent.cycle_core.Core.registered_case`).
    """
    cases: dict[str, dict[str, Any]] = {case: {"cases": sheet["cases_label"], "scene": "a development start of the benchmark, as it is"} for case in sheet["starts"]}
    for neutral, trial in (state.get("trials") or {}).items():
        if trial.get("scene_of_the_trial"):
            cases[neutral] = {"cases": trial["cases"], "scene": trial["words"], "registered_as": str(trial["case"])}
    return cases
CHOICE_SYSTEM = (
    "You maintain the skill library that Friday, a robot manipulation agent, shares between its tasks. You work offline: you read "
    "what is in /work and write what you decide. You have file tools only and cannot run code. Everything you may use is in /work; "
    "everything you hand over goes to /work/out."
)


class Refused(Exception):
    """A step of a sequence that is not taken, with why."""


# ----------------------------------------------------------------------------------- the pool, the families, the draw
def scene_of(name: str) -> str:
    """The scene the benchmark names a task by: what stands before the task's own words in the name of its definition file."""
    found = _SCENE.match(name)
    if found is None:
        raise ValueError(f"{name} does not name its scene as the tasks of this pool do")
    return found.group(1)


def language_of(definition: str) -> str:
    """The instruction of a task, from its definition file (the benchmark's ``:language``)."""
    found = re.search(r"\(:language\s+([^)]*)\)", definition)
    if found is None:
        raise ValueError("a definition file states the instruction of its task (`:language`)")
    return " ".join(found.group(1).split())


def pool(suite: str, tasks: Listed[tuple[int, str]] | None = None, definitions: Path | str | None = None) -> list[dict[str, Any]]:
    """Every task of a pool: its number, its name, the scene it is set in and the instruction the robot is told.

    Read from the benchmark's own definition files (:func:`friday_agent.libero_episode.pool_tasks`); ``tasks`` and
    ``definitions`` stand in for them in a test.
    """
    from friday_agent import libero_episode

    listed = list(tasks) if tasks is not None else libero_episode.pool_tasks(suite)
    directory = Path(definitions) if definitions is not None else libero_episode.aspire_root() / "third_party" / "LIBERO-PRO" / "libero" / "libero" / "bddl_files" / suite
    found = []
    for task_id, name in listed:
        text = (directory / f"{name}.bddl").read_text(encoding="utf-8")
        found.append({"id": int(task_id), "name": name, "scene": scene_of(name), "language": language_of(text), "plan": libero_episode.pool_plan_name(suite, task_id),
                      "definition_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
    return found


def families(tasks: Listed[Mapping[str, Any]], rule: str) -> dict[str, list[int]]:
    """The families of a pool by a registered rule: the name of each family to the numbers of its tasks, in order."""
    if rule not in FAMILY_RULES:
        raise ValueError(f"a family is defined by one of {FAMILY_RULES}")
    found: dict[str, list[int]] = {}
    for task in sorted(tasks, key=lambda item: item["id"]):
        found.setdefault(task["scene"], []).append(task["id"])
    return found


def eligible(found: Mapping[str, Listed[int]], tasks: Listed[Mapping[str, Any]], *, at_least: int = DISTINCT_TASKS) -> dict[str, list[int]]:
    """The families that hold at least ``at_least`` tasks whose instructions differ."""
    language = {task["id"]: task["language"] for task in tasks}
    return {name: list(ids) for name, ids in found.items() if len({language[task] for task in ids}) >= at_least}


def draw_seed(text: bytes) -> int:
    """A seed nobody chose: the first 64 bits of the SHA-256 of a text that was fixed before the draw."""
    return int(hashlib.sha256(text).hexdigest()[:16], 16)


def draw(candidates: Listed[int], seed: int) -> int:
    """One of ``candidates``, by a digest of ``seed``: the same seed and the same candidates give the same one on any machine."""
    ordered = sorted(set(candidates))
    if not ordered:
        raise ValueError("there is nothing to draw from")
    return ordered[int(hashlib.sha256(f"friday sequence draw | {int(seed)}".encode()).hexdigest(), 16) % len(ordered)]


def distinct_instructions(tasks: Listed[Mapping[str, Any]]) -> dict[str, list[int]]:
    """The distinct instructions of a pool, in the order of their text, each with the numbers of the tasks that share it (in order)."""
    found: dict[str, list[int]] = {}
    for task in sorted(tasks, key=lambda item: item["id"]):
        found.setdefault(task["language"], []).append(task["id"])
    return dict(sorted(found.items()))


def first_task(tasks: Listed[Mapping[str, Any]], *, seed: int, instance_seed: int) -> dict[str, Any]:
    """The first task of a sequence: an instruction drawn uniformly from the distinct ones, and its scene drawn apart when several tasks share it."""
    listed = distinct_instructions(tasks)
    instructions = list(listed)
    instruction = instructions[draw(range(len(instructions)), seed)]
    ids = listed[instruction]
    return {"instruction": instruction, "instructions": len(instructions), "tasks_with_it": list(ids), "task_id": instance_of(ids, instance_seed), "instance_drawn": len(ids) > 1}


def instance_of(ids: Listed[int], instance_seed: int) -> int:
    """The task that stands for an instruction: the only task with it, or the one a registered seed draws from the tasks that share it."""
    ordered = sorted(set(ids))
    return ordered[0] if len(ordered) == 1 else draw(ordered, instance_seed)


def task_name(task_id: int) -> str:
    """The name a task of a pool has in a sequence's records: a letter and its number, which says nothing of what the task is."""
    return f"t{int(task_id):02d}"


# ----------------------------------------------------------------------------------- the choice of the next task
def choice_text(*, version: str, allowance_tokens: int, with_code_only: bool = False) -> str:
    text = CHOICE_TEXT.format(version=version, file=CHOICE_FILE, allowance=int(allowance_tokens), dimensions="\n".join(f"- {line};" for line in DIMENSIONS).rstrip(";") + ".", preference=PREFERENCE)
    if with_code_only:
        if text.count(CHOICE_FRONTIER_OLD) != 1:
            raise ValueError("the text of a choice does not hold the sentence on `frontier.md` once")
        text = text.replace(CHOICE_FRONTIER_OLD, CHOICE_FRONTIER_NEW)
    return text


def tasks_text(left: Listed[Mapping[str, Any]], learned: Listed[Mapping[str, Any]] = ()) -> str:
    """``tasks.md``: the tasks learned so far and the tasks that are left (in a sequence: one for each instruction that has not been learned), each with its instruction and its scene."""
    lines = ["# The tasks", "", "## Learned so far, in order", ""]
    lines += [f'- `{task_name(task["id"])}`: "{task["language"]}" (scene `{task["scene"]}`)' for task in learned] or ["- (none)"]
    lines += ["", "## Not learned", "", "Every instruction of the pool that has not been learned, with the task that stands for it and the scene of that task. Where the benchmark",
              "sets one instruction in several scenes, which of them stands for the instruction was settled by a draw whose seed was registered before the",
              "sequence began, and the others are not listed. The order is the order of the instructions' text and says nothing else.", ""]
    by: dict[str, list[Mapping[str, Any]]] = {}
    for task in sorted(left, key=lambda item: item["id"]):
        by.setdefault(task["language"], []).append(task)
    for language, tasks in sorted(by.items()):
        lines.append(f'- "{language}": ' + ", ".join(f'`{task_name(task["id"])}` (scene `{task["scene"]}`)' for task in tasks))
    return "\n".join([*lines, ""])


def choice_refusals(handed: Any, *, left: Listed[str]) -> list[str]:
    """Why a choice of the next task cannot be taken, as texts about the file; empty when it can."""
    if not isinstance(handed, Mapping):
        return [f"`{CHOICE_FILE}` is one JSON object"]
    found = []
    if handed.get("task") not in left:
        found.append("`task` is the name of one task of `tasks.md` whose instruction has not been learned")
    found += [f"`{key}` is a text that says something" for key in ("preserves", "changes", "reason") if not isinstance(handed.get(key), str) or not handed[key].strip()]
    weighed = handed.get("alternatives")
    if not isinstance(weighed, list) or not weighed or not all(isinstance(item, Mapping) for item in weighed):
        return [*found, "`alternatives` lists the other tasks you weighed, at least one, each `{task, preserves, changes, why_not}`"]
    for index, item in enumerate(weighed):
        if item.get("task") not in left or item.get("task") == handed.get("task"):
            found.append(f"alternative {index + 1}: `task` is another task of `tasks.md` whose instruction has not been learned")
        found += [f"alternative {index + 1}: `{key}` is a text that says something" for key in ("preserves", "changes", "why_not") if not isinstance(item.get(key), str) or not item[key].strip()]
    if "limitation" in handed and (not isinstance(handed["limitation"], str) or not handed["limitation"].strip()):
        found.append("`limitation`, when given, is a text that says something")
    return found


def reason_words(handed: Mapping[str, Any]) -> list[str]:
    """The sentences of a choice (what it preserves and changes, its reason, its limitation, what it says of each alternative) that may be in no file of a later Actor's workspace."""
    texts = [str(handed.get(key) or "") for key in ("preserves", "changes", "reason", "limitation")]
    for item in handed.get("alternatives") or ():
        texts += [str(item.get(key) or "") for key in ("preserves", "changes", "why_not")] if isinstance(item, Mapping) else []
    found = []
    for text in texts:
        for sentence in _SENTENCE.split(" ".join(text.split())):
            if len(sentence) >= REASON_SENTENCE_LENGTH and sentence not in found:
                found.append(sentence)
    return found


# ----------------------------------------------------------------------------------- the sequence on the host
def actor_harness_term(registered: Mapping[str, Any], harness: int) -> int:
    """The version of the Actor's harness a sequence registers the cycles of its tasks with (framework 0.47.0).

    A sequence of the fifth version of the cycle's harness may register its Actor with version 10 of its harness
    (``actor_harness: 10``), which tells a revision by name the starts its change is run from and reads an expectation
    at the starts it names. Without the term the version is what it was: 9 with the fifth version of the cycle's
    harness, 8 with the fourth. The term is one of the registration itself: no addendum adds it to a sequence that is
    open, so the tasks of one sequence are told alike.
    """
    actor = int(registered.get("actor_harness", 9 if harness == 5 else 8))
    if actor not in ((9, 10) if harness == 5 else (8,)):
        raise Refused("a sequence of the fifth version of the cycle's harness registers its Actor with version 9 of the Actor's harness or with version 10 (`actor_harness`), and one of the fourth version with version 8")
    return actor


class Sequence:
    """One sequence of learning tasks on the host: its registration, its state, its record, and the steps between the tasks."""

    def __init__(self, registration: Path | str, *, root: Path | str, config: Path | str, ledger: Path | str, tools: Path | str | None = None, world: Path | str | None = None, by: str = "Agent B (operator)") -> None:
        self.registration = Path(registration)
        self.root, self.config, self.ledger_file = Path(root), Path(config), Path(ledger)
        self.host, self.public, self.dev = self.root / "host_only", self.root / "public", self.root / "host_only" / "dev"
        self.tools = None if tools is None else Path(tools)
        self.world_file = None if world is None else Path(world)
        self.by = by
        registered = self.reg()
        self.tag: str = registered["tag"]
        self.dir = self.host / registered["dir"]
        self.library = self.host / registered["library_dir"]

    # ------------------------------------------------------------------------------- places and records
    def reg(self) -> dict[str, Any]:
        """The registration, with the terms an addendum beside it adds (framework 0.42.2: :data:`SEQUENCE_ADDENDUM_TERMS`; an addendum replaces none)."""
        registered = json.loads(self.registration.read_text(encoding="utf-8"))
        for path in sorted(self.registration.parent.glob(self.registration.stem + ".addendum-*.json")):
            for key, value in (json.loads(path.read_text(encoding="utf-8")).get("terms") or {}).items():
                if key not in SEQUENCE_ADDENDUM_TERMS or key in registered:
                    raise Refused(f"{path.name} adds the term `{key}`: an addendum adds one of {list(SEQUENCE_ADDENDUM_TERMS)} that the registration does not hold, and replaces none")
                registered[key] = value
        return registered

    def where(self) -> Any:
        from friday_agent.rehearsal import places

        return places(self.root, self.config, self.ledger_file)

    def load(self) -> dict[str, Any]:
        return json.loads((self.dir / STATE_FILE).read_text(encoding="utf-8"))

    def save(self, state: Mapping[str, Any]) -> None:
        path = self.dir / STATE_FILE
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
        temporary.replace(path)

    def log(self, step: str, **told: Any) -> dict[str, Any]:
        entry = {"n": 0, "time": time.time(), "at": time.strftime("%F %T %Z"), "step": step, **told}
        path = self.dir / LOG_FILE
        if path.is_file():
            entry["n"] = sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, sort_keys=True, default=str) + "\n")
        return entry

    def entries(self) -> list[dict[str, Any]]:
        path = self.dir / LOG_FILE
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []

    def cycle_of(self, entry: Mapping[str, Any]) -> Any:
        """The cycle of one task of the sequence, on its own registration."""
        from friday_agent.cycle_host import Cycle, world_from_file

        made = Cycle(self.host / entry["registration"], root=self.root, config=self.config, ledger=self.ledger_file, tools=self.tools,
                     world=None if self.world_file is None else world_from_file(self.world_file), by=self.by)
        made.world_file = self.world_file
        return made

    # ------------------------------------------------------------------------------- opening: the pool, the families, the draw, the empty library
    def open(self) -> dict[str, Any]:
        """Write the first state of the sequence: the pool, the registered dimensions of a comparison, the draw of the first task, the empty library. Done once (CPU)."""
        registered = self.reg()
        if (self.dir / STATE_FILE).exists():
            raise Refused("this sequence is open: its state is on record")
        tasks = pool(registered["suite"])
        if hashlib.sha256(json.dumps(tasks, sort_keys=True).encode("utf-8")).hexdigest() != registered["pool"]["sha256"]:
            raise Refused("the pool of the benchmark is not the pool that was registered")
        if list(registered["comparison"]["dimensions"]) != list(DIMENSIONS):
            raise Refused("the dimensions tasks are compared by are not the registered ones")
        drawn = first_task(tasks, seed=int(registered["draw"]["seed"]), instance_seed=int(registered["draw"]["instance_seed"]))
        chosen = next(task for task in tasks if task["id"] == drawn["task_id"])
        record = library.read_version(self.library, registered["initial_library"]["version"])
        if record["shared_skills"] or record["snapshot_sha256"] != registered["initial_library"]["snapshot_sha256"] or library.package_functions(self.library / registered["initial_library"]["version"] / library.PACKAGE_DIR):
            raise Refused("the library the sequence starts with is not the registered empty one: it shares a skill or defines a function")
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        state = {
            "tasks": [], "library": [registered["initial_library"]["version"]], "packages": {registered["initial_library"]["version"]: registered["initial_library"]["label"]}, "choices": [],
            "next": {"task_id": drawn["task_id"], "chosen_by": "the registered draw", "words": []},
        }
        self.save(state)
        self.log("opened", chosen_by="host", registration=str(self.registration), pool={"suite": registered["suite"], "tasks": len(tasks), "sha256": registered["pool"]["sha256"]},
                 dimensions=list(DIMENSIONS), preference=PREFERENCE, library=registered["initial_library"], what="the dimensions of a comparison are on record before the first draw; no family is defined")
        self.log("first_task_drawn", chosen_by="rule", seed=int(registered["draw"]["seed"]), instance_seed=int(registered["draw"]["instance_seed"]), seed_rule=registered["draw"]["rule"], distinct_instructions=drawn["instructions"],
                 instruction=drawn["instruction"], tasks_with_it=drawn["tasks_with_it"], instance_drawn=drawn["instance_drawn"], task_id=drawn["task_id"], task=task_name(drawn["task_id"]), scene=chosen["scene"],
                 rule="friday_agent.sequence.first_task: uniformly from the distinct instructions in the order of their text; the scene of an instruction that several tasks share by a second seed")
        return {"first": {"task_id": drawn["task_id"], "task": task_name(drawn["task_id"]), "language": chosen["language"], "scene": chosen["scene"], "plan": chosen["plan"]},
                "distinct_instructions": drawn["instructions"], "tasks_with_the_instruction": drawn["tasks_with_it"], "instance_drawn": drawn["instance_drawn"]}

    # ------------------------------------------------------------------------------- the registration of a task's cycle
    def sheet(self, name: str) -> dict[str, Any]:
        """The host's sheet of one task: what its cycle's registration needs that the host establishes from the benchmark (kept on the host)."""
        path = self.dir / "sheets" / f"{name}.host.json"
        if not path.is_file():
            raise Refused(f"the host's sheet of {name} is not written ({path.name}): its starts, its looks and what it places are established before its cycle is registered")
        told = json.loads(path.read_text(encoding="utf-8"))
        missing = [key for key in SHEET_FIELDS if key not in told]
        if missing:
            raise Refused(f"the sheet of {name} lacks: {', '.join(missing)}")
        return told

    def cycle_registration(self) -> dict[str, Any]:
        """Write the registration of the cycle of the task that is next, by a fixed rule (CPU; once for a task).

        From the sequence's registration (the terms every task has), the host's sheet of the task, the library as it
        stands, and the tasks before it: their parts, their development cases with the scenes of their trials, and
        their valid development runs, which are the authorized development records a later Curator is given.
        """
        from friday_agent import cycle_host, quality_principles

        registered, state = self.reg(), self.load()
        coming = state.get("next")
        if coming is None:
            raise Refused("no task is next: the task before it has no boundary on record, or the sequence has its tasks")
        if len(state["tasks"]) >= int(registered.get("tasks", TASKS)):
            raise Refused("the sequence has its tasks")
        number = len(state["tasks"]) + 1
        name = task_name(coming["task_id"])
        sheet = self.sheet(name)
        tag = f"{self.tag}{'abcdefgh'[number - 1]}"
        terms = registered["terms"]
        principles = quality_principles.record(int(registered["quality_principles"]["version"]))
        if principles["sha256"] != registered["quality_principles"]["sha256"]:
            raise Refused("the quality principles of this code are not the version the sequence registered")
        tasks: dict[str, Any] = {}
        plans: dict[str, str] = {}
        cases: dict[str, Any] = {}
        history: dict[str, Any] = {}
        placed: dict[str, Any] = {}
        moved: dict[str, Any] = {}
        cycles = []
        for earlier in state["tasks"]:
            before = self.sheet(earlier["name"])
            plans[earlier["name"]], placed[earlier["name"]], moved[earlier["name"]] = before["plan"], before["placed"], before["moved_thing"]
            if earlier.get("part") is None:
                continue      # a task with no runnable submission has no part a later session could be given
            tasks[earlier["name"]] = {"language": before["language"], "preferences": [], "part_session": earlier["part"]}
            told = json.loads((self.host / earlier["cycle_dir"] / "state.json").read_text(encoding="utf-8"))
            cases[earlier["name"]] = cases_of_an_earlier_task(before, told)
            for run, info in told["runs"].items():
                if info.get("valid") and info.get("kind") != "publication" and run not in history:
                    history[run] = {**{key: info.get(key) for key in ("task", "session", "package", "cases", "case", "scene", "valid", "handed_case")}, "kind": "history", "handed_as": info.get("handed_as") or run, "attempt": 1, "slot": None}
            cycles.append({"dir": earlier["cycle_dir"], "tag": earlier["tag"], "task": earlier["name"]})
        plans, placed, moved = ({task: told for task, told in book.items() if task in tasks} for book in (plans, placed, moved))
        tasks[name] = {"language": sheet["language"], "preferences": []}
        plans[name], placed[name], moved[name] = sheet["plan"], sheet["placed"], sheet["moved_thing"]
        cases[name] = {case: {"cases": sheet["cases_label"], "scene": "a development start of the benchmark, as it is"} for case in sheet["starts"]}
        version = state["library"][-1]
        # Framework 0.43.0: a sequence may register its cycles with the fifth version of the cycle's harness (`cycle_harness: 5`):
        # the ordinary development start of a task is drawn here, by the registered seed, before anything of the task runs.
        harness = int(registered.get("cycle_harness", 4))
        if harness not in (4, 5):
            raise Refused("a sequence registers its cycles with the fourth or the fifth version of the cycle's harness (`cycle_harness`)")
        five: dict[str, Any] = {}
        if harness == 5:
            from friday_agent import cycle_five

            drawn = terms["pilot"].get("ordinary") or {}
            if "seed" not in drawn or "scene_requests" not in terms:
                raise Refused("a sequence of the fifth version registers the seed of the ordinary start of a task (`terms.pilot.ordinary.seed`) and how a scene is asked for (`terms.scene_requests`)")
            start = cycle_five.draw_ordinary(sorted(sheet["starts"]), first=sheet["first_start"], seed=int(drawn["seed"]) + number)
            five = {"late": {"revisions": int((terms["pilot"].get("late") or {}).get("revisions", cycle_five.LATE_REVISIONS))},
                    "ordinary": {"start": start, "seed": int(drawn["seed"]), "task_number": number, "rule": "friday_agent.cycle_five.draw_ordinary: from the registered development starts other than the first, in the order of their names, by a digest of the registered seed and the number of the task"}}
        actor = actor_harness_term(registered, harness)
        told = {
            "entry": "registration", "round": registered["round"], "by": self.by, "registered_at": time.strftime("%F %T %Z"), "framework_version": friday_agent.FRAMEWORK_VERSION,
            "what": f"task {number} of the sequence {self.tag}: one cycle of the {'fifth' if registered.get('cycle_harness') == 5 else 'fourth'} version of the cycle's harness, from the first program of a task that was never prepared to the Curator's decision",
            "instructions": list(registered["instructions"]), "sequence": {"registration": self.registration.name, "task_number": number, "of": int(registered.get("tasks", TASKS)), "chosen_by": coming["chosen_by"]},
            "tag": tag, "cycle_dir": f"{registered['dir']}-{tag}", "library_dir": registered["library_dir"], "cycle_harness": harness, "actor_harness": actor,
            "quality_principles": dict(registered["quality_principles"]), "quality_feedback": {"requests_at_a_hand_over": 0, "answers": "by rule, for every development run", "told_to_a_role": "the primary reading (evaluation version 8)", "kept_on_the_host": "the sensitivity reading"},
            "learning_task": {"name": name, "suite": registered["suite"], "task_id": sheet["task_id"], "plan": sheet["plan"], "language": sheet["language"], "preferences": [], "starts_with": "no part: the task was never prepared"},
            "tasks": tasks, "plans": plans, "cases": cases,
            "starts": {"development": {case: dict(start) for case, start in sheet["starts"].items()}, "rule": registered["starts"]["rule"], "cases": sheet["cases_label"]},
            "scene_operations": {"starts": sorted(sheet["starts"]), "movable": list(sheet["movable"]), "references": list(sheet["references"]), **{key: terms["scene_operations"][key] for key in ("max_offset_m", "max_operations", "max_trials_per_proposal")}},
            "limits": dict(terms["limits"]), "passes": {"at_most": int(terms["pilot"]["challenge"]["questions"]), "what": "one pass for each question of the Proposer"},
            "pilot": {"first": {"start": sheet["first_start"], "revisions": int(terms["pilot"]["first"]["revisions"])}, "challenge": dict(terms["pilot"]["challenge"]), "curator": dict(terms["pilot"]["curator"]), **five},
            **({"scene_requests": dict(terms["scene_requests"])} if harness == 5 else {}),
            "estimates_tokens": dict(terms["estimates_tokens"]), "allowances_tokens": dict(terms["allowances_tokens"]), "left_for_later_tokens": {"pass_proposer": 0, "pass_actor": 0, "adaptation": 0, "request": 0, "curator": 0},
            "reserve_tokens": 0, "wall_clock_s": dict(terms["wall_clock_s"]), "ledger_account": registered["ledger_account"],
            "baseline": {"cases": [sheet["first_start"]], "what": "the first program runs once from its one development start"},
            "revision_tests": {"plain_starts": [sheet["first_start"]], "what": "a frozen revision runs once from each trial of its pass and once from the start the first program was developed from"},
            "publication": {"rule": "friday_agent.cycle_four: the matched runs of a candidate's checks, read by friday_agent.library.decide", "regression": "none: the library is this sequence's own"},
            "scoring": {**dict(terms["scoring"]), "moved_thing": moved, "placed": placed},
            "score_script": terms["score_script"], "retry": {"invalid_runs": 1}, "scope_comparison": True, "matched_runs": terms.get("matched_runs", "made_anew"),
            "common_package": dict(registered["common_package"]), "tools_unavailable_on_this_host": dict(registered.get("tools_unavailable_on_this_host") or {}),
            "start": {"published": version, "packages": dict(state["packages"]), "part": None},
            "history": history, "history_cycles": cycles, "researcher_input_before_the_cycle": [],
            "export_cache": registered["export_cache"], "export_workers": int(registered.get("export_workers", 8)),
            "host_scripts": list(registered["host_scripts"]), "world": None if self.world_file is None else str(self.world_file),
            "words_no_actor_workspace_may_hold": list(coming.get("words") or ()),
            "development_clock": dict(registered["development_clock"]), "tokens": dict(registered["tokens"]),
        }
        record = cycle_host.host_record(scripts=told["host_scripts"], world=self.world_file)
        told["host"] = {key: record[key] for key in ("sha256", "framework_version", "framework_sources_sha256", "driver", "scripts", "simulator_adapter", "host_plans") if key in record}
        # Framework 0.42.2: the terms an addendum added to the sequence hold for every cycle that is registered after it.
        told.update({key: registered[key] for key in SEQUENCE_ADDENDUM_TERMS if key in registered})
        path = self.host / f"registration-{tag}.json"
        if path.exists():
            raise Refused(f"{path.name} exists: the registration of a cycle is written once")
        path.write_text(json.dumps(told, indent=1), encoding="utf-8")
        path.chmod(0o600)
        entry = {"number": number, "name": name, "task_id": sheet["task_id"], "plan": sheet["plan"], "language": sheet["language"], "tag": tag, "cycle_dir": told["cycle_dir"], "registration": path.name,
                 "library_before": version, "chosen_by": coming["chosen_by"], "part": None, "boundary": None}
        state["tasks"].append(entry)
        state["next"] = None
        self.save(state)
        self.log("task_registered", chosen_by="host", task=name, number=number, tag=tag, registration=path.name, registration_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), library=version, host_sha256=told["host"]["sha256"],
                 tasks_before=sorted(task for task in tasks if task != name), history_runs=len(history))
        return {"task": name, "number": number, "tag": tag, "registration": str(path), "library": version, "host_sha256": told["host"]["sha256"]}

    # ------------------------------------------------------------------------------- the boundary after a task
    def boundary(self) -> dict[str, Any]:
        """Put the boundary after the task whose cycle has stopped on record: the library before and after, the frontier as it then stands, and what the task's programs took from the library (CPU).

        The library is frozen as it is: a version is written once and read back against its digest. What the task's
        own programs took from the library they were given is read once more (:meth:`Curation.frontier_uses`: from
        the source, from what the sessions said, and from the public records of the task's own runs) and entered into
        the frontier, which is then copied as it stands, once, for this boundary: "Freeze this record before the next
        Actor session."
        """
        from friday_agent import cycle_four

        state = self.load()
        entry = next((item for item in state["tasks"] if item["boundary"] is None), None)
        if entry is None:
            raise Refused("no task awaits its boundary")
        cycle = self.cycle_of(entry)
        told = cycle.load()
        step = cycle.next_step(told)
        if step["step"] != "stop":
            raise Refused(f"the cycle of {entry['name']} has not stopped: {step}")
        if "stopped" not in told:
            cycle.close_cycle()
            told = cycle.load()
        book = told.get("pilot") or {}
        first = book.get("first") or {}
        after = told["published"]
        record = library.read_version(self.library, after)
        before_dir = self.library / entry["library_before"] / library.PACKAGE_DIR
        first_part = (told.get("snapshots") or {}).get("first_part")
        uptake: dict[str, Any] = {"first_program": first_part, "program": told.get("part"), "read": None, "read_of_the_program_that_runs": None, "executed": {}}
        for key, part in (("read", first_part), ("read_of_the_program_that_runs", told.get("part"))):
            if part is not None:
                out = cycle.out_dir(part)
                uptake[key] = cycle_four.uptake_of((out / "program.py").read_text(encoding="utf-8"), json.loads((out / "skill_model.json").read_text(encoding="utf-8")), before_dir)
        # The uses of the entries the task was given, with the runs that reached them, as the frontier holds them from here on.
        with_library_before = {**told, "published": entry["library_before"]}
        uptake["executed"] = cycle.frontier_uses(with_library_before) if told.get("part") is not None else {}
        frontier = cycle.frontier()
        (self.dir / "frontier").mkdir(exist_ok=True)
        frozen = self.dir / "frontier" / f"after-{entry['number']}-{entry['name']}.json"
        if frozen.exists():
            raise Refused(f"{frozen.name} exists: the frontier at a boundary is written once")
        frozen.write_text(json.dumps(frontier, indent=1, sort_keys=True), encoding="utf-8")
        frozen.chmod(0o400)
        # Framework 0.43.1 (the user, 2026-12-05, PROJECT.md D111): a counterexample to the program of an earlier task that a check of
        # this cycle exposed stays on record at the boundary as a repair that is pending, against the program, the version of the
        # library and the development start that produced it. "Defer reopening the earlier task's Actor to a separate decision."
        pending = [{key: item.get(key) for key in ("task", "start", "cases", "part", "program", "bundle", "library", "library_version", "library_sha256", "run", "signs", "check", "route", "cycle", "accounted")}
                   for item in (book.get("late") or {}).get("found") or () if item.get("repair") == "pending"]
        entry.update(
            part=told.get("part"), first_frozen=first.get("frozen"), stopped_at=first.get("stopped"), library_after=after,
            boundary={"time": time.time(), "library_before": entry["library_before"], "library_after": after, "library_after_snapshot_sha256": record["snapshot_sha256"], "decision": (told.get("settled") or {}).get("decision"),
                      "settled": book.get("settled") or [], "round": book.get("round"), "questions": len(book.get("questions") or ()), "uptake": uptake,
                      "frontier": {"file": str(frozen), "sha256": hashlib.sha256(frozen.read_bytes()).hexdigest(), "entries": sorted(frontier["entries"])},
                      **({"pending_repairs": pending} if pending else {}),
                      # Framework 0.43.2 (PROJECT.md D112): the tasks whose replacement verification is pending for want of an eligible case, the
                      # host's own check from the ordinary start for each version it ran, and how many questions were asked and trials executed.
                      **({"replacement_pending": list(book["replacement_pending"])} if book.get("replacement_pending") else {}),
                      # Framework 0.43.3 (PROJECT.md D113): the host's check version by version, with the result of the version that runs now and
                      # the failures of versions that had no revision left (0.43.2 carried `still_fails` of an earlier version with nothing that
                      # said what the final version did); and the counts by the one rule the driver's status and the report by activity use:
                      # a retest of an open question is no question of the task, and an attempt whose record is not valid is told as such.
                      **({"ordinary_start": {**{key: (book["ordinary"] or {}).get(key) for key in ("start", "program", "run", "signs", "reruns", "still_fails")}, **(cycle.ordinary_report(told) or {})}} if book.get("ordinary") else {}),
                      **self._counts(cycle, told, book)},
        )
        if after not in state["library"]:
            state["library"].append(after)
        state["packages"] = dict(told["packages"])
        self.save(state)
        self.log("boundary", chosen_by="host", task=entry["name"], number=entry["number"], library_before=entry["library_before"], library_after=after, first_frozen=first.get("frozen"), stopped_at=first.get("stopped"),
                 frontier={"file": frozen.name, "sha256": entry["boundary"]["frontier"]["sha256"], "entries": sorted(frontier["entries"])},
                 uptake={"first_program": first_part, "incorporated_by_the_first_program": (uptake["read"] or {}).get("incorporated"), "derived_by_the_first_program": len((uptake["read"] or {}).get("derived") or ()),
                         "executed": uptake["executed"]},
                 **({"pending_repairs": pending, "what_is_pending": "a counterexample to the program of an earlier task, found by a check of this cycle; no session of that task's Actor was opened, and whether one is opened is decided apart"} if pending else {}))
        return {"task": entry["name"], "library_before": entry["library_before"], "library_after": after, "first_frozen": bool(first.get("frozen")), "stopped_at": first.get("stopped"),
                "frontier": sorted(frontier["entries"]), "uptake": {"incorporated": (uptake["read"] or {}).get("incorporated"), "executed": uptake["executed"]}}

    @staticmethod
    def _counts(cycle: Any, told: Mapping[str, Any], book: Mapping[str, Any]) -> dict[str, Any]:
        """The counts a boundary keeps of the questions and the trials of a task. In a cycle of the fifth version, by the rule of the cycle itself (framework 0.43.3)."""
        if not cycle.fifth:
            return {"questions_asked": sum(1 for question in book.get("questions") or () if question.get("retest_of") is None), "questions_unanswered": sum(1 for question in book.get("questions") or () if question.get("unanswered")),
                    "trials_executed": sum(1 for info in (told.get("runs") or {}).values() if info.get("kind") == "trial" and info.get("valid"))}
        counted = cycle.question_counts(told)
        return {"questions_asked": counted["asked"], "questions_unanswered": counted["unanswered"], "questions_answered_by_a_run": counted["answered_by_a_run"], "retests_of_an_open_question": counted["retests_of_an_open_question"],
                "retests_unanswered": counted["retests_unanswered"], "trials_executed": counted["trials_executed"], "episodes_attempted": counted["episodes_attempted"], "episodes_not_valid": counted["episodes_not_valid"]}

    # ------------------------------------------------------------------------------- the choice of the next task
    def left(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """One task for each instruction of the pool that differs from every learned one: the only task with it, or the one the registered seed of the scene draws."""
        registered = self.reg()
        tasks = pool(registered["suite"])
        by_id = {task["id"]: task for task in tasks}
        said = {by_id[item["task_id"]]["language"] for item in state["tasks"]}
        seed = int(registered["draw"]["instance_seed"])
        return [by_id[instance_of(ids, seed)] for language, ids in distinct_instructions(tasks).items() if language not in said]

    def learned(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        registered = self.reg()
        by_id = {task["id"]: task for task in pool(registered["suite"])}
        return [by_id[item["task_id"]] for item in state["tasks"]]

    def choice_due(self, state: Mapping[str, Any]) -> bool:
        registered = self.reg()
        return bool(state["tasks"]) and all(item["boundary"] is not None for item in state["tasks"]) and state.get("next") is None and len(state["tasks"]) < int(registered.get("tasks", TASKS))

    def choice_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of the session that chooses the next task (CPU): the frozen library, the history, the tasks that are left."""
        from friday_agent.transfer_round import LIBRARY_SCOPE_FILE

        registered, state = self.reg(), self.load()
        if not self.choice_due(state):
            raise Refused("no choice of a next task is due: a task awaits its boundary, a task is next already, or the sequence has its tasks")
        if state.get("open_choice"):
            raise Refused(f"the session {state['open_choice']['session']} is open: its choice is taken first")
        last = state["tasks"][-1]
        cycle = self.cycle_of(last)
        told = cycle.load()
        version = state["library"][-1]
        left = self.left(state)
        if not left:
            raise Refused("no task is left whose instruction differs from the learned ones")
        places = self.where()
        workspace, session_dir = development._workspace(places, session), development._session_dir(places, session)
        workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
        (workspace / "out").mkdir(mode=0o700)
        shutil.copytree(self.library / version / library.PACKAGE_DIR, workspace / "library")
        from friday_agent import cycle_four

        (workspace / LIBRARY_SCOPE_FILE).write_text(cycle.scope_text({**told, "published": version}), encoding="utf-8")
        code_only = registered.get("late_ideas") is True
        frontier = cycle.frontier()
        (workspace / cycle_four.FRONTIER_FILE).write_text(cycle_four.frontier_text(frontier["entries"], languages={item["name"]: item["language"] for item in state["tasks"]}, for_choice=code_only), encoding="utf-8")
        (workspace / "history.md").write_text(cycle.history(told, summaries=not code_only)["text"], encoding="utf-8")
        (workspace / "tasks.md").write_text(tasks_text(left, self.learned(state)), encoding="utf-8")
        allowance = int(registered["terms"]["allowances_tokens"]["choice"])
        text = choice_text(version=version, allowance_tokens=allowance, with_code_only=code_only)
        if corrects:
            refusals = json.loads((self.dir / "choices" / f"{corrects}.refusals.json").read_text(encoding="utf-8"))
            text = text.rstrip("\n") + "\n\n## What the host refused\n\nYour last choice was refused. The refusals, as texts about your file:\n\n" + "".join(f"- {line}\n" for line in refusals)
        (workspace / "task.md").write_text(text, encoding="utf-8")
        found = learning_cycle.leaks(workspace, cycle.sealed_words())
        if found:
            shutil.rmtree(workspace)
            raise Refused("the workspace of the choice would hold what it may not: " + "; ".join(found[:6]))
        # Framework 0.42.2: what the host's own records hold of the ideas without code and of the notes is not given (above).
        # What a role wrote elsewhere in its own words is not rewritten: where a file of the workspace holds the name of
        # such an idea, the host says so in its record of the session.
        kept_out = sorted({entry["name"] for entry in frontier["entries"].values() if cycle_four.idea_only(entry)} | {str(note["words"].get("name")) for note in frontier.get("notes") or ()}) if code_only else []
        named = sorted({f"{name}: {path.relative_to(workspace)}" for name in kept_out for path in workspace.rglob("*") if path.is_file() and path.suffix in (".md", ".py", ".json") and name in path.read_text(encoding="utf-8", errors="ignore")})
        handed = {
            "session": session, "role": "curator", "scope": "choice_of_the_next_task_of_a_sequence", "trigger": "next_task", "version": version, "left": [task_name(task["id"]) for task in left],
            "allowance_tokens": allowance, "session_prompts": {"system": CHOICE_SYSTEM, "prompt": learning_cycle.PROMPT}, "framework_version": friday_agent.FRAMEWORK_VERSION,
            "workspace": str(workspace), "time": time.time(), "files": learning_cycle._close(workspace), "corrects": corrects,
            **({"ideas_and_notes_kept_out": kept_out, "names_of_them_in_a_file_a_role_wrote": named} if code_only else {}),
        }
        development._private_json(session_dir / "handover.json", handed)
        state["open_choice"] = {"session": session, "after": last["name"], "left": handed["left"], "corrects": corrects}
        self.save(state)
        self.log("choice_prepared", chosen_by="rule", session=session, after=last["name"], library=version, left=handed["left"], corrects=corrects, files=len(handed["files"]))
        return {"session": session, "library": version, "left": handed["left"], "files": len(handed["files"])}

    def choice_run(self, session: str) -> dict[str, Any]:
        """Run the prepared session that chooses the next task (a model session: started by the operator after a notice)."""
        from friday_agent.campaign import load_campaign
        from friday_agent.ledger import UsageLedger

        registered = self.reg()
        campaign = load_campaign(Path(friday_agent.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
        ledger = UsageLedger.open(self.ledger_file, campaign=campaign)
        account = registered["ledger_account"]
        allowance = int(registered["terms"]["allowances_tokens"]["choice"])
        told = learning_cycle.run_role(
            self.where(), campaign, session=session, role="curator", ledger=ledger, estimate_tokens=int(registered["terms"]["estimates_tokens"]["choice"]),
            wall_clock_s=float(registered["terms"]["wall_clock_s"]["choice"]), stop_margin_tokens=max(0, ledger.room_tokens(account) - allowance), account=account,
        )
        return {key: told.get(key) for key in ("session", "role", "status", "reasons", "usage", "model_reported", "effort_sent", "reconciled", "handed_over")}

    def choice_take(self, session: str) -> dict[str, Any]:
        """Read the choice a session handed over (CPU): the task that is next, with the reason kept on the host and out of every later Actor's workspace."""
        state = self.load()
        opened = state.get("open_choice") or {}
        if opened.get("session") != session:
            raise Refused(f"session {session} is not the open session of a choice")
        places = self.where()
        handed, unread = learning_cycle.read_hand_over(development._session_dir(places, session) / "actor_out", CHOICE_FILE)
        refusals = unread or choice_refusals(handed, left=opened["left"])
        (self.dir / "choices").mkdir(exist_ok=True)
        if refusals:
            (self.dir / "choices" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            state["open_choice"] = None
            state["last_refused_choice"] = session
            self.save(state)
            self.log("choice_refused", chosen_by="host", session=session, refusals=refusals)
            return {"session": session, "refusals": refusals}
        (self.dir / "choices" / f"{session}.host.json").write_text(json.dumps(handed, indent=1), encoding="utf-8")
        task_id = int(handed["task"][1:])
        shared = next(ids for ids in distinct_instructions(pool(self.reg()["suite"])).values() if task_id in ids)
        state["choices"].append({"session": session, "after": opened["after"], "task": handed["task"], "tasks_with_the_instruction": list(shared), "instance_drawn": len(shared) > 1, "left": len(opened["left"]), "alternatives": [dict(item) for item in handed["alternatives"]], "preserves": handed["preserves"],
                                 "changes": handed["changes"], "reason": handed["reason"], "limitation": handed.get("limitation"), "time": time.time()})
        state["next"] = {"task_id": task_id, "chosen_by": f"curator:{session}", "words": reason_words(handed)}
        state["open_choice"] = None
        state.pop("last_refused_choice", None)
        self.save(state)
        self.log("next_task_chosen", chosen_by=f"curator:{session}", session=session, after=opened["after"], task=handed["task"], tasks_with_the_instruction=list(shared), instance_drawn=len(shared) > 1, left=len(opened["left"]), alternatives=[dict(item) for item in handed["alternatives"]],
                 preserves=handed["preserves"], changes=handed["changes"], reason=handed["reason"], limitation=handed.get("limitation"),
                 what="recorded before the next Actor session; kept on the host, and scanned for in the workspace of every later Actor session of the task")
        return {"session": session, "task": handed["task"], "refusals": []}

    # ------------------------------------------------------------------------------- reading
    def status(self) -> dict[str, Any]:
        state = self.load()
        told = {"library": state["library"], "next": {key: state["next"][key] for key in ("task_id", "chosen_by")} if state.get("next") else None, "open_choice": state.get("open_choice"),
                "choice_due": self.choice_due(state), "tasks": []}
        for entry in state["tasks"]:
            item = {key: entry.get(key) for key in ("number", "name", "tag", "library_before", "library_after", "part", "stopped_at")}
            if entry["boundary"] is None:
                cycle = self.cycle_of(entry)
                item["next_step"] = cycle.next_step() if (cycle.cycle / "state.json").exists() else {"step": "open_cycle"}
            told["tasks"].append(item)
        # Framework 0.43.1: the repairs that are pending against the program of an earlier task, by the cycle that found each.
        pending = [{**repair, "found_in": entry["name"]} for entry in state["tasks"] for repair in (entry.get("boundary") or {}).get("pending_repairs") or ()]
        if pending:
            told["pending_repairs"] = pending
        # Framework 0.43.2: the tasks whose replacement verification is pending, by the cycle that put it on record.
        waiting = [{**item, "found_in": entry["name"]} for entry in state["tasks"] for item in (entry.get("boundary") or {}).get("replacement_pending") or ()]
        if waiting:
            told["replacement_pending"] = waiting
        return told


def main(arguments: Listed[str] | None = None) -> int:
    """``python -m friday_agent.sequence --registration R --run-root ROOT --config-dir C --ledger L [--tools T] [--world W] STEP [ARGUMENT ...]`` (CPU steps; `choice_run` starts a model session)."""
    import argparse

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--registration", required=True, type=Path)
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--tools", type=Path)
    parser.add_argument("--world", type=Path)
    parser.add_argument("step")
    parser.add_argument("arguments", nargs="*")
    options = parser.parse_args(arguments)
    made = Sequence(options.registration, root=options.run_root, config=options.config_dir, ledger=options.ledger, tools=options.tools, world=options.world)
    step = getattr(made, options.step, None)
    if step is None or options.step.startswith("_") or options.step in ("reg", "where", "load", "save", "log", "entries", "cycle_of", "sheet", "left", "learned", "choice_due"):
        parser.error(f"{options.step} is no step of a sequence")
    try:
        # Framework 0.45.0: a sequence whose cycles are of the fifth version tells an identity as those cycles do.
        with library.identity_rule(made.reg().get("identity_rule", library.IDENTITY_RULES[0]), bound_names=int(made.reg().get("cycle_harness", 4)) >= 5):
            told = step(*options.arguments)
    except Refused as refused:
        print(json.dumps({"refused": str(refused)}, indent=1))
        return 2
    print(json.dumps(told, indent=1, default=str))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
