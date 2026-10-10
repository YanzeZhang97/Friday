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
    views: list                 # [(name, tier, offered)] in ORDER; offered = not yet taken in this step (availability is found at the view's IK check, spec 4.4)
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


def _traced(trace, action):
    """The episode log's decision trace (store/episodes.jsonl): every candidate the policy weighed, the chosen one included; `trace=None` records nothing."""
    if trace is not None and action is not None:
        trace.append({"routine": action.routine, "params": dict(action.params), "score": action.score, "p_now": action.p_now, "p_r": action.p_r, "cost_s": action.cost_s, "reason": action.reason})
    return action


def choose_next(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    if ob.status == "absent":
        if not counters.searched and options.views:
            return _traced(trace, Action("ObserveView", ob.name, {"search": True}, None, None, None, table.cost("ObserveView"), "absent: one view to bring the region into frame"))
        if options.ask_allowed and counters.questions < budget.questions_per_target:
            return _traced(trace, Action("AskUser", ob.name, {"kind": "on_table"}, None, None, None, ask_cost, "absent after a search"))
        return _traced(trace, Action("Infeasible", ob.name, {}, None, None, None, None, "absent: no view, no question left"))
    if ob.status == "confirmed":
        return _traced(trace, Action("Act", ob.name, {}, None, p_now(ob, table), None, None, "confirmed"))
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
    for a in scored:
        _traced(trace, a)
    positive = [a for a in scored if a.score is not None and a.score > 0]
    if positive:
        return max(positive, key=lambda a: a.score)                                   # traced above with the rest of `scored`
    ask = _ask_action(ob, table, counters, options, budget, ask_cost, p0, "budget exhausted") if (confusable or p0 < 0.5) else None
    if ask is not None:
        return _traced(trace, ask)
    return _traced(trace, Action("ActRaised", ob.name, {"min_verdict_weight": 0.9}, None, p0, None, None, "budget exhausted, no question allowed: act on the leader, verification raised"))


def fixed_order_policy(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    """Stage 1's rule for the ablation: views in family order until confirmed, then the task giver, then act."""
    if ob.status in ("confirmed", "absent"):
        return choose_next(ob, table, counters, options, budget, ask_cost, confusable, trace=trace)
    vname, tier = _next_view(options, counters)
    if vname is not None:
        return _traced(trace, Action("ObserveView", ob.name, {"view": vname, "tier": tier}, None, p_now(ob, table), None, table.cost("ObserveView"), "fixed order"))
    ask = _ask_action(ob, table, counters, options, budget, ask_cost, p_now(ob, table), "fixed order: views exhausted")
    return _traced(trace, ask if ask is not None else Action("ActRaised", ob.name, {"min_verdict_weight": 0.9}, None, p_now(ob, table), None, None, "fixed order: nothing left"))
