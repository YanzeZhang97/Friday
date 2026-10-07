import numpy as np, pandas as pd
WORKING = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")


def _synthetic(seed=0):
    rng = np.random.default_rng(seed); rows = []
    for p in range(30):
        for k in range(3):
            occ = rng.uniform(0.0, 0.6)
            for obj in WORKING:
                bias = np.array([0.001, 0.0]) if obj == "cream_cheese_1" else np.array([0.012, 0.0])
                for view in ("multiview", "closeup"):
                    gross = (view == "multiview" and obj != "cream_cheese_1" and rng.uniform() < 0.10)
                    e = (np.array([0.15, 0.1]) if gross else bias + rng.normal(0.0, 0.003 if view == "multiview" else 0.002, 2))
                    rows.append({"layout_id": f"L{p}", "parent_id": f"P{p}", "k": k, "obj": obj, "view": view, "failed": False, "invalid": False,
                                 "err_xy": [float(e[0]), float(e[1])], "err_norm": float(np.hypot(*e)), "err_along_cam": float(e[0]), "err_perp": float(e[1]),
                                 "z_err": 0.005, "yaw_err": (0.05 if obj == "cream_cheese_1" else None), "time_s": 1.7, "occluded_frac_agent": occ,
                                 "p_extent_ratio": (3.0 if gross else 1.1 + rng.normal(0, 0.05)), "p_score_agent": (0.02 if gross else 0.2),
                                 "p_score_wrist": 0.1, "p_score_gap": 0.05, "p_n_points": 2000.0, "T_look": (2.5 if view == "closeup" else None),
                                 "ik_ok": (True if view == "closeup" else None)})
    df = pd.DataFrame(rows); df["ex"] = df["err_xy"].map(lambda v: v[0]); df["ey"] = df["err_xy"].map(lambda v: v[1])
    return df


def test_cluster_bootstrap_and_auc_basics():
    from cap_pilot.perception_stats import cluster_bootstrap_mean, auc
    m, lo, hi = cluster_bootstrap_mean([1.0, 1.0, 1.0, 1.0], ["a", "a", "b", "b"], n_boot=50)
    assert m == 1.0 and lo == 1.0 and hi == 1.0
    assert auc([0.1, 0.2, 0.9, 0.8], [False, False, True, True]) == 1.0
    assert abs(auc([0.1, 0.9, 0.2, 0.8], [True, False, True, False]) - 0.0) < 1e-12
    assert auc([0.1, 0.2], [True, True]) is None


def test_summary_bias_gross_and_signals_on_synthetic_samples():
    from cap_pilot.perception_stats import summarize, self_signal_auc, closeup_comparison, occlusion_relation, verdicts, bias_json, u_equivalence, bias_r2, cross_object_correlation
    df = _synthetic()
    S = summarize(df, n_boot=200)
    can = S["multiview|alphabet_soup_1"]; cheese = S["multiview|cream_cheese_1"]
    assert abs(can["bias_x"] - 0.012) < 0.002 and can["bias_x_ci"][0] > 0.0 and 0.03 < can["gross_rate"] < 0.2
    assert cheese["bias_x_ci"][0] <= 0.002 and cheese["gross_rate"] == 0.0 and cheese["yaw_err_med_deg"] is not None
    assert 0.002 < can["sigma_resid"] < 0.0045 and can["n"] == 90
    mv = df[df["view"] == "multiview"]
    aucs = self_signal_auc(mv)
    assert aucs["p_extent_ratio"]["auc"] > 0.95 and aucs["p_score_agent"]["auc"] > 0.95 and aucs["p_score_agent"]["direction"] == "-"
    close = closeup_comparison(df)
    assert close["n_pairs"] == 270 and close["gross_close"] == 0.0 and close["gross_home"] > 0.03 and close["T_look_median"] == 2.5
    occ = occlusion_relation(mv)
    assert occ["n"] == 270 and abs(occ["spearman"]) < 0.25
    V = verdicts(S, aucs, occ, close)
    assert V["P-a_bias"] and V["P-a_self_diagnosis"] and V["P-c_lever"] and not V["P-b_occlusion"]
    b = bias_json(S)
    assert set(b) == set(WORKING) and abs(b["tomato_sauce_1"][0] - 0.012) < 0.002
    u = u_equivalence(mv)
    assert 0.002 < u["sigma_pooled"] < 0.0045 and u["frac_exceeds_half_slack"]["alphabet_soup_1"] > 0.9 and u["frac_exceeds_half_slack"]["cream_cheese_1"] < 0.05
    assert 0.5 < bias_r2(mv) < 0.7          # analytic: between-object variance 2.69e-5 over total 4.49e-5 (x and y axes) = 0.60
    c = cross_object_correlation(mv)
    assert c["n"] > 50 and abs(c["rx"]) < 0.3


def test_paired_diffs():
    from cap_pilot.perception_stats import paired_brier_diff, paired_run_diff
    y = np.array([1, 0, 1, 1, 0, 1, 1, 1]); g = ["a", "a", "b", "b", "c", "c", "d", "d"]
    d = paired_brier_diff(np.full(8, 0.75), np.full(8, 0.5), y, g, n_boot=100)
    assert abs(d["point"] + 0.0625) < 1e-9 and d["ci"][0] <= d["point"] <= d["ci"][1]   # the calibrated 0.75 beats 0.5 by 0.0625 in Brier
    same = paired_brier_diff(np.full(8, 0.7), np.full(8, 0.7), y, g, n_boot=100)
    assert same["point"] == 0.0 and same["ci"] == [0.0, 0.0]
    rows = [{"layout_id": f"L{i}", "parent_id": f"P{i//2}", "k": 0, "plan": pl, "success": True, "sim_seconds": 10.0} for i in range(8) for pl in ("direct", "prep_o1")]
    a = pd.DataFrame(rows); b = a.copy(); b["success"] = [i % 4 != 0 for i in range(len(b))]
    r = paired_run_diff(a, b, (0.0, 0.01), n_boot=100)
    assert r["0.0"]["n"] == 16 and abs(r["0.0"]["point"] + 0.25) < 1e-9 and r["0.0"]["ci"][1] < 0


def test_lever_verdict_requires_no_increase_in_gross_errors():
    from cap_pilot.perception_stats import verdicts
    close = {"n_pairs": 84, "gross_home": 0.15, "gross_close": 0.49, "med_home": 0.0128, "med_close": 0.0087, "T_look_median": 1.2}
    assert verdicts({}, {}, {"spearman": None, "tercile_gross": [None, None, None]}, close)["P-c_lever"] is False
    close["gross_close"] = 0.10
    assert verdicts({}, {}, {"spearman": None, "tercile_gross": [None, None, None]}, close)["P-c_lever"] is True


def test_occlusion_relation_reports_within_object_rates():
    from cap_pilot.perception_stats import occlusion_relation
    df = _synthetic(); mv = df[df["view"] == "multiview"].copy()
    mv.loc[mv["occluded_frac_agent"] < 0.3, "occluded_frac_agent"] = 0.0          # most estimates unoccluded, as in the data
    # make occluded alphabet-soup estimates gross: an object-conditioned effect the pooled Spearman cannot see
    occ = (mv["obj"] == "alphabet_soup_1") & (mv["occluded_frac_agent"] > 0.0)
    mv.loc[occ, "err_norm"] = 0.15; mv.loc[occ, "ex"] = 0.15
    r = occlusion_relation(mv)
    b = r["by_obj"]["alphabet_soup_1"]
    assert b["n_occluded"] == int(occ.sum()) and b["gross_occluded"] == 1.0 and b["gross_unoccluded"] < 0.2
    assert r["by_obj"]["cream_cheese_1"]["gross_occluded"] == 0.0
