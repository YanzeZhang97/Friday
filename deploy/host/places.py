"""Where one campaign keeps its things on the host. Host side only.

Every tool of this folder is started by `deploy/friday campaign ...`, which gives it the places in the
environment. Nothing here names a machine, a user or an earlier run root: a campaign lives in one directory
the operator chose (FRIDAY_CAMPAIGN_DIR), outside the repository.

    <campaign>/campaign.json        what `campaign init` did, and with which checkout and framework
    <campaign>/experiment.yaml      the operator's configuration of the experiment (from deploy/campaign.example.yaml)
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
    """The campaign configuration the framework itself loads: the one file its rule accepts (friday_agent.campaign.validate_campaign)."""
    import friday_agent

    return Path(friday_agent.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml"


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
