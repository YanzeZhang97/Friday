"""Read-only: the blocked path under recovery off (A0-2, A0) vs the handler path (Full2, Full): outcomes, failure stages, the relocation's own success, costs."""
import collections, json
F = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent12"
def rows(p): return [json.loads(l) for l in open(p) if l.strip()]
def chosen_keys(d):
    pl = rows(f"{d}/plans.jsonl"); return {(r["layout_id"], r["k"], r["plan"]) for r in pl if not r.get("invalid") and (r.get("chosen_plan") or "direct") == r["plan"]}
for sc in ("scene1", "scene2"):
    for arm in ("Full2", "A02", "Full", "A0"):
        d = f"{F}_{sc}_{arm}"; ck = chosen_keys(d)
        st = [r for r in rows(f"{d}/steps.jsonl") if (r["layout_id"], r["k"], r["plan"]) in ck]
        se = {r["call_id"]: r for r in rows(f"{d}/steps.eval.jsonl")}
        ce = collections.defaultdict(list)
        for r in rows(f"{d}/calls.eval.jsonl"): ce[r.get("call_id") or r.get("step_call_id")].append(r)
        n_blocked = 0; out_blocked = collections.Counter(); fail_after = collections.Counter(); h_cost = []; reloc = collections.Counter(); hand_steps = 0
        for s in st:
            if s.get("blocked"):
                n_blocked += 1; out_blocked[s["outcome_agent"]] += 1
                e = se[s["call_id"]]
                hs = [a for a in s["actions"] if a.get("handler")]
                if hs:
                    hand_steps += 1; fail_after[("handler", e.get("failure_stage") or s["outcome_agent"])] += 1
                    h_cost.append(sum(a["cost_s"] for a in hs))
                    for c in ce.get(s["call_id"], []):
                        aid = c.get("attempt_id", "")
                        if aid.endswith("-h"): reloc[("reloc", c.get("success"), c.get("failure_stage"))] += 1
                else:
                    fail_after[("cheap", e.get("failure_stage") or s["outcome_agent"])] += 1
        print(f"{sc} {arm}: steps {len(st)}, blocked steps {n_blocked}, handler steps {hand_steps}; outcome after blocked {dict(out_blocked)}")
        print(f"    after: {dict(fail_after)}")
        if reloc: print(f"    relocation calls: {dict(reloc)}; handler cost mean {sum(h_cost)/len(h_cost):.1f}s")
    # stores
    for arm in ("Full2", "A02", "Full", "A0"):
        cap = json.load(open(f"{F}_{sc}_{arm}/store/capability.json"))
        ents = cap.get("entries", cap)
        if isinstance(ents, dict):
            items = ents.items()
        else:
            items = [(e.get("key") or f"{e['routine']}|{e.get('condition')}", e) for e in ents]
        print(f"  store {sc} {arm}:")
        for k, v in items:
            ks = k if isinstance(k, str) else str(k)
            if ("Act.success" in ks and ("blocked" in ks or "infeasible" in ks)) or "Handler" in ks:
                print(f"     {ks:70s} {json.dumps(v)[:120]}")
