"""Attribution check (eval-only diagnostic): agent's belief-world grasp verdict on the direct target call vs the known-geometry
outcome of the same state in H1's transfer_v2 (executor M-v2; grasp planning unchanged in M-v3/M-v4)."""
import json, collections
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
T = {}
for l in open(f"{base}/transfer_v2/plans.jsonl"):
    r = json.loads(l); T[(r["layout_id"], r["k"], r["plan"])] = r
def acts(s):
    return [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
for run in ["agent_scene1_B2", "agent_scene1_B1", "agent_scene1_B0"]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    tab = collections.Counter(); miss = 0; tab_band = collections.Counter(); wrong = collections.Counter()
    for s, e in zip(S, E):
        if s["plan"] != "direct" or s["call_index"] != 0: continue
        t = T.get((s["layout_id"], s["k"], "direct"))
        if t is None: miss += 1; continue
        a = acts(s)
        g = None if not a else a[0]["result"].get("grasp_ok_leaders")
        truth_feasible = not (t["failure_stage"] == "grasp_plan" and t["failure_call"] == 0)
        tab[(f"belief_gok={g}", f"truth_grasp_feasible={truth_feasible}")] += 1
        if g is False:
            wrong[(f"truth_feasible={truth_feasible}", f"acted_on_wrong={e['acted_on_wrong']}", f"band={e['band']}")] += 1
    print("=====", run, "missing", miss)
    for k in sorted(tab, key=str): print("  ", k, tab[k])
    print("  belief-infeasible cases broken down:")
    for k in sorted(wrong, key=str): print("    ", k, wrong[k])
