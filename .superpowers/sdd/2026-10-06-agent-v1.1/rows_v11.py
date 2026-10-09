"""Counts "from the rows" for the v1.1 results document (v1.1 workspace; reads outputs/pilot/agent11_* and the v1 agent_* tables only; writes nothing
under outputs/). Mirrors the counts the v1 results document took from the rows. Usage: python3 -I rows_v11.py > rows_v11.txt"""
import json, os, statistics as st
from collections import Counter, defaultdict
R = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
ARMS = ["B0", "B1", "B2", "B2rep", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive", "ask3", "ask10", "ask100"]
NSTATES = {"scene2": 144, "scene1": 336}
def rows(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
def load(scene, arm, prefix="agent11_"):
    d = os.path.join(R, f"{prefix}{scene}_{arm}")
    return {"dir": d, "steps": rows(os.path.join(d, "steps.jsonl")), "seval": rows(os.path.join(d, "steps.eval.jsonl")), "plans": rows(os.path.join(d, "plans.jsonl")),
            "peval": rows(os.path.join(d, "plans.eval.jsonl"))}
def ep_key(r): return (r["layout_id"], r["k"], r["plan"])
def agent_time(step):
    t = 0.0
    for a in step.get("actions", []):
        if a["routine"] in ("Act", "ActRaised"): t += sum(c.get("cost_s", 0.0) for c in a.get("pre_checks", []) or [])
        else: t += a.get("cost_s", 0.0) or 0.0
    return t
def q(xs, p): 
    xs = sorted(xs); i = (len(xs) - 1) * p; lo = int(i); hi = min(lo + 1, len(xs) - 1); return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)
def section(t): print("\n" + "=" * 8, t, "=" * 8)

section("J. byte identity against v1 (steps.jsonl / plans.eval.jsonl / steps.eval.jsonl / order.json)")
for scene in ("scene2", "scene1"):
    for arm in ARMS:
        same = []
        for f in ("steps.jsonl", "plans.eval.jsonl", "steps.eval.jsonl", "plans.jsonl", "order.json"):
            a, b = os.path.join(R, f"agent11_{scene}_{arm}", f), os.path.join(R, f"agent_{scene}_{arm}", f)
            same.append(f.split(".")[0] + ("=" if open(a, "rb").read() == open(b, "rb").read() else "!="))
        print(scene, arm, " ".join(same))

for scene in ("scene2", "scene1"):
    n_states = NSTATES[scene]
    B2 = load(scene, "B2"); B0 = load(scene, "B0"); B1 = load(scene, "B1")
    section(f"{scene}: B. failure classes per plan (B0, B1, B2)")
    for arm, D in (("B0", B0), ("B1", B1), ("B2", B2)):
        by_ep = defaultdict(list)
        for s in D["seval"]: by_ep[ep_key(s)].append(s)
        cls = Counter(); stages = Counter(); succ = 0
        for p in D["peval"]:
            if p["success"]: succ += 1; continue
            ss = sorted(by_ep[ep_key(p)], key=lambda s: s["call_index"])
            if any(s.get("acted_on_wrong") for s in ss): cls["wrong target"] += 1
            elif any(s.get("outcome_agent") in ("abstained", "infeasible") for s in ss): cls["stopped without acting"] += 1
            elif any(s.get("outcome_agent") == "ambiguous" for s in ss): cls["stopped ambiguous"] += 1
            elif p.get("side_effect_violation") and all(s.get("call_success") for s in ss): cls["side effect only"] += 1
            else:
                cls["physical failure, right target"] += 1
                bad = [s for s in ss if not s.get("call_success")]; stages[(bad[0].get("failure_stage") if bad else "?")] += 1
        print(arm, "success", succ, dict(cls), "stages", dict(stages.most_common()))

    section(f"{scene}: C. doubts and first actions (B2)")
    steps = B2["steps"]; status = Counter(s.get("status_home") for s in steps); print("status at start:", dict(status), "steps", len(steps))
    first = defaultdict(Counter); thirds = defaultdict(Counter)
    for s in steps:
        if s.get("status_home") == "confirmed" or not s.get("actions"): continue
        a0 = s["actions"][0]; r = a0["routine"] + (" (search)" if a0.get("search") or (a0.get("params") or {}).get("search") else "")
        first[s.get("status_home")][r] += 1
        third = "first" if s["state_index"] < n_states / 3 else ("last" if s["state_index"] >= 2 * n_states / 3 else "middle"); thirds[third][a0["routine"]] += 1
    for k, v in first.items(): print("  first action, status", k, ":", dict(v), "total", sum(v.values()))
    for k in ("first", "middle", "last"): print("  thirds", k, dict(thirds[k]), "total", sum(thirds[k].values()))
    doubts = [s for s in steps if s.get("status_home") != "confirmed"]
    res = [sum(1 for a in s["actions"] if a["routine"] == "AskUser" or (a["routine"] == "VerifyMarked") or (a["routine"] == "ObserveView" and (a.get("result") or {}).get("available"))) for s in doubts]
    qs = [sum(1 for a in s["actions"] if a["routine"] == "AskUser") for s in doubts]
    at = [agent_time(s) for s in doubts]
    print("  per doubt: resolution actions mean %.2f, questions mean %.2f, agent time median %.1f mean %.1f (n %d)" % (st.mean(res), st.mean(qs), st.median(at), st.mean(at), len(doubts)))

    section(f"{scene}: D. routines (B2)")
    vm = [a for s in steps for a in s["actions"] if a["routine"] == "VerifyMarked"]
    print("VerifyMarked:", len(vm), "confirmed (status_after confirmed):", sum(1 for a in vm if (a.get("result") or {}).get("status_after") == "confirmed"), "resolves flag:", sum(1 for a in vm if (a.get("result") or {}).get("resolves")), "asked nothing (no answers):", sum(1 for a in vm if not a.get("answers")), "cost of those:", sum(a.get("cost_s", 0) for a in vm if not a.get("answers")))
    ov = [a for s in steps for a in s["actions"] if a["routine"] == "ObserveView"]
    srch = [a for a in ov if a.get("search") or (a.get("params") or {}).get("search")]; dbt = [a for a in ov if a not in srch]
    avail = lambda L: sum(1 for a in L if (a.get("result") or {}).get("available"))
    print("ObserveView:", len(ov), "| on doubts:", len(dbt), "available", avail(dbt), "confirmed", sum(1 for a in dbt if (a.get("result") or {}).get("status_after") == "confirmed"), "resolves flag", sum(1 for a in dbt if (a.get("result") or {}).get("resolves")), "| search:", len(srch), "available", avail(srch), "views:", dict(Counter((a.get("result") or {}).get("view") for a in srch)))
    unav = [a for a in ov if not (a.get("result") or {}).get("available")]
    print("  unavailable:", len(unav), "ik failed:", sum(1 for a in unav if (a.get("result") or {}).get("ik_ok") is False), "blocked by hypothesis:", sum(1 for a in unav if (a.get("result") or {}).get("blocked_by_hypothesis")))
    print("  status after a doubt view:", dict(Counter((a.get("result") or {}).get("status_after") for a in dbt)), "| after a search view:", dict(Counter((a.get("result") or {}).get("status_after") for a in srch)))
    ask = [a for s in steps for a in s["actions"] if a["routine"] == "AskUser"]
    kinds = Counter((a.get("result") or {}).get("kind") for a in ask)
    ans = Counter(); undrawn = 0
    for a in ask:
        r = a.get("result") or {}; an = r.get("answer")
        lab = an if an in ("none", "cannot tell", "yes", "no", None) else "letter"; ans[(r.get("kind"), lab)] += 1
        if an == "cannot tell": undrawn += 1
    print("AskUser:", len(ask), "kinds", dict(kinds), "answers", {f"{k[0]}:{k[1]}": v for k, v in ans.items()})
    acts = [(s, a) for s in steps for a in s["actions"] if a["routine"] in ("Act", "ActRaised")]
    retry = Counter((a.get("result") or {}).get("retry") for s, a in acts if (a.get("result") or {}).get("retry"))
    print("Act/ActRaised actions:", len(acts), "retries:", dict(retry), "| steps with a 2nd attempt:", sum(1 for s in B2["seval"] if len(s.get("attempts") or []) > 1), "| blocked first act:", sum(1 for s in steps if s["actions"] and s["actions"][0]["routine"] in ("Act", "ActRaised") and (s["actions"][0].get("result") or {}).get("blocked")), "| steps with grasp_attempts 1:", sum(1 for s in steps if s.get("grasp_attempts") == 1))
    print("  parked (unperceived non-empty) act actions:", sum(1 for s, a in acts if (a.get("result") or {}).get("unperceived")))
    print("  step outcomes:", dict(Counter(s.get("outcome_agent") for s in steps)))
    hb = Counter(("home_only" in (s.get("geometry") or {}), (s.get("geometry") or {}).get("home_only")) for s in steps if s.get("acted")); print("  geometry.home_only over acted steps:", dict(hb))

    section(f"{scene}: E. questions, proactive (B2)")
    print("in-loop questions:", len(ask), "episodes with >= 1:", sum(1 for p in B2["plans"] if p.get("questions", 0) > 0), "of", len(B2["plans"]))
    pro = [(s["call_id"], p) for s in steps for p in (s.get("proactive") or [])]
    for cid, p in pro: print("  proactive", p.get("id"), "in", cid, "answers", p.get("answers"), "bound", json.dumps(p.get("bound"))[:200])
    for arm in ("B2-noask", "ask3"):
        D = load(scene, arm); pro2 = [(s["call_id"], p.get("id"), p.get("answers")) for s in D["steps"] for p in (s.get("proactive") or [])]; print("  ", arm, "proactive:", pro2[:4])

    section(f"{scene}: F. time per episode (B2, B1)")
    def ep_times(D):
        agent = defaultdict(float); total = defaultdict(float)
        for s in D["steps"]: agent[ep_key(s)] += agent_time(s); total[ep_key(s)] += s.get("time_s", 0.0) or 0.0
        keys = [ep_key(p) for p in D["plans"]]; return [agent[k] for k in keys], [total[k] for k in keys]
    a2, t2 = ep_times(B2); a1, t1 = ep_times(B1)
    print("B2 agent time per episode: median %.2f mean %.2f; share <= 6 s %.3f; total median %.3f mean %.2f (n %d)" % (st.median(a2), st.mean(a2), sum(1 for x in a2 if x <= 6.0) / len(a2), st.median(t2), st.mean(t2), len(a2)))
    print("B1 total time per episode: median %.3f mean %.2f" % (st.median(t1), st.mean(t1)))

    section(f"{scene}: G. sweep first actions (ask3/ask10/ask100, B2 on k = 0)")
    for arm in ("ask3", "ask10", "ask100", "B2"):
        D = load(scene, arm); ss = [s for s in D["steps"] if arm != "B2" or s["k"] == 0]
        fa = Counter(s["actions"][0]["routine"] for s in ss if s.get("status_home") != "confirmed" and s["actions"])
        agent = defaultdict(float)
        for s in ss: agent[ep_key(s)] += agent_time(s)
        vals = list(agent.values()) or [0]
        print(arm, "doubts' first action", dict(fa), "total", sum(fa.values()), "| agent time per episode median %.1f mean %.1f" % (st.median(vals), st.mean(vals)))

    section(f"{scene}: H. calibration by entry (B2 updates), table and knowledge after the run")
    ups = [u for s in steps for u in (s.get("updates") or [])]
    bins = defaultdict(Counter); binstat = defaultdict(lambda: [0, 0.0, 0.0])
    for u in ups:
        b = min(int(u["p_before"] * 10), 9); bins[b][u["routine"]] += 1; x = binstat[b]; x[0] += 1; x[1] += u["p_before"]; x[2] += 1.0 if u.get("success") else 0.0
    for b in sorted(bins): x = binstat[b]; print(f"  bin {b/10:.1f}-{(b+1)/10:.1f}: n {x[0]} predicted {x[1]/x[0]:.3f} realised {x[2]/x[0]:.3f} | {dict(bins[b].most_common())}")
    act = [u for u in ups if u["routine"] == "Act.success"]
    ab = defaultdict(lambda: [0, 0.0, 0.0])
    for u in act: b = min(int(u["p_before"] * 10), 9); x = ab[b]; x[0] += 1; x[1] += u["p_before"]; x[2] += 1.0 if u.get("success") else 0.0
    print("  Act.success bins:", {f"{b/10:.1f}": (x[0], round(x[1]/x[0], 3), round(x[2]/x[0], 3)) for b, x in sorted(ab.items())})
    low = [u for u in act if u["p_before"] < 0.7]; print("  Act.success below 0.7: n %d predicted %.3f realised %.3f" % (len(low), st.mean([u["p_before"] for u in low]) if low else 0, st.mean([1.0 if u.get("success") else 0.0 for u in low]) if low else 0))
    resv = [u for u in ups if u["routine"].endswith(".resolves")]; print("  resolve entries: n %d, below 0.7: %d" % (len(resv), sum(1 for u in resv if u["p_before"] < 0.7)))
    print("  routines updated:", dict(Counter(u["routine"] for u in ups)))
    cap = json.load(open(os.path.join(B2["dir"], "store/capability.json"))); n0 = cap.get("n0")
    print("  table entries:", len(cap["entries"]), "n0", n0)
    for e in sorted(cap["entries"], key=lambda e: e["key"]):
        p = e["alpha"] / (e["alpha"] + e["beta"]); print(f"    {e['key']}: p {p:.3f}, n {e['n']:.1f}, updates {e['n'] - (n0 or 10):.1f}")
    kn = json.load(open(os.path.join(B2["dir"], f"store/knowledge_{scene}.json")))
    print("  knowledge: bindings", {k: v.get("shape_bin") for k, v in kn.get("bindings", {}).items()}, "facts", kn.get("facts"), "extents", {k: len(v) for k, v in kn.get("extents", {}).items()}, "clarified", kn.get("clarified"))

    section(f"{scene}: I. yes/no table, raised steps, refutations, side effects, E-5 spread (B2 and k = 1 arms)")
    def yesno(D):
        ev_by = {s["call_id"]: s for s in D["seval"]}; c = Counter(); n_with = 0
        for s in D["steps"]:
            v = s.get("verdict") or {}; yn = [e for e in (v.get("evidence") or []) if e.get("kind") == "vlm_yesno_wrist"]
            if not yn: continue
            n_with += 1; ans = yn[-1].get("payload", {}).get("answer"); e = ev_by.get(s["call_id"]); att = (e or {}).get("attempts") or []
            landing = att[-1].get("leader_landing") if att else None; right = landing == s.get("target")
            c[("right" if right else "wrong", ans)] += 1
        return n_with, c
    n_with, c = yesno(B2); print("B2 wrist yes/no in final verdict:", n_with, "of", len(steps), {f"{k[0]}:{k[1]}": v for k, v in sorted(c.items())})
    pooled = Counter(); 
    for arm in ARMS[4:]:
        _, c2 = yesno(load(scene, arm)); pooled.update(c2)
    print("pooled nine k = 1 arms:", {f"{k[0]}:{k[1]}": v for k, v in sorted(pooled.items())})
    raised = [s for s in steps if s.get("raised") or any(a["routine"] == "ActRaised" for a in s["actions"])]
    print("raised steps:", len(raised), "outcomes", dict(Counter(s.get("outcome_agent") for s in raised)), "| ActRaised actions", sum(1 for s in steps for a in s["actions"] if a["routine"] == "ActRaised"))
    ev_by = {s["call_id"]: s for s in B2["seval"]}
    ref = []
    for s in steps:
        for i, a in enumerate([a for a in s["actions"] if a["routine"] in ("Act", "ActRaised")]):
            if (a.get("result") or {}).get("retry") == "leader refuted":
                att = (ev_by.get(s["call_id"]) or {}).get("attempts") or []; landing = att[i].get("leader_landing") if i < len(att) else None
                ref.append((s["call_id"], landing == s.get("target"), s.get("outcome_agent")))
    print("closed-on-nothing refutations:", len(ref), "leader right:", sum(1 for r in ref if r[1]), "outcomes", dict(Counter(r[2] for r in ref)))
    print("wrong-target steps:", [(s["call_id"], s.get("outcome_agent")) for s in B2["seval"] if s.get("acted_on_wrong")])
    for arm, D in (("B0", B0), ("B1", B1), ("B2", B2)):
        se = [p for p in D["peval"] if p.get("side_effect_violation")]; print(f"side-effect plans {arm}: {len(se)}, of which every call succeeded: {sum(1 for p in se if p.get('raw_success'))}")
    def tot_k0(D):
        total = defaultdict(float)
        for s in D["steps"]:
            if s["k"] == 0: total[ep_key(s)] += s.get("time_s", 0.0) or 0.0
        return [total[ep_key(p)] for p in D["plans"] if p["k"] == 0]
    for arm, D in (("B2 (k=0)", B2), ("B2-fixed", load(scene, "B2-fixed"))):
        xs = tot_k0(D); print(f"E-5 spread {arm}: n {len(xs)} median {st.median(xs):.3f} q1 {q(xs, .25):.2f} q3 {q(xs, .75):.2f} IQR {q(xs, .75) - q(xs, .25):.1f}")
    for arm in ("B2-fixed", "B2-frozen"):
        D = load(scene, arm); ov2 = [a for s in D["steps"] for a in s["actions"] if a["routine"] == "ObserveView" and not (a.get("search") or (a.get("params") or {}).get("search"))]
        vm2 = [a for s in D["steps"] for a in s["actions"] if a["routine"] == "VerifyMarked"]
        print(f"  {arm}: doubt views {len(ov2)} available {avail(ov2)} confirmed {sum(1 for a in ov2 if (a.get('result') or {}).get('status_after') == 'confirmed')}; marked checks {len(vm2)} confirmed {sum(1 for a in vm2 if (a.get('result') or {}).get('status_after') == 'confirmed')}")
    for arm in ("ask3", "ask10"):
        D = load(scene, arm); vm2 = [a for s in D["steps"] for a in s["actions"] if a["routine"] == "VerifyMarked"]; print(f"  {arm}: marked checks {len(vm2)}, asked nothing {sum(1 for a in vm2 if not a.get('answers'))}")
