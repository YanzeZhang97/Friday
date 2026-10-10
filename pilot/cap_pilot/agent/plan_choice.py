"""The plan choice (commit 2, spec v1.2 §3, D15): among the plan branches of a state (direct, prepare-with-o1, prepare-with-o2) the agent predicts each
plan's success from the memory as the product of its calls' identity x Act entries, its expected number of questions and its expected time, and
chooses with the same lexicographic rule as `decide.rank`: success first (ties within EPS), fewer questions, less time, then the declared order.
Pure logic over the belief and the table; the driver passes the planner's conclusions when it has them (optional)."""
from __future__ import annotations
from dataclasses import dataclass, field
from cap_pilot.agent.decide import EPS, p_now
from cap_pilot.agent.capability import CapabilityTable


@dataclass
class PlanScore:
    plan: str
    p: float                        # predicted success of the whole plan
    q: float                        # expected questions
    t: float                        # expected time (s)
    calls: list = field(default_factory=list)
    chosen: bool = False

    def to_dict(self) -> dict:
        return {"plan": self.plan, "p": float(self.p), "q": float(self.q), "t": float(self.t), "calls": list(self.calls), "chosen": bool(self.chosen)}


def call_estimate(ob, table: CapabilityTable, ask_cost: float, ask_allowed: bool, conclusion: str = "ok") -> dict:
    """One call of a plan: identity probability (1.0 when the agent will ask: contested or unverified with a question allowed; else p_now of the status),
    Act probability under the planner's conclusion and the leader's shape bin, expected questions and time."""
    lead = ob.leader()[0]
    will_ask = ask_allowed and ob.status in ("contested", "unverified")
    p_id = 1.0 if will_ask else (p_now(ob, table) if lead is not None else 0.0)
    pa = table.predict("Act.success", {"conclusion": conclusion, "shape_bin": (lead.shape_bin if lead else None)})["p"] if lead is not None else 0.0
    t = table.cost("GroundHome") + (ask_cost if will_ask else 0.0) + table.cost("YesNoCheck") + table.cost("Act")
    return {"name": ob.name, "status": ob.status, "conclusion": conclusion, "p_identity": float(p_id), "p_act": float(pa), "p": float(p_id * pa), "q": (1.0 if will_ask else 0.0), "t": float(t)}


def choose_plan(plans: list, beliefs: dict, table: CapabilityTable, ask_cost: float, ask_allowed: bool = True, conclusions: dict | None = None) -> tuple:
    """`plans`: [(name, [(object, dest), ...])]; `beliefs`: object -> ObjectBelief; `conclusions`: {(plan, call index): "ok" | "blocked1" | "blocked2+" | "infeasible"}.
    Returns (the chosen plan's name, [PlanScore ...] in the given order with `chosen` set)."""
    scores = []
    for name, calls in plans:
        est = [call_estimate(beliefs[obj], table, ask_cost, ask_allowed, (conclusions or {}).get((name, i), "ok")) for i, (obj, _) in enumerate(calls)]
        p = 1.0
        for e in est:
            p *= e["p"]
        scores.append(PlanScore(name, p, sum(e["q"] for e in est), sum(e["t"] for e in est), est))
    best = max(s.p for s in scores)
    tied = [s for s in scores if s.p >= best - EPS]
    q_min = min(s.q for s in tied); tied = [s for s in tied if s.q == q_min]
    t_min = min(s.t for s in tied); tied = [s for s in tied if s.t == t_min]
    chosen = tied[0]                                     # the declared order breaks the last tie (direct before the preparations)
    chosen.chosen = True
    return chosen.plan, scores
