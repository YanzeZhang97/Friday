### Task 7: Decision policy (`agent/decide.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/decide.py`
- Test: `pilot/tests/test_agent_decide.py`

**Interfaces:**
- Consumes: Task 1 (`ObjectBelief`), Task 2 (`CapabilityTable`: `predict` for GroundHome.right, VerifyMarked.resolves/right, ObserveView.resolves/right and AskUser.right; `cost`), `cap_pilot.observe.ORDER`.
- Produces:
  - `Budget(resolution_actions: int = 2, questions_per_target: int = 1, grasp_retries: int = 1)`.
  - `Counters()` with `resolutions: int`, `questions: int`, `verified: bool`, `views_taken: list`, `grasp_attempts: int`, `searched: bool`.
  - `Action(routine: str, target: str, params: dict, score: float | None, p_now: float | None, p_r: float | None, cost_s: float | None, reason: str)` with `.to_dict()`; routines: `"Act"`, `"ActRaised"`, `"VerifyMarked"`, `"ObserveView"`, `"AskUser"`, `"Infeasible"`.
  - `Options(views: list[tuple[str, str, bool]] (name, tier, available), all_visible: bool, n_images: int = 2, ask_allowed: bool = True, ask_visible: bool = True)`.
  - `n_cands_bin(n: int) -> str` ("1", "2", "3+").
  - `p_now(ob, table) -> float` (`GroundHome.right` under `{status, name_class}`).
  - `choose_next(ob, table, counters, options, budget, ask_cost: float, confusable: bool) -> Action` (spec Section 4): absent -> ObserveView(search) once if `options.views` is non-empty, else (or after the search) AskUser("on_table") within the question budget, else Infeasible; confirmed -> Act; otherwise the largest positive score `(p_r - p_now) / cost` over VerifyMarked (once), the next view in ORDER (within two resolution actions) and AskUser (`p_r = table.predict("AskUser.right", {})["p"]`, offered only for a confusable name or p_now < 0.5, within one question per episode); no positive score: AskUser under the same condition, else ActRaised (verification raised to weight 0.9).
  - `fixed_order_policy(ob, table, counters, options, budget, ask_cost, confusable) -> Action` (stage 1's observe-first order, for the ablation).

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_decide.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `decide.py`**

```python
"""The decision policy (spec Section 4): expected value over the resolution routines, budgets, the absent-target path, the fixed-order ablation."""
from __future__ import annotations
from dataclasses import dataclass, field
from cap_pilot.observe import ORDER
from cap_pilot.agent.belief import ObjectBelief
from cap_pilot.agent.capability import CapabilityTable


@dataclass
class Budget:
    resolution_actions: int = 2
    questions_per_target: int = 1
    grasp_retries: int = 1


@dataclass
class Counters:
    resolutions: int = 0
    questions: int = 0
    verified: bool = False
    views_taken: list = field(default_factory=list)
    grasp_attempts: int = 0
    searched: bool = False


@dataclass
class Options:
    views: list                 # [(name, tier, available)] in ORDER
    all_visible: bool           # every live candidate visible in both home cameras
    n_images: int = 2
    ask_allowed: bool = True    # False in the no-AskUser ablation
    ask_visible: bool = True    # some live candidate is visible in a home camera (a marked question needs one; spec 3.6)


@dataclass
class Action:
    routine: str
    target: str
    params: dict = field(default_factory=dict)
    score: float | None = None
    p_now: float | None = None
    p_r: float | None = None
    cost_s: float | None = None
    reason: str = ""

    def to_dict(self) -> dict:
        return {"routine": self.routine, "target": self.target, "params": dict(self.params), "score": self.score, "p_now": self.p_now, "p_r": self.p_r,
                "cost_s": self.cost_s, "reason": self.reason}


def n_cands_bin(n: int) -> str:
    return "1" if n <= 1 else ("2" if n == 2 else "3+")


def p_now(ob: ObjectBelief, table: CapabilityTable) -> float:
    return table.predict("GroundHome.right", {"status": ob.status, "name_class": ob.name_class})["p"]


def _next_view(options: Options, counters: Counters):
    for name in ORDER:
        for vname, tier, avail in options.views:
            if vname == name and avail and vname not in counters.views_taken:
                return vname, tier
    return None, None


def _ask_action(ob, table, counters, options, budget, ask_cost, p0, reason) -> Action | None:
    if options.ask_allowed and options.ask_visible and counters.questions < budget.questions_per_target:
        p_r = table.predict("AskUser.right", {})["p"]
        return Action("AskUser", ob.name, {"kind": "which"}, (p_r - p0) / ask_cost, p0, p_r, ask_cost, reason)
    return None


def choose_next(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool) -> Action:
    if ob.status == "absent":
        if not counters.searched and options.views:
            return Action("ObserveView", ob.name, {"search": True}, None, None, None, table.cost("ObserveView"), "absent: one view to bring the region into frame")
        if options.ask_allowed and counters.questions < budget.questions_per_target:
            return Action("AskUser", ob.name, {"kind": "on_table"}, None, None, None, ask_cost, "absent after a search")
        return Action("Infeasible", ob.name, {}, None, None, None, None, "absent: no view, no question left")
    if ob.status == "confirmed":
        return Action("Act", ob.name, {}, None, p_now(ob, table), None, None, "confirmed")
    p0 = p_now(ob, table)
    n_live = len(ob.cands_for_marking())
    scored = []
    if counters.resolutions < budget.resolution_actions:
        if not counters.verified:
            cond = {"n_cands": n_cands_bin(n_live), "all_visible": options.all_visible}
            p_r = table.predict("VerifyMarked.resolves", cond)["p"] * table.predict("VerifyMarked.right", cond)["p"]
            cost = table.cost("VerifyMarked")
            scored.append(Action("VerifyMarked", ob.name, dict(cond), (p_r - p0) / cost, p0, p_r, cost, "cheapest second witness"))
        vname, tier = _next_view(options, counters)
        if vname is not None:
            cond = {"tier": tier}
            p_r = table.predict("ObserveView.resolves", cond)["p"] * table.predict("ObserveView.right", cond)["p"]
            cost = table.cost("ObserveView")
            scored.append(Action("ObserveView", ob.name, {"view": vname, "tier": tier}, (p_r - p0) / cost, p0, p_r, cost, "a view from another pose"))
    ask_ok = options.ask_allowed and options.ask_visible and counters.questions < budget.questions_per_target and (confusable or p0 < 0.5)
    if ask_ok:
        p_r = table.predict("AskUser.right", {})["p"]
        scored.append(Action("AskUser", ob.name, {"kind": "which"}, (p_r - p0) / ask_cost, p0, p_r, ask_cost, "the task giver settles it"))
    positive = [a for a in scored if a.score is not None and a.score > 0]
    if positive:
        return max(positive, key=lambda a: a.score)
    ask = _ask_action(ob, table, counters, options, budget, ask_cost, p0, "budget exhausted") if (confusable or p0 < 0.5) else None
    if ask is not None:
        return ask
    return Action("ActRaised", ob.name, {"min_verdict_weight": 0.9}, None, p0, None, None, "budget exhausted, no question allowed: act on the leader, verification raised")


def fixed_order_policy(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool) -> Action:
    """Stage 1's rule for the ablation: views in family order until confirmed, then the task giver, then act."""
    if ob.status in ("confirmed", "absent"):
        return choose_next(ob, table, counters, options, budget, ask_cost, confusable)
    vname, tier = _next_view(options, counters)
    if vname is not None:
        return Action("ObserveView", ob.name, {"view": vname, "tier": tier}, None, p_now(ob, table), None, table.cost("ObserveView"), "fixed order")
    ask = _ask_action(ob, table, counters, options, budget, ask_cost, p_now(ob, table), "fixed order: views exhausted")
    return ask if ask is not None else Action("ActRaised", ob.name, {"min_verdict_weight": 0.9}, None, p_now(ob, table), None, None, "fixed order: nothing left")
```

- [ ] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_decide.py -q`
Expected: 11 passed. If `test_contested_prefers_the_cheap_marked_question_first` fails because the priors make the view's score higher, the plan is wrong, not the test: check the arithmetic with the priors file (VerifyMarked: 0.60 x 0.90 = 0.54 over 1.2 s; ObserveView: 0.86 x 0.76 = 0.65 over 3.5 s; p_now contested 0.30: scores 0.20 against 0.10) and report.

- [ ] **Step 5: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-7`

