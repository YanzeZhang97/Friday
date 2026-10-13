"""Read-only recounts behind docs/capability-bench-libero-results.md ("from the rows"). Usage: python3 -I rows_bench.py  (from the repository root).
Reads only outputs/pilot/bench_libero_<arm>/ (eval rows, agent rows, stores, logs); changes nothing."""
import collections, json, re, statistics as st
R = "outputs/pilot/bench_libero_"
ARMS = {"full_noask": 1500, "full_ask": 600, "full_noask_F": 300, "frozen_noask": 600}
def rows(p): return [json.loads(l) for l in open(p)]
def load(arm):
    d = R + arm
    plans = {r["layout_id"]: r for r in rows(f"{d}/plans.eval.jsonl")}
    se = {s["layout_id"]: s for s in rows(f"{d}/steps.eval.jsonl")}
    sj = {s["layout_id"]: s for s in rows(f"{d}/steps.jsonl")}
    calls = collections.defaultdict(list)
    for c in rows(f"{d}/calls.eval.jsonl"): calls[c["layout_id"]].append(c)
    eps = {}
    for l in open(f"{d}/store/episodes.jsonl"):
        r = json.loads(l)
        if str(r.get("layout_id", "")).startswith("libero_"): eps.setdefault(r["layout_id"], r)
    return plans, se, sj, calls, eps
def acts_of(s): return [a for a in s["attempts"] if not a["attempt_id"].endswith("-h")]

print("== 1. per-arm verification ==")
ref = json.load(open(R + "full_noask/meta.json"))["code"]
for arm, exp in ARMS.items():
    d = R + arm; m = json.load(open(f"{d}/meta.json"))
    n = {f: sum(1 for _ in open(f"{d}/{f}")) for f in ("plans.eval.jsonl", "plans.jsonl", "steps.eval.jsonl", "steps.jsonl", "calls.eval.jsonl")}
    ids = [r["layout_id"] for r in rows(f"{d}/plans.eval.jsonl")]
    err = sum(1 for f in ("plans.eval.jsonl", "steps.eval.jsonl", "calls.eval.jsonl") for l in open(f"{d}/{f}") if '"error"' in l)
    log = open(f"{d}.log", encoding="utf-8", errors="replace").read().splitlines()
    prog = [l for l in log if re.match(r"^\[ *[0-9.]+s total", l)]; done = [l for l in log if l.startswith("done ")]
    tot = float(re.match(r"^\[ *([0-9.]+)s total", prog[-1]).group(1)); mm = re.search(r";\s*(\d+)/(\d+)\]", prog[-1])
    print(f"{arm:13s} n_states={m['n_states']} (expected {exp}) rows={n} distinct_ids={len(set(ids))} error_fields={err} progress={mm.group(1)}/{mm.group(2)} "
          f"done={'invalid 0' if done and done[-1].endswith('invalid states 0') else 'CHECK'} wall={tot:.0f}s={tot/len(ids):.1f}s/episode code_equal={m['code']==ref} "
          f"stamps_applied={m.get('stamps',{}).get('applied')} memory={m.get('memory')} store_init={m.get('store_init')}")
hot = json.load(open("outputs/pilot/agent12_scene1_Full/store/stamps.json")); cur = json.load(open(R + "full_noask/meta.json"))["stamps"]["current"]
OWN = {"B": "body", "T": "tool", "E": "env"}
def rule(e):
    es = e.get("stamps", {})
    if all(es.get(k) == cur.get(k) for k in ("body", "tool", "env", "family", "privileges")): return "use"
    o = OWN.get(e.get("kind")); return "ignore" if o and es.get(o) != cur.get(o) else "weak_prior"
print("hot-start sidecar by (kind, rule):", dict(collections.Counter((e.get("kind"), rule(e)) for e in hot["entries"].values())))

print("\n== 2. full_noask, 1500 episodes ==")
plans, se, sj, calls, eps = load("full_noask")
ids = sorted(plans)
print("belief objects per episode:", dict(collections.Counter(len((eps[i].get("belief_home") or {}).get("objects") or {}) for i in ids if i in eps)),
      "| planning poses per episode:", dict(collections.Counter(len(((eps[i].get("planner") or {}).get("planning_poses") or {})) for i in ids if i in eps)),
      "| parked:", dict(collections.Counter(len(((eps[i].get("planner") or {}).get("unperceived") or [])) for i in ids if i in eps)))
wrong_eps = [i for i in ids if any(a["leader_landing"] != se[i]["target_name"] for a in acts_of(se[i]))]
print(f"episodes with a target grasp attempt on a wrong body: {len(wrong_eps)} ({len(wrong_eps)/1500:.3f}); by suite {dict(collections.Counter(plans[i]['suite'] for i in wrong_eps))}; acted_on_wrong flag: {sum(bool(se[i]['acted_on_wrong']) for i in ids)}")
pairs = collections.Counter((se[i]["target_name"], a["leader_landing"]) for i in ids for a in acts_of(se[i]) if a["leader_landing"] != se[i]["target_name"])
print("wrong-body grasp attempts by (target -> body):", pairs.most_common(10))
failed = [i for i in ids if not plans[i]["success"]]
attr = collections.Counter(); attr_s = collections.defaultdict(collections.Counter); refused_t = collections.Counter()
for i in failed:
    s = se[i]; t = s["target_name"]; acts = acts_of(s); ac = [c for c in calls[i] if not c["call_id"].endswith("-h")]
    if plans[i].get("raw_success") and plans[i].get("side_effect_violation"): k = "side_effect_only"
    elif acts and acts[-1]["leader_landing"] != t: k = "identity"
    elif ac and ac[-1].get("failure_stage") == "grasp_plan": k = "planner_refused"; refused_t[t] += 1
    elif ac and ac[-1].get("failure_stage") in ("grasp_exec", "lift", "transport_exec"): k = "execution_" + ac[-1]["failure_stage"]
    else: k = "other"
    attr[k] += 1; attr_s[plans[i]["suite"]][k] += 1
print(f"failures {len(failed)} attributed: {dict(attr)}; by suite { {s: dict(c) for s, c in attr_s.items()} }; planner refusals by target {dict(refused_t)}")
print("acted_on_wrong flag among failures:", sum(bool(se[i]["acted_on_wrong"]) for i in failed), "| last grasp on a wrong body:", attr["identity"])
by = collections.defaultdict(list)
for i in ids: by[(sj[i]["status_home"], se[i].get("home_leader_landing") == se[i]["target_name"])].append(plans[i]["success"])
print("status_home x home-leader-right -> n, success:", {f"{k[0]}/{'right' if k[1] else 'wrong'}": (len(v), round(sum(v)/len(v), 3)) for k, v in sorted(by.items(), key=str)})
print("agent verdict vs true success:", dict(collections.Counter((sj[i]["outcome_agent"], plans[i]["success"]) for i in ids)))
tb = collections.Counter()
for i in ids:
    for c in calls[i]:
        if c["call_id"].endswith("-h"): continue
        t = [str(x).replace("_main", "") for x in ((c.get("contact") or {}).get("truth_body") or []) if x]
        tb[("none" if not t else "target" if all(x == c["obj"] for x in t) else "mixed" if c["obj"] in t else "other", c.get("failure_stage"))] += 1
print("target grasps: touched body x failure stage:", tb.most_common())
h = {i: [c["success"] for c in calls[i] if c["call_id"].endswith("-h")] for i in ids}; h = {i: v for i, v in h.items() if v}
print(f"clear-blocker handler: episodes {len(h)}, relocations ok {sum(sum(v) for v in h.values())}/{sum(len(v) for v in h.values())}, episode success after {sum(plans[i]['success'] for i in h)}")
print("no candidate on the true target:", dict(collections.Counter(plans[i]["suite"] for i in ids if se[i]["target_name"] not in (se[i].get("candidate_landings") or {}).values())))
t = json.load(open(R + "full_noask/store/capability.json"))
print("final table: entries", len(t["entries"]), "statuses", dict(collections.Counter(e.get("status", "?") for e in json.load(open(R + "full_noask/store/stamps.json"))["entries"].values())))
for e in sorted(t["entries"], key=lambda e: -e["n"]):
    if e["n"] >= 100: print(f"   {e['key']:75s} p={e['alpha']/(e['alpha']+e['beta']):.2f} n={e['n']:.0f}")
print("   costs:", [(c["key"], round(c["mean"], 1), c["n"]) for c in t["costs"]])

print("\n== 3. the 600 states shared by full_noask, frozen_noask and full_ask ==")
A = {a: load(a) for a in ("full_noask", "frozen_noask", "full_ask")}
common = sorted(set(A["full_noask"][0]) & set(A["frozen_noask"][0]) & set(A["full_ask"][0]))
for name, (plans, se, sj, calls, eps) in A.items():
    rc = collections.Counter(); trans = collections.Counter(); handling = collections.Counter()
    for i in common:
        routines = [a.get("routine") for a in (sj[i].get("actions") or [])]; rc.update(routines)
        t = se[i]["target_name"]; acts = acts_of(se[i]); fr = (acts[-1]["leader_landing"] == t) if acts else None
        trans[("home_right" if se[i].get("home_leader_landing") == t else "home_wrong", "final_right" if fr else "no_act" if fr is None else "final_wrong")] += 1
        kind = "ask" if "AskUser" in routines else "observe" if "ObserveView" in routines else "verify" if "VerifyMarked" in routines else "none"
        if fr is not None: handling[(sj[i]["status_home"], kind, "right" if fr else "wrong")] += 1
    print(f"{name}: success {sum(plans[i]['success'] for i in common)/len(common):.3f}, time {st.mean(plans[i]['time_s'] for i in common):.1f} s; status_home {dict(collections.Counter(sj[i]['status_home'] for i in common))}; "
          f"status_final {dict(collections.Counter(sj[i]['status_final'] for i in common))}\n   routines {dict(rc)}\n   home->final leader {dict(trans)}\n   contested handling (status_home, verification, outcome): {dict(sorted(handling.items()))}")
plans, se, sj, calls, eps = A["full_ask"]
q = collections.Counter(); ans = collections.Counter()
for i in plans:
    for a in (sj[i].get("actions") or []):
        if a.get("routine") == "AskUser": q[a["params"].get("kind")] += 1; ans[str((a.get("result") or {}).get("answer"))] += 1
noact = [i for i in plans if "Infeasible" in [a.get("routine") for a in (sj[i].get("actions") or [])]]
print(f"full_ask questions: {sum(q.values())} kinds {dict(q)} answers {dict(ans)}; no-act episodes {len(noact)} {dict(collections.Counter((plans[i]['suite'], plans[i]['task'].replace('pick_up_the_','').split('_and_')[0]) for i in noact))}; "
      f"same states in full_noask success {sum(A['full_noask'][0][i]['success'] for i in noact)}, frozen_noask {sum(A['frozen_noask'][0][i]['success'] for i in noact)}; "
      f"no candidate on the target there (full_noask rows): {sum(1 for i in noact if A['full_noask'][1][i]['target_name'] not in (A['full_noask'][1][i].get('candidate_landings') or {}).values())}")
