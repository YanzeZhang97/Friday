"""Read-only: paired B2 vs ablation difference in success - lam*time, per plan (v1.1 runs).

Success comes from plans.eval.jsonl (evaluation only); time_s from plans.jsonl.
Pairs on (layout_id, k, plan) restricted to the ablation's k (k=0). Cluster bootstrap over parent_id.
Usage: python3 -I lambda_frozen.py <outputs/pilot dir> <scene> <ablation arm>
"""
import json, sys, random, statistics as st
from collections import defaultdict

root, scene, arm = sys.argv[1], sys.argv[2], sys.argv[3]

def load(run):
    d = {}
    ev = {}
    with open(f"{root}/agent11_{scene}_{run}/plans.eval.jsonl") as f:
        for line in f:
            r = json.loads(line)
            ev[(r["layout_id"], r["k"], r["plan"])] = bool(r["success"])
    with open(f"{root}/agent11_{scene}_{run}/plans.jsonl") as f:
        for line in f:
            r = json.loads(line)
            key = (r["layout_id"], r["k"], r["plan"])
            d[key] = (r["parent_id"], ev[key], float(r["time_s"]), int(r.get("questions", 0)))
    return d

a = load("B2")
b = load(arm)
keys = sorted(k for k in b if k in a)
print(f"{scene} B2 vs {arm}: pairs {len(keys)} (ablation rows {len(b)})")
byp = defaultdict(list)
for k in keys:
    pa, sa, ta, qa = a[k]
    pb, sb, tb, qb = b[k]
    byp[pa].append((sa - sb, ta - tb, qa - qb, ta, tb))
parents = sorted(byp)
rows = [x for p in parents for x in byp[p]]
ds = [x[0] for x in rows]; dt = [x[1] for x in rows]; dq = [x[2] for x in rows]
print(f"  mean d_success {st.mean(ds):+.3f}; mean d_time {st.mean(dt):+.1f} s; median time B2 {st.median([x[3] for x in rows]):.1f} vs {arm} {st.median([x[4] for x in rows]):.1f}; mean d_questions {st.mean(dq):+.2f}")
rng = random.Random(20261008)
B = 4000
for value_s in (30, 60, 150, 300, 1000):
    lam = 1.0 / value_s
    pt = st.mean([x[0] - lam * x[1] for x in rows])
    boots = []
    for _ in range(B):
        samp = [rng.choice(parents) for _ in parents]
        vals = [x[0] - lam * x[1] for p in samp for x in byp[p]]
        boots.append(st.mean(vals))
    boots.sort()
    lo, hi = boots[int(0.025 * B)], boots[int(0.975 * B) - 1]
    print(f"  one success = {value_s:>4d} s (lam=1/{value_s}): d(success - lam*time) = {pt:+.3f} [{lo:+.3f}, {hi:+.3f}]")
# success-only CI for reference
boots = []
for _ in range(B):
    samp = [rng.choice(parents) for _ in parents]
    boots.append(st.mean([x[0] for p in samp for x in byp[p]]))
boots.sort()
print(f"  success only: {st.mean(ds):+.3f} [{boots[int(0.025*B)]:+.3f}, {boots[int(0.975*B)-1]:+.3f}]")
