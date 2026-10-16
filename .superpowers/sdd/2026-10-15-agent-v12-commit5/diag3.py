"""Read-only: where does Full3 differ from Full2 (all k) and from A0-2 (k = 0)? States classed by whether Full2 relocated a blocker there / plans differ."""
import collections, json, sys
sys.path.insert(0, "/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-15-agent-v12-commit5")
from diag_handlers import load, handler_trace
import numpy as np
def boot(vals, groups, B=2000, seed=20261011):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups); idx = {g: np.flatnonzero(groups == g) for g in ug}
    rng = np.random.default_rng(seed); out = []
    for _ in range(B):
        pick = rng.choice(ug, len(ug), replace=True); out.append(vals[np.concatenate([idx[g] for g in pick])].mean())
    return vals.mean(), np.percentile(out, 2.5), np.percentile(out, 97.5)
for sc in ("scene2", "scene1"):
    c3, st3, se3 = load(sc, "Full3")
    for other, ks in (("Full2", (0, 1, 2)), ("A02", (0,))):
        cO, stO, seO = load(sc, other)
        keys = sorted(k for k in c3 if k in cO and k[1] in ks)
        cls = collections.Counter(); diffs = collections.defaultdict(list); groups = collections.defaultdict(list); per = []
        for key in keys:
            p3, e3 = c3[key]; pO, eO = cO[key]
            tr3 = handler_trace(st3[(key[0], key[1], p3["plan"])], se3[(key[0], key[1], p3["plan"])])
            trO = handler_trace(stO[(key[0], key[1], pO["plan"])], seO[(key[0], key[1], pO["plan"])])
            relocO = any(h.startswith("clear:") for t in trO for h in t["h"]); blocked3 = any(h.startswith("retry:") or "after:" in h for t in tr3 for h in t["h"]) or any("handler_choice" in a for s in st3[(key[0], key[1], p3["plan"])] for a in s["actions"])
            s3, sO = bool(e3["success"]), bool(eO["success"])
            c = ("plan_diff" if p3["plan"] != pO["plan"] else ("other_relocated" if relocO else "no_relocation"))
            cls[(c, "3>o" if s3 > sO else "3<o" if s3 < sO else "same")] += 1
            diffs[c].append(float(s3) - float(sO)); groups[c].append(e3["parent_id"])
            if s3 != sO: per.append((key, p3["plan"], pO["plan"], s3, sO, c, [t["h"] for t in tr3], [t["h"] for t in trO]))
        print(f"\n=== {sc}: Full3 vs {other} on k={ks}: {len(keys)} states")
        for (c, d), n in sorted(cls.items()): print(f"   {c:16s} {d:5s} {n}")
        for c in diffs:
            m, lo, hi = boot(diffs[c], groups[c]); print(f"   paired Full3 - {other} | {c}: {m:+.3f} [{lo:+.3f}, {hi:+.3f}] n={len(diffs[c])}")
        if other == "A02" or sc == "scene2":
            for key, pl3, plO, s3, sO, c, h3, hO in per:
                print(f"     {key[0]} k={key[1]} Full3[{pl3}] {'OK' if s3 else 'FAIL'} vs {other}[{plO}] {'OK' if sO else 'FAIL'} ({c}) h3={h3} hO={hO}")
