"""Read-only: per-state success and agent time of simple plan-choice policies composed from the v1 branch episodes (approximation: a planning-stage
direct failure leaves the scene unchanged, so the chosen preparation branch is taken as run from the initial state; its time is added to the direct
attempt's time)."""
import json, sys, os, math, statistics
from collections import defaultdict
ROOT = sys.argv[1]; PREFIX = sys.argv[2] if len(sys.argv) > 2 else "agent"
def load(p): return [json.loads(l) for l in open(p)]
for scene in ("scene1", "scene2"):
    d = os.path.join(ROOT, f"{PREFIX}_{scene}_B2")
    if not os.path.isdir(d): continue
    plans = load(os.path.join(d, "plans.eval.jsonl")); se = load(os.path.join(d, "steps.eval.jsonl")); sa = load(os.path.join(d, "steps.jsonl"))
    st = defaultdict(dict)
    for r in plans: st[(r["layout_id"], r["k"])][r["plan"]] = bool(r["success"])
    T = defaultdict(float); pos = {}
    for r in sa:
        key = (r["layout_id"], r["k"]); T[(key, r["plan"])] += float(r["time_s"])
        g = r.get("geometry")
        if g is not None and r["call_index"] == 0:
            pos[(key, {"direct": "T", "prep_o1": "O1", "prep_o2": "O2"}[r["plan"]])] = g["center"][:2]
    free = {}
    for r in se:
        if r["plan"] == "direct": free[(r["layout_id"], r["k"])] = (not r["call_success"]) and r["failure_stage"] in ("grasp_plan", "transport_plan")
    def nearest(key):
        if not all((key, x) in pos for x in ("T", "O1", "O2")): return None
        t = pos[(key, "T")]
        return "prep_o1" if math.dist(t, pos[(key, "O1")]) <= math.dist(t, pos[(key, "O2")]) else "prep_o2"
    pols = {
        "per-branch mean (v1 headline)": None,
        "direct only": lambda k: ("direct",),
        "always prep_o1": lambda k: ("prep_o1",),
        "always prep_o2": lambda k: ("prep_o2",),
        "reactive nearest": lambda k: ("direct",) if not free.get(k) else (("direct", nearest(k)) if nearest(k) else ("direct",)),
        "reactive oracle-choice": lambda k: ("direct",) if not free.get(k) else ("direct", max(("prep_o1", "prep_o2"), key=lambda p: (st[k].get(p, False), -T[(k, p)]))),
        "best-of-3 oracle (proactive)": lambda k: (max(("direct", "prep_o1", "prep_o2"), key=lambda p: (st[k].get(p, False), -T[(k, p)])),),
    }
    print(f"== {PREFIX} {scene} B2 ({len(st)} states)")
    for name, f in pols.items():
        if f is None:
            print(f"   {name:32s} success {sum(r['success'] for r in plans)/len(plans):.3f}"); continue
        succ, times = 0, []
        for k in st:
            seq = f(k); ok = st[k].get(seq[-1], False); succ += ok
            times.append(sum(T[(k, p)] for p in seq if p))
        print(f"   {name:32s} success {succ/len(st):.3f}   agent+motion time per state median {statistics.median(times):5.1f} s  mean {statistics.mean(times):5.1f} s")
