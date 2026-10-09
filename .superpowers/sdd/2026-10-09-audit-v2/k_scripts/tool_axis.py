"""Read-only tool-axis test of the body/tool split (round 2, role N).
Per arm (B0 text grounding one-shot, B1 hybrid one-shot, B2 agent): direct-plan steps whose target was on its own body before acting
(evaluation-only label, used to remove identity errors), first executed Act. Agent-visible: grasp_ok_leaders (planner verdict on the
arm's own belief). Evaluation-only: first-attempt call success (calls.eval), truth-geometry direct success (transfer_v2, scene 1 only).
Prediction if the split holds: the post-pass residual P(success | verdict ok) is the same across arms (body); the verdict's error rates
differ across arms (body x tool)."""
import json, os
from collections import defaultdict
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
truth = {}
for l in open(f"{BASE}/transfer_v2/plans.jsonl"):
    p = json.loads(l); truth[(p["layout_id"], p["k"], p["plan"])] = bool(p["success"])
def load(p):
    return [json.loads(l) for l in open(p)]
for scene in ["scene1", "scene2"]:
    print(f"== {scene}")
    for arm in ["B0", "B1", "B2"]:
        d = f"{BASE}/agent11_{scene}_{arm}"
        vis = {(r["layout_id"], r["k"], r["plan"], r["call_index"]): r for r in load(f"{d}/steps.jsonl")}
        ev = load(f"{d}/steps.eval.jsonl")
        calls = defaultdict(list)
        for c in load(f"{d}/calls.eval.jsonl"):
            calls[(c["layout_id"], c["k"], c["plan"], c["call_index"])].append(c)
        C = defaultdict(int)
        for r in ev:
            if r["plan"] != "direct" or not r.get("attempts") or not r.get("target_right_before_act"):
                continue
            key = (r["layout_id"], r["k"], r["plan"], r["call_index"])
            v = vis.get(key); cs = calls.get(key)
            if v is None or not cs:
                continue
            acts = [a for a in v.get("actions", []) if a.get("routine") in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and "grasp_ok_leaders" in a["result"]]
            if not acts:
                continue
            gok = bool(acts[0]["result"]["grasp_ok_leaders"])
            first = sorted(cs, key=lambda c: str(c.get("attempt")))[0]
            ok = bool(first["success"])
            C["n"] += 1
            if gok:
                C["pass"] += 1; C["pass_ok"] += ok
            else:
                C["rej"] += 1; C["rej_ok"] += ok
            if scene == "scene1":
                t = truth.get((r["layout_id"], r["k"], "direct"))
                if t is not None:
                    if gok:
                        C["pass_t"] += 1; C["pass_truth_infeasible"] += (not t)
                    else:
                        C["rej_t"] += 1; C["rej_truth_feasible"] += t
        n = C["n"]
        line = (f"  {arm}: right-target direct acts n={n}  verdict reject rate={C['rej']/n:.3f} ({C['rej']})  "
                f"success|reject={C['rej_ok']}/{C['rej']}  residual success|pass={C['pass_ok']}/{C['pass']}={C['pass_ok']/C['pass']:.3f}")
        if scene == "scene1" and C["rej_t"]:
            line += (f"\n       vs truth geometry: false-reject {C['rej_truth_feasible']}/{C['rej_t']}={C['rej_truth_feasible']/C['rej_t']:.2f}"
                     f"   pass but truth-infeasible {C['pass_truth_infeasible']}/{C['pass_t']}={C['pass_truth_infeasible']/C['pass_t']:.3f}")
        print(line)
