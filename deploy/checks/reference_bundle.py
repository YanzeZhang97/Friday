"""The reference episode, without running it: its plan and the hash of the bundle it would run under. CPU.

    deploy/friday reference plan          (this file, through the launcher)

It builds the plan of the development episode the reference names, exactly as ``friday_agent.development``
builds it for ``episode`` (the same functions in the same order; framework 0.46.1), and computes the bundle
hash that plan would run under (``development.bundle_hash_of_plan``: the program assembled with its library,
the monitor, the tools, the code of the framework and the code of ASPIRE). Nothing is reset, no service is
asked and nothing is entered in a ledger. The hash is compared with the one the reference records for the run
at UIC: equal hashes mean that this checkout, this ASPIRE and these environments would run the same bundle.

Reads ``reference.json`` of the unpacked reference (see deploy/README.md, "The reference episode") and the
run root made from it. Exit status 0 when every comparison holds.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--reference", required=True, type=Path, help="reference.json of the unpacked reference")
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path, help="a ledger file; it is not opened here, only named")
    parser.add_argument("--name", default="reference-plan")
    options = parser.parse_args()
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    episode = reference["episode"]

    from friday_agent import development
    from friday_agent.campaign import load_campaign
    from friday_agent.libero_episode import environment_identity, upstream_refusals

    campaign = load_campaign(Path(development.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    where = development.places(options.run_root, options.config_dir, options.ledger)
    seed_plan = dataclasses.replace(development.plans()[episode["plan"]], **development.episode_limits(campaign))
    seed_plan = dataclasses.replace(seed_plan, **development.execution_fields(campaign, policy=None, backend=None, execution=None))
    bounds = development.Bounds.from_mapping(campaign["skill_search"]["bounds"])
    plan = development.revision_plan(
        where,
        session=episode["session"],
        name=options.name,
        seed_plan=seed_plan,
        seed=None,
        case=(episode["cases"], episode["case"]),
        ordering=episode["ordering"],
        bounds=bounds,
    )
    described = plan.describe()
    identity = environment_identity()
    found = {
        "bundle_hash": development.bundle_hash_of_plan(plan),
        "program_sha256": described["program_sha256"],
        "monitor_source_sha256": described["monitor_source_sha256"],
        "monitor_spec_sha256": described["monitor_spec_sha256"],
        "skill_model_sha256": described["skill_model_sha256"],
        "seed": described["seed"],
        "init_mode": described["init_mode"],
        "suite": described["suite"],
        "task_id": described["task_id"],
        "task_name": described["task_name"],
        "purpose": described["purpose"],
        "framework_version": identity["framework"]["version"],
        "framework_code_hash": identity["framework"]["code_hash"],
        "upstream_code_hash": identity["upstream_code"]["code_hash"],
        "upstream_head": identity["upstream"]["head"],
        "upstream_diff_sha256": identity["upstream"]["diff_sha256"],
    }
    expected = reference["identity"]
    rows = [(key, found.get(key), expected.get(key)) for key in sorted(expected)]
    failed = 0
    for key, got, wanted in rows:
        same = got == wanted
        failed += not same
        print(f"{'PASS' if same else 'FAIL'} {key}: {got}" + ("" if same else f"   (the reference says {wanted})"))
    refusals = upstream_refusals(identity)
    print(f"{'PASS' if not refusals else 'FAIL'} the checkout of ASPIRE is the pinned one" + (f": {refusals}" if refusals else ""))
    failed += bool(refusals)
    print(json.dumps({"reference": reference["name"], "plan": {key: described[key] for key in ("name", "note", "step_budget", "wall_clock_s", "motion_backend")}, "failed": failed}, indent=1, default=str))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
