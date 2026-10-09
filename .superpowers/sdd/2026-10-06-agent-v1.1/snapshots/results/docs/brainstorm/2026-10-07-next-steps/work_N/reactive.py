"""Read-only: what a reactive fallback (direct; if direct fails with a zero-motion failure, run a prep branch) could reach,
using v1 rows. Approximation: the prep branch's outcome from the same initial state stands in for 'prep after a failed planning attempt'.
Evaluation-only fields are used for analysis only."""
import json
from collections import defaultdict, Counter
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
ZERO_MOTION = {"grasp_plan", None}   # None: no executed attempt (abstain/infeasible) -- reported separately
for scene in ["scene2", "scene1"]:
    for arm in ["B1", "B2"]:
        steps = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/steps.eval.jsonl")]
        plans = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/plans.eval.jsonl")]
        succ = defaultdict(dict); band = {}
        for r in plans:
            succ[(r["layout_id"], r["k"])][r["plan"]] = bool(r["success"]); band[(r["layout_id"], r["k"])] = r["band"]
        # direct step's failure stage (direct plan has exactly one call)
        dstage = {}
        for s in steps:
            if s["plan"] == "direct":
                dstage[(s["layout_id"], s["k"])] = (s.get("failure_stage"), s.get("call_success"), s.get("outcome_agent"))
        stage_count = Counter()
        tot = Counter(); byb = defaultdict(Counter)
        for key, d in succ.items():
            b = band[key]
            st, cs, oa = dstage.get(key, (None, None, None))
            direct_ok = d.get("direct", False)
            if not direct_ok:
                stage_count[(st, oa)] += 1
            zero = (not direct_ok) and (st == "grasp_plan" or oa in ("abstained", "infeasible"))
            nearest_like = d.get("prep_o1", False)  # o1 is not necessarily nearest; report both
            for X in (tot, byb[b]):
                X["n"] += 1
                X["direct"] += direct_ok
                X["react_o1"] += direct_ok or (zero and d.get("prep_o1", False))
                X["react_o2"] += direct_ok or (zero and d.get("prep_o2", False))
                X["react_best"] += direct_ok or (zero and (d.get("prep_o1", False) or d.get("prep_o2", False)))
                X["best3"] += any(d.values())
        print(f"== {scene} {arm}")
        for b in ["blocked", "tight", "near", "free"]:
            X = byb[b]; n = X["n"]
            if n: print(f"  {b:8s} n={n:4d} direct={X['direct']/n:.3f} react->o1={X['react_o1']/n:.3f} react->o2={X['react_o2']/n:.3f} react->right-prep={X['react_best']/n:.3f} best-of-3={X['best3']/n:.3f}")
        n = tot["n"]
        print(f"  all      n={n:4d} direct={tot['direct']/n:.3f} react->o1={tot['react_o1']/n:.3f} react->o2={tot['react_o2']/n:.3f} react->right-prep={tot['react_best']/n:.3f} best-of-3={tot['best3']/n:.3f}")
        print("  direct-failure (stage, agent outcome):", dict(stage_count.most_common(8)))
