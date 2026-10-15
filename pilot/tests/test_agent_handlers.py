# pilot/tests/test_agent_handlers.py — commit 2, Task 5: the recovery handlers as skills with their own entries (spec v1.2 2.2)
import json, os, numpy as np, pytest
from types import SimpleNamespace
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Witness
from cap_pilot.primitive import P_REGION
from cap_pilot.harness import Writer
from tests._agent_fakes import FakeScene, fake_ctx, visible_everywhere
from tests.test_grounding import _FakeMolmo
from tests.test_agent_loop import _Rec, BASE


def _two(ctx, truth):
    """A confirmed soup target and a contested sauce neighbour whose alternative candidate stands near the soup."""
    belief = SceneBelief("scene1", "s0")
    ob = ObjectBelief("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    lead = ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, lead.id, Witness(img, "GroundHome", img.split(":")[1]))
    sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
    far = sauce.add_candidate([0.4, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); near = sauce.add_candidate([0.1, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "robot0_eye_in_hand")
    sauce.vote("s0:agentview", far.id, Witness("s0:agentview", "GroundHome", "agentview")); sauce.vote("s0:robot0_eye_in_hand", near.id, Witness("s0:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand"))
    belief.apply_duplicate_claims(set())
    assert ob.status == "confirmed" and sauce.status == "contested"
    return belief, ob, sauce


def test_clear_nearest_blocker_relocates_the_nearest_blocker_to_p():
    from cap_pilot.scene import WorldState
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.4, 0.0, 0.45), "ketchup_1": (0.9, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set(), scene=FakeScene(plannable=True))
    q = np.array([1.0, 0.0, 0.0, 0.0])
    ctx.scene.world_state = lambda: WorldState({n: (np.asarray(p, float), q) for n, p in truth.items()}, np.zeros(7))     # z and tilt come from here (as the plan_state tests)
    belief, ob, sauce = _two(ctx, truth)
    ketchup = ObjectBelief("ketchup_1", "ketchup"); belief.objects["ketchup_1"] = ketchup
    k = ketchup.add_candidate([0.9, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); ketchup.vote("s0:agentview", k.id, Witness("s0:agentview", "GroundHome", "agentview")); ketchup.update_status()
    executed = []

    class Prim:
        def execute(self, obj, dest, call_id, rng, plan_state=None):
            executed.append((obj, dest, call_id, sorted(plan_state.poses))); return _Rec(True)
    ctx.prim = Prim()
    rec, info = R.clear_nearest_blocker(ctx, belief, "alphabet_soup_1", ["ketchup_1", "tomato_sauce_1"], "c-0-h", np.random.default_rng(0))
    assert rec.success and info["moved"] == "tomato_sauce_1" and info["dest"] == "P" and executed == [("tomato_sauce_1", P_REGION, "c-0-h", ["alphabet_soup_1", "ketchup_1", "tomato_sauce_1"])]
    assert set(info["plan_state_info"]["poses"]) == {"alphabet_soup_1", "ketchup_1", "tomato_sauce_1"}
    none, info2 = R.clear_nearest_blocker(ctx, belief, "alphabet_soup_1", [], "c-1-h", np.random.default_rng(0))
    assert none is None and info2["skipped"] == "no blocker with a leader"


def test_blocked_act_runs_the_handler_then_acts_and_books_its_entry(tmp_path, monkeypatch):
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.4, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    belief, ob, sauce = _two(ctx, truth)
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0, policy="ev-v11"), wa, we, truth, BASE, eval_base={"band": "near", "clearance": 0.03})
    assert step.cfg.recovery is True
    for _ in range(3):                                                                   # commit 5 (A, R-5): the relocation runs once the memory has seen the neighbours' check fail at this
        ctx.table.update("Handler.verify_then_retry.success", {"signal": "blocked", "conclusion": "blocked1", "shape_bin": "medium"}, False, 1.0)   # signature; at the prior the check runs first (test_agent_commit5.py)
    acts, handled, verified = [], [], []

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        acts.append(cid)
        if len(acts) == 1:
            return None, {"blocked": ["tomato_sauce_1"], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}

    def fake_handler(ctx_, b, t, blocked, cid, rng):
        handled.append((t, list(blocked), cid)); r = _Rec(True); r.call_id = cid
        return r, {"handler": "clear_nearest_blocker", "moved": "tomato_sauce_1", "dest": "P", "blocked": list(blocked), "plan_state_info": {}}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, belief=None: verified.append(ob_.name))
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "clear_nearest_blocker", fake_handler)
    monkeypatch.setattr(R, "reperceive_then_grasp", lambda ctx_, b, t: {"handler": "reperceive_then_grasp", "status_after": b.objects[t].status})
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    a = rec["actions"]
    assert [x["routine"] for x in a] == ["Act", "Act"] and handled == [("alphabet_soup_1", ["tomato_sauce_1"], "l-0-direct-0-h")] and verified == []    # the handler, not the v1.1 blockers' check
    assert a[0]["result"]["retry"] == "blocker cleared and re-perceived" and a[0]["handler"]["moved"] == "tomato_sauce_1" and a[1]["after_handler"] == "clear_nearest_blocker"
    assert acts == ["l-0-direct-0", "l-0-direct-0-a2"] and rec["outcome_agent"] == "success" and rec["grasp_attempts"] == 1
    assert [r.success for r in step.call_records] == [True, True] and len(step.run_records) == 2 and step.run_records[0].skill == "clear_nearest_blocker"
    keys = {u["key"]: u for u in rec["updates"]}
    assert keys["Handler.clear_nearest_blocker.success|conclusion=blocked1,shape_bin=medium,signal=blocked"]["success"] is True
    ev = json.loads(open(tmp_path / "steps.eval.jsonl").read().splitlines()[0])
    assert [x["attempt_id"] for x in ev["attempts"]] == ["l-0-direct-0-h", "l-0-direct-0-a2"] and ev["attempts"][0]["handler"] == "clear_nearest_blocker"


def test_recovery_off_keeps_the_v11_blocked_path(tmp_path, monkeypatch):
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.4, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    belief, ob, sauce = _two(ctx, truth)
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0, policy="ev-v11", recovery=False), wa, we, truth, BASE)
    acts, verified = [], []

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        acts.append((cid, kw.get("hypotheses_cap")))
        if len(acts) == 1:
            return None, {"blocked": ["tomato_sauce_1"], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, belief=None: verified.append(ob_.name))
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "clear_nearest_blocker", lambda *a, **k: pytest.fail("no handler with recovery off"))
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert verified == ["tomato_sauce_1"] and acts == [("l-0-direct-0", None), ("l-0-direct-0-r", 0)] and rec["outcome_agent"] == "success"
    assert not any(u["routine"].startswith("Handler") for u in rec["updates"])


def test_no_hold_with_recovery_reperceives_and_books_the_handler(tmp_path, monkeypatch):
    truth = {"alphabet_soup_1": (0.3, 0.3, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    first = ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); second = ob.add_candidate([0.3, 0.3, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview")
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, first.id, Witness(img, "GroundHome", img.split(":")[1]))
    ob.update_status(); assert ob.status == "confirmed"
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noobserve", 30.0, policy="ev-v11"), wa, we, truth, BASE)
    calls, reperceived = [], []

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        calls.append((cid, b.objects[t].leader()[0].id))
        if len(calls) == 1:
            r = _Rec(False); r.failure_stage, r.contact = "grasp_exec", {"gap_final": 0.001, "held_after_lift": False}
            return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}

    def fake_reperceive(ctx_, b, t):
        reperceived.append(t); o = b.objects[t]
        for img in ("s1:agentview", "s1:robot0_eye_in_hand"):
            o.vote(img, second.id, Witness(img, "GroundHome", img.split(":")[1]))
        o.update_status(); return {"handler": "reperceive_then_grasp", "status_after": o.status}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, belief=None: {"n_cands": "1", "all_visible": True, "answers": [], "status_before": ob_.status, "status_after": ob_.status, "resolves": False, "images": []})
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "reperceive_then_grasp", fake_reperceive)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert reperceived == ["alphabet_soup_1"] and ob.refuted == [first.id] and calls[-1][1] == second.id and rec["outcome_agent"] == "success"
    assert rec["actions"][0]["result"]["retry"] == "leader refuted, re-perceived" and rec["actions"][-1]["after_handler"] == "reperceive_then_grasp"
    assert any(u["key"] == "Handler.reperceive_then_grasp.success|conclusion=ok,shape_bin=medium,signal=no_hold" and u["success"] for u in rec["updates"])
