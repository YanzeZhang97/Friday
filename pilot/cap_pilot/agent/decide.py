"""The decision policy. Commit 2 (spec v1.2 §3, D15): `choose_next` ranks the options by predicted success first (ties within EPS), then by the expected
number of questions (a check counts as fewer questions than a question only when its learned resolve probability is solid: >= EPS_Q with N_MIN uses),
then by expected time; a question is offered only while the target is contested or unverified and its budget remains; otherwise the agent acts and
verifies by the outcome (ActRaised). The v1.1 expected-value score is kept as `choose_next_v11` (policy "ev-v11", an ablation); the fixed-order
ablation is unchanged. λ appears nowhere here (D15)."""
from __future__ import annotations
from dataclasses import dataclass, field
from cap_pilot.observe import ORDER
from cap_pilot.agent.belief import ObjectBelief
from cap_pilot.agent.capability import CapabilityTable, N0

EPS = 0.02            # success margin within which options tie (spec §3 step 1; D20 default)
EPS_Q = 0.05          # a check "counts as fewer questions" when its learned resolve probability is at least this ... (step 2)
N_MIN = 5             # ... with at least this many learned uses
RAISED_BAR = 0.9      # ActRaised: the identity weight a non-human source must reach (learned reliability, Task 3)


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
    q_exp: float | None = None          # expected questions of the option (commit 2, D15 step 2)
    t_exp: float | None = None          # expected time of the option to the end of the step (step 3)

    def to_dict(self) -> dict:
        return {"routine": self.routine, "target": self.target, "params": dict(self.params), "score": self.score, "p_now": self.p_now, "p_r": self.p_r,
                "cost_s": self.cost_s, "reason": self.reason, "q_exp": self.q_exp, "t_exp": self.t_exp}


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


def choose_next_v11(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    """The v1.1 rule (spec v1 Section 4): (p_r - p0) / cost over the resolution routines; kept as the ablation policy "ev-v11"."""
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


def p_act(ob: ObjectBelief, table: CapabilityTable, conclusion: str = "ok") -> float:
    """P(Act.success) for the leader's shape bin under a planner conclusion (the Act key of spec v1.2 §2.2)."""
    lead = ob.leader()[0]
    return table.predict("Act.success", {"conclusion": conclusion, "shape_bin": (lead.shape_bin if lead else None)})["p"]


def _solid_check(pred: dict) -> bool:
    """A check counts as fewer questions than a question when its learned resolve probability is >= EPS_Q with N_MIN learned uses (spec §3 step 2)."""
    return bool(pred["known"]) and (float(pred["n"]) - N0) >= N_MIN and float(pred["p"]) >= EPS_Q


def rank(cands: list) -> Action:
    """Spec §3: the highest predicted success; ties within EPS go to the fewer expected questions; then the smaller expected time; then the declared order."""
    order = {"VerifyMarked": 0, "ObserveView": 1, "AskUser": 2, "Act": 3}
    best = max(a.score for a in cands)
    tied = [a for a in cands if a.score >= best - EPS]
    q_min = min(a.q_exp for a in tied); tied = [a for a in tied if a.q_exp == q_min]
    t_min = min(a.t_exp for a in tied); tied = [a for a in tied if a.t_exp == t_min]
    return min(tied, key=lambda a: order.get(a.routine, 9))


REMEDIES = ("verify_then_retry", "clear_nearest_blocker")      # the remedies of a blocked act in the declared order (commit 5): the cheaper check first on a full tie


def choose_remedy(table: CapabilityTable, target: str, sigma: dict, n_blocked: int) -> tuple:
    """Commit 5 (spec v1.2 §2.2: which handler is tried first after a failure signature is learned from the handlers' entries; A's review R-5). The two
    remedies of `blocked` ranked by `rank` on their own entries at σ: success first (ties within EPS), then expected questions (none for either), then
    expected time — the neighbours' checks at the check's charge each, the relocation at its measured seconds (the declared 16 s before a run's first).
    At the prior (0.5 each) the check runs first; the relocation runs where the memory has seen the check fail at σ. Returns (chosen, candidates)."""
    cands = []
    for name in REMEDIES:
        pred = table.predict(f"Handler.{name}.success", sigma)
        t = n_blocked * table.cost("VerifyMarked") if name == "verify_then_retry" else table.cost("Handler")
        cands.append(Action(name, target, {"sigma": dict(sigma)}, score=float(pred["p"]), p_now=float(pred["p"]), cost_s=float(t), reason=("known" if pred["known"] else "prior"), q_exp=0.0, t_exp=float(t)))
    return rank(cands), cands


def choose_next(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    """Commit 2 (spec v1.2 §3, D15). The absent and confirmed paths are the v1.1 ones; for a contested or unverified target the options are act now,
    the marked check, the next view and (while the budget remains) the question, each with its predicted success to the end of the step
    (identity x Act), its expected questions and its expected time; `rank` applies the lexicographic rule. Acting on an unconfirmed leader is
    ActRaised (verification raised to RAISED_BAR)."""
    if ob.status in ("absent", "confirmed"):
        return choose_next_v11(ob, table, counters, options, budget, ask_cost, confusable, trace=trace)
    p0 = p_now(ob, table); pa = p_act(ob, table)
    n_live = len(ob.cands_for_marking())
    t_act = table.cost("YesNoCheck") + table.cost("Act")
    cands = [Action("Act", ob.name, {}, p0 * pa, p0, p0, table.cost("Act"), "act on the leader, verification raised", q_exp=0.0, t_exp=t_act)]
    if counters.resolutions < budget.resolution_actions:
        if not counters.verified:
            cond = {"n_cands": n_cands_bin(n_live), "all_visible": options.all_visible}
            res = table.predict("VerifyMarked.resolves", cond); right = table.predict("VerifyMarked.right", cond)["p"]
            p_r = res["p"] * right + (1.0 - res["p"]) * p0; cost = table.cost("VerifyMarked")
            cands.append(Action("VerifyMarked", ob.name, dict(cond), p_r * pa, p0, p_r, cost, "cheapest second witness", q_exp=(0.0 if _solid_check(res) else 1.0), t_exp=cost + t_act))
        vname, tier = _next_view(options, counters)
        if vname is not None:
            cond = {"tier": tier}
            res = table.predict("ObserveView.resolves", cond); right = table.predict("ObserveView.right", cond)["p"]
            p_r = res["p"] * right + (1.0 - res["p"]) * p0; cost = table.cost("ObserveView")
            cands.append(Action("ObserveView", ob.name, {"view": vname, "tier": tier}, p_r * pa, p0, p_r, cost, "a view from another pose", q_exp=(0.0 if _solid_check(res) else 1.0), t_exp=cost + t_act))
    if options.ask_allowed and options.ask_visible and counters.questions < budget.questions_per_target:      # contested or unverified here, by construction
        p_r = table.predict("AskUser.right", {})["p"]
        cands.append(Action("AskUser", ob.name, {"kind": "which"}, p_r * pa, p0, p_r, ask_cost, "the task giver settles it", q_exp=1.0, t_exp=ask_cost + t_act))
    for a in cands:
        _traced(trace, a)
    best = rank(cands)
    if best.routine == "Act":
        best = Action("ActRaised", ob.name, {"min_verdict_weight": RAISED_BAR}, best.score, p0, best.p_r, best.cost_s, "no option raises the success beyond acting: act on the leader, verification raised", q_exp=0.0, t_exp=t_act)
        _traced(trace, best)
    return best


def fixed_order_policy(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    """Stage 1's rule for the ablation: views in family order until confirmed, then the task giver, then act."""
    if ob.status in ("confirmed", "absent"):
        return choose_next(ob, table, counters, options, budget, ask_cost, confusable, trace=trace)
    vname, tier = _next_view(options, counters)
    if vname is not None:
        return _traced(trace, Action("ObserveView", ob.name, {"view": vname, "tier": tier}, None, p_now(ob, table), None, table.cost("ObserveView"), "fixed order"))
    ask = _ask_action(ob, table, counters, options, budget, ask_cost, p_now(ob, table), "fixed order: views exhausted")
    return _traced(trace, ask if ask is not None else Action("ActRaised", ob.name, {"min_verdict_weight": 0.9}, None, p_now(ob, table), None, None, "fixed order: nothing left"))


def always_ask_policy(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    """Baseline (commit 3 Task 3; pre-declaration amendment, B-0048): every target that is not confirmed is asked about while a question is allowed,
    some candidate is visible and the per-target budget remains; otherwise the agent acts on its leader with verification raised. No check, no view.
    The absent and confirmed paths are v1.1's, as in D15. With `--ask-cost 0` and a frozen memory this is the identity-oracle arm."""
    if ob.status in ("absent", "confirmed"):
        return choose_next_v11(ob, table, counters, options, budget, ask_cost, confusable, trace=trace)
    p0 = p_now(ob, table); pa = p_act(ob, table); t_act = table.cost("YesNoCheck") + table.cost("Act")
    if options.ask_allowed and options.ask_visible and counters.questions < budget.questions_per_target:
        p_r = table.predict("AskUser.right", {})["p"]
        return _traced(trace, Action("AskUser", ob.name, {"kind": "which"}, p_r * pa, p0, p_r, ask_cost, "always ask (baseline)", q_exp=1.0, t_exp=ask_cost + t_act))
    return _traced(trace, Action("ActRaised", ob.name, {"min_verdict_weight": RAISED_BAR}, p0 * pa, p0, p0, table.cost("Act"), "no question left: act on the leader, verification raised", q_exp=0.0, t_exp=t_act))


def ask_if_contested_policy(ob: ObjectBelief, table: CapabilityTable, counters: Counters, options: Options, budget: Budget, ask_cost: float, confusable: bool, trace=None) -> Action:
    """Baseline (commit 3 Task 3): KnowNo's rule on our belief. When the prediction set holds more than one live candidate (status contested) the task
    giver is asked, while allowed, visible and within budget; a single unverified candidate is acted on with verification raised. No check, no view;
    nothing learned about when to ask. The absent and confirmed paths are v1.1's."""
    if ob.status in ("absent", "confirmed"):
        return choose_next_v11(ob, table, counters, options, budget, ask_cost, confusable, trace=trace)
    p0 = p_now(ob, table); pa = p_act(ob, table); t_act = table.cost("YesNoCheck") + table.cost("Act")
    if ob.status == "contested" and options.ask_allowed and options.ask_visible and counters.questions < budget.questions_per_target:
        p_r = table.predict("AskUser.right", {})["p"]
        return _traced(trace, Action("AskUser", ob.name, {"kind": "which"}, p_r * pa, p0, p_r, ask_cost, "the set has more than one candidate: ask (baseline)", q_exp=1.0, t_exp=ask_cost + t_act))
    return _traced(trace, Action("ActRaised", ob.name, {"min_verdict_weight": RAISED_BAR}, p0 * pa, p0, p0, table.cost("Act"), "one candidate, or no question left: act on the leader, verification raised", q_exp=0.0, t_exp=t_act))


POLICIES = {"d15": choose_next, "ev-v11": choose_next_v11, "fixed": fixed_order_policy, "always-ask": always_ask_policy, "ask-if-contested": ask_if_contested_policy}
