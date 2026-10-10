# pilot/tests/test_agent_plan_choice.py
import os, pytest
from cap_pilot.agent.belief import ObjectBelief, Witness
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.plan_choice import choose_plan, call_estimate

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = CapabilityTable(load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")), "t")
PLANS = [("direct", [("cream_cheese_1", "G")]), ("prep_o1", [("tomato_sauce_1", "P"), ("cream_cheese_1", "G")])]


def _ob(name, prompt, hd, confirmed=True):
    ob = ObjectBelief(name, prompt); c = ob.add_candidate([0, 0, 0.5], None, None, hd, "agentview")
    ob.vote("s:agentview", c.id, Witness("s:agentview", "GroundHome", "agentview"))
    if confirmed:
        ob.vote("s:robot0_eye_in_hand", c.id, Witness("s:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand"))
    ob.update_status(); return ob


def test_direct_wins_on_time_when_success_ties():
    beliefs = {"cream_cheese_1": _ob("cream_cheese_1", "cream cheese box", 0.3), "tomato_sauce_1": _ob("tomato_sauce_1", "tomato sauce", 1.3)}
    plan, scores = choose_plan(PLANS, beliefs, TABLE, 30.0)
    assert plan == "direct" and scores[0].chosen and not scores[1].chosen and scores[1].t > scores[0].t and scores[1].p < scores[0].p


def test_preparation_wins_when_the_direct_act_is_predicted_to_fail():
    beliefs = {"cream_cheese_1": _ob("cream_cheese_1", "cream cheese box", 0.3), "tomato_sauce_1": _ob("tomato_sauce_1", "tomato sauce", 1.3)}
    t = CapabilityTable(load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")), "t")
    for _ in range(30):
        t.update("Act.success", {"conclusion": "blocked1", "shape_bin": "flat"}, False, 1.0)       # the direct grasp is blocked by a neighbour: learned to fail
    plan, scores = choose_plan(PLANS, beliefs, t, 30.0, conclusions={("direct", 0): "blocked1"})
    assert plan == "prep_o1" and scores[1].chosen and scores[0].calls[0]["conclusion"] == "blocked1" and scores[0].p < scores[1].p - 0.02


def test_unconfirmed_target_counts_a_question_and_identity_one():
    ob = _ob("cream_cheese_1", "cream cheese box", 0.3, confirmed=False)
    e = call_estimate(ob, TABLE, 30.0, ask_allowed=True)
    assert ob.status == "unverified" and e["q"] == 1.0 and e["p_identity"] == 1.0 and e["t"] == pytest.approx(TABLE.cost("GroundHome") + 30.0 + TABLE.cost("YesNoCheck") + TABLE.cost("Act"))
    e2 = call_estimate(ob, TABLE, 30.0, ask_allowed=False)
    assert e2["q"] == 0.0 and e2["p_identity"] == pytest.approx(0.30)
    d = choose_plan([("direct", [("cream_cheese_1", "G")])], {"cream_cheese_1": ob}, TABLE, 30.0)[1][0].to_dict()
    assert set(d) == {"plan", "p", "q", "t", "calls", "chosen"} and d["q"] == 1.0
