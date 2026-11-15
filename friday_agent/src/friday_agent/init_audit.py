"""The audit of initial states: are the starts of a batch different states, and new ones? Host-only.

Runbook, sections 4 and 7: before a batch is validated on starts of its own,
those starts are audited. The host's reset row keeps the simulator's whole
state after the settle steps and its SHA-256
(:meth:`friday_agent.adapters.libero_runtime.GatedEnv.host_initial_state`).
The digest tells equal states apart from others; whether two states are
different enough to count as two starts is a comparison of the arrays within
a tolerance, which is what this module does.

A start is *accepted* when its state differs by more than the tolerance, in
at least one entry, from every start that was already used and from every
start accepted before it in the same audit. The first entry of a state is the
simulator's clock and is left out. The audit says how far apart states are;
it does not say that two starts are different *layouts*: seeds of one task
perturb the placement of the same things, and a batch on such starts is a
batch of same-layout perturbations.

Auditing a new start resets the simulator on it and runs nothing: no program,
no control step beyond the settle steps of the reset, no provider, no model
(:func:`reset_only`). It is not a development reset and enters nothing in the
usage ledger; it is bounded by the runbook's own limit of resets. Everything
here reads and writes the host's side only: a state, a digest or a distance
never goes to a role.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.host_record import HOST_RECORD, DiskHostSink
from friday_agent.rows import read_rows, restore

MAX_RESETS = 40  # runbook, section 4: the audit's own limit, counted apart from every batch
MAX_WALL_CLOCK_S = 1800.0
CLOCK_ENTRIES = 1  # the leading entries of a state that are the simulator's time
AUDIT_FILE = "audit.json"


def check_reset_budget(resets: int) -> None:
    if resets > MAX_RESETS:
        raise ValueError(f"an audit makes at most {MAX_RESETS} resets")


def _difference(a: np.ndarray, b: np.ndarray, skip_leading: int) -> float | None:
    if a.shape != b.shape:
        return None
    return float(np.max(np.abs(a[skip_leading:] - b[skip_leading:]))) if a.size > skip_leading else 0.0


def compare_states(states: Mapping[str, np.ndarray], *, tolerance: float, skip_leading: int = 0) -> dict[str, Any]:
    """Every pair of ``states``: the largest absolute difference of an entry, and which pairs are one start.

    Two states of different size are not compared as numbers and count as
    different. ``skip_leading`` entries at the front of each state are left
    out (the simulator's clock).
    """
    names = list(states)
    pairs: dict[str, float | None] = {}
    same: list[list[str]] = []
    sized: list[list[str]] = []
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            distance = _difference(np.asarray(states[first], dtype=np.float64), np.asarray(states[second], dtype=np.float64), skip_leading)
            pairs[f"{first}|{second}"] = distance
            if distance is None:
                sized.append([first, second])
            elif distance <= tolerance:
                same.append([first, second])
    return {"tolerance": tolerance, "pairs": pairs, "not_distinct": same, "different_size": sized, "distinct": not same}


def audit(
    new: Mapping[str, np.ndarray], used: Mapping[str, np.ndarray], *, tolerance: float, skip_leading: int = CLOCK_ENTRIES
) -> dict[str, Any]:
    """Which of the ``new`` starts are accepted: different from every used start and from every new one accepted before."""
    accepted: list[str] = []
    rejected: dict[str, list[str]] = {}
    smallest: dict[str, float | None] = {}
    for name, state in new.items():
        others = {**used, **{key: new[key] for key in accepted}}
        distances = {
            other: _difference(np.asarray(state, dtype=np.float64), np.asarray(kept, dtype=np.float64), skip_leading)
            for other, kept in others.items()
        }
        equal = [other for other, distance in distances.items() if distance is not None and distance <= tolerance]
        numbers = [distance for distance in distances.values() if distance is not None]
        smallest[name] = min(numbers) if numbers else None
        if equal:
            rejected[name] = equal
        else:
            accepted.append(name)
    return {
        "tolerance": tolerance,
        "entries_left_out_at_the_front": skip_leading,
        "new": list(new),
        "used": list(used),
        "accepted": accepted,
        "rejected": rejected,
        "smallest_difference": smallest,
    }


def start_state(host_directory: Path | str) -> dict[str, Any]:
    """The start state a host record keeps: the seed, the state after the settle steps and its digest."""
    directory = Path(host_directory)
    row = next(
        (row for row in read_rows(directory, HOST_RECORD) if row["record"] == "reset" and row.get("source") == "episode"), None
    )
    if row is None:
        raise ValueError(f"{directory} keeps no reset of an episode")
    state = restore(directory, row.get("sim_state"))
    if not isinstance(state, np.ndarray):
        raise ValueError(f"{directory} keeps no simulator state of its start")
    return {"seed": row.get("seed"), "init_mode": row.get("init_mode"), "sim_state": state, "sim_state_sha256": row.get("sim_state_sha256")}


def reset_only(adapter: Any, task_ref: Any, seed: int) -> dict[str, Any]:
    """Reset ``adapter`` on ``seed`` and close it: the host's sink gets the start state, nothing is run."""
    try:
        adapter.reset(task_ref, seed)
    finally:
        close = getattr(adapter, "close", None)
        if callable(close):
            close()
    sink = adapter._sink if hasattr(adapter, "_sink") else None
    if sink is not None and callable(getattr(sink, "close", None)):
        sink.close()
    directory = getattr(sink, "directory", None)
    if directory is None:
        raise ValueError("an audit keeps its resets in a host record on disk")
    kept = start_state(directory)
    return {"seed": kept["seed"], "sim_state_sha256": kept["sim_state_sha256"], "host_record": str(directory)}


def _moved(new: np.ndarray, base: np.ndarray, skip_leading: int) -> dict[str, Any]:
    """How a state differs from another, entry by entry: how many entries, the largest, and where."""
    if new.shape != base.shape:
        return {"comparable": False}
    delta = np.abs(new[skip_leading:] - base[skip_leading:])
    return {
        "comparable": True,
        "entries_that_differ_by_more_than_1e-6": int(np.sum(delta > 1e-6)),
        "largest_difference": float(delta.max()) if delta.size else 0.0,
        "index_of_the_largest": int(delta.argmax()) + skip_leading if delta.size else None,
    }


def _keep_frames(recorder: Any, directory: Path) -> None:
    """Write the frames of the reset beside the host record of a start: the operator's look at the scene, host-only."""
    from PIL import Image

    reset = next((row for row in recorder.rows if row.get("record") == "reset"), None)
    observation = (reset or {}).get("observation")
    cameras = (observation.get("cameras") if isinstance(observation, Mapping) else getattr(observation, "cameras", None)) or {}
    for name, camera in cameras.items():
        rgb = camera.get("rgb") if isinstance(camera, Mapping) else getattr(camera, "rgb", None)
        if isinstance(rgb, np.ndarray):
            path = directory / f"start-{name}.png"
            Image.fromarray(rgb).save(path)
            os.chmod(path, 0o600)


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.init_audit --run-root R --label L --seeds 4,5 --used NAME[,NAME...] [--launch]``."""
    from friday_agent.libero_episode import plans, real_adapter
    from friday_agent.recording import MemoryPublicRecorder

    parser = argparse.ArgumentParser(description="Audit new initial states of the drawer task (host-only; resets only)")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--label", required=True, help="the name of this audit: letters, digits and '-'")
    parser.add_argument("--seeds", required=True, help="the seeds of the new starts, separated by ','")
    parser.add_argument("--used", default="", help="host records of episodes whose starts were already used, separated by ','")
    parser.add_argument("--plan", default="drawer-collection", help="the plan whose task, initial mode and limits the starts are of")
    parser.add_argument("--tolerance", type=float, default=1e-4, help="states closer than this in every entry are one start")
    parser.add_argument("--launch", action="store_true", help="reset the simulator; without it nothing is started")
    parser.add_argument("--scene", type=Path, help="a variation of the scene: the task definition the starts are built from (host-only)")
    parser.add_argument("--scene-label", help="the label the variation is to be registered under")
    parser.add_argument("--frames", action="store_true", help="keep the first frame of each start beside its host record (host-only)")
    options = parser.parse_args(arguments)
    if (options.scene is None) != (options.scene_label is None):
        parser.error("a variation of the scene is given by --scene and --scene-label")
    if not options.label or not all(part.isalnum() for part in options.label.split("-")):
        parser.error("an audit is labelled by letters, digits and '-'")
    seeds = [int(item) for item in options.seeds.split(",") if item.strip()]
    check_reset_budget(len(seeds))
    host_only = options.run_root / "host_only"
    directory = host_only / f"init-audit-{options.label}"
    used_names = [item for item in options.used.split(",") if item]
    if not options.launch:
        print(json.dumps({"label": options.label, "seeds": seeds, "used": used_names, "directory": str(directory), "launched": False}, indent=1))
        return 0
    plan = plans()[options.plan]
    if options.scene is not None:
        import hashlib

        plan = dataclasses.replace(
            plan,
            scene_variant=options.scene,
            scene_variant_sha256=hashlib.sha256(options.scene.read_bytes()).hexdigest(),
            scene_variant_label=options.scene_label,
        )
    used = {name: start_state(host_only / name)["sim_state"] for name in used_names}
    directory.mkdir(parents=True, mode=0o700)  # FileExistsError: an audit is made once under its label
    started = time.time()
    new: dict[str, np.ndarray] = {}
    told: dict[str, Any] = {}
    for seed in seeds:
        if time.time() - started > MAX_WALL_CLOCK_S:
            told[f"seed-{seed}"] = {"skipped": "the audit's wall clock was used up"}
            continue
        name = f"seed-{seed}"
        recorder = MemoryPublicRecorder()
        adapter, metadata = real_adapter(
            dataclasses.replace(plan, seed=seed, name=f"init-audit-{options.label}-{name}", purpose="host_preflight"),
            sink=DiskHostSink(directory / name),
            recorder=recorder,
        )
        try:
            told[name] = reset_only(adapter, metadata, seed)  # the task as the episode runner passes it
        except Exception as error:  # noqa: BLE001 - a start the simulator cannot build is a finding of the audit
            told[name] = {"seed": seed, "reset_failed": f"{type(error).__name__}: {error}"[:500]}
            continue
        new[name] = start_state(directory / name)["sim_state"]
        if options.frames:
            _keep_frames(recorder, directory / name)
    result = audit(new, used, tolerance=options.tolerance)
    reference = next(iter(used.values()), None)
    result.update(
        label=options.label,
        plan=options.plan,
        scene_variant=None if options.scene is None else {"file": str(options.scene), "sha256": plan.scene_variant_sha256, "label": options.scene_label},
        seeds=seeds,
        resets=len(new),
        wall_clock_s=time.time() - started,
        starts=told,
        against_the_first_used_start={name: _moved(state, reference, CLOCK_ENTRIES) for name, state in new.items()} if reference is not None else None,
        pairs=compare_states({**used, **new}, tolerance=options.tolerance, skip_leading=CLOCK_ENTRIES)["pairs"],
    )
    path = directory / AUDIT_FILE
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=1, sort_keys=True)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("label", "seeds", "accepted", "rejected", "smallest_difference", "resets", "wall_clock_s")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
