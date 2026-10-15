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
    return L.AgentStep(ctx, L.step_config(arm, 30.0, policy="ev-v11", recovery=False), wa, we, truth, BASE, eval_base=eval_base), wa, we


def _eval(tmp_path):
    return json.loads(open(tmp_path / "steps.eval.jsonl").read().splitlines()[0])


def test_step_config_arms():
    assert set(L.ARMS) == {"B0", "B1", "B2", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive"}
    c = L.step_config("B0", 30.0); assert c.oneshot and c.grounding == "text"
    c = L.step_config("B2-fixed", 30.0); assert c.policy == "fixed" and not c.oneshot and c.grounding == "hybrid"
    assert L.step_config("B2-frozen", 30.0).learn is False and L.step_config("B2-noask", 30.0).ask_allowed is False and L.step_config("B2-noproactive", 30.0).proactive is False
    c = L.step_config("B2-noask", 30.0); assert c.proactive is True and c.abstain_without_ask is True     # R-39: no in-loop question and no proactive clarification are separate ablations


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
    assert any(u["routine"] == "Act.success" and u["key"] == "Act.success|conclusion=ok,shape_bin=" + ob.leader()[0].shape_bin for u in rec["updates"])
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


def test_ambiguous_verdict_updates_nothing_but_the_yesno_pair_graded_without_its_source(tmp_path, monkeypatch):
    """Spec 2.6 (as v1): an ambiguous verdict updates no count — except, since commit 4 (R-3), the yes/no pair of the source whose 'no' made it
    ambiguous, graded by the verdict without that source (placed with the agreement witness: a (no | right) pair)."""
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
    assert rec["verdict"]["outcome"] == "ambiguous" and rec["outcome_agent"] == "ambiguous"
    assert [(u["key"], u["success"]) for u in rec["updates"]] == [("YesNoCheck.no_given_right|camera=wrist", True)]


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


def test_closed_on_nothing_refutes_the_leader_and_retries(tmp_path, monkeypatch):
    """R-28 and R-33: the fingers close on nothing, so the leader is refuted; the one live candidate left is verified and acted on as attempt -a2."""
    truth = {"alphabet_soup_1": (0.3, 0.3, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noobserve", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    first = ob.leader()[0]
    second = ob.add_candidate([0.3, 0.3, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview", points=np.zeros((30, 3)))     # live, no image votes for it
    for c in ob.candidates:
        c.flags = {}
    ob.update_status(); assert ob.status == "confirmed" and ob.leader()[0] is first

    def fake_verify(ctx_, ob_, **kw):                                      # both home images answer 'yes' for the one live candidate
        before = ob_.status
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            ob_.vote(img, second.id, ob_.witnesses[img])
        after = ob_.update_status()
        return {"n_cands": "1", "all_visible": True, "answers": [], "status_before": before, "status_after": after, "resolves": after == "confirmed", "images": []}
    calls = []

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        calls.append((cid, b.objects[t].leader()[0].id))
        if len(calls) == 1:                                                # gap below 4 mm at grasp_exec: closed on nothing
            r = _Rec(False); r.failure_stage, r.contact = "grasp_exec", {"gap_final": 0.001, "held_after_lift": False}
            return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", fake_verify)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [a["routine"] for a in rec["actions"]] == ["Act", "VerifyMarked", "Act"] and rec["actions"][0]["result"]["retry"] == "leader refuted"
    assert ob.refuted == [first.id] and rec["grasp_attempts"] == 1 and calls == [("l-0-direct-0", first.id), ("l-0-direct-0-a2", second.id)]
    assert [r.success for r in step.call_records] == [False, True] and rec["outcome_agent"] == "success"
    ev = _eval(tmp_path)
    assert [(x["attempt_id"], x["leader_landing"]) for x in ev["attempts"]] == [("l-0-direct-0", "<nowhere>"), ("l-0-direct-0-a2", "alphabet_soup_1")]
    assert ev["acted_on_wrong"] is True and ev["target_right_before_act"] is False and ev["call"]["sim_seconds"] == 12.0     # R-36: the wrong first attempt counts


def test_reperceive_drops_stale_votes_and_keeps_frames(tmp_path, monkeypatch):
    """R-29, R-30, R-31, R-35 (and R-32, R-34 for the task giver and the landings): the soup slips at lift and lands next to the sauce. The re-perception
    keeps the old frames alive, drops the old images' votes and the task giver's pre-drop pick, so the new grounding alone decides the leader; D contests
    it, and the no-VerifyMarked arm asks instead of verifying."""
    from tests.test_grounding import _frames
    from tests.test_observe_measure import _fr, _truth
    blocks = _truth(_fr())                                                 # centres of the two fake text blocks
    a, b = blocks["alphabet_soup_1"], blocks["tomato_sauce_1"]
    world = {"alphabet_soup_1": a, "tomato_sauce_1": b}                    # what the simulator would report
    truth = dict(world)
    molmo = _FakeMolmo(SOUP)
    ctx = fake_ctx(molmo, truth, pairs=set(), scene=FakeScene(positions=world))
    ctx.est.capture_views = lambda seg=False, scale=1: _fr() if scale == 1 else _frames(128, 96)     # new captures: new arrays
    step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]; old = ob.leader()[0]
    ob.human = old.id; ob.update_status()                                  # the task giver picked it before the drop
    assert ob.status == "confirmed" and np.linalg.norm(old.xy - np.asarray(a)[:2]) < 0.03
    sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
    sauce.add_candidate(b, [0.07, 0.07, 0.1], None, 3.0, "agentview"); sauce.update_status()
    old_frames, old_hi = ctx.frames, ctx.frames_hi
    after = {}
    reperceive = step._reperceive

    def spy(belief_, target):
        reperceive(belief_, target); o = belief_.objects[target]
        after.update(votes=dict(o.votes), witnesses=set(o.witnesses), human=o.human, leader=o.leader()[0], status=o.status)
    calls, verified, planned = [], [], []

    def fake_act(ctx_, bel, t, d, cid, rng, **kw):
        calls.append(cid)
        if len(calls) == 1:                                                # failure at lift; the soup now lies on the other block
            world["alphabet_soup_1"] = b; molmo.answers["alphabet soup"] = ((90, 30), "<points coords=\"1 1 90 30\">alphabet soup</points>")
        return _Rec(len(calls) > 1), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(step, "_reperceive", spy)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: verified.append(ob_.name) or {"skipped": "recorded by the test"})
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: planned.append(ob_.leader()[0].id) or [])   # no posed view: the question is left
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    new = after["leader"]
    assert after["human"] is None and new is not old and np.linalg.norm(new.xy - np.asarray(b)[:2]) < 0.03    # no pre-drop pick: the new votes decide
    assert planned == [old.id, new.id]                                                                  # R-40: the views are planned again around the new leader
    assert set(after["votes"]) == after["witnesses"] == {"s0+r:agentview", "s0+r:robot0_eye_in_hand"} and set(after["votes"].values()) == {new.id}   # old votes gone
    assert after["status"] == "contested" and any(k is old_frames for k in ctx.keep) and any(k is old_hi for k in ctx.keep)
    assert rec["actions"][0]["result"]["retry"] == "re-perceived" and [x["routine"] for x in rec["actions"]] == ["Act", "AskUser", "Act"] and verified == []
    assert ob.human == new.id and calls == ["l-0-direct-0", "l-0-direct-0-a2"] and len(step.call_records) == 2 and rec["outcome_agent"] == "success"
    ev = _eval(tmp_path)
    assert ev["target_right_before_act"] is True and ev["home_leader_landing"] == "alphabet_soup_1"     # the home landing describes the scene before the drop


def test_truth_refreshes_after_an_executed_call(tmp_path, monkeypatch):
    """R-32: after an executed call the step's truth dict (the task giver's too) holds the simulator's new positions of the scene's movables."""
    world = {"alphabet_soup_1": (0.0, 0.0, 0.45), "milk_1": (0.9, 0.9, 0.45)}          # milk_1 is not a scene-1 movable: never copied
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set(), scene=FakeScene(positions=world))
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()

    def fake_act(ctx_, b, t, d, cid, rng, **kw):                          # the executor pushes the soup 10 cm and fails before grasping: no retry
        world["alphabet_soup_1"] = (0.1, 0.0, 0.45)
        r = _Rec(False); r.failure_stage = "grasp_plan"
        return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    assert step._landing(ob.candidates[0]) == "alphabet_soup_1"
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert rec["acted"] is True and rec["outcome_agent"] == "failure" and len(step.call_records) == 1
    assert set(truth) == {"alphabet_soup_1"} and np.allclose(truth["alphabet_soup_1"], [0.1, 0.0, 0.45])      # refreshed in place
    assert step._landing(ob.candidates[0]) == "<nowhere>" and step._landing(SimpleNamespace(center=[0.1, 0.0, 0.45])) == "alphabet_soup_1"
    marks = {"A": {"center": [0.0, 0.0, 0.45], "visible": True}, "B": {"center": [0.1, 0.0, 0.45], "visible": True}}
    assert ctx.oracle.answer({"kind": "which", "object": "alphabet_soup_1", "prompt": "alphabet soup", "marks": marks})["answer"] == "B"


def test_eval_landings_are_taken_before_the_act_moves_the_scene(tmp_path, monkeypatch):
    """R-34: the executed call places the soup in the basket and R-32 refreshes the truth; the eval record still describes the scene the act met."""
    world = {"alphabet_soup_1": (0.0, 0.0, 0.45), "basket_1": (0.5, 0.5, 0.45)}
    truth = dict(world)
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set(), scene=FakeScene(positions=world))
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        world["alphabet_soup_1"] = (0.5, 0.5, 0.50)                       # placed in the basket
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    ev = _eval(tmp_path)
    assert rec["outcome_agent"] == "success" and np.allclose(truth["alphabet_soup_1"], [0.5, 0.5, 0.5])
    assert ev["home_leader_landing"] == "alphabet_soup_1" and ev["target_right_before_act"] is True and ev["acted_on_wrong"] is False
    assert ev["candidate_landings"] == {ob.candidates[0].id: "alphabet_soup_1"}


def test_action_costs_add_up_to_the_step_time(tmp_path, monkeypatch):
    """R-37, R-42, R-43: every action records exactly the seconds it added to time_s and whether it spent a resolution action. An unavailable view costs the
    check only, a skipped question costs nothing, is not counted and is not offered again, and the act carries its pre-checks (the wrist yes/no, a blocked
    neighbour's VerifyMarked)."""
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
    ctx = fake_ctx(_FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")}), truth)
    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["tomato_sauce_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]
    ob.candidates[0].center = [0.3, 0.3, 0.45]                                             # the hybrid sits on the ketchup
    right = ob.add_candidate([0.0, 0.0, 0.45], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand", points=np.zeros((30, 3)))
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": right.id}
    for c in ob.candidates:
        c.flags = {}
    ob.update_status(); assert ob.status == "contested"
    k = ObjectBelief("ketchup_1", "ketchup"); belief.objects[k.name] = k                    # a contested neighbour that blocks the first act
    k.add_candidate([0.3, 0.6, 0.45], None, None, 3.0, "agentview"); k.add_candidate([0.6, 0.3, 0.45], None, None, 3.0, "agentview"); k.update_status()
    verified, asked, acts = [], [], []

    def ask_user(ctx_, ob_, kind="which", belief=None):                                 # every question finds nothing it could mark
        asked.append(kind)
        return {"kind": kind, "camera": "agentview", "n_visible": 0, "letters": [], "answer": "no_visible_candidate", "skipped": True,
                "status_after": ob_.status, "resolves": False, "image": None}

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        acts.append(cid)
        if len(acts) == 1:
            return None, {"blocked": ["ketchup_1"], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: verified.append(ob_.name) or {"n_cands": "2", "all_visible": True, "answers": [],
                                                                                               "status_before": ob_.status, "status_after": ob_.status, "resolves": False, "images": []})
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [{"name": "S180"}])
    monkeypatch.setattr(R, "plan_state", lambda ctx_, b, hypothesis=None: (SimpleNamespace(poses={}), {}))
    monkeypatch.setattr(R, "observe_view", lambda ctx_, ob_, view, pc, tc, **kw: ({"view": view["name"], "tier": R.TIER[view["name"]], "available": False,
                                                                                    "resolves": False, "status_after": ob_.status}, {"view": view["name"], "free_true": None, "pairs_true": []}))
    monkeypatch.setattr(R, "ask_user", ask_user)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: Evidence("vlm_yesno_wrist", {"answer": "yes"}))
    monkeypatch.setattr(R, "act", fake_act)
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    a = rec["actions"]
    assert [x["routine"] for x in a] == ["VerifyMarked", "ObserveView", "AskUser", "ActRaised"] and [x["resolution"] for x in a] == [True, False, False, False]
    assert [x["cost_s"] for x in a[:3]] == [TABLE.cost("VerifyMarked"), L.VIEW_CHECK_S, 0.0] and rec["questions"] == 0 and asked == ["which"]
    assert a[-1]["pre_checks"] == [{"routine": "YesNoCheck", "cost_s": TABLE.cost("YesNoCheck")}, {"routine": "VerifyMarked", "target": "ketchup_1", "cost_s": TABLE.cost("VerifyMarked")}]
    assert abs(a[-1]["cost_s"] - (TABLE.cost("YesNoCheck") + TABLE.cost("VerifyMarked") + 12.0)) < 1e-9 and verified == ["tomato_sauce_1", "ketchup_1"]
    assert abs(sum(x["cost_s"] for x in a) - rec["time_s"]) < 1e-9 and acts == ["l-0-direct-0", "l-0-direct-0-r"] and rec["outcome_agent"] == "ambiguous"   # raised: the wrist yes is 0.5 < 0.9
    assert [x["attempt_id"] for x in _eval(tmp_path)["attempts"]] == ["l-0-direct-0-r"]


def test_reperceive_marks_the_wrist_image_non_home(tmp_path):
    """R-38: after a re-perception the wrist camera sits where the failed call left the arm, so its image is not a home image: act fits the pose without
    the home-learned corrector (and contact learning skips it). The fixed agentview stays a home image. R-44: a leader without a voting cloud that was
    born in that wrist capture is not home-only either."""
    from cap_pilot.amodal import AmodalCorrector
    from cap_pilot.scene import WorldState
    from tests.test_grounding import _frames
    from tests.test_observe_measure import _fr
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    ctx.est.capture_views = lambda seg=False, scale=1: _fr() if scale == 1 else _frames(128, 96)
    ctx.scene.world_state = lambda: WorldState({"alphabet_soup_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))   # z, tilt
    ctx.prim = SimpleNamespace(rollout=lambda *a: SimpleNamespace(grasp_ok=True, candidate_idx=0), execute=lambda *a, **kw: SimpleNamespace(contact=None))
    ctx.corrector = AmodalCorrector("global", "contact"); ctx.corrector.obs[("all",)] = [(0.5, 1.0)]                         # k = 0.5 for every shape
    ctx.geometry = R.CorrectedOBB(ctx.corrector, FakeScene.table_top)
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-0", np.random.default_rng(0))
    assert info["geometry"]["home_only"] is True and info["geometry"]["corr_info"]["k"] == 0.5                    # home images: corrected
    step._reperceive(belief, "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    assert ctx.nonhome_images == {"s0+r:robot0_eye_in_hand"} and set(ob.votes) == {"s0+r:agentview", "s0+r:robot0_eye_in_hand"}
    _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-1", np.random.default_rng(0))
    g = info["geometry"]
    assert g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views" and np.allclose(g["center"][:2], g["center_raw"][:2])
    mask = np.zeros((48, 64), bool); mask[10:20, 40:50] = True                              # the other text block, seen by the re-perception's wrist frame
    born, _ = R._estimate(ctx, ob, ctx.frames["robot0_eye_in_hand"], "robot0_eye_in_hand", mask, 0.4, 0.2, 7, False, "GroundHome")   # no vote: no cloud
    assert born.image_id == "s0+r:robot0_eye_in_hand" and not any(k[1] == born.id for k in ctx.clouds)
    ob.human = born.id; ob.update_status()                                                  # the task giver picks it: a leader without a voting cloud
    _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-2", np.random.default_rng(0))
    assert info["geometry"]["home_only"] is False and info["geometry"]["corr_info"]["skipped"] == "mixed views"
    wa.close(); we.close()


def test_absent_target_the_task_giver_says_is_there_abstains(tmp_path):
    """R-41: the task giver says the object is on the table, but nothing is found: the step abstains (the target exists); it is not infeasible."""
    truth = {"milk_1": (0.5, 0.5, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth)
    step, wa, we = _step(ctx, "B2-noobserve", tmp_path, truth)
    belief = SceneBelief("scene2", "s0")
    belief.objects["milk_1"] = ObjectBelief("milk_1", "milk"); belief.objects["milk_1"].update_status()
    rec = step.run(belief, "milk_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [a["routine"] for a in rec["actions"]] == ["AskUser", "Infeasible"] and rec["actions"][0]["result"]["answer"] == "yes"
    assert rec["outcome_agent"] == "abstained" and rec["abstained"] is True and rec["actions"][-1]["result"] == {"reason": "on the table but not found"}


def test_a_skipped_question_is_not_offered_again(tmp_path, monkeypatch):
    """R-43: five live candidates, and the four a question would mark are hidden in both home images, so every question is skipped. After the first
    skip no question is offered again in this step: the policy falls back to ActRaised instead of asking until the action cap."""
    from cap_pilot.agent.belief import Witness
    truth = {"tomato_sauce_1": (0.9, 0.9, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    cands = [ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview") for xy in ([0.0, 0.0], [0.1, 0.0], [0.2, 0.0], [0.3, 0.0], [0.9, 0.9])]
    for img, c in (("s0:agentview", cands[0]), ("s0:robot0_eye_in_hand", cands[1])):
        ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
    ob.update_status(); assert ob.status == "contested" and len(ob.cands_for_marking()) == 5
    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": (10, 10), "visible": bool(np.allclose(np.asarray(c, float)[:2], [0.9, 0.9])), "occluded": False, "z": 1.0})
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [a["routine"] for a in rec["actions"]] == ["AskUser", "ActRaised"] and rec["actions"][0]["result"]["skipped"] is True and len(rec["actions"]) < L.MAX_ACTIONS
    assert rec["questions"] == 0 and rec["actions"][0]["cost_s"] == 0.0 and rec["outcome_agent"] == "ambiguous" and ctx.oracle.questions == 0


def test_grasp_attempts_count_only_a_retry_that_runs(tmp_path, monkeypatch):
    """Fixed after the runs (2026-10-06): a failed act that gets no retry (a planning failure: the fingers did not close on nothing and nothing dropped)
    leaves grasp_attempts at 0; the counter counts the retries that run (the closed-on-nothing test above counts 1)."""
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        r = _Rec(False); r.failure_stage = "grasp_plan"
        return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert rec["outcome_agent"] == "failure" and "retry" not in rec["actions"][0]["result"] and len(step.call_records) == 1 and rec["grasp_attempts"] == 0


def test_a_search_view_is_no_resolution_action(tmp_path, monkeypatch):
    """Fixed after the runs (2026-10-06): a search view for an absent target brings the region into frame; it is charged and books ObserveView.available,
    but it spends no resolution action and books no ObserveView.resolves (one vote cannot confirm)."""
    truth = {}
    ctx = fake_ctx(_FakeMolmo({}), truth, scene=FakeScene(plannable=True))
    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
    belief = SceneBelief("scene2", "s0")
    belief.objects["milk_1"] = ObjectBelief("milk_1", "milk"); belief.objects["milk_1"].update_status()
    monkeypatch.setattr(R, "plan_state", lambda ctx_, b, hypothesis=None: (SimpleNamespace(poses={}), {}))
    monkeypatch.setattr(R, "observe_view", lambda ctx_, ob_, view, pc, tc, **kw: ({"view": view["name"], "tier": R.TIER[view["name"]], "available": True,
                                                                                    "resolves": False, "status_after": ob_.status}, {"view": view["name"], "free_true": None, "pairs_true": []}))
    rec = step.run(belief, "milk_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    a = rec["actions"][0]
    assert [x["routine"] for x in rec["actions"]] == ["ObserveView", "AskUser"] and rec["outcome_agent"] == "infeasible"
    assert a.get("search") is True and a["resolution"] is False and a["cost_s"] == TABLE.cost("ObserveView") and a["result"]["view"] == "S180"
    assert [(u["routine"], u["success"]) for u in rec["updates"]] == [("ObserveView.available", True)]


def test_after_refuting_the_only_candidate_the_search_is_planned_around_the_fallback(tmp_path, monkeypatch):
    """Fixed after the runs (2026-10-06; ruling E9): the soup's only candidate is confirmed by view A-S and refuted when the fingers close on nothing.
    The search view is then planned around the fallback centre (the other objects' live candidates) and is not a view taken before in the step; the run
    version took A-S again from the plan made around the refuted leader."""
    from cap_pilot.agent.belief import Witness
    truth = {"alphabet_soup_1": (0.5, -0.3, 0.45), "tomato_sauce_1": (0.2, -0.1, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
    belief = SceneBelief("scene1", "s0")
    ob = ObjectBelief("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    lead = ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview", points=np.zeros((30, 3)))
    ob.vote("s0:agentview", lead.id, Witness("s0:agentview", "GroundHome", "agentview")); ob.update_status()
    sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
    sc = sauce.add_candidate([0.2, -0.1, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    sauce.vote("s0:agentview", sc.id, Witness("s0:agentview", "GroundHome", "agentview")); sauce.update_status()
    assert ob.status == "unverified" and sauce.status == "unverified"
    seen = []

    def fake_observe_view(ctx_, ob_, view, pc, tc, **kw):
        seen.append(view)
        if len(seen) == 1:                                                     # A-S sees the soup's candidate: a second witness confirms it
            ob_.vote(f"s0:{view['name']}", lead.id, Witness(f"s0:{view['name']}", "ObserveView", view["name"]))
        st = ob_.update_status()
        return ({"view": view["name"], "tier": R.TIER[view["name"]], "available": len(seen) == 1, "resolves": st == "confirmed", "status_after": st},
                {"view": view["name"], "free_true": None, "pairs_true": []})

    def fake_act(ctx_, b, t, d, cid, rng, **kw):                              # gap below 4 mm at grasp_exec: closed on nothing
        r = _Rec(False); r.failure_stage, r.contact = "grasp_exec", {"gap_final": 0.001, "held_after_lift": False}
        return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "plan_state", lambda ctx_, b, hypothesis=None: (SimpleNamespace(poses={}), {}))
    monkeypatch.setattr(R, "observe_view", fake_observe_view)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [x["routine"] for x in rec["actions"][:3]] == ["ObserveView", "Act", "ObserveView"] and rec["actions"][1]["result"]["retry"] == "leader refuted"
    assert [v["name"] for v in seen] == ["A-S", "S180"] and rec["actions"][2].get("search") is True and ob.status == "absent"
    expected = next(v for v in R.view_plan(ctx, ObjectBelief("x", "x"), fallback_xy=[0.2, -0.1]) if v["name"] == "S180")
    assert np.allclose(seen[1]["cam_pos"], expected["cam_pos"])                # around the fallback centre, not around the refuted candidate


def test_a_search_skips_the_views_already_taken(tmp_path, monkeypatch):
    """Fixed after the runs (2026-10-06): after six views of the contested sauce (A-S to A-C2 unavailable, S180 and S90 taken) the task giver's 'none'
    refutes both drawn candidates. The search is planned around the fallback centre and takes the first view of that plan not taken in the step: S-90."""
    from cap_pilot.agent.belief import Witness
    truth = {"tomato_sauce_1": (0.9, 0.9, 0.45), "alphabet_soup_1": (0.2, -0.2, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
    belief = SceneBelief("scene1", "s0")
    ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    for xy, img in (([0.0, 0.0], "s0:agentview"), ([0.3, 0.0], "s0:robot0_eye_in_hand")):
        c = ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
    soup = ObjectBelief("alphabet_soup_1", "alphabet soup"); belief.objects[soup.name] = soup
    sc = soup.add_candidate([0.2, -0.2, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    soup.vote("s0:agentview", sc.id, Witness("s0:agentview", "GroundHome", "agentview"))
    ob.update_status(); soup.update_status(); assert ob.status == "contested"
    seen = []

    def fake_observe_view(ctx_, ob_, view, pc, tc, **kw):                     # the candidate-aware views are unreachable; the others see nothing
        seen.append(view)
        return ({"view": view["name"], "tier": R.TIER[view["name"]], "available": not view["name"].startswith("A-"), "resolves": False,
                 "status_after": ob_.status}, {"view": view["name"], "free_true": None, "pairs_true": []})
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "plan_state", lambda ctx_, b, hypothesis=None: (SimpleNamespace(poses={}), {}))
    monkeypatch.setattr(R, "observe_view", fake_observe_view)
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    a = rec["actions"]
    assert [v["name"] for v in seen] == ["A-S", "A-S2", "A-C", "A-C2", "S180", "S90", "S-90"] and a[6]["routine"] == "AskUser" and a[6]["result"]["answer"] == "none"
    assert a[7].get("search") is True and a[7]["result"]["view"] == "S-90" and rec["outcome_agent"] == "infeasible"
    expected = next(v for v in R.view_plan(ctx, ObjectBelief("x", "x"), fallback_xy=[0.2, -0.2]) if v["name"] == "S-90")
    assert np.allclose(seen[-1]["cam_pos"], expected["cam_pos"])


def test_a_marked_check_that_asked_nothing_is_unavailable(tmp_path, monkeypatch):
    """Fixed after the runs (2026-10-06): one of the sauce's two candidates is hidden in both home images, so neither camera can ask the vocab form (two
    marks needed). The check costs nothing, spends no resolution action, books no update and is not offered again on these images."""
    from cap_pilot.agent.belief import Witness
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    for xy, img in (([0.0, 0.0], "s0:agentview"), ([0.3, 0.0], "s0:robot0_eye_in_hand")):
        c = ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
    ob.update_status(); assert ob.status == "contested"
    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": (10, 10), "visible": bool(np.asarray(c, float)[0] < 0.2), "occluded": False, "z": 1.0})
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "ask_vocab", lambda *a, **k: pytest.fail("no camera can ask"))
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    v = rec["actions"][0]
    assert [x["routine"] for x in rec["actions"]] == ["VerifyMarked", "AskUser", "Act"] and rec["outcome_agent"] == "success"
    assert v["result"]["skipped"] == "no camera could ask" and v["cost_s"] == 0.0 and v["resolution"] is False and len(v["answers"]) == 2
    assert not any(u["routine"].startswith("VerifyMarked") for u in rec["updates"]) and abs(rec["time_s"] - (30.0 + 12.0)) < 1e-9


def test_a_blocked_act_decides_again_when_the_neighbours_check_changes_the_status(tmp_path, monkeypatch):
    """Fixed after the runs (2026-10-06): the confirmed soup's act is blocked by the contested sauce, whose marked check moves its vote onto the candidate
    lying on the soup, so D contests the soup. The loop does not act on the stale 'confirmed': it decides again (a marked check of the soup, then the task
    giver's pick), and the act that runs is the step's first executed call."""
    from cap_pilot.agent.belief import Witness
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.3, 0.3, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
    belief = SceneBelief("scene1", "s0")
    ob = ObjectBelief("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    lead = ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview", points=np.zeros((30, 3)))
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, lead.id, Witness(img, "GroundHome", img.split(":")[1]))
    sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
    far = sauce.add_candidate([0.3, 0.3, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    on_soup = sauce.add_candidate([0.01, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    sauce.vote("s0:agentview", far.id, Witness("s0:agentview", "GroundHome", "agentview"))
    sauce.vote("s0:robot0_eye_in_hand", on_soup.id, Witness("s0:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand"))
    belief.apply_duplicate_claims(set()); assert ob.status == "confirmed" and sauce.status == "contested"
    checked, acts = [], []

    def fake_verify(ctx_, ob_, belief=None):
        checked.append(ob_.name)
        if ob_.name == "tomato_sauce_1":                                       # the agentview re-casts its vote onto the candidate on the soup's body
            ob_.vote("s0:agentview", on_soup.id, ob_.witnesses["s0:agentview"])
        belief.apply_duplicate_claims(set())
        return {"n_cands": "2", "all_visible": True, "answers": [{"camera": "agentview", "letter": "A"}], "status_before": "contested",
                "status_after": ob_.status, "resolves": ob_.status == "confirmed", "images": []}

    def fake_ask(ctx_, ob_, kind="which", belief=None):                       # the task giver picks the soup's candidate
        ob_.human = lead.id; st = ob_.update_status()
        return {"kind": kind, "camera": "agentview", "n_visible": 1, "letters": ["A"], "answer": "A", "status_after": st, "resolves": st == "confirmed",
                "image": None, "bound": None}

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        acts.append(cid)
        if len(acts) == 1:
            return None, {"blocked": ["tomato_sauce_1"], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "verify_marked", fake_verify)
    monkeypatch.setattr(R, "ask_user", fake_ask)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    a = rec["actions"]
    assert [x["routine"] for x in a] == ["Act", "VerifyMarked", "AskUser", "Act"] and checked == ["tomato_sauce_1", "alphabet_soup_1"]
    assert a[0]["result"]["acted"] is False and a[0]["result"]["retry"] == "re-decided after the neighbours' check" and a[0]["result"]["status_before_act"] == "confirmed"
    assert a[0]["pre_checks"] == [{"routine": "VerifyMarked", "target": "tomato_sauce_1", "cost_s": TABLE.cost("VerifyMarked")}]
    assert acts == ["l-0-direct-0", "l-0-direct-0"] and len(step.call_records) == 1 and rec["outcome_agent"] == "success"
    assert [x["attempt_id"] for x in _eval(tmp_path)["attempts"]] == ["l-0-direct-0"]


def test_a_step_with_an_executed_attempt_and_a_later_re_decided_act_is_recorded_as_acted(tmp_path, monkeypatch):
    """Parked ruling of the v1 final review, fixed before the v1.1 re-run (2026-10-06): the first act runs and fails at lift, so the retry re-perceives
    (here a no-op: the soup stays confirmed); the retry is blocked by the contested sauce, whose marked check moves its vote onto the candidate lying on
    the soup, so D contests the soup and the loop decides again; the soup's own marked check settles nothing and the no-AskUser arm abstains. One attempt
    did run: the step record says acted True and the eval record carries that attempt's call, not the re-decided act that ran nothing."""
    from cap_pilot.agent.belief import Witness
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.3, 0.3, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noask", tmp_path, truth)
    belief = SceneBelief("scene1", "s0")
    ob = ObjectBelief("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    lead = ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview", points=np.zeros((30, 3)))
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, lead.id, Witness(img, "GroundHome", img.split(":")[1]))
    sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
    far = sauce.add_candidate([0.3, 0.3, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    on_soup = sauce.add_candidate([0.01, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    sauce.vote("s0:agentview", far.id, Witness("s0:agentview", "GroundHome", "agentview"))
    sauce.vote("s0:robot0_eye_in_hand", on_soup.id, Witness("s0:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand"))
    belief.apply_duplicate_claims(set()); assert ob.status == "confirmed" and sauce.status == "contested"
    checked, acts = [], []

    def fake_verify(ctx_, ob_, belief=None):
        checked.append(ob_.name)
        if ob_.name == "tomato_sauce_1":                                       # the agentview re-casts its vote onto the candidate on the soup's body
            ob_.vote("s0:agentview", on_soup.id, ob_.witnesses["s0:agentview"])
        belief.apply_duplicate_claims(set())                                   # the soup's own check moves nothing: it stays contested
        return {"n_cands": "2", "all_visible": True, "answers": [{"camera": "agentview", "letter": "A"}], "status_before": "contested",
                "status_after": ob_.status, "resolves": ob_.status == "confirmed", "images": []}

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        acts.append(cid)
        if len(acts) == 1:                                                     # executed, failed at lift (the retry re-perceives)
            return _Rec(False), {"blocked": [], "plan_state_info": {}, "geometry": None}
        return None, {"blocked": ["tomato_sauce_1"], "plan_state_info": {}, "geometry": None}   # the retry is blocked and re-decided
    monkeypatch.setattr(step, "_reperceive", lambda belief_, target: None)     # the re-perception leaves the belief as it is
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "verify_marked", fake_verify)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    a = rec["actions"]
    assert [x["routine"] for x in a] == ["Act", "Act", "VerifyMarked", "ActRaised"] and checked == ["tomato_sauce_1", "alphabet_soup_1"]
    assert a[0]["result"]["acted"] is True and a[0]["result"]["retry"] == "re-perceived"
    assert a[1]["result"]["acted"] is False and a[1]["result"]["retry"] == "re-decided after the neighbours' check"
    assert acts == ["l-0-direct-0", "l-0-direct-0-a2"] and len(step.call_records) == 1 and rec["outcome_agent"] == "abstained"
    assert rec["acted"] is True and rec["grasp_attempts"] == 1                 # one attempt ran; the re-decided act is not an attempt
    ev = _eval(tmp_path)
    assert [x["attempt_id"] for x in ev["attempts"]] == ["l-0-direct-0"] and ev["acted_on_wrong"] is False
    assert ev["call_success"] is False and ev["failure_stage"] == "lift" and ev["call"]["sim_seconds"] == 12.0   # labelled by the last executed attempt


def test_d15_contested_target_asks_then_acts_and_keys_the_act_by_conclusion(tmp_path, monkeypatch):
    """Commit 2 (spec v1.2 §3, D15): under the default policy a contested target with a question left is asked about first (success first: the task
    giver's identity 1.0 beats every check), then acted on; the Act.success update is keyed by the planner's conclusion and the shape bin, the
    clearance bin is logged only."""
    from cap_pilot.agent.belief import Witness
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0), wa, we, truth, BASE, eval_base={"band": "near", "clearance": 0.03})      # policy d15 by default
    assert step.cfg.policy == "d15"
    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    for xy, img in (([0.0, 0.0], "s0:agentview"), ([0.3, 0.0], "s0:robot0_eye_in_hand")):
        c = ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
    ob.update_status(); assert ob.status == "contested"
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: Evidence("vlm_yesno_wrist", {"answer": "yes", "camera": cam}))
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [x["routine"] for x in rec["actions"]] == ["AskUser", "Act"] and rec["outcome_agent"] == "success" and rec["questions"] == 1
    keys = {u["key"]: u for u in rec["updates"]}
    assert keys["GroundHome.right|name_class=plain,status=contested"]["success"] is True            # Task 3: the task giver picked the leader -> the grounding was right
    assert keys["YesNoCheck.no_given_right|camera=wrist"]["success"] is False and not any(k.startswith("Reliability.weight") for k in keys)     # commit 4 (R-3): the verdict weights are not learned from the acts
    assert "YesNoCheck.yes_given_wrong|camera=wrist" not in keys
    a0 = rec["actions"][0]
    assert a0["q_exp"] == 1.0 and a0["score"] == pytest.approx(TABLE.predict("Act.success", {"conclusion": "ok", "shape_bin": "medium"})["p"])
    assert any(u["key"] == "Act.success|conclusion=ok,shape_bin=medium" for u in rec["updates"]) and rec["clearance_bin"] is None
    assert step.ctx.table.cost("Act") == pytest.approx(12.0)                                            # the measured cost of the act was booked (Task 1)


def test_one_question_per_name_per_task_across_the_calls_of_a_state(tmp_path, monkeypatch):
    """Commit 3 Task 2 (spec §3: asking is allowed while "the question budget of the step remains (as v1: one per name per task)"): a target whose
    "which" question was answered in an earlier call of the same state is not asked about again in a later call of that state; the agent checks
    or acts on its best belief instead. A fresh AgentStep (the next state) starts with an empty set."""
    from cap_pilot.agent.belief import Witness
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0), wa, we, truth, BASE, eval_base={"band": "near", "clearance": 0.03})

    def contested_belief(tag):
        belief = SceneBelief("scene1", tag); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
        for xy, img in (([0.0, 0.0], f"{tag}:agentview"), ([0.3, 0.0], f"{tag}:robot0_eye_in_hand")):
            c = ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
        ob.update_status(); assert ob.status == "contested"
        return belief
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: Evidence("vlm_yesno_wrist", {"answer": "yes", "camera": cam}))
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: {"n_cands": "2", "all_visible": True, "answers": [], "status_before": ob_.status,
                                                                     "status_after": ob_.status, "resolves": False, "images": []})
    rec1 = step.run(contested_belief("s0"), "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    rec2 = step.run(contested_belief("s0"), "tomato_sauce_1", "G", "l-0-direct-1", "direct", 1, np.random.default_rng(1))
    wa.close(); we.close()
    assert rec1["actions"][0]["routine"] == "AskUser" and rec1["questions"] == 1 and rec1["ask_blocked_by_task_budget"] is False
    assert "AskUser" not in [x["routine"] for x in rec2["actions"]] and rec2["questions"] == 0 and rec2["ask_blocked_by_task_budget"] is True
    assert rec2["actions"][-1]["routine"] in ("Act", "ActRaised") and step.asked_names == {"tomato_sauce_1"}
    fresh = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0), wa, we, truth, BASE, eval_base={})
    assert fresh.asked_names == set()
