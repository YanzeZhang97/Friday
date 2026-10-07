"""Report over the online amodal-corrector runs (design Section 8).
Usage: pilot/run.sh python scripts/analyze_online.py --runs o_binned_s0,o_binned_s1,o_binned_s2,o_global_s0,o_param_s0,o_bandit_s0 --out ../outputs/pilot/amodal_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd  # noqa: E402
from cap_pilot.methods import load_run  # noqa: E402
from cap_pilot.perception_stats import paired_run_diff  # noqa: E402
from cap_pilot.amodal_stats import (load_learning, load_estimates, paired_windows, final_third, paired_diff_on_states, k_trajectory, settles_within,  # noqa: E402
                                    truth_k, truth_k_by_object, residual_metrics, signal_accuracy, signal_bias_along_d, identity_rate, no_contact_rate, object_success, verdicts, render_markdown, CANS, HALF_SLACK)

CAN_KEY = ("medium", "low"); CHEESE_KEY = ("flat", "low")


def k_final_of(st: dict) -> dict:
    if not st:
        return {}
    if st.get("signal") == "contact":
        return {k: (float(np.median([o for o, _ in v])) if v else None) for k, v in st.get("obs", {}).items()}
    out = {}
    for k, al in st.get("alpha", {}).items():
        al, be = np.asarray(al, float), np.asarray(st["beta"][k], float)
        out[k] = float(st["arms"][int(np.argmax(al / (al + be)))])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot"))
    ap.add_argument("--runs", required=True); ap.add_argument("--none", default="o_none_s0"); ap.add_argument("--priv", default="o_priv_s0")
    ap.add_argument("--p-raw", default="p_raw"); ap.add_argument("--p-corr", default="p_corr"); ap.add_argument("--out", required=True)
    ap.add_argument("--windows", type=int, default=6)
    a = ap.parse_args()
    P = lambda n: os.path.join(a.root, n)
    none, priv = load_run(P(a.none)), load_run(P(a.priv))
    est_none, learn_none = load_estimates(P(a.none)), load_learning(P(a.none))
    est_priv, learn_priv = load_estimates(P(a.priv)), load_learning(P(a.priv))
    n_states = int(none.plans["state_index"].max()) + 1; final_states = set(range(n_states - n_states // 3, n_states))
    rep = {"n_states": n_states, "truth_k": {"can": truth_k(est_none, CAN_KEY), "cheese": truth_k(est_none, CHEESE_KEY)}, "truth_k_by_object": truth_k_by_object(est_none),
           "signal_accuracy": signal_accuracy(learn_none), "signal_accuracy_priv": signal_accuracy(learn_priv),
           "signal_bias": {"none": signal_bias_along_d(learn_none, CANS), "priv": signal_bias_along_d(learn_priv, CANS)}, "runs": {}, "residual": {}, "structure": {}, "bandit": {}, "param": {}}
    kt = rep["truth_k"]["can"]["median"]
    runs = {}
    for name in a.runs.split(","):
        r = load_run(P(name)); learn = load_learning(P(name)); est = load_estimates(P(name)); runs[name] = (r, learn, est)
        sp = os.path.join(P(name), "corrector_state.json"); st = json.load(open(sp)) if os.path.exists(sp) else {}
        traj = k_trajectory(learn, ("all",) if name.startswith("o_global") else CAN_KEY)
        rep["signal_bias"][name] = signal_bias_along_d(learn, CANS)
        rep["runs"][name] = {"windows": paired_windows(r.plans, none.plans, priv.plans, a.windows), "final": final_third(r.plans, none.plans, priv.plans),
                             "success_all": float(r.plans["success"].mean()), "k_final": k_final_of(st), "n_obs": {k: len(v) for k, v in st.get("obs", {}).items()},
                             "settle": (settles_within(traj, kt) if kt is not None and traj else {"ok": False, "n_total": len(traj), "k_true": kt}),
                             "identity_rate": identity_rate(learn), "no_contact_rate": no_contact_rate(learn), "reasons": (learn["reason"].value_counts().to_dict() if len(learn) else {}),
                             "trajectory_can_key": traj[:400]}
    first_binned = next((n for n in runs if n.startswith("o_binned")), None)
    if first_binned:
        r, learn, est = runs[first_binned]
        rep["residual"] = {"binned": residual_metrics(est, learn, CANS, final_states, HALF_SLACK["alphabet_soup_1"]),
                           "priv": residual_metrics(est_priv, learn_priv, CANS, final_states, HALF_SLACK["alphabet_soup_1"]),
                           "none": residual_metrics(est_none, learn_none, CANS, final_states, HALF_SLACK["alphabet_soup_1"]),
                           "cheese_binned": residual_metrics(est, learn, ["cream_cheese_1"], final_states, HALF_SLACK["cream_cheese_1"]),
                           "cheese_none": residual_metrics(est_none, learn_none, ["cream_cheese_1"], final_states, HALF_SLACK["cream_cheese_1"])}
        for n in runs:
            if n != first_binned:
                rep["residual"][n] = residual_metrics(runs[n][2], runs[n][1], CANS, final_states, HALF_SLACK["alphabet_soup_1"])
                rep["residual"]["cheese_" + n] = residual_metrics(runs[n][2], runs[n][1], ["cream_cheese_1"], final_states, HALF_SLACK["cream_cheese_1"])
    g = next((n for n in runs if n.startswith("o_global")), None)
    if first_binned and g:
        rb, rg = runs[first_binned][0], runs[g][0]
        rep["structure"] = {"binned_minus_global": paired_run_diff(rg.plans, rb.plans, (0.0,))["0.0"], "binned_minus_global_final": paired_diff_on_states(rg.plans, rb.plans, final_states),
                            "object_harmed": object_success(rb.calls, rg.calls), "global_vs_none_by_object": object_success(none.calls, rg.calls),
                            "binned_vs_none_by_object": object_success(none.calls, rb.calls), "priv_vs_none_by_object": object_success(none.calls, priv.calls)}
    b = next((n for n in runs if n.startswith("o_bandit")), None)
    if first_binned and b:
        rb, rbd = runs[first_binned][0], runs[b][0]
        learn_b = runs[b][1]; pulls = learn_b[learn_b["used"].fillna(False).astype(bool)] if len(learn_b) else learn_b
        rep["bandit"] = {"bandit_minus_binned_final": paired_diff_on_states(rb.plans, rbd.plans, final_states), "bandit_final": rep["runs"][b]["final"]["diff_none"],
                         "binned_final": rep["runs"][first_binned]["final"]["diff_none"],
                         "n_pulls_can_key": int(pulls["key"].apply(lambda k: k is not None and tuple(k) == CAN_KEY).sum()) if len(pulls) else 0,
                         "bandit_settle": rep["runs"][b]["settle"], "n_contacts_to_settle_binned": rep["runs"][first_binned]["settle"].get("n_settled")}
    p = next((n for n in runs if n.startswith("o_param")), None)
    if p:
        sp = os.path.join(P(p), "corrector_state.json"); st = json.load(open(sp)) if os.path.exists(sp) else {}
        ab = st.get("param") or [0.0, 0.0]
        rep["param"] = {"a_b": ab, "k_at_hd_0.3": float(np.clip(ab[0] + ab[1] * 0.3, 0, 1)), "k_at_hd_1.2": float(np.clip(ab[0] + ab[1] * 1.2, 0, 1)), "final": rep["runs"][p]["final"]}
    p_raw, p_corr = load_run(P(a.p_raw)), load_run(P(a.p_corr))
    rep["neutral"] = {"none_vs_p_raw": paired_run_diff(p_raw.plans, none.plans, (0.0,))["0.0"], "priv_vs_p_corr": paired_run_diff(p_corr.plans, priv.plans, (0.0,))["0.0"],
                      "success": {"p_raw": float(p_raw.plans["success"].mean()), "none": float(none.plans["success"].mean()), "p_corr": float(p_corr.plans["success"].mean()), "priv": float(priv.plans["success"].mean())}}
    rep["verdicts"] = verdicts(rep)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    open(a.out + ".md", "w").write(render_markdown(rep))
    print(render_markdown(rep))


if __name__ == "__main__":
    main()
