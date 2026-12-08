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

What is here, on the CPU and without a model call of its own:

- **The pool** (:func:`pool`): every task of a registered pool of the benchmark, from its own definition files, with
  the instruction the robot is told and the scene the benchmark names it by.
- **The families** (:func:`families`, :func:`eligible`): by a registered rule, fixed before anything is run. The rule
  ``scene`` takes the benchmark's own grouping: the tasks that are set in one scene. A family is eligible when it holds
  at least three tasks whose instructions differ.
- **The draw** (:func:`draw`): the first task, from the eligible tasks in the order of their numbers, by a digest of
  the registered seed. The same seed and the same pool give the same task on any machine.
- **The order** (:class:`Sequence`): each task is one cycle of the fourth version of the cycle's harness
  (:mod:`friday_agent.cycle_four`), registered by a fixed rule from the sequence's own registration, the host's sheet
  of the task and the library as it stands (:meth:`Sequence.cycle_registration`). After a task the library is frozen as
  it is (a version is written once) and the boundary is put on record: the library before and after, what the task's
  fresh Actor took from the library it was given and what its runs executed of it (:meth:`Sequence.boundary`). The
  next task is chosen by a session of the role that maintains the library, from the instructions of the tasks of the
  family that are left, the frozen library and the development history (:meth:`Sequence.choice_prepare`,
  :meth:`Sequence.choice_take`). Its reason is kept on the host: the preparation of the next task is given the task and
  the library, and its workspace is scanned for the sentences of the reason before a session starts.

Nothing here names a task, a thing or a skill.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import time
from collections.abc import Mapping, Sequence as Listed
from pathlib import Path
from typing import Any

import friday_agent
from friday_agent import development, learning_cycle, library, skill_package

FAMILY_RULES = ("scene",)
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

Friday learns a sequence of tasks of one family, one after another, with one skill library. A later task is prepared
with the library as it is published then: the session that prepares it is given the library and decides from that
what to use. You maintain that library. It is frozen now as version `{version}`, and you choose which task of the
family is learned next.

## What you are given

- `library/`: version `{version}`, as published, and `library_scope.md`, the host's record of where each of its
  entries has run.
- `history.md`: the development history of the task(s) learned so far: the versions of each part, every development
  run on record with the scene it began from, every question put to a trial and what became of it, and every candidate
  of the library with the host's decision.
- `tasks.md`: the tasks of the family that have not been learned, each with the instruction the robot is told. They
  are set in the scene the earlier task(s) were set in.

## What you hand over

Write `/work/out/{file}`, one JSON object:

- `task`: the name of one task of `tasks.md`.
- `reason`: why this task next, in a few sentences.
- `expects`: what of the library, if anything, you expect the session that prepares that task to find of use, or
  `"nothing"`.

Your choice is yours: nothing here says which task is the better one. What you write is kept on the host. The session
that prepares the task is told the task and is given the library, and nothing of your reason or of what you expect.

This session may use {allowance:,} tokens; a session that reaches that is stopped, and what `/work/out` holds then is
what is taken.
"""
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


def task_name(task_id: int) -> str:
    """The name a task of a pool has in a sequence's records: a letter and its number, which says nothing of what the task is."""
    return f"t{int(task_id):02d}"


# ----------------------------------------------------------------------------------- the choice of the next task
def choice_text(*, version: str, allowance_tokens: int) -> str:
    return CHOICE_TEXT.format(version=version, file=CHOICE_FILE, allowance=int(allowance_tokens))


def tasks_text(left: Listed[Mapping[str, Any]]) -> str:
    lines = ["# The tasks of the family that have not been learned", "", "Each with the instruction the robot is told. The order is the order of their names and says nothing else.", ""]
    lines += [f'- `{task_name(task["id"])}`: "{task["language"]}"' for task in sorted(left, key=lambda item: item["id"])]
    return "\n".join([*lines, ""])


def choice_refusals(handed: Any, *, left: Listed[str]) -> list[str]:
    """Why a choice of the next task cannot be taken, as texts about the file; empty when it can."""
    if not isinstance(handed, Mapping):
        return [f"`{CHOICE_FILE}` is one JSON object"]
    found = []
    if handed.get("task") not in left:
        found.append(f"`task` is one of the tasks of `tasks.md`: {sorted(left)}")
    found += [f"`{key}` is a text that says something" for key in ("reason", "expects") if not isinstance(handed.get(key), str) or not handed[key].strip()]
    return found


def reason_words(handed: Mapping[str, Any]) -> list[str]:
    """The sentences of a choice's reason and expectation that may be in no file of a later Actor's workspace."""
    found = []
    for key in ("reason", "expects"):
        for sentence in _SENTENCE.split(" ".join(str(handed.get(key) or "").split())):
            if len(sentence) >= REASON_SENTENCE_LENGTH:
                found.append(sentence)
    return found


# ----------------------------------------------------------------------------------- what a first program took from its library
def uptake_of(program: str, declaration: Mapping[str, Any], package_dir: Path | str, *, common_file: str) -> dict[str, Any]:
    """What the code a session handed over takes from the library it was given, read from the source. Static.

    The entries of the catalog its declaration registers, and the functions of the library (the common file apart)
    that its program calls and does not define itself: for each, the function of the program that calls it and whether
    that function is one the declaration names or one such a function reaches. The call resolves to the library's
    function when the package and the program run as one source.
    """
    tree = ast.parse(program)
    own = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)}
    of_package = {name: told for name, told in library.package_functions(package_dir).items() if told["file"] != common_file}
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
    return {"library_holds": {"shared_skills": shared, "functions": sorted(of_package)}, "registered_from_the_catalog": registered, "functions_called": functions,
            "incorporated": sorted([*registered, *[name for name, told in functions.items() if told["reached_from_the_declaration"]]])}


# ----------------------------------------------------------------------------------- the sequence on the host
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
        return json.loads(self.registration.read_text(encoding="utf-8"))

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
        """Write the first state of the sequence: the pool, the families by the registered rule, the draw of the first task, the empty library. Done once (CPU)."""
        registered = self.reg()
        if (self.dir / STATE_FILE).exists():
            raise Refused("this sequence is open: its state is on record")
        tasks = pool(registered["suite"])
        if hashlib.sha256(json.dumps(tasks, sort_keys=True).encode("utf-8")).hexdigest() != registered["pool"]["sha256"]:
            raise Refused("the pool of the benchmark is not the pool that was registered")
        found = families(tasks, registered["family_rule"])
        allowed = eligible(found, tasks, at_least=int(registered.get("distinct_tasks", DISTINCT_TASKS)))
        candidates = sorted(task for ids in allowed.values() for task in ids)
        seed = int(registered["draw"]["seed"])
        first = draw(candidates, seed)
        chosen = next(task for task in tasks if task["id"] == first)
        family = chosen["scene"]
        record = library.read_version(self.library, registered["initial_library"]["version"])
        if record["shared_skills"] or record["snapshot_sha256"] != registered["initial_library"]["snapshot_sha256"]:
            raise Refused("the library the sequence starts with is not the registered empty one")
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        state = {
            "family": family, "family_tasks": allowed[family], "tasks": [], "library": [registered["initial_library"]["version"]],
            "packages": {registered["initial_library"]["version"]: registered["initial_library"]["label"]}, "choices": [], "next": {"task_id": first, "chosen_by": "the registered draw", "words": []},
        }
        self.save(state)
        self.log("opened", chosen_by="host", registration=str(self.registration), pool={"suite": registered["suite"], "tasks": len(tasks), "sha256": registered["pool"]["sha256"]},
                 family_rule=registered["family_rule"], families={name: len(ids) for name, ids in found.items()}, eligible_families=sorted(allowed), eligible_tasks=len(candidates),
                 library=registered["initial_library"])
        self.log("first_task_drawn", chosen_by="rule", seed=seed, seed_rule=registered["draw"]["rule"], candidates=len(candidates), task_id=first, task=task_name(first), family=family, family_tasks=allowed[family],
                 rule="friday_agent.sequence.draw: the eligible tasks in the order of their numbers, by a digest of the seed")
        return {"family": family, "family_tasks": allowed[family], "first": {"task_id": first, "task": task_name(first), "language": chosen["language"], "plan": chosen["plan"]}}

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
            cases[earlier["name"]] = {case: {"cases": before["cases_label"], "scene": "a development start of the benchmark, as it is"} for case in before["starts"]}
            told = json.loads((self.host / earlier["cycle_dir"] / "state.json").read_text(encoding="utf-8"))
            for neutral, trial in told["trials"].items():
                if trial.get("scene_of_the_trial"):
                    cases[earlier["name"]][neutral] = {"cases": trial["cases"], "scene": trial["words"]}
            for run, info in told["runs"].items():
                if info.get("valid") and info.get("kind") != "publication" and run not in history:
                    history[run] = {**{key: info.get(key) for key in ("task", "session", "package", "cases", "case", "scene", "valid", "handed_case")}, "kind": "history", "handed_as": info.get("handed_as") or run, "attempt": 1, "slot": None}
            cycles.append({"dir": earlier["cycle_dir"], "tag": earlier["tag"], "task": earlier["name"]})
        plans, placed, moved = ({task: told for task, told in book.items() if task in tasks} for book in (plans, placed, moved))
        tasks[name] = {"language": sheet["language"], "preferences": []}
        plans[name], placed[name], moved[name] = sheet["plan"], sheet["placed"], sheet["moved_thing"]
        cases[name] = {case: {"cases": sheet["cases_label"], "scene": "a development start of the benchmark, as it is"} for case in sheet["starts"]}
        version = state["library"][-1]
        told = {
            "entry": "registration", "round": registered["round"], "by": self.by, "registered_at": time.strftime("%F %T %Z"), "framework_version": friday_agent.FRAMEWORK_VERSION,
            "what": f"task {number} of the sequence {self.tag}: one cycle of the fourth version of the cycle's harness, from the first program of a task that was never prepared to the Curator's decision",
            "instructions": list(registered["instructions"]), "sequence": {"registration": self.registration.name, "task_number": number, "of": int(registered.get("tasks", TASKS)), "chosen_by": coming["chosen_by"]},
            "tag": tag, "cycle_dir": f"{registered['dir']}-{tag}", "library_dir": registered["library_dir"], "cycle_harness": 4, "actor_harness": 8,
            "quality_principles": dict(registered["quality_principles"]), "quality_feedback": {"requests_at_a_hand_over": 0, "answers": "by rule, for every development run", "told_to_a_role": "the primary reading (evaluation version 8)", "kept_on_the_host": "the sensitivity reading"},
            "learning_task": {"name": name, "suite": registered["suite"], "task_id": sheet["task_id"], "plan": sheet["plan"], "language": sheet["language"], "preferences": [], "starts_with": "no part: the task was never prepared"},
            "tasks": tasks, "plans": plans, "cases": cases,
            "starts": {"development": {case: dict(start) for case, start in sheet["starts"].items()}, "rule": registered["starts"]["rule"], "cases": sheet["cases_label"]},
            "scene_operations": {"starts": sorted(sheet["starts"]), "movable": list(sheet["movable"]), "references": list(sheet["references"]), **{key: terms["scene_operations"][key] for key in ("max_offset_m", "max_operations", "max_trials_per_proposal")}},
            "limits": dict(terms["limits"]), "passes": {"at_most": int(terms["pilot"]["challenge"]["questions"]), "what": "one pass for each question of the Proposer"},
            "pilot": {"first": {"start": sheet["first_start"], "revisions": int(terms["pilot"]["first"]["revisions"])}, "challenge": dict(terms["pilot"]["challenge"]), "curator": dict(terms["pilot"]["curator"])},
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
        """Put the boundary after the task whose cycle has stopped on record: the library before and after, and what the task's first program took from its library (CPU).

        The library is frozen as it is: a version is written once and read back against its digest. The uptake is
        read in two ways that are kept apart: from the source of the first program that ran (what it registers from
        the catalog, which functions of the library it calls), and from the public records of its runs (which of
        those were executed, with the library's own code on the call stack). The entries of the library that ran in
        runs of this task which met the registered outcome are added to the host's record of scope, told as runs of
        the task's own program.
        """
        from friday_agent.common_package import COMMON_FILE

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
        parts = [part for part in [(told.get("snapshots") or {}).get("first_part"), *told.get("parts_before", []), told.get("part")] if part]
        first_part = (told.get("snapshots") or {}).get("first_part")
        uptake: dict[str, Any] = {"first_program": first_part, "read": None, "executed": {}}
        if first_part is not None:
            out = cycle.out_dir(first_part)
            uptake["read"] = uptake_of((out / "program.py").read_text(encoding="utf-8"), json.loads((out / "skill_model.json").read_text(encoding="utf-8")), before_dir, common_file=COMMON_FILE)
        # What ran of the library in the runs of this task's own programs (not of copies adapted for the Curator's checks).
        ran: dict[str, list[dict[str, Any]]] = {}
        shared = sorted(skill_package.shared_entries(before_dir))
        functions = sorted(name for name, of in library.package_functions(before_dir).items() if of["file"] != COMMON_FILE)
        own_runs = [run for run, info in told["runs"].items() if info["valid"] and info["task"] == entry["name"] and info["session"] in parts and info["kind"] in ("baseline", "test", "trial")]
        traces = cycle.traces(told, own_runs) if own_runs else {}
        for run in own_runs:
            info = told["runs"][run]
            ok = bool(cycle.primary(run, entry["name"])["ok"])
            for name in shared:
                if (traces[run]["skills"].get(name) or {}).get("executed", 0) > 0:
                    ran.setdefault(name, []).append({"run": run, "task": entry["name"], "start": info["case"], "ok": ok, "program": info["session"], "how": "the task's own program, prepared with the library as it was published"})
            for name in functions:
                use = cycle.function_use(run, info, name)
                if use.get("tool_calls", 0) > 0:
                    ran.setdefault(name, []).append({"run": run, "task": entry["name"], "start": info["case"], "ok": ok, "program": info["session"], "tool_calls": use["tool_calls"], "control_steps": use["control_steps"],
                                                     "implementation_sha256": use["implementation_sha256"], "how": "the task's own program, prepared with the library as it was published"})
        uptake["executed"] = ran
        if ran and after == entry["library_before"]:
            cycle.scope_enter(told, version=after, package_dir=before_dir, ran=ran)
        elif ran:
            cycle.scope_enter(told, version=entry["library_before"], package_dir=before_dir, ran=ran)
        entry.update(
            part=told.get("part"), first_frozen=first.get("frozen"), stopped_at=first.get("stopped"), library_after=after,
            boundary={"time": time.time(), "library_before": entry["library_before"], "library_after": after, "library_after_snapshot_sha256": record["snapshot_sha256"], "decision": (told.get("settled") or {}).get("decision"),
                      "settled": book.get("settled") or [], "questions": len(book.get("questions") or ()), "uptake": uptake},
        )
        if after not in state["library"]:
            state["library"].append(after)
        state["packages"] = dict(told["packages"])
        self.save(state)
        self.log("boundary", chosen_by="host", task=entry["name"], number=entry["number"], library_before=entry["library_before"], library_after=after, first_frozen=first.get("frozen"), stopped_at=first.get("stopped"),
                 candidates=[{key: item.get(key) for key in ("candidate", "of_the_curators_candidates", "decision", "version")} for item in book.get("settled") or ()],
                 uptake={"first_program": first_part, "incorporated": (uptake["read"] or {}).get("incorporated"), "executed": {name: len(runs) for name, runs in ran.items()}})
        return {"task": entry["name"], "library_before": entry["library_before"], "library_after": after, "first_frozen": bool(first.get("frozen")), "stopped_at": first.get("stopped"),
                "uptake": {"incorporated": (uptake["read"] or {}).get("incorporated"), "executed": {name: len(runs) for name, runs in ran.items()}}}

    # ------------------------------------------------------------------------------- the choice of the next task
    def left(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The tasks of the family that have not been learned and whose instruction differs from every learned one."""
        registered = self.reg()
        tasks = {task["id"]: task for task in pool(registered["suite"])}
        done = {item["task_id"] for item in state["tasks"]}
        said = {tasks[task]["language"] for task in done}
        return [tasks[task] for task in state["family_tasks"] if task not in done and tasks[task]["language"] not in said]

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
            raise Refused("no task of the family is left whose instruction differs from the learned ones")
        places = self.where()
        workspace, session_dir = development._workspace(places, session), development._session_dir(places, session)
        workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
        (workspace / "out").mkdir(mode=0o700)
        shutil.copytree(self.library / version / library.PACKAGE_DIR, workspace / "library")
        (workspace / LIBRARY_SCOPE_FILE).write_text(cycle.scope_text({**told, "published": version}), encoding="utf-8")
        (workspace / "history.md").write_text(cycle.history(told)["text"], encoding="utf-8")
        (workspace / "tasks.md").write_text(tasks_text(left), encoding="utf-8")
        allowance = int(registered["terms"]["allowances_tokens"]["choice"])
        text = choice_text(version=version, allowance_tokens=allowance)
        if corrects:
            refusals = json.loads((self.dir / "choices" / f"{corrects}.refusals.json").read_text(encoding="utf-8"))
            text = text.rstrip("\n") + "\n\n## What the host refused\n\nYour last choice was refused. The refusals, as texts about your file:\n\n" + "".join(f"- {line}\n" for line in refusals)
        (workspace / "task.md").write_text(text, encoding="utf-8")
        found = learning_cycle.leaks(workspace, cycle.sealed_words())
        if found:
            shutil.rmtree(workspace)
            raise Refused("the workspace of the choice would hold what it may not: " + "; ".join(found[:6]))
        handed = {
            "session": session, "role": "curator", "scope": "choice_of_the_next_task_of_a_sequence", "trigger": "next_task", "version": version, "left": [task_name(task["id"]) for task in left],
            "allowance_tokens": allowance, "session_prompts": {"system": CHOICE_SYSTEM, "prompt": learning_cycle.PROMPT}, "framework_version": friday_agent.FRAMEWORK_VERSION,
            "workspace": str(workspace), "time": time.time(), "files": learning_cycle._close(workspace), "corrects": corrects,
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
        state["choices"].append({"session": session, "after": opened["after"], "task": handed["task"], "left": opened["left"], "reason": handed["reason"], "expects": handed["expects"], "time": time.time()})
        state["next"] = {"task_id": task_id, "chosen_by": f"curator:{session}", "words": reason_words(handed)}
        state["open_choice"] = None
        state.pop("last_refused_choice", None)
        self.save(state)
        self.log("next_task_chosen", chosen_by=f"curator:{session}", session=session, after=opened["after"], task=handed["task"], left=opened["left"], reason=handed["reason"], expects=handed["expects"],
                 what="recorded before the next Actor session; kept on the host, and scanned for in the workspace of every later Actor session of the task")
        return {"session": session, "task": handed["task"], "refusals": []}

    # ------------------------------------------------------------------------------- reading
    def status(self) -> dict[str, Any]:
        state = self.load()
        told = {"family": state["family"], "library": state["library"], "next": {key: state["next"][key] for key in ("task_id", "chosen_by")} if state.get("next") else None, "open_choice": state.get("open_choice"),
                "choice_due": self.choice_due(state), "tasks": []}
        for entry in state["tasks"]:
            item = {key: entry.get(key) for key in ("number", "name", "tag", "library_before", "library_after", "part", "stopped_at")}
            if entry["boundary"] is None:
                cycle = self.cycle_of(entry)
                item["next_step"] = cycle.next_step() if (cycle.cycle / "state.json").exists() else {"step": "open_cycle"}
            told["tasks"].append(item)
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
    if step is None or options.step.startswith("_") or options.step in ("reg", "where", "load", "save", "log", "entries", "cycle_of", "sheet", "left", "choice_due"):
        parser.error(f"{options.step} is no step of a sequence")
    try:
        told = step(*options.arguments)
    except Refused as refused:
        print(json.dumps({"refused": str(refused)}, indent=1))
        return 2
    print(json.dumps(told, indent=1, default=str))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
