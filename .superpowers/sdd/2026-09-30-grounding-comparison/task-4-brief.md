### Task 4: Statistics and report

**Files:**
- Create: `pilot/cap_pilot/grounding_stats.py`
- Create: `pilot/scripts/analyze_grounding.py`
- Test: `pilot/tests/test_grounding_stats.py`

**Interfaces:**
- Consumes: rows of `grounding.jsonl` (Task 3 schema); `cap_pilot.perception_stats.cluster_bootstrap_mean(values, groups, n_boot, seed) -> (mean, lo, hi)` and `auc(scores, labels)`; `cap_pilot.amodal_stats._rows(path)`; run directories with `perception.jsonl` and `calls.jsonl` for `attribute_calls`.
- Produces: `load_rows(path) -> list[dict]`; `to_frame(rows) -> pd.DataFrame` (one row per state, object, condition; columns `scene, layout_id, parent_id, k, obj, prompt, target, cond, failed, err_norm, landing, wrong_body, nowhere, gross, bias_d, k_true, n_points, merge_mode`); `rate(df, col, n_boot=500, seed=0) -> {"point", "ci", "n"}`; `rates_table(df) -> {scene: {obj: {cond: {...}}}}`; `paired_diff(df, cond_a, cond_b, col, scene=None, obj=None) -> {"point", "ci", "n"}`; `confusion(df, scene, cond) -> {obj: {landing: int}}`; `duplicate_claims(df, scene, cond) -> {"rate", "n_states"}`; `detector(rows, cam="agentview") -> {"auc_outside", "n", "n_wrong"}`; `truth_k_by_object(df, cond) -> {obj: {"k_median", "n"}}`; `attribute_calls(run_dir) -> dict`; `projection(att, r_text, r_cond) -> float`; `report(rows_by_scene, attributions) -> dict`; `verdicts(rep) -> dict`; `render_markdown(rep) -> str`; constants `CONFUSABLE`, `CLEAN`, `PRIMARY = "P_whole"`.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_grounding_stats.py`:

```python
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
        rows.append(_row("scene1", f"L{i:03d}", 0, "cream_cheese_1", "cream_cheese_1", {"T": _cond("cream_cheese_1", 0.001), "P_whole": _cond("cream_cheese_1", 0.0012)}))
        t_land = "tomato_sauce_1" if i < 4 else "alphabet_soup_1"; p_land = "tomato_sauce_1" if i < 1 else "alphabet_soup_1"
        rows.append(_row("scene1", f"L{i:03d}", 0, "alphabet_soup_1", "cream_cheese_1",
                         {"T": _cond(t_land, 0.013, bias_d=0.012, k_true=0.2), "P_whole": _cond(p_land, 0.012, bias_d=0.011, k_true=0.18)},
                         cams={"agentview": {"point_in_text_mask_1x": (t_land == "alphabet_soup_1")}}))
        rows.append(_row("scene1", f"L{i:03d}", 0, "tomato_sauce_1", "cream_cheese_1",
                         {"T": _cond("tomato_sauce_1", 0.013), "P_whole": _cond("<nowhere>", 0.05) if i == 5 else _cond("tomato_sauce_1", 0.012)}))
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
    assert att == {"n_calls": 3, "n_fail": 2, "fail_target_wrong": 0, "fail_nb_wrong": 1, "fail_all_right": 1, "success": pytest.approx(1 / 3), "success_target_ok": pytest.approx(1 / 3)}
    att2 = {"n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9}
    assert projection(att2, r_text=0.5, r_cond=0.25) == pytest.approx(0.6 + 0.30 * 0.5 * 0.9)
    assert projection(att2, r_text=0.0, r_cond=0.0) == pytest.approx(0.6)


def test_report_verdicts_and_markdown():
    from cap_pilot.grounding_stats import report, verdicts, render_markdown
    rows = _rows()
    rep = report({"scene1": rows}, attributions={"o_binned_s0": {"scene": "scene1", "n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9}})
    v = verdicts(rep)
    # C-1 on P_whole: alphabet soup 1/6 <= half of 4/6 (yes); tomato sauce T 0 and P_whole 0 wrong-body (yes); overall 1/18 <= 10% (yes)
    assert v["C-1"]["holds"] is True
    # C-2: cheese 0 <= 0 + 0.02; median err |0.0012 - 0.001| within 1 mm (per scene medians over non-gross); bias within 2 mm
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.grounding_stats'`.

- [ ] **Step 3: Write `grounding_stats.py`**

```python
"""Pure statistics for the grounding comparison (design Section 4): rates with parent-cluster CIs, paired differences, confusion
tables, duplicate claims, the agreement detector, truth k per condition, the closed-loop projection, verdicts and markdown."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean, auc
from cap_pilot.amodal_stats import _rows

GROSS_M = 0.03
PRIMARY = "P_whole"
CONFUSABLE = {"scene1": ("alphabet_soup_1", "tomato_sauce_1"), "scene2": ("alphabet_soup_1", "tomato_sauce_1", "butter_1")}
CLEAN = {"scene1": ("cream_cheese_1",), "scene2": ("cream_cheese_1", "ketchup_1", "orange_juice_1", "milk_1")}
RATE_COLS = ("wrong_body", "nowhere", "gross", "failed")


def load_rows(path: str) -> list:
    return [r for r in _rows(path) if not r.get("invalid")]


def to_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        for cond, c in r["conditions"].items():
            failed = bool(c["failed"]); land = c["landing"]
            out.append({"scene": r["scene"], "layout_id": r["layout_id"], "parent_id": r["parent_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"],
                        "target": r.get("target") == r["obj"], "cond": cond, "failed": failed, "err_norm": c["err_norm"], "landing": land,
                        "wrong_body": (not failed) and land not in (r["obj"], "<nowhere>", "<none>"), "nowhere": (not failed) and land == "<nowhere>",
                        "gross": failed or (c["err_norm"] is not None and c["err_norm"] > GROSS_M), "bias_d": c.get("bias_d"), "k_true": c.get("k_true"),
                        "n_points": c.get("n_points"), "merge_mode": c.get("merge_mode")})
    return pd.DataFrame(out)


def rate(df: pd.DataFrame, col: str, n_boot: int = 500, seed: int = 0) -> dict:
    if df.empty:
        return {"point": None, "ci": [None, None], "n": 0}
    mean, lo, hi = cluster_bootstrap_mean(df[col].astype(float).values, df["parent_id"].values, n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(df))}


def rates_table(df: pd.DataFrame) -> dict:
    tab = {}
    for (scene, obj, cond), g in df.groupby(["scene", "obj", "cond"]):
        ok = g[~g["gross"]]
        entry = {c: rate(g, c) for c in RATE_COLS}
        entry.update({"n": int(len(g)), "median_err": (float(ok["err_norm"].median()) if len(ok) else None),
                      "bias_d_median": (float(ok["bias_d"].dropna().median()) if ok["bias_d"].notna().any() else None)})
        tab.setdefault(scene, {}).setdefault(obj, {})[cond] = entry
    return tab


def paired_diff(df: pd.DataFrame, cond_a: str, cond_b: str, col: str, scene: str | None = None, obj: str | None = None, n_boot: int = 500, seed: int = 0) -> dict:
    sel = df if scene is None else df[df["scene"] == scene]
    sel = sel if obj is None else sel[sel["obj"] == obj]
    key = ["layout_id", "k", "obj"]
    a = sel[sel["cond"] == cond_a][key + ["parent_id", col]]; b = sel[sel["cond"] == cond_b][key + [col]]
    m = a.merge(b, on=key, suffixes=("_a", "_b"))
    if m.empty:
        return {"point": None, "ci": [None, None], "n": 0}
    d = m[f"{col}_b"].astype(float) - m[f"{col}_a"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d.values, m["parent_id"].values, n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(d))}


def confusion(df: pd.DataFrame, scene: str, cond: str) -> dict:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond)]
    return {obj: {str(k): int(v) for k, v in g["landing"].value_counts().items()} for obj, g in sel.groupby("obj")}


def duplicate_claims(df: pd.DataFrame, scene: str, cond: str) -> dict:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond) & (~df["failed"]) & (~df["landing"].str.startswith("<"))]
    states = df[(df["scene"] == scene) & (df["cond"] == cond)].groupby(["layout_id", "k"]).ngroups
    dup = sum(1 for _, g in sel.groupby(["layout_id", "k"]) if g["landing"].duplicated().any())
    return {"rate": (dup / states if states else None), "n_states": int(states)}


def detector(rows: list, cam: str = "agentview") -> dict:
    """A: does Molmo's 1x point fall outside T's mask, as a score for 'T landed on the wrong body'."""
    scores, labels = [], []
    for r in rows:
        t = r["conditions"].get("T"); inside = (r.get("cams", {}).get(cam) or {}).get("point_in_text_mask_1x")
        if t is None or t["failed"] or inside is None:
            continue
        scores.append(0.0 if inside else 1.0); labels.append(t["landing"] not in (r["obj"], "<nowhere>", "<none>"))
    return {"auc_outside": auc(scores, labels), "n": len(labels), "n_wrong": int(sum(labels))}


def truth_k_by_object(df: pd.DataFrame, cond: str) -> dict:
    sel = df[(df["cond"] == cond) & (~df["gross"]) & df["k_true"].notna()]
    return {obj: {"k_median": float(g["k_true"].median()), "n": int(len(g))} for obj, g in sel.groupby("obj")}


def _landing_of(center, name, truth, tol=GROSS_M):
    c = np.asarray(center, float)[:2]; d = {b: float(np.linalg.norm(c - np.asarray(p[0], float)[:2])) for b, p in truth.items()}
    if d.get(name, 9.0) < tol:
        return "ok"
    near = min(d, key=d.get)
    return "other" if d[near] < tol else "nowhere"


def attribute_calls(run_dir: str) -> dict:
    """Per call of a closed-loop run: was the target's estimate on its body, were the neighbours' (est0 for first calls, the re-estimate
    tagged with the call id otherwise); outcome shares. The 2026-09-30 analysis, formalised."""
    per = {p["tag"]: p for p in _rows(os.path.join(run_dir, "perception.jsonl"))}
    calls = _rows(os.path.join(run_dir, "calls.jsonl"))
    n = n_fail = f_tw = f_nb = f_ok = 0; ok_calls = ok_succ = 0
    for c in calls:
        p = per.get(f"{c['layout_id']}-{c['k']}-est0") if c["call_index"] == 0 else per.get(c["call_id"])
        if p is None:
            continue
        n += 1; truth = c["pre_poses"]; est = p["estimates"]; tgt = c["obj"]
        e = est.get(tgt)
        tcat = "failed" if (e is None or e.get("center") is None) else _landing_of(e["center"], tgt, truth)
        nb_bad = any((e2 is None or e2.get("center") is None or _landing_of(e2["center"], nm, truth) != "ok") for nm, e2 in est.items() if nm != tgt)
        if tcat == "ok":
            ok_calls += 1; ok_succ += bool(c["success"])
        if c["success"]:
            continue
        n_fail += 1
        if tcat != "ok":
            f_tw += 1
        elif nb_bad:
            f_nb += 1
        else:
            f_ok += 1
    return {"n_calls": n, "n_fail": n_fail, "fail_target_wrong": f_tw, "fail_nb_wrong": f_nb, "fail_all_right": f_ok,
            "success": (1.0 - n_fail / n) if n else None, "success_target_ok": (ok_succ / ok_calls) if ok_calls else None}


def projection(att: dict, r_text: float, r_cond: float) -> float:
    """Closed-loop success if the target-wrong failures fell in proportion to the wrong-body rate and recovered at the target-right success rate."""
    removed = 0.0 if r_text <= 0 else max(0.0, 1.0 - r_cond / r_text)
    return float(att["success"] + att["fail_target_wrong"] / att["n_calls"] * removed * att["success_target_ok"])


def _scene_wrong_rate(df: pd.DataFrame, scene: str, cond: str) -> float | None:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond)]
    return float(sel["wrong_body"].mean()) if len(sel) else None


def report(rows_by_scene: dict, attributions: dict) -> dict:
    rows = [r for rs in rows_by_scene.values() for r in rs]
    df = to_frame(rows)
    conds = sorted(df["cond"].unique())
    rep = {"n_rows": int(len(rows)), "conditions": conds, "rates": rates_table(df), "scene_wrong_rate": {}, "pairs": {}, "confusion": {}, "duplicates": {}, "detector": {}, "truth_k": {}, "projection": {}}
    for scene, rs in rows_by_scene.items():
        rep["scene_wrong_rate"][scene] = {c: _scene_wrong_rate(df, scene, c) for c in conds}
        rep["pairs"][scene] = {obj: {c: paired_diff(df, "T", c, "wrong_body", scene, obj) for c in conds if c != "T"} for obj in sorted(df[df["scene"] == scene]["obj"].unique())}
        rep["confusion"][scene] = {c: confusion(df, scene, c) for c in conds}
        rep["duplicates"][scene] = {c: duplicate_claims(df, scene, c) for c in conds}
        rep["detector"][scene] = detector(rs)
        rep["truth_k"][scene] = {c: truth_k_by_object(df[df["scene"] == scene], c) for c in conds}
    for run, att in attributions.items():
        scene = att["scene"]
        rep["projection"][run] = {"now": att["success"], **{c: projection(att, rep["scene_wrong_rate"][scene]["T"], rep["scene_wrong_rate"][scene][c]) for c in conds if c != "T" and rep["scene_wrong_rate"][scene].get("T") is not None}}
    return rep


def verdicts(rep: dict) -> dict:
    df_rates = rep["rates"]
    c1 = {"holds": True, "detail": {}}
    for scene, objs in CONFUSABLE.items():
        if scene not in df_rates:
            continue
        for obj in objs:
            t = df_rates[scene].get(obj, {}).get("T", {}).get("wrong_body", {}).get("point"); p = df_rates[scene].get(obj, {}).get(PRIMARY, {}).get("wrong_body", {}).get("point")
            ok = (t is not None and p is not None) and (p <= 0.5 * t if t > 0 else p == 0.0)
            c1["detail"][f"{scene}/{obj}"] = {"T": t, PRIMARY: p, "ok": ok}; c1["holds"] &= ok
        overall = rep["scene_wrong_rate"][scene].get(PRIMARY)
        c1["detail"][f"{scene}/all"] = {"wrong_body": overall, "ok": overall is not None and overall <= 0.10}; c1["holds"] &= bool(c1["detail"][f"{scene}/all"]["ok"])
    c2 = {"holds": True, "detail": {}}
    for scene, objs in CLEAN.items():
        if scene not in df_rates:
            continue
        for obj in objs:
            t = df_rates[scene].get(obj, {}).get("T", {}).get("wrong_body", {}).get("point"); p = df_rates[scene].get(obj, {}).get(PRIMARY, {}).get("wrong_body", {}).get("point")
            ok = t is not None and p is not None and p <= t + 0.02
            c2["detail"][f"{scene}/{obj}/wrong_body"] = {"T": t, PRIMARY: p, "ok": ok}; c2["holds"] &= ok
        for obj, conds in df_rates[scene].items():
            mt, mp = conds.get("T", {}).get("median_err"), conds.get(PRIMARY, {}).get("median_err")
            bt, bp = conds.get("T", {}).get("bias_d_median"), conds.get(PRIMARY, {}).get("bias_d_median")
            ok_err = mt is None or mp is None or abs(mp - mt) <= 0.001
            ok_bias = bt is None or bp is None or abs(bp - bt) <= 0.002
            c2["detail"][f"{scene}/{obj}/geometry"] = {"median_err_T": mt, "median_err_P": mp, "bias_T": bt, "bias_P": bp, "ok": ok_err and ok_bias}; c2["holds"] &= (ok_err and ok_bias)
    aucs = [d["auc_outside"] for d in rep["detector"].values() if d.get("auc_outside") is not None]
    a = min(aucs) if aucs else None
    return {"C-1": c1, "C-2": c2, "C-3": {"auc": a, "holds": (a is not None and a >= 0.8)}}


def _f(v, nd=3):
    return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{nd}f}"


def render_markdown(rep: dict) -> str:
    v = verdicts(rep); L = ["# Grounding comparison report", "", f"Rows: {rep['n_rows']}. Conditions: {', '.join(rep['conditions'])}. Primary: {PRIMARY}.", ""]
    for scene, objs in rep["rates"].items():
        L += [f"## {scene}: wrong-body rate per prompt and condition (median error of non-gross estimates in mm)", "", "| prompt | " + " | ".join(rep["conditions"]) + " |", "|---|" + "---|" * len(rep["conditions"])]
        for obj, conds in objs.items():
            L.append(f"| {obj} | " + " | ".join((f"{_f(conds[c]['wrong_body']['point'], 2)} ({_f(1000 * conds[c]['median_err'] if conds[c]['median_err'] is not None else None, 1)})" if c in conds else "-") for c in rep["conditions"]) + " |")
        L += ["", f"Scene-wide wrong-body rate: {json.dumps({c: (None if r is None else round(r, 3)) for c, r in rep['scene_wrong_rate'][scene].items()})}",
              f"Duplicate claims: {json.dumps({c: (None if d['rate'] is None else round(d['rate'], 3)) for c, d in rep['duplicates'][scene].items()})}",
              f"Detector A (point outside T's mask): {json.dumps(rep['detector'][scene])}", ""]
        L += ["Confusion (T):", "```", json.dumps(rep["confusion"][scene]["T"], indent=1), "```", f"Confusion ({PRIMARY}):", "```", json.dumps(rep["confusion"][scene].get(PRIMARY, {}), indent=1), "```", ""]
        L += [f"Truth k per object: {json.dumps({c: rep['truth_k'][scene][c] for c in ('T', PRIMARY) if c in rep['truth_k'][scene]})}", ""]
    L += ["## Projection of closed-loop success (not a measurement)", "", "```", json.dumps(rep["projection"], indent=1), "```", "", "## Verdicts", ""]
    for k, d in v.items():
        L.append(f"- {k}: {d.get('holds')}" + ("" if k == "C-3" else f" {json.dumps(d['detail'])}") + (f" auc={_f(d.get('auc'))}" if k == "C-3" else ""))
    return "\n".join(L) + "\n"
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q`
Expected: 5 passed. If `duplicate_claims` for P_whole differs, check: in state 0 soup lands on the tomato can while tomato sauce lands on it too (1 duplicate of 6 states).

- [ ] **Step 5: Write the analysis script**

`pilot/scripts/analyze_grounding.py`:

```python
"""Grounding comparison report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out ../outputs/pilot/grounding_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.grounding_stats import load_rows, report, verdicts, render_markdown, attribute_calls  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene1", default=None); ap.add_argument("--scene2", default=None); ap.add_argument("--out", required=True)
    ap.add_argument("--attribution-runs", default="o_binned_s0:scene1,x_priv:scene2", help="run:scene pairs whose failure attribution feeds the projection")
    a = ap.parse_args()
    rows = {s: load_rows(os.path.join(p, "grounding.jsonl")) for s, p in (("scene1", a.scene1), ("scene2", a.scene2)) if p}
    att = {}
    for item in filter(None, a.attribution_runs.split(",")):
        run, scene = item.split(":")
        if scene in rows and os.path.exists(os.path.join(ROOT, run, "calls.jsonl")):
            att[run] = {"scene": scene, **attribute_calls(os.path.join(ROOT, run))}
    rep = report(rows, att); rep["verdicts"] = verdicts(rep)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    open(a.out + ".md", "w").write(render_markdown(rep))
    print(open(a.out + ".md").read())


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Run the analysis on the Task 3 smoke outputs**

Run: `pilot/run.sh python scripts/analyze_grounding.py --scene1 /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/g_smoke1 --scene2 .../g_smoke2 --out .../g_smoke_report`
Expected: a markdown report with two per-scene tables of 3 and up to 7 prompts, the projection block and three verdict lines (values meaningless on 2 states, no exceptions).

- [ ] **Step 7: Run the pure suite, tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass. Tick task 4.

---

