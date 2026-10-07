import json
import numpy as np
import pytest


def _row(scene, lay, k, obj, target, conds, truth=None, cams=None):
    return {"scene": scene, "layout_id": f"{lay}A", "parent_id": lay, "k": k, "target": target, "obj": obj, "prompt": obj.replace("_1", "").replace("_", " "),
            "truth_xy": truth or {}, "cams": cams or {}, "conditions": conds}


def _cond(landing, err=0.005, failed=False, bias_d=None, k_true=None):
    return {"failed": failed, "reason": "no_mask" if failed else "", "center": None if failed else [0.0, 0.0, 0.45], "extent": None, "n_points": 0 if failed else 500,
            "merge_mode": "union", "scores": {}, "mask_px": {}, "grounding": {}, "err_xy": None if failed else [err, 0.0], "err_norm": None if failed else err,
            "landing": landing, "bias_d": bias_d, "k_true": k_true, "shape": None if k_true is None else {"D": 0.06}}


def _rows():
    rows = []
    for i in range(6):                                                   # scene 1: 6 states, cheese right everywhere; soup wrong in T for 4 states, in P_whole for 1
        rows.append(_row("scene1", f"L{i:03d}", 0, "cream_cheese_1", "cream_cheese_1", {"T": _cond("cream_cheese_1", 0.001, bias_d=0.001), "P_whole": _cond("cream_cheese_1", 0.0012, bias_d=0.0012)}))
        t_land = "tomato_sauce_1" if i < 4 else "alphabet_soup_1"; p_land = "tomato_sauce_1" if i < 1 else "alphabet_soup_1"
        rows.append(_row("scene1", f"L{i:03d}", 0, "alphabet_soup_1", "cream_cheese_1",
                         {"T": _cond(t_land, 0.013, bias_d=0.012, k_true=0.2), "P_whole": _cond(p_land, 0.0125, bias_d=0.011, k_true=0.18)},
                         cams={"agentview": {"point_in_text_mask_1x": (t_land == "alphabet_soup_1")}}))
        rows.append(_row("scene1", f"L{i:03d}", 0, "tomato_sauce_1", "cream_cheese_1",
                         {"T": _cond("tomato_sauce_1", 0.013, bias_d=0.012), "P_whole": _cond("<nowhere>", 0.05) if i == 5 else _cond("tomato_sauce_1", 0.0125, bias_d=0.011)}))
    rows[-1]["conditions"]["P_strict"] = _cond("<none>", failed=True)
    return rows


def test_to_frame_and_rates():
    from cap_pilot.grounding_stats import to_frame, rate, rates_table
    df = to_frame(_rows())
    assert set(df["cond"]) == {"T", "P_whole", "P_strict"} and len(df[df["cond"] == "T"]) == 18
    soup_T = df[(df["obj"] == "alphabet_soup_1") & (df["cond"] == "T")]
    assert soup_T["wrong_body"].sum() == 4 and soup_T["gross"].sum() == 0
    r = rate(soup_T, "wrong_body")
    assert abs(r["point"] - 4 / 6) < 1e-9 and r["n"] == 6 and r["ci"][0] <= r["point"] <= r["ci"][1]
    tab = rates_table(df)
    assert abs(tab["scene1"]["alphabet_soup_1"]["P_whole"]["wrong_body"]["point"] - 1 / 6) < 1e-9
    assert abs(tab["scene1"]["tomato_sauce_1"]["P_whole"]["nowhere"]["point"] - 1 / 6) < 1e-9 and tab["scene1"]["tomato_sauce_1"]["P_whole"]["gross"]["point"] > 0
    assert tab["scene1"]["tomato_sauce_1"]["P_strict"]["failed"]["point"] == 1.0 and tab["scene1"]["tomato_sauce_1"]["P_strict"]["n"] == 1
    assert tab["scene1"]["cream_cheese_1"]["T"]["median_err"] == pytest.approx(0.001) and tab["scene1"]["alphabet_soup_1"]["T"]["bias_d_median"] == pytest.approx(0.012)
    # a never-wrong prompt: rate 0 with a defined CI
    cheese = df[(df["obj"] == "cream_cheese_1") & (df["cond"] == "T")]
    r0 = rate(cheese, "wrong_body"); assert r0["point"] == 0.0 and r0["ci"] == [0.0, 0.0]


def test_paired_diff_confusion_duplicates():
    from cap_pilot.grounding_stats import to_frame, paired_diff, confusion, duplicate_claims
    df = to_frame(_rows())
    d = paired_diff(df, "T", "P_whole", "wrong_body", scene="scene1", obj="alphabet_soup_1")
    assert abs(d["point"] - (-3 / 6)) < 1e-9 and d["n"] == 6
    assert paired_diff(df, "T", "P_strict", "wrong_body", scene="scene1", obj="alphabet_soup_1")["point"] is None
    c = confusion(df, "scene1", "T")
    assert c["alphabet_soup_1"] == {"tomato_sauce_1": 4, "alphabet_soup_1": 2} and c["cream_cheese_1"] == {"cream_cheese_1": 6}
    dup = duplicate_claims(df, "scene1", "T")
    assert dup["n_states"] == 6 and abs(dup["rate"] - 4 / 6) < 1e-9             # soup on the tomato can while tomato sauce is on it too
    assert abs(duplicate_claims(df, "scene1", "P_whole")["rate"] - 1 / 6) < 1e-9


def test_detector_and_truth_k():
    from cap_pilot.grounding_stats import to_frame, detector, truth_k_by_object
    rows = _rows()
    det = detector(rows)
    assert det["n"] == 6 and det["n_wrong"] == 4 and det["auc_outside"] == 1.0    # outside the mask exactly when T was wrong
    for r in rows:
        if r["obj"] == "alphabet_soup_1":
            r["cams"]["agentview"]["point_in_text_mask_1x"] = True
    assert detector(rows)["auc_outside"] == 0.5
    for r in rows:
        if r["obj"] == "alphabet_soup_1":
            r["conditions"]["T"]["landing"] = "alphabet_soup_1"
    assert detector(rows)["auc_outside"] is None                                     # one class only
    tk = truth_k_by_object(to_frame(_rows()), "T")
    assert tk["alphabet_soup_1"]["k_median"] == pytest.approx(0.2) and tk["alphabet_soup_1"]["n"] == 6 and "cream_cheese_1" not in tk


def test_attribute_calls_and_projection(tmp_path):
    from cap_pilot.grounding_stats import attribute_calls, projection
    per = [{"tag": "L-0-est0", "layout_id": "L", "k": 0, "estimates": {"a": {"center": [0.0, 0.0, 0.4]}, "b": {"center": [0.2, 0.0, 0.4]}}},
           {"tag": "L-0-prep_o1-1", "layout_id": "L", "k": 0, "estimates": {"a": {"center": [0.0, 0.0, 0.4]}, "b": {"center": [0.0, 0.0, 0.4]}}}]
    calls = [{"call_id": "L-0-direct-0", "layout_id": "L", "k": 0, "plan": "direct", "call_index": 0, "obj": "a", "success": True, "failure_stage": None,
              "pre_poses": {"a": [[0.0, 0.0, 0.4], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.4], [1, 0, 0, 0]]}},
             {"call_id": "L-0-prep_o1-0", "layout_id": "L", "k": 0, "plan": "prep_o1", "call_index": 0, "obj": "b", "success": False, "failure_stage": "lift",
              "pre_poses": {"a": [[0.0, 0.0, 0.4], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.4], [1, 0, 0, 0]]}},
             {"call_id": "L-0-prep_o1-1", "layout_id": "L", "k": 0, "plan": "prep_o1", "call_index": 1, "obj": "a", "success": False, "failure_stage": "grasp_plan",
              "pre_poses": {"a": [[0.0, 0.0, 0.4], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.4], [1, 0, 0, 0]]}}]
    (tmp_path / "perception.jsonl").write_text("\n".join(json.dumps(p) for p in per) + "\n")
    (tmp_path / "calls.jsonl").write_text("\n".join(json.dumps(c) for c in calls) + "\n")
    att = attribute_calls(str(tmp_path))
    # all three targets were estimated on their own body (c3 plans on the re-estimate tagged with its call id, where b sits on a: a neighbour error)
    assert att == {"n_calls": 3, "n_fail": 2, "fail_target_wrong": 0, "fail_nb_wrong": 1, "fail_all_right": 1, "success": pytest.approx(1 / 3), "success_target_ok": pytest.approx(1 / 3),
                   "n_unmatched": 0}
    lost = {**calls[2], "call_id": "L-0-prep_o2-1", "plan": "prep_o2", "obj": "b"}         # a failed later call whose re-estimate was never logged
    (tmp_path / "calls.jsonl").write_text("".join(json.dumps(c) + "\n" for c in calls + [lost]))
    assert attribute_calls(str(tmp_path)) == {**att, "n_unmatched": 1}                       # counted as unmatched, and in none of the other counts
    (tmp_path / "perception.jsonl").unlink()                                                  # no perception record at all: nothing attributed, which is not "all right"
    assert attribute_calls(str(tmp_path)) == {"n_calls": 0, "n_fail": 0, "fail_target_wrong": 0, "fail_nb_wrong": 0, "fail_all_right": 0, "success": None,
                                              "success_target_ok": None, "n_unmatched": 4}
    att2 = {"n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9}
    assert projection(att2, r_text=0.5, r_cond=0.25) == pytest.approx(0.6 + 0.30 * 0.5 * 0.9)
    assert projection(att2, r_text=0.0, r_cond=0.0) == pytest.approx(0.6)
    assert projection({**att2, "n_unmatched": 12}, r_text=0.5, r_cond=0.25) == projection(att2, r_text=0.5, r_cond=0.25)      # the new key is not an input


@pytest.mark.usefixtures("scene1_only")
def test_report_verdicts_and_markdown():
    from cap_pilot.grounding_stats import report, verdicts, render_markdown
    rows = _rows()
    rep = report({"scene1": rows}, attributions={"o_binned_s0": {"scene": "scene1", "n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9}})
    v = verdicts(rep)
    # C-1 on P_whole: alphabet soup 1/6 <= half of 4/6 (yes); tomato sauce T 0 and P_whole 0 wrong-body (yes); overall 1/18 <= 10% (yes)
    assert v["C-1"]["holds"] is True
    # C-2: cheese 0 <= 0 + 0.02; scene-pooled non-gross median error 0.0125 against T's 0.013 (within 1 mm); bias within 2 mm per object
    assert v["C-2"]["holds"] is True and v["C-3"]["auc"] == 1.0 and v["C-3"]["holds"] is True
    rows[0]["conditions"]["P_whole"]["landing"] = "alphabet_soup_1"                # the cheese estimate now lands on the can in P_whole
    v2 = verdicts(report({"scene1": rows}, attributions={}))
    assert v2["C-2"]["holds"] is False
    md = render_markdown(rep)
    assert "P_whole" in md and "alphabet_soup_1" in md and "C-1" in md and "projection" in md.lower()
    # the zero-T-wrong case: a condition with wrong-body > 0 where T has 0 fails the half-of-T test
    rows3 = _rows()
    for r in rows3:
        if r["obj"] == "tomato_sauce_1":
            r["conditions"]["P_whole"]["landing"] = "alphabet_soup_1"
    assert verdicts(report({"scene1": rows3}, attributions={}))["C-1"]["holds"] is False


# ---- added in Task 4 (not in the brief): the loader and each verdict rule on its own (mutation checks showed the brief's five tests leave those clauses unprotected),
# ---- then the pre-review rulings: C-2 error pooled per scene, verdicts for any condition, fail-closed verdicts, a report that survives a missing condition, the failed rate in the tables

@pytest.fixture
def scene1_only(monkeypatch):
    """The fixtures hold scene 1 only: restrict the verdicts' prompt lists to it, so that a clause is the only thing that can make a verdict False
    (the missing-scene rule has its own test)."""
    import cap_pilot.grounding_stats as gs
    monkeypatch.setattr(gs, "CONFUSABLE", {"scene1": gs.CONFUSABLE["scene1"]})
    monkeypatch.setattr(gs, "CLEAN", {"scene1": gs.CLEAN["scene1"]})


def _set(rows, obj, cond, **fields):
    for r in rows:
        if r["obj"] == obj:
            r["conditions"][cond].update(fields)


def _full_rows():
    """Every prompt of both scenes in 4 states: T lands on a decoy body in the first two states of each confusable prompt, P_whole always on its own body;
    the clean prompts are right under both, with the same geometry."""
    from cap_pilot.grounding_stats import CONFUSABLE, CLEAN
    rows = []
    for scene in ("scene1", "scene2"):
        for i in range(4):
            for obj in list(CONFUSABLE[scene]) + list(CLEAN[scene]):
                t_land = "decoy_1" if obj in CONFUSABLE[scene] and i < 2 else obj
                rows.append(_row(scene, f"{scene}-L{i}", 0, obj, obj, {"T": _cond(t_land, 0.013, bias_d=0.012), "P_whole": _cond(obj, 0.0125, bias_d=0.011)},
                                 cams={"agentview": {"point_in_text_mask_1x": t_land == obj}}))
    return rows


def _by_scene(rows):
    return {s: [r for r in rows if r["scene"] == s] for s in ("scene1", "scene2")}


def test_load_rows_skips_invalid_states(tmp_path):
    from cap_pilot.grounding_stats import load_rows, to_frame
    bad = {"layout_id": "L9A", "parent_id": "L9", "k": 0, "scene": "scene1", "invalid": True, "message": "objects overlap"}      # what measure_grounding.py writes for a state that fails its layout check
    path = tmp_path / "grounding.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in (_rows()[0], bad, _rows()[1])) + "\n")
    rows = load_rows(str(path))
    assert [r["obj"] for r in rows] == ["cream_cheese_1", "alphabet_soup_1"] and set(to_frame(rows)["layout_id"]) == {"L000A"}


@pytest.mark.usefixtures("scene1_only")
def test_verdict_clauses_fail_independently():
    from cap_pilot.grounding_stats import report, verdicts
    V = lambda rows: verdicts(report({"scene1": rows}, attributions={}))
    rows = _rows()                                                                   # C-1, half of T: soup wrong in 3/6 states of P_whole against 4/6 of T
    for r in [r for r in rows if r["obj"] == "alphabet_soup_1"][:3]:
        r["conditions"]["P_whole"]["landing"] = "tomato_sauce_1"
    assert V(rows)["C-1"]["detail"]["scene1/alphabet_soup_1"]["ok"] is False
    rows = _rows()                                                                   # C-1, T never wrong on tomato sauce: one wrong-body estimate there fails the prompt, yet the scene stays at 1/18 overall
    _set(rows, "alphabet_soup_1", "P_whole", landing="alphabet_soup_1")
    [r for r in rows if r["obj"] == "tomato_sauce_1"][0]["conditions"]["P_whole"]["landing"] = "alphabet_soup_1"
    c1 = V(rows)["C-1"]
    assert c1["detail"]["scene1/tomato_sauce_1"]["ok"] is False and c1["detail"]["scene1/all"]["ok"] is True and c1["holds"] is False
    rows = _rows()                                                                   # C-1, over all estimates: soup within half of T (2/6 against 6/6) but 2 of 18 estimates (11%) on the wrong body
    _set(rows, "alphabet_soup_1", "T", landing="tomato_sauce_1")
    for i, r in enumerate([r for r in rows if r["obj"] == "alphabet_soup_1"]):
        r["conditions"]["P_whole"]["landing"] = "tomato_sauce_1" if i < 2 else "alphabet_soup_1"
    c1 = V(rows)["C-1"]
    assert c1["detail"]["scene1/alphabet_soup_1"]["ok"] is True and c1["detail"]["scene1/all"]["ok"] is False and c1["holds"] is False
    rows = _rows()                                                                   # C-2, median error pooled over the scene (the pre-declaration's "per scene"): T's soup and tomato estimates 2.5 mm tighter than P_whole's
    _set(rows, "alphabet_soup_1", "T", err_norm=0.010); _set(rows, "tomato_sauce_1", "T", err_norm=0.010)
    c2 = V(rows)["C-2"]
    assert c2["detail"]["scene1/median_err"]["ok"] is False and c2["holds"] is False
    rows = _rows()                                                                   # ... and not per object: the clean prompt alone 2.5 mm off moves 6 of the scene's 17 estimates, not their median
    _set(rows, "cream_cheese_1", "P_whole", err_norm=0.0035)
    c2 = V(rows)["C-2"]
    assert c2["detail"]["scene1/median_err"]["ok"] is True and c2["holds"] is True
    rows = _rows()                                                                   # exactly 1 mm apart is within 1 mm whatever the rounding (abs(0.011 - 0.012) is 1.0000000000000009 mm in floating point)
    for r in rows:
        r["conditions"]["T"]["err_norm"] = 0.012
        if r["conditions"]["P_whole"]["err_norm"] < 0.03:
            r["conditions"]["P_whole"]["err_norm"] = 0.011
    assert V(rows)["C-2"]["detail"]["scene1/median_err"]["ok"] is True
    rows = _rows()                                                                   # C-2, bias along the camera, per object: the soup 4 mm above T's
    _set(rows, "alphabet_soup_1", "P_whole", bias_d=0.016)
    c2 = V(rows)["C-2"]
    assert c2["detail"]["scene1/alphabet_soup_1/bias"]["ok"] is False and c2["holds"] is False


def _in_scene(rows, scene, at_chance=False):
    for r in rows:
        r["scene"] = scene
        if at_chance and r["obj"] == "alphabet_soup_1":
            r["cams"]["agentview"]["point_in_text_mask_1x"] = True                  # the point is inside T's mask whether or not T was right: a detector at chance
    return rows


def test_c3_bar_and_weakest_scene():
    from cap_pilot.grounding_stats import report, verdicts
    v = verdicts(report({"scene1": _in_scene(_rows(), "scene1", at_chance=True), "scene2": _in_scene(_rows(), "scene2")}, attributions={}))["C-3"]
    assert v == {"auc": 0.5, "holds": False, "detail": {"scene1": {"auc": 0.5, "ok": False}, "scene2": {"auc": 1.0, "ok": True}}}
    rep = report({"scene1": _rows(), "scene2": _in_scene(_rows(), "scene2", at_chance=True)}, attributions={})     # scene 1 alone would pass (AUC 1.0): every scene must clear the bar
    assert rep["detector"]["scene1"]["auc_outside"] == 1.0
    assert verdicts(rep)["C-3"] == {"auc": 0.5, "holds": False, "detail": {"scene1": {"auc": 1.0, "ok": True}, "scene2": {"auc": 0.5, "ok": False}}}


@pytest.mark.usefixtures("scene1_only")
def test_verdicts_for_an_exploratory_condition():
    from cap_pilot.grounding_stats import report, verdicts, render_markdown, PRIMARY
    rows = _rows()
    for r in rows:                                                                   # P: as P_whole, except that the soup lands on the tomato can in 3 of 6 states (T: 4 of 6, half of which is 1/3) ...
        r["conditions"]["P"] = dict(r["conditions"]["P_whole"])
    for r in [r for r in rows if r["obj"] == "alphabet_soup_1"][:3]:
        r["conditions"]["P"]["landing"] = "tomato_sauce_1"
    for r in rows:                                                                   # ... the soup's bias along the camera is 4 mm above T's, and the soup and tomato estimates 3.5 mm above T's
        c = r["conditions"]["P"]
        if r["obj"] == "alphabet_soup_1":
            c["bias_d"] = 0.016
        if r["obj"] != "cream_cheese_1" and c["err_norm"] < 0.03:
            c["err_norm"] = 0.0165
    rep = report({"scene1": rows}, attributions={})
    assert verdicts(rep)["C-1"]["holds"] is True and verdicts(rep)["C-2"]["holds"] is True and verdicts(rep, PRIMARY) == verdicts(rep)      # the primary is the default, and fine
    v = verdicts(rep, "P")
    assert v["C-1"]["holds"] is False and v["C-1"]["detail"]["scene1/alphabet_soup_1"] == {"T": pytest.approx(4 / 6), "P": pytest.approx(0.5), "ok": False}
    assert v["C-1"]["detail"]["scene1/all"] == {"wrong_body": pytest.approx(3 / 18), "ok": False}                                         # the scene's overall rate is P's, not the primary's
    assert v["C-2"]["holds"] is False and v["C-2"]["detail"]["scene1/median_err"]["ok"] is False and v["C-2"]["detail"]["scene1/alphabet_soup_1/bias"]["ok"] is False
    rep["verdicts_exploratory"] = {c: verdicts(rep, c)["C-1"] for c in rep["conditions"] if c not in ("T", PRIMARY)}      # as scripts/analyze_grounding.py does
    md = render_markdown(rep)
    assert "- C-1: True" in md and "- C-1 [P] (exploratory): False" in md and "- C-1 [P_strict] (exploratory): False" in md


def test_a_missing_scene_fails_closed():
    from cap_pilot.grounding_stats import report, verdicts, render_markdown
    rep = report({"scene1": _rows()}, attributions={})
    v = verdicts(rep)                                                                # the real prompt lists name scene 2, which this report lacks
    for k in ("C-1", "C-2", "C-3"):
        assert v[k]["holds"] is False and v[k]["detail"]["scene2/missing"] == {"ok": False}
    assert v["C-1"]["detail"]["scene1/alphabet_soup_1"]["ok"] is True and v["C-2"]["detail"]["scene1/cream_cheese_1/wrong_body"]["ok"] is True      # scene 1 itself is not what fails
    assert v["C-3"] == {"auc": None, "holds": False, "detail": {"scene1": {"auc": 1.0, "ok": True}, "scene2/missing": {"ok": False}}}               # scene 1's AUC alone clears the bar
    c3_line = next(l for l in render_markdown(rep).splitlines() if l.startswith("- C-3:"))
    assert c3_line.startswith("- C-3: False auc=-") and "scene2/missing" in c3_line
    v = verdicts(report({"scene1": _rows(), "scene2": []}, attributions={}))
    assert v["C-1"]["detail"]["scene2/missing"] == {"ok": False}                    # a scene without rows is missing too ...
    assert v["C-3"]["holds"] is False and v["C-3"]["detail"]["scene2"] == {"auc": None, "ok": False}      # ... and has no AUC
    one_class = _in_scene(_rows(), "scene2")
    for r in one_class:
        if r["obj"] == "alphabet_soup_1":
            r["conditions"]["T"]["landing"] = "alphabet_soup_1"                     # T never wrong in scene 2: the detector has one class, no AUC
    v = verdicts(report({"scene1": _rows(), "scene2": one_class}, attributions={}))["C-3"]
    assert v == {"auc": None, "holds": False, "detail": {"scene1": {"auc": 1.0, "ok": True}, "scene2": {"auc": None, "ok": False}}}


@pytest.mark.usefixtures("scene1_only")
def test_a_clause_without_values_fails_closed():
    from cap_pilot.grounding_stats import report, verdicts
    V = lambda rows: verdicts(report({"scene1": rows}, attributions={}))
    assert V(_rows())["C-2"]["holds"] is True
    rows = _rows()                                                                   # P_whole has no non-gross estimate of the soup (all 5 cm off, on no body): its bias clause has nothing to compare
    _set(rows, "alphabet_soup_1", "P_whole", err_norm=0.05, landing="<nowhere>")
    assert V(rows)["C-2"]["detail"]["scene1/alphabet_soup_1/bias"] == {"T": pytest.approx(0.012), "P_whole": None, "ok": False}
    rows = _rows()                                                                   # no non-gross estimate anywhere in the scene under P_whole: the scene's median-error clause fails
    for r in rows:
        r["conditions"]["P_whole"].update(err_norm=0.05, landing="<nowhere>")
    assert V(rows)["C-2"]["detail"]["scene1/median_err"] == {"T": pytest.approx(0.013), "P_whole": None, "ok": False}
    rows = _rows()                                                                   # the same on T's side
    for r in rows:
        r["conditions"]["T"].update(err_norm=0.05)
    d = V(rows)["C-2"]["detail"]["scene1/median_err"]
    assert d["T"] is None and d["ok"] is False
    c1 = V([r for r in _rows() if r["obj"] != "alphabet_soup_1"])["C-1"]            # C-1: a prompt that does not occur in the report cannot pass
    assert c1["detail"]["scene1/alphabet_soup_1"] == {"T": None, "P_whole": None, "ok": False} and c1["holds"] is False


def test_verdicts_hold_on_a_complete_report():
    from cap_pilot.grounding_stats import report, verdicts
    rows = _full_rows()
    v = verdicts(report(_by_scene(rows), attributions={}))
    assert v["C-1"]["holds"] is True and v["C-2"]["holds"] is True      # every prompt of the pre-declared lists is present and right
    assert v["C-3"] == {"auc": 1.0, "holds": True, "detail": {"scene1": {"auc": 1.0, "ok": True}, "scene2": {"auc": 1.0, "ok": True}}}
    assert "scene2/butter_1" in v["C-1"]["detail"] and "scene2/milk_1/wrong_body" in v["C-2"]["detail"]
    for r in rows:                                                                   # butter on a wrong body under P_whole in 3 of 4 states of scene 2: that prompt fails, its neighbours do not
        if r["scene"] == "scene2" and r["obj"] == "butter_1" and not r["layout_id"].endswith("L3A"):
            r["conditions"]["P_whole"]["landing"] = "decoy_1"
    c1 = verdicts(report(_by_scene(rows), attributions={}))["C-1"]
    assert c1["holds"] is False and c1["detail"]["scene2/butter_1"]["ok"] is False and c1["detail"]["scene2/alphabet_soup_1"]["ok"] is True


def test_report_skips_a_condition_missing_from_a_scene():
    from cap_pilot.grounding_stats import report, render_markdown
    s1, s2 = _rows(), _rows()
    for r in s2:
        r["scene"] = "scene2"
    for r in s1:                                                                     # P2x exists in scene 1 only
        r["conditions"]["P2x"] = dict(r["conditions"]["P_whole"])
    att = {"n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9, "n_unmatched": 3}
    rep = report({"scene1": s1, "scene2": s2}, attributions={"a1": {"scene": "scene1", **att}, "a2": {"scene": "scene2", **att}})
    assert set(rep["projection"]["a1"]) == {"now", "P2x", "P_strict", "P_whole"} and set(rep["projection"]["a2"]) == {"now", "P_strict", "P_whole"}
    assert "P2x" in rep["pairs"]["scene1"]["alphabet_soup_1"] and "P2x" not in rep["pairs"]["scene2"]["alphabet_soup_1"] and rep["scene_wrong_rate"]["scene2"]["P2x"] is None
    soup = [l for l in render_markdown(rep).splitlines() if l.startswith("| alphabet_soup_1 |")]      # the cell of the missing condition is "-"
    assert soup[0].startswith("| alphabet_soup_1 | 0.17 (12.5) f0.00 |") and soup[1].startswith("| alphabet_soup_1 | - |")


def test_markdown_cell_has_the_failed_rate():
    from cap_pilot.grounding_stats import report, render_markdown
    md = render_markdown(report({"scene1": _rows()}, attributions={}))
    row = next(l for l in md.splitlines() if l.startswith("| tomato_sauce_1 |"))
    assert "0.00 (-) f1.00" in row and "0.00 (13.0) f0.00" in row                     # P_strict: its one estimate failed; T: never wrong, 13 mm, none failed


def test_loop_verdict_rules():
    from cap_pilot.grounding_stats import loop_verdict
    rep = {"paired_success": {"all": {"point": 0.12, "ci": [0.04, 0.20], "n": 400}},
           "attribution": {"text": {"n_calls": 400, "n_fail": 100, "fail_target_wrong": 60, "fail_nb_wrong": 20}, "point": {"n_calls": 400, "n_fail": 60, "fail_target_wrong": 15, "fail_nb_wrong": 9}}}
    v = loop_verdict(rep)
    assert v["ci_above_zero"] is True and v["share_text"] == pytest.approx(0.8) and v["share_point"] == pytest.approx(0.4) and v["share_halved"] is True and v["holds"] is True
    rep["paired_success"]["all"]["ci"] = [-0.01, 0.2]
    assert loop_verdict(rep)["holds"] is False
    rep["paired_success"]["all"]["ci"] = [0.01, 0.2]; rep["attribution"]["point"]["fail_target_wrong"] = 30
    assert loop_verdict(rep)["share_halved"] is False and loop_verdict(rep)["holds"] is False


def test_paired_success_all_calls():
    import pandas as pd
    from cap_pilot.grounding_stats import paired_success_all
    a = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4"], "parent_id": ["p", "p", "q", "q"], "success": [False, False, True, False], "obj": ["a", "b", "a", "b"]})
    b = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4"], "success": [True, False, True, True]})
    d = paired_success_all(a, b)
    assert d["point"] == pytest.approx(0.5) and d["n"] == 4 and d["success_a"] == 0.25 and d["success_b"] == 0.75
    per = paired_success_all(a, b, by_obj=True)
    assert per["a"]["point"] == pytest.approx(0.5) and per["b"]["point"] == pytest.approx(0.5)


# ---- added in Task 7 (not in the brief): the brief's two tests leave loop_report, render_loop_markdown, the call pairing and the verdict's bounds unprotected
# ---- (a swapped text/point run, one run read twice, a left or outer join, call-level clustering and ">= 0" for "above 0" all pass them)

def _loop_run(path, calls, perception, learning, plans=()):
    path.mkdir()
    for name, rows in (("calls.jsonl", calls), ("perception.jsonl", perception), ("learning.jsonl", learning), ("plans.jsonl", plans)):
        (path / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
    return str(path)


_TL = {"a": [[0.0, 0.0, 0.42], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.42], [1, 0, 0, 0]]}          # states L and M; their preparations move b to x = 0.5
_TL_AFTER = {"a": _TL["a"], "b": [[0.5, 0.0, 0.42], [1, 0, 0, 0]]}
_TM = {"a": [[0.0, 0.3, 0.42], [1, 0, 0, 0]], "b": [[0.2, 0.3, 0.42], [1, 0, 0, 0]]}
_TM_AFTER = {"a": _TM["a"], "b": [[0.5, 0.3, 0.42], [1, 0, 0, 0]]}


def _lcall(lay, parent, plan, ci, obj, success, pre):
    return {"call_id": f"{lay}-0-{plan}-{ci}", "layout_id": lay, "k": 0, "parent_id": parent, "plan": plan, "call_index": ci, "obj": obj,
            "success": success, "failure_stage": None if success else "grasp_exec", "pre_poses": pre}


def _lplan(lay, parent, plan, success):
    return {"layout_id": lay, "k": 0, "parent_id": parent, "plan": plan, "success": success}


def _lper(tag, lay, **est):
    """est: obj=(x, y, k_true, raw error along x) of one perception record."""
    return {"tag": tag, "layout_id": lay, "k": 0, "estimates": {o: {"center": [x, y, 0.42], "k_true": kt, "err_raw_xy": [err, 0.0]} for o, (x, y, kt, err) in est.items()}}


def _llearn(cid, ci, intended, residual):
    return {"call_id": cid, "layout_id": cid.split("-")[0], "k": 0, "call_index": ci, "intended_object": intended, "residual_u": residual}


def test_loop_report_pairs_the_two_runs_and_renders(tmp_path):
    from cap_pilot.grounding_stats import loop_report, loop_verdict, render_loop_markdown
    text = _loop_run(tmp_path / "o_text",
                     [_lcall("L", "P1", "direct", 0, "a", False, _TL), _lcall("L", "P1", "prep_o1", 0, "b", True, _TL), _lcall("L", "P1", "prep_o1", 1, "a", False, _TL_AFTER),
                      _lcall("M", "P2", "direct", 0, "a", True, _TM), _lcall("M", "P2", "prep_o1", 0, "b", False, _TM)],
                     [_lper("L-0-est0", "L", a=(0.012, 0.0, 0.20, 0.012), b=(0.2, 0.001, 0.010, 0.001)),
                      _lper("L-0-prep_o1-1", "L", a=(0.2, 0.0, 0.90, 0.2), b=(0.5, 0.001, 0.012, 0.001)),           # a on the table where b stood: the target off its body
                      _lper("M-0-est0", "M", a=(0.013, 0.3, 0.22, 0.013), b=(0.2, 0.3, 0.014, 0.001))],
                     [_llearn("L-0-direct-0", 0, False, 0.004), _llearn("L-0-prep_o1-0", 0, True, 0.001), _llearn("L-0-prep_o1-1", 1, False, None),
                      _llearn("M-0-direct-0", 0, True, 0.002), _llearn("M-0-prep_o1-0", 0, True, 0.003)],
                     [_lplan("L", "P1", "direct", False), _lplan("L", "P1", "prep_o1", False), _lplan("M", "P2", "direct", True), _lplan("M", "P2", "prep_o1", False)])
    point = _loop_run(tmp_path / "o_point",
                      [_lcall("L", "P1", "direct", 0, "a", True, _TL), _lcall("L", "P1", "prep_o1", 0, "b", True, _TL), _lcall("L", "P1", "prep_o1", 1, "a", True, _TL_AFTER),
                       _lcall("M", "P2", "direct", 0, "a", True, _TM), _lcall("M", "P2", "prep_o1", 0, "b", True, _TM),
                       _lcall("M", "P2", "prep_o1", 1, "a", False, _TM_AFTER)],                                       # only here (the text run's preparation failed): not paired
                      [_lper("L-0-est0", "L", a=(0.005, 0.0, 0.10, 0.005), b=(0.2, 0.0, 0.020, 0.001)),
                       _lper("L-0-prep_o1-1", "L", a=(0.004, 0.0, 0.12, 0.004), b=(0.5, 0.0, 0.022, 0.001)),
                       _lper("M-0-est0", "M", a=(0.006, 0.3, 0.14, 0.006), b=(0.2, 0.3, 0.024, 0.001)),
                       _lper("M-0-prep_o1-1", "M", a=(0.004, 0.3, 0.13, 0.004), b=(0.01, 0.3, 0.60, 0.49))],          # the neighbour b on a's body: a neighbour-wrong failure
                      [_llearn(c, i, True, 0.001) for c, i in (("L-0-direct-0", 0), ("L-0-prep_o1-0", 0), ("L-0-prep_o1-1", 1), ("M-0-direct-0", 0), ("M-0-prep_o1-0", 0))],
                      [_lplan("L", "P1", "direct", True), _lplan("L", "P1", "prep_o1", True), _lplan("M", "P2", "direct", True), _lplan("M", "P2", "prep_o1", False)])
    rep = loop_report(text, point, "scene1")
    ps = rep["paired_success"]
    assert rep["n_calls"] == {"text": 5, "point": 6} and ps["all"]["n"] == 5          # the 5 calls both runs made ...
    assert rep["n_unpaired_calls"] == {"text": 0, "point": 1} and rep["n_unmatched"] == {"text": 0, "point": 0}      # ... and M's post-preparation call, the point run's only
    assert ps["plans"] == {"point": 0.5, "ci": [0.0, 1.0], "n": 4, "success_a": 0.25, "success_b": 0.75}             # by plan: L's two plans 0 -> 1, M's unchanged
    assert ps["all"]["point"] == pytest.approx(0.6) and ps["all"]["success_a"] == pytest.approx(0.4) and ps["all"]["success_b"] == 1.0      # point minus text
    assert (ps["by_obj"]["a"]["point"], ps["by_obj"]["a"]["n"], ps["by_obj"]["b"]["point"], ps["by_obj"]["b"]["n"]) == (pytest.approx(2 / 3), 3, pytest.approx(0.5), 2)
    assert rep["attribution"]["text"] == {"n_calls": 5, "n_fail": 3, "fail_target_wrong": 1, "fail_nb_wrong": 0, "fail_all_right": 2, "success": pytest.approx(0.4), "success_target_ok": pytest.approx(0.5),
                                          "n_unmatched": 0}
    assert rep["attribution"]["point"] == {"n_calls": 6, "n_fail": 1, "fail_target_wrong": 0, "fail_nb_wrong": 1, "fail_all_right": 0, "success": pytest.approx(5 / 6), "success_target_ok": pytest.approx(5 / 6),
                                           "n_unmatched": 0}
    assert rep["identity"] == {"text": {"identity_rate": pytest.approx(0.25), "no_contact_rate": pytest.approx(0.2)}, "point": {"identity_rate": 0.0, "no_contact_rate": 0.0}}
    kt = rep["k_truth"]                                                              # raw estimates within 30 mm of their own body only
    assert (kt["text"]["a"]["median"], kt["text"]["a"]["n"], kt["text"]["b"]["median"], kt["text"]["b"]["n"]) == (pytest.approx(0.21), 2, pytest.approx(0.012), 3)
    assert (kt["point"]["a"]["median"], kt["point"]["a"]["n"], kt["point"]["b"]["median"], kt["point"]["b"]["n"]) == (pytest.approx(0.125), 4, pytest.approx(0.022), 3)
    assert loop_verdict(rep) == {"ci_above_zero": True, "share_text": pytest.approx(1 / 3), "share_point": 1.0, "share_halved": False, "holds": False}
    md = render_loop_markdown({"scene1": rep}).splitlines()
    assert "## scene1: o_text vs o_point (5 paired calls; text run 5 calls, point run 6 calls)" in md
    assert "Paired success point minus text, by call: 0.600 [0.500, 0.667] (text 0.400, point 1.000; 5 calls); unpaired calls: text 0, point 1" in md   # P1 twice 0.667, both 0.6, P2 twice 0.5
    assert "Paired success point minus text, by plan: 0.500 [0.000, 1.000] (text 0.250, point 0.750; 4 plans)" in md
    assert "| a | 0.667 | [0.000, 1.000] | 3 |" in md and "| b | 0.500 | [0.000, 1.000] | 2 |" in md
    assert "Calls without a perception record (not attributed): text 0 of 5, point 0 of 6" in md
    assert any(l.startswith("Failure attribution: text ") and '"fail_all_right": 2' in l for l in md)
    assert any(l.startswith("Failure attribution: point ") and '"fail_nb_wrong": 1' in l for l in md)
    assert "C-4: holds False, ci_above_zero True, share_text 0.333, share_point 1.000, share_halved False" in md      # field by field, not a dict repr


def test_paired_success_all_uses_shared_calls_and_parent_clusters():
    import pandas as pd
    from cap_pilot.grounding_stats import paired_success_all
    a = pd.DataFrame({"call_id": ["c0", "c1", "c2", "c3", "c4"], "parent_id": ["p", "p", "p", "q", "q"], "success": [True, False, False, True, False], "obj": ["a", "a", "b", "a", "b"]})
    b = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4", "c5"], "success": [True, False, True, True, False]})
    d = paired_success_all(a, b)                                                     # c0 (first run only) and c5 (second run only) are not paired
    assert d["n"] == 4 and d["point"] == pytest.approx(0.5) and d["success_a"] == 0.25 and d["success_b"] == 0.75
    assert d["ci"] == pytest.approx([0.5, 0.5])                                      # each parent's own mean difference is 0.5, so every resample of parents is too
    assert paired_success_all(a, b.assign(call_id=["x1", "x2", "x3", "x4", "x5"])) == {"point": None, "ci": [None, None], "n": 0}


def test_loop_verdict_bounds():
    from cap_pilot.grounding_stats import loop_verdict
    rep = lambda ci, text: {"paired_success": {"all": {"point": 0.1, "ci": ci, "n": 40}}, "attribution": {"text": text, "point": {"n_calls": 40, "n_fail": 10, "fail_target_wrong": 1, "fail_nb_wrong": 0}}}
    wrong8 = {"n_calls": 40, "n_fail": 10, "fail_target_wrong": 8, "fail_nb_wrong": 0}
    assert loop_verdict(rep([0.05, 0.2], wrong8))["holds"] is True                   # 0.1 against half of 0.8, CI above 0
    assert loop_verdict(rep([0.0, 0.2], wrong8))["ci_above_zero"] is False            # "above 0": a lower bound on 0 is not above it
    v = loop_verdict(rep([None, None], wrong8))                                       # no call paired between the two runs
    assert v["ci_above_zero"] is False and v["holds"] is False
    v = loop_verdict(rep([0.05, 0.2], {"n_calls": 40, "n_fail": 0, "fail_target_wrong": 0, "fail_nb_wrong": 0}))     # a text run without failures has no share to halve
    assert v["share_text"] is None and v["share_point"] == pytest.approx(0.1) and v["share_halved"] is False and v["holds"] is False


# ---- added in the final-review fix wave: fail-closed C-4 share, unmatched and unpaired counts, the plan-level pairing, NaN-free JSON, the scripts' input checks

def test_loop_verdict_fails_closed_on_an_empty_attribution():
    """A run none of whose calls matched a perception record (a missing or mislabelled perception.jsonl) has no failure share: C-4 cannot hold on it."""
    from cap_pilot.grounding_stats import loop_verdict
    empty = {"n_calls": 0, "n_fail": 0, "fail_target_wrong": 0, "fail_nb_wrong": 0, "fail_all_right": 0, "success": None, "success_target_ok": None, "n_unmatched": 40}
    text = {"n_calls": 40, "n_fail": 10, "fail_target_wrong": 8, "fail_nb_wrong": 0, "fail_all_right": 2, "success": 0.75, "success_target_ok": 0.9, "n_unmatched": 0}
    rep = {"paired_success": {"all": {"point": 0.1, "ci": [0.05, 0.2], "n": 40}}, "attribution": {"text": text, "point": empty}}
    assert loop_verdict(rep) == {"ci_above_zero": True, "share_text": pytest.approx(0.8), "share_point": None, "share_halved": False, "holds": False}
    rep["attribution"] = {"text": empty, "point": text}                              # the same on the text side
    v = loop_verdict(rep)
    assert v["share_text"] is None and v["share_halved"] is False and v["holds"] is False


def test_paired_success_plans_pairs_by_state_and_plan():
    import pandas as pd
    from cap_pilot.grounding_stats import paired_success_plans
    a = pd.DataFrame({"layout_id": ["L", "L", "M", "M", "M"], "k": [0, 0, 0, 0, 1], "plan": ["direct", "prep_o1", "direct", "prep_o1", "direct"],
                      "parent_id": ["p", "p", "q", "q", "q"], "success": [False, True, False, True, True]})
    b = pd.DataFrame({"layout_id": ["L", "L", "M", "M", "N"], "k": [0, 0, 0, 0, 0], "plan": ["direct", "prep_o1", "direct", "prep_o1", "direct"],
                      "parent_id": ["p", "p", "q", "q", "r"], "success": [True, True, True, True, False]})
    d = paired_success_plans(a, b)                                                   # (M, 1, direct) is in the first run only and (N, 0, direct) in the second only: not paired
    assert d["n"] == 4 and d["point"] == pytest.approx(0.5) and d["success_a"] == 0.5 and d["success_b"] == 1.0
    assert d["ci"] == pytest.approx([0.5, 0.5])                                      # each parent's own mean difference is 0.5, so every resample of parents is too
    none = {"point": None, "ci": [None, None], "n": 0, "success_a": None, "success_b": None}
    assert paired_success_plans(a, b.assign(layout_id="X")) == none and paired_success_plans(pd.DataFrame(), b) == none and paired_success_plans(a, pd.DataFrame()) == none


def _two_runs_without_contact_rows(tmp_path):
    """Two runs of one state; the text run has no learning rows (no identity or no-contact rate) and neither logged the later call's re-estimate."""
    calls = [_lcall("L", "P1", "direct", 0, "a", True, _TL), _lcall("L", "P1", "prep_o1", 0, "b", True, _TL), _lcall("L", "P1", "prep_o1", 1, "a", False, _TL_AFTER)]
    per = [_lper("L-0-est0", "L", a=(0.005, 0.0, 0.10, 0.005), b=(0.2, 0.0, 0.020, 0.001))]
    plans = [_lplan("L", "P1", "direct", True), _lplan("L", "P1", "prep_o1", False)]
    return (_loop_run(tmp_path / "t_run", calls, per, [], plans),
            _loop_run(tmp_path / "p_run", calls, per, [_llearn("L-0-direct-0", 0, True, 0.001), _llearn("L-0-prep_o1-0", 0, True, 0.002)], plans))


def test_loop_report_has_no_nan_and_counts_unmatched_calls(tmp_path):
    from cap_pilot.grounding_stats import loop_report, render_loop_markdown
    text, point = _two_runs_without_contact_rows(tmp_path)
    rep = loop_report(text, point, "scene1")
    assert rep["identity"] == {"text": {"identity_rate": None, "no_contact_rate": None}, "point": {"identity_rate": 0.0, "no_contact_rate": 0.0}}
    assert rep["n_unmatched"] == {"text": 1, "point": 1} and rep["attribution"]["text"]["n_calls"] == 2 and rep["n_calls"] == {"text": 3, "point": 3}
    json.dumps(rep, allow_nan=False)                                                 # raises on a NaN anywhere in the report
    md = render_loop_markdown({"scene1": rep})
    assert "NaN" not in md and "Calls without a perception record (not attributed): text 1 of 3, point 1 of 3" in md


def _script(name, argv, monkeypatch):
    import os, runpy, sys
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", name)
    monkeypatch.setattr(sys, "argv", [path, *argv])
    runpy.run_path(path, run_name="__main__")


def test_analysis_scripts_name_the_missing_path(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match=r"^missing /\S*/no_such_run$"):                # a misspelt run name, not a KeyError deep in pandas
        _script("analyze_grounding_loop.py", ["--pairs", "scene2:no_such_run:x_priv", "--out", str(tmp_path / "loop")], monkeypatch)
    run = tmp_path / "o_text"; run.mkdir(); (run / "calls.jsonl").write_text("")
    with pytest.raises(SystemExit, match=r"^missing \S*/o_text/plans\.jsonl$"):
        _script("analyze_grounding_loop.py", ["--pairs", f"scene1:{run}:{run}", "--out", str(tmp_path / "loop")], monkeypatch)
    (run / "plans.jsonl").write_text("")
    with pytest.raises(SystemExit, match=r"^missing \S*/o_text/perception\.jsonl$"):         # without it every call would be unmatched
        _script("analyze_grounding_loop.py", ["--pairs", f"scene1:{run}:{run}", "--out", str(tmp_path / "loop")], monkeypatch)
    with pytest.raises(SystemExit, match="unknown scene 'scene3'"):
        _script("analyze_grounding_loop.py", ["--pairs", f"scene3:{run}:{run}", "--out", str(tmp_path / "loop")], monkeypatch)
    with pytest.raises(SystemExit, match=r"^missing \S*/grounding\.jsonl$"):
        _script("analyze_grounding.py", ["--scene1", str(tmp_path), "--out", str(tmp_path / "rep")], monkeypatch)
    with pytest.raises(SystemExit, match="--scene1"):                               # no scene at all
        _script("analyze_grounding.py", ["--out", str(tmp_path / "rep")], monkeypatch)
    assert not list(tmp_path.glob("loop*")) and not list(tmp_path.glob("rep*"))     # nothing written


def test_analyze_grounding_reports_a_skipped_attribution_run(tmp_path, monkeypatch, capsys):
    (tmp_path / "g1").mkdir()
    (tmp_path / "g1" / "grounding.jsonl").write_text("".join(json.dumps(r) + "\n" for r in _rows()))
    _script("analyze_grounding.py", ["--scene1", str(tmp_path / "g1"), "--out", str(tmp_path / "rep"), "--attribution-runs", f"{tmp_path / 'no_such_run'}:scene1"], monkeypatch)
    err = capsys.readouterr().err
    assert "no_such_run" in err and "skipped" in err                                 # reported, not silent
    rep = json.load(open(tmp_path / "rep.json"))
    assert rep["projection"] == {} and rep["n_rows"] == 18


def test_analyze_grounding_loop_writes_strict_json(tmp_path, monkeypatch):
    text, point = _two_runs_without_contact_rows(tmp_path)
    _script("analyze_grounding_loop.py", ["--pairs", f"scene1:{text}:{point}", "--out", str(tmp_path / "loop")], monkeypatch)
    def no_constants(c):
        raise ValueError(f"{c} in the JSON")
    rep = json.load(open(tmp_path / "loop.json"), parse_constant=no_constants)["scene1"]
    assert rep["identity"]["text"] == {"identity_rate": None, "no_contact_rate": None} and rep["verdict"]["holds"] is False
    assert "by plan" in open(tmp_path / "loop.md").read()
