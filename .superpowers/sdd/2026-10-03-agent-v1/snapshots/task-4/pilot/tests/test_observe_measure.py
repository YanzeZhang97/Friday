import time
import numpy as np
import pytest
from tests.test_grounding import _frames, _FakeMolmo, _FakeMolmoByCamera, _FakeSam3Instances


def _fr(W=64, H=48, depth=0.10):
    """Synthetic 1x frames for the measurement tests: both cameras share one pose and a flat 0.10 m depth, so the same pixels in the two cameras
    are the same world points (the views can agree) and the fake text instances (columns 10..20 and 40..50) are about 5 cm apart."""
    from cap_pilot.perception import CameraFrame, intrinsics
    K = intrinsics(45.0, W, H); t = np.array([0.6, 0.0, 0.96])
    return {cam: CameraFrame(cam, np.zeros((H, W, 3), np.uint8), np.full((H, W), depth, np.float32), None, K, np.eye(3), t) for cam in ("agentview", "robot0_eye_in_hand")}


class _SlowMolmo(_FakeMolmo):
    """_FakeMolmo only reports a latency of 0.01 s; this one also takes 0.03 s per request, so that a camera's wall time (Molmo and SAM3) is more than Molmo's own latency."""
    def point(self, rgb, prompt):
        time.sleep(0.03)
        return super().point(rgb, prompt)


def _setup(molmo):
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import HybridGrounder
    from cap_pilot.grounding_measure import Memo
    memo = Memo(_FakeSam3Instances(), molmo)
    est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}, W=64, H=48)
    return memo, est, HybridGrounder(memo, memo, scale=2)


def _truth(fr):
    """Truth under the fake frames: the top text block's centre is the alphabet soup, the second block's the tomato sauce."""
    from cap_pilot.observe_measure import single_view_estimate
    a = np.zeros((48, 64), bool); a[10:20, 10:20] = True
    b = np.zeros((48, 64), bool); b[10:20, 40:50] = True
    from cap_pilot.perception import PoseEstimator
    e = PoseEstimator(scene=None, client=None)
    ca = single_view_estimate(e, fr["agentview"], "alphabet_soup_1", a, 0.6, 0.2, 1).center
    cb = single_view_estimate(e, fr["agentview"], "tomato_sauce_1", b, 0.4, 0.2, 1).center
    return {"alphabet_soup_1": (float(ca[0]), float(ca[1]), 0.45), "tomato_sauce_1": (float(cb[0]), float(cb[1]), 0.45), "basket_1": (0.5, 0.5, 0.45)}


_META = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene2", "target": "alphabet_soup_1", "band": "near", "clearance": 0.02}


def _measure(molmo, working, control_frac, observe_fn=None, truth=None):
    """measure_state_observe on the fake frames with the H / T / P2x grounders. Returns (rows, memo, calls); `calls` logs the h_ests of every call of
    the default observe_fn (every view available, the real wrist's frames; only "available" is read from its reach), which `observe_fn` replaces; `truth` defaults to _truth(frames)."""
    from cap_pilot.observe_measure import measure_state_observe
    from cap_pilot.perception import TextGrounder
    from cap_pilot.grounding import PointGrounder
    fr, hi = _fr(), _frames(128, 96); truth = truth or _truth(fr)
    memo, est, hyb = _setup(molmo)
    grounders = {"H": hyb, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    calls = []

    def available(cam_pos, cam_quat, h_ests):
        calls.append(h_ests)
        return {"available": True}, _fr()["robot0_eye_in_hand"], _frames(128, 96)["robot0_eye_in_hand"]
    rows = measure_state_observe(est, memo, hyb, grounders, fr, hi, list(working), est.prompts, truth, 0.4, dict(_META), observe_fn or available, control_frac=control_frac)
    return rows, memo, calls


def _agreeing_home():
    """Both cameras' home records with Molmo on the top block: the cameras agree, no hybrid flag, one candidate."""
    from cap_pilot.observe_measure import cam_record
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo, est, hyb = _setup(_FakeMolmo({"alphabet soup": ((30, 30), "<points ...>")}))
    return {cam: cam_record(hyb, est, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}


def _shifted(home, cam, dx=0.0, dz=0.0):
    """A copy of the home records with both single-view centres of one camera moved by dx along x and by dz up (metres)."""
    import copy
    h = copy.deepcopy(home)
    for key in ("chosen_estimate", "text_top_estimate"):
        h[cam][key]["center"][0] += dx; h[cam][key]["center"][2] += dz
    return h


def _timeless(x):
    """A row without its wall-clock fields (the cameras' wall times and the grounders' latencies), to compare two runs."""
    if isinstance(x, dict):
        return {k: _timeless(v) for k, v in x.items() if k not in ("wall_s", "latency_s")}
    if isinstance(x, (list, tuple)):
        return [_timeless(v) for v in x]
    return x


def test_single_view_estimate_and_summary():
    from cap_pilot.observe_measure import single_view_estimate, est_summary
    from cap_pilot.perception import PoseEstimator
    fr = _fr(); e = PoseEstimator(scene=None, client=None)
    m = np.zeros((48, 64), bool); m[10:20, 10:20] = True
    a = single_view_estimate(e, fr["agentview"], "alphabet_soup_1", m, 0.6, 0.2, 7)
    b = single_view_estimate(e, fr["agentview"], "alphabet_soup_1", m, 0.6, 0.2, 7)
    assert a is not None and np.allclose(a.center, b.center) and a.merge_mode == "agent"           # seeded: identical
    w = single_view_estimate(e, fr["robot0_eye_in_hand"], "alphabet_soup_1", m, 0.6, 0.2, 7)
    assert w is not None and w.merge_mode == "wrist"
    assert single_view_estimate(e, fr["agentview"], "alphabet_soup_1", None, 0.0, 0.0, 7) is None
    assert single_view_estimate(e, fr["agentview"], "alphabet_soup_1", np.zeros((48, 64), bool), 0.0, 0.0, 7) is None
    truth = {"alphabet_soup_1": (a.center[0] + 0.01, a.center[1], 0.45), "basket_1": (0.5, 0.5, 0.45)}
    s = est_summary(a, "alphabet_soup_1", truth)
    assert set(s) == {"center", "extent", "n_points", "landing", "err_norm"} and s["landing"] == "alphabet_soup_1" and abs(s["err_norm"] - 0.01) < 1e-6
    assert est_summary(None, "alphabet_soup_1", truth) is None


def test_cam_record_fields_and_the_three_cases():
    from cap_pilot.observe_measure import cam_record
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo, est, hyb = _setup(_SlowMolmo({"alphabet soup": ((90, 30), "<points ...>")}))      # the point (2x 90, 30 -> 45, 15) lands in the second instance
    r = cam_record(hyb, est, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert set(r) >= {"name", "hypothetical", "instances", "molmo", "point_mask", "chosen", "chosen_estimate", "text_top_estimate"}
    assert r["name"] == "agentview" and r["hypothetical"] is False
    assert [i["score"] for i in r["instances"]] == [0.6, 0.4] and r["instances"][1]["contains_point"] is True and r["instances"][0]["contains_point"] is False
    assert r["instances"][0]["landing"] == "alphabet_soup_1" and r["instances"][1]["landing"] == "tomato_sauce_1"
    assert r["molmo"]["point"] == [45, 15] and r["molmo"]["kind"] == "point" and r["molmo"]["latency_s"] == 0.01 and r["molmo"]["wall_s"] >= 0.02   # the fake reports 0.01 s but takes 0.03 s; the camera's wall time includes Molmo's request and SAM3
    assert r["chosen"] == {"source": "text_instance", "instance_index": 1, "flag": None, "px": 100, "landing": "tomato_sauce_1"}
    assert r["chosen_estimate"]["landing"] == "tomato_sauce_1" and r["text_top_estimate"]["landing"] == "alphabet_soup_1" and r["point_mask"] is None
    memo2, est2, hyb2 = _setup(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}))   # outside every instance: the point mask
    r2 = cam_record(hyb2, est2, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert r2["chosen"]["source"] == "point_mask" and r2["chosen"]["flag"] == "point_outside_text" and r2["point_mask"]["px"] == 9
    memo3, est3, hyb3 = _setup(_FakeMolmo({"alphabet soup": (None, "There are none.")}))
    r3 = cam_record(hyb3, est3, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1, hypothetical=True)
    assert r3["chosen"]["source"] == "text_top" and r3["chosen"]["flag"] == "no_point" and r3["hypothetical"] is True and r3["molmo"]["kind"] == "none"
    # nothing at all: no instance, no point -> chosen px 0, estimates None, no exception
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import HybridGrounder
    from cap_pilot.grounding_measure import Memo
    memo4 = Memo(_FakeSam3Instances(instances=False), _FakeMolmo({"alphabet soup": (None, "There are none.")}))
    est4 = PoseEstimator(scene=None, client=memo4, prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48)
    r4 = cam_record(HybridGrounder(memo4, memo4, scale=2), est4, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert r4["instances"] == [] and r4["chosen"]["px"] == 0 and r4["chosen_estimate"] is None and r4["text_top_estimate"] is None


def test_cam_record_asks_molmo_once_per_camera_at_scale_one():
    """At scale 1 the hybrid works on the 1x frame whatever frame_hi is handed in: one Molmo request, not one on each frame."""
    from cap_pilot.observe_measure import cam_record
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import HybridGrounder
    from cap_pilot.grounding_measure import Memo
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    molmo = _FakeMolmo({"alphabet soup": ((45, 15), "<points ...>")})
    memo = Memo(_FakeSam3Instances(), molmo)
    est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48)
    r = cam_record(HybridGrounder(memo, memo, scale=1), est, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert molmo.seen == [((48, 64, 3), "alphabet soup")] and memo.n_calls["point"] == 1             # the 1x frame, once
    assert r["molmo"]["point"] == [45, 15] and r["molmo"]["point_src"] is None and r["chosen"]["instance_index"] == 1


def test_candidates_dedup_and_trigger_flags():
    from cap_pilot.observe_measure import cam_record, candidates, trigger_flags
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    # agentview: Molmo on the second instance (disagrees with the text top); wrist: Molmo on the top instance
    memo, est, hyb = _setup(_FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")]}))
    home = {cam: cam_record(hyb, est, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    cands = candidates(home)
    assert len(cands) == 2 and {c["landing"] for c in cands} == {"alphabet_soup_1", "tomato_sauce_1"}       # four estimates, two distinct bodies
    assert all(len(c["center"]) == 3 for c in cands) and cands[0]["source"] == "agentview:chosen_estimate"
    merged = {"alphabet_soup_1": home["agentview"]["chosen_estimate"]["center"], "tomato_sauce_1": home["agentview"]["chosen_estimate"]["center"]}
    t = trigger_flags(home, merged, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert t["W"] is True and t["X3"] is True and t["X2"] is True and t["X4"] is True and t["D"] is True and t["primary"] is True
    assert t["view_distance"] is not None and t["view_distance"] > 0.04
    # agreeing cameras, no duplicate: nothing fires
    memo2, est2, hyb2 = _setup(_FakeMolmo({"alphabet soup": ((30, 30), "<points ...>")}))
    home2 = {cam: cam_record(hyb2, est2, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    far = {"alphabet_soup_1": home2["agentview"]["chosen_estimate"]["center"], "tomato_sauce_1": [9.0, 9.0, 0.45]}
    t2 = trigger_flags(home2, far, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert t2["W"] is False and t2["X3"] is False and t2["D"] is False and t2["primary"] is False and t2["view_distance"] < 0.03
    # one camera without an estimate: W from its flag, X undefined (False), no exception
    memo3, est3, hyb3 = _setup(_FakeMolmoByCamera({"alphabet soup": [((30, 30), "<points ...>"), (None, "There are none.")]}))
    home3 = {cam: cam_record(hyb3, est3, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    home3["robot0_eye_in_hand"]["chosen_estimate"] = None; home3["robot0_eye_in_hand"]["text_top_estimate"] = None
    t3 = trigger_flags(home3, far, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert t3["W"] is True and t3["X3"] is False and t3["view_distance"] is None and t3["primary"] is True
    assert len(candidates(home3)) == 1


def test_trigger_flags_climb_the_thresholds_and_primary_follows():
    """From agreeing home records (no hybrid flag): the wrist's centres are moved along x past 2, 3 and 4 cm, then another working object is brought near."""
    from cap_pilot.observe_measure import trigger_flags, candidates
    home = _agreeing_home(); me = home["agentview"]["chosen_estimate"]["center"]
    work = ["alphabet_soup_1", "tomato_sauce_1"]; far = {"alphabet_soup_1": me, "tomato_sauce_1": [9.0, 9.0, 0.45]}
    for dx, x, primary, n in ((0.025, (True, False, False), False, 1), (0.035, (True, True, False), True, 2), (0.045, (True, True, True), True, 2)):
        h = _shifted(home, "robot0_eye_in_hand", dx=dx); t = trigger_flags(h, far, "alphabet_soup_1", work)
        assert abs(t["view_distance"] - dx) < 1e-6 and (t["X2"], t["X3"], t["X4"]) == x          # X{d}: more than d apart
        assert t["W"] is False and t["D"] is False and t["primary"] is primary                   # X3 alone makes the doubt primary, X2 and X4 do not
        assert len(candidates(h)) == n                                                           # the 3 cm dedup keeps the wrist's centre only from 3.5 cm on
    t = trigger_flags(home, {"alphabet_soup_1": me, "tomato_sauce_1": [me[0] + 0.02, me[1], me[2] + 0.05]}, "alphabet_soup_1", work)
    assert t["D"] is True and t["W"] is False and t["X3"] is False and t["primary"] is True      # D alone: 2 cm away in the plane (5 cm above)
    t = trigger_flags(home, {"alphabet_soup_1": me, "tomato_sauce_1": [me[0] + 0.04, me[1], me[2]]}, "alphabet_soup_1", work)
    assert t["D"] is False and t["primary"] is False                                             # 4 cm away: another body
    assert trigger_flags(home, {"alphabet_soup_1": me, "tomato_sauce_1": None}, "alphabet_soup_1", work)["D"] is False       # a neighbour without an estimate


def test_candidates_come_from_both_estimates_and_compare_in_the_plane():
    from cap_pilot.observe_measure import cam_record, candidates, trigger_flags
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    # both cameras' Molmo on the second block: the chosen estimates are the tomato body, the alphabet body comes only through the text-top estimate
    memo, est, hyb = _setup(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}))
    home = {cam: cam_record(hyb, est, fr[cam], hi[cam], "alphabet soup", "alphabet_soup_1", truth, seed=1) for cam in fr}
    assert [(c["source"], c["landing"]) for c in candidates(home)] == [("agentview:chosen_estimate", "tomato_sauce_1"), ("agentview:text_top_estimate", "alphabet_soup_1")]
    # one camera 5 cm higher over the same place: the comparison is planar, so the cameras still agree and there is one candidate
    home2 = _agreeing_home(); up = _shifted(home2, "robot0_eye_in_hand", dz=0.05)
    t = trigger_flags(up, {"alphabet_soup_1": home2["agentview"]["chosen_estimate"]["center"], "tomato_sauce_1": [9.0, 9.0, 0.45]}, "alphabet_soup_1", ["alphabet_soup_1", "tomato_sauce_1"])
    assert len(candidates(up)) == 1 and t["view_distance"] < 1e-6 and not (t["X2"] or t["X3"] or t["X4"] or t["primary"])


def _view(name, center, available=True, landing="alphabet_soup_1", same_as=None):
    cam = None if center is None else {"chosen_estimate": {"center": list(center) + [0.45], "landing": landing}}
    return {"name": name, "available": available, "hypothetical": not available, "same_as": same_as, "cam": cam if cam else {"chosen_estimate": None}}


def test_adoption_stops_at_the_first_agreement_and_skips_unavailable_views():
    from cap_pilot.observe_measure import adoption
    cands = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate"}, {"center": [0.1, 0.0, 0.45], "source": "agentview:text_top_estimate"}]
    views = [_view("A-S", [0.101, 0.002]), _view("A-C", [0.0, 0.0]), _view("S180", [0.0, 0.0])]
    a = adoption(cands, views)
    assert a["resolved"] is True and a["adopted_view"] == "A-S" and a["adopted_with"] == "agentview:text_top_estimate" and a["n_views_used"] == 1
    assert np.allclose(a["center"], [0.1005, 0.001])
    # the first view unavailable: it is not taken; the second view agrees with the first candidate
    b = adoption(cands, [_view("A-S", [0.1, 0.0], available=False), _view("A-C", [0.001, 0.0]), _view("S180", [0.5, 0.5])])
    assert b["resolved"] is True and b["adopted_view"] == "A-C" and b["n_views_used"] == 1
    # a view without an estimate costs a view and agrees with nothing; a view agreeing with no candidate joins the pool
    c = adoption(cands, [_view("A-S", None), _view("A-C", [0.5, 0.5]), _view("S180", [0.501, 0.5])])
    assert c["resolved"] is True and c["adopted_view"] == "S180" and c["adopted_with"] == "view:A-C" and c["n_views_used"] == 3
    d = adoption(cands, [_view("A-S", [0.5, 0.5]), _view("A-C", [0.7, 0.7])])
    assert d["resolved"] is False and d["adopted_view"] is None and d["n_views_used"] == 2 and d["center"] is None
    # order and tolerance are parameters
    e = adoption(cands, views, order=("S180", "A-S"))
    assert e["adopted_view"] == "S180" and e["adopted_with"] == "agentview:chosen_estimate"
    assert adoption(cands, [_view("A-S", [0.035, 0.0])], tol=0.03)["resolved"] is False and adoption(cands, [_view("A-S", [0.035, 0.0])], tol=0.04)["resolved"] is True
    assert adoption([], views[:1])["resolved"] is False                                       # no candidate at all: never adopts on the first view (later views can still agree with one another)
    n = adoption([], views)                                                                   # ... and here A-C and S180 do: the pool starts from the views
    assert n["resolved"] is True and n["adopted_view"] == "S180" and n["adopted_with"] == "view:A-C" and n["n_views_used"] == 3


def test_adoption_never_takes_a_pose_twice():
    """A single-candidate doubt's candidate-aware views are the family views' poses (`same_as`): a record answers to both names, and a pose taken
    under one name is not taken again under the other, so no view confirms itself."""
    from cap_pilot.observe_measure import adoption
    cands = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate"}]
    views = [_view("A-S", [0.5, 0.5], same_as="S180"), _view("A-C", [0.5, 0.5], same_as="C180")]       # no S180 / C180 records: those names are aliases of these two
    # A-S agrees with nothing and joins the pool; A-C is another pose and agrees with it (legitimately)
    a = adoption(cands, views)
    assert (a["resolved"], a["adopted_view"], a["adopted_with"], a["n_views_used"]) == (True, "A-C", "view:A-S", 2) and np.allclose(a["center"], [0.5, 0.5])
    # S180 is A-S's pose, already taken: reaching it by the family name costs no view and cannot confirm A-S (C180 is never reached here)
    b = adoption(cands, views, order=("A-S", "S180", "A-C", "C180"))
    assert (b["resolved"], b["adopted_view"], b["adopted_with"], b["n_views_used"]) == (True, "A-C", "view:A-S", 2)
    f = adoption(cands, views[:1], order=("A-S", "S180"))
    assert f["resolved"] is False and f["n_views_used"] == 1 and f["center"] is None
    # the family names alone reach the records; adopted_view and the pool's source carry the record's own name, not the name the order used
    c = adoption(cands, views, order=("S180", "C180"))
    assert (c["resolved"], c["adopted_view"], c["adopted_with"], c["n_views_used"]) == (True, "A-C", "view:A-S", 2)
    # two poses that disagree end unresolved after two views, and their twin names confirm nothing
    apart = [_view("A-S", [0.5, 0.5], same_as="S180"), _view("A-C", [0.7, 0.7], same_as="C180")]
    e = adoption(cands, apart)
    assert e["resolved"] is False and e["n_views_used"] == 2 and e["center"] is None
    # old data, where the twin was also rendered as a record of its own: no alias is made, both are taken, and the copy agrees with the pooled original
    d = adoption(cands, apart + [_view("S180", [0.5, 0.5])])
    assert (d["resolved"], d["adopted_view"], d["adopted_with"], d["n_views_used"]) == (True, "S180", "view:A-S", 3)
    # an unavailable A record is not taken under its family name either (the robot-side pose the arm cannot take): no view is spent, although its estimate would agree
    g = adoption(cands, [_view("A-S", [0.0, 0.0], available=False, same_as="S180")], order=("S180", "A-S"))
    assert g["resolved"] is False and g["n_views_used"] == 0


def test_control_sampling_is_deterministic():
    from cap_pilot.observe_measure import control_sampled
    picks = [control_sampled("L-%03d" % i, 0, "butter_1", 0.2) for i in range(500)]
    assert 60 < sum(picks) < 140 and picks == [control_sampled("L-%03d" % i, 0, "butter_1", 0.2) for i in range(500)]
    assert not any(control_sampled("L-%03d" % i, 0, "butter_1", 0.0) for i in range(50)) and all(control_sampled("L-%03d" % i, 0, "butter_1", 1.0) for i in range(50))
    assert any(control_sampled("L-%03d" % i, 0, "butter_1", 0.5) != control_sampled("L-%03d" % i, 0, "ketchup_1", 0.5) for i in range(50))     # the draw depends on the object
    assert any(control_sampled("L-%03d" % i, 0, "butter_1", 0.5) != control_sampled("L-%03d" % i, 1, "butter_1", 0.5) for i in range(50))      # and on the repetition


def test_measure_state_observe_rows():
    from cap_pilot.observe import ORDER
    from cap_pilot.observe_measure import measure_state_observe
    from cap_pilot.perception import TextGrounder
    from cap_pilot.grounding import PointGrounder
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo, est, hyb = _setup(_FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")],
                                                 "tomato sauce": [((90, 30), "<points ...>"), ((90, 30), "<points ...>")]}))
    grounders = {"H": hyb, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    seen = []

    def observe_fn(cam_pos, cam_quat, h_ests):
        assert set(h_ests) == {"alphabet_soup_1", "tomato_sauce_1"} and all(hasattr(e, "failed") for e in h_ests.values())
        seen.append(np.asarray(cam_pos))
        avail = (len(seen) - 1) % len(ORDER) % 3 != 2                                          # every third view of an object is unavailable, by position in its own sequence: the order of the objects does not matter (both objects have two candidates, so len(ORDER) views each)
        reach = {"ik_ok": True, "available": avail, "roll_deg": 0.0, "q": [0.0] * 7, "pos_err": 0.001, "ang_err": 0.1, "free_est": avail, "pairs_est": [],
                 "free_true": (True if avail else None), "pairs_true": [], "n_ik": 1}
        f1 = _fr()["robot0_eye_in_hand" if avail else "agentview"]; f2 = _frames(128, 96)["robot0_eye_in_hand" if avail else "agentview"]
        return reach, f1, f2
    meta = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene2", "target": "alphabet_soup_1", "band": "near", "clearance": 0.02}
    rows = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, 0.4, meta, observe_fn, control_frac=1.0)
    assert memo.n_calls == {"segment": 26, "point": 26, "segment_point": 3}               # one SAM3 text and one Molmo request per camera view (2 objects x 13: the two home cameras and the 11 views of a two-candidate doubt, as both objects here have), shared by every condition; the 3 point-prompt requests are P2x's, one per camera and pixel
    assert [r["obj"] for r in rows] == ["alphabet_soup_1", "tomato_sauce_1"] and rows[0]["band"] == "near" and rows[0]["prompt"] == "alphabet soup"
    r = rows[0]
    assert set(r["conditions"]) == {"H", "T", "P2x"} and set(r["home"]) == {"agentview", "robot0_eye_in_hand"}
    assert set(r["trigger"]) == {"W", "X2", "X3", "X4", "D", "view_distance", "primary"} and r["trigger"]["primary"] is True
    assert r["observe"]["reason"] == "triggered"
    assert [(c["source"], c["landing"]) for c in r["observe"]["candidates"]] == [("agentview:chosen_estimate", "tomato_sauce_1"), ("agentview:text_top_estimate", "alphabet_soup_1")]
    views = r["observe"]["views"]
    assert [v["name"] for v in views] == list(ORDER)
    assert all(set(v) >= {"name", "cam_pos", "cam_quat", "c1", "c2", "same_as", "reach", "available", "hypothetical", "cam"} for v in views)
    assert [v["available"] for v in views] == [True, True, False, True, True, False, True, True, False, True, True]
    assert views[2]["hypothetical"] is True and views[2]["cam"]["hypothetical"] is True and views[0]["cam"]["hypothetical"] is False
    ad = r["observe"]["adoption"]                                                              # a shared error: the first view repeats the agentview's wrong body (the tomato sauce block)
    assert set(ad) >= {"resolved", "adopted_view", "adopted_with", "n_views_used", "center", "landing", "err_norm"}
    assert ad["resolved"] is True and ad["adopted_view"] == "A-S" and ad["adopted_with"] == "agentview:chosen_estimate" and ad["n_views_used"] == 1
    assert ad["landing"] == "tomato_sauce_1" and abs(ad["err_norm"] - 0.0517) < 0.001          # the blocks are 5.18 cm apart
    assert r["conditions"]["H"]["grounding"]["agentview"]["instance_index"] == 1
    # the second object has both cameras on the tomato block: a hybrid flag, so it is observed because it triggered, not as a control
    assert rows[1]["trigger"]["W"] is True and rows[1]["observe"]["reason"] == "triggered"
    # determinism: the same inputs give the same rows whatever ran before them (the objects and the conditions in the opposite order), up to the wall-clock fields
    seen.clear(); memo.clear(); memo.molmo.seen.clear()                                        # the by-camera fake answers by call count: rewind it too
    rows2 = measure_state_observe(est, memo, hyb, dict(reversed(list(grounders.items()))), fr, hi, ["tomato_sauce_1", "alphabet_soup_1"], est.prompts, truth, 0.4, meta, observe_fn, control_frac=1.0)
    assert {x["obj"]: _timeless(x) for x in rows2} == {x["obj"]: _timeless(x) for x in rows}


def test_measure_state_observe_without_centre_records_why():
    from cap_pilot.observe_measure import measure_state_observe
    from cap_pilot.perception import TextGrounder, PoseEstimator
    from cap_pilot.grounding import HybridGrounder, PointGrounder
    from cap_pilot.grounding_measure import Memo
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo = Memo(_FakeSam3Instances(instances=False, point_masks=False), _FakeMolmo({"alphabet soup": (None, "There are none.")}))
    est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48); hyb = HybridGrounder(memo, memo, scale=2)
    grounders = {"H": hyb, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    meta = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene2", "target": "alphabet_soup_1", "band": "free", "clearance": 0.1}
    rows = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1"], est.prompts, truth, 0.4, meta, lambda p, q, e: (_ for _ in ()).throw(AssertionError("no view should be taken")), control_frac=1.0)
    r = rows[0]
    assert r["conditions"]["H"]["failed"] is True and r["trigger"]["W"] is True and r["trigger"]["primary"] is True
    assert r["observe"]["reason"] == "no_centre" and r["observe"]["views"] == [] and r["observe"]["adoption"]["resolved"] is False


def test_a_failed_home_estimate_is_still_observed_from_the_text_centre():
    """Molmo points outside every text instance in both cameras: the point masks are 9 pixels, too few for a box, so H fails; the text estimate works
    and stands in for the centre, and observe_fn is handed the failed H estimate."""
    rows, memo, calls = _measure(_FakeMolmoByCamera({"alphabet soup": [((100, 80), "<points ...>"), ((60, 80), "<points ...>")]}), ["alphabet_soup_1"], 0.0)
    r = rows[0]; c = r["conditions"]
    assert c["H"]["failed"] is True and c["H"]["reason"] == "too_few_points" and c["H"]["center"] is None and c["T"]["failed"] is False and c["T"]["center"] is not None
    assert r["trigger"]["W"] is True and r["observe"]["reason"] == "triggered" and len(r["observe"]["views"]) == 7      # the text centre stood in for H's; one candidate, so seven views (S180 / S0 / C180 / C0 are the A views' poses)
    assert len(calls) == 7 and all(h["alphabet_soup_1"].failed and h["alphabet_soup_1"].reason == "too_few_points" for h in calls)


def test_an_untriggered_object_is_observed_only_as_a_control():
    """Both cameras on the top block and nothing else there: no doubt. A control fraction of 1 observes the object as a control, 0 not at all."""
    from cap_pilot.observe_measure import adoption
    answers = {"alphabet soup": ((30, 30), "<points ...>")}
    rows, memo, calls = _measure(_FakeMolmo(answers), ["alphabet_soup_1"], 1.0)
    r = rows[0]; ob = r["observe"]; ad = ob["adoption"]
    assert r["trigger"]["primary"] is False and not any(r["trigger"][k] for k in ("W", "X2", "X3", "X4", "D"))
    assert ob["reason"] == "control" and len(ob["views"]) == 7 and len(calls) == 7                  # one candidate: the four A views are the S180 / S0 / C180 / C0 poses, which are not rendered again
    assert [v["name"] for v in ob["views"]] == ["A-S", "A-S2", "A-C", "A-C2", "S90", "S-90", "Ctop"]
    assert [v["same_as"] for v in ob["views"]] == ["S180", "S0", "C180", "C0", None, None, None]
    assert ad["resolved"] is True and ad["adopted_view"] == "A-S" and ad["n_views_used"] == 1 and ad["landing"] == "alphabet_soup_1" and ad["err_norm"] < 0.001
    for order, name in ((("S180",), "A-S"), (("S0",), "A-S2"), (("C180",), "A-C"), (("C0",), "A-C2")):       # every order variant stays evaluable: an A record answers to its pose's family name and reports its own
        alt = adoption(ob["candidates"], ob["views"], order=order)
        assert alt["resolved"] is True and alt["adopted_view"] == name and alt["n_views_used"] == 1
    rows, memo, calls = _measure(_FakeMolmo(answers), ["alphabet_soup_1"], 0.0)
    assert rows[0]["trigger"]["primary"] is False and rows[0]["observe"] is None and calls == []      # no view is taken


def test_two_objects_on_one_block_both_carry_the_doubt():
    """Both prompts land on the top block: each object's merged estimate is within 3 cm of the other's, so D fires in both rows, and nothing else does."""
    answers = {"alphabet soup": ((30, 30), "<points ...>"), "tomato sauce": ((30, 30), "<points ...>")}
    rows, memo, calls = _measure(_FakeMolmo(answers), ["alphabet_soup_1", "tomato_sauce_1"], 0.0)
    assert [r["trigger"]["D"] for r in rows] == [True, True] and not any(r["trigger"][k] for r in rows for k in ("W", "X2", "X3", "X4"))
    assert [r["observe"]["reason"] for r in rows] == ["triggered", "triggered"] and len(calls) == 14                   # two objects x seven views (one candidate each)


def test_adoption_landing_and_error_are_judged_against_the_objects_own_truth():
    """The first view repeats the agentview's wrong block (the tomato sauce's), but the object's true place is 2 cm from it: its own body within 3 cm
    wins the landing, though the neighbour is nearer, and the error is its own distance."""
    t = _truth(_fr()); t["alphabet_soup_1"] = (t["tomato_sauce_1"][0] - 0.02, t["tomato_sauce_1"][1], 0.45)
    rows, memo, calls = _measure(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}), ["alphabet_soup_1"], 0.0, truth=t)
    ad = rows[0]["observe"]["adoption"]
    assert ad["adopted_view"] == "A-S" and ad["landing"] == "alphabet_soup_1" and abs(ad["err_norm"] - 0.02) < 1e-3


def test_measure_state_observe_refuses_a_hybrid_that_is_not_on_the_memo():
    from cap_pilot.observe_measure import measure_state_observe
    fr, hi = _fr(), _frames(128, 96); truth = _truth(fr)
    memo, est, hyb = _setup(_FakeMolmo({"alphabet soup": ((30, 30), "<points ...>")}))
    _, _, other = _setup(_FakeMolmo({"alphabet soup": ((30, 30), "<points ...>")}))              # a hybrid asking its own Molmo: cam_record's latency read would be a second request
    with pytest.raises(ValueError, match="memo"):
        measure_state_observe(est, memo, other, {"H": other}, fr, hi, ["alphabet_soup_1"], est.prompts, truth, 0.4, dict(_META), lambda p, q, e: None, control_frac=0.0)


def test_frames_from_observe_fn_stay_alive_until_the_rows_are_built():
    """Memo keys its caches by id(rgb): a frame freed after its view could lend its id to the next view's frame, and the memo would answer from the wrong image.
    Two objects: the frames of the first must outlive its observation too."""
    import weakref
    refs = []

    def observe_fn(cam_pos, cam_quat, h_ests):
        assert all(r() is not None for r in refs)                                              # every frame handed out so far, for every object, is still alive
        f1, f2 = _fr()["robot0_eye_in_hand"], _frames(128, 96)["robot0_eye_in_hand"]
        refs.extend((weakref.ref(f1.rgb), weakref.ref(f2.rgb)))
        return {"available": True}, f1, f2                                                     # only "available" is read here
    rows, memo, calls = _measure(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>"), "tomato sauce": ((90, 30), "<points ...>")}), ["alphabet_soup_1", "tomato_sauce_1"], 0.0, observe_fn)
    assert [r["observe"]["reason"] for r in rows] == ["triggered", "triggered"] and len(refs) == 44      # two objects x eleven views (two candidates each) x two frames
