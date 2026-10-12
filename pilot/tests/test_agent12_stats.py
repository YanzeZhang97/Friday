"""Agent v1.2 chain statistics (cap_pilot.agent12_stats): the chosen episode per state, paired differences on shared states, the noise floor, the question
slope, the frontier interpolation, the offline camera-set statement, the gates' fail-closed logic, the prediction checks and the markdown. Synthetic runs."""
import json, os, pytest


def _run(dir_, states, chosen=True, forced_plans=None, questions_fn=lambda i: 0, success_fn=lambda i, plan: True, wrong_fn=lambda i: False, acted_fn=lambda i: True, k_of=lambda i: 0, stamps=None, n_parents=4):
    """states: number of states; one call per plan; parent = state index modulo n_parents."""
    os.makedirs(os.path.join(dir_, "store"), exist_ok=True)
    plans = forced_plans or ["direct"]
    files = {"steps.jsonl": [], "steps.eval.jsonl": [], "plans.jsonl": [], "plans.eval.jsonl": []}
    for i in range(states):
        lay = f"scene2-obj-{i % n_parents:03d}-{i:03d}"; par = f"scene2-obj-{i % n_parents:03d}"; k = k_of(i)
        base = {"layout_id": lay, "parent_id": par, "k": k, "scene": "scene2", "state_index": i, "target_name": "obj_1"}
        for plan in plans:
            q = questions_fn(i); ok = success_fn(i, plan); acted = acted_fn(i); cid = f"{lay}-{k}-{plan}-0"
            actions = [{"routine": "AskUser", "cost_s": 30.0, "resolution": True}] * q + [{"routine": "Act", "cost_s": 0.3, "pre_checks": [{"routine": "YesNoCheck", "cost_s": 1.0}]}]
            files["steps.jsonl"].append({**base, "plan": plan, "call_index": 0, "call_id": cid, "target": "obj_1", "actions": actions, "acted": acted, "abstained": not acted, "raised": False,
                                         "outcome_agent": "success" if ok else "failure", "time_s": 10.0 + 30.0 * q, "questions": q, "updates": [], "proactive": []})
            files["steps.eval.jsonl"].append({**base, "plan": plan, "call_index": 0, "call_id": cid, "target": "obj_1", "acted_on_wrong": wrong_fn(i), "target_right_before_act": (not wrong_fn(i)) if acted else None,
                                              "call_success": ok, "failure_stage": None if ok else "grasp_plan", "outcome_agent": "success" if ok else "failure"})
            prow = {**base, "plan": plan, "outcomes_agent": ["success" if ok else "failure"], "success_agent": ok, "time_s": 10.0 + 30.0 * q, "questions": q, "n_calls": 1}
            if chosen:
                prow["chosen_plan"] = "direct"
            files["plans.jsonl"].append(prow)
            files["plans.eval.jsonl"].append({**base, "plan": plan, "success": ok, "raw_success": ok, "side_effect_violation": False, "n_calls_attempted": 1, "outcomes_agent": ["success" if ok else "failure"]})
    for name, rows in files.items():
        with open(os.path.join(dir_, name), "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    json.dump({"n_states": states, "arm": "B2"}, open(os.path.join(dir_, "meta.json"), "w"))
    json.dump({"n0": 10.0, "entries": {}}, open(os.path.join(dir_, "store", "capability.json"), "w"))
    if stamps is not None:
        json.dump(stamps, open(os.path.join(dir_, "store", "stamps.json"), "w"))
    return dir_


def test_episodes_take_the_chosen_plan_and_flag_forced_branches(tmp_path):
    from cap_pilot import agent12_stats as S
    a = S.load_arm(_run(str(tmp_path / "chosen"), 6, forced_plans=["direct", "prep_o1"], success_fn=lambda i, p: p == "direct"))
    e = S.episodes(a)
    assert e["per_state_plan"] == "chosen" and len(e["per_state"]) == 6 and set(e["per_state"]["plan"]) == {"direct"} and len(e["per_plan"]) == 12
    b = S.load_arm(_run(str(tmp_path / "forced"), 6, chosen=False, forced_plans=["direct", "prep_o1", "prep_o2"], success_fn=lambda i, p: p != "prep_o2"))
    f = S.episodes(b)
    assert f["per_state_plan"].startswith("direct") and len(f["per_state"]) == 6 and len(f["per_plan"]) == 18
    m = S.arm_metrics(f["per_state"], n_boot=50)
    assert m["n_states"] == 6 and m["success"]["point"] == 1.0 and m["questions"]["point"] == 0.0 and abs(m["agent_time_s"]["point"] - 1.0) < 1e-9     # the Act's pre-check only; the executor's seconds are not agent time
    assert m["wrong_per_thousand"] == 0.0 and m["right_before_act"]["point"] == 1.0 and abs(m["successes_per_hour"] - 360.0) < 1e-9


def test_paired_differences_use_shared_states_and_full_k0_only(tmp_path):
    from cap_pilot import agent12_stats as S
    full = S.episodes(S.load_arm(_run(str(tmp_path / "full"), 12, k_of=lambda i: i % 3, questions_fn=lambda i: 1 if i % 4 == 0 else 0)))["per_state"]
    frozen = S.episodes(S.load_arm(_run(str(tmp_path / "frozen"), 12, k_of=lambda i: 0, success_fn=lambda i, p: i % 2 == 0, questions_fn=lambda i: 1)))["per_state"]
    # frozen has 12 states all k = 0 with layouts of i; full's k = 0 states are i in {0, 3, 6, 9}: the merge keeps (layout, k) pairs that exist in both
    p = S.paired(full, frozen, n_boot=50)
    assert p["k"] == [0] and 0 < p["n_pairs"] <= 12
    assert p["success"]["point"] is not None and p["questions"]["point"] is not None
    e = S.paired(full, full.iloc[0:0], n_boot=10)
    assert e["n_pairs"] == 0 and e["success"]["point"] is None


def test_noise_floor_and_decision_identical_share(tmp_path):
    from cap_pilot import agent12_stats as S
    a = S.episodes(S.load_arm(_run(str(tmp_path / "a"), 8, success_fn=lambda i, p: i != 0)))["per_state"]
    b = S.episodes(S.load_arm(_run(str(tmp_path / "b"), 8, success_fn=lambda i, p: True)))["per_state"]
    d = S.noise_floor(a, b)
    assert d["n"] == 8 and abs(d["delta"] - 1 / 8) < 1e-9 and abs(d["decision_identical_share"] - 7 / 8) < 1e-9
    assert S.noise_floor(a, a)["delta"] == 0.0 and S.noise_floor(a, a)["decision_identical_share"] == 1.0


def test_question_slope_sign_and_interpolation(tmp_path):
    from cap_pilot import agent12_stats as S
    falling = S.episodes(S.load_arm(_run(str(tmp_path / "f"), 40, questions_fn=lambda i: 2 if i < 10 else (1 if i < 20 else 0), n_parents=8)))["per_state"]
    s = S.question_slope(falling, n_boot=100)
    assert s["slope"] < 0 and s["ci"][1] < 0 and s["n"] == 40
    flat = S.episodes(S.load_arm(_run(str(tmp_path / "g"), 40, questions_fn=lambda i: 1, n_parents=8)))["per_state"]
    assert abs(S.question_slope(flat, n_boot=20)["slope"]) < 1e-12
    assert S.interp([0.0, 1.0], [0.0, 10.0], 0.25) == 2.5 and S.interp([1.0, 0.0], [10.0, 0.0], 0.5) == 5.0 and S.interp([0.0, 1.0], [0.0, 10.0], 1.5) is None
    assert S.interp([0.0, 0.0, 1.0], [0.0, 2.0, 10.0], 0.0) == 1.0                                   # duplicates averaged
    m = {"neverask": {"n_states": 1, "questions": {"point": 0.0}, "success": {"point": 0.6}, "time_s": {"point": 10.0}},
         "askcontest": {"n_states": 1, "questions": {"point": 0.5}, "success": {"point": 0.8}, "time_s": {"point": 25.0}},
         "alwaysask": {"n_states": 1, "questions": {"point": 1.0}, "success": {"point": 0.9}, "time_s": {"point": 40.0}},
         "Full": {"n_states": 1, "questions": {"point": 0.25}, "success": {"point": 0.8}, "time_s": {"point": 20.0}}}
    mt = S.matched(m)
    assert mt["available"] and abs(mt["same_success"]["frontier_questions"] - 0.5) < 1e-9 and abs(mt["same_success"]["questions_saved_by_full"] - 0.25) < 1e-9
    assert abs(mt["same_questions"]["frontier_success"] - 0.7) < 1e-9 and abs(mt["same_questions"]["success_gained_by_full"] - 0.1) < 1e-9
    assert abs(mt["same_time"]["frontier_success"] - (0.6 + 0.2 * 10 / 15)) < 1e-9
    assert S.matched({"Full": m["Full"], "neverask": m["neverask"]})["available"] is False


def test_camera_set_statement_from_a_stamps_sidecar(tmp_path):
    from cap_pilot import agent12_stats as S
    cur = {"body": "b1", "tool": "live|p1|cams=aaaa1111|lp=l1", "env": "scene2", "family": "f", "privileges": ["P1"]}
    ent = {"Act.success|x": {"kind": "B", "stamps": dict(cur)}, "VerifyMarked.right|x": {"kind": "T", "stamps": dict(cur)}, "binding|x": {"kind": "E", "stamps": dict(cur)},
           "cost|AskUser": {"kind": None, "stamps": dict(cur)}}
    d = _run(str(tmp_path / "c4"), 2, stamps={"version": "v", "environment_id": "scene2", "current": cur, "entries": ent})
    c = S.camera_set_statement(os.path.join(d, "store"))
    assert c["available"] and c["statement_holds"] and c["by_kind"]["T"]["ignore_alt"] == 1 and c["by_kind"]["B"]["weak_prior_alt"] == 1 and c["by_kind"]["E"]["weak_prior_alt"] == 1
    assert c["by_kind"]["other"]["weak_prior_alt"] == 1 and c["exceptions"] == [] and "cams=00000000" in c["altered_tool"]
    ent["VerifyMarked.right|x"]["stamps"] = {**cur, "tool": "live|p1|cams=zzzz|lp=l1"}                       # learned under another rig: not 'use' under the store's own stamps
    json.dump({"version": "v", "environment_id": "scene2", "current": cur, "entries": ent}, open(os.path.join(d, "store", "stamps.json"), "w"))
    c2 = S.camera_set_statement(os.path.join(d, "store"))
    assert c2["statement_holds"] is False and c2["exceptions"][0]["kind"] == "T"
    assert S.camera_set_statement(str(tmp_path / "nowhere"))["available"] is False


def _R(full_minus_frozen_success=(0.05, 0.01, 0.09), full_minus_frozen_questions=(-0.1, -0.2, -0.05), slope=(-0.001, -0.002, -0.0005), delta=0.0, wrong=0.0, right=1.0):
    return {"metrics": {"Full": {"n_states": 10, "wrong_per_thousand": wrong, "right_before_act": {"point": right}}},
            "paired": {"Full - Frozenall": {"success": {"point": full_minus_frozen_success[0], "ci": list(full_minus_frozen_success[1:])},
                                            "questions": {"point": full_minus_frozen_questions[0], "ci": list(full_minus_frozen_questions[1:])}}},
            "slope": {"Full": {"slope": slope[0], "ci": list(slope[1:])}}, "delta": {"delta": delta}, "memory": None, "c4": None}


def test_gates_pass_fail_and_fail_closed():
    from cap_pilot import agent12_stats as S
    rep = {"scenes": {"scene1": _R(), "scene2": _R()}}
    g = S.gates(rep)
    assert g["G-2"]["verdict"] is True and g["G-3"]["verdict"] is True and g["G-4"]["verdict"] is True and g["G-5"]["verdict"] is True and g["G-6"]["verdict"] is False   # G-6 needs the memory pieces
    rep2 = {"scenes": {"scene1": _R(full_minus_frozen_success=(-0.05, -0.08, -0.01)), "scene2": _R()}}
    g2 = S.gates(rep2)
    assert g2["G-3"]["verdict"] is False and g2["G-3"]["per_scene"]["scene1"] is False           # lower bound −0.08 < −0.03
    assert g2["G-5"]["verdict"] is False                                                            # scene 2 lower bound 0.01 ≥ δ = 0, but scene 1's interval is entirely below 0
    rep3 = {"scenes": {"scene2": _R()}}
    g3 = S.gates(rep3)
    assert g3["G-2"]["verdict"] is False and g3["G-2"]["per_scene"]["scene1"] is None             # fail closed: a missing scene is not a pass
    rep4 = {"scenes": {"scene1": _R(wrong=6.0), "scene2": _R(right=0.98)}}
    assert S.gates(rep4)["G-2"]["per_scene"] == {"scene1": False, "scene2": False}
    rep5 = {"scenes": {"scene1": _R(slope=(0.001, -0.001, 0.002)), "scene2": _R(slope=(0.0, -0.001, 0.001))}}
    assert S.gates(rep5)["G-4"]["verdict"] is False                                                # no scene with the slope's upper bound ≤ 0


def test_g5_needs_lower_above_delta_in_one_scene_and_the_other_not_below_zero():
    from cap_pilot import agent12_stats as S
    rep = {"scenes": {"scene1": _R(full_minus_frozen_success=(0.05, 0.01, 0.09), delta=0.01), "scene2": _R(full_minus_frozen_success=(-0.02, -0.06, -0.001), delta=0.0)}}
    assert S.gates(rep)["G-5"]["verdict"] is False                                                 # scene 2's upper bound is below 0
    rep["scenes"]["scene1"]["delta"]["delta"] = 0.02
    rep["scenes"]["scene2"] = _R(full_minus_frozen_success=(-0.02, -0.06, 0.001), delta=0.0)
    assert S.gates(rep)["G-5"]["verdict"] is False                                                 # scene 1's lower bound 0.01 is below its δ = 0.02 (inclusive compare)
    rep["scenes"]["scene1"]["delta"]["delta"] = 0.01
    rep["scenes"]["scene2"] = _R(full_minus_frozen_success=(-0.02, -0.06, 0.001), delta=0.0)
    assert S.gates(rep)["G-5"]["verdict"] is True


def test_report_predictions_and_markdown_on_synthetic_runs(tmp_path):
    from cap_pilot import agent12_stats as S
    runs = {}
    for sc in ("scene2", "scene1"):
        d = tmp_path / sc; runs[sc] = {}
        runs[sc]["Full"] = S.load_arm(_run(str(d / "Full"), 24, k_of=lambda i: i % 3, success_fn=lambda i, p: i % 6 != 1, questions_fn=lambda i: 1 if i % 4 == 0 else 0, n_parents=8))
        runs[sc]["Fullrep"] = S.load_arm(_run(str(d / "Fullrep"), 24, success_fn=lambda i, p: i % 6 != 1, questions_fn=lambda i: 1 if i % 4 == 0 else 0, n_parents=8))
        runs[sc]["Frozenall"] = S.load_arm(_run(str(d / "Frozenall"), 24, success_fn=lambda i, p: i % 3 != 1, questions_fn=lambda i: 1 if i % 2 == 0 else 0, n_parents=8))
        runs[sc]["neverask"] = S.load_arm(_run(str(d / "neverask"), 24, success_fn=lambda i, p: i % 2 == 0, questions_fn=lambda i: 0, acted_fn=lambda i: i % 2 == 0, n_parents=8))
        runs[sc]["alwaysask"] = S.load_arm(_run(str(d / "alwaysask"), 24, success_fn=lambda i, p: i % 8 != 1, questions_fn=lambda i: 1, n_parents=8))
        runs[sc]["askcontest"] = S.load_arm(_run(str(d / "askcontest"), 24, success_fn=lambda i, p: i % 6 != 1, questions_fn=lambda i: 1 if i % 3 == 0 else 0, n_parents=8))
    rep = S.report(runs, None, {"scene1": {"oracleid": "run directory not found"}}, n_boot=50, seed=1, memory=False)
    assert set(rep["scenes"]) == {"scene1", "scene2"} and "Full - Frozenall" in rep["scenes"]["scene2"]["paired"] and "alwaysask - Full" in rep["scenes"]["scene1"]["paired"]
    assert rep["scenes"]["scene2"]["delta"]["n"] > 0 and rep["scenes"]["scene2"]["matched"]["available"] is True
    assert rep["gates"]["G-6"]["verdict"] is False and rep["gates"]["G-6"]["per_scene"]["scene2"] is None                     # memory pieces skipped → fail closed
    P = {q["statement"]: q for q in rep["predictions"]}
    assert P["always-ask − Full questions per episode, scene2"]["met"] is True                                                  # 1.0 − 0.25 = 0.75 ≥ 0.30 on the shared k = 0 states
    assert P["oracle-identity − Full success, scene 1"]["met"] is None
    assert P["camera set (C4, offline): T entries ignore, B / E entries weak_prior under another rig, no exception"]["met"] is None   # no stamps sidecar in the synthetic stores
    md = S.render_markdown(rep)
    for needle in ("## Completeness", "**missing**", "## Gates", "## scene2", "Noise floor δ", "paired difference", "question-count slope", "Matched comparisons", "Pre-declared predictions", "λ re-scoring"):
        assert needle in md, needle
    assert "MISS" in md or "met" in md
