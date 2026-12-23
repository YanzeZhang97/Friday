"""One look of a campaign: a look-only reset of a registered development case. Host side; it renders, so it needs the GPU the settings name.

    deploy/friday campaign look PLAN CASES CASE NAME [--launch]

The registered development case under the named plan, with the framework's look-only program and the limits of an episode the campaign
configuration names. Purpose `development_collection`: nothing of any role runs, and no perception or motion service is asked. Without
`--launch` it prints what would be reset and resets nothing. (The operator's look.py of round 40 at UIC, with the places of the campaign.)
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import sys
from pathlib import Path

import places as P

from friday_agent.campaign import load_campaign
from friday_agent.development import episode_limits
from friday_agent.ledger import UsageLedger
from friday_agent.libero_episode import DEFAULT_MOTION_URL, DEFAULT_PYROKI_URL, DEFAULT_SAM3_URL, PlanRefused, plans, run_plan


def main() -> int:
    if len(sys.argv) < 5:
        raise SystemExit("look PLAN CASES CASE NAME [--launch]")
    plan_name, label, case, name = sys.argv[1:5]
    registered = json.loads((P.HOST / "dev" / f"cases-{label}.json").read_text(encoding="utf-8"))
    entry = registered["cases"][case]
    situation = registered["situations"][entry["situation"]]
    if entry["group"] != "development":
        raise SystemExit("a look is a development reset: the case is a development case")
    campaign = load_campaign(P.campaign_file())
    more: dict = {}
    if situation["scene"] is not None:
        path = Path(situation["scene"])
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != situation["scene_sha256"]:
            raise SystemExit("the file of saved starts is not the registered one")
        more = {"scene_variant": path, "scene_variant_sha256": digest, "scene_variant_label": path.stem}
        if path.suffix == ".npy":
            # A file of saved starts is restored by a plan that restores saved states, whatever the mode of the plan the case is run
            # under: the framework's own rule for an episode of such a case (friday_agent.skill_round.case_start).
            more["init_mode"] = "saved"
    plan = dataclasses.replace(plans()[plan_name], seed=entry["seed"], name=name, **episode_limits(campaign), **more)
    ledger = UsageLedger.open(P.LEDGER, campaign=campaign)
    if "--launch" not in sys.argv[5:]:
        print(json.dumps({"look": name, "plan": plan_name, "task": plan.task_name, "instruction": plan.instruction, "init_mode": plan.init_mode, "ledger_round": ledger.development_round,
                          # A look of a campaign of its own is recorded on its ledger and is no episode of its ceiling: it is held to what stops the campaign.
                          "reset_refused_now": list(ledger.campaign_refusal() if ledger.own else ledger.development_reset_refusal()), "launched": False}, indent=1, default=str))
        return 0
    try:
        # Framework 0.55.0: a look asks no service, and the episode it is run as wants the campaign's own three to answer: their addresses are the settings'.
        summary = run_plan(plan, P.ROOT, ledger=ledger, feature_limits=None, sam3_url=os.environ.get("CAP_HARNESS_SAM3_URL", DEFAULT_SAM3_URL),
                           pyroki_url=os.environ.get("FRIDAY_PYROKI_URL", DEFAULT_PYROKI_URL), motion_url=os.environ.get("FRIDAY_MOTION_URL", DEFAULT_MOTION_URL))
    except PlanRefused as refused:
        print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
        return 2
    print(json.dumps({"look": name} | {key: summary.get(key) for key in ("valid", "started", "invalid_reasons", "refused", "notes", "wall", "bundle_hash", "framework_version")}, indent=1, default=str))
    return 0 if summary.get("valid") else 3


if __name__ == "__main__":
    sys.exit(main())
