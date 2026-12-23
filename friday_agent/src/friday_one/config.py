"""A campaign of Friday 1.0, as its ``campaign.json`` registers it.

Every number the Host enforces is read from that file: the registered budgets (``budgets``), the new quotas of the
design's §3 and §8 (``quotas``), the session rules of §4 (``session``) and the usage line (``usage``). No module holds
one of them as a constant; a module that needs one is given the :class:`Campaign` or the number.

The file is written once, before the run, and never changed while it runs: :class:`Campaign` keeps its SHA-256, and
the orchestrator refuses to go on when the file on disk is no longer the one the campaign was initialized with.
Every path in it is absolute; nothing is read from the environment.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import task_order

SCHEMA = 1
FILE = "campaign.json"
TASK = re.compile(r"^(libero_[a-z0-9_]+)/(\d{1,3})$")
ROLES = ("actor", "proposer", "curator")
EVALUATION = "evaluation"
"""The section of a campaign that has no role: programs of another campaign's checkpoint run from given starts
(:mod:`friday_one.stage_given`)."""
PROGRAMS = ("as_frozen", "linked")
OF_ROLES = ("model", "effort", "login_config", "quotas", "session", "usage", "seeds", "inline_wait_s", "library")
"""What a campaign.json says of its roles, and an evaluation therefore does not hold."""
TAG = re.compile(r"^[a-z0-9][a-z0-9-]{0,15}$")
DISK_FLOOR_GB = 1000
"""The free space (GB of 10**9 bytes) under which no episode of a campaign starts, when its ``disk.floor_gb`` names none:
above the floors of the campaigns that share the filesystem (500 and 800 GB), so that 1.0 stops writing first."""

# What a campaign.json must hold, by section: the key and the type of its value (int: a whole number >= 0).
_REQUIRED: dict[str, dict[str, Any]] = {
    "budgets.first": {"runs": int, "revisions": int},
    "budgets.challenge": {"questions": int, "trials_per_question": int, "retests_of_an_open_question": int, "revisions": int, "late_revisions": int},
    "budgets.episode": {"max_steps": int, "max_seconds": int},
    "budgets.turns_per_task": {"actor": int, "proposer": int, "curator": int},
    "budgets.turn_tokens": {"actor": int, "proposer": int, "curator": int},
    "budgets.stage_tokens": {"actor_develop": int, "actor_challenge_revision": int, "proposer_question": int, "curator_round": int},
    "budgets.turn_wall_clock_s": {"actor": int, "proposer": int, "curator": int},
    "budgets.campaign": {"tokens": (int, type(None)), "episodes": (int, type(None)), "hours": (int, float, type(None))},
    "quotas.first": {"practice_runs": int, "control_steps": int, "observation_queries": int},
    "quotas.per_revision": {"practice_runs": int, "control_steps": int, "observation_queries": int},
    "quotas.challenge_revision": {"practice_runs": int, "control_steps": int, "observation_queries": int},
    "quotas.proposer_question": {"observation_queries": int, "scene_checks": int},
    "quotas.curator": {"tasks_for_verified": int, "working_starts": int, "confirmation_starts": int, "n_ind": int, "episodes_per_round": int, "episodes_carry_max": int,
                       "regression_pairs": int, "repairs_at_confirmation": int, "actor_adaptation_sessions": int, "sweeps": int, "record": str},
    "session": {"resume_if_idle_below_s": int, "resume_if_context_at_most": int, "turns_without_progress": int, "seal_hits_per_conversation": int, "tool_text_tokens": int,
                "images_per_call": int},
    "seeds": {"first": int, "ordinary": int, "trials": list, "pool": list, "final_fresh": list},
    "usage": {"hold_seven_day_pct": (int, float), "hold_five_hour_pct": (int, float)},
}


_WITHOUT_ROLES = {"model": "", "effort": "", "pool": "", "quotas": {}, "session": {}, "usage": {}, "seeds": {}, "inline_wait_s": 1.0}


def _at(raw: Mapping[str, Any], dotted: str) -> Any:
    value: Any = raw
    for part in dotted.split("."):
        if not isinstance(value, Mapping) or part not in value:
            return None
        value = value[part]
    return value


def _whole(value: Any) -> bool:
    return type(value) is int and value >= 0


def evaluation_problems(raw: Mapping[str, Any]) -> list[str]:
    """What keeps the ``evaluation`` section, and what stands beside it, from saying which programs run where."""
    told = raw[EVALUATION]
    if not isinstance(told, Mapping):
        return [f"`{EVALUATION}` is an object"]
    found = [f"an evaluation has no role and no session: `{key}` is left out" for key in OF_ROLES if key in raw]
    extra = sorted(set(told) - {"checkpoint", "manifest_sha256", "programs", "tree", "starts", "valid_runs"})
    if extra:
        found.append(f"`{EVALUATION}` holds checkpoint, manifest_sha256, programs, tree, starts and valid_runs; not {', '.join(extra)}")
    if not isinstance(told.get("checkpoint"), str) or not Path(told["checkpoint"]).is_absolute():
        found.append(f"`{EVALUATION}.checkpoint` is the absolute path of a checkpoint (friday_one.curation.checkpoint)")
    if not re.fullmatch(r"[0-9a-f]{64}", str(told.get("manifest_sha256"))):
        found.append(f"`{EVALUATION}.manifest_sha256` is the SHA-256 of the checkpoint's manifest.json")
    if told.get("programs", PROGRAMS[0]) not in PROGRAMS:
        found.append(f"`{EVALUATION}.programs` is one of {', '.join(PROGRAMS)}")
    if told.get("tree") is not None:
        if not isinstance(told["tree"], str) or not Path(told["tree"]).is_absolute():
            found.append(f"`{EVALUATION}.tree` is the absolute path of the tree the programs were frozen on, or null for this campaign's own")
        elif told.get("programs", PROGRAMS[0]) != "as_frozen":
            found.append(f"`{EVALUATION}.tree` is of programs run as frozen: linked programs are frozen again on this campaign's own tree")
    if type(told.get("valid_runs", 1)) is not int or told.get("valid_runs", 1) < 1:
        found.append(f"`{EVALUATION}.valid_runs` is how many valid runs each program has from each start: a whole number, 1 or more")
    starts = told.get("starts")
    lists = {"": starts} if isinstance(starts, list) else dict(starts) if isinstance(starts, Mapping) else {}
    if not lists:
        found.append(f"`{EVALUATION}.starts` is a list of seeds, or lists by task or suite")
    tasks = [task for task in raw.get("tasks") or () if isinstance(task, str)] if isinstance(raw.get("tasks"), list) else []
    for key, seeds in lists.items():
        where = f"`{EVALUATION}.starts{'.' + str(key) if key else ''}`"
        if not isinstance(seeds, list) or not seeds or not all(_whole(seed) for seed in seeds) or len(set(seeds)) != len(seeds):
            found.append(f"{where} is a list of seeds, each named once")
        if key and not any(task == key or task.partition("/")[0] == key for task in tasks):
            found.append(f"{where} is of no task of this campaign")
    left = [task for task in tasks if _starts_of(starts, task) is None]
    if lists and left:
        found.append(f"`{EVALUATION}.starts` names no start for {', '.join(left)}")
    limits = _at(raw, "budgets.campaign")
    if raw.get("budgets") is not None and (not isinstance(raw["budgets"], Mapping) or set(raw["budgets"]) != {"campaign"} or not isinstance(limits, Mapping)):
        found.append("`budgets` of an evaluation holds `campaign` alone: its ceilings of episodes and hours")
    elif isinstance(limits, Mapping):
        if limits.get("tokens", 0) != 0 or isinstance(limits.get("tokens"), bool):
            found.append("`budgets.campaign.tokens` of an evaluation is 0")
        for key in ("episodes", "hours"):
            if limits.get(key) is not None and (isinstance(limits[key], bool) or not isinstance(limits[key], (int, float)) or limits[key] <= 0):
                found.append(f"`budgets.campaign.{key}` is a number above zero, or null")
    if isinstance(raw.get("methods"), Mapping):
        from friday_one import methods

        # An option of class `evaluator` is no arm and changes no run (an offline reading beside the campaign's own): it says nothing of a role.
        found += [f"`methods.{name}` says how a role works, and an evaluation has none" for name in methods.needing_a_role(raw["methods"])
                  if methods.declared()[name].changes != "evaluator"]
    return found


def _starts_of(starts: Any, task: str) -> list[int] | None:
    """The seeds ``starts`` gives a task: the list itself, or that of the task's own name, or that of its suite."""
    if isinstance(starts, Mapping):
        return starts.get(task, starts.get(task.partition("/")[0]))
    return starts if isinstance(starts, list) else None


def problems(raw: Any) -> list[str]:
    """Everything that keeps ``raw`` from being a campaign.json of this schema, all at once; empty when nothing does."""
    if not isinstance(raw, Mapping):
        return ["a campaign.json is a JSON object"]
    found: list[str] = []
    if raw.get("schema") != SCHEMA:
        found.append(f"`schema` is {SCHEMA}")
    given = EVALUATION in raw  # a campaign with no role: what says how a role works is not asked for
    if given:
        found += evaluation_problems(raw)
    for key in ("name",) if given else ("name", "model", "effort", "pool"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            found.append(f"`{key}` is a text")
    if not isinstance(raw.get("tag"), str) or not TAG.match(raw["tag"]):
        found.append("`tag` is 1 to 16 lower-case letters, digits and '-', starting with a letter or digit")
    found += task_order.problems(raw)
    tasks = raw.get("tasks")
    if not isinstance(tasks, list) or not tasks or not all(isinstance(task, str) and TASK.match(task) for task in tasks):
        found.append("`tasks` is a non-empty list of names `<suite>/<number>`")
    elif len(set(tasks)) != len(tasks):
        found.append("`tasks` names a task twice")
    definitions = raw.get("task_definitions")
    if not isinstance(definitions, Mapping) or (isinstance(tasks, list) and set(definitions) != set(tasks if all(isinstance(t, str) for t in tasks) else [])):
        found.append("`task_definitions` has one entry for each task of `tasks`, and no other")
    else:
        for task, told in definitions.items():
            if not isinstance(told, Mapping) or not isinstance(told.get("language"), str) or not told["language"].strip():
                found.append(f"`task_definitions.{task}.language` is the benchmark's instruction of the task")
            if isinstance(told, Mapping) and told.get("definition_sha256") is not None and not re.fullmatch(r"[0-9a-f]{64}", str(told["definition_sha256"])):
                found.append(f"`task_definitions.{task}.definition_sha256` is 64 hexadecimal digits or null")
    for key in ("tree",):
        if not isinstance(raw.get(key), str) or not Path(raw[key]).is_absolute():
            found.append(f"`{key}` is an absolute path")
    if not given and raw.get("login_config") is not None and (not isinstance(raw["login_config"], str) or not Path(raw["login_config"]).is_absolute()):
        found.append("`login_config` is an absolute path, or null until the login is decided")
    framework = raw.get("framework")
    if not isinstance(framework, Mapping) or not isinstance(framework.get("version"), str):
        found.append("`framework.version` is the version of the frozen tree")
    elif framework.get("code_hash") is not None and not re.fullmatch(r"[0-9a-f]{64}", str(framework["code_hash"])):
        found.append("`framework.code_hash` is the tree's fingerprint (64 hexadecimal digits), or null in a rehearsal")
    if isinstance(framework, Mapping) and framework.get("code_hash") is None and raw.get("rehearsal") is not True:
        found.append("a campaign that is no rehearsal names the fingerprint of its frozen tree (`framework.code_hash`)")
    if not isinstance(raw.get("services"), Mapping) or not all(isinstance(url, str) for url in raw["services"].values()):
        found.append("`services` maps a service's name to its URL")
    else:
        found += service_problems(raw)
    if type(raw.get("evaluation_version")) is not int:
        found.append("`evaluation_version` is a whole number")
    else:  # one of the versions the Host can judge by, and a frozen one only on its frozen sources (friday_agent.evaluation_versions)
        from friday_agent import evaluation_versions

        found.extend(evaluation_versions.problems_of_campaign(raw["evaluation_version"]))
    if not given and (not isinstance(raw.get("inline_wait_s"), (int, float)) or isinstance(raw.get("inline_wait_s"), bool) or raw["inline_wait_s"] <= 0):
        found.append("`inline_wait_s` is a number of seconds above zero")
    if type(raw.get("episode_parallelism")) is not int or raw["episode_parallelism"] < 1:
        found.append("`episode_parallelism` is a whole number, 1 or more")
    elif raw["episode_parallelism"] > 1:
        found.append("`episode_parallelism` is 1: the Host runs one episode at a time (each run's process writes to the one ledger of episodes), and would do so whatever is named")
    if raw.get("formal_record") not in (None, "queued", "full"):
        found.append("`formal_record` is \"queued\" (the default) or \"full\": how a formal run's record is written (the GPU smoke decides which)")
    for section, fields in ({} if given else _REQUIRED).items():
        block = _at(raw, section)
        if not isinstance(block, Mapping):
            found.append(f"`{section}` is an object")
            continue
        for key, kind in fields.items():
            value = block.get(key, ...)
            if value is ...:
                found.append(f"`{section}.{key}` is missing")
            elif kind is int and not _whole(value):
                found.append(f"`{section}.{key}` is a whole number, zero or more")
            elif kind is list and not (isinstance(value, list) and all(_whole(item) for item in value)):
                found.append(f"`{section}.{key}` is a list of whole numbers")
            elif kind not in (int, list) and (isinstance(value, bool) or not isinstance(value, kind)):
                found.append(f"`{section}.{key}` has the wrong type")
    seeds = raw.get("seeds") if isinstance(raw.get("seeds"), Mapping) and not given else {}
    if all(isinstance(seeds.get(key), list) for key in ("pool", "final_fresh", "trials")) and _whole(seeds.get("first")) and _whole(seeds.get("ordinary")):
        seen = {seeds["first"], seeds["ordinary"]}
        if seeds["first"] == seeds["ordinary"]:
            found.append("`seeds.first` and `seeds.ordinary` are two starts")
        if seen & set(seeds["pool"]) or seen & set(seeds["final_fresh"]):
            found.append("the gate pool and the fresh starts of the final verification hold neither the first nor the ordinary start")
        if set(seeds["final_fresh"]) & (set(seeds["pool"]) | set(seeds["trials"])):
            found.append("the fresh starts of the final verification are starts no role and no gate uses")
    # The usage line (friday_one.usage): the lines above are read; these are optional. ``first_reading``: "probe" (the
    # default: no turn before a reading is on file) or "not_required" (a rehearsal). ``watch_file`` and ``max_age_s`` were
    # read by an earlier guard and are accepted, unread: the reading is the campaign's own ``usage/watch.json``.
    if _at(raw, "usage.first_reading") is not None and _at(raw, "usage.first_reading") not in ("probe", "not_required"):
        found.append("`usage.first_reading` is \"probe\" or \"not_required\"")
    # ``at_seven_day_line``: what a reading at the line of a longer window does to the session it came from (``usage.ends_session``).
    from friday_one.usage import AT_SEVEN_DAY_LINE

    if isinstance(raw.get("usage"), Mapping) and raw["usage"].get("at_seven_day_line", AT_SEVEN_DAY_LINE[0]) not in AT_SEVEN_DAY_LINE:
        found.append("`usage.at_seven_day_line` is \"end_client\" (the default) or \"finish_turn\"")
    if _at(raw, "usage.watch_file") is not None and not isinstance(_at(raw, "usage.watch_file"), str):
        found.append("`usage.watch_file` is a path or null (it is no longer read)")
    if _at(raw, "usage.max_age_s") is not None and not _whole(_at(raw, "usage.max_age_s")):
        found.append("`usage.max_age_s` is a whole number (it is no longer read)")
    # The free-space floor (optional): episodes wait at the gate under it, and ``run`` does not start (DISK_FLOOR_GB by default).
    if "disk" in raw:
        floor = raw["disk"].get("floor_gb", 1) if isinstance(raw["disk"], Mapping) else None
        if not isinstance(raw["disk"], Mapping):
            found.append("`disk` is an object")
        elif isinstance(floor, bool) or not isinstance(floor, (int, float)) or not 0 < floor < float("inf"):
            found.append("`disk.floor_gb` is a number of GB above zero: the free space under which no episode starts")
    if _at(raw, "quotas.curator.record") not in ("lean", None):
        found.append("`quotas.curator.record` is \"lean\": the Curator's runs keep the host record whole and the public one lean (amendment 5)")
    if _at(raw, "quotas.curator.sweeps") not in (0, None):
        found.append("`quotas.curator.sweeps` is 0: sweeps are off in rc1 (amendment 5)")
    if _at(raw, "quotas.curator.actor_adaptation_sessions") not in (0, None):
        found.append("`quotas.curator.actor_adaptation_sessions` is 0 in rc1: the Host lifts and the Curator edits")
    if raw.get("library") is not None and not given:
        from friday_one.curation import carried

        found.extend(carried.problems(raw["library"], raw.get("tasks"), raw))
    # The methodological options (optional; Friday 1.0.1): every key is a declared option and every value one it allows.
    # A campaign without the section runs the 1.0 method (friday_one.methods).
    if "methods" in raw:
        from friday_one import methods

        found.extend(methods.problems(raw["methods"]))
    from friday_one.curation import gate_end  # track L: a phase that ends early tells its cause

    found.extend(gate_end.problems(raw))
    from friday_one.curation import source_copy  # track L: an adapted source copy rests on the check before a copy runs

    found.extend(source_copy.problems(raw))
    from friday_one.curation import relink  # numbers kept as they were verified do not go with numbers composed at every run

    found.extend(relink.problems(raw))
    from friday_one import outcome  # track U: the outcome options together; a final held-out start named twice

    found.extend(outcome.problems(raw))
    return found


@dataclasses.dataclass(frozen=True)
class Campaign:
    """One campaign: its directory, its frozen tree, its tasks in order, and every registered number."""

    dir: Path
    tree: Path
    tasks: tuple[str, ...]
    model: str
    effort: str
    services: Mapping[str, str]
    quotas: Mapping[str, Any]
    budgets: Mapping[str, Any]
    inline_wait_s: float
    episode_parallelism: int
    login_config: Path | None
    seeds: Mapping[str, Any]
    name: str = ""
    tag: str = ""
    pool: str = ""
    task_definitions: Mapping[str, Mapping[str, Any]] = dataclasses.field(default_factory=dict)
    session: Mapping[str, Any] = dataclasses.field(default_factory=dict)
    usage: Mapping[str, Any] = dataclasses.field(default_factory=dict)
    framework: Mapping[str, Any] = dataclasses.field(default_factory=dict)
    evaluation_version: int = 0
    rehearsal: bool = False
    raw: Mapping[str, Any] = dataclasses.field(default_factory=dict, repr=False)
    sha256: str = ""

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, path: Path | str) -> Campaign:
        """From ``<dir>/campaign.json`` (or the directory): every problem told at once as ``ValueError``."""
        path = Path(path)
        file = path / FILE if path.is_dir() else path
        if file.name != FILE:
            raise ValueError(f"a campaign is read from its {FILE}")
        data = file.read_bytes()
        try:
            raw = json.loads(data)
        except ValueError as error:
            raise ValueError(f"{file} is not JSON: {error}") from None
        found = problems(raw)
        if not found:  # a frozen evaluation's reference file, once `init` has placed it in the run root, is the frozen one
            from friday_agent import evaluation_versions

            found = evaluation_versions.problems_of_campaign(raw["evaluation_version"], held=file.parent.resolve() / "run-root" / "host_only")
        if found:
            raise ValueError(f"{file} is not a campaign: " + "; ".join(found))
        order = raw["tasks"] if raw["chosen_by"] == task_order.LISTED else _order_met(file.parent, raw)
        kept, raw = raw, raw if EVALUATION not in raw else {**_WITHOUT_ROLES, **raw, "budgets": {"campaign": {"episodes": None, "hours": None, **(_at(raw, "budgets.campaign") or {}), "tokens": 0}}}
        return cls(
            dir=file.parent.resolve(),
            tree=Path(raw["tree"]),
            tasks=tuple(order),
            model=raw["model"],
            effort=raw["effort"],
            services=dict(raw["services"]),
            quotas=copy.deepcopy(raw["quotas"]),
            budgets=copy.deepcopy(raw["budgets"]),
            inline_wait_s=float(raw["inline_wait_s"]),
            episode_parallelism=int(raw["episode_parallelism"]),
            login_config=Path(raw["login_config"]) if raw.get("login_config") else None,
            seeds=copy.deepcopy(raw["seeds"]),
            name=raw["name"],
            tag=raw["tag"],
            pool=raw["pool"],
            task_definitions=copy.deepcopy(raw["task_definitions"]),
            session=copy.deepcopy(raw["session"]),
            usage=copy.deepcopy(raw["usage"]),
            framework=copy.deepcopy(raw["framework"]),
            evaluation_version=int(raw["evaluation_version"]),
            rehearsal=raw.get("rehearsal") is True,
            raw=kept,
            sha256=hashlib.sha256(data).hexdigest(),
        )

    def take_order(self, tasks: Sequence[str]) -> None:
        """The order the pool is taken in, where it is not the one listed: the one thing of a campaign its log decides
        (:mod:`friday_one.task_order`). The tasks are the registered ones."""
        if sorted(tasks) != sorted(self.raw["tasks"]):
            raise ValueError("the order of a campaign's tasks holds its registered tasks, each once")
        object.__setattr__(self, "tasks", tuple(tasks))

    def unchanged(self) -> bool:
        """Whether the file on disk is still the one this object was read from."""
        try:
            return hashlib.sha256((self.dir / FILE).read_bytes()).hexdigest() == self.sha256
        except OSError:
            return False

    # ------------------------------------------------------------------ places (all below the campaign directory)
    @property
    def events_path(self) -> Path:
        return self.dir / "events.jsonl"

    @property
    def holds_path(self) -> Path:
        return self.dir / "holds.jsonl"

    @property
    def metrics_path(self) -> Path:
        return self.dir / "metrics.jsonl"

    @property
    def lock_path(self) -> Path:
        return self.dir / "machine.lock"

    @property
    def run_root(self) -> Path:
        """Where episodes are recorded (``host_only/``, ``public/``) and where L0 is registered."""
        return self.dir / "run-root"

    @property
    def conversations(self) -> Path:
        return self.dir / "conversations"

    @property
    def store_dir(self) -> Path:
        return self.dir / "store"

    @property
    def provenance_dir(self) -> Path:
        return self.dir / "provenance"

    # ------------------------------------------------------------------ the numbers, read
    @property
    def disk_floor_gb(self) -> float:
        """The free space (GB) of the run root's filesystem under which no episode starts and ``run`` refuses to start:
        ``disk.floor_gb``, or :data:`DISK_FLOOR_GB`."""
        floor = _at(self.raw, "disk.floor_gb")
        return float(DISK_FLOOR_GB if floor is None else floor)

    def method(self, name: str) -> Any:
        """The value of the methodological option ``name`` (:mod:`friday_one.methods`): what the campaign's ``methods``
        section says, else the default, which is the 1.0 rule."""
        from friday_one import methods

        return methods.value(self, name)

    @property
    def evaluation(self) -> Mapping[str, Any]:
        """What an evaluation of given programs says (``evaluation``); empty for a campaign with roles."""
        return self.raw.get(EVALUATION) or {}

    def given_starts(self, task: str) -> list[int]:
        """The seeds an evaluation runs ``task``'s program from, in the order registered."""
        return list(_starts_of(self.evaluation.get("starts"), task) or ())

    def task_index(self, task: str) -> int:
        return self.tasks.index(task) + 1

    def instruction(self, task: str) -> str:
        return str(self.task_definitions[task]["language"])

    def verdicts_allowed(self) -> int:
        """Verdict runs of a first program: its first run and its revisions."""
        return int(self.budgets["first"]["runs"]) + int(self.budgets["first"]["revisions"])

    def develop_allowance(self, revisions: int) -> dict[str, int]:
        """Practice runs, control steps and observation queries of the first-program stage after ``revisions`` failing
        verdicts: the stage's own and each revision's, unused ones carried over."""
        base, more = self.quotas["first"], self.quotas["per_revision"]
        return {key: int(base[key]) + int(revisions) * int(more[key]) for key in ("practice_runs", "control_steps", "observation_queries")}

    def challenge_allowance(self) -> dict[str, int]:
        return {key: int(self.quotas["challenge_revision"][key]) for key in ("practice_runs", "control_steps", "observation_queries")}

    def proposer_allowance(self) -> dict[str, int]:
        return {key: int(self.quotas["proposer_question"][key]) for key in ("observation_queries", "scene_checks")}

    def turns_allowed(self, role: str) -> int:
        return int(self.budgets["turns_per_task"][role])

    def stage_tokens(self, role: str, stage: str) -> int:
        """Budget tokens (input, cache creation, output) every turn of ``role`` in ``stage`` may take together (design
        §15, amendment 6): the Actor's ``develop``; each other stage of the Actor (a challenge revision); a stage of the
        Proposer named ``question-<k>`` one question's, any other stage of it every question's; a Curator round."""
        told = self.budgets["stage_tokens"]
        if role == "actor":
            return int(told["actor_develop"] if stage == "develop" else told["actor_challenge_revision"])
        if role == "proposer":
            questions = 1 if stage.startswith("question-") else int(self.budgets["challenge"]["questions"])
            return questions * int(told["proposer_question"])
        if role == "curator":
            return int(told["curator_round"])
        raise ValueError(f"a role is one of {ROLES}")

    def episode_max_steps(self) -> int:
        return int(self.budgets["episode"]["max_steps"])

    def curator_episodes(self, carried: int) -> int:
        """The episode budget of one Curator round: its own and what earlier rounds left, at most the registered ceiling."""
        own, ceiling = int(self.quotas["curator"]["episodes_per_round"]), int(self.quotas["curator"]["episodes_carry_max"])
        return min(own + max(0, int(carried)), ceiling)


SERVICES = ("sam3", "pyroki", "motion")
GRASP, GRASP_OPTION = "grasp", "infra.grasp_proposals"


def service_problems(raw: Mapping[str, Any]) -> list[str]:
    """What of ``services`` is not the campaign's own set (:data:`SERVICES`, started and stopped by the Host) or the one service
    beside it, the grasp proposals: its address stands there when, and only when, ``methods`` configures it
    (:data:`GRASP_OPTION`), and it is no address of the campaign's set. The Host never starts or stops it."""
    from friday_one import methods

    services, wanted = raw["services"], methods.value(raw, GRASP_OPTION)
    found = [f"`services.{name}` is no service of a campaign: they are {', '.join(SERVICES)}, and {GRASP} where `methods.{GRASP_OPTION}` configures it" for name in services if name not in (*SERVICES, GRASP)]
    if services.get(GRASP) and not wanted:
        found.append(f"`services.{GRASP}` names a grasp-proposal service and `methods.{GRASP_OPTION}` does not configure one: an episode would give it to every program unsaid")
    elif wanted and not services.get(GRASP):
        found.append(f"`methods.{GRASP_OPTION}` is {wanted!r} and `services.{GRASP}` names no address of it")
    elif wanted and services[GRASP] in [services.get(name) for name in SERVICES]:
        found.append(f"`services.{GRASP}` is the address of a service of the campaign's own set, which the Host starts and stops")
    return found


def _order_met(directory: Path, raw: Mapping[str, Any]) -> list[str]:
    log = directory / "events.jsonl"
    if not log.is_file():
        return list(raw["tasks"])
    from friday_one.events import EventLog

    return task_order.met(raw, EventLog(log).read())


def write(path: Path | str, raw: Mapping[str, Any]) -> Path:
    """Write a campaign.json after checking it; refused when one with other bytes is there."""
    found = problems(raw)
    if found:
        raise ValueError("not a campaign: " + "; ".join(found))
    target = Path(path)
    data = (json.dumps(raw, indent=1, sort_keys=False, ensure_ascii=False) + "\n").encode("utf-8")
    if target.exists() and target.read_bytes() != data:
        raise FileExistsError(f"{target} exists with other content: a campaign.json is written once")
    target.parent.mkdir(parents=True, exist_ok=True)
    making = target.with_name(f".{target.name}.making")
    making.write_bytes(data)
    making.rename(target)  # one that is there is whole: a stop in the writing is not "other content" to the next `init`
    return target
