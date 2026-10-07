"""Development-gate tables from calls.jsonl / plans.jsonl (protocol Section 9 (a)-(c))."""
from __future__ import annotations
import json
import os
from collections import Counter, defaultdict
import numpy as np


def _load(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def _rate(rows, key="success"):
    n = len(rows)
    return {"n": n, "rate": (float(np.mean([bool(r[key]) for r in rows])) if n else None)}


def gate_tables(out_dir: str) -> dict:
    calls = _load(os.path.join(out_dir, "calls.jsonl"))
    plans = [p for p in _load(os.path.join(out_dir, "plans.jsonl")) if not p.get("invalid")]
    t = {}
    # primitive reliability per object x destination
    by = defaultdict(list)
    for c in calls:
        by[f"{c['obj']}->{c['dest']}"].append(c)
    t["primitive_reliability"] = {k: _rate(v) for k, v in sorted(by.items())}
    # direct success per clearance band (plan level)
    byb = defaultdict(list)
    for p in plans:
        if p["plan"] == "direct":
            byb[p.get("band", "?")].append(p)
    t["band_direct_success"] = {b: _rate(v) for b, v in sorted(byb.items())}
    t["plan_success_by_band"] = {b: {pl: _rate([p for p in plans if p.get("band") == b and p["plan"] == pl]) for pl in ("direct", "prep_o1", "prep_o2")}
                                 for b in sorted({p.get("band", "?") for p in plans})}
    # planner verdict vs executed outcome
    pos_fail = sum(1 for c in calls if c["rollout"].get("all_ok") and not c["success"])
    neg_succ = sum(1 for c in calls if not c["rollout"].get("all_ok") and c["success"])
    agree = sum(1 for c in calls if bool(c["rollout"].get("all_ok")) == bool(c["success"]))
    stage_of_pos_fail = Counter(c["failure_stage"] for c in calls if c["rollout"].get("all_ok") and not c["success"])
    t["R_agreement"] = {"n_calls": len(calls), "agree": agree, "agree_rate": (agree / len(calls) if calls else None),
                        "positive_verdict_exec_failures": pos_fail, "negative_verdict_successes": neg_succ,
                        "positive_verdict_failure_stages": dict(stage_of_pos_fail),
                        "R_negative_rate": (float(np.mean([not c["rollout"].get("all_ok") for c in calls])) if calls else None)}
    # failure stages and cost of failed direct attempts
    t["failure_stage_distribution"] = dict(Counter(c["failure_stage"] for c in calls if not c["success"]))
    fd = defaultdict(list)
    for c in calls:
        if c.get("plan") == "direct" and not c["success"]:
            fd[c["failure_stage"]].append(c)
    t["failed_direct_cost"] = {k: {"n": len(v), "mean_control_steps": float(np.mean([c["control_steps"] for c in v])),
                                   "mean_sim_seconds": float(np.mean([c.get("sim_seconds", c["control_steps"] / 20.0) for c in v]))} for k, v in fd.items()}
    succ = [c for c in calls if c["success"]]
    t["successful_call_cost"] = {"n": len(succ), "mean_control_steps": (float(np.mean([c["control_steps"] for c in succ])) if succ else None)}
    # outcome variance across perturbations and disagreement layouts
    per_layout = defaultdict(lambda: defaultdict(list))
    for p in plans:
        per_layout[p["layout_id"]][p["plan"]].append(bool(p["success"]))
    mixed = {lid: [pl for pl, outs in d.items() if len(set(outs)) > 1] for lid, d in per_layout.items()}
    t["outcome_variance"] = {"layouts_with_mixed_outcomes": {k: v for k, v in mixed.items() if v},
                             "n_layouts": len(per_layout)}
    disagreement = []
    for lid, d in per_layout.items():
        rates = {pl: float(np.mean(outs)) for pl, outs in d.items()}
        if any(pl != "direct" and rates.get("direct", 1.0) < rates[pl] for pl in rates):
            disagreement.append(lid)
    t["disagreement_layouts"] = sorted(disagreement)
    t["n_plans"] = len(plans)
    return t


def write_markdown(t: dict, path: str) -> None:
    L = ["# Development gate report", ""]
    L += ["## Primitive reliability (attempted M calls)", "", "| call | n | success rate |", "|---|---|---|"]
    for k, v in t["primitive_reliability"].items():
        rate = "-" if v["rate"] is None else f"{v['rate']:.2f}"
        L.append(f"| {k} | {v['n']} | {rate} |")
    L += ["", "## Plan success by clearance band", "", "| band | direct | prep_o1 | prep_o2 |", "|---|---|---|---|"]
    for b, d in t["plan_success_by_band"].items():
        L.append(f"| {b} | " + " | ".join(f"{d[pl]['rate']:.2f} (n={d[pl]['n']})" if d[pl]['rate'] is not None else "-" for pl in ("direct", "prep_o1", "prep_o2")) + " |")
    a = t["R_agreement"]
    L += ["", "## Planner rollout R versus executed outcome", "",
          f"- calls: {a['n_calls']}, agreement: {a['agree']} ({a['agree_rate']:.2f})" if a["agree_rate"] is not None else "- no calls",
          f"- positive verdict but execution failed: {a['positive_verdict_exec_failures']} (stages: {a['positive_verdict_failure_stages']})",
          f"- negative verdict but execution succeeded: {a['negative_verdict_successes']}",
          f"- share of negative verdicts: {a['R_negative_rate']}"]
    L += ["", "## Failure stages", "", f"- distribution: {t['failure_stage_distribution']}", f"- failed direct attempts cost: {t['failed_direct_cost']}",
          f"- successful call cost: {t['successful_call_cost']}"]
    L += ["", "## Outcome variance and disagreement", "", f"- layouts with mixed outcomes across perturbations: {t['outcome_variance']}",
          f"- layouts where some preparation beats direct: {t['disagreement_layouts']}", f"- plans evaluated: {t['n_plans']}"]
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")
