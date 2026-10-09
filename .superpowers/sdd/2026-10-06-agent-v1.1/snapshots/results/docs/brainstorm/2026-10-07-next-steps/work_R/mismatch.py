import json, collections
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
T = {}
for l in open(f"{base}/transfer_v2/plans.jsonl"):
    r = json.loads(l); T[(r["layout_id"], r["k"], r["plan"])] = r
def acts(s):
    return [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
for run in ["agent_scene1_B2", "agent_scene2_B2"]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    P = {(p["layout_id"], p["k"], p["state_index"], p["plan"]): p for p in map(json.loads, open(f"{base}/{run}/plans.eval.jsonl"))}
    PA = {(p["layout_id"], p["k"], p["state_index"], p["plan"]): p for p in map(json.loads, open(f"{base}/{run}/plans.jsonl"))}
    c = collections.Counter()
    for key, p in P.items():
        a = PA[key]
        c[(f"agent_success={a['success_agent']}", f"eval_success={p['success']}", f"side_effect={p['side_effect_violation']}")] += 1
    print("=====", run, "plan-level agent vs eval")
    for k in sorted(c, key=str): print("  ", k, c[k])
    if run.endswith("scene1_B2"):
        c2 = collections.Counter()
        for s, e in zip(S, E):
            if s["plan"] != "direct": continue
            t = T[(s["layout_id"], s["k"], "direct")]
            a = acts(s); g = None if not a else a[0]["result"].get("grasp_ok_leaders")
            tf = not (t["failure_stage"] == "grasp_plan" and t["failure_call"] == 0)
            if g is True and not tf:
                p = P[(s["layout_id"], s["k"], s["state_index"], "direct")]
                c2[(s["outcome_agent"], f"eval_success={p['success']}", f"side_effect={p['side_effect_violation']}", f"stage={e['failure_stage']}")] += 1
        print("  belief feasible but truly infeasible (direct):")
        for k in sorted(c2, key=str): print("    ", k, c2[k])
