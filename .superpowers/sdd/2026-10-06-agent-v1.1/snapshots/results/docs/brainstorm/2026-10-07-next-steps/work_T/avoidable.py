"""Read-only: (1) failed plan rows avoidable by choosing another supplied branch of the same state; (2) reactive policy with an agent-visible
nearest-neighbour choice (positions from the agent's own logged geometry, no truth); (3) costs."""
import json, sys, os, math, statistics
from collections import Counter, defaultdict
ROOT = sys.argv[1]
def load(p):
    return [json.loads(l) for l in open(p)]
for scene in ("scene1", "scene2"):
    for arm in ("B2",):
        d = os.path.join(ROOT, f"agent_{scene}_{arm}")
        plans = load(os.path.join(d, "plans.eval.jsonl"))
        se = load(os.path.join(d, "steps.eval.jsonl"))
        sa = load(os.path.join(d, "steps.jsonl"))
        st = defaultdict(dict); band = {}
        for r in plans:
            st[(r["layout_id"], r["k"])][r["plan"]] = bool(r["success"]); band[(r["layout_id"], r["k"])] = r["band"]
        # failure class of each failed plan row: last step's failure stage
        stage = {}
        for r in se:
            key = (r["layout_id"], r["k"], r["plan"])
            stage.setdefault(key, []).append((r["call_index"], r["failure_stage"], r["outcome_agent"]))
        failed = [(r["layout_id"], r["k"], r["plan"]) for r in plans if not r["success"]]
        avoid = Counter(); allfail = Counter()
        for (lid, k, pl) in failed:
            others = [p for p in ("direct", "prep_o1", "prep_o2") if p != pl]
            last = sorted(stage[(lid, k, pl)])[-1]
            cls = last[1] if last[2] == "failure" else last[2]
            if any(st[(lid, k)].get(p, False) for p in others):
                avoid[cls] += 1
            else:
                allfail[cls] += 1
        print(f"== {scene} {arm}: failed plan rows {len(failed)} ; avoidable by another branch: {sum(avoid.values())} {dict(avoid)} ; not avoidable: {sum(allfail.values())} {dict(allfail)}")
        # agent-visible positions
        pos = {}
        t_ok = {}
        for r in sa:
            key = (r["layout_id"], r["k"])
            g = r.get("geometry")
            if g is None: continue
            if r["plan"] == "direct" and r["call_index"] == 0:
                pos[(key, "T")] = g["center"][:2]
            if r["plan"] == "prep_o1" and r["call_index"] == 0:
                pos[(key, "O1")] = g["center"][:2]
            if r["plan"] == "prep_o2" and r["call_index"] == 0:
                pos[(key, "O2")] = g["center"][:2]
        dfail = {}
        for r in se:
            if r["plan"] == "direct":
                dfail[(r["layout_id"], r["k"])] = r["failure_stage"] in ("grasp_plan", "transport_plan") and not r["call_success"]
        res = Counter(); n = 0; choice_right = Counter()
        for key in st:
            n += 1
            have = all((key, x) in pos for x in ("T", "O1", "O2"))
            if have:
                t = pos[(key, "T")]
                d1 = math.dist(t, pos[(key, "O1")]); d2 = math.dist(t, pos[(key, "O2")])
                ch = "prep_o1" if d1 <= d2 else "prep_o2"
            else:
                ch = None
            ok_direct = st[key].get("direct", False)
            if ok_direct:
                res["direct_ok"] += 1
            elif dfail.get(key):
                if ch is None:
                    res["no_pos"] += 1
                else:
                    res["react_nearest_ok" if st[key].get(ch, False) else "react_nearest_fail"] += 1
                    o1, o2 = st[key].get("prep_o1", False), st[key].get("prep_o2", False)
                    if o1 != o2:
                        choice_right["right" if st[key].get(ch) else "wrong"] += 1
                    else:
                        choice_right["both_same(%s)" % o1] += 1
            else:
                res["direct_exec_fail"] += 1
        print(f"   reactive with agent-visible nearest neighbour: success {(res['direct_ok'] + res['react_nearest_ok'])/n:.3f}  detail {dict(res)}; neighbour choice when the two preps differ: {dict(choice_right)}")
