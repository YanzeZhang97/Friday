import json
import pytest
from cap_pilot.harness import Writer
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent import decide as D
from cap_pilot.agent.persist import Store, guard_record
from tests._agent_fakes import fake_ctx, table, visible_everywhere
from tests.test_grounding import _FakeMolmo
from tests.test_agent_loop import _Rec, BASE, SOUP


def _confirmed_step(monkeypatch, tmp_path, store=None, ok=True):
    """test_agent_loop.py's contested-target setup: a marked check confirms the target, then the act runs (two decisions, one run)."""
    import os
    import numpy as np
    os.makedirs(tmp_path, exist_ok=True)
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>"), "ketchup": (None, "There are none.")})
    ctx = fake_ctx(molmo, truth)
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0, policy="ev-v11"), wa, we, truth, BASE, store=store)
    belief = L.SceneBelief("scene1", "s0"); step.prepare_state(belief, ["tomato_sauce_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]
    ob.candidates[0].center = [0.3, 0.3, 0.45]
    right = ob.add_candidate([0.0, 0.0, 0.45], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand", points=np.zeros((30, 3)))
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": right.id}
    for c in ob.candidates:
        c.flags = {}
    ob.update_status(); assert ob.status == "contested"
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: (ob_.vote("s0:agentview", right.id, ob_.witnesses["s0:agentview"]), ob_.update_status(),
                                                                {"n_cands": "2", "all_visible": True, "answers": [], "status_before": "contested", "status_after": ob_.status, "resolves": True, "images": []})[-1])
    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        r = _Rec(ok)
        if not ok:
            r.failure_stage = "release"                                                 # a failure without a retry path (no re-perception, not closed on nothing)
        return r, {"blocked": [], "plan_state_info": {"unperceived": []}, "geometry": None, "grasp_ok_leaders": True, "grasp_candidate": 0}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    return rec, step


def test_trace_collects_candidates_without_changing_the_choice():
    from cap_pilot.agent.belief import ObjectBelief
    ob = ObjectBelief("alphabet soup", "alphabet soup"); ob.status = "unverified"
    opts = D.Options(views=[("A-S", "S", True)], all_visible=True)
    trace = []
    a = D.choose_next(ob, table(), D.Counters(), opts, D.Budget(), 30.0, False, trace=trace)
    b = D.choose_next(ob, table(), D.Counters(), opts, D.Budget(), 30.0, False)
    assert a.to_dict() == b.to_dict() and {"VerifyMarked", "ObserveView"} <= {t["routine"] for t in trace} and a.routine in {t["routine"] for t in trace}
    assert all(set(t) == {"routine", "params", "score", "p_now", "p_r", "cost_s", "reason"} for t in trace)
    t2 = []
    assert D.fixed_order_policy(ob, table(), D.Counters(), opts, D.Budget(), 30.0, False, trace=t2).routine == "ObserveView" and len(t2) == 1


def test_episode_log_leaves_step_record_unchanged(monkeypatch, tmp_path):
    rec_a, _ = _confirmed_step(monkeypatch, tmp_path / "a")
    rec_b, step = _confirmed_step(monkeypatch, tmp_path / "b", store=Store(str(tmp_path / "b" / "store"), "v", "scene1"))
    assert open(tmp_path / "a" / "steps.jsonl").read() == open(tmp_path / "b" / "steps.jsonl").read()
    rows = [json.loads(l) for l in open(tmp_path / "b" / "store" / "episodes.jsonl")]
    assert len(rows) == 1
    e = rows[0]; guard_record(e, "episode")
    assert e["call_id"] == "l-0-direct-0" and e["version"] == "v" and e["environment_id"] == "scene1" and e["roles"] == {"target": "tomato_sauce_1", "dest": "G", "neighbours": []}
    assert [a["routine"] for a in e["actions"]] == [a["routine"] for a in rec_b["actions"]] and e["updates"] == rec_b["updates"] and e["outcome_agent"] == "success"
    assert len(e["runs"]) == 1 and e["runs"][0]["skill"] == "act" and e["runs"][0]["first_failed"] is None
    assert {k: e["planner"][k] for k in ("blocked", "grasp_ok_leaders", "grasp_candidate", "unperceived")} == {"blocked": [], "grasp_ok_leaders": True, "grasp_candidate": 0, "unperceived": []} and e["success_step"] == len(e["actions"]) - 1
    assert {"planning_poses", "corrections", "collisions", "transport_ok"} <= set(e["planner"])          # commit 2 Task 4: the planner's conclusion in full (None with the fakes)
    assert len(e["decisions"]) == len(e["actions"]) == 2 and [d["chosen"]["routine"] for d in e["decisions"]] == [a["routine"] for a in e["actions"]] == ["VerifyMarked", "Act"]
    assert {c["routine"] for c in e["decisions"][0]["candidates"]} >= {"VerifyMarked"} and e["decisions"][1]["candidates"][0]["reason"] == "confirmed"
    assert e["belief_home"]["objects"]["tomato_sauce_1"]["status"] == "contested" and e["belief_final"]["objects"]["tomato_sauce_1"]["status"] == "confirmed" and e["bindings"]["tomato_sauce_1"]["name_class"] == "confusable_unbound"   # tomato sauce is in the fakes' confusable pair
    assert e["recoveries"] == [] and e["memory"] == {"learn": True, "off": [], "freeze": False}


def test_success_step_is_none_when_the_act_failed(monkeypatch, tmp_path):
    rec, _ = _confirmed_step(monkeypatch, tmp_path, store=Store(str(tmp_path / "store"), "v", "scene1"), ok=False)
    e = [json.loads(l) for l in open(tmp_path / "store" / "episodes.jsonl")][0]
    assert rec["acted"] is True and e["outcome_agent"] == "failure" and e["success_step"] is None and len(e["runs"]) >= 1
