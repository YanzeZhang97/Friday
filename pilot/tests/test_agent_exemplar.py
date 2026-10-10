# pilot/tests/test_agent_exemplar.py — commit 2, Task 6: exemplars in the environment knowledge (spec v1.2 2.4)
import json, numpy as np, pytest
from cap_pilot.agent import exemplar as EX
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Witness
from cap_pilot.agent.knowledge import Knowledge
from tests._agent_fakes import fake_ctx
from tests.test_grounding import _FakeMolmo


def _paint(rgb, uv, colour, half=20):
    u, v = uv; rgb[max(0, v - half):v + half, max(0, u - half):u + half] = colour


def test_features_separate_colours_and_match_with_a_margin():
    img = np.zeros((96, 128, 3), np.uint8); _paint(img, (30, 48), (220, 30, 30)); _paint(img, (98, 48), (30, 30, 220))
    red, blue = EX.features(img, (30, 48)), EX.features(img, (98, 48))
    assert red is not None and blue is not None and abs(red.sum() - 1.0) < 1e-6 and EX.similarity(red, red) == pytest.approx(1.0) and EX.similarity(red, blue) < 0.2
    assert EX.features(img, None) is None and EX.features(img, (-100, -100)) is None
    ex = [{"features": red, "retired": False}]
    m = EX.choose({"a": red, "b": blue}, ex)
    assert m == {"candidate": "a", "exemplar": 0, "sim": pytest.approx(1.0), "margin": pytest.approx(1.0 - EX.similarity(red, blue))}
    assert EX.choose({"a": red, "b": red}, ex) is None                                   # no margin: no match
    assert EX.choose({"a": blue}, ex) is None and EX.choose({"a": red}, [{"features": red, "retired": True}]) is None


def test_knowledge_keeps_exemplars_and_retires_after_two_wrong_matches():
    k = Knowledge("scene1"); i = k.add_exemplar("butter", [1.0, 0.0], EX.EXTRACTOR, {"kind": "which", "answer": "A"})
    assert i == 0 and len(k.active_exemplars("butter", EX.EXTRACTOR)) == 1 and k.active_exemplars("butter", "other")[0]["retired"] is True
    assert k.note_match("butter", 0, True)["uses"] == 1
    k.note_match("butter", 0, False); r = k.note_match("butter", 0, False)
    assert r["wrong_matches"] == 2 and r["retired"] is True and k.active_exemplars("butter", EX.EXTRACTOR)[0]["retired"] is True
    d = json.loads(json.dumps(k.to_dict())); k2 = Knowledge.from_dict(d)
    assert k2.exemplars == k.exemplars and "exemplars" in d
    from cap_pilot.agent.persist import guard_record
    guard_record(d, "knowledge")


def test_a_solid_exemplar_match_votes_and_confirms_without_a_question(monkeypatch):
    """Two candidates with one image vote each (contested); the exemplar of the name matches the red one; its vote confirms it (status rule: 2 votes against 0)."""
    ctx = fake_ctx(_FakeMolmo({}), pairs=set())
    for cam in ("agentview", "robot0_eye_in_hand"):
        _paint(ctx.frames_hi[cam].rgb, (30, 48), (220, 30, 30)); _paint(ctx.frames_hi[cam].rgb, (98, 48), (30, 30, 220))
    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": ((30, 48) if np.asarray(c, float)[0] < 0.2 else (98, 48)), "visible": True, "occluded": False, "z": 1.0})
    ctx.knowledge.add_exemplar("tomato sauce", EX.features(ctx.frames_hi["agentview"].rgb, (30, 48)), EX.EXTRACTOR, {"kind": "which", "answer": "A"})
    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    red = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview"); blue = ob.add_candidate([0.4, 0.0, 0.45], None, None, 1.3, "robot0_eye_in_hand")
    ob.vote("s0:agentview", red.id, Witness("s0:agentview", "GroundHome", "agentview")); ob.vote("s0:robot0_eye_in_hand", blue.id, Witness("s0:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand"))
    ob.update_status(); assert ob.status == "contested"
    rec = R.exemplar_match(ctx, belief, "tomato_sauce_1")
    assert rec["matched"] == red.id and rec["sim"] > 0.99 and rec["margin"] > 0.5 and ob.votes["s0:exemplar"] == red.id and ob.witnesses["s0:exemplar"].routine == "ExemplarMatch"
    assert ob.update_status() == "contested" and ob.leader()[0] is red and ctx.exemplar_matches["tomato_sauce_1"]["candidate"] == red.id      # one vote: it tips the lead, the disagreeing image keeps the doubt (evidence, not a rule)
    ob.votes.pop("s0:robot0_eye_in_hand"); ob.witnesses.pop("s0:robot0_eye_in_hand")                                        # the spec's case: a single candidate seen once (unverified) ...
    ob.votes.pop("s0:exemplar"); ob.witnesses.pop("s0:exemplar"); ob.refuted.append(blue.id); ob.update_status(); assert ob.status == "unverified"
    R.exemplar_match(ctx, belief, "tomato_sauce_1")
    assert ob.update_status() == "confirmed"                                                                                 # ... plus the exemplar's vote reaches confirmed without a question
    ctx2 = fake_ctx(_FakeMolmo({}), pairs=set()); ctx2.knowledge = ctx.knowledge; ctx2.use_bindings = False                 # --memory-off E: no match
    ob.votes.pop("s0:exemplar"); ob.witnesses.pop("s0:exemplar"); ob.update_status()
    assert R.exemplar_match(ctx2, belief, "tomato_sauce_1") is None and ob.status == "unverified"


def test_ask_user_stores_an_exemplar_of_the_confirmed_candidate(monkeypatch):
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
    _paint(ctx.frames_hi["agentview"].rgb, (30, 48), (220, 30, 30))
    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": (30, 48), "visible": True, "occluded": False, "z": 1.0})
    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
    c = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview"); ob.vote("s0:agentview", c.id, Witness("s0:agentview", "GroundHome", "agentview")); ob.update_status()
    res = R.ask_user(ctx, ob, "which", belief=belief)
    assert res["resolves"] and ob.human == c.id and len(ctx.knowledge.exemplars["tomato sauce"]) == 1 and ctx.knowledge.exemplars["tomato sauce"][0]["extractor"] == EX.EXTRACTOR
    ctx.learn_knowledge = False; ob.human = None; ob.update_status()
    R.ask_user(ctx, ob, "which", belief=belief)
    assert len(ctx.knowledge.exemplars["tomato sauce"]) == 1                                                 # frozen / off(E): nothing stored
