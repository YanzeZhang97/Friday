### Task 4: Measurement core: per-camera records, trigger, adoption, rows

**Files:**
- Create: `pilot/cap_pilot/observe_measure.py`
- Test: `pilot/tests/test_observe_measure.py`

**Interfaces:**
- Consumes: Task 1 (`AGREE_M`, `ORDER`, `FAMILY`, `candidate_views`, `camera_pose`, `horizontal_dir`), Task 2 (`HybridGrounder.ground_camera -> CamChoice`, `instance_containing`), `grounding_measure.Memo`, `grounding_measure.condition_summary`, `grounding_measure.mask_landing`, `grounding_measure._answer_kind`, `grounding.landing`, `grounding.point_in_mask`, `perception.GroundedMasks`, `perception.TextGrounder`, `grounding.PointGrounder`, `primitive.stable_seed`.
- Produces: `X_THRESHOLDS = (0.02, 0.03, 0.04)`; `single_view_estimate(est, frame, obj, mask, score, gap, seed) -> ObjectEstimate | None`; `est_summary(e, obj, truth_xy) -> dict | None` (`center, extent, n_points, landing, err_norm`); `cam_record(hybrid, est, frame, frame_hi, prompt, obj, truth_xy, seed, hypothetical=False) -> dict` (its `molmo.latency_s` is Molmo's own request latency, read from the memoised answer; `molmo.wall_s` is the camera's whole grounding time); `candidates(home) -> list[dict]` (`center [x, y, z], source, landing`); `trigger_flags(home, merged_xy, obj, working) -> dict` (`W, X2, X3, X4, D, view_distance, primary`); `adoption(cands, views, order=ORDER, tol=AGREE_M) -> dict` (`resolved, adopted_view, adopted_with, n_views_used, center`); `observe_object(hybrid, est, obj, prompt, truth_xy, home, c, u, h_ests, observe_fn, seed_parts, keep) -> dict`; `measure_state_observe(est, memo, hybrid, grounders, frames, frames_hi, working, prompts, truth_xy, table_top, meta, observe_fn, control_frac) -> list[dict]`; `control_sampled(layout_id, k, obj, frac) -> bool`.

The `observe_fn` contract (the script supplies it in Task 5; tests supply a fake): `observe_fn(cam_pos, cam_quat, h_ests) -> (reach: dict, frame_1x, frame_2x)`; `h_ests` maps every working object to its merged H `ObjectEstimate` (failed ones included), from which the script builds the planning state for the collision check; `reach` is `reachability`'s dict; the frames are the real wrist camera's when `reach["available"]`, else the virtual camera's. The frames an `observe_fn` returns are kept alive until the state's rows are written (`keep`), because `Memo` keys its caches by the identity of the frame's rgb array and a freed array's id can be reused.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_observe_measure.py
import numpy as np
import pytest
from tests.test_grounding import _frames, _FakeMolmo, _FakeMolmoByCamera, _FakeSam3Instances


def _fr(W=64, H=48, depth=0.10):
    """Synthetic 1x frames for the measurement tests: both cameras share one pose and a flat 0.10 m depth, so the same pixels in the two cameras
    are the same world points (the views can agree) and the fake text instances (columns 10..20 and 40..50) are about 5 cm apart."""
    from cap_pilot.perception import CameraFrame, intrinsics
    K = intrinsics(45.0, W, H); t = np.array([0.6, 0.0, 0.96])
    return {cam: CameraFrame(cam, np.zeros((H, W, 3), np.uint8), np.full((H, W), depth, np.float32), None, K, np.eye(3), t) for cam in ("agentview", "robot0_eye_in_hand")}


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
    memo, est, hyb = _setup(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}))      # the point (2x 90, 30 -> 45, 15) lands in the second instance
    r = cam_record(hyb, est, fr["agentview"], hi["agentview"], "alphabet soup", "alphabet_soup_1", truth, seed=1)
    assert set(r) >= {"name", "hypothetical", "instances", "molmo", "point_mask", "chosen", "chosen_estimate", "text_top_estimate"}
    assert r["name"] == "agentview" and r["hypothetical"] is False
    assert [i["score"] for i in r["instances"]] == [0.6, 0.4] and r["instances"][1]["contains_point"] is True and r["instances"][0]["contains_point"] is False
    assert r["instances"][0]["landing"] == "alphabet_soup_1" and r["instances"][1]["landing"] == "tomato_sauce_1"
    assert r["molmo"]["point"] == [45, 15] and r["molmo"]["kind"] == "point" and r["molmo"]["latency_s"] == 0.01 and r["molmo"]["wall_s"] >= 0.01   # the fake answers in 0.01 s; wall includes SAM3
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


def _view(name, center, available=True, landing="alphabet_soup_1"):
    cam = None if center is None else {"chosen_estimate": {"center": list(center) + [0.45], "landing": landing}}
    return {"name": name, "available": available, "hypothetical": not available, "cam": cam if cam else {"chosen_estimate": None}}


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
    assert adoption([], views)["resolved"] is False                                           # no candidate at all: never adopts on the first view


def test_control_sampling_is_deterministic():
    from cap_pilot.observe_measure import control_sampled
    picks = [control_sampled("L-%03d" % i, 0, "butter_1", 0.2) for i in range(500)]
    assert 60 < sum(picks) < 140 and picks == [control_sampled("L-%03d" % i, 0, "butter_1", 0.2) for i in range(500)]
    assert not any(control_sampled("L-%03d" % i, 0, "butter_1", 0.0) for i in range(50)) and all(control_sampled("L-%03d" % i, 0, "butter_1", 1.0) for i in range(50))


def test_measure_state_observe_rows(monkeypatch):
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
        avail = len(seen) % 3 != 0                                                             # every third view is unavailable
        reach = {"ik_ok": True, "available": avail, "roll_deg": 0.0, "q": [0.0] * 7, "pos_err": 0.001, "ang_err": 0.1, "free_est": avail, "pairs_est": [],
                 "free_true": (True if avail else None), "pairs_true": [], "n_ik": 1}
        f1 = _fr()["robot0_eye_in_hand" if avail else "agentview"]; f2 = _frames(128, 96)["robot0_eye_in_hand" if avail else "agentview"]
        return reach, f1, f2
    meta = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene2", "target": "alphabet_soup_1", "band": "near", "clearance": 0.02}
    rows = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, 0.4, meta, observe_fn, control_frac=1.0)
    assert [r["obj"] for r in rows] == ["alphabet_soup_1", "tomato_sauce_1"] and rows[0]["band"] == "near" and rows[0]["prompt"] == "alphabet soup"
    r = rows[0]
    assert set(r["conditions"]) == {"H", "T", "P2x"} and set(r["home"]) == {"agentview", "robot0_eye_in_hand"}
    assert set(r["trigger"]) == {"W", "X2", "X3", "X4", "D", "view_distance", "primary"} and r["trigger"]["primary"] is True
    assert r["observe"]["reason"] == "triggered" and len(r["observe"]["candidates"]) >= 1
    views = r["observe"]["views"]
    assert [v["name"] for v in views] == ["A-S", "A-C", "S180", "S90", "S-90", "S0", "C180", "C0", "Ctop"]
    assert all(set(v) >= {"name", "cam_pos", "cam_quat", "c1", "c2", "same_as", "reach", "available", "hypothetical", "cam"} for v in views)
    assert [v["available"] for v in views] == [True, True, False, True, True, False, True, True, False]
    assert views[2]["hypothetical"] is True and views[2]["cam"]["hypothetical"] is True and views[0]["cam"]["hypothetical"] is False
    assert set(r["observe"]["adoption"]) >= {"resolved", "adopted_view", "adopted_with", "n_views_used", "center", "landing", "err_norm"}
    assert r["conditions"]["H"]["grounding"]["agentview"]["instance_index"] == 1
    # the second object was observed as a control or because it triggered; either way the reason is recorded
    assert rows[1]["observe"] is None or rows[1]["observe"]["reason"] in ("triggered", "control")
    # determinism: the same inputs give the same rows
    seen.clear(); memo.clear()
    rows2 = measure_state_observe(est, memo, hyb, grounders, fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, 0.4, meta, observe_fn, control_frac=1.0)
    assert rows2[0]["conditions"]["H"]["center"] == r["conditions"]["H"]["center"] and rows2[0]["observe"]["adoption"] == r["observe"]["adoption"]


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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_observe_measure.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.observe_measure'`

- [ ] **Step 3: Write the measurement module**

```python
# pilot/cap_pilot/observe_measure.py
"""Offline measurement of the observe subtask (design Sections 2 to 4): per-camera records of the hybrid grounding, the agent-visible
trigger, the candidate-aware views, the adoption rule, one row per working object. Truth enters the evaluation fields only."""
from __future__ import annotations
import numpy as np
from cap_pilot.perception import GroundedMasks
from cap_pilot.primitive import stable_seed
from cap_pilot.grounding import landing, point_in_mask, scale_point
from cap_pilot.grounding_measure import condition_summary, mask_landing, _answer_kind
from cap_pilot.observe import AGREE_M, ORDER, FAMILY, candidate_views, camera_pose, horizontal_dir

X_THRESHOLDS = (0.02, 0.03, 0.04)
HOME_CAMS = ("agentview", "robot0_eye_in_hand")


def _frame_key(name: str) -> str:
    return "agentview" if name == "agentview" else "robot0_eye_in_hand"


def single_view_estimate(est, frame, obj: str, mask, score: float, gap: float, seed: int):
    """The box from one camera's mask alone: the per-view centre the trigger and the adoption rule compare. None without a usable mask or cloud.
    Any camera other than the agentview is handed to the estimator as the wrist view (the only other key it knows)."""
    if mask is None or not np.any(mask):
        return None
    key = _frame_key(frame.name)
    est.rng = np.random.default_rng(seed)
    e = est.estimate_from_masks({key: frame}, obj, GroundedMasks({key: (np.asarray(mask, bool), float(score), float(gap), 0.0)}, {}), "agentview" if key == "agentview" else "wrist")
    return None if (e.failed or e.center is None) else e


def est_summary(e, obj: str, truth_xy: dict):
    if e is None:
        return None
    c = np.asarray(e.center, float); t = np.asarray(truth_xy[obj], float)[:2]
    return {"center": [float(v) for v in c], "extent": (None if e.extent is None else [float(v) for v in e.extent]), "n_points": int(e.n_points),
            "landing": landing(c[:2], truth_xy, obj), "err_norm": float(np.hypot(*(c[:2] - t)))}


def cam_record(hybrid, est, frame, frame_hi, prompt: str, obj: str, truth_xy: dict, seed: int, hypothetical: bool = False) -> dict:
    """One camera's agent-visible quantities under the hybrid grounding, with their truth landings (evaluation only)."""
    ch = hybrid.ground_camera(frame, frame_hi, prompt, frame.name)
    ans = hybrid.molmo.point(frame_hi.rgb if hybrid.scale > 1 else frame.rgb, prompt)   # the memoised answer: Molmo's own latency and text, not the camera's wall time
    xy = ch.info.point
    instances = [{"score": float(r["score"]), "px": int(np.asarray(r["mask"], bool).sum()), "contains_point": point_in_mask(np.asarray(r["mask"], bool), xy),
                  "landing": mask_landing(frame, np.asarray(r["mask"], bool), truth_xy, obj)} for r in ch.text]
    source = {"point_instance": "text_instance", "point": "point_mask", "text": "text_top", "text_fallback": "text_top"}[ch.info.used]
    point_mask = None
    if ch.point_results:
        top = max(ch.point_results, key=lambda r: float(r["score"]))
        point_mask = {"score": float(top["score"]), "px": int(np.asarray(top["mask"], bool).sum()), "landing": mask_landing(frame, np.asarray(top["mask"], bool), truth_xy, obj)}
    chosen = {"source": source, "instance_index": ch.info.instance_index, "flag": ch.info.flag, "px": (0 if ch.mask is None else int(np.asarray(ch.mask, bool).sum())),
              "landing": mask_landing(frame, ch.mask, truth_xy, obj)}
    top_mask = np.asarray(ch.text[0]["mask"], bool) if ch.text else None
    top_score = float(ch.text[0]["score"]) if ch.text else 0.0
    return {"name": frame.name, "hypothetical": bool(hypothetical), "instances": instances,
            "molmo": {"point": (None if xy is None else [int(xy[0]), int(xy[1])]), "point_src": (None if ch.info.point_hi is None else [int(ch.info.point_hi[0]), int(ch.info.point_hi[1])]),
                      "kind": _answer_kind(ans), "raw": ans.raw, "latency_s": float(ans.latency_s), "wall_s": float(ch.info.latency_s)},
            "point_mask": point_mask, "chosen": chosen,
            "chosen_estimate": est_summary(single_view_estimate(est, frame, obj, ch.mask, ch.score, ch.gap, seed), obj, truth_xy),
            "text_top_estimate": est_summary(single_view_estimate(est, frame, obj, top_mask, top_score, ch.gap, seed), obj, truth_xy)}


def candidates(home: dict) -> list:
    """The doubt's candidate positions: both home cameras' chosen and text-top single-view centres, deduplicated within AGREE_M (first kept)."""
    out = []
    for cam in HOME_CAMS:
        r = home.get(cam)
        if r is None:
            continue
        for key in ("chosen_estimate", "text_top_estimate"):
            e = r.get(key)
            if e is None:
                continue
            c = np.asarray(e["center"], float)
            if all(np.linalg.norm(c[:2] - np.asarray(o["center"], float)[:2]) >= AGREE_M for o in out):
                out.append({"center": [float(v) for v in c[:3]], "source": f"{cam}:{key}", "landing": e["landing"]})
    return out


def trigger_flags(home: dict, merged_xy: dict, obj: str, working) -> dict:
    """Agent-visible doubt signals of the home estimate. W: a hybrid flag or a point in a non-top text instance in either camera.
    X{d}: the two cameras' chosen single-view centres more than d apart in the plane (False when a camera has no estimate). D: another working
    object's merged estimate within AGREE_M of this one's. primary = W or X3 or D."""
    W = any(r["chosen"]["flag"] is not None or (r["chosen"]["instance_index"] or 0) > 0 for r in home.values())
    cs = [np.asarray(r["chosen_estimate"]["center"], float)[:2] for r in home.values() if r.get("chosen_estimate")]
    dist = float(np.linalg.norm(cs[0] - cs[1])) if len(cs) == 2 else None
    out = {"W": bool(W)}
    for d in X_THRESHOLDS:
        out[f"X{int(round(d * 100))}"] = bool(dist is not None and dist > d)
    me = merged_xy.get(obj)
    D = me is not None and any(merged_xy.get(o) is not None and np.linalg.norm(np.asarray(me, float)[:2] - np.asarray(merged_xy[o], float)[:2]) < AGREE_M for o in working if o != obj)
    out.update({"D": bool(D), "view_distance": dist, "primary": bool(W or out["X3"] or D)})
    return out


def adoption(cands: list, views: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The subtask's stopping rule on records: views in `order` (unavailable or missing ones are not taken); the first available view whose
    chosen single-view centre is within tol of a candidate is adopted, the adopted centre being the mean of the pair; a view agreeing with
    nothing joins the candidates; a view without an estimate costs a view and agrees with nothing."""
    pool = [dict(c) for c in cands]; used = 0
    by_name = {v["name"]: v for v in views}
    for name in order:
        v = by_name.get(name)
        if v is None or not v.get("available"):
            continue
        used += 1
        e = (v.get("cam") or {}).get("chosen_estimate")
        if e is None:
            continue
        c = np.asarray(e["center"], float)[:2]
        for cand in pool:
            cc = np.asarray(cand["center"], float)[:2]
            if np.linalg.norm(c - cc) <= tol:
                mid = (c + cc) / 2.0
                return {"resolved": True, "adopted_view": name, "adopted_with": cand["source"], "n_views_used": used, "center": [float(mid[0]), float(mid[1])]}
        pool.append({"center": [float(c[0]), float(c[1])], "source": f"view:{name}"})
    return {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": used, "center": None}


def control_sampled(layout_id: str, k: int, obj: str, frac: float) -> bool:
    """Deterministic 'observe this untriggered object as a control' draw, independent of the order of states."""
    return bool(np.random.default_rng(stable_seed(layout_id, k, obj, "control")).random() < frac)


def observe_object(hybrid, est, obj: str, prompt: str, truth_xy: dict, home: dict, c, u, h_ests: dict, observe_fn, seed_parts: tuple, keep: list) -> dict:
    """The nine views of one doubt: poses, reachability, the camera record of each (real wrist frames when available, virtual otherwise), the adoption.
    The frames go into `keep` so that they outlive this call: Memo keys its caches by id(rgb), and a freed array's id can be reused by the next view."""
    cands = candidates(home)
    plan = candidate_views(cands, u) + [{"name": s.name, **dict(zip(("cam_pos", "cam_quat"), camera_pose(c, u, s))), "c1": None, "c2": None, "same_as": None} for s in FAMILY]
    views = []
    for p in plan:
        reach, f1, f2 = observe_fn(p["cam_pos"], p["cam_quat"], h_ests)
        keep.extend((f1, f2))
        avail = bool(reach.get("available"))
        rec = cam_record(hybrid, est, f1, f2, prompt, obj, truth_xy, stable_seed(*seed_parts, p["name"]), hypothetical=not avail)
        views.append({"name": p["name"], "cam_pos": [float(v) for v in p["cam_pos"]], "cam_quat": [float(v) for v in p["cam_quat"]],
                      "c1": (None if p["c1"] is None else [float(v) for v in p["c1"]]), "c2": (None if p["c2"] is None else [float(v) for v in p["c2"]]),
                      "same_as": p["same_as"], "reach": reach, "available": avail, "hypothetical": not avail, "cam": rec})
    ad = adoption(cands, views)
    ad["landing"] = None if ad["center"] is None else landing(ad["center"], truth_xy, obj)
    ad["err_norm"] = None if ad["center"] is None else float(np.hypot(*(np.asarray(ad["center"]) - np.asarray(truth_xy[obj], float)[:2])))
    return {"candidates": cands, "views": views, "adoption": ad}


def measure_state_observe(est, memo, hybrid, grounders: dict, frames: dict, frames_hi: dict, working, prompts: dict, truth_xy: dict, table_top: float,
                          meta: dict, observe_fn, control_frac: float = 0.2) -> list:
    """One row per working object: the home cameras' records, the merged H / T / P2x estimates, the trigger flags, and for the triggered objects
    (plus a seeded control sample of the others) the observation."""
    rows, merged_xy, h_ests, keep = [], {}, {}, []
    for obj in working:
        prompt = prompts[obj]
        home = {cam: cam_record(hybrid, est, frames[cam], frames_hi[cam], prompt, obj, truth_xy, stable_seed(meta["layout_id"], meta["k"], obj, cam)) for cam in frames}
        conds = {}
        for name, g in grounders.items():
            masks = g.masks(frames, prompt, frames_hi if getattr(g, "scale", 1) > 1 else None)
            est.rng = np.random.default_rng(stable_seed(meta["layout_id"], meta["k"], obj, name))
            e = est.estimate_from_masks(frames, obj, masks, "multiview")
            conds[name] = condition_summary(e, obj, truth_xy, table_top)
            if name == "H":
                h_ests[obj] = e
        merged_xy[obj] = conds["H"]["center"] if conds["H"]["center"] is not None else conds["T"]["center"]
        rows.append({**meta, "obj": obj, "prompt": prompt, "truth_xy": {n: [float(t[0]), float(t[1])] for n, t in truth_xy.items()}, "home": home, "conditions": conds})
    for row in rows:
        obj = row["obj"]
        row["trigger"] = trigger_flags(row["home"], merged_xy, obj, list(working))
        reason = "triggered" if row["trigger"]["primary"] else ("control" if control_sampled(meta["layout_id"], meta["k"], obj, control_frac) else None)
        if reason is None:
            row["observe"] = None
            continue
        c = merged_xy.get(obj)
        if c is None:
            row["observe"] = {"reason": "no_centre", "candidates": candidates(row["home"]), "views": [],
                              "adoption": {"resolved": False, "adopted_view": None, "adopted_with": None, "n_views_used": 0, "center": None, "landing": None, "err_norm": None}}
            continue
        c = np.asarray(c, float); u_obj = horizontal_dir(frames["agentview"].t, c)
        row["observe"] = {"reason": reason, **observe_object(hybrid, est, obj, row["prompt"], truth_xy, row["home"], c, u_obj, h_ests, observe_fn,
                                                             (meta["layout_id"], meta["k"], obj), keep)}
    return rows
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_observe_measure.py tests/test_grounding_measure.py -q`
Expected: all pass. The fake geometry: at 0.10 m depth with fovy 45 over 48 rows a pixel is about 1.7 mm, so the two text blocks (columns 10..20 and 40..50, 30 px apart) are about 5 cm apart: distinct bodies under the 3 cm rule and a cross-view distance above 4 cm when the cameras choose different blocks.

- [ ] **Step 5: Snapshot**

Run `snap.sh` with the message `observe: measurement core`.

---

