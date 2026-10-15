"""Agent A's review of v1.2 commits 2-3 (2026-10-14): the counts behind findings R-1 ... R-6 of docs/capability-agent-v12-review-A.md,
read from the living-room chain's rows and stores only (outputs/pilot/agent12_<scene>_{Full,Fullforced}; read-only, no GPU).
Run from the repository root: python3 -I .superpowers/sdd/2026-10-14-review-A/check_full.py"""
import json, collections

EPS = 0.02


def rows(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def choose(cands, p_inf):
    """plan_choice.choose_plan's rule on the logged plan_candidates, with an `infeasible` conclusion scored at p_inf instead of the Act prior."""
    sc = []
    for c in cands:
        p = 1.0
        for call in c["calls"]:
            p *= call["p_identity"] * (p_inf if call["conclusion"] == "infeasible" else call["p_act"])
        sc.append((c["plan"], p, c["q"], c["t"]))
    best = max(s[1] for s in sc); tied = [s for s in sc if s[1] >= best - EPS]
    qm = min(s[2] for s in tied); tied = [s for s in tied if s[2] == qm]
    tm = min(s[3] for s in tied); tied = [s for s in tied if s[3] == tm]
    return tied[0][0]


for sc in ("scene1", "scene2"):
    d = f"outputs/pilot/agent12_{sc}_Full"; dF = f"outputs/pilot/agent12_{sc}_Fullforced"
    plans = rows(f"{d}/plans.jsonl"); pe = rows(f"{d}/plans.eval.jsonl"); eps = rows(f"{d}/store/episodes.jsonl")
    st = rows(f"{d}/steps.jsonl"); se = rows(f"{d}/steps.eval.jsonl"); peF = rows(f"{dF}/plans.eval.jsonl")
    print(f"===== {sc}: plans {len(plans)} episodes {len(eps)} steps {len(st)}")
    # R-1: plan choice, the direct conclusion, truth success
    print("chosen_plan:", dict(collections.Counter(p.get("chosen_plan") for p in plans if not p.get("invalid"))))
    concl = {}; cand = {}
    for p in plans:
        if p.get("invalid"):
            continue
        dc = [c for c in p["plan_candidates"] if c["plan"] == "direct"][0]
        concl[(p["layout_id"], p["k"])] = dc["calls"][0]["conclusion"]; cand[(p["layout_id"], p["k"])] = p["plan_candidates"]
    succ = collections.defaultdict(lambda: [0, 0])
    full = {}
    for r in pe:
        if r.get("invalid"):
            continue
        k = (r["layout_id"], r["k"]); full[k] = bool(r["success"]); c = concl.get(k); succ[c][1] += 1; succ[c][0] += bool(r["success"])
    print("Full truth success by the direct plan's conclusion at plan choice:", {k: f"{a}/{n}={a/n:.3f}" for k, (a, n) in succ.items()})
    eps_by = {e["call_id"]: e for e in eps}
    c = collections.Counter()
    for k, s in full.items():
        e = eps_by.get(f"{k[0]}-{k[1]}-direct-0")
        if e is not None:
            c[("success" if s else "failure", "grasp_ok_leaders=" + str((e.get("planner") or {}).get("grasp_ok_leaders")))] += 1
    print("step-level grasp_ok_leaders by outcome:", dict(c))
    # R-1 counterfactual on k = 0 with the forced arm's rows
    F = collections.defaultdict(dict)
    for r in peF:
        if not r.get("invalid"):
            F[(r["layout_id"], r["k"])][r["plan"]] = bool(r["success"])
    keys = [k for k in full if k[1] == 0 and k in F and k in cand]
    for p_inf in (0.0, 0.3):
        pick = collections.Counter(); s_all = 0; switched = [0, 0, 0]
        for k in keys:
            pl = choose(cand[k], p_inf); pick[pl] += 1; s = F[k].get(pl, False); s_all += s
            if pl != "direct":
                switched[0] += 1; switched[1] += s; switched[2] += full[k]
        print(f"counterfactual p(infeasible)={p_inf}: k=0 states {len(keys)}, Full {sum(full[k] for k in keys)}, picks {dict(pick)}, "
              f"forced-row success {s_all}; switched {switched[0]}: forced {switched[1]} vs Full {switched[2]}")
    # R-4: AskUser chosen whenever it was a candidate
    off = collections.Counter()
    for e in eps:
        for dcs in e.get("decisions", []):
            if "AskUser" in [x["routine"] for x in dcs.get("candidates", [])]:
                off[dcs["chosen"]["routine"]] += 1
    print("chosen when AskUser among the candidates:", dict(off))
    # R-6: truth P(home leader right | name_class, status_home) against the learned GroundHome.right
    st_by = {s["call_id"]: s for s in st}
    cal = collections.defaultdict(lambda: [0, 0])
    for r in se:
        s = st_by.get(r["call_id"]); e = eps_by.get(r["call_id"])
        if s is None or e is None:
            continue
        nc = (e.get("bindings", {}).get(r["target"], {}) or {}).get("name_class")
        cal[(nc, s["status_home"])][1] += 1; cal[(nc, s["status_home"])][0] += (r["home_leader_landing"] == r["target"])
    print("truth P(home leader on the target | name_class, status_home):", {str(k): f"{a}/{n}" for k, (a, n) in sorted(cal.items(), key=lambda kv: str(kv[0]))})
    # R-2 / R-3: wrist answer x truth of the acted leader; closed_on_nothing by truth; label witnesses
    se_by = {r["call_id"]: r for r in se}
    tab = collections.Counter(); con = collections.Counter(); src = collections.Counter()
    for e in eps:
        v = e.get("verdict"); r = se_by.get(e["call_id"])
        if not v or not r or not r.get("attempts"):
            continue
        right = r["attempts"][-1]["leader_landing"] == r["target"]
        ans = [x["payload"].get("answer") for x in v["evidence"] if x["kind"] == "vlm_yesno_wrist"]
        if ans:
            tab[(ans[-1], "right" if right else "wrong")] += 1
        if v.get("reason") == "closed_on_nothing":
            con["right" if right else "wrong"] += 1
        if v["outcome"] == "success":
            kinds = {x["kind"]: x["payload"] for x in v["evidence"]}
            src[("iw>=0.8" if v.get("identity_weight", 0) >= 0.8 else "iw<0.8", "agree" if kinds.get("agreement", {}).get("status") == "confirmed" else "other")] += 1
    print("wrist answer x truth:", dict(tab), " closed_on_nothing verdicts by truth:", dict(con), " success verdicts by witness:", dict(src))
    kn = json.load(open(f"{d}/store/knowledge_{sc}.json"))
    print("exemplars (uses, wrong_matches, retired):", {n: [(x["uses"], x["wrong_matches"], x["retired"]) for x in v] for n, v in kn.get("exemplars", {}).items()})
    tbl = json.load(open(f"{d}/store/capability.json"))
    for e in sorted(tbl["entries"], key=lambda e: e["key"]):
        if e["key"].split("|")[0] in ("GroundHome.right", "YesNoCheck.no_given_right", "YesNoCheck.yes_given_wrong", "Reliability.weight", "ExemplarMatch.right", "Act.success"):
            print(f"  learned {e['key']:<70} p={e['alpha']/(e['alpha']+e['beta']):.3f} n={e['n']:.0f}")
