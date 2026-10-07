### Task 10: Run driver, statistics and report (`scripts/run_agent.py`, `cap_pilot/agent_stats.py`, `scripts/analyze_agent.py`)

**Files:**
- Create: `pilot/scripts/run_agent.py`, `pilot/cap_pilot/agent_stats.py`, `pilot/scripts/analyze_agent.py`
- Test: `pilot/tests/test_agent_stats.py`

**Interfaces:**
- Consumes: Tasks 1-9 (Task 3: `Store(root, version, environment_id)`, `.load_knowledge()`, `.meta`, `module_version`; Task 8: `Context`, `CorrectedOBB`, `prim.last_record`; Task 9: `AgentStep(..., store, eval_base)`, `ARMS`, `step_config`; the agent and eval record keys of Task 9); `cap_pilot.harness.{Writer, perturb_layout, PLANS}`; `cap_pilot.layouts.{load, load_specs}`; `cap_pilot.scene.Scene`; `cap_pilot.kinematics.Kin`; `cap_pilot.collision.KinematicWorld`; `cap_pilot.planner.Planner`; `cap_pilot.primitive.{Primitive, PrimitiveParams}`; `cap_pilot.perception.{Sam3Client, PoseEstimator, PerceptionUnavailable}`; `cap_pilot.grounding.{MolmoClient, HybridGrounder, MOLMO_URL}`; `cap_pilot.grounding_measure.Memo`; `cap_pilot.perception_stats.cluster_bootstrap_mean`.
- Produces:
  - Driver CLI: `--scene`, `--layouts-from`, `--out`, `--arm` (one of `loop.ARMS`), `--perturbations 3`, `--limit 0`, `--order-seed 0`, `--ask-cost 30.0`, `--store-init DIR` (copy an existing store before the run), `--plans direct,prep_o1,prep_o2`, `--contact-close 60`, `--sam3-url`, `--molmo-url`, `--yesno-weight` (float, default from `verify.WEIGHTS["vlm_yesno_wrist"]`; the smoke of Task 12 may set it to 0). The driver refuses an `--out` that exists and is not an empty directory, and creates the scene and the writers inside a `try` whose `finally` closes them. Outputs under `<out>/`: `meta.json` (run config, pinned hashes, `corrector_reset`), `steps.jsonl`, `steps.eval.jsonl`, `plans.jsonl`, `plans.eval.jsonl`, `calls.eval.jsonl` (the executor's `CallRecord.d()` with the base keys and the layout's labels: truth), `store/` (capability, corrector, knowledge, cases, `meta.json`; every file stamped with the version and the scene), `images/` (marked images of questions), `order.json`. Base keys `{layout_id, parent_id, k, scene, state_index, target_name}` go into every record; the layout's `band` and `clearance` into the eval files only. Every plan branch starts from the state's snapshot and home captures (frames, 2x frames, tag, the clouds after `prepare_state`, a cleared Memo); a later call re-perceives into a new belief with empty clouds; the truth dict is refreshed from the simulator at every branch start and after every call. The progress line prints the cumulative and the per-state time.
  - `agent_stats.py`: `load_run(dir) -> dict`, `k_values(run) -> set`, `restrict_k(run, ks) -> dict`, `success_by_plan(plans_eval) -> dict`, `paired_diff(a, b) -> dict` (paired on (layout_id, k, plan)), `noise_floor(a, b) -> float`, `identity_metrics(run) -> dict` (per plan branch: right when every acted call had the target on its own body; acted-on-wrong counted per step), `cost_metrics(run, ref_run) -> dict` (`time_per_episode_median_s` (total) / `agent_time_per_episode_median_s`, `questions_per_state` = mean over episodes (layout_id, k, plan), `proactive_questions` = unique clarification ids, `proactive_max_per_pair` = the most states one id was asked in, `resolution_actions_per_state` per episode, `extra_time_median_s`), `calibration(run) -> dict`, `regret(run) -> dict` (each action's recorded `cost_s`), `drift(run) -> dict`, `cold_warm(run) -> dict`, `ask_sweep(runs_by_cost: dict, b2: dict | None) -> dict` (each sweep run's success and cost, and `B2_same_k`: B2 restricted to the sweep's k values), `report(runs: dict, ask_sweep: dict | None) -> dict` (adds `vs_B2[arm]`: B2's success and cost restricted to that arm's k values), `gates(rep) -> dict` (E-1 inclusive; E-3 with the proactive clause; E-5 on B2 restricted to B2-fixed's k), `render_markdown(rep) -> str`, `THRESHOLDS`.
  - `analyze_agent.py --runs runs.json --out ../outputs/pilot/agent_report` writes `agent_report.{json,md}`; `runs.json` is `{"scene1": {arm: dir, ..., "B2rep": dir}, "scene2": {...}, "ask_sweep": {scene: {"10": dir, "100": dir}}}` (the 30 s point of the sweep is B2).

- [ ] **Step 1: Write the failing tests for the statistics**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_stats.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `agent_stats.py`**

```python
"""Statistics of the agent evaluation (spec Section 9): success per plan and paired differences with cluster bootstrap by parent layout, the noise floor from
two identical runs, identity and cost metrics, calibration of the table, decision regret (a lower bound), drift, cold against warm, the gates E-1 to E-5
(fail closed, compared inclusively), markdown. Units: a state is (layout_id, k); an episode is one plan branch of a state, (layout_id, k, plan) (spec 4.4,
amended at pre-flight). A comparison with a run that has fewer perturbations (the k = 1 ablations and sweep) restricts B2 to that run's k values."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean

THRESHOLDS = {"E-1": {"lower_bound_at_least_delta": True}, "E-2": {"right_before_act_min": 0.90, "unit": "plan"},
              "E-3": {"extra_time_median_max_s": 6.0, "in_loop_questions_per_state_max": 1.0, "proactive_per_pair_per_environment_max": 1},
              "E-4": {"abs_calibration_gap_max": 0.10, "bin_n_min": 20}, "E-5": {"success_not_lower": True, "time_lower": True}}
EPS = 1e-9
RESOLUTION_ROUTINES = ("VerifyMarked", "ObserveView", "AskUser")
EPISODE = ["layout_id", "k", "plan"]
DECLARED_SCENES = ("scene1", "scene2")         # E-1 holds "in both scenes" (spec 9.4)


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def load_run(dir_: str) -> dict:
    """The run's tables. A missing run directory or plans.eval.jsonl raises FileNotFoundError: an analysis must not show an empty arm (R-58). An invalid
    layout (its settle check failed) has a row in plans.jsonl and plans.eval.jsonl but no plan to score: left out (R-50)."""
    if not os.path.isdir(dir_):
        raise FileNotFoundError(f"run directory not found: {dir_}")
    if not os.path.exists(os.path.join(dir_, "plans.eval.jsonl")):
        raise FileNotFoundError(f"plans.eval.jsonl not found: {os.path.join(dir_, 'plans.eval.jsonl')}")
    valid = lambda rows: [r for r in rows if not r.get("invalid")]
    return {"dir": dir_, "meta": (json.load(open(os.path.join(dir_, "meta.json"))) if os.path.exists(os.path.join(dir_, "meta.json")) else {}),
            "steps": pd.DataFrame(_rows(os.path.join(dir_, "steps.jsonl"))), "steps_eval": pd.DataFrame(_rows(os.path.join(dir_, "steps.eval.jsonl"))),
            "plans": pd.DataFrame(valid(_rows(os.path.join(dir_, "plans.jsonl")))), "plans_eval": pd.DataFrame(valid(_rows(os.path.join(dir_, "plans.eval.jsonl"))))}


def k_values(run: dict) -> set:
    pe = run["plans_eval"]
    return set(int(v) for v in pe["k"].unique()) if len(pe) and "k" in pe else set()


def restrict_k(run: dict, ks) -> dict:
    """The run limited to the perturbations `ks` (every table that has a k column)."""
    ks = set(int(k) for k in ks)
    out = dict(run)
    for key in ("steps", "steps_eval", "plans", "plans_eval"):
        df = run[key]
        out[key] = df[df["k"].isin(ks)] if len(df) and "k" in df else df
    return out


def _ci(values, groups, n_boot=1000, seed=0) -> dict:
    v = np.asarray(values, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def success_by_plan(plans_eval: pd.DataFrame) -> dict:
    if len(plans_eval) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    return _ci(plans_eval["success"].astype(float), plans_eval["parent_id"])


def paired_diff(a: dict, b: dict) -> dict:
    """a minus b, paired on (layout_id, k, plan): only the k values both runs have enter."""
    key = ["layout_id", "k", "plan"]
    if len(a["plans_eval"]) == 0 or len(b["plans_eval"]) == 0:
        return {"point": None, "ci": [None, None], "n_pairs": 0}
    m = a["plans_eval"][key + ["parent_id", "success"]].merge(b["plans_eval"][key + ["success"]], on=key, suffixes=("_a", "_b"))
    d = m["success_a"].astype(float) - m["success_b"].astype(float)
    out = _ci(d, m["parent_id"]); out["n_pairs"] = int(len(m)); return out


def noise_floor(a: dict, b: dict) -> float:
    pa, pb = success_by_plan(a["plans_eval"])["point"], success_by_plan(b["plans_eval"])["point"]
    return abs(pa - pb) if pa is not None and pb is not None else None


def identity_metrics(run: dict) -> dict:
    """E-2: per plan branch, right when every acted call in it had the target on its own body before acting; the share's denominator is the number of plan
    branches with an executed act (`plans_with_act`, of all `plans`: an abstaining branch is left out of the share, R-53); acted-on-wrong counted per step."""
    e = run["steps_eval"]
    if len(e) == 0:
        return {"target_right_before_act": {"point": None, "ci": [None, None], "n": 0}, "plans_with_act": 0, "plans": 0, "acted_on_wrong": {"n": 0, "count": 0, "rate": None}}
    acted = e[e["target_right_before_act"].notna()]
    if len(acted):
        per_plan = acted.groupby(EPISODE).agg(right=("target_right_before_act", lambda s: float(all(bool(v) for v in s))), parent_id=("parent_id", "first"))
        right = _ci(per_plan["right"], per_plan["parent_id"])
    else:
        right = {"point": None, "ci": [None, None], "n": 0}
    return {"target_right_before_act": right, "plans_with_act": int(right["n"]), "plans": int(e.groupby(EPISODE).ngroups),
            "acted_on_wrong": {"n": int(len(e)), "count": int(e["acted_on_wrong"].sum()), "rate": float(e["acted_on_wrong"].mean())}}


def abstention_metrics(run: dict) -> dict:
    """Spec 9.2 abstentions (R-53), per episode (layout_id, k, plan): the mean number of steps that abstained, the share of episodes in which no step acted
    (E-2's share leaves these out), and the agent's outcome counts over the steps."""
    s = run["steps"]
    if not len(s):
        return {"abstentions_per_episode": None, "share_episodes_without_act": None, "episodes": 0, "outcomes_agent": {}}
    g = s.groupby(EPISODE)
    return {"abstentions_per_episode": float(g["abstained"].sum().mean()), "share_episodes_without_act": float((~g["acted"].any()).mean()), "episodes": int(g.ngroups),
            "outcomes_agent": {str(o): int(n) for o, n in s["outcome_agent"].value_counts().sort_index().items()}}


def agent_time(actions) -> float:
    """The agent's own seconds in a step (E-3, R-49): the charged cost_s of every action except the executor's (Act, ActRaised), plus the checks recorded
    inside an Act record (the wrist yes/no, the blocked neighbours' VerifyMarked: pre_checks). The executor's simulated seconds are left out."""
    t = 0.0
    for x in actions or []:
        if x.get("routine") in ("Act", "ActRaised"):
            t += sum(float(c.get("cost_s") or 0.0) for c in (x.get("pre_checks") or []))
        else:
            t += float(x.get("cost_s") or 0.0)
    return t


def _time_per_episode(run: dict, agent_only: bool) -> pd.Series:
    """Seconds per episode (layout_id, k, plan): the agent's own time (agent_time) or the steps' total time_s (the executor's simulated seconds included)."""
    s = run["steps"]
    if not len(s):
        return pd.Series(dtype=float)
    t = s["actions"].apply(agent_time) if agent_only else s["time_s"].astype(float)
    return t.groupby([s[c] for c in EPISODE]).sum()


def _proactive(s: pd.DataFrame) -> tuple:
    """(unique clarification ids, the largest number of states one id was asked in): the step records repeat a state's entries; the tag names the state."""
    if not len(s) or "proactive" not in s:
        return 0, 0
    asked = {}
    for entries in s["proactive"]:
        for p in entries or []:
            if p.get("skipped"):                                       # no mark visible: nothing was asked, the budget stays unspent (R-16)
                continue
            asked.setdefault(p["id"], set()).add(p.get("tag"))
    return len(asked), max((len(t) for t in asked.values()), default=0)


def cost_metrics(run: dict, ref_run: dict | None) -> dict:
    """Time per episode, total and the agent's own (R-49); questions, proactive clarifications and resolution actions; against a reference run (B1 for E-3)
    the median difference paired by episode of the agent's own time (extra_time_median_s, read by E-3) and of the total time."""
    tt, ta = _time_per_episode(run, False), _time_per_episode(run, True); s = run["steps"]
    n_ids, max_per_pair = _proactive(s)
    out = {"time_per_episode_median_s": (float(tt.median()) if len(tt) else None), "agent_time_per_episode_median_s": (float(ta.median()) if len(ta) else None),
           "questions_per_state": (float(s.groupby(EPISODE)["questions"].sum().mean()) if len(s) else None),          # mean over episodes (spec 4.4)
           "proactive_questions": n_ids, "proactive_max_per_pair": max_per_pair,
           "resolution_actions_per_state": (float(s["actions"].apply(lambda a: sum(1 for x in a if x.get("resolution"))).groupby([s[c] for c in EPISODE]).sum().mean()) if len(s) else None)}   # the loop's own flag (R-37): an unavailable view or a skipped question is no resolution action
    if ref_run is not None:
        def extra(a, b):
            j = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
            return float((j["a"] - j["b"]).median()) if len(j) else None
        out["extra_time_median_s"] = extra(ta, _time_per_episode(ref_run, True))                  # the agent's own time, paired by episode (E-3, R-49)
        out["extra_total_time_median_s"] = extra(tt, _time_per_episode(ref_run, False))
    return out


def calibration(run: dict) -> dict:
    ups = [u for us in run["steps"]["updates"] for u in us] if len(run["steps"]) else []
    if not ups:
        return {"brier": None, "bins": [], "n": 0}
    p = np.array([u["p_before"] for u in ups], float); y = np.array([1.0 if u["success"] else 0.0 for u in ups])
    bins = []
    idx = np.clip(np.floor(10 * p + EPS).astype(int), 0, 9)          # one integer bin index per value, no float bin edges (R-47); p = 1.0 joins the last bin
    for i in sorted(set(idx.tolist())):
        m = idx == i
        bins.append({"lo": i / 10, "hi": (i + 1) / 10, "n": int(m.sum()), "predicted": float(p[m].mean()), "realised": float(y[m].mean())})
    by_routine = {}
    for r in sorted({u["routine"] for u in ups}):
        sel = [u for u in ups if u["routine"] == r]
        by_routine[r] = {"n": len(sel), "predicted": float(np.mean([u["p_before"] for u in sel])), "realised": float(np.mean([1.0 if u["success"] else 0.0 for u in sel]))}
    return {"brier": float(np.mean((p - y) ** 2)), "bins": bins, "n": int(len(ups)), "by_routine": by_routine}


def regret(run: dict) -> dict:
    """Decision regret per step: when some tried routine left the leader on the right body, the resolution cost spent minus the cost of the cheapest such
    routine, a lower bound on the regret against the oracle choice; when none did, the whole spent cost. Costs are the ones each action recorded (`cost_s`,
    a routine's largest charge), so a run's own ask cost counts. Steps and eval records are paired by call_id (R-57); no pair gives None."""
    s, e = run["steps"], run["steps_eval"]
    if len(s) == 0 or len(e) == 0:
        return {"n_steps": 0, "mean_regret_s": None, "median_regret_s": None}
    ev = {r["call_id"]: r for _, r in e.iterrows()}
    regs = []
    for _, a in s.iterrows():
        b = ev.get(a["call_id"])
        if b is None:
            continue
        res = [x for x in a["actions"] if x.get("routine") in RESOLUTION_ROUTINES]
        cost = {}
        for x in res:                                                          # the routine's full cost: the largest it was charged (an unavailable view or a skipped question charges less)
            cost[x["routine"]] = max(cost.get(x["routine"], 0.0), float(x.get("cost_s") or 0.0))
        spent = sum(float(x.get("cost_s") or 0.0) for x in res)
        right = [cost[r["routine"].split(":")[0]] for r in (b.get("resolution_landings") or []) if r.get("landing_after") == a["target"] and r["routine"].split(":")[0] in cost]
        regs.append(spent - min(right) if right else spent)
    if not regs:
        return {"n_steps": 0, "mean_regret_s": None, "median_regret_s": None}
    return {"n_steps": int(len(regs)), "mean_regret_s": float(np.mean(regs)), "median_regret_s": float(np.median(regs))}


def drift(run: dict) -> dict:
    s = run["steps"]
    if len(s) == 0:
        return {"first_third": None, "last_third": None}
    idx = s["state_index"]; q1, q2 = idx.quantile(1 / 3), idx.quantile(2 / 3)
    def cal(sub):
        ups = [u for us in sub["updates"] for u in us]
        return None if not ups else {"n": len(ups), "predicted": float(np.mean([u["p_before"] for u in ups])), "realised": float(np.mean([1.0 if u["success"] else 0.0 for u in ups]))}
    return {"first_third": cal(s[idx <= q1]), "last_third": cal(s[idx >= q2])}


def cold_warm(run: dict) -> dict:
    """Spec 9.2 cold against warm (R-62): success per plan and the agent's own time per episode with every state ("cold": the run's first state, which pays
    the proactive clarifications, included) and without the first state ("warm")."""
    pe = run["plans_eval"]
    if len(pe) == 0:
        return {"cold": {"n": 0}, "warm": {"n": 0}, "first_state_index": None, "agent_time_cold_median_s": None, "agent_time_warm_median_s": None}
    i0 = pe["state_index"].min(); first = pe["state_index"] == i0
    s = run["steps"]
    ta, tw = _time_per_episode(run, True), _time_per_episode({"steps": (s[s["state_index"] != i0] if len(s) else s)}, True)
    return {"cold": success_by_plan(pe), "warm": success_by_plan(pe[~first]), "first_state_index": int(i0),
            "agent_time_cold_median_s": (float(ta.median()) if len(ta) else None), "agent_time_warm_median_s": (float(tw.median()) if len(tw) else None)}


def ask_sweep(runs_by_cost: dict, b2: dict | None) -> dict:
    """The ask-cost sensitivity (spec 9.5): success and cost of each sweep run (k = 1), and B2 on the same k values as the point at B2's own ask cost."""
    out = {str(c): {"k": sorted(k_values(r)), "success": success_by_plan(r["plans_eval"]), "cost": cost_metrics(r, None)} for c, r in runs_by_cost.items()}
    ks = set().union(*[k_values(r) for r in runs_by_cost.values()]) if runs_by_cost else set()
    if b2 is not None and ks:
        r = restrict_k(b2, ks)
        out["B2_same_k"] = {"k": sorted(ks), "ask_cost": b2["meta"].get("ask_cost"), "success": success_by_plan(r["plans_eval"]), "cost": cost_metrics(r, None)}
    return out


def report(runs: dict, ask_sweep: dict | None) -> dict:
    rep = {"scenes": {}}
    for scene, arms in runs.items():
        R = {"success": {a: success_by_plan(r["plans_eval"]) for a, r in arms.items()}, "identity": {a: identity_metrics(r) for a, r in arms.items()},
             "abstention": {a: abstention_metrics(r) for a, r in arms.items()},
             "cost": {a: cost_metrics(r, arms.get("B1")) for a, r in arms.items()}, "paired": {}, "vs_B2": {},
             "calibration": (calibration(arms["B2"]) if "B2" in arms else None), "regret": (regret(arms["B2"]) if "B2" in arms else None),
             "drift": (drift(arms["B2"]) if "B2" in arms else None), "cold_warm": {a: cold_warm(r) for a, r in arms.items()},
             "delta": (noise_floor(arms["B2"], arms["B2rep"]) if "B2" in arms and "B2rep" in arms else None)}
        for a in arms:
            if a not in ("B0", "B1", "B2rep") and "B0" in arms:
                R["paired"][f"{a}-B0"] = paired_diff(arms[a], arms["B0"])
            if a not in ("B0", "B1", "B2rep") and "B1" in arms:
                R["paired"][f"{a}-B1"] = paired_diff(arms[a], arms["B1"])
            if a.startswith("B2-") and "B2" in arms:
                R["paired"][f"B2-{a}"] = paired_diff(arms["B2"], arms[a])
            if a != "B2" and "B2" in arms:                                  # B2 on the other run's k values only (the k = 1 runs)
                ks = k_values(arms[a]); b2 = restrict_k(arms["B2"], ks)
                R["vs_B2"][a] = {"k": sorted(ks), "b2_success": success_by_plan(b2["plans_eval"]),
                                 "b2_cost": cost_metrics(b2, restrict_k(arms["B1"], ks) if "B1" in arms else None)}
        rep["scenes"][scene] = R
    rep["ask_sweep"] = ask_sweep
    return rep


def gates(rep: dict) -> dict:
    scenes = rep.get("scenes", {})
    def e1(R):
        d, p = R.get("delta"), R["paired"].get("B2-B0")
        return None if d is None or p is None or p["ci"][0] is None else bool(p["ci"][0] + EPS >= d)
    def e2(R):
        i = R["identity"].get("B2"); i1 = R["identity"].get("B1")
        if not i or not i1 or i["target_right_before_act"]["point"] is None:
            return None
        return bool(i["target_right_before_act"]["point"] + EPS >= THRESHOLDS["E-2"]["right_before_act_min"] and i["acted_on_wrong"]["count"] < i1["acted_on_wrong"]["count"])
    def e3(R):
        c = R["cost"].get("B2")
        if not c or c.get("extra_time_median_s") is None or c.get("questions_per_state") is None:
            return None
        th = THRESHOLDS["E-3"]
        return bool(c["extra_time_median_s"] <= th["extra_time_median_max_s"] + EPS and c["questions_per_state"] <= th["in_loop_questions_per_state_max"] + EPS
                    and c["proactive_max_per_pair"] <= th["proactive_per_pair_per_environment_max"])
    def e4(R):
        cal = R.get("calibration")
        if not cal or not cal["bins"]:
            return None
        big = [b for b in cal["bins"] if b["n"] >= THRESHOLDS["E-4"]["bin_n_min"]]
        return None if not big else bool(all(abs(b["predicted"] - b["realised"]) <= THRESHOLDS["E-4"]["abs_calibration_gap_max"] + EPS for b in big))
    def e5(R):
        p, v, cf = R["paired"].get("B2-B2-fixed"), R.get("vs_B2", {}).get("B2-fixed"), R["cost"].get("B2-fixed")
        if p is None or p["ci"][0] is None or not v or not cf or v["b2_cost"]["time_per_episode_median_s"] is None or cf["time_per_episode_median_s"] is None:
            return None
        return bool(p["ci"][1] >= 0 and v["b2_cost"]["time_per_episode_median_s"] < cf["time_per_episode_median_s"])
    out = {}
    for name, fn in (("E-1", e1), ("E-2", e2), ("E-3", e3), ("E-4", e4), ("E-5", e5)):
        per = {s: fn(R) for s, R in scenes.items()}
        verdict = bool(per) and all(v is True for v in per.values())
        if name == "E-1" and per:                                          # both declared scenes present and passing; one missing: reported, not passed (R-54)
            verdict = None if any(sc not in per for sc in DECLARED_SCENES) else all(per[sc] is True for sc in DECLARED_SCENES)
        out[name] = {"per_scene": per, "verdict": verdict}
    return out


def fmt(x, nd=3):
    return "–" if x is None else f"{x:.{nd}f}"


def fci(c):
    return "–" if not c or c.get("point") is None else f"{c['point']:.3f} [{c['ci'][0]:.3f}, {c['ci'][1]:.3f}] (n={c.get('n', c.get('n_pairs'))})"


def render_markdown(rep: dict) -> str:
    L = ["# Agent v1 evaluation report", ""]
    g = gates(rep)
    L += ["## Gates", "", "| gate | verdict | per scene |", "|---|---|---|"] + [f"| {k} | {v['verdict']} | {json.dumps(v['per_scene'])} |" for k, v in g.items()] + [""]
    L += [f"E-1 needs both declared scenes ({', '.join(DECLARED_SCENES)}): None means one is missing (reported, not passed).", ""]
    for scene, R in rep.get("scenes", {}).items():
        L += [f"## {scene}", "", f"Noise floor δ (two B2 runs): {fmt(R.get('delta'))}", "",
              "| arm | success per plan | target right before act (per plan) | acted on wrong (steps) | time per episode, total / agent (s) | extra over B1, agent / total (s) | questions per episode | proactive (pairs) |",
              "|---|---|---|---|---|---|---|---|"]
        for a in R["success"]:
            i, c = R["identity"][a], R["cost"][a]
            L.append(f"| {a} | {fci(R['success'][a])} | {fci(i['target_right_before_act'])} | {i['acted_on_wrong']['count']} of {i['acted_on_wrong']['n']} | "
                     f"{fmt(c['time_per_episode_median_s'], 1)} / {fmt(c['agent_time_per_episode_median_s'], 1)} | {fmt(c.get('extra_time_median_s'), 1)} / {fmt(c.get('extra_total_time_median_s'), 1)} | "
                     f"{fmt(c['questions_per_state'], 2)} | {c['proactive_questions']} (max {c['proactive_max_per_pair']} per pair) |")
        L += ["", "| arm | plans with an executed act (E-2 denominator) | abstentions per episode | episodes without an act | agent outcomes (steps) |", "|---|---|---|---|---|"]
        L += [f"| {a} | {R['identity'][a]['plans_with_act']} of {R['identity'][a]['plans']} | {fmt(ab['abstentions_per_episode'], 2)} | {fmt(ab['share_episodes_without_act'], 2)} | "
              f"{json.dumps(ab['outcomes_agent'])} |" for a, ab in R["abstention"].items()]
        L += ["", "| paired difference | value |", "|---|---|"] + [f"| {k} | {fci(v)} |" for k, v in R["paired"].items()]
        if R.get("vs_B2"):
            L += ["", "| arm | its k | B2 on those k: success | B2 on those k: time per episode (s) |", "|---|---|---|---|"]
            L += [f"| {a} | {v['k']} | {fci(v['b2_success'])} | {fmt(v['b2_cost']['time_per_episode_median_s'], 1)} |" for a, v in R["vs_B2"].items()]
        cal = R.get("calibration")
        if cal and cal["bins"]:
            L += ["", f"Calibration (B2): Brier {fmt(cal['brier'])}, n = {cal['n']}", "", "| bin | n | predicted | realised |", "|---|---|---|---|"] + [f"| {b['lo']:.1f}-{b['hi']:.1f} | {b['n']} | {b['predicted']:.3f} | {b['realised']:.3f} |" for b in cal["bins"]]
        if R.get("regret"):
            L += ["", f"Regret (B2; a lower bound where a tried routine landed right, else the spent cost): mean {fmt(R['regret'].get('mean_regret_s'), 2)} s over {R['regret']['n_steps']} steps"]
        if R.get("cold_warm"):
            L += ["", "| arm | success, all states (cold) | success without the first state (warm) | agent time per episode, cold / warm (s) |", "|---|---|---|---|"]
            L += [f"| {a} | {fci(cw['cold'])} | {fci(cw['warm'])} | {fmt(cw.get('agent_time_cold_median_s'), 1)} / {fmt(cw.get('agent_time_warm_median_s'), 1)} |" for a, cw in R["cold_warm"].items()]
            L += [""]
    if rep.get("ask_sweep"):
        L += ["## Ask-cost sensitivity", "", "```", json.dumps(rep["ask_sweep"], indent=1), "```"]
    return "\n".join(L)
```

- [ ] **Step 4: Run the statistics tests**

Run: `pilot/run.sh pytest tests/test_agent_stats.py -q`
Expected: 17 passed.

- [ ] **Step 5: Write the driver `scripts/run_agent.py`**

```python
"""Run one arm of the agent v1 evaluation (spec Section 9) over the pilot's layouts.
Usage: pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/agent_scene2_B2 --arm B2
One process at a time (one Molmo client). Refuses a non-empty --out. Truth goes to the *.eval.jsonl files (with the executor's CallRecords in
calls.eval.jsonl and the layout's band and clearance) and to the oracle only."""
from __future__ import annotations
import argparse, copy, hashlib, json, os, shutil, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from PIL import Image  # noqa: E402
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout, PLANS  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL, HybridGrounder  # noqa: E402
from cap_pilot.grounding_measure import Memo  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import Primitive, PrimitiveParams  # noqa: E402
from cap_pilot.amodal import AmodalCorrector  # noqa: E402
from cap_pilot.agent import routines as R  # noqa: E402
from cap_pilot.agent import verify as V  # noqa: E402
from cap_pilot.agent.belief import SceneBelief  # noqa: E402
from cap_pilot.agent.capability import load_priors  # noqa: E402
from cap_pilot.agent.loop import AgentStep, ARMS, step_config  # noqa: E402
from cap_pilot.agent.oracle_user import OracleTaskGiver  # noqa: E402
from cap_pilot.agent.persist import Store, module_version, guard_record  # noqa: E402
from cap_pilot.agent.priors import LanguagePriors  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "scene.py", "kinematics.py", "collision.py", "planner.py", "harness.py", "primitive.py",
          "release.py", "amodal.py", "scenecfg.py", "layouts.py", "geometry2d.py",
          "agent/belief.py", "agent/capability.py", "agent/priors_v1.json", "agent/knowledge.py", "agent/persist.py", "agent/marked.py", "agent/priors.py", "agent/verify.py", "agent/oracle_user.py",
          "agent/routines.py", "agent/decide.py", "agent/loop.py")


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


SUCCESS_RULE = ("every call's last executed attempt succeeded and no executed attempt of the plan had a side-effect violation "
                "(another object moved more than side_effect_tol, toppled or off the table), as harness.py")


def plan_truth(call_recs: list, attempts: list, n_calls: int, tol: float) -> dict:
    """The plan's truth success by the pilot's rule (harness.py: every call ok and no side-effect violation) over the executor's CallRecords (R-61):
    `call_recs` holds each executed call's last attempt, `attempts` every executed attempt of the plan."""
    raw = bool(call_recs) and len(call_recs) == n_calls and all(r.success for r in call_recs)
    viol = any(any(v > tol for v in r.side_effects.values()) or bool(r.toppled) or bool(r.off_table) for r in attempts)
    return {"success": bool(raw and not viol), "raw_success": bool(raw), "side_effect_violation": bool(viol), "success_rule": SUCCESS_RULE}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene2", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS); ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--order-seed", type=int, default=0); ap.add_argument("--ask-cost", type=float, default=30.0); ap.add_argument("--store-init", default=None)
    ap.add_argument("--plans", default="direct,prep_o1,prep_o2"); ap.add_argument("--contact-close", type=int, default=60)
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    ap.add_argument("--yesno-weight", type=float, default=V.WEIGHTS["vlm_yesno_wrist"])
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory; choose a fresh --out")
    V.WEIGHTS["vlm_yesno_wrist"] = a.yesno_weight
    scene, writers = None, []
    try:
        sam3, molmo = Sam3Client(a.sam3_url), MolmoClient(a.molmo_url)
        if not sam3.alive():
            raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}; pilot/serve_sam3.sh start")
        if not molmo.alive():
            raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
        os.makedirs(os.path.join(out, "images"))                                           # after the server checks: a run stopped by a down server leaves nothing (R-59)
        cfg = SCENES[a.scene]; load_specs(cfg)
        scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
        prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=a.contact_close))
        canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
        memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo); hybrid = HybridGrounder(memo, memo, scale=2)
        version = module_version([os.path.join(HERE, "..", "cap_pilot", f) for f in PINNED])
        if a.store_init:
            shutil.copytree(a.store_init, os.path.join(out, "store"))
        store = Store(os.path.join(out, "store"), version, a.scene)
        priors = load_priors(os.path.join(HERE, "..", "cap_pilot", "agent", "priors_v1.json"))
        table = store.load_table(priors); knowledge = store.load_knowledge()
        table.priors["costs_s"]["AskUser"] = float(a.ask_cost)                             # one ask cost per run, also over a --store-init table: the policy's and the table's agree
        if table.read_only:                                                                 # spec 5: another module version's table predicts, learns nothing, is not saved over
            print(f"[warn] the store's table was written by module version {table.version} (this run: {version}): read-only, learning off", flush=True)
        corrector = store.load_corrector(lambda: AmodalCorrector("binned", "contact", seed=a.order_seed))
        lp = LanguagePriors(a.molmo_url, os.path.join(HERE, "..", "..", "outputs", "pilot", "agent_language_priors.json"))
        vocab_list = sorted(set(cfg.prompts.values())); pairs = lp.pairs(vocab_list); vocab = ", ".join(vocab_list)
        scfg = step_config(a.arm, a.ask_cost)
        if table.read_only:
            scfg.learn = False
        lays = load(os.path.join(a.layouts_from, "layouts.json"))
        jobs = [(l, k) for l in lays for k in range(a.perturbations)]
        jobs = [jobs[i] for i in np.random.default_rng(a.order_seed).permutation(len(jobs))][: (a.limit or None)]
        plans = [p for p in PLANS if p[0] in a.plans.split(",")]
        json.dump([{"state_index": i, "layout_id": l.layout_id, "k": k} for i, (l, k) in enumerate(jobs)], open(os.path.join(out, "order.json"), "w"))
        meta = {"scene": a.scene, "arm": a.arm, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "perturbations": a.perturbations, "order_seed": a.order_seed,
                   "ask_cost": a.ask_cost, "plans": [p[0] for p in plans], "contact_close": a.contact_close, "yesno_weight": a.yesno_weight, "store_init": a.store_init, "store_status": store.status,
                   "corrector_reset": store.meta["corrector_reset"], "table_read_only": bool(table.read_only), "pairs": sorted(list(p) for p in pairs), "vocab": vocab_list, "prompts": cfg.prompts, "sam3": a.sam3_url,
                   "molmo": a.molmo_url, "molmo_model": molmo.model, "version": version, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "code": {**{f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_agent.py": _hash(os.path.abspath(__file__))}}
        guard_record(meta, "meta.json"); json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)       # agent-visible: passes the truth-name guard (R-60)
        wa, we = Writer(os.path.join(out, "steps.jsonl")), Writer(os.path.join(out, "steps.eval.jsonl")); writers += [wa, we]
        wp, wpe = Writer(os.path.join(out, "plans.jsonl")), Writer(os.path.join(out, "plans.eval.jsonl")); writers += [wp, wpe]
        wc = Writer(os.path.join(out, "calls.eval.jsonl")); writers.append(wc)

        branch = {"plan": None}                                                                 # the branch whose images are saved; None while a state is prepared (R-51)

        def save_image(name, rgb):
            name = name if branch["plan"] is None else f"{branch['plan']}_{name}"            # every branch's first call shares the state's tag (R-51)
            p = os.path.join(out, "images", name + ".png"); Image.fromarray(np.asarray(rgb, np.uint8)).save(p); return os.path.relpath(p, out)

        t0 = time.time(); n_invalid = 0
        for i, (l, k) in enumerate(jobs):
            t_state = time.time()
            base = {"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "state_index": i, "target_name": l.target}
            eval_base = {"band": l.band, "clearance": float(l.clearance)}                        # the layout's labels: evaluation only (spec 2)
            poses, robot_q, rng = perturb_layout(l, k, scene.home_q, cfg)
            chk = scene.set_layout(poses, robot_q=robot_q)
            if not chk.ok:
                prow = {**base, "invalid": True}; guard_record(prow, "plans.jsonl row"); wp.write(prow)
                wpe.write({**base, **eval_base, "invalid": True, "message": chk.message}); n_invalid += 1; continue   # the message reads the true state (R-50)
            snap = scene.snapshot(); memo.clear()
            truth = {}                                                                          # read by the oracle and the eval landings; refreshed in place

            def refresh_truth():
                truth.clear(); truth.update({n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable})
            refresh_truth()
            working = list(cfg.ordered((l.target, *l.neighbors)))
            frames0, frames_hi0, tag0 = est.capture_views(seg=False), est.capture_views(seg=False, scale=2), f"{l.layout_id}-{k}"
            ctx = R.Context(scene=scene, est=est, hybrid=hybrid, molmo=molmo, kin=kin, world=world, prim=prim, cfg=cfg, canonical=canonical, table=table, knowledge=knowledge,
                            oracle=OracleTaskGiver(lambda: truth), geometry=R.CorrectedOBB(corrector, scene.table_top), corrector=corrector, pairs=pairs, vocab=vocab,
                            frames=frames0, frames_hi=frames_hi0, tag=tag0, keep=[], clouds={}, save_image=save_image,
                            shape_prior={pr: lp.shape_bin(pr, vocab_list) for pr in vocab_list})
            step = AgentStep(ctx, scfg, wa, we, truth, base, store=store, eval_base=eval_base)
            belief0 = SceneBelief(a.scene, tag0)
            branch["plan"] = None
            prep = step.prepare_state(belief0, working, l.target)
            clouds0 = dict(ctx.clouds)
            for plan, prep_idx in plans:
                branch["plan"] = plan
                scene.restore(snap); memo.clear(); refresh_truth()                              # every branch starts from the state's home captures
                ctx.frames, ctx.frames_hi, ctx.tag, ctx.clouds = frames0, frames_hi0, tag0, dict(clouds0)
                belief = copy.deepcopy(belief0)
                calls = [(l.neighbors[j], "P") for j in prep_idx] + [(l.target, "G")]
                outcomes, call_recs, attempts, times, questions = [], [], [], 0.0, 0
                for ci, (obj, dn) in enumerate(calls):
                    call_id = f"{l.layout_id}-{k}-{plan}-{ci}"
                    if ci > 0:                                                    # re-perceive after a move, as the pilot did per call
                        ctx.frames, ctx.frames_hi = est.capture_views(seg=False), est.capture_views(seg=False, scale=2); ctx.tag = call_id; memo.clear()
                        prev = call_recs[-1] if len(call_recs) == ci else None
                        if prev is not None and (prev.failure_stage == "return" or any(st.get("name") == "return" and not st.get("ok") for st in (prev.stages or []))):
                            ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")         # its return failed: the arm is not at home, the wrist image is no home image (R-52, as R-38)
                        ctx.clouds = {}
                        belief = SceneBelief(a.scene, ctx.tag); step.prepare_state(belief, working, obj)
                    prim.last_record = None
                    rec = step.run(belief, obj, dn, call_id, plan, ci, rng)
                    refresh_truth()
                    outcomes.append(rec["outcome_agent"]); times += rec["time_s"]; questions += rec["questions"]
                    for ai, cr in enumerate(step.call_records):                  # every executed attempt of the step (a grasp retry is a second one)
                        wc.write({**cr.d(), **base, **eval_base, "plan": plan, "call_index": ci, "attempt": ai})
                    attempts.extend(step.call_records)                            # every executed attempt counts for the side-effect rule (R-61)
                    if step.call_records:
                        call_recs.append(step.call_records[-1])                   # the last attempt decides the call
                    if rec["outcome_agent"] != "success":
                        break
                prow = {**base, "plan": plan, "outcomes_agent": outcomes, "success_agent": all(o == "success" for o in outcomes) and len(outcomes) == len(calls), "time_s": times, "questions": questions, "n_calls": len(outcomes)}
                guard_record(prow, "plans.jsonl row"); wp.write(prow)                                                   # agent-visible: passes the truth-name guard (R-60)
                wpe.write({**base, **eval_base, "plan": plan, **plan_truth(call_recs, attempts, len(calls), prim.p.side_effect_tol),
                           "native_success": (call_recs[-1].native_success if call_recs else None), "n_calls_attempted": len(outcomes), "outcomes_agent": outcomes})
            if not table.read_only:
                store.save_table(table)
            store.save_knowledge(knowledge); store.save_corrector(corrector)
            print(f"[{time.time()-t0:7.1f}s total, {time.time()-t_state:5.1f}s this state; {i+1}/{len(jobs)}] {l.layout_id} k={k} arm={a.arm} "
                  f"proactive={len(prep.get('proactive', []))} calls={memo.n_calls}", flush=True)
        print("done", out, "invalid states", n_invalid)
    finally:
        for w in writers:
            w.close()
        if scene is not None:
            scene.close()


if __name__ == "__main__":
    main()
```

Every executed attempt's `CallRecord` reaches the driver through `step.call_records` (the last one also through `prim.last_record`), an attribute `routines.act` sets on the `Primitive` instance (`Primitive` itself is not modified); the driver writes it to `calls.eval.jsonl`.

- [ ] **Step 6: Write `scripts/analyze_agent.py`**

```python
"""Report of the agent v1 evaluation. Usage: pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report
runs.json: {"scene1": {"B0": dir, "B1": dir, "B2": dir, "B2rep": dir, "B2-noask": dir, ...}, "scene2": {...}, "ask_sweep": {"scene2": {"10": dir, "100": dir}, "scene1": {...}}}
(the 30 s point of the sweep is B2 itself)."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import agent_stats as S  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    spec = json.load(open(a.runs))
    runs = {scene: {arm: S.load_run(d) for arm, d in arms.items()} for scene, arms in spec.items() if scene != "ask_sweep"}
    sweep = None
    if spec.get("ask_sweep"):
        sweep = {scene: S.ask_sweep({cost: S.load_run(d) for cost, d in m.items()}, runs.get(scene, {}).get("B2")) for scene, m in spec["ask_sweep"].items()}
    rep = S.report(runs, sweep); rep["gates"] = S.gates(rep); rep["thresholds"] = S.THRESHOLDS
    json.dump(rep, open(a.out + ".json", "w"), indent=1, allow_nan=False, default=str)
    open(a.out + ".md", "w").write(S.render_markdown(rep))
    print(open(a.out + ".md").read())


if __name__ == "__main__":
    main()
```

- [ ] **Step 7: Syntax-check the drivers and run the whole fast suite**

Run: `pilot/run.sh python -c "import ast; [ast.parse(open(f).read()) for f in ('scripts/run_agent.py', 'scripts/analyze_agent.py')]; print('ok')"` and `pilot/run.sh pytest tests -q`
Expected: `ok`; the fast suite: 330 passed, 52 skipped (the baseline 218 passed, 51 skipped, plus 112 agent tests and the one slow routine test).

- [ ] **Step 8: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-10`

