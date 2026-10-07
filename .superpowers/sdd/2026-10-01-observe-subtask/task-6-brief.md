### Task 6: Statistics and the report driver

**Files:**
- Create: `pilot/cap_pilot/observe_stats.py`
- Create: `pilot/scripts/analyze_observe.py`
- Test: `pilot/tests/test_observe_stats.py`

**Interfaces:**
- Consumes: Task 1 (`ORDER`, `TIER`, `AGREE_M`), Task 4 (`adoption`), `grounding.landing`, `perception_stats.cluster_bootstrap_mean`, `amodal_stats._rows`.
- Produces: `SEMANTIC`, `RULES`, `VARIANTS`, `EPS = 1e-9`; `load_rows(path) -> list`; `kind_of(prompt, obj, landing) -> str` (own | semantic | lookalike | nowhere | failed); `objects_frame(rows) -> DataFrame`; `views_frame(rows) -> DataFrame`; `trigger_table(df) -> dict`; `resolution_table(rows, order=ORDER, tol=AGREE_M) -> dict`; `reachability_table(vf) -> dict`; `value_of_availability(rows) -> dict`; `report(rows_by_scene) -> dict` (per scene plus `"verdicts"`); `verdicts(rep) -> dict` (D-1 to D-4, each `{"holds", "detail"}`, fail closed); `render_markdown(rep) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_observe_stats.py
import numpy as np
import pytest

TRUTH = {"alphabet_soup_1": [0.0, 0.0], "tomato_sauce_1": [0.10, 0.0], "ketchup_1": [0.0, 0.12], "basket_1": [0.5, 0.5]}


def _est(center, obj):
    from cap_pilot.grounding import landing
    return None if center is None else {"center": list(center) + [0.45], "extent": [0.06, 0.06, 0.08], "n_points": 500, "landing": landing(center, TRUTH, obj), "err_norm": float(np.hypot(*(np.asarray(center) - np.asarray(TRUTH[obj]))))}


def _view(name, center, available=True, free_true=None, molmo_kind="point"):
    return {"name": name, "cam_pos": [0, 0, 1], "cam_quat": [1, 0, 0, 0], "c1": None, "c2": None, "same_as": None, "available": available, "hypothetical": not available,
            "reach": {"ik_ok": True, "available": available, "roll_deg": 0.0, "q": [0.0] * 7, "pos_err": 0.001, "ang_err": 0.1, "free_est": available, "pairs_est": [],
                      "free_true": (free_true if free_true is not None else (True if available else None)), "pairs_true": [], "n_ik": 1},
            "cam": {"name": "robot0_eye_in_hand", "hypothetical": not available, "instances": [], "molmo": {"point": [1, 1], "point_src": [2, 2], "kind": molmo_kind, "raw": "", "latency_s": 1.2},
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
    assert la["views_used"] == {"1": 3, "2": 1} and la["adopting_view"] == {"A-S": 3, "S180": 1} and la["arbitration"] == {"molmo": 1, "text": 3, "view": 0}
    al = r["all_doubts"]
    assert al["n"] == 7 and abs(al["resolved"]["point"] - 6 / 7) < 1e-9 and abs(al["precision"]["point"] - 4 / 6) < 1e-9
    assert r["doubts"]["semantic"]["n"] == 2 and r["doubts"]["semantic"]["precision"]["point"] == 0.0 and r["doubts"]["own"]["precision"]["point"] == 1.0
    assert r["control"]["n"] == 2 and abs(r["control_own_kept"]["point"] - 1.0) < 1e-9          # unresolved keeps the home estimate; resolved-own keeps it too
    fam = resolution_table(_rows(), order=("S180", "A-C", "A-S"))
    # with S180 first, P1-P3's S180 and A-C views both land on (0.5, 0.5): two views agreeing on nothing in particular adopt each other (the rule's known weakness)
    assert fam["lookalike_or_nowhere"]["adopting_view"] == {"S180": 1, "A-C": 3} and fam["lookalike_or_nowhere"]["resolved"]["point"] == 1.0
    assert abs(fam["lookalike_or_nowhere"]["precision"]["point"] - 1 / 4) < 1e-9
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
    assert set(v) >= {"n_bad", "hypothetical_resolves", "hypothetical_resolves_rightly", "unavailable_by_band", "unavailable_by_crowding"}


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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_observe_stats.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.observe_stats'`

- [ ] **Step 3: Write the statistics module**

```python
# pilot/cap_pilot/observe_stats.py
"""Statistics of the observe-subtask measurement (design Section 4): trigger, resolution under the adoption rule and its variants,
reachability, the value of availability, the pre-declared verdicts D-1 to D-4 (fail closed), markdown."""
from __future__ import annotations
import json
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean
from cap_pilot.amodal_stats import _rows
from cap_pilot.observe import ORDER, TIER, AGREE_M
from cap_pilot.observe_measure import adoption
from cap_pilot.grounding import landing

SEMANTIC = {("tomato sauce", "ketchup_1"), ("butter", "cream_cheese_1")}
RULES = ("W", "X2", "X3", "X4", "D", "W_or_X3", "primary")
VARIANTS = {"primary": ORDER, "family_only": tuple(n for n in ORDER if not n.startswith("A-")), "S_only": tuple(n for n in ORDER if TIER[n] == "S")}
EPS = 1e-9


def load_rows(path: str) -> list:
    return [r for r in _rows(path) if not r.get("invalid")]


def kind_of(prompt: str, obj: str, land: str) -> str:
    """own | semantic | lookalike | nowhere | failed, from a landing (truth; evaluation only)."""
    if land == obj:
        return "own"
    if land == "<none>":
        return "failed"
    if land == "<nowhere>":
        return "nowhere"
    return "semantic" if (prompt, land) in SEMANTIC else "lookalike"


def _ci(values, groups, n_boot: int = 500, seed: int = 0) -> dict:
    v = np.asarray(values, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def objects_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        h = r["conditions"]["H"]; kind = kind_of(r["prompt"], r["obj"], h["landing"]); t = r["trigger"]; ob = r.get("observe")
        ad = None if ob is None else ob["adoption"]
        out.append({"scene": r["scene"], "layout_id": r["layout_id"], "parent_id": r["parent_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"], "band": r.get("band"),
                    "landing": h["landing"], "kind": kind, "off_body": kind != "own", **{k: bool(t[k]) for k in ("W", "X2", "X3", "X4", "D", "primary")},
                    "W_or_X3": bool(t["W"] or t["X3"]), "view_distance": t["view_distance"],
                    "observed": ob is not None and ob["reason"] in ("triggered", "control"), "reason": (None if ob is None else ob["reason"]),
                    "resolved": (None if ad is None else bool(ad["resolved"])), "adopted_view": (None if ad is None else ad["adopted_view"]),
                    "n_views_used": (None if ad is None else ad["n_views_used"]), "adopted_own": (None if ad is None or not ad["resolved"] else ad["landing"] == r["obj"])})
    return pd.DataFrame(out)


def views_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        ob = r.get("observe")
        if not ob:
            continue
        for v in ob["views"]:
            rc, ce = v["reach"], v["cam"]["chosen_estimate"]
            out.append({"scene": r["scene"], "parent_id": r["parent_id"], "layout_id": r["layout_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"], "band": r.get("band"),
                        "reason": ob["reason"], "view": v["name"], "tier": TIER[v["name"]], "ik_ok": bool(rc["ik_ok"]), "free_est": rc["free_est"], "free_true": rc["free_true"],
                        "available": bool(v["available"]), "hypothetical": bool(v["hypothetical"]), "has_estimate": ce is not None,
                        "own": (None if ce is None else ce["landing"] == r["obj"]), "molmo_none": v["cam"]["molmo"]["kind"] == "none", "latency_s": v["cam"]["molmo"]["latency_s"]})
    return pd.DataFrame(out)


def trigger_table(df: pd.DataFrame) -> dict:
    out = {}
    off = df["off_body"].astype(bool)
    for rule in RULES:
        fired = df[rule].astype(bool)
        out[rule] = {"rate": _ci(fired, df["parent_id"]), "recall": _ci(fired[off], df.loc[off, "parent_id"]), "false_alarm": _ci(fired[~off], df.loc[~off, "parent_id"])}
    out["per_prompt"] = {p: {"n": int(len(g)), "off_body": float(g["off_body"].mean()), "primary_rate": float(g["primary"].mean()),
                             "recall": (float(g.loc[g["off_body"], "primary"].mean()) if g["off_body"].any() else None)} for p, g in df.groupby("prompt")}
    return out


def _block(g: pd.DataFrame) -> dict:
    """One subset's resolution: resolved fraction, precision, first-view share, views used, adopting views, and who the observation sided with
    (arbitration: a home estimate of Molmo's choice, of the text's top instance, or an earlier observed view)."""
    res = g[g["resolved"]]
    w = res["with"].astype(str)
    return {"n": int(len(g)), "resolved": _ci(g["resolved"].astype(float), g["parent_id"]), "precision": _ci(res["own"].astype(float), res["parent_id"]),
            "first_view_share": (float(res["first"].mean()) if len(res) else None),
            "views_used": {str(k): int(v) for k, v in g["n_views"].value_counts().sort_index().items()},
            "adopting_view": {str(k): int(v) for k, v in res["view"].value_counts().items()},
            "arbitration": {"molmo": int(w.str.endswith("chosen_estimate").sum()), "text": int(w.str.endswith("text_top_estimate").sum()), "view": int(w.str.startswith("view:").sum())}}


def resolution_table(rows: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The adoption rule re-run on the stored records (any order, any tolerance), judged by truth: resolved fraction, precision, views used."""
    recs = []
    for r in rows:
        ob = r.get("observe")
        if not ob or ob["reason"] not in ("triggered", "control"):
            continue
        truth = {n: tuple(v) for n, v in r["truth_xy"].items()}
        ad = adoption(ob["candidates"], ob["views"], order=order, tol=tol)
        own = None if ad["center"] is None else (landing(ad["center"], truth, r["obj"]) == r["obj"])
        recs.append({"parent_id": r["parent_id"], "prompt": r["prompt"], "reason": ob["reason"], "kind": kind_of(r["prompt"], r["obj"], r["conditions"]["H"]["landing"]),
                     "resolved": bool(ad["resolved"]), "own": own, "n_views": int(ad["n_views_used"]), "view": ad["adopted_view"], "with": (ad["adopted_with"] or ""),
                     "first": bool(ad["resolved"] and ad["n_views_used"] == 1)})
    d = pd.DataFrame(recs)
    if d.empty:
        return {"all_doubts": None, "doubts": {}, "lookalike_or_nowhere": None, "control": None, "control_own_kept": None, "control_wrong_confirmed": None, "per_prompt": {}}
    doubts, ctrl = d[d["reason"] == "triggered"], d[d["reason"] == "control"]
    out = {"all_doubts": _block(doubts), "doubts": {k: _block(g) for k, g in doubts.groupby("kind")}, "lookalike_or_nowhere": _block(doubts[doubts["kind"].isin(["lookalike", "nowhere"])]),
           "control": (_block(ctrl) if len(ctrl) else None), "control_own_kept": None, "control_wrong_confirmed": None, "per_prompt": {p: _block(g) for p, g in doubts.groupby("prompt")}}
    if len(ctrl):
        own_ctrl = ctrl[ctrl["kind"] == "own"]
        kept = (~own_ctrl["resolved"]) | own_ctrl["own"].fillna(False).astype(bool)      # unresolved keeps the home estimate; resolved on the own body keeps it too
        out["control_own_kept"] = _ci(kept.astype(float), own_ctrl["parent_id"])
        wrong_ctrl = ctrl[(ctrl["kind"] != "own") & ctrl["resolved"]]
        out["control_wrong_confirmed"] = _ci((~wrong_ctrl["own"].astype(bool)).astype(float), wrong_ctrl["parent_id"])
    return out


def reachability_table(vf: pd.DataFrame) -> dict:
    out = {"per_view": {}, "by_band": {}}
    for view, g in vf.groupby("view"):
        av = g[g["available"]]
        out["per_view"][view] = {"n": int(len(g)), "ik_ok": float(g["ik_ok"].mean()), "available": _ci(g["available"].astype(float), g["parent_id"]),
                                 "collides_in_truth_given_available": _ci((av["free_true"] == False).astype(float), av["parent_id"]),   # noqa: E712
                                 "own_when_available": (float(av["own"].dropna().astype(bool).mean()) if av["own"].notna().any() else None)}
    for tier in ("S", "C"):
        g = vf[vf["tier"] == tier]; av = g[g["available"]]
        out[tier] = {"available_and_free_true": _ci((g["available"] & (g["free_true"] == True)).astype(float), g["parent_id"]),   # noqa: E712
                     "collides_in_truth_given_available": _ci((av["free_true"] == False).astype(float), av["parent_id"])}   # noqa: E712
    out["by_band"] = {str(b): float(g["available"].mean()) for b, g in vf.groupby("band")}
    return out


def value_of_availability(rows: list, tol: float = AGREE_M) -> dict:
    """Among the doubts the primary rule leaves unresolved or resolves wrongly: with every view treated as available, does the rule resolve
    through a view that was unavailable, and rightly. Plus where unavailability sits: by band and by crowding (other bodies within 10 cm, truth)."""
    n_bad = n_res = n_right = 0; by_band = {}; by_crowd = {}
    for r in rows:
        ob = r.get("observe")
        if not ob or ob["reason"] not in ("triggered", "control") or not ob["views"]:
            continue
        truth = {n: tuple(v) for n, v in r["truth_xy"].items()}
        n_un = sum(1 for v in ob["views"] if not v["available"])
        crowd = sum(1 for n, t in truth.items() if n != r["obj"] and n != "basket_1" and np.linalg.norm(np.asarray(t[:2]) - np.asarray(truth[r["obj"]][:2])) < 0.10)
        by_band.setdefault(str(r.get("band")), []).append(n_un / len(ob["views"])); by_crowd.setdefault(str(crowd), []).append(n_un / len(ob["views"]))
        if ob["reason"] != "triggered":
            continue
        ad = adoption(ob["candidates"], ob["views"], tol=tol)
        if ad["resolved"] and landing(ad["center"], truth, r["obj"]) == r["obj"]:
            continue
        n_bad += 1
        ad2 = adoption(ob["candidates"], [dict(v, available=True) for v in ob["views"]], tol=tol)
        if ad2["resolved"] and any(v["name"] == ad2["adopted_view"] and not v["available"] for v in ob["views"]):
            n_res += 1; n_right += int(landing(ad2["center"], truth, r["obj"]) == r["obj"])
    return {"n_bad": n_bad, "hypothetical_resolves": n_res, "hypothetical_resolves_rightly": n_right,
            "unavailable_by_band": {b: float(np.mean(v)) for b, v in by_band.items()}, "unavailable_by_crowding": {c: float(np.mean(v)) for c, v in by_crowd.items()}}


def report(rows_by_scene: dict) -> dict:
    rep = {}
    for s, rows in rows_by_scene.items():
        df, vf = objects_frame(rows), views_frame(rows)
        rep[s] = {"n_objects": int(len(df)), "n_observed": int(df["observed"].sum()), "n_triggered": int((df["reason"] == "triggered").sum()), "n_control": int((df["reason"] == "control").sum()),
                  "home_kinds": {str(k): int(v) for k, v in df["kind"].value_counts().items()}, "trigger": trigger_table(df),
                  "resolution": {name: resolution_table(rows, order=order) for name, order in VARIANTS.items()},
                  "resolution_tol": {f"{int(round(t * 100))}cm": resolution_table(rows, tol=t) for t in (0.02, 0.04)},
                  "reachability": (reachability_table(vf) if not vf.empty else None), "value_of_availability": value_of_availability(rows),
                  "cost": {"views_per_observed_object": (float(vf.groupby(["layout_id", "k", "obj"]).size().mean()) if not vf.empty else None),
                           "molmo_latency_mean_s": (float(vf["latency_s"].mean()) if not vf.empty else None),
                           "molmo_none_rate_per_view": ({str(v): float(g["molmo_none"].mean()) for v, g in vf.groupby("view")} if not vf.empty else {})}}
    rep["verdicts"] = verdicts(rep)
    return rep


def _pt(d, *keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d or d[k] is None:
            return None
        d = d[k]
    return d


def verdicts(rep: dict) -> dict:
    """D-1 to D-4 of the pre-declaration, each over both scenes; a missing scene or value fails the clause."""
    scenes = ("scene1", "scene2")
    out = {k: {"holds": False, "detail": {}} for k in ("D-1", "D-2", "D-3", "D-4")}
    ok = {k: [] for k in out}
    for s in scenes:
        r = rep.get(s)
        if not isinstance(r, dict):
            for k in ok:
                ok[k].append(False)
            continue
        rec, rate = _pt(r, "trigger", "primary", "recall", "point"), _pt(r, "trigger", "primary", "rate", "point")
        out["D-1"]["detail"][s] = {"recall": rec, "rate": rate}
        ok["D-1"].append(rec is not None and rate is not None and rec >= 0.70 - EPS and rate <= 0.40 + EPS)
        la = _pt(r, "resolution", "primary", "lookalike_or_nowhere")
        res, prec, first = _pt(la, "resolved", "point"), _pt(la, "precision", "point"), _pt(la, "first_view_share")
        out["D-2"]["detail"][s] = {"resolved": res, "precision": prec, "first_view_share": first}
        ok["D-2"].append(all(v is not None for v in (res, prec, first)) and res >= 0.50 - EPS and prec >= 0.80 - EPS and first >= 0.60 - EPS)
        pa, kept = _pt(r, "resolution", "primary", "all_doubts", "precision", "point"), _pt(r, "resolution", "primary", "control_own_kept", "point")
        out["D-3"]["detail"][s] = {"precision": pa, "control_own_kept": kept}
        ok["D-3"].append(pa is not None and kept is not None and pa >= 0.90 - EPS and kept >= 0.95 - EPS)
        sa, cc = _pt(r, "reachability", "S", "available_and_free_true", "point"), _pt(r, "reachability", "C", "collides_in_truth_given_available", "point")
        out["D-4"]["detail"][s] = {"S_available_free": sa, "C_collides_given_available": cc}
        ok["D-4"].append(sa is not None and cc is not None and sa >= 0.90 - EPS and cc <= 0.05 + EPS)
    for k in out:
        out[k]["holds"] = bool(len(ok[k]) == len(scenes) and all(ok[k]))
    return out


def _f(v, nd=3):
    return "-" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def _ci_s(d):
    return "-" if not d or d.get("point") is None else f"{d['point']:.3f} [{_f(d['ci'][0])}, {_f(d['ci'][1])}] (n {d['n']})"


def render_markdown(rep: dict) -> str:
    L = ["# Observe subtask, stage 1 (offline)", ""]
    for s in sorted(k for k in rep if k != "verdicts"):
        r = rep[s]
        L += [f"## {s}: {r['n_objects']} working objects, {r['n_triggered']} triggered, {r['n_control']} controls; home landings {json.dumps(r['home_kinds'])}", "",
              "| trigger rule | rate | recall (off-body) | false alarm (own body) |", "|---|---|---|---|"]
        for rule in RULES:
            t = r["trigger"][rule]
            L.append(f"| {rule} | {_ci_s(t['rate'])} | {_ci_s(t['recall'])} | {_ci_s(t['false_alarm'])} |")
        L += ["", "| resolution (primary order) | n | resolved | precision | first-view share | views used | adopting view | sided with |", "|---|---|---|---|---|---|---|---|"]
        res = r["resolution"]["primary"]
        for name, b in (("all doubts", res["all_doubts"]), ("look-alike or no body", res["lookalike_or_nowhere"]), *((f"doubts: {k}", v) for k, v in res["doubts"].items()), ("control", res["control"])):
            if b:
                L.append(f"| {name} | {b['n']} | {_ci_s(b['resolved'])} | {_ci_s(b['precision'])} | {_f(b['first_view_share'])} | {json.dumps(b['views_used'])} | {json.dumps(b['adopting_view'])} | {json.dumps(b['arbitration'])} |")
        L += [f"control: own-body home estimates kept {_ci_s(res['control_own_kept'])}; wrong ones confirmed {_ci_s(res['control_wrong_confirmed'])}", ""]
        for name in ("family_only", "S_only"):
            b = r["resolution"][name]["all_doubts"]
            if b:
                L.append(f"variant {name}: all doubts resolved {_ci_s(b['resolved'])}, precision {_ci_s(b['precision'])}")
        if r["reachability"]:
            L += ["", "| view | n | IK ok | available | collides in truth given available | own body when available |", "|---|---|---|---|---|---|"]
            for view in ORDER:
                p = r["reachability"]["per_view"].get(view)
                if p:
                    L.append(f"| {view} | {p['n']} | {_f(p['ik_ok'])} | {_ci_s(p['available'])} | {_ci_s(p['collides_in_truth_given_available'])} | {_f(p['own_when_available'])} |")
            L += [f"S tier available and free in truth {_ci_s(r['reachability']['S']['available_and_free_true'])}; C tier collides in truth given available {_ci_s(r['reachability']['C']['collides_in_truth_given_available'])}; availability by band {json.dumps(r['reachability']['by_band'])}"]
        v = r["value_of_availability"]
        L += ["", f"Value of availability: {v['n_bad']} doubts unresolved or resolved wrongly; a hypothetical view would have resolved {v['hypothetical_resolves']}, rightly {v['hypothetical_resolves_rightly']}; "
              f"unavailable share by band {json.dumps(v['unavailable_by_band'])}, by crowding {json.dumps(v['unavailable_by_crowding'])}",
              f"Cost: {json.dumps(r['cost'])}", ""]
    L += ["## Verdicts", ""]
    for k, v in rep["verdicts"].items():
        L.append(f"- {k}: holds {v['holds']}; {json.dumps(v['detail'])}")
    return "\n".join(L) + "\n"
```

- [ ] **Step 4: Write the report driver**

```python
# pilot/scripts/analyze_observe.py
"""Observe-subtask report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_observe.py --scene1 ../outputs/pilot/observe_scene1 --scene2 ../outputs/pilot/observe_scene2 --out ../outputs/pilot/observe_report
A scene directory without observe.jsonl stops the script with its path."""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.observe_stats import load_rows, report, render_markdown  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene1", default=None); ap.add_argument("--scene2", default=None); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    paths = {s: p for s, p in (("scene1", a.scene1), ("scene2", a.scene2)) if p}
    if not paths:
        raise SystemExit("no scene given: pass --scene1 and/or --scene2, each a directory holding observe.jsonl")
    rows = {}
    for s, p in paths.items():
        f = os.path.join(p, "observe.jsonl")
        if not os.path.isfile(f):
            raise SystemExit(f"missing {f}")
        rows[s] = load_rows(f)
    rep = report(rows)
    with open(a.out + ".json", "w") as f:
        json.dump(rep, f, indent=1, allow_nan=False, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    md = render_markdown(rep)
    with open(a.out + ".md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run the tests to verify they pass, then the report on the smoke outputs**

Run: `pilot/run.sh pytest tests/test_observe_stats.py -q` — expected 5 passed. Then `pilot/run.sh python scripts/analyze_observe.py --scene2 ../outputs/pilot/observe_smoke2 --out ../outputs/pilot/observe_smoke2/report` — expected a markdown report with every table (verdicts all False: scene 1 missing). If a synthetic-row count in the tests disagrees with the implementation by one, fix the test's arithmetic only after checking the row construction by hand; never loosen a verdict threshold.

- [ ] **Step 6: Snapshot**

Run `snap.sh` with the message `observe: statistics and report`.

---

