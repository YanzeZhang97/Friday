"""Likelihood table for attribution (eval-only diagnostic): physical signature of an executed attempt given whether it acted on the
right body. Single-attempt steps only, so the step's verdict describes that attempt."""
import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for run in sys.argv[1:]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    c = collections.Counter()
    for s, e in zip(S, E):
        if len(e["attempts"]) != 1 or s.get("verdict") is None: continue
        wrong = e["attempts"][0]["leader_landing"] != s["target"]
        land = e["attempts"][0]["leader_landing"]
        kind = "empty" if land in ("<none>", None) or land.startswith("<") else ("other_object" if wrong else "target")
        phys = next((ev["payload"] for ev in s["verdict"]["evidence"] if ev["kind"] == "physical"), {})
        sig = "closed_on_nothing" if phys.get("closed_on_nothing") else ("placed" if phys.get("placed") else f"fail:{phys.get('failure_stage')}")
        c[(kind, sig)] += 1
    print("=====", run)
    for kind in ("target", "other_object", "empty"):
        tot = sum(v for (k, _), v in c.items() if k == kind)
        if tot:
            print(f"   leader on {kind:12s} n={tot:4d}: " + ", ".join(f"{sg} {v}" for (k, sg), v in sorted(c.items(), key=lambda kv: -kv[1]) if k == kind))
