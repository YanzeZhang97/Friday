"""Read-only: per-band success of reactive-nearest vs oracle bounds (band is an evaluator label, used here only to report, never as a feature)."""
import json, sys, os, math
from collections import defaultdict
ROOT = sys.argv[1]
def load(p): return [json.loads(l) for l in open(p)]
for scene in ("scene1", "scene2"):
    d = os.path.join(ROOT, f"agent_{scene}_B2")
    plans = load(os.path.join(d, "plans.eval.jsonl")); se = load(os.path.join(d, "steps.eval.jsonl")); sa = load(os.path.join(d, "steps.jsonl"))
    st = defaultdict(dict); band = {}; parents = defaultdict(set)
    for r in plans:
        key = (r["layout_id"], r["k"]); st[key][r["plan"]] = bool(r["success"]); band[key] = r["band"]; parents[r["band"]].add(r["parent_id"])
    pos = {}
    for r in sa:
        g = r.get("geometry")
        if g is not None and r["call_index"] == 0:
            pos[((r["layout_id"], r["k"]), {"direct": "T", "prep_o1": "O1", "prep_o2": "O2"}[r["plan"]])] = g["center"][:2]
    free = {(r["layout_id"], r["k"]): (not r["call_success"]) and r["failure_stage"] in ("grasp_plan", "transport_plan") for r in se if r["plan"] == "direct"}
    def nearest(k):
        if not all((k, x) in pos for x in ("T", "O1", "O2")): return None
        t = pos[(k, "T")]; return "prep_o1" if math.dist(t, pos[(k, "O1")]) <= math.dist(t, pos[(k, "O2")]) else "prep_o2"
    for b in ("blocked", "tight", "near", "free"):
        ks = [k for k in st if band[k] == b]
        if not ks: continue
        rn = sum(st[k].get("direct", False) or (free.get(k) and nearest(k) is not None and st[k].get(nearest(k), False)) for k in ks) / len(ks)
        ro = sum(st[k].get("direct", False) or (free.get(k) and (st[k].get("prep_o1", False) or st[k].get("prep_o2", False))) for k in ks) / len(ks)
        bo = sum(any(st[k].values()) for k in ks) / len(ks)
        pb = sum(sum(st[k].values()) / 3 for k in ks) / len(ks)
        print(f"{scene} {b:7s} states {len(ks):3d} parents {len(parents[b]):2d}: per-branch mean {pb:.3f} direct {sum(st[k].get('direct', False) for k in ks)/len(ks):.3f} reactive-nearest {rn:.3f} reactive-oracle {ro:.3f} best-of-3 {bo:.3f}")
