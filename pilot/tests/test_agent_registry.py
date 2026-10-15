import json, os, re
import pytest
from cap_pilot.agent import registry as REG
from cap_pilot.agent import routines as R

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = json.load(open(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")))
SKILL_NAMES = ("ground_home", "verify_marked", "observe_view", "ask_user", "clarify_pair", "yes_no_check", "plan_state", "act", "learn_from_contact", "reperceive_then_grasp", "clear_nearest_blocker", "verify_then_retry")   # commit 5: the v1.1 blocked remedy as a named skill


def test_every_skill_is_a_routine_and_resolves_at_call_time(monkeypatch):
    reg = REG.Registry()
    assert tuple(reg.specs) == SKILL_NAMES and all(callable(getattr(R, n)) for n in SKILL_NAMES)
    monkeypatch.setattr(R, "act", lambda *a, **k: ("patched", a, k))
    assert reg.call("act", 1, 2, refit=False) == ("patched", (1, 2), {"refit": False})
    with pytest.raises(KeyError):
        reg.call("view_plan")


def test_entries_cover_the_priors_file_exactly_once():
    reg = REG.Registry()
    declared = [e for s in reg.specs.values() for e in s.entries]
    assert len(declared) == len(set(declared))
    assert set(declared) == {e["routine"] for e in PRIORS["entries"]}
    for s in reg.specs.values():
        assert s.cost_key is None or s.cost_key in PRIORS["costs_s"]
        assert all(e in s.events for e in s.entries)


def test_kinds():
    reg = REG.Registry()
    assert reg.kind_of_entry("Act.success|clearance_bin=near,shape_bin=flat") == "B" and reg.kind_of_entry("VerifyMarked.right") == "T" and reg.kind_of_entry("GroundHome") == "T"
    assert reg.kind_of_entry("Nothing.here") is None
    assert reg.kind_of_entry("cost:Act") == "B" and reg.kind_of_entry("cost:VerifyMarked|phase=all") == "T" and reg.kind_of_entry("Act.engage|conclusion=ok,shape_bin=flat") == "B"
    assert reg.routines_of_kind("B") == {"Act", "Handler"} and reg.routines_of_kind("T") == {"GroundHome", "VerifyMarked", "ObserveView", "AskUser", "YesNoCheck", "Reliability", "ExemplarMatch"} and reg.routines_of_kind("E") == set()
    assert reg.spec("clarify_pair").memory_kind == "E" and reg.event_of("ObserveView.resolves").startswith("the status becomes confirmed")


def test_loop_has_no_direct_skill_calls():
    src = open(os.path.join(HERE, "cap_pilot", "agent", "loop.py")).read()
    assert not re.search(r"R\.(%s)\(" % "|".join(SKILL_NAMES), src)


def test_step_uses_the_registry(monkeypatch, tmp_path):
    """test_agent_loop.py::test_loop_confirmed_target_acts_and_updates's setup, with a registry that records every dispatch."""
    import numpy as np
    from cap_pilot.harness import Writer
    from cap_pilot.agent import loop as L
    from tests._agent_fakes import fake_ctx
    from tests.test_grounding import _FakeMolmo
    from tests.test_agent_loop import _Rec, BASE, SOUP
    seen = []

    class Spy(REG.Registry):
        def call(self, name, *a, **k):
            seen.append(name); return super().call(name, *a, **k)
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2", 30.0), wa, we, truth, BASE, eval_base={"band": "near", "clearance": 0.03}, registry=Spy())
    belief = L.SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()
    assert ob.status == "confirmed"
    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert "ground_home" in seen and "act" in seen and "yes_no_check" in seen and rec["acted"] is True
