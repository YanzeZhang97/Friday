"""Read-only: does a resolution routine's outcome depend on what happened earlier in the same step (sequence dependence),
beyond what the capability entry predicts? Per (routine, position): realized 'resolves' rate vs the policy's predicted p_r
(p_r = resolves x right, so it is a lower-bound-ish prediction of resolves). Search views (params.search) and skipped actions are excluded."""
import json, sys, os
from collections import defaultdict
ROOT = sys.argv[1]
def load(p): return [json.loads(l) for l in open(p)]
for run in sys.argv[2:]:
    d = os.path.join(ROOT, run)
    rows = load(os.path.join(d, "steps.jsonl"))
    stat = defaultdict(lambda: [0, 0, 0.0])          # n, resolved, sum p_r
    for r in rows:
        prev_failed = False; first = True
        for a in r["actions"]:
            if a["routine"] not in ("VerifyMarked", "ObserveView"):
                if a["routine"] == "AskUser" and isinstance(a.get("result"), dict) and not a["result"].get("skipped"):
                    if not a["result"].get("resolves"):
                        prev_failed = True
                    first = False
                continue
            res = a.get("result")
            if not isinstance(res, dict) or res.get("skipped") or (a.get("params") or {}).get("search") or a.get("search"):
                continue
            if a["routine"] == "ObserveView" and not res.get("available"):
                continue
            pos = "first" if first else ("after_failed" if prev_failed else "after_other")
            s = stat[(a["routine"], pos)]
            s[0] += 1; s[1] += bool(res.get("resolves")); s[2] += float(a.get("p_r") or 0.0)
            if not res.get("resolves"):
                prev_failed = True
            first = False
    print(f"== {run}")
    for k in sorted(stat):
        n, y, sp = stat[k]
        print(f"   {k[0]:13s} {k[1]:12s} n={n:4d} resolved {y:4d} rate {y/n:.3f}  mean predicted p_r {sp/n:.3f}")
