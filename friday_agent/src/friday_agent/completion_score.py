"""What an episode's monitor said of completion, against the benchmark's criterion. Host-only.

The benchmark's criterion is the simulator's own success predicate, which the
host's record keeps at every native step and at the end. It is not changed
here and no value of it is a monitor's parameter. This module reads the two
records of one episode and tells, each apart from the others:

* whether the task was completed at the end;
* what was declared and when: every ``declare_done`` a monitor asked for, the
  step it asked at, whether the criterion held then, and what became of it
  after the hold (confirmed, withdrawn, interrupted);
* a declaration that was premature (asked for while the criterion did not
  hold), also one that was withdrawn;
* a criterion that held and was not declared by the end (missed), with the
  number of control steps it held undeclared;
* the latency of a declaration that was made while the criterion held: the
  control steps from the step the criterion first held to the request, and to
  the end of the episode;
* how much of a monitor's judging was ``unknown``, and why (coverage);
* how the episode stopped, and how many control steps were sent after the
  criterion first held;
* what a monitor reported as going wrong (``deviation_events``) and what it
  asked for.

Nothing here is public: an actor is told one bit of an episode, one session
later (``development.end_of_episode_summary``).
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows

COMPLETION_FILE = "completion.json"
JUDGEMENTS = {(True, True): "true_done", (True, False): "false_done", (False, True): "missed_done", (False, False): "true_not_done"}


def _held(step: Mapping[str, Any]) -> bool:
    info = step.get("info")
    return bool(step.get("done")) or (isinstance(info, Mapping) and bool(info.get("success")))


def _unknown_reasons(row: Mapping[str, Any]) -> list[str]:
    validity = row.get("validity") or {}
    reasons = [str(reason) for reason in validity.get("reasons", ())]
    return reasons or ["judged_unknown"]  # the monitor was given its inputs and said unknown itself


def score_completion(host_directory: Path | str, public_directory: Path | str, *, write: bool = True) -> dict[str, Any]:
    """Score the completion judgements of one episode and write ``completion.json`` beside the host's record."""
    host_directory = Path(host_directory)
    host = read_rows(host_directory, HOST_RECORD)
    public = read_rows(public_directory, PUBLIC_RECORD)
    settle = next(row for row in public if row["record"] == "reset")["steps_charged_at_reset"]
    held = {row["step"] - settle: _held(row) for row in host if row["record"] == "step" and row["step"] > settle}
    final = next((row for row in reversed(host) if row["record"] == "final"), None)
    end = next((row for row in reversed(public) if row.get("event") == "episode_end"), None)
    last_step = max((row["step_index"] for row in public if row["record"] == "step"), default=0)
    first_held = min((step for step, value in held.items() if value), default=None)

    monitors: dict[str, dict[str, Any]] = {}
    declarations: list[dict[str, Any]] = []
    asked: dict[str, int] = {}
    for row in public:
        if row["record"] == "monitor":
            name, step = row["monitor"], row["step_index"]
            told = monitors.setdefault(
                name,
                {
                    "checks": 0,
                    "goal_status": {"supported": 0, "not_supported": 0, "unknown": 0},
                    "unknown_reasons": {},
                    "supported_while_criterion_did_not_hold": 0,
                    "supported_while_criterion_held": 0,
                    "not_supported_while_criterion_held": 0,
                    "unknown_while_criterion_held": 0,
                    "first_supported_at_public_step": None,
                    "requests": {},
                    "deviation_events": {"checks_with_events": 0, "first_public_step": None, "events": 0},
                },
            )
            status, criterion = row["goal_status"], held.get(step, False)
            told["checks"] += 1
            told["goal_status"][status] += 1
            told["requests"][row["request"]] = told["requests"].get(row["request"], 0) + 1
            if status == "unknown":
                for reason in _unknown_reasons(row):
                    told["unknown_reasons"][reason] = told["unknown_reasons"].get(reason, 0) + 1
                told["unknown_while_criterion_held"] += int(criterion)
            elif status == "supported":
                told["supported_while_criterion_held" if criterion else "supported_while_criterion_did_not_hold"] += 1
                if told["first_supported_at_public_step"] is None:
                    told["first_supported_at_public_step"] = step
            else:
                told["not_supported_while_criterion_held"] += int(criterion)
            events = row.get("deviation_events") or []
            if events:
                reported = told["deviation_events"]
                reported["checks_with_events"] += 1
                reported["events"] += len(events)
                if reported["first_public_step"] is None:
                    reported["first_public_step"] = step
            if row["request"] == "declare_done" and not row.get("forced"):
                asked[name] = step
        elif row.get("event") == "monitor_request" and row.get("request") == "declare_done":
            name = row.get("monitor")
            step = asked.pop(name, row.get("step_index"))
            criterion = held.get(step, False)
            declarations.append(
                {
                    "monitor": name,
                    "asked_at_public_step": step,
                    "criterion_held_when_asked": criterion,
                    "outcome": row.get("outcome"),
                    "hold_steps_sent": row.get("hold_steps_sent"),
                    "premature": not criterion,
                }
            )
    for told in monitors.values():
        told["unknown_share"] = told["goal_status"]["unknown"] / told["checks"]

    # How long a completed task waited for its declaration: from the step the criterion first held to the
    # first declaration that was asked for while it held. A premature declaration has no latency.
    in_time = next((entry for entry in declarations if entry["criterion_held_when_asked"]), None)
    latency = None
    if in_time is not None and first_held is not None:
        latency = {
            "control_steps": in_time["asked_at_public_step"] - first_held,
            "to_the_end_of_the_episode_control_steps": last_step - first_held,
        }
    success = None if final is None else bool(final["task_success"])
    declared = None if end is None else end.get("declaration") == "done"
    missed = first_held is not None and declared is False
    score = {
        "task_success_at_end": success,
        "declared_done": declared,
        "judgement": None if success is None or declared is None else JUDGEMENTS[(declared, success)],
        "criterion_first_held_at_public_step": first_held,
        "criterion_held_control_steps": sum(1 for value in held.values() if value),
        "declarations": declarations,
        "premature_declarations": sum(1 for entry in declarations if entry["premature"]),
        "withdrawn_declarations": sum(1 for entry in declarations if entry["outcome"] == "withdrawn"),
        "declaration_latency": latency,
        "missed": missed,
        "control_steps_criterion_held_undeclared": last_step - first_held if missed else None,
        "stopping": {
            "termination_reason": None if end is None else end.get("termination_reason"),
            "declaration": None if end is None else end.get("declaration"),
            "control_steps": last_step,
            "control_steps_after_criterion_first_held": None if first_held is None else last_step - first_held,
        },
        "monitors": monitors,
    }
    if write:
        path = host_directory / COMPLETION_FILE
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            json.dump(score, stream, indent=1, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return score


def main(arguments: list[str] | None = None) -> int:
    """Score one episode that is on record: ``python -m friday_agent.completion_score HOST PUBLIC``."""
    import argparse

    parser = argparse.ArgumentParser(description="What a monitor said of completion against the benchmark's criterion (host-only)")
    parser.add_argument("host", type=Path)
    parser.add_argument("public", type=Path)
    options = parser.parse_args(arguments)
    print(json.dumps(score_completion(options.host, options.public), indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
