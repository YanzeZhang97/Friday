"""Read-only: per-state branch outcomes (direct / prep_o1 / prep_o2) in v1 runs -> headroom of plan selection (task memory instance H1)."""
import json, sys, os
from collections import Counter, defaultdict
ROOT = sys.argv[1]
def load(p):
    return [json.loads(l) for l in open(p)]
for scene in ("scene1", "scene2"):
    for arm in ("B0", "B1", "B2"):
        d = os.path.join(ROOT, f"agent_{scene}_{arm}")
        plans = load(os.path.join(d, "plans.eval.jsonl"))
        steps_e = load(os.path.join(d, "steps.eval.jsonl"))
        steps_a = load(os.path.join(d, "steps.jsonl"))
        st = defaultdict(dict)
        band = {}
        for r in plans:
            key = (r["layout_id"], r["k"])
            st[key][r["plan"]] = bool(r["success"])
            band[key] = r["band"]
        # direct failure stage (eval) and agent time per plan
        dstage = {}
        tplan = defaultdict(float)
        for r in steps_e:
            key = (r["layout_id"], r["k"])
            if r["plan"] == "direct":
                dstage[key] = r["failure_stage"]
        for r in steps_a:
            key = (r["layout_id"], r["k"])
            tplan[(key, r["plan"])] += float(r["time_s"])
        n = len(st)
        mean_all = sum(r["success"] for r in plans) / len(plans)
        def rate(f):
            return sum(f(k) for k in st) / n
        direct = rate(lambda k: st[k].get("direct", False))
        o1 = rate(lambda k: st[k].get("prep_o1", False))
        o2 = rate(lambda k: st[k].get("prep_o2", False))
        best = rate(lambda k: any(st[k].values()))
        anyprep = rate(lambda k: st[k].get("prep_o1", False) or st[k].get("prep_o2", False))
        free_fail = lambda k: (not st[k].get("direct", False)) and dstage.get(k) in ("grasp_plan", "transport_plan")
        react_oracle = rate(lambda k: st[k].get("direct", False) or (free_fail(k) and (st[k].get("prep_o1", False) or st[k].get("prep_o2", False))))
        react_o1 = rate(lambda k: st[k].get("direct", False) or (free_fail(k) and st[k].get("prep_o1", False)))
        react_o2 = rate(lambda k: st[k].get("direct", False) or (free_fail(k) and st[k].get("prep_o2", False)))
        print(f"== {scene} {arm}: states {n}, plan rows {len(plans)}, mean over plan rows {mean_all:.3f}")
        print(f"   per state: direct {direct:.3f}  prep_o1 {o1:.3f}  prep_o2 {o2:.3f}  any-prep {anyprep:.3f}  best-of-3 {best:.3f}")
        print(f"   reactive (direct; if direct failed at a planning stage -> prep): oracle-choice {react_oracle:.3f}  always-o1 {react_o1:.3f}  always-o2 {react_o2:.3f}")
        print(f"   direct failure stages: {Counter(dstage[k] for k in st if not st[k].get('direct', False))}")
        # per band
        for b in ("blocked", "tight", "near", "free"):
            ks = [k for k in st if band[k] == b]
            if not ks: continue
            def r_(f): return sum(f(k) for k in ks) / len(ks)
            print(f"   band {b:7s} n={len(ks):3d}: direct {r_(lambda k: st[k].get('direct', False)):.3f} o1 {r_(lambda k: st[k].get('prep_o1', False)):.3f} o2 {r_(lambda k: st[k].get('prep_o2', False)):.3f} best {r_(lambda k: any(st[k].values())):.3f} react-oracle {r_(lambda k: st[k].get('direct', False) or (free_fail(k) and (st[k].get('prep_o1', False) or st[k].get('prep_o2', False)))):.3f}")
        # agent time per plan (median)
        import statistics
        for pl in ("direct", "prep_o1", "prep_o2"):
            ts = [tplan[(k, pl)] for k in st if (k, pl) in tplan]
            if ts:
                print(f"   agent time {pl}: median {statistics.median(ts):.1f} s, mean {statistics.mean(ts):.1f} s")
