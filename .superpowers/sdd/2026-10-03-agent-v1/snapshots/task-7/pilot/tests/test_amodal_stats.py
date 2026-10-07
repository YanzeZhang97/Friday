import numpy as np, pandas as pd


def plans(n_states, success_fn, seed=0):
    rows = []
    for i in range(n_states):
        for plan in ("direct", "prep_o1", "prep_o2"):
            rows.append({"layout_id": f"L{i}", "parent_id": f"P{i // 2}", "k": 0, "plan": plan, "state_index": i, "success": bool(success_fn(i, plan)), "sim_seconds": 10.0, "band": "free"})
    return pd.DataFrame(rows)


def test_windows_cover_the_order():
    from cap_pilot.amodal_stats import windows
    w = windows(336, 6)
    assert w[0] == (0, 56) and w[-1] == (280, 336) and sum(hi - lo for lo, hi in w) == 336


def test_paired_windows_and_gain_fraction():
    from cap_pilot.amodal_stats import paired_windows, final_third
    none = plans(60, lambda i, p: False); priv = plans(60, lambda i, p: True)
    run = plans(60, lambda i, p: i >= 30)                      # learns half-way
    w = paired_windows(run, none, priv, 6)
    assert len(w) == 6 and w[0]["gain"] == 0.0 and w[-1]["gain"] == 1.0 and w[0]["n"] == 30
    ft = final_third(run, none, priv)
    assert ft["gain"] == 1.0 and ft["diff_none"]["point"] == 1.0 and ft["diff_none"]["ci"][0] > 0.0 and ft["n"] == 60


def test_k_trajectory_settles():
    from cap_pilot.amodal_stats import k_trajectory, settles_within
    learn = pd.DataFrame([{"key": ["medium", "low"], "used": True, "n": i + 1, "k_after": 0.19 + (0.2 if i < 5 else 0.01) * (-1) ** i, "state_index": i} for i in range(30)])
    traj = k_trajectory(learn, ("medium", "low"))
    assert len(traj) == 30 and traj[0][0] == 1
    s = settles_within(traj, 0.19, tol=0.05, from_n=20)
    assert s["ok"] and s["n_first_within"] == 6 and s["max_dev_after"] <= 0.011
    assert not settles_within(traj, 0.40, tol=0.05, from_n=20)["ok"]


def test_truth_k_and_residual_metrics():
    from cap_pilot.amodal_stats import truth_k, residual_metrics
    est = pd.DataFrame([{"obj": "alphabet_soup_1", "key": ["medium", "low"], "k_true": 0.2 + 0.01 * i, "err_raw_norm": 0.012, "err_norm": 0.003 * (i % 3), "state_index": i, "tag": f"t{i}"} for i in range(9)]
                       + [{"obj": "alphabet_soup_1", "key": ["medium", "low"], "k_true": 3.0, "err_raw_norm": 0.2, "err_norm": 0.2, "state_index": 9, "tag": "t9"}])
    assert abs(truth_k(est, ("medium", "low"))["median"] - 0.24) < 1e-9 and truth_k(est, ("medium", "low"))["n"] == 9      # gross row excluded
    learn = pd.DataFrame([{"call_id": f"c{i}", "obj": "alphabet_soup_1", "state_index": i, "intended_object": i != 4, "call_index": 0, "tag": f"t{i}"} for i in range(10)])
    # the other can's estimate from the same initial view (same tag) must not be counted: the grasp was on the soup
    est = pd.concat([est, pd.DataFrame([{"obj": "tomato_sauce_1", "key": ["medium", "low"], "k_true": 0.2, "err_raw_norm": 0.15, "err_norm": 0.15, "state_index": 0, "tag": "t0"}])], ignore_index=True)
    r = residual_metrics(est, learn, ["alphabet_soup_1", "tomato_sauce_1"], set(range(10)), 0.00425)
    assert r["n"] == 9 and abs(r["median_err"] - 0.003) < 1e-9 and abs(r["frac_within"] - 5 / 9) < 1e-9     # intended-object grasps only (t4 out), gross raw error kept


def test_signal_accuracy_and_identity_rate():
    from cap_pilot.amodal_stats import signal_accuracy, identity_rate
    learn = pd.DataFrame([{"residual_u": 0.010 + e, "true_residual_u": 0.010, "contact_at_start": s, "intended_object": i % 4 != 0}
                          for i, (e, s) in enumerate([(0.0005, False), (-0.0008, False), (0.0025, True), (0.0015, True)])])
    acc = signal_accuracy(learn)          # intended-object contacts only: rows 1-3
    assert abs(acc["mad_all"] - 0.0015) < 1e-9 and abs(acc["mad_clean"] - 0.0008) < 1e-9 and acc["n"] == 3 and acc["n_clean"] == 1
    assert abs(identity_rate(learn) - 0.25) < 1e-9
    learn2 = pd.concat([learn, pd.DataFrame([{"residual_u": None, "true_residual_u": None, "contact_at_start": False, "intended_object": False}])], ignore_index=True)
    assert abs(identity_rate(learn2) - 0.25) < 1e-9          # a grasp that touched nothing is not an identity error
    from cap_pilot.amodal_stats import no_contact_rate
    assert abs(no_contact_rate(learn2) - 0.2) < 1e-9


def test_learning_tag_derivation():
    from cap_pilot.amodal_stats import with_tags
    learn = pd.DataFrame([{"call_id": "L1-0-direct-0", "layout_id": "L1", "k": 0, "call_index": 0}, {"call_id": "L1-0-prep_o1-1", "layout_id": "L1", "k": 0, "call_index": 1}])
    t = with_tags(learn)["tag"].tolist()
    assert t == ["L1-0-est0", "L1-0-prep_o1-1"]


def test_verdict_rules():
    from cap_pilot.amodal_stats import verdicts
    rep = {"runs": {"o_binned_s0": {"final": {"gain": 0.85, "diff_none": {"point": 0.2, "ci": [0.1, 0.3]}}, "settle": {"ok": True}},
                    "o_binned_s1": {"final": {"gain": 0.9, "diff_none": {"point": 0.2, "ci": [0.1, 0.3]}}, "settle": {"ok": True}},
                    "o_global_s0": {"final": {"gain": 0.3, "diff_none": {"point": 0.05, "ci": [-0.1, 0.2]}}},
                    "o_bandit_s0": {"final": {"gain": 0.5, "diff_none": {"point": 0.1, "ci": [0.0, 0.2]}}}},
           "structure": {"binned_minus_global": {"point": 0.2, "ci": [0.1, 0.3]}, "object_harmed": {"cream_cheese_1": {"point": -0.2, "ci": [-0.3, -0.1]}}},
           "residual": {"binned": {"median_err": 0.003, "frac_within": 0.6}, "priv": {"median_err": 0.003, "frac_within": 0.62}},
           "signal_accuracy": {"mad_all": 0.0015, "mad_clean": 0.0006},
           "neutral": {"none_vs_p_raw": {"point": 0.01, "ci": [-0.02, 0.04]}, "priv_vs_p_corr": {"point": -0.01, "ci": [-0.04, 0.02]}}}
    v = verdicts(rep)
    assert v["A-1"] and v["A-2"] and v["A-3"] and v["A-4"] and v["A-6"] and v["A-7"]
    rep["residual"]["binned"]["frac_within"] = 0.4
    assert not verdicts(rep)["A-4"]


def test_load_estimates_derives_key_from_shape(tmp_path):
    import json
    from cap_pilot.amodal_stats import load_estimates
    row = {"tag": "L-0-est0", "layout_id": "L", "k": 0, "state_index": 0, "estimates": {
        "alphabet_soup_1": {"shape": {"hd": 1.25, "elev_deg": 34.0, "D": 0.062}, "key": None, "k_true": 0.2, "err_xy": [0.01, 0.0], "err_raw_xy": [0.01, 0.0], "failed": False},
        "cream_cheese_1": {"shape": {"hd": 0.25, "elev_deg": 34.0, "D": 0.06}, "key": ["flat", "low"], "k_true": 0.01, "err_xy": [0.0, 0.0], "err_raw_xy": [0.0, 0.0], "failed": False},
        "tomato_sauce_1": {"shape": None, "key": None, "k_true": None, "err_xy": None, "err_raw_xy": None, "failed": True}}}
    (tmp_path / "perception.jsonl").write_text(json.dumps(row) + "\n")
    df = load_estimates(str(tmp_path)).set_index("obj")
    assert df.loc["alphabet_soup_1", "key"] == ["medium", "low"] and df.loc["cream_cheese_1", "key"] == ["flat", "low"] and df.loc["tomato_sauce_1", "key"] is None


def test_settles_within_reports_where_it_stays_within():
    from cap_pilot.amodal_stats import settles_within
    traj = [(1, 0.20), (2, 0.40), (3, 0.21), (4, 0.22)]
    s = settles_within(traj, 0.20, tol=0.05, from_n=3)
    assert s["n_first_within"] == 1 and s["n_settled"] == 3 and s["ok"]
    assert settles_within([(1, 0.5), (2, 0.5)], 0.2, tol=0.05, from_n=1)["n_settled"] is None


def test_signal_bias_along_d():
    from cap_pilot.amodal_stats import signal_bias_along_d
    rows = []
    for i, (du, dev, start) in enumerate([(1.0, -0.0013, False), (-1.0, 0.0013, False), (0.9, -0.0014, False), (0.2, 0.01, False), (1.0, -0.008, True)]):
        rows.append({"obj": "alphabet_soup_1", "residual_u": 0.01 + dev, "true_residual_u": 0.01, "du": du, "contact_at_start": start, "intended_object": True, "k_obs": 0.22, "k_true": 0.20})
    rows.append({"obj": "cream_cheese_1", "residual_u": 0.05, "true_residual_u": 0.0, "du": 1.0, "contact_at_start": False, "intended_object": True, "k_obs": None, "k_true": None})
    b = signal_bias_along_d(pd.DataFrame(rows), objs=["alphabet_soup_1"])
    assert b["n"] == 4 and abs(b["median_along_d"] + 0.00135) < 1e-9 and b["n_clean"] == 3 and abs(b["median_along_d_clean"] + 0.0013) < 1e-9
    assert abs(b["k_obs_minus_k_true_median"] - 0.02) < 1e-9
