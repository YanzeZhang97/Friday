"""Pre-declared analysis of the arm Full3 (commit 5: the blocked remedies chosen by their entries) against Full2 and A0-2 (pre-declaration Amendment A-2,
2026-10-15; written before the run). Per scene: paired truth-success / questions / time differences Full3 − Full2 on the shared (layout, k) and
Full3 − A0-2 on k = 0 with the parent-cluster bootstrap (B = 2000, seed 20261011); Full3's plan picks; the blocked steps by chosen remedy with their
outcomes; the stores' Handler entries and cost:Handler; the no_hold re-perceptions (observation); wrong-object acts; retired exemplars; the
predictions Q1-Q6 judged mechanically (MET / MISS). Read-only. Run from the repository root:
  python3 -I .superpowers/sdd/2026-10-15-agent-v12-commit5/compare_rerun3.py [--prefix outputs/pilot/agent12] [--scenes scene2,scene1] [--out <json>]"""
import argparse, collections, json, os
import numpy as np

N_BOOT, SEED, N0 = 2000, 20261011, 10.0


def rows(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def boot_mean(vals, groups, B=N_BOOT, seed=SEED):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups); idx = {g: np.flatnonzero(groups == g) for g in ug}
    rng = np.random.default_rng(seed); out = []
    for _ in range(B):
        pick = rng.choice(ug, len(ug), replace=True); out.append(vals[np.concatenate([idx[g] for g in pick])].mean())
    return float(vals.mean()), float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def load(d):
    """One row per state: the chosen plan, truth success, questions, time, plan, parent."""
    if not os.path.isdir(d):
        return None
    pe = [r for r in rows(f"{d}/plans.eval.jsonl") if not r.get("invalid")]
    pl = {(r["layout_id"], r["k"], r["plan"]): r for r in rows(f"{d}/plans.jsonl") if not r.get("invalid")}
    out = {}
    for r in pe:
        p = pl[(r["layout_id"], r["k"], r["plan"])]
        if p.get("chosen_plan") is not None and p["chosen_plan"] != r["plan"]:
            continue
        if p.get("chosen_plan") is None and r["plan"] != "direct":
            continue
        out[(r["layout_id"], r["k"])] = {"success": float(r["success"]), "q": float(p["questions"]), "t": float(p["time_s"]), "parent": r["parent_id"], "plan": r["plan"]}
    return out


def paired(a, b, col="success", ks=None):
    keys = sorted(k for k in a if k in b and (ks is None or k[1] in ks))
    if not keys:
        return {"n": 0}
    m, lo, hi = boot_mean([a[k][col] - b[k][col] for k in keys], [a[k]["parent"] for k in keys])
    return {"n": len(keys), "k": sorted({k[1] for k in keys}), "point": m, "ci": [lo, hi], "a": float(np.mean([a[k][col] for k in keys])), "b": float(np.mean([b[k][col] for k in keys]))}


def blocked_steps(d, states):
    """The chosen-plan steps whose act was blocked: the remedy chosen (None under recovery off), the agent outcome, the truth of the last call."""
    chosen = {(k[0], k[1], v["plan"]) for k, v in states.items()}
    ev = {r["call_id"]: r for r in rows(f"{d}/steps.eval.jsonl")}
    out = []
    for s in rows(f"{d}/steps.jsonl"):
        if (s["layout_id"], s["k"], s["plan"]) not in chosen or not s.get("blocked"):
            continue
        ch = [a["handler_choice"] for a in s["actions"] if a.get("handler_choice")]
        e = ev.get(s["call_id"], {})
        out.append({"remedy": (ch[0]["chosen"] if ch else None), "sigma": (ch[0]["sigma"] if ch else None), "outcome": s["outcome_agent"],
                    "call_success": e.get("call_success"), "failure_stage": e.get("failure_stage"),
                    "p_check": (ch[0]["candidates"][0]["score"] if ch else None), "p_reloc": (ch[0]["candidates"][1]["score"] if ch else None)})
    return out


def nohold_steps(d, states):
    chosen = {(k[0], k[1], v["plan"]) for k, v in states.items()}
    c = collections.Counter()
    for s in rows(f"{d}/steps.jsonl"):
        if (s["layout_id"], s["k"], s["plan"]) not in chosen:
            continue
        for a in s["actions"]:
            r = a.get("result") if isinstance(a.get("result"), dict) else {}
            if r.get("retry") in ("leader refuted, re-perceived", "leader refuted", "re-perceived"):
                c[(r["retry"], s["outcome_agent"])] += 1
    return {f"{k[0]} -> {k[1]}": v for k, v in sorted(c.items())}


def store_entries(d):
    p = f"{d}/store/capability.json"
    if not os.path.exists(p):
        return {}, {}
    t = json.load(open(p))
    return ({e["key"]: {"p": e["alpha"] / (e["alpha"] + e["beta"]), "n": float(e["n"])} for e in t["entries"]},
            {e["key"]: {"mean": e["mean"], "n": e["n"]} for e in t.get("costs", [])})


def wrong_acts(d, states):
    chosen = {(k[0], k[1], v["plan"]) for k, v in states.items()}
    se = [r for r in rows(f"{d}/steps.eval.jsonl") if (r["layout_id"], r["k"], r["plan"]) in chosen]
    return sum(1 for r in se if r.get("acted_on_wrong")), len(se)


def retired(d, scene):
    p = f"{d}/store/knowledge_{scene}.json"
    if not os.path.exists(p):
        return None
    kn = json.load(open(p))
    return sum(1 for v in kn.get("exemplars", {}).values() for e in v if e.get("retired"))


def summarise(bl):
    by = collections.defaultdict(lambda: collections.Counter())
    for b in bl:
        by[b["remedy"]][b["outcome"]] += 1; by[b["remedy"]]["_n"] += 1; by[b["remedy"]]["_truth_success"] += int(bool(b["call_success"]))
    return {str(k): dict(v) for k, v in by.items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--prefix", default="outputs/pilot/agent12"); ap.add_argument("--scenes", default="scene2,scene1"); ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = {"settings": {"n_boot": N_BOOT, "seed": SEED}, "scenes": {}, "predictions": []}
    for sc in a.scenes.split(","):
        arms = {n: load(f"{a.prefix}_{sc}_{n}") for n in ("Full2", "Full3", "A02")}
        r = {"found": {n: (None if v is None else len(v)) for n, v in arms.items()}}
        if arms["Full3"]:
            d3 = f"{a.prefix}_{sc}_Full3"
            picks = collections.Counter(v["plan"] for v in arms["Full3"].values()); r["full3_plan_picks"] = dict(picks)
            r["Full3 - Full2"] = {c: paired(arms["Full3"], arms["Full2"], c) for c in ("success", "q", "t")} if arms["Full2"] else None
            r["Full3 - A02 (k=0)"] = paired(arms["Full3"], arms["A02"], "success", ks={0}) if arms["A02"] else None
            r["Full3 - Full2 (k=0)"] = paired(arms["Full3"], arms["Full2"], "success", ks={0}) if arms["Full2"] else None
            bl = blocked_steps(d3, arms["Full3"]); r["full3_blocked_steps"] = summarise(bl)
            n_choice = sum(1 for b in bl if b["remedy"]); r["full3_check_share"] = (None if not n_choice else sum(1 for b in bl if b["remedy"] == "verify_then_retry") / n_choice)
            r["full3_blocked_by_sigma"] = {f"{b['sigma']['conclusion']},{b['sigma']['shape_bin']}": None for b in bl if b["sigma"]}
            for key in list(r["full3_blocked_by_sigma"]):
                sub = [b for b in bl if b["sigma"] and f"{b['sigma']['conclusion']},{b['sigma']['shape_bin']}" == key]
                r["full3_blocked_by_sigma"][key] = {"n": len(sub), "check": sum(1 for b in sub if b["remedy"] == "verify_then_retry"), "reloc": sum(1 for b in sub if b["remedy"] == "clear_nearest_blocker")}
            ents, costs = store_entries(d3)
            r["full3_handler_entries"] = {k: v for k, v in ents.items() if k.startswith("Handler.")}
            r["full3_cost_handler"] = costs.get("cost:Handler")
            r["full3_nohold"] = nohold_steps(d3, arms["Full3"])
            w, n = wrong_acts(d3, arms["Full3"]); r["full3_wrong_acts"] = {"wrong": w, "steps": n}
            r["full3_retired_exemplars"] = retired(d3, sc)
            if arms["Full2"]:
                b2 = blocked_steps(f"{a.prefix}_{sc}_Full2", arms["Full2"]); r["full2_blocked_steps"] = summarise(b2)
            if arms["A02"]:
                b0 = blocked_steps(f"{a.prefix}_{sc}_A02", arms["A02"]); r["a02_blocked_steps"] = summarise(b0)
        rep["scenes"][sc] = r
    s1, s2 = rep["scenes"].get("scene1", {}), rep["scenes"].get("scene2", {})

    def pred(name, statement, ok, observed):
        rep["predictions"].append({"id": name, "statement": statement, "met": (None if ok is None else bool(ok)), "observed": observed})
    c1, c2 = s1.get("full3_check_share"), s2.get("full3_check_share")
    pred("Q1", "the check remedy is chosen in every blocked step of scene 2 and in >= 60 % of scene 1's", (None if (c1 is None or c2 is None) else (c2 == 1.0 and c1 >= 0.6)), {"scene1": c1, "scene2": c2})
    d1 = (s1.get("Full3 - Full2") or {}).get("success"); d2 = (s2.get("Full3 - Full2") or {}).get("success")
    pred("Q2", "Full3 - Full2 >= +0.02 in scene 1 and >= 0.00 in scene 2 (point, all k)", (None if not (d1 and d2 and d1.get("n") and d2.get("n")) else (d1["point"] >= 0.02 and d2["point"] >= 0.0)), {"scene1": d1, "scene2": d2})
    e1, e2 = s1.get("Full3 - A02 (k=0)"), s2.get("Full3 - A02 (k=0)")
    pred("Q3", "|Full3 - A0-2| <= 0.03 in scene 1 and <= 0.05 in scene 2 on k = 0 (point)", (None if not (e1 and e2 and e1.get("n") and e2.get("n")) else (abs(e1["point"]) <= 0.03 and abs(e2["point"]) <= 0.05)), {"scene1": e1, "scene2": e2})
    h1, h2 = s1.get("full3_handler_entries"), s2.get("full3_handler_entries")
    ok4 = None if (h1 is None or h2 is None) else (any(k.startswith("Handler.verify_then_retry") and v["n"] > N0 for k, v in h1.items()) and any(k.startswith("Handler.verify_then_retry") and v["n"] > N0 for k, v in h2.items())
                                                 and not any(k.startswith("Handler.clear_nearest_blocker") and v["n"] > N0 for k, v in h2.items()))
    pred("Q4", "a verify_then_retry entry learned (n > N0) in both scenes; no clear_nearest_blocker entry learned in scene 2", ok4, {"scene1": h1, "scene2": h2})
    t1 = (s1.get("Full3 - Full2") or {}).get("t")
    pred("Q5", "Full3 - Full2 time per state <= 0 in scene 1 (point)", (None if not (t1 and t1.get("n")) else t1["point"] <= 0.0), t1)
    w = s1.get("full3_wrong_acts")
    pred("Q6", "wrong-object acts <= 1 % of Full3's steps in scene 1", (None if w is None else w["wrong"] <= 0.01 * w["steps"]), w)
    for p in rep["predictions"]:
        print(f"{p['id']}: {'MET' if p['met'] else ('MISS' if p['met'] is False else 'pending')} — {p['statement']} — observed {json.dumps(p['observed'], default=str)[:300]}")
    for sc, r in rep["scenes"].items():
        print(f"\n== {sc}: found {r['found']}; Full3 picks {r.get('full3_plan_picks')}; check share {r.get('full3_check_share')}")
        if r.get("Full3 - Full2"):
            print("   Full3 - Full2: " + ", ".join(f"{c} {v['point']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}] n={v['n']}" for c, v in r["Full3 - Full2"].items() if v.get("n")))
        for k in ("Full3 - Full2 (k=0)", "Full3 - A02 (k=0)"):
            if r.get(k) and r[k].get("n"):
                v = r[k]; print(f"   {k}: success {v['point']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}] n={v['n']} (a {v['a']:.3f}, b {v['b']:.3f})")
        for k in ("full3_blocked_steps", "full2_blocked_steps", "a02_blocked_steps"):
            if r.get(k) is not None:
                print(f"   {k}: {json.dumps(r[k])}")
        print(f"   by sigma: {json.dumps(r.get('full3_blocked_by_sigma'))}")
        print(f"   handler entries: {json.dumps(r.get('full3_handler_entries'))}; cost:Handler {r.get('full3_cost_handler')}")
        print(f"   no_hold: {json.dumps(r.get('full3_nohold'))}; wrong acts {r.get('full3_wrong_acts')}; retired {r.get('full3_retired_exemplars')}")
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
