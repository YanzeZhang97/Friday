"""Where one campaign keeps its things on the host. Host side only.

Every tool of this folder is started by `deploy/friday campaign ...`, which gives it the places in the
environment. Nothing here names a machine, a user or an earlier run root: a campaign lives in one directory
the operator chose (FRIDAY_CAMPAIGN_DIR), outside the repository.

    <campaign>/campaign.json        what `campaign init` did, and with which checkout and framework
    <campaign>/experiment.yaml      the operator's configuration of the experiment (from deploy/campaign.example.yaml)
    <campaign>/campaign.yaml        the configuration of the campaign itself: its own name and its three limits (framework 0.48.0;
                                    written once by `campaign init` from experiment.yaml, and named by the ledger and every registration)
    <campaign>/ledger.jsonl         the usage ledger, appended to by the framework alone
    <campaign>/run-root/            the framework's run root: host_only/, public/, workspaces/
    <campaign>/tools/               the launchers a batch of runs calls, written by `campaign init`, and what they print
    <campaign>/logs/                what the steps and the sessions printed
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any


def setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"{name} is not set: the host tools are started by `deploy/friday campaign`")
    return value


HOME = Path(setting("FRIDAY_CAMPAIGN_DIR"))
ROOT = HOME / "run-root"
HOST = ROOT / "host_only"
PUBLIC = ROOT / "public"
LEDGER = HOME / "ledger.jsonl"
TOOLS = HOME / "tools"
LOGS = HOME / "logs"
RECORD = HOME / "campaign.json"
EXPERIMENT = HOME / "experiment.yaml"
CAMPAIGN_FILE = HOME / "campaign.yaml"
OWN_LIMITS = ("tokens", "episodes", "hours")
CONFIG = Path(setting("FRIDAY_CLAUDE_CONFIG_DIR"))
DEPLOY = Path(setting("FRIDAY_DEPLOY_DIR"))
WORLD = DEPLOY / "host" / "scene_world_pool.py"
EVALUATOR_REFERENCE = "handling_reference.v4.json"
MOTION_REFERENCE = "motion_reference.json"
# The launchers the frozen driver's script of a batch calls by name (friday_agent.cycle_core.Core.runs_script), and the scorer the
# registration names (`terms.score_script`).
LAUNCHERS = ("dev.sh", "score.sh")
# The files of this folder and of the entry point that hold the host's logic of a campaign: their digests are registered with a
# sequence and with every cycle (friday_agent.cycle_host.host_record), and a step is refused once one of them has changed.
HOST_LOGIC = ("friday", "lib/common.sh", "lib/campaign.sh", "lib/dev_entry.py", "host/places.py", "host/campaign_init.py", "host/register.py", "host/sheet.py",
              "host/look.py", "host/operate.py", "host/addendum.py", "host/scene_world_pool.py")


def sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def campaign_file() -> Path:
    """The campaign configuration the ledger of this campaign belongs to.

    A campaign of its own (framework 0.48.0) has its file in its own directory, written by `campaign init`. A campaign made in the
    earlier form has none: its ledger is one of the approved W0 configuration, the one file a framework before 0.48.0 accepts.
    """
    import friday_agent

    if CAMPAIGN_FILE.is_file():
        return CAMPAIGN_FILE
    return Path(friday_agent.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml"


def own_terms(told: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The campaign of its own an experiment names (`campaign`: its name and its three limits); None for the earlier form (`ledger`).

    Each limit is a number or null, and all three are written: what is left unset is said, not left out. The form is the
    framework's (friday_agent.campaign.own_source_problems), which says what is wrong with it.
    """
    told = experiment() if told is None else told
    named = told.get("campaign")
    if named is None:
        if "ledger" not in told:
            raise SystemExit("experiment.yaml names the campaign of this experiment (`campaign`: its own name and its three limits; deploy/campaign.example.yaml), "
                             "or, for a frozen framework before 0.48.0, the round and the account of the approved W0 configuration (`ledger`)")
        return None
    if "ledger" in told:
        raise SystemExit("experiment.yaml names `campaign` (a campaign of its own) or `ledger` (a round and an account of the approved W0 configuration), not both")
    if not isinstance(named, dict) or not isinstance(named.get("limits"), dict) or sorted(named) != ["limits", "name"]:
        raise SystemExit("experiment.yaml: `campaign` holds `name` and `limits`, and `limits` holds `tokens`, `episodes` and `hours`, each a number or null")
    if "FILL" in str(named["name"]):
        raise SystemExit("experiment.yaml: `campaign.name` is still the template's: a campaign has a name of its own (letters, digits, '_', '.', '-')")
    return {"name": named["name"], "limits": {key: named["limits"].get(key) for key in OWN_LIMITS} | {key: value for key, value in named["limits"].items() if key not in OWN_LIMITS}}


def later_terms(told: dict[str, Any] | None = None) -> dict[str, Any]:
    """The terms of framework 0.49.0 and 0.50.0 an experiment names: what its tasks are counted by, whether a Curator may keep the library after a
    verification, and whether it may say with its repair that the library is kept if the repair still fails.

    `count_by` is `distinct_instructions` (an instruction that several tasks of the pool share counts once; the rule every sequence
    had, and the one meant when the line is left out) or `task_ids` (every task of the pool counts). `tasks` is checked against
    what the pool has under the rule, here and so before anything of a campaign is made: `counting` then says the rule, how many
    tasks were asked for and how many are eligible. `keep_after_verification: true` lets the hand-over that states the outcome of
    a verification keep the library as it was. Both are terms of a campaign of its own; a framework tree before 0.49.0 knows
    neither, takes distinct instructions and at most 26 tasks, and is told so here. `keep_if_repair_fails: true` (framework 0.50.0)
    goes with `keep_after_verification: true`: the hand-over that makes the one repair of a round may say that the library is
    kept as it was if the repair still fails. A framework tree before 0.50.0 does not know it, and is told so here.
    `carry_forward: true` (framework 0.51.0) goes with `cycle_harness: 5`: the host carries the candidates and the ranking of a
    round forward, and a refused hand-over of the Curator or the Proposer is corrected by the role's next session. A framework
    tree before 0.51.0 does not know it, and is told so here.
    """
    from friday_agent import libero_episode, sequence

    told = experiment() if told is None else told
    rule, keeps, if_fails, carries = told.get("count_by"), told.get("keep_after_verification"), told.get("keep_if_repair_fails"), told.get("carry_forward")
    if carries is not None and type(carries) is not bool:
        raise SystemExit("experiment.yaml: `carry_forward` is true or false")
    if keeps is not None and type(keeps) is not bool:
        raise SystemExit("experiment.yaml: `keep_after_verification` is true or false")
    if if_fails is not None and type(if_fails) is not bool:
        raise SystemExit("experiment.yaml: `keep_if_repair_fails` is true or false")
    known = hasattr(sequence, "COUNTING_RULES")
    own = told.get("campaign") is not None
    if not known or not own:
        if rule not in (None, "distinct_instructions") or keeps or if_fails or carries:
            raise SystemExit("experiment.yaml: `count_by: task_ids`, `keep_after_verification: true`, `keep_if_repair_fails: true` and `carry_forward: true` are terms of a campaign of its own under framework 0.49.0 and later"
                             + ("" if known else f": this framework tree does not know them ({framework()['version']})"))
        return {"counting": None, "keep_after_verification": False, "keep_if_repair_fails": False, "carry_forward": False, "known": known}
    rule = "distinct_instructions" if rule is None else rule
    if rule not in sequence.COUNTING_RULES:
        raise SystemExit(f"experiment.yaml: `count_by` says what a task of the sequence is counted by, one of {', '.join(sequence.COUNTING_RULES)}; it says {rule!r}")
    if not pool_known(told.get("suite")):
        raise SystemExit(f"experiment.yaml: the framework registers no pool `{told.get('suite')}` (friday_agent.libero_episode.POOLS: {', '.join(libero_episode.POOLS)}"
                         + ("; several of them joined by '+' are one pool" if hasattr(libero_episode, "pool_members") else "") + ")")
    tasks = sequence.pool(told["suite"])
    refusal = sequence.count_refusal(tasks, rule, told.get("tasks"))
    if refusal is not None:
        raise SystemExit(f"experiment.yaml: {refusal}. A campaign is not made, and a sequence is not registered, with more tasks than its pool has under its counting rule")
    if keeps and int(told.get("cycle_harness", 0)) != 5:
        raise SystemExit("experiment.yaml: `keep_after_verification: true` goes with `cycle_harness: 5`")
    if if_fails:
        # Framework 0.50.0 (friday_agent.repair_fallback): a term of that version and later, which goes with the term of 0.49.0.
        if "keep_if_repair_fails" not in sequence.TERMS_OF_EVERY_CYCLE:
            raise SystemExit(f"experiment.yaml: `keep_if_repair_fails: true` is a term of framework 0.50.0 and later: this framework tree does not know it ({framework()['version']})")
        if not keeps:
            raise SystemExit("experiment.yaml: `keep_if_repair_fails: true` goes with `keep_after_verification: true`")
    if carries:
        # Framework 0.51.0 (friday_agent.carried_forward): a term of that version and later, of a cycle of the fifth version of the cycle's harness.
        if "carry_forward" not in sequence.TERMS_OF_EVERY_CYCLE:
            raise SystemExit(f"experiment.yaml: `carry_forward: true` is a term of framework 0.51.0 and later: this framework tree does not know it ({framework()['version']})")
        if int(told.get("cycle_harness", 0)) != 5:
            raise SystemExit("experiment.yaml: `carry_forward: true` goes with `cycle_harness: 5`")
    task_list(told)      # framework 0.55.0: a list of tasks that does not go with the pool, the counting rule or `tasks` is refused here, before anything of a campaign is made
    return {"counting": sequence.counting(tasks, rule, int(told["tasks"])), "keep_after_verification": bool(keeps), "keep_if_repair_fails": bool(if_fails), "carry_forward": bool(carries), "known": True}


def pool_known(suite) -> bool:
    """Whether the framework tree registers the pool an experiment names: one suite, or (framework 0.55.0) several joined by '+'."""
    from friday_agent import libero_episode

    return libero_episode.is_pool(suite) if hasattr(libero_episode, "is_pool") else suite in libero_episode.POOLS


def task_list(told: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The list of tasks an experiment names (`task_list`, framework 0.55.0), as the registration holds it; None when it names none.

    `task_list` holds `first`, one task, and `others`, the tasks the sequence chooses among after it; each task is `{suite, task_id}`
    with a suite of the pool and the benchmark's number of the task in it. The registration holds the pool's numbers of them
    (`ids`, the first one first), which one is first, and each with its suite and number as the experiment names it. A list goes
    with `count_by: task_ids` and with `tasks` equal to the number of listed tasks; the first task of such a sequence is not drawn.
    """
    from friday_agent import libero_episode, sequence

    told = experiment() if told is None else told
    named = told.get("task_list")
    if named is None:
        return None
    if not hasattr(sequence, "LIST_TERM"):
        raise SystemExit(f"experiment.yaml: `task_list` is a term of framework 0.55.0 and later: this framework tree does not know it ({framework()['version']})")
    items = [named.get("first"), *(named.get("others") or [])] if isinstance(named, dict) else []
    if not items or any(not isinstance(item, dict) or set(item) != {"suite", "task_id"} or isinstance(item["task_id"], bool) or not isinstance(item["task_id"], int) for item in items):
        raise SystemExit("experiment.yaml: `task_list` holds `first`, one task, and `others`, a list of tasks; a task is `{suite, task_id}`")
    members = libero_episode.pool_members(told["suite"])
    known = {task["id"] for task in sequence.pool(told["suite"])}
    ids = []
    for item in items:
        if item["suite"] not in members:
            raise SystemExit(f"experiment.yaml: `task_list` names a task of {item['suite']}, which is no suite of the pool `{told['suite']}`")
        number = libero_episode.pool_id(told["suite"], item["suite"], item["task_id"])
        if number not in known or number in ids:
            raise SystemExit(f"experiment.yaml: `task_list` names {item['suite']} / {item['task_id']}, which is no task of that suite or is listed twice")
        ids.append(number)
    if told.get("count_by") != "task_ids" or told.get("tasks") != len(ids):
        raise SystemExit(f"experiment.yaml: `task_list` goes with `count_by: task_ids` and `tasks: {len(ids)}` (a sequence with a list of tasks has exactly the listed ones)")
    return {"ids": ids, "first": ids[0], "tasks": [{"id": number, "name": sequence.task_name(number), "suite": item["suite"], "task_id": item["task_id"]} for number, item in zip(ids, items)],
            "what": "the tasks of the sequence, named by the experiment's configuration: the first one is first and is not drawn; after each task the session that chooses the next one is given the listed tasks that are left"}


def own_ledger():
    """The ledger of this campaign, opened with the configuration it belongs to."""
    from friday_agent.campaign import load_campaign
    from friday_agent.ledger import UsageLedger

    return UsageLedger.open(LEDGER, campaign=load_campaign(campaign_file()))


def record() -> dict[str, Any]:
    if not RECORD.is_file():
        raise SystemExit(f"no campaign at {HOME}: `deploy/friday campaign init` makes one")
    return json.loads(RECORD.read_text(encoding="utf-8"))


def experiment() -> dict[str, Any]:
    import yaml

    if not EXPERIMENT.is_file():
        raise SystemExit(f"the campaign has no experiment configuration ({EXPERIMENT}): copy deploy/campaign.example.yaml there and fill it in")
    told = yaml.safe_load(EXPERIMENT.read_text(encoding="utf-8"))
    if not isinstance(told, dict):
        raise SystemExit(f"{EXPERIMENT} is not a mapping")
    return told


def host_scripts() -> list[str]:
    """The files whose digests a registration holds: the host's logic in the checkout, and the launchers of this campaign."""
    return [str(DEPLOY / name) for name in HOST_LOGIC] + [str(TOOLS / name) for name in LAUNCHERS]


def registration() -> Path:
    """The registration of the campaign's sequence."""
    return HOST / f"registration-{experiment()['tag']}.json"


def checkout() -> dict[str, Any]:
    """The commit of the checkout the tools run from, and whether a tracked file differs from it; `None` values outside a Git checkout."""
    def git(*arguments: str) -> str | None:
        done = subprocess.run(["git", "-C", str(DEPLOY.parent), *arguments], capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else None

    commit = git("rev-parse", "HEAD")
    changed = git("status", "--porcelain", "--untracked-files=no")
    return {"commit": commit, "tracked_files_changed": None if changed is None else bool(changed)}


def framework() -> dict[str, Any]:
    import friday_agent
    from friday_agent import versions

    package = Path(friday_agent.__file__).resolve().parent
    return {"version": friday_agent.FRAMEWORK_VERSION, "code_hash": versions.tree_hash(package), "tree": str(package.parents[1])}


def registered_fingerprints() -> dict[str, str]:
    """By version, the fingerprint of each frozen framework version the checkout registers (deploy/pins/pins.env)."""
    found: dict[str, str] = {}
    for line in (DEPLOY / "pins" / "pins.env").read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.startswith("PIN_FRAMEWORK_CODE_HASH_"):
            found[name[len("PIN_FRAMEWORK_CODE_HASH_"):].replace("_", ".")] = value.strip().strip('"')
    return found


def pin(name: str) -> str | None:
    for line in (DEPLOY / "pins" / "pins.env").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key == name:
            return value.strip().strip('"')
    return None
