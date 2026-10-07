"""Read-only: cross-scene transfer per routine family, realised counts = posterior - prior pseudo-counts (prior by the table's own most-specific-subset rule)."""
import json
from collections import defaultdict
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
priors = json.load(open(f"{BASE}/pilot/cap_pilot/agent/priors_v1.json"))
N0 = 10.0
def parse(key):
    r, c = key.split("|", 1)
    cond = dict(kv.split("=", 1) for kv in c.split(",")) if c else {}
    return r, cond
def prior_for(routine, cond):
    best, bn = None, -1
    for e in priors["entries"]:
        if e["routine"] != routine: continue
        c = e.get("condition", {})
        if all(k in cond and str(cond[k]) == str(v) for k, v in c.items()) and len(c) > bn:
            best, bn = e, len(c)
    return float(best["p"])
def realised(scene, prefix="agent_"):
    d = json.load(open(f"{BASE}/outputs/pilot/{prefix}{scene}_B2/store/capability.json"))
    out = {}
    for e in d["entries"]:
        r, cond = parse(e["key"]); p0 = prior_for(r, cond)
        out[e["key"]] = (r, p0, e["alpha"] - p0 * N0, e["beta"] - (1 - p0) * N0)
    return out
A = {"scene2": realised("scene2"), "scene1": realised("scene1")}
for tgt, src in [("scene1", "scene2"), ("scene2", "scene1")]:
    fam = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])   # brier_prior_num, brier_src_num, n, matched_n
    for k, (r, p0, s, f) in A[tgt].items():
        n = s + f
        if n <= 1e-9: continue
        if k in A[src]:
            _, _, s2, f2 = A[src][k]; psrc = (s2 + p0 * N0) / (s2 + f2 + N0); fam[r][3] += n
        else:
            psrc = p0
        fam[r][0] += s * (1 - p0) ** 2 + f * p0 ** 2
        fam[r][1] += s * (1 - psrc) ** 2 + f * psrc ** 2
        fam[r][2] += n
    print(f"== predicting {tgt} outcomes from {src}'s learned cells")
    for r, (bp, bs, n, m) in sorted(fam.items()):
        print(f"   {r:24s} n={n:7.1f} (cells matched {m:6.1f})  Brier prior={bp/n:.4f}  transferred={bs/n:.4f}  {'better' if bs < bp - 1e-4 else ('worse' if bs > bp + 1e-4 else 'same')}")
