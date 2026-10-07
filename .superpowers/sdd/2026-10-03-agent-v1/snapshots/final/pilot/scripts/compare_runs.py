"""P-e: paired comparison of two runs on the same (layout, k, plan) evaluations.
Usage: pilot/run.sh python scripts/compare_runs.py --a ../outputs/pilot/p_raw --b ../outputs/pilot/p_corr --out ../outputs/pilot/p_corr/compare_raw.json"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd  # noqa: E402
from cap_pilot.methods import load_run, LAMBDAS  # noqa: E402
from cap_pilot.perception_stats import paired_run_diff  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--a", required=True); ap.add_argument("--b", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--splits", default=None); a = ap.parse_args()
    A, B = load_run(a.a), load_run(a.b)
    pa, pb = A.plans, B.plans
    if a.splits:
        test = json.load(open(a.splits))["test"]; pa = pa[pa["parent_id"].isin(test)]; pb = pb[pb["parent_id"].isin(test)]
    res = {"a": a.a, "b": a.b, "n_a": int(len(pa)), "n_b": int(len(pb)), "by_lambda": paired_run_diff(pa, pb, LAMBDAS),
           "success_a": float(pa["success"].mean()), "success_b": float(pb["success"].mean()),
           "sim_seconds_a": float(pa["sim_seconds"].mean()), "sim_seconds_b": float(pb["sim_seconds"].mean()),
           "by_plan": {pl: paired_run_diff(pa[pa["plan"] == pl], pb[pb["plan"] == pl], (0.0,))["0.0"] for pl in sorted(pa["plan"].unique())},
           "by_band": {bd: paired_run_diff(pa[pa["band"] == bd], pb[pb["band"] == bd], (0.0,))["0.0"] for bd in sorted(pa["band"].dropna().unique())}}
    d0 = res["by_lambda"]["0.0"]; res["P-e"] = bool(d0["point"] is not None and d0["ci"][0] > 0.0)
    json.dump(res, open(a.out, "w"), indent=1); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
