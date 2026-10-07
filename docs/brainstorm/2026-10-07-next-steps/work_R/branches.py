import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for run in sys.argv[1:]:
    P = [json.loads(l) for l in open(f"{base}/{run}/plans.eval.jsonl")]
    states = collections.defaultdict(dict)
    for p in P:
        states[(p["layout_id"], p["k"], p["state_index"])][p["plan"]] = p
    print("=====", run, "plans", len(P), "states", len(states))
    by = collections.defaultdict(lambda: collections.Counter())
    for key, br in states.items():
        band = br["direct"]["band"]
        d = br["direct"]["success"]; o1 = br.get("prep_o1", {}).get("success"); o2 = br.get("prep_o2", {}).get("success")
        best = d or bool(o1) or bool(o2)
        bestprep = bool(o1) or bool(o2)
        c = by[band]
        c["n"] += 1; c["direct"] += d; c["o1"] += bool(o1); c["o2"] += bool(o2); c["any"] += best; c["anyprep"] += bestprep
        c["prep_only"] += (not d) and bestprep
        c["direct_only"] += d and not bestprep
    tot = collections.Counter()
    for band in ["blocked", "tight", "near", "free"]:
        c = by[band]; tot.update(c)
        if c["n"]:
            print(f"{band:8s} n={c['n']:4d} direct={c['direct']/c['n']:.3f} prep_o1={c['o1']/c['n']:.3f} prep_o2={c['o2']/c['n']:.3f} any={c['any']/c['n']:.3f}  prep_only={c['prep_only']} direct_only={c['direct_only']}")
    c = tot
    print(f"{'all':8s} n={c['n']:4d} direct={c['direct']/c['n']:.3f} prep_o1={c['o1']/c['n']:.3f} prep_o2={c['o2']/c['n']:.3f} any={c['any']/c['n']:.3f}  prep_only={c['prep_only']} direct_only={c['direct_only']}")
