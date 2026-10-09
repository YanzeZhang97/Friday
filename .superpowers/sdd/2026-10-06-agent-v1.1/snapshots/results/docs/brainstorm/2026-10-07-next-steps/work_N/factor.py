"""Read-only factorisation check: P(call success | target right before act, band) across arms (B0 text, B1 hybrid, B2 agent).
Direct-plan steps with an executed act only. Evaluation-only fields used for analysis."""
import json
from collections import defaultdict
BASE = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for scene in ["scene2", "scene1"]:
    print(f"== {scene}  (direct plan, executed act)  cells: right-target physical success  |  share right before act")
    for arm in ["B0", "B1", "B2"]:
        rows = [json.loads(l) for l in open(f"{BASE}/agent_{scene}_{arm}/steps.eval.jsonl")]
        cnt = defaultdict(lambda: [0, 0, 0])   # right&success, right, acted
        for r in rows:
            if r["plan"] != "direct" or not r.get("attempts"):
                continue
            b = r["band"]; right = bool(r.get("target_right_before_act"))
            for key in (b, "all"):
                cnt[key][2] += 1
                if right:
                    cnt[key][1] += 1; cnt[key][0] += bool(r.get("call_success"))
        line = []
        for b in ["blocked", "tight", "near", "free", "all"]:
            s, n, a = cnt[b]
            line.append(f"{b}: {s}/{n}={s/n:.2f} | {n/a:.2f}" if n else f"{b}: -")
        print(f"  {arm}: " + "   ".join(line))
