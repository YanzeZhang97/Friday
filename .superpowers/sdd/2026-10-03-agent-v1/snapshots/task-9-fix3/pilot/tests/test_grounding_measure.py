import numpy as np
from tests.test_grounding import _frames, _FakeSam3, _FakeMolmo


def test_memo_shares_calls_between_conditions():
    from cap_pilot.grounding_measure import Memo
    sam, molmo = _FakeSam3(), _FakeMolmo({"alphabet soup": ((30, 24), "<points ...>")})
    memo = Memo(sam, molmo); rgb = np.zeros((48, 64, 3), np.uint8)
    a = memo.segment(rgb, "alphabet soup", cam="agentview"); b = memo.segment(rgb, "alphabet soup", cam="agentview")
    assert a is b and len(sam.calls) == 1
    p1 = memo.point(rgb, "alphabet soup"); p2 = memo.point(rgb, "alphabet soup")
    assert p1 is p2 and len(molmo.seen) == 1
    memo.segment_point(rgb, (30, 24)); memo.segment_point(rgb, (30, 24)); memo.segment_point(rgb, (31, 24))
    assert len([c for c in sam.calls if c[0] == "point"]) == 2 and memo.n_calls == {"segment": 1, "point": 1, "segment_point": 2}
    memo.clear(); memo.segment(rgb, "alphabet soup", cam="agentview")
    assert len([c for c in sam.calls if c[0] == "text"]) == 2


def test_grounders_for_builds_the_declared_conditions():
    from cap_pilot.grounding_measure import grounders_for, CONDITIONS, Memo
    gs = grounders_for(Memo(_FakeSam3(), _FakeMolmo({})))
    assert set(gs) == set(CONDITIONS) == {"T", "P", "P_whole", "P2x", "P2x_whole", "P_strict", "P2x_strict"}
    assert gs["T"].name == "text" and gs["P_whole"].name == "point_whole" and gs["P2x_strict"].name == "point2x_whole_strict" and gs["P"].name == "point"
    assert set(grounders_for(Memo(_FakeSam3(), _FakeMolmo({})), with_2x=False)) == {"T", "P", "P_whole", "P_strict"}


def test_measure_state_rows_cover_conditions_cams_and_truth():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import Memo, grounders_for, measure_state
    fr, hi = _frames(), _frames(128, 96)
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.1, 0.0, 0.45), "basket_1": (0.5, 0.5, 0.45)}
    molmo = _FakeMolmo({"alphabet soup": ((32, 24), "<points ...>"), "tomato sauce": (None, "There are none.")})
    memo = Memo(_FakeSam3(), molmo); est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}, W=64, H=48)
    rows = measure_state(est, grounders_for(memo), fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, table_top=0.4,
                         meta={"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene1", "target": "alphabet_soup_1"})
    assert [r["obj"] for r in rows] == ["alphabet_soup_1", "tomato_sauce_1"] and rows[0]["layout_id"] == "L-000A" and rows[0]["prompt"] == "alphabet soup"
    assert set(rows[0]["conditions"]) == {"T", "P", "P_whole", "P2x", "P2x_whole", "P_strict", "P2x_strict"}
    c = rows[0]["conditions"]["P_whole"]
    assert set(c) >= {"failed", "reason", "center", "extent", "n_points", "merge_mode", "err_xy", "err_norm", "landing", "bias_d", "k_true", "shape", "grounding"}
    assert c["failed"] is False and c["landing"] in ("alphabet_soup_1", "tomato_sauce_1", "<nowhere>") and c["grounding"]["agentview"]["used"] == "point"
    assert rows[0]["truth_xy"]["basket_1"] == [0.5, 0.5]
    cam = rows[0]["cams"]["agentview"]
    assert set(cam) >= {"text", "molmo_1x", "molmo_2x", "point_masks_1x", "point_masks_2x", "point_in_text_mask_1x"}
    assert cam["text"]["score"] == 0.3 and cam["text"]["px"] == 100 and cam["molmo_1x"]["point"] == [32, 24] and cam["point_masks_1x"]["px"] == [9, 49, 289]
    assert cam["point_in_text_mask_1x"] is False                               # (32, 24) is outside the 10..20 block
    # the object Molmo cannot find: strict conditions fail, ASPIRE fallback conditions carry the text mask
    t = rows[1]["conditions"]
    assert t["P_strict"]["failed"] is True and t["P_strict"]["reason"] == "no_mask" and t["P_strict"]["landing"] == "<none>"
    assert t["P"]["failed"] is False and t["P"]["grounding"]["agentview"]["used"] == "text_fallback"
    assert rows[1]["cams"]["agentview"]["molmo_1x"]["point"] is None and rows[1]["cams"]["agentview"]["point_masks_1x"] is None
    # each Molmo answer is classified: a parsed point, "There are none.", garbled text, or a server error (empty reply)
    assert rows[0]["cams"]["agentview"]["molmo_1x"]["kind"] == "point" and rows[1]["cams"]["agentview"]["molmo_1x"]["kind"] == "none"
    # shared calls: one text mask per camera and prompt, one 1x and one 2x point per camera and prompt
    assert memo.n_calls["segment"] == 4 and memo.n_calls["point"] == 8


def test_condition_summary_reports_error_landing_and_bias():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import condition_summary
    fr = _frames()
    masks = {cam: (np.ones((48, 64), bool), 0.5, 0.1, 0.0) for cam in fr}
    e = PoseEstimator(scene=None, client=None).estimate_from_masks(fr, "alphabet_soup_1", masks, "multiview")
    truth = {"alphabet_soup_1": (e.center[0] + 0.01, e.center[1], 0.45), "tomato_sauce_1": (e.center[0] + 0.5, e.center[1], 0.45)}
    d = condition_summary(e, "alphabet_soup_1", truth, table_top=0.4)
    assert abs(d["err_norm"] - 0.01) < 1e-6 and d["landing"] == "alphabet_soup_1" and d["shape"]["D"] > 0 and d["k_true"] is not None
    assert abs(abs(d["bias_d"]) - abs(np.dot(np.array(d["err_xy"]), np.array(d["shape"]["d_xy"])))) < 1e-9
    e.failed, e.reason = True, "no_mask"
    f = condition_summary(e, "alphabet_soup_1", truth, table_top=0.4)
    assert f["failed"] is True and f["landing"] == "<none>" and f["err_norm"] is None and f["shape"] is None


def test_far_corner_2x_point_is_recorded_as_the_grounder_hands_it_to_sam3():
    from cap_pilot.grounding import PointAnswer
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import Memo, grounders_for, measure_state

    class _CornerMolmo:                                           # points at the far corner of whichever image it is shown
        def point(self, rgb, prompt):
            return PointAnswer((rgb.shape[1] - 1, rgb.shape[0] - 1), "<points ...>", 0.01)
    fr, hi = _frames(), _frames(128, 96)
    memo = Memo(_FakeSam3(), _CornerMolmo()); est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48)
    rows = measure_state(est, grounders_for(memo), fr, hi, ["alphabet_soup_1"], est.prompts, {"alphabet_soup_1": (0.0, 0.0, 0.45)}, table_top=0.4,
                         meta={"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene1", "target": "alphabet_soup_1"})
    cam = rows[0]["cams"]["agentview"]
    assert cam["molmo_2x"]["point_src"] == [127, 95] and cam["molmo_2x"]["point"] == [63, 47]       # 127 / 2 rounds to 64 == W: clamped into the 1x frame
    assert rows[0]["conditions"]["P2x_whole"]["grounding"]["agentview"]["point"] == cam["molmo_2x"]["point"]
    assert memo.n_calls["segment_point"] == 2                     # the 1x and the 2x point are one pixel per camera: one SAM3 call each, shared with the conditions


def test_molmo_answer_kinds_separate_server_errors_from_absent_objects():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import Memo, grounders_for, measure_state
    fr, hi = _frames(), _frames(128, 96)
    molmo = _FakeMolmo({"alphabet soup": (None, ""), "tomato sauce": (None, "The cans are on the left.")})    # an empty reply (non-200) and prose without a point
    memo = Memo(_FakeSam3(), molmo); est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}, W=64, H=48)
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.1, 0.0, 0.45)}
    rows = measure_state(est, grounders_for(memo), fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, table_top=0.4,
                         meta={"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene1", "target": "alphabet_soup_1"})
    assert [(r["cams"][cam][f"molmo_{tag}"]["kind"]) for r in rows for cam in fr for tag in ("1x", "2x")] == ["error"] * 4 + ["garbled"] * 4
    assert rows[0]["cams"]["agentview"]["point_in_text_mask_1x"] is None and rows[0]["conditions"]["P2x_strict"]["failed"] is True


def test_box_fits_are_deterministic_and_independent_of_what_was_fitted_before():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import Memo, grounders_for, measure_state
    fr, hi = _frames(), _frames(128, 96)
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.1, 0.0, 0.45)}
    molmo = _FakeMolmo({"alphabet soup": ((32, 24), "<points ...>"), "tomato sauce": (None, "There are none.")})
    memo = Memo(_FakeSam3(), molmo); est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}, W=64, H=48)
    gs = grounders_for(memo); both = ["alphabet_soup_1", "tomato_sauce_1"]
    meta = {"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene1", "target": "alphabet_soup_1"}
    rows = measure_state(est, gs, fr, hi, both, est.prompts, truth, table_top=0.4, meta=meta)
    # Molmo finds no tomato sauce: both cameras of P fall back to the very text masks T uses, so the two fits see identical clouds
    t = rows[1]["conditions"]
    assert t["P"]["grounding"]["agentview"]["used"] == "text_fallback" and t["P"]["grounding"]["robot0_eye_in_hand"]["used"] == "text_fallback"
    assert t["T"]["center"] is not None and t["T"]["failed"] is False
    for key in ("center", "n_points", "err_norm"):
        assert t["P"][key] == t["T"][key]                                    # exact: the 0.1 mm fit jitter is seeded per (state, object), not drawn from a shared stream
    again = measure_state(est, gs, fr, hi, both, est.prompts, truth, table_top=0.4, meta=meta)
    assert again[0]["conditions"]["P_whole"]["center"] == rows[0]["conditions"]["P_whole"]["center"]            # a second pass over the same inputs
    solo = measure_state(est, gs, fr, hi, ["tomato_sauce_1"], est.prompts, truth, table_top=0.4, meta=meta)
    assert solo[0]["conditions"]["P_whole"]["center"] == t["P_whole"]["center"]                                   # and a row does not depend on the objects fitted before it
