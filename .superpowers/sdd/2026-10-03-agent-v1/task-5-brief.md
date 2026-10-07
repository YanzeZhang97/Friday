### Task 5: Verdicts (`agent/verify.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/verify.py`
- Test: `pilot/tests/test_agent_verify.py`

**Interfaces:**
- Produces: `WEIGHTS = {"physical": 1.0, "human": 1.0, "agreement": 0.8, "vlm_yesno_wrist": 0.5, "vlm_yesno_agent": 0.0}`; `identity_weight(evidence) -> float` (strongest identity witness: human yes 1.0, agreement confirmed 0.8, wrist yes 0.5, else 0.0); `Evidence(kind: str, payload: dict)` with `.reliability` (looked up from `WEIGHTS`), `.to_dict()`; `Verdict(outcome: str, evidence: list, weight: float, reason: str = "", identity_weight: float = 0.0)` with `.to_dict()`; `verdict_from(evidence: list, postcondition: str) -> Verdict` for postconditions `"placed"` (after Act) and `"identity"` (after a resolution). The function sees evidence and the postcondition only, never the decision that produced them (spec Section 3.8).

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_agent_verify.py
import pytest
from cap_pilot.agent.verify import Evidence, Verdict, verdict_from, identity_weight, WEIGHTS


def _phys(placed, closed_on_nothing=False, held=True, stage=None):
    return Evidence("physical", {"placed": placed, "closed_on_nothing": closed_on_nothing, "held_after_lift": held, "failure_stage": stage})


def test_weights_are_the_spec_values():
    assert WEIGHTS == {"physical": 1.0, "human": 1.0, "agreement": 0.8, "vlm_yesno_wrist": 0.5, "vlm_yesno_agent": 0.0}
    assert Evidence("vlm_yesno_agent", {"answer": "no"}).reliability == 0.0


def test_placed_without_identity_doubt_is_success():
    v = verdict_from([_phys(True)], "placed")
    assert v.outcome == "success" and v.weight == 1.0


def test_not_placed_is_failure_with_stage():
    v = verdict_from([_phys(False, stage="lift")], "placed")
    assert v.outcome == "failure" and v.weight == 1.0 and "lift" in v.reason


def test_closed_on_nothing_is_failure_refuting():
    v = verdict_from([_phys(False, closed_on_nothing=True, held=False, stage="grasp_exec")], "placed")
    assert v.outcome == "failure" and v.reason.startswith("closed_on_nothing")


def test_placed_but_wrist_says_no_is_ambiguous_at_half_weight():
    v = verdict_from([_phys(True), Evidence("vlm_yesno_wrist", {"answer": "no"})], "placed")
    assert v.outcome == "ambiguous" and v.weight == 0.5


def test_agent_camera_no_carries_no_weight():
    v = verdict_from([_phys(True), Evidence("vlm_yesno_agent", {"answer": "no"})], "placed")
    assert v.outcome == "success" and v.weight == 1.0


def test_human_overrides():
    assert verdict_from([_phys(True), Evidence("human", {"answer": "no"})], "placed").outcome == "failure"
    assert verdict_from([_phys(True), Evidence("vlm_yesno_wrist", {"answer": "no"}), Evidence("human", {"answer": "yes"})], "placed").outcome == "success"


def test_identity_postcondition_uses_agreement():
    assert verdict_from([Evidence("agreement", {"status": "confirmed"})], "identity").outcome == "success"
    v = verdict_from([Evidence("agreement", {"status": "contested"})], "identity")
    assert v.outcome == "ambiguous" and v.weight == pytest.approx(0.8)
    assert verdict_from([], "identity").outcome == "ambiguous"


def test_identity_weight_tracks_the_strongest_identity_witness():
    assert verdict_from([_phys(True)], "placed").identity_weight == 0.0                       # a placement says nothing about identity
    assert verdict_from([_phys(True), Evidence("agreement", {"status": "confirmed"})], "placed").identity_weight == 0.8
    assert verdict_from([_phys(True), Evidence("agreement", {"status": "contested"}), Evidence("vlm_yesno_wrist", {"answer": "yes"})], "placed").identity_weight == 0.5
    assert identity_weight([Evidence("vlm_yesno_agent", {"answer": "yes"})]) == 0.0
    v = verdict_from([_phys(True), Evidence("human", {"answer": "yes"})], "placed")
    assert v.identity_weight == 1.0 and v.to_dict()["identity_weight"] == 1.0


def test_verdict_to_dict_is_json_safe_and_guarded():
    import json
    from cap_pilot.agent.persist import guard_record
    d = verdict_from([_phys(True), Evidence("vlm_yesno_agent", {"answer": "no"})], "placed").to_dict()
    guard_record(d, "verdict")
    back = json.loads(json.dumps(d))
    assert back == d and set(back) == {"outcome", "evidence", "weight", "reason", "identity_weight"} and [e["kind"] for e in back["evidence"]] == ["physical", "vlm_yesno_agent"]
    assert set(back["evidence"][0]) == {"kind", "payload", "reliability"} and back["evidence"][1]["reliability"] == 0.0 and back["outcome"] == "success"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_verify.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `verify.py`**

```python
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
```

- [ ] **Step 4: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_verify.py -q`
Expected: 10 passed.

- [ ] **Step 5: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-5`

