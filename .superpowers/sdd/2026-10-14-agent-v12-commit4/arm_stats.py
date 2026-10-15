"""Per-arm numbers of the re-run arms in the format of the results document's Section 3 (read-only)."""
import collections, json
import numpy as np
F = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent12"

def rows(p):
    return [json.loads(l) for l in open(p) if l.strip()]

def boot(vals, groups, B=2000, seed=20261011):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups); idx = {g: np.flatnonzero(groups == g) for g in ug}
    rng = np.random.default_rng(seed); out = []
    for _ in range(B):
        pick = rng.choice(ug, len(ug), replace=True); out.append(vals[np.concatenate([idx[g] for g in pick])].mean())
    return vals.mean(), np.percentile(out, 2.5), np.percentile(out, 97.5)

def fmt(t, d=3):
    return f"{t[0]:.{d}f} [{t[1]:.{d}f}, {t[2]:.{d}f}]"

for sc in ("scene1", "scene2"):
    for n in ("Full2", "A02"):
        d = f"{F}_{sc}_{n}"
        pe = [r for r in rows(f"{d}/plans.eval.jsonl") if not r.get("invalid")]
        pl = {(r["layout_id"], r["k"], r["plan"]): r for r in rows(f"{d}/plans.jsonl") if not r.get("invalid")}
        st = [(r, pl[(r["layout_id"], r["k"], r["plan"])]) for r in pe]
        st = [(r, p) for r, p in st if (p.get("chosen_plan") or "direct") == r["plan"]]
        s = [float(r["success"]) for r, p in st]; g = [r["parent_id"] for r, p in st]
        q = [float(p["questions"]) for r, p in st]; t = [float(p["time_s"]) for r, p in st]
        se = rows(f"{d}/steps.eval.jsonl"); eps = rows(f"{d}/steps.jsonl"); acted = {e["call_id"] for e in eps if e.get("acted")}
        chosen_ids = {(r["layout_id"], r["k"], r["plan"]) for r, p in st}
        se_c = [x for x in se if (x["layout_id"], x["k"], x["plan"]) in chosen_ids]
        wrong = sum(1 for x in se_c if x.get("acted_on_wrong")); nsteps = len(se_c)
        rb = [(1.0 if x.get("target_right_before_act") else 0.0) for x in se_c if x["call_id"] in acted]; rbg = [x["parent_id"] for x in se_c if x["call_id"] in acted]
        noact = sum(1 for r, p in st if not any(x["call_id"] in acted for x in se_c if (x["layout_id"], x["k"], x["plan"]) == (r["layout_id"], r["k"], r["plan"])))
        picks = collections.Counter(p["plan"] for r, p in st)
        print(f"{sc} {n}: states {len(st)} k={sorted({r['k'] for r,p in st})} | success {fmt(boot(s, g))} | questions {fmt(boot(q, g), 2)} | time {fmt(boot(t, g), 1)} / median {np.median(t):.1f} | wrong-target per 1000 {1000*wrong/max(1,nsteps):.1f} ({wrong} of {nsteps}) | right before act {fmt(boot(rb, rbg)) if rb else 'n/a'} (n={len(rb)}) | no act {noact/len(st):.2f} | successes/h {sum(s)/(sum(t)/3600):.1f} | picks {dict(picks)}")
