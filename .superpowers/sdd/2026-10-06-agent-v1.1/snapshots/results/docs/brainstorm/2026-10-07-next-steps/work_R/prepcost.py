import json, collections, statistics as st
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for run in ["agent_scene1_B2", "agent_scene2_B2"]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    for role in ("P", "G"):
        sel = [s for s in S if s["dest"] == role]
        comp = collections.defaultdict(float); n = len(sel)
        first = collections.Counter(); status = collections.Counter()
        for s in sel:
            status[s["status_home"]] += 1
            for a in s["actions"]:
                comp[a["routine"]] += float(a.get("cost_s") or 0.0)
            ff = [a for a in s["actions"]]
            first[(ff[0]["routine"], ff[0].get("reason", "")[:30]) if ff else None] += 1
        print(f"== {run} dest={role} steps={n} mean time {sum(s['time_s'] for s in sel)/n:.1f}s; mean cost by routine:", {k: round(v / n, 1) for k, v in comp.items()})
        print("   status_home:", dict(status))
        print("   first action:", first.most_common(5))
