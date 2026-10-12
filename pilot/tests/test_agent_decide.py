# pilot/tests/test_agent_decide.py
import os, pytest
from cap_pilot.agent.belief import ObjectBelief, Witness
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.decide import Action, Budget, Counters, Options, choose_next, choose_next_v11, fixed_order_policy, n_cands_bin, p_now, p_act, rank, EPS, N_MIN, N0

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


def test_contested_prefers_the_cheap_marked_question_first_v11():
    ob = _contested()
    a = choose_next_v11(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "VerifyMarked" and a.score is not None and a.score > 0 and a.p_now == pytest.approx(p_now(ob, TABLE))


def test_after_verify_the_view_comes_next_then_the_question_or_raised_act_v11():
    ob = _contested(); c = Counters(verified=True, resolutions=1)
    a = choose_next_v11(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "ObserveView" and a.params["view"] == "A-S2"          # the first available view in ORDER
    c2 = Counters(verified=True, resolutions=2, views_taken=["A-S2"])
    a2 = choose_next_v11(ob, TABLE, c2, Options(VIEWS, True), Budget(), 30.0, confusable=True)
    assert a2.routine == "AskUser"
    a3 = choose_next_v11(ob, TABLE, c2, Options(VIEWS, True, ask_allowed=False), Budget(), 30.0, confusable=True)
    assert a3.routine == "ActRaised"


def test_budget_stops_repeated_verify_v11():
    """Review Focus 4: the counters advance as the loop advances them; VerifyMarked comes at most once and no resolution action follows the budget."""
    ob = _contested(); c = Counters(); chosen = []
    for _ in range(10):
        a = choose_next_v11(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, False)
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


def test_question_budget_per_target_v11():
    ob = _contested(); c = Counters(verified=True, resolutions=2, questions=1)
    a = choose_next_v11(ob, TABLE, c, Options([], True), Budget(), 30.0, confusable=True)
    assert a.routine == "ActRaised"


def test_post_budget_question_needs_a_confusable_name_or_a_low_p_now_v11():
    pri = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
    t = CapabilityTable({"costs_s": pri["costs_s"], "entries": [e for e in pri["entries"] if e["routine"] != "GroundHome.right"]
                         + [{"routine": "GroundHome.right", "condition": {}, "p": 0.6}]}, "t")              # p_now 0.6 for every status
    ob = _contested(); c = Counters(verified=True, resolutions=2)
    assert choose_next_v11(ob, t, c, Options([], True), Budget(), 30.0, confusable=False).routine == "ActRaised"   # spec 4.4: no question
    a = choose_next_v11(ob, t, c, Options([], True), Budget(), 30.0, confusable=True)
    assert a.routine == "AskUser" and a.p_r == pytest.approx(t.predict("AskUser.right", {})["p"])


def test_ask_cost_changes_the_choice_v11():
    ob = _contested(); c = Counters()
    cheap = choose_next_v11(ob, TABLE, c, Options(VIEWS, True), Budget(), 0.5, confusable=True)
    assert cheap.routine == "AskUser"
    dear = choose_next_v11(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, confusable=True)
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
    assert json.loads(json.dumps(d)) == d and set(d) == {"routine", "target", "params", "score", "p_now", "p_r", "cost_s", "reason", "q_exp", "t_exp"}
    assert d["routine"] == "AskUser" and d["params"] == {"kind": "which"} and d["cost_s"] == 30.0 and d["q_exp"] == 1.0


# ---------------------------------------------------------------- commit 2: the D15 rule (spec v1.2 §3)
def test_d15_contested_target_asks_first_while_the_budget_remains():
    """Success first: the question (identity 1.0) beats every check by more than EPS under the declared priors, so a contested target is asked about."""
    ob = _contested()
    a = choose_next(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
    assert a.routine == "AskUser" and a.q_exp == 1.0 and a.score == pytest.approx(1.0 * p_act(ob, TABLE)) and a.t_exp == pytest.approx(30.0 + TABLE.cost("YesNoCheck") + TABLE.cost("Act"))
    assert choose_next(ob, TABLE, Counters(), Options(VIEWS, True, ask_allowed=False), Budget(), 30.0, False).routine == "ObserveView"   # no question allowed: the view's success (0.61) beats the marked check's (0.58)


def test_d15_sequence_after_the_question_budget_is_spent():
    ob = _contested(); c = Counters(questions=1); chosen = []
    for _ in range(10):
        a = choose_next(ob, TABLE, c, Options(VIEWS, True), Budget(), 30.0, False)
        chosen.append(a.routine)
        if a.routine == "VerifyMarked":
            c.verified = True; c.resolutions += 1
        elif a.routine == "ObserveView":
            c.views_taken.append(a.params["view"]); c.resolutions += 1
        else:
            break
    assert chosen == ["ObserveView", "ObserveView", "ActRaised"]          # under the declared priors a view (0.86 x 0.76) beats the marked check (0.6 x 0.9) on success while one is offered
    c2 = Counters(questions=1, resolutions=1, views_taken=["A-S2", "A-C", "C180"])                           # no view left: the marked check is the remaining resolution action
    assert choose_next(ob, TABLE, c2, Options(VIEWS, True), Budget(), 30.0, False).routine == "VerifyMarked"
    assert choose_next(ob, TABLE, Counters(questions=1, resolutions=2, verified=True), Options([], True), Budget(), 30.0, False).params == {"min_verdict_weight": 0.9}


def test_d15_ties_go_to_fewer_questions_then_time():
    """A check whose resolve probability is certain ties the question on success; it counts as fewer questions only when solid (N_MIN learned uses), else
    the two tie on questions and the cheaper one in time wins (the check)."""
    pri = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
    rows = [e for e in pri["entries"] if e["routine"] not in ("VerifyMarked.resolves", "VerifyMarked.right")]
    rows += [{"routine": "VerifyMarked.resolves", "condition": {}, "p": 1.0}, {"routine": "VerifyMarked.right", "condition": {}, "p": 1.0}]
    t = CapabilityTable({"costs_s": pri["costs_s"], "entries": rows}, "t"); ob = _contested()
    a = choose_next(ob, t, Counters(), Options([], True), Budget(), 30.0, False)
    assert a.routine == "VerifyMarked" and a.q_exp == 1.0 and a.score == pytest.approx(p_act(ob, t))          # not solid: ties on questions, wins on time
    cond = {"n_cands": "2", "all_visible": True}
    for _ in range(N_MIN):
        t.update("VerifyMarked.resolves", cond, True, 1.0)
    a2 = choose_next(ob, t, Counters(), Options([], True), Budget(), 30.0, False)
    assert a2.routine == "VerifyMarked" and a2.q_exp == 0.0
    dear = choose_next(ob, t, Counters(), Options([], True), Budget(), 0.5, False)                      # a cheap question changes nothing: time is the third criterion
    assert dear.routine == "VerifyMarked"


def test_rank_is_lexicographic():
    A = lambda r, p, q, t: Action(r, "x", {}, p, None, None, None, "", q_exp=q, t_exp=t)
    assert rank([A("Act", 0.5, 0, 1), A("AskUser", 0.9, 1, 30), A("VerifyMarked", 0.89, 1, 2)]).routine == "VerifyMarked"     # within EPS of the best, same questions, less time
    assert rank([A("Act", 0.5, 0, 1), A("AskUser", 0.9, 1, 30), A("VerifyMarked", 0.85, 0, 2)]).routine == "AskUser"          # beyond EPS: success decides
    assert rank([A("AskUser", 0.9, 1, 30), A("VerifyMarked", 0.9, 0, 50)]).routine == "VerifyMarked"                         # tie: fewer questions before time


def test_d15_confirmed_and_absent_paths_unchanged():
    assert choose_next(_confirmed(), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == "Act"
    ob = ObjectBelief("milk_1", "milk"); ob.update_status()
    assert choose_next(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).params.get("search") is True


# ----------------------------------------------------------------------------- commit 3 Task 3: the baseline policies (pre-declaration amendment, B-0048)
def test_always_ask_policy_asks_any_unconfirmed_target_then_acts_raised():
    from cap_pilot.agent.decide import always_ask_policy, POLICIES, RAISED_BAR
    assert POLICIES["always-ask"] is always_ask_policy
    for ob in (_contested(2), _contested(1)):
        a = always_ask_policy(ob, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False)
        assert a.routine == "AskUser" and a.q_exp == 1.0 and a.params == {"kind": "which"}
        assert always_ask_policy(ob, TABLE, Counters(questions=1), Options(VIEWS, True), Budget(), 30.0, False).params == {"min_verdict_weight": RAISED_BAR}
        assert always_ask_policy(ob, TABLE, Counters(), Options(VIEWS, True, ask_allowed=False), Budget(), 30.0, False).routine == "ActRaised"
        assert always_ask_policy(ob, TABLE, Counters(), Options(VIEWS, True, ask_visible=False), Budget(), 30.0, False).routine == "ActRaised"
    assert always_ask_policy(_confirmed(), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == "Act"       # the confirmed path is v1.1's
    trace = []
    always_ask_policy(_contested(2), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False, trace=trace)
    assert [t["routine"] if isinstance(t, dict) else t.routine for t in trace] == ["AskUser"]                                     # never a check or a view


def test_ask_if_contested_policy_asks_only_when_the_set_has_two_candidates():
    from cap_pilot.agent.decide import ask_if_contested_policy, POLICIES
    assert POLICIES["ask-if-contested"] is ask_if_contested_policy
    two, one = _contested(2), _contested(1)
    assert two.status == "contested" and one.status == "unverified"
    assert ask_if_contested_policy(two, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == "AskUser"
    assert ask_if_contested_policy(one, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == "ActRaised"
    assert ask_if_contested_policy(two, TABLE, Counters(questions=1), Options(VIEWS, True), Budget(), 30.0, False).routine == "ActRaised"
    assert ask_if_contested_policy(_confirmed(), TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == "Act"
    absent = ObjectBelief("tomato_sauce_1", "tomato sauce"); absent.update_status(); assert absent.status == "absent"
    assert ask_if_contested_policy(absent, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine == \
        choose_next_v11(absent, TABLE, Counters(), Options(VIEWS, True), Budget(), 30.0, False).routine                              # the absent path is v1.1's


def test_step_config_accepts_the_baseline_policies_and_keeps_d15_default():
    from cap_pilot.agent.loop import step_config
    assert step_config("B2", 30.0).policy == "d15"
    assert step_config("B2", 30.0, policy="always-ask").policy == "always-ask" and step_config("B2", 30.0, policy="ask-if-contested").policy == "ask-if-contested"
    oracle = step_config("B2-frozen", 0.0, policy="always-ask")                                                                        # the identity-oracle arm: frozen memory, free questions
    assert oracle.learn is False and oracle.ask_cost == 0.0 and oracle.ask_allowed is True
