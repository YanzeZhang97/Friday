import json, sys, numpy as np
for scene in ("scene1","scene2"):
    path=f"/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/tx2_{scene}/states.jsonl"
    recs=[json.loads(l) for l in open(path)]
    elig=[r for r in recs if r.get("eligible")]
    print(f"== {scene}: states {len(recs)} eligible {len(elig)} invalid {sum(1 for r in recs if r.get('invalid'))} direct-feasible {sum(1 for r in recs if r.get('why')=='direct feasible')} no-helper {sum(1 for r in recs if r.get('why')=='no helper placement')}")
    from collections import Counter
    print(" bands of eligible:", Counter(r["band"] for r in elig), " bands of all:", Counter(r["band"] for r in recs))
    print(" clearance of eligible: min %.4f med %.4f max %.4f" % (min(r["clearance"] for r in elig), np.median([r["clearance"] for r in elig]), max(r["clearance"] for r in elig)))
    print(" helper rules:", Counter(r["helper_rule"].split(" (")[0] for r in elig))
    agree=sum(1 for r in elig if r["helpers_nominal_edit"]==[r["helper"]]); print(" helper == unique nominal-edit helper:", agree, "/", len(elig), " nominal-edit helper counts:", Counter(len(r["helpers_nominal_edit"]) for r in elig))
    nval=[r["n_valid"] for r in elig]; print(" n_valid: mean %.2f min %d max %d; total valid %d; n_candidates<24: %d" % (np.mean(nval), min(nval), max(nval), sum(nval), sum(1 for r in elig if r["sampler"]["n_candidates"]<24)))
    # all valid candidates
    rows=[]
    for r in elig:
        O=r["helper"]; Op=r["other"]
        for i,c in enumerate(r["candidates"]):
            if not c["valid"]: continue
            rows.append(dict(lid=r["layout_id"],k=r["k"],parent=r["parent_id"],i=i,dX=c["features"]["d_X"],dT=c["features"]["d_T"],dn=c["features"]["d_nearest"],x=c["xy"][0],y=c["xy"][1],
                             b_other=not c["task2"][Op]["ok"], b_self=not c["task2"][O]["ok"]))
    dX=np.array([w["dX"] for w in rows]); dn=np.array([w["dn"] for w in rows]); dT=np.array([w["dT"] for w in rows])
    print(" valid placements %d; blocked other %d, self %d" % (len(rows), sum(w["b_other"] for w in rows), sum(w["b_self"] for w in rows)))
    print(" d_X (centre dist to O'): min %.3f q05 %.3f q25 %.3f med %.3f; frac<0.08 %.3f frac<0.10 %.3f frac<0.12 %.3f" % (dX.min(), np.quantile(dX,.05), np.quantile(dX,.25), np.median(dX), (dX<0.08).mean(), (dX<0.10).mean(), (dX<0.12).mean()))
    print(" d_nearest: min %.3f q05 %.3f med %.3f; frac<0.08 %.3f" % (dn.min(), np.quantile(dn,.05), np.median(dn), (dn<0.08).mean()))
    print(" d_T: min %.3f q05 %.3f med %.3f" % (dT.min(), np.quantile(dT,.05), np.median(dT)))
    # tight placements: task-2 outcome among the closest ones
    close=[w for w in rows if w["dX"]<0.10]; print(" among d_X<0.10 (n=%d): blocked other %d" % (len(close), sum(w["b_other"] for w in close)))
    closen=[w for w in rows if w["dn"]<0.10]; print(" among d_nearest<0.10 (n=%d): blocked other %d self %d" % (len(closen), sum(w["b_other"] for w in closen), sum(w["b_self"] for w in closen)))
    bs=[w for w in rows if w["b_self"]]; print(" blocked-self placements x range:", (min(w["x"] for w in bs), max(w["x"] for w in bs)) if bs else None, " dX range", (min(w["dX"] for w in bs), max(w["dX"] for w in bs)) if bs else None)
    # arms
    for var in ("other","self"):
        att=[r for r in elig if r["arms"][var]["attainable"]]
        out={}
        for arm in ("M","J","M_near","M_P"):
            b=[r["arms"][var]["blocked"][arm] for r in att]; out[arm]="%d/%d" % (sum(1 for v in b if v), len(b))
        print(f" variant {var}: attainable {len(att)}/{len(elig)}; blocked", out, " P valid in", sum(1 for r in elig if r["p_region"]["valid"]), "states")
    # invalid candidates: why
    inv=Counter()
    for r in elig:
        for c in r["candidates"]:
            if c["valid"]: continue
            inv["reloc infeasible" if not c["reloc"]["ok"] else "task1 infeasible after"]+=1
    print(" invalid candidates:", dict(inv))
    # parents
    print(" parents among eligible:", len(set(r["parent_id"] for r in elig)))
    # sampler extents
    s=elig[0]["sampler"]; print(" sampler extent (first eligible):", {k:round(v,3) for k,v in s.items() if k.startswith(('x','y'))})
    # x of valid placements
    xs=np.array([w["x"] for w in rows]); ys=np.array([w["y"] for w in rows]); print(" valid x: min %.3f med %.3f max %.3f; y: min %.3f med %.3f max %.3f" % (xs.min(), np.median(xs), xs.max(), ys.min(), np.median(ys), ys.max()))
