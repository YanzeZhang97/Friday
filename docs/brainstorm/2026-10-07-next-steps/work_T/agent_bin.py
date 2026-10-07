"""Read-only: does the agent's own clearance_bin (belief-based, agent-visible) predict the direct branch outcome and which prep helps?"""
import json, sys, os
from collections import Counter, defaultdict
ROOT = sys.argv[1]
def load(p):
    return [json.loads(l) for l in open(p)]
for scene in ("scene1", "scene2"):
    for arm in ("B2",):
        d = os.path.join(ROOT, f"agent_{scene}_{arm}")
        sa = load(os.path.join(d, "steps.jsonl"))
        plans = load(os.path.join(d, "plans.eval.jsonl"))
        st = defaultdict(dict); band = {}
        for r in plans:
            st[(r["layout_id"], r["k"])][r["plan"]] = bool(r["success"]); band[(r["layout_id"], r["k"])] = r["band"]
        abin = {}
        grasp_ok = {}
        for r in sa:
            if r["plan"] == "direct" and r["call_index"] == 0:
                key = (r["layout_id"], r["k"])
                abin[key] = r["clearance_bin"]
                acts = [a for a in r["actions"] if a["routine"] in ("Act", "ActRaised")]
                grasp_ok[key] = [a.get("result", {}).get("grasp_ok_leaders") for a in acts]
        tab = defaultdict(lambda: [0, 0, 0, 0, 0])
        for key in st:
            b = abin.get(key)
            t = tab[b]
            t[0] += 1; t[1] += st[key].get("direct", False); t[2] += st[key].get("prep_o1", False); t[3] += st[key].get("prep_o2", False); t[4] += any(st[key].values())
        print(f"== {scene} {arm}: agent clearance_bin of the direct step -> branch success rates")
        for b, t in sorted(tab.items(), key=lambda x: str(x[0])):
            print(f"   {str(b):8s} n={t[0]:3d} direct {t[1]/t[0]:.3f} o1 {t[2]/t[0]:.3f} o2 {t[3]/t[0]:.3f} best {t[4]/t[0]:.3f}")
        cross = Counter((band[k], abin.get(k)) for k in st)
        print("   eval band x agent bin:", dict(cross))
        # does grasp_ok_leaders (the agent's own planner rollout on its belief) predict direct success?
        g = Counter()
        for key in st:
            gl = grasp_ok.get(key) or [None]
            g[(gl[0], st[key].get("direct", False))] += 1
        print("   (agent rollout grasp_ok on first act, direct success):", dict(g))
