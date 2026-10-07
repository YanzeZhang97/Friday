# pilot/tests/test_agent_routines.py
import os, numpy as np, pytest
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief
from cap_pilot.agent.verify import Evidence
from cap_pilot.observe import FAMILY
from cap_pilot.scenecfg import SCENES
from tests._agent_fakes import FakeScene, fake_ctx, table, visible_everywhere
from tests.test_grounding import _FakeMolmo

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = table()
SOUP = ((30, 30), "<points coords=\"1 1 30 30\">alphabet soup</points>")          # the fake Molmo's points are 2x-frame pixels (tests/_agent_fakes.py)


def test_ground_home_builds_candidates_and_votes():
    molmo = _FakeMolmo({"alphabet soup": SOUP, "tomato sauce": (None, "There are none.")})
    ctx = fake_ctx(molmo); belief = SceneBelief("scene1", "s0")
    out = R.ground_home(ctx, belief, ["alphabet_soup_1", "tomato_sauce_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    assert len(ob.candidates) >= 1 and set(ob.votes) == {"s0:agentview", "s0:robot0_eye_in_hand"} and ob.status in ("confirmed", "contested", "unverified")
    assert out["alphabet_soup_1"]["cameras"]["agentview"]["grounding"]["used"] == "point_instance"
    for c in ob.candidates:
        assert c.shape_bin in ("flat", "medium", "tall") and c.points is not None and len(c.extent) == 3 and c.extent[0] >= c.extent[1]
    assert {key for key in ctx.clouds if key[0] == ob.name} == {(ob.name, cid, img) for img, cid in ob.votes.items()}     # clouds of voting masks only
    assert belief.objects["tomato_sauce_1"].status != "absent"       # the text fallback still produces a candidate


def test_verify_marked_recasts_votes_and_reports(monkeypatch):
    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")})
    ctx = fake_ctx(molmo); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]
    far = ob.add_candidate([0.3, 0.3, 0.45], [0.1, 0.06, 0.06], None, 1.3, "agentview", points=np.zeros((30, 3)))   # a second candidate, never voted for
    ob.vote("s0:robot0_eye_in_hand", far.id, ob.witnesses["s0:robot0_eye_in_hand"]); ob.update_status()
    assert ob.status == "contested"
    monkeypatch.setattr(R, "visible", visible_everywhere)
    target_letter = {}

    def fake_vocab(molmo_, img, used, prompt, vocab):
        return {"letter": target_letter["L"], "raw": target_letter["L"], "latency_s": 0.01}
    monkeypatch.setattr(R, "ask_vocab", fake_vocab)
    first = ob.leader()[0]
    letters = R.shuffled_letters(2, ctx.tag, ob.name, "mark"); target_letter["L"] = letters[ob.cands_for_marking().index(first)]
    out = R.verify_marked(ctx, ob)
    assert out["n_cands"] == "2" and out["all_visible"] is True and out["resolves"] is True and ob.status == "confirmed"
    assert set(ob.votes.values()) == {first.id} and len(out["answers"]) == 2


def test_verify_marked_unparsed_keeps_votes(monkeypatch):
    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")})
    ctx = fake_ctx(molmo); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1"); ob = belief.objects["tomato_sauce_1"]
    far = ob.add_candidate([0.3, 0.3, 0.45], None, None, 1.3, "agentview"); ob.vote("s0:robot0_eye_in_hand", far.id, ob.witnesses["s0:robot0_eye_in_hand"]); ob.update_status()
    votes_before = dict(ob.votes)
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "ask_vocab", lambda *a, **k: {"letter": "unparsed", "raw": "I am not sure", "latency_s": 0.01})
    out = R.verify_marked(ctx, ob)
    assert ob.votes == votes_before and out["resolves"] is False and ob.status == "contested"


def test_verify_marked_single_candidate_uses_yes_no(monkeypatch):
    molmo = _FakeMolmo({"cream cheese box": ((30, 30), "<points coords=\"1 1 30 30\">cream cheese box</points>")})
    ctx = fake_ctx(molmo); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["cream_cheese_1"], "cream_cheese_1"); ob = belief.objects["cream_cheese_1"]
    del ob.votes["s0:robot0_eye_in_hand"]; ob.update_status()
    assert ob.status == "unverified" and len(ob.cands_for_marking()) == 1
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "ask_yesno", lambda *a, **k: {"answer": "yes", "raw": "Yes.", "latency_s": 0.01})
    out = R.verify_marked(ctx, ob)
    assert out["n_cands"] == "1" and ob.status == "confirmed" and out["resolves"] is True


def test_ask_user_confirms_binds_and_clarify_pair(monkeypatch):
    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>"), "ketchup": ((90, 30), "<points coords=\"1 1 90 30\">ketchup</points>")})
    ctx = fake_ctx(molmo, truth); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1", "ketchup_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]
    ob.candidates[0].center = [0.3, 0.3, 0.45]                                       # the hybrid put tomato sauce on the ketchup's body
    right = ob.add_candidate([0.0, 0.0, 0.45], [0.1, 0.06, 0.06], None, 1.3, "agentview", points=np.zeros((30, 3)))
    monkeypatch.setattr(R, "visible", visible_everywhere)
    out = R.ask_user(ctx, ob, "which")
    assert out["resolves"] is True and ob.status == "confirmed" and ctx.oracle.questions == 1
    assert ob.leader()[0] is right and np.allclose(ob.leader()[0].xy, [0.0, 0.0])      # the task giver's pick leads although no image voted for it
    k = ctx.knowledge
    assert k.bindings["tomato sauce"]["shape_bin"] == right.shape_bin == out["bound"] and k.bindings["tomato sauce"]["excludes"] == []
    assert not k.different("ketchup", "tomato sauce")                                 # a single-name answer writes no distinctness fact
    out2 = R.clarify_pair(ctx, belief, "ketchup", "tomato sauce")
    assert k.different("ketchup", "tomato sauce") and "tomato sauce" in k.bindings and "ketchup" in k.bindings and k.clarified == ["ketchup|tomato sauce"]
    assert out2["answers"]["tomato sauce"] != "refused" and out2["id"] == "scene1:ketchup~tomato sauce" and out2["tag"] == "s0"


def test_view_plan_without_candidates_uses_the_fallback():
    ctx = fake_ctx(_FakeMolmo({})); ob = ObjectBelief("milk_1", "milk"); ob.update_status()
    views = R.view_plan(ctx, ob)                                    # no candidate, no fallback: the table 0.5 m in front of the robot base
    assert [v["name"] for v in views] == [s.name for s in FAMILY]
    top = next(v for v in views if v["name"] == "Ctop")             # straight above the search centre
    assert np.allclose(top["cam_pos"][:2], FakeScene.base_pos[:2] + [R.SEARCH_AHEAD_M, 0.0]) and top["cam_pos"][2] > FakeScene.table_top
    top2 = next(v for v in R.view_plan(ctx, ob, fallback_xy=[0.1, -0.2]) if v["name"] == "Ctop")
    assert np.allclose(top2["cam_pos"][:2], [0.1, -0.2])


def test_hypotheses_enumerate_the_contested_neighbours_and_cap():
    sb = SceneBelief("scene1", "s0")
    for name, xs in (("tomato_sauce_1", [0.0]), ("ketchup_1", [0.2, 0.3]), ("alphabet_soup_1", [0.5, 0.6, 0.7])):
        ob = ObjectBelief(name, name); sb.objects[name] = ob
        for x in xs:
            ob.add_candidate([x, 0.0, 0.45], None, None, 1.3, "agentview")
        ob.update_status()
    hyps, capped = R.hypotheses(sb, "tomato_sauce_1", cap=8)
    assert capped is False and len(hyps) == 2 * 3 - 1 and all(set(h) == {"ketchup_1", "alphabet_soup_1"} for h in hyps)
    assert R.hypotheses(sb, "tomato_sauce_1", cap=4) == ([], True)


def test_physical_evidence_from_a_call_record():
    class Rec:
        success, failure_stage = False, "grasp_exec"
        contact = {"gap_final": 0.001, "held_after_lift": False, "truth_body": ["x"]}
        stages = [{"name": "grasp_exec", "ok": False, "detail": "opening=0.002 pushed=0.0"}]
    e = R.physical_evidence(Rec())
    assert isinstance(e, Evidence) and e.kind == "physical" and e.payload["closed_on_nothing"] is True and e.payload["placed"] is False
    assert "truth_body" not in str(e.payload)


def test_verify_marked_without_live_candidates_is_skipped(monkeypatch):
    molmo = _FakeMolmo({}); ctx = fake_ctx(molmo)
    ob = ObjectBelief("tomato_sauce_1", "tomato sauce")
    c = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview"); ob.refuted.append(c.id); ob.update_status()
    assert ob.status == "absent" and ob.cands_for_marking() == []
    asked = []
    monkeypatch.setattr(R, "ask_vocab", lambda *a, **k: asked.append(("vocab", a)))
    monkeypatch.setattr(R, "ask_yesno", lambda *a, **k: asked.append(("yesno", a)))
    out = R.verify_marked(ctx, ob)
    assert out["skipped"] == "no live candidate" and out["resolves"] is False and out["answers"] == [] and out["status_after"] == "absent"
    assert asked == [] and molmo.seen == []                                          # no marked question, no pointing: Molmo is asked nothing


def test_plan_state_ignores_a_pose_of_another_candidate():
    from cap_pilot.scene import WorldState
    ctx = fake_ctx(_FakeMolmo({}), scene=FakeScene(plannable=True))
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))   # z and tilt come from here
    sb = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects[ob.name] = ob
    lead = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview")
    other = ob.add_candidate([0.2, 0.0, 0.45], None, None, 1.3, "agentview"); ob.update_status()
    assert ob.leader()[0] is lead                                                   # no votes: the tie goes by id
    ob.pose = {"center": [0.5, -0.4, 0.45], "yaw": 0.3, "candidate": other.id}      # fitted for the other candidate: stale for this leader
    st, _ = R.plan_state(ctx, sb)
    assert np.allclose(st.poses["tomato_sauce_1"][0], [0.0, 0.0, 0.45])           # the leader's own centre
    ob.pose["candidate"] = lead.id
    st, _ = R.plan_state(ctx, sb)
    assert np.allclose(st.poses["tomato_sauce_1"][0], [0.5, -0.4, 0.45])           # a pose fitted for the leader is used


def test_act_tags_the_pose_and_corrects_home_clouds_only():
    """R-21 and R-22 without the simulator: the fitted pose names its candidate, a pose of another candidate is refitted even with refit=False, and a
    posed view's cloud among the leader's supporting clouds leaves the centre uncorrected and skips contact learning."""
    from types import SimpleNamespace
    from cap_pilot.amodal import AmodalCorrector
    from cap_pilot.agent.belief import Witness
    from cap_pilot.scene import WorldState

    class Prim:                                                                      # the executor's interface act uses (no neighbour: no rollout)
        planned = []

        def execute(self, obj, dest, call_id, rng, plan_state=None):
            self.planned.append(plan_state)
            return SimpleNamespace(contact={"gap_final": 0.02})

        def grasp_height(self, obj):
            raise AssertionError("contact learning must stop before the contact log is read")

    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")})
    ctx = fake_ctx(molmo, scene=FakeScene(plannable=True)); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]; lead = ob.leader()[0]
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))
    ctx.prim = Prim(); ctx.corrector = AmodalCorrector("global", "contact"); ctx.corrector.obs[("all",)] = [(0.5, 1.0)]     # k = 0.5 for every shape
    ctx.geometry = R.CorrectedOBB(ctx.corrector, FakeScene.table_top)
    ob.pose = {"center": [0.5, -0.4, 0.45], "yaw": 0.0, "candidate": "tomato_sauce_1#9"}    # a pose of another candidate
    _, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0), refit=False)
    g = info["geometry"]
    assert g["fitted"] is True and g["home_only"] is True and ob.pose["candidate"] == lead.id and g["corr_info"]["k"] == 0.5
    assert not np.allclose(g["center"][:2], g["center_raw"][:2]) and np.allclose(Prim.planned[-1].poses["tomato_sauce_1"][0][:2], g["center"][:2])
    ctx.clouds[("tomato_sauce_1", lead.id, "s0:Ctop")] = ctx.clouds[("tomato_sauce_1", lead.id, "s0:agentview")].copy()    # a posed view supports the leader too
    ob.vote("s0:Ctop", lead.id, Witness("s0:Ctop", "ObserveView", "Ctop"))
    rec, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-1", np.random.default_rng(0))
    g = info["geometry"]
    assert g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views" and np.allclose(g["center"][:2], g["center_raw"][:2])
    assert R.learn_from_contact(ctx, rec, ctx._last_geometry, "tomato_sauce_1") is None


SERVERS = os.environ.get("PILOT_SLOW") == "1"


@pytest.mark.slow
@pytest.mark.skipif(not SERVERS, reason="simulator and servers")
def test_observe_view_and_act_on_a_scene2_state():
    from cap_pilot.perception import Sam3Client, PoseEstimator
    from cap_pilot.grounding import MolmoClient, HybridGrounder
    from cap_pilot.grounding_measure import Memo
    from cap_pilot.scene import Scene
    from cap_pilot.kinematics import Kin
    from cap_pilot.collision import KinematicWorld, CheckContext
    from cap_pilot.planner import Planner
    from cap_pilot.primitive import Primitive, PrimitiveParams, G_BASKET
    from cap_pilot.layouts import load, load_specs
    from cap_pilot.harness import perturb_layout
    from cap_pilot.observe import ORDER
    from cap_pilot.agent.knowledge import Knowledge
    from cap_pilot.agent.oracle_user import OracleTaskGiver
    sam3, molmo = Sam3Client(), MolmoClient()
    if not (sam3.alive() and molmo.alive()):
        pytest.skip("servers down")
    cfg = SCENES["scene2"]; load_specs(cfg); scene = Scene(config=cfg)
    try:
        kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
        prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=60))
        lay = load(os.path.join(HERE, "..", "outputs", "pilot", "transfer_scene2", "layouts.json"))[0]
        poses, robot_q, rng = perturb_layout(lay, 0, scene.home_q, cfg); assert scene.set_layout(poses, robot_q=robot_q).ok
        memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo); hybrid = HybridGrounder(memo, memo, scale=2)
        frames, frames_hi = est.capture_views(seg=False), est.capture_views(seg=False, scale=2)
        truth = {n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable}
        ctx = R.Context(scene=scene, est=est, hybrid=hybrid, molmo=molmo, kin=kin, world=world, prim=prim, cfg=cfg, canonical={n: o.canonical_quat for n, o in scene.objects.items()},
                        table=TABLE, knowledge=Knowledge("scene2"), oracle=OracleTaskGiver(lambda: truth), geometry=R.CorrectedOBB(None, scene.table_top), corrector=None,
                        pairs=set(), vocab=", ".join(sorted(set(cfg.prompts.values()))), frames=frames, frames_hi=frames_hi, tag="slow", keep=[], clouds={}, save_image=None)
        belief = SceneBelief("scene2", "slow")
        R.ground_home(ctx, belief, list(cfg.ordered((lay.target, *lay.neighbors))), lay.target)
        ob = belief.objects[lay.target]
        hyps, capped = R.hypotheses(belief, lay.target)
        plan_ctxs = [CheckContext(poses=R.plan_state(ctx, belief)[0].poses)] + [CheckContext(poses=R.plan_state(ctx, belief, hypothesis=h)[0].poses) for h in hyps]
        true_ctx = CheckContext(poses=scene.world_state().poses)
        views = R.view_plan(ctx, ob)
        assert [v["name"] for v in views][:4] == list(ORDER[:4]) or len(views) == 7
        rec, ev = R.observe_view(ctx, ob, views[-1], plan_ctxs, true_ctx, hypotheses_capped=capped)      # Ctop: available nearly always
        assert rec["view"] == "Ctop" and "available" in rec and rec["n_hypotheses"] == len(plan_ctxs) and "free_true" in ev
        call, info = R.act(ctx, belief, lay.target, G_BASKET, "slow-0", rng)
        assert (call is None and info["blocked"]) or (call.version == "M-v4" and (info["geometry"] is None or info["geometry"]["fitted"] is True))
        lead = ob.leader()[0]                                    # R-21, R-22: the fitted pose names the leader; mixed views iff the view voted for the leader
        assert info["geometry"] is None or (ob.pose["candidate"] == lead.id and info["geometry"]["home_only"] is (rec.get("candidate") != lead.id))
    finally:
        scene.close()
