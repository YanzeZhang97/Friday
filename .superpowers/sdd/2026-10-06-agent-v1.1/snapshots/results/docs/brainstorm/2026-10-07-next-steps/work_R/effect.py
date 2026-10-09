"""Per state: direct-branch target call vs prep-branch calls. Agent-visible: grasp_ok_leaders before each act, outcome, clearance_bin.
Eval: band. Measures the realised effect of a Clear (prep) on the target's belief-world grasp feasibility."""
import json, collections, sys
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
def acts(s):
    return [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
def first_gok(s):
    a = acts(s)
    return None if not a else a[0]["result"].get("grasp_ok_leaders")
for run in sys.argv[1:]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    st = collections.defaultdict(lambda: collections.defaultdict(dict))
    for s, e in zip(S, E):
        st[(s["layout_id"], s["k"], s["state_index"])][s["plan"]][s["call_index"]] = (s, e)
    print("=====", run)
    # role table
    role = collections.Counter()
    for key, br in st.items():
        for plan, calls in br.items():
            for ci, (s, e) in calls.items():
                r = "target" if s["dest"] == "G" else "prep"
                role[(plan, ci, r, s["outcome_agent"])] += 1
    for k in sorted(role): print("  ", k, role[k])
    # effect: states whose direct target act had grasp_ok False
    eff = collections.Counter()
    for key, br in st.items():
        d = br.get("direct", {}).get(0)
        if d is None: continue
        g = first_gok(d[0]); band = d[1]["band"]
        for plan in ("prep_o1", "prep_o2"):
            c = br.get(plan, {})
            p0 = c.get(0); t1 = c.get(1)
            prep_ok = p0 is not None and p0[0]["outcome_agent"] == "success"
            tg = None if t1 is None else first_gok(t1[0])
            tout = None if t1 is None else t1[0]["outcome_agent"]
            eff[(f"direct_gok={g}", plan, f"prep_ok={prep_ok}", f"target_gok={tg}", f"target={tout}")] += 1
    print("  effect of a Clear on the target (direct grasp_ok_leaders x prep branch):")
    for k in sorted(eff, key=str): print("    ", k, eff[k])
