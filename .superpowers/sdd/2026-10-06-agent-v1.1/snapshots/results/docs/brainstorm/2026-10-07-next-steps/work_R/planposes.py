import json, math, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for run in sys.argv[1:]:
    d = collections.defaultdict(list); zt = collections.defaultdict(list); n = 0
    for l in open(f"{base}/{run}/calls.eval.jsonl"):
        r = json.loads(l)
        if not r.get("plan_poses"): continue
        n += 1
        for name, (p, q) in r["plan_poses"].items():
            t = r["pre_poses"].get(name)
            if t is None: continue
            d[name].append(math.dist(p[:2], t[0][:2])); zt[name].append(abs(p[2] - t[0][2]))
    print("=====", run, "calls with plan_poses", n)
    for name in sorted(d):
        v = sorted(d[name]); z = sorted(zt[name])
        print(f"   {name:18s} |xy belief-truth| median {1000*v[len(v)//2]:6.1f} mm  p90 {1000*v[int(len(v)*0.9)]:6.1f} mm  share exactly 0: {sum(1 for x in v if x < 1e-9)/len(v):.2f}   |z| median {1000*z[len(z)//2]:.2f} mm")
