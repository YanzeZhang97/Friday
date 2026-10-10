import pytest
from types import SimpleNamespace
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent.capability import CapabilityTable
from cap_pilot.agent.knowledge import Knowledge
from tests._agent_fakes import fake_ctx, table, PRIORS_PATH
from tests.test_grounding import _FakeMolmo
from tests.test_agent_loop import SOUP


def test_table_off_routines_use_priors_and_skip_updates():
    t = table(); cond = {"shape_bin": "flat", "clearance_bin": "near"}
    t.update("Act.success", cond, False, 1.0)
    assert t.predict("Act.success", cond)["known"] and t.predict("Act.success", cond)["p"] < 0.88
    t.off_routines = {"Act"}
    p = t.predict("Act.success", cond); assert p["p"] == pytest.approx(0.88) and p["known"] is False and p["n"] == 10.0
    assert t.update("Act.success", cond, True, 1.0) is None and t.entries["Act.success|clearance_bin=near,shape_bin=flat"]["n"] == 11.0
    assert t.update("VerifyMarked.resolves", {"n_cands": "2", "all_visible": True}, True, 1.0)["n"] == 11.0


def test_memory_switches_default_is_identity():
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=False)
    scfg = L.step_config("B2", 30.0)
    info = L.apply_memory_switches(scfg, ctx.table, corr, ctx)
    assert scfg.memory_off == frozenset() and scfg.memory_freeze is False and scfg.learn is True
    assert ctx.table.off_routines == set() and corr.frozen is False and ctx.use_bindings is True and ctx.learn_knowledge is True
    assert info == {"off": [], "freeze": False, "table_off_routines": [], "learn": True}


def test_freeze_stops_every_write_but_keeps_reading():
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=False)
    ctx.knowledge.bind("alphabet soup", "tall", [], {"kind": "which", "answer": "A", "tag": "s0", "image": None})
    scfg = L.step_config("B2", 30.0, memory_freeze=True)
    L.apply_memory_switches(scfg, ctx.table, corr, ctx)
    assert scfg.learn is False and corr.frozen is True and ctx.learn_knowledge is False and ctx.use_bindings is True and ctx.table.off_routines == set()
    assert ctx.knowledge.bindings["alphabet soup"]["shape_bin"] == "tall"        # still read


def test_off_kinds():
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=False)
    scfg = L.step_config("B2", 30.0, memory_off=("B", "E"))
    info = L.apply_memory_switches(scfg, ctx.table, corr, ctx)
    assert ctx.table.off_routines == {"Act", "Handler"} and ctx.use_bindings is False and ctx.learn_knowledge is False and corr.frozen is False and scfg.learn is True
    assert info["off"] == ["B", "E"] and info["table_off_routines"] == ["Act", "Handler"]
    ctx2 = fake_ctx(_FakeMolmo(SOUP)); corr2 = SimpleNamespace(frozen=False)
    L.apply_memory_switches(L.step_config("B2", 30.0, memory_off=("T",)), ctx2.table, corr2, ctx2)
    assert ctx2.table.off_routines == {"GroundHome", "VerifyMarked", "ObserveView", "AskUser", "YesNoCheck", "Reliability", "ExemplarMatch"} and corr2.frozen is True and ctx2.use_bindings is True


def test_memory_off_rejects_unknown_kind():
    with pytest.raises(ValueError):
        L.step_config("B2", 30.0, memory_off=("Q",))


def test_bindings_not_applied_or_written_when_E_is_off(monkeypatch):
    """test_agent_routines.py::test_ask_user_confirms_binds_and_clarify_pair's setup with E off: the stored binding is not applied, the question is
    still asked and resolves, nothing is written."""
    import copy
    import numpy as np
    from tests._agent_fakes import visible_everywhere
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>"), "ketchup": ((90, 30), "<points coords=\"1 1 90 30\">ketchup</points>")})
    ctx = fake_ctx(molmo, truth); ctx.use_bindings = False; ctx.learn_knowledge = False
    ctx.knowledge.bind("tomato sauce", "flat", ["ketchup"], {"kind": "which", "answer": "A", "tag": "s0", "image": None})     # a stored binding that would exclude the tall candidates
    stored = copy.deepcopy(ctx.knowledge.to_dict())
    belief = L.SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1", "ketchup_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]
    assert ob.excluded == [] and ob.name_class == "confusable_unbound"          # not applied: the name class comes from the pairs alone
    ob.candidates[0].center = [0.3, 0.3, 0.45]
    right = ob.add_candidate([0.0, 0.0, 0.45], [0.1, 0.06, 0.06], None, 1.3, "agentview", points=np.zeros((30, 3)))
    monkeypatch.setattr(R, "visible", visible_everywhere)
    out = R.ask_user(ctx, ob, "which")                                            # the task giver answers and the belief follows; the knowledge does not
    assert out["resolves"] is True and ob.status == "confirmed" and ob.leader()[0] is right
    assert ctx.knowledge.to_dict() == stored
    R.clarify_pair(ctx, belief, "ketchup", "tomato sauce")
    assert ctx.knowledge.to_dict() == stored and ctx.knowledge.clarified == []


def test_switches_own_the_corrector_frozen_flag():
    """A corrector saved by a --memory-freeze run reloads with frozen=True (amodal.py); a later run without the switch must not stay frozen silently."""
    ctx = fake_ctx(_FakeMolmo(SOUP)); corr = SimpleNamespace(frozen=True)
    L.apply_memory_switches(L.step_config("B2", 30.0), ctx.table, corr, ctx)
    assert corr.frozen is False
    L.apply_memory_switches(L.step_config("B2", 30.0, memory_off=("T",)), ctx.table, corr, ctx)
    assert corr.frozen is True
