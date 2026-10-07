"""Read-only: first-attempt physical success given right target (no retry), and failure stages, scene 1 direct plans."""
import json
from collections import defaultdict, Counter
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for scene in ["scene1", "scene2"]:
    print(f"== {scene}")
    for arm in ["B0", "B1", "B2"]:
        steps = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/steps.eval.jsonl")]
        calls = {}
        for l in open(f"{BASE}/agent_{scene}_{arm}/calls.eval.jsonl"):
            c = json.loads(l); calls.setdefault((c["layout_id"], c["k"], c["plan"], c["call_index"]), []).append(c)
        cnt = defaultdict(lambda: [0, 0]); stages = defaultdict(Counter)
        for r in steps:
            if r["plan"] != "direct" or not r.get("attempts") or not r.get("target_right_before_act"):
                continue
            cs = calls.get((r["layout_id"], r["k"], "direct", 0), [])
            if not cs: continue
            first = sorted(cs, key=lambda c: str(c.get("attempt")))[0]
            b = r["band"]
            for key in (b, "all"):
                cnt[key][1] += 1; cnt[key][0] += bool(first["success"])
            if not first["success"]:
                stages[b][first.get("failure_stage")] += 1
        line = []
        for b in ["blocked", "tight", "near", "free", "all"]:
            s, n = cnt[b]
            line.append(f"{b}: {s}/{n}={s/n:.2f}" if n else f"{b}: -")
        print(f"  {arm} first attempt: " + "   ".join(line))
        print(f"      first-attempt failure stages (tight, near, free): {dict(stages['tight'])} {dict(stages['near'])} {dict(stages['free'])}")
