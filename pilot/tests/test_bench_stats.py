"""Benchmark statistics (cap_pilot.bench.stats): exact intervals, one episode per state, stage labels, macro / bootstrap, paired differences on shared states
only, the pre-declared prediction checks and the markdown tables. Synthetic run directories; no simulator, no GPU."""
import json, os, pytest

TASKS = ["pick_up_the_alphabet_soup_and_place_it_in_the_basket", "pick_up_the_milk_and_place_it_in_the_basket", "pick_up_the_butter_and_place_it_in_the_basket"]


def _ep(task, variant, seed, *, bddl=True, side=False, stage=None, wrong=False, acted=True, outcome=None, call_ok=None, time_s=20.0, questions=0, protocol="L", invalid=False, plan="direct"):
    suite = {"base": "libero_object", "swap": "libero_object_swap", "task": "libero_object_task"}[variant]
    layout = f"{suite}__{task}__s{seed:02d}"; parent = f"{suite}__{task}"
    base = {"layout_id": layout, "parent_id": parent, "k": seed, "scene": "libero_object", "target_name": "x_1", "suite": suite, "task": task, "variant": variant, "seed": seed,
            "init_index": seed - 1, "protocol": protocol, "instruction": "Pick the x and place it in the basket", "dev": False, "arm": "full-noask"}
    if invalid:
        return {"plans": [{**base, "invalid": True}], "plans_eval": [{**base, "invalid": True, "message": "settle check failed"}], "steps": [], "steps_eval": [], "wall": (layout, protocol, 5.0)}
    cf = bddl and not side
    ok = (call_ok if call_ok is not None else (stage is None and not wrong))
    out = outcome or ("success" if ok else "failure")
    call_id = f"{layout}-{protocol}-{plan}-0"
    step = {**base, "plan": plan, "call_index": 0, "call_id": call_id, "target": "x_1", "dest": "G", "acted": acted, "raised": False, "abstained": not acted, "outcome_agent": out, "time_s": time_s, "questions": questions}
    step_eval = {**base, "plan": plan, "call_index": 0, "call_id": call_id, "target": "x_1", "acted_on_wrong": wrong, "target_right_before_act": not wrong, "call_success": ok, "native_success": ok,
                 "failure_stage": stage, "outcome_agent": out, "call": {"failure_stage": stage, "sim_seconds": 10.0}}
    prow = {**base, "plan": plan, "outcomes_agent": [out], "success_agent": out == "success", "time_s": time_s, "questions": questions, "n_calls": 1, "plan_choice": "agent", "chosen_plan": plan}
    erow = {**base, "plan": plan, "success": ok, "raw_success": ok, "side_effect_violation": side, "bddl_success": bddl, "cf_success": cf, "n_calls_attempted": 1, "outcomes_agent": [out],
            "time_s": time_s, "questions": questions, "band": "free", "clearance": 0.1}
    return {"plans": [prow], "plans_eval": [erow], "steps": [step], "steps_eval": [step_eval], "wall": (layout, protocol, 30.0)}


def write_run(dir_, episodes, meta=None, log=True):
    os.makedirs(dir_, exist_ok=True)
    files = {"plans.jsonl": [], "plans.eval.jsonl": [], "steps.jsonl": [], "steps.eval.jsonl": []}
    lines = []
    for i, e in enumerate(episodes):
        for r in e["plans"]:
            r["state_index"] = i
        for r in e["plans_eval"]:
            r["state_index"] = i
        files["plans.jsonl"] += e["plans"]; files["plans.eval.jsonl"] += e["plans_eval"]; files["steps.jsonl"] += e["steps"]; files["steps.eval.jsonl"] += e["steps_eval"]
        lay, proto, w = e["wall"]; lines.append(f"[ {100.0 + i:7.1f}s total, {w:5.1f}s this state; {i + 1}/{len(episodes)}] {lay} {proto} arm=full-noask proactive=0 calls=2")
    for name, rows in files.items():
        with open(os.path.join(dir_, name), "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    json.dump(meta or {"arm": "full-noask", "protocol": "L", "ask_cost": 30.0, "dev": False, "catalogue_hash": "abc", "stamps": {"report": {"use": 0, "weak_prior": 0, "ignore": 0}}}, open(os.path.join(dir_, "meta.json"), "w"))
    if log:
        open(dir_.rstrip("/") + ".log", "w").write("\n".join(lines) + "\n")
    return dir_


def test_exact_interval_endpoints():
    from cap_pilot.bench import stats as S
    assert S.exact_ci(0, 10)[0] == 0.0 and S.exact_ci(10, 10)[1] == 1.0 and S.exact_ci(0, 0) == (None, None)
    lo, hi = S.exact_ci(5, 10)
    assert abs(lo - 0.1871) < 1e-3 and abs(hi - 0.8129) < 1e-3
    lo1, hi1 = S.exact_ci(45, 50)
    assert 0.78 < lo1 < 0.79 and 0.96 < hi1 < 0.97


def test_load_arm_one_row_per_state_with_stage_labels_and_wall(tmp_path):
    from cap_pilot.bench import stats as S
    eps = [_ep(TASKS[0], "base", 1), _ep(TASKS[0], "base", 2, side=True), _ep(TASKS[0], "base", 3, bddl=False, stage="grasp_plan"),
           _ep(TASKS[0], "base", 4, bddl=False, wrong=True, stage="release"), _ep(TASKS[0], "base", 5, bddl=False), _ep(TASKS[0], "base", 6, invalid=True),
           _ep(TASKS[0], "base", 7, bddl=False, acted=False, call_ok=False, outcome="abstained"), _ep(TASKS[0], "base", 8, bddl=False, call_ok=True, outcome="ambiguous"),
           _ep(TASKS[0], "base", 9, bddl=False, stage="transport_exec"), _ep(TASKS[0], "base", 10, bddl=False, stage="return")]
    arm = S.load_arm(write_run(str(tmp_path / "run"), eps))
    df = arm["episodes"]
    assert len(df) == 10 and int(df["invalid"].sum()) == 1
    assert df.set_index("seed")["stage"].to_dict() == {1: "success", 2: "side_effect", 3: "grasp", 4: "grounding", 5: "predicate", 6: "invalid", 7: "no_act", 8: "agent_stop", 9: "transport", 10: "place"}
    assert df.loc[df["seed"] == 1, "wall_s"].item() == 30.0 and df.loc[df["seed"] == 6, "wall_s"].item() == 5.0
    rows = S.per_task(df)
    assert len(rows) == 1 and rows[0]["n"] == 9 and rows[0]["k_cf"] == 1 and rows[0]["k_bddl"] == 2 and rows[0]["stages"]["grasp"] == 1


def test_duplicate_plan_rows_need_a_chosen_plan(tmp_path):
    from cap_pilot.bench import stats as S
    e = _ep(TASKS[0], "base", 1); e2 = _ep(TASKS[0], "base", 1, plan="prep_o1", bddl=False, stage="grasp_plan")
    for r in e["plans"] + e2["plans"]:
        r.pop("chosen_plan")
    with pytest.raises(ValueError, match="one plan per state"):
        S.load_arm(write_run(str(tmp_path / "dup"), [e, e2]))
    e3 = _ep(TASKS[0], "base", 1); e4 = _ep(TASKS[0], "base", 1, plan="prep_o1", bddl=False, stage="grasp_plan")
    for r in e4["plans"]:
        r["chosen_plan"] = "direct"
    arm = S.load_arm(write_run(str(tmp_path / "chosen"), [e3, e4]))
    assert len(arm["episodes"]) == 1 and arm["episodes"]["plan"].item() == "direct" and bool(arm["episodes"]["cf_success"].item())


def test_macro_average_weights_tasks_equally_and_bootstrap_brackets_the_point(tmp_path):
    from cap_pilot.bench import stats as S
    eps = [_ep(TASKS[0], "base", s, time_s=10.0) for s in range(1, 5)] + [_ep(TASKS[1], "base", s, bddl=False, stage="grasp_plan", time_s=30.0) for s in range(1, 3)] + \
          [_ep(TASKS[2], "base", s, time_s=20.0, questions=1) for s in range(1, 3)]
    arm = S.load_arm(write_run(str(tmp_path / "m"), eps))
    s = S.summarize(arm["episodes"], n_boot=200, seed=1, ask_cost=30.0)["base"]
    assert s["n_tasks"] == 3 and s["n"] == 8
    assert abs(s["cf_macro"]["point"] - 2 / 3) < 1e-9 and abs(s["cf_micro"]["point"] - 6 / 8) < 1e-9
    assert s["cf_macro"]["ci"][0] <= s["cf_macro"]["point"] <= s["cf_macro"]["ci"][1]
    assert abs(s["questions"]["point"] - 2 / 8) < 1e-9 and abs(s["time_s"]["point"] - (40 + 60 + 40) / 8) < 1e-9
    assert abs(s["sph_task_time"]["point"] - 3600 * 6 / 140) < 1e-6
    assert abs(s["sph_wall"]["point"] - 3600 * 6 / (8 * 30.0 + 30.0 * 2)) < 1e-6          # wall per state from the log plus the ask cost per answered question
    assert "all" in S.summarize(arm["episodes"], n_boot=50, seed=1) and S.summarize(arm["episodes"], n_boot=50, seed=1)["all"]["n"] == 8


def test_paired_difference_uses_shared_states_only(tmp_path):
    from cap_pilot.bench import stats as S
    a = S.load_arm(write_run(str(tmp_path / "a"), [_ep(TASKS[0], "base", s, bddl=(s % 2 == 1), stage=(None if s % 2 == 1 else "grasp_plan"), time_s=10.0) for s in range(1, 5)]))
    b = S.load_arm(write_run(str(tmp_path / "b"), [_ep(TASKS[0], "base", s, bddl=True, time_s=40.0, questions=1) for s in range(1, 3)]))
    p = S.paired(a["episodes"], b["episodes"], n_boot=100, seed=0)
    assert p["n_pairs"] == 2 and p["n_parents"] == 1 and p["seeds"] == [1, 2]
    assert abs(p["cf_success"]["point"] - (-0.5)) < 1e-9 and abs(p["questions"]["point"] - (-1.0)) < 1e-9 and abs(p["time_s"]["point"] - (-30.0)) < 1e-9
    sc = S.lambda_scan(a["episodes"], b["episodes"], lambdas=(60.0,), n_boot=50, seed=0)
    assert sc["n_pairs"] == 2 and abs(sc["60.0"]["point"] - ((-0.5) - (10.0 - 40.0) / 60.0)) < 1e-9
    assert S.paired(a["episodes"], a["episodes"].iloc[0:0], n_boot=10)["n_pairs"] == 0


def test_report_predictions_mark_misses_and_unrun_arms(tmp_path):
    from cap_pilot.bench import stats as S
    eps = []
    for t in TASKS:
        for v in ("base", "swap", "task"):
            eps += [_ep(t, v, s, bddl=(s <= 2), stage=(None if s <= 2 else "grasp_plan")) for s in range(1, 5)]      # 0.5 everywhere
    fn = S.load_arm(write_run(str(tmp_path / "fn"), eps))
    fa = S.load_arm(write_run(str(tmp_path / "fa"), [_ep(t, "base", s, questions=2) for t in TASKS for s in range(1, 3)]))
    rep = S.report({"full-noask": fn, "full-ask": fa}, n_boot=100, seed=3)
    P = {q["statement"]: q for q in rep["predictions"]}
    assert P["full-noask collision-free success, base variant, protocol L"]["met"] is False and abs(P["full-noask collision-free success, base variant, protocol L"]["observed"] - 0.5) < 1e-9
    assert P["swap variant - base, full-noask collision-free success"]["met"] is True
    q = P["full-ask - full-noask collision-free success, seeds 1-20"]
    assert q["met"] is False and abs(q["observed"]["diff"] - 0.0) < 1e-9 and q["observed"]["questions_per_episode"] == 2.0       # full-ask seeds 1-2 all succeed; full-noask succeeded there too
    assert P["full-noask-F against full-noask on the same tasks (macro, unpaired)"]["met"] is None
    assert P["BDDL success - collision-free success, full-noask (macro over all variants)"]["met"] is True
    assert "full-ask - full-noask" in rep["paired"] and rep["paired"]["full-ask - full-noask"]["n_pairs"] == 6
    md = S.render_markdown(rep)
    for needle in ("Table B1", "Table B2", "Paired differences", "Appendix", "Pre-declared predictions", "MISS", "not run", "ASPIRE (cited)"):
        assert needle in md
    assert "DEV RUN" not in md


def test_unpaired_macro_difference_and_dev_banner(tmp_path):
    from cap_pilot.bench import stats as S
    L = S.load_arm(write_run(str(tmp_path / "L"), [_ep(TASKS[0], "base", s) for s in range(1, 4)] + [_ep(TASKS[1], "base", s, bddl=False, stage="lift") for s in range(1, 4)]))
    F = S.load_arm(write_run(str(tmp_path / "F"), [_ep(TASKS[0], "base", s, protocol="F") for s in range(1, 3)] + [_ep(TASKS[1], "base", s, protocol="F") for s in range(1, 3)],
                             meta={"arm": "full-noask", "protocol": "F", "ask_cost": 30.0, "dev": True}))
    u = S.macro_diff_unpaired(F["episodes"], L["episodes"], n_boot=50, seed=0)
    assert u["n_tasks"] == 2 and abs(u["point"] - 0.5) < 1e-9
    rep = S.report({"full-noask": L, "full-noask-F": F}, n_boot=50, seed=0)
    assert rep["unpaired"]["full-noask-F - full-noask"]["n_tasks"] == 2 and rep["paired"] == {}                                  # different protocols never pair
    assert "DEV RUN" in S.render_markdown(rep)
