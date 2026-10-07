"""Markdown rendering of the transfer-screen results (protocol Sections 8 and 10)."""
from __future__ import annotations


def _f(x, nd=3):
    if x is None:
        return "-"
    try:
        if x != x:
            return "nan"
    except Exception:
        pass
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def render(res: dict) -> str:
    L = ["# Transfer screen report", "", f"Run: `{res['run']}`; test parents: {res['n_test_parents']}, test layouts x perturbations: {res['n_test_states']}; "
         f"compositional states: {res['n_comp_states']}.", ""]
    L += ["## Decision quality across cost weights (standard test set)", ""]
    L += ["| method | lambda | success [95% CI] | sim s | objective = success - lambda*cost [95% CI] | preps | unnecessary preps | compute (s/state) |", "|---|---|---|---|---|---|---|---|"]
    for m, d in res["decisions"].items():
        for lam, e in d["by_lambda"].items():
            ci = e.get("ci") or {}
            sci = ci.get("success_ci"); oci = ci.get("objective_ci")
            L.append(f"| {m} | {lam} | {_f(e['success'])} [{_f(sci[0]) if sci else '-'}, {_f(sci[1]) if sci else '-'}] | {_f(e['sim_seconds'], 1)} | "
                     f"{_f(e.get('objective'))} [{_f(oci[0]) if oci else '-'}, {_f(oci[1]) if oci else '-'}] | {e['n_prep']} | {e['unnecessary_prep']} | {_f(d.get('compute_s_per_state'), 4)} |")
    L += ["", "Paired group-bootstrap of objective differences (point [95% CI]):", ""]
    for pair, d in res.get("paired_differences", {}).items():
        L.append(f"- {pair}: " + "; ".join(f"lambda={lam}: {_f(v['point'])} [{_f(v['ci'][0])}, {_f(v['ci'][1])}]" for lam, v in d.items()))
    cr = res.get("cheap_rule_params", {})
    L += ["", f"Cheap rule (tuned on validation parents): band success probabilities {cr.get('band_p')}, cost = {_f(cr.get('cost_coef', [None, None])[0], 2)} + {_f(cr.get('cost_coef', [None, None])[1], 2)} * destination distance."]
    r = res["reactive"]
    L += ["", f"Optimistic reactive policy (evaluator-only bound): success {_f(r['success'])}, sim s {_f(r['sim_seconds'], 1)}.", ""]
    L += ["## Prediction quality (held-out test parents)", "", "| model | call type | n | Brier | base rate |", "|---|---|---|---|---|"]
    for m, d in res["prediction"].items():
        for ct, e in d.items():
            L.append(f"| {m} | {ct} | {e['n']} | {_f(e['brier'])} | {_f(e['base_rate'])} |")
    L += ["", "## Intervention effect prediction (paired, test set)", "", "| model | n pairs | Pearson(pred delta, realised delta) | Spearman | full-plan Brier (prepared) | full-plan Brier (direct) |", "|---|---|---|---|---|---|"]
    for m, e in res["effect"].items():
        L.append(f"| {m} | {e['n']} | {_f(e['pearson'])} | {_f(e['spearman'])} | {_f(e['brier_prep'])} | {_f(e['brier_direct'])} |")
    L += ["", "## Nominal versus actual post-preparation state (attempted target calls, test set)", ""]
    for m, e in res["nominal_vs_actual"].items():
        L.append(f"- {m}: n={e['n']}, Brier nominal {_f(e['brier_nominal'])}, Brier actual {_f(e['brier_actual'])}, mean |p_nominal - p_actual| {_f(e['mean_abs_diff'])}")
    L += ["", "## Coverage of nominal-state queries", ""]
    c = res["coverage"]
    L.append(f"- nominal queries: {c['n']}; median standardised NN distance to training rows {_f(c['median_nn'])} (test initial-state rows: {_f(c.get('test_initial_median_nn'))}; leave-one-parent-out baseline among training rows: {_f(c['train_median_nn'])}); "
             f"abs error for queries farther than the baseline ({c.get('n_low_coverage')} queries) {_f(c['err_low_coverage'])} vs nearer ({c.get('n_high_coverage')} queries) {_f(c['err_high_coverage'])}")
    L += ["", "## Learning curve (nested training groups; test Brier and decision success at lambda=0.01)", "", "| train parents | C_cheap Brier | Q Brier | C_cheap success | Q success |", "|---|---|---|---|---|"]
    for e in res["learning_curve"]:
        L.append(f"| {e['n_train']} | {_f(e['C_brier'])} | {_f(e['Q_brier'])} | {_f(e['C_success'])} | {_f(e['Q_success'])} |")
    L += ["", "## Compositional (role-swapped) test set", "", "| method | Brier (plan-level) | success at lambda=0.01 | sim s |", "|---|---|---|---|"]
    for m, e in res["compositional"].items():
        L.append(f"| {m} | {_f(e.get('brier'))} | {_f(e.get('success'))} | {_f(e.get('sim_seconds'), 1)} |")
    L += ["", "## Robustness", "", f"- disagreement layouts (prepared plan succeeds where direct fails in >= 2 of 3 perturbations): {res['robustness']['n_disagreement_layouts']} of {res['robustness']['n_test_layouts']} (predeclared minimum {res['robustness']['min_required']}) -> {'conclusive' if res['robustness']['conclusive'] else 'INCONCLUSIVE decision comparison'}",
          f"- best method by lambda (success, then cost): {res['robustness']['best_by_lambda']}",
          f"- test states on which methods choose differently, per lambda: {res.get('method_disagreements')}",
          f"- test parents by band: {res.get('test_band_composition')} (splits file: {res.get('splits_file')})"]
    L += ["", "## Planner-versus-execution gap and failure stages (all test calls)", "", f"- R agreement {res['gap']['agree_rate']}; positive-verdict execution failures {res['gap']['positive_verdict_exec_failures']}; failure stages {res['gap']['failure_stages']}",
          f"- direct success by band: {res['gap']['direct_by_band']}"]
    L += ["", "## Section 10 decision table", "", "| result row | observed | verdict |", "|---|---|---|"]
    for row in res["decision_table"]:
        L.append(f"| {row['row']} | {row['observed']} | {row['verdict']} |")
    return "\n".join(L) + "\n"
