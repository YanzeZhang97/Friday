### Task 9: The step loop (`agent/loop.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/loop.py`
- Test: `pilot/tests/test_agent_loop.py`

**Interfaces:**
- Consumes: Tasks 1-8 (Task 1: `SceneBelief.clearance_bin`, `ordered_extent`, `ObjectBelief.leader()` with the task giver's pick first; Task 3: `Knowledge.record_extent(shape_bin, extent)`, `guard_record`, `Store.append_case`; Task 7: `choose_next`, `fixed_order_policy`, `Options`, `Counters`, `Budget`; Task 8: `Context`, `shape_and_correction`, `ground_home`, `clarify_pair`, `view_plan(ctx, ob, fallback_xy)`, `hypotheses`, `HYPOTHESES_CAP`, `plan_state`, `observe_view(ctx, ob, view, plan_ctxs, true_ctx, grasp_target, hypotheses_capped)`, `verify_marked`, `ask_user`, `yes_no_check`, `act(..., call_id, rng, hypotheses_cap, refit)`, `physical_evidence`, `learn_from_contact`, `TIER`, `visible`, `stable_seed`; tests: `tests/_agent_fakes.py`); `cap_pilot.perception.{TextGrounder, best_result, CamGrounding}`, `cap_pilot.grounding.{CamChoice, landing}` (landing: eval only), `cap_pilot.collision.CheckContext`, `cap_pilot.harness.Writer`, `cap_pilot.primitive.{G_BASKET, P_REGION}`.
- Produces:
  - `ARMS = ("B0", "B1", "B2", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive")`; `step_config(arm: str, ask_cost: float) -> StepConfig`.
  - `StepConfig(arm, oneshot: bool, grounding: str ("text" | "hybrid"), policy: str ("ev" | "fixed"), ask_allowed, observe_allowed, verify_allowed, proactive, learn, abstain_without_ask: bool, ask_cost: float, budget: Budget)`.
  - `TextAsHybrid(sam3)` adapter with `ground_camera(fr, fh, prompt, cam) -> CamChoice` (text top instance; `used="text"`), `.molmo = None`.
  - `oneshot_estimate(ctx, grounder, belief, names) -> dict` (B0 / B1: the pilot's multi-view merged estimate plus corrector into one candidate, extent `ordered_extent(e.extent, e.R)`, and `pose` per object; `act` uses that pose as it is, `refit=False`).
  - `AgentStep(ctx, cfg_step, writer_agent, writer_eval, truth_xy: dict, base: dict, store=None, eval_base: dict | None = None)` (`.call_records`: every executed CallRecord of the last `run`, in attempt order) (one per state; `truth_xy` is the dict the driver refreshes in place; `eval_base` holds the layout's labels and enters the eval record only) with `prepare_state(belief, working: list, target: str) -> dict` (grounding plus the proactive clarification; its entries join the state's `proactive_log`) and `run(belief, target, dest, call_id, plan, call_index, rng) -> dict` (one step: the agent record, also written; the eval record written to the sidecar). The search centre for an absent target is the mean of the other objects' candidate centres (`view_plan`'s `fallback_xy`); a view's availability is checked under the leaders and every `hypotheses` alternative; `act` gets `refit = not cfg.oneshot`.
  - Agent record keys: `{**base, plan, call_index, call_id, target, dest, arm, status_home, n_cands_home, actions: [...], proactive: [...] (this state's clarifications, each with its `id` and `tag`), acted, raised, abstained, verdict, outcome_agent (success | failure | ambiguous | abstained | infeasible), time_s, questions, updates: [...], blocked: [...], geometry, clearance_bin, status_final, grasp_attempts, shape_prior}` (no CallRecord fields, no layout labels). The Act.success key is `{shape_bin, clearance_bin}` with `clearance_bin = belief.clearance_bin(target)` at the decision. Eval keys: `{**base, **eval_base, plan, call_index, call_id, target, arm, home_leader_landing, target_right_before_act, acted_on_wrong, candidate_landings, attempts: [{attempt_id, leader_landing, candidate_landings}], resolution_landings: [{routine, landing_after}], free_true_views, oracle_log, call_success, native_success, failure_stage, outcome_agent, call: {failure_stage, sim_seconds, version}}`.

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_loop.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `loop.py`**

```python
"""One task step of the agent (spec Sections 4 and 6): perceive, doubt, decide, execute, verify, update; the arms B0 / B1 (one-shot) and the ablations.
One step is one call of a plan branch; a plan branch of a state is one episode with its own budget (spec 4.4, amended at pre-flight). The agent record
and the eval record (truth: landings, the executor's CallRecord fields, the layout's labels) are written to separate files; the agent record passes the
name guard. Declared assumption: the executor's stage checks (held after lift, placed) stand in for the robot's own outcome sensing (spec Section 11)."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from cap_pilot.perception import TextGrounder, best_result, CamGrounding
from cap_pilot.grounding import CamChoice, landing
from cap_pilot.collision import CheckContext
from cap_pilot.observe_measure import HOME_CAMS
from cap_pilot.primitive import G_BASKET, P_REGION
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Witness, ordered_extent
from cap_pilot.agent.decide import Budget, Counters, Options, choose_next, fixed_order_policy
from cap_pilot.agent.persist import guard_record
from cap_pilot.agent.verify import Evidence, verdict_from

ARMS = ("B0", "B1", "B2", "B2-noask", "B2-noobserve", "B2-noverify", "B2-fixed", "B2-frozen", "B2-noproactive")
MAX_ACTIONS = 16                                                   # 11 views + VerifyMarked + AskUser + Act + a grasp retry (the fixed-order ablation needs them all)
VIEW_CHECK_S = 0.5                                                 # the render-and-check part of the ObserveView cost (spec 5: move 3.0 + check 0.5); a view found unavailable costs only this
DESTS = {"G": G_BASKET, "P": P_REGION}


@dataclass
class StepConfig:
    arm: str
    oneshot: bool
    grounding: str
    policy: str
    ask_allowed: bool
    observe_allowed: bool
    verify_allowed: bool
    proactive: bool
    learn: bool
    abstain_without_ask: bool
    ask_cost: float
    budget: Budget


def step_config(arm: str, ask_cost: float) -> StepConfig:
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm}; one of {ARMS}")
    c = StepConfig(arm, oneshot=arm in ("B0", "B1"), grounding=("text" if arm == "B0" else "hybrid"), policy=("fixed" if arm == "B2-fixed" else "ev"),
                   ask_allowed=arm != "B2-noask", observe_allowed=arm != "B2-noobserve", verify_allowed=arm != "B2-noverify", proactive=arm not in ("B0", "B1", "B2-noproactive"),
                   learn=arm != "B2-frozen", abstain_without_ask=arm == "B2-noask", ask_cost=ask_cost, budget=Budget())
    return c


class TextAsHybrid:
    """B0's grounding behind the hybrid's `ground_camera` interface: the top-scored text instance, no Molmo."""

    def __init__(self, sam3):
        self.sam3, self.molmo, self.scale = sam3, None, 2

    def ground_camera(self, fr, src, prompt: str, cam: str) -> CamChoice:
        text = sorted(self.sam3.segment(fr.rgb, prompt, cam=cam), key=lambda r: -float(r["score"]))
        mask, score, gap = best_result(text)
        info = CamGrounding(used="text", rule="instance", n_instances=len(text), instance_index=(0 if text else None), flag=None)
        return CamChoice(mask=mask, score=score, gap=gap, info=info, text=text, point_results=None)

    def masks(self, frames: dict, prompt: str, frames_hi=None):
        return TextGrounder(self.sam3).masks(frames, prompt, None)


def oneshot_estimate(ctx: R.Context, grounder, belief: SceneBelief, names: list) -> dict:
    """B0 / B1: the pilot's one-shot multi-view estimate (merge rule, corrector) as one candidate with two home votes and a pose; no doubt handling.
    `routines.act` uses this pose as it is when the loop passes refit=False (the one-shot arms)."""
    out = {}
    for name in names:
        ob = belief.objects.setdefault(name, ObjectBelief(name, ctx.cfg.prompts[name]))
        masks = grounder.masks(ctx.frames, ob.prompt, ctx.frames_hi if getattr(grounder, "scale", 1) > 1 else None)
        ctx.est.rng = np.random.default_rng(R.stable_seed(ctx.tag, name, "oneshot"))
        e = ctx.est.estimate_from_masks(ctx.frames, name, masks, "multiview")
        if e.failed or e.center is None:
            ob.update_status(); out[name] = {"failed": True, "reason": e.reason}; continue
        cam = "robot0_eye_in_hand" if e.merge_mode == "wrist" else "agentview"
        f, cxy, info = R.shape_and_correction(ctx.corrector, e.points, e.center, ctx.frames[cam].t, cam, ctx.scene.table_top)
        cand = ob.add_candidate(e.center, (None if e.extent is None else ordered_extent(e.extent, e.R)), e.yaw, f.hd, cam, points=e.points)
        for c in HOME_CAMS:
            ob.vote(f"{ctx.tag}:{c}", cand.id, Witness(f"{ctx.tag}:{c}", "OneShot", c))
        ob.pose = {"center": [float(cxy[0]), float(cxy[1]), float(e.center[2])], "yaw": (None if e.yaw is None else float(e.yaw)), "candidate": cand.id}
        ob.update_status()
        out[name] = {"failed": False, "merge_mode": e.merge_mode, "status": ob.status, "corr_info": info}
    return out


class AgentStep:
    """The steps of one state. `truth_xy` is read at each landing (the driver refreshes the dict in place after every call); `base` goes into both records,
    `eval_base` (the layout's labels: band, clearance) into the eval record only. The proactive log holds the clarifications asked in this state."""

    def __init__(self, ctx: R.Context, cfg: StepConfig, writer_agent, writer_eval, truth_xy: dict, base: dict, store=None, eval_base: dict | None = None):
        self.ctx, self.cfg, self.wa, self.we, self.truth, self.base, self.store = ctx, cfg, writer_agent, writer_eval, truth_xy, dict(base), store
        self.eval_base = dict(eval_base or {})
        self.proactive_log = []
        self._target, self._views, self._eval_views = None, None, []

    # ----------------------------------------------------------------- perception
    def prepare_state(self, belief: SceneBelief, working: list, target: str) -> dict:
        ctx = self.ctx
        if self.cfg.oneshot:
            grounder = TextAsHybrid(ctx.hybrid.sam3) if self.cfg.grounding == "text" else ctx.hybrid
            return {"oneshot": oneshot_estimate(ctx, grounder, belief, working)}
        names = list(working)
        pairs_here = []
        if self.cfg.proactive:
            prompts = set(ctx.cfg.prompts.values())
            for a, b in sorted(ctx.pairs):
                if a in prompts and b in prompts and ctx.knowledge.pair_key(a, b) not in ctx.knowledge.clarified:
                    pairs_here.append((a, b))
                    for p in (a, b):
                        n = next(n for n, pr in ctx.cfg.prompts.items() if pr == p)
                        if n not in names:
                            names.append(n)
        rec = {"grounding": R.ground_home(ctx, belief, names, target), "proactive": []}
        for a, b in pairs_here:
            rec["proactive"].append(R.clarify_pair(ctx, belief, a, b))
        self.proactive_log.extend(rec["proactive"])
        return rec

    # ----------------------------------------------------------------- helpers
    def _fallback_xy(self, belief: SceneBelief, ob: ObjectBelief):
        """The search centre for an object without candidates: the mean of the other objects' live candidate centres (None if there are none)."""
        pts = [c.center[:2] for n, o in belief.objects.items() if n != ob.name for c in o.cands_for_marking()]
        return None if not pts else [float(v) for v in np.mean(np.asarray(pts, float), axis=0)]

    def _view_plan(self, belief: SceneBelief, ob: ObjectBelief) -> list:
        if self._views is None:
            self._views = R.view_plan(self.ctx, ob, fallback_xy=self._fallback_xy(belief, ob))
        return self._views

    def _options(self, belief: SceneBelief, ob: ObjectBelief, counters: Counters, ask_blocked: bool = False) -> Options:
        views = []
        if self.cfg.observe_allowed:
            views = [(v["name"], R.TIER[v["name"]], v["name"] not in counters.views_taken) for v in self._view_plan(belief, ob)]   # offered = not yet taken; availability is found at the view's IK check (spec 4.4 as amended)
        vis = [R.visible(self.ctx.frames_hi[c], cand.center)["visible"] for c in HOME_CAMS for cand in ob.cands_for_marking()]
        return Options(views=views, all_visible=bool(vis) and all(vis), ask_allowed=self.cfg.ask_allowed and not ask_blocked, ask_visible=any(vis))   # R-43

    def _reperceive(self, belief: SceneBelief, target: str) -> None:
        """After a dropped object: fresh home frames and one more grounding of the target. The old images no longer describe the scene, so their votes and
        witnesses for the target are dropped (its candidates stay, unsupported) and the new image ids vote afresh (R-30); the old frames are kept alive in
        ctx.keep because the perception cache keys on the frame array's identity (R-31). The wrist camera is captured where the failed call left the arm,
        not at its home pose, so its image is filed in ctx.nonhome_images: act neither applies the home-learned corrector to its cloud nor feeds contact
        learning from it; the agentview is a fixed camera and stays a home image (R-38). The views are planned again around the new leader (R-40)."""
        ctx = self.ctx
        ctx.keep.extend([ctx.frames, ctx.frames_hi])
        ctx.frames, ctx.frames_hi = ctx.est.capture_views(seg=False), ctx.est.capture_views(seg=False, scale=2)
        ctx.tag = ctx.tag + "+r"
        ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")
        ob = belief.objects[target]
        ob.human = None                                              # a pick names a position that no longer holds; the identity knowledge survives in the binding (R-35)
        ob.votes.clear(); ob.witnesses.clear(); ob.update_status()
        R.ground_home(ctx, belief, [target], target)
        self._views = None

    def _observe(self, belief: SceneBelief, ob: ObjectBelief, params: dict) -> dict:
        """One view (spec 3.5): available only if the IK solution is free with the leaders and under every alternative of the contested neighbours."""
        views = self._view_plan(belief, ob)
        view = next((v for v in views if v["name"] == params.get("view")), views[0] if (params.get("search") and views) else None)
        if view is None:
            return {"view": None, "available": False, "resolves": False, "tier": None}
        hyps, capped = R.hypotheses(belief, ob.name, R.HYPOTHESES_CAP)
        plan_ctxs = [CheckContext(poses=R.plan_state(self.ctx, belief)[0].poses)] + [CheckContext(poses=R.plan_state(self.ctx, belief, hypothesis=h)[0].poses) for h in hyps]
        rec, ev = R.observe_view(self.ctx, ob, view, plan_ctxs, CheckContext(poses=self.ctx.scene.world_state().poses), grasp_target=True, hypotheses_capped=capped, belief=belief)
        self._eval_views.append(ev)
        return rec

    def _landing(self, cand) -> str:
        return "<none>" if cand is None else landing(np.asarray(cand.center, float)[:2], self.truth, self._target)

    def _refresh_truth(self) -> None:
        """The eval side of the loop: after an executed call the true positions may have changed (a drop), and the task giver and the landings read
        this dict (R-32). The driver refreshes it again after the step."""
        poses = self.ctx.scene.world_state().poses
        self.truth.clear(); self.truth.update({n: p[0] for n, p in poses.items() if n in self.ctx.cfg.movable})

    # ----------------------------------------------------------------- one step
    def run(self, belief: SceneBelief, target: str, dest: str, call_id: str, plan: str, call_index: int, rng) -> dict:
        ctx, cfg, table = self.ctx, self.cfg, self.ctx.table
        self._target, self._views, self._eval_views = target, None, []
        self.call_records = []                                                     # every executed attempt of this step, for the driver's calls.eval.jsonl (R-33)
        ob = belief.objects[target]
        counters = Counters()
        if not cfg.verify_allowed:
            counters.verified = True
        confusable = ob.name_class == "confusable_unbound"
        actions, updates, pending, blocked_log = [], [], [], []
        time_s, acted, raised, abstained, infeasible = 0.0, False, False, False, False
        rec_call, info, verdict, evidence, cbin = None, {}, None, [], None
        resolution_landings = []
        home_leader = ob.leader()[0]
        status_home = ob.status
        home_landing, attempts = self._landing(home_leader), []             # eval only: landings are taken before an executed call moves the scene (R-34, R-36)
        on_table_yes = False                                               # the task giver said the absent target is on the table (R-41)
        ask_blocked = False                                                # a question was skipped: no further question in this step (R-43)
        policy = choose_next if cfg.policy == "ev" else fixed_order_policy

        def upd(routine, cond, success, weight):
            if cfg.learn and weight > 0 and not table.read_only:                 # a table from another module version predicts but is never updated (spec 5)
                u = table.update(routine, cond, bool(success), float(weight)); u["routine"] = routine; u["success"] = bool(success); updates.append(u)

        def charge(rec_, seconds):                                          # an action's cost_s is exactly what it added to time_s (R-37)
            nonlocal time_s
            time_s += seconds; rec_["cost_s"] += seconds

        for _ in range(MAX_ACTIONS):                                   # the budgets stop the ev policy long before this; the fixed order may take every view
            if cfg.oneshot:
                action = type("A", (), {"routine": "Act" if ob.leader()[0] is not None else "Infeasible", "to_dict": lambda s: {"routine": s.routine, "target": target}})()
            else:
                action = policy(ob, table, counters, self._options(belief, ob, counters, ask_blocked), cfg.budget, cfg.ask_cost, confusable)
            a_rec = action.to_dict(); actions.append(a_rec)
            a_rec["cost_s"], a_rec["resolution"] = 0.0, False                # charged seconds and whether a resolution action was spent, set below (R-37)
            if action.routine == "Infeasible" or (action.routine == "ActRaised" and cfg.abstain_without_ask):
                missing = action.routine == "Infeasible" and on_table_yes          # the task giver says it is on the table; the agent cannot find it (R-41)
                infeasible = action.routine == "Infeasible" and not missing; abstained = not infeasible
                a_rec["result"] = {"reason": "on the table but not found"} if missing else "stop"; break
            if action.routine == "VerifyMarked":
                res = R.verify_marked(ctx, ob, belief=belief); counters.verified = True
                if res.get("skipped"):                                                   # nothing to mark: no cost, no resolution action, no update
                    a_rec["result"] = res; continue
                counters.resolutions += 1; a_rec["resolution"] = True; charge(a_rec, table.cost("VerifyMarked"))
                cond = {"n_cands": res["n_cands"], "all_visible": res["all_visible"]}
                upd("VerifyMarked.resolves", cond, res["resolves"], 1.0)
                if res["resolves"]:
                    pending.append(("VerifyMarked.right", cond))
                resolution_landings.append({"routine": "VerifyMarked", "landing_after": self._landing(ob.leader()[0])})
                a_rec["result"] = {k: v for k, v in res.items() if k != "answers"}; a_rec["answers"] = res["answers"]; continue
            if action.routine == "ObserveView":
                res = self._observe(belief, ob, action.params)
                if action.params.get("search"):
                    counters.searched = True
                if res.get("view"):
                    counters.views_taken.append(res["view"])
                charge(a_rec, table.cost("ObserveView") if res.get("available") else VIEW_CHECK_S)   # an unavailable view: the IK check only, no move, no resolution action
                if res.get("tier"):
                    upd("ObserveView.available", {"tier": res["tier"]}, res["available"], 1.0)
                if res.get("available"):
                    counters.resolutions += 1; a_rec["resolution"] = True
                    upd("ObserveView.resolves", {"tier": res["tier"]}, res["resolves"], 1.0)
                    if res["resolves"]:
                        pending.append(("ObserveView.right", {"tier": res["tier"]}))
                    resolution_landings.append({"routine": f"ObserveView:{res['view']}", "landing_after": self._landing(ob.leader()[0])})
                a_rec["result"] = res; continue
            if action.routine == "AskUser":
                res = R.ask_user(ctx, ob, action.params.get("kind", "which"), belief=belief)
                a_rec["result"] = res
                if res.get("skipped"):                                                   # nothing visible to mark: no question asked, no time, no question spent (R-42)
                    ask_blocked = True; continue                                         # and none offered again in this step (R-43)
                counters.questions += 1; charge(a_rec, cfg.ask_cost)
                if res["kind"] == "on_table" and res["answer"] != "yes":
                    infeasible = True; break
                on_table_yes = on_table_yes or res["kind"] == "on_table"                 # a yes: the target exists (R-41)
                if res["resolves"]:
                    resolution_landings.append({"routine": "AskUser", "landing_after": self._landing(ob.leader()[0])})
                continue
            # Act or ActRaised
            raised = action.routine == "ActRaised"
            a_rec["pre_checks"] = []                                                    # the wrist yes/no and the blocked neighbours' VerifyMarked runs (R-37)
            pre = None if cfg.oneshot else R.yes_no_check(ctx, ob, "robot0_eye_in_hand")
            if pre is not None:
                evidence.append(pre); charge(a_rec, table.cost("YesNoCheck")); a_rec["pre_checks"].append({"routine": "YesNoCheck", "cost_s": table.cost("YesNoCheck")})
            status_before_act = ob.status
            cbin = belief.clearance_bin(target)                       # the Act key from the belief (spec 2, amended at pre-flight)
            attempt_id = call_id if counters.grasp_attempts == 0 else f"{call_id}-a{counters.grasp_attempts + 1}"   # a grasp retry is its own executor call (R-33)
            attempt = {"attempt_id": attempt_id, "leader_landing": self._landing(ob.leader()[0]),          # eval only: the scene this act meets (R-34, R-36)
                       "candidate_landings": {c.id: self._landing(c) for c in ob.candidates}}
            rec_call, info = R.act(ctx, belief, target, DESTS[dest], attempt_id, rng, refit=not cfg.oneshot)
            if rec_call is None and info.get("blocked"):
                blocked_log.append(info["blocked"])
                for n in info["blocked"]:
                    if cfg.verify_allowed:
                        R.verify_marked(ctx, belief.objects[n], belief=belief); charge(a_rec, table.cost("VerifyMarked"))
                        a_rec["pre_checks"].append({"routine": "VerifyMarked", "target": n, "cost_s": table.cost("VerifyMarked")})
                attempt["attempt_id"] = attempt_id + "-r"
                rec_call, info = R.act(ctx, belief, target, DESTS[dest], attempt_id + "-r", rng, hypotheses_cap=0, refit=not cfg.oneshot)
            acted = rec_call is not None
            if acted:
                attempts.append(attempt); self.call_records.append(rec_call); self._refresh_truth()     # attempts[i] describes call_records[i]
                charge(a_rec, float(rec_call.sim_seconds))
                evidence.append(R.physical_evidence(rec_call))
                evidence.append(Evidence("agreement", {"status": status_before_act}))      # the status rule's state before acting is the identity witness (spec 3.8)
                verdict = verdict_from(evidence, "placed")
                if raised and verdict.outcome == "success" and verdict.identity_weight < action.params.get("min_verdict_weight", 0.9):
                    verdict = verdict_from(evidence + [], "placed"); verdict.outcome = "ambiguous"; verdict.reason += "; raised threshold not met"
                if verdict.outcome != "ambiguous":
                    lead = ob.leader()[0]
                    upd("Act.success", {"shape_bin": (lead.shape_bin if lead else None), "clearance_bin": cbin}, verdict.outcome == "success", verdict.weight)
                    if verdict.outcome == "success":                                            # identity claims are confirmed only as far as an identity witness goes
                        for routine, cond in pending:
                            upd(routine, cond, True, verdict.identity_weight)
                    elif verdict.reason == "closed_on_nothing":                                 # the leader's body was not there: the claims were wrong
                        for routine, cond in pending:
                            upd(routine, cond, False, verdict.weight)
                    pending = []
                    if verdict.outcome == "success" and lead is not None and lead.extent:
                        ctx.knowledge.record_extent(lead.shape_bin, lead.extent)
                geo = getattr(ctx, "_last_geometry", None)
                learn = R.learn_from_contact(ctx, rec_call, geo, target)
                if learn is not None:
                    a_rec["contact_learning"] = {k: v for k, v in learn.items() if k != "key"} | {"key": list(learn.get("key") or [])}
            a_rec["result"] = {"acted": acted, "blocked": info.get("blocked", []), "status_before_act": status_before_act, "grasp_candidate": info.get("grasp_candidate"),
                               "grasp_ok_leaders": info.get("grasp_ok_leaders"), "unperceived": (info.get("plan_state_info") or {}).get("unperceived", [])}
            if acted and verdict.outcome == "failure" and not cfg.oneshot and counters.grasp_attempts < cfg.budget.grasp_retries:   # spec Section 6: one retry
                counters.grasp_attempts += 1
                phys = next((e.payload for e in reversed(evidence) if e.kind == "physical"), {}); lead = ob.leader()[0]   # the agreement item comes last (R-15)
                if phys.get("closed_on_nothing") and lead is not None:
                    ob.refuted.append(lead.id); ob.update_status(); belief.apply_duplicate_claims(ctx.knowledge.distinct_pairs()); evidence = []; a_rec["result"]["retry"] = "leader refuted"; continue
                if rec_call.failure_stage in ("lift", "transport_exec"):
                    self._reperceive(belief, target); counters.verified = not cfg.verify_allowed; evidence = []; a_rec["result"]["retry"] = "re-perceived"; continue   # new image set: VerifyMarked may run once more (where the arm allows it)
            break

        outcome = ("infeasible" if infeasible else "abstained" if abstained else (verdict.outcome if verdict is not None else "failure"))
        agent_rec = {**self.base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "dest": dest, "arm": cfg.arm,
                     "status_home": status_home,
                     "n_cands_home": len(ob.candidates), "actions": actions, "proactive": self.proactive_log, "acted": acted, "raised": raised, "abstained": abstained,
                     "verdict": (None if verdict is None else verdict.to_dict()), "outcome_agent": outcome, "time_s": float(time_s), "questions": counters.questions,
                     "updates": updates, "blocked": blocked_log, "geometry": info.get("geometry"), "clearance_bin": cbin,
                     "status_final": ob.status, "grasp_attempts": counters.grasp_attempts,
                     "shape_prior": {"expected": ctx.shape_prior.get(ob.prompt), "leader": (ob.leader()[0].shape_bin if ob.leader()[0] else None)}}
        guard_record(agent_rec, "agent step record")
        self.wa.write(agent_rec)
        if outcome != "success" and self.store is not None:
            self.store.append_case({"call_id": call_id, "target": target, "arm": cfg.arm, "outcome": outcome, "belief": ob.to_dict(), "actions": actions, "verdict": (None if verdict is None else verdict.to_dict())})
        eval_rec = {**self.base, **self.eval_base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "arm": cfg.arm,
                    "home_leader_landing": home_landing, "target_right_before_act": (all(x["leader_landing"] == target for x in attempts) if attempts else None),
                    "acted_on_wrong": any(x["leader_landing"] != target for x in attempts), "attempts": attempts,      # every executed attempt counts (R-36)
                    "candidate_landings": (attempts[-1]["candidate_landings"] if attempts else {c.id: self._landing(c) for c in ob.candidates}),
                    "resolution_landings": resolution_landings, "free_true_views": self._eval_views, "oracle_log": list(ctx.oracle.log),
                    "call_success": (None if rec_call is None else bool(rec_call.success)), "native_success": (None if rec_call is None else rec_call.native_success),
                    "failure_stage": (None if rec_call is None else rec_call.failure_stage), "outcome_agent": outcome,
                    "call": (None if rec_call is None else {"failure_stage": rec_call.failure_stage, "sim_seconds": rec_call.sim_seconds, "version": rec_call.version})}
        self.we.write(eval_rec)
        ctx.oracle.log.clear()
        return agent_rec
```

- [ ] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_loop.py -q`
Expected: 15 passed.

- [ ] **Step 5: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-9`

