"""Read-only: per-state plan-choice headroom from v1 plans.eval.jsonl (evaluation-only truth; analysis only)."""
import json, sys, os
from collections import defaultdict
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
BANDS = ["blocked", "tight", "near", "free"]
for scene in ["scene2", "scene1"]:
    for arm in ["B0", "B1", "B2"]:
        p = f"{BASE}/agent_{scene}_{arm}/plans.eval.jsonl"
        rows = [json.loads(l) for l in open(p)]
        st = defaultdict(dict)
        band_of = {}
        for r in rows:
            key = (r["layout_id"], r["k"])
            st[key][r["plan"]] = bool(r["success"])
            band_of[key] = r["band"]
        agg = defaultdict(lambda: defaultdict(int))
        for key, d in st.items():
            b = band_of[key]
            a = agg[b]; A = agg["all"]
            for X in (a, A):
                X["n"] += 1
                X["direct"] += d.get("direct", False)
                X["o1"] += d.get("prep_o1", False)
                X["o2"] += d.get("prep_o2", False)
                X["best"] += any(d.values())
                X["direct_fail"] += (not d.get("direct", False))
                X["rescued"] += (not d.get("direct", False)) and (d.get("prep_o1", False) or d.get("prep_o2", False))
                X["mean_plan"] += sum(d.values()) / 3.0
        print(f"== {scene} {arm}: states {len(st)}")
        for b in BANDS + ["all"]:
            a = agg[b]
            if not a["n"]:
                continue
            n = a["n"]
            print(f"  {b:8s} n={n:4d} direct={a['direct']/n:.3f} prep_o1={a['o1']/n:.3f} prep_o2={a['o2']/n:.3f} "
                  f"best-of-3={a['best']/n:.3f}  mean-over-plans={a['mean_plan']/n:.3f}  direct-fail={a['direct_fail']}  rescued-by-a-prep={a['rescued']}")
