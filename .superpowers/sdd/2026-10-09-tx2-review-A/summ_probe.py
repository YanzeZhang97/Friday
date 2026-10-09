import json, sys, os, numpy as np
from collections import Counter
for scene in ("scene1", "scene2"):
    recs = [json.loads(l) for l in open(os.path.join(sys.argv[1], f"a_tx2probe_{scene}.jsonl"))]
    print(f"== {scene}: eligible states {len(recs)}")
    print("  layout distances T-O: min %.3f med %.3f max %.3f | T-O': min %.3f med %.3f | O-O': min %.3f med %.3f" % (
        min(r["d_TO"] for r in recs), np.median([r["d_TO"] for r in recs]), max(r["d_TO"] for r in recs),
        min(r["d_TOp"] for r in recs), np.median([r["d_TOp"] for r in recs]), min(r["d_OOp"] for r in recs), np.median([r["d_OOp"] for r in recs])))
    probes = [(r, p) for r in recs for p in r["probes"]]
    adm = [(r, p) for r, p in probes if p["admissible"]]
    print("  probes %d; admissible %d; tightest admissible d_X: min %.3f med %.3f max %.3f" % (len(probes), len(adm), min(p["d_X"] for _, p in adm), np.median([p["d_X"] for _, p in adm]), max(p["d_X"] for _, p in adm)))
    reloc = [(r, p) for r, p in adm if p["reloc_ok"]]; valid = [(r, p) for r, p in adm if p["valid"]]
    print("  reloc feasible %d; valid (reloc + task 1) %d; task-1 infeasible after reloc %d" % (len(reloc), len(valid), len(reloc) - len(valid)))
    bo = [(r, p) for r, p in valid if not p["task2_other_ok"]]; bs = [(r, p) for r, p in valid if not p["task2_self_ok"]]
    print("  among VALID tight placements: task 2 (other) blocked %d / %d = %.3f; task 2 (self) blocked %d / %d = %.3f" % (len(bo), len(valid), len(bo) / max(len(valid), 1), len(bs), len(valid), len(bs) / max(len(valid), 1)))
    # among all admissible (ignoring validity): does adjacency ever block O'?
    bo_all = [(r, p) for r, p in adm if not p["task2_other_ok"]]
    print("  among ALL admissible tight placements (validity ignored): task 2 (other) blocked %d / %d" % (len(bo_all), len(adm)))
    # per state: any valid tight placement that blocks other?
    st_block = Counter(); st_valid = Counter()
    for r, p in valid:
        st_valid[(r["layout_id"], r["k"])] += 1
        if not p["task2_other_ok"]: st_block[(r["layout_id"], r["k"])] += 1
    print("  states with >=1 valid tight placement: %d; states where >=1 valid tight placement blocks O': %d; parents: %d" % (len(st_valid), len(st_block), len({r["parent_id"] for r, p in valid if not p["task2_other_ok"]})))
    # share of valid tight placements that block, per state, averaged (what a 'near-X myopic' policy would face)
    per = [st_block[s] / st_valid[s] for s in st_valid]
    print("  mean per-state share of valid tight placements that block O': %.3f (a uniform draw among tight valid placements)" % np.mean(per))
    print("  failure details of blocked (other):", Counter(p["task2_other_detail"].split("|")[0][:60] for _, p in bo).most_common(5))
    print("  failure details of blocked (self):", Counter(p["task2_self_detail"].split("|")[0][:60] for _, p in bs).most_common(5))
    # direction of blocking relative to X: angle index
    print("  blocking (other) by angle index:", sorted(Counter(p["angle"] for _, p in bo).items()))
    xs = [p["xy"][0] for _, p in bo]; print("  blocking (other) x range:", (round(min(xs), 3), round(max(xs), 3)) if xs else None)
