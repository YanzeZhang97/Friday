# pilot/tests/test_agent_oracle.py
from cap_pilot.agent.oracle_user import OracleTaskGiver

TRUTH = {"tomato_sauce_1": (0.025, -0.103, 0.47), "ketchup_1": (-0.30, -0.42, 0.5), "alphabet_soup_1": (-0.155, 0.016, 0.47)}
MARKS = {"A": {"center": [0.03, -0.10, 0.47], "visible": True}, "B": {"center": [-0.15, 0.02, 0.47], "visible": True}, "C": {"center": [-0.29, -0.41, 0.5], "visible": True}}


def _o():
    return OracleTaskGiver(lambda: TRUTH)


def test_which_picks_the_letter_on_the_true_body():
    o = _o()
    assert o.answer({"kind": "which", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": MARKS})["answer"] == "A"
    assert o.answer({"kind": "which", "object": "ketchup_1", "prompt": "ketchup", "marks": MARKS})["answer"] == "C"
    assert o.questions == 2 and len(o.log) == 2


def test_which_says_none_when_the_body_is_unmarked_and_cannot_tell_when_hidden():
    o = _o()
    marks = {k: v for k, v in MARKS.items() if k != "A"}
    assert o.answer({"kind": "which", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": marks})["answer"] == "none"
    hidden = {**MARKS, "A": {"center": MARKS["A"]["center"], "visible": False}}
    assert o.answer({"kind": "which", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": hidden})["answer"] == "cannot tell"


def test_yesno_and_refusals():
    o = _o()
    assert o.answer({"kind": "yesno", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": MARKS, "letter": "C"})["answer"] == "no"
    assert o.answer({"kind": "yesno", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": MARKS, "letter": "A"})["answer"] == "yes"
    assert o.answer({"kind": "yesno", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": MARKS, "letter": "D"})["answer"] == "refused"
    hidden = {**MARKS, "A": {"center": MARKS["A"]["center"], "visible": False}}
    assert o.answer({"kind": "yesno", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": hidden, "letter": "A"})["answer"] == "cannot tell"
    assert o.answer({"kind": "what", "object": "x", "prompt": "x", "marks": {}})["answer"] == "refused"


def test_on_table():
    o = _o()
    assert o.answer({"kind": "on_table", "object": "ketchup_1", "prompt": "ketchup", "marks": {}})["answer"] == "yes"
    assert o.answer({"kind": "on_table", "object": "milk_1", "prompt": "milk", "marks": {}})["answer"] == "no"


def test_answers_carry_no_positions():
    o = _o()
    a = o.answer({"kind": "which", "object": "tomato_sauce_1", "prompt": "tomato sauce", "marks": MARKS})
    assert set(a) == {"answer", "kind"}
