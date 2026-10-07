import base64
import numpy as np
import pytest


def test_parse_point_molmo2_molmo1_and_none():
    from cap_pilot.grounding import parse_point
    assert parse_point('<points coords="1 1 546 532">cream cheese box</points>', 800, 512) == (436, 272)
    assert parse_point('<point x="50.0" y="25.0">x</point>', 800, 512) == (400, 128)
    assert parse_point("There are none.", 800, 512) is None
    assert parse_point("", 800, 512) is None
    assert parse_point('<points coords="1 1 546">x</points>', 800, 512) is None             # partial triple: ASPIRE's parser raises IndexError
    assert parse_point('<points coords="1 1 abc def">x</points>', 800, 512) is None         # non-numbers: ASPIRE's parser raises ValueError


def test_parse_point_clips_to_the_frame():
    from cap_pilot.grounding import parse_point
    assert parse_point('<points coords="1 1 1000 1000">x</points>', 800, 512) == (799, 511)


def test_scale_point_maps_a_2x_point_to_the_base_frame():
    from cap_pilot.grounding import scale_point
    assert scale_point((873, 1001), 2.0) == (436, 500)
    assert scale_point(None, 2.0) is None


def _results():
    big = np.zeros((8, 8), bool); big[1:7, 1:7] = True
    mid = np.zeros((8, 8), bool); mid[2:5, 2:5] = True
    tiny = np.zeros((8, 8), bool); tiny[3, 3] = True
    return [{"mask": tiny, "score": 0.9}, {"mask": big, "score": 0.6}, {"mask": mid, "score": 0.7}]


def test_choose_mask_rules_and_gap():
    from cap_pilot.grounding import choose_mask
    m, s, gap = choose_mask(_results(), "max_score")
    assert s == 0.9 and int(m.sum()) == 1 and abs(gap - 0.2) < 1e-9
    m, s, gap = choose_mask(_results(), "largest")
    assert s == 0.6 and int(m.sum()) == 36 and abs(gap - 0.2) < 1e-9       # gap is by score whatever the rule
    assert choose_mask([], "largest") == (None, 0.0, 0.0)
    with pytest.raises(ValueError):
        choose_mask(_results(), "biggest")


def test_point_in_mask_handles_edges_and_missing():
    from cap_pilot.grounding import point_in_mask
    m = np.zeros((4, 6), bool); m[2, 3] = True
    assert point_in_mask(m, (3, 2)) is True and point_in_mask(m, (0, 0)) is False
    assert point_in_mask(m, (6, 2)) is False and point_in_mask(m, (3, -1)) is False
    assert point_in_mask(None, (3, 2)) is None and point_in_mask(m, None) is None


def test_pixel_world_and_landing():
    from cap_pilot.perception import CameraFrame, intrinsics
    from cap_pilot.grounding import pixel_world, landing
    K = intrinsics(45.0, 64, 48); t = np.array([0.6, 0.0, 0.96])
    fr = CameraFrame("agentview", np.zeros((48, 64, 3), np.uint8), np.full((48, 64), 0.5, np.float32), None, K, np.eye(3), t)
    w = pixel_world(fr, (32, 24))                                           # the principal point: straight ahead
    assert np.allclose(w, t + np.array([0.0, 0.0, 0.5]), atol=1e-6)
    assert np.allclose(pixel_world(fr, (999, -5)), pixel_world(fr, (63, 0)))  # clipped
    truth = {"a": (0.0, 0.0), "b": (0.10, 0.0), "basket_1": (0.5, 0.5)}
    assert landing((0.01, 0.0), truth, "a") == "a"
    assert landing((0.09, 0.01), truth, "a") == "b"
    assert landing((0.3, 0.3), truth, "a") == "<nowhere>"
    assert landing(None, truth, "a") == "<none>"
    assert landing((0.02, 0.0), truth, "b", tol=0.03) == "a"              # own body first only when within tol


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def test_molmo_client_posts_aspire_payload_and_parses(monkeypatch):
    import cap_pilot.grounding as g
    seen = {}

    def post(url, json=None, timeout=None):
        seen["url"], seen["json"] = url, json
        return _Resp(200, {"choices": [{"message": {"content": '<points coords="1 1 500 500">alphabet soup</points>'}}]})
    monkeypatch.setattr(g.requests, "post", post)
    c = g.MolmoClient("http://127.0.0.1:8122/v1/")
    ans = c.point(np.zeros((512, 800, 3), np.uint8), "alphabet soup")
    assert seen["url"] == "http://127.0.0.1:8122/v1/chat/completions"
    msg = seen["json"]["messages"][0]["content"]
    assert msg[0] == {"type": "text", "text": "Point at alphabet soup"} and msg[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert seen["json"]["model"] == "allenai/Molmo2-8B" and seen["json"]["temperature"] == 0.0 and seen["json"]["max_tokens"] == 1024 and seen["json"]["stop"] == ["<|endoftext|>"]
    assert ans.xy == (400, 256) and "alphabet soup" in ans.raw and ans.latency_s >= 0.0


def test_molmo_client_none_answer_and_errors(monkeypatch):
    import cap_pilot.grounding as g
    from cap_pilot.perception import PerceptionUnavailable
    monkeypatch.setattr(g.requests, "post", lambda *a, **k: _Resp(200, {"choices": [{"message": {"content": "There are none."}}]}))
    ans = g.MolmoClient().point(np.zeros((8, 8, 3), np.uint8), "ketchup")
    assert ans.xy is None and ans.raw == "There are none."
    monkeypatch.setattr(g.requests, "post", lambda *a, **k: _Resp(500, {}))
    assert g.MolmoClient().point(np.zeros((8, 8, 3), np.uint8), "ketchup").xy is None

    def boom(*a, **k):
        raise g.requests.ConnectionError("down")
    monkeypatch.setattr(g.requests, "post", boom)
    with pytest.raises(PerceptionUnavailable):
        g.MolmoClient().point(np.zeros((8, 8, 3), np.uint8), "ketchup")


def test_sam3_segment_point_decodes_three_masks_and_empty(monkeypatch):
    import cap_pilot.perception as p
    masks = np.zeros((3, 4, 5), np.uint8); masks[0, 1, 1] = 1; masks[1, :2, :2] = 1; masks[2] = 1
    body = {"scores": [0.9, 0.7, 0.5], "masks_base64": base64.b64encode(masks.tobytes()).decode(), "masks_shape": [3, 4, 5], "masks_dtype": "uint8"}
    seen = {}

    def post(url, json=None, timeout=None):
        seen["url"], seen["json"] = url, json
        return _Resp(200, body)
    monkeypatch.setattr(p.requests, "post", post)
    out = p.Sam3Client().segment_point(np.zeros((4, 5, 3), np.uint8), (2, 1))
    assert seen["url"].endswith("/segment_point") and seen["json"]["point_coords"] == [2.0, 1.0]
    assert [r["score"] for r in out] == [0.9, 0.7, 0.5] and [int(r["mask"].sum()) for r in out] == [1, 4, 20] and out[0]["mask"].dtype == bool
    monkeypatch.setattr(p.requests, "post", lambda *a, **k: _Resp(200, {"scores": [], "masks_base64": "", "masks_shape": [0, 0, 0], "masks_dtype": "float32"}))
    assert p.Sam3Client().segment_point(np.zeros((4, 5, 3), np.uint8), (2, 1)) == []
    monkeypatch.setattr(p.requests, "post", lambda *a, **k: _Resp(500, {}))
    assert p.Sam3Client().segment_point(np.zeros((4, 5, 3), np.uint8), (2, 1)) == []


def _frames(W=64, H=48):
    from cap_pilot.perception import CameraFrame, intrinsics
    K = intrinsics(45.0, W, H); out = {}
    for cam, t in (("agentview", np.array([0.6, 0.0, 0.96])), ("robot0_eye_in_hand", np.array([0.05, 0.0, 0.78]))):
        out[cam] = CameraFrame(cam, np.zeros((H, W, 3), np.uint8), np.full((H, W), 0.05, np.float32), None, K, np.eye(3), t)
    return out


class _FakeSam3:
    """Text masks: a 10x10 block at (10..20, 10..20) with score 0.3. Point masks: three nested blocks around the point."""
    def __init__(self, point_masks=True):
        self.point_masks, self.calls = point_masks, []

    def segment(self, rgb, prompt, cam=None):
        self.calls.append(("text", cam, prompt))
        m = np.zeros(rgb.shape[:2], bool); m[10:20, 10:20] = True
        return [{"mask": m, "score": 0.3, "box": [10, 10, 20, 20], "label": prompt}]

    def segment_point(self, rgb, xy):
        self.calls.append(("point", tuple(xy)))
        if not self.point_masks:
            return []
        H, W = rgb.shape[:2]; x, y = int(xy[0]), int(xy[1]); out = []
        for half, score in ((1, 0.9), (3, 0.7), (8, 0.5)):
            m = np.zeros((H, W), bool); m[max(y - half, 0):y + half + 1, max(x - half, 0):x + half + 1] = True
            out.append({"mask": m, "score": score})
        return out


class _FakeMolmo:
    def __init__(self, answers):
        self.answers, self.seen = dict(answers), []       # prompt -> (xy or None, raw)

    def point(self, rgb, prompt):
        from cap_pilot.grounding import PointAnswer
        self.seen.append((rgb.shape, prompt)); xy, raw = self.answers[prompt]
        return PointAnswer(xy, raw, 0.01)


class _FakeMolmoByCamera:
    """Molmo with one answer per camera. The grounders ask the cameras in the frames' order (agentview, then the wrist), so the i-th call
    for a prompt gets answers[prompt][i % number of answers]."""
    def __init__(self, answers):
        self.answers, self.seen = {p: list(a) for p, a in answers.items()}, []      # prompt -> [(xy or None, raw) per camera, in frame order]

    def point(self, rgb, prompt):
        from cap_pilot.grounding import PointAnswer
        i = sum(p == prompt for _, p in self.seen) % len(self.answers[prompt])
        self.seen.append((rgb.shape, prompt)); xy, raw = self.answers[prompt][i]
        return PointAnswer(xy, raw, 0.01)


def test_text_grounder_matches_best_result_and_records():
    from cap_pilot.perception import TextGrounder
    sam = _FakeSam3(); g = TextGrounder(sam); fr = _frames()
    out = g.masks(fr, "alphabet soup")
    assert set(out) == set(fr) and out["agentview"][1] == 0.3 and int(out["agentview"][0].sum()) == 100
    assert g.name == "text" and g.scale == 1 and g.last["agentview"].used == "text"
    assert [c[0] for c in sam.calls] == ["text", "text"]


def test_point_grounder_rules_fallbacks_and_names():
    from cap_pilot.grounding import PointGrounder
    fr = _frames()
    molmo = _FakeMolmo({"alphabet soup": ((30, 24), '<points coords="1 1 469 500">alphabet soup</points>'), "ketchup": (None, "There are none.")})
    g = PointGrounder(molmo, _FakeSam3(), rule="max_score", fallback="text")
    out = g.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 9 and out["agentview"][1] == 0.9 and g.last["agentview"].used == "point"
    assert g.last["agentview"].point == (30, 24) and g.last["agentview"].point_hi is None and g.last["agentview"].mask_px == [9, 49, 289]
    g = PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="text")
    out = g.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 289 and out["agentview"][1] == 0.5 and g.name == "point_whole"
    # no point: text fallback (ASPIRE) or no cloud (strict)
    out = g.masks(fr, "ketchup")
    assert int(out["agentview"][0].sum()) == 100 and g.last["agentview"].used == "text_fallback" and g.last["agentview"].raw == "There are none."
    gs = PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="none")
    out = gs.masks(fr, "ketchup")
    assert out["agentview"][0] is None and out["agentview"][1] == 0.0 and gs.last["agentview"].used == "none" and gs.name == "point_whole_strict"
    # a point but no point mask: same fallbacks
    g2 = PointGrounder(molmo, _FakeSam3(point_masks=False), rule="largest", fallback="text")
    out = g2.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 100 and g2.last["agentview"].used == "text_fallback" and g2.last["agentview"].n_masks == 0
    d = g2.last["agentview"].to_dict()
    assert d["used"] == "text_fallback" and d["point"] == [30, 24] and d["rule"] == "largest"


def test_two_cameras_with_one_point_missing():
    """The spec's case: Molmo points in the agentview and answers "There are none." in the wrist view. Strict, the wrist contributes no cloud and
    the estimate stands on the agentview alone; with ASPIRE's fallback the wrist gets its text mask."""
    from cap_pilot.grounding import PointGrounder
    from cap_pilot.perception import PoseEstimator
    fr = _frames()
    answers = {"alphabet soup": [((30, 24), '<points coords="1 1 469 500">alphabet soup</points>'), (None, "There are none.")]}
    strict = PointGrounder(_FakeMolmoByCamera(answers), _FakeSam3(), rule="largest", fallback="none")
    out = strict.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 289 and out["robot0_eye_in_hand"][0] is None and out["robot0_eye_in_hand"][1] == 0.0
    assert strict.last["agentview"].used == "point" and strict.last["robot0_eye_in_hand"].used == "none" and strict.last["robot0_eye_in_hand"].raw == "There are none."
    aspire = PointGrounder(_FakeMolmoByCamera(answers), _FakeSam3(), rule="largest", fallback="text")
    out = aspire.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 289 and aspire.last["agentview"].used == "point"
    assert int(out["robot0_eye_in_hand"][0].sum()) == 100 and out["robot0_eye_in_hand"][1] == 0.3 and aspire.last["robot0_eye_in_hand"].used == "text_fallback"
    molmo = _FakeMolmoByCamera(answers)
    est = PoseEstimator(scene=None, client=_FakeSam3(), prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48,
                        grounder=PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="none"))
    e = est.estimate(["alphabet_soup_1"], "multiview", frames=_frames())["alphabet_soup_1"]
    assert len(molmo.seen) == 2                                                     # one question per camera
    assert not e.failed and e.merge_mode == "agent" and e.mask_px == {"agentview": 289, "robot0_eye_in_hand": 0}
    assert e.grounding["agentview"]["used"] == "point" and e.grounding["robot0_eye_in_hand"]["used"] == "none"


def test_point_grounder_2x_scales_the_point_and_needs_hi_frames():
    from cap_pilot.grounding import PointGrounder
    fr, hi = _frames(), _frames(128, 96)
    molmo = _FakeMolmo({"alphabet soup": ((61, 49), "<points ...>"), "tomato sauce": ((127, 95), "<points ...>")})
    g = PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="text", scale=2)
    assert g.name == "point2x_whole"
    out = g.masks(fr, "alphabet soup", frames_hi=hi)
    assert molmo.seen[0][0] == (96, 128, 3)                                # Molmo saw the 2x frame
    assert g.last["agentview"].point_hi == (61, 49) and g.last["agentview"].point == (30, 24)
    assert out["agentview"][0].shape == (48, 64)                            # SAM3 worked on the 1x frame
    g.masks(fr, "tomato sauce", frames_hi=hi)                               # a point at the far corner of the 2x frame
    assert g.last["agentview"].point == (63, 47)                            # lands inside the 1x frame (127 / 2 rounds to 64 == W)
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup")
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup", frames_hi=fr)                          # the 1x frames are not 2x frames
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup", frames_hi={"agentview": hi["agentview"]})   # a camera without its 2x frame


def test_build_grounder_names():
    from cap_pilot.grounding import build_grounder, GROUNDINGS, PointGrounder
    from cap_pilot.perception import TextGrounder
    sam, molmo = _FakeSam3(), _FakeMolmo({})
    assert isinstance(build_grounder("text", sam), TextGrounder)
    for name in GROUNDINGS:
        g = build_grounder(name, sam, molmo)
        assert g.name == name
    g = build_grounder("point2x_whole_strict", sam, molmo)
    assert isinstance(g, PointGrounder) and (g.rule, g.fallback, g.scale) == ("largest", "none", 2)
    with pytest.raises(ValueError):
        build_grounder("point", sam, None)                                  # a point grounder needs a Molmo client
    with pytest.raises(ValueError):
        build_grounder("laser", sam, molmo)


def test_estimator_uses_its_grounder_and_serialises_grounding():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import PointGrounder
    fr = _frames()
    molmo = _FakeMolmo({"alphabet soup": ((30, 24), "<points ...>")})
    est = PoseEstimator(scene=None, client=_FakeSam3(), prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48,
                        grounder=PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="text"))
    e = est.estimate(["alphabet_soup_1"], "multiview", frames=fr)["alphabet_soup_1"]
    assert not e.failed and e.grounding["agentview"]["used"] == "point" and e.grounding["agentview"]["point"] == [30, 24]
    assert e.to_dict()["grounding"]["robot0_eye_in_hand"]["rule"] == "largest"
    est2 = PoseEstimator(scene=None, client=_FakeSam3(), prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48)
    e2 = est2.estimate(["alphabet_soup_1"], "multiview", frames=fr)["alphabet_soup_1"]
    assert est2.grounder.name == "text" and e2.grounding["agentview"]["used"] == "text"


def test_estimator_auto_renders_2x_frames_only_when_it_rendered_1x(monkeypatch):
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import PointGrounder
    molmo = _FakeMolmo({"alphabet soup": ((61, 49), "<points ...>")})
    est = PoseEstimator(scene=None, client=_FakeSam3(), prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48,
                        grounder=PointGrounder(molmo, _FakeSam3(), rule="largest", scale=2))
    scales = []

    def capture_views(cams=None, seg=False, scale=1):
        scales.append(scale)
        return _frames() if scale == 1 else _frames(128, 96)
    monkeypatch.setattr(est, "capture_views", capture_views)
    e = est.estimate(["alphabet_soup_1"])["alphabet_soup_1"]                # no frames given: the estimator renders the 1x and the 2x views itself
    assert scales == [1, 2] and not e.failed and e.grounding["agentview"]["point_hi"] is not None
    with pytest.raises(ValueError):
        est.estimate(["alphabet_soup_1"], frames=_frames())                  # the caller's 1x frames without frames_hi: no silent re-render
    with pytest.raises(ValueError):
        est.estimate_with_fallback(["alphabet_soup_1"], frames=_frames())
    assert scales == [1, 2]                                                  # the refused calls rendered nothing


import os


def _molmo_up():
    from cap_pilot.grounding import MolmoClient
    return MolmoClient().alive()


def _sam3_up():
    from cap_pilot.perception import Sam3Client
    return Sam3Client().alive()


@pytest.mark.slow
@pytest.mark.skipif(not (os.environ.get("PILOT_SLOW") == "1" and _molmo_up() and _sam3_up()), reason="Molmo on 8122 and SAM3 on 8114 required")
def test_point_grounding_estimates_scene1_native_state():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.perception import PoseEstimator, Sam3Client
    from cap_pilot.grounding import MolmoClient, build_grounder
    s = Scene()
    try:
        sam3, molmo = Sam3Client(), MolmoClient()
        for name in ("point_whole", "point2x_whole"):
            est = PoseEstimator(s, sam3, grounder=build_grounder(name, sam3, molmo))
            out = est.estimate_with_fallback(["cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1"])
            e = out["cream_cheese_1"]
            assert not e.failed and e.grounding["agentview"]["used"] in ("point", "text_fallback")
            true = s.world_state().poses["cream_cheese_1"][0]
            assert float(np.hypot(e.center[0] - true[0], e.center[1] - true[1])) < 0.03       # the cheese is never confused in the smoke test
            if name == "point2x_whole":
                assert e.grounding["agentview"]["point_hi"] is not None
    finally:
        s.close()


class _FakeSam3Instances:
    """Text prompt: two instances, a top-scored block at rows 10..20, columns 10..20 with score 0.6 and a second block at rows 10..20,
    columns 40..50 with score 0.4 (an empty list when `instances` is False). Point prompt: three nested blocks around the point, as _FakeSam3."""
    def __init__(self, instances=True, point_masks=True):
        self.instances, self.point_masks, self.calls = instances, point_masks, []

    def segment(self, rgb, prompt, cam=None):
        self.calls.append(("text", cam, prompt))
        if not self.instances:
            return []
        a = np.zeros(rgb.shape[:2], bool); a[10:20, 10:20] = True
        b = np.zeros(rgb.shape[:2], bool); b[10:20, 40:50] = True
        return [{"mask": b, "score": 0.4}, {"mask": a, "score": 0.6}]           # unsorted on purpose

    def segment_point(self, rgb, xy):
        self.calls.append(("point", tuple(xy)))
        if not self.point_masks:
            return []
        H, W = rgb.shape[:2]; x, y = int(xy[0]), int(xy[1]); out = []
        for half, score in ((1, 0.9), (3, 0.7), (8, 0.5)):
            m = np.zeros((H, W), bool); m[max(y - half, 0):y + half + 1, max(x - half, 0):x + half + 1] = True
            out.append({"mask": m, "score": score})
        return out


def test_instance_containing_ranks_by_score():
    from cap_pilot.grounding import instance_containing
    res = _FakeSam3Instances().segment(np.zeros((48, 64, 3), np.uint8), "x")
    rank, inst = instance_containing(res, (15, 15))
    assert rank == 0 and inst["score"] == 0.6
    rank, inst = instance_containing(res, (45, 15))
    assert rank == 1 and inst["score"] == 0.4
    assert instance_containing(res, (50, 40)) == (None, None) and instance_containing(res, None) == (None, None) and instance_containing([], (1, 1)) == (None, None)


def test_hybrid_grounder_picks_the_instance_under_the_point_and_flags_the_fallbacks():
    from cap_pilot.grounding import HybridGrounder, GROUNDINGS, build_grounder
    fr, hi = _frames(), _frames(128, 96)
    # agentview: the point (2x 90, 30 -> 1x 45, 15) is in the second instance; wrist: the point is in the top instance
    molmo = _FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")]})
    g = HybridGrounder(molmo, _FakeSam3Instances(), scale=2)
    assert g.name == "hybrid2x" and g.scale == 2 and "hybrid2x" in GROUNDINGS
    out = g.masks(fr, "alphabet soup", hi)
    a, w = out["agentview"], out["robot0_eye_in_hand"]
    assert int(a[0].sum()) == 100 and a[1] == 0.4 and abs(a[2] - 0.2) < 1e-9             # the second instance; gap = top minus second by score
    assert g.last["agentview"].used == "point_instance" and g.last["agentview"].instance_index == 1 and g.last["agentview"].n_instances == 2 and g.last["agentview"].flag is None
    assert g.last["agentview"].point == (45, 15) and g.last["agentview"].point_hi == (90, 30)
    assert int(w[0].sum()) == 100 and w[1] == 0.6 and g.last["robot0_eye_in_hand"].instance_index == 0
    assert out.grounding["agentview"]["instance_index"] == 1 and out.grounding["agentview"]["flag"] is None and out.grounding["agentview"]["n_instances"] == 2
    # the point in no instance: the top-scored point mask, flagged
    g2 = HybridGrounder(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}), _FakeSam3Instances(), scale=2)
    out2 = g2.masks(fr, "alphabet soup", hi)
    assert int(out2["agentview"][0].sum()) == 9 and out2["agentview"][1] == 0.9
    assert g2.last["agentview"].used == "point" and g2.last["agentview"].flag == "point_outside_text" and g2.last["agentview"].instance_index is None and g2.last["agentview"].n_masks == 3
    # no point: the top-scored text instance, flagged
    g3 = HybridGrounder(_FakeMolmo({"alphabet soup": (None, "There are none.")}), _FakeSam3Instances(), scale=2)
    out3 = g3.masks(fr, "alphabet soup", hi)
    assert int(out3["agentview"][0].sum()) == 100 and out3["agentview"][1] == 0.6 and g3.last["agentview"].used == "text" and g3.last["agentview"].flag == "no_point" and g3.last["agentview"].instance_index == 0
    # the point in no instance and no point mask either: the top text instance, still flagged
    g4 = HybridGrounder(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}), _FakeSam3Instances(point_masks=False), scale=2)
    out4 = g4.masks(fr, "alphabet soup", hi)
    assert int(out4["agentview"][0].sum()) == 100 and g4.last["agentview"].used == "text_fallback" and g4.last["agentview"].flag == "point_outside_text"
    # nothing at all: no mask, no exception
    g5 = HybridGrounder(_FakeMolmo({"alphabet soup": (None, "There are none.")}), _FakeSam3Instances(instances=False), scale=2)
    out5 = g5.masks(fr, "alphabet soup", hi)
    assert out5["agentview"][0] is None and out5["agentview"][1] == 0.0 and g5.last["agentview"].flag == "no_point" and g5.last["agentview"].n_instances == 0
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup", None)                                                     # a 2x grounder needs frames_hi
    assert build_grounder("hybrid2x", _FakeSam3Instances(), molmo).name == "hybrid2x"
    with pytest.raises(ValueError):
        build_grounder("hybrid2x", _FakeSam3Instances())


def test_hybrid_ground_camera_matches_masks():
    from cap_pilot.grounding import HybridGrounder
    fr, hi = _frames(), _frames(128, 96)
    g = HybridGrounder(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}), _FakeSam3Instances(), scale=2)
    ch = g.ground_camera(fr["agentview"], hi["agentview"], "alphabet soup", "agentview")
    out = g.masks(fr, "alphabet soup", hi)
    assert np.array_equal(ch.mask, out["agentview"][0]) and ch.score == out["agentview"][1] and ch.info.to_dict()["instance_index"] == 1
    assert [r["score"] for r in ch.text] == [0.6, 0.4] and ch.point_results is None     # text sorted by score; no point call was needed


def test_cam_grounding_new_fields_default_and_serialise():
    from cap_pilot.perception import CamGrounding
    d = CamGrounding("text").to_dict()
    assert d["n_instances"] == 0 and d["instance_index"] is None and d["flag"] is None
    assert CamGrounding("point", n_instances=2, instance_index=1, flag="point_outside_text").to_dict()["flag"] == "point_outside_text"
