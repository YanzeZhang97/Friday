# pilot/tests/test_agent_commit5.py
"""Commit 5 (Agent A, 2026-10-15; docs/capability-agent-v12-review-A.md R-5 and the re-run read-out, the user's decision): after a blocked act the loop
chooses between the two remedies by the rule of spec §3 on their own entries at the failure signature — `verify_then_retry` (the blocked neighbours'
marked check, then the leaders-only retry; v1.1's path) and `clear_nearest_blocker` (the relocation) — instead of relocating unconditionally. At the
prior (0.5 each) the cheaper check runs first; the relocation runs where the memory has seen the check fail. The fakes are those of
test_agent_handlers.py / test_agent_loop.py."""
import os, numpy as np, pytest
from cap_pilot.agent import loop as L
from cap_pilot.agent import routines as R
from cap_pilot.agent import decide as D
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.harness import Writer
from tests._agent_fakes import fake_ctx, visible_everywhere
from tests.test_agent_handlers import _two
from tests.test_agent_loop import _Rec, BASE
from tests.test_grounding import _FakeMolmo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIGMA = {"signal": "blocked", "conclusion": "blocked1", "shape_bin": "medium"}
KEY_CHECK = "Handler.verify_then_retry.success|conclusion=blocked1,shape_bin=medium,signal=blocked"
KEY_RELOC = "Handler.clear_nearest_blocker.success|conclusion=blocked1,shape_bin=medium,signal=blocked"


def _table():
    return CapabilityTable(load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")), "t")


def test_choose_remedy_takes_the_cheaper_remedy_at_the_prior():
    t = _table()
    chosen, cands = D.choose_remedy(t, "alphabet_soup_1", SIGMA, n_blocked=1)
    assert chosen.routine == "verify_then_retry" and [c.routine for c in cands] == ["verify_then_retry", "clear_nearest_blocker"]
    assert cands[0].score == cands[1].score == 0.5 and cands[0].q_exp == cands[1].q_exp == 0.0
    assert cands[0].t_exp == pytest.approx(1.2) and cands[1].t_exp == pytest.approx(16.0)      # the declared charges: one check; the chain's relocation median
    assert cands[0].reason == "prior" and cands[1].reason == "prior"


def test_choose_remedy_relocates_once_the_memory_has_seen_the_check_fail():
    t = _table()
    for _ in range(3):
        t.update("Handler.verify_then_retry.success", SIGMA, False, 1.0)                 # 5 / 13 = 0.385 < 0.5 - EPS
    chosen, cands = D.choose_remedy(t, "alphabet_soup_1", SIGMA, n_blocked=1)
    assert chosen.routine == "clear_nearest_blocker" and cands[0].score == pytest.approx(5 / 13) and cands[0].reason == "known"
    t.observe_cost("Handler", 20.0)                                                        # the measured relocation enters its time; another signature is still at the prior
    chosen2, cands2 = D.choose_remedy(t, "alphabet_soup_1", {**SIGMA, "conclusion": "blocked2+"}, n_blocked=2)
    assert chosen2.routine == "verify_then_retry" and cands2[0].t_exp == pytest.approx(2.4) and cands2[1].t_exp == pytest.approx(20.0)
    for _ in range(3):
        t.update("Handler.clear_nearest_blocker.success", SIGMA, False, 1.0)             # both at 0.385: a tie, the cheaper check again
    chosen3, _ = D.choose_remedy(t, "alphabet_soup_1", SIGMA, n_blocked=1)
    assert chosen3.routine == "verify_then_retry"


def _blocked_step(tmp_path, monkeypatch, recovery=True):
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.4, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    belief, ob, sauce = _two(ctx, truth)
    wa, we = Writer(str(tmp_path / "steps.jsonl")), Writer(str(tmp_path / "steps.eval.jsonl"))
    step = L.AgentStep(ctx, L.step_config("B2-noproactive", 30.0, policy="ev-v11", recovery=recovery), wa, we, truth, BASE, eval_base={"band": "near", "clearance": 0.03})
    acts, verified = [], []

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        acts.append((cid, kw.get("hypotheses_cap")))
        if len(acts) == 1:
            return None, {"blocked": ["tomato_sauce_1"], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, belief=None: verified.append(ob_.name))
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "reperceive_then_grasp", lambda ctx_, b, t: {"handler": "reperceive_then_grasp", "status_after": b.objects[t].status})
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    return ctx, belief, step, wa, we, acts, verified


def test_blocked_act_with_recovery_checks_the_neighbours_first_and_books_the_remedy(tmp_path, monkeypatch):
    ctx, belief, step, wa, we, acts, verified = _blocked_step(tmp_path, monkeypatch)
    monkeypatch.setattr(R, "clear_nearest_blocker", lambda *a, **k: pytest.fail("the relocation must not run at the prior"))
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert verified == ["tomato_sauce_1"] and acts == [("l-0-direct-0", None), ("l-0-direct-0-r", 0)] and rec["outcome_agent"] == "success"
    a = rec["actions"]
    assert [x["routine"] for x in a] == ["Act"] and a[0]["after_handler"] == "verify_then_retry"
    ch = a[0]["handler_choice"]
    assert ch["chosen"] == "verify_then_retry" and ch["sigma"] == SIGMA and [c["routine"] for c in ch["candidates"]] == ["verify_then_retry", "clear_nearest_blocker"]
    assert ch["candidates"][0]["score"] == 0.5 and ch["candidates"][1]["t_exp"] == pytest.approx(16.0)
    keys = {u["key"]: u for u in rec["updates"]}
    assert keys[KEY_CHECK]["success"] is True and KEY_RELOC not in keys
    assert "cost:Handler" not in ctx.table.costs
    assert [p["routine"] for p in a[0]["pre_checks"]] == ["VerifyMarked"] and a[0]["pre_checks"][0]["target"] == "tomato_sauce_1"


def test_blocked_act_relocates_when_the_memory_says_the_check_fails(tmp_path, monkeypatch):
    ctx, belief, step, wa, we, acts, verified = _blocked_step(tmp_path, monkeypatch)
    for _ in range(3):
        ctx.table.update("Handler.verify_then_retry.success", SIGMA, False, 1.0)
    handled = []

    def fake_handler(ctx_, b, t, blocked, cid, rng):
        handled.append((t, list(blocked), cid)); r = _Rec(True); r.call_id = cid
        return r, {"handler": "clear_nearest_blocker", "moved": "tomato_sauce_1", "dest": "P", "blocked": list(blocked), "plan_state_info": {}}
    monkeypatch.setattr(R, "clear_nearest_blocker", fake_handler)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert handled == [("alphabet_soup_1", ["tomato_sauce_1"], "l-0-direct-0-h")] and verified == [] and rec["outcome_agent"] == "success"
    a = rec["actions"]
    assert [x["routine"] for x in a] == ["Act", "Act"] and a[0]["handler_choice"]["chosen"] == "clear_nearest_blocker" and a[0]["handler"]["moved"] == "tomato_sauce_1"
    assert a[0]["handler_choice"]["candidates"][0]["score"] == pytest.approx(5 / 13) and a[1]["after_handler"] == "clear_nearest_blocker"
    keys = {u["key"]: u for u in rec["updates"]}
    assert keys[KEY_RELOC]["success"] is True and KEY_CHECK not in keys
    assert ctx.table.costs["cost:Handler"]["n"] == 1 and ctx.table.costs["cost:Handler"]["mean"] == pytest.approx(12.0)     # the relocation's seconds (_Rec)


def test_recovery_off_makes_no_choice_and_books_no_remedy(tmp_path, monkeypatch):
    ctx, belief, step, wa, we, acts, verified = _blocked_step(tmp_path, monkeypatch, recovery=False)
    monkeypatch.setattr(R, "clear_nearest_blocker", lambda *a, **k: pytest.fail("no handler with recovery off"))
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert verified == ["tomato_sauce_1"] and acts == [("l-0-direct-0", None), ("l-0-direct-0-r", 0)] and rec["outcome_agent"] == "success"
    a = rec["actions"]
    assert "handler_choice" not in a[0] and "after_handler" not in a[0] and not any(u["routine"].startswith("Handler") for u in rec["updates"])
    assert "cost:Handler" not in ctx.table.costs


def test_verify_then_retry_is_a_registered_skill_with_its_entry():
    from cap_pilot.agent import registry as REG
    reg = REG.Registry()
    s = reg.spec("verify_then_retry")
    assert s.kind == "act" and s.memory_kind == "B" and s.entries == ("Handler.verify_then_retry.success",) and s.cost_key == "Handler"
    assert reg.kind_of_entry(KEY_CHECK) == "B" and "leaders-only retry" in reg.event_of(KEY_CHECK)
    assert callable(R.verify_then_retry)
    priors = load_priors(os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json"))
    assert priors["costs_s"]["Handler"] == 16.0 and any(e["routine"] == "Handler.verify_then_retry.success" and e["condition"] == {} and e["p"] == 0.5 for e in priors["entries"])
