import json, collections
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
def acts(s):
    return [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
for run in ["agent_scene1_B2", "agent_scene2_B2"]:
    P = {}
    for l in open(f"{base}/{run}/plans.eval.jsonl"):
        p = json.loads(l); P[(p["layout_id"], p["k"], p["state_index"], p["plan"])] = p["success"]
    c = collections.Counter(); near = collections.Counter()
    for l in open(f"{base}/{run}/steps.jsonl"):
        s = json.loads(l)
        if s["plan"] != "direct": continue
        a = acts(s)
        if not a or a[0]["result"].get("grasp_ok_leaders") is not False: continue
        k = (s["layout_id"], s["k"], s["state_index"])
        o1, o2 = P[k + ("prep_o1",)], P[k + ("prep_o2",)]
        c["both" if o1 and o2 else "only_o1" if o1 else "only_o2" if o2 else "neither"] += 1
    print(run, "trigger states:", dict(c), "-> a fixed choice (best single neighbour) gets", max(c["both"] + c["only_o1"], c["both"] + c["only_o2"]), "of", sum(c.values()))
