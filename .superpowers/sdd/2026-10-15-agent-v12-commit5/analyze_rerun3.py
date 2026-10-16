"""Read-only mechanism checks on the re-run arms (beyond the pre-declared compare_rerun.py): per-k paired differences, split by Full3's
chosen plan, the planner-infeasible states, wrist answer x truth, the retired exemplar, the wrong-object act."""
import collections, json, sys
import numpy as np
F = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent12"

def rows(p):
    return [json.loads(l) for l in open(p) if l.strip()]

def boot(vals, groups, B=2000, seed=20261011):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups); idx = {g: np.flatnonzero(groups == g) for g in ug}
    rng = np.random.default_rng(seed); out = []
    for _ in range(B):
        pick = rng.choice(ug, len(ug), replace=True); out.append(vals[np.concatenate([idx[g] for g in pick])].mean())
    return f"{vals.mean():+.4f} [{np.percentile(out, 2.5):+.4f}, {np.percentile(out, 97.5):+.4f}] n={len(vals)}"

def load(d):
    pe = [r for r in rows(f"{d}/plans.eval.jsonl") if not r.get("invalid")]
    pl = {(r["layout_id"], r["k"], r["plan"]): r for r in rows(f"{d}/plans.jsonl") if not r.get("invalid")}
    out = {}
    for r in pe:
        p = pl[(r["layout_id"], r["k"], r["plan"])]
        if p.get("chosen_plan") is not None and p["chosen_plan"] != r["plan"]:
            continue
        if p.get("chosen_plan") is None and r["plan"] != "direct":
            continue
        direct = next((c for c in p.get("plan_candidates") or [] if c["plan"] == "direct"), None)
        inf = bool(direct and any(c.get("conclusion") == "infeasible" for c in direct["calls"]))
        out[(r["layout_id"], r["k"])] = {"s": float(r["success"]), "q": float(p["questions"]), "parent": r["parent_id"], "plan": r["plan"], "direct_infeasible": inf}
    return out

for sc in ("scene1", "scene2"):
    print(f"\n===== {sc}")
    A = {n: load(f"{F}_{sc}_{n}") for n in ("Full", "Full3", "A0", "A02")}
    for a, b in (("Full3", "Full"), ("A02", "A0")):
        keys = sorted(k for k in A[a] if k in A[b])
        for kk in sorted({k[1] for k in keys}):
            ks = [k for k in keys if k[1] == kk]
            print(f"{a} - {b} at k={kk}: success {boot([A[a][k]['s'] - A[b][k]['s'] for k in ks], [A[a][k]['parent'] for k in ks])}  ({a} {np.mean([A[a][k]['s'] for k in ks]):.3f}, {b} {np.mean([A[b][k]['s'] for k in ks]):.3f})")
    keys = sorted(k for k in A["Full3"] if k in A["Full"])
    for grp, sel in (("Full3 chose prep", lambda k: A["Full3"][k]["plan"] != "direct"), ("Full3 chose direct", lambda k: A["Full3"][k]["plan"] == "direct")):
        ks = [k for k in keys if sel(k)]
        print(f"{grp}: n={len(ks)}  Full3 {np.mean([A['Full3'][k]['s'] for k in ks]):.3f} vs Full {np.mean([A['Full'][k]['s'] for k in ks]):.3f}  paired {boot([A['Full3'][k]['s'] - A['Full'][k]['s'] for k in ks], [A['Full3'][k]['parent'] for k in ks])}")
    inf = [k for k in A["Full3"] if A["Full3"][k]["direct_infeasible"]]
    c = collections.Counter(A["Full3"][k]["plan"] for k in inf)
    print(f"Full3 states whose direct plan was scored infeasible: {len(inf)} of {len(A['Full3'])}; chosen there: {dict(c)}; success there Full3 {np.mean([A['Full3'][k]['s'] for k in inf]) if inf else float('nan'):.3f} vs Full {np.mean([A['Full'][k]['s'] for k in inf if k in A['Full']]) if inf else float('nan'):.3f}")
    ninf = [k for k in A["Full3"] if not A["Full3"][k]["direct_infeasible"] and A["Full3"][k]["plan"] != "direct"]
    print(f"prep chosen although direct feasible: {len(ninf)}")
    # steps-level: wrist answer x truth, retired exemplar, wrong act
    d = f"{F}_{sc}_Full3"
    eps = rows(f"{d}/steps.jsonl"); se = rows(f"{d}/steps.eval.jsonl"); se_by = {r["call_id"]: r for r in se}
    tab = collections.Counter(); lab = collections.Counter()
    for e in eps:
        v = e.get("verdict"); r = se_by.get(e["call_id"])
        if not v or not r or not r.get("attempts"):
            continue
        right = r["attempts"][-1]["leader_landing"] == r["target"]
        ans = [x["payload"].get("answer") for x in v["evidence"] if x["kind"] == "vlm_yesno_wrist"]
        if ans:
            tab[(ans[-1], "right" if right else "wrong")] += 1
        for u in e.get("updates") or []:
            key = u[0] if isinstance(u, (list, tuple)) else u.get("key")
            val = u[1] if isinstance(u, (list, tuple)) else u.get("value")
            if isinstance(key, str) and key.startswith("YesNoCheck.no_given_right|camera=wrist"):
                lab[("label no" if val else "label yes", "right" if right else "wrong")] += 1
    print("wrist answer x truth (Full3):", dict(tab), " labelled pairs x truth:", dict(lab))
    kn = json.load(open(f"{d}/store/knowledge_{sc}.json"))
    print("exemplars (uses, wrong_matches, retired):", {n: [(x.get("uses"), x.get("wrong_matches"), x.get("retired")) for x in v] for n, v in kn.get("exemplars", {}).items()})
    for e in eps:
        for u in e.get("updates") or []:
            key = u[0] if isinstance(u, (list, tuple)) else u.get("key"); val = u[1] if isinstance(u, (list, tuple)) else u.get("value")
            if isinstance(key, str) and key.startswith("ExemplarMatch.right") and val is False:
                r = se_by.get(e["call_id"]) or {}
                print("ExemplarMatch False:", e["layout_id"], e["k"], e["plan"], e["target_name"], "questions", e.get("questions"), "status_home", e.get("status_home"), "exemplar_match", e.get("exemplar_match"), "| truth target_right_before_act", r.get("target_right_before_act"), "acted_on_wrong", r.get("acted_on_wrong"), "home_leader_landing", r.get("home_leader_landing"), "target", r.get("target"))
    for r in se:
        if r.get("acted_on_wrong"):
            e = next((x for x in eps if x["call_id"] == r["call_id"]), {})
            print("WRONG ACT:", r["layout_id"], r["k"], r["plan"], r["target_name"], "failure_stage", r.get("failure_stage"), "call_success", r.get("call_success"), "| step status_home", e.get("status_home"), "status_final", e.get("status_final"), "questions", e.get("questions"), "verdict", (e.get("verdict") or {}).get("outcome"), (e.get("verdict") or {}).get("reason"))
