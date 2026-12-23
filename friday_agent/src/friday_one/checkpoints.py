"""The checkpoints of a campaign: after every so many recorded tasks, whatever their outcome, one folder that holds the system as
it stood then, written once (``infra.checkpoints``; none by default, as in 1.0).

A checkpoint is the export of :mod:`friday_one.curation.checkpoint` (programs, packages, release, store as of that task, the
SHA-256 of every file) with what a third party needs beside it to run that state again and to read it:

* ``versions.json``: track T's manifest (:func:`friday_one.transfer.manifest`, ``friday.transfer.versions/1``) as of that task,
  its paths relative to the folder; the files of every version it names, intermediate ones too, and of the program kept of a task
  that stayed unresolved, are in the folder. ``final`` of a resolved task is its official version **linked with the checkpoint's own
  release** (:func:`_link`: what the campaign's last step does with the last release, by the same rule (``library.handed``), done
  here on the CPU, without a run and apart from the campaign's folder), which is what an evaluation of transfer runs. A program
  that cannot be linked has no ``final`` and ``final_why`` says so; nothing stands in its place;
* ``record/campaign.json`` and ``record/conditions.json``: the registration and the conditions read from it; ``record/motion_reference.json``:
  the evaluator's reference of motion the campaign was initialized with, without which the framework refuses every episode;
* in ``manifest.json``: the outcomes and the order the tasks were taken in, the options away from 1.0, the evaluation version, the
  digests of what the campaign ran on (:mod:`friday_one.identity`), the environment one of its last runs recorded (packages, Python,
  simulator, card), the framework's sources (``../_frameworks/<name>.tar.gz``, one archive for all checkpoints with the same
  sources, by SHA-256), and the checkpoint before (``parent``, by the SHA-256 of its manifest). ``linked`` names each final program
  with its ``effective_sha256``, the digest of what a run of it can depend on: two checkpoints in which a task's digest is the same
  hold the same program with the same dependencies, whatever else the library gained, and one evaluation says the same of both.

**Where and when.** Beside the campaign's folder, ``<campaign>-checkpoints/N05``, ``N10``, ...: no role's sandbox is given it. The
machine writes one between two tasks (the step ``T<k>:checkpoint``): it is sequential, so no turn and no episode runs then, and none is
ever read half-way. One can as well be written later, by another process, while the campaign runs on (``make`` below), from the
records up to that task's end: the same programs, versions, packages, release and record, byte for byte (the frozen record of a
linked program names the time it was frozen at). It has to run on the campaign's own framework, or no program is linked. The store alone is the cut
of a later one (:func:`friday_one.curation.history.cut`): what a later round computed again of an entry, the words and flags of its
state, is left out, and ``store_gaps`` says what else is not known; ``written_after`` in the manifest says how many tasks were settled
when it was written. One that could not be written is on record and stops nothing; the next boundary and ``make`` write what is missing.

**Immutable.** Written to a hidden folder, renamed into place, then every file and folder is made read-only; a folder that exists
is refused, never replaced. :func:`friday_one.curation.checkpoint.verify` holds it to its manifest.

Nothing of an evaluation is read or written here. The registration in it names every start, held-out ones too: a checkpoint is for the
operator and an evaluation, and no role of a campaign is given one.

    python -m friday_one.checkpoints make CAMPAIGN_DIR (--every N | --after K)
    python -m friday_one.checkpoints list CAMPAIGN_DIR
    python -m friday_one.checkpoints versions CHECKPOINT --out FILE.json
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import time
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import friday_agent
from friday_agent import library as library_code
from friday_agent.libero_episode import MOTION_REFERENCE_FILE
from friday_agent.versions import tree_hash
from friday_one import conditions, methods, task_order, transfer, wiring
from friday_one.curation import checkpoint, ports

OPTION = "infra.checkpoints"
VERSIONS, FRAMEWORKS = "versions.json", "_frameworks"
SOURCES = ("friday_agent", "friday_one")
OF_THE_MACHINE = (OSError, EOFError, ImportError)
"""What keeps a program from being linked and lies in no program (a path, a file, a package of this process): the checkpoint is then not written
at all, and written at the next try. A folder that can never be written again must not hold a program as unlinkable for such a reason."""


def every(campaign: Any) -> int:
    return int(methods.value(campaign, OPTION))


def home(campaign_dir: Path | str) -> Path:
    folder = Path(campaign_dir).resolve()
    return folder.parent / f"{folder.name}-checkpoints"


def name(after: int) -> str:
    return f"N{after:02d}"


# ------------------------------------------------------------------------------------------------ what is put beside the export
def _sources_digest(root: Path) -> str:
    """Of friday_one's sources below ``root``, by the rule of ``machine.source_digest``, which every start records."""
    hasher = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" not in path.parts:
            hasher.update(path.relative_to(root).as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return hasher.hexdigest()


def _archive(tree: Path, target: Path) -> None:
    """The two packages of a framework tree as one archive whose bytes follow from their files alone."""
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for path in sorted(path for package in SOURCES for path in (tree / "src" / package).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                data = path.read_bytes()
                item = tarfile.TarInfo(path.relative_to(tree).as_posix())
                item.size, item.mode = len(data), 0o644
                tar.addfile(item, io.BytesIO(data))
    made = target.with_name(f".{target.name}-{os.getpid()}")
    made.write_bytes(gzip.compress(packed.getvalue(), mtime=0))
    made.chmod(0o444)
    os.replace(made, target)


def _framework(tree: Any, wanted: Mapping[str, Any], place: Path) -> dict[str, Any]:
    """The archive of the sources the campaign ran on, made once for a series; why there is none when the tree is not theirs now."""
    sources = Path(str(tree)) / "src"
    if not all((sources / package).is_dir() for package in SOURCES):
        return {"file": None, "why": f"{sources} does not hold the framework's sources"}
    found = {"code_hash": tree_hash(sources / "friday_agent"), "friday_one_sha256": _sources_digest(sources / "friday_one")}
    if any(wanted.get(key) not in (None, value) for key, value in found.items()):
        return {"file": None, "why": f"{sources} is not what the campaign ran on: {found} now"}
    target = place / f"{found['code_hash'][:12]}-{found['friday_one_sha256'][:12]}.tar.gz"
    if not target.is_file():
        place.mkdir(parents=True, exist_ok=True)
        _archive(Path(str(tree)), target)
    return {"file": f"../{FRAMEWORKS}/{target.name}", "sha256": checkpoint._sha(target), "bytes": target.stat().st_size, **found}


def _environment(campaign: Path, events: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """What the last run that recorded its environment ran with (packages, Python, simulator, card): one summary is read."""
    for event in reversed([event for event in events if event.get("kind") == "run_named" and event.get("run")]):
        told = transfer._json(campaign / "run-root" / "host_only" / str(event["run"]) / "summary.json")
        if isinstance(told, Mapping) and told.get("identity"):
            return {"run": event["run"], "identity": told["identity"], "rendering": told.get("rendering"), "services": told.get("services")}
    return {"run": None, "why": "no run before the checkpoint recorded its environment"}


def _bundles(versions: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Every frozen program the manifest names: the versions of each task, and the one kept of an unresolved task."""
    found = [version.get("bundle") for task in versions["tasks"] for version in task["versions"]]
    kept = [task["last_submission"] for task in versions["tasks"] if task.get("last_submission")]
    return [bundle for bundle in [*found, *(one.get("bundle") or one for one in kept)] if bundle and bundle.get("session_dir")]


def _effective(dev: Path, label: str, code_hash: str) -> str:
    """The digest of what a run of the program frozen as ``label`` below ``dev`` can depend on: its own files, the code and the entries it
    can reach by name in its package (``library.may_take``; an entry with the evidence the planner reads), the framework, and the search and
    planner its frozen record fixes. It is the ``effective_sha256`` of the paired evaluation (``deploy/operator/paired-eval/pe_identity.py``)
    to the byte, so that an operator can tell from two checkpoints alone what an evaluation would run again. Static."""
    record = json.loads((dev / f"frozen-{label}.json").read_text(encoding="utf-8"))
    out = dev / label / "actor_out"
    files = {file: checkpoint._sha(out / file) if (out / file).is_file() else None for file in transfer.PROGRAM_FILES}
    package = (record.get("package") or {}).get("label")
    declaration = json.loads((out / "skill_model.json").read_text(encoding="utf-8")) if files["skill_model.json"] else None
    takes = dict(library_code.may_take(dev / "packages" / package, (out / "program.py").read_text(encoding="utf-8"), declaration)) if package else {}
    told = {"files": files, "takes": takes, "framework": code_hash, **{key: record.get(key) for key in ("motion_backend", "motion_execution", "search_policy", "search_bounds")},
            **({"motion_checks": record["motion_checks"]} if record.get("motion_checks") else {})}
    return hashlib.sha256(json.dumps(told, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _link(made: Path, facts: Mapping[str, Any], told: dict[str, Any], ran_on: Mapping[str, Any], freeze: Any) -> dict[str, Any]:
    """Link the official version of every resolved task with the release of the checkpoint being written in ``made``, as the campaign's
    last step links it with the last release (:meth:`friday_one.curation.ports.Bundles.relink`), and make it ``final`` in ``told``, the
    versions manifest. The linked programs are written to ``made`` alone: the folder it works in has the layout of a run root and is made
    of links to the checkpoint's own programs and packages. What keeps one program from being linked is that program's row, unless it lies
    in the machine (:data:`OF_THE_MACHINE`, raised)."""
    raw, after = facts["raw"], facts["after"]
    library = str(next(event["outputs"]["library"] for event in reversed(facts["events"]) if event.get("kind") == "step_done" and event.get("step") == f"T{after}:settled"))
    rows = [row for row in told["tasks"] if transfer.official(row["versions"]) is not None]
    now = {"code_hash": tree_hash(Path(friday_agent.__file__).parent), "friday_one_sha256": _sources_digest(Path(__file__).parent)}
    root = made / "_linking"
    given = freeze if freeze is not None else ports.default_freezer(SimpleNamespace(dir=facts["campaign"], run_root=root, raw=raw))
    why = None
    if any(ran_on.get(key) not in (None, value) for key, value in now.items()):
        why = "the framework that writes this checkpoint is not the campaign's: a program is linked and frozen under the framework it was made with"
    elif not isinstance(given, ports.TaskFreezer):
        why = "the campaign has nothing that freezes a program (no runner's campaign file)"
    if why is not None:
        for row in rows:
            row.update(final=None, final_link=None, identical_task_end_final=None, final_why=f"not linked with {library}: {why}")
        return {"library": library, "why": why, "programs": {}}
    dev = root / "host_only" / "dev"
    dev.mkdir(parents=True)
    for path in (made / "programs").iterdir():
        (dev / path.name).symlink_to(path)
    (dev / "packages").symlink_to(made / "packages")
    freezer = ports.TaskFreezer(root, given.runner_campaign, plan_of_task=given.plan_of_task, hasher=given.hasher, note="an official program linked with a checkpoint's release (friday_one.checkpoints)",
                                motion_checks=given.motion_checks)
    programs: dict[str, Any] = {}
    for row in rows:
        version = transfer.official(row["versions"]) or {}
        label = str(version["bundle"]["label"])
        bundle = {"session_dir": str(dev / label), "label": label, "bundle_hash": version["bundle"]["bundle_hash"]}
        bundles = ports.Bundles(SimpleNamespace(tag=raw["tag"], run_root=root, dir=facts["campaign"], store_dir=made / "store", raw=raw),
                                freeze=lambda session, name_, task=row["task"]: freezer(session, name_, task=task))
        try:
            linked = bundles.relink(bundle, library)
            digest = _effective(dev, str(linked["label"]), now["code_hash"])
            fit = bundles.fit(bundle, linked, library)
        except OF_THE_MACHINE:
            raise
        except Exception as error:  # noqa: BLE001 - whatever else keeps one program from being linked is that program's row, as in the final verification
            row.update(final=None, final_link=None, identical_task_end_final=None, final_why=f"not linked with {library}: {type(error).__name__}: {str(error)[:500]}")
            programs[row["task"]] = {"official": version["id"], "final": None, "why": row["final_why"]}
            continue
        final = version
        if linked["label"] != label:
            final = transfer._public({"id": f"{version['id']}+{library}", "T": row["index"], "task": row["task"], "kind": "relinked", "parent": version["id"], "round": name(after), "bundle": linked}) or {}
            final["bundle"] = _within(final["bundle"], [(f"{dev}/packages/", "packages/"), (f"{dev}/", "programs/")])
            row["versions"].append(final)
            row["official"].append({"after": name(after), "version": final["id"], "why": "relinked"})
            for path in (dev / str(linked["label"]), dev / f"frozen-{linked['label']}.json"):
                os.rename(path, made / "programs" / path.name)
                path.symlink_to(made / "programs" / path.name)
        by_id = {one["id"]: one for one in row["versions"]}
        row.update(final=final["id"], final_link="as_frozen" if final is version else "relinked", identical_task_end_final=transfer.same(by_id.get(row["task_end"]), final))
        row.pop("final_why", None)
        programs[row["task"]] = {"official": version["id"], "final": final["id"], "bundle_hash": linked["bundle_hash"], "effective_sha256": digest, "compatibility": fit.get("verdict"),
                                 **({"handed": fit["handed"]} if "handed" in fit else {})}
    shutil.rmtree(root)
    return {"library": library, "programs": programs}


def _within(value: Any, places: Sequence[tuple[str, str]]) -> Any:
    """``value`` with every path below one of ``places`` led to its new place."""
    if isinstance(value, Mapping):
        return {key: _within(item, places) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_within(item, places) for item in value]
    if isinstance(value, str):
        return next((new + value[len(old):] for old, new in places if value.startswith(old)), value)
    return value


def _envelope(made: Path, facts: Mapping[str, Any], place: Path, every_: int | None, freeze: Any) -> dict[str, Any]:
    campaign, raw, after, tasks = facts["campaign"], facts["raw"], facts["after"], facts["tasks"]
    end = next(number for number, event in enumerate(facts["events"]) if event.get("kind") == "step_done" and event.get("step") == f"T{after}:settled")
    events = facts["events"][:end + 1]  # what came later is not the checkpoint's, whenever it is written
    dev = campaign / "run-root" / "host_only" / "dev"
    # The digest of the checkpoint's own manifest cannot stand in a file that manifest lists: `versions` writes the block when it reads the folder.
    versions = {key: value for key, value in transfer.manifest(campaign, checkpoint={"tasks_recorded": after, "sha256": "not yet"}).items() if key != "checkpoint"}
    lacking = []
    for bundle in _bundles(versions):
        session = Path(str(bundle["session_dir"]))
        if session.parent != dev or not session.is_dir():
            lacking.append(str(bundle.get("label")))
            continue
        if not (made / "programs" / session.name).exists():
            shutil.copytree(session, made / "programs" / session.name)
        frozen = dev / f"frozen-{bundle['label']}.json"
        if frozen.is_file():
            shutil.copy2(frozen, made / "programs" / frozen.name)
        package = ((transfer._json(session / "handover.json", {}) or {}).get("package") or {}).get("label")
        if package and not (made / "packages" / str(package)).exists():
            shutil.copytree(dev / "packages" / str(package), made / "packages" / str(package))
    if lacking:
        raise ValueError(f"programs the versions manifest names are not whole on disk: {sorted(set(lacking))}")
    record = made / "record"
    record.mkdir()
    shutil.copyfile(campaign / "campaign.json", record / "campaign.json")
    if (reference := dev.parent / MOTION_REFERENCE_FILE).is_file():  # without it the framework refuses every episode of an evaluation
        shutil.copyfile(reference, record / MOTION_REFERENCE_FILE)
    as_met = {**raw, "tasks": tasks}

    def write(path: Path, told: Any) -> None:
        path.write_text(json.dumps(told, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")

    write(record / "conditions.json", conditions.of_campaign(as_met).conditions)
    begun: Mapping[str, Any] = next((event for event in events if event.get("kind") == "campaign_initialized"), {})
    start: Mapping[str, Any] = next((event for event in reversed(events) if event.get("kind") == "orchestrator_started"), {})
    settled = {event["step"]: event["outputs"] for event in events if event.get("kind") == "step_done" and str(event.get("step")).endswith(":settled")}
    ran_on = {"code_hash": (begun.get("tree") or {}).get("code_hash"), "friday_one_sha256": start.get("friday_one_sha256") or begun.get("friday_one_sha256")}
    versions = _within(versions, [(f"{dev}/packages/", "packages/"), (f"{dev}/", "programs/")])
    linked = _link(made, facts, versions, ran_on, freeze)
    write(made / VERSIONS, versions)
    rows = versions["tasks"]
    before = max((number for number in _there(place, campaign) if number < after), default=None)
    options = methods.departures(raw)
    return {
        "envelope": 1, "tasks_recorded": after, "written_after": sum(1 for event in facts["events"] if event.get("kind") == "step_done" and str(event.get("step")).endswith(":settled")), "every": every_, "order": {"chosen_by": raw.get("chosen_by", task_order.LISTED), "taken": tasks[:after], "left": tasks[after:]},
        "outcomes": {row["task"]: {"outcome": row["outcome"], "judgement": settled[f"{row['T']}:settled"].get("judgement"), "official": (transfer.official([one for one in row["versions"] if one["kind"] != "relinked"]) or {}).get("id"),
                                   "kept_program": bool(row.get("last_submission"))} for row in rows},
        "linked": linked,
        "evaluation_version": raw.get("evaluation_version"), "methods": options, "identity": start.get("identity"), "environment": _environment(campaign, events),
        "framework_archive": _framework(raw.get("tree"), ran_on, place / FRAMEWORKS),
        "parent": None if before is None else {"folder": name(before), "manifest_sha256": checkpoint._sha(place / name(before) / checkpoint.MANIFEST)},
    }


# ------------------------------------------------------------------------------------------------ the series
def _there(place: Path, campaign: Path) -> dict[int, dict[str, Any]]:
    """The checkpoints of the campaign that lie in ``place``: ``{tasks recorded: {folder, manifest_sha256}}``."""
    found = {}
    for folder in sorted(place.glob("N[0-9]*")) if place.is_dir() else ():
        told = transfer._json(folder / checkpoint.MANIFEST)
        if isinstance(told, Mapping) and (told.get("campaign") or {}).get("sha256") == checkpoint._sha(campaign / "campaign.json"):
            found[int(told["after"])] = {"folder": str(folder), "manifest_sha256": checkpoint._sha(folder / checkpoint.MANIFEST)}
    return found


def seal(folder: Path) -> None:
    """Every file and folder of a checkpoint read-only (again, when a kill came between its place and this)."""
    for path in [*folder.rglob("*"), folder]:
        if not path.is_symlink():
            path.chmod(0o555 if path.is_dir() else 0o444)


def make(campaign_dir: Path | str, after: int, *, every: int | None = None, freeze: Any = None) -> dict[str, Any]:
    """Write the checkpoint after task number ``after``; ``{after, folder, manifest_sha256, bytes, files, seconds}``. ``ValueError`` when that
    task is not settled or the folder exists: a checkpoint is written once. ``freeze``: the running campaign's freezer (its own, from the
    runner's campaign file, without one)."""
    campaign = Path(campaign_dir).resolve()
    place, began = home(campaign), time.monotonic()
    folder = place / name(after)
    checkpoint.export(campaign, folder, after=after, more=lambda made, facts: _envelope(made, facts, place, every, freeze))
    seal(folder)
    files = [path for path in folder.rglob("*") if path.is_file()]
    return {"after": after, "folder": str(folder), "manifest_sha256": checkpoint._sha(folder / checkpoint.MANIFEST), "files": len(files), "bytes": sum(path.stat().st_size for path in files),
            "seconds": round(time.monotonic() - began, 3)}


def make_due(campaign_dir: Path | str, recorded: int, every: int, *, freeze: Any = None) -> dict[str, Any]:
    """The checkpoints due once ``recorded`` tasks are settled that are not there yet: ``{made, there, failed}``. A failure is told and
    raises nothing: training does not wait for a checkpoint, and it can be written later."""
    campaign = Path(campaign_dir).resolve()
    told: dict[str, Any] = {"made": [], "there": [], "failed": []}
    for after in range(every, recorded + 1, every):
        try:
            if (here := _there(home(campaign), campaign).get(after)) is not None:
                seal(Path(here["folder"]))
                told["there"].append({"after": after, **here})
            else:
                told["made"].append(make(campaign, after, every=every, freeze=freeze))
        except Exception as error:  # noqa: BLE001 - whatever it is, the campaign's records are untouched and the next boundary tries again
            told["failed"].append({"after": after, "why": f"{type(error).__name__}: {str(error)[:500]}"})
    return told


def take(machine: Any, k: int) -> None:
    """The machine's part, after task ``k`` is settled: under the option, every so many tasks, the step ``T<k>:checkpoint``."""
    each = every(machine.campaign)
    if each and k % each == 0:
        machine._once(machine.log, f"T{k}:checkpoint", lambda: make_due(machine.campaign.dir, k, each, freeze=getattr(machine.ports.bundles, "freeze", None)))


# ------------------------------------------------------------------------------------------------ for an evaluation
def versions(folder: Path | str) -> dict[str, Any]:
    """Track T's versions manifest of a checkpoint with its paths leading into the folder, for an evaluation of it. ``checkpoint`` says
    which one it is. ``final`` of a resolved task is its official version there, linked with the checkpoint's release."""
    folder = Path(folder).resolve()
    manifest = json.loads((folder / checkpoint.MANIFEST).read_text(encoding="utf-8"))
    if "envelope" not in manifest:
        raise ValueError(f"{folder} is an export without a versions manifest, not a checkpoint of a series")
    told = _within(json.loads((folder / VERSIONS).read_text(encoding="utf-8")), [("packages/", f"{folder}/packages/"), ("programs/", f"{folder}/programs/")])
    for row in told["tasks"]:
        for version in [*row["versions"], *([row["last_submission"]] if row.get("last_submission") else [])]:
            version["bundle"]["frozen_record"] = str(folder / "programs" / f"frozen-{version['bundle']['label']}.json")
    reference = folder / "record" / MOTION_REFERENCE_FILE
    campaign = {**told["campaign"], **({"motion_reference": str(reference)} if reference.is_file() else {}), "framework": {**(told["campaign"].get("framework") or {}), **manifest["framework"]}}  # the framework its log says it began with
    return {**told, "campaign": campaign, "checkpoint": {"folder": str(folder), "sha256": checkpoint._sha(folder / checkpoint.MANIFEST), "tasks_recorded": manifest["tasks_recorded"],
                                                           "library": manifest["library"], "final_is": "official_linked_with_the_release_of_the_checkpoint"}}


def changes(series: Mapping[int, Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """For each checkpoint of a series, by the digests alone: whose final program is ``new`` (another program, or other dependencies, than
    in every earlier one), whose is held in an earlier one (``as_in``), and whose is not there (``none``)."""
    seen: dict[tuple[str, str], str] = {}
    told = {}
    for after, here in sorted(series.items()):
        manifest = json.loads((Path(here["folder"]) / checkpoint.MANIFEST).read_text(encoding="utf-8"))
        programs = (manifest.get("linked") or {}).get("programs") or {}
        row: dict[str, Any] = {"new": [], "as_in": {}, "none": [task for task, one in manifest["outcomes"].items() if not (programs.get(task) or {}).get("final")]}
        for task, one in programs.items():
            if one["final"] is None:
                continue
            if (key := (task, one["effective_sha256"])) in seen:
                row["as_in"][task] = seen[key]
            else:
                seen[key] = name(after)
                row["new"].append(task)
        told[after] = row
    return told


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.checkpoints", description="The checkpoints of a campaign, written beside its folder; the campaign is only read.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("make", help="write the checkpoints that are due and missing, or one")
    one.add_argument("campaign", type=Path)
    which = one.add_mutually_exclusive_group(required=True)
    which.add_argument("--every", type=int, help="one after every so many recorded tasks")
    which.add_argument("--after", type=int, help="the one after this task")
    commands.add_parser("list").add_argument("campaign", type=Path)
    two = commands.add_parser("versions", help="the versions manifest of a checkpoint, for an evaluation")
    two.add_argument("checkpoint", type=Path)
    two.add_argument("--out", type=Path, required=True)
    asked = parser.parse_args(argv)
    os.environ.setdefault("LIBERO_CONFIG_PATH", str(wiring.Machine().libero_config))  # a program is frozen by a task's plan, as in friday_one.__main__
    if asked.command == "versions":
        asked.out.write_text(json.dumps(versions(asked.checkpoint), indent=1, sort_keys=True) + "\n", encoding="utf-8")
        return 0
    campaign = asked.campaign.resolve()
    if asked.command == "list":
        series = _there(home(campaign), campaign)
        told: dict[str, Any] = {"checkpoints": [{"after": after, **series[after], **checkpoint.verify(series[after]["folder"]), "programs": row} for after, row in changes(series).items()]}
    elif asked.after is not None:
        told = make(campaign, asked.after)
    elif asked.every < 1:
        parser.error("--every is a whole number above zero")
    else:
        recorded = sum(1 for event in checkpoint._events(campaign) if event.get("kind") == "step_done" and str(event.get("step")).endswith(":settled"))
        told = make_due(campaign, recorded, asked.every)
    print(json.dumps(told, indent=1))
    return 1 if told.get("failed") or any(not one["intact"] for one in told.get("checkpoints") or ()) else 0


if __name__ == "__main__":
    sys.exit(main())
