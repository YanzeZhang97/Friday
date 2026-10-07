### Task 8: Routines over the pilot modules (`agent/routines.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/routines.py`, `pilot/tests/_agent_fakes.py` (the fake Context builders, shared with Task 9's tests)
- Test: `pilot/tests/test_agent_routines.py`

**Interfaces:**
- Consumes: Tasks 1-7 (Task 1: `ordered_extent` and the extent convention `[hx, hy, hz]`, `leader()` with the human pick first, `extent_flags`; Task 3: `Knowledge.bind/declare_different/pair_key/clarified/env_p90/distinct_pairs/bindings`, `apply_bindings`; Task 4: `shuffled_letters`, `visible`, `draw_markers`, `ask_vocab`, `ask_yesno`; Task 5: `Evidence`; Task 6: `OracleTaskGiver.answer`; Task 7: `n_cands_bin`); `cap_pilot.perception.{fit_obb, yaw_from_obb, estimate_to_state, ObjectEstimate}` (`ObjectEstimate.R`: the box axes as columns); `cap_pilot.amodal.{shape_features, observation_from_contact, AmodalCorrector}`; `cap_pilot.observe.{AGREE_M, TIER, FAMILY, camera_pose, candidate_views, horizontal_dir, reachability, PosedWristCapture}`; `cap_pilot.observe_measure.{single_view_estimate, HOME_CAMS}`; `cap_pilot.collision.KinematicWorld.check(q7, CheckContext) -> CollisionResult(free, pairs)` (through `ctx.world`); `cap_pilot.primitive.stable_seed`; `Scene.base_pos`, `Scene.table_top`; tests: `tests.test_grounding.{_FakeMolmo, _frames}`, `tests.test_observe_measure.{_fr, _setup}`.
- Produces:
  - Constants: `HYPOTHESES_CAP = 8` (alternative neighbour hypotheses checked by `act` and by a view's availability; more: the leaders only, recorded as capped), `SEARCH_AHEAD_M = 0.5`.
  - `Context` dataclass: `scene, est, hybrid, molmo, kin, world, prim, cfg, canonical, table, knowledge, oracle, geometry, corrector, pairs: set, vocab: str, frames: dict, frames_hi: dict, tag: str, keep: list, clouds: dict` (`(object, candidate id, image id) -> cloud` of that image's voting mask only), `save_image` (callable `(name, rgb) -> path | None`, may be None), `shape_prior: dict` (prompt -> expected shape bin, logged only).
  - `shape_and_correction(corrector, points, center, cam_xyz, cam_name, table_top) -> (ShapeFeatures, xy, info)` (the one helper for shape features plus the corrector's centre; without a corrector xy is the centre and info says k = 0).
  - `CorrectedOBB(corrector: AmodalCorrector | None, table_top: float)` with `estimate(clouds: list, cam_xyz, cam_name: str, rng, correct: bool = True) -> dict | None` (`correct=False` leaves the centre uncorrected, info `skipped: mixed views`; keys `center`, `center_raw`, `yaw`, `shape`, `corr_info`, `points`; None without points or without a box).
  - `ground_home(ctx, belief, names: list, target: str) -> dict` (per name: `{"cameras": {cam: {"grounding": CamGrounding dict, "chosen": cand id | None, "top": cand id | None}}, "flags": {cand id: flags}, "status": str}`; candidates carry `ordered_extent(e.extent, e.R)`; only the chosen (voting) estimate's cloud enters `ctx.clouds`).
  - `verify_marked(ctx, ob, belief=None) -> dict` (with the SceneBelief, D is recomputed after the votes) (`n_cands`, `all_visible`, `answers`, `status_before`, `status_after`, `resolves`, `images`).
  - `view_plan(ctx, ob, fallback_xy=None) -> list[dict]` (the poses in ORDER: `name, cam_pos, cam_quat, c1, c2, same_as`; an object without live candidates gets the seven family poses around `fallback_xy`, else around the table point `SEARCH_AHEAD_M` in front of `scene.base_pos`, z = `scene.table_top`).
  - `hypotheses(belief, target, cap=HYPOTHESES_CAP) -> ([{name: Candidate}], capped: bool)` (every combination of the contested neighbours' live candidates except the all-leaders one; more than `cap`: none, capped True).
  - `observe_view(ctx, ob, view: dict, plan_ctxs: list[CheckContext], true_ctx: CheckContext, grasp_target: bool = True, hypotheses_capped: bool = False, belief=None) -> (dict, dict)`: `plan_ctxs[0]` is the leaders' planning state, the others one per hypothesis; the view is available only if reachability's IK solution is free in all of them; the view's candidate runs `extent_flags` (other None). Agent-visible record (`view, tier, same_as, available, ik_ok, roll_deg, n_ik, pairs_est, n_hypotheses, hypotheses_capped, blocked_by_hypothesis, pairs_hypothesis, resolves, status_after`, and `grounding, candidate, flags` when taken), eval record (`view, free_true, pairs_true`).
  - `ask_user(ctx, ob, kind: str = "which", belief=None) -> dict` (`kind, camera, n_visible, letters, answer, status_after, resolves, image, bound`; a letter answer sets `ob.human` and binds the name to that candidate's shape bin, keeping the excludes of an earlier binding and adding none; no distinctness fact), `clarify_pair(ctx, belief, prompt_a: str, prompt_b: str) -> dict` (`id = "{environment_id}:{a}~{b}"` with the names sorted, `tag`, `pair, camera, answers, letters, image, bound`).
  - `yes_no_check(ctx, ob, cam: str) -> Evidence | None` (the leader marked in the home frame of `cam`; kind `vlm_yesno_wrist` or `vlm_yesno_agent`).
  - `plan_state(ctx, belief, hypothesis: dict | None = None) -> (WorldState, info)`.
  - `act(ctx, belief, target: str, dest, call_id: str, rng, hypotheses_cap: int = HYPOTHESES_CAP, refit: bool = True) -> (CallRecord | None, dict)` (info: `blocked`, `plan_state_info`, `geometry` (with `fitted`), `hypotheses`, `hypotheses_capped`). With `refit` (or no pose yet) the pose is an OBB fit of the clouds of the images whose vote is on the leader, its jitter seeded by `np.random.default_rng(stable_seed(call_id, "geo"))`, so the executor's `rng` is first drawn by `execute`; with `refit=False` and `ob.pose` set (the one-shot arms) that pose is used and no fit runs. Sets `ctx.prim.last_record` and `ctx._last_geometry`.
  - `tests/_agent_fakes.py`: `FakeScene(plannable=False)` (`table_top`, `base_pos`; `world_state()` fails the test unless plannable), `visible_everywhere(fh, center)`, `table()`, `fake_ctx(molmo, truth=None, tag="s0", pairs=None, scene=None) -> Context` (scene 1's names, the synthetic 1x and 2x frames; `pairs` defaults to {(ketchup, tomato sauce)}; the oracle reads the given truth dict itself).
  - `learn_from_contact(ctx, rec, geometry: dict, target: str) -> dict | None`.
  - `physical_evidence(rec) -> Evidence`.

- [ ] **Step 1: Write the shared fakes and the failing tests**

The fake Context builders live once, in `pilot/tests/_agent_fakes.py` (Task 9's loop tests import them as well):

```python
# pilot/tests/_agent_fakes.py
"""Fakes shared by the agent's routine and loop tests (no scene, no server): a routines.Context over the pilot's synthetic frames, fake SAM3 and a fake
Molmo. The fake Molmo's point is a pixel of the 2x frame it is shown (128 x 96): (30, 30) lands in the fake text block at columns 10..20 of the 1x frame,
(90, 30) in the block at columns 40..50; a point outside both blocks gets a 9-pixel point mask that `fit_obb` rejects (fewer than 10 points)."""
import os
from types import SimpleNamespace
import numpy as np
from cap_pilot.agent import routines as R
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.knowledge import Knowledge
from cap_pilot.agent.oracle_user import OracleTaskGiver
from cap_pilot.scenecfg import SCENES
from tests.test_grounding import _frames
from tests.test_observe_measure import _fr, _setup

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS_PATH = os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")
PAIRS = {("ketchup", "tomato sauce")}
VOCAB = "alphabet soup, cream cheese box, ketchup, tomato sauce"


class FakeScene:
    """The scene attributes the routines read without the simulator. `world_state` fails the test unless `positions` is given (then: those objects at
    those positions, read at each call, identity quaternion; the loop's truth refresh reads them) or `plannable` (then: no poses)."""
    table_top = 0.4368
    base_pos = np.array([-0.51, 0.0, 0.42])

    def __init__(self, plannable: bool = False, positions: dict | None = None):
        self.plannable, self.positions = plannable, positions

    def world_state(self):
        if self.positions is not None:
            q = np.array([1.0, 0.0, 0.0, 0.0])
            return SimpleNamespace(poses={n: (np.asarray(p, float), q) for n, p in self.positions.items()}, robot_q=np.zeros(7))
        if not self.plannable:
            raise AssertionError("this fake test never plans")
        return SimpleNamespace(poses={}, robot_q=np.zeros(7))


def visible_everywhere(fh, center):
    """Stand-in for `marked.visible`: every candidate projects to pixel (10, 10) of the 2x frame and is visible."""
    return {"uv": (10, 10), "visible": True, "occluded": False, "z": 1.0}


def table() -> CapabilityTable:
    return CapabilityTable(load_priors(PRIORS_PATH), "t")


def fake_ctx(molmo, truth: dict | None = None, tag: str = "s0", pairs: set | None = None, scene=None) -> R.Context:
    """A Context for scene 1's names over the synthetic frames (1x: tests.test_observe_measure._fr, 2x: tests.test_grounding._frames). The oracle reads
    `truth` itself (the same dict object), so a test can change it in place; the default scene's world state reports the same dict's positions."""
    memo, est, hybrid = _setup(molmo)
    t = {} if truth is None else truth
    return R.Context(scene=(scene if scene is not None else FakeScene(positions=t)), est=est, hybrid=hybrid, molmo=molmo, kin=None, world=None, prim=None,
                     cfg=SCENES["scene1"], canonical={}, table=table(), knowledge=Knowledge("scene1"), oracle=OracleTaskGiver(lambda: t), geometry=None,
                     corrector=None, pairs=(PAIRS if pairs is None else pairs), vocab=VOCAB, frames=_fr(), frames_hi=_frames(128, 96), tag=tag, keep=[],
                     clouds={}, save_image=None)
```

Then the routine tests:

```python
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
```

- [ ] **Step 2: Run the fast tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_routines.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `routines.py`**

```python
"""The v1 routines (spec Section 3) over the pilot's modules: home grounding into candidates and votes, the marked question, the posed wrist view, the
question to the task giver, the proactive clarification, acting with the executor under every neighbour hypothesis, the geometry estimate, contact learning.
Truth is read in declared places only: the oracle (its own module); `reachability`'s true-state collision check, whose result goes to the eval record
only; `plan_state`, which takes z, tilt and the cans' yaw from the true state through `estimate_to_state` and leaves the non-working movables at the
pilot's true poses (spec Section 11); and the executor's physics. A working object without a leader is parked far behind the robot, never at its true pose."""
from __future__ import annotations
from dataclasses import dataclass, field
import itertools
import numpy as np
from cap_pilot.perception import fit_obb, yaw_from_obb, estimate_to_state, ObjectEstimate
from cap_pilot.amodal import shape_features, observation_from_contact
from cap_pilot.observe import AGREE_M, TIER, FAMILY, camera_pose, candidate_views, horizontal_dir, reachability, PosedWristCapture
from cap_pilot.observe_measure import single_view_estimate, HOME_CAMS
from cap_pilot.primitive import stable_seed
from cap_pilot.agent.belief import SceneBelief, ObjectBelief, Candidate, Witness, extent_flags, ordered_extent
from cap_pilot.agent.decide import n_cands_bin
from cap_pilot.agent.knowledge import apply_bindings
from cap_pilot.agent.marked import shuffled_letters, visible, draw_markers, ask_vocab, ask_yesno, LETTERS
from cap_pilot.agent.verify import Evidence

HYPOTHESES_CAP = 8      # alternative neighbour hypotheses checked by `act` and by a view's availability; more than this: the leaders only, recorded as capped
SEARCH_AHEAD_M = 0.5    # an absent object and nothing else seen: the search view looks at the table this far in front of the robot base
PARK_BEHIND_M = 2.0     # a working object without a leader is planned this far behind the robot base: out of every reach, never at its true pose (R-24)


@dataclass
class Context:
    scene: object; est: object; hybrid: object; molmo: object; kin: object; world: object; prim: object; cfg: object; canonical: dict
    table: object; knowledge: object; oracle: object; geometry: object; corrector: object
    pairs: set; vocab: str; frames: dict; frames_hi: dict; tag: str
    keep: list = field(default_factory=list)       # frames kept alive for the Memo (ids must stay unique within a state)
    clouds: dict = field(default_factory=dict)     # (object, candidate id, image id) -> cloud of that image's voting mask (spec 3.1)
    save_image: object = None                      # callable(name, rgb) -> path, or None
    shape_prior: dict = field(default_factory=dict)  # prompt -> expected shape bin from the language prior (logged only in v1, spec 3.3)
    nonhome_images: set = field(default_factory=set)  # image ids of a camera away from its home pose (a re-perception's wrist image): never home-only (R-38)


def shape_and_correction(corrector, points, center, cam_xyz, cam_name: str, table_top: float) -> tuple:
    """Shape features of a cloud seen from a camera and the corrector's planar centre: (ShapeFeatures, xy, info). Without a corrector the centre is
    unchanged and info says k = 0. Used by the single-view estimates, the geometry estimate and the one-shot arms."""
    f = shape_features(points, np.asarray(center, float), np.asarray(cam_xyz, float), cam_name, table_top)
    if corrector is not None:
        cxy, info = corrector.correct(np.asarray(center, float)[:2], f)
    else:
        cxy, info = np.asarray(center, float)[:2], {"k": 0.0, "n": 0, "key": None, "arm": None}
    return f, cxy, info


class CorrectedOBB:
    """v1 GeometryEstimator (spec 3.1): OBB of the union of the supporting clouds, centre corrected by the contact-learned k table."""

    def __init__(self, corrector, table_top: float):
        self.corrector, self.table_top = corrector, table_top

    def estimate(self, clouds: list, cam_xyz, cam_name: str, rng, correct: bool = True) -> dict | None:
        """`correct=False` fits the box but leaves the centre uncorrected (clouds from several viewing directions; the k table was learned per home camera)."""
        pts = [np.asarray(c, float) for c in clouds if c is not None and len(c)]
        if not pts:
            return None
        obb = fit_obb(np.vstack(pts), rng)
        if obb is None:
            return None
        cloud = obb.points if obb.points is not None else np.vstack(pts)
        f, cxy, info = shape_and_correction(self.corrector if correct else None, cloud, obb.center, cam_xyz, cam_name, self.table_top)
        if not correct:
            info = {**info, "skipped": "mixed views"}
        return {"center": [float(cxy[0]), float(cxy[1]), float(obb.center[2])], "center_raw": [float(v) for v in obb.center], "yaw": float(yaw_from_obb(obb)),
                "shape": f, "corr_info": info, "points": cloud}


def _image_id(ctx: Context, cam: str) -> str:
    return f"{ctx.tag}:{cam}"


def _estimate(ctx: Context, ob: ObjectBelief, frame, cam: str, mask, score: float, gap: float, seed: int, vote: bool, routine: str):
    """One single-view estimate into a candidate (deduplicated; extent [hx, hy, hz] from the box axes). With `vote` the image votes for it and its cloud
    is kept for the pose (spec 3.1: the pose comes from the clouds of the images that support the leader); a non-voting estimate keeps no cloud."""
    e = single_view_estimate(ctx.est, frame, ob.name, mask, score, gap, seed)
    if e is None:
        return None, None
    key = "agentview" if frame.name == "agentview" else "robot0_eye_in_hand"
    f, _, _ = shape_and_correction(None, e.points, e.center, frame.t, key, ctx.scene.table_top)
    ext = None if e.extent is None else ordered_extent(e.extent, e.R)
    cand = ob.add_candidate(e.center, ext, e.yaw, f.hd, cam, points=e.points, image_id=_image_id(ctx, cam))
    if vote:
        iid = _image_id(ctx, cam)
        ob.vote(iid, cand.id, Witness(iid, routine, cam, float(f.elev_deg)))
        ctx.clouds[(ob.name, cand.id, iid)] = e.points
    raw = Candidate(f"raw:{cam}", [float(v) for v in e.center], ext, e.yaw, f.hd, cand.shape_bin, cam, points=e.points)
    return cand, raw


def ground_home(ctx: Context, belief: SceneBelief, names: list, target: str) -> dict:
    """Spec 3.1 to 3.3: both home cameras' hybrid grounding per object; chosen and text-top estimates become candidates, the chosen one carries the image's
    vote; the extent checks mark; bindings exclude; the status rule runs; D is applied over all names."""
    out = {}
    for name in names:
        ob = belief.objects.setdefault(name, ObjectBelief(name, ctx.cfg.prompts[name]))
        raw = {}
        rec = {"cameras": {}, "flags": {}}
        for cam in HOME_CAMS:
            fr, fh = ctx.frames[cam], ctx.frames_hi[cam]
            ch = ctx.hybrid.ground_camera(fr, fh, ob.prompt, cam)
            chosen = top = None; raw_c = raw_t = None
            if ch.mask is not None:
                chosen, raw_c = _estimate(ctx, ob, fr, cam, ch.mask, ch.score, ch.gap, stable_seed(ctx.tag, name, cam), True, "GroundHome")
            if ch.text and (ch.info.instance_index or 0) != 0 or (ch.text and ch.info.used == "point"):
                r0 = ch.text[0]
                top, raw_t = _estimate(ctx, ob, fr, cam, np.asarray(r0["mask"], bool), float(r0["score"]), ch.gap, stable_seed(ctx.tag, name, cam, "top"), False, "GroundHome")
            raw[cam] = {"chosen": raw_c, "top": raw_t}
            rec["cameras"][cam] = {"grounding": ch.info.to_dict(), "chosen": (None if chosen is None else chosen.id), "top": (None if top is None else top.id)}
        for cam in HOME_CAMS:
            other_cam = HOME_CAMS[1 - HOME_CAMS.index(cam)]
            for key in ("chosen", "top"):
                r = raw[cam][key]
                if r is None:
                    continue
                others = [o for o in (raw[other_cam]["chosen"], raw[other_cam]["top"]) if o is not None and np.linalg.norm(o.xy - r.xy) < AGREE_M]
                cand = next(c for c in ob.candidates if np.linalg.norm(c.xy - r.xy) < AGREE_M)
                flags = extent_flags(r, others[0] if others else None, ctx.knowledge.env_p90(cand.shape_bin), name == target, ctx.frames[cam].t)
                for k, v in flags.items():
                    cand.flags[k] = bool(cand.flags.get(k)) or bool(v)
                rec["flags"][cand.id] = dict(cand.flags)
        apply_bindings(ob, ctx.knowledge, ctx.pairs)
        rec["status"] = ob.update_status()
        out[name] = rec
    belief.apply_duplicate_claims(ctx.knowledge.distinct_pairs())
    for name in names:
        out[name]["status"] = belief.objects[name].status
    return out


def _marks_for(ctx: Context, ob: ObjectBelief, seed_tag: str):
    """The live candidates to mark: at most len(LETTERS) of them, the best supported first (ties by id); any others stay unmarked this round."""
    sup = ob.support()
    cands = sorted(ob.cands_for_marking(), key=lambda c: (-sup.get(c.id, 0), c.id))[:len(LETTERS)]
    letters = shuffled_letters(len(cands), ctx.tag, ob.name, seed_tag)
    return cands, letters, dict(zip(letters, cands))


def _recheck_duplicates(ctx: Context, belief) -> None:
    """D is recomputed after every vote change (spec 3.3, amended at execution 2026-10-03): a resolved duplicate claim may confirm. `belief` None (unit tests) skips it."""
    if belief is not None:
        belief.apply_duplicate_claims(ctx.knowledge.distinct_pairs())


def verify_marked(ctx: Context, ob: ObjectBelief, belief=None) -> dict:
    """Spec 3.4: lettered discs on both home 2x renders, the vocab form (two or more candidates) or the yes/no form (one candidate); each image re-casts its vote."""
    cands, letters, by = _marks_for(ctx, ob, "mark")
    if not cands:                                                           # nothing live to mark (every candidate refuted or excluded)
        return {"n_cands": n_cands_bin(0), "all_visible": False, "answers": [], "status_before": ob.status, "status_after": ob.status, "resolves": False,
                "images": [], "skipped": "no live candidate"}
    answers, images = [], []
    all_vis = True
    for cam in HOME_CAMS:
        fh = ctx.frames_hi[cam]
        vis = {L: visible(fh, c.center) for L, c in by.items()}
        marks = [(vis[L]["uv"], L) for L in letters if vis[L]["visible"]]
        all_vis = all_vis and len(marks) == len(by)
        iid = _image_id(ctx, cam)
        if len(by) >= 2:
            if len(marks) < 2:
                answers.append({"camera": cam, "skipped": "fewer than two candidates visible"}); continue
            used = "".join(sorted(L for _, L in marks))                      # the question lists the letters alphabetically, as the spike did
            img = draw_markers(fh.rgb, marks)
            r = ask_vocab(ctx.molmo, img, used, ob.prompt, ctx.vocab); r["camera"] = cam; r["letters"] = used
            if r["letter"] in by:
                ob.vote(iid, by[r["letter"]].id, Witness(iid, "VerifyMarked", cam))
        else:
            L = letters[0]
            if not vis[L]["visible"]:
                answers.append({"camera": cam, "skipped": "candidate not visible"}); continue
            img = draw_markers(fh.rgb, [(vis[L]["uv"], L)])
            r = ask_yesno(ctx.molmo, img, L, ob.prompt); r["camera"] = cam; r["letters"] = L
            if r["answer"] == "yes":
                ob.vote(iid, by[L].id, Witness(iid, "VerifyMarked", cam))
            elif r["answer"] == "no" and ob.votes.get(iid) == by[L].id:
                del ob.votes[iid]
        if ctx.save_image is not None:
            images.append(ctx.save_image(f"{ctx.tag}_{ob.name}_{cam}_verify", img))
        answers.append(r)
    before = ob.status
    _recheck_duplicates(ctx, belief)
    after = ob.update_status()
    return {"n_cands": n_cands_bin(len(cands)), "all_visible": all_vis, "answers": answers, "status_before": before, "status_after": after,
            "resolves": after == "confirmed", "images": images}


def view_plan(ctx: Context, ob: ObjectBelief, fallback_xy=None) -> list:
    """The eleven poses of stage 1 for this object's candidates (candidate-aware first), minus pose twins. An object without live candidates gets the
    seven family poses around a search centre on the table: `fallback_xy` (the loop passes the mean of the other objects' candidate centres), else the
    point SEARCH_AHEAD_M in front of the robot base."""
    cands = [{"center": c.center} for c in ob.cands_for_marking()]
    lead = ob.leader()[0]
    if lead is not None:
        c = np.asarray(lead.center, float)
    else:
        xy = np.asarray(fallback_xy, float)[:2] if fallback_xy is not None else np.asarray(ctx.scene.base_pos, float)[:2] + np.array([SEARCH_AHEAD_M, 0.0])
        c = np.array([float(xy[0]), float(xy[1]), float(ctx.scene.table_top)])
    u = horizontal_dir(ctx.frames["agentview"].t, c)
    a_views = candidate_views(cands, u) if cands else []
    twins = {p["same_as"] for p in a_views if p.get("same_as")}
    fam = [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None} for s in FAMILY if s.name not in twins]
    return a_views + fam


def observe_view(ctx: Context, ob: ObjectBelief, view: dict, plan_ctxs: list, true_ctx, grasp_target: bool = True, hypotheses_capped: bool = False, belief=None) -> tuple:
    """Spec 3.5: reachability against the leaders' planning state (plan_ctxs[0]); the IK solution must also be free in every alternative neighbour
    hypothesis (plan_ctxs[1:], from `hypotheses`); then the real wrist camera posed there, one more image and vote, and the extent checks on the view's
    candidate (spec 3.2). The true-state collision result goes to the eval record only."""
    reach = reachability(ctx.kin, ctx.world, view["cam_pos"], view["cam_quat"], plan_ctxs[0], true_ctx)
    available, blocked_by, pairs_h = bool(reach["available"]), None, []
    if available:
        for i, pc in enumerate(plan_ctxs[1:], start=1):
            chk = ctx.world.check(np.asarray(reach["q"], float), pc)
            if not chk.free:
                available, blocked_by, pairs_h = False, i, [[str(a), str(b), float(d)] for a, b, d in chk.pairs[:5]]
                break
    rec = {"view": view["name"], "tier": TIER[view["name"]], "same_as": view.get("same_as"), "available": available, "ik_ok": bool(reach["ik_ok"]),
           "roll_deg": reach["roll_deg"], "n_ik": reach["n_ik"], "pairs_est": reach["pairs_est"], "n_hypotheses": len(plan_ctxs),
           "hypotheses_capped": bool(hypotheses_capped), "blocked_by_hypothesis": blocked_by, "pairs_hypothesis": pairs_h, "resolves": False, "status_after": ob.status}
    ev = {"view": view["name"], "free_true": reach["free_true"], "pairs_true": reach["pairs_true"]}
    if not available:
        return rec, ev
    with PosedWristCapture(ctx.scene) as pw:
        f1 = pw.capture(reach["q"], 1, ctx.est.W, ctx.est.H); f2 = pw.capture(reach["q"], 2, ctx.est.W, ctx.est.H)
    f1.name = f2.name = view["name"]
    ctx.keep.extend((f1, f2))
    ch = ctx.hybrid.ground_camera(f1, f2, ob.prompt, view["name"])
    rec["grounding"] = ch.info.to_dict()
    if ch.mask is not None:
        cand, raw = _estimate(ctx, ob, f1, view["name"], ch.mask, ch.score, ch.gap, stable_seed(ctx.tag, ob.name, view["name"]), True, "ObserveView")
        rec["candidate"] = None if cand is None else cand.id
        if cand is not None:
            flags = extent_flags(raw, None, ctx.knowledge.env_p90(cand.shape_bin), grasp_target, f1.t)
            for k, v in flags.items():
                cand.flags[k] = bool(cand.flags.get(k)) or bool(v)
            rec["flags"] = dict(cand.flags)
    _recheck_duplicates(ctx, belief)
    rec["status_after"] = ob.update_status()
    rec["resolves"] = rec["status_after"] == "confirmed"
    return rec, ev


def _best_camera(ctx: Context, cands: list, letters: list) -> tuple:
    best = None
    for cam in HOME_CAMS:
        vis = {L: visible(ctx.frames_hi[cam], c.center) for L, c in zip(letters, cands)}
        n = sum(1 for v in vis.values() if v["visible"])
        if best is None or n > best[1]:
            best = (cam, n, vis)
    return best


def _marks_dict(cands: list, letters: list, vis: dict) -> dict:
    return {L: {"center": [float(v) for v in c.center], "visible": bool(vis[L]["visible"])} for L, c in zip(letters, cands)}


def ask_user(ctx: Context, ob: ObjectBelief, kind: str = "which", belief=None) -> dict:
    """Spec 3.6 (amended at pre-flight) and 8: one "which letter" question with a marked image; the answer is a human witness. A letter confirms that
    candidate and writes a binding for the name (its shape bin; no new exclusion, no distinctness fact: those come from the proactive clarification of a
    pair); 'none' refutes every marked candidate."""
    if kind == "on_table":
        a = ctx.oracle.answer({"kind": "on_table", "object": ob.name, "prompt": ob.prompt, "marks": {}})["answer"]
        return {"kind": kind, "answer": a, "status_after": ob.status, "resolves": False, "image": None}
    cands, letters, by = _marks_for(ctx, ob, "ask")
    cam, n_vis, vis = _best_camera(ctx, cands, letters)
    if n_vis == 0:
        return {"kind": kind, "camera": cam, "n_visible": 0, "letters": letters, "answer": "no_visible_candidate", "skipped": True, "status_after": ob.status, "resolves": False, "image": None}
    marks = _marks_dict(cands, letters, vis)
    img_path = None
    if ctx.save_image is not None:
        img_path = ctx.save_image(f"{ctx.tag}_{ob.name}_{cam}_ask", draw_markers(ctx.frames_hi[cam].rgb, [(vis[L]["uv"], L) for L in letters if vis[L]["visible"]]))
    a = ctx.oracle.answer({"kind": "which", "object": ob.name, "prompt": ob.prompt, "marks": marks})["answer"]
    bound = None
    if a in by:
        ob.human, bound = by[a].id, by[a].shape_bin
        kept = ctx.knowledge.bindings.get(ob.prompt, {}).get("excludes", [])          # an earlier pair clarification's exclusion stays
        ctx.knowledge.bind(ob.prompt, bound, kept, {"kind": "which", "answer": a, "tag": ctx.tag, "image": img_path})
    elif a == "none":
        ob.refuted.extend(c.id for c in cands if c.id not in ob.refuted)
    _recheck_duplicates(ctx, belief)
    status = ob.update_status()
    return {"kind": kind, "camera": cam, "n_visible": n_vis, "letters": letters, "answer": a, "status_after": status, "resolves": status == "confirmed",
            "image": img_path, "bound": bound}


def clarify_pair(ctx: Context, belief: SceneBelief, prompt_a: str, prompt_b: str) -> dict:
    """Spec 4.1: the proactive clarification of a confusable pair, once per environment: both names' candidates in one marked image, one question per name;
    the answers become bindings (shape bin, exclusion) and a distinctness fact. The record's id "{environment_id}:{a}~{b}" (names sorted) counts the pair
    once however many step records carry it (gate E-3); `tag` says in which state it was asked."""
    name_of = {ob.prompt: ob.name for ob in belief.objects.values()}
    obs = [belief.objects[name_of[p]] for p in (prompt_a, prompt_b) if p in name_of]
    merged = []                                                   # one entry per distinct body: (center, source candidate)
    for ob in obs:
        for c in ob.cands_for_marking():
            if all(np.linalg.norm(c.xy - m[1].xy) >= AGREE_M for m in merged):
                merged.append((ob, c))
    merged = sorted(merged, key=lambda m: (-m[0].support().get(m[1].id, 0), m[1].id))[:len(LETTERS)]     # at most four marks, the best supported first
    letters = shuffled_letters(len(merged), ctx.tag, prompt_a, prompt_b, "clarify")
    cands = [m[1] for m in merged]
    cam, n_vis, vis = _best_camera(ctx, cands, letters) if cands else (HOME_CAMS[0], 0, {})
    marks = _marks_dict(cands, letters, vis) if cands else {}
    pa, pb = sorted((prompt_a, prompt_b))
    if n_vis == 0:                                                        # nothing to point at: no question, the pair's budget stays unspent
        return {"id": f"{belief.environment_id}:{pa}~{pb}", "tag": ctx.tag, "pair": [prompt_a, prompt_b], "camera": cam, "answers": {}, "letters": letters,
                "image": None, "bound": {}, "skipped": "no visible candidate"}
    img_path = None
    if ctx.save_image is not None and cands:
        img_path = ctx.save_image(f"{ctx.tag}_clarify_{prompt_a}_{prompt_b}".replace(" ", "-"), draw_markers(ctx.frames_hi[cam].rgb, [(vis[L]["uv"], L) for L in letters if vis[L]["visible"]]))
    answers, chosen = {}, {}
    for ob in obs:
        a = ctx.oracle.answer({"kind": "which", "object": ob.name, "prompt": ob.prompt, "marks": marks})["answer"] if cands else "none"
        answers[ob.prompt] = a
        if a in dict(zip(letters, cands)):
            src = dict(zip(letters, cands))[a]
            own = ob.add_candidate(src.center, src.extent, src.yaw, src.hd, src.camera, points=src.points)
            ob.human = own.id; chosen[ob.prompt] = own
        ob.update_status()
    _recheck_duplicates(ctx, belief)                                      # the picks moved two leaders: D is recomputed for every object
    for ob in obs:
        other = prompt_b if ob.prompt == prompt_a else prompt_a
        c = chosen.get(ob.prompt)
        ctx.knowledge.bind(ob.prompt, (None if c is None else c.shape_bin), [other], {"answers": answers, "tag": ctx.tag, "image": img_path})
    ctx.knowledge.declare_different(prompt_a, prompt_b)
    key = ctx.knowledge.pair_key(prompt_a, prompt_b)
    if key not in ctx.knowledge.clarified:
        ctx.knowledge.clarified.append(key)
    for ob in obs:
        apply_bindings(ob, ctx.knowledge, ctx.pairs)
    return {"id": f"{belief.environment_id}:{pa}~{pb}", "tag": ctx.tag, "pair": [prompt_a, prompt_b], "camera": cam, "answers": answers, "letters": letters,
            "image": img_path, "bound": {p: (c.shape_bin if c else None) for p, c in chosen.items()}, "skipped": None}


def yes_no_check(ctx: Context, ob: ObjectBelief, cam: str):
    """Spec 3.8: 'is the marked object the {prompt}?' on the leader in a home frame; evidence kind by camera class (weights in verify.WEIGHTS)."""
    lead = ob.leader()[0]
    if lead is None:
        return None
    v = visible(ctx.frames_hi[cam], lead.center)
    if not v["visible"]:
        return None
    r = ask_yesno(ctx.molmo, draw_markers(ctx.frames_hi[cam].rgb, [(v["uv"], "A")]), "A", ob.prompt)
    kind = "vlm_yesno_wrist" if cam == "robot0_eye_in_hand" else "vlm_yesno_agent"
    return Evidence(kind, {"answer": r["answer"], "raw": r["raw"], "camera": cam, "candidate": lead.id})


def plan_state(ctx: Context, belief: SceneBelief, hypothesis: dict | None = None):
    """The planning state from the belief: every object with a leader at its pose (or the hypothesised candidate); as in the pilot, z, tilt and the cans' yaw
    come from the true state through `estimate_to_state` (spec Section 11)."""
    ests, unperceived = {}, []
    park = np.asarray([float(ctx.scene.base_pos[0]) - PARK_BEHIND_M, float(ctx.scene.base_pos[1]), float(ctx.scene.table_top)], float)
    for name, ob in belief.objects.items():
        cand = hypothesis[name] if hypothesis and name in hypothesis else ob.leader()[0]
        if cand is None:                                                                 # nothing perceived: parked far behind the base, not at its true pose (R-24)
            e = ObjectEstimate(name=name, view="agentview"); e.center = park.copy(); e.yaw = 0.0; e.failed = False
            ests[name] = e; unperceived.append(name); continue
        own = ob.pose if ob.pose and ob.pose.get("candidate") == cand.id else None       # a pose fitted for another candidate is stale (R-21)
        pose = own if (not hypothesis or name not in hypothesis) and own else {"center": cand.center, "yaw": cand.yaw}
        e = ObjectEstimate(name=name, view="agentview"); e.center = np.asarray(pose["center"], float); e.yaw = pose["yaw"]; e.failed = False
        ests[name] = e
    st, info = estimate_to_state(ctx.scene.world_state(), ests, ctx.canonical, fallback=None, box_like=ctx.cfg.box_like)
    return st, {**info, "unperceived": unperceived}


def hypotheses(belief: SceneBelief, target: str, cap: int = HYPOTHESES_CAP) -> tuple:
    """The alternative states of the contested neighbours (spec 3.5, 3.7): every combination of their live candidates except the all-leaders one, as
    [{name: Candidate}], and whether the cap cut them: more than `cap` alternatives return none (the leaders only) with capped = True."""
    contested = [(n, o) for n, o in belief.objects.items() if n != target and o.status == "contested" and len(o.cands_for_marking()) > 1]
    if not contested:
        return [], False
    if int(np.prod([len(o.cands_for_marking()) for _, o in contested])) - 1 > cap:
        return [], True
    leaders = {n: o.leader()[0] for n, o in contested}
    out = []
    for combo in itertools.product(*[o.cands_for_marking() for _, o in contested]):
        hyp = {n: c for (n, _), c in zip(contested, combo)}
        if any(hyp[n] is not leaders[n] for n in hyp):
            out.append(hyp)
    return out, False


def act(ctx: Context, belief: SceneBelief, target: str, dest, call_id: str, rng, hypotheses_cap: int = HYPOTHESES_CAP, refit: bool = True) -> tuple:
    """Spec 3.7 and 4.6. The pose: with `refit`, an OBB fit of the clouds of the images that support the leader, its jitter seeded by `call_id` so the
    executor's noise stream `rng` is not drawn before `execute` (spec 9.1); without it (the one-shot arms) the pose the one-shot estimate set is used as
    it is and no fit runs. Then a planning rollout under every alternative of the contested neighbours (`hypotheses`); if one breaks the grasp plan, the
    neighbour is reported as blocking and nothing is executed; else the executor runs."""
    ob = belief.objects[target]
    lead = ob.leader()[0]
    keys = [k for k in ctx.clouds if k[0] == target and k[1] == lead.id and ob.votes.get(k[2]) == lead.id]
    cams = {k[2].rsplit(":", 1)[-1] for k in keys}
    if keys:                                                                             # the corrector's camera is the one the fitted clouds come from (R-27, as the pilot's principal_camera)
        cam = "robot0_eye_in_hand" if cams <= {"robot0_eye_in_hand"} else "agentview"
        home_only = cams <= set(HOME_CAMS) and not any(k[2] in ctx.nonhome_images for k in keys)   # a posed view's cloud changes the viewing direction the corrector was learned for (R-22, R-38)
    else:
        cam = lead.camera if lead.camera in HOME_CAMS else "agentview"
        home_only = lead.camera in HOME_CAMS and lead.image_id not in ctx.nonhome_images     # a leader born in a non-home capture (R-44)
    cam_xyz = ctx.frames[cam].t
    fitted = bool(refit or ob.pose is None or ob.pose.get("candidate") != lead.id)
    if fitted:
        supporting = [ctx.clouds[k] for k in keys]
        geo = ctx.geometry.estimate(supporting or [lead.points], cam_xyz, cam, np.random.default_rng(stable_seed(call_id, "geo")), correct=home_only)
        if geo is not None:
            geo["home_only"] = home_only
            ob.pose = {"center": geo["center"], "yaw": geo["yaw"], "candidate": lead.id}
    else:
        f, _, _ = shape_and_correction(None, lead.points, lead.center, cam_xyz, cam, ctx.scene.table_top)
        geo = {"center": [float(v) for v in ob.pose["center"]], "center_raw": [float(v) for v in lead.center], "yaw": ob.pose["yaw"], "shape": f,
               "corr_info": None, "points": lead.points, "home_only": True}
    st, info = plan_state(ctx, belief)
    r0 = ctx.prim.rollout(st, target, dest, stable_seed(call_id, "hyp", "leaders"))     # the grasp the executor will take (first feasible candidate under the leaders)
    hyps, capped = hypotheses(belief, target, hypotheses_cap)
    blocked = set()
    for hyp in hyps:
        st_h, _ = plan_state(ctx, belief, hypothesis=hyp)
        r = ctx.prim.rollout(st_h, target, dest, stable_seed(call_id, "hyp", *[c.id for c in hyp.values()]))
        if not r.grasp_ok or (r0.grasp_ok and r.candidate_idx != r0.candidate_idx):     # R-26: that same grasp must be the one every alternative allows
            blocked.update(n for n, c in hyp.items() if c is not belief.objects[n].leader()[0])
    geo_rec = None if geo is None else {"center": geo["center"], "center_raw": geo["center_raw"], "yaw": geo["yaw"], "shape": geo["shape"].to_dict(),
                                        "corr_info": geo["corr_info"], "fitted": fitted, "home_only": geo.get("home_only", True)}
    out = {"blocked": sorted(blocked), "plan_state_info": info, "geometry": geo_rec, "hypotheses": len(hyps), "hypotheses_capped": capped,
           "grasp_candidate": (None if r0.candidate_idx is None else int(r0.candidate_idx)), "grasp_ok_leaders": bool(r0.grasp_ok)}
    ctx.prim.last_record = None                       # the executor's record, read by the driver for calls.eval.jsonl and the truth plan success
    if blocked:
        return None, out
    rec = ctx.prim.execute(target, dest, call_id, rng, plan_state=st)
    ctx.prim.last_record = rec
    ctx._last_geometry = geo
    return rec, out


def learn_from_contact(ctx: Context, rec, geometry: dict | None, target: str):
    """The pilot's `_learn`: the contact log's agent-visible fields into the corrector's observation (spec Section 7)."""
    if ctx.corrector is None or geometry is None or rec is None or not rec.contact:
        return None
    if geometry.get("home_only") is False:                                  # R-22: a union with a posed view is not the regime the k table describes
        return None
    visible_fields = {k: v for k, v in rec.contact.items() if not k.startswith("truth")}
    zg = ctx.prim.grasp_height(target)
    obs = observation_from_contact(visible_fields, np.asarray(geometry["center_raw"], float)[:2], geometry["points"], geometry["shape"], z_band=(zg - 0.015, zg + 0.015))
    return None if obs is None else ctx.corrector.observe(geometry["shape"], obs)


def physical_evidence(rec) -> Evidence:
    """Physical outcome of a call, agent-visible fields only: placed = the executor's own dest check (release stage ok), closed on nothing = gap below 4 mm."""
    stages = {s["name"]: s for s in getattr(rec, "stages", [])}
    contact = rec.contact or {}
    gap = contact.get("gap_final")
    closed_on_nothing = bool(rec.failure_stage == "grasp_exec" and (gap is not None and gap < 0.004))
    placed = bool(rec.success) or bool(stages.get("release", {}).get("ok")) and rec.failure_stage in (None, "return")
    return Evidence("physical", {"placed": placed, "closed_on_nothing": closed_on_nothing, "held_after_lift": contact.get("held_after_lift"), "failure_stage": rec.failure_stage})
```

- [ ] **Step 4: Run the fast tests**

Run: `pilot/run.sh pytest tests/test_agent_routines.py -q`
Expected: 14 passed, 1 skipped. If a grounding test casts no vote (`ob.votes` empty, a KeyError on `ob.witnesses[...]`), check the fake Molmo point first: `HybridGrounder` reads the point as a pixel of the 2x frame (`_frames(128, 96)`) and halves it, so (30, 30) lands in the fake text block at columns 10..20 of the 1x frame; a point outside both blocks yields a 9-pixel point mask that `fit_obb` rejects (fewer than its 10 points), and no chosen estimate, no vote and no witness follow. A degenerate D (hd = inf) is not a failure: `shape_bin` bins it as `tall`.

- [ ] **Step 5: Run the slow test once (servers up)**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state -q`
Expected: 1 passed (about one minute: scene build, IK warm-up, one view, one grasp).

- [ ] **Step 6: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-8`

