"""Read-only diagnosis: where do the recovery handlers lose? Full2 (k = 3) vs A0-2 (k = 1, --recovery off) paired on k = 0; and every Full2 step in which a handler ran."""
import collections, json, sys
F = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent12"

def rows(p):
    return [json.loads(l) for l in open(p) if l.strip()]

def load(sc, arm):
    d = f"{F}_{sc}_{arm}"
    pe = {(r["layout_id"], r["k"], r["plan"]): r for r in rows(f"{d}/plans.eval.jsonl") if not r.get("invalid")}
    pl = {(r["layout_id"], r["k"], r["plan"]): r for r in rows(f"{d}/plans.jsonl") if not r.get("invalid")}
    chosen = {}
    for key, p in pl.items():
        if (p.get("chosen_plan") or "direct") == key[2]:
            chosen[(key[0], key[1])] = (p, pe[key])
    st = collections.defaultdict(list)
    for r in rows(f"{d}/steps.jsonl"):
        st[(r["layout_id"], r["k"], r["plan"])].append(r)
    se = collections.defaultdict(list)
    for r in rows(f"{d}/steps.eval.jsonl"):
        se[(r["layout_id"], r["k"], r["plan"])].append(r)
    return chosen, st, se

def handler_trace(steps, evals):
    """per step of the chosen plan: handlers and retries, with the attempt outcomes."""
    out = []
    for s, e in zip(steps, evals):
        h = []
        for a in s["actions"]:
            res = a.get("result") if isinstance(a.get("result"), dict) else {}
            if a.get("handler"):
                h.append("clear:" + str(a["handler"].get("moved") or a["handler"].get("skipped")))
            if res.get("retry"):
                h.append("retry:" + res["retry"])
            if a.get("after_handler"):
                h.append("after:" + a["after_handler"])
        att = [(x.get("handler") or "act") + ("+" if x["leader_landing"] == s["target"] else "-") for x in e["attempts"]]
        out.append({"target": s["target"], "outcome": s["outcome_agent"], "fail": e.get("failure_stage"), "attempts": att, "h": h, "q": s["questions"], "wrong": e.get("acted_on_wrong")})
    return out

for sc in ("scene2", "scene1"):
    cF, stF, seF = load(sc, "Full2"); cA, stA, seA = load(sc, "A02")
    keys = sorted(k for k in cF if k[1] == 0 and k in cA)
    diff = []; same_no_handler = 0; same_handler = 0; n_handler = 0; n_plan_diff = 0
    by_class = collections.Counter()
    for key in keys:
        pF, eF = cF[key]; pA, eA = cA[key]
        trF = handler_trace(stF[(key[0], key[1], pF["plan"])], seF[(key[0], key[1], pF["plan"])])
        trA = handler_trace(stA[(key[0], key[1], pA["plan"])], seA[(key[0], key[1], pA["plan"])])
        hF = any(x["h"] for x in trF); hA = any(x["h"] for x in trA)
        n_handler += hF
        plan_diff = pF["plan"] != pA["plan"]; n_plan_diff += plan_diff
        sF, sA = bool(eF["success"]), bool(eA["success"])
        cls = ("plan_diff" if plan_diff else ("handler" if hF else "no_handler"))
        by_class[(cls, "F>A" if sF > sA else "F<A" if sF < sA else "same")] += 1
        if sF != sA:
            diff.append((key[0], pF["plan"], pA["plan"], sF, sA, trF, trA))
    print(f"\n=== {sc}: {len(keys)} paired k=0 states; handler ran in Full2 in {n_handler}; plan differs in {n_plan_diff}")
    for (cls, d), n in sorted(by_class.items()):
        print(f"   {cls:12s} {d:5s} {n}")
    print("   --- states with differing success")
    for lay, plF, plA, sF, sA, trF, trA in diff:
        print(f"   {lay} Full2[{plF}] {'OK ' if sF else 'FAIL'} vs A0-2[{plA}] {'OK ' if sA else 'FAIL'}")
        for t in trF: print(f"       F {t['target']:>16s} {t['outcome']:9s} fail={t['fail']} att={t['attempts']} h={t['h']} q={t['q']}")
        for t in trA: print(f"       A {t['target']:>16s} {t['outcome']:9s} fail={t['fail']} att={t['attempts']} h={t['h']} q={t['q']}")
    # every Full2 step with a handler (all k)
    print("   --- Full2 handler steps (all k)")
    agg = collections.Counter()
    for key, (p, e) in cF.items():
        for t in handler_trace(stF[(key[0], key[1], p["plan"])], seF[(key[0], key[1], p["plan"])]):
            for h in t["h"]:
                if h.startswith("clear:") or h.startswith("retry:"):
                    agg[(h.split(":")[0] + ":" + ("clear" if h.startswith("clear:") else h.split(":",1)[1]), t["outcome"])] += 1
    for k, n in sorted(agg.items()): print(f"   {k[0]:40s} step outcome {k[1]:9s} {n}")
    # A0-2 retries (recovery off)
    print("   --- A0-2 retry steps (k=0)")
    agg = collections.Counter()
    for key, (p, e) in cA.items():
        for t in handler_trace(stA[(key[0], key[1], p["plan"])], seA[(key[0], key[1], p["plan"])]):
            for h in t["h"]:
                agg[(h, t["outcome"])] += 1
    for k, n in sorted(agg.items()): print(f"   {k[0]:40s} step outcome {k[1]:9s} {n}")
