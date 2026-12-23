"""What the tasks still to come will take, forecast from the tasks that are closed (G-04): for ``status`` and the operator.

A campaign of ninety tasks runs for weeks beside others, and what ends it early is a ceiling of its own (``budgets.campaign``)
or the disk. :func:`of` reads the records of the closed tasks (wall time, budget tokens, episodes, bytes of the runs'
records, where the runs say them) and gives, for each, the mean and the range of a task, and what the open tasks would take
at the mean and at the most a task took. Against a ceiling that is set it names the task in which it would be reached; for
the disk, how many tasks still fit above the floor when nobody else writes, and in how many hours the floor is reached at the
rate all writers together had lately (:class:`friday_one.episodes.DiskWatch`).

It decides nothing and is told to no role. A forecast from few tasks is one from few tasks: ``closed`` says how many.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import recovery
from friday_one.config import Campaign
from friday_one.events import EventLog
from friday_one.task import task_dir

COUNTED = ("wall_h", "budget_tokens", "episodes", "record_gb")


def taken(campaign: Campaign, k: int, settled_at: float, sizes: Mapping[str, int | None]) -> dict[str, float | None]:
    """What one closed task took. ``record_gb`` is None when a run of the task did not say how large its record is."""
    events = EventLog(task_dir(campaign, k) / "events.jsonl")
    rows, state = events.read(), events.state()
    tokens, episodes, bytes_, told = 0, 0, 0, True
    tokens += sum(int(event.get("budget_tokens") or 0) for event in rows if event.get("kind") in (recovery.TURN_CHARGED, "turn_held"))
    for step in state.steps.values():
        outputs = step.outputs or {}
        if step.kind == "turn":
            usage = outputs.get("usage") or {}
            tokens += sum(int(usage.get(key) or 0) for key in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
        elif step.kind == "episode":
            episodes += step.attempts
            size = sizes.get((outputs.get("run") or {}).get("name"))
            told, bytes_ = told and size is not None, bytes_ + (size or 0)
    return {"wall_h": round((settled_at - float(rows[0]["time"])) / 3_600.0, 3), "budget_tokens": tokens, "episodes": episodes,
            "record_gb": round(bytes_ / 1e9, 3) if told and episodes else None}


def _sizes(campaign: Campaign) -> dict[str, int | None]:
    path = Path(campaign.dir) / "episodes" / "runs.jsonl"
    found: dict[str, int | None] = {}
    if path.is_file():
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("entry") == "episode":
                    found[row["run"]] = row.get("record_bytes")
    return found


def project(tasks: Sequence[Mapping[str, float | None]], still: int) -> dict[str, dict[str, Any]]:
    """For each counted thing: of how many closed tasks it is known, a task's mean, least and most, and the open tasks at the mean and at the most."""
    told = {}
    for name in COUNTED:
        known = [float(task[name]) for task in tasks if task[name] is not None]
        if known:
            mean = sum(known) / len(known)
            told[name] = {"of_tasks": len(known), "a_task": round(mean, 3), "least": min(known), "most": max(known),
                          "still_at_the_mean": round(mean * still, 3), "still_at_the_most": round(max(known) * still, 3)}
    return told


def _reached(ceiling: float | None, used: float, a_task: Mapping[str, Any] | None, closed: int, tasks: int) -> dict[str, Any] | None:
    if ceiling is None:
        return None
    told: dict[str, Any] = {"ceiling": ceiling, "used_by_closed_tasks": round(used, 3), "reached_in_task": None}
    if a_task and a_task["a_task"] > 0:
        first = closed + int(max(0.0, float(ceiling) - used) // a_task["a_task"]) + 1
        told["reached_in_task"] = first if first <= tasks else None
    return told


def of(campaign: Campaign, *, free_gb: float | None = None) -> dict[str, Any]:
    """The forecast of a campaign from its logs as they stand; ``free_gb`` is read from the run root's filesystem when not given."""
    from friday_one.episodes import DiskWatch

    state, sizes = EventLog(campaign.events_path).state(), _sizes(campaign)
    settled = {k: state.steps[f"T{k}:settled"].done_at for k in range(1, len(campaign.tasks) + 1) if state.is_done(f"T{k}:settled")}
    tasks = [taken(campaign, k, float(at), sizes) for k, at in settled.items()]
    still = len(campaign.tasks) - len(tasks)
    each, limits = project(tasks, still), campaign.budgets["campaign"]
    told: dict[str, Any] = {"closed": len(tasks), "still": still, **each}
    ceilings = {name: _reached(limits.get(key), sum(float(task[name] or 0) for task in tasks), each.get(name), len(tasks), len(campaign.tasks))
                for name, key in (("budget_tokens", "tokens"), ("episodes", "episodes"), ("wall_h", "hours"))}
    told["ceilings"] = {name: row for name, row in ceilings.items() if row is not None}
    if free_gb is None and Path(campaign.run_root).is_dir():
        free_gb = shutil.disk_usage(campaign.run_root).free / 1e9
    if free_gb is not None:
        watch, room = DiskWatch(campaign.holds_path), max(0.0, free_gb - campaign.disk_floor_gb)
        rate, record = watch.rate_gb_h(), each.get("record_gb")
        told["disk"] = {"free_gb": round(free_gb, 1), "floor_gb": campaign.disk_floor_gb, "all_writers_gb_h": None if rate is None else round(rate, 2),
                        "hours_to_the_floor_at_that_rate": None if not rate else round(room / rate, 1),
                        "tasks_that_fit_if_nobody_else_writes": None if not record or not record["a_task"] else int(room // record["a_task"]),
                        "enough_for_the_tasks_still_to_come": None if not record else record["still_at_the_mean"] <= room}
    return told
