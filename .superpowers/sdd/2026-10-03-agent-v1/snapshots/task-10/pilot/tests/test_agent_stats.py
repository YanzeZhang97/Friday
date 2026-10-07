# pilot/tests/test_agent_stats.py
import json, os, numpy as np, pandas as pd, pytest
from cap_pilot import agent_stats as S


def _write(dir_, rows, name):
    os.makedirs(dir_, exist_ok=True)
    with open(os.path.join(dir_, name), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def _run(tmp_path, name, success_rate, right_rate=0.9, wrong=0, questions=0, time_s=5.0, n=40, seed=0, p_before=0.8):
    rng = np.random.default_rng(seed); d = str(tmp_path / name)
    plans_eval, steps, steps_eval, plans = [], [], [], []
    for i in range(n):
        base = {"layout_id": f"L{i // 2}", "parent_id": f"P{i // 4}", "k": i % 2, "scene": "scene1", "state_index": i}
        succ = bool(rng.random() < success_rate)
        plans_eval.append({**base, "plan": "direct", "success": succ, "native_success": succ}); plans.append({**base, "plan": "direct", "success_agent": succ, "time_s": time_s, "questions": questions})
        right = bool(rng.random() < right_rate)
        steps.append({**base, "plan": "direct", "call_index": 0, "target": "t", "arm": name, "acted": True, "time_s": time_s, "questions": questions, "outcome_agent": "success" if succ else "failure",
                      "actions": [{"routine": "VerifyMarked", "cost_s": 1.2, "result": {"resolves": True}}, {"routine": "Act"}],
                      "updates": [{"routine": "Act.success", "p_before": p_before, "success": succ, "weight": 1.0}], "proactive": []})
        steps_eval.append({**base, "plan": "direct", "call_index": 0, "target": "t", "arm": name, "target_right_before_act": right, "acted_on_wrong": not right and i < wrong,
                           "resolution_landings": [{"routine": "VerifyMarked", "landing_after": "t" if right else "o"}], "call_success": succ})
    _write(d, plans_eval, "plans.eval.jsonl"); _write(d, plans, "plans.jsonl"); _write(d, steps, "steps.jsonl"); _write(d, steps_eval, "steps.eval.jsonl")
    json.dump({"arm": name, "scene": "scene1"}, open(os.path.join(d, "meta.json"), "w"))
    return d


def test_success_and_paired_diff(tmp_path):
    b0 = S.load_run(_run(tmp_path, "B0", 0.5, seed=1)); b2 = S.load_run(_run(tmp_path, "B2", 0.8, seed=2))
    s0 = S.success_by_plan(b0["plans_eval"]); assert 0.3 < s0["point"] < 0.7 and s0["n"] == 40
    d = S.paired_diff(b2, b0); assert d["n_pairs"] == 40 and d["point"] > 0 and d["ci"][0] <= d["point"] <= d["ci"][1]


def test_noise_floor_and_identity_and_cost(tmp_path):
    a = S.load_run(_run(tmp_path, "B2", 0.8, seed=3)); b = S.load_run(_run(tmp_path, "B2rep", 0.8, seed=4)); b1 = S.load_run(_run(tmp_path, "B1", 0.7, time_s=2.0, seed=5))
    assert 0.0 <= S.noise_floor(a, b) <= 1.0
    idm = S.identity_metrics(a); assert 0.7 <= idm["target_right_before_act"]["point"] <= 1.0 and idm["acted_on_wrong"]["n"] == 40
    c = S.cost_metrics(a, b1); assert c["extra_time_median_s"] == pytest.approx(3.0) and c["questions_per_state"] == 0.0


def test_calibration_regret_drift_cold_warm(tmp_path):
    a = S.load_run(_run(tmp_path, "B2", 0.8, seed=6, p_before=0.8))
    cal = S.calibration(a); assert "brier" in cal and any(b["n"] >= 20 for b in cal["bins"])
    r = S.regret(a); assert r["n_steps"] == 40 and r["mean_regret_s"] >= 0
    dr = S.drift(a); assert set(dr) == {"first_third", "last_third"}
    cw = S.cold_warm(a); assert cw["warm"]["n"] == 39


def test_per_plan_identity_episode_questions_proactive_ids_and_recorded_costs(tmp_path):
    d = str(tmp_path / "x"); base = {"parent_id": "P0", "scene": "scene1", "state_index": 0}
    pro = [{"id": "scene1:ketchup~tomato sauce", "tag": "L0-0"}]                          # one clarification, repeated in two step records of its state
    rows = (("prep_o1", 0, True), ("prep_o1", 1, False), ("direct", 0, True))
    steps = [{**base, "layout_id": "L0", "k": 0, "plan": p, "call_index": ci, "target": "t", "time_s": 31.0, "questions": 1,
              "actions": [{"routine": "AskUser", "cost_s": 10.0}, {"routine": "Act"}], "updates": [], "proactive": (pro if ci == 0 else [])} for p, ci, _ in rows]
    steps_eval = [{**base, "layout_id": "L0", "k": 0, "plan": p, "call_index": ci, "target_right_before_act": r, "acted_on_wrong": not r,
                   "resolution_landings": [{"routine": "AskUser", "landing_after": "t" if r else "o"}]} for p, ci, r in rows]
    _write(d, steps, "steps.jsonl"); _write(d, steps_eval, "steps.eval.jsonl"); _write(d, [], "plans.jsonl")
    _write(d, [{**base, "layout_id": "L0", "k": 0, "plan": p, "success": True} for p in ("direct", "prep_o1")], "plans.eval.jsonl")
    r = S.load_run(d)
    idm = S.identity_metrics(r)
    assert idm["target_right_before_act"]["n"] == 2 and idm["target_right_before_act"]["point"] == pytest.approx(0.5) and idm["acted_on_wrong"]["count"] == 1
    c = S.cost_metrics(r, None)
    assert c["questions_per_state"] == pytest.approx(1.5) and c["proactive_questions"] == 1 and c["proactive_max_per_pair"] == 1
    assert S.regret(r)["mean_regret_s"] == pytest.approx(10.0 / 3)                     # the recorded 10 s ask cost, not a fixed table
    assert len(S.restrict_k(r, {1})["steps"]) == 0 and len(S.restrict_k(r, {0})["steps"]) == 3 and S.k_values(r) == {0}


def test_ask_sweep_puts_b2_on_the_sweep_k(tmp_path):
    b2 = S.load_run(_run(tmp_path, "B2", 0.8, seed=13))                                  # k = 0 and 1
    a10 = S.restrict_k(S.load_run(_run(tmp_path, "ask10", 0.7, seed=14)), {0})            # a k = 1 run: perturbation 0 only
    sw = S.ask_sweep({"10": a10}, b2)
    assert sw["10"]["k"] == [0] and sw["B2_same_k"]["k"] == [0] and sw["B2_same_k"]["success"]["n"] == 20 and sw["10"]["success"]["n"] == 20


def test_e1_is_inclusive():
    rep = {"scenes": {"s": {"delta": 0.05, "paired": {"B2-B0": {"point": 0.1, "ci": [0.05, 0.15], "n_pairs": 9}}, "identity": {}, "cost": {}, "calibration": None, "vs_B2": {}}}}
    assert S.gates(rep)["E-1"]["per_scene"]["s"] is True


def test_gates_fail_closed_and_pass_on_a_clear_case(tmp_path):
    runs = {"scene1": {"B0": S.load_run(_run(tmp_path, "B0", 0.4, seed=7)), "B1": S.load_run(_run(tmp_path, "B1", 0.5, time_s=2.0, seed=8)),
                       "B2": S.load_run(_run(tmp_path, "B2", 0.95, right_rate=0.98, seed=9)), "B2rep": S.load_run(_run(tmp_path, "B2r", 0.95, right_rate=0.98, seed=10)),
                       "B2-fixed": S.load_run(_run(tmp_path, "B2f", 0.9, time_s=9.0, seed=11))}}
    rep = S.report(runs, None)
    g = S.gates(rep)
    assert set(g) == {"E-1", "E-2", "E-3", "E-4", "E-5"} and all(v["verdict"] in (True, False) for v in g.values())
    assert S.gates({"scenes": {}})["E-1"]["verdict"] is False          # nothing measured: fail closed
    md = S.render_markdown(rep); assert "E-1" in md and "scene1" in md
