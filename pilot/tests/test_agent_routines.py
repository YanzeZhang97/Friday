# pilot/tests/test_agent_routines.py
import os, numpy as np, pytest
from cap_pilot.agent import routines as R
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Witness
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


def test_ask_user_none_refutes_only_the_drawn_candidates(monkeypatch):
    """Amended after the runs (2026-10-06): the task giver judges the drawn marks only, so a 'none' says nothing about a candidate whose mark was not
    drawn: it stays live. (a) The right body is not marked at all: 'none' refutes the drawn candidate only. (b) The right body carries the undrawn mark:
    'none' (the run version answered 'cannot tell'), and that candidate stays live."""
    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": (10, 10), "visible": bool(np.asarray(c, float)[0] < 0.2), "occluded": False, "z": 1.0})
    for body in ((0.9, 0.9, 0.45), (0.3, 0.3, 0.45)):
        ctx = fake_ctx(_FakeMolmo({}), {"tomato_sauce_1": body}); belief = SceneBelief("scene1", "s0")
        ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
        drawn = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview")
        hidden = ob.add_candidate([0.3, 0.3, 0.45], None, None, 1.3, "agentview"); ob.update_status()
        out = R.ask_user(ctx, ob, "which", belief=belief)
        assert out["answer"] == "none" and out["n_visible"] == 1 and ob.refuted == [drawn.id] and ob.cands_for_marking() == [hidden]
        assert ob.leader()[0] is hidden and ob.status == "contested" and ctx.oracle.questions == 1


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

    class Prim:                                                                      # the executor's interface act uses
        planned = []

        def rollout(self, st, obj, dest, seed):                                      # the leaders' grasp (R-26); no neighbour, no hypothesis
            return SimpleNamespace(grasp_ok=True, candidate_idx=0)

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


def test_plan_state_parks_an_unperceived_object_far_behind_the_base():
    from cap_pilot.scene import WorldState
    ctx = fake_ctx(_FakeMolmo({}), scene=FakeScene(plannable=True))
    q = np.array([1.0, 0.0, 0.0, 0.0])
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), q), "ketchup_1": (np.array([0.1, 0.2, 0.45]), q)}, np.zeros(7))
    sb = SceneBelief("scene1", "s0")
    seen = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects[seen.name] = seen; seen.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview")
    gone = ObjectBelief("ketchup_1", "ketchup"); sb.objects[gone.name] = gone
    c = gone.add_candidate([0.1, 0.2, 0.45], None, None, 1.3, "agentview"); gone.refuted.append(c.id)       # its only candidate refuted: no leader
    seen.update_status(); gone.update_status()
    assert gone.leader()[0] is None and gone.status == "absent"
    st, info = R.plan_state(ctx, sb)
    assert info["unperceived"] == ["ketchup_1"] and np.allclose(st.poses["tomato_sauce_1"][0][:2], [0.0, 0.0])
    assert np.allclose(st.poses["ketchup_1"][0][:2], [FakeScene.base_pos[0] - 2.0, FakeScene.base_pos[1]])    # 2 m behind the base, not its true (0.1, 0.2)


def test_act_blocks_when_a_hypothesis_chooses_another_grasp():
    """R-26: the executor takes the first feasible grasp under the leaders; an alternative neighbour candidate under which the rollout takes another grasp
    blocks the act although that rollout succeeds."""
    from types import SimpleNamespace
    from cap_pilot.scene import WorldState

    class Prim:                                                                      # grasp candidate 0, or `alt` when the ketchup sits on its other candidate
        def __init__(self):
            self.alt, self.executed = 1, []

        def rollout(self, st, obj, dest, seed):
            on_other = bool(np.isclose(st.poses["ketchup_1"][0][0], 0.3))
            return SimpleNamespace(grasp_ok=True, candidate_idx=(self.alt if on_other else 0))

        def execute(self, obj, dest, call_id, rng, plan_state=None):
            self.executed.append(call_id)
            return SimpleNamespace(contact=None)

    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")})
    ctx = fake_ctx(molmo, scene=FakeScene(plannable=True)); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")
    k = ObjectBelief("ketchup_1", "ketchup"); belief.objects[k.name] = k
    k.add_candidate([0.2, 0.0, 0.45], None, None, 3.0, "agentview"); k.add_candidate([0.3, 0.0, 0.45], None, None, 3.0, "agentview"); k.update_status()
    hyps, capped = R.hypotheses(belief, "tomato_sauce_1")
    assert k.status == "contested" and capped is False and len(hyps) == 1 and hyps[0]["ketchup_1"] is k.candidates[1]
    q = np.array([1.0, 0.0, 0.0, 0.0])
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), q), "ketchup_1": (np.array([0.9, -0.9, 0.45]), q)}, np.zeros(7))
    ctx.prim = Prim(); ctx.geometry = R.CorrectedOBB(None, FakeScene.table_top)
    call, out = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0))
    assert call is None and out["blocked"] == ["ketchup_1"] and out["grasp_candidate"] == 0 and out["grasp_ok_leaders"] is True and ctx.prim.executed == []
    ctx.prim.alt = 0                                                                 # the alternative allows the same grasp: nothing blocks
    call, out = R.act(ctx, belief, "tomato_sauce_1", None, "c-1", np.random.default_rng(0))
    assert call is not None and out["blocked"] == [] and out["grasp_candidate"] == 0 and ctx.prim.executed == ["c-1"]


def test_act_takes_the_corrector_camera_from_the_clouds():
    """R-27: the leader was created by the agentview's text-top estimate (no cloud of its own) and only the wrist image's cloud supports it, so the shape
    features and the corrector's camera are the wrist camera's. A leader without any supporting cloud takes them from its own camera: born in a posed
    view, it is not home-only and its centre is not corrected."""
    from types import SimpleNamespace
    from cap_pilot.scene import WorldState
    from tests.test_grounding import _FakeMolmoByCamera
    molmo = _FakeMolmoByCamera({"tomato sauce": [((90, 30), "agentview: the second block"), ((30, 30), "wrist: the first block")]})
    ctx = fake_ctx(molmo, scene=FakeScene(plannable=True)); belief = SceneBelief("scene1", "s0")
    cams = R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")["tomato_sauce_1"]["cameras"]
    ob = belief.objects["tomato_sauce_1"]; top = next(c for c in ob.candidates if c.id == cams["agentview"]["top"])
    assert top.camera == "agentview" and cams["robot0_eye_in_hand"]["chosen"] == top.id and [key[2] for key in ctx.clouds if key[1] == top.id] == ["s0:robot0_eye_in_hand"]
    ob.human = top.id; ob.update_status()                                            # the task giver's pick leads
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))
    ctx.prim = SimpleNamespace(rollout=lambda *a: SimpleNamespace(grasp_ok=True, candidate_idx=0), execute=lambda *a, **kw: SimpleNamespace(contact=None))
    ctx.geometry = R.CorrectedOBB(None, FakeScene.table_top)
    _, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0))
    assert info["geometry"]["shape"]["cam"] == "robot0_eye_in_hand" and info["geometry"]["home_only"] is True
    born = ob.add_candidate([0.0, 0.3, 0.45], None, None, 1.3, "Ctop", points=top.points.copy()); ob.human = born.id      # no supporting cloud, born in a posed view
    _, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-1", np.random.default_rng(0))
    g = info["geometry"]
    assert g["shape"]["cam"] == "agentview" and g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views"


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
        print("act branch:", {"view_available": rec["available"], "view_candidate": rec.get("candidate"), "blocked": info["blocked"],
                              "grasp_ok_leaders": info["grasp_ok_leaders"], "grasp_candidate": info["grasp_candidate"], "hypotheses": info["hypotheses"],
                              "hypotheses_capped": info["hypotheses_capped"], "unperceived": info["plan_state_info"]["unperceived"],
                              "home_only": (None if info["geometry"] is None else info["geometry"]["home_only"]), "executed": call is not None,
                              "success": (None if call is None else call.success), "failure_stage": (None if call is None else call.failure_stage)})
        assert (call is None and info["blocked"]) or (call.version == "M-v4" and (info["geometry"] is None or info["geometry"]["fitted"] is True))
        lead = ob.leader()[0]                                    # R-21, R-22: the fitted pose names the leader; mixed views iff the view voted for the leader
        assert info["geometry"] is None or (ob.pose["candidate"] == lead.id and info["geometry"]["home_only"] is (rec.get("candidate") != lead.id))
    finally:
        scene.close()


def test_plan_state_corrects_every_object_with_a_home_cloud():
    """Commit 2, Task 4 (spec v1.2 5.2 item 3): the amodal corrector shifts the planning centre of every object whose candidate has a home-camera cloud,
    not only the target's; a fitted pose (already corrected by act) is left alone; without a corrector nothing moves and the record says so."""
    from cap_pilot.amodal import AmodalCorrector
    from cap_pilot.scene import WorldState
    q = np.array([1.0, 0.0, 0.0, 0.0])
    ctx = fake_ctx(_FakeMolmo({}), scene=FakeScene(plannable=True))
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), q), "ketchup_1": (np.array([0.1, 0.2, 0.45]), q)}, np.zeros(7))
    cloud = np.column_stack([np.linspace(-0.03, 0.03, 40), np.zeros(40), np.linspace(0.40, 0.50, 40)])
    sb = SceneBelief("scene1", "s0")
    for name, prompt, cx in (("tomato_sauce_1", "tomato sauce", 0.0), ("ketchup_1", "ketchup", 0.3)):
        ob = ObjectBelief(name, prompt); sb.objects[name] = ob
        ob.add_candidate([cx, 0.0, 0.45], [0.06, 0.06, 0.1], None, 1.3, "agentview", points=cloud + np.array([cx, 0.0, 0.0]), image_id="s0:agentview"); ob.update_status()
    st0, info0 = R.plan_state(ctx, sb)
    assert info0["corrections"] == {} and all(v["source"] == "candidate" for v in info0["poses"].values())
    ctx.corrector = AmodalCorrector("global", "contact"); ctx.corrector.obs[("all",)] = [(0.5, 1.0)]            # k = 0.5 for every shape
    st, info = R.plan_state(ctx, sb)
    assert set(info["corrections"]) == {"tomato_sauce_1", "ketchup_1"} and all(v["k"] == 0.5 for v in info["corrections"].values())
    for name in ("tomato_sauce_1", "ketchup_1"):
        assert not np.allclose(st.poses[name][0][:2], st0.poses[name][0][:2]) and np.allclose(st.poses[name][0][:2], info["corrections"][name]["corrected"]) and info["poses"][name]["source"] == "candidate_corrected"
    sb.objects["ketchup_1"].pose = {"center": [0.31, 0.01, 0.45], "yaw": 0.0, "candidate": sb.objects["ketchup_1"].leader()[0].id}      # a fitted pose: already corrected, left alone
    st2, info2 = R.plan_state(ctx, sb)
    assert np.allclose(st2.poses["ketchup_1"][0][:2], [0.31, 0.01]) and "ketchup_1" not in info2["corrections"] and info2["poses"]["ketchup_1"]["source"] == "fitted_pose"
    ctx.nonhome_images.add("s0:agentview")                                                                       # a non-home image's cloud is not corrected (R-38)
    assert "tomato_sauce_1" not in R.plan_state(ctx, sb)[1]["corrections"]


def test_act_records_the_planners_conclusion_in_full():
    """Commit 2, Task 4 (spec v1.2 5.2 item 6): act's info carries the planning poses, the leaders' rollout detail and every blocking hypothesis."""
    from types import SimpleNamespace
    from cap_pilot.scene import WorldState
    q = np.array([1.0, 0.0, 0.0, 0.0])

    class Prim:
        def rollout(self, st, obj, dest, seed):
            if np.allclose(st.poses["ketchup_1"][0][:2], [0.3, 0.0]):
                return SimpleNamespace(grasp_ok=True, candidate_idx=0, detail="leaders ok")
            return SimpleNamespace(grasp_ok=False, candidate_idx=None, detail="ketchup collides")

        def execute(self, obj, dest, call_id, rng, plan_state=None):
            raise AssertionError("blocked: nothing executes")
    ctx = fake_ctx(_FakeMolmo({}), scene=FakeScene(plannable=True)); ctx.prim = Prim(); ctx.geometry = R.CorrectedOBB(None, FakeScene.table_top)
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), q), "ketchup_1": (np.array([0.1, 0.2, 0.45]), q)}, np.zeros(7))
    belief = SceneBelief("scene1", "s0")
    tgt = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[tgt.name] = tgt
    cloud = np.column_stack([np.linspace(-0.03, 0.03, 40), np.linspace(-0.02, 0.02, 40), np.linspace(0.40, 0.50, 40)])
    c = tgt.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview", points=cloud)
    tgt.vote("s0:agentview", c.id, Witness("s0:agentview", "GroundHome", "agentview")); tgt.vote("s0:robot0_eye_in_hand", c.id, Witness("s0:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand")); tgt.update_status()
    nb = ObjectBelief("ketchup_1", "ketchup"); belief.objects[nb.name] = nb
    k0 = nb.add_candidate([0.3, 0.0, 0.45], None, None, 1.3, "agentview"); k1 = nb.add_candidate([0.1, 0.0, 0.45], None, None, 1.3, "robot0_eye_in_hand")
    nb.vote("s0:agentview", k0.id, Witness("s0:agentview", "GroundHome", "agentview")); nb.vote("s0:robot0_eye_in_hand", k1.id, Witness("s0:robot0_eye_in_hand", "GroundHome", "robot0_eye_in_hand")); nb.update_status()
    assert nb.status == "contested" and nb.leader()[0] is k0
    rec, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0))
    assert rec is None and info["blocked"] == ["ketchup_1"]
    assert info["collisions"]["leaders_rollout"] == "leaders ok" and info["collisions"]["blocked_by"] == ["ketchup_1"]
    assert info["collisions"]["failed_hypotheses"] == [{"hypothesis": {"ketchup_1": k1.id}, "grasp_ok": False, "candidate_idx": None, "detail": "ketchup collides"}]
    assert info["plan_state_info"]["poses"]["ketchup_1"]["xy"] == [0.3, 0.0] and info["plan_state_info"]["poses"]["tomato_sauce_1"]["source"] == "candidate"
