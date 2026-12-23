#!/usr/bin/env python3
"""Freeze Friday 1.0 for one campaign: the frozen copy of the framework, the registered campaign file and FREEZE.json.

    freeze.py --template deploy/one/campaign.five-task.json --login-config DIR|none --out DIR [--evaluator DIR]

What it does, in order, and nothing else:

1. Refuses unless every tracked file of this checkout is as committed (the frozen copy is HEAD, so HEAD is what was tested).
2. Writes the commit's ``friday_agent/{src,programs,configs,pyproject.toml}`` as the tree the template names
   (``<campaign dir>/trees/framework-<version>``) and its ``deploy/`` beside it (``<campaign dir>/trees/deploy``), by
   ``git archive``. No test, record or starter material of the repository is copied. Refuses to replace a tree.
3. Computes the tree's fingerprint (the rule of ``friday_agent.versions.tree_hash``), compares it with the pin of the
   version in ``deploy/pins/pins.env``, and refuses when they differ.
4. Writes ``<out>/campaign.json``: the template with ``framework.code_hash`` and ``login_config`` filled, and nothing
   else changed. ``init`` is run with this file.
5. Writes ``<out>/FREEZE.json`` and ``<out>/MANIFEST.sha256``: the commit, the fingerprints of the framework, of
   ``friday_one``, of the kit, of every role text, of the evaluator's files (those the registered evaluation version is
   frozen with among them) and of the campaign file, and the SHA-256 of every file of the frozen copy. Then takes the write permission off the frozen copy.

It starts no session, no episode and no service, reads no login directory, and writes only below the campaign's
``trees/`` and ``--out``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import runpy
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
EVALUATOR = Path.home() / "friday-deploy" / "fixtures" / "friday-loop-fixture-p40a-t33" / "evaluator"
KITS = {"as_given": ("kit",), "copies": ("kit", "kit_copies")}
"""By the campaign's option ``actor.kit_log``: the directories of ``friday_one`` its programs' kit is read from; a file of the last stands for the
one of its name in the first (``friday_one.submissions.KIT_DIRS``)."""
COPIED = ("friday_agent/src", "friday_agent/programs", "friday_agent/configs", "friday_agent/pyproject.toml", "deploy")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def sources_hash(root: Path) -> str:
    """The rule of ``friday_agent.versions.tree_hash`` and of ``friday_one.machine.source_digest``: the relative name and
    the SHA-256 of every Python source below ``root``, in order."""
    files = sorted((path.relative_to(root).as_posix(), path) for path in root.rglob("*.py") if path.is_file() and "__pycache__" not in path.relative_to(root).parts)
    if not files:
        raise SystemExit(f"no Python source below {root}")
    digest = hashlib.sha256()
    for name, path in files:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def git(*arguments: str) -> str:
    return subprocess.run(["git", "-C", str(REPOSITORY), *arguments], check=True, capture_output=True, text=True).stdout


def pin_of(version: str) -> str | None:
    name = "PIN_FRAMEWORK_CODE_HASH_" + version.replace(".", "_")
    for line in (REPOSITORY / "deploy" / "pins" / "pins.env").read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return None


def kit_of(one: Path, directories: tuple[str, ...]) -> dict[str, object]:
    """The kit of a campaign's programs in the record: the digest of its list, and of each file as the programs get it."""
    files = {path.name: path for directory in directories for path in (one / directory).iterdir() if path.is_file()}
    return {"digests_file_sha256": sha256(one / directories[-1] / "DIGESTS.json"), "files": {name: sha256(files[name]) for name in sorted(files)}}


def evaluator_files(sources: Path, version: object) -> tuple[str, ...]:
    """The evaluator's files ``init`` copies for a campaign: the two of every version, and those the registered one is frozen with, as the
    table of the frozen copy names them (``friday_agent.evaluation_versions``; a framework without the table has none)."""
    table = sources / "evaluation_versions.py"
    judged = runpy.run_path(str(table))["TABLE"].get(version) if table.is_file() else None  # run as it stands: nothing is written beside it
    return ("handling_reference.v4.json", "motion_reference.json", *(judged.frozen_references if judged is not None else ()))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--template", type=Path, required=True, help="the campaign file to register (deploy/one/campaign.*.json)")
    parser.add_argument("--login-config", required=True, help="the login directory the roles use, as the user named it, or 'none' (no session can then run)")
    parser.add_argument("--out", type=Path, required=True, help="where campaign.json, FREEZE.json and MANIFEST.sha256 are written (must not hold them yet)")
    parser.add_argument("--evaluator", type=Path, default=EVALUATOR, help="directory of the evaluator's files, fingerprinted here and copied by init")
    arguments = parser.parse_args(argv)

    dirty = [line for line in git("status", "--porcelain", "--untracked-files=no").splitlines() if line.strip()]
    if dirty:
        print("refused: tracked files differ from the commit:\n" + "\n".join(dirty), file=sys.stderr)
        return 2
    head = git("rev-parse", "HEAD").strip()

    raw = json.loads(arguments.template.read_text(encoding="utf-8"))
    version = str(raw["framework"]["version"])
    kit_log = (raw.get("methods") or {}).get("actor.kit_log", "as_given")
    if kit_log not in KITS:
        print(f"refused: actor.kit_log {kit_log!r} is none of {sorted(KITS)}", file=sys.stderr)
        return 2
    tree = Path(raw["tree"])
    trees = tree.parent
    if tree.name != f"framework-{version}" or trees.name != "trees":
        print(f"refused: the template's tree is <campaign dir>/trees/framework-{version}, not {tree}", file=sys.stderr)
        return 2
    out = arguments.out.resolve()
    for name in ("campaign.json", "FREEZE.json", "MANIFEST.sha256"):
        if (out / name).exists():
            print(f"refused: {out / name} exists (a freeze is never replaced)", file=sys.stderr)
            return 2
    if tree.exists() or (trees / "deploy").exists():
        print(f"refused: {trees} already holds a frozen copy (a freeze is never replaced)", file=sys.stderr)
        return 2
    login = None if arguments.login_config == "none" else str(Path(arguments.login_config).resolve())
    if login is not None and not Path(login).is_dir():
        print(f"refused: {login} is not a directory", file=sys.stderr)
        return 2

    trees.mkdir(parents=True, exist_ok=True, mode=0o700)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=trees) as scratch:
        archive = Path(scratch) / "head.tar"
        subprocess.run(["git", "-C", str(REPOSITORY), "archive", "--format=tar", "-o", str(archive), head, *COPIED], check=True)
        with tarfile.open(archive) as tar:
            tar.extractall(Path(scratch) / "x", filter="data")
        os.rename(Path(scratch) / "x" / "friday_agent", tree)
        os.rename(Path(scratch) / "x" / "deploy", trees / "deploy")

    found = sources_hash(tree / "src" / "friday_agent")
    pinned = pin_of(version)
    if pinned != found:
        print(f"refused: the tree's fingerprint {found} is not the pin of {version} ({pinned}); the copy is left at {tree} for reading", file=sys.stderr)
        return 2

    frozen = json.loads(json.dumps(raw))
    frozen["framework"]["code_hash"] = found
    frozen["login_config"] = login
    campaign_file = out / "campaign.json"
    campaign_file.write_text(json.dumps(frozen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    one = tree / "src" / "friday_one"
    evaluator = evaluator_files(tree / "src" / "friday_agent", raw.get("evaluation_version"))
    absent = [name for name in evaluator if not (arguments.evaluator / name).is_file()]
    manifest = []
    for root in (tree, trees / "deploy"):
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                manifest.append(f"{sha256(path)}  {path.relative_to(trees).as_posix()}")
    (out / "MANIFEST.sha256").write_text("\n".join(manifest) + "\n", encoding="utf-8")

    changed = [key for key in sorted(set(raw) | set(frozen)) if raw.get(key) != frozen.get(key)]
    record = {
        "frozen_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repository": str(REPOSITORY),
        "commit": head,
        "branch": git("rev-parse", "--abbrev-ref", "HEAD").strip(),
        "campaign": {"name": raw.get("name"), "tag": raw.get("tag"), "tasks": raw.get("tasks"), "model": raw.get("model"), "effort": raw.get("effort"),
                     "evaluation_version": raw.get("evaluation_version"), "file": str(campaign_file), "sha256": sha256(campaign_file),
                     "template": str(arguments.template.resolve()), "template_sha256": sha256(arguments.template), "keys_filled_by_the_freeze": changed},
        "framework": {"version": version, "tree": str(tree), "code_hash": found, "pin": pinned, "deploy": str(trees / "deploy")},
        "friday_one": {"sources_sha256": sources_hash(one), "files": len(list(one.rglob("*.py")))},
        "kit": kit_of(one, KITS[kit_log]),
        "role_texts": {path.name: sha256(path) for path in sorted((one / "docs").iterdir()) if path.is_file()},
        "evaluator": {"directory": str(arguments.evaluator),
                      "files": {name: sha256(arguments.evaluator / name) for name in evaluator if name not in absent}, **({"not_there": absent} if absent else {})},
        "manifest": {"file": str(out / "MANIFEST.sha256"), "files": len(manifest), "sha256": sha256(out / "MANIFEST.sha256")},
    }
    (out / "FREEZE.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    for root in (tree, trees / "deploy"):
        for path in sorted(root.rglob("*"), reverse=True):
            if not path.is_symlink():
                os.chmod(path, path.stat().st_mode & ~0o222)
        os.chmod(root, root.stat().st_mode & ~0o222)

    print(json.dumps(record, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
