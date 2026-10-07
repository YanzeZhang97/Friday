import numpy as np, pandas as pd, pytest
from cap_pilot.methods import (decide, optimistic_reactive_from_pairs, EX_ANTE_COLUMNS, OUTCOME_COLUMNS, brier,
                               fit_tree_classifier, cheap_rule_scores, LAMBDAS, evaluate_choices)

def test_decide_prefers_higher_utility_and_ties_to_direct():
    assert decide({"direct": (0.8, 10.0), "prep_o1": (0.9, 20.0)}, lam=0.0) == "prep_o1"
    assert decide({"direct": (0.8, 10.0), "prep_o1": (0.9, 20.0)}, lam=0.02) == "direct"
    assert decide({"direct": (0.5, 10.0), "prep_o1": (0.5, 10.0), "prep_o2": (0.5, 10.0)}, lam=0.0) == "direct"

def test_decisions_use_only_ex_ante_columns():
    assert not set(EX_ANTE_COLUMNS) & set(OUTCOME_COLUMNS)
    assert "success" in OUTCOME_COLUMNS and "phi_cheap" in EX_ANTE_COLUMNS

def test_optimistic_reactive():
    plans = pd.DataFrame([
        {"layout_id": "L", "k": 0, "plan": "direct", "success": False, "sim_seconds": 5.0},
        {"layout_id": "L", "k": 0, "plan": "prep_o1", "success": True, "sim_seconds": 14.0},
        {"layout_id": "L", "k": 0, "plan": "prep_o2", "success": False, "sim_seconds": 9.0},
        {"layout_id": "M", "k": 0, "plan": "direct", "success": True, "sim_seconds": 6.0},
        {"layout_id": "M", "k": 0, "plan": "prep_o1", "success": True, "sim_seconds": 15.0},
        {"layout_id": "M", "k": 0, "plan": "prep_o2", "success": True, "sim_seconds": 15.0}])
    r = optimistic_reactive_from_pairs(plans).set_index("layout_id")
    assert bool(r.loc["L", "success"]) is True and r.loc["L", "sim_seconds"] == 19.0
    assert bool(r.loc["M", "success"]) is True and r.loc["M", "sim_seconds"] == 6.0

def test_brier():
    assert brier(np.array([1.0, 0.0]), np.array([1, 0])) == 0.0
    assert brier(np.array([0.5, 0.5]), np.array([1, 0])) == pytest.approx(0.25)

def test_tree_classifier_learns_threshold():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"best_clr": rng.uniform(-0.05, 0.1, 400), "noise": rng.normal(size=400)})
    y = (X["best_clr"] > 0.01).astype(int).values
    groups = np.repeat(np.arange(40), 10)
    m = fit_tree_classifier(X, y, groups)
    p = m.predict_p(pd.DataFrame({"best_clr": [-0.03, 0.05], "noise": [0.0, 0.0]}))
    assert p[0] < 0.3 < 0.7 < p[1]

def test_cheap_rule_scores_monotone():
    thr = {"blocked": 0.1, "tight": 0.6, "near": 0.9, "free": 0.97}
    assert cheap_rule_scores(-0.01, thr) < cheap_rule_scores(0.01, thr) < cheap_rule_scores(0.03, thr) < cheap_rule_scores(0.1, thr)

def test_evaluate_choices_realised_outcomes():
    plans = pd.DataFrame([
        {"layout_id": "L", "k": 0, "plan": "direct", "success": False, "sim_seconds": 5.0},
        {"layout_id": "L", "k": 0, "plan": "prep_o1", "success": True, "sim_seconds": 14.0},
        {"layout_id": "L", "k": 0, "plan": "prep_o2", "success": False, "sim_seconds": 9.0}])
    ev = evaluate_choices(plans, {("L", 0): "prep_o1"})
    assert ev["success"] == 1.0 and ev["sim_seconds"] == 14.0 and ev["n"] == 1 and ev["n_prep"] == 1
    assert LAMBDAS[0] == 0.0

def test_load_run_does_not_double_count_merged_and_shards(tmp_path):
    import json, os
    from cap_pilot.methods import load_run
    rec = {"layout_id": "L", "parent_id": "L", "k": 0, "plan": "direct", "success": True, "sim_seconds": 1.0}
    (tmp_path / "plans.jsonl").write_text(json.dumps(rec) + "\n")
    os.makedirs(tmp_path / "workers" / "w0")
    (tmp_path / "workers" / "w0" / "plans.jsonl").write_text(json.dumps(rec) + "\n")
    (tmp_path / "workers" / "w0" / "calls.jsonl").write_text(json.dumps({"call_id": "c1", "layout_id": "L", "k": 0, "plan": "direct"}) + "\n")
    run = load_run(str(tmp_path))
    assert len(run.plans) == 1 and len(run.calls) == 1

def _synthetic_run(tmp_path):
    import json, os
    from cap_pilot.features import FEATURE_KEYS, FULL_KEYS
    cheap = {k: 0.1 for k in FEATURE_KEYS}; full = {k: 0.1 for k in FULL_KEYS}
    R = {"all_ok": True, "grasp_ok": True, "transport_ok": True, "return_ok": True, "candidate_idx": 0, "wall": 0.1}
    base = {"layout_id": "L", "parent_id": "P", "variant": "A", "role_set": "standard", "band": "free", "clearance": 0.1, "k": 0}
    feats = [{**base, "kind": "initial_direct", "obj": "cream_cheese_1", "dest": "G", "plan": "direct", "phi_cheap": cheap, "phi_full": full}]
    for pl, O in (("prep_o1", "alphabet_soup_1"), ("prep_o2", "tomato_sauce_1")):
        feats.append({**base, "kind": "initial_prep", "obj": O, "dest": "P", "plan": pl, "phi_cheap": cheap, "phi_full": full})
        feats.append({**base, "kind": "nominal_target", "obj": "cream_cheese_1", "dest": "G", "plan": pl, "phi_cheap": cheap, "phi_full": full})
        feats.append({**base, "kind": "actual_target", "obj": "cream_cheese_1", "dest": "G", "plan": pl, "phi_cheap": cheap, "phi_full": full})
    calls, plans = [], []
    for pl, objs in (("direct", [("cream_cheese_1", "G")]), ("prep_o1", [("alphabet_soup_1", "P"), ("cream_cheese_1", "G")]), ("prep_o2", [("tomato_sauce_1", "P"), ("cream_cheese_1", "G")])):
        for ci, (o, d) in enumerate(objs):
            calls.append({**base, "call_id": f"L-0-{pl}-{ci}", "plan": pl, "call_index": ci, "obj": o, "dest": d, "success": True, "failure_stage": None,
                          "sim_seconds": 10.0, "control_steps": 200, "rollout": R, "side_effects": {}, "post_poses": {}, "native_success": True})
        plans.append({**base, "plan": pl, "success": True, "raw_success": True, "sim_seconds": 10.0 * len(objs), "control_steps": 200, "prep_success": True if pl != "direct" else None,
                      "target_attempted": True, "target_success": True, "failure_stage": None, "side_effect_violation": False})
    rolls = [{**base, "R": {"direct": {"initial": R}, "prep_o1": {"prep": R, "nominal_target": R}, "prep_o2": {"prep": R, "nominal_target": R}}, "R_wall_total": 0.5}]
    for name, rows in (("features.jsonl", feats), ("calls.jsonl", calls), ("plans.jsonl", plans), ("rollouts.jsonl", rolls)):
        (tmp_path / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    from cap_pilot.methods import load_run
    return load_run(str(tmp_path))

def test_model_feature_columns_exclude_every_outcome_column(tmp_path):
    from cap_pilot.methods import build_call_table, plan_scores_table, feat_cols, q_cols, OUTCOME_COLUMNS
    run = _synthetic_run(tmp_path)
    calls = build_call_table(run); table = plan_scores_table(run)
    assert len(calls) == 5 and len(table) == 3
    forbidden = set(OUTCOME_COLUMNS) | {"cost", "control_steps", "failure_stage"}
    for fs in ("cheap", "full"):
        cols = feat_cols(calls, fs)
        assert cols and not (set(cols) & forbidden)
        assert all(c.split("__", 1)[1] not in forbidden for c in cols)
    for fs in ("cheap", "full"):
        for ind in (True, False):
            cols = q_cols(table, ind, fs)
            assert cols and not (set(cols) & forbidden)
            assert all(c.split("__", 1)[-1] not in forbidden for c in cols)
    # the rollout flags used by the rollout rule and the outcomes must be distinct columns
    assert {"R_direct_ok", "R_prep_ok", "R_nom_ok"} <= set(table.columns) and "success" in table.columns

def test_feat_cols_rejects_smuggled_outcome_column(tmp_path):
    import pandas as pd, pytest
    from cap_pilot.methods import build_call_table, feat_cols
    run = _synthetic_run(tmp_path)
    calls = build_call_table(run)
    calls["cheap__success"] = calls["success"]
    with pytest.raises(ValueError):
        feat_cols(calls, "cheap")


def test_percep_of_picks_the_feature_row_of_the_call_and_quantile_edges():
    from cap_pilot.methods import percep_of, quantile_edges
    fidx = {("L", 0, "initial_direct", "direct"): {"phi_percep": {"p_extent_ratio": 1.1}},
            ("L", 0, "initial_prep", "prep_o1"): {"phi_percep": {"p_extent_ratio": 1.5}},
            ("L", 0, "actual_target", "prep_o1"): {"phi_percep": {"p_extent_ratio": 2.5}},
            ("L", 0, "nominal_target", "prep_o1"): {"phi_percep": {"p_extent_ratio": 1.1}}}
    assert percep_of(fidx, "L", 0, "direct", 0) == {"p_extent_ratio": 1.1}
    assert percep_of(fidx, "L", 0, "prep_o1", 0) == {"p_extent_ratio": 1.5}
    assert percep_of(fidx, "L", 0, "prep_o1", 1) == {"p_extent_ratio": 2.5}
    assert percep_of(fidx, "L", 1, "prep_o1", 1) == {}
    assert quantile_edges([1, 2, 3, 4, 5, 6]) == [pytest.approx(2.6667, abs=1e-3), pytest.approx(4.3333, abs=1e-3)]
    assert quantile_edges([1.0, 1.0, 1.0]) == []
