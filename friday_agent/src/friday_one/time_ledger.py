"""Where the wall time of a task went: a partition of it that adds up, read from records the Host stamped as it worked.

A report of 1.0 gave a role's model time, the simulator's seconds and the Host's rest, each from a source of its own; they
overlap (a run made inside a call of a turn is in the turn as well) and an episode's seconds hold more than simulation. Here
every instant between a task's opening and its settling belongs to exactly one class of :data:`CLASSES`, so the classes sum
to the wall time, and a saving claimed for one of them can be checked against the sum.

Sources, all with the Host's own clock:

* ``holds.jsonl``: subscription holds, operator pauses, interruptions, services holds;
* ``episodes/runs.jsonl``: a run's request, its grant by the GPU gate, its end;
* the run's ``timing.jsonl``: one line per record row with when the episode handed it over (``a``, ``arrived``) and when it had
  it off its hands (``w``). The episode does that itself, between two steps, so ``[a, w]`` is time in which it stood still for
  its record: with a recorder that writes at once the writing, with a queued one the copy, the wait for room in the queue and,
  at the reset and the end, the wait until everything is written. A faster store can save this and no more; what a queue's
  thread writes while the simulator goes on is not counted here. The gap before a row is what made it: a service's
  answer (``provider_call``), else the simulator and the program;
* ``tools.jsonl``: every call of a role's tools, start and end;
* the task's log: turns, start and end. What is left of a turn outside its calls is the model's (with the client around it).

:func:`partition` is a sweep over the ends of those intervals. Where two kinds of work ran at once (a model that goes on
while its run is in the simulator), the instant goes to the class first in :data:`CLASSES` and the overlap is told apart
(``at_once``): ``busy_s`` holds each class's own seconds whatever else ran, and those do not sum to the wall time.

A service's seconds are what the program waited for it, from the row before to its row. How they divide between perception
and motion is told only as the run's summary allows (calls times the median call), and marked so. Nothing here is written
to the campaign, and arrays are never opened.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .metrics import gate_waits

HOLDS = ("subscription_hold", "operator_pause", "services_hold", "interruption")
CLASSES = (
    *HOLDS, "gpu_wait",
    "episode_storage",  # the episode standing still until a row and its arrays are stored or queued
    "episode_services",  # the program waiting for perception or motion
    "episode_simulator",  # the simulator and the program between two rows
    "episode_setup",  # from the grant to the first row: the process, the scene, the reset
    "episode_close",  # from the last row to the end: scoring, the processes' end
    "episode_unsplit",  # a run without timing records
    "tool_perception", "tool_check", "tool_library", "tool_other",  # calls of a role's tools, outside any run
    "model",  # a turn outside its calls: the model, and the client around it
    "host",  # nothing of the above: assembling, judging, ingesting, linking
)
EXTERNAL = (*HOLDS, "gpu_wait")
INTRINSIC = tuple(name for name in CLASSES if name not in EXTERNAL)
GROUPS = {"model": ("model",), "simulator": ("episode_simulator", "episode_setup", "episode_unsplit"), "services": ("episode_services", "tool_perception"),
          "storage": ("episode_storage",), "host": ("host", "tool_check", "tool_library", "tool_other", "episode_close"), "gpu_wait": ("gpu_wait",), "holds": HOLDS}
PERCEPTION_TOOLS = ("look", "segment", "points", "measure", "ik", "probe", "scene_check")
PERCEPTION_PROVIDERS = ("sam3", "grasp", "contact_graspnet", "molmo")

Interval = tuple[float, float, str]


def _lines(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    told = []
    for line in text.split("\n"):  # a line ends at a newline alone, as the log itself reads
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            told.append(item)
    return told


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


# ------------------------------------------------------------------------------------------------ the sweep
def partition(intervals: Iterable[Interval], begin: float, end: float, *, rest: str = "host") -> dict[str, Any]:
    """The seconds of ``[begin, end]`` by class: exclusive (``elapsed_s``, which sums to ``wall_s``) and each class's own
    (``busy_s``). ``rest`` takes what no interval covers. ``at_once``: seconds in which another class than the one
    counted ran too, by pair."""
    rank = {name: index for index, name in enumerate(CLASSES)}
    marks: dict[float, list[tuple[str, int]]] = defaultdict(list)
    for a, b, name in intervals:
        a, b = max(a, begin), min(b, end)
        if b > a:
            marks[a].append((name, 1))
            marks[b].append((name, -1))
    elapsed: Counter = Counter()
    busy: Counter = Counter()
    pairs: Counter = Counter()
    active: Counter = Counter()
    at = begin
    for when in sorted({begin, end, *marks}):
        if when > at:
            now = sorted((name for name, count in active.items() if count), key=lambda name: rank.get(name, len(rank)))
            first = now[0] if now else rest
            elapsed[first] += when - at
            for name in now or [rest]:
                busy[name] += when - at
            for other in now[1:]:
                pairs[f"{first}+{other}"] += when - at
            at = when
        for name, change in marks.get(when, ()):
            active[name] += change
    return {"wall_s": end - begin, "elapsed_s": {name: elapsed[name] for name in CLASSES if elapsed[name]}, "busy_s": {name: busy[name] for name in CLASSES if busy[name]},
            "at_once_s": dict(pairs)}


def outside(covered: Iterable[tuple[float, float]], begin: float, end: float) -> list[tuple[float, float]]:
    """What of ``[begin, end]`` the intervals leave uncovered."""
    told, at = [], begin
    for a, b in sorted(covered):
        if a > at:
            told.append((at, min(a, end)))
        at = max(at, b)
        if at >= end:
            break
    if at < end:
        told.append((at, end))
    return [(a, b) for a, b in told if b > a]


def grouped(elapsed: Mapping[str, float]) -> dict[str, float]:
    """The classes in the seven groups the commission names (model, Host, simulator, services, storage, GPU wait, holds)."""
    return {group: sum(elapsed.get(name, 0.0) for name in names) for group, names in GROUPS.items()}


# ------------------------------------------------------------------------------------------------ one episode
def of_episode(row: Mapping[str, Any], timing: Sequence[Mapping[str, Any]]) -> list[Interval]:
    """The intervals of one run from its line of ``episodes/runs.jsonl`` and its ``timing.jsonl``."""
    started, ended, wait = _number(row.get("started")), _number(row.get("ended")), _number(row.get("gpu_wait_s"))
    told: list[Interval] = []
    if started is None or ended is None:
        return told
    if wait:
        told.append((started - wait, started, "gpu_wait"))
    rows = [(float(item["arrived"]), float(item["arrived"]) + max(0.0, float(item["w"]) - float(item["a"])), item) for item in timing
            if _number(item.get("arrived")) is not None and _number(item.get("a")) is not None and _number(item.get("w")) is not None]
    if not rows:
        told.append((started, ended, "episode_unsplit"))
        return told
    told.append((started, rows[0][0], "episode_setup"))
    at = rows[0][0]
    for arrived, written, item in rows:
        if arrived > at:
            told.append((at, arrived, "episode_services" if item.get("event") == "provider_call" else "episode_simulator"))
        told.append((max(arrived, at), written, "episode_storage"))
        at = max(at, written)
    told.append((at, ended, "episode_close"))
    return [(a, b, name) for a, b, name in told if b > a]


def services_split(summary: Mapping[str, Any] | None) -> dict[str, float]:
    """Seconds of the run's service calls by provider, as calls times the median call: a summary keeps no sum."""
    calls = ((summary or {}).get("protocol") or {}).get("provider_calls") or {}
    told: Counter = Counter()
    for name, item in calls.items() if isinstance(calls, Mapping) else ():
        count, median = _number(item.get("calls")), _number(item.get("wall_ms_median"))
        if count and median is not None:
            told["perception" if str(name).split(".", 1)[0] in PERCEPTION_PROVIDERS else "motion"] += count * median / 1000.0
    return dict(told)


# ------------------------------------------------------------------------------------------------ one task
def _tool_class(tool: str) -> str:
    if tool in PERCEPTION_TOOLS:
        return "tool_perception"
    if tool == "check":
        return "tool_check"
    return "tool_library" if tool.startswith("lib_") else "tool_other"


def _spans(events: Sequence[Mapping[str, Any]], prefix: str) -> list[tuple[float, float, str]]:
    """Every attempt of the steps whose id starts with ``prefix``: (start, end, id); one still open ends with the log."""
    told, at = [], {}
    for event in events:
        step = str(event.get("step") or "")
        if not step.startswith(prefix):
            continue
        if event.get("kind") == "step_started":
            at[step] = float(event["time"])
        elif event.get("kind") in ("step_done", "step_failed", "step_interrupted") and step in at:
            told.append((at.pop(step), float(event["time"]), step))
    last = float(events[-1]["time"]) if events else 0.0
    return told + [(start, last, step) for step, start in at.items()]


def runs_of(events: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """The runs of a task's log: name to step id."""
    told = {}
    for event in events:
        run = (event.get("outputs") or {}).get("run") if event.get("kind") == "step_done" else None
        if isinstance(run, Mapping) and run.get("name"):
            told[str(run["name"])] = str(event["step"])
    return told


def of_task(directory: Path | str, k: int, *, holds: Sequence[Mapping[str, Any]] | None = None, episodes: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any] | None:
    """The partition of task ``k`` from its first event to its settling (to its last event while it is open), whole and by
    stage (:func:`_stages`). The final verification's runs are made after the last task and belong to the campaign's end,
    not to the task's time: :func:`of_final`."""
    directory = Path(directory)
    events = _lines(directory / "tasks" / f"T{k}" / "events.jsonl")
    if not events:
        return None
    holds = _lines(directory / "holds.jsonl") if holds is None else holds
    if episodes is None:
        episodes = {str(row["run"]): row for row in _lines(directory / "episodes" / "runs.jsonl") if row.get("entry") == "episode" and row.get("run")}
    settle = next((float(event["time"]) for event in events if event.get("kind") == "step_done" and event.get("step") == "machine:settle"), None)
    begin, end = float(events[0]["time"]), settle if settle is not None else float(events[-1]["time"])
    intervals: list[Interval] = [(float(row["start"]), float(row["end"]), str(row["kind"])) for row in holds
                                 if row.get("kind") in HOLDS and _number(row.get("start")) is not None and _number(row.get("end")) is not None]
    intervals += [(a, b, "gpu_wait") for a, b in gate_waits(episodes.values(), begin, end)]  # a run cut short stood there too
    by_service: Counter = Counter()
    without = 0
    names = runs_of(events)
    for name in names:
        row = episodes.get(name)
        if row is None:
            continue
        host = directory / "run-root" / "host_only" / name
        timing = _lines(host / "timing.jsonl")
        without += not timing
        intervals += of_episode(row, timing)
        if settle is None or float(row.get("ended") or 0) <= settle:
            by_service.update(services_split(_json(host / "summary.json")))
    turns = _spans(events, "turn:")
    for role in ("actor", "proposer", "curator"):
        calls = [(float(row["started"]), float(row["ended"]), _tool_class(str(row.get("tool")))) for row in _lines(directory / "tasks" / f"T{k}" / role / "tools.jsonl")
                 if row.get("op") == "call" and _number(row.get("started")) is not None and _number(row.get("ended")) is not None]
        intervals += calls
        for a, b, step in turns:
            if step.split(":")[1] == role:
                intervals += [(x, y, "model") for x, y in outside([(p, q) for p, q, _name in calls], a, b)]
    whole = partition(intervals, begin, end)
    stages: dict[str, Any] = {}
    marks = _stages(events, begin, end)
    for stage in dict.fromkeys(name for _a, _b, name in marks):
        parts = [partition(intervals, a, b) for a, b, name in marks if name == stage]
        elapsed: Counter = Counter()
        for part in parts:
            elapsed.update(part["elapsed_s"])
        stages[stage] = {"wall_s": sum(part["wall_s"] for part in parts), "elapsed_s": {name: elapsed[name] for name in CLASSES if elapsed[name]}, "groups_s": grouped(elapsed)}
    held = sum(whole["elapsed_s"].get(name, 0.0) for name in EXTERNAL)
    estimate = {name: round(value, 3) for name, value in sorted(by_service.items())}
    return {"T": f"T{k}", "begin": begin, "end": end, "settled": settle is not None, **whole, "intrinsic_s": whole["wall_s"] - held, "external_s": held, "groups_s": grouped(whole["elapsed_s"]),
            "by_stage": stages, "service_calls_estimate_s": {**estimate, "how": "calls times the median call of each run's summary; the partition's episode_services is measured"},
            "runs_without_timing": without, "check_s": whole["wall_s"] - sum(whole["elapsed_s"].values())}


def _stages(events: Sequence[Mapping[str, Any]], begin: float, end: float) -> list[tuple[float, float, str]]:
    """The task's time cut at the ends of its stages (the Host's step ids): opening to the first judgement, the run from the
    ordinary start with a late revision, the challenge, the curation, the settling; the stage a log stops in is ``(open)``."""
    done = {str(event["step"]): float(event["time"]) for event in events if event.get("kind") == "step_done"}
    cuts = [("develop", done.get("machine:first_judged")), ("ordinary_and_late", done.get("machine:late")), ("challenge", done.get("machine:challenge")),
            ("curate", done.get("machine:curate")), ("settle", done.get("machine:settle"))]
    told, at = [], begin
    for name, when in cuts:
        if when is None:
            told.append((at, end, f"{name} (open)"))
            return [item for item in told if item[1] > item[0]]
        if when > at:
            told.append((at, min(when, end), name))
            at = when
    return told


def of_final(directory: Path | str, tasks: int) -> dict[str, Any] | None:
    """The final verification of the campaign: from the first final run's request to the last one's end, partitioned the same way."""
    directory = Path(directory)
    episodes = {str(row["run"]): row for row in _lines(directory / "episodes" / "runs.jsonl") if row.get("entry") == "episode" and row.get("run")}
    rows = []
    for k in range(1, tasks + 1):
        for name, step in runs_of(_lines(directory / "tasks" / f"T{k}" / "events.jsonl")).items():
            if step.startswith("run:host:final-") and name in episodes:
                rows.append((name, episodes[name]))
    if not rows:
        return None
    intervals: list[Interval] = []
    for name, row in rows:
        intervals += of_episode(row, _lines(directory / "run-root" / "host_only" / name / "timing.jsonl"))
    begin = min(float(row.get("asked") or row["started"]) for _name, row in rows)
    end = max(float(row["ended"]) for _name, row in rows)
    told = partition(intervals, begin, end)
    return {"runs": len(rows), **told, "groups_s": grouped(told["elapsed_s"])}


WORDS = {"model": "model (and its client)", "simulator": "simulator, its processes and the program", "services": "perception and motion services", "storage": "the runs waiting for their records to be stored",
         "host": "Host (checks, judging, scoring, ingest, linking)", "gpu_wait": "waiting for the GPU", "holds": "holds (usage, operator, services, interruption)"}


def lines(efficiency: Mapping[str, Any]) -> list[str]:
    """The report's table of the time: each task a column, each group a row, the sum the wall time."""
    tasks = [(item["T"], item["times"]["partition"]) for item in efficiency["per_task"] if item.get("opened") and item["times"].get("partition")]
    if not tasks:
        return []
    final = (efficiency["experiment"].get("time_partition") or {}).get("final_verification")
    columns = [*tasks, *([("final verification", final)] if final else [])]

    def cell(value: float, wall: float) -> str:
        return f"{value:.0f} ({100 * value / wall:.0f} %)" if wall else "0"

    told = ["## Where the time went", "", "Every instant of a task's time is in exactly one row; the rows sum to the wall time. Where the model went on while a run was in the simulator, the instant is the run's.", "",
            "| seconds | " + " | ".join(name for name, _one in columns) + " |", "|---|" + "---|" * len(columns)]
    for group, words in WORDS.items():
        told.append(f"| {words} | " + " | ".join(cell(one["groups_s"][group], one["wall_s"]) for _name, one in columns) + " |")
    told.append("| **wall (elapsed)** | " + " | ".join(f"{one['wall_s']:.0f}" for _name, one in columns) + " |")
    told.append("| **intrinsic (without GPU wait and holds)** | " + " | ".join(f"{one['wall_s'] - one['groups_s']['gpu_wait'] - one['groups_s']['holds']:.0f}" for _name, one in columns) + " |")
    for name, one in tasks:
        stages = "; ".join(f"{stage.replace('_', ' ')} {part['wall_s']:.0f} s (" + ", ".join(f"{group} {seconds:.0f}" for group, seconds in part["groups_s"].items() if seconds >= 0.5) + ")"
                           for stage, part in one["by_stage"].items() if part["wall_s"] >= 0.5)
        told += ["", f"{name} by stage: {stages}."]
        if one["runs_without_timing"]:
            told.append(f"{name}: {one['runs_without_timing']} runs carry no timing record; their seconds are under the simulator.")
    return told + [""]
