import json
from cap_pilot.gate_report import gate_tables

def test_gate_tables_on_synthetic(tmp_path):
    R_ok = {"all_ok": True, "grasp_ok": True, "transport_ok": True, "return_ok": True}
    calls = [
        {"call_id": "a", "layout_id": "L1", "parent_id": "L1", "k": 0, "plan": "direct", "call_index": 0, "obj": "cream_cheese_1", "dest": "G", "success": True, "failure_stage": None, "control_steps": 200, "sim_seconds": 10.0, "rollout": R_ok, "band": "free"},
        {"call_id": "b", "layout_id": "L2", "parent_id": "L2", "k": 0, "plan": "direct", "call_index": 0, "obj": "cream_cheese_1", "dest": "G", "success": False, "failure_stage": "grasp_exec", "control_steps": 90, "sim_seconds": 4.5, "rollout": R_ok, "band": "blocked"},
        {"call_id": "c", "layout_id": "L2", "parent_id": "L2", "k": 0, "plan": "prep_o1", "call_index": 0, "obj": "alphabet_soup_1", "dest": "P", "success": True, "failure_stage": None, "control_steps": 150, "sim_seconds": 7.5, "rollout": R_ok, "band": "blocked"},
        {"call_id": "d", "layout_id": "L2", "parent_id": "L2", "k": 0, "plan": "prep_o1", "call_index": 1, "obj": "cream_cheese_1", "dest": "G", "success": True, "failure_stage": None, "control_steps": 190, "sim_seconds": 9.5, "rollout": dict(R_ok, all_ok=False, grasp_ok=False), "band": "blocked"},
    ]
    plans = [
        {"layout_id": "L1", "parent_id": "L1", "k": 0, "plan": "direct", "success": True, "band": "free", "sim_seconds": 10.0, "control_steps": 200, "failure_stage": None},
        {"layout_id": "L1", "parent_id": "L1", "k": 0, "plan": "prep_o1", "success": True, "band": "free", "sim_seconds": 20.0, "control_steps": 400, "failure_stage": None},
        {"layout_id": "L2", "parent_id": "L2", "k": 0, "plan": "direct", "success": False, "band": "blocked", "sim_seconds": 4.5, "control_steps": 90, "failure_stage": "grasp_exec"},
        {"layout_id": "L2", "parent_id": "L2", "k": 0, "plan": "prep_o1", "success": True, "band": "blocked", "sim_seconds": 17.0, "control_steps": 340, "failure_stage": None},
    ]
    (tmp_path / "calls.jsonl").write_text("\n".join(json.dumps(c) for c in calls))
    (tmp_path / "plans.jsonl").write_text("\n".join(json.dumps(p) for p in plans))
    t = gate_tables(str(tmp_path))
    assert t["failure_stage_distribution"] == {"grasp_exec": 1}
    assert t["R_agreement"]["positive_verdict_exec_failures"] == 1
    assert t["R_agreement"]["negative_verdict_successes"] == 1
    assert t["band_direct_success"]["blocked"]["rate"] == 0.0 and t["band_direct_success"]["free"]["rate"] == 1.0
    assert t["primitive_reliability"]["cream_cheese_1->G"]["n"] == 3
    assert t["failed_direct_cost"]["grasp_exec"]["mean_control_steps"] == 90.0
    assert t["disagreement_layouts"] == ["L2"]
