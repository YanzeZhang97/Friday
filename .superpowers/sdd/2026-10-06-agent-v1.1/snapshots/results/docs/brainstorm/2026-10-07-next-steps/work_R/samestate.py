import json, math
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
T = {}
for l in open(f"{base}/transfer_v2/calls.jsonl"):
    r = json.loads(l)
    if r["call_id"].endswith("-direct-0"): T[r["call_id"]] = r["pre_poses"]
mx = 0.0; n = 0; miss = 0
for l in open(f"{base}/agent_scene1_B2/calls.eval.jsonl"):
    r = json.loads(l)
    if not r["call_id"].endswith("-direct-0"): continue
    t = T.get(r["call_id"])
    if t is None: miss += 1; continue
    for name, (p, q) in r["pre_poses"].items():
        if name in t:
            d = math.dist(p[:2], t[name][0][:2]); mx = max(mx, d)
    n += 1
print("matched direct-0 calls", n, "missing", miss, "max xy difference of any object (m): %.6f" % mx)
