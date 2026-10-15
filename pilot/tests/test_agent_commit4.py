# pilot/tests/test_agent_commit4.py
"""Commit 4 (Agent A, 2026-10-14; docs/capability-agent-v12-review-A.md R-1 … R-3): the planner's `infeasible` conclusion carries a declared
pessimistic prior and is booked by the act that ran under it; closing on nothing is a body failure and labels no identity entry; the yes/no sources
are graded by a verdict that leaves them out and the verdict weights are not learned from the acts; the exemplar's entry learns from the task giver's
answer. The fakes are those of test_agent_loop.py."""
import os, numpy as np, pytest
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Witness
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.plan_choice import choose_plan
from cap_pilot.agent.verify import Evidence
from cap_pilot.harness import Writer
from tests._agent_fakes import fake_ctx, visible_everywhere
from tests.test_agent_loop import _Rec, BASE
from tests.test_grounding import _FakeMolmo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANS = [("direct", [("cream_cheese_1", "G")]), ("prep_o1", [("tomato_sauce_1", "P"), ("cream_cheese_1", "G")])]


def _table():
    return CapabilityTable(load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")), "t")


def _confirmed(name, prompt, hd=1.3):
    ob = ObjectBelief(name, prompt); c = ob.add_candidate([0.0, 0.0, 0.45], [0.07, 0.07, 0.1], None, hd, "agentview")
    for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
        ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
    ob.update_status(); return ob


def _contested(name, prompt):
    """Two candidates, one home image each: the first at the target's true position, the second 0.3 m away."""
    ob = ObjectBelief(name, prompt)
    for xy, img in (([0.0, 0.0], "s0:agentview"), ([0.3, 0.0], "s0:robot0_eye_in_hand")):
        c = ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview"); ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
    ob.update_status(); assert ob.status == "contested"
    return ob


def _act_ok(ctx_, b, t, d, cid, rng, **kw):
    return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None, "grasp_ok_leaders": True}


def _act_closed_on_nothing(ctx_, b, t, d, cid, rng, **kw):
    r = _Rec(False); r.failure_stage, r.contact = "grasp_exec", {"gap_final": 0.001, "held_after_lift": False}
    return r, {"blocked": [], "plan_state_info": {}, "geometry": None, "grasp_ok_leaders": True}


def _run(ctx, belief, target, tmp_path, monkeypatch, act, yesno=None, policy="ev-v11", ask=None, retries=1):
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0, policy=policy, recovery=False), wa, we, {target: (0.0, 0.0, 0.45)}, BASE, eval_base={"band": "near", "clearance": 0.03})
    step.cfg.budget.grasp_retries = retries
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "yes_no_check", (lambda ctx_, ob_, cam: None) if yesno is None else (lambda ctx_, ob_, cam: Evidence("vlm_yesno_wrist", {"answer": yesno, "camera": cam})))
    monkeypatch.setattr(R, "act", act)
    if ask is not None:
        monkeypatch.setattr(R, "ask_user", ask)
    rec = step.run(belief, target, "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    return rec, {u["key"]: u for u in rec["updates"]}


# ---------------------------------------------------------------- R-1: the infeasible conclusion
def test_infeasible_conclusion_has_a_declared_pessimistic_prior():
    t = _table()
    assert t.predict("Act.success", {"conclusion": "infeasible", "shape_bin": "flat"})["p"] == pytest.approx(0.1)
    assert t.predict("Act.success", {"conclusion": "ok", "shape_bin": "flat"})["p"] == pytest.approx(0.88)


def test_an_infeasible_direct_grasp_loses_to_a_feasible_preparation():
    """R-1: the planner's own `infeasible` conclusion scores the call at its declared pessimistic prior, not at the routine's default."""
    beliefs = {"cream_cheese_1": _confirmed("cream_cheese_1", "cream cheese box", 0.3), "tomato_sauce_1": _confirmed("tomato_sauce_1", "tomato sauce", 1.3)}
    plan, scores = choose_plan(PLANS, beliefs, _table(), 30.0, conclusions={("direct", 0): "infeasible"})
    assert plan == "prep_o1" and scores[1].chosen and scores[0].calls[0]["p_act"] == pytest.approx(0.1) and scores[0].p < scores[1].p - 0.02
    plan2, _ = choose_plan(PLANS, beliefs, _table(), 30.0, conclusions={("direct", 0): "infeasible", ("prep_o1", 1): "infeasible"})
    assert plan2 == "direct"                                                   # every plan infeasible: a tie within EPS, the shorter plan


def test_an_act_the_rollout_called_infeasible_books_its_key(tmp_path, monkeypatch):
    """R-1: the act's own rollout found no feasible grasp under the leaders and the executor ran anyway: the outcome is booked under `infeasible`."""
    ctx = fake_ctx(_FakeMolmo({}), {"alphabet_soup_1": (0.0, 0.0, 0.45)}, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = _confirmed("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    act = lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None, "grasp_ok_leaders": False})
    rec, keys = _run(ctx, belief, "alphabet_soup_1", tmp_path, monkeypatch, act)
    assert rec["outcome_agent"] == "success" and keys["Act.success|conclusion=infeasible,shape_bin=medium"]["success"] is True
    assert not any(k.startswith("Act.success|conclusion=ok") for k in keys)


# ---------------------------------------------------------------- R-2: closing on nothing is no identity label
def test_closed_on_nothing_gives_no_identity_label(tmp_path, monkeypatch):
    """R-2: the fingers closed on nothing (a body failure, booked under Act.success); no yes/no pair, verdict weight, grounding or exemplar entry is labelled."""
    ctx = fake_ctx(_FakeMolmo({}), {"alphabet_soup_1": (0.0, 0.0, 0.45)}, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = _confirmed("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    lead = ob.leader()[0]
    ctx.knowledge.add_exemplar("alphabet soup", [1.0, 0.0], "exemplar_v1", {})
    ctx.exemplar_matches["alphabet_soup_1"] = {"candidate": lead.id, "exemplar": 0, "prompt": "alphabet soup", "sim": 0.9, "margin": 0.2}
    rec, keys = _run(ctx, belief, "alphabet_soup_1", tmp_path, monkeypatch, _act_closed_on_nothing, yesno="yes", retries=0)
    assert rec["verdict"]["reason"] == "closed_on_nothing" and rec["outcome_agent"] == "failure"
    assert keys["Act.success|conclusion=ok,shape_bin=medium"]["success"] is False
    assert not any(k.startswith(("YesNoCheck.", "Reliability.weight", "GroundHome.right", "ExemplarMatch.right")) for k in keys), sorted(keys)
    assert ctx.knowledge.exemplars["alphabet soup"][0]["wrong_matches"] == 0 and ctx.knowledge.exemplars["alphabet soup"][0]["uses"] == 0


def test_closed_on_nothing_does_not_refute_a_resolved_check(tmp_path, monkeypatch):
    """R-2: a marked check that resolved the status is not graded wrong by a grasp that closed on nothing (v1.1 did that)."""
    ctx = fake_ctx(_FakeMolmo({}), {"tomato_sauce_1": (0.0, 0.0, 0.45)}, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = _contested("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    right = ob.candidates[0]

    def verify(ctx_, ob_, **kw):
        ob_.vote("s0:robot0_eye_in_hand", right.id, ob_.witnesses["s0:robot0_eye_in_hand"]); after = ob_.update_status()
        return {"n_cands": "2", "all_visible": True, "answers": [], "status_before": "contested", "status_after": after, "resolves": after == "confirmed", "images": []}
    monkeypatch.setattr(R, "verify_marked", verify)
    rec, keys = _run(ctx, belief, "tomato_sauce_1", tmp_path, monkeypatch, _act_closed_on_nothing, retries=0)
    assert [a["routine"] for a in rec["actions"]] == ["VerifyMarked", "Act"] and keys["VerifyMarked.resolves|all_visible=True,n_cands=2"]["success"] is True
    assert "VerifyMarked.right|all_visible=True,n_cands=2" not in keys and rec["outcome_agent"] == "failure"


def test_a_which_answer_labels_the_exemplar_match(tmp_path, monkeypatch):
    """R-2: the task giver's pick is the one label-free negative identity witness: an exemplar that matched another body is graded wrong once."""
    ctx = fake_ctx(_FakeMolmo({}), {"tomato_sauce_1": (0.0, 0.0, 0.45)}, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = _contested("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    a, b = ob.candidates
    ctx.knowledge.add_exemplar("tomato sauce", [1.0, 0.0], "exemplar_v1", {})
    ctx.exemplar_matches["tomato_sauce_1"] = {"candidate": b.id, "exemplar": 0, "prompt": "tomato sauce", "sim": 0.9, "margin": 0.2}

    def ask(ctx_, ob_, kind="which", belief=None):
        ob_.human = a.id; status = ob_.update_status()
        return {"kind": "which", "camera": "agentview", "n_visible": 2, "letters": ["A", "B"], "answer": "A", "status_after": status, "resolves": status == "confirmed", "image": None, "bound": None}
    rec, keys = _run(ctx, belief, "tomato_sauce_1", tmp_path, monkeypatch, _act_ok, policy="d15", ask=ask)
    assert [x["routine"] for x in rec["actions"]] == ["AskUser", "Act"] and rec["outcome_agent"] == "success"
    assert keys["ExemplarMatch.right|"]["success"] is False and ctx.knowledge.exemplars["tomato sauce"][0]["wrong_matches"] == 1
    assert sum(1 for u in rec["updates"] if u["routine"] == "ExemplarMatch.right") == 1          # the verdict does not grade the match a second time


# ---------------------------------------------------------------- R-3: the yes/no sources are graded by a verdict that leaves them out
def test_a_wrist_no_on_a_placed_act_counts_for_no_given_right(tmp_path, monkeypatch):
    """R-3: the wrist said 'no', the object was placed with the agreement witness: a 'no given right' pair, although the step's own verdict is
    ambiguous and updates no other count (spec 2.6); the verdict weights are not learned from the acts."""
    ctx = fake_ctx(_FakeMolmo({}), {"alphabet_soup_1": (0.0, 0.0, 0.45)}, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = _confirmed("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    rec, keys = _run(ctx, belief, "alphabet_soup_1", tmp_path, monkeypatch, _act_ok, yesno="no")
    assert rec["verdict"]["outcome"] == "ambiguous"
    assert keys["YesNoCheck.no_given_right|camera=wrist"]["success"] is True
    assert "Act.success|conclusion=ok,shape_bin=medium" not in keys and not any(k.startswith("Reliability.weight") for k in keys)


def test_verdict_weights_are_not_learned_from_the_acts(tmp_path, monkeypatch):
    ctx = fake_ctx(_FakeMolmo({}), {"alphabet_soup_1": (0.0, 0.0, 0.45)}, pairs=set())
    belief = SceneBelief("scene1", "s0"); ob = _confirmed("alphabet_soup_1", "alphabet soup"); belief.objects[ob.name] = ob
    rec, keys = _run(ctx, belief, "alphabet_soup_1", tmp_path, monkeypatch, _act_ok, yesno="yes")
    assert rec["outcome_agent"] == "success" and keys["YesNoCheck.no_given_right|camera=wrist"]["success"] is False
    assert not any(k.startswith(("Reliability.weight", "YesNoCheck.yes_given_wrong")) for k in keys)
