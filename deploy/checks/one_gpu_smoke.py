#!/usr/bin/env python3
"""The GPU smoke of Friday 1.0: what a real run needs, run once on this host in a scratch campaign, and one JSON report.

``--check-only``: says what it would do and whether each guard passes; starts nothing, writes nothing.
``--prepare-only``: also makes the scratch campaign on the CPU (its ledgers, the evaluator's files, the stand-in
programs, the placed thing of the task and one registered scene case from the CPU scene world); starts no service and
no episode and uses no GPU.
Without either: prepares, starts 1.0's own services (:func:`friday_one.wiring.start_services`, which refuses on its
guards), and runs, one episode at a time behind 1.0's GPU gate:

1. a look of a task that is not one of the experiment's five, with ``look_only.py``, under full recording twice (the
   second is the control: two processes of one start), queued and lean, and the same for one scripted small motion
   written for this check (it moves two joints out and back and segments the word "table"; it attempts no task). For
   each program: the final ``sim_state`` digest of each run; each record against the first full one
   (:func:`compare_records`: the fields that are not arrays equal apart from readings of the clock, the same arrays,
   each identical or within :data:`RENDERER_BOUND`), the control first; timings per step and the queue's memory;
2. today's scoring commands on the full motion run, and ``verdict_of`` on the ``handling.v11.json`` they wrote;
3. the perception tools on the look's frame ``start`` with the real SAM3 and PyRoKi;
4. a registered scene case run as a trial (track Q's path: ``Start.scene``, ``Episodes.formal``);
5. the Curator's record: the trial's program frozen and checked twice from the task's start under ``frozen_check``,
   once queued and once lean (``Episodes.formal(..., record=...)``), both scored by today's commands: equal verdicts,
   and the scoring files equal apart from readings of the clock.

It writes ``<run>/report.json`` and stops the services it started, also when a step fails. Every path is below
``/dev/shm/friday-1.0.1-dev/smoke/``; the markers of the other users of the card are read and never written.

``--looks-only``: the first half of step 1 alone, without 1.0's services: prepares as above, then the look of the task
under full (twice), queued and lean recording, one at a time behind 1.0's gate, and their comparison, with each
look's process seconds, its wait at the gate and the peak GPU memory of its process tree (sampled from ``nvidia-smi``).
A look asks no service, but an episode is refused unless the addresses of SAM3 and PyRoKi accept a connection
(``run_plan``'s preflight): the smoke's own process opens a listener on a free loopback port for each address, which
accepts a connection and answers any request with 503, and counts both (a request is a finding: the look asked a
service). The guards of the services (free memory for the set, their environments and weights) are skipped and said
so. Exit 0 when the four looks are valid and their records agree, 3 when a guard refuses or the gate held a look past
``--gate-wait-max-s``, 1 otherwise. With ``--check-only`` it says what it would do and starts nothing.

``--no-services``: all of ``--looks-only``, then a scripted program that moves and asks no service
(:data:`MOTION_PROGRAM_WITHOUT_PERCEPTION`: the robot's state, two joints out and back; it attempts no task) under full
(twice), queued and lean recording, compared as the looks are (the frames change at every step: a queued array changed
after it was handed over would show here), and today's scoring commands on the CPU of its full, queued and lean runs,
``verdict_of`` on each ``handling.v11.json``, and whether the three scorings agree apart from readings of the clock. A
development plan names the planner that checks collisions, so the preflight also asks that the motion service's address
accept a connection: a closed door stands there too, and ``move_to_joints`` asks it nothing. A request at any door
fails the run. Not run: 1.0's services, the perception tools, the registered scene case, the Curator's frozen checks.
Exit codes as ``--looks-only``.

Run it in the cleared CPU environment of the episode's environment (the parent uses no GPU; each episode's process is
given the card)::

    env -i HOME=$HOME PATH=/usr/bin:/bin CUDA_VISIBLE_DEVICES= LIBERO_CONFIG_PATH=$HOME/Documents/RoboticAgent/ASPIRE-v1/.libero \\
      MUJOCO_GL=egl TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PYTHONDONTWRITEBYTECODE=1 \\
      PYTHONPATH=$HOME/Documents/RoboticAgent/Friday-1.0/friday_agent/src nice -n 10 \\
      $HOME/Documents/RoboticAgent/ASPIRE-v1/.venv-libero/bin/python -B \\
      $HOME/Documents/RoboticAgent/Friday-1.0/deploy/checks/one_gpu_smoke.py [--looks-only | --no-services] [--check-only | --prepare-only]
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import shutil
import re
import statistics
import subprocess
import sys
import threading
import time
import traceback
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

WORKTREE = Path(__file__).resolve().parents[2]
TREE = WORKTREE / "friday_agent"
SMOKE_HOME = Path("/dev/shm/friday-1.0.1-dev/smoke")
EVALUATOR = WORKTREE / "workstation" / "evaluator"
DEFAULT_TASK = "libero_goal/0"
MODES = ("full", "full_again", "queued", "lean")
RECORD_OF = {"full": "full", "full_again": "full", "queued": "queued", "lean": "lean"}
"""Each run of one program from one start and how it is recorded: ``full_again`` is the control, two processes of today's writer."""
RENDERER_BOUND = {"dtype": "uint8", "max_levels": 2, "max_fraction": 1e-4}
"""Tolerance for colour rendering. Depth must match exactly."""
SESSION = "0001"
CASES_LABEL = "smoke-scene"
EPISODES_LIMIT = 20
DISK_FLOOR_GB = 8
"""The smoke's own free-space floor at the gate (its scratch is on /dev/shm): the guard ``scratch_space_at_least_8_gib``."""
GATE_WAIT_MAX_S = 1800.0
SCORED_FILES = ("evaluation.json", "completion.json", "handling.v8.json", "handling.v9.json", "handling.v11.json")
CLOCK_FIELDS = ("seconds", "wall_ms", "duration_s", "plan_wall_s", "started", "ended", "arrived")
MOTION_PROGRAM = '''# A check of the episode machinery of Friday 1.0 (deploy/checks/one_gpu_smoke.py): it moves two joints a little
# out and back and segments one plain word; it attempts no task and knows nothing of one.
state = get_robot_state()
start = [float(value) for value in state.joint_positions["primary"]]
seen = segment_text("agentview", "table")
target = [float(value) for value in start]
target[0] = target[0] + 0.15
target[3] = target[3] - 0.10
out = move_to_joints(target, tolerance=0.002, max_steps=80)
seen_after = segment_text("agentview", "table")
back = move_to_joints(start, tolerance=0.002, max_steps=80)
result = {"out_ok": out.ok, "out_steps": out.steps_executed, "back_ok": back.ok, "back_steps": back.steps_executed, "seen": [seen.ok, seen_after.ok]}
'''
SESSION_WITHOUT_PERCEPTION = "0002"
MOTION_PROGRAM_WITHOUT_PERCEPTION = '''# A check of the episode machinery of Friday 1.0 (deploy/checks/one_gpu_smoke.py --no-services): it moves two
# joints a little out and back and asks no service; it attempts no task and knows nothing of one.
state = get_robot_state()
start = [float(value) for value in state.joint_positions["primary"]]
target = [float(value) for value in start]
target[0] = target[0] + 0.15
target[3] = target[3] - 0.10
out = move_to_joints(target, tolerance=0.002, max_steps=80)
back = move_to_joints(start, tolerance=0.002, max_steps=80)
result = {"out_ok": out.ok, "out_steps": out.steps_executed, "back_ok": back.ok, "back_steps": back.steps_executed}
'''
NOT_RUN_IN_NO_SERVICES = ("1.0's services (started and stopped)", "the perception tools", "the scripted motion that segments a word (it asks SAM3)",
                          "the registered scene case", "the Curator's frozen checks (lean against queued)")
NOT_RUN_IN_LOOKS_ONLY = ("1.0's services (started and stopped)", "the scripted motion under full (twice), queued and lean", "scoring and verdict_of",
                         "the perception tools", "the registered scene case", "the Curator's record (lean against queued)")
SERVICE_GUARDS = {"services_may_start": "no service of 1.0 is started: the looks ask none",
                  "sam3_weights_in_place": "SAM3 is not started", "environments_of_the_services": "no service is started"}
STAND_IN_TOOLS = ["move_to_joints", "move_to_pose", "get_robot_state", "get_observation", "get_task_context", "segment_text", "libero.get_task_metadata"]


def _now() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def _json(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ================================================================================ comparing the records of one execution
def _arrays_in(value: Any, path: str = "") -> dict[str, Mapping[str, Any]]:
    """Every array a row holds by its field: ``{"$array": reference}`` (kept) or ``{"$array_of": ...}`` (left out of a lean record)."""
    if isinstance(value, list):
        return {key: item for index, part in enumerate(value) for key, item in _arrays_in(part, f"{path}[{index}]").items()}
    if not isinstance(value, Mapping):
        return {}
    if set(value) == {"$array"} or "$array_of" in value:
        return {path: value}
    return {key: item for name, part in value.items() for key, item in _arrays_in(part, f"{path}.{name}" if path else name).items()}


def _masked(value: Any) -> Any:
    """A row with each array, its reference and its digest, as one word: what is compared of a row apart from its arrays."""
    if isinstance(value, list):
        return [_masked(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    if set(value) == {"$array"} or "$array_of" in value:
        return "<array>"
    return {key: _masked(item) for key, item in value.items()}


def within_bound(dtype: str, size: int, values: int, largest: float) -> bool:
    """Whether an array that differs in ``values`` of its ``size`` values, by at most ``largest``, is within :data:`RENDERER_BOUND`."""
    return dtype == RENDERER_BOUND["dtype"] and largest <= RENDERER_BOUND["max_levels"] and values <= RENDERER_BOUND["max_fraction"] * size


def array_difference(first: Any, second: Any) -> dict[str, Any]:
    """How two arrays of one field differ: values that differ, the largest absolute difference, whether within the bound."""
    import numpy as np

    a, b = np.asarray(first), np.asarray(second)
    if a.dtype != b.dtype or a.shape != b.shape:
        return {"dtype": [a.dtype.name, b.dtype.name], "shape": [list(a.shape), list(b.shape)], "values": None, "max_abs": None, "within_bound": False}
    wide = np.float64 if a.dtype.kind == "f" else np.int64
    delta = np.abs(a.astype(wide) - b.astype(wide))
    values = int(np.count_nonzero(delta))
    largest = float(delta.max()) if delta.size else 0.0
    return {"dtype": a.dtype.name, "size": int(a.size), "values": values, "max_abs": largest, "within_bound": values == 0 or within_bound(a.dtype.name, int(a.size), values, largest)}


def compare_records(first: Path, second: Path, *, second_lean: bool = False) -> dict[str, Any]:
    """The public record of ``second`` against that of ``first`` (two processes of one program from one start).

    They agree when they have the same rows; the fields that are not arrays are equal apart from readings of the host's
    clock (array references and their digests left out); every array of ``first`` is in ``second`` at the same field
    (with ``second_lean``, kept or left out: a lean record keeps a subset); and every array kept in both is identical or
    differs within :data:`RENDERER_BOUND`. An array both records leave out by design (the large arrays of a provider's
    request, ``$array_of``) is compared by its digest alone: a differing digest is said (``left_out_differing``) and
    fails nothing, since its values are not on record (the frame it was taken from is, and is compared there).
    """
    from friday_agent.rows import load_array, read_rows
    from friday_one.report import without_wall

    rows_a, rows_b = read_rows(first, "record"), read_rows(second, "record")
    told: dict[str, Any] = {"rows": [len(rows_a), len(rows_b)]}
    fields: set[str] = set()
    missing: list[str] = []
    differing: list[dict[str, Any]] = []
    compared = identical = not_kept = left_out_identical = 0
    left_out_differing: list[str] = []
    for index, (row_a, row_b) in enumerate(zip(rows_a, rows_b)):
        fields |= differing_fields(_masked(without_wall(row_a)), _masked(without_wall(row_b)))
        arrays_a, arrays_b = _arrays_in(row_a), _arrays_in(row_b)
        missing += [f"rows[{index}].{field}" for field in sorted(set(arrays_a) ^ set(arrays_b))]
        for field in sorted(set(arrays_a) & set(arrays_b)):
            a, b = arrays_a[field], arrays_b[field]
            if "$array_of" in a and "$array_of" in b:
                if a.get("sha256") == b.get("sha256"):
                    left_out_identical += 1
                else:
                    left_out_differing.append(f"rows[{index}].{field}")
                continue
            if "$array_of" in a:
                missing.append(f"rows[{index}].{field} (left out of the first record only)")
                continue
            if "$array_of" in b:
                if second_lean:
                    not_kept += 1
                else:
                    missing.append(f"rows[{index}].{field} (left out)")
                continue
            compared += 1
            ref_a, ref_b = a["$array"], b["$array"]
            if ref_a.get("sha256") and ref_a.get("sha256") == ref_b.get("sha256") or ("data" in ref_a and ref_a == ref_b):
                identical += 1
                continue
            difference = array_difference(load_array(first, ref_a), load_array(second, ref_b))
            if difference["values"] == 0:
                identical += 1
                continue
            differing.append({"row": index, "field": field, **difference})
    over = [item for item in differing if not item["within_bound"]]
    told.update(
        non_array_equal_apart_from_clock=not fields,
        non_array_fields_differing=sorted(fields),
        arrays_compared=compared,
        arrays_identical=identical,
        arrays_differing=len(differing),
        values_differing=sum(item["values"] or 0 for item in differing),
        max_abs_difference=max((item["max_abs"] or 0.0 for item in differing), default=0.0),
        fields_differing=sorted({item["field"] for item in differing}),
        differing=differing[:20],
        over_the_bound=over[:20],
        missing=missing[:40],
        not_kept=not_kept,
        left_out_in_both={"identical": left_out_identical, "differing": len(left_out_differing), "differing_fields": sorted({item.split("].", 1)[1] for item in left_out_differing})},
    )
    told["agree"] = len(rows_a) == len(rows_b) and not fields and not missing and not over
    return told


def final_sim_state(host_dir: Path) -> str | None:
    """The SHA-256 of the simulator's state the host recorded last (``sim_state`` of its last row that has one)."""
    import numpy as np

    from friday_agent.rows import load_array, read_rows

    for row in reversed(read_rows(host_dir, "host")):
        value = row.get("sim_state")
        if isinstance(value, dict) and "$array" in value:
            array = load_array(host_dir, value["$array"])
            return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()
    return None


def step_timings(host_dir: Path) -> dict[str, Any]:
    """From the host's ``timing.jsonl``: the step rows' period (between two arrivals) and hand-over time (``w - a``), in ms."""
    path = Path(host_dir) / "timing.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []
    steps = [row for row in rows if row.get("record") == "step"]
    periods = [1000.0 * (b["a"] - a["a"]) for a, b in zip(steps, steps[1:])]
    writes = [1000.0 * (row["w"] - row["a"]) for row in steps]

    def summary(values: list[float]) -> dict[str, float] | None:
        return None if not values else {"mean": round(statistics.fmean(values), 3), "median": round(statistics.median(values), 3), "max": round(max(values), 3)}

    return {"steps": len(steps), "period_ms": summary(periods), "hand_over_ms": summary(writes)}


def differing_fields(first: Any, second: Any, path: str = "") -> set[str]:
    """The names of the fields at which two JSON values differ (``calls[].duration_s``, ...)."""
    if type(first) is not type(second):
        return {path or "."}
    if isinstance(first, dict):
        return set().union(*(differing_fields(first.get(key), second.get(key), f"{path}.{key}" if path else key) for key in set(first) | set(second)))
    if isinstance(first, list):
        if len(first) != len(second):
            return {f"{path}[]"}
        return set().union(set(), *(differing_fields(a, b, f"{path}[]") for a, b in zip(first, second)))
    return set() if first == second else {path or "."}


def files_of(directory: Path) -> dict[str, str]:
    return {str(path.relative_to(directory)): _sha256(path) for path in sorted(Path(directory).rglob("*")) if path.is_file()}


def records_verdict(pairs: Mapping[str, Mapping[str, Any]], *, valid: bool = True, same_final_sim_state: bool = True) -> dict[str, Any]:
    """Whether the records of one program agree (:func:`compare_records` of each run against the first full one), the
    control first: a control over the bound fails the comparison (the bound is then wrong, or the renderer noisier than
    it was measured), and so does any other pair that does not agree."""
    control = pairs.get("full_against_full_again")
    told: dict[str, Any] = {"control_within_the_bound": None if control is None else bool(control["agree"])}
    if control is not None and not control["agree"]:
        told["control_over_the_bound"] = "two full records of two processes differ beyond RENDERER_BOUND: the bound is wrong or the renderer noisier than measured"
    told["records_agree"] = bool(valid and same_final_sim_state and pairs and all(pair["agree"] for pair in pairs.values()))
    told["formal_record_recommended"] = "queued" if told["records_agree"] else "full"
    return told


def compare_modes(runs: Mapping[str, Any], stats: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """What the records of one program from one start show (``runs``: label of :data:`RECORD_OF` -> :class:`friday_one.episodes.Run`)."""
    told: dict[str, Any] = {"runs": {mode: run.name for mode, run in runs.items()}, "valid": {mode: run.valid for mode, run in runs.items()}}
    told["final_sim_state"] = {mode: final_sim_state(run.host_dir) for mode, run in runs.items()}
    told["same_final_sim_state"] = len(set(told["final_sim_state"].values())) == 1 and None not in told["final_sim_state"].values()
    pairs: dict[str, Any] = {}
    if "full" in runs:
        full = runs["full"].directory
        for mode in ("full_again", "queued", "lean"):
            if mode in runs:
                pairs[f"full_against_{mode}"] = compare_records(full, runs[mode].directory, second_lean=mode == "lean")
    told["pairs"] = pairs
    told.update(records_verdict(pairs, valid=all(run.valid for run in runs.values()), same_final_sim_state=told["same_final_sim_state"]))
    if "queued" in runs and "full" in runs:
        # Plain facts, no longer conditions: two processes differ in readings of the clock and in the renderer's noise.
        full, queued = runs["full"].directory, runs["queued"].directory
        told["queued_record_bytes_identical"] = (full / "record.jsonl").read_bytes() == (queued / "record.jsonl").read_bytes()
        full_arrays = files_of(full / "arrays") if (full / "arrays").is_dir() else {}
        told["queued_arrays_bytes_identical"] = full_arrays == (files_of(queued / "arrays") if (queued / "arrays").is_dir() else {})
        told["array_files"] = len(full_arrays)
    told["timings"] = {mode: {**step_timings(run.host_dir), "episode_s": ((run.summary or {}).get("wall") or {}).get("seconds"), "gpu_wait_s": run.gpu_wait_s}
                       for mode, run in runs.items()}
    told["recorder"] = {mode: dict(stats.get(run.name) or {}) for mode, run in runs.items()}
    told["public_bytes"] = {mode: sum(path.stat().st_size for path in run.directory.rglob("*") if path.is_file()) for mode, run in runs.items()}
    return told


def scoring_files_compared(first: Any, second: Any) -> dict[str, Any]:
    """Each scoring file (:data:`SCORED_FILES`) of two scored runs of one program from one start: whether they differ
    only in readings of the clock (the name of each run read as one word)."""
    files: dict[str, Any] = {}
    for name in SCORED_FILES:
        read = [_json(run.host_dir / name) for run in (first, second)]
        if None in read:
            files[name] = {"differs_only_in_the_clock": False, "missing": [run.name for run, told in zip((first, second), read) if told is None]}
            continue
        a, b = (json.loads(json.dumps(told).replace(run.name, "<run>")) for told, run in zip(read, (first, second)))
        differing = sorted(differing_fields(a, b))
        files[name] = {"differs_only_in_the_clock": all(field.rsplit(".", 1)[-1].rstrip("[]") in CLOCK_FIELDS for field in differing), "differing": differing[:40]}
    return files


# ================================================================================ a looks-only smoke's own helpers
class ClosedDoors:
    """Listeners on free loopback ports that stand at the services' addresses of a smoke without 1.0's services: each
    accepts a connection (all an episode's preflight asks, ``libero_episode.port_answers``) and answers any request with
    503. No model and no GPU: an episode that asked a service would fail there and be counted (``requests``)."""

    def __init__(self, names: tuple[str, ...] = ("sam3", "pyroki", "motion")) -> None:
        self.names = names
        self.servers: dict[str, Any] = {}
        self.threads: list[threading.Thread] = []

    def open(self) -> dict[str, str]:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Door(BaseHTTPRequestHandler):
            def _closed(self) -> None:
                self.server.requests.append(f"{self.command} {self.path}")  # type: ignore[attr-defined]
                body = b'{"error": "no service: a GPU smoke of Friday 1.0 without its services"}'
                self.send_response(503)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_PUT = do_HEAD = do_DELETE = _closed

            def log_message(self, *arguments: Any) -> None:
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def verify_request(self, request: Any, address: Any) -> bool:
                self.connections += 1  # type: ignore[attr-defined]
                return True

        for name in self.names:
            server = Server(("127.0.0.1", 0), Door)
            server.connections, server.requests = 0, []  # type: ignore[attr-defined]
            thread = threading.Thread(target=server.serve_forever, name=f"closed-door-{name}", daemon=True)
            thread.start()
            self.servers[name], self.threads = server, [*self.threads, thread]
        return self.addresses()

    def addresses(self) -> dict[str, str]:
        return {name: f"http://127.0.0.1:{server.server_address[1]}" for name, server in self.servers.items()}

    def told(self) -> dict[str, Any]:
        return {name: {"address": self.addresses()[name], "connections": server.connections, "requests": list(server.requests)} for name, server in self.servers.items()}

    def close(self) -> None:
        for server in self.servers.values():
            server.shutdown()
            server.server_close()


PROCESS_ROW = re.compile(r"^\|\s*(\d+)\s+\S+\s+\S+\s+(\d+)\s+(C|G|C\+G)\s+.*?(\d+)MiB\s*\|\s*$")


def gpu_processes(run: Callable[..., Any] = subprocess.run) -> list[tuple[int, int]] | None:
    """``(pid, MiB)`` of every process on the cards, compute and graphics (an EGL renderer is the latter), from the process
    table ``nvidia-smi`` prints; None when it cannot be read."""
    try:
        told = run(["nvidia-smi"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if told.returncode != 0:
        return None
    return [(int(found.group(2)), int(found.group(4))) for found in map(PROCESS_ROW.match, told.stdout.splitlines()) if found]


def process_tree(root: int, proc: Path = Path("/proc")) -> set[int]:
    """``root`` and its descendants now, read from ``/proc/<pid>/stat``."""
    parents: dict[int, int] = {}
    for entry in proc.iterdir():
        if entry.name.isdigit():
            try:
                fields = (entry / "stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, IndexError, ValueError):
                continue
    found, frontier = {root}, [root]
    while frontier:
        pid = frontier.pop()
        children = [child for child, parent in parents.items() if parent == pid and child not in found]
        found.update(children)
        frontier.extend(children)
    return found


class ChildGpu:
    """``popen`` for :class:`friday_one.episodes.ProcessRunner` that samples, while an episode's process lives, the GPU
    memory of its process tree (read-only: ``nvidia-smi`` and ``/proc``)."""

    def __init__(self, popen: Callable[..., Any] = subprocess.Popen, *, period_s: float = 1.0, processes: Callable[[], list[tuple[int, int]] | None] = gpu_processes,
                 tree: Callable[[int], set[int]] = process_tree) -> None:
        self._popen, self.period_s, self._processes, self._tree = popen, period_s, processes, tree
        self.of: dict[str, dict[str, Any]] = {}

    def __call__(self, command: list[str], **options: Any) -> Any:
        process = self._popen(command, **options)
        name = Path(str(command[-1])).name.removesuffix(".request.json")
        told: dict[str, Any] = {"samples": 0, "matched": 0, "peak_mib": None}
        self.of[name] = told
        threading.Thread(target=self._watch, args=(process, told), name=f"gpu-of-{name}", daemon=True).start()
        return process

    def _watch(self, process: Any, told: dict[str, Any]) -> None:
        while process.poll() is None:
            try:
                rows = self._processes()
            except Exception as error:  # noqa: BLE001 - a reading that failed is said, never the episode's failure
                told["error"] = f"{type(error).__name__}: {error}"[:300]
                rows = None
            if rows is not None:
                pids = self._tree(process.pid)
                mine = [mib for pid, mib in rows if pid in pids]
                told["samples"] += 1
                if mine:
                    told["matched"] += 1
                    told["peak_mib"] = max(told["peak_mib"] or 0, sum(mine))
            time.sleep(self.period_s)

    def reading(self, name: str) -> dict[str, Any]:
        told = dict(self.of.get(name) or {"samples": 0, "matched": 0, "peak_mib": None})
        if not told["matched"]:
            told["note"] = "not read" + ("" if told["samples"] else ": nvidia-smi gave no sample") + ("" if not told["samples"] else ": the process was not in its table")
        return told


# ================================================================================ the smoke
@dataclasses.dataclass
class Step:
    name: str
    ok: bool | None = None
    told: Any = None
    error: str | None = None
    seconds: float | None = None


class DeadlineGate:
    """1.0's gate with a limit to the wait of one episode: past it the episode is not started (``cancelled_before_the_start``)."""

    def __init__(self, gate: Any, max_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.gate, self.max_s, self.clock = gate, max_s, clock

    def wait(self, what: str, *, cancelled: Callable[[], bool] | None = None) -> dict[str, Any]:
        until = self.clock() + self.max_s
        return self.gate.wait(what, cancelled=lambda: self.clock() > until or (cancelled is not None and cancelled()))


class _NoScorer:
    def score(self, run: Any) -> dict[str, Any]:
        return {"commands": [], "version_11": False}


class Smoke:
    """One smoke in ``home/<run>``: its campaign, its guards, its preparation on the CPU, and its run.

    ``stand_in`` (tests only): the stand-in runner and providers of :mod:`friday_one.episodes`, no service, no GPU, no
    scoring; the scripted motion, the three records and their comparison, the gate's absence and the report are real.
    """

    def __init__(self, home: Path, *, task: str = DEFAULT_TASK, gpu: str = "0", stand_in: bool = False, run_name: str | None = None,
                 gate_wait_max_s: float = GATE_WAIT_MAX_S, looks_only: bool = False, no_services: bool = False) -> None:
        from friday_one import config, wiring

        home = Path(home)
        if not stand_in and not (home.resolve() == SMOKE_HOME or SMOKE_HOME in home.resolve().parents):
            raise ValueError(f"a smoke runs below {SMOKE_HOME}")
        self.home, self.task, self.stand_in, self.gate_wait_max_s = home, task, stand_in, gate_wait_max_s
        self.dir = home / (run_name or f"run-{_now()}")
        self.machine = wiring.Machine(gpu=gpu)
        self.campaign = config.Campaign(
            dir=self.dir / "campaign", tree=TREE, tasks=(task,), model="none", effort="none", services=wiring.service_addresses(self.machine), quotas={}, budgets={},
            inline_wait_s=1.0, episode_parallelism=1, login_config=None, seeds={}, name="friday-1-0-gpu-smoke", tag="smoke", pool=task.split("/")[0], rehearsal=True,
            raw={"disk": {"floor_gb": DISK_FLOOR_GB}}, evaluation_version=11,
        )
        self.steps: list[Step] = []
        self.started_services = False
        self.ledgers: dict[str, Any] = {}
        if looks_only and no_services:
            raise ValueError("--looks-only and --no-services are two modes: --no-services runs the looks too")
        self.looks_only, self.no_services = looks_only, no_services
        self.doors: ClosedDoors | None = None
        self.child_gpu: ChildGpu | None = None
        self.gate_held_too_long = False

    # ------------------------------------------------------------------ what it would do
    @property
    def without_services(self) -> bool:
        return self.looks_only or self.no_services

    @property
    def mode(self) -> str:
        return "no_services" if self.no_services else "looks_only" if self.looks_only else "whole"

    @property
    def run_root(self) -> Path:
        return self.campaign.run_root

    @property
    def ledger_campaign_file(self) -> Path:
        return self.campaign.dir / "ledger-campaign.yaml"

    def plan(self) -> dict[str, Any]:
        from friday_one import wiring

        if self.without_services:
            told = {
                "mode": self.mode,
                "run": str(self.dir),
                "task": self.task,
                "services": "none of 1.0's: a listener of the smoke's own process on a free loopback port for each address (accepts a connection, answers any request with 503)",
                "episodes": [f"look {mode} (recorded {RECORD_OF[mode]})" for mode in MODES],
                "not_run": list(NOT_RUN_IN_LOOKS_ONLY),
                "gpu": {"resident_mib": 0, "one_episode_mib_at_most": 9_100, "episodes_at_once": 1, "gate_wait_max_s_per_episode": self.gate_wait_max_s},
                "report": str(self.dir / "report.json"),
            }
            if self.no_services:
                told["episodes"] += [f"motion without perception {mode} (recorded {RECORD_OF[mode]})" for mode in MODES]
                told["program"] = {"session": SESSION_WITHOUT_PERCEPTION, "source": MOTION_PROGRAM_WITHOUT_PERCEPTION}
                told["scoring"] = ("on the CPU: handling (v8, v9, v11) and completion_score on the full, queued and lean motion runs, verdict_of on each "
                                   "handling.v11.json, and the three compared apart from readings of the clock")
                told["not_run"] = list(NOT_RUN_IN_NO_SERVICES)
            return told
        return {
            "run": str(self.dir),
            "task": self.task,
            "services": {name: {"session": session, "port": wiring.PORTS[name]} for name, session in wiring.sessions_of(self.campaign).items()},
            "episodes": [f"look {mode}" for mode in MODES] + [f"scripted motion {mode}" for mode in MODES] + ["registered scene case (development_revision, queued)"]
            + ["the trial's frozen program checked queued (frozen_check)", "the same checked lean (frozen_check)"],
            "scoring": "handling (v8, v9, v11) and completion_score on the full motion run, then verdict_of on handling.v11.json",
            "perception": "look, segment, points (two boxes), measure, ik on frame `start` of the full look",
            "gpu": {"resident_mib": wiring.SET_MIB, "one_episode_mib_at_most": 9_100, "episodes_at_once": 1, "gate_wait_max_s_per_episode": self.gate_wait_max_s},
            "report": str(self.dir / "report.json"),
        }

    def guards(self) -> list[dict[str, Any]]:
        """Each guard of the smoke, with whether it passes now and what was read; starts nothing, writes nothing."""
        from friday_one import wiring

        found: list[dict[str, Any]] = []

        def guard(name: str, ok: bool, told: Any = None) -> None:
            found.append({"guard": name, "ok": bool(ok), "told": told})

        def skipped(name: str, told: Any) -> None:
            found.append({"guard": name, "ok": True, "skipped": SERVICE_GUARDS[name], "told": told})

        guard("task_is_not_one_of_the_five", self.task not in wiring.FIVE_TASKS, self.task)
        try:
            guard("task_has_a_look_only_plan", True, wiring.plan_of_task(self.task))
        except KeyError as error:
            guard("task_has_a_look_only_plan", False, str(error))
        guard("parent_uses_no_gpu", os.environ.get("CUDA_VISIBLE_DEVICES") == "", os.environ.get("CUDA_VISIBLE_DEVICES"))
        guard("libero_config_given", os.environ.get("LIBERO_CONFIG_PATH") == str(self.machine.libero_config), os.environ.get("LIBERO_CONFIG_PATH"))
        guard("run_directory_is_new", not self.dir.exists(), str(self.dir))
        place = next(path for path in (self.home, self.home.parent, Path("/dev/shm")) if path.exists())
        free = shutil.disk_usage(place).free
        guard("scratch_space_at_least_8_gib", free >= 8 * 2**30, round(free / 2**30, 1))
        guard("evaluator_files", all((EVALUATOR / name).is_file() for name in ("handling_reference.v4.json", "motion_reference.json")), str(EVALUATOR))
        guard("episode_environment_installed", self.machine.python_libero.is_file(), str(self.machine.python_libero))
        services = {name: path.is_file() for name, path in self.machine.python_of.items()}
        if self.without_services:
            skipped("environments_of_the_services", services)
            skipped("sam3_weights_in_place", self._weights())
            skipped("services_may_start", None)
            guard("tree_has_both_packages", (TREE / "src" / "friday_agent" / "libero_episode.py").is_file() and (TREE / "src" / "friday_one" / "episodes.py").is_file(), str(TREE))
        else:
            guard("environments_of_the_services", all(services.values()), services)
            weights = self._weights()
            guard("sam3_weights_in_place", weights["ok"], weights)
            guard("tree_has_both_packages", (TREE / "src" / "friday_agent" / "motion_service.py").is_file() and (TREE / "src" / "friday_one" / "episodes.py").is_file(), str(TREE))
            why, read = wiring.start_refusals(self.campaign, self.machine)
            guard("services_may_start", not why, {"refusals": why, **read})
        gate = wiring.real_gate(self.campaign, self.machine)
        readings = gate.readings()
        reasons = wiring.policy_1_0(readings)
        note = "no service is started: the card as it is now" if self.without_services else "once the set is started its 5,680 MiB are taken too"
        guard("an_episode_would_start_now", not reasons, {"reasons": reasons, "readings": dataclasses.asdict(readings), "note": note})
        return found

    def _weights(self) -> dict[str, Any]:
        pins = {}
        for line in (WORKTREE / "deploy" / "pins" / "pins.env").read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                pins[key.strip()] = value.strip().strip('"')
        root = self.machine.hf_home / "hub" / f"models--{pins.get('PIN_SAM3_REPO', '').replace('/', '--')}"
        refs = root / "refs" / "main"
        revision = refs.read_text(encoding="utf-8").strip() if refs.is_file() else None
        snapshot = None if revision is None else root / "snapshots" / revision
        files = {name: snapshot is not None and (snapshot / name).is_file() for name in ("sam3.pt", "config.json")}
        return {"ok": revision is not None and all(files.values()), "revision": revision, "pinned": pins.get("PIN_SAM3_REVISION"), "files": files}

    # ------------------------------------------------------------------ the steps
    def step(self, name: str, work: Callable[[], Any], *, required: bool = True) -> Any:
        began = time.monotonic()
        entry = Step(name)
        self.steps.append(entry)
        try:
            entry.told = work()
            entry.ok = True
            return entry.told
        except Exception as error:  # noqa: BLE001 - recorded; a required step stops the smoke
            entry.ok, entry.error = False, f"{type(error).__name__}: {error}"[:4000]
            entry.told = {"traceback": traceback.format_exc()[-6000:], "notes": list(getattr(error, "notes", ()) or ())[:10]}
            if required:
                raise
            return None
        finally:
            entry.seconds = round(time.monotonic() - began, 3)

    def prepare(self) -> dict[str, Any]:
        """The scratch campaign, on the CPU: directories, ledgers, the evaluator's files, the programs, the placed thing, the case."""
        import yaml

        from friday_agent import FRAMEWORK_VERSION, skill_round
        from friday_agent.campaign import OWN_TERMS_OF, load_campaign
        from friday_agent.ledger import UsageLedger
        from friday_agent.libero_episode import plans, register_motion_reference
        from friday_one import wiring

        for path in (self.campaign.dir, self.run_root / "host_only" / "dev", self.campaign.dir / "placed", self.campaign.dir / "scenes"):
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
        source = {"schema_version": 2, "campaign": "friday-1-0-gpu-smoke", "terms_of": OWN_TERMS_OF, "limits": {"tokens": None, "episodes": EPISODES_LIMIT, "hours": None},
                  "recorded": {"date": time.strftime("%Y-%m-%d", time.gmtime()), "by": "deploy/checks/one_gpu_smoke.py", "sources": ["the coordinator's brief of the GPU smoke of Friday 1.0"]}}
        self.ledger_campaign_file.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
        campaign = load_campaign(self.ledger_campaign_file)
        for name in ("sessions", "episodes"):
            ledger = UsageLedger.open(self.campaign.dir / f"{name}-ledger.jsonl", campaign=campaign)
            ledger.authorize_campaign(by="deploy/checks/one_gpu_smoke.py", note="a scratch campaign of the GPU smoke", checkpoint=("scratch campaign made",), framework_version=FRAMEWORK_VERSION)
            self.ledgers[name] = ledger
        if not self.stand_in:
            shutil.copyfile(EVALUATOR / "handling_reference.v4.json", self.run_root / "host_only" / "handling_reference.v4.json")
            reference = _json(EVALUATOR / "motion_reference.json")
        else:
            reference = {"joint": "cabinet_drawer_joint", "sign": -1, "unit": "m", "epsilon_q": 0.002, "window_steps": 4, "source": "stand-in"}
        register_motion_reference(self.run_root, reference)
        session = self.run_root / "host_only" / "dev" / SESSION
        (session / "actor_out").mkdir(parents=True, exist_ok=True, mode=0o700)
        (session / "actor_out" / "program.py").write_text(MOTION_PROGRAM, encoding="utf-8")
        # A hand-over that names no tools has them from the real documentation of the plan (development.main's rule); the stand-in has no real one.
        (session / "handover.json").write_text(json.dumps({"tool_names": STAND_IN_TOOLS} if self.stand_in else {}), encoding="utf-8")
        if self.no_services:
            plain = self.run_root / "host_only" / "dev" / SESSION_WITHOUT_PERCEPTION
            (plain / "actor_out").mkdir(parents=True, exist_ok=True, mode=0o700)
            (plain / "actor_out" / "program.py").write_text(MOTION_PROGRAM_WITHOUT_PERCEPTION, encoding="utf-8")
            (plain / "handover.json").write_text(json.dumps({"tool_names": STAND_IN_TOOLS} if self.stand_in else {}), encoding="utf-8")
        self.plan_name = wiring.plan_of_task(self.task)
        self.seed = int(plans()[self.plan_name].seed)
        suite, number = self.task.split("/")
        placed: Any = None
        scene_file: Path | None = None
        moved = None
        if not self.stand_in:
            placed, scene_file, moved = self._placed_and_scene(suite, int(number), self.seed)
        wiring.placed_file(self.campaign, self.task).write_text(json.dumps(placed, indent=1), encoding="utf-8")
        situation = {"variation": "the start with one movable thing set 2 cm aside on the table" if moved else "the start as the benchmark sets it",
                     "intent": "the GPU smoke of Friday 1.0: a registered scene case run as a trial", "scene": None if scene_file is None else str(scene_file)}
        skill_round.register_cases(self.run_root / "host_only", CASES_LABEL, situations={"s1": situation}, cases={"c1": {"situation": "s1", "seed": self.seed, "group": "development"}},
                                   by="deploy/checks/one_gpu_smoke.py", note="one case of the GPU smoke")
        return {"plan": self.plan_name, "seed": self.seed, "placed": placed, "scene_file": None if scene_file is None else str(scene_file), "moved": moved,
                "ledgers": {name: str(ledger.path) for name, ledger in self.ledgers.items()}}

    def _placed_and_scene(self, suite: str, number: int, seed: int) -> tuple[Any, Path, Any]:
        """On the CPU scene world of the task: what it places (``deploy/host/sheet.placed_of``) and one saved state with one thing moved."""
        import numpy as np

        for name, value in (("FRIDAY_CAMPAIGN_DIR", str(self.campaign.dir)), ("FRIDAY_CLAUDE_CONFIG_DIR", str(self.campaign.dir / "config")),
                            ("FRIDAY_DEPLOY_DIR", str(WORKTREE / "deploy"))):
            os.environ.setdefault(name, value)  # what deploy/host/places.py reads when sheet.py is imported (this process only)
        host = str(WORKTREE / "deploy" / "host")
        if host not in sys.path:
            sys.path.insert(0, host)
        import sheet  # deploy/host/sheet.py: the framework's own rule of what a task places

        from friday_one.tools_proposer import real_scene_world

        world = real_scene_world({"s": seed}, suite=suite, task_id=number, world_file=WORKTREE / "deploy" / "host" / "scene_world_pool.py")()
        placed = sheet.placed_of(world.w, seed)
        world.restore("s")
        moved = None
        for thing in sorted(world.w.things.values()):
            x, y = world.centre(thing)
            try:
                world.set_on_table(thing, (x + 0.02, y))
                moved = thing
                break
            except Exception:  # noqa: BLE001 - a thing that cannot be set there: the next one, or the start as it is
                world.restore("s")
        world.settle()
        scene_file = self.campaign.dir / "scenes" / "s1.npy"
        np.save(scene_file, np.stack([np.asarray(world.state(), dtype=np.float64)]), allow_pickle=False)
        return placed, scene_file, moved

    def episodes(self) -> Any:
        from friday_one import episodes as E
        from friday_one import wiring
        from friday_one.events import EventLog

        events = EventLog(self.campaign.dir / "events.jsonl")
        if self.stand_in:
            from friday_agent.campaign import load_campaign

            runner = E.StandInRunner(run_root=self.run_root, config_dir=self.campaign.dir / "config", campaign=load_campaign(self.ledger_campaign_file),
                                     ledger=self.ledgers["episodes"], stats_dir=self.campaign.dir / "episodes" / "requests")
            # Today's scoring commands on the CPU when the loop fixture's reference is here (the stand-in's record is scored as a real one is).
            scored = (EVALUATOR / "handling_reference.v4.json").is_file()
            scorer = E.Scorer(python=Path(sys.executable), pythonpath=[TREE / "src"], environment=wiring.cpu_environment(self.machine), reference=EVALUATOR / "handling_reference.v4.json",
                              placed=lambda task: wiring.placed_file(self.campaign, task), evaluation_version=self.campaign.evaluation_version) if scored else _NoScorer()
            return E.Episodes(run_root=self.run_root, host=self.campaign.dir / "episodes", runner=runner, plan_of_task=lambda task: self.plan_name,
                              scorer=scorer, read_verdict=None if scored else (lambda run: E.Verdict(run.valid, None, {})),
                              stops=lambda: E.stops_of_sessions(self.ledgers["sessions"]), on_named=lambda request: events.append("run_named", run=request.name))
        gate = DeadlineGate(wiring.real_gate(self.campaign, self.machine), self.gate_wait_max_s)
        self.child_gpu = ChildGpu()
        return wiring.real_episodes(self.campaign, sessions_ledger=self.ledgers["sessions"], episodes_ledger=self.ledgers["episodes"], events=events,
                                    ledger_campaign_file=self.ledger_campaign_file, machine=self.machine, gate=gate, popen=self.child_gpu)

    def one(self, episodes: Any, request: Any) -> Any:
        """One episode of ``request`` behind the gate, as :class:`Episodes` runs one (its index and the event log say it)."""
        from friday_one.episodes import Start

        return episodes._run(request, Start(self.task, self.seed), klass=f"smoke-{request.kind}")

    def looks(self) -> dict[str, Any]:
        """``--looks-only`` and ``--no-services``: prepare, then the look under full (twice), queued and lean, and their
        comparison; with ``--no-services`` then the program without perception the same way, and the scoring of three of
        its runs. No service of 1.0: closed doors stand at their addresses."""
        from friday_one.episodes import EpisodeRefused, Request

        def each(kind: str, made: Callable[[str], Any]) -> dict[str, Any]:
            runs: dict[str, Any] = {}
            for mode in MODES:
                request = made(mode)
                try:
                    runs[mode] = self.step(f"{kind}_{mode}", lambda request=request: self.one(episodes, request))
                except EpisodeRefused as refused:
                    self.gate_held_too_long = "cancelled_before_the_start" in refused.reasons
                    raise
            return runs

        try:
            self.step("prepare", self.prepare)
            if self.doors is None and not self.stand_in:
                self.doors = ClosedDoors()
                self.campaign = dataclasses.replace(self.campaign, services=self.doors.open())
            episodes = self.episodes()
            looks = each("look", lambda mode: Request(name=f"smoke-look-{mode.replace('_', '-')}", kind="look", purpose="development_collection", plan=self.plan_name,
                                                      seed=self.seed, record=RECORD_OF[mode]))
            self.step("compare_looks", lambda: {**compare_modes(looks, self._recorder_stats()), "per_look": self._per_look(episodes, looks)}, required=False)
            if self.no_services:
                motions = each("motion", lambda mode: Request(name=f"smoke-plain-motion-{mode.replace('_', '-')}", kind="session", purpose="development_practice",
                                                              plan=self.plan_name, seed=self.seed, session=SESSION_WITHOUT_PERCEPTION, record=RECORD_OF[mode]))
                self.step("compare_motions", lambda: {**compare_modes(motions, self._recorder_stats()), "per_episode": self._per_look(episodes, motions)}, required=False)
                self.step("scoring", lambda: self.scorings(episodes, motions), required=False)
        except Exception:  # noqa: BLE001 - a required step failed: the report says which
            pass
        finally:
            if self.doors is not None:
                self.step("closed_doors", self.doors.told, required=False)
                self.doors.close()
        return self.report()

    def scorings(self, episodes: Any, runs: Mapping[str, Any]) -> dict[str, Any]:
        """Today's scoring commands (:meth:`friday_one.episodes.Scorer.commands`, in the scorer's environment, on the
        CPU) on the full, queued and lean run of one program, what each command answered when it refused, ``verdict_of``
        on each ``handling.v11.json``, and the scoring files of each against the full run's apart from the clock."""
        from friday_one import wiring
        from friday_one.episodes import verdict_of

        scorer = episodes.scorer
        if not hasattr(scorer, "commands"):
            return {"skipped": "no evaluator's reference on this host: the stand-in scores nothing", "full_scored": None, "scorings_agree_apart_from_clock": None}
        placed = wiring.placed_file(self.campaign, self.task)
        environment = {**scorer.environment, "PYTHONPATH": os.pathsep.join(str(path) for path in scorer.pythonpath)}
        told: dict[str, Any] = {"placed_file": str(placed), "runs": {}}
        for mode in ("full", "queued", "lean"):
            run = runs[mode]
            commands = []
            for command in scorer.commands(run):
                began = time.monotonic()
                done = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=scorer.timeout_s, check=False)
                commands.append({"command": command[3], "exit": done.returncode, "seconds": round(time.monotonic() - began, 3),
                                 **({"answered": ((done.stderr or "") + (done.stdout or ""))[-3000:]} if done.returncode else {})})
            entry: dict[str, Any] = {"run": run.name, "valid": run.valid, "commands": commands, "accepted": all(item["exit"] == 0 for item in commands),
                                     "version_11": (run.host_dir / "handling.v11.json").is_file()}
            try:
                entry["verdict"] = dataclasses.asdict(verdict_of(run, placed_file=placed, evaluation_version=self.campaign.evaluation_version))
            except Exception as error:  # noqa: BLE001 - said, not forced
                entry["verdict"], entry["verdict_error"] = None, f"{type(error).__name__}: {error}"[:2000]
            told["runs"][mode] = entry
        scored = {mode: entry["accepted"] and entry["verdict"] is not None for mode, entry in told["runs"].items()}
        told["full_scored"] = scored["full"]
        told["not_accepted"] = {mode: told["runs"][mode]["commands"] for mode in ("queued", "lean") if not told["runs"][mode]["accepted"]}
        told["scoring_files"] = {f"full_against_{mode}": scoring_files_compared(runs["full"], runs[mode]) for mode in ("queued", "lean") if scored["full"] and scored[mode]}
        told["same_verdict"] = {f"full_against_{mode}": told["runs"]["full"]["verdict"] == told["runs"][mode]["verdict"] for mode in ("queued", "lean") if scored["full"] and scored[mode]}
        told["scorings_agree_apart_from_clock"] = (None if not all(scored.values()) else
                                                   all(item["differs_only_in_the_clock"] for files in told["scoring_files"].values() for item in files.values())
                                                   and all(told["same_verdict"].values()))
        return told

    def looks_hold(self) -> bool:
        """The four looks are valid, have one final state, and their records agree (:func:`compare_records`, the control
        within the bound); no episode asked a service (a request at a closed door fails the run). With ``--no-services``
        the same of the four runs of the program without perception, its full run scored with a verdict, and its three
        scorings not seen to differ (a refusal of the commands is said in the report, not forced)."""
        steps = {step.name: step for step in self.steps}
        compared = [steps.get("compare_looks")] + ([steps.get("compare_motions")] if self.no_services else [])
        if any(step is None or not step.ok or not step.told["records_agree"] for step in compared):
            return False
        asked = steps.get("closed_doors")
        if asked is not None and (not asked.ok or any(door["requests"] for door in (asked.told or {}).values())):
            return False
        if self.no_services:
            scoring = steps.get("scoring")
            if scoring is None or not scoring.ok:
                return False
            told = scoring.told
            if told.get("skipped") is None and (not told["full_scored"] or told["scorings_agree_apart_from_clock"] is False):
                return False
        return True

    def records_agree(self) -> dict[str, Any]:
        """Every comparison of records this smoke made: whether all agree, and the formal record that follows."""
        steps = {step.name: step for step in self.steps}
        found: dict[str, Any] = {}
        for name in ("compare_looks", "compare_motions"):
            if name in steps:
                found[name] = bool(steps[name].ok and steps[name].told["records_agree"])
        if "curator_lean_against_queued" in steps:
            step = steps["curator_lean_against_queued"]
            found["curator_lean_against_queued"] = bool(step.ok and step.told["records"]["agree"])
        agree = bool(found) and all(found.values())
        return {"by_comparison": found, "records_agree": agree, "formal_record_recommended": "queued" if agree else "full"}

    def _recorder_stats(self) -> dict[str, Any]:
        stats: dict[str, Any] = {}
        for path in sorted((self.campaign.dir / "episodes" / "requests").glob("*.recorder.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    told = json.loads(line)
                    stats[told["run"]] = told
        return stats

    def _per_look(self, episodes: Any, looks: Mapping[str, Any]) -> dict[str, Any]:
        lines = {line["run"]: line for line in episodes.index() if line.get("entry") == "episode"}
        told = {}
        for mode, run in looks.items():
            line = lines.get(run.name) or {}
            process_s = None if line.get("started") is None or line.get("ended") is None else round(line["ended"] - line["started"], 3)
            card = (run.summary or {}).get("gpu")
            told[mode] = {"run": run.name, "process_s": process_s, "gpu_wait_s": run.gpu_wait_s, "episode_s": ((run.summary or {}).get("wall") or {}).get("seconds"),
                          "process_gpu": self.child_gpu.reading(run.name) if self.child_gpu is not None else {"peak_mib": None, "note": "not read: the stand-in runs no process"},
                          "card_during_the_episode": card}
        return told

    def run(self) -> dict[str, Any]:
        from friday_one import wiring
        from friday_one.episodes import Request, Start, verdict_of

        if self.without_services:
            return self.looks()
        try:
            self.step("prepare", self.prepare)
            if not self.stand_in:
                self.started_services = True  # whatever start_services leaves, stop_services ends only 1.0's own sessions
                self.step("start_services", lambda: wiring.start_services(self.campaign, self.machine))
            episodes = self.episodes()
            stats_dir = self.campaign.dir / "episodes" / "requests"
            looks: dict[str, Any] = {}
            motions: dict[str, Any] = {}
            for mode in MODES:
                request = Request(name=f"smoke-look-{mode.replace('_', '-')}", kind="look", purpose="development_collection", plan=self.plan_name, seed=self.seed, record=RECORD_OF[mode])
                looks[mode] = self.step(f"look_{mode}", lambda request=request: self.one(episodes, request))
            for mode in MODES:
                request = Request(name=f"smoke-motion-{mode.replace('_', '-')}", kind="session", purpose="development_practice", plan=self.plan_name, seed=self.seed, session=SESSION,
                                  record=RECORD_OF[mode])
                motions[mode] = self.step(f"motion_{mode}", lambda request=request: self.one(episodes, request))
            stats: dict[str, Any] = {}
            for path in sorted(stats_dir.glob("*.recorder.jsonl")):
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        told = json.loads(line)
                        stats[told["run"]] = told
            self.step("compare_looks", lambda: compare_modes(looks, stats), required=False)
            self.step("compare_motions", lambda: compare_modes(motions, stats), required=False)
            if not self.stand_in:
                placed = wiring.placed_file(self.campaign, self.task)
                self.step("scoring", lambda: episodes.scorer.score(motions["full"]), required=False)
                self.step("verdict_of_v11", lambda: dataclasses.asdict(verdict_of(motions["full"], placed_file=placed, evaluation_version=self.campaign.evaluation_version)), required=False)
            self.step("perception", lambda: self.perception(looks["full"]), required=False)
            bundle = {"session_dir": self.run_root / "host_only" / "dev" / SESSION, "label": None, "bundle_hash": None}
            self.step("scene_case_trial", lambda: self.trial(episodes, bundle, Start(self.task, self.seed, scene=(CASES_LABEL, "c1"))), required=False)
            self.step("curator_lean_against_queued", lambda: self.lean_against_queued(episodes), required=False)
        finally:
            if self.started_services:
                self.step("stop_services", lambda: wiring.stop_services(self.campaign, self.machine), required=False)
            report = self.report()
        return report

    def lean_against_queued(self, episodes: Any) -> dict[str, Any]:
        """The trial's program frozen, then checked from the task's start queued and lean; both scored; what differs."""
        from friday_agent.development import freeze_bundle
        from friday_agent.rehearsal import places
        from friday_one.episodes import Start

        revision = getattr(self, "trial_run", None)
        if revision is None or not revision.valid:
            revision, _ = episodes.formal({"session_dir": self.run_root / "host_only" / "dev" / SESSION, "label": None, "bundle_hash": None},
                                          Start(self.task, self.seed), "development_revision")
        frozen = freeze_bundle(places(self.run_root, self.campaign.dir / "config", self.ledgers["episodes"].path), session=SESSION, episode=revision.name,
                               by="deploy/checks/one_gpu_smoke.py", note="the GPU smoke: the Curator's record, lean against queued")
        bundle = {"label": None, "bundle_hash": frozen["bundle_hash"]}
        runs = {record: episodes.formal(bundle, Start(self.task, self.seed), "frozen_check", record=record) for record in ("queued", "lean")}
        (whole, verdict_whole), (lean, verdict_lean) = runs["queued"], runs["lean"]
        files = scoring_files_compared(whole, lean)
        return {"frozen_from": revision.name, "bundle_hash": frozen["bundle_hash"], "runs": {"queued": whole.name, "lean": lean.name},
                "records": compare_records(whole.directory, lean.directory, second_lean=True),
                "valid": {"queued": whole.valid, "lean": lean.valid}, "verdicts": {"queued": dataclasses.asdict(verdict_whole), "lean": dataclasses.asdict(verdict_lean)},
                "same_verdict": verdict_whole == verdict_lean, "scoring_files": files,
                "public_bytes": {mode: sum(path.stat().st_size for path in run.directory.rglob("*") if path.is_file()) for mode, (run, _) in runs.items()}}

    def trial(self, episodes: Any, bundle: Mapping[str, Any], start: Any) -> dict[str, Any]:
        run, verdict = episodes.formal(bundle, start, "development_revision")
        self.trial_run = run
        summary = run.summary or {}
        plan = summary.get("plan") or {}
        return {"run": run.name, "valid": run.valid, "verdict": dataclasses.asdict(verdict), "gpu_wait_s": run.gpu_wait_s,
                "plan": {key: plan.get(key) for key in ("purpose", "seed", "init_mode", "scene_variant_label")},
                "perturbation": summary.get("perturbation"), "invalid_reasons": summary.get("invalid_reasons")}

    def perception(self, look: Any) -> dict[str, Any]:
        from friday_one.frames import FrameStore
        from friday_one.tools_perception import Perception

        store = FrameStore(self.campaign.dir / "frames.jsonl")
        store.permit(look, look=True)
        if self.stand_in:
            from friday_one.episodes import _StandInPyRoki, _StandInSam3

            perception = Perception(store, segmentation=_StandInSam3(), ik=_StandInPyRoki(), log_path=self.campaign.dir / "perception.jsonl")
        else:
            perception = Perception(store, sam3_url=self.campaign.services["sam3"], pyroki_url=self.campaign.services["pyroki"], log_path=self.campaign.dir / "perception.jsonl")
        camera = store.get("start").observation.cameras["agentview"]
        height, width = camera.rgb.shape[:2]

        def call(tool: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
            try:
                blocks = perception.run(tool, arguments)
            except Exception as error:  # noqa: BLE001 - a refusal or a failure is what this check reports
                return {"ok": False, "error": f"{type(error).__name__}: {getattr(error, 'sentence', error)}"[:2000]}
            text = next((block.get("text") for block in blocks if block.get("type") == "text"), "") or ""
            try:
                fields = json.loads(text)
            except ValueError:
                fields = {"text": text[:2000]}
            return {"ok": True, "images": sum(1 for block in blocks if block.get("type") == "image"), "fields": fields}

        told: dict[str, Any] = {"look": call("look", {"frame": "start"}), "segment": call("segment", {"frame": "start", "camera": "agentview", "text": "table"})}
        half = max(1, min(width, height) // 10)
        first = call("points", {"frame": "start", "camera": "agentview", "box": [width // 2 - half, height // 2 - half, width // 2 + half, height // 2 + half]})
        second = call("points", {"frame": "start", "camera": "agentview", "box": [width // 4 - half, height // 2 - half, width // 4 + half, height // 2 + half]})
        told["points"] = [first, second]
        refs = [(item.get("fields") or {}).get("ref") for item in (first, second)]
        told["measure"] = call("measure", {"a": refs[0], "b": refs[1]}) if all(refs) else {"ok": False, "error": "no two point sets"}
        pose = store.robot_state("start").end_effector_poses["primary"]
        told["ik"] = call("ik", {"frame": "start", "position": [float(value) for value in pose.position], "quaternion_wxyz": [float(value) for value in pose.quaternion_wxyz]})
        return told

    def report(self) -> dict[str, Any]:
        told = {
            "smoke": "friday-1.0 gpu smoke",
            "mode": self.mode,
            "written": _now(),
            "stand_in": self.stand_in,
            "plan": self.plan(),
            "steps": [dataclasses.asdict(step) for step in self.steps],
            "ok": bool(self.steps) and all(step.ok for step in self.steps),
        }
        agreement = self.records_agree()
        told.update(records_agree=agreement["records_agree"], formal_record_recommended=agreement["formal_record_recommended"], records_by_comparison=agreement["by_comparison"],
                    renderer_bound=dict(RENDERER_BOUND))
        told["ok"] = told["ok"] and agreement["records_agree"]
        if self.without_services:
            told.update(not_run=list(NOT_RUN_IN_NO_SERVICES if self.no_services else NOT_RUN_IN_LOOKS_ONLY), skipped_guards=dict(SERVICE_GUARDS), looks_hold=self.looks_hold(),
                        gate_held_too_long=self.gate_held_too_long)
            told["ok"] = told["ok"] and told["looks_hold"]
            steps = {step.name: step for step in self.steps}
            asked = steps.get("closed_doors")
            told["door_requests"] = None if asked is None or not asked.ok else sum(len(door["requests"]) for door in asked.told.values())
            told["per_episode"] = {**({f"look_{mode}": item for mode, item in (steps["compare_looks"].told or {}).get("per_look", {}).items()}
                                      if "compare_looks" in steps and steps["compare_looks"].ok else {}),
                                   **({f"motion_{mode}": item for mode, item in (steps["compare_motions"].told or {}).get("per_episode", {}).items()}
                                      if "compare_motions" in steps and steps["compare_motions"].ok else {})}
            if self.no_services and "scoring" in steps and steps["scoring"].ok:
                scoring = steps["scoring"].told
                told["scoring"] = {key: scoring.get(key) for key in ("full_scored", "scorings_agree_apart_from_clock", "not_accepted", "skipped")}
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "report.json").write_text(json.dumps(told, indent=1, default=str), encoding="utf-8")
        return told


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="the GPU smoke of Friday 1.0")
    parser.add_argument("--check-only", action="store_true", help="say what would be done and whether each guard passes; start nothing, write nothing")
    parser.add_argument("--prepare-only", action="store_true", help="also make the scratch campaign on the CPU; start no service and no episode")
    parser.add_argument("--home", type=Path, default=SMOKE_HOME)
    parser.add_argument("--task", default=DEFAULT_TASK, help=f"<suite>/<number>, not one of the experiment's five (default {DEFAULT_TASK})")
    parser.add_argument("--gpu", default="0")
    parser.add_argument("--gate-wait-max-s", type=float, default=GATE_WAIT_MAX_S, help="the longest one episode waits at the gate before the smoke gives up (and stops the services)")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--looks-only", action="store_true", help="only the look under full (twice), queued and lean, without 1.0's services (see the module's text)")
    modes.add_argument("--no-services", action="store_true", help="the looks, then a motion that asks no service under the four recordings, and its scoring on the CPU; no service of 1.0")
    parser.add_argument("--stand-in", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args(arguments)
    smoke = Smoke(options.home, task=options.task, gpu=options.gpu, stand_in=options.stand_in, gate_wait_max_s=options.gate_wait_max_s, looks_only=options.looks_only,
                  no_services=options.no_services)
    if options.check_only:
        guards = smoke.guards()
        passing = all(item["ok"] for item in guards)
        print(json.dumps({"would": smoke.plan(), "guards": guards, "all_guards_pass": passing}, indent=1, default=str))
        return 0 if passing else 3
    if smoke.without_services:
        guards = None if options.stand_in else smoke.guards()
        if guards is not None and not all(item["ok"] for item in guards):
            print(json.dumps({"mode": smoke.mode, "refused": [item for item in guards if not item["ok"]]}, indent=1, default=str))
            return 3
        report = smoke.run()
        report["guards"] = guards
        (smoke.dir / "report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
        print(json.dumps({"report": str(smoke.dir / "report.json"), "mode": smoke.mode, "ok": report["ok"], "formal_record_recommended": report["formal_record_recommended"],
                          "steps": {step["name"]: step["ok"] for step in report["steps"]}}, indent=1))
        return 0 if report["ok"] else 3 if report["gate_held_too_long"] else 1
    if options.stand_in:
        try:
            report = smoke.run()
        except Exception:  # noqa: BLE001 - a required step failed: the report says which
            report = json.loads((smoke.dir / "report.json").read_text(encoding="utf-8"))
        print(json.dumps({"report": str(smoke.dir / "report.json"), "ok": report["ok"]}, indent=1))
        return 0 if report["ok"] else 1
    guards = smoke.guards()
    passing = all(item["ok"] for item in guards)
    if options.prepare_only:
        prepared = smoke.step("prepare", smoke.prepare, required=False)
        report = smoke.report()
        print(json.dumps({"report": str(smoke.dir / "report.json"), "prepared": prepared, "ok": report["ok"]}, indent=1, default=str))
        return 0 if report["ok"] else 1
    if not passing:
        print(json.dumps({"refused": [item for item in guards if not item["ok"]]}, indent=1, default=str))
        return 3
    try:
        report = smoke.run()
    except Exception:  # noqa: BLE001 - a required step failed: the report says which
        report = json.loads((smoke.dir / "report.json").read_text(encoding="utf-8"))
    print(json.dumps({"report": str(smoke.dir / "report.json"), "ok": report["ok"], "steps": {step["name"]: step["ok"] for step in report["steps"]}}, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
