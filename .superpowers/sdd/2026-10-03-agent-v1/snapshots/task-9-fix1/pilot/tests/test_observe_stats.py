import numpy as np
import pytest

TRUTH = {"alphabet_soup_1": [0.0, 0.0], "tomato_sauce_1": [0.10, 0.0], "ketchup_1": [0.0, 0.12], "basket_1": [0.5, 0.5]}


def _est(center, obj):
    from cap_pilot.grounding import landing
    return None if center is None else {"center": list(center) + [0.45], "extent": [0.06, 0.06, 0.08], "n_points": 500, "landing": landing(center, TRUTH, obj), "err_norm": float(np.hypot(*(np.asarray(center) - np.asarray(TRUTH[obj]))))}


def _view(name, center, available=True, free_true=None, molmo_kind="point", same_as=None, pairs_true=None, wall_s=2.0, ik_ok=True):
    return {"name": name, "cam_pos": [0, 0, 1], "cam_quat": [1, 0, 0, 0], "c1": None, "c2": None, "same_as": same_as, "available": available, "hypothetical": not available,
            "reach": {"ik_ok": ik_ok, "available": available, "roll_deg": 0.0, "q": [0.0] * 7, "pos_err": 0.001, "ang_err": 0.1, "free_est": available, "pairs_est": [],
                      "free_true": (free_true if free_true is not None else (True if available else None)), "pairs_true": (pairs_true or []), "n_ik": 1},
            "cam": {"name": "robot0_eye_in_hand", "hypothetical": not available, "instances": [], "molmo": {"point": [1, 1], "point_src": [2, 2], "kind": molmo_kind, "raw": "", "latency_s": 1.2, "wall_s": wall_s},
                    "point_mask": None, "chosen": {"source": "text_instance", "instance_index": 0, "flag": None, "px": 100, "landing": "x"}, "chosen_estimate": _est(center, "alphabet_soup_1"), "text_top_estimate": None}}


def _row(parent, obj, prompt, h_center, W, X3, D, reason, cands, views, band="near", scene="scene2"):
    home_est = _est(h_center, obj)
    home = {cam: {"name": cam, "hypothetical": False, "instances": [], "molmo": {"point": [1, 1], "point_src": [2, 2], "kind": "point", "raw": "", "latency_s": 1.0}, "point_mask": None,
                  "chosen": {"source": "text_instance", "instance_index": (1 if W else 0), "flag": None, "px": 100, "landing": "x"}, "chosen_estimate": home_est, "text_top_estimate": home_est} for cam in ("agentview", "robot0_eye_in_hand")}
    from cap_pilot.observe_measure import adoption
    from cap_pilot.grounding import landing
    ob = None
    if reason:
        ad = adoption(cands, views); ad["landing"] = None if ad["center"] is None else landing(ad["center"], TRUTH, obj)
        ad["err_norm"] = None if ad["center"] is None else 0.0
        ob = {"reason": reason, "candidates": cands, "views": views, "adoption": ad}
    h = {"failed": h_center is None, "reason": "", "center": (None if h_center is None else list(h_center) + [0.45]), "landing": ("<none>" if h_center is None else landing(h_center, TRUTH, obj)),
         "err_norm": None, "grounding": {}}
    return {"scene": scene, "layout_id": f"{parent}A", "parent_id": parent, "k": 0, "target": obj, "band": band, "clearance": 0.02, "obj": obj, "prompt": prompt, "truth_xy": TRUTH,
            "home": home, "conditions": {"H": h, "T": dict(h), "P2x": dict(h)},
            "trigger": {"W": W, "X2": X3, "X3": X3, "X4": False, "D": D, "view_distance": (0.05 if X3 else 0.01), "primary": bool(W or X3 or D)}, "observe": ob}


def _rows():
    c_own, c_ts, c_k = [0.0, 0.0], [0.10, 0.0], [0.0, 0.12]
    cands_doubt = [{"center": c_ts + [0.45], "source": "agentview:chosen_estimate", "landing": "tomato_sauce_1"}, {"center": c_own + [0.45], "source": "agentview:text_top_estimate", "landing": "alphabet_soup_1"}]
    rows = []
    # 4 look-alike doubts: 3 resolved rightly on A-S, 1 resolved wrongly on S180 after an unavailable A-S (whose hypothetical view would have been right)
    for p in ("P1", "P2", "P3"):
        rows.append(_row(p, "alphabet_soup_1", "alphabet soup", c_ts, True, True, False, "triggered", cands_doubt, [_view("A-S", c_own)] + [_view(n, [0.5, 0.5]) for n in ("A-C", "S180")]))
    rows.append(_row("P4", "alphabet_soup_1", "alphabet soup", c_ts, True, False, False, "triggered", cands_doubt, [_view("A-S", c_own, available=False), _view("A-C", [0.5, 0.5]), _view("S180", c_ts, free_true=False)]))
    # 2 semantic doubts (tomato sauce on the ketchup): one resolved wrongly, one unresolved
    cands_sem = [{"center": c_k + [0.45], "source": "agentview:chosen_estimate", "landing": "ketchup_1"}]
    rows.append(_row("P5", "tomato_sauce_1", "tomato sauce", c_k, True, False, False, "triggered", cands_sem, [_view("A-S", c_k)]))
    rows.append(_row("P6", "tomato_sauce_1", "tomato sauce", c_k, True, False, False, "triggered", cands_sem, [_view("A-S", [0.5, 0.5]), _view("A-C", None, molmo_kind="none")]))
    # 1 false alarm (own body, triggered by D) resolved rightly; 2 controls: own kept, own disturbed... and 3 quiet right ones, 1 quiet wrong one (missed by the trigger)
    cands_own = [{"center": c_own + [0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]
    rows.append(_row("P7", "alphabet_soup_1", "alphabet soup", c_own, False, False, True, "triggered", cands_own, [_view("A-S", c_own)]))
    rows.append(_row("P8", "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", cands_own, [_view("A-S", c_own)]))
    rows.append(_row("P9", "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", cands_own, [_view("A-S", [0.5, 0.5]), _view("A-C", [0.5, 0.5])]))
    for p in ("P10", "P11", "P12"):
        rows.append(_row(p, "alphabet_soup_1", "alphabet soup", c_own, False, False, False, None, [], []))
    rows.append(_row("P13", "alphabet_soup_1", "alphabet soup", c_ts, False, False, False, None, [], []))
    return rows


def test_kind_of_and_frames():
    from cap_pilot.observe_stats import kind_of, objects_frame, views_frame
    assert kind_of("tomato sauce", "tomato_sauce_1", "ketchup_1") == "semantic" and kind_of("alphabet soup", "alphabet_soup_1", "tomato_sauce_1") == "lookalike"
    assert kind_of("x", "o", "o") == "own" and kind_of("x", "o", "<nowhere>") == "nowhere" and kind_of("x", "o", "<none>") == "failed" and kind_of("butter", "butter_1", "cream_cheese_1") == "semantic"
    rows = _rows(); df = objects_frame(rows); vf = views_frame(rows)
    assert len(df) == 13 and df["kind"].value_counts().to_dict() == {"own": 6, "lookalike": 5, "semantic": 2}
    assert int(df["observed"].sum()) == 9 and (df["reason"] == "control").sum() == 2 and df.loc[df["parent_id"] == "P13", "off_body"].item() and not df.loc[df["parent_id"] == "P13", "primary"].item()
    assert len(vf) == 19 and vf["available"].sum() == 18 and vf.loc[vf["parent_id"] == "P4", "available"].tolist() == [False, True, True]
    assert not bool(vf.loc[(vf["parent_id"] == "P6") & (vf["view"] == "A-C"), "has_estimate"].item())


def test_trigger_table_recall_rate_and_false_alarm():
    from cap_pilot.observe_stats import objects_frame, trigger_table
    t = trigger_table(objects_frame(_rows()))
    assert set(t) >= {"W", "X2", "X3", "X4", "D", "W_or_X3", "primary", "per_prompt"}
    assert abs(t["primary"]["rate"]["point"] - 7 / 13) < 1e-9 and abs(t["primary"]["recall"]["point"] - 6 / 7) < 1e-9 and abs(t["primary"]["false_alarm"]["point"] - 1 / 6) < 1e-9
    assert abs(t["W"]["recall"]["point"] - 6 / 7) < 1e-9 and t["D"]["recall"]["point"] == 0.0 and t["primary"]["rate"]["n"] == 13
    assert t["per_prompt"]["tomato sauce"]["n"] == 2 and t["per_prompt"]["tomato sauce"]["recall"] == 1.0


def test_resolution_table_primary_and_variants():
    from cap_pilot.observe_stats import resolution_table
    r = resolution_table(_rows())
    la = r["lookalike_or_nowhere"]
    assert la["n"] == 4 and la["resolved"]["point"] == 1.0 and abs(la["precision"]["point"] - 3 / 4) < 1e-9 and abs(la["first_view_share"] - 3 / 4) < 1e-9
    assert la["views_used"] == {"1": 3, "2": 1} and la["adopting_view"] == {"A-S": 3, "S180": 1} and la["agreed_with"] == {"molmo": 1, "text": 3, "view": 0}
    al = r["all_doubts"]
    assert al["n"] == 7 and abs(al["resolved"]["point"] - 6 / 7) < 1e-9 and abs(al["precision"]["point"] - 4 / 6) < 1e-9
    assert r["doubts"]["semantic"]["n"] == 2 and r["doubts"]["semantic"]["precision"]["point"] == 0.0 and r["doubts"]["own"]["precision"]["point"] == 1.0
    assert r["control"]["n"] == 2 and abs(r["control_own_kept"]["point"] - 0.5) < 1e-9          # P8 is kept (A-S lands on the candidate, the own body); P9 is disturbed (A-S and A-C agree on the basket, not on the candidate); unresolved or resolved-own would count as kept
    fam = resolution_table(_rows(), order=("S180", "A-C", "A-S"))
    # with S180 first, P1-P3's S180 and A-C views both land on (0.5, 0.5): two views agreeing on nothing in particular adopt each other (the rule's known weakness)
    assert fam["lookalike_or_nowhere"]["adopting_view"] == {"S180": 1, "A-C": 3} and fam["lookalike_or_nowhere"]["resolved"]["point"] == 1.0
    assert abs(fam["lookalike_or_nowhere"]["precision"]["point"] - 0.0) < 1e-9          # P1-P3 adopt the basket; P4's S180 (first in this order) agrees with the tomato-sauce candidate: 0 of 4 on their own body (primary order: 3 of 4)
    assert resolution_table([])["all_doubts"] is None


def test_reachability_and_value_of_availability():
    from cap_pilot.observe_stats import views_frame, reachability_table, value_of_availability
    rows = _rows(); rt = reachability_table(views_frame(rows))
    assert rt["per_view"]["A-S"]["n"] == 9 and abs(rt["per_view"]["A-S"]["available"]["point"] - 8 / 9) < 1e-9
    assert abs(rt["S"]["available_and_free_true"]["point"] - 11 / 13) < 1e-9                   # S tier: 9 A-S (8 available) + 4 S180 (3 free in truth, 1 collides)
    assert abs(rt["S"]["collides_in_truth_given_available"]["point"] - 1 / 12) < 1e-9
    assert rt["C"]["available_and_free_true"]["n"] == 6 and rt["by_band"]["near"] < 1.0
    v = value_of_availability(rows)
    assert v["n_bad"] == 3 and v["hypothetical_resolves"] == 1 and v["hypothetical_resolves_rightly"] == 1     # P4: the unavailable A-S would have been right; P5/P6 stay bad
    assert set(v) >= {"n_bad", "hypothetical_resolves", "hypothetical_resolves_rightly", "unavailable_share_by_band_doubt_weighted", "n_doubts_by_band", "unavailable_share_by_crowding_doubt_weighted", "n_doubts_by_crowding"}


def test_report_and_verdicts_fail_closed():
    from cap_pilot.observe_stats import report, verdicts, render_markdown
    rep = report({"scene2": _rows()})
    assert set(rep) == {"scene2", "verdicts"} and rep["scene2"]["n_observed"] == 9 and rep["scene2"]["n_triggered"] == 7
    v = rep["verdicts"]
    assert set(v) == {"D-1", "D-2", "D-3", "D-4"} and all(set(x) == {"holds", "detail"} for x in v.values())
    assert v["D-1"]["holds"] is False                                                           # scene1 missing: fails closed even though scene2 passes
    assert v["D-1"]["detail"]["scene2"]["recall"] > 0.7 and v["D-1"]["detail"]["scene2"]["rate"] > 0.40            # rate 7/13 fails on its own too
    assert v["D-2"]["detail"]["scene2"]["resolved"] == 1.0 and v["D-2"]["detail"]["scene2"]["precision"] == 0.75 and v["D-2"]["holds"] is False
    assert v["D-3"]["detail"]["scene2"]["precision"] < 0.9 and v["D-4"]["detail"]["scene2"]["S_available_free"] < 0.9
    both = report({"scene2": _rows(), "scene1": _rows()})
    assert both["verdicts"]["D-2"]["holds"] is False and both["verdicts"]["D-2"]["detail"]["scene1"]["precision"] == 0.75
    md = render_markdown(rep)
    assert "D-1" in md and "A-S" in md and "value of availability" in md.lower()
    empty = verdicts({"scene2": {"trigger": {}, "resolution": {}, "reachability": None}})
    assert all(x["holds"] is False for x in empty.values())


# ---- fix round 1: a passing pair of scenes, the new fields, the verdict thresholds, the driver --------------------------------------------------------

TWINS = {"A-S": "S180", "A-S2": "S0", "A-C": "C180", "A-C2": "C0"}
SEVEN = ("A-S", "A-S2", "A-C", "A-C2", "S90", "S-90", "Ctop")      # a single-candidate doubt: the A views are the S180 / S0 / C180 / C0 poses (same_as), which are not rendered again


def _views(names, center, **over):
    """A doubt's view records at `center`, all available and free; over["A-S"] = dict(center=..., available=..., free_true=..., pairs_true=...) changes one record.
    The seven-record shape carries same_as on the A views, as a single-candidate doubt's records do."""
    out = []
    for n in names:
        kw = dict(over.get(n, {})); c = kw.pop("center", center)
        out.append(_view(n, c, same_as=(TWINS.get(n) if tuple(names) == SEVEN else None), **kw))
    return out


def _pass_rows():
    """A scene on which all four clauses hold. 7 look-alike doubts: L1-L5 resolved rightly by A-S at the first view (eleven records, two candidates), L6 a single candidate
    with a lone disagreeing A-S twin (seven records, every other view unavailable): left open, L7 the same candidate with A-S disagreeing and A-S2 agreeing with it: resolved
    rightly at the second view. 20 own-body controls (seven records, a single candidate) kept, two of them with A-S unavailable. 1 wrong control (home estimate on the
    tomato sauce, no trigger) corrected by A-S2. 30 quiet own-body rows."""
    from cap_pilot.observe import ORDER
    c_own, c_ts = [0.0, 0.0], [0.10, 0.0]
    cand_ts = {"center": c_ts + [0.45], "source": "agentview:chosen_estimate", "landing": "tomato_sauce_1"}
    cand_own = {"center": c_own + [0.45], "source": "agentview:text_top_estimate", "landing": "alphabet_soup_1"}
    rows = []
    for i in range(1, 6):
        rows.append(_row(f"L{i}", "alphabet_soup_1", "alphabet soup", c_ts, True, True, False, "triggered", [cand_ts, cand_own], _views(ORDER, c_own), band=("tight" if i % 2 else "blocked")))
    rows.append(_row("L6", "alphabet_soup_1", "alphabet soup", c_ts, True, True, False, "triggered", [cand_ts], _views(SEVEN, c_own, **{n: {"available": False} for n in SEVEN if n != "A-S"})))
    rows.append(_row("L7", "alphabet_soup_1", "alphabet soup", c_ts, True, True, False, "triggered", [cand_ts], _views(SEVEN, c_own)))
    for i in range(1, 21):
        rows.append(_row(f"C{i}", "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", [dict(cand_own, source="agentview:chosen_estimate")],
                         _views(SEVEN, c_own, **({"A-S": {"available": False}} if i in (7, 14) else {}))))
    rows.append(_row("WC1", "alphabet_soup_1", "alphabet soup", c_ts, False, False, False, "control", [cand_ts], _views(SEVEN, c_own)))
    for i in range(1, 31):
        rows.append(_row(f"Q{i}", "alphabet_soup_1", "alphabet soup", c_own, False, False, False, None, [], []))
    return rows


def _scene_rep(**o):
    """A hand-built scene of a report: only the values the four clauses read. Keys: rec rate (D-1), res prec first (D-2), pall kept (D-3), sfree ccol (D-4)."""
    v = dict(rec=0.80, rate=0.30, res=0.60, prec=0.85, first=0.70, pall=0.95, kept=1.0, sfree=0.95, ccol=0.0); v.update(o)

    def pt(x):
        return None if x is None else {"point": x, "ci": [x, x], "n": 10}
    return {"trigger": {"primary": {"recall": pt(v["rec"]), "rate": pt(v["rate"])}},
            "resolution": {"primary": {"lookalike_or_nowhere": {"resolved": pt(v["res"]), "precision": pt(v["prec"]), "first_view_share": v["first"]},
                                        "all_doubts": {"precision": pt(v["pall"])}, "control_own_kept": pt(v["kept"])}},
            "reachability": {"S": {"available_and_free_true": pt(v["sfree"])}, "C": {"collides_in_truth_given_available": pt(v["ccol"])}}}


CLAUSES = ("D-1", "D-2", "D-3", "D-4")
THRESHOLD_CASES = [("D-1", "rec", 0.70, +1), ("D-1", "rate", 0.40, -1), ("D-2", "res", 0.50, +1), ("D-2", "prec", 0.80, +1), ("D-2", "first", 0.60, +1),
                   ("D-3", "pall", 0.90, +1), ("D-3", "kept", 0.95, +1), ("D-4", "sfree", 0.90, +1), ("D-4", "ccol", 0.05, -1)]


def test_all_four_clauses_hold_on_a_passing_pair_of_scenes():
    import json
    from cap_pilot.observe_stats import report
    rep = report({"scene1": _pass_rows(), "scene2": _pass_rows()})
    v = rep["verdicts"]
    assert {k: x["holds"] for k, x in v.items()} == {k: True for k in CLAUSES}
    for k, x in v.items():
        assert set(x["detail"]) == {"scene1", "scene2"}
        assert all(isinstance(d, dict) and all(val is not None for val in d.values()) for d in x["detail"].values()), k
    d1, d2, d3, d4 = (v[k]["detail"]["scene2"] for k in CLAUSES)
    assert abs(d1["recall"] - 7 / 8) < 1e-9 and abs(d1["rate"] - 7 / 58) < 1e-9                       # 8 off-body home estimates (7 doubts and the wrong control), 7 fire; 58 objects
    assert abs(d2["resolved"] - 6 / 7) < 1e-9 and d2["precision"] == 1.0 and abs(d2["first_view_share"] - 5 / 6) < 1e-9
    assert d3 == {"precision": 1.0, "control_own_kept": 1.0}
    assert abs(d4["S_available_free"] - 117 / 122) < 1e-9 and d4["C_collides_given_available"] == 0.0       # S records 122, 5 of them unavailable (L6 x3, two controls' A-S)
    s2 = rep["scene2"]
    assert (s2["n_objects"], s2["n_primary"], s2["n_triggered"], s2["n_control"], s2["n_observed"]) == (58, 7, 7, 21, 28)
    cw = s2["resolution"]["primary"]["control_wrong_confirmed"]
    assert cw["point"] == 0.0 and cw["n"] == 1                                                         # the wrong control is corrected, not confirmed
    json.dumps(rep, allow_nan=False)                                                                    # None, never NaN, and plain Python types throughout


def test_a_lone_disagreeing_twin_does_not_confirm_itself():
    from cap_pilot.observe_stats import resolution_table, VARIANTS
    by = {r["parent_id"]: r for r in _pass_rows()}
    lone, pair = by["L6"], by["L7"]
    for r in (lone, pair):
        names = [v["name"] for v in r["observe"]["views"]]
        assert names == list(SEVEN) and all(v["same_as"] == TWINS.get(v["name"]) for v in r["observe"]["views"]) and not {"S180", "S0", "C180", "C0"} & set(names)
    # L6: only A-S is available (the others, unavailable, would all agree with it if they were taken), on a body that is not the candidate; its twin name S180 reaches the same record
    for name, order in VARIANTS.items():
        b = resolution_table([lone], order=order)["all_doubts"]
        assert b["n"] == 1 and b["resolved"]["point"] == 0.0 and b["views_used"] == {"1": 1}, name
    # L7: A-S disagrees, A-S2 (the S0 pose, a different view) agrees with it: resolved on the second view under every variant (family_only reaches A-S through S180 and A-S2 not at all: S90 is the second view)
    got = {name: resolution_table([pair], order=order)["all_doubts"] for name, order in VARIANTS.items()}
    assert {n: b["views_used"] for n, b in got.items()} == {"primary": {"2": 1}, "family_only": {"2": 1}, "S_only": {"2": 1}}
    assert {n: b["adopting_view"] for n, b in got.items()} == {"primary": {"A-S2": 1}, "family_only": {"S90": 1}, "S_only": {"A-S2": 1}}
    assert all(b["precision"]["point"] == 1.0 and b["agreed_with"]["view"] == 1 for b in got.values())


@pytest.mark.parametrize("scene", ["scene1", "scene2"])
@pytest.mark.parametrize("clause,field,thr,sign", THRESHOLD_CASES)
def test_verdict_thresholds_are_inclusive_and_fail_closed(clause, field, thr, sign, scene):
    from cap_pilot.observe_stats import verdicts
    other = "scene2" if scene == "scene1" else "scene1"

    def holds(**o):
        return {k: v["holds"] for k, v in verdicts({other: _scene_rep(), scene: _scene_rep(**o)}).items()}
    only_this_fails = {k: k != clause for k in CLAUSES}
    assert holds() == {k: True for k in CLAUSES}
    assert holds(**{field: thr}) == {k: True for k in CLAUSES}                                           # exactly at the pre-declared number the clause holds
    assert holds(**{field: round(thr - sign * 0.001, 6)}) == only_this_fails                             # 0.001 beyond it fails that clause and no other
    assert holds(**{field: None}) == only_this_fails                                                     # a missing value fails it


def test_thresholds_table_is_the_predeclared_one():
    from cap_pilot.observe_stats import THRESHOLDS
    assert THRESHOLDS == {"D-1": {"recall_min": 0.70, "rate_max": 0.40}, "D-2": {"resolved_min": 0.50, "precision_min": 0.80, "first_view_share_min": 0.60},
                          "D-3": {"precision_min": 0.90, "control_own_kept_min": 0.95}, "D-4": {"S_available_free_min": 0.90, "C_collides_max": 0.05}}


def test_a_missing_scene_leaves_a_traceable_detail():
    from cap_pilot.observe_stats import verdicts
    v = verdicts({"scene2": _scene_rep()})
    assert all(x["holds"] is False and x["detail"]["scene1"] is None and isinstance(x["detail"]["scene2"], dict) for x in v.values())
    assert all(x["holds"] is False and x["detail"] == {"scene1": None, "scene2": None} for x in verdicts({}).values())


def test_conditions_and_header_counts():
    import copy
    from cap_pilot.observe_stats import report
    rows = copy.deepcopy(_rows()); by = {r["parent_id"]: r for r in rows}
    by["P5"]["conditions"]["T"]["landing"] = "tomato_sauce_1"          # T puts the semantic one on its own body
    by["P13"]["conditions"]["T"]["landing"] = "<none>"                  # T fails on a look-alike
    by["P1"]["conditions"]["P2x"]["landing"] = "<nowhere>"              # P2x lands a look-alike on no body
    rows.append(_row("P14", "alphabet_soup_1", "alphabet soup", None, False, False, True, "no_centre", [], []))      # primary fires (D) but there is no centre to look at: not observed
    r = report({"scene2": rows})["scene2"]
    assert (r["n_objects"], r["n_primary"], r["n_triggered"], r["n_control"], r["n_observed"]) == (14, 8, 7, 2, 9)
    k = r["home_kinds_by_condition"]
    assert set(k) == {"H", "T", "P2x"} and k["H"] == r["home_kinds"] == {"own": 6, "lookalike": 5, "semantic": 2, "failed": 1}
    assert k["T"] == {"own": 7, "lookalike": 4, "semantic": 1, "failed": 2} and k["P2x"] == {"own": 6, "lookalike": 4, "semantic": 2, "nowhere": 1, "failed": 1}
    sh = r["own_body_share_by_condition"]
    assert set(sh) == {"H", "T", "P2x"} and [round(sh[c]["point"] * 14) for c in ("H", "T", "P2x")] == [6, 7, 6]
    assert all(sh[c]["n"] == 14 and sh[c]["ci"][0] <= sh[c]["point"] <= sh[c]["ci"][1] for c in sh)
    # the CI resamples parents, not layouts: merge P1-P3 into one parent (their layout ids stay distinct) and compare with the bootstrap run by hand
    from cap_pilot.perception_stats import cluster_bootstrap_mean
    merged = copy.deepcopy(_rows())
    for r in merged[:3]:
        r["parent_id"] = "PX"
    got = report({"scene2": merged})["scene2"]["own_body_share_by_condition"]["H"]
    m, lo, hi = cluster_bootstrap_mean([r["conditions"]["H"]["landing"] == r["obj"] for r in merged], [r["parent_id"] for r in merged], 500, 0)
    assert got["point"] == m and got["ci"] == [lo, hi]


def test_trigger_per_prompt_shares_carry_their_denominators():
    from cap_pilot.observe_stats import objects_frame, trigger_table
    pp = trigger_table(objects_frame(_rows()))["per_prompt"]
    assert (pp["alphabet soup"]["n"], pp["alphabet soup"]["n_off_body"]) == (11, 5) and (pp["tomato sauce"]["n"], pp["tomato sauce"]["n_off_body"]) == (2, 2)
    assert pp["tomato sauce"]["recall"] == 1.0 and abs(pp["alphabet soup"]["recall"] - 4 / 5) < 1e-9        # P13, a look-alike the trigger missed, is the fifth off-body alphabet soup
    import copy
    rows = copy.deepcopy(_rows()); {r["parent_id"]: r for r in rows}["P7"]["trigger"].update(D=False, primary=False)         # the false alarm no longer fires: 5 off-body, 4 fired
    pp = trigger_table(objects_frame(rows))["per_prompt"]["alphabet soup"]
    assert pp["n_off_body"] == 5 and abs(pp["primary_rate"] - 4 / 11) < 1e-9 and abs(pp["recall"] - 4 / 5) < 1e-9


def test_resolution_block_carries_ci_mean_views_agreement_counts_and_prompts():
    from cap_pilot.observe_stats import resolution_table
    r = resolution_table(_rows()); la, al = r["lookalike_or_nowhere"], r["all_doubts"]
    f = la["first_view_ci"]
    assert f["n"] == 4 and abs(f["point"] - 3 / 4) < 1e-9 and f["point"] == la["first_view_share"] and f["ci"][0] <= f["point"] <= f["ci"][1]
    assert abs(la["views_used_mean"] - 5 / 4) < 1e-9 and abs(al["views_used_mean"] - 7 / 6) < 1e-9
    assert al["first_view_ci"]["n"] == 6 and abs(al["first_view_ci"]["point"] - 5 / 6) < 1e-9          # over the resolved doubts only: P6 stays open
    assert al["agreed_with"] == {"molmo": 3, "text": 3, "view": 0} and al["agreed_with_w_fired"] == {"molmo": 2, "text": 3, "view": 0}       # P7 (D only, W not fired) agreed with Molmo's choice
    assert "arbitration" not in al and r["control"]["agreed_with_w_fired"] == {"molmo": 0, "text": 0, "view": 0}
    pa, pt = r["per_prompt"]["alphabet soup"], r["per_prompt"]["tomato sauce"]
    assert pa["n"] == 5 and pa["resolved"]["point"] == 1.0 and abs(pa["precision"]["point"] - 4 / 5) < 1e-9 and pt["n"] == 2 and pt["resolved"]["point"] == 0.5 and pt["precision"]["point"] == 0.0


def test_control_wrong_confirmed_is_over_all_wrong_controls():
    from cap_pilot.observe_stats import resolution_table
    c_own, c_ts = [0.0, 0.0], [0.10, 0.0]
    cand_ts = [{"center": c_ts + [0.45], "source": "agentview:chosen_estimate", "landing": "tomato_sauce_1"}]
    two = cand_ts + [{"center": c_own + [0.45], "source": "agentview:text_top_estimate", "landing": "alphabet_soup_1"}]
    rows = [_row("C1", "alphabet_soup_1", "alphabet soup", c_ts, False, False, False, "control", cand_ts, [_view("A-S", c_ts)]),             # the view agrees with the wrong home estimate: confirmed
            _row("C2", "alphabet_soup_1", "alphabet soup", c_ts, False, False, False, "control", two, [_view("A-S", c_own)]),              # the view agrees with the text's top instance: corrected
            _row("C3", "alphabet_soup_1", "alphabet soup", c_ts, False, False, False, "control", cand_ts, [_view("A-S", [0.5, 0.5])])]    # the view agrees with nothing: unresolved, not confirmed
    r = resolution_table(rows)
    assert r["control"]["n"] == 3 and abs(r["control"]["resolved"]["point"] - 2 / 3) < 1e-9
    cw = r["control_wrong_confirmed"]
    assert cw["n"] == 3 and abs(cw["point"] - 1 / 3) < 1e-9                       # the unresolved wrong control is in the denominator (the resolved-only share would be 1 / 2)
    assert r["control_own_kept"]["point"] is None and r["control_own_kept"]["n"] == 0


def test_reachability_per_view_columns():
    from cap_pilot.observe_stats import views_frame, reachability_table
    pv = reachability_table(views_frame(_rows()))["per_view"]
    a = pv["A-S"]
    assert a["n"] == 9 and a["free_est_rate"]["n"] == 9 and abs(a["free_est_rate"]["point"] - 8 / 9) < 1e-9                    # P4's A-S is IK-reachable but blocked in the planning state
    assert a["agrees_when_available"]["n"] == 8 and abs(a["agrees_when_available"]["point"] - 6 / 8) < 1e-9                    # P6 and P9 agree with no candidate
    assert a["own_when_available"]["n"] == 8 and abs(a["own_when_available"]["point"] - 5 / 8) < 1e-9 and a["own_when_available"]["ci"][0] <= 5 / 8 <= a["own_when_available"]["ci"][1]
    c = pv["A-C"]                                    # P6's A-C has no estimate: it agrees with nothing (and is in the denominator), and has no body to be own (not in that denominator)
    assert c["agrees_when_available"]["n"] == 6 and c["agrees_when_available"]["point"] == 0.0 and c["own_when_available"]["n"] == 5 and c["own_when_available"]["point"] == 0.0
    s = pv["S180"]
    assert s["agrees_when_available"]["n"] == 4 and abs(s["agrees_when_available"]["point"] - 1 / 4) < 1e-9 and s["colliding_pairs_true"] == {}      # P4's S180 sits on the tomato sauce candidate
    # a record without an IK solution is in n and in available, but not in the denominator of free_est_rate
    cand = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]
    no_ik = _row("P15", "alphabet_soup_1", "alphabet soup", [0.0, 0.0], False, False, False, "control", cand, [_view("A-S", [0.0, 0.0], available=False, ik_ok=False)])
    a = reachability_table(views_frame(_rows() + [no_ik]))["per_view"]["A-S"]
    assert a["n"] == 10 and abs(a["ik_ok"] - 9 / 10) < 1e-9 and abs(a["available"]["point"] - 8 / 10) < 1e-9 and a["free_est_rate"]["n"] == 9 and abs(a["free_est_rate"]["point"] - 8 / 9) < 1e-9


def test_colliding_pairs_are_counted_per_record_and_cut_at_five():
    from cap_pilot.observe_stats import views_frame, reachability_table
    c_own = [0.0, 0.0]
    cand = [{"center": c_own + [0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]

    def row(p, pairs, **kw):
        return _row(p, "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", cand, [_view("A-S", c_own, free_true=False, pairs_true=pairs, **kw)])
    rows = [row("K1", [["robot0_link7", "ketchup_1", 0.004], ["ketchup_1", "robot0_link7", 0.002], ["ketchup_1", "gripper0_finger1", 0.002]]),     # the same pair twice in one record counts once
            row("K2", [["ketchup_1", "robot0_link7", 0.003]]),
            row("K3", [["milk_1", "robot0_link5", 0.001], ["milk_1", "robot0_link6", 0.001], ["orange_juice_1", "robot0_link5", 0.001], ["orange_juice_1", "robot0_link6", 0.001]]),
            row("K4", [["robot0_link4", "a_blocked_body", 0.001]], available=False),                                                               # not available: not an available-and-colliding record (would sort first)
            row("K5", [["robot0_link2", "balloon_1", 0.001]])]                                                                                     # sorts before every other pair by name, arrives last
    pv = reachability_table(views_frame(rows))["per_view"]["A-S"]
    assert list(pv["colliding_pairs_true"].items()) == [("ketchup_1|robot0_link7", 2), ("balloon_1|robot0_link2", 1), ("gripper0_finger1|ketchup_1", 1), ("milk_1|robot0_link5", 1),
                                                         ("milk_1|robot0_link6", 1)]           # most frequent first, ties by name (not by arrival), the rest cut at five
    assert pv["collides_in_truth_given_available"]["n"] == 4 and pv["collides_in_truth_given_available"]["point"] == 1.0


def test_value_of_availability_pools_the_doubts_only_and_reports_their_number():
    from cap_pilot.observe_stats import value_of_availability
    v = value_of_availability(_rows())
    assert v["n_doubts_by_band"] == {"near": 7} and v["n_doubts_by_crowding"] == {"0": 7}                  # P1-P7; the controls P8 and P9 are not pooled
    assert abs(v["unavailable_share_by_band_doubt_weighted"]["near"] - 1 / 21) < 1e-9                       # only P4 has an unavailable record (A-S, 1 of its 3): (1/3) / 7 doubts
    v = value_of_availability(_pass_rows())
    assert v["n_doubts_by_band"] == {"blocked": 2, "near": 2, "tight": 3} and v["n_doubts_by_crowding"] == {"0": 7}
    sh = v["unavailable_share_by_band_doubt_weighted"]
    assert sh["tight"] == 0.0 and sh["blocked"] == 0.0 and abs(sh["near"] - 3 / 7) < 1e-9                    # L6 has 6 of its 7 records unavailable, L7 none: (6/7 + 0) / 2
    assert abs(v["unavailable_share_by_crowding_doubt_weighted"]["0"] - 6 / 49) < 1e-9
    assert (v["n_bad"], v["hypothetical_resolves"], v["hypothetical_resolves_rightly"]) == (1, 1, 1)         # L6: its unavailable A-S2 would have confirmed A-S, rightly


def test_cost_projection_and_record_count():
    from cap_pilot.observe_stats import report
    c = report({"scene2": _rows()})["scene2"]["cost"]
    assert "views_per_observed_object" not in c and abs(c["records_per_observed_object"] - 19 / 9) < 1e-9          # 19 records over 9 observed objects
    assert abs(c["views_used_mean"] - 7 / 6) < 1e-9 and c["molmo_wall_mean_s"] == 2.0 and abs(c["molmo_latency_mean_s"] - 1.2) < 1e-9
    assert c["render_reach_allowance_s"] == 0.5 and abs(c["observation_time_s_per_resolved_doubt"] - 7 / 6 * (2.0 + 0.5)) < 1e-9
    import copy, json
    old = copy.deepcopy(_rows())                                                                                   # records without molmo.wall_s: no wall time, no projection, no NaN
    for r in old:
        for v in (r["observe"] or {}).get("views", []):
            del v["cam"]["molmo"]["wall_s"]
    c2 = report({"scene2": old})["scene2"]["cost"]
    assert c2["molmo_wall_mean_s"] is None and c2["observation_time_s_per_resolved_doubt"] is None and abs(c2["views_used_mean"] - 7 / 6) < 1e-9
    json.dumps(c2, allow_nan=False)
    none = report({"scene2": [r for r in _rows() if r["observe"] is None]})["scene2"]["cost"]                    # nothing observed: None, never NaN
    assert none["records_per_observed_object"] is None and none["views_used_mean"] is None and none["molmo_wall_mean_s"] is None
    assert none["observation_time_s_per_resolved_doubt"] is None and none["molmo_none_rate_per_view"] == {}


def test_markdown_carries_the_new_tables_and_labels():
    from cap_pilot.observe_stats import report, render_markdown
    md = render_markdown(report({"scene1": _pass_rows(), "scene2": _pass_rows()}))
    for needle in ("observed as triggered", "fired the primary trigger", "home estimate by condition", "wrong home estimates confirmed by agreement", "variant adoption tolerance 2cm",
                   "variant adoption tolerance 4cm", "| doubts by prompt (primary order) |", "agrees with a candidate when available", "agreed with, W fired",
                   "Projection (not a measurement)", "doubt-weighted"):
        assert needle in md, needle
    assert "arbitration" not in md


def _run_driver(monkeypatch, args):
    import os, runpy, sys
    ns = runpy.run_path(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "analyze_observe.py"))
    monkeypatch.setattr(sys, "argv", ["analyze_observe.py"] + list(args))
    ns["main"]()


def test_driver_stops_on_a_scene_without_usable_rows(tmp_path, monkeypatch):
    import json
    empty, invalid, missing = tmp_path / "empty", tmp_path / "invalid", tmp_path / "missing"
    for d in (empty, invalid, missing):
        d.mkdir()
    (empty / "observe.jsonl").write_text("")
    (invalid / "observe.jsonl").write_text(json.dumps({"layout_id": "x", "invalid": True, "message": "m"}) + "\n")
    for d, msg in ((empty, "no usable rows in"), (invalid, "no usable rows in"), (missing, "missing")):
        with pytest.raises(SystemExit) as e:
            _run_driver(monkeypatch, ["--scene2", str(d), "--out", str(tmp_path / "rep")])
        assert str(e.value) == f"{msg} {d / 'observe.jsonl'}"
    assert not (tmp_path / "rep.json").exists() and not (tmp_path / "rep.md").exists()


def test_driver_writes_the_json_and_the_markdown(tmp_path, monkeypatch, capsys):
    import json
    for s in ("s1", "s2"):
        (tmp_path / s).mkdir()
        (tmp_path / s / "observe.jsonl").write_text("".join(json.dumps(r) + "\n" for r in _pass_rows()))
    _run_driver(monkeypatch, ["--scene1", str(tmp_path / "s1"), "--scene2", str(tmp_path / "s2"), "--out", str(tmp_path / "rep")])
    rep, md = json.loads((tmp_path / "rep.json").read_text()), (tmp_path / "rep.md").read_text()
    assert {k: v["holds"] for k, v in rep["verdicts"].items()} == {k: True for k in CLAUSES} and "## Verdicts" in md
    assert capsys.readouterr().out == md + "\n"


def test_agrees_is_the_adoption_rules_test():
    from cap_pilot.observe import AGREE_M
    from cap_pilot.observe_stats import views_frame
    cand = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]
    rows = [_row(f"A{i}", "alphabet_soup_1", "alphabet soup", [0.0, 0.0], False, False, False, "control", cand, [_view("A-S", [d, 0.0])]) for i, d in enumerate((0.0, AGREE_M, AGREE_M + 0.001))]
    assert views_frame(rows)["agrees"].tolist() == [True, True, False]                                    # within AGREE_M, inclusive
    assert [r["observe"]["adoption"]["resolved"] for r in rows] == [True, True, False]                   # the same decision as the rule that adopts


def test_control_own_kept_counts_an_unresolved_control_as_kept():
    from cap_pilot.observe_stats import resolution_table
    c_own = [0.0, 0.0]
    cand = [{"center": c_own + [0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]

    def ctrl(p, views):
        return _row(p, "alphabet_soup_1", "alphabet soup", c_own, False, False, False, "control", cand, views)
    rows = [ctrl("O1", [_view("A-S", c_own)]),                                         # agrees with the home estimate: resolved on the own body, kept
            ctrl("O2", [_view("A-S", [0.5, 0.5])]),                                    # agrees with nothing: unresolved, the home estimate stands, kept
            ctrl("O3", [_view("A-S", [0.5, 0.5]), _view("A-C", [0.5, 0.5])])]          # two views agree on the basket: resolved elsewhere, disturbed
    r = resolution_table(rows)
    assert r["control_own_kept"]["n"] == 3 and abs(r["control_own_kept"]["point"] - 2 / 3) < 1e-9
    assert abs(r["control"]["resolved"]["point"] - 2 / 3) < 1e-9 and r["control_wrong_confirmed"]["n"] == 0       # no wrong control in this sample


def test_markdown_cells_show_the_right_numbers():
    import copy
    from cap_pilot.observe_stats import report, render_markdown
    rows = copy.deepcopy(_rows())
    {r["parent_id"]: r for r in rows}["P5"]["conditions"]["T"]["landing"] = "tomato_sauce_1"             # T puts one more working object on its own body than H
    cand = [{"center": [0.0, 0.0, 0.45], "source": "agentview:chosen_estimate", "landing": "alphabet_soup_1"}]
    rows.append(_row("P15", "alphabet_soup_1", "alphabet soup", [0.0, 0.0], False, False, False, "control", cand, [_view("A-S", [0.0, 0.0], available=False, ik_ok=False)]))     # A-S has no IK solution here
    md = render_markdown(report({"scene2": rows}))

    def cells(prefix):
        line = next(l for l in md.splitlines() if l.startswith(prefix))
        return [c.strip() for c in line.strip().strip("|").split("|")]
    assert "## scene2: 14 working objects, 7 fired the primary trigger, 7 observed as triggered, 3 observed as controls; home landings" in md
    assert cells("| H |")[1].startswith("0.500 [") and cells("| T |")[1].startswith("0.571 [") and cells("| T |")[2] == '{"own": 8, "lookalike": 5, "semantic": 1}'       # 7/14 and 8/14
    d = cells("| all doubts |")                                                                              # n | resolved | precision | first view | views used | adopting | agreed with | W fired
    assert d[1] == "7" and d[4].startswith("0.833 [") and d[5] == '{"1": 5, "2": 2}' and d[7] == '{"molmo": 3, "text": 3, "view": 0}' and d[8] == '{"molmo": 2, "text": 3, "view": 0}'
    p = cells("| alphabet soup |")                                                                            # the per-prompt table: n | resolved | precision
    assert p[1] == "5" and p[2].startswith("1.000 [") and p[3].startswith("0.800 [")
    a = cells("| A-S |")                                                                                      # n | IK ok | free vs planning | available | collides | own body | agrees
    assert a[1] == "10" and a[2] == "0.900" and a[3].startswith("0.889 [") and a[3].endswith("(n 9)") and a[4].startswith("0.800 [") and a[4].endswith("(n 10)")        # free vs planning is over the 9 IK-reachable, available over all 10
    assert a[6].startswith("0.625 [") and a[7].startswith("0.750 [") and a[7].endswith("(n 8)")
    assert "Projection (not a measurement): observation time per resolved doubt 2.9 s = mean views used 1.17 x (Molmo wall time per view 2.00 s + 0.5 s allowance for the render pair and the reachability check)" in md
