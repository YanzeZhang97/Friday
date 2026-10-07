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
    weight: float
    reason: str = ""

    def to_dict(self) -> dict:
        return {"outcome": self.outcome, "evidence": [e.to_dict() for e in self.evidence], "weight": float(self.weight), "reason": self.reason}


def verdict_from(evidence: list, postcondition: str) -> Verdict:
    human = [e for e in evidence if e.kind == "human"]
    if human:
        ans = human[-1].payload.get("answer")
        if ans in ("yes", "no"):
            return Verdict("success" if ans == "yes" else "failure", evidence, 1.0, f"human:{ans}")
    if postcondition == "placed":
        phys = [e for e in evidence if e.kind == "physical"]
        if not phys:
            return Verdict("ambiguous", evidence, 0.0, "no physical evidence")
        p = phys[-1].payload
        if p.get("closed_on_nothing"):
            return Verdict("failure", evidence, 1.0, "closed_on_nothing")
        if not p.get("placed"):
            return Verdict("failure", evidence, 1.0, f"not placed: {p.get('failure_stage')}")
        doubts = [e for e in evidence if e.kind.startswith("vlm_yesno") and e.payload.get("answer") == "no" and e.reliability > 0]
        if doubts:
            return Verdict("ambiguous", evidence, max(e.reliability for e in doubts), "placed but the close camera says no")
        return Verdict("success", evidence, 1.0, "placed")
    if postcondition == "identity":
        agree = [e for e in evidence if e.kind == "agreement"]
        if agree and agree[-1].payload.get("status") == "confirmed":
            return Verdict("success", evidence, WEIGHTS["agreement"], "confirmed by agreement")
        return Verdict("ambiguous", evidence, WEIGHTS["agreement"] if agree else 0.0, "not confirmed")
    raise ValueError(f"unknown postcondition {postcondition}")
