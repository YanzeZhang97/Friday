# pilot/tests/test_agent_decide.py
import os, pytest
from cap_pilot.agent.belief import ObjectBelief, Witness
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.decide import Action, Budget, Counters, Options, choose_next, fixed_order_policy, n_cands_bin, p_now

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = CapabilityTable(load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")), "t")
VIEWS = [("A-S", "S", False), ("A-S2", "S", True), ("A-C", "C", True), ("C180", "C", True)]


def _w(img):
    return Witness(img, "GroundHome", "agentview")


def _contested(n=2):
    ob = ObjectBelief("tomato_sauce_1", "tomato sauce")
    cands = [ob.add_candidate([0.1 * i, 0, 0.5], None, None, 1.3, "agentview") for i in range(n)]
    ob.vote("s:agentview", cands[0].id, _w("s:agentview"))
    if n > 1:
        ob.vote("s:robot0_eye_in_hand", cands[1].id, _w("s:robot0_eye_in_hand"))
    ob.update_status()
    return ob


def _confirmed():
    ob = ObjectBelief("cream_cheese_1", "cream cheese box")
    c = ob.add_candidate([0, 0, 0.5], None, None, 0.3, "agentview")
    ob.vote("s:agentview", c.id, _w("s:agentview")); ob.vote("s:robot0_eye_in_hand", c.id, _w("s:robot0_eye_in_hand")); ob.update_status()
    return ob


def test_n_cands_bin():
    assert (n_cands_bin(1), n_cands_bin(2), n_cands_bin(3), n_cands_bin(7)) == ("1", "2", "3+", "3+")


def test_confirmed_acts():
    a = choose_next(_confirmed(), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "Act" and a.target == "cream_cheese_1"


def test_contested_prefers_the_cheap_marked_question_first():
    ob = _contested()
    a = choose_next(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "VerifyMarked" and a.score is not None and a.score > 0 and a.p_now == pytest.approx(p_now(ob, TABLE))


def test_after_verify_the_view_comes_next_then_the_question_or_raised_act():
    ob = _contested(); c = Counters(verified=True, resolutions=1)
    a = choose_next(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "ObserveView" and a.params["view"] == "A-S2"          # the first available view in ORDER
    c2 = Counters(verified=True, resolutions=2, views_taken=["A-S2"])
    a2 = choose_next(ob, TABLE, c2, Options(VIEWS, True), Budget(), 30.0, confusable=True)
    assert a2.routine == "AskUser"
    a3 = choose_next(ob, TABLE, c2, Options(VIEWS, True, ask_allowed=False), Budget(), 30.0, confusable=True)
    assert a3.routine == "ActRaised"


def test_budget_stops_repeated_verify():
    """Review Focus 4: the counters advance as the loop advances them; VerifyMarked comes at most once and no resolution action follows the budget."""
    ob = _contested(); c = Counters(); chosen = []
    for _ in range(10):
        a = choose_next(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, False)
        chosen.append((a.routine, c.resolutions))
        if a.routine == "VerifyMarked":
            c.verified = True; c.resolutions += 1
        elif a.routine == "ObserveView":
            c.views_taken.append(a.params["view"]); c.resolutions += 1
        elif a.routine == "AskUser":
            c.questions += 1
        else:
            break
    routines = [r for r, _ in chosen]
    assert routines == ["VerifyMarked", "ObserveView", "AskUser", "ActRaised"] and routines.count("VerifyMarked") == 1
    assert all(r not in ("VerifyMarked", "ObserveView") for r, n in chosen if n >= Budget().resolution_actions)


def test_question_budget_per_target():
    ob = _contested(); c = Counters(verified=True, resolutions=2, questions=1)
    a = choose_next(ob, TABLE, c, Options([], True), Budget(), 30.0, confusable=True)
    assert a.routine == "ActRaised"


def test_post_budget_question_needs_a_confusable_name_or_a_low_p_now():
    pri = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
    t = CapabilityTable({"costs_s": pri["costs_s"], "entries": [e for e in pri["entries"] if e["routine"] != "GroundHome.right"]
                         + [{"routine": "GroundHome.right", "condition": {}, "p": 0.6}]}, "t")              # p_now 0.6 for every status
    ob = _contested(); c = Counters(verified=True, resolutions=2)
    assert choose_next(ob, t, c, Options([], True), Budget(), 30.0, confusable=False).routine == "ActRaised"   # spec 4.4: no question
    a = choose_next(ob, t, c, Options([], True), Budget(), 30.0, confusable=True)
    assert a.routine == "AskUser" and a.p_r == pytest.approx(t.predict("AskUser.right", {})["p"])


def test_ask_cost_changes_the_choice():
    ob = _contested(); c = Counters()
    cheap = choose_next(ob, TABLE, c, Options(VIEWS, True), Budget(), 0.5, confusable=True)
    assert cheap.routine == "AskUser"
    dear = choose_next(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, confusable=True)
    assert dear.routine == "VerifyMarked"


def test_absent_target_path():
    ob = ObjectBelief("milk_1", "milk"); ob.update_status()
    a = choose_next(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "ObserveView" and a.params.get("search") is True
    a0 = choose_next(ob, TABLE, Counters(), Options([], True), Budget(), 30.0, False)                # no view offered (the no-ObserveView ablation)
    assert a0.routine == "AskUser" and a0.params["kind"] == "on_table"
    a2 = choose_next(ob, TABLE, Counters(searched=True), Options(VIEWS, True), Budget(), 30.0, False)
    assert a2.routine == "AskUser" and a2.params["kind"] == "on_table"
    a3 = choose_next(ob, TABLE, Counters(searched=True, questions=1), Options(VIEWS, True), Budget(), 30.0, False)
    assert a3.routine == "Infeasible"


def test_fixed_order_is_observe_first():
    ob = _contested()
    a = fixed_order_policy(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "ObserveView" and a.params["view"] == "A-S2"
    a2 = fixed_order_policy(ob, TABLE, Counters(views_taken=["A-S2", "A-C", "C180"]), Options(VIEWS, True), Budget(), 30.0, False)
    assert a2.routine == "AskUser"
    assert fixed_order_policy(_confirmed(), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == "Act"


def test_action_to_dict_passes_guard():
    import json
    from cap_pilot.agent.persist import guard_record
    d = choose_next(_contested(), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).to_dict()
    guard_record(d, "action")
    assert json.loads(json.dumps(d)) == d and set(d) == {"routine", "target", "params", "score", "p_now", "p_r", "cost_s", "reason"}
    assert d["routine"] == "VerifyMarked" and d["params"] == {"n_cands": "2", "all_visible": True} and d["cost_s"] == 1.2
