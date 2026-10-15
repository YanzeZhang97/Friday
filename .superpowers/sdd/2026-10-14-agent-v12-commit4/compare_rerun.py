"""Pre-declared analysis of the re-run arms Full2 / A0-2 against the chain's Full / A0 (pre-declaration Amendment A-1, 2026-10-14; written before
the run). Per scene: paired truth-success / questions / time differences on the shared (layout, k) with the parent-cluster bootstrap (B = 2000, seed
20261011), Full2's plan picks, wrong-object acts, the stores' entries named in the amendment, retired exemplars, and the predictions P1-P6 judged
mechanically (MET / MISS). Read-only. Run from the repository root:
  python3 -I .superpowers/sdd/2026-10-14-agent-v12-commit4/compare_rerun.py [--prefix outputs/pilot/agent12] [--scenes scene2,scene1] [--out <json>]"""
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
    """One row per state: the chosen plan (forced arms: direct), truth success, questions, time, plan, parent."""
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


def paired(a, b, col="success"):
    keys = sorted(k for k in a if k in b)
    if not keys:
        return {"n": 0}
    m, lo, hi = boot_mean([a[k][col] - b[k][col] for k in keys], [a[k]["parent"] for k in keys])
    return {"n": len(keys), "k": sorted({k[1] for k in keys}), "point": m, "ci": [lo, hi], "a": float(np.mean([a[k][col] for k in keys])), "b": float(np.mean([b[k][col] for k in keys]))}


def store_entries(d):
    p = f"{d}/store/capability.json"
    if not os.path.exists(p):
        return {}
    t = json.load(open(p))
    return {e["key"]: {"p": e["alpha"] / (e["alpha"] + e["beta"]), "n": float(e["n"])} for e in t["entries"]}


def wrong_acts(d):
    se = rows(f"{d}/steps.eval.jsonl")
    return sum(1 for r in se if r.get("acted_on_wrong")), len(se)


def retired(d, scene):
    p = f"{d}/store/knowledge_{scene}.json"
    if not os.path.exists(p):
        return None
    kn = json.load(open(p))
    return sum(1 for v in kn.get("exemplars", {}).values() for e in v if e.get("retired"))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--prefix", default="outputs/pilot/agent12"); ap.add_argument("--scenes", default="scene2,scene1"); ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = {"settings": {"n_boot": N_BOOT, "seed": SEED}, "scenes": {}, "predictions": []}
    for sc in a.scenes.split(","):
        arms = {n: load(f"{a.prefix}_{sc}_{n}") for n in ("Full", "Full2", "A0", "A02")}
        r = {"found": {n: (None if v is None else len(v)) for n, v in arms.items()}}
        if arms["Full2"]:
            picks = collections.Counter(v["plan"] for v in arms["Full2"].values()); r["full2_plan_picks"] = dict(picks)
            r["full2_prep_share"] = 1.0 - picks.get("direct", 0) / max(1, len(arms["Full2"]))
            r["Full2 - Full"] = {c: paired(arms["Full2"], arms["Full"], c) for c in ("success", "q", "t")} if arms["Full"] else None
            r["full2_entries"] = {k: v for k, v in store_entries(f"{a.prefix}_{sc}_Full2").items()
                                  if k.startswith(("YesNoCheck.", "Reliability.weight", "Act.success|conclusion=infeasible", "GroundHome.right", "ExemplarMatch"))}
            w, n = wrong_acts(f"{a.prefix}_{sc}_Full2"); r["full2_wrong_acts"] = {"wrong": w, "steps": n}
            r["full2_retired_exemplars"] = retired(f"{a.prefix}_{sc}_Full2", sc)
        if arms["A02"]:
            r["A02 - A0"] = {c: paired(arms["A02"], arms["A0"], c) for c in ("success", "q", "t")} if arms["A0"] else None
            r["Full2 - A02"] = paired(arms["Full2"], arms["A02"]) if arms["Full2"] else None
            r["a02_retired_exemplars"] = retired(f"{a.prefix}_{sc}_A02", sc)
        rep["scenes"][sc] = r
    s1, s2 = rep["scenes"].get("scene1", {}), rep["scenes"].get("scene2", {})

    def pred(name, statement, ok, observed):
        rep["predictions"].append({"id": name, "statement": statement, "met": (None if ok is None else bool(ok)), "observed": observed})
    pred("P1", "Full2 chooses a preparation plan in >= 10 % of scene 1's states", (None if "full2_prep_share" not in s1 else s1["full2_prep_share"] >= 0.10), s1.get("full2_prep_share"))
    d1 = (s1.get("Full2 - Full") or {}).get("success"); d2 = (s2.get("Full2 - Full") or {}).get("success")
    pred("P2", "Full2 - Full >= +0.05 in scene 1 and >= 0.00 in scene 2 (point)", (None if not (d1 and d2 and d1.get("n") and d2.get("n")) else (d1["point"] >= 0.05 and d2["point"] >= 0.0)), {"scene1": d1, "scene2": d2})
    e1 = (s1.get("full2_entries") or {}).get("YesNoCheck.no_given_right|camera=wrist")
    pred("P3", "scene 1 Full2 no_given_right|wrist in [0.05, 0.25] with n > N0 + 20", (None if e1 is None else (0.05 <= e1["p"] <= 0.25 and e1["n"] > N0 + 20)), e1)
    ok4, obs4 = True, {}
    for sc, r in rep["scenes"].items():
        ents = r.get("full2_entries")
        if ents is None:
            ok4 = None; continue
        learned_bad = {k: v for k, v in ents.items() if k.startswith(("Reliability.weight", "YesNoCheck.yes_given_wrong")) and v["n"] > N0}
        inf = {k: v for k, v in ents.items() if k.startswith("Act.success|conclusion=infeasible") and v["n"] > N0}
        obs4[sc] = {"learned_declared_only_entries": learned_bad, "infeasible_entries": inf}
        if ok4 is not None:
            ok4 = ok4 and not learned_bad and bool(inf)
    pred("P4", "no Reliability.weight / yes_given_wrong entry learned; an infeasible Act key learned (both scenes)", ok4, obs4)
    d5 = s2.get("Full2 - A02")
    pred("P5", "|Full2 - A0-2| <= 0.05 on k = 0 in scene 2", (None if not (d5 and d5.get("n")) else abs(d5["point"]) <= 0.05), d5)
    w = s1.get("full2_wrong_acts"); rt = [rep["scenes"][sc].get("full2_retired_exemplars") for sc in rep["scenes"]]
    pred("P6", "wrong-object acts <= 1 % of Full2's steps in scene 1 and no exemplar retired in either scene",
         (None if (w is None or any(x is None for x in rt)) else (w["wrong"] <= 0.01 * w["steps"] and sum(rt) == 0)), {"wrong_acts": w, "retired": rt})
    for p in rep["predictions"]:
        print(f"{p['id']}: {'MET' if p['met'] else ('MISS' if p['met'] is False else 'pending')} — {p['statement']} — observed {json.dumps(p['observed'], default=str)[:300]}")
    for sc, r in rep["scenes"].items():
        print(f"\n== {sc}: found {r['found']}; Full2 picks {r.get('full2_plan_picks')}")
        for k in ("Full2 - Full", "A02 - A0"):
            if r.get(k):
                print(f"   {k}: " + ", ".join(f"{c} {v['point']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}] n={v['n']}" for c, v in r[k].items() if v.get("n")))
        if r.get("Full2 - A02"):
            v = r["Full2 - A02"]; print(f"   Full2 - A02: success {v['point']:+.4f} [{v['ci'][0]:+.4f}, {v['ci'][1]:+.4f}] n={v['n']}")
        print("   wrong acts", r.get("full2_wrong_acts"), "retired exemplars", r.get("full2_retired_exemplars"), r.get("a02_retired_exemplars"))
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
