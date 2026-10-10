import pytest
from cap_pilot.agent import records as RC
from cap_pilot.agent.persist import guard_record
from cap_pilot.primitive import CallRecord, StageLog

TRUTH_KEYS = {"pre_poses", "post_poses", "native_success", "side_effects", "toppled", "off_table", "plan_poses", "truth_body", "truth_xy_at_close", "pre_q", "post_q"}


def _call(success=True, failure_stage=None, stages=None, gap=0.05, held=True):
    contact = {"steps": 3, "first_step": 1, "face_xy": [0.1, 0.2], "truth_body": "ketchup_1", "truth_xy_at_close": [0.1, 0.2], "contact_at_start": [False, False],
               "u_xy": [1.0, 0.0], "gap_final": gap, "held_after_lift": held}
    stages = stages if stages is not None else [StageLog("grasp_plan", True, 0.01, "c0"), StageLog("transport_plan", True, 0.02, "rot"), StageLog("grasp_exec", True, 0.5, "opening=0.04"),
                                                StageLog("lift", True, 0.3, "rise=0.1"), StageLog("transport_exec", True, 1.0, "drift=0.001"), StageLog("release", True, 0.2, "pos=[0,0,0]"), StageLog("return", True, 0.4, "home_err=0.001")]
    return CallRecord(call_id="l-0-direct-0", obj="ketchup_1", dest="G", success=success, failure_stage=failure_stage, stages=[s.d() for s in stages], candidate_idx=0,
                      pre_poses={"ketchup_1": [0, 0, 0]}, post_poses={"ketchup_1": [1, 1, 1]}, pre_q=[0.0] * 7, post_q=[0.1] * 7, control_steps=120, sim_seconds=12.3, path_length_rad=2.1,
                      plan_wall=0.03, n_ik=4, n_checks=20, side_effects={"milk_1": 0.0}, toppled=[], off_table=[],
                      rollout={"grasp_ok": True, "transport_ok": True, "return_ok": True, "all_ok": True, "candidate_idx": 0, "wall": 0.02, "n_checks": 20, "detail": "ok"},
                      native_success=True, version="M-v4", plan_poses=None, contact=contact)


def _keys(obj, out=None):
    out = set() if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.add(k); _keys(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _keys(v, out)
    return out


def test_run_record_holds_visible_fields_only():
    run = RC.run_record_from_call(_call())
    d = run.to_dict()
    assert not (_keys(d) & TRUTH_KEYS) and "wall" not in _keys(d)
    guard_record(d, "run record")
    assert [p.cls for p in run.phases] == ["pre", "pre", "pre", "engage", "actuate", "actuate", "release", "post"]
    assert run.phase("rollout").signals == {"grasp_ok": True, "transport_ok": True, "return_ok": True, "all_ok": True, "candidate_idx": 0, "n_checks": 20, "detail": "ok"}
    assert run.phase("grasp_exec").signals["gap_final"] == 0.05 and run.phase("grasp_exec").signals["held_after_lift"] is True
    assert run.cost == {"motion_s": 12.3} and run.first_failed is None and run.self_report["success"] is True and run.skill == "act" and run.call_id == "l-0-direct-0"
    assert all(p.source == "executor" for p in run.phases)


def _old_physical_evidence(rec):
    """routines.physical_evidence as v1.1 wrote it (loop.py's verdict input), the oracle of the derivation."""
    stages = {s["name"]: s for s in getattr(rec, "stages", [])}
    contact = rec.contact or {}
    gap = contact.get("gap_final")
    closed_on_nothing = bool(rec.failure_stage == "grasp_exec" and (gap is not None and gap < 0.004))
    placed = bool(rec.success) or bool(stages.get("release", {}).get("ok")) and rec.failure_stage in (None, "return")
    return {"placed": placed, "closed_on_nothing": closed_on_nothing, "held_after_lift": contact.get("held_after_lift"), "failure_stage": rec.failure_stage}


@pytest.mark.parametrize("kw", [dict(), dict(success=False, failure_stage="grasp_exec", gap=0.003, held=False), dict(success=False, failure_stage="grasp_exec", gap=0.05, held=False),
                                dict(success=False, failure_stage="lift", held=False),
                                dict(success=False, failure_stage="return", stages=[StageLog("release", True, 0.1, ""), StageLog("return", False, 0.1, "")]),
                                dict(success=False, failure_stage="release", stages=[StageLog("release", False, 0.1, "")])])
def test_evidence_from_run_matches_v11(kw):
    rec = _call(**kw)
    ev = RC.evidence_from_run(RC.run_record_from_call(rec))
    assert ev.kind == "physical" and ev.payload == _old_physical_evidence(rec)


def test_loop_fake_records_project():
    from tests.test_agent_loop import _Rec
    run = RC.run_record_from_call(_Rec(False))
    assert run.first_failed == "lift" and run.phase("release").ok is False and run.phase("release").cls == "release" and run.cost == {"motion_s": 12.0}
    assert RC.evidence_from_run(run).payload == _old_physical_evidence(_Rec(False))


def test_physical_evidence_routine_uses_the_record():
    from cap_pilot.agent import routines as R
    rec = _call(success=False, failure_stage="grasp_exec", gap=0.001, held=False)
    assert R.physical_evidence(rec).payload == _old_physical_evidence(rec) and R.physical_evidence(rec).payload["closed_on_nothing"] is True


def test_stage_class_covers_the_drawer_stages():
    """Commit 2 Task 7 (B-0037 (4)): the drawer skills' stage names map to the five phase classes."""
    from cap_pilot.agent.records import STAGE_CLASS
    assert {STAGE_CLASS[k] for k in ("open_plan", "close_plan", "approach")} == {"pre"} and STAGE_CLASS["engage"] == "engage" and STAGE_CLASS["actuate"] == "actuate" and STAGE_CLASS["push"] == "actuate"
    assert STAGE_CLASS["release"] == "release" and STAGE_CLASS["return"] == "post"
