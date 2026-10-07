"""Read-only: does a target's call outcome after a successful preparation match the same capability cell (gok=True) in direct calls?
If yes, the Clear plan's value composes from per-routine entries (no plan-level residual for task memory to store).
Also: target calls after a successful relocation that were planned infeasible (gok False) -> 'nominal edit did not hold'."""
import json, sys, os
from collections import defaultdict
ROOT = sys.argv[1]
def load(p): return [json.loads(l) for l in open(p)]
for run in sys.argv[2:]:
    d = os.path.join(ROOT, run)
    sa = load(os.path.join(d, "steps.jsonl")); se = {(r["call_id"]): r for r in load(os.path.join(d, "steps.eval.jsonl"))}
    cell = defaultdict(lambda: [0, 0])
    for r in sa:
        acts = [a for a in r["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
        if not acts: continue
        gok = acts[0]["result"].get("grasp_ok_leaders")
        e = se.get(r["call_id"])
        if e is None: continue
        if r["plan"] == "direct": role = "direct"
        elif r["call_index"] == 0: role = "relocation"
        else: role = "target_after_prep"
        c = cell[(role, gok)]; c[0] += 1; c[1] += bool(e["call_success"])
    print(f"== {run}  (call success by role x agent's own pre-execution planner verdict gok)")
    for k in sorted(cell, key=str):
        n, y = cell[k]; print(f"   {k[0]:18s} gok={str(k[1]):5s} n={n:4d} success {y:4d} rate {y/n:.3f}")
