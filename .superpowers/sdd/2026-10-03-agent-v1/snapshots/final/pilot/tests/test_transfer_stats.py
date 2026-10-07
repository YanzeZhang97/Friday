import json, numpy as np, pandas as pd


def test_margins_follow_the_finger_opening_rule():
    from cap_pilot.transfer_stats import margin_of
    from cap_pilot.layouts import ObjectSpec
    assert abs(margin_of(ObjectSpec("can", (0.031, 0.031), 0.076), False) - 0.00425) < 1e-9
    assert abs(margin_of(ObjectSpec("cheese", (0.0406, 0.0213), 0.018), True) - 0.00910) < 1e-6      # box family closes across the short side
    assert abs(margin_of(ObjectSpec("milk", (0.0265, 0.0262), 0.131), False) - 0.0065) < 1e-9
    assert abs(margin_of(ObjectSpec("butter", (0.0381, 0.0198), 0.017), True) - 0.00985) < 1e-9


def _write_run(tmp_path, est_rows, learn_rows, plans=None, calls=None):
    (tmp_path / "perception.jsonl").write_text("".join(json.dumps(r) + "\n" for r in est_rows))
    (tmp_path / "learning.jsonl").write_text("".join(json.dumps(r) + "\n" for r in learn_rows))
    if plans is not None:
        (tmp_path / "plans.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plans))
    if calls is not None:
        (tmp_path / "calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in calls))


def est_row(tag, layout, obj, err_raw, err=None, hd=2.5, k_true=0.3, state=0):
    err = err_raw if err is None else err
    return {"tag": tag, "layout_id": layout, "k": 0, "state_index": state, "estimates": {obj: {
        "shape": {"hd": hd, "elev_deg": 35.0, "D": 0.053}, "key": None, "k_true": k_true, "failed": False,
        "err_xy": list(err), "err_raw_xy": list(err_raw)}}}


def learn_row(call_id, layout, obj, ci, intended=True, used=False, n=0, success=True, residual=0.01):
    return {"call_id": call_id, "layout_id": layout, "k": 0, "plan": "direct", "call_index": ci, "state_index": 0, "obj": obj, "key": ["tall", "low"],
            "used": used, "n": n, "reason": "ok" if used else "no_corrector", "residual_u": residual, "true_residual_u": residual + 0.001,
            "contact_at_start": False, "intended_object": intended, "success": success, "held_after_lift": success, "k_after": 0.3 if used else None}


def test_bias_from_run_takes_the_median_raw_error_of_intended_grasps(tmp_path):
    from cap_pilot.transfer_stats import bias_from_run
    ests = [est_row(f"L{i}-0-est0", f"L{i}", "milk_1", (0.010 + 0.002 * i, -0.001), state=i) for i in range(5)] + [est_row("L9-0-est0", "L9", "milk_1", (0.150, 0.0), state=9)]
    learns = [learn_row(f"L{i}-0-direct-0", f"L{i}", "milk_1", 0, intended=(i != 2)) for i in range(5)] + [learn_row("L9-0-direct-0", "L9", "milk_1", 0, intended=True)]
    _write_run(tmp_path, ests, learns)
    b = bias_from_run(str(tmp_path), ["milk_1"])
    assert abs(b["milk_1"][0] - 0.014) < 1e-9 and abs(b["milk_1"][1] + 0.001) < 1e-9        # L2 (not intended) and L9 (gross) excluded


def test_object_table_and_gain(tmp_path):
    from cap_pilot.transfer_stats import object_table, gain
    from cap_pilot.amodal_stats import load_learning, load_estimates
    ests = [est_row(f"L{i}-0-est0", f"L{i}", "milk_1", (0.015, 0.0), err=(0.002 + 0.001 * i, 0.0), state=i) for i in range(6)]
    learns = [learn_row(f"L{i}-0-direct-0", f"L{i}", "milk_1", 0, intended=(i != 5), success=(i % 2 == 0)) for i in range(6)]
    calls = [{"call_id": f"L{i}-0-direct-0", "obj": "milk_1", "parent_id": f"P{i}", "success": (i % 2 == 0), "layout_id": f"L{i}", "k": 0, "plan": "direct", "call_index": 0} for i in range(6)]
    _write_run(tmp_path, ests, learns, calls=calls)
    learn, est = load_learning(str(tmp_path)), load_estimates(str(tmp_path))
    t = object_table({"x": (pd.DataFrame(calls), learn, est)}, "milk_1", 0.0065)
    assert t["x"]["n"] == 5 and abs(t["x"]["median_err"] - 0.004) < 1e-9 and abs(t["x"]["frac_within"] - 1.0) < 1e-9 and abs(t["x"]["median_raw"] - 0.015) < 1e-9
    assert t["x"]["n_calls"] == 6 and abs(t["x"]["success"] - 0.5) < 1e-9
    assert gain(0.6, 0.2, 0.7) == 0.8 and gain(0.5, 0.5, 0.5) is None


def test_fewshot_curve_buckets_by_observations_before_the_grasp(tmp_path):
    from cap_pilot.transfer_stats import fewshot_curve
    from cap_pilot.amodal_stats import load_learning, load_estimates
    ests, learns = [], []
    for i in range(12):
        ests.append(est_row(f"L{i}-0-est0", f"L{i}", "milk_1", (0.015, 0.0), err=(0.010 if i < 4 else 0.002, 0.0), state=i))
        learns.append(learn_row(f"L{i}-0-direct-0", f"L{i}", "milk_1", 0, used=True, n=i + 1, success=(i >= 4)))
    _write_run(tmp_path, ests, learns)
    curve = fewshot_curve(load_learning(str(tmp_path)), load_estimates(str(tmp_path)), "milk_1", 0.0065)
    by = {c["bucket"]: c for c in curve}
    assert by["0"]["n"] == 1 and by["1-5"]["n"] == 5 and by["6-10"]["n"] == 5 and by["11-20"]["n"] == 1
    assert abs(by["1-5"]["median_err"] - 0.010) < 1e-9 or abs(by["1-5"]["median_err"] - 0.002) < 1e-9
    assert by["6-10"]["success"] == 1.0 and abs(by["6-10"]["median_err"] - 0.002) < 1e-9


def test_verdict_rules():
    from cap_pilot.transfer_stats import verdicts
    tall = {"x_none": {"median_err": 0.018, "success": 0.1}, "x_priv": {"median_err": 0.003, "success": 0.6},
            "x_binned_frozen": {"median_err": 0.0175, "success": 0.12, "gain": 0.04}, "x_global_frozen": {"median_err": 0.008, "success": 0.4, "gain": 0.6},
            "x_param_frozen": {"median_err": 0.004, "success": 0.5, "gain": 0.8}}
    rep = {"objects": {
        "butter_1": {"runs": {"x_none": {"median_err": 0.001}, "x_binned_frozen": {"median_err": 0.0012}, "x_param_frozen": {"median_err": 0.002}, "x_global_frozen": {"median_err": 0.012}}, "tall": False},
        "ketchup_1": {"runs": dict(tall), "tall": True, "pairs": {"param_vs_binned": {"point": -0.013, "ci": [-0.016, -0.010]}}},
        "milk_1": {"runs": dict(tall), "tall": True, "pairs": {"param_vs_binned": {"point": -0.013, "ci": [-0.016, -0.010]}}},
        "orange_juice_1": {"runs": dict(tall), "tall": True, "pairs": {"param_vs_binned": {"point": -0.013, "ci": [-0.016, -0.010]}}}},
        "fewshot": {"x_binned_online": {"ketchup_1": {"after5": {"median_err": 0.004, "gain": 0.95}}, "milk_1": {"after5": {"median_err": 0.004, "gain": 0.95}}, "orange_juice_1": {"after5": {"median_err": 0.004, "gain": 0.95}}},
                    "x_param_online": {"ketchup_1": {"after5": {"median_err": 0.004, "gain": 0.95}}, "milk_1": {"after5": {"median_err": 0.004, "gain": 0.95}}, "orange_juice_1": {"after5": {"median_err": 0.004, "gain": 0.95}}}}}
    v = verdicts(rep)
    assert v["B-1"] and v["B-2"] and v["B-3"] and v["B-4"]
    rep["objects"]["butter_1"]["runs"]["x_global_frozen"]["median_err"] = 0.002
    assert not verdicts(rep)["B-1"] and not verdicts(rep)["B-4"]


def test_after_observations_uses_all_calls_after_the_fifth_observation(tmp_path):
    from cap_pilot.transfer_stats import after_observations
    from cap_pilot.amodal_stats import load_learning, load_estimates
    ests, learns, calls = [], [], []
    for i in range(12):
        ests.append(est_row(f"L{i}-0-est0", f"L{i}", "milk_1", (0.015, 0.0), err=(0.010 if i < 6 else 0.002, 0.0), state=i))
        # states 0-3 carry the first five observations (two at state 1), then one per state
        n_after = min(i + 2, 5) if i <= 3 else 5 + (i - 3)
        learns.append(dict(learn_row(f"L{i}-0-direct-0", f"L{i}", "milk_1", 0, used=True, n=n_after, success=(i % 2 == 0)), state_index=i))
        calls.append({"call_id": f"L{i}-0-direct-0", "obj": "milk_1", "parent_id": f"P{i}", "success": (i % 2 == 0), "layout_id": f"L{i}", "k": 0, "plan": "direct", "call_index": 0, "state_index": i})
    # a second observation at state 1 (a helper grasp), so that the 5th used observation lands at state 3
    learns.append(dict(learn_row("L1-0-prep_o1-0", "L1", "milk_1", 0, used=True, n=3, success=True), state_index=1))
    calls.append({"call_id": "L1-0-prep_o1-0", "obj": "milk_1", "parent_id": "P1", "success": True, "layout_id": "L1", "k": 0, "plan": "prep_o1", "call_index": 0, "state_index": 1})
    # a grasp_plan failure (no learning row, no contact) at state 9 must count in the success
    calls.append({"call_id": "L9-0-prep_o1-0", "obj": "milk_1", "parent_id": "P9", "success": False, "layout_id": "L9", "k": 0, "plan": "prep_o1", "call_index": 0, "state_index": 9})
    _write_run(tmp_path, ests, learns, calls=calls)
    learn, est = load_learning(str(tmp_path)), load_estimates(str(tmp_path))
    r = after_observations(learn, pd.DataFrame(calls), est, "milk_1", ("tall", "low"), n_obs=5)
    assert r["state_from"] == 4                                 # the 5th observation lands at state 3; grasps from state 4 on count
    assert r["n_calls"] == 9 and abs(r["success"] - 4 / 9) < 1e-9   # 8 direct calls (4 successes) + the failed prep call
    assert r["n_intended"] == 8 and abs(r["median_err"] - 0.002) < 1e-9
    assert set(r["call_ids"]) == {f"L{i}-0-direct-0" for i in range(4, 12)} | {"L9-0-prep_o1-0"}
