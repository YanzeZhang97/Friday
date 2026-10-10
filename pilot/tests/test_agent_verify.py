# pilot/tests/test_agent_verify.py
import pytest
from cap_pilot.agent.verify import Evidence, Verdict, verdict_from, identity_weight, WEIGHTS, Reliabilities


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


def test_learned_reliabilities_default_to_declared_and_learn():
    """Commit 2 (spec v1.2 2.3): without a table the declared weights apply; over a table the yes/no sources' weights are Beta means with the declared
    values as priors and move with (statement, verdict) pairs; human, physical and agreement stay declared."""
    import os
    from cap_pilot.agent.capability import CapabilityTable, load_priors
    HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    t = CapabilityTable(load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")), "t"); rel = Reliabilities(t)
    assert rel.weight("vlm_yesno_wrist", "no") == pytest.approx(0.5) and rel.weight("vlm_yesno_agent", "yes") == pytest.approx(0.0) and rel.weight("human", "yes") == 1.0 and rel.weight("agreement") == 0.8
    assert Reliabilities(None).weight("vlm_yesno_wrist", "no") == 0.5
    for _ in range(50):
        rel.observe("vlm_yesno_wrist", "no", True)                 # the wrist's "no" kept agreeing with the verdict: (5 + 50) / 60
    assert rel.weight("vlm_yesno_wrist", "no") == pytest.approx(55 / 60) and rel.weight("vlm_yesno_wrist", "yes") == pytest.approx(0.5)
    v = verdict_from([_phys(True), Evidence("vlm_yesno_wrist", {"answer": "no"})], "placed", rel=rel)
    assert v.outcome == "ambiguous" and v.weight == pytest.approx(55 / 60)
    assert verdict_from([_phys(True), Evidence("vlm_yesno_wrist", {"answer": "no"})], "placed").weight == 0.5          # no table: the declared weight
    for _ in range(50):
        rel.observe("vlm_yesno_wrist", "yes", True)
    assert identity_weight([Evidence("vlm_yesno_wrist", {"answer": "yes"})], rel) == pytest.approx(55 / 60) and identity_weight([Evidence("vlm_yesno_wrist", {"answer": "yes"})]) == 0.5
    assert rel.observe("human", "yes", True) is None
