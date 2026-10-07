import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
def mode(s):
    v = s.get("verdict")
    if s["outcome_agent"] == "success": return "success"
    if s["outcome_agent"] in ("abstained", "infeasible"): return s["outcome_agent"]
    if v is None: return "no_verdict"
    r = v["reason"]
    return ("stage:" + r.split(": ")[1]) if r.startswith("not placed: ") else r.split(";")[0]
for run in sys.argv[1:]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    c = collections.Counter(); t = collections.Counter(); q = collections.Counter(); tm = collections.defaultdict(list)
    for s, e in zip(S, E):
        if s["dest"] != "P": continue
        c[(s["plan"], s["target"], mode(s))] += 1
        t[(s["plan"], s["target"], "acted_on_wrong=%s" % e["acted_on_wrong"])] += 1
        q[(s["plan"], s["questions"])] += 1
        tm[s["plan"]].append(s["time_s"])
    print("=====", run)
    for k in sorted(c): print("  ", k, c[k])
    for k in sorted(t): print("  ", k, t[k])
    for k in sorted(q): print("   questions", k, q[k])
    for p, v in tm.items():
        v = sorted(v); print("   time_s", p, "median %.1f p90 %.1f" % (v[len(v)//2], v[int(len(v)*0.9)]))
    # target calls time for comparison
    tt = sorted(s["time_s"] for s in S if s["dest"] == "G" and s["outcome_agent"] == "success")
    print("   target success time_s median %.1f" % tt[len(tt)//2])
