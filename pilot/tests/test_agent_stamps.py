import json, os
import pytest
from cap_pilot.agent import stamps as ST
from cap_pilot.agent.registry import DEFAULT
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.persist import Store

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
CUR = ST.current_stamps("c1", "e1", "p1", "sam3=a;molmo=b", "scene1", "living-room pick-and-place", ("P1", "P2", "P3", "P4"))


def _table():
    t = CapabilityTable(PRIORS, "v")
    t.update("Act.success", {"shape_bin": "flat", "clearance_bin": "near"}, True, 1.0)
    t.update("VerifyMarked.resolves", {"n_cands": "2", "all_visible": True}, False, 1.0)
    return t


def test_current_stamps_and_entry_stamps():
    assert tuple(CUR) == ST.STAMP_KEYS and CUR["body"] == "e1|c1" and CUR["tool"] == "sam3=a;molmo=b|p1" and CUR["privileges"] == ["P1", "P2", "P3", "P4"]
    es = ST.entry_stamps(_table().entries, DEFAULT, CUR)
    k = "Act.success|clearance_bin=near,shape_bin=flat"
    assert es[k]["kind"] == "B" and es[k]["n"] == 11.0 and es[k]["status"] == "tentative" and es[k]["decisions_changed"] == 0 and es[k]["stamps"] == CUR
    assert es["VerifyMarked.resolves|all_visible=True,n_cands=2"]["kind"] == "T" and "confirmed" in es["VerifyMarked.resolves|all_visible=True,n_cands=2"]["event"]


def test_read_rule():
    e = {"kind": "B", "stamps": dict(CUR)}
    assert ST.read_rule(e, CUR) == "use"
    assert ST.read_rule(e, {**CUR, "env": "scene2"}) == "weak_prior"              # another stamp differs: weak prior
    assert ST.read_rule(e, {**CUR, "body": "other"}) == "ignore"                  # the kind's own stamp differs: not read
    assert ST.read_rule({"kind": "T", "stamps": dict(CUR)}, {**CUR, "tool": "x"}) == "ignore" and ST.read_rule({"kind": "T", "stamps": dict(CUR)}, {**CUR, "body": "x"}) == "weak_prior"
    assert ST.read_rule({"kind": None, "stamps": dict(CUR)}, {**CUR, "family": "k"}) == "weak_prior"


def test_store_round_trip_and_capability_bytes_unchanged(tmp_path):
    st = Store(str(tmp_path), "v", "scene1"); t = _table(); st.save_table(t)
    before = open(tmp_path / "capability.json", "rb").read()
    st.save_stamps(ST.entry_stamps(t.entries, DEFAULT, CUR), CUR)
    assert open(tmp_path / "capability.json", "rb").read() == before
    side = st.load_stamps()
    assert side["version"] == "v" and side["environment_id"] == "scene1" and side["current"] == CUR and set(side["entries"]) == set(t.entries)
    assert ST.read_rule_report(side, CUR) == {"use": 2, "weak_prior": 0, "ignore": 0, "no_sidecar": False}
    assert ST.read_rule_report(side, {**CUR, "tool": "z"}) == {"use": 0, "weak_prior": 1, "ignore": 1, "no_sidecar": False}
    assert ST.read_rule_report(None, CUR) == {"use": 0, "weak_prior": 0, "ignore": 0, "no_sidecar": True}
    assert Store(str(tmp_path / "empty"), "v", "scene1").load_stamps() is None


def test_store_init_without_sidecar_reports_and_runs(tmp_path):
    """A --store-init from v1.1 (another version, no stamps.json): the table loads read-only, the report says no sidecar; nothing raises."""
    old = Store(str(tmp_path / "old"), "v11", "scene1"); old.save_table(_table())
    new = Store(str(tmp_path / "old"), "v12", "scene1"); t = new.load_table(PRIORS)
    assert t.read_only and new.status["table"] == "read_only" and new.load_stamps() is None
    assert ST.read_rule_report(new.load_stamps(), CUR)["no_sidecar"] is True
