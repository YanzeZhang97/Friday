# pilot/tests/test_agent_capability.py
import json, os, pytest
from itertools import combinations
from cap_pilot.agent.capability import CapabilityTable, CapabilityReadOnly, N0, load_priors

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")


def _table():
    return CapabilityTable(load_priors(PRIORS), version="test")


def test_priors_file_has_every_routine_and_spec_values():
    pri = load_priors(PRIORS)
    routines = {e["routine"] for e in pri["entries"]}
    assert {"GroundHome.right", "VerifyMarked.resolves", "VerifyMarked.right", "ObserveView.resolves", "ObserveView.right", "ObserveView.available",
            "AskUser.right", "Act.success", "YesNoCheck.detect"} <= routines
    t = _table()
    assert t.predict("GroundHome.right", {"status": "confirmed", "name_class": "plain"})["p"] == pytest.approx(0.94)
    assert t.predict("GroundHome.right", {"status": "confirmed", "name_class": "confusable_unbound"})["p"] == pytest.approx(0.60)
    assert t.predict("GroundHome.right", {"status": "confirmed", "name_class": "bound"})["p"] == pytest.approx(0.94)
    assert t.predict("GroundHome.right", {"status": "unverified", "name_class": "plain"})["p"] == pytest.approx(0.30)
    assert t.predict("VerifyMarked.right", {"n_cands": "2", "all_visible": True})["p"] == pytest.approx(0.90)
    assert t.predict("VerifyMarked.right", {"n_cands": "1", "all_visible": False})["p"] == pytest.approx(0.60)
    assert t.cost("AskUser") == 30.0 and t.cost("VerifyMarked") == 1.2 and t.cost("ObserveView") == 3.5


def test_priors_file_has_no_equal_length_rows_that_can_both_match():
    """prior_for resolves equal-length matches by file order; the shipped file must never depend on that order: two rows of one routine with the
    same number of keys must disagree on a shared key."""
    entries = load_priors(PRIORS)["entries"]
    for a, b in combinations(entries, 2):
        if a["routine"] != b["routine"] or len(a["condition"]) != len(b["condition"]):
            continue
        assert any(k in b["condition"] and str(b["condition"][k]) != str(v) for k, v in a["condition"].items()), (a, b)


def test_predict_unknown_key_uses_default_prior():
    t = _table()
    r = t.predict("VerifyMarked.right", {"n_cands": "7", "all_visible": "maybe"})
    assert r["known"] is False and r["n"] == N0 and 0.0 < r["p"] < 1.0 and r["p10"] < r["p"]


def test_most_specific_prior_wins():
    t = CapabilityTable({"costs_s": {"R": 1.0}, "entries": [{"routine": "R.x", "condition": {}, "p": 0.5}, {"routine": "R.x", "condition": {"a": 1}, "p": 0.8},
                                                            {"routine": "R.x", "condition": {"a": 1, "b": 2}, "p": 0.2}]}, version="t")
    assert t.predict("R.x", {"a": 1, "b": 3})["p"] == pytest.approx(0.8)
    assert t.predict("R.x", {"a": 1, "b": 2})["p"] == pytest.approx(0.2)
    assert t.predict("R.x", {"a": 9})["p"] == pytest.approx(0.5)


def test_update_is_weighted_and_moves_the_mean():
    t = _table()
    cond = {"n_cands": "2", "all_visible": True}
    before = t.predict("VerifyMarked.right", cond)
    out = t.update("VerifyMarked.right", cond, success=False, weight=0.8)
    after = t.predict("VerifyMarked.right", cond)
    assert out["p_before"] == pytest.approx(before["p"]) and after["p"] < before["p"] and after["n"] == pytest.approx(N0 + 0.8) and after["known"] is True
    t.update("VerifyMarked.right", cond, success=True, weight=0.0)
    assert t.predict("VerifyMarked.right", cond)["n"] == pytest.approx(N0 + 0.8)


def test_round_trip_and_read_only():
    t = _table(); cond = {"tier": "S"}
    t.update("ObserveView.available", cond, True, 1.0)
    d = json.loads(json.dumps(t.to_dict()))
    t2 = CapabilityTable.from_dict(d)
    assert t2.predict("ObserveView.available", cond) == t.predict("ObserveView.available", cond) and t2.version == "test"
    t2.read_only = True
    with pytest.raises(CapabilityReadOnly):
        t2.update("ObserveView.available", cond, True, 1.0)


def test_key_is_order_independent():
    assert CapabilityTable.key("R.x", {"b": 2, "a": 1}) == CapabilityTable.key("R.x", {"a": 1, "b": 2}) == "R.x|a=1,b=2"


def test_boundary_prior_has_a_finite_p10():
    r = _table().predict("AskUser.right", {})                      # prior 1.0 -> Beta(N0, 0): a point mass, not a NaN quantile
    assert r["p"] == 1.0 and r["p10"] == 1.0 and r["known"] is False


def test_to_dict_entries_are_records_that_pass_the_truth_guard():
    from cap_pilot.amodal import _guard_names
    t = _table(); t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 0.8)
    d = t.to_dict()
    assert isinstance(d["entries"], list) and d["entries"][0]["key"] == "VerifyMarked.right|all_visible=True,n_cands=2"
    def keys(x):
        if isinstance(x, dict):
            for k, v in x.items():
                yield k; yield from keys(v)
        elif isinstance(x, list):
            for v in x:
                yield from keys(v)
    _guard_names(list(keys(d)), "table keys")                      # the key string lives in a value, so the guard passes
    assert CapabilityTable.from_dict(json.loads(json.dumps(d))).entries == t.entries


def test_learned_cost_runs_a_mean_and_falls_back_to_declared():
    """Commit 2, Task 1 (spec 2.2): the cost of a routine is the running mean of the seconds the loop measured for it, with the declared charge as the
    fallback; costs follow the memory switches (a routine of a kind switched off learns no cost) and the read-only rule."""
    t = _table()
    assert t.cost("Act") == 0.0 and t.cost("VerifyMarked") == 1.2
    assert t.observe_cost("Act", 10.0)["n"] == 1 and t.observe_cost("Act", 14.0)["mean"] == pytest.approx(12.0)
    assert t.cost("Act") == pytest.approx(12.0) and t.cost("Act.release") == pytest.approx(12.0) and t.cost("VerifyMarked") == 1.2
    d = json.loads(json.dumps(t.to_dict()))
    assert "costs" in d and CapabilityTable.from_dict(d).cost("Act") == pytest.approx(12.0)
    t.off_routines = {"Act"}
    assert t.observe_cost("Act", 99.0) is None and t.cost("Act") == 0.0                       # switched off: the declared charge, nothing written
    t.off_routines = set(); t.read_only = True
    with pytest.raises(CapabilityReadOnly):
        t.observe_cost("Act", 1.0)


def test_phase_entries_have_declared_priors():
    """Commit 2, Task 1: the body entries per phase class (spec 2.2) exist with declared levels and the planner-conclusion / shape-bin keys."""
    t = _table()
    for phase, p in (("engage", 0.88), ("actuate", 0.97), ("release", 0.88), ("post", 1.0)):
        r = t.predict(f"Act.{phase}", {"conclusion": "ok", "shape_bin": "flat"})
        assert r["p"] == pytest.approx(p) and r["known"] is False
    assert t.predict("Act.engage", {"conclusion": "blocked1", "shape_bin": "tall"})["p"] == pytest.approx(0.88)
