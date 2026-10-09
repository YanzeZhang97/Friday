"""Failure-mode accounting from agent-visible step records, joined with eval twins (read-only)."""
import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
def load(run):
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    assert len(S) == len(E)
    for s, e in zip(S, E):
        assert s["call_id"] == e["call_id"]
    return S, E
def last_act(s):
    acts = [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised")]
    return acts
def agent_mode(s):
    """Agent-visible failure mode of a step."""
    v = s.get("verdict")
    if s["outcome_agent"] == "success": return "success"
    if s["outcome_agent"] in ("abstained", "infeasible"): return s["outcome_agent"]
    if v is None: return "no_verdict"
    r = v["reason"]
    if r.startswith("not placed: "): return "stage:" + r.split(": ")[1]
    return r.split(";")[0]
for run in sys.argv[1:]:
    S, E = load(run)
    print("=====", run, "steps", len(S))
    c = collections.Counter(); cb = collections.defaultdict(collections.Counter)
    for s, e in zip(S, E):
        m = agent_mode(s)
        c[m] += 1; cb[m][e["band"]] += 1
    for m, n in c.most_common():
        print(f"  {m:40s} {n:5d}  bands={dict(cb[m])}")
    # grasp_ok_leaders (pre-execution belief-world rollout) vs executed grasp_plan failure, per Act attempt (last act action)
    t = collections.Counter()
    for s, e in zip(S, E):
        for a in last_act(s):
            r = a.get("result") or {}
            if not isinstance(r, dict) or not r.get("acted"): continue
            g = r.get("grasp_ok_leaders")
            t[(g, e["failure_stage"] if a is last_act(s)[-1] else "?")] += 1
    print("  grasp_ok_leaders x eval failure_stage (last executed act of the step):")
    for k, n in sorted(t.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        print("    ", k, n)
