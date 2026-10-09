import json, collections
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
for run in ["agent_scene1_B2", "agent_scene2_B2"]:
    S = [json.loads(l) for l in open(f"{base}/{run}/steps.jsonl")]
    E = [json.loads(l) for l in open(f"{base}/{run}/steps.eval.jsonl")]
    n = 0; c = collections.Counter(); ex = None
    for s, e in zip(S, E):
        for i, a in enumerate(s["actions"]):
            r = a.get("result")
            if isinstance(r, dict) and r.get("retry") == "leader refuted":
                n += 1
                cl = a.get("contact_learning")
                att = e["attempts"]
                # which attempt index is this act among executed attempts
                k = sum(1 for b in s["actions"][:i] if isinstance(b.get("result"), dict) and b["result"].get("acted"))
                right = att[k]["leader_landing"] == s["target"] if k < len(att) else None
                c[(f"leader_right={right}", f"status_before={r.get('status_before_act')}", f"contact_learning={'yes' if cl else 'no'}", f"next={s['outcome_agent']}")] += 1
                if ex is None and cl: ex = (a.get("contact_learning"), s["verdict"])
    print("=====", run, "refutations", n)
    for k in sorted(c, key=str): print("  ", k, c[k])
    print("  example contact_learning:", json.dumps(ex)[:800] if ex else None)
