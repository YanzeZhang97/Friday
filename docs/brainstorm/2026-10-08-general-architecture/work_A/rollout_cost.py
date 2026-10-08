"""Read-only: rollout (check) wall-time distribution from v1 B2 calls.eval.jsonl (CallRecord.rollout.wall, plan_wall).
Also: per-step act() info: hypotheses count (from steps.jsonl actions results is not stored; use agent steps 'blocked' etc.).
Usage: python3 -I rollout_cost.py <outputs/pilot dir>"""
import json, sys, os, statistics as st

def q(v, p):
    v = sorted(v); 
    if not v: return float('nan')
    k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)

root = sys.argv[1]
for run in ("agent_scene1_B2", "agent_scene2_B2"):
    p = os.path.join(root, run, "calls.eval.jsonl")
    walls, ok_walls, nok_walls, plan_walls, checks = [], [], [], [], []
    with open(p) as f:
        for line in f:
            r = json.loads(line)
            ro = r.get("rollout") or {}
            w = ro.get("wall")
            if w is None: continue
            walls.append(w); checks.append(ro.get("n_checks", 0))
            (ok_walls if ro.get("grasp_ok") else nok_walls).append(w)
            plan_walls.append(r.get("plan_wall", 0.0))
    print(run, "n=", len(walls))
    for name, v in (("rollout_wall_all", walls), ("rollout_wall_gok_true", ok_walls), ("rollout_wall_gok_false", nok_walls), ("exec_plan_wall", plan_walls)):
        print(f"  {name:24s} n={len(v):5d} median={q(v,.5):.3f}s p90={q(v,.9):.3f}s p99={q(v,.99):.3f}s max={max(v) if v else float('nan'):.3f}s")
    print(f"  collision checks per rollout median={q(checks,.5):.0f} p90={q(checks,.9):.0f}")
    # hypotheses per act from agent steps
    hyp = []
    sp = os.path.join(root, run, "steps.jsonl")
    with open(sp) as f:
        for line in f:
            r = json.loads(line)
            for a in r.get("actions", []):
                res = a.get("result")
                if isinstance(res, dict) and "acted" in res:
                    pass
            # geometry/blocked info is in r["blocked"]; hypotheses count not logged per act in agent record
    print("  (hypotheses per act not logged in steps.jsonl)")
