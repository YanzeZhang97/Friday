"""Verdicts (spec Sections 3.8 and 5): evidence of several kinds with fixed reliabilities, combined into success / failure / ambiguous for a postcondition.
Blind to the decision: this module receives evidence and the postcondition only."""
from __future__ import annotations
from dataclasses import dataclass, field

WEIGHTS = {"physical": 1.0, "human": 1.0, "agreement": 0.8, "vlm_yesno_wrist": 0.5, "vlm_yesno_agent": 0.0}


@dataclass
class Evidence:
    kind: str
    payload: dict = field(default_factory=dict)

    @property
    def reliability(self) -> float:
        return WEIGHTS[self.kind]

    def to_dict(self) -> dict:
        return {"kind": self.kind, "payload": dict(self.payload), "reliability": self.reliability}


@dataclass
class Verdict:
    outcome: str
    evidence: list
    weight: float                      # reliability of the outcome itself (physical 1.0, human 1.0, a wrist doubt 0.5)
    reason: str = ""
    identity_weight: float = 0.0       # reliability of the strongest witness that the acted object IS the named one (identity_weight())

    def to_dict(self) -> dict:
        return {"outcome": self.outcome, "evidence": [e.to_dict() for e in self.evidence], "weight": float(self.weight), "reason": self.reason,
                "identity_weight": float(self.identity_weight)}


def identity_weight(evidence: list) -> float:
    """The reliability of the strongest evidence that the acted object is the named one: a human 'yes' (1.0), an agreement item with status
    confirmed (0.8), a yes/no 'yes' from the wrist camera (0.5; the agent camera's weight is 0). Physical evidence says nothing about identity, so a
    placed outcome alone has identity weight 0.0 (spec 4.4: the raised threshold and the identity updates read this, not the physical weight)."""
    w = 0.0
    for e in evidence:
        if e.kind == "human" and e.payload.get("answer") == "yes":
            w = max(w, e.reliability)
        elif e.kind == "agreement" and e.payload.get("status") == "confirmed":
            w = max(w, e.reliability)
        elif e.kind.startswith("vlm_yesno") and e.payload.get("answer") == "yes":
            w = max(w, e.reliability)
    return float(w)


def verdict_from(evidence: list, postcondition: str) -> Verdict:
    """Human yes/no first; for `placed`: closed on nothing and not placed are failures, a wrist 'no' makes a placed outcome ambiguous at the wrist
    weight, else success; `identity` reads the agreement item. Every verdict carries identity_weight(evidence)."""
    iw = identity_weight(evidence)
    human = [e for e in evidence if e.kind == "human"]
    if human:
        ans = human[-1].payload.get("answer")
        if ans in ("yes", "no"):
            return Verdict("success" if ans == "yes" else "failure", evidence, 1.0, f"human:{ans}", iw)
    if postcondition == "placed":
        phys = [e for e in evidence if e.kind == "physical"]
        if not phys:
            return Verdict("ambiguous", evidence, 0.0, "no physical evidence", iw)
        p = phys[-1].payload
        if p.get("closed_on_nothing"):
            return Verdict("failure", evidence, 1.0, "closed_on_nothing", iw)
        if not p.get("placed"):
            return Verdict("failure", evidence, 1.0, f"not placed: {p.get('failure_stage')}", iw)
        doubts = [e for e in evidence if e.kind.startswith("vlm_yesno") and e.payload.get("answer") == "no" and e.reliability > 0]
        if doubts:
            return Verdict("ambiguous", evidence, max(e.reliability for e in doubts), "placed but the close camera says no", iw)
        return Verdict("success", evidence, 1.0, "placed", iw)
    if postcondition == "identity":
        agree = [e for e in evidence if e.kind == "agreement"]
        if agree and agree[-1].payload.get("status") == "confirmed":
            return Verdict("success", evidence, WEIGHTS["agreement"], "confirmed by agreement", iw)
        return Verdict("ambiguous", evidence, WEIGHTS["agreement"] if agree else 0.0, "not confirmed", iw)
    raise ValueError(f"unknown postcondition {postcondition}")
