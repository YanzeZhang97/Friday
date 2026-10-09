"""Prequential (online, predict-then-update) Brier of Act.success under alternative condition keys, replaying the run's own order.
Only agent-visible fields: the update's key and outcome, the act's grasp_ok_leaders."""
import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
N0 = 10.0
def pairs(run):
    out = []
    for l in open(f"{base}/{run}/steps.jsonl"):
        s = json.loads(l)
        ups = [u for u in s["updates"] if u["routine"] == "Act.success"]
        acts = [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
        if len(ups) == 0: continue
        if len(ups) != len(acts):
            # keep the last act (the final verdict's attempt) when counts differ
            acts = acts[-len(ups):]
        for u, a in zip(ups, acts):
            out.append({"key": u["key"], "p_v1": u["p_before"], "y": 1.0 if u["success"] else 0.0, "w": u["weight"],
                        "gok": a["result"].get("grasp_ok_leaders"), "dest": s["dest"], "plan": s["plan"]})
    return out
def replay(rows, keyfn, prior=0.88):
    tab = {}; br = 0.0; bins = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in rows:
        k = keyfn(r)
        a, b = tab.get(k, (prior * N0, (1 - prior) * N0))
        p = a / (a + b); br += (p - r["y"]) ** 2
        i = min(int(p * 10), 9); bins[i][0] += 1; bins[i][1] += p; bins[i][2] += r["y"]
        tab[k] = (a + r["w"] * r["y"], b + r["w"] * (1 - r["y"]))
    worst = max((abs(v[1] / v[0] - v[2] / v[0]), i / 10, v[0]) for i, v in bins.items() if v[0] >= 20) if any(v[0] >= 20 for v in bins.values()) else None
    return br / len(rows), worst
for run in sys.argv[1:]:
    rows = pairs(run)
    base_rate = sum(r["y"] for r in rows) / len(rows)
    print("=====", run, "Act.success updates", len(rows), "base rate %.3f" % base_rate, "var %.3f" % (base_rate * (1 - base_rate)))
    print("  v1 logged p_before          Brier %.4f" % (sum((r["p_v1"] - r["y"]) ** 2 for r in rows) / len(rows)))
    for name, fn in [("pooled (no key)", lambda r: "all"), ("v1 key (clearance,shape)", lambda r: r["key"]),
                     ("gok only", lambda r: r["gok"]), ("v1 key + gok", lambda r: (r["key"], r["gok"])),
                     ("v1 key + gok + dest", lambda r: (r["key"], r["gok"], r["dest"]))]:
        b, worst = replay(rows, fn)
        print(f"  {name:28s} Brier {b:.4f}   worst calib gap in bins n>=20 (gap, bin, n): {worst}")
    g = collections.Counter((r["gok"], r["y"]) for r in rows)
    print("  gok x outcome:", dict(g))
