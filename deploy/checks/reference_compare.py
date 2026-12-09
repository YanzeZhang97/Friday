"""A run of the reference episode against what UIC recorded of it: the task outcome and both quality answers. CPU.

    deploy/friday reference compare RUN

The run is read as the host of a learning cycle reads a run (``friday_agent.cycle_core``): the task outcome is
the benchmark's goal at the end (``evaluation.json``, ``task_success``, of a record that is complete); the two
quality answers are ``friday_agent.quality_feedback.readings`` of the run's evaluation of version 8
(``handling.v8.json``) with the thing the task places. The primary reading of each principle is compared with
the reference; the sensitivity reading, whether the program declared the task done, the number of steps and the
calls of each service are reported beside it and are not part of the verdict. The bundle hash of the run has to
be the reference's: a run of another bundle is no rerun of the reference. Exit status 0 when all compared values
are the reference's.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--bundle", required=True, type=Path, help="the unpacked reference")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--run", required=True)
    options = parser.parse_args()

    from friday_agent import quality_feedback
    from friday_agent.handling import primary_outcome

    reference = json.loads((options.bundle / "reference.json").read_text(encoding="utf-8"))
    expected = json.loads((options.bundle / "expected.json").read_text(encoding="utf-8"))
    placed = json.loads((options.bundle / reference["episode"]["placed_file"]).read_text(encoding="utf-8"))
    host = options.run_root / "host_only" / options.run
    summary = json.loads((host / "summary.json").read_text(encoding="utf-8"))
    evaluation = json.loads((host / "evaluation.json").read_text(encoding="utf-8"))
    handling_file = host / f"handling.v{reference['episode']['evaluation_version']}.json"
    if not handling_file.is_file():
        print(f"FAIL the run is scored: {handling_file} is missing (deploy/friday reference score {options.run})")
        return 1
    handling = json.loads(handling_file.read_text(encoding="utf-8"))
    completion = json.loads((host / "completion.json").read_text(encoding="utf-8")) if (host / "completion.json").is_file() else {}
    valid = not summary["invalid_reasons"]
    goal = evaluation.get("task_success") if evaluation.get("complete") is True else None
    moved = None if placed is None else placed["thing"]
    read = quality_feedback.readings(handling, goal_at_end=bool(goal), moved=moved) if valid and isinstance(goal, bool) else {"primary": {1: None, 2: None}}
    told = primary_outcome(handling, goal_at_end=bool(goal), moved=moved) if moved is not None and isinstance(goal, bool) else {}
    found = {"valid": valid, "task_success": goal, "principle_1": read["primary"][1], "principle_2": read["primary"][2]}
    beside = {
        "principle_2_sensitivity_reading": (read.get("sensitivity") or {}).get(2),
        "declared_done": completion.get("declared_done"),
        "judgement": completion.get("judgement"),
        "final_placement": told.get("final_placement"),
        "handling_verdict": handling.get("verdict"),
        "native_steps": evaluation.get("native_steps"),
        "termination_reason": evaluation.get("termination_reason"),
        "provider_calls": {name: {"calls": item["calls"], "failed": item["failed"]} for name, item in (summary.get("protocol") or {}).get("provider_calls", {}).items()},
        "bundle_hash": summary.get("bundle_hash"),
    }
    print(f"reference {reference['name']}: previous run {expected['previous_run']} (UIC); this run {options.run}")
    if not valid:
        print(f"the run is not valid: {summary['invalid_reasons']}")
    failed = 0
    same = beside["bundle_hash"] == reference["identity"]["bundle_hash"]
    failed += not same
    print(f"{'PASS' if same else 'FAIL'} the run is of the reference's bundle: {beside['bundle_hash']}" + ("" if same else f"   (the reference: {reference['identity']['bundle_hash']})"))
    print(f"{'':6}{'':32} {'this run':>14} {'UIC reference':>14}")
    for key in ("valid", "task_success", "principle_1", "principle_2"):
        same = found[key] == expected["compared"][key]
        failed += not same
        print(f"{'PASS' if same else 'FAIL'}  {key:32} {str(found[key]):>14} {str(expected['compared'][key]):>14}")
    for key in ("principle_2_sensitivity_reading", "declared_done", "judgement", "final_placement", "handling_verdict", "native_steps", "termination_reason"):
        mark = "same " if beside[key] == expected["reported_beside"].get(key) else "OTHER"
        print(f"{mark} {key:32} {str(beside[key]):>14} {str(expected['reported_beside'].get(key)):>14}")
    print("calls of the services (this run / UIC):")
    names = sorted(set(beside["provider_calls"]) | set(expected["reported_beside"].get("provider_calls", {})))
    for name in names:
        here, there = beside["provider_calls"].get(name), expected["reported_beside"].get("provider_calls", {}).get(name)
        print(f"      {name:32} {json.dumps(here):>28} {json.dumps(there):>28}")
    identity = summary.get("identity") or {}
    print("this run:", json.dumps({"started": summary.get("wall", {}).get("started"), "seconds": round(summary.get("wall", {}).get("seconds", 0.0), 1), "rendering": summary.get("rendering"),
                                    "services": summary.get("services"), "packages": identity.get("packages"), "python": identity.get("python")}, default=str))
    print(f"reference compare: {'the task outcome and both quality answers are those of the reference' if not failed else str(failed) + ' compared values differ from the reference'}")
    (host / "reference_compare.json").write_text(json.dumps({"reference": reference["name"], "previous_run": expected["previous_run"], "run": options.run, "compared": found, "expected": expected["compared"],
                                                              "reported_beside": beside, "failed": failed}, indent=1, sort_keys=True, default=str), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
