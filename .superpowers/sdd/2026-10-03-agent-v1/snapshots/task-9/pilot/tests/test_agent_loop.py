# pilot/tests/test_agent_loop.py
import json, os, numpy as np, pytest
from types import SimpleNamespace
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief
from cap_pilot.agent.persist import guard_record
from cap_pilot.agent.verify import Evidence
from cap_pilot.harness import Writer
from tests._agent_fakes import FakeScene, fake_ctx, table, visible_everywhere
from tests.test_grounding import _FakeMolmo

TABLE = table()
BASE = {"layout_id": "l", "parent_id": "p", "k": 0, "scene": "scene1", "state_index": 0}
SOUP = {"alphabet soup": ((30, 30), "<points coords=\"1 1 30 30\">alphabet soup</points>")}      # 2x-frame pixel inside the fake text block


class _Rec:
    def __init__(self, success):
        self.success, self.failure_stage, self.stages = success, (None if success else "lift"), [{"name": "release", "ok": success, "detail": ""}]
        self.contact, self.native_success, self.sim_seconds, self.version, self.call_id = {"gap_final": 0.05, "held_after_lift": success}, success, 12.0, "M-v4", "c"

    def d(self):
        return {"success": self.success, "failure_stage": self.failure_stage, "sim_seconds": self.sim_seconds, "version": self.version}


def _step(ctx, arm, tmp_path, truth, eval_base=None):
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    return L.AgentStep(ctx, L.step_config(arm, 30.0), wa, we, truth, BASE, eval_base=eval_base), wa, we


def _eval(tmp_path):
    return json.loads(open(tmp_path / "steps.eval.jsonl").read().splitlines()[0])


def test_step_config_arms():
    assert set(L.ARMS) == {"B0", "B1", "B2", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive"}
    c = L.step_config("B0", 30.0); assert c.oneshot and c.grounding == "text"
    c = L.step_config("B2-fixed", 30.0); assert c.policy == "fixed" and not c.oneshot and c.grounding == "hybrid"
    assert L.step_config("B2-frozen", 30.0).learn is False and L.step_config("B2-noask", 30.0).ask_allowed is False and L.step_config("B2-noproactive", 30.0).proactive is False


def test_loop_confirmed_target_acts_and_updates(tmp_path, monkeypatch):
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())             # no confusable pair here: the proactive path is the Task 12 smoke's
    step, wa, we = _step(ctx, "B2", tmp_path, truth, eval_base={"band": "near", "clearance": 0.03})
    belief = SceneBelief("scene1", "s0")
    step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()
    assert ob.status == "confirmed"
    seen = {}

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        seen.update(kw)
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert rec["acted"] is True and rec["outcome_agent"] == "success" and rec["verdict"]["outcome"] == "success" and seen == {"refit": True}
    assert any(u["routine"] == "Act.success" and u["key"].endswith("clearance_bin=None,shape_bin=" + ob.leader()[0].shape_bin) for u in rec["updates"])
    assert ctx.knowledge.extents and "call" not in rec and "band" not in rec and "clearance" not in rec         # CallRecord fields and layout labels: eval only
    guard_record(rec, "step")
    ev = _eval(tmp_path)
    assert ev["target_right_before_act"] is True and ev["call_success"] is True and ev["call"]["sim_seconds"] == 12.0 and ev["band"] == "near"


def test_loop_contested_target_verifies_then_acts_and_pending_updates_follow_the_verdict(tmp_path, monkeypatch):
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>"), "ketchup": (None, "There are none.")})
    ctx = fake_ctx(molmo, truth)
    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["tomato_sauce_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]
    ob.candidates[0].center = [0.3, 0.3, 0.45]                                             # the hybrid sits on the ketchup
    right = ob.add_candidate([0.0, 0.0, 0.45], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand", points=np.zeros((30, 3)))
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": right.id}
    for c in ob.candidates:
        c.flags = {}
    ob.update_status(); assert ob.status == "contested"
    monkeypatch.setattr(R, "visible", visible_everywhere)                                 # both home images show both candidates
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: (ob_.vote("s0:agentview", right.id, ob_.witnesses["s0:agentview"]), ob_.update_status(),
                                                                {"n_cands": "2", "all_visible": True, "answers": [], "status_before": "contested", "status_after": ob_.status, "resolves": True, "images": []})[-1])
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    routines = [a["routine"] for a in rec["actions"]]
    assert routines[:1] == ["VerifyMarked"] and rec["acted"] and rec["outcome_agent"] == "success"
    ups = {u["routine"] for u in rec["updates"]}
    assert {"VerifyMarked.resolves", "VerifyMarked.right", "Act.success"} <= ups
    assert rec["time_s"] >= TABLE.cost("VerifyMarked")
    ev = _eval(tmp_path)
    assert ev["home_leader_landing"] == "ketchup_1" and ev["target_right_before_act"] is True and ev["acted_on_wrong"] is False


def test_loop_absent_path_reaches_view_plan_through_the_real_observe(tmp_path, monkeypatch):
    """Review Focus 2: no mask anywhere -> absent -> one search view (view_plan on an object without candidates) -> 'on the table?' -> infeasible."""
    truth = {}
    ctx = fake_ctx(_FakeMolmo({}), truth, scene=FakeScene(plannable=True))
    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
    belief = SceneBelief("scene2", "s0")
    belief.objects["milk_1"] = ObjectBelief("milk_1", "milk"); belief.objects["milk_1"].update_status()
    seen = []
    monkeypatch.setattr(R, "plan_state", lambda ctx_, b, hypothesis=None: (SimpleNamespace(poses={}), {}))     # the simulator-backed parts only

    def fake_observe_view(ctx_, ob, view, plan_ctxs, true_ctx, grasp_target=True, hypotheses_capped=False, **kw):
        seen.append((view["name"], len(plan_ctxs)))
        return ({"view": view["name"], "tier": R.TIER[view["name"]], "available": False, "resolves": False, "status_after": ob.status},
                {"view": view["name"], "free_true": None, "pairs_true": []})
    monkeypatch.setattr(R, "observe_view", fake_observe_view)
    rec = step.run(belief, "milk_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert seen == [("S180", 1)]                                   # the first family pose around the fallback centre, no IndexError
    assert rec["outcome_agent"] == "infeasible" and [a["routine"] for a in rec["actions"]] == ["ObserveView", "AskUser"] and rec["questions"] == 1


def test_loop_absent_without_observe_asks_directly(tmp_path):
    truth = {}
    ctx = fake_ctx(_FakeMolmo({}), truth)
    step, wa, we = _step(ctx, "B2-noobserve", tmp_path, truth)
    belief = SceneBelief("scene2", "s0")
    belief.objects["milk_1"] = ObjectBelief("milk_1", "milk"); belief.objects["milk_1"].update_status()
    rec = step.run(belief, "milk_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [a["routine"] for a in rec["actions"]] == ["AskUser"] and rec["outcome_agent"] == "infeasible"


def test_ambiguous_verdict_updates_nothing(tmp_path, monkeypatch):
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: Evidence("vlm_yesno_wrist", {"answer": "no"}))
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert rec["verdict"]["outcome"] == "ambiguous" and rec["updates"] == [] and rec["outcome_agent"] == "ambiguous"


def test_oneshot_arm_acts_on_its_pose_without_refit(tmp_path, monkeypatch):
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    step, wa, we = _step(ctx, "B1", tmp_path, truth)
    belief = SceneBelief("scene1", "s0")
    out = step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    assert out["oneshot"]["alphabet_soup_1"]["failed"] is False and ob.status == "confirmed" and ob.pose is not None
    seen = {}

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        seen.update(kw)
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert seen == {"refit": False} and [a["routine"] for a in rec["actions"]] == ["Act"] and rec["outcome_agent"] == "success"
