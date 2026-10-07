"""Regime-U analysis: planner-vs-execution gap, margin law, calibration layer, and decisions with the calibrated evaluator.
Usage: pilot/run.sh python scripts/analyze_uncertainty.py --out ../outputs/pilot/u10 [--splits ...]"""
from __future__ import annotations
import argparse, json, os, sys, time
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from cap_pilot.scene import Scene, WorldState  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import Primitive, PrimitiveParams, P_REGION, G_BASKET  # noqa: E402
from cap_pilot.predicates import PredicateEvaluator  # noqa: E402
from cap_pilot.calibration import BinnedTable  # noqa: E402
from cap_pilot.methods import (load_run, build_call_table, plan_scores_table, fit_C, evaluate_choices, optimistic_reactive_from_pairs, brier, rank_corr, LAMBDAS,
                               percep_of, quantile_edges, _read_all)  # noqa: E402
from cap_pilot.perception_stats import paired_brier_diff  # noqa: E402
from analyze import decision_block, choices_from_scores, score_C  # noqa: E402

EDGES = {"m": [-1.0, 0.0, 1.0, 2.0, 3.0, 5.0], "s": [1.0, 1.5, 2.0, 3.0, 5.0]}


def ws(poses, q):
    return WorldState({n: (np.array(v[0]), np.array(v[1])) for n, v in poses.items()}, np.array(q))


def feats_of(e):
    """Obstruction margin and target slack of the evaluator's best candidate (or best dead candidate)."""
    if e.alive:
        c = e.candidates[e.best_idx]
    else:
        c = max(e.candidates, key=lambda c: c.margin_objects)
    return {"E_feasible": e.feasible, "n_alive": len(e.alive), "m_obs": float(c.margin_objects), "slack": float(c.target_fit),
            "reach": (-1.0 if c.reach_margin is None else float(c.reach_margin))}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--splits", default=None)
    ap.add_argument("--sigma", type=float, default=None, help="metres; bin normaliser when the run has no sigma_xy (regime P)"); a = ap.parse_args()
    out = os.path.abspath(a.out)
    run = load_run(out)
    rl_path = os.path.join(out, "band_relabel.json")
    if os.path.exists(rl_path):
        rl = json.load(open(rl_path))
        for df in (run.calls, run.plans):
            df["band"] = df["layout_id"].map(lambda l: rl.get(l, {}).get("band")).fillna(df["band"])
    splits = json.load(open(a.splits)) if a.splits else run.splits
    train, val, test = splits["train"], splits["val"], splits["test"]
    sigma = float(run.executor.get("sigma_xy", 0.0))
    if sigma == 0.0 and a.sigma:
        sigma = float(a.sigma)
    sig = max(sigma, 0.001)
    fidx = run.feature_index()
    pf = [q for q in _read_all(out, "plans.jsonl") if q.get("perception_failed")]
    pf_info = {"n_plan_rows": len(pf), "by_object": dict(Counter(o for q in pf for o in q.get("failed_objects", [])))}
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w); P = Primitive(s, k, w, pl, PrimitiveParams()); E = PredicateEvaluator(s, k, P)
    dest_of = lambda n: G_BASKET if n == "G" else P_REGION
    # ------------------------------------------------------------ per-call evaluator features (estimated and true state)
    t0 = time.time(); rows = []
    for _, c in run.calls.iterrows():
        pp = c["plan_poses"] if isinstance(c.get("plan_poses"), dict) else c["pre_poses"]
        fe = feats_of(E.evaluate(ws(pp, c["pre_q"]), c["obj"], dest_of(c["dest"])))
        ft = feats_of(E.evaluate(ws(c["pre_poses"], c["pre_q"]), c["obj"], dest_of(c["dest"])))
        se = c["side_effects"] if isinstance(c["side_effects"], dict) else {}
        rows.append({"call_id": c["call_id"], "layout_id": c["layout_id"], "parent_id": c["parent_id"], "k": c["k"], "plan": c["plan"], "call_index": c["call_index"],
                     "obj": c["obj"], "dest": c["dest"], "band": c["band"], "R_ok": bool(c["rollout"].get("all_ok")), "success": bool(c["success"]),
                     "failure_stage": c["failure_stage"], "cost": float(c["sim_seconds"]), "steps": int(c["control_steps"]),
                     "max_disturb": float(max(se.values())) if se else 0.0, "toppled": len(c["toppled"]) if isinstance(c["toppled"], list) else 0,
                     **fe, "m_true": ft["m_obs"], "slack_true": ft["slack"], "E_true_feasible": ft["E_feasible"],
                     **{sname: float(v) for sname, v in percep_of(fidx, c["layout_id"], c["k"], c["plan"], c["call_index"]).items()}})
    T = pd.DataFrame(rows); T["m_sig"] = T["m_obs"] / sig; T["s_sig"] = T["slack"] / sig
    for sname in ("p_extent_ratio", "p_score_agent", "p_score_wrist", "p_score_gap", "p_n_points", "p_merge_mode"):
        if sname not in T:
            T[sname] = np.nan
    print(f"evaluated {len(T)} calls in {time.time()-t0:.0f}s", flush=True)
    # ------------------------------------------------------------ U-a: the gap
    exec_stages = ("grasp_exec", "lift", "transport_exec", "release", "return")
    pos = T[T["R_ok"]]
    gap = {"n_calls": int(len(T)), "R_agreement": float((T["R_ok"] == T["success"]).mean()),
           "positive_verdict_calls": int(len(pos)), "positive_verdict_failure_rate": float(1 - pos["success"].mean()) if len(pos) else None,
           "negative_verdict_successes": int(((~T["R_ok"]) & T["success"]).sum()),
           "failure_stages": T[~T["success"]]["failure_stage"].value_counts().to_dict(),
           "cost_of_execution_failures_sim_s": float(T[T["failure_stage"].isin(exec_stages)]["cost"].mean()) if T["failure_stage"].isin(exec_stages).any() else None,
           "mean_disturbance_after_exec_failure_m": float(T[T["failure_stage"].isin(exec_stages)]["max_disturb"].mean()) if T["failure_stage"].isin(exec_stages).any() else None,
           "side_effect_violations": int(run.plans["side_effect_violation"].sum()),
           "by_call_type": {f"{o}->{d}": {"n": int(len(g)), "R_agreement": float((g["R_ok"] == g["success"]).mean()), "exec_fail_rate_given_R_ok": float(1 - g[g["R_ok"]]["success"].mean()) if g["R_ok"].any() else None}
                            for (o, d), g in T.groupby(["obj", "dest"])},
           "true_geometry_evaluator_agreement": float((T["E_true_feasible"] == T["success"]).mean())}
    # ------------------------------------------------------------ U-b: margin law among positive-verdict calls
    def bin_table_of(frame, col, edges):
        idx = np.digitize(frame[col].values, edges)
        out = []
        for b in range(len(edges) + 1):
            sel = frame[idx == b]
            out.append({"bin": b, "range": f"[{edges[b-1] if b>0 else '-inf'}, {edges[b] if b < len(edges) else 'inf'})", "n": int(len(sel)), "success": float(sel["success"].mean()) if len(sel) else None})
        return out
    bin_table = lambda col, edges: bin_table_of(pos, col, edges)
    mb = bin_table("m_sig", EDGES["m"]); sb = bin_table("s_sig", EDGES["s"])
    def spearman_bins(tab):
        xs = [t["bin"] for t in tab if t["n"] >= 10]; ys = [t["success"] for t in tab if t["n"] >= 10]
        return rank_corr(xs, ys) if len(xs) >= 3 else None
    width = None; width_s = None
    if len(pos) and 0 < pos["success"].mean() < 1:
        from sklearn.linear_model import LogisticRegression
        lr = LogisticRegression(C=1e4, max_iter=1000).fit(pos[["m_obs"]].values, pos["success"].astype(int).values)
        width = float(1.0 / abs(lr.coef_[0][0])) if lr.coef_[0][0] != 0 else None
        lr2 = LogisticRegression(C=1e4, max_iter=1000).fit(pos[["slack"]].values, pos["success"].astype(int).values)
        width_s = float(1.0 / abs(lr2.coef_[0][0])) if lr2.coef_[0][0] != 0 else None
    law = {"sigma": sigma, "bins_m_over_sigma": mb, "bins_slack_over_sigma": sb, "spearman_m": spearman_bins(mb), "spearman_s": spearman_bins(sb),
           "logistic_width_m_obs_m": width, "logistic_width_over_sigma": (width / sig) if width else None, "logistic_width_slack_m": width_s,
           "stage_by_m_bin": {t["range"]: pos[np.digitize(pos["m_sig"].values, EDGES["m"]) == t["bin"]]["failure_stage"].value_counts().to_dict() for t in mb if t["n"]}}
    law["bins_slack_by_obj"] = {obj: bin_table_of(g, "slack", [0.006, 0.010, 0.015, 0.020]) for obj, g in pos.groupby("obj")}
    # ------------------------------------------------------------ calibration layer (train parents), Brier on test positive-verdict calls
    tr = pos[pos["parent_id"].isin(train)]; te = pos[pos["parent_id"].isin(test)]
    table = BinnedTable.fit(EDGES, [{"m": r.m_sig, "s": r.s_sig} for r in tr.itertuples()], tr["success"].tolist())
    p_te = np.array([table.predict({"m": r.m_sig, "s": r.s_sig}, fallback="global")[0] for r in te.itertuples()]) if len(te) else np.zeros(0)
    cal = {"n_train": int(len(tr)), "n_test": int(len(te)), "brier_calibrated": brier(p_te, te["success"]) if len(te) else None,
           "brier_planner_constant": brier(np.ones(len(te)), te["success"]) if len(te) else None, "table": table.to_dict()}
    # variants: slack only, and slack + agent-visible perception self-signals (terciles of the train calls)
    EDGES_P = {"s": EDGES["s"], "x": quantile_edges(tr["p_extent_ratio"].dropna()), "sc": quantile_edges(tr["p_score_agent"].dropna())}
    keyp = lambda r: {"s": r.s_sig, "x": (0.0 if np.isnan(r.p_extent_ratio) else float(r.p_extent_ratio)), "sc": (0.0 if np.isnan(r.p_score_agent) else float(r.p_score_agent))}
    table_p = BinnedTable.fit(EDGES_P, [keyp(r) for r in tr.itertuples()], tr["success"].tolist())
    table_s = BinnedTable.fit({"s": EDGES["s"]}, [{"s": r.s_sig} for r in tr.itertuples()], tr["success"].tolist())
    if len(te):
        p_sig = np.array([table_p.predict(keyp(r), fallback="global")[0] for r in te.itertuples()])
        p_s = np.array([table_s.predict({"s": r.s_sig}, fallback="global")[0] for r in te.itertuples()])
        cal["variants"] = {"constant": brier(np.ones(len(te)), te["success"]), "ms": brier(p_te, te["success"]), "s_only": brier(p_s, te["success"]), "s_signals": brier(p_sig, te["success"])}
        cal["P-d"] = paired_brier_diff(p_sig, p_te, te["success"].astype(float).values, te["parent_id"].values)
        cal["P-d"]["holds"] = bool(cal["P-d"]["ci"][1] < 0.0)
        cal["P-d_vs_s_only"] = paired_brier_diff(p_sig, p_s, te["success"].astype(float).values, te["parent_id"].values)
        cal["P-d_vs_s_only"]["holds"] = bool(cal["P-d_vs_s_only"]["ci"][1] < 0.0)
    cal["edges_p"] = EDGES_P
    # ------------------------------------------------------------ decisions on test states
    plans = run.plans; plans_test = plans[plans["parent_id"].isin(test)]
    ridx = run.rollout_index()
    ct = {}
    for typ, g in T[T["parent_id"].isin(train)].groupby(["obj", "dest"]):
        succ = g[g["success"]]["cost"].mean() if g["success"].any() else 12.0
        fail = g[g["failure_stage"].isin(exec_stages)]["cost"].mean() if g["failure_stage"].isin(exec_stages).any() else 0.5 * succ
        ct[typ] = (float(succ), float(fail))
    def ecost(obj, dest, p, R):
        succ, fail = ct.get((obj, dest), (12.0, 6.0))
        return (p * succ + (1 - p) * fail) if R else 0.0
    call_idx = {(r.layout_id, r.k, r.plan, r.call_index): r for r in T.itertuples()}
    lays = json.load(open(os.path.join(out, "layouts.json"))); lay = {l["layout_id"]: l for l in lays}
    sc_cal, sc_calp, sc_roll, keys = {}, {}, {}, []
    for (lid, kk), R in ridx.items():
        d0 = call_idx.get((lid, kk, "direct", 0))
        if d0 is None or d0.parent_id not in test:
            continue
        keys.append((lid, kk))
        L = lay[lid]; Tn = L["target"]
        pD = float(d0.R_ok) * table.predict({"m": d0.m_sig, "s": d0.s_sig}, fallback="global")[0]
        sc_cal[(lid, kk)] = {"direct": (pD, ecost(Tn, "G", pD, d0.R_ok))}
        pDp = float(d0.R_ok) * table_p.predict(keyp(d0), fallback="global")[0]
        sc_calp[(lid, kk)] = {"direct": (pDp, ecost(Tn, "G", pDp, d0.R_ok))}
        sc_roll[(lid, kk)] = {"direct": (1.0 if d0.R_ok else 0.0, ct.get((Tn, "G"), (12.0, 6.0))[0])}
        est_poses = d0._asdict() and None
        c_direct = run.calls[(run.calls.layout_id == lid) & (run.calls.k == kk) & (run.calls.plan == "direct") & (run.calls.call_index == 0)].iloc[0]
        pp0 = c_direct["plan_poses"] if isinstance(c_direct.get("plan_poses"), dict) else c_direct["pre_poses"]
        st0 = ws(pp0, c_direct["pre_q"])
        for j, plan in ((0, "prep_o1"), (1, "prep_o2")):
            O = L["neighbors"][j]; pr = call_idx.get((lid, kk, plan, 0))
            if pr is None:
                continue
            p_prep = float(pr.R_ok) * table.predict({"m": pr.m_sig, "s": pr.s_sig}, fallback="global")[0]
            fn = feats_of(E.evaluate(P.nominal_state(st0, O, P_REGION), Tn, G_BASKET))
            Rn = bool(R.get(plan, {}).get("nominal_target", {}).get("all_ok", False))
            p_t = float(Rn) * table.predict({"m": fn["m_obs"] / sig, "s": fn["slack"] / sig}, fallback="global")[0]
            cost = ecost(O, "P", p_prep, pr.R_ok) + p_prep * ecost(Tn, "G", p_t, Rn)
            sc_cal[(lid, kk)][plan] = (p_prep * p_t, cost)
            p_prep_p = float(pr.R_ok) * table_p.predict(keyp(pr), fallback="global")[0]
            sigT = (fidx.get((lid, kk, "nominal_target", plan)) or {}).get("phi_percep") or {}
            p_t_p = float(Rn) * table_p.predict({"s": fn["slack"] / sig, "x": float(sigT.get("p_extent_ratio", 0.0)), "sc": float(sigT.get("p_score_agent", 0.0))}, fallback="global")[0]
            sc_calp[(lid, kk)][plan] = (p_prep_p * p_t_p, ecost(O, "P", p_prep_p, pr.R_ok) + p_prep_p * ecost(Tn, "G", p_t_p, Rn))
            feas = pr.R_ok and Rn
            sc_roll[(lid, kk)][plan] = (1.0 if feas else 0.0, ct.get((O, "P"), (14.0, 7.0))[0] + ct.get((Tn, "G"), (12.0, 6.0))[0])
    calls_tab = build_call_table(run); tab = plan_scores_table(run)
    C = fit_C(calls_tab, train, val, "cheap")
    test_states = tab[tab["parent_id"].isin(test)]
    sC = score_C(C, test_states)
    dec = {"direct_only": decision_block("direct_only", {kk_: {"direct": (1.0, 0.0)} for kk_ in sc_cal}, plans_test, compute_s=0.0),
           "planner_rollout": decision_block("planner_rollout", sc_roll, plans_test, rollout_mode=True, compute_s=None),
           "calibrated_evaluator": decision_block("calibrated_evaluator", sc_cal, plans_test, compute_s=None),
           "calibrated_evaluator_p": decision_block("calibrated_evaluator_p", sc_calp, plans_test, compute_s=None),
           "C_cheap": decision_block("C_cheap", sC, plans_test, compute_s=None)}
    # paired differences on the objective (calibrated evaluator minus others), reactive bound, R-wrong subset
    rng = np.random.default_rng(3); paired = {}
    pairs = [("calibrated_evaluator", o) for o in ("planner_rollout", "C_cheap", "direct_only")] + [("calibrated_evaluator_p", "calibrated_evaluator"), ("calibrated_evaluator_p", "planner_rollout")]
    for me, other in pairs:
        paired[f"{me} - {other}"] = {}
        for lam in LAMBDAS:
            da = dec[me]["_realised"][str(lam)]; db = dec[other]["_realised"][str(lam)]
            ga = {p: g for p, g in da.groupby("parent_id")}; gb = {p: g for p, g in db.groupby("parent_id")}
            ps = sorted(set(ga) & set(gb)); diffs = []
            for _ in range(500):
                pick = rng.choice(ps, len(ps), replace=True)
                diffs.append(np.mean([(ga[p]["success"] - lam * ga[p]["cost"]).mean() for p in pick]) - np.mean([(gb[p]["success"] - lam * gb[p]["cost"]).mean() for p in pick]))
            point = float(np.mean([(ga[p]["success"] - lam * ga[p]["cost"]).mean() for p in ps]) - np.mean([(gb[p]["success"] - lam * gb[p]["cost"]).mean() for p in ps]))
            paired[f"{me} - {other}"][str(lam)] = {"point": point, "ci": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]}
    rx = optimistic_reactive_from_pairs(plans_test)
    reactive = {"success": float(rx["success"].mean()), "sim_seconds": float(rx["sim_seconds"].mean()),
                "objective_by_lambda": {str(l): float((rx["success"] - l * rx["sim_seconds"]).mean()) for l in LAMBDAS}}
    # R-wrong states: R's verdict for some plan disagreed with the executed outcome
    wrong = set()
    for r in T[T["parent_id"].isin(test)].itertuples():
        if r.R_ok != r.success:
            wrong.add((r.layout_id, r.k))
    sub = {}
    for name in ("calibrated_evaluator", "calibrated_evaluator_p", "planner_rollout", "C_cheap", "direct_only"):
        ch = {kk_: v for kk_, v in dec[name]["by_lambda"]["0.01"]["_choices"].items() if kk_ in wrong}
        sub[name] = evaluate_choices(plans_test, ch) if ch else None
    for d in dec.values():
        d.pop("_realised", None)
        for e in d["by_lambda"].values():
            e.pop("_choices", None)
    res = {"run": out, "sigma_xy": sigma, "sigma_source": ("executor" if run.executor.get("sigma_xy", 0.0) else "--sigma"), "perception": run.executor.get("perception"), "perception_failed": pf_info,
           "n_test_states": len(keys), "gap": gap, "margin_law": law, "calibration": cal, "decisions": dec, "paired": paired,
           "reactive": reactive, "R_wrong_states": {"n": len(wrong), "by_method_at_lambda_0.01": sub}, "cost_table_train": {f"{o}->{d}": v for (o, d), v in ct.items()}}
    with open(os.path.join(out, "uncertainty_report.json"), "w") as f:
        json.dump(res, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    T.to_csv(os.path.join(out, "uncertainty_calls.csv"), index=False)
    # markdown
    L = [f"# Regime U/P report ({os.path.basename(out)}, sigma_xy = {sigma*1000:.0f} mm from {res['sigma_source']}; perception {res['perception']})", "", "## U-a gap", ""]
    L += [f"- calls {gap['n_calls']}; R agreement {gap['R_agreement']:.4f}; positive-verdict calls {gap['positive_verdict_calls']} with execution failure rate {gap['positive_verdict_failure_rate']}; negative-verdict successes {gap['negative_verdict_successes']}",
          f"- failure stages {gap['failure_stages']}; mean cost of execution failures {gap['cost_of_execution_failures_sim_s']} s; mean max disturbance after execution failure {gap['mean_disturbance_after_exec_failure_m']} m; side-effect violations {gap['side_effect_violations']}",
          f"- by call type: {gap['by_call_type']}", f"- exact evaluator on the TRUE geometry vs execution: {gap['true_geometry_evaluator_agreement']:.4f}", "",
          "## U-b margin law (positive-verdict calls)", "", "| m_obs/sigma bin | n | success |", "|---|---|---|"]
    for t in mb:
        rate = "-" if t["success"] is None else f"{t['success']:.3f}"
        L.append(f"| {t['range']} | {t['n']} | {rate} |")
    L += ["", "| slack/sigma bin | n | success |", "|---|---|---|"]
    L += [f"| {t['range']} | {t['n']} | {'-' if t['success'] is None else round(t['success'], 3)} |" for t in sb]
    for obj_, tab_ in law["bins_slack_by_obj"].items():
        L += ["", f"| slack bin (m), {obj_} | n | success |", "|---|---|---|"] + [f"| {t['range']} | {t['n']} | {'-' if t['success'] is None else round(t['success'], 3)} |" for t in tab_]
    L += ["", f"- Spearman(bin, success): m {law['spearman_m']}, slack {law['spearman_s']}; logistic width in m_obs {law['logistic_width_m_obs_m']} m = {law['logistic_width_over_sigma']} sigma; in slack {law['logistic_width_slack_m']} m",
          f"- failure stages by m bin: {law['stage_by_m_bin']}", "",
          "## Calibration layer", "", f"- train calls {cal['n_train']}, test positive-verdict calls {cal['n_test']}: Brier calibrated {cal['brier_calibrated']} vs planner's constant 1.0 {cal['brier_planner_constant']}",
          f"- variants (Brier on test positive-verdict calls): {cal.get('variants')}; P-d (s+signals minus m,s; negative = better): {cal.get('P-d')}; stricter, s+signals minus s only: {cal.get('P-d_vs_s_only')}; edges {cal['edges_p']}",
          f"- perception failures (plan rows excluded): {pf_info}", "",
          "## Decisions on test states (objective = success - lambda*cost)", "", "| method | lambda | success | sim s | objective [95% CI] | preps | unnecessary |", "|---|---|---|---|---|---|---|"]
    for mname, d in dec.items():
        for lam, e in d["by_lambda"].items():
            ci = (e.get("ci") or {}).get("objective_ci")
            L.append(f"| {mname} | {lam} | {e['success']:.3f} | {e['sim_seconds']:.1f} | {e['objective']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] | {e['n_prep']} | {e['unnecessary_prep']} |" if e["success"] is not None else f"| {mname} | {lam} | - | - | - | - | - |")
    L += ["", "Paired differences (calibrated evaluator minus other):", ""] + [f"- {k_}: " + "; ".join(f"lambda={lam}: {v['point']:+.3f} [{v['ci'][0]:+.3f}, {v['ci'][1]:+.3f}]" for lam, v in d.items()) for k_, d in paired.items()]
    L += ["", f"Optimistic reactive bound: success {reactive['success']:.3f}, {reactive['sim_seconds']:.1f} s, objective by lambda {reactive['objective_by_lambda']}", "",
          f"R-wrong test states (a plan's R verdict disagreed with its executed outcome): {len(wrong)}; realised outcome of each method's lambda=0.01 choices there: {sub}"]
    md = "\n".join(L) + "\n"
    with open(os.path.join(out, "uncertainty_report.md"), "w") as f:
        f.write(md)
    print(md)
    s.close()


if __name__ == "__main__":
    main()
