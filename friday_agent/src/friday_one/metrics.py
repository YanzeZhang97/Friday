"""The rows of a campaign's metrics, made from its logs and nothing else (design §11).

One row per task that opened, written whole to ``<campaign>/metrics.jsonl`` after every settle and by ``status``:

* outcome: ``resolved_practice_assisted`` (exp5's rule, a first-program version that met the outcome from the
  registered start, reached here with practice runs from that same start: design §15 amendment 7), the practice runs
  used before the accepting verdict, the judgement, the verdict that accepted it, verdicts and revisions; in columns of
  their own and never merged, the figures comparable with exp5: the ordinary-start run (always the first program's first
  valid run; after a late revision, what its retest from that start gave is a field of its own) and the final verification on
  fresh starts. A start's figure (:func:`start_figure`) is ``met`` or ``unsuccessful`` (its first valid run), ``invalid``
  (runs made, none valid) or ``missing`` (no run): an invalid run is evidence of nothing, never ``met`` nor unsuccessful; the challenge's questions and revisions; the library before and after; the monitor thresholds of the
  final program that cite evidence (``shown``) and those ``stated, not shown`` (amendment 2, as the Actor's submission
  event carries them: ``monitor_thresholds``);
* times: the task's wall time; holds (``holds.jsonl``, and the episodes' GPU waits, :func:`gate_waits`) and the intrinsic
  time, the wall time less the union of the holds within the task; time to the first code write (from the Actor's transcripts kept by
  the Host), to the first accepted program, to the first run that met the outcome; model time per role (a turn's wall
  time less the time it waited on the Host's tools);
* counts: episodes by class (look, practice, verdict, ordinary, retest, trial, curator, final; never summed), turns, budget
  tokens (input, cache creation, output) and full tokens per role, withheld tool results (the seal).
"""

from __future__ import annotations

import datetime
import json
import math
import os
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from friday_one.config import Campaign
from friday_one.events import EventLog, fold

ROLES = ("actor", "proposer", "curator")
CODE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    told = []
    for line in path.read_text(encoding="utf-8").split("\n"):  # a line ends at a newline alone, as the log itself reads
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            told.append(item)
    return told


def union_within(intervals: Iterable[tuple[float, float]], start: float, end: float) -> float:
    """Seconds of ``[start, end]`` covered by the union of ``intervals``."""
    clipped = sorted((max(a, start), min(b, end)) for a, b in intervals if b > start and a < end)
    total, current = 0.0, None
    for a, b in clipped:
        if current is None or a > current[1]:
            if current is not None:
                total += current[1] - current[0]
            current = [a, b]
        else:
            current[1] = max(current[1], b)
    if current is not None:
        total += current[1] - current[0]
    return total


def gate_waits(episodes: Iterable[Mapping[str, Any]], start: float = -math.inf, end: float = math.inf) -> list[tuple[float, float]]:
    """The intervals of ``[start, end]`` in which a run of the campaign stood at the GPU gate, from the lines of
    ``episodes/runs.jsonl``. The one reader of these waits. Tasks follow one another: a wait within a task's time held that task up, whatever
    program the run was of. A line's ``task`` is the program's: during a task the Curator and the Host run earlier
    tasks' programs again, and after it the final verification runs its own (until Friday 1.0.1 ``metrics.jsonl`` took a task's
    waits by that name: the first were not taken off its time, the last were counted in ``gpu_wait_s``)."""
    told = []
    for row in episodes:
        started, wait = row.get("started"), row.get("gpu_wait_s")
        if row.get("entry") in (None, "episode") and isinstance(started, (int, float)) and isinstance(wait, (int, float)) and wait > 0:
            a, b = max(float(started) - float(wait), start), min(float(started), end)
            if b > a:
                told.append((a, b))
    return told


def _time_of(stamp: Any) -> float | None:
    if isinstance(stamp, (int, float)):
        return float(stamp)
    if isinstance(stamp, str):
        try:
            return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def first_code_write(conversation_dir: Path) -> float | None:
    """The earliest time a transcript the Host kept of the conversation shows a file tool writing a ``.py`` file."""
    found = None
    for path in sorted((conversation_dir / "host" / "transcripts").glob("**/*.jsonl")) if (conversation_dir / "host" / "transcripts").is_dir() else ():
        for item in _read_jsonl(path):
            content = (item.get("message") or {}).get("content") if isinstance(item.get("message"), Mapping) else None
            for block in content if isinstance(content, list) else ():
                if isinstance(block, Mapping) and block.get("type") == "tool_use" and block.get("name") in CODE_TOOLS:
                    target = str((block.get("input") or {}).get("file_path") or (block.get("input") or {}).get("notebook_path") or "")
                    when = _time_of(item.get("timestamp"))
                    if target.endswith(".py") and when is not None and (found is None or when < found):
                        found = when
    return found


START_FIGURES = ("met", "unsuccessful", "invalid", "missing")


def start_figure(outputs: Iterable[Mapping[str, Any]]) -> str:
    """The figure of one start from its runs in order (the registered rule): ``met`` or ``unsuccessful`` as its first
    valid run gave, ``invalid`` when runs were made and none was valid, ``missing`` when none was made. An invalid run
    is no evidence either way."""
    made = list(outputs)
    first = next((item for item in made if item.get("valid")), None)
    if first is not None:
        return "met" if first.get("met") else "unsuccessful"
    return "invalid" if made else "missing"


def _met_if_valid(item: Mapping[str, Any] | None) -> bool | None:
    return None if item is None or not item.get("valid") else bool(item.get("met"))


def final_of(final: Mapping[str, Any] | None, task: str) -> dict[str, Any] | None:
    """The task's final verification (zero tokens, after the last task): runs from fresh starts met, and the two others
    (``registered_met``, ``ordinary_met``: None when that start's run was not valid or not made)."""
    told = next((item for item in (final or {}).get("tasks") or () if item.get("task") == task), None)
    if told is None or not told.get("verified"):
        return None if told is None else {"verified": None, "why": told.get("why")}
    runs = told["verified"]
    fresh = [item for item in runs if str(item.get("start")).startswith("fresh-")]
    by = {item["start"]: item for item in runs}
    return {"fresh_met": sum(1 for item in fresh if _met_if_valid(item)), "fresh_valid": sum(1 for item in fresh if item.get("valid")), "fresh": len(fresh),
            "registered_met": _met_if_valid(by.get("registered")), "ordinary_met": _met_if_valid(by.get("ordinary"))}


def final_figures(final: Mapping[str, Any] | None, task: str) -> dict[str, str] | None:
    """:func:`start_figure` of the final verification's registered and ordinary starts (its record keeps one outcome per start)."""
    told = next((item for item in (final or {}).get("tasks") or () if item.get("task") == task), None)
    if told is None or not told.get("verified"):
        return None
    return {label: start_figure([item for item in told["verified"] if item.get("start") == label]) for label in ("registered", "ordinary")}


def thresholds_of(events: list[dict[str, Any]], bundle_hash: str | None) -> dict[str, Any] | None:
    """``{shown, stated_not_shown}`` of the final program's monitor, from its submission event; None when not on record."""
    for event in reversed(events):
        if event.get("kind") == "actor_submission" and isinstance(event.get("monitor_thresholds"), Mapping) and (bundle_hash is None or event.get("bundle_hash") in (None, bundle_hash)):
            told = event["monitor_thresholds"]
            return {"shown": told.get("shown"), "stated_not_shown": told.get("stated_not_shown")}
    return None


def task_row(campaign: Campaign, k: int, *, holds: list[dict[str, Any]], gpu: list[dict[str, Any]], settled: Mapping[str, Any] | None,
             final: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    place = campaign.dir / "tasks" / f"T{k}"
    events = _read_jsonl(place / "events.jsonl")
    if not events:
        return None
    state = fold(events)
    task = campaign.tasks[k - 1]
    begin = float(events[0]["time"])
    settle = state.steps.get("machine:settle")
    end = float(settle.done_at) if settle is not None and settle.done_at is not None else float(events[-1]["time"])
    runs = [(sid, outputs) for sid, outputs in state.done_with("run:")]
    look = state.outputs("machine:look")
    first = state.outputs("machine:first_judged") or {}

    def count(predicate: Any) -> int:
        return sum(1 for sid, o in runs if predicate(sid.split(":"), o))

    by_class = {
        "look": 1 if look else 0,
        "practice": count(lambda part, o: part[1] == "actor" and not o.get("formal")),
        "verdict": count(lambda part, o: part[1] == "actor" and o.get("formal")),
        "ordinary": count(lambda part, o: part[1] == "host" and part[2] == "ordinary"),
        "retest": count(lambda part, o: part[1] == "host" and re.fullmatch(r"(challenge|late)-\d+", part[2]) is not None),
        "trial": count(lambda part, o: part[1] == "proposer"),
        "curator": count(lambda part, o: part[1] == "curator"),
        "final": count(lambda part, o: part[1] == "host" and part[2].startswith("final-")),
        **({"final_control": n} if (n := count(lambda part, o: part[1] == "host" and part[2].startswith("control-"))) else {}),
        "invalid": count(lambda part, o: not o.get("valid")),
        "interrupted": sum(1 for sid, step in state.steps.items() if step.kind == "episode" and step.interruptions),
    }
    verdicts = [(state.steps[sid], o) for sid, o in runs if sid.startswith("run:actor:") and o.get("formal") and o.get("counted")]
    accepted = next((step.done_at for step, o in verdicts if o.get("judgement") == "frozen"), None)
    success = next((step.done_at for step, o in verdicts if o.get("met")), None)
    ordinary = [o for sid, o in runs if sid.startswith("run:host:ordinary:")]
    first_ordinary = next((o for o in ordinary if o.get("valid")), ordinary[-1] if ordinary else None)  # the first program's, never a later version's
    late = state.outputs("machine:late")
    turns: dict[str, dict[str, Any]] = {role: {"turns": 0, "budget_tokens": 0, "full_tokens": 0, "model_s": 0.0, "interrupted": 0} for role in ROLES}
    for step in state.steps.values():
        if step.kind != "turn":
            continue
        role = step.inputs.get("role")
        if role not in turns:
            continue
        turns[role]["turns"] += step.attempts
        turns[role]["interrupted"] += len(step.interruptions)
        usage = (step.outputs or {}).get("usage") or {}
        budget = sum(int(usage.get(key) or 0) for key in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
        turns[role]["budget_tokens"] += budget
        turns[role]["full_tokens"] += budget + int(usage.get("cache_read_input_tokens") or 0)
        wall, external = (step.outputs or {}).get("wall_s"), (step.outputs or {}).get("external_s")
        if isinstance(wall, (int, float)):
            turns[role]["model_s"] += max(0.0, float(wall) - float(external or 0))
    intervals = [(float(item["start"]), float(item["end"])) for item in holds if item.get("start") is not None and item.get("end") is not None]
    waits = gate_waits(gpu, begin, end)
    held = union_within([*intervals, *waits], begin, end)
    code = first_code_write(place / "actor")
    kinds = [event.get("kind") for event in events]
    return {
        "task": task, "T": f"T{k}", "instruction": campaign.instruction(task), "settled": settle is not None and settle.state == "done",
        "resolved_practice_assisted": None if settled is None else bool(settled.get("resolved")), "judgement": first.get("judgement"),
        # Track U: the row of an unresolved task of which a program was kept says so, and its figures below are that program's.
        **({"development": "unresolved", "program": "kept" if settled.get("kept_program") else "none", "kept_rule": settled.get("kept_rule")} if settled is not None and "kept_program" in settled else {}),
        "practice_runs_before_accepting_verdict": first.get("practice_runs_before_accepting_verdict"),
        "accepted_at_verdict": first.get("accepted_at_verdict"), "verdicts": first.get("verdicts"), "revisions": first.get("revisions"),
        "practice_runs_before_first_verdict": first.get("practice_runs_before_first_verdict"),
        "ordinary_start": None if first_ordinary is None else {"valid": first_ordinary.get("valid"), "met": _met_if_valid(first_ordinary)},
        "ordinary_figure": start_figure(ordinary),
        "late_revision": None if not late or not late.get("counterexample") else {
            "counterexample": late.get("counterexample"), "made": late.get("revision") is not None, "taken": bool(late.get("taken")),
            "ordinary_start_after": late.get("ordinary_after")},
        "final_verification": final_of(final, task), "final_figures": final_figures(final, task),
        "monitor_thresholds": thresholds_of(events, None if settled is None else settled.get("final_bundle_hash")),
        # keyed, never counted by event: a restart may write an event of a step again (questions by name, revisions and retests by key)
        "challenge": {"questions": len({event.get("question") for event in events if event.get("kind") == "proposer_question"}),
                      "revisions": len({event.get("key") for event in events if event.get("kind") == "challenge_revision"}),
                      # a counterexample's retest apart from a protected start's (``start_kind``: registered, ordinary, late; d741174)
                      "retests": len({event.get("key") for event in events if event.get("kind") == "retest_read" and not event.get("start_kind")}),
                      "protected_retests": len({event.get("key") for event in events if event.get("kind") == "retest_read" and event.get("start_kind")})},
        "library": None if settled is None else {"before": settled.get("previous"), "after": settled.get("library"), "changed": settled.get("changed")},
        "wall_s": end - begin, "held_s": held, "intrinsic_s": end - begin - held,
        "to_first_code_write_s": None if code is None else code - begin, "to_first_accepted_s": None if accepted is None else float(accepted) - begin,
        "to_first_success_s": None if success is None else float(success) - begin,
        "gpu_wait_s": union_within(waits, begin, end), "episodes": by_class, "roles": turns, "seal_hits": kinds.count("seal_hit"),
    }


def rows(campaign: Campaign) -> list[dict[str, Any]]:
    holds = _read_jsonl(campaign.holds_path)
    gpu = _read_jsonl(campaign.dir / "episodes" / "runs.jsonl")
    state = EventLog(campaign.events_path).state()
    told = []
    for k in range(1, len(campaign.tasks) + 1):
        row = task_row(campaign, k, holds=holds, gpu=gpu, settled=state.outputs(f"T{k}:settled"), final=state.outputs("F:done"))
        if row is not None:
            told.append(row)
    final = state.outputs("F:done")
    if final is not None:
        told.append({"final_verification": final})
    return told


def write(campaign: Campaign) -> Path:
    """``metrics.jsonl``, made whole from the logs and replaced at once."""
    target = campaign.metrics_path
    temporary = target.with_name(f".{target.name}.{os.getpid()}")
    temporary.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows(campaign)), encoding="utf-8")
    os.replace(temporary, target)
    return target
