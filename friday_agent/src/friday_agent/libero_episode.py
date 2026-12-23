"""One episode on the real LIBERO simulator, run by the host for the operator.

This is the entry for the episodes of the first-drawer runbook that have no
offline role in them: the deployment smoke, the host's positive-path preflight
(``close_microwave.py``) and the collection episode with the original seed
program (``open_middle_drawer.py``). Each is one :class:`EpisodePlan`: task,
initial-state mode, seed, program with its SHA-256, limits. A plan is run by
:func:`run_plan`, which

1. refuses before anything is built when the plan cannot be run as written
   (the run directory exists, the program is not the one the plan names,
   upstream is not the pinned checkout, a provider does not answer, the
   rendering device was not chosen by the operator);
2. builds the gated adapter on upstream's ``OffScreenRenderEnv`` with records
   on disk, and the providers the host calls for the program, each call
   recorded (:mod:`friday_agent.providers`);
3. runs the program through :func:`friday_agent.run.run_episode` -- the
   program in its sandboxed worker, the tools on the host, no monitor
   (``collection_only``);
4. evaluates the run for the host (:func:`friday_agent.host_record.evaluate_run`),
   checks the two records against each other (:func:`protocol_check`) and
   writes ``summary.json`` beside the host's record.

A plan of purpose ``development_collection`` is the first reset of the formal
development phase: the development clock of the cycle's usage ledger is
started immediately before that reset, and the plan is refused unless the
host's motion reference was registered before it (runbook, section 7.2).

A plan of purpose ``frozen_check`` (framework 0.5.0) runs a bundle that was
frozen after development on a seed of the same layout: it names the bundle
hash it has to be and is refused before any reset when it is another one; the
development window does not cover it, and it is measured like a development
episode. Given the ledger of the cycle (framework 0.6.0), the first check
enters the stage of the frozen checks there and no check starts after the
window of that stage; it is not entered as a development reset.

A plan of purpose ``development_revision`` (framework 0.4.0) runs what an
actor handed over after a finished episode: its program and, when it wrote
one, its monitor with the declaration, each named by its SHA-256. It is
refused outside the development window of the ledger and is entered there as
a development reset immediately before the reset. With a monitor the episode
is ``monitored``, and the perception its declaration asks for is bounded by
the campaign's limits.

A plan of purpose ``development_practice`` (framework 1.0.0rc1) runs what an
actor handed over as a ``development_revision`` does, under the same refusals
and the same entry in the ledger (a development reset, before the reset). It
is the actor's own run of its program, which no evaluator reads for the actor:
what is done with its record is the caller's (:mod:`friday_one.episodes`).

After a development episode the host measures it against the motion
reference (:mod:`friday_agent.motion_score`). That measurement, like the
evaluation, is the host's.

No LLM is called here, by anything. The host process connects to the two
provider services and nowhere else; the program's worker has no network.

``python -m friday_agent.libero_episode --plan NAME --run-root DIR`` tells what
would be run and starts nothing; ``--launch`` runs it.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import hashlib
import importlib.metadata
import json
import os
import resource
import shutil
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from friday_agent import FRAMEWORK_VERSION, motion_options, shared_calls
from friday_agent.broker import ProcessLimits
from friday_agent.host_record import HOST_RECORD, DiskHostSink, evaluate_run
from friday_agent.lifecycle import LifecycleLimits
from friday_agent.monitor_source import declare_monitor
from friday_agent.monitoring import MonitorSpec
from friday_agent.motion_score import score_motion
from friday_agent.interface_fault import InterfaceFault
from friday_agent.interface_fault import load_spec as load_fault
from friday_agent.perturbation import Perturbation, load_spec
from friday_agent.providers import RecordedProvider
from friday_agent.recording import PUBLIC_RECORD, TIMING_FILE, DiskPublicRecorder, TimedPublicRecorder
from friday_agent.rows import read_rows
from friday_agent.isolation.planner import ORDERINGS, Bounds, SearchPolicy, handed_digest
from friday_agent.run import PLANNER_EVENT, RunRefused, run_episode
from friday_agent.skill_model import compose
from friday_agent.versions import framework_version, upstream_version

PURPOSES = ("deployment_smoke", "host_preflight", "development_collection", "development_revision", "frozen_check", "development_practice")
DEVELOPMENT = ("development_collection", "development_revision", "development_practice")
# The development episodes that run an actor's hand-over and are entered in the ledger as a development reset (1.0.0rc1).
_RESETS_OF_A_HAND_OVER = ("development_revision", "development_practice")
_MONITOR_FIELDS = ("monitor_spec", "monitor_spec_sha256", "monitor_source", "monitor_source_sha256")
INIT_MODES = ("saved", "seeded")
DEFAULT_SAM3_URL = "http://127.0.0.1:8114"
DEFAULT_PYROKI_URL = "http://127.0.0.1:8116"
# Framework 0.59.0: the grasp-proposal service. It has no default address: a host that runs it names it in this variable
# (the deployment's setting of the same name), and an episode of a host that names none is given no provider of it.
GRASP_VARIABLE = "FRIDAY_GRASP_URL"
GRASP_BACKEND = "contact-graspnet"  # upstream's name of the backend `generate_grasps` asks unless a program names another
# The planner that checks collisions (framework 0.19.0): Friday's motion service on ASPIRE v1's cuRobo provider.
DEFAULT_MOTION_URL = "http://127.0.0.1:8118"
MOTION_BACKENDS = ("curobo",)
# How the motions of an episode are sent, when not by the present default (framework 0.36.0): upstream's loops, with
# the tools and the documentation of framework 0.33.1 (:class:`friday_agent.api.UpstreamLoopsApi`).
UPSTREAM_LOOPS = "upstream_loops"
MOTION_EXECUTIONS = (UPSTREAM_LOOPS,)
MOTION_TIMEOUT_S = (2.0, 30.0)  # to connect, and to wait for one answer; no answer in that time is told as unknown
MOTION_REFERENCE_FILE = "motion_reference.json"
SUMMARY_FILE = "summary.json"

# The checkout of ASPIRE v1.0 this framework was built and tested against: its commit, the
# one tracked file that differs, and the SHA-256 of that difference (patch 0001 in
# docs/aspire-v1-patches). A run on anything else is refused.
PINNED_UPSTREAM = {
    "head": "fa00f0ef2bc1d91d594b9aa502c22133c9f538f7",
    "changed_files": ("src/cap_harness/libero/adapter.py",),
    "diff_sha256": "ee6809b2d168dd243e3f7b855d28fb62b3e7d2f8740f0e3ac2c3a99adf498ee5",
}

# Keys that exist in the host's record only. One of them in a public row is a leak.
HOST_ONLY_KEYS = frozenset(
    {
        "reward",
        "done",
        "info",
        "native_truncated",
        "withheld_observation",
        "sim_state",
        "sim_state_sha256",
        "joints",
        "task_success",
        "seed",
        "init_state_index",
        "bddl_path",
        "scene_variant",
        "scene_variant_sha256",
        "scene_variant_label",
        "constructed_from",
        "instruction",
        "constructed_definition",
        "constructed_definition_sha256",
        "perturbation",
        "perturbation_sha256",
        "perturbation_label",
        "interface_fault",
        "interface_fault_sha256",
        "interface_fault_label",
    }
)
# Parts of public rows that are the program's own words (built from what it was given).
_PROGRAM_OWN = ("result", "stdout", "calls")


class PlanRefused(Exception):
    """The plan was not run. ``reasons`` say why; nothing was built or reset."""

    def __init__(self, reasons: tuple[str, ...], notes: tuple[str, ...] = ()) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons
        self.notes = notes


SAVED_STARTS_SUFFIX = ".npy"


@dataclasses.dataclass(frozen=True)
class EpisodePlan:
    """One episode as it is to be run. Every value is the operator's, none is a default of a tool."""

    name: str
    purpose: str
    suite: str
    task_id: int
    task_name: str
    init_mode: str
    seed: int
    program: Path
    program_sha256: str
    step_budget: int
    wall_clock_s: float
    settle_steps: int = 10
    native_horizon: int = 2000
    camera_width: int = 800
    camera_height: int = 512
    note: str = ""
    max_recoveries: int = 0
    # The monitor of the episode: its declaration (JSON) and its source, each with its SHA-256; all four or none.
    monitor_spec: Path | None = None
    monitor_spec_sha256: str | None = None
    monitor_source: Path | None = None
    monitor_source_sha256: str | None = None
    # The bundle a frozen check has to be: the bundle hash of the development episode it was frozen from.
    expected_bundle_hash: str | None = None
    # The skill model of the episode (framework 0.8.0): its declaration with its SHA-256, the ordering of its
    # search and the bounds of the campaign. With one, ``program`` holds the functions the declaration names and
    # what runs is the program composed from both (:mod:`friday_agent.skill_model`): the planner is its entry.
    skill_model: Path | None = None
    skill_model_sha256: str | None = None
    search_ordering: str | None = None
    search_bounds: Bounds | None = None
    # A registered variation of the scene (host-only): the task definition the simulator is built from in place
    # of the suite's own, with its SHA-256 and the label it was registered under. The task and its criterion stay.
    scene_variant: Path | None = None
    scene_variant_sha256: str | None = None
    scene_variant_label: str | None = None
    # A constructed task (host-only, framework 0.32.0; the user's decision of 2026-11-26, PROJECT.md D73): a task on the scene
    # and the saved starts of one of the suite's own, with a goal and an instruction of its own. ``constructed_definition``
    # is its definition file (with its SHA-256), ``task_name`` its own name, ``constructed_from`` the name of the suite's
    # task (``suite``, ``task_id``) it is built from, and ``instruction`` what the robot is told. All or none; the record
    # says the task is constructed. Its scene is varied like any other task's by saved starts the host set up
    # (``scene_variant``, an array file), so that a trial of a learning cycle runs on it; another definition file is not
    # a variation of it, because the definition is the task's own.
    constructed_from: str | None = None
    instruction: str | None = None
    constructed_definition: Path | None = None
    constructed_definition_sha256: str | None = None
    # A registered perturbation of the episode (host-only, framework 0.9.0): the file that describes one thing
    # the host does to the scene while the program runs (:mod:`friday_agent.perturbation`), with its SHA-256
    # and the label it was registered under. It is configuration of the run, not part of the bundle.
    perturbation: Path | None = None
    perturbation_sha256: str | None = None
    perturbation_label: str | None = None
    # The policy of the search of a skill model (framework 0.19.0), versioned by itself; None: the first policy,
    # and the composed program is then what it was before the entry existed.
    search_policy: SearchPolicy | None = None
    # The planner that checks collisions (framework 0.19.0): None, or the backend the episode is built with. It is
    # configuration of the run, like the two services of every episode; the tools are the same with and without it.
    motion_backend: str | None = None
    # A registered fault of an interface (host-only, framework 0.20.0): the file that describes one thing the host
    # does to the answers of the planner that checks collisions while the program runs
    # (:mod:`friday_agent.interface_fault`), with its SHA-256 and the label it was registered under. It is
    # configuration of the run, like a perturbation of the scene, and not part of the bundle.
    interface_fault: Path | None = None
    interface_fault_sha256: str | None = None
    interface_fault_label: str | None = None
    # How the motions of the episode are sent (framework 0.36.0; the user's decision of 2026-11-30, PROJECT.md D88: "Use
    # the Round 30 executor and tool boundary"). None: every joint path is followed by measurement and a release can be
    # checked (frameworks 0.34.0 and 0.35.0). ``upstream_loops``: the adapter sends upstream's loops and the program is
    # given the tools of framework 0.33.1 with their documentation of that time, as in every episode before 0.34.0.
    # It is configuration of the run, like the planner that checks collisions, and not part of the bundle.
    motion_execution: str | None = None
    # The options of the motion tools that are away from their default (:mod:`friday_agent.motion_options`), or None. They
    # change what a tool answers and what its text says, so they are part of what a bundle is: a freeze and a run name the same.
    motion_checks: tuple[tuple[str, str], ...] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "motion_checks", motion_options.canonical(self.motion_checks))
        if self.motion_checks is not None and self.motion_execution is not None:
            raise ValueError("the options of the motion tools are of the tools a program is given by default: a plan that names motion_execution names none")
        if self.purpose not in PURPOSES:
            raise ValueError(f"purpose must be one of {PURPOSES}")
        if self.motion_execution is not None and self.motion_execution not in MOTION_EXECUTIONS:
            raise ValueError(f"motion_execution is one of {MOTION_EXECUTIONS} or is left out")
        if self.motion_backend is not None and self.motion_backend not in MOTION_BACKENDS:
            raise ValueError(f"motion_backend is one of {MOTION_BACKENDS} or is left out")
        if self.search_policy is not None and not isinstance(self.search_policy, SearchPolicy):
            raise ValueError("search_policy is the policy of the search of a skill model: a SearchPolicy (it is read by a plan that names a skill model)")
        expected = self.expected_bundle_hash
        if expected is not None and (type(expected) is not str or len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected)):
            raise ValueError("expected_bundle_hash is 64 lower-case hexadecimal digits")
        if self.purpose == "frozen_check" and expected is None:
            raise ValueError("a frozen check names the bundle it checks: expected_bundle_hash")
        given = [getattr(self, name) is not None for name in _MONITOR_FIELDS]
        if any(given) and not all(given):
            raise ValueError("a plan names its monitor by declaration, source and both digests, or names none")
        if type(self.max_recoveries) is not int or self.max_recoveries < 0:
            raise ValueError("max_recoveries must be a non-negative integer")
        model = (self.skill_model, self.skill_model_sha256, self.search_ordering, self.search_bounds)
        if any(value is not None for value in model):
            if any(value is None for value in model):
                raise ValueError("a plan names its skill model by declaration, digest, ordering and bounds, or names none")
            if self.search_ordering not in ORDERINGS or not isinstance(self.search_bounds, Bounds):
                raise ValueError(f"search_ordering is one of {ORDERINGS} and search_bounds the bounds of the campaign")
        scene = (self.scene_variant, self.scene_variant_sha256, self.scene_variant_label)
        if any(value is not None for value in scene) and any(value is None for value in scene):
            raise ValueError("a plan names a variation of the scene by its file, its digest and its label, or names none")
        perturbed = (self.perturbation, self.perturbation_sha256, self.perturbation_label)
        if any(value is not None for value in perturbed) and any(value is None for value in perturbed):
            raise ValueError("a plan names a perturbation by its file, its digest and its label, or names none")
        faulted = (self.interface_fault, self.interface_fault_sha256, self.interface_fault_label)
        if any(value is not None for value in faulted):
            if any(value is None for value in faulted):
                raise ValueError("a plan names a fault of an interface by its file, its digest and its label, or names none")
            if self.motion_backend is None:
                raise ValueError("a fault of an interface is of the planner that checks collisions: the plan names its backend")
        if (self.constructed_from is None) != (self.instruction is None):
            raise ValueError("a plan names a constructed task by the task it is built from and its instruction, or names none")
        if (self.constructed_from is None) != (self.constructed_definition is None) or (self.constructed_definition is None) != (self.constructed_definition_sha256 is None):
            raise ValueError("a constructed task has a definition file of its own, named with its digest; a plan of no constructed task names none")
        if self.constructed_from is not None:
            if self.scene_variant is not None and Path(self.scene_variant).suffix != SAVED_STARTS_SUFFIX:
                raise ValueError("the scene of a constructed task is varied by saved starts: its definition file is the task's own")
            if not isinstance(self.constructed_from, str) or not self.constructed_from or self.constructed_from == self.task_name:
                raise ValueError("a constructed task has a name of its own, another than the task it is built from")
            if not isinstance(self.instruction, str) or not self.instruction.strip():
                raise ValueError("a constructed task has an instruction")
        if self.init_mode not in INIT_MODES:
            raise ValueError(f"init_mode must be one of {INIT_MODES}")
        if self.scene_variant is not None and Path(self.scene_variant).suffix == ".npy" and self.init_mode != "saved":
            raise ValueError("a variation of the scene that is a file of saved starts is restored by a plan with init_mode saved")
        if not self.name or any(part in self.name for part in ("/", "\\", "..")) or self.name.startswith("."):
            raise ValueError("the name of a plan is one path component")
        if len(self.program_sha256) != 64 or any(c not in "0123456789abcdef" for c in self.program_sha256):
            raise ValueError("program_sha256 is 64 lower-case hexadecimal digits")
        for field in ("task_id", "seed"):
            value = getattr(self, field)
            if type(value) is not int or value < 0:
                raise ValueError(f"{field} must be a non-negative integer")

    @property
    def limits(self) -> LifecycleLimits:
        return LifecycleLimits(
            step_budget=self.step_budget,
            native_horizon=self.native_horizon,
            settle_steps=self.settle_steps,
            wall_clock_s=self.wall_clock_s,
            max_recoveries=self.max_recoveries,
        )

    @property
    def monitored(self) -> bool:
        return self.monitor_source is not None

    @property
    def constructed(self) -> bool:
        """Whether the task is a constructed one: its goal and instruction are not the suite's."""
        return self.constructed_from is not None

    @property
    def planned(self) -> bool:
        """Whether the episode runs a skill model under the planner."""
        return self.skill_model is not None

    def describe(self) -> dict[str, Any]:
        told = dataclasses.asdict(self)
        for name in ("program", "monitor_spec", "monitor_source", "skill_model", "scene_variant", "perturbation", "interface_fault", "constructed_definition"):
            told[name] = None if told[name] is None else str(told[name])
        checks = told.pop("motion_checks")
        return told if checks is None else {**told, "motion_checks": dict(checks)}


def aspire_root() -> Path:
    """The checkout of ASPIRE v1 that ``cap_harness`` is imported from."""
    import cap_harness

    return Path(cap_harness.__file__).resolve().parents[2]


# The tasks of the scene family that had no plan before framework 0.30.0: the name of the plan, the task and its name.
FAMILY_PLANS = (
    ("bowl-on-stove-collection", 1, "put_the_bowl_on_the_stove"),
    ("bowl-on-cabinet-collection", 4, "put_the_bowl_on_top_of_the_cabinet"),
    ("plate-to-stove-front-collection", 5, "push_the_plate_to_the_front_of_the_stove"),
    ("cream-cheese-in-bowl-collection", 6, "put_the_cream_cheese_in_the_bowl"),
    ("stove-on-collection", 7, "turn_on_the_stove"),
    ("bottle-on-rack-collection", 9, "put_the_wine_bottle_on_the_rack"),
)


# Framework 0.41.0 (the user's instruction of 2026-12-03, PROJECT.md D97: "Borrow the LIBERO-90 task pool and native
# initial-state setup used by ASPIRE. ... Use the development initial-state pool for learning and preserve seeds 1-50 for
# sealed evaluation."). Every task of a pool has a look-only plan of its own, so that which of them a sequence of learning
# tasks takes is its registration's and not the code's. The setup is the pinned release's own for this benchmark
# (`.claude/skills/iterative-debugging/SKILL.md`): things are placed for a seed (``init_mode`` ``seeded``), the seeds
# 51 to 65 are the development starts, 66 to 80 a pool the release keeps for a check on unseen starts, and 1 to 50 the
# held-out ones, which no plan of a pool starts from. The plan of a task starts from the first development seed.
POOLS: Mapping[str, Mapping[str, Any]] = {
    "libero_90": {"prefix": "l90", "init_mode": "seeded", "development_seeds": (51, 65), "unseen_check_seeds": (66, 80), "held_out_seeds": (1, 50)},
    # Framework 0.55.0: two more suites of the pinned release, with the release's own setup. Their tasks have the numbers the
    # benchmark's own list of the suite gives them (``order``), which is not the order of the names of their definition files.
    "libero_10": {"prefix": "l10", "init_mode": "seeded", "development_seeds": (51, 65), "unseen_check_seeds": (66, 80), "held_out_seeds": (1, 50), "order": "benchmark"},
    "libero_goal": {"prefix": "lgo", "init_mode": "seeded", "development_seeds": (51, 65), "unseen_check_seeds": (66, 80), "held_out_seeds": (1, 50), "order": "benchmark"},
}
# Framework 0.55.0: a pool of several suites. A sequence may take its tasks from more than one suite: its registration then names
# them joined by ``+`` (``libero_10+libero_goal``), in the order that numbers them. A task of such a pool has a number of its own
# in the pool, which says its suite and its number there: ``UNION_STEP`` times the place of its suite in the name (from 1), plus
# the benchmark's number of the task in that suite. Task 4 of the first suite is 1004 and task 4 of the second is 2004; the two are
# never one. A pool of one suite keeps the benchmark's numbers.
UNION_SEPARATOR = "+"
UNION_STEP = 1000
POOL_TERMS = ("init_mode", "development_seeds", "unseen_check_seeds", "held_out_seeds")


def pool_members(suite: str) -> tuple[str, ...]:
    """The suites a pool is made of: the suite itself, or the suites its name joins (framework 0.55.0). Refused when one is no registered pool or is named twice."""
    members = tuple(str(suite).split(UNION_SEPARATOR))
    if not all(member in POOLS for member in members) or len(set(members)) != len(members):
        raise ValueError(f"{suite} is no registered pool of tasks: a pool is one of {', '.join(POOLS)}, or several of them joined by '{UNION_SEPARATOR}', each once")
    return members


def is_pool(suite: Any) -> bool:
    try:
        pool_members(suite)
    except ValueError:
        return False
    return True


def pool_terms(suite: str) -> dict[str, Any]:
    """The setup every suite of a pool shares: how a start is placed and which seeds are whose. Refused when the suites of a pool differ in it."""
    members = pool_members(suite)
    told = {key: POOLS[members[0]][key] for key in POOL_TERMS}
    if any({key: POOLS[member][key] for key in POOL_TERMS} != told for member in members):
        raise ValueError(f"the suites of {suite} are not set up alike: one pool has one setup of its starts")
    return {**told, "prefixes": tuple(POOLS[member]["prefix"] for member in members)}


def pool_id(suite: str, member: str, task_id: int) -> int:
    """The number a task has in a pool: the benchmark's own in a pool of one suite, and one that says its suite in a pool of several."""
    members = pool_members(suite)
    if member not in members:
        raise ValueError(f"{member} is no suite of the pool {suite}")
    if isinstance(task_id, bool) or not isinstance(task_id, int) or not 0 <= task_id < UNION_STEP:
        raise ValueError(f"a task of a suite is numbered from 0 and below {UNION_STEP}")
    return task_id if len(members) == 1 else UNION_STEP * (members.index(member) + 1) + task_id


def pool_member(suite: str, number: int) -> tuple[str, int]:
    """The suite and the benchmark's number of the task a pool numbers ``number`` (:func:`pool_id`)."""
    members = pool_members(suite)
    if len(members) == 1:
        return members[0], int(number)
    place, task_id = divmod(int(number), UNION_STEP)
    if not 1 <= place <= len(members):
        raise ValueError(f"{number} is no task of the pool {suite}")
    return members[place - 1], task_id


def _libero_root() -> Path:
    return aspire_root() / "third_party" / "LIBERO-PRO" / "libero" / "libero"


def benchmark_order(map_file: Path, suite: str) -> list[str]:
    """The names of a suite's tasks in the order of the benchmark's own list (``libero_suite_task_map.py``), read as text: nothing of the benchmark is imported."""
    for node in ast.parse(map_file.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "libero_task_map" for target in node.targets):
            return [str(name) for name in ast.literal_eval(node.value).get(suite, [])]
    raise ValueError(f"{map_file} holds no list of the benchmark's tasks")


def pool_tasks(suite: str) -> list[tuple[int, str]]:
    """The tasks of a suite, each with its number: the benchmark's own definition files of the suite.

    For ``libero_90`` in the order of their names, which is the order of the benchmark's own list of the suite (the
    host's check of a sequence compares the two through upstream's registry before anything is drawn). For a suite
    registered with ``order: benchmark`` (framework 0.55.0) in the order of that list itself, read from the pinned
    checkout; a task the list names without a definition file is refused. Empty when the checkout holds no such suite.
    """
    if suite not in POOLS:
        raise ValueError(f"{suite} is no registered pool of tasks")
    directory = _libero_root() / "bddl_files" / suite
    if not directory.is_dir():
        return []
    if POOLS[suite].get("order") != "benchmark":
        return list(enumerate(sorted(path.stem for path in directory.glob("*.bddl"))))
    names = benchmark_order(_libero_root() / "benchmark" / "libero_suite_task_map.py", suite)
    missing = [name for name in names if not (directory / f"{name}.bddl").is_file()]
    if missing or len(set(names)) != len(names):
        raise ValueError(f"the benchmark's list of {suite} names a task twice or one without a definition file: {', '.join(missing)}")
    return list(enumerate(names))


def pool_plan_name(suite: str, task_id: int) -> str:
    """The name of the look-only plan of a task: the prefix of its suite and its number there. ``task_id`` is the pool's number of the task (:func:`pool_id`)."""
    member, number = pool_member(suite, task_id)
    return f"{POOLS[member]['prefix']}-{int(number):02d}"


def pool_seeds(suite: str, group: str = "development_seeds") -> tuple[int, ...]:
    first, last = pool_terms(suite)[group]
    return tuple(range(first, last + 1))


# Framework 0.55.0: the suites of SafeLIBERO (https://huggingface.co/datasets/THURCSCT/SafeLIBERO), on which a frozen bundle is
# checked and nothing is developed. The release sets each of its tasks at two levels, each with saved initial states of its own;
# upstream's registry builds a suite without arguments, so each level is a suite of its own here (``<suite>_level_i``,
# ``<suite>_level_ii``; the host's overlay registers them, deploy/safelibero). A plan starts from a saved state (``init_mode``
# ``saved``): the state with the index N is the seed N + 1, as upstream's adapter counts. The plans exist where the environment
# names the release's own folder of the benchmark (the one that holds ``bddl_files`` and ``benchmark``).
SAFELIBERO_VARIABLE = "FRIDAY_SAFELIBERO_LIBERO"
SAFELIBERO_SUITES: Mapping[str, str] = {"safelibero_spatial": "ssp", "safelibero_object": "sob", "safelibero_goal": "sgo", "safelibero_long": "slo"}
SAFELIBERO_LEVELS: Mapping[str, str] = {"I": "i", "II": "ii"}
# The release's own order of each suite at each level: the first four tasks of its list, but at level II of safelibero_goal the fifth in the place of the fourth (its benchmark/__init__.py).
SAFELIBERO_ORDER: tuple[int, ...] = (0, 1, 2, 3)
SAFELIBERO_ORDER_AT: Mapping[tuple[str, str], tuple[int, ...]] = {("safelibero_goal", "II"): (0, 1, 2, 4)}
SAFELIBERO_STATES = 50        # the saved initial states of a task at one level


def safelibero_root() -> Path | None:
    named = os.environ.get(SAFELIBERO_VARIABLE)
    return Path(named) if named else None


def safelibero_suite(suite: str, level: str) -> str:
    """The name one level of a SafeLIBERO suite has as a suite of its own."""
    if suite not in SAFELIBERO_SUITES or level not in SAFELIBERO_LEVELS:
        raise ValueError(f"{suite} at level {level} is no suite of SafeLIBERO: {', '.join(SAFELIBERO_SUITES)} at {' or '.join(SAFELIBERO_LEVELS)}")
    return f"{suite}_level_{SAFELIBERO_LEVELS[level]}"


def safelibero_plan_name(suite: str, level: str, task_id: int) -> str:
    return f"{SAFELIBERO_SUITES[suite]}-{SAFELIBERO_LEVELS[level]}-{int(task_id):02d}"


def safelibero_seed(state: int) -> int:
    """The seed that starts an episode from the saved initial state with the index ``state`` (upstream's adapter takes the state ``(seed - 1) mod N``)."""
    if isinstance(state, bool) or not isinstance(state, int) or not 0 <= state < SAFELIBERO_STATES:
        raise ValueError(f"a saved initial state of SafeLIBERO has an index from 0 to {SAFELIBERO_STATES - 1}")
    return state + 1


def safelibero_tasks(suite: str, level: str) -> list[tuple[int, str]]:
    """The tasks of a SafeLIBERO suite at a level with their numbers, from the release's own list and order; empty when the environment names no release."""
    root = safelibero_root()
    if root is None or suite not in SAFELIBERO_SUITES or level not in SAFELIBERO_LEVELS:
        return []
    names = benchmark_order(root / "benchmark" / "libero_suite_task_map.py", suite)
    return [(number, names[index]) for number, index in enumerate(SAFELIBERO_ORDER_AT.get((suite, level), SAFELIBERO_ORDER))]


HOST_PLANS_VARIABLE = "FRIDAY_HOST_PLANS"


def host_plans_file() -> Path | None:
    """The host's file of constructed tasks, when the environment names one (:data:`HOST_PLANS_VARIABLE`)."""
    named = os.environ.get(HOST_PLANS_VARIABLE)
    return Path(named) if named else None


def _host_plans(listed: Mapping[str, EpisodePlan]) -> dict[str, EpisodePlan]:
    """The constructed tasks the host registered, each as a plan built on one of the framework's (framework 0.32.0).

    A constructed task is the host's: its definition file is no file of the repository, and neither is its goal. The
    host names it in a JSON file of its own (a list of ``name``, ``built_on``, ``task_name``, ``instruction``,
    ``definition``, ``definition_sha256``, ``note``): the suite, the number, the starts, the program and the limits
    are those of the plan it is built on. Every command that takes a plan by name then knows it; the digest of the
    file is part of the host's record of a learning cycle (:func:`friday_agent.cycle_host.host_record`).
    """
    path = host_plans_file()
    if path is None:
        return {}
    found: dict[str, EpisodePlan] = {}
    for entry in json.loads(path.read_text(encoding="utf-8")):
        if entry["name"] in listed or entry["name"] in found:
            raise ValueError(f"{entry['name']} names a plan of the framework or is registered twice: a constructed task has a name of its own")
        if entry["built_on"] not in listed:
            raise ValueError(f"{entry['name']} is built on a plan of the framework; {entry['built_on']} is none")
        base = listed[entry["built_on"]]
        found[entry["name"]] = dataclasses.replace(
            base, name=entry["name"], task_name=entry["task_name"], constructed_from=base.task_name, instruction=entry["instruction"],
            constructed_definition=Path(entry["definition"]), constructed_definition_sha256=entry["definition_sha256"], note=entry["note"],
        )
    return found


def plans() -> dict[str, EpisodePlan]:
    """The plans that run without an offline role: those of the first-drawer runbook, and the first record of a second task.

    And the constructed tasks the host registered, when the environment names its file (:func:`_host_plans`).
    """
    examples = aspire_root() / "examples" / "libero"
    own = Path(__file__).resolve().parents[2] / "programs"
    listed = (
        EpisodePlan(
            name="deployment-smoke",
            purpose="deployment_smoke",
            suite="libero_90",
            task_id=33,
            task_name="KITCHEN_SCENE6_close_the_microwave",
            init_mode="saved",
            seed=1,
            program=own / "deployment_smoke.py",
            program_sha256="81570b3b39aaac7b7cc30642a9b715b36aeb6c718769de5967ffdb58e8db96d7",
            step_budget=150,
            wall_clock_s=600.0,
            note="operator's program on the preflight scene: reads, looks, asks each provider once, turns one joint",
        ),
        EpisodePlan(
            name="monitor-smoke",
            purpose="deployment_smoke",
            suite="libero_90",
            task_id=33,
            task_name="KITCHEN_SCENE6_close_the_microwave",
            init_mode="saved",
            seed=1,
            program=own / "deployment_smoke.py",
            program_sha256="81570b3b39aaac7b7cc30642a9b715b36aeb6c718769de5967ffdb58e8db96d7",
            step_budget=150,
            wall_clock_s=600.0,
            monitor_spec=own / "monitor_smoke_spec.json",
            monitor_spec_sha256="57594ba6537fed7135ed45b94d737529fb34aeb906dfa6a014233e4d0426e119",
            monitor_source=own / "monitor_smoke.py",
            monitor_source_sha256="9fe6ee00f08970c4add0ee69e7f20934a8079d58eeacb61b968dceb9b981d408",
            note="operator's smoke of the monitor path on the preflight scene: a frame, the calibration and a host feature reach a monitor",
        ),
        EpisodePlan(
            name="microwave-preflight",
            purpose="host_preflight",
            suite="libero_90",
            task_id=33,
            task_name="KITCHEN_SCENE6_close_the_microwave",
            init_mode="saved",
            seed=1,
            program=examples / "close_microwave.py",
            program_sha256="44317b0890eabced20729d5bba1e0ff901daf498900afc75175da81298a1e476",
            step_budget=2000,
            wall_clock_s=1200.0,
            note="runbook section 4: one episode, 2,000 control steps settle included, 20 minutes, no actor",
        ),
        EpisodePlan(
            name="drawer-collection",
            purpose="development_collection",
            suite="libero_goal_swap",
            task_id=0,
            task_name="open_the_middle_drawer_of_the_cabinet",
            init_mode="seeded",
            seed=1,
            program=examples / "open_middle_drawer.py",
            program_sha256="ad66c2bb4da612b8f3200ded89ca915398fd717f1e56f6c58004dfe003836ef9",
            step_budget=2000,
            wall_clock_s=1800.0,
            note="runbook sections 1 and 5: the original seed program, collection_only, first development reset",
        ),
        # A second task of the same scene family (framework 0.12.0; the user's instruction of 2026-11-15, about
        # 19:28 CST, item 7: reuse on one nearby task). Two tasks of the suite are named, so that the choice between
        # them is the operator's and not the code's. Each plan is the first record of its task: the operator's
        # look-only program reads, looks and keeps the arm where it is; nothing of the task is attempted. The
        # development clock of the cycle was started long before: such a plan starts no clock and enters nothing.
        EpisodePlan(
            name="bottle-on-cabinet-collection",
            purpose="development_collection",
            suite="libero_goal_swap",
            task_id=2,
            task_name="put_the_wine_bottle_on_top_of_the_cabinet",
            init_mode="seeded",
            seed=1,
            program=own / "look_only.py",
            program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495",
            step_budget=2000,
            wall_clock_s=1800.0,
            note="the first record of a second task of the scene family: the operator's look-only program, collection_only, nothing attempted",
        ),
        EpisodePlan(
            name="bowl-in-top-drawer-collection",
            purpose="development_collection",
            suite="libero_goal_swap",
            task_id=3,
            task_name="open_the_top_drawer_and_put_the_bowl_inside",
            init_mode="seeded",
            seed=1,
            program=own / "look_only.py",
            program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495",
            step_budget=2000,
            wall_clock_s=1800.0,
            note="the first record of a second task of the scene family: the operator's look-only program, collection_only, nothing attempted",
        ),
        # The same task from the benchmark's own saved starts (framework 0.32.0; the study of PROJECT.md D73, whose third
        # learning task this is). A start the host sets up before an episode is a file of saved states, and only a plan
        # that restores saved states begins from one: a development trial of a learning cycle needs this plan. The plan
        # above, which places things procedurally for a seed, stays as it was registered.
        EpisodePlan(
            name="bowl-in-top-drawer-saved-collection",
            purpose="development_collection",
            suite="libero_goal_swap",
            task_id=3,
            task_name="open_the_top_drawer_and_put_the_bowl_inside",
            init_mode="saved",
            seed=1,
            program=own / "look_only.py",
            program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495",
            step_budget=2000,
            wall_clock_s=1800.0,
            note="the top-drawer task from the benchmark's own saved starts (framework 0.32.0): the operator's look-only program, collection_only, nothing attempted",
        ),
        EpisodePlan(
            name="bowl-on-plate-collection",
            purpose="development_collection",
            suite="libero_goal_swap",
            task_id=8,
            task_name="put_the_bowl_on_the_plate",
            init_mode="saved",
            seed=1,
            program=own / "look_only.py",
            program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495",
            step_budget=2000,
            wall_clock_s=1800.0,
            note="the task of the frozen-transfer pilot (framework 0.28.0), from the benchmark's own saved starts: the operator's look-only program, collection_only, nothing attempted",
        ),
        # The other six tasks of the scene family (framework 0.30.0), from the benchmark's own saved starts, each with
        # the operator's look-only program. All of them are named, so that which of them is the follow-up goal of a
        # learning cycle is the registration's (kept on the host until the cycle has ended) and not the code's.
        *(
            EpisodePlan(
                name=name,
                purpose="development_collection",
                suite="libero_goal_swap",
                task_id=task_id,
                task_name=task_name,
                init_mode="saved",
                seed=1,
                program=own / "look_only.py",
                program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495",
                step_budget=2000,
                wall_clock_s=1800.0,
                note="a task of the scene family (framework 0.30.0), from the benchmark's own saved starts: the operator's look-only program, collection_only, nothing attempted",
            )
            for name, task_id, task_name in FAMILY_PLANS
        ),
    )
    told = {plan.name: plan for plan in listed}
    for suite, pool in POOLS.items():
        # Framework 0.41.0: the look-only plan of every task of a pool, from its first development seed.
        for task_id, task_name in pool_tasks(suite):
            name = pool_plan_name(suite, task_id)
            told[name] = EpisodePlan(
                name=name, purpose="development_collection", suite=suite, task_id=task_id, task_name=task_name, init_mode=pool["init_mode"], seed=pool["development_seeds"][0],
                program=own / "look_only.py", program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495", step_budget=2000, wall_clock_s=1800.0,
                note=f"a task of the pool {suite} (framework 0.41.0), placed for the first development seed of the pool: the operator's look-only program, collection_only, nothing attempted",
            )
    for suite in SAFELIBERO_SUITES:
        # Framework 0.55.0: the look-only plan of every task of SafeLIBERO at each level, from its first saved state; a check of a frozen bundle names one and a seed.
        for level in SAFELIBERO_LEVELS:
            for task_id, task_name in safelibero_tasks(suite, level):
                name = safelibero_plan_name(suite, level, task_id)
                told[name] = EpisodePlan(
                    name=name, purpose="development_collection", suite=safelibero_suite(suite, level), task_id=task_id, task_name=task_name, init_mode="saved", seed=1,
                    program=own / "look_only.py", program_sha256="b590c1ecb0cb74a212d8e6742bd5fdad12173a878334885187a39f5734c32495", step_budget=2000, wall_clock_s=1800.0,
                    note=f"task {task_id} of {suite} at level {level} (SafeLIBERO, framework 0.55.0), from its first saved initial state: the operator's look-only program, collection_only, nothing attempted",
                )
    return {**told, **_host_plans(told)}


# ----------------------------------------------------------------------------- what is there
def environment_identity() -> dict[str, Any]:
    """What this run would be built on: upstream's checkout, the packages, the framework."""
    root = aspire_root()

    def git(*arguments: str) -> str:
        done = subprocess.run(  # noqa: S603 - fixed arguments, the operator's own checkout
            ["git", "-C", str(root), *arguments], capture_output=True, text=True, timeout=60, check=False
        )
        return done.stdout if done.returncode == 0 else ""

    changed = tuple(line[3:] for line in git("status", "--porcelain", "--untracked-files=no").splitlines())
    packages: dict[str, str | None] = {}
    for name in ("mujoco", "robosuite", "libero", "numpy", "cap-harness", "torch"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {
        "upstream": {
            "root": str(root),
            "head": git("rev-parse", "HEAD").strip(),
            "changed_files": changed,
            "diff_sha256": hashlib.sha256(git("diff", "HEAD").encode()).hexdigest(),
            "libero_pro": git("submodule", "status", "third_party/LIBERO-PRO").strip(),
        },
        "packages": packages,
        "python": sys.version.split()[0],
        "framework": {"version": FRAMEWORK_VERSION, **framework_version()},
        "upstream_code": upstream_version(),
    }


def upstream_refusals(identity: Mapping[str, Any]) -> list[str]:
    """Why upstream's checkout is not the pinned one; empty when it is."""
    upstream = identity["upstream"]
    reasons = []
    if upstream["head"] != PINNED_UPSTREAM["head"]:
        reasons.append("upstream_head_differs")
    if tuple(upstream["changed_files"]) != PINNED_UPSTREAM["changed_files"]:
        reasons.append("upstream_changed_files_differ")
    if upstream["diff_sha256"] != PINNED_UPSTREAM["diff_sha256"]:
        reasons.append("upstream_diff_differs")
    return reasons


def port_answers(url: str, timeout_s: float = 2.0) -> bool:
    """Whether something accepts a TCP connection where ``url`` points."""
    parsed = urlparse(url)
    try:
        with socket.create_connection((parsed.hostname or "", parsed.port or 80), timeout=timeout_s):
            return True
    except OSError:
        return False


def gpu_snapshot() -> list[dict[str, Any]] | None:
    """Memory in use on each GPU as the driver tells it now; None when it cannot be asked."""
    try:
        done = subprocess.run(  # noqa: S603, S607 - a fixed read-only query
            ["nvidia-smi", "--query-gpu=index,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        rows = []
        for line in done.stdout.strip().splitlines():
            index, used, total, busy = (int(part) for part in line.split(","))
            rows.append({"index": index, "used_mib": used, "total_mib": total, "utilisation_percent": busy})
        return rows
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class GpuWatch:
    """Samples the memory in use on each GPU while an episode runs. Read-only."""

    def __init__(self, period_s: float = 2.0, snapshot: Callable[[], Any] = gpu_snapshot) -> None:
        self._period_s = period_s
        self._snapshot = snapshot
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.before: Any = None
        self.peak_mib: dict[int, int] = {}
        self.samples = 0

    def _take(self) -> None:
        rows = self._snapshot()
        if rows is None:
            return
        self.samples += 1
        for row in rows:
            self.peak_mib[row["index"]] = max(self.peak_mib.get(row["index"], 0), row["used_mib"])

    def _run(self) -> None:
        while not self._stop.wait(self._period_s):
            self._take()

    def __enter__(self) -> GpuWatch:
        self.before = self._snapshot()
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=30)
        self._take()

    def describe(self) -> dict[str, Any]:
        before = {row["index"]: row["used_mib"] for row in (self.before or [])}
        return {
            "before": self.before,
            "peak_used_mib": {str(index): peak for index, peak in sorted(self.peak_mib.items())},
            "peak_minus_before_mib": {
                str(index): peak - before[index] for index, peak in sorted(self.peak_mib.items()) if index in before
            },
            "samples": self.samples,
        }


def directory_bytes(directory: Path) -> int:
    return sum(path.stat().st_size for path in Path(directory).rglob("*") if path.is_file())


# ------------------------------------------------------------------- the host's motion reference
def register_motion_reference(run_root: Path | str, reference: Mapping[str, Any]) -> str:
    """Write the host's motion reference before the first development trajectory; return its SHA-256.

    Runbook section 7.2: the joint whose motion the host scores, the sign of
    "opening", its unit, the tolerance and the public window are fixed before
    a development trajectory exists, and the digest of that configuration is
    kept. The file is the host's: it is written once, owner-only, below
    ``host_only``, and no value of it except ``window_steps`` may reach a
    role, a hand-over or a recovery.
    """
    required = {"joint": str, "sign": int, "unit": str, "epsilon_q": float, "window_steps": int, "source": str}
    for key, kind in required.items():
        if type(reference.get(key)) is not kind:
            raise ValueError(f"motion reference: {key} must be {kind.__name__}")
    if set(reference) != set(required):
        raise ValueError(f"motion reference: exactly the entries {sorted(required)}")
    if reference["sign"] not in (1, -1) or not reference["epsilon_q"] > 0 or reference["window_steps"] < 1:
        raise ValueError("motion reference: sign is 1 or -1, epsilon_q is positive, window_steps is at least 1")
    directory = Path(run_root) / "host_only"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(directory, 0o700)
    text = json.dumps(dict(reference), indent=1, sort_keys=True, allow_nan=False) + "\n"
    path = directory / MOTION_REFERENCE_FILE
    with open(path, "x", encoding="utf-8") as stream:  # written once: a second registration is refused
        os.chmod(path, 0o600)
        stream.write(text)
    return hashlib.sha256(text.encode()).hexdigest()


def motion_reference_digest(run_root: Path | str) -> str | None:
    path = Path(run_root) / "host_only" / MOTION_REFERENCE_FILE
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ------------------------------------------------------------------------- the real builders
def spec_from_json(text: str) -> MonitorSpec:
    """A monitor declaration from the JSON a role wrote; ``ValueError`` when it is not one."""
    try:
        mapping = json.loads(text)
    except ValueError as error:
        raise ValueError(f"monitor_spec.json is not JSON: {error}") from error
    if not isinstance(mapping, dict):
        raise ValueError("monitor_spec.json must be a JSON object")
    for name in ("required_inputs", "feature_pipeline", "evidence_refs", "counterexamples"):
        if isinstance(mapping.get(name), list):
            mapping[name] = tuple(mapping[name])
    try:
        return MonitorSpec.from_mapping(mapping)
    except TypeError as error:
        raise ValueError(f"monitor_spec.json does not have the fields of a declaration: {error}") from error


class SceneVariantRegistry:
    """Upstream's task registry with the task definition replaced by a registered variation of the scene.

    The variation is a file of the host: the suite's own definition of the
    task with other initial regions for some things. The task, its language,
    its goal and its saved states are the suite's; only the file the
    simulator is built from differs. Upstream is not changed: its adapter
    takes any registry that resolves a task.
    """

    def __init__(self, inner: Any, variant: Path) -> None:
        self._inner = inner
        self._variant = Path(variant)

    def resolve(self, *arguments: Any, **options: Any) -> Any:
        return dataclasses.replace(self._inner.resolve(*arguments, **options), bddl_path=self._variant)

    def get_init_states(self, *arguments: Any, **options: Any) -> Any:
        return self._inner.get_init_states(*arguments, **options)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class SavedStartsRegistry:
    """Upstream's task registry with the task's saved start states replaced by registered ones (framework 0.29.0).

    The variation is a file of the host: an array of simulator states of the
    suite's own definition of the task, one row a start, in the form the
    suite's own saved states have. The task, its language, its goal and the
    file the simulator is built from are the suite's; only where things
    stand at the start differs. A plan that restores saved states
    (``init_mode`` ``saved``) restores row ``(seed - 1) mod N`` of the file.
    Upstream is not changed: its adapter takes any registry that resolves a
    task and gives its saved states. The file is read without unpickling.
    """

    def __init__(self, inner: Any, starts: Path) -> None:
        self._inner = inner
        self._starts = Path(starts)
        self._states: Any = None

    def _load(self) -> Any:
        if self._states is None:
            import numpy as np

            states = np.load(self._starts, allow_pickle=False)
            if states.ndim != 2 or states.shape[0] < 1 or states.dtype != np.float64:
                raise ValueError("saved starts are a two-dimensional array of float64 with one row a start")
            self._states = states
        return self._states

    def resolve(self, *arguments: Any, **options: Any) -> Any:
        return dataclasses.replace(self._inner.resolve(*arguments, **options), init_state_count=len(self._load()))

    def get_init_states(self, *arguments: Any, **options: Any) -> Any:
        states = self._load()
        own = self._inner.get_init_states(*arguments, **options)
        width = getattr(own, "shape", (0, 0))[1] if len(own) else states.shape[1]
        if states.shape[1] != width:
            raise ValueError(f"saved starts have {states.shape[1]} numbers a state; the suite's own have {width}")
        return states

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class ConstructedTaskRegistry:
    """Upstream's task registry with a task constructed on the scene and the saved starts of one of the suite's own (framework 0.32.0).

    The definition file (the scene with every initial region as the suite has it, and another goal), the name and
    the instruction are the constructed task's. The suite, the number and the saved start states are those of the
    task it is built from, so a start of the one is a start of the other. Upstream is not changed: its adapter takes
    any registry that resolves a task, and tells the task's name and instruction as the registry gives them.
    """

    def __init__(self, inner: Any, definition: Path, *, task_name: str, language: str) -> None:
        self._inner = inner
        self._definition = Path(definition)
        self._task_name = task_name
        self._language = language

    def resolve(self, *arguments: Any, **options: Any) -> Any:
        return dataclasses.replace(self._inner.resolve(*arguments, **options), bddl_path=self._definition, task_name=self._task_name, language=self._language)

    def get_init_states(self, *arguments: Any, **options: Any) -> Any:
        return self._inner.get_init_states(*arguments, **options)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def scene_registry(inner: Any, variant: Path) -> Any:
    """The registry of a registered variation of the scene: saved starts (an array file) or another definition file."""
    if Path(variant).suffix == SAVED_STARTS_SUFFIX:
        return SavedStartsRegistry(inner, Path(variant))
    return SceneVariantRegistry(inner, Path(variant))


def registry_of(plan: EpisodePlan, inner: Any, source: Any) -> Any:
    """The registry a plan's episode is built from: the suite's own, a registered variation of its scene, or a constructed task.

    ``source`` is what ``inner`` resolves the plan's suite and number to: a constructed task has to name it.
    """
    if plan.constructed_from is not None:
        if source.task_name != plan.constructed_from:
            raise PlanRefused((f"constructed_from_differs:{source.task_name}",))
        built = ConstructedTaskRegistry(inner, plan.constructed_definition, task_name=plan.task_name, language=plan.instruction)
        return built if plan.scene_variant is None else scene_registry(built, plan.scene_variant)
    if plan.scene_variant is not None:
        return scene_registry(inner, plan.scene_variant)
    return inner


def real_adapter(plan: EpisodePlan, *, sink: Any, recorder: Any, monitors: tuple = ()) -> tuple[Any, Any]:
    """The gated adapter on upstream's ``OffScreenRenderEnv`` and the task of the plan.

    Nothing is created here: the simulator is built by the first reset.
    """
    from cap_harness.libero.registry import LiberoSuiteRegistry

    from friday_agent.adapters.libero_gated import GatedLiberoAdapter

    inner: Any = LiberoSuiteRegistry()
    registry = registry_of(plan, inner, inner.resolve(plan.suite, plan.task_id))
    metadata = registry.resolve(plan.suite, plan.task_id)
    if metadata.task_name != plan.task_name:
        raise PlanRefused((f"task_registry_differs:{metadata.task_name}",))
    adapter = GatedLiberoAdapter(
        registry=registry,
        sink=sink,
        limits=plan.limits,
        recorder=recorder,
        monitors=monitors,
        mode="monitored" if monitors else "collection_only",
        camera_width=plan.camera_width,
        camera_height=plan.camera_height,
        init_mode=plan.init_mode,
        perturbation=None if plan.perturbation is None else Perturbation(load_spec(plan.perturbation), settle_steps=plan.settle_steps),
        tracking=plan.motion_execution != UPSTREAM_LOOPS,
        motion_checks=plan.motion_checks,
    )
    return adapter, metadata


def real_providers(sam3_url: str, pyroki_url: str) -> dict[str, Any]:
    """The two fixed services of the first task (runbook, section 1): SAM3 and PyRoki."""
    from cap_harness.providers.pyroki.client import PyRokiProvider
    from cap_harness.providers.sam3.client import Sam3Provider

    return {"sam3": Sam3Provider(base_url=sam3_url), "pyroki": PyRokiProvider(base_url=pyroki_url)}


def real_grasps(grasp_url: str) -> Any:
    """The client of the grasp-proposal service (framework 0.59.0): ASPIRE's Contact-GraspNet client, with its defaults."""
    from cap_harness.providers.graspnet.client import ContactGraspNetProvider

    return ContactGraspNetProvider(base_url=grasp_url)


def grasp_url_of(environment: Mapping[str, str]) -> str | None:
    """The address of the grasp-proposal service the host names, or None when it names none."""
    return (environment.get(GRASP_VARIABLE) or "").strip() or None


def real_motion(motion_url: str) -> Any:
    """The client of the planner that checks collisions (framework 0.19.0): ASPIRE's cuRobo client, asking once."""
    from friday_agent.motion import MotionProvider

    return MotionProvider(motion_url, timeout_s=MOTION_TIMEOUT_S)


def api_options(providers: Mapping[str, Any], record: Callable[[Mapping[str, Any]], None]) -> dict[str, Any]:
    """What the public API of the episode is built with: ``pyroki + interpolation + composed``.

    With a planner that checks collisions among the providers (``motion``, framework 0.19.0) the API can also be
    asked for it by a strategy; the default strategy stays upstream's. Every call of it is a row, like the others.
    With a provider of grasp proposals among them (``grasp``, framework 0.59.0) ``generate_grasps`` asks it, and every
    call is a row under the name ``contact_graspnet``; without one the tool answers that its backend is not configured.
    """
    options: dict[str, Any] = {
        "segmentation_provider": RecordedProvider(providers["sam3"], "sam3", record),
        "ik_providers": {"pyroki": RecordedProvider(providers["pyroki"], "pyroki", record)},
        "default_camera": "agentview",
    }
    if providers.get("motion") is not None:
        recorded = RecordedProvider(providers["motion"], "curobo", record)
        options.update(
            trajectory_planning_providers={"curobo": recorded},
            integrated_pose_planning_providers={"curobo-integrated": recorded},
            motion_provider=providers["motion"],
        )
    if providers.get("grasp") is not None:
        options["grasp_providers"] = {GRASP_BACKEND: RecordedProvider(providers["grasp"], "contact_graspnet", record)}
    return options


# ------------------------------------------------------------------------------ the checks
def _host_only_keys(value: Any, found: set[str]) -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key in HOST_ONLY_KEYS:
                found.add(key)
            _host_only_keys(item, found)
    elif isinstance(value, list | tuple):
        for item in value:
            _host_only_keys(item, found)


def _flag_set(value: Any, name: str) -> bool:
    if isinstance(value, Mapping):
        return value.get(name) is True or any(_flag_set(item, name) for item in value.values())
    if isinstance(value, list | tuple):
        return any(_flag_set(item, name) for item in value)
    return False


def protocol_check(host_directory: Path | str, public_directory: Path | str, *, limits: LifecycleLimits) -> dict[str, Any]:
    """Compare the two records of one run: what the gate kept, and whether the count of steps holds.

    It reads the host's record, so its result is host-only. ``steps_after_success``
    is the number of public control steps that were sent after the first
    native step at which the simulator's success flag was set: with upstream's
    interface that number is zero, because its action loops stop on the flag.
    """
    host = read_rows(host_directory, HOST_RECORD)
    public = read_rows(public_directory, PUBLIC_RECORD)
    leaked: set[str] = set()
    terminated = False
    for row in public:
        body = dict(row)
        if row.get("record") == "event" and row.get("event") in ("program_end", "run_manifest"):
            body = {key: value for key, value in row.items() if key not in (*_PROGRAM_OWN, "manifest")}
        elif row.get("record") == "event" and row.get("event") == PLANNER_EVENT:
            # A row of the planner's trace: the model's own names for its facts, roles and parameters.
            body = {key: value for key, value in row.items() if key != "planner"}
        _host_only_keys(body, leaked)
        terminated = terminated or _flag_set(body, "terminated")

    host_steps = [row for row in host if row["record"] == "step"]
    public_steps = [row for row in public if row["record"] == "step"]
    end = next((row for row in reversed(public) if row.get("event") == "episode_end"), None)
    program = next((row for row in reversed(public) if row.get("event") == "program_end"), None)
    success_native = next(
        (row["step"] for row in host_steps if row.get("done") or (isinstance(row.get("info"), Mapping) and row["info"].get("success"))),
        None,
    )
    success_public = None if success_native is None else success_native - limits.settle_steps
    after = None
    action_at_success = None
    if success_public is not None:
        after = sum(1 for row in public_steps if row["step_index"] > success_public)
        action_at_success = next((row.get("action") for row in public_steps if row["step_index"] == success_public), None)
    providers: dict[str, dict[str, Any]] = {}
    for row in public:
        if row.get("event") != "provider_call":
            continue
        entry = providers.setdefault(f"{row['provider']}.{row['method']}", {"calls": 0, "failed": 0, "wall_ms": []})
        entry["calls"] += 1
        entry["failed"] += 0 if row.get("ok") is not False and row.get("raised") is None else 1
        entry["wall_ms"].append(row["wall_ms"])
    for entry in providers.values():
        ordered = sorted(entry.pop("wall_ms"))
        entry["wall_ms_median"] = ordered[len(ordered) // 2]
        entry["wall_ms_max"] = ordered[-1]
    return {
        "host_only_keys_in_public_record": sorted(leaked),
        "terminated_set_in_public_record": terminated,
        "native_steps": len(host_steps),
        "public_steps": len(public_steps),
        "steps_agree": len(host_steps) == len(public_steps) + limits.settle_steps,
        "within_step_budget": len(host_steps) <= limits.step_budget,
        "success_first_native_step": success_native,
        "success_first_public_step": success_public,
        "action_at_success": action_at_success,
        "steps_after_success": after,
        "program_ending": None if program is None else program.get("ending"),
        "program_ok": None if program is None else program.get("ok"),
        "tools_served": None if program is None else len(program.get("tools_served") or ()),
        "termination_reason": None if end is None else end.get("termination_reason"),
        "episode_end_written": end is not None,
        "provider_calls": providers,
    }


# --------------------------------------------------------------------------------- running
def default_recorder(public_dir: Path, host_dir: Path) -> TimedPublicRecorder:
    """The public recorder of an episode as :func:`run_plan` builds it unless it is given another (framework 1.0.0rc1).

    The rows go to ``public_dir`` as they arrive, and the wall clock of each to the host's ``timing.jsonl`` (0.27.0).
    """
    return TimedPublicRecorder(DiskPublicRecorder(public_dir), host_dir / TIMING_FILE)


def run_plan(
    plan: EpisodePlan,
    run_root: Path | str,
    *,
    sam3_url: str = DEFAULT_SAM3_URL,
    pyroki_url: str = DEFAULT_PYROKI_URL,
    motion_url: str = DEFAULT_MOTION_URL,
    grasp_url: str | None = None,
    ledger: Any = None,
    build_adapter: Callable[..., tuple[Any, Any]] = real_adapter,
    build_providers: Callable[[str, str], Mapping[str, Any]] = real_providers,
    build_motion: Callable[[str], Any] = real_motion,
    build_grasps: Callable[[str], Any] = real_grasps,
    identity: Callable[[], Mapping[str, Any]] = environment_identity,
    answers: Callable[[str], bool] = port_answers,
    environment: Mapping[str, str] | None = None,
    watch: Callable[[], Any] = GpuWatch,
    clock: Callable[[], float] = time.time,
    feature_limits: Any = None,
    record_shared_calls: bool = False,
    build_recorder: Callable[[Path, Path], Any] | None = None,
    handed: str | None = None,
) -> dict[str, Any]:
    """Run ``plan`` once below ``run_root`` and return the host's summary of it.

    The summary is written to ``host_only/<name>/summary.json``. It holds the
    host's evaluation: it is the operator's and is not handed to a role.
    ``ledger`` is the usage ledger of the cycle; a ``development_collection``
    needs it, because its reset starts the development clock.

    ``handed`` (framework 1.0.1): what the Host hands the planner of this run
    at its start, beside the program, as its JSON text (:func:`friday_agent.run.run_episode`);
    the summary names it by its SHA-256 (``handed``). A plan without a planner
    is handed nothing. Without it the run and its summary are what they were.

    ``record_shared_calls`` (framework 0.44.0; the user's decision of 2026-12-06,
    PROJECT.md D114): the host keeps a passive record of the program's calls
    into the functions of its skill library (:mod:`friday_agent.shared_calls`),
    in ``host_only/<name>/shared_calls.jsonl``, and the summary says whether the
    watch was on and how often each function was entered. Nothing of it is in
    the public record, and the program is given nothing. Without it the run and
    its summary are what they were.

    ``build_recorder`` (framework 1.0.0rc1): what receives the public rows of the
    episode, built from the public directory and the host's directory of the run
    after the host sink and closed with it. None: :func:`default_recorder`, the
    recorder of every earlier version.
    """
    environment = os.environ if environment is None else environment
    run_root = Path(run_root)
    public_dir, host_dir = run_root / "public" / plan.name, run_root / "host_only" / plan.name
    reasons: list[str] = []
    notes: list[str] = []
    if public_dir.exists() or host_dir.exists():
        reasons.append("run_directory_was_used")
    try:
        source = plan.program.read_text(encoding="utf-8")
    except OSError as error:
        source = ""
        reasons.append("program_not_readable")
        notes.append(f"{type(error).__name__}: {plan.program}")
    found_digest = hashlib.sha256(source.encode()).hexdigest()
    if source and found_digest != plan.program_sha256:
        reasons.append("program_is_not_the_one_the_plan_names")
        notes.append(f"found {found_digest}")
    if plan.planned and source:
        try:
            model_text = plan.skill_model.read_text(encoding="utf-8")
        except OSError as error:
            model_text = ""
            reasons.append("skill_model_not_readable")
            notes.append(type(error).__name__)
        if model_text and hashlib.sha256(model_text.encode()).hexdigest() != plan.skill_model_sha256:
            reasons.append("skill_model_is_not_the_one_the_plan_names")
        elif model_text:
            try:
                # What runs: the functions of the program and one call of the planner on the declaration.
                source = compose(source, model_text, ordering=plan.search_ordering, bounds=plan.search_bounds, policy=plan.search_policy)
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                reasons.append("skill_model_not_usable")
                notes.append(f"{type(error).__name__}: {error}"[:1500])
    if plan.constructed_definition is not None:
        try:
            if hashlib.sha256(plan.constructed_definition.read_bytes()).hexdigest() != plan.constructed_definition_sha256:
                reasons.append("constructed_definition_is_not_the_one_the_plan_names")
        except OSError as error:
            reasons.append("constructed_definition_not_readable")
            notes.append(type(error).__name__)
    if plan.scene_variant is not None:
        try:
            scene_digest = hashlib.sha256(plan.scene_variant.read_bytes()).hexdigest()
        except OSError as error:
            scene_digest = ""
            reasons.append("scene_variant_not_readable")
            notes.append(type(error).__name__)
        if scene_digest and scene_digest != plan.scene_variant_sha256:
            reasons.append("scene_variant_is_not_the_one_the_plan_names")
    if plan.perturbation is not None:
        try:
            perturbation_digest = hashlib.sha256(plan.perturbation.read_bytes()).hexdigest()
        except OSError as error:
            perturbation_digest = ""
            reasons.append("perturbation_not_readable")
            notes.append(type(error).__name__)
        if perturbation_digest and perturbation_digest != plan.perturbation_sha256:
            reasons.append("perturbation_is_not_the_one_the_plan_names")
        elif perturbation_digest:
            try:
                load_spec(plan.perturbation)
            except ValueError as error:
                reasons.append("perturbation_not_usable")
                notes.append(str(error)[:500])
    if plan.interface_fault is not None:
        try:
            fault_digest = hashlib.sha256(plan.interface_fault.read_bytes()).hexdigest()
        except OSError as error:
            fault_digest = ""
            reasons.append("interface_fault_not_readable")
            notes.append(type(error).__name__)
        if fault_digest and fault_digest != plan.interface_fault_sha256:
            reasons.append("interface_fault_is_not_the_one_the_plan_names")
        elif fault_digest:
            try:
                load_fault(plan.interface_fault)
            except ValueError as error:
                reasons.append("interface_fault_not_usable")
                notes.append(str(error)[:500])
    told_identity = dict(identity())
    reasons.extend(upstream_refusals(told_identity))
    if environment.get("MUJOCO_GL") != "egl" or not environment.get("MUJOCO_EGL_DEVICE_ID", "").isdigit():
        # Never render on a device the operator did not name: the cards are shared.
        reasons.append("rendering_device_not_chosen")
    services = {"sam3": sam3_url, "pyroki": pyroki_url}
    if plan.motion_backend is not None:
        services["motion"] = motion_url  # asked for only by a plan that names the backend
    if grasp_url:
        services["grasp"] = grasp_url  # framework 0.59.0: named by the host that runs the service; an episode is refused while it is silent
    for name, url in services.items():
        if not answers(url):
            reasons.append(f"provider_does_not_answer:{name}")
    reference_digest = motion_reference_digest(run_root)
    if plan.purpose in DEVELOPMENT:
        if ledger is None:
            reasons.append("development_needs_the_ledger_of_the_cycle")
        elif ledger.blocked:
            reasons.extend(f"ledger:{reason}" for reason in ledger.blocked)
        elif plan.purpose in _RESETS_OF_A_HAND_OVER:
            reasons.extend(f"ledger:{reason}" for reason in ledger.development_reset_refusal())
        if reference_digest is None:
            reasons.append("motion_reference_not_registered")
    elif plan.purpose == "frozen_check":
        # A check of a frozen bundle is measured like a development episode. It is not an episode of the
        # development window; with the ledger of the cycle it runs inside the window of the frozen checks.
        if reference_digest is None:
            reasons.append("motion_reference_not_registered")
        if ledger is not None:
            reasons.extend(f"ledger:{reason}" for reason in ledger.stage_refusal("frozen_checks"))
    monitors: tuple = ()
    if plan.monitored:
        try:
            spec_text = plan.monitor_spec.read_text(encoding="utf-8")
            monitor_text = plan.monitor_source.read_text(encoding="utf-8")
        except OSError as error:
            spec_text = monitor_text = ""
            reasons.append("monitor_not_readable")
            notes.append(type(error).__name__)
        digests = (hashlib.sha256(spec_text.encode()).hexdigest(), hashlib.sha256(monitor_text.encode()).hexdigest())
        if spec_text and digests != (plan.monitor_spec_sha256, plan.monitor_source_sha256):
            reasons.append("monitor_is_not_the_one_the_plan_names")
        elif spec_text:
            try:
                monitors = ((spec_from_json(spec_text), declare_monitor(monitor_text)),)
            except ValueError as error:
                # What the declaration or the source lacks is the writer's to read: it is told in the notes.
                reasons.append("monitor_not_usable")
                notes.append(str(error)[:1500])
    if reasons:
        raise PlanRefused(tuple(reasons), tuple(notes))

    summary: dict[str, Any] = {
        "schema": 1,
        "plan": plan.describe(),
        "public": str(public_dir),
        "host_only": str(host_dir),
        "identity": told_identity,
        "services": services,
        "rendering": {key: environment.get(key) for key in ("MUJOCO_GL", "MUJOCO_EGL_DEVICE_ID", "CUDA_VISIBLE_DEVICES")},
        "motion_reference_sha256": reference_digest,
        "llm_calls": 0,
        "development_clock_started_at": None,
        "development_window_started_at": None,
    }
    # Host-only (framework 0.27.0): the wall clock of every public row, in a file of the host beside its record. The
    # public record is written by the same recorder as before and is byte for byte what it is without the clock.
    sink = DiskHostSink(host_dir)
    recorder = (default_recorder if build_recorder is None else build_recorder)(public_dir, host_dir)
    adapter: Any = None
    clock_started: list[float] = []

    window_started: list[float] = []
    stage_window: list[float] = []

    def before_reset() -> None:
        if plan.purpose == "development_collection":
            clock_started.append(ledger.start_development_clock(f"first development reset: plan {plan.name}"))
        elif plan.purpose in _RESETS_OF_A_HAND_OVER:
            window_started.append(ledger.start_development_reset(f"plan {plan.name}"))
        elif plan.purpose == "frozen_check" and ledger is not None:
            # The first check enters the stage; its window is counted from here.
            stage = ledger.enter_stage("frozen_checks", note=f"plan {plan.name}")
            stage_window.extend((stage["starts_at"], stage["ends_at"]))

    # Host-only (framework 0.44.0): the passive record of the program's calls into the functions of its skill library, kept as the rows come.
    shared_writer: Any = None
    if record_shared_calls:
        watched = shared_calls.targets(source)
        shared_writer = shared_calls.Writer(host_dir / shared_calls.FILE, watched)

    started = clock()
    try:
        adapter, task_ref = build_adapter(plan, sink=sink, recorder=recorder, **({"monitors": monitors} if monitors else {}))
        providers = build_providers(sam3_url, pyroki_url)
        if grasp_url:
            providers = {**providers, "grasp": build_grasps(grasp_url)}
        fault: InterfaceFault | None = None
        if plan.motion_backend is not None:
            providers = {**providers, "motion": build_motion(motion_url)}
            if plan.interface_fault is not None:
                # Host-only: the client of this episode asks the registered fault before every request, and the
                # planner's notes tell the fault which skill is being executed.
                fault = InterfaceFault(load_fault(plan.interface_fault))
                providers["motion"].fault = fault
        with watch() as gpu:
            try:
                report = run_episode(
                    adapter=adapter,
                    task_ref=task_ref,
                    seed=plan.seed,
                    program_source=source,
                    api_options=api_options(providers, lambda fields: adapter.record_event("provider_call", fields)),
                    process_limits=ProcessLimits(),
                    worker_log_dir=host_dir,
                    before_reset=before_reset,
                    feature_limits=feature_limits,
                    expected_bundle_hash=plan.expected_bundle_hash,
                    planner=plan.planned,
                    **({} if fault is None else {"on_planner_note": fault.note}),
                    **({} if shared_writer is None else {"shared_functions": [(item["function"], item["line"]) for item in watched], "on_shared_call": shared_writer}),
                    **({} if handed is None or not plan.planned else {"handed": handed}),  # 1.0.1: beside the program, for its planner
                )
                summary.update(
                    valid=report.valid,
                    started=report.started,
                    invalid_reasons=list(report.invalid_reasons),
                    bundle_hash=report.manifest["bundle_hash"],
                    sealed=None if report.sealed is None else dict(report.sealed),
                    host_failures=len(report.host_failures),
                    process=report.process,
                )
                if handed is not None and plan.planned:
                    # Host-only (framework 1.0.1): what the planner of this run was handed at its start, by its SHA-256.
                    summary["handed"] = {"sha256": handed_digest(json.loads(handed))}
                if fault is not None:
                    # Host-only: at which request and in which skill the registered fault started, how many requests
                    # it silenced and when it ended. A fault that never started (no thing was carried while a skill
                    # executed) says so: the run is then not a run of its registered situation.
                    summary["interface_fault"] = {"label": plan.interface_fault_label, **fault.told()}
                    # Host-only (framework 0.20.1; PROJECT.md D62, item 2): the host's listener told the fault which
                    # skill executes. Every note it raised on is counted, and the first is kept: a fault whose listener
                    # failed may have started or ended at other points than registered, and is not read as one that ran.
                    failed = tuple(report.listener_failures)
                    summary["host_listener"] = {"failures": len(failed), "first": dict(failed[0]) if failed else None}
                    summary["interface_fault"]["listener_failures"] = len(failed)
                if plan.perturbation is not None:
                    # Host-only: whether the registered perturbation was applied, at which native step, and what it changed.
                    told = getattr(adapter, "perturbation_told", None) or {}
                    summary["perturbation"] = {"label": plan.perturbation_label, **told}
                    # Whether the host made the registered change (framework 0.11.0; Agent A's review, A-0064 (2)(vi)).
                    # A run in which it did not is what it is as an episode and is not a run of its registered
                    # situation: said at the top of the summary, so that a change that did not happen is never read
                    # as an agent that missed it. `valid` keeps its meaning; a perturbation that waits for a
                    # condition of the scene may rightly never be applied.
                    summary["registered_change"] = (
                        "applied" if told.get("applied") is not None else (f"failed:{told['error']}" if told.get("error") else "not_applied")
                    )
            except RunRefused as refused:
                summary.update(refused=list(refused.reasons), notes=list(refused.notes))
        summary["gpu"] = gpu.describe()
    finally:
        try:
            if adapter is not None:
                adapter.close()
        finally:
            recorder.close()
            sink.close()
            if shared_writer is not None:
                shared_writer.close()
    if shared_writer is not None:
        summary["shared_calls"] = shared_calls.summary(shared_calls.read(host_dir / shared_calls.FILE))
    ended = clock()
    summary["development_clock_started_at"] = clock_started[0] if clock_started else None
    summary["development_window_started_at"] = window_started[0] if window_started else None
    summary["frozen_checks_window"] = list(stage_window) or None
    summary["wall"] = {"started": started, "ended": ended, "seconds": ended - started}
    if "refused" not in summary and summary.get("started"):
        summary["evaluation"] = evaluate_run(host_dir, public_dir)  # host-only
        summary["protocol"] = protocol_check(host_dir, public_dir, limits=plan.limits)
        if plan.purpose in DEVELOPMENT or plan.purpose == "frozen_check":
            summary["motion"] = _measured(run_root, host_dir, public_dir, monitors)  # host-only
    own, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    summary["resources"] = {
        "host_peak_rss_mib": own.ru_maxrss / 1024.0,
        "workers_peak_rss_mib": children.ru_maxrss / 1024.0,
        "host_cpu_s": own.ru_utime + own.ru_stime,
        "public_bytes": directory_bytes(public_dir),
        "host_only_bytes": directory_bytes(host_dir),
        "disk_free_bytes": shutil.disk_usage(run_root).free,
    }
    path = host_dir / SUMMARY_FILE
    with open(path, "x", encoding="utf-8") as stream:
        os.chmod(path, 0o600)
        json.dump(summary, stream, indent=1, sort_keys=True, default=str)
        stream.write("\n")
    return summary


def _measured(run_root: Path, host_dir: Path, public_dir: Path, monitors: tuple) -> dict[str, Any]:
    """The episode against the host's motion reference; the series stays in ``motion.json``.

    A reference that cannot be measured on this record is told by the type of
    the error: the episode stands as it was run.
    """
    try:
        reference = json.loads((run_root / "host_only" / MOTION_REFERENCE_FILE).read_text(encoding="utf-8"))
        windows = {spec.name: spec.progress_window_steps for spec, _ in monitors}
        score = score_motion(host_dir, public_dir, reference, monitor_windows=windows)
    except (OSError, ValueError, KeyError, StopIteration) as error:
        return {"error": type(error).__name__}
    return {key: value for key, value in score.items() if key not in ("series", "reference")}


# ------------------------------------------------------------------------------------- CLI
def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One host-run episode on the real LIBERO simulator")
    parser.add_argument("--plan", required=True, choices=sorted(plans()))
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--sam3-url", default=os.environ.get("CAP_HARNESS_SAM3_URL", DEFAULT_SAM3_URL))
    parser.add_argument("--pyroki-url", default=DEFAULT_PYROKI_URL)
    parser.add_argument("--ledger", type=Path, help="the usage ledger of the cycle (needed by a development plan)")
    parser.add_argument("--campaign", type=Path, help="the campaign configuration the ledger belongs to")
    parser.add_argument("--register-motion-reference", type=Path, help="a JSON file of the operator; starts nothing")
    parser.add_argument("--launch", action="store_true", help="run the plan; without it nothing is started")
    parser.add_argument("--name", help="run the plan under this name: a record directory is written once")
    options = parser.parse_args(arguments)
    plan = plans()[options.plan]
    if options.name is not None:
        if not options.name or not all(part.isalnum() for part in options.name.replace(".", "-").split("-")):
            parser.error("a run is named by letters, digits, '-' and '.'")
        plan = dataclasses.replace(plan, name=options.name, note=f"{plan.note} (plan {plan.name}, run again as {options.name})")

    if options.register_motion_reference is not None:
        reference = json.loads(options.register_motion_reference.read_text(encoding="utf-8"))
        print(json.dumps({"motion_reference_sha256": register_motion_reference(options.run_root, reference)}))
        return 0

    from friday_agent.campaign import load_campaign
    from friday_agent.features import FeatureLimits

    campaign = load_campaign(options.campaign or Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    ledger = None
    if options.ledger is not None:
        from friday_agent.ledger import UsageLedger

        ledger = UsageLedger.open(options.ledger, campaign=campaign)

    if not options.launch:
        identity = environment_identity()
        told = {
            "plan": plan.describe(),
            "identity": identity,
            "upstream_refusals": upstream_refusals(identity),
            "services": {
                "sam3": {"url": options.sam3_url, "answers": port_answers(options.sam3_url)},
                "pyroki": {"url": options.pyroki_url, "answers": port_answers(options.pyroki_url)},
                **({"grasp": {"url": grasp_url, "answers": port_answers(grasp_url)}} if (grasp_url := grasp_url_of(os.environ)) else {}),
            },
            "rendering": {key: os.environ.get(key) for key in ("MUJOCO_GL", "MUJOCO_EGL_DEVICE_ID", "CUDA_VISIBLE_DEVICES")},
            "gpu": gpu_snapshot(),
            "disk_free_bytes": shutil.disk_usage(options.run_root.parent if not options.run_root.exists() else options.run_root).free,
            "motion_reference_sha256": motion_reference_digest(options.run_root),
            "ledger": None if ledger is None else ledger.summary(),
            "launched": False,
        }
        print(json.dumps(told, indent=1, sort_keys=True, default=str))
        return 0

    try:
        summary = run_plan(
            plan,
            options.run_root,
            sam3_url=options.sam3_url,
            pyroki_url=options.pyroki_url,
            grasp_url=grasp_url_of(os.environ),
            ledger=ledger,
            feature_limits=FeatureLimits.of_campaign(campaign) if plan.monitored else None,
        )
    except PlanRefused as refused:
        print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
        return 2
    print(json.dumps(summary, indent=1, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
