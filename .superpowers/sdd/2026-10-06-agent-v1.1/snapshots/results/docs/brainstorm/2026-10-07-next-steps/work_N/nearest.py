"""Read-only: reactive fallback with a 'move the nearest neighbour' rule (true pre-poses, evaluation-only; an upper bound for that rule).
Compare with direct, reactive-with-right-prep (oracle neighbour) and best-of-3."""
import json, math
from collections import defaultdict, Counter
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for scene in ["scene2", "scene1"]:
    for arm in ["B1", "B2"]:
        calls = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/calls.eval.jsonl")]
        steps = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/steps.eval.jsonl")]
        plans = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/plans.eval.jsonl")]
        succ = defaultdict(dict); band = {}; tgt = {}
        for r in plans:
            key = (r["layout_id"], r["k"]); succ[key][r["plan"]] = bool(r["success"]); band[key] = r["band"]; tgt[key] = r["target_name"]
        prep_obj = defaultdict(dict); pre = {}
        for r in calls:
            key = (r["layout_id"], r["k"])
            if r["plan"] in ("prep_o1", "prep_o2") and r["call_index"] == 0:
                prep_obj[key][r["plan"]] = r["obj"]
                pre.setdefault(key, r["pre_poses"])
            if r["plan"] == "direct":
                pre.setdefault(key, r["pre_poses"])
        dstage = {}
        for s in steps:
            if s["plan"] == "direct":
                dstage[(s["layout_id"], s["k"])] = (s.get("failure_stage"), s.get("outcome_agent"))
        tot = Counter(); byb = defaultdict(Counter); agree = Counter()
        for key, d in succ.items():
            b = band[key]; t = tgt[key]
            st, oa = dstage.get(key, (None, None))
            direct_ok = d.get("direct", False)
            zero = (not direct_ok) and (st == "grasp_plan" or oa in ("abstained", "infeasible"))
            po = prep_obj.get(key, {})
            P = pre.get(key)
            nearest_plan = None
            if P and len(po) == 2:
                tx, ty = P[t][0][0], P[t][0][1]
                dist = {pl: math.hypot(P[o][0][0] - tx, P[o][0][1] - ty) for pl, o in po.items()}
                nearest_plan = min(dist, key=dist.get)
            r_near = direct_ok or (zero and nearest_plan is not None and d.get(nearest_plan, False))
            r_right = direct_ok or (zero and (d.get("prep_o1", False) or d.get("prep_o2", False)))
            for X in (tot, byb[b]):
                X["n"] += 1; X["direct"] += direct_ok; X["near"] += r_near; X["right"] += r_right; X["best3"] += any(d.values())
            if zero and (d.get("prep_o1", False) != d.get("prep_o2", False)):
                agree["single_helper"] += 1
                agree["nearest_is_helper"] += d.get(nearest_plan, False)
        print(f"== {scene} {arm}")
        for b in ["blocked", "tight", "near", "free"]:
            X = byb[b]; n = X["n"]
            if n: print(f"  {b:8s} n={n:4d} direct={X['direct']/n:.3f} react->nearest={X['near']/n:.3f} react->right={X['right']/n:.3f} best3={X['best3']/n:.3f}")
        n = tot["n"]
        print(f"  all      n={n:4d} direct={tot['direct']/n:.3f} react->nearest={tot['near']/n:.3f} react->right={tot['right']/n:.3f} best3={tot['best3']/n:.3f}")
        print(f"  zero-motion direct failures with exactly one helpful prep: {agree['single_helper']}, nearest is the helper in {agree['nearest_is_helper']}")
