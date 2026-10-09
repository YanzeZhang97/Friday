"""Read-only: where do preparation branches fail (the relocation call vs the target call), and with what stage / identity."""
import json, sys, os
from collections import Counter, defaultdict
ROOT = sys.argv[1]
def load(p):
    return [json.loads(l) for l in open(p)]
for scene in ("scene1", "scene2"):
    for arm in ("B1", "B2"):
        d = os.path.join(ROOT, f"agent_{scene}_{arm}")
        se = load(os.path.join(d, "steps.eval.jsonl"))
        plans = load(os.path.join(d, "plans.eval.jsonl"))
        targets = Counter((r["plan"], r["call_index"], r["target"]) for r in se)
        print(f"== {scene} {arm}  call targets: {dict(targets)}")
        for pl in ("prep_o1", "prep_o2"):
            rows = [r for r in se if r["plan"] == pl]
            by_key = defaultdict(list)
            for r in rows:
                by_key[(r["layout_id"], r["k"])].append(r)
            fail_at = Counter()
            for key, rs in by_key.items():
                rs = sorted(rs, key=lambda r: r["call_index"])
                first = rs[0]
                if first["outcome_agent"] != "success" or not first["call_success"]:
                    # relocation call failed (or ended without success)
                    fail_at[("reloc", first["outcome_agent"], first["failure_stage"], "wrong" if first["acted_on_wrong"] else "right")] += 1
                elif len(rs) > 1:
                    t = rs[1]
                    if t["outcome_agent"] != "success" or not t["call_success"]:
                        fail_at[("target", t["outcome_agent"], t["failure_stage"], "wrong" if t["acted_on_wrong"] else "right")] += 1
                    else:
                        fail_at[("ok",)] += 1
                else:
                    fail_at[("reloc ok, no target call",)] += 1
            n = len(by_key)
            print(f"   {pl}: states {n}")
            for k, v in fail_at.most_common(12):
                print(f"      {v:4d}  {k}")
