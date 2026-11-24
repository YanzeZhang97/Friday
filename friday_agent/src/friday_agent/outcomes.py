"""The outcomes of runs side by side, for the report of a round. Host-only.

A report tells each of these apart (the user's instructions of 2026-11-14):
whether the task was completed; declarations that were right, premature or
withdrawn; a completion that was not declared; how long a declaration and the
stop came after the completion; how much of the monitor's judging was
``unknown``; what the monitor cancelled; what happened to other objects; and
what the run used.

Nothing about an episode is decided here. A row is put together from what
the host's scorers already wrote beside the host's record (``summary.json``,
``disturbance.v3.json`` or, for a run scored before framework 0.25.0,
``disturbance.v2.json``, ``motion.json``), from the completion score, which is
computed again from the two records so that a run scored before a field was
added carries it, and from the monitor's rows in the public record.

A cancellation is not judged either. For each ``cancel`` a monitor asked for,
the row gives what the monitor reported (the names of its deviation events)
beside what the host measured: the net change of the registered joint over the
control steps just before the request, the step at which the joint had reached
its largest displacement by then, and the events the object evaluation has on
record for another object at or before that step. Whether a cancellation was
warranted is the operator's reading of these, stated with its basis in the
report; it is not a field of the row.

From framework 0.9.0 (the user's instruction of 2026-11-15, items 4 and 7) a
row also tells, apart from everything else: the limits the run had and which
of them it reached (the step budget, a bound of the planner, a pass of a
search stopped by its bound on generator calls, perception requests of a
monitor refused by a request limit), so that a failure of a resource limit is
not read as a failure of a model; and, for a run of a situation that carries
a registered perturbation, whether the host applied it and at which step, so
that what the host did to an object is not read as an effect of the program.

Nothing here is public. A table is written once under its label, beside the
other reports of the host (``host_only/reports/<label>-outcomes.json``): a
later table gets a label of its own.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.completion_score import score_completion
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows
from friday_agent.trajectory import PLANNER_EVENT

CANCEL_WINDOW_STEPS = 10  # the control steps before a cancel over which the registered joint's change is told
OBJECT_LISTS = (
    "toppled",
    "tilted",
    "dropped",
    "drop_unknown",
    "displaced_without_being_carried",
    "moved_with_the_hand_not_lifted",
    "carried_and_not_placed_stably",
    "below_start_height",
    "relocated_and_placed_stably",
)


def _registered_fault(fault: Any) -> str | None:
    """Whether the registered fault of an interface started, read from the `interface_fault` entry of a summary; None without one.

    ``listener_failed`` (framework 0.20.1): the host's listener that told the fault which skill executes raised on at
    least one note, so the fault may have started or ended at other points than registered; it is not read as a fault
    that ran as registered, whatever else its entry says.
    """
    if not isinstance(fault, Mapping):
        return None
    if fault.get("listener_failures"):
        return "listener_failed"
    return "started" if fault.get("started") is not None else "not_started"


def _registered_change(perturbation: Any) -> str | None:
    """Whether the host made the registered change, read from the `perturbation` entry of a summary; None without one."""
    if not isinstance(perturbation, Mapping):
        return None
    if perturbation.get("applied") is not None:
        return "applied"
    return f"failed:{perturbation['error']}" if perturbation.get("error") else "not_applied"


def _json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return None


def cancellations(
    public: Sequence[Mapping[str, Any]],
    motion: Mapping[str, Any] | None,
    disturbance: Mapping[str, Any] | None,
    *,
    window_steps: int = CANCEL_WINDOW_STEPS,
) -> list[dict[str, Any]]:
    """Every cancel a monitor asked for, with what it reported and what the host measured by then."""
    series = (motion or {}).get("series") or {}
    by_step = dict(zip(series.get("public_steps", ()), series.get("displacement", ()), strict=False))
    objects = (disturbance or {}).get("objects") or {}
    found = []
    for row in public:
        if row.get("record") != "monitor" or row.get("request") != "cancel" or row.get("forced"):
            continue
        step = row["step_index"]
        told: dict[str, Any] = {
            "monitor": row.get("monitor"),
            "step": step,
            "goal_status": row.get("goal_status"),
            "reported_events": [str(event.get("event")) if isinstance(event, Mapping) else str(event) for event in row.get("deviation_events") or ()],
            "registered_joint": None,
            "object_events_by_then": None,
        }
        if step in by_step:
            earlier = {s: value for s, value in by_step.items() if s <= step}
            start = max(min(earlier), step - window_steps)
            largest = max(earlier.values())
            told["registered_joint"] = {
                "displacement": by_step[step],
                "change_over_the_steps_before": by_step[step] - by_step[start],
                "steps_before": step - start,
                "largest_displacement_by_then": largest,
                "largest_first_reached_at_step": min(s for s, value in earlier.items() if value == largest),
                "unit": series.get("unit"),
            }
        if disturbance is not None:
            told["object_events_by_then"] = sorted(
                (
                    {"object": name, "event": event, "step": at}
                    for name, entry in objects.items()
                    for event, at in (entry.get("events") or {}).items()
                    if at is not None and at <= step
                ),
                key=lambda entry: (entry["step"], entry["object"], entry["event"]),
            )
        found.append(told)
    return found


def search_told(public_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """What the planner of a skill model did in a run, from the rows of its trace in the public record; None without one.

    The sequences it chose, each executed skill with its binding, how its
    execution ended and how it was judged, the revisions, the counts of
    the search: candidates, generator calls, condition evaluations, solver
    and perception calls while observing and searching, executed skills,
    and the model's own account at the end when it gave one.
    """
    rows = [row["planner"] for row in public_rows if row.get("event") == PLANNER_EVENT and isinstance(row.get("planner"), Mapping)]
    if not rows:
        return None
    start = next((row for row in rows if row.get("kind") == "start"), {})
    end = next((row for row in reversed(rows) if row.get("kind") == "end"), None)
    searches = [row for row in rows if row.get("kind") == "search"]
    starts = {row.get("index"): row for row in rows if row.get("kind") == "step_start"}
    account = next((row for row in reversed(rows) if row.get("kind") == "conclusion"), None)
    return {
        "ordering": start.get("ordering"),
        "ran_to_its_end": end is not None,
        "goal_observed": None if end is None else end.get("goal_observed"),
        "why_it_ended": None if end is None else end.get("why"),
        "plans": [
            None if row.get("chosen") is None else [step["skill"] for step in row["chosen"]["steps"]] for row in searches
        ],
        "estimates": [None if row.get("chosen") is None else row["chosen"].get("estimate") for row in searches],
        "widened": [len(row.get("passes") or ()) > 1 for row in searches],
        "candidates_considered": sum(
            len(told.get("considered") or ()) + (told.get("considered_omitted") or 0) for row in searches for told in row.get("passes") or ()
        ),
        "steps": [
            {
                "skill": row.get("skill"),
                "binding": (starts.get(row.get("index")) or {}).get("binding"),
                "execution": (row.get("execution") or {}).get("status"),
                "reason": (row.get("execution") or {}).get("reason"),
                "effects": {effect["fact"]: effect["verdict"] for effect in row.get("effects") or ()},
                "deviations": [item.get("what") for item in row.get("deviations") or ()],
                "judgement": row.get("judgement"),
            }
            for row in rows
            if row.get("kind") == "step"
        ],
        "revisions": [
            {"after": row.get("after_judgement"), "from": row.get("remainder_of_last_plan"), "to": row.get("new_plan")}
            for row in rows
            if row.get("kind") == "revision"
        ],
        "counters": None if end is None else dict(end.get("counters") or {}),
        # The model's own account at the end of the episode (framework 0.12.0), as its row holds it: what the model
        # said of the complete task, of each requirement and of what it would revise. None when it gave none. It is
        # the model's word, to be read beside the host's evaluation and never in place of it.
        "own_account": None
        if account is None
        else {key: account.get(key) for key in ("task", "requirements", "revision_request", "evidence", "problems", "error")},
    }


def limits_reached(public_rows: Sequence[Mapping[str, Any]], termination_reason: Any, search: Mapping[str, Any] | None) -> dict[str, Any]:
    """Which resource limits a run reached, from its public record. Nothing is judged: each is told as what it is.

    ``step_budget``: the episode ended on its budget of control steps.
    ``planner_bound``: the planner's own words when it ended on a bound (executed skills, revisions).
    ``search_passes_stopped``: passes of a search that stopped on the bound on generator calls, of how many.
    ``monitor_requests_refused``: per feature of a monitor, the perception requests that were not made because
    a request limit was reached (the declaration's own share, or the episode's), with the step of the first.
    """
    passes = [told for row in public_rows if row.get("event") == PLANNER_EVENT and isinstance(row.get("planner"), Mapping) and row["planner"].get("kind") == "search" for told in row["planner"].get("passes") or ()]
    refused: dict[str, dict[str, Any]] = {}
    for row in public_rows:
        source = row.get("source")
        if row.get("event") != "feature" or not isinstance(source, str) or not source.startswith("request_limit"):
            continue
        entry = refused.setdefault(f"{row.get('monitor')}.{row.get('feature')}", {"requests": 0, "first_step": row.get("step_index"), "limit": source})
        entry["requests"] += 1
    why = None if search is None else search.get("why_it_ended")
    return {
        "step_budget": termination_reason == "step_budget",
        "planner_bound": why if isinstance(why, str) and "bound" in why else None,
        "search_passes_stopped": {"stopped": sum(1 for told in passes if told.get("stopped_by") is not None), "passes": len(passes)},
        "monitor_requests_refused": refused,
    }


def outcome_row(host_directory: Path | str, public_directory: Path | str, *, window_steps: int = CANCEL_WINDOW_STEPS) -> dict[str, Any]:
    """What is on record of one run, each thing apart from the others. Nothing is written."""
    host_directory = Path(host_directory)
    summary = _json(host_directory / "summary.json") or {}
    plan, protocol, wall = summary.get("plan") or {}, summary.get("protocol") or {}, summary.get("wall") or {}
    row: dict[str, Any] = {
        "run": host_directory.name,
        "purpose": plan.get("purpose"),
        "seed": plan.get("seed"),
        # A registered situation: a variation of the scene, a perturbation, or both under one label; None: the suite's own.
        "situation": plan.get("scene_variant_label") or plan.get("perturbation_label") or plan.get("interface_fault_label"),
        # Host-only: the registered perturbation of the run, whether the host applied it and what it changed; None: none.
        "perturbation": summary.get("perturbation"),
        # Host-only: "applied", "not_applied" or "failed:<error>" for a run with a registered perturbation (framework
        # 0.11.0); None without one, and for a run of an earlier framework, whose `perturbation` entry says it.
        "registered_change": summary.get("registered_change", _registered_change(summary.get("perturbation"))),
        # Host-only (framework 0.20.0): the registered fault of an interface of the run, at which request and in which
        # skill it started, how many requests it silenced and when it ended; and "started" or "not_started". None: none.
        "interface_fault": summary.get("interface_fault"),
        "registered_fault": _registered_fault(summary.get("interface_fault")),
        # Host-only (framework 0.20.1): on how many notes of the planner the host's own listener raised; None for a run
        # without a listener (and for a run of an earlier framework, which did not count them).
        "host_listener_failures": (summary.get("host_listener") or {}).get("failures") if isinstance(summary.get("host_listener"), Mapping) else None,
        "search_ordering": plan.get("search_ordering"),  # of a skill model; None: a fixed program
        "bundle_hash": summary.get("bundle_hash"),
        "framework_version": ((summary.get("identity") or {}).get("framework") or {}).get("version"),
        "valid": summary.get("valid"),
        "invalid_reasons": list(summary.get("invalid_reasons") or ()),
    }
    if summary.get("started") is not True:
        return row | {"started": False}  # refused before the reset: there is no episode to tell of
    completion = score_completion(host_directory, public_directory, write=False)
    # The newest evaluation of objects the run was scored under: version 3 (framework 0.25.0) where its file is on
    # record, version 2 otherwise. A run scored under version 2 alone is told as it was; the row names the version.
    disturbance = _json(host_directory / "disturbance.v3.json") or _json(host_directory / "disturbance.v2.json")
    motion = _json(host_directory / "motion.json")
    dt = None if disturbance is None else disturbance.get("control_dt_s")

    def seconds(steps: int | None) -> float | None:
        return None if steps is None or dt is None else round(steps * dt, 6)

    declarations = completion["declarations"]
    latency = (completion.get("declaration_latency") or {}).get("control_steps")
    stopping = completion["stopping"]
    after = stopping["control_steps_after_criterion_first_held"]
    row["task"] = {
        "completed_at_end": completion["task_success_at_end"],
        "criterion_first_held_at_step": completion["criterion_first_held_at_public_step"],
    }
    row["declarations"] = {
        "declared_done_at_end": completion["declared_done"],
        "asked": len(declarations),
        "correct": sum(1 for entry in declarations if entry["criterion_held_when_asked"] and entry["outcome"] == "confirmed"),
        "premature": completion["premature_declarations"],
        "withdrawn": completion["withdrawn_declarations"],
        "each": declarations,
        "missed": completion["missed"],
        "steps_completed_and_undeclared": completion["control_steps_criterion_held_undeclared"],
    }
    row["latency"] = {
        "declaration_steps": latency,
        "declaration_s": seconds(latency),
        "stop_steps_after_completion": after,
        "stop_s_after_completion": seconds(after),
    }
    row["stopping"] = {"termination_reason": stopping["termination_reason"], "control_steps": stopping["control_steps"]}
    row["monitors"] = {
        name: {
            "checks": told["checks"],
            "goal_status": told["goal_status"],
            "unknown_share": told["unknown_share"],
            "unknown_reasons": told["unknown_reasons"],
            "unknown_while_criterion_held": told["unknown_while_criterion_held"],
            "supported_while_criterion_did_not_hold": told["supported_while_criterion_did_not_hold"],
            "not_supported_while_criterion_held": told["not_supported_while_criterion_held"],
            "requests": told["requests"],
        }
        for name, told in completion["monitors"].items()
    }
    public_rows = read_rows(public_directory, PUBLIC_RECORD)
    row["cancellations"] = cancellations(public_rows, motion, disturbance, window_steps=window_steps)
    row["search"] = search_told(public_rows)
    row["objects"] = None
    if disturbance is not None:
        row["objects"] = {
            "evaluation_version": disturbance.get("evaluation_version"),
            "verdict": disturbance.get("verdict"),
            "damage": disturbance.get("damage"),
            **{name: list(disturbance.get(name) or ()) for name in OBJECT_LISTS},
            # Whether the hand had let go is read from version 3 on; an earlier version did not evaluate it.
            "in_the_hand_at_the_end": list(disturbance["in_the_hand_at_the_end"]) if "in_the_hand_at_the_end" in disturbance else None,
            "largest_free_descent_m": {
                name: (entry.get("descent") or {}).get("largest_free_descent_m") for name, entry in (disturbance.get("objects") or {}).items()
            },
        }
    row["limits"] = {"step_budget": plan.get("step_budget"), "search_bounds": plan.get("search_bounds")}
    row["limits_reached"] = limits_reached(public_rows, stopping["termination_reason"], row["search"])
    row["registered_joint"] = None
    if motion is not None:
        row["registered_joint"] = {"largest_displacement": motion.get("max_displacement"), "at_end": motion.get("net_displacement")}
    row["resources"] = {
        "wall_s": wall.get("seconds"),
        "native_steps": protocol.get("native_steps"),
        "provider_calls": protocol.get("provider_calls"),
        "gpu_peak_minus_before_mib": (summary.get("gpu") or {}).get("peak_minus_before_mib"),
        "host_cpu_s": (summary.get("resources") or {}).get("host_cpu_s"),
        "llm_calls": summary.get("llm_calls"),
    }
    return row


def outcome_table(run_root: Path | str, runs: Sequence[str], *, label: str, by: str, window_steps: int = CANCEL_WINDOW_STEPS) -> dict[str, Any]:
    """The rows of ``runs`` under ``label``, written once to the host's reports."""
    run_root = Path(run_root)
    if not label or not all(part.isalnum() for part in label.split("-")):
        raise ValueError("a table is labelled by letters, digits and '-'")
    if not runs or len(set(runs)) != len(runs):
        raise ValueError("a table names its runs, each once")
    table = {
        "label": label,
        "written_by": by,
        "time": time.time(),
        "cancel_window_steps": window_steps,
        "runs": {name: outcome_row(run_root / "host_only" / name, run_root / "public" / name, window_steps=window_steps) for name in runs},
    }
    directory = run_root / "host_only" / "reports"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / f"{label}-outcomes.json"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # FileExistsError: a table is written once
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        os.chmod(path, 0o600)
        json.dump(table, stream, indent=1, sort_keys=True, allow_nan=False)
        stream.write("\n")
    return table


def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.outcomes --run-root ROOT --label LABEL --by WHO --runs A,B,C``."""
    import argparse

    parser = argparse.ArgumentParser(description="The outcomes of runs side by side (host-only)")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--label", required=True)
    parser.add_argument("--by", required=True)
    parser.add_argument("--runs", required=True, help="RUN[,RUN...]")
    parser.add_argument("--window-steps", type=int, default=CANCEL_WINDOW_STEPS)
    options = parser.parse_args(arguments)
    runs = [name for name in options.runs.split(",") if name]
    table = outcome_table(options.run_root, runs, label=options.label, by=options.by, window_steps=options.window_steps)
    print(json.dumps(table, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
