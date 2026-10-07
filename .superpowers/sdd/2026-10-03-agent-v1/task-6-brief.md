### Task 6: The simulated task giver (`agent/oracle_user.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/oracle_user.py`
- Test: `pilot/tests/test_agent_oracle.py`

**Interfaces:**
- Consumes: `cap_pilot.grounding.landing` (truth; the only place outside the evaluation sidecar that calls it).
- Produces: `OracleTaskGiver(truth_xy_fn)` with `.questions: int`, `.log: list`, `answer(q: dict) -> dict`. Question dicts: `{"kind": "which" | "yesno" | "on_table", "object": obj, "prompt": prompt, "marks": {letter: {"center": [x, y, z], "visible": bool}}, "letter": str (yesno only)}`. Answers: `{"answer": letter | "none" | "yes" | "no" | "cannot tell" | "refused", "kind": ...}`. The oracle answers from the layout's true identities of the marked candidates, says "cannot tell" when the asked candidate is not visible, "refused" for an unmarked letter or an unknown kind, and never returns positions (spec Section 8).

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_oracle.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `oracle_user.py`**

```python
"""The simulated task giver (spec Section 8). It answers questions about marked candidates from the layout's true identities, as a person who knows what
they meant would answer from the picture: a letter, 'none', 'yes', 'no', or 'cannot tell' when the asked candidate is hidden. This is the one declared use of
the truth inside the agent's process; the agent receives the answer text only."""
from __future__ import annotations
from cap_pilot.grounding import landing

KINDS = ("which", "yesno", "on_table")


class OracleTaskGiver:
    def __init__(self, truth_xy_fn):
        self._truth = truth_xy_fn
        self.questions = 0
        self.log = []

    def _on_body(self, mark: dict, obj: str, truth: dict) -> bool:
        return landing(mark["center"][:2], truth, obj) == obj

    def answer(self, q: dict) -> dict:
        kind = q.get("kind")
        out = {"answer": "refused", "kind": kind}
        if kind in KINDS:
            self.questions += 1
            truth = self._truth()
            marks = q.get("marks", {})
            if kind == "on_table":
                out["answer"] = "yes" if q["object"] in truth else "no"
            elif kind == "yesno":
                m = marks.get(q.get("letter"))
                if m is not None:
                    out["answer"] = "cannot tell" if not m.get("visible", True) else ("yes" if self._on_body(m, q["object"], truth) else "no")
            else:
                right = [L for L, m in marks.items() if self._on_body(m, q["object"], truth)]
                if not right:
                    out["answer"] = "none"
                else:
                    vis = [L for L in right if marks[L].get("visible", True)]
                    out["answer"] = vis[0] if vis else "cannot tell"
        self.log.append({"kind": kind, "object": q.get("object"), "prompt": q.get("prompt"), "letters": sorted(q.get("marks", {})), "answer": out["answer"]})
        return out
```

- [ ] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_oracle.py -q`
Expected: 5 passed.

- [ ] **Step 5: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-6`

