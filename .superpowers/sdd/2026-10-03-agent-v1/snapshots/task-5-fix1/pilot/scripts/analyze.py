"""Fit and evaluate the six methods on a transfer run; write results.json and report.md.
Usage: pilot/run.sh python scripts/analyze.py --out ../outputs/pilot/transfer [--min-disagree 4]"""
from __future__ import annotations
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pandas as pd
from cap_pilot.methods import (load_run, build_call_table, plan_scores_table, fit_C, fit_Q, decide, evaluate_choices, optimistic_reactive_from_pairs,
                               tune_cheap_rule, cheap_rule_scores, cheap_rule_cost, brier, pearson, rank_corr, LAMBDAS, PLAN_NAMES, feat_cols)
from cap_pilot.features import FEATURE_KEYS
from cap_pilot.report import render


def block(table, prefix):
    cols = [f"{prefix}__{k}" for k in FEATURE_KEYS]
    X = table[cols].copy(); X.columns = [f"cheap__{k}" for k in FEATURE_KEYS]
    return X


def block_full(table, prefix):
    from cap_pilot.features import FULL_KEYS
    cols = [f"{prefix}__{k}" for k in FULL_KEYS]
    X = table[cols].copy(); X.columns = [f"full__{k}" for k in FULL_KEYS]
    return X


def score_C(C, t: pd.DataFrame) -> dict:
    """plan-level scores {(layout,k): {plan: (p, cost)}} from a capability model applied to initial and nominal states."""
    out = {}
    full = C.feature_set == "full"
    Xd = block_full(t, "dirfull") if full else block(t, "dir")
    pD, cD = C.p(Xd), C.cost(Xd)
    prep_rows = t["plan"] != "direct"
    tp = t[prep_rows]
    if len(tp):
        Xp = block_full(tp, "prepfull") if full else block(tp, "prep")
        Xn = block_full(tp, "nomfull") if full else block(tp, "nom")
        pp, cp, pn, cn = C.p(Xp), C.cost(Xp), C.p(Xn), C.cost(Xn)
    ip = 0
    for i, (_, r) in enumerate(t.iterrows()):
        key = (r["layout_id"], r["k"])
        out.setdefault(key, {})
        if r["plan"] == "direct":
            out[key]["direct"] = (float(pD[i]), float(cD[i]))
        else:
            out[key][r["plan"]] = (float(pp[ip] * pn[ip]), float(cp[ip] + pp[ip] * cn[ip]))
            ip += 1
    return out


def score_Q(Q, t: pd.DataFrame) -> dict:
    tt = t.copy()
    for c in Q.cols:
        if c not in tt:
            tt[c] = 0.0
        tt[c] = tt[c].fillna(0.0)
    p, c = Q.p(tt), Q.cost(tt)
    out = {}
    for i, (_, r) in enumerate(tt.iterrows()):
        out.setdefault((r["layout_id"], r["k"]), {})[r["plan"]] = (float(p[i]), float(c[i]))
    return out


def score_cheap(rule, t: pd.DataFrame) -> dict:
    out = {}
    bp, coef = rule["band_p"], rule["cost_coef"]
    for _, r in t.iterrows():
        key = (r["layout_id"], r["k"]); out.setdefault(key, {})
        if r["plan"] == "direct":
            out[key]["direct"] = (cheap_rule_scores(r["dir__best_clr"], bp), cheap_rule_cost(r["dir__dest_dist"], coef))
        else:
            pp = cheap_rule_scores(r["prep__best_clr"], bp); pn = cheap_rule_scores(r["nom__best_clr"], bp)
            out[key][r["plan"]] = (pp * pn, cheap_rule_cost(r["prep__dest_dist"], coef) + pp * cheap_rule_cost(r["nom__dest_dist"], coef))
    return out


def score_rollout(rule, t: pd.DataFrame) -> dict:
    """Cheapest plan whose stages all plan; direct if none. Cost proxy shared with the cheap rule."""
    out = {}
    coef = rule["cost_coef"]
    for _, r in t.iterrows():
        key = (r["layout_id"], r["k"]); out.setdefault(key, {})
        if r["plan"] == "direct":
            feas = bool(r["R_direct_ok"]); cost = cheap_rule_cost(r["dir__dest_dist"], coef)
        else:
            feas = bool(r["R_prep_ok"]) and bool(r["R_nom_ok"]); cost = cheap_rule_cost(r["prep__dest_dist"], coef) + cheap_rule_cost(r["nom__dest_dist"], coef)
        out[key][r["plan"]] = (1.0 if feas else 0.0, cost)
    return out


def choices_from_scores(scores: dict, lam: float, rollout_mode: bool = False) -> dict:
    ch = {}
    for key, sc in scores.items():
        if rollout_mode:
            feas = [(c, n) for n, (p, c) in sc.items() if p >= 0.5]
            ch[key] = min(feas)[1] if feas else "direct"
        else:
            ch[key] = decide(sc, lam)
    return ch


def realised(plans_test, choices):
    """Per-state realised (parent, success, cost) of the chosen plans."""
    idx = plans_test.set_index(["layout_id", "k", "plan"])
    rows = []
    for (lid, k), plan in choices.items():
        if (lid, k, plan) in idx.index:
            r = idx.loc[(lid, k, plan)]
            rows.append({"parent_id": r["parent_id"], "success": float(bool(r["success"])), "cost": float(r["sim_seconds"])})
    return pd.DataFrame(rows)


def bootstrap_ci(df: pd.DataFrame, lam: float, n_boot: int = 500, seed: int = 0):
    """Resample whole parent groups; CI of mean success, mean cost and the objective success - lam * cost."""
    if df.empty:
        return None
    rng = np.random.default_rng(seed)
    parents = df["parent_id"].unique()
    groups = {p: g for p, g in df.groupby("parent_id")}
    stats = []
    for _ in range(n_boot):
        pick = rng.choice(parents, len(parents), replace=True)
        g = pd.concat([groups[p] for p in pick])
        stats.append((g["success"].mean(), g["cost"].mean(), (g["success"] - lam * g["cost"]).mean()))
    a = np.array(stats)
    return {"success_ci": [float(np.percentile(a[:, 0], 2.5)), float(np.percentile(a[:, 0], 97.5))],
            "cost_ci": [float(np.percentile(a[:, 1], 2.5)), float(np.percentile(a[:, 1], 97.5))],
            "objective_ci": [float(np.percentile(a[:, 2], 2.5)), float(np.percentile(a[:, 2], 97.5))]}


def decision_block(name, scores, plans_test, rollout_mode=False, compute_s=None):
    by = {}
    real = {}
    for lam in LAMBDAS:
        ch = choices_from_scores(scores, lam, rollout_mode)
        e = evaluate_choices(plans_test, ch)
        e["n_disagree_vs_direct"] = sum(1 for k, v in ch.items() if v != "direct")
        df = realised(plans_test, ch)
        e["objective"] = float((df["success"] - lam * df["cost"]).mean()) if len(df) else None
        e["ci"] = bootstrap_ci(df, lam)
        e["_choices"] = ch
        by[str(lam)] = e
        real[str(lam)] = df
    return {"by_lambda": by, "compute_s_per_state": compute_s, "_realised": real}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "outputs", "pilot", "transfer"))
    ap.add_argument("--min-disagree", type=int, default=4)
    ap.add_argument("--splits", default=None, help="optional splits.json override")
    ap.add_argument("--tag", default="", help="suffix for results/report file names")
    ap.add_argument("--no-relabel", action="store_true", help="ignore band_relabel.json even if present")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    run = load_run(out)
    relabel_path = os.path.join(out, "band_relabel.json")
    if os.path.exists(relabel_path) and not a.no_relabel:
        rl = json.load(open(relabel_path))
        for df in (run.calls, run.plans):
            df["band"] = df["layout_id"].map(lambda l: rl.get(l, {}).get("band")).fillna(df["band"])
            df["clearance"] = df["layout_id"].map(lambda l: rl.get(l, {}).get("clearance")).fillna(df["clearance"])
        for r in run.rollouts + run.features:
            if r["layout_id"] in rl:
                r["band"] = rl[r["layout_id"]]["band"]; r["clearance"] = rl[r["layout_id"]]["clearance"]
    splits = json.load(open(a.splits)) if a.splits else run.splits
    train, val, test = splits["train"], splits["val"], splits["test"]
    comp = splits.get("compositional", [])
    calls = build_call_table(run)
    table = plan_scores_table(run)
    plans = run.plans
    test_states = table[table["parent_id"].isin(test)]
    comp_states = table[table["parent_id"].isin(comp)]
    plans_test = plans[plans["parent_id"].isin(test)]
    plans_comp = plans[plans["parent_id"].isin(comp)]
    res = {"run": out, "splits_file": a.splits or os.path.join(out, "splits.json"),
           "test_band_composition": run.plans[run.plans["parent_id"].isin(test) & (run.plans["plan"] == "direct")].drop_duplicates("parent_id")["band"].value_counts().to_dict(),
           "n_test_parents": len(test), "n_test_states": int(test_states[["layout_id", "k"]].drop_duplicates().shape[0]),
           "n_comp_states": int(comp_states[["layout_id", "k"]].drop_duplicates().shape[0]), "lambdas": list(LAMBDAS)}
    # ---- models
    C_cheap = fit_C(calls, train, val, "cheap"); C_full = fit_C(calls, train, val, "full")
    Q = fit_Q(table, train, val, True); Q_noind = fit_Q(table, train, val, False)
    rule = tune_cheap_rule(calls, val)
    # ---- decisions on the standard test set
    t0 = time.time(); sC = score_C(C_cheap, test_states); cC = (time.time() - t0) / max(1, len(sC))
    t0 = time.time(); sCf = score_C(C_full, test_states); cCf = (time.time() - t0) / max(1, len(sCf))
    t0 = time.time(); sQ = score_Q(Q, test_states); cQ = (time.time() - t0) / max(1, len(sQ))
    sR = score_rollout(rule, test_states); sCh = score_cheap(rule, test_states)
    R_wall = {(r["layout_id"], r["k"]): r["R_wall_total"] for r in run.rollouts}
    cR = float(np.mean([R_wall[k] for k in sR if k in R_wall])) if sR else None
    res["decisions"] = {
        "direct_only": decision_block("direct_only", {k: {"direct": (1.0, 0.0)} for k in sC}, plans_test, compute_s=0.0),
        "cheap_rule": decision_block("cheap_rule", sCh, plans_test, compute_s=1e-4),
        "planner_rollout": decision_block("planner_rollout", sR, plans_test, rollout_mode=True, compute_s=cR),
        "Q": decision_block("Q", sQ, plans_test, compute_s=cQ),
        "C_cheap": decision_block("C_cheap", sC, plans_test, compute_s=cC),
        "C_full": decision_block("C_full", sCf, plans_test, compute_s=cCf + (cR or 0.0)),
    }
    # paired group-bootstrap of objective differences (same resampled parents for both methods)
    res["paired_differences"] = {}
    rng = np.random.default_rng(1)
    for a_name, b_name in (("C_cheap", "cheap_rule"), ("C_cheap", "planner_rollout"), ("C_cheap", "Q"), ("C_cheap", "direct_only")):
        res["paired_differences"][f"{a_name} - {b_name}"] = {}
        for lam in LAMBDAS:
            da = res["decisions"][a_name]["_realised"][str(lam)]; db = res["decisions"][b_name]["_realised"][str(lam)]
            if da.empty or db.empty:
                continue
            ga = {p: g for p, g in da.groupby("parent_id")}; gb = {p: g for p, g in db.groupby("parent_id")}
            parents = sorted(set(ga) & set(gb)); diffs = []
            for _ in range(500):
                pick = rng.choice(parents, len(parents), replace=True)
                oa = np.mean([(ga[p]["success"] - lam * ga[p]["cost"]).mean() for p in pick])
                ob = np.mean([(gb[p]["success"] - lam * gb[p]["cost"]).mean() for p in pick])
                diffs.append(oa - ob)
            point = float(np.mean([(ga[p]["success"] - lam * ga[p]["cost"]).mean() for p in parents]) - np.mean([(gb[p]["success"] - lam * gb[p]["cost"]).mean() for p in parents]))
            res["paired_differences"][f"{a_name} - {b_name}"][str(lam)] = {"point": point, "ci": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]}
    # protocol Section 8: number of test states on which compared methods choose differently, per lambda
    res["method_disagreements"] = {}
    for a_name, b_name in (("C_cheap", "cheap_rule"), ("C_cheap", "planner_rollout"), ("C_cheap", "Q"), ("cheap_rule", "planner_rollout")):
        res["method_disagreements"][f"{a_name} vs {b_name}"] = {
            str(lam): int(sum(1 for k, v in res["decisions"][a_name]["by_lambda"][str(lam)]["_choices"].items()
                              if res["decisions"][b_name]["by_lambda"][str(lam)]["_choices"].get(k) != v)) for lam in LAMBDAS}
    for d in res["decisions"].values():
        d.pop("_realised", None)
        for e in d["by_lambda"].values():
            e.pop("_choices", None)
    res["cheap_rule_params"] = rule
    rx = optimistic_reactive_from_pairs(plans_test)
    res["reactive"] = {"success": float(rx["success"].mean()) if len(rx) else None, "sim_seconds": float(rx["sim_seconds"].mean()) if len(rx) else None, "n": int(len(rx))}
    # ---- prediction quality per call type
    ct = calls[calls["parent_id"].isin(test)]
    res["prediction"] = {}
    for name, C in (("C_cheap", C_cheap), ("C_full", C_full)):
        d = {}
        for typ, g in ct.groupby("call_type"):
            p = C.p(g[feat_cols(g, C.feature_set)])
            d[typ] = {"n": int(len(g)), "brier": brier(p, g["success"]), "base_rate": float(g["success"].mean())}
        p_all = C.p(ct[feat_cols(ct, C.feature_set)])
        d["all"] = {"n": int(len(ct)), "brier": brier(p_all, ct["success"]), "base_rate": float(ct["success"].mean())}
        res["prediction"][name] = d
    # ---- intervention effect prediction (paired)
    res["effect"] = {}
    for name, sc in (("C_cheap", sC), ("C_full", sCf), ("Q", sQ), ("cheap_rule", sCh)):
        pred_d, real_d, pp, yp, pdv, yd = [], [], [], [], [], []
        idx = plans_test.set_index(["layout_id", "k", "plan"])
        for key, s in sc.items():
            if "direct" not in s or (key[0], key[1], "direct") not in idx.index:
                continue
            yD = float(bool(idx.loc[(key[0], key[1], "direct")]["success"]))
            pdv.append(s["direct"][0]); yd.append(yD)
            for pl in ("prep_o1", "prep_o2"):
                if pl in s and (key[0], key[1], pl) in idx.index:
                    yP = float(bool(idx.loc[(key[0], key[1], pl)]["success"]))
                    pred_d.append(s[pl][0] - s["direct"][0]); real_d.append(yP - yD); pp.append(s[pl][0]); yp.append(yP)
        res["effect"][name] = {"n": len(pred_d), "pearson": pearson(pred_d, real_d), "spearman": rank_corr(pred_d, real_d),
                               "brier_prep": brier(pp, yp), "brier_direct": brier(pdv, yd)}
    # ---- nominal vs actual (attempted post-preparation target calls)
    fidx = run.feature_index()
    res["nominal_vs_actual"] = {}
    for name, C in (("C_cheap", C_cheap),):
        rows_n, rows_a, ys = [], [], []
        for _, c in ct[ct["call_type"] == "post_prep_target"].iterrows():
            fn = fidx.get((c["layout_id"], c["k"], "nominal_target", c["plan"])); fa = fidx.get((c["layout_id"], c["k"], "actual_target", c["plan"]))
            if fn is None or fa is None:
                continue
            rows_n.append({f"cheap__{k}": v for k, v in fn["phi_cheap"].items()}); rows_a.append({f"cheap__{k}": v for k, v in fa["phi_cheap"].items()}); ys.append(c["success"])
        if rows_n:
            pn = C.p(pd.DataFrame(rows_n)); pa = C.p(pd.DataFrame(rows_a))
            res["nominal_vs_actual"][name] = {"n": len(ys), "brier_nominal": brier(pn, ys), "brier_actual": brier(pa, ys), "mean_abs_diff": float(np.mean(np.abs(pn - pa)))}
        else:
            res["nominal_vs_actual"][name] = {"n": 0, "brier_nominal": None, "brier_actual": None, "mean_abs_diff": None}
    # ---- coverage of nominal queries
    tp = test_states[test_states["plan"] != "direct"]
    if len(tp):
        Xn = block(tp, "nom"); dn = C_cheap.nn_distance(Xn)
        idx = plans_test.set_index(["layout_id", "k", "plan"])
        ys = np.array([float(bool(idx.loc[(r["layout_id"], r["k"], r["plan"])]["target_success"])) if (r["layout_id"], r["k"], r["plan"]) in idx.index and idx.loc[(r["layout_id"], r["k"], r["plan"])]["target_success"] is not None else np.nan for _, r in tp.iterrows()])
        pn = C_cheap.p(Xn); err = np.abs(pn - ys)
        ok = ~np.isnan(err); med = float(np.median(dn))
        tr_calls = calls[calls["parent_id"].isin(train)]
        Xt = tr_calls[feat_cols(tr_calls, "cheap")]
        Zt = (Xt.values - C_cheap.scaler_mu) / C_cheap.scaler_sd
        dd = np.sqrt(((Zt[:, None, :] - Zt[None, :, :]) ** 2).sum(-1))
        pids = tr_calls["parent_id"].to_numpy(dtype=object)
        same_parent = pids[:, None] == pids[None, :]
        dd[same_parent] = np.inf                                   # leave-one-parent-out baseline
        loo = float(np.median(dd.min(1)))
        Xti = block(test_states[test_states["plan"] == "direct"], "dir")
        dti = C_cheap.nn_distance(Xti) if len(Xti) else np.array([np.nan])
        low = ok & (dn > loo); high = ok & (dn <= loo)
        res["coverage"] = {"n": int(len(dn)), "median_nn": med, "train_median_nn": loo, "test_initial_median_nn": float(np.nanmedian(dti)),
                           "n_low_coverage": int(low.sum()), "n_high_coverage": int(high.sum()),
                           "err_low_coverage": float(np.nanmean(err[low])) if np.any(low) else None,
                           "err_high_coverage": float(np.nanmean(err[high])) if np.any(high) else None}
    else:
        res["coverage"] = {"n": 0, "median_nn": None, "train_median_nn": None, "err_low_coverage": None, "err_high_coverage": None}
    # ---- learning curve (nested training subsets)
    res["learning_curve"] = []
    for n in (4, 12, 24):
        sub = train[:n]
        if len(sub) < 2:
            continue
        Cn = fit_C(calls, sub, val, "cheap"); Qn = fit_Q(table, sub, val, True)
        pC_call = Cn.p(ct[feat_cols(ct, "cheap")])
        tt = test_states.copy()
        for c in Qn.cols:
            tt[c] = tt[c].fillna(0.0) if c in tt else 0.0
        pQ = Qn.p(tt)
        sCn = score_C(Cn, test_states)
        ixp = plans_test.set_index(["layout_id", "k", "plan"])
        pcs, ycs = [], []
        for key, sc in sCn.items():
            for pl, (pp, _) in sc.items():
                if (key[0], key[1], pl) in ixp.index:
                    pcs.append(pp); ycs.append(float(bool(ixp.loc[(key[0], key[1], pl)]["success"])))
        eC = evaluate_choices(plans_test, choices_from_scores(sCn, 0.01))
        eQ = evaluate_choices(plans_test, choices_from_scores(score_Q(Qn, test_states), 0.01))
        res["learning_curve"].append({"n_train": len(sub), "C_brier": brier(pcs, ycs), "C_call_brier": brier(pC_call, ct["success"]),
                                      "Q_brier": brier(pQ, tt["success"]), "C_success": eC["success"], "Q_success": eQ["success"]})
    # ---- compositional set
    res["compositional"] = {}
    if len(comp_states):
        idxc = plans_comp
        for name, sc in (("C_cheap", score_C(C_cheap, comp_states)), ("C_full", score_C(C_full, comp_states)), ("Q", score_Q(Q, comp_states)),
                         ("Q_no_indicator", score_Q(Q_noind, comp_states)), ("cheap_rule", score_cheap(rule, comp_states)), ("planner_rollout", score_rollout(rule, comp_states))):
            ps, ys = [], []
            ix = idxc.set_index(["layout_id", "k", "plan"])
            for key, s in sc.items():
                for pl, (p, c) in s.items():
                    if (key[0], key[1], pl) in ix.index:
                        ps.append(p); ys.append(float(bool(ix.loc[(key[0], key[1], pl)]["success"])))
            e = evaluate_choices(plans_comp, choices_from_scores(sc, 0.01, rollout_mode=(name == "planner_rollout")))
            res["compositional"][name] = {"brier": brier(ps, ys), "success": e["success"], "sim_seconds": e["sim_seconds"], "n": e["n"]}
        cc = calls[calls["parent_id"].isin(comp)]
        if len(cc):
            res["compositional"]["C_cheap_call_brier"] = {"brier": brier(C_cheap.p(cc[feat_cols(cc, "cheap")]), cc["success"]), "success": None, "sim_seconds": None, "n": int(len(cc))}
    # ---- robustness
    dis = 0; n_lay = 0
    for lid, g in plans_test.groupby("layout_id"):
        n_lay += 1
        d = g[g["plan"] == "direct"].groupby("k")["success"].first()
        for pl in ("prep_o1", "prep_o2"):
            p = g[g["plan"] == pl].groupby("k")["success"].first()
            ks = [k for k in d.index if k in p.index]
            if sum(1 for k in ks if bool(p[k]) and not bool(d[k])) >= 2:
                dis += 1; break
    best = {}
    for lam in LAMBDAS:
        cands = [(m, d["by_lambda"][str(lam)]["success"] or 0.0, -(d["by_lambda"][str(lam)]["sim_seconds"] or 0.0)) for m, d in res["decisions"].items()]
        best[str(lam)] = max(cands, key=lambda t: (t[1], t[2]))[0]
    res["robustness"] = {"n_disagreement_layouts": dis, "n_test_layouts": n_lay, "min_required": a.min_disagree, "conclusive": dis >= a.min_disagree, "best_by_lambda": best}
    # ---- gap and failure stages on test calls
    res["gap"] = {"agree_rate": float(np.mean(ct["R_all_ok"] == ct["success"].astype(bool))) if len(ct) else None,
                  "positive_verdict_exec_failures": int(((ct["R_all_ok"]) & (ct["success"] == 0)).sum()),
                  "failure_stages": ct[ct["success"] == 0]["failure_stage"].value_counts().to_dict(),
                  "direct_by_band": plans_test[plans_test["plan"] == "direct"].groupby("band")["success"].mean().round(3).to_dict()}
    # ---- Section 10 decision table
    lam = "0.01"
    dec = res["decisions"]
    succ = lambda m: dec[m]["by_lambda"][lam]["success"] or 0.0
    obj = lambda m: dec[m]["by_lambda"][lam]["objective"] or 0.0
    def ci_verdict(pair, better, worse):
        d = res["paired_differences"].get(pair, {}).get(lam)
        if d is None:
            return "n/a"
        lo, hi = d["ci"]
        if lo > 0:
            return f"{better} (CI {lo:+.3f}..{hi:+.3f})"
        if hi < 0:
            return f"{worse} (CI {lo:+.3f}..{hi:+.3f})"
        return f"indistinguishable (CI {lo:+.3f}..{hi:+.3f})"
    rows = []
    headroom = any(v < 0.999 for v in res["gap"]["direct_by_band"].values())
    rows.append({"row": "No useful preparation effect exists", "observed": f"direct success by band {res['gap']['direct_by_band']}; disagreement layouts {dis}/{n_lay}", "verdict": "not the case" if headroom and dis > 0 else "APPLIES: little headroom"})
    pr = res["prediction"]["C_cheap"]
    rows.append({"row": "Capability boundary generalises (held-out Brier vs base rate)", "observed": f"C_cheap Brier {pr['all']['brier']:.3f} at base rate {pr['all']['base_rate']:.2f}", "verdict": "supported" if pr['all']['brier'] < pr['all']['base_rate'] * (1 - pr['all']['base_rate']) * 0.7 else "weak"})
    nva = res["nominal_vs_actual"]["C_cheap"]
    rows.append({"row": "Nominal-state predictions fail (vs actual-state)", "observed": f"Brier nominal {nva['brier_nominal']} vs actual {nva['brier_actual']}", "verdict": "nominal adequate" if (nva["brier_nominal"] is not None and nva["brier_actual"] is not None and nva["brier_nominal"] <= nva["brier_actual"] + 0.05) else "check"})
    rows.append({"row": "Cheap geometric rule performs as well as C", "observed": f"objective at lambda={lam}: cheap rule {obj('cheap_rule'):.3f} vs C_cheap {obj('C_cheap'):.3f}; paired difference C - rule", "verdict": ci_verdict("C_cheap - cheap_rule", "C better", "rule better") + "; APPLIES unless 'C better'"})
    rows.append({"row": "Planner rollout agrees with executed outcomes almost everywhere", "observed": f"agreement {res['gap']['agree_rate']}", "verdict": "APPLIES: learned capability can only save computation" if (res['gap']['agree_rate'] or 0) > 0.97 else "gap exists"})
    r_obj = (res["reactive"]["success"] or 0.0) - float(lam) * (res["reactive"]["sim_seconds"] or 0.0)
    rows.append({"row": "Optimistic reactive matches proactive C (objective, lambda=0.01)", "observed": f"reactive {r_obj:.3f} (success {res['reactive']['success']}, {res['reactive']['sim_seconds']:.1f} s) vs C_cheap {obj('C_cheap'):.3f}; the reactive success is an upper bound by construction", "verdict": "APPLIES: no proactivity benefit shown" if r_obj >= obj("C_cheap") - 1e-9 else "proactive better on the objective"})
    rows.append({"row": "Too few disagreement layouts", "observed": f"{dis} (min {a.min_disagree})", "verdict": "APPLIES: inconclusive" if dis < a.min_disagree else "enough"})
    rows.append({"row": "Q works while C fails", "observed": f"objective Q {obj('Q'):.3f} vs C_cheap {obj('C_cheap'):.3f}; paired difference C - Q", "verdict": ci_verdict("C_cheap - Q", "C better", "Q better")})
    lc = res["learning_curve"]
    curve = [(e["n_train"], round(e["C_brier"], 3), round(e["Q_brier"], 3)) for e in lc]
    comp_summary = {m: (round(v["brier"], 3) if v.get("brier") is not None else None) for m, v in res["compositional"].items()}
    steeper = all(e["C_brier"] <= e["Q_brier"] for e in lc) and len(lc) > 1   # both plan-level
    rows.append({"row": "C reaches Q's quality with fewer groups / compositional transfer (H1b)", "observed": f"curve (n, C Brier, Q Brier) {curve}; compositional Brier {comp_summary}",
                 "verdict": ("C curve at or below Q at every size" if steeper else "no consistent C advantage on the curve") + "; compositional: see table"})
    vr = ci_verdict("C_cheap - cheap_rule", "C better", "rule better"); vR = ci_verdict("C_cheap - planner_rollout", "C better", "R better")
    rows.append({"row": "C improves the success/cost tradeoff over geometry under the predeclared claim", "observed": f"objective C_cheap {obj('C_cheap'):.3f} vs cheap rule {obj('cheap_rule'):.3f} vs rollout {obj('planner_rollout'):.3f}; compute C {dec['C_cheap']['compute_s_per_state']:.4f} s vs R {dec['planner_rollout']['compute_s_per_state']:.3f} s per state", "verdict": ("supported" if vr.startswith("C better") and not vR.startswith("R better") else "not supported") + f" [vs rule: {vr}; vs R: {vR}]"})
    res["decision_table"] = rows
    suffix = f"_{a.tag}" if a.tag else ""
    with open(os.path.join(out, f"results{suffix}.json"), "w") as f:
        json.dump(res, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    md = render(res)
    with open(os.path.join(out, f"report{suffix}.md"), "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
