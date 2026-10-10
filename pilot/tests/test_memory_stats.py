import json, math, os
import numpy as np
import pytest
from cap_pilot import memory_stats as MS

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = json.load(open(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")))
KEY_B = "Act.success|clearance_bin=near,shape_bin=flat"
KEY_T = "VerifyMarked.resolves|all_visible=True,n_cands=2"


def _rows(n_parents=6, per_parent=12, p_b=0.95, p_t=0.3, seed=1):
    """steps rows whose Act updates succeed with p_b (far above the 0.88 prior) and whose VerifyMarked updates with p_t (below its prior)."""
    rng = np.random.default_rng(seed); rows = []; i = 0
    for par in range(n_parents):
        for j in range(per_parent):
            rows.append({"layout_id": f"l{par}{j}", "parent_id": f"p{par}", "k": 0, "state_index": i, "plan": "direct", "call_index": 0, "call_id": f"l{par}{j}-0-direct-0",
                         "updates": [{"key": KEY_B, "success": bool(rng.random() < p_b), "weight": 1.0, "p_before": 0.88, "routine": "Act.success"},
                                     {"key": KEY_T, "success": bool(rng.random() < p_t), "weight": 1.0, "p_before": 0.6, "routine": "VerifyMarked.resolves"}],
                         "actions": [{"routine": "Act", "result": {"acted": True, "grasp_ok_leaders": True}}]}); i += 1
    return rows


def test_parse_key_and_prior_p():
    assert MS.parse_key(KEY_B) == ("Act.success", {"clearance_bin": "near", "shape_bin": "flat"})
    assert MS.prior_p(PRIORS, KEY_B) == pytest.approx(0.88) and MS.prior_p(PRIORS, "AskUser.right|") == pytest.approx(1.0)


def test_update_stream_and_replay_reproduce_p_before():
    rows = _rows(); stream = MS.update_stream(rows)
    assert len(stream) == 2 * len(rows) and stream[0][0] == KEY_B and stream[0][4] == "p0" and stream[0][5] == 0
    rep = MS.replay(stream, PRIORS, 10.0)
    assert rep[0][0] == pytest.approx(0.88) and rep[1][0] == pytest.approx(MS.prior_p(PRIORS, KEY_T))       # the first prediction of every key is its prior
    a, b = 0.88 * 10.0, 0.12 * 10.0; y0 = stream[0][1]
    assert rep[2][0] == pytest.approx((a + y0) / (a + b + 1.0))                                            # the Beta mean after one update


def test_lopo_logloss_finds_content_where_it_is():
    res = MS.lopo_logloss(MS.update_stream(_rows()), PRIORS, n_boot=200)
    kb, kt = res["keys"][KEY_B], res["keys"][KEY_T]
    assert kb["n"] == 72 and kt["n"] == 72 and set(kb) >= {"learned", "const", "prior", "const_minus_learned", "realised", "prior_p"}
    assert kt["learned"] < kt["prior"]                                      # 0.3 realised against a 0.6 prior: learning helps
    assert res["class_T"]["n"] == 72 and res["class_B"]["n"] == 72 and "verdict" in res["class_T"]


def test_permutation_replay_shapes():
    out = MS.permutation_replay(MS.update_stream(_rows()), PRIORS, 10.0, n_states=72, n_perm=20)
    assert set(out) == {"asis", "prequential Brier", "drift gap", "E-4 failing bins"}
    assert set(out["prequential Brier"]) == {"asis", "perm_mean", "perm_p5", "perm_p95", "share_le", "share_ge", "inside_central_95"} and 0.0 <= out["asis"]["brier"] <= 1.0


def test_composition_residual_cells():
    steps = [{"call_id": "a-0-direct-0", "plan": "direct", "call_index": 0, "parent_id": "p", "actions": [{"routine": "Act", "result": {"acted": True, "grasp_ok_leaders": True}}]},
             {"call_id": "a-0-prep_o1-0", "plan": "prep_o1", "call_index": 0, "parent_id": "p", "actions": [{"routine": "Act", "result": {"acted": True, "grasp_ok_leaders": True}}]},
             {"call_id": "a-0-prep_o1-1", "plan": "prep_o1", "call_index": 1, "parent_id": "p", "actions": [{"routine": "ActRaised", "result": {"acted": True, "grasp_ok_leaders": False}}]}]
    evals = [{"call_id": "a-0-direct-0", "call_success": True}, {"call_id": "a-0-prep_o1-0", "call_success": True}, {"call_id": "a-0-prep_o1-1", "call_success": False}]
    out = MS.composition_residual(steps, evals)
    assert out["cells"][("direct", True)] == {"n": 1, "success": 1, "rate": 1.0} and out["cells"][("relocation", True)]["n"] == 1 and out["cells"][("target_after_prep", False)]["rate"] == 0.0
    assert math.isnan(out["residual"]["estimate"]) or isinstance(out["residual"]["estimate"], float)


def test_lambda_rescore_uses_the_chosen_plan_and_the_truth_success():
    """Commit 2 Task 7 (D15 appendix): V = success - time / lambda per state over the plan the agent ran; forced runs take the direct plan unless a
    candidate list flags another."""
    from cap_pilot import memory_stats as MS
    plans = [{"layout_id": "a", "k": 0, "plan": "direct", "time_s": 30.0, "plan_candidates": [{"plan": "direct", "chosen": False}, {"plan": "prep_o1", "chosen": True}]},
             {"layout_id": "a", "k": 0, "plan": "prep_o1", "time_s": 60.0, "plan_candidates": [{"plan": "direct", "chosen": False}, {"plan": "prep_o1", "chosen": True}]},
             {"layout_id": "b", "k": 0, "plan": "direct", "time_s": 10.0}, {"layout_id": "b", "k": 0, "plan": "prep_o1", "time_s": 50.0},
             {"layout_id": "c", "k": 0, "invalid": True}]
    evals = [{"layout_id": "a", "k": 0, "plan": "direct", "success": False}, {"layout_id": "a", "k": 0, "plan": "prep_o1", "success": True},
             {"layout_id": "b", "k": 0, "plan": "direct", "success": True}, {"layout_id": "b", "k": 0, "plan": "prep_o1", "success": False}]
    out = MS.lambda_rescore(plans, evals, lambdas=(60.0, 300.0))
    assert out["60"]["n"] == 2 and out["60"]["success_rate"] == 1.0 and out["60"]["mean_time_s"] == 35.0 and out["60"]["mean_v"] == pytest.approx(1.0 - 35.0 / 60.0)
    assert out["300"]["mean_v"] == pytest.approx(1.0 - 35.0 / 300.0)
