"""Offline bounds from the paired branches (eval success, B2): direct-only; reactive rule 'direct unless the agent's own pre-act
belief-world grasp plan fails, then a fixed / best Clear'; oracle over all branches. Also unnecessary-prep risk."""
import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
def acts(s):
    return [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
for run in sys.argv[1:]:
    P = {}
    for l in open(f"{base}/{run}/plans.eval.jsonl"):
        p = json.loads(l); P[(p["layout_id"], p["k"], p["state_index"], p["plan"])] = p
    G = {}
    for l in open(f"{base}/{run}/steps.jsonl"):
        s = json.loads(l)
        if s["plan"] == "direct" and s["call_index"] == 0:
            a = acts(s); G[(s["layout_id"], s["k"], s["state_index"])] = (None if not a else a[0]["result"].get("grasp_ok_leaders"), s["outcome_agent"])
    keys = sorted({k[:3] for k in P})
    res = collections.defaultdict(lambda: collections.Counter())
    for k in keys:
        band = P[k + ("direct",)]["band"]
        d = P[k + ("direct",)]["success"]; o1 = P[k + ("prep_o1",)]["success"]; o2 = P[k + ("prep_o2",)]["success"]
        gok, _ = G.get(k, (None, None))
        trig = gok is False
        for b in (band, "all"):
            r = res[b]; r["n"] += 1
            r["direct"] += d
            r["react_o1"] += (o1 if trig else d)
            r["react_o2"] += (o2 if trig else d)
            r["react_best"] += ((o1 or o2) if trig else d)
            r["oracle"] += (d or o1 or o2)
            r["trig"] += trig
            r["always_o2"] += o2
    print("=====", run)
    for b in ("blocked", "tight", "near", "free", "all"):
        r = res[b]
        if not r["n"]: continue
        print(f"  {b:8s} n={r['n']:4d} trig={r['trig']:3d} direct={r['direct']/r['n']:.3f} react_o1={r['react_o1']/r['n']:.3f} react_o2={r['react_o2']/r['n']:.3f} react_best={r['react_best']/r['n']:.3f} oracle={r['oracle']/r['n']:.3f}")
