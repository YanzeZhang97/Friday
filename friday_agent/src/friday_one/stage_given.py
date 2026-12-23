"""An evaluation of given programs: the final programs of another campaign's checkpoint, run from the starts a campaign.json
registers, and nothing else: no role, no session, no curation, no token.

``evaluation`` of a campaign.json (:func:`friday_one.config.evaluation_problems`) names a checkpoint
(:mod:`friday_one.curation.checkpoint`) by the SHA-256 of its manifest, which programs run and from which starts:

- ``as_frozen`` (the default): each bundle as it was frozen, under the hashed tree it was frozen with. That is this campaign's
  own tree when its code hash is the checkpoint's. When it is not, ``evaluation.tree`` names a directory whose code hash, read
  here, is the checkpoint's; the processes that run a program import the framework from there (:func:`friday_one.wiring.programs_path`),
  and everything of the Host stays on this campaign's tree. The runner itself refuses a bundle on a tree of another hash, so a
  program is never run on the wrong one unnoticed. ``evaluation.tree`` is what the identity check is widened for, and nothing else.
- ``linked``: each program is linked with the checkpoint's release and frozen again under this campaign's tree, as a new bundle
  that names the old one by its hash. It is another program than the frozen one: every record says which was run, and
  :func:`pooled` refuses to count the two together.

One valid run is made of each program from each start (``valid_runs`` of them when more are registered), and one more after an
invalid one, by the rule of the final verification (:mod:`friday_one.stage_final`). A task the source campaign left unresolved
has no program: it is told as ``unresolved`` and runs nothing, and a reader counts it as it counts a task without a program.

Every fact is in the logs (``C:checkpoint``, ``E:T<k>:program``, the run steps with ``given``, ``E:done``); ``evaluation.json`` is
the last of them, written as a file.
"""

from __future__ import annotations

import dataclasses
import json
import os
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from friday_one import outcome
from friday_one.methods import motion as motion_options

SCHEMA = 1
STAGE = "given"
COPY = "checkpoint.json"  # the manifest installed, kept in the campaign: a start needs the checkpoint's folder no more
RESULT = "evaluation.json"
EVALUATED, UNRESOLVED, NOT_LINKED = "evaluated", "unresolved", "not_linked"


def asked(campaign: Any) -> bool:
    """Whether ``campaign`` is an evaluation of given programs: a campaign with no role."""
    return bool(getattr(campaign, "evaluation", None))


def manifest_of(campaign: Any) -> dict[str, Any]:
    """The manifest of the checkpoint installed in ``campaign``."""
    from friday_one.curation.checkpoint import manifest_at

    return manifest_at(Path(campaign.dir) / COPY, campaign.evaluation["manifest_sha256"])


def programs_of(campaign: Any, manifest: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Which programs run and on which tree: ``{mode, host_code_hash, programs_code_hash, tree}``, both hashes read now.
    ``ValueError`` when the programs would run on another tree than the one they were frozen with."""
    from friday_agent.versions import tree_hash

    told = campaign.evaluation
    mode, tree = told.get("programs", "as_frozen"), told.get("tree")
    frozen_on = (manifest or manifest_of(campaign))["framework"]["code_hash"]
    host = tree_hash(Path(campaign.tree) / "src" / "friday_agent")
    runs_on = host
    if tree is not None:
        sources = Path(tree) / "src" / "friday_agent"
        runs_on = tree_hash(sources) if sources.is_dir() else None
        if runs_on != frozen_on:
            raise ValueError(f"`evaluation.tree` is not the tree the programs were frozen on: {sources} has the code hash {runs_on}, the checkpoint {frozen_on}")
        if campaign.method("infra.depth_archive") == "integers" and not (sources / "depth_form.py").is_file():
            raise ValueError("`methods.infra.depth_archive` is `integers`, and the framework the programs run on (`evaluation.tree`) has no such form")
        if lacking := motion_options.unknown_to(sources, motion_options.checks_of(campaign)):
            raise ValueError(f"the framework the programs run on (`evaluation.tree`) has not what `methods` names: {', '.join(lacking)}")
    elif mode == "as_frozen" and host != frozen_on:
        raise ValueError(f"the programs were frozen on the code hash {frozen_on} and this campaign runs {host}: name a directory with that framework in "
                         "`evaluation.tree`, or say `linked` in `evaluation.programs` (the programs are then frozen again here, as other programs)")
    return {"mode": mode, "host_code_hash": host, "programs_code_hash": runs_on, "tree": None if tree is None else str(tree)}


def refusals(campaign: Any) -> list[str]:
    """Why no start may be made now: the installed manifest is not the registered one, or a tree is not what it was."""
    try:
        programs_of(campaign)
    except ValueError as error:
        return [str(error)]
    return []


# ------------------------------------------------------------------------------------------------ at `init`
def install(campaign: Any) -> dict[str, Any]:
    """The checkpoint's programs and packages below the campaign's run root (the step ``C:checkpoint``)."""
    from friday_one.curation import checkpoint

    folder, digest = Path(campaign.evaluation["checkpoint"]), campaign.evaluation["manifest_sha256"]
    manifest = checkpoint.manifest_at(folder / checkpoint.MANIFEST, digest)
    known = {row["task"] for row in manifest["programs"]}
    missing = [task for task in campaign.tasks if task not in known]
    if missing:
        raise ValueError(f"the checkpoint settles no {', '.join(missing)}; it has {', '.join(sorted(known))}")
    programs = programs_of(campaign, manifest)
    made = checkpoint.install(folder, campaign.dir)
    (Path(campaign.dir) / COPY).write_bytes((folder / checkpoint.MANIFEST).read_bytes())
    return {"checkpoint": str(folder), "manifest_sha256": digest, "campaign": manifest["campaign"], "after": manifest["after"], "library": manifest["library"],
            "programs": programs["mode"], "host_code_hash": programs["host_code_hash"], "programs_code_hash": programs["programs_code_hash"],
            "source_starts": None if (seen := _seeds(manifest.get("seeds"))) is None else sorted(seen),
            "bundles": [item for item in made["bundles"] if item["task"] in campaign.tasks], "placed": made["placed"], "already": made["already"]}


# ------------------------------------------------------------------------------------------------ the run
def run(machine: Any) -> dict[str, Any]:
    """Every task's program from every start, then ``E:done`` and ``evaluation.json``."""
    log, campaign = machine.log, machine.campaign
    manifest, programs = manifest_of(campaign), programs_of(campaign)
    seen = _seeds(manifest.get("seeds"))
    rows = [_task(machine, k, task, manifest, programs, seen) for k, task in enumerate(campaign.tasks, 1)] if not log.state().is_done("E:done") else []

    def effect() -> dict[str, Any]:
        from friday_one import methods

        return {"schema": SCHEMA, "programs": programs["mode"],
                "checkpoint": {"manifest_sha256": campaign.evaluation["manifest_sha256"], "campaign": manifest["campaign"], "after": manifest["after"], "library": manifest["library"]},
                "host_code_hash": programs["host_code_hash"], "programs_code_hash": programs["programs_code_hash"], "evaluation_version": campaign.evaluation_version,
                "valid_runs": int(campaign.evaluation.get("valid_runs", 1)), "methods": methods.departures(campaign), "tasks": rows}

    told = machine._once(log, "E:done", effect)
    target = Path(campaign.dir) / RESULT
    temporary = target.with_name(f".{RESULT}.tmp")
    temporary.write_text(json.dumps(told, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, target)
    return told


def _seeds(seeds: Any) -> set[int] | None:
    """The starts the source campaign registered for its roles, its gates and its final verification."""
    if not isinstance(seeds, Mapping):
        return None
    return {seed for value in seeds.values() for seed in (value if isinstance(value, list) else [value]) if type(seed) is int}


def _task(machine: Any, k: int, task: str, manifest: Mapping[str, Any], programs: Mapping[str, Any], seen: set[int] | None) -> dict[str, Any]:
    from friday_one import stage_final

    told = _program(machine, k, task, manifest, programs["mode"])
    row: dict[str, Any] = {"T": f"T{k}", "task": task, "outcome": told["outcome"], "bundle_hash": told["bundle_hash"], "source_bundle_hash": told["source_bundle_hash"], "runs": [],
                           **{key: told[key] for key in ("development", "program") if key in told}}
    if told["bundle"] is None:
        return {**row, "why": told["why"]}
    given = {"programs": programs["mode"], "manifest_sha256": machine.campaign.evaluation["manifest_sha256"], "source_bundle_hash": told["source_bundle_hash"],
             "host_code_hash": programs["host_code_hash"], "programs_code_hash": programs["programs_code_hash"]}
    asked = [(f"{seed}-r{j}", seed, j) for seed in machine.campaign.given_starts(task) for j in range(1, int(machine.campaign.evaluation.get("valid_runs", 1)) + 1)]
    known = lambda seed: None if seen is None else seed in seen  # noqa: E731
    made = stage_final.runs_of(machine, k, task, told["bundle"], STAGE, [(label, seed) for label, seed, _j in asked], given=given, of_start=lambda seed: {"seen_start": known(seed)})
    host = machine.tc(k).episodes
    for (label, seed, j), one in zip(asked, made, strict=True):
        outcomes = host.runs(f"run:host:{STAGE}-{label}:")
        row["runs"].append({"seed": seed, "repetition": j, "seen_start": known(seed), "run": outcomes[-1]["run"]["name"], "valid": one["valid"],
                            "met": one["met"], "attempts": len(outcomes)})
    return row


def _program(machine: Any, k: int, task: str, manifest: Mapping[str, Any], mode: str) -> dict[str, Any]:
    """The bundle that runs for ``task`` (the step ``E:T<k>:program``)."""
    # Track U: a program the source campaign kept of an unresolved task (``kept`` in the checkpoint) is a program of this
    # evaluation only when its campaign.json says so (``outcome.evaluation: kept``); else the task runs nothing, as in 1.0.
    source = next((item for item in (machine.log.state().outputs("C:checkpoint") or {}).get("bundles") or ()
                   if item["task"] == task and (not item.get("kept") or machine.campaign.method(outcome.EVALUATION) == "kept")), None)
    record = next(row for row in manifest["programs"] if row["task"] == task)

    def effect() -> dict[str, Any]:
        told: dict[str, Any] = {"task": task, "mode": mode, "outcome": EVALUATED, "bundle": source, "bundle_hash": None, "source_bundle_hash": None}
        if source is None:
            return {**told, "outcome": UNRESOLVED, "why": "the source campaign has no final program of this task"}
        told.update(bundle_hash=source["bundle_hash"], source_bundle_hash=source["bundle_hash"], program_sha256=(record["bundle"] or record.get("kept") or {}).get("program_sha256"),
                    **outcome.label(source.get("kept")))
        if mode == "linked":
            try:
                linked = _bundles(machine, manifest).relink(source, manifest["library"], again=True)
                told.update(bundle=linked, bundle_hash=linked["bundle_hash"], program_sha256=None)
            except Exception as error:  # noqa: BLE001 - whatever keeps one program from being linked is that program's row
                told.update(outcome=NOT_LINKED, bundle=None, bundle_hash=None, why=f"{type(error).__name__}: {str(error)[:2000]}")
        return told

    return machine._once(machine.log, f"E:T{k}:program", effect)


def _bundles(machine: Any, manifest: Mapping[str, Any]) -> Any:
    """The linking of this campaign, by the packages of the checkpoint, which bear the source campaign's tag."""
    from friday_one.curation.ports import Bundles

    source = dataclasses.replace(machine.campaign, tag=manifest["campaign"]["tag"])
    return Bundles(source, store=getattr(machine.ports.bundles, "_store", None), freeze=machine.ports.bundles.freeze)


# ------------------------------------------------------------------------------------------------ reading results
def pooled(results: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The counts of several results (``evaluation.json``) together. ``ValueError`` for results of frozen and of linked
    programs, or of programs that ran on different trees or were read by different evaluations: those are not one figure.
    ``starts``: the runs, apart for starts the source campaign had not registered (``unseen``), had (``seen``: its programs were
    developed or verified on them), and those of a checkpoint that does not say (``unknown``). No count holds two of the three."""
    results = list(results)
    for key in ("programs", "programs_code_hash", "evaluation_version"):
        if len({str(told[key]) for told in results}) > 1:
            raise ValueError(f"results that differ in `{key}` are not counted together")
    every = [row for told in results for row in told["tasks"]]
    # Track U: the rows of programs kept of unresolved tasks (``program: kept``) are counted under ``kept`` and in no count above it.
    tasks, kept = [row for row in every if row.get("program") != outcome.KEPT_PROGRAM], [row for row in every if row.get("program") == outcome.KEPT_PROGRAM]

    def starts_of(rows: Any) -> dict[str, Any]:
        starts = {name: [run for row in rows for run in row["runs"] if run["seen_start"] is value] for name, value in (("unseen", False), ("seen", True), ("unknown", None))}
        return {name: {"runs": len(runs), "valid": sum(1 for run in runs if run["valid"]), "met": sum(1 for run in runs if run["met"])} for name, runs in starts.items() if runs}

    return {"programs": results[0]["programs"] if results else None, "tasks": len(every), **{name: sum(1 for row in tasks if row["outcome"] == name) for name in (EVALUATED, UNRESOLVED, NOT_LINKED)},
            "starts": starts_of(tasks), **({"kept": {"tasks": len(kept), "evaluated": sum(1 for row in kept if row["outcome"] == EVALUATED), "starts": starts_of(kept)}} if kept else {})}
