"""A campaign as it stood after any of its tasks, as one folder that can be installed in another campaign and run there.

What a zero-shot evaluation of a release needs, and all it needs:

- ``programs/``: for each task settled by then its adopted program as it was frozen: the session (``actor_out``,
  ``assembled``, ``handover.json``, ``forms.json``) and its frozen record, which holds the bundle's identity;
- ``packages/``: the library package each program was authored with, and the package of the release itself;
- ``library/L<n>/``: the release (its record and its package), from which a program is linked with it;
- ``store/``: the knowledge base as it stood then (:mod:`.history`), for the cards and the provenance;
- ``manifest.json``: the campaign, the framework's version and code hash, the release, each program's bundle hash, its digest
  as frozen (``program_sha256``, of the assembled program, as the frozen record has it) and as handed over, the library it
  was authored with, and the SHA-256 of every file.

:func:`export` only reads the campaign. :func:`install` copies the folder below another campaign's run root: every file is held to
the manifest, one that is there already must be the same, and a campaign on another framework is refused (a bundle's identity
counts the framework's code). A program is then run *as frozen* (the bundles :func:`install` returns, with the library
each was authored with) or *linked with the release* (:meth:`friday_one.curation.ports.Bundles.relink` in the new campaign, which freezes a new
bundle and names the old one). The two are different programs: an evaluation says which one it ran. Nothing here runs an episode.

    python -m friday_one.curation.checkpoint export CAMPAIGN_DIR INTO [--after K]
    python -m friday_one.curation.checkpoint verify FOLDER
    python -m friday_one.curation.checkpoint install FOLDER CAMPAIGN_DIR [--store]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.versions import tree_hash
from friday_one import task_order, transfer
from friday_one.curation import history

MANIFEST = "manifest.json"
SCHEMA = 1


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _files(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): _sha(path) for path in sorted(root.rglob("*")) if path.is_file()}


def _events(campaign: Path) -> list[dict[str, Any]]:
    """The campaign's log as far as it is written (the last line of a running campaign may be half a line)."""
    told = []
    for line in (campaign / "events.jsonl").read_text(encoding="utf-8").split("\n"):  # a line ends at a newline alone
        try:
            told.append(json.loads(line))
        except ValueError:
            break
    return told


def export(campaign_dir: Path | str, into: Path | str, *, after: int | None = None, more: Callable[[Path, dict[str, Any]], Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Write the campaign as it stood after its task number ``after`` (the last settled one when None) to the new folder ``into``.
    A task's program is its official version then (:mod:`friday_one.transfer`): the one it settled with unless a later one was adopted.
    ``more``: puts further files into the folder before they are listed, and answers further keys of the manifest (:mod:`friday_one.checkpoints`).

    ``ValueError`` when that task is not settled, or a file a program needs is missing: no folder is left then."""
    campaign, into = Path(campaign_dir).resolve(), Path(into).absolute()
    if into.exists():
        raise ValueError(f"{into} exists: a checkpoint is written to a new folder")
    if campaign == into or campaign in into.parents:
        raise ValueError("a checkpoint is not written into the campaign it is made from")
    raw = json.loads((campaign / "campaign.json").read_text(encoding="utf-8"))
    events = _events(campaign)
    settled = {event["step"]: event["outputs"] for event in events if event.get("kind") == "step_done" and str(event.get("step")).endswith(":settled")}
    tasks = task_order.met(raw, events)
    if after is None:
        after = max((number for number in range(1, len(tasks) + 1) if f"T{number}:settled" in settled), default=0)
    if any(f"T{number}:settled" not in settled for number in range(1, after + 1)) or not 1 <= after <= len(tasks):
        raise ValueError(f"task number {after} of {len(tasks)} is not settled")
    begun: Mapping[str, Any] = next((event for event in events if event.get("kind") == "campaign_initialized"), {})
    host = campaign / "run-root" / "host_only"
    library = str(settled[f"T{after}:settled"]["library"])
    versions = transfer.history(transfer.View.of_dir(campaign), before=after + 1)
    into.parent.mkdir(parents=True, exist_ok=True)
    made = Path(tempfile.mkdtemp(prefix=f".{into.name}-", dir=into.parent))
    try:
        packages = {f"{raw['tag']}-l{library[1:]}"}
        programs = []
        for number in range(1, after + 1):
            told = settled[f"T{number}:settled"]
            row = {"T": f"T{number}", "task": tasks[number - 1], "resolved": told.get("resolved"), "library_after": told.get("library"), "bundle": None}
            official = transfer.official(versions.get(tasks[number - 1]) or [])
            accepted = None if official is None else official["bundle"]
            if accepted:
                row["version"] = {"id": official["id"], "kind": official["kind"], "official_after": official["round"]}
            # Track U: the program kept of an unresolved task (``T<k>:settled.kept_program``) is carried under ``kept``,
            # never under ``bundle``: a campaign that installs the checkpoint runs it only when it says so.
            for key, final in (("bundle", accepted), ("kept", None if accepted else told.get("kept_program"))):
                if not final:
                    continue
                label = str(final["label"])
                session, frozen = host / "dev" / label, host / "dev" / f"frozen-{label}.json"
                if not session.is_dir() or not frozen.is_file():
                    raise ValueError(f"the final program of {tasks[number - 1]} is not whole on disk: {session.name}")
                shutil.copytree(session, made / "programs" / label)
                shutil.copy2(frozen, made / "programs" / frozen.name)
                record = json.loads(frozen.read_text(encoding="utf-8"))
                if record.get("bundle_hash") != final.get("bundle_hash"):
                    raise ValueError(f"the frozen record of {label} names another bundle than the campaign's log")
                package = (json.loads((session / "handover.json").read_text(encoding="utf-8")).get("package") or {}).get("label")
                if package:
                    packages.add(str(package))
                row[key] = {"label": label, "bundle_hash": final["bundle_hash"], "program_sha256": record.get("program_sha256"),
                            "handed_over_sha256": _sha(session / "actor_out" / "program.py"),
                            "authored_with": package, "framework_version": record.get("framework_version"),
                            **({"rule": told.get("kept_rule"), "repaired": bool(told.get("kept_repaired"))} if key == "kept" else {})}
            programs.append(row)
        for label in sorted(packages):
            if not (host / "dev" / "packages" / label).is_dir():
                raise ValueError(f"the library package {label} is not on disk")
            shutil.copytree(host / "dev" / "packages" / label, made / "packages" / label)
        shutil.copytree(host / "library" / library, made / "library" / library)
        # The store as the last curated task left it: a task that settled without a round is not in it, and a campaign that
        # curated nothing yet has no store (said in the manifest).
        meta = campaign / "store" / "meta.json"
        known = json.loads(meta.read_text(encoding="utf-8"))["tasks"] if meta.is_file() else []
        curated = next((task for task in reversed(tasks[:after]) if task in known), None)
        gaps = history.cut(campaign / "store", made / "store", task=curated)["gaps"] if curated else []
        tree = begun.get("tree") or {}
        further = dict(more(made, {"campaign": campaign, "raw": raw, "events": events, "after": after, "tasks": tasks})) if more is not None else {}
        manifest = {**further, "schema": SCHEMA, "after": after, "task": tasks[after - 1], "library": library,
                    "campaign": {"name": raw.get("name"), "tag": raw["tag"], "sha256": _sha(campaign / "campaign.json")},
                    "framework": {"version": tree.get("version"), "code_hash": tree.get("code_hash"), "friday_one_sha256": begun.get("friday_one_sha256")},
                    "release_sha256": _sha(made / "library" / library / "release.json"), "store_after": curated, "store_gaps": gaps, "programs": programs, "files": _files(made),
                    "seeds": raw.get("seeds"), "library_tasks_before": _tasks_before(events)}
        (made / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.rename(made, into)
    except BaseException:
        shutil.rmtree(made, ignore_errors=True)
        raise
    return manifest


def _tasks_before(events: Sequence[Mapping[str, Any]]) -> list[str]:
    """The tasks the library a campaign began with had been learned on (:mod:`friday_one.curation.carried`): its own exports hold that code too."""
    return next((list(event["source"].get("tasks") or ()) for event in events if event.get("kind") == "library_installed"), [])


def tasks_of(manifest: Mapping[str, Any]) -> list[str]:
    """Every task the checkpoint's library was learned on: the settled ones, and those of a library its campaign had begun with."""
    return list(dict.fromkeys([*(manifest.get("library_tasks_before") or ()), *(row["task"] for row in manifest["programs"])]))


def manifest_at(path: Path, digest: str) -> dict[str, Any]:
    """The manifest at ``path``, if its SHA-256 is ``digest``, by which a campaign.json names a checkpoint."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ValueError(f"the checkpoint's manifest cannot be read ({error})") from None
    if (found := hashlib.sha256(data).hexdigest()) != digest:
        raise ValueError(f"the checkpoint {path.parent} is another than the one registered: its manifest is {found}, `manifest_sha256` says {digest}")
    return json.loads(data)


def _code_hash(raw: Mapping[str, Any]) -> str | None:
    """The framework a campaign.json registers; that of its tree as it is now when it registers none (a rehearsal)."""
    told = (raw.get("framework") or {}).get("code_hash")
    return tree_hash(Path(raw["tree"]) / "src" / "friday_agent") if told is None and raw.get("tree") else told


def verify(folder: Path | str) -> dict[str, Any]:
    """Whether the folder holds exactly the files of its manifest: ``{intact, missing, changed, unlisted}``."""
    folder = Path(folder)
    listed = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))["files"]
    found = {name: digest for name, digest in _files(folder).items() if name != MANIFEST}
    told = {"missing": sorted(set(listed) - set(found)), "changed": sorted(name for name in listed if name in found and found[name] != listed[name]), "unlisted": sorted(set(found) - set(listed))}
    return {"intact": not any(told.values()), **told}


def install_store(folder: Path | str, campaign_dir: Path | str, *, place: bool = True) -> dict[str, Any]:
    """Put a checkpoint's store beside another campaign's own, whole and read-only: ``carried/<first 12 of the manifest's
    SHA-256>/store``, which is ``{store}``. It is that campaign's evidence of what it observed; no reader of the new campaign's store
    reads it (:mod:`friday_one.curation.carried`, the starting library, takes its entries from it). Without ``place`` the same checks,
    and ``store`` is the checkpoint's own: nothing is put beside the campaign's (a library that comes as code only)."""
    folder, campaign = Path(folder), Path(campaign_dir).resolve()
    told = verify(folder)
    if not told["intact"]:
        raise ValueError(f"the checkpoint is not intact: {json.dumps(told)[:400]}")
    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    if _sha(campaign / "campaign.json") == manifest["campaign"]["sha256"]:
        raise ValueError("a checkpoint is not installed into the campaign it was made from")
    wanted = {name.split("/", 1)[1]: digest for name, digest in manifest["files"].items() if name.startswith("store/")}
    if not wanted:
        raise ValueError("the checkpoint holds no store: its campaign had curated nothing")
    if not place:
        return {"store": folder / "store"}
    target = campaign / "carried" / _sha(folder / MANIFEST)[:12] / "store"
    if not target.is_dir():
        target.parent.mkdir(parents=True, exist_ok=True)
        made = Path(tempfile.mkdtemp(prefix=".store-", dir=target.parent))
        for name in wanted:
            (made / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / "store" / name, made / name)
            (made / name).chmod(0o444)
        os.rename(made, target)
    if _files(target) != wanted:
        raise ValueError(f"{target} is not the checkpoint's store")
    return {"store": target}


def install(folder: Path | str, campaign_dir: Path | str, *, store: bool = False) -> dict[str, Any]:
    """Put a checkpoint's programs and libraries below another campaign's run root, where its runner finds a bundle.

    Returns ``{library, relinkable, placed, already, bundles: [{task, session_dir, label, bundle_hash, authored_with}]}``. All or
    nothing is decided before a byte is written: ``ValueError`` for a folder that is not intact, a campaign on another
    framework, the campaign the checkpoint was made from, or a file that is there with other content. The checkpoint's
    store is not installed unless ``store`` asks for it, and then beside the campaign's own (:func:`install_store`)."""
    folder, campaign = Path(folder), Path(campaign_dir).resolve()
    told = verify(folder)
    if not told["intact"]:
        raise ValueError(f"the checkpoint is not intact: {json.dumps(told)[:400]}")
    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    raw = json.loads((campaign / "campaign.json").read_text(encoding="utf-8"))
    if _sha(campaign / "campaign.json") == manifest["campaign"]["sha256"]:
        raise ValueError("a checkpoint is not installed into the campaign it was made from")
    here, given = _code_hash(raw), raw.get("evaluation") or {}
    if given.get("tree") is not None:  # the programs run on a tree of their own (friday_one.stage_given)
        here = tree_hash(Path(given["tree"]) / "src" / "friday_agent")
    if here != manifest["framework"]["code_hash"] and given.get("programs") != "linked":
        raise ValueError(f"the campaign runs another framework ({here}) than the programs were frozen under ({manifest['framework']['code_hash']})")
    host = campaign / "run-root" / "host_only"
    where = {"programs": host / "dev", "packages": host / "dev" / "packages", "library": host / "library"}
    wanted = {name: where[name.split("/", 1)[0]] / name.split("/", 1)[1] for name in manifest["files"] if name.split("/", 1)[0] in where}
    already = {name for name, target in wanted.items() if target.exists()}
    differ = sorted(name for name in already if _sha(wanted[name]) != manifest["files"][name])
    if differ:
        raise ValueError(f"the campaign holds other files under the same names, nothing was installed: {differ[:5]}")
    for name, target in wanted.items():
        if name not in already:
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copy2(folder / name, target)
            target.chmod(target.stat().st_mode | 0o200)  # a checkpoint of a series is read-only; a copy of it is the new campaign's
    bundles = [{"task": row["task"], "session_dir": str(host / "dev" / row["bundle"]["label"]), "label": row["bundle"]["label"], "bundle_hash": row["bundle"]["bundle_hash"],
                "authored_with": row["bundle"]["authored_with"]} for row in manifest["programs"] if row["bundle"]]
    bundles += [{"task": row["task"], "session_dir": str(host / "dev" / row["kept"]["label"]), "label": row["kept"]["label"], "bundle_hash": row["kept"]["bundle_hash"],
                 "authored_with": row["kept"]["authored_with"], "kept": True} for row in manifest["programs"] if not row["bundle"] and row.get("kept")]
    # A release's package is found by the campaign's tag (``ports.package_label``): under another tag a program runs as frozen only.
    beside = {"store": str(install_store(folder, campaign)["store"])} if store else {}
    return {**beside, "library": manifest["library"], "relinkable": raw.get("tag") == manifest["campaign"]["tag"], "placed": len(wanted) - len(already), "already": len(already), "bundles": bundles}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.curation.checkpoint", description="A campaign as it stood after a task, to install and run elsewhere.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("export", help="read a campaign and write a new folder")
    one.add_argument("campaign", type=Path)
    one.add_argument("into", type=Path)
    one.add_argument("--after", type=int, help="the number of the task (the last settled one when left out)")
    commands.add_parser("verify").add_argument("folder", type=Path)
    two = commands.add_parser("install", help="copy a folder's programs and libraries below another campaign's run root")
    two.add_argument("folder", type=Path)
    two.add_argument("campaign", type=Path)
    two.add_argument("--store", action="store_true", help="the source campaign's store as well, read-only beside the campaign's own")
    options = parser.parse_args(argv)
    if options.command == "export":
        told = {key: value for key, value in export(options.campaign, options.into, after=options.after).items() if key != "files"}
    else:
        told = verify(options.folder) if options.command == "verify" else install(options.folder, options.campaign, store=options.store)
    print(json.dumps(told, indent=1))
    return 0 if told.get("intact", True) else 1


if __name__ == "__main__":
    sys.exit(main())
