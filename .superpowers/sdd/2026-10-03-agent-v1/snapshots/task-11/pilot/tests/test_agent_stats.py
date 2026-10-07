# pilot/tests/test_agent_stats.py
import json, os, runpy, numpy as np, pandas as pd, pytest
from types import SimpleNamespace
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
        right = bool(rng.random() < right_rate); cid = f"L{i // 2}-{i % 2}-direct-0"
        steps.append({**base, "plan": "direct", "call_index": 0, "call_id": cid, "target": "t", "arm": name, "acted": True, "abstained": False, "time_s": time_s, "questions": questions, "outcome_agent": "success" if succ else "failure",
                      "actions": [{"routine": "VerifyMarked", "cost_s": 1.2, "result": {"resolves": True}}, {"routine": "Act"}],
                      "updates": [{"routine": "Act.success", "p_before": p_before, "success": succ, "weight": 1.0}], "proactive": []})
        steps_eval.append({**base, "plan": "direct", "call_index": 0, "call_id": cid, "target": "t", "arm": name, "target_right_before_act": right, "acted_on_wrong": not right and i < wrong,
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
    c = S.cost_metrics(a, b1)                                                                  # R-49: agent time (the same 1.2 s check in both runs), total time 5 s against 2 s
    assert c["extra_time_median_s"] == pytest.approx(0.0) and c["extra_total_time_median_s"] == pytest.approx(3.0) and c["questions_per_state"] == 0.0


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
    steps = [{**base, "layout_id": "L0", "k": 0, "plan": p, "call_index": ci, "call_id": f"L0-0-{p}-{ci}", "target": "t", "time_s": 31.0, "questions": 1,
              "actions": [{"routine": "AskUser", "cost_s": 10.0}, {"routine": "Act"}], "updates": [], "proactive": (pro if ci == 0 else [])} for p, ci, _ in rows]
    steps_eval = [{**base, "layout_id": "L0", "k": 0, "plan": p, "call_index": ci, "call_id": f"L0-0-{p}-{ci}", "target_right_before_act": r, "acted_on_wrong": not r,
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
    assert set(g) == {"E-1", "E-2", "E-3", "E-4", "E-5"} and all(g[e]["verdict"] in (True, False) for e in ("E-2", "E-3", "E-4", "E-5"))
    assert g["E-1"]["verdict"] is None and g["E-1"]["per_scene"]["scene1"] in (True, False)    # R-54: scene 2 missing, reported, not passed
    assert S.gates({"scenes": {}})["E-1"]["verdict"] is False          # nothing measured: fail closed
    md = S.render_markdown(rep); assert "E-1" in md and "scene1" in md
    assert "extra over B1, agent / total (s)" in md and "| 0.0 / 3.0 |" in md                   # R-55: B2's extra agent time 0.0 s (the same 1.2 s check), total 3.0 s


def test_calibration_bins_hold_every_boundary_value(tmp_path):                      # R-47: one integer bin index per value, no float bin edges
    d = str(tmp_path / "c"); base = {"layout_id": "L0", "parent_id": "P0", "k": 0, "scene": "scene1", "state_index": 0, "plan": "direct"}
    ups = [{"routine": "VerifyMarked.resolves", "p_before": p, "success": True, "weight": 1.0} for p in (0.6, 0.3, 0.7, 1.0)]
    _write(d, [{**base, "call_index": 0, "target": "t", "time_s": 0.0, "questions": 0, "actions": [], "updates": ups, "proactive": []}], "steps.jsonl"); _write(d, [], "plans.eval.jsonl")
    cal = S.calibration(S.load_run(d)); bins = {b["lo"]: b for b in cal["bins"]}
    assert sorted(bins) == [0.3, 0.6, 0.7, 0.9] and all(b["n"] == 1 for b in bins.values()) and sum(b["n"] for b in cal["bins"]) == cal["n"] == 4
    assert [bins[lo]["hi"] for lo in (0.3, 0.6, 0.7, 0.9)] == pytest.approx([0.4, 0.7, 0.8, 1.0]) and [bins[lo]["predicted"] for lo in (0.3, 0.6, 0.7, 0.9)] == pytest.approx([0.3, 0.6, 0.7, 1.0])


def test_agent_time_leaves_out_the_executor_seconds(tmp_path):                      # R-49: E-3 reads the agent's own time per episode
    acts = [{"routine": "VerifyMarked", "cost_s": 1.2, "resolution": True},
            {"routine": "Act", "cost_s": 12.3, "pre_checks": [{"routine": "YesNoCheck", "cost_s": 0.3}]}]           # the Act charged 12.0 s of the executor plus the 0.3 s check (R-37)
    assert S.agent_time(acts) == pytest.approx(1.5)
    assert S.agent_time([{"routine": "ActRaised", "cost_s": 10.2, "pre_checks": [{"routine": "VerifyMarked", "target": "n", "cost_s": 1.2}]}]) == pytest.approx(1.2)
    base = {"layout_id": "L0", "parent_id": "P0", "k": 0, "scene": "scene1", "state_index": 0, "plan": "direct", "call_index": 0, "target": "t", "questions": 0, "updates": [], "proactive": []}
    _write(str(tmp_path / "b2"), [{**base, "time_s": 13.5, "actions": acts}], "steps.jsonl")
    _write(str(tmp_path / "b1"), [{**base, "time_s": 10.0, "actions": [{"routine": "Act", "cost_s": 10.0, "pre_checks": []}]}], "steps.jsonl")     # one-shot: the executor only
    for r in ("b1", "b2"):
        _write(str(tmp_path / r), [], "plans.eval.jsonl")
    c = S.cost_metrics(S.load_run(str(tmp_path / "b2")), S.load_run(str(tmp_path / "b1")))
    assert c["agent_time_per_episode_median_s"] == pytest.approx(1.5) and c["time_per_episode_median_s"] == pytest.approx(13.5)
    assert c["extra_time_median_s"] == pytest.approx(1.5) and c["extra_total_time_median_s"] == pytest.approx(3.5)


def test_invalid_states_stay_out_of_the_plan_tables(tmp_path):                      # R-50: the invalid-layout row now sits in plans.eval.jsonl
    d = _run(tmp_path, "B2", 0.8, seed=15)
    bad = {"layout_id": "LX", "parent_id": "PX", "k": 0, "scene": "scene1", "state_index": 40, "target_name": "t", "invalid": True}
    with open(os.path.join(d, "plans.jsonl"), "a") as f:
        f.write(json.dumps(bad) + "\n")
    with open(os.path.join(d, "plans.eval.jsonl"), "a") as f:
        f.write(json.dumps({**bad, "band": "near", "clearance": 0.01, "message": "drift=0.0100 tilt=4.0 fell=False placed=0.0020"}) + "\n")
    r = S.load_run(d); s = S.success_by_plan(r["plans_eval"])
    assert s["n"] == 40 and np.isfinite(s["point"]) and len(r["plans"]) == 40 and S.paired_diff(r, r)["n_pairs"] == 40


def _episode_rows(tmp_path, name, rows):
    """A run from (layout_id, k, plan, call_index, acted, outcome, right, plan success, state_index, actions) rows: steps, steps.eval and plans.eval."""
    d = str(tmp_path / name); steps, ev, pe = [], [], {}
    for lid, k, plan, ci, acted, outcome, right, succ, si, acts in rows:
        b = {"layout_id": lid, "parent_id": "P" + lid, "k": k, "scene": "scene1", "state_index": si, "plan": plan, "call_index": ci, "call_id": f"{lid}-{k}-{plan}-{ci}", "target": "t"}
        steps.append({**b, "acted": acted, "abstained": outcome == "abstained", "outcome_agent": outcome, "time_s": 12.0 * acted + sum(a.get("cost_s", 0.0) for a in acts),
                      "questions": 0, "actions": acts, "updates": [], "proactive": []})
        ev.append({**b, "target_right_before_act": (right if acted else None), "acted_on_wrong": bool(acted and not right), "resolution_landings": []})
        pe[(lid, k, plan)] = {k_: b[k_] for k_ in ("layout_id", "parent_id", "k", "scene", "state_index", "plan")} | {"success": succ}
    _write(d, steps, "steps.jsonl"); _write(d, ev, "steps.eval.jsonl"); _write(d, list(pe.values()), "plans.eval.jsonl")
    return S.load_run(d)


def test_abstentions_and_the_e2_denominator(tmp_path):                              # R-53: one episode abstains without acting
    V = [{"routine": "VerifyMarked", "cost_s": 1.2, "resolution": True}]
    r = _episode_rows(tmp_path, "noask", [("L0", 0, "direct", 0, True, "success", True, True, 0, V), ("L0", 0, "prep_o1", 0, True, "success", True, False, 0, V),
                                           ("L0", 0, "prep_o1", 1, True, "failure", False, False, 0, V), ("L1", 0, "direct", 0, False, "abstained", None, False, 1, V),
                                           ("L1", 0, "prep_o1", 0, True, "success", True, True, 1, V)])
    a = S.abstention_metrics(r)
    assert a["abstentions_per_episode"] == pytest.approx(0.25) and a["share_episodes_without_act"] == pytest.approx(0.25) and a["episodes"] == 4
    assert a["outcomes_agent"] == {"abstained": 1, "failure": 1, "success": 3}
    i = S.identity_metrics(r); assert i["plans_with_act"] == 3 and i["plans"] == 4 and i["target_right_before_act"]["point"] == pytest.approx(2 / 3)
    rep = S.report({"scene1": {"B2-noask": r}}, None)
    assert rep["scenes"]["scene1"]["abstention"]["B2-noask"] == a and rep["scenes"]["scene1"]["identity"]["B2-noask"]["plans_with_act"] == 3
    md = S.render_markdown(rep); assert "abstentions per episode" in md and "| B2-noask | 3 of 4 | 0.25 | 0.25 |" in md


def test_e1_needs_both_declared_scenes():                                           # R-54: a report with one scene is reported, not passed
    ok = {"delta": 0.05, "paired": {"B2-B0": {"point": 0.1, "ci": [0.06, 0.15], "n_pairs": 9}}, "identity": {}, "cost": {}, "calibration": None, "vs_B2": {}}
    low = {**ok, "paired": {"B2-B0": {"point": 0.1, "ci": [0.01, 0.15], "n_pairs": 9}}}
    assert S.gates({"scenes": {"scene1": ok}})["E-1"]["verdict"] is None and S.gates({"scenes": {"scene2": ok}})["E-1"]["verdict"] is None
    assert S.gates({"scenes": {"scene1": ok, "scene2": ok}})["E-1"]["verdict"] is True and S.gates({"scenes": {"scene1": ok, "scene2": low}})["E-1"]["verdict"] is False


def test_ci_uses_1000_resamples(monkeypatch):                                       # R-56
    seen = []
    monkeypatch.setattr(S, "cluster_bootstrap_mean", lambda v, g, n, seed: (seen.append(n), (1.0, 1.0, 1.0))[1])
    S._ci([1.0], ["P0"]); assert seen == [1000]


def test_regret_pairs_by_call_id_and_is_none_without_eval_rows(tmp_path):          # R-57
    base = {"layout_id": "L0", "parent_id": "P0", "k": 0, "scene": "scene1", "state_index": 0, "plan": "direct", "target": "t"}
    steps = [{**base, "call_id": "a", "call_index": 0, "actions": [{"routine": "VerifyMarked", "cost_s": 1.2}, {"routine": "AskUser", "cost_s": 10.0}, {"routine": "Act"}]},
             {**base, "call_id": "b", "call_index": 1, "actions": [{"routine": "AskUser", "cost_s": 10.0}, {"routine": "Act"}]}]
    ev = [{**base, "call_id": "b", "call_index": 1, "resolution_landings": [{"routine": "AskUser", "landing_after": "t"}]},                    # written in the other order
          {**base, "call_id": "a", "call_index": 0, "resolution_landings": [{"routine": "VerifyMarked", "landing_after": "t"}, {"routine": "AskUser", "landing_after": "t"}]}]
    d = str(tmp_path / "r"); _write(d, steps, "steps.jsonl"); _write(d, ev, "steps.eval.jsonl"); _write(d, [], "plans.eval.jsonl")
    r = S.regret(S.load_run(d)); assert r["n_steps"] == 2 and r["mean_regret_s"] == pytest.approx(5.0)   # a: 11.2 - 1.2 = 10; b: 10 - 10 = 0 (by position: 0.6)
    d2 = str(tmp_path / "r2"); _write(d2, steps, "steps.jsonl"); _write(d2, [], "plans.eval.jsonl")
    r2 = S.regret(S.load_run(d2)); assert r2["mean_regret_s"] is None and r2["n_steps"] == 0


def test_load_run_refuses_a_missing_run(tmp_path):                                  # R-58: an analysis must not show an empty arm
    with pytest.raises(FileNotFoundError, match="nowhere"):
        S.load_run(str(tmp_path / "nowhere"))
    d = str(tmp_path / "no_eval"); _write(d, [], "steps.jsonl")
    with pytest.raises(FileNotFoundError, match="plans.eval.jsonl"):
        S.load_run(d)


def test_plan_truth_success_follows_the_pilot_rule():                               # R-61: harness.py's rule over every executed attempt
    ns = runpy.run_path(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "run_agent.py"))
    rec = lambda ok, moved=0.0, toppled=(), off=(): SimpleNamespace(success=ok, side_effects={"o": moved}, toppled=list(toppled), off_table=list(off))
    pt = ns["plan_truth"]
    assert pt([rec(True), rec(True)], [rec(True), rec(True)], 2, 0.05)["success"] is True and pt([rec(True)], [rec(True)], 2, 0.05)["success"] is False
    r = pt([rec(True)], [rec(False, moved=0.08), rec(True)], 1, 0.05)                              # a failed first attempt pushed a neighbour 8 cm
    assert r["success"] is False and r["raw_success"] is True and r["side_effect_violation"] is True and "harness.py" in r["success_rule"]
    assert pt([rec(True)], [rec(True, toppled=["o"])], 1, 0.05)["success"] is False and pt([rec(True)], [rec(True, off=["o"])], 1, 0.05)["success"] is False
    assert pt([rec(True)], [rec(True, moved=0.05)], 1, 0.05)["success"] is True                    # at the tolerance: no violation (harness.py: strictly above)


def test_cold_warm_per_arm_with_agent_time(tmp_path):                               # R-62: success and agent time with and without the first state
    ask = [{"routine": "AskUser", "cost_s": 30.0}, {"routine": "VerifyMarked", "cost_s": 1.2}]; V = [{"routine": "VerifyMarked", "cost_s": 1.2}]
    r = _episode_rows(tmp_path, "cw", [("L0", 0, "direct", 0, True, "failure", True, False, 0, ask), ("L1", 0, "direct", 0, True, "success", True, True, 1, V)])
    cw = S.cold_warm(r)
    assert cw["cold"]["n"] == 2 and cw["cold"]["point"] == pytest.approx(0.5) and cw["warm"]["n"] == 1 and cw["warm"]["point"] == pytest.approx(1.0)
    assert cw["first_state_index"] == 0 and cw["agent_time_cold_median_s"] == pytest.approx(16.2) and cw["agent_time_warm_median_s"] == pytest.approx(1.2)
    assert set(S.report({"scene1": {"B0": r, "B2": r}}, None)["scenes"]["scene1"]["cold_warm"]) == {"B0", "B2"}
