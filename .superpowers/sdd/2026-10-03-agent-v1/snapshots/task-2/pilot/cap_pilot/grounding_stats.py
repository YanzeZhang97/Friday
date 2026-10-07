"""Pure statistics for the grounding comparison (design Section 4): rates with parent-cluster CIs, paired differences, confusion
tables, duplicate claims, the agreement detector, truth k per condition, the closed-loop projection, verdicts and markdown."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean, auc
from cap_pilot.amodal_stats import _rows

GROSS_M = 0.03
EPS = 1e-9                                                    # slack on the verdicts' "at most / within" thresholds: a value exactly on one is not decided by float rounding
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
    tagged with the call id otherwise); outcome shares. The 2026-09-30 analysis, formalised. A call whose perception record is not found is
    counted in n_unmatched and in nothing else, so n_calls 0 means that nothing was attributed, not that every estimate was right."""
    per = {p["tag"]: p for p in _rows(os.path.join(run_dir, "perception.jsonl"))}
    calls = _rows(os.path.join(run_dir, "calls.jsonl"))
    n = n_fail = f_tw = f_nb = f_ok = n_unmatched = 0; ok_calls = ok_succ = 0
    for c in calls:
        p = per.get(f"{c['layout_id']}-{c['k']}-est0") if c["call_index"] == 0 else per.get(c["call_id"])
        if p is None:
            n_unmatched += 1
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
            "success": (1.0 - n_fail / n) if n else None, "success_target_ok": (ok_succ / ok_calls) if ok_calls else None, "n_unmatched": n_unmatched}


def projection(att: dict, r_text: float, r_cond: float) -> float:
    """Closed-loop success if the target-wrong failures fell in proportion to the wrong-body rate and recovered at the target-right success rate."""
    removed = 0.0 if r_text <= 0 else max(0.0, 1.0 - r_cond / r_text)
    return float(att["success"] + att["fail_target_wrong"] / att["n_calls"] * removed * att["success_target_ok"])


def _scene_wrong_rate(df: pd.DataFrame, scene: str, cond: str) -> float | None:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond)]
    return float(sel["wrong_body"].mean()) if len(sel) else None


def _scene_median_err(df: pd.DataFrame, scene: str, cond: str) -> float | None:
    """The non-gross median error pooled over every estimate of the scene: the pre-declared C-2 error clause is per scene, not per object."""
    e = df[(df["scene"] == scene) & (df["cond"] == cond) & (~df["gross"])]["err_norm"].dropna()
    return float(e.median()) if len(e) else None


def report(rows_by_scene: dict, attributions: dict) -> dict:
    rows = [r for rs in rows_by_scene.values() for r in rs]
    df = to_frame(rows)
    conds = sorted(df["cond"].unique())
    rep = {"n_rows": int(len(rows)), "conditions": conds, "rates": rates_table(df), "scene_wrong_rate": {}, "scene_median_err": {}, "pairs": {}, "confusion": {}, "duplicates": {}, "detector": {},
           "truth_k": {}, "projection": {}}
    for scene, rs in rows_by_scene.items():
        in_scene = sorted(df[df["scene"] == scene]["cond"].unique())             # a condition can be missing from a scene (--no-2x on one of them): no pairs for it there
        rep["scene_wrong_rate"][scene] = {c: _scene_wrong_rate(df, scene, c) for c in conds}
        rep["scene_median_err"][scene] = {c: _scene_median_err(df, scene, c) for c in conds}
        rep["pairs"][scene] = {obj: {c: paired_diff(df, "T", c, "wrong_body", scene, obj) for c in in_scene if c != "T"} for obj in sorted(df[df["scene"] == scene]["obj"].unique())}
        rep["confusion"][scene] = {c: confusion(df, scene, c) for c in conds}
        rep["duplicates"][scene] = {c: duplicate_claims(df, scene, c) for c in conds}
        rep["detector"][scene] = detector(rs)
        rep["truth_k"][scene] = {c: truth_k_by_object(df[df["scene"] == scene], c) for c in conds}
    for run, att in attributions.items():
        scene = att["scene"]; wrong = rep["scene_wrong_rate"][scene]
        rep["projection"][run] = {"now": att["success"], **{c: projection(att, wrong["T"], wrong[c]) for c in conds if c != "T" and wrong.get("T") is not None and wrong.get(c) is not None}}
    return rep


def verdicts(rep: dict, cond: str = PRIMARY) -> dict:
    """C-1 and C-2 of `cond` against T (the primary, unless an exploratory condition is asked for) and C-3, the detector. Fail closed: a scene of CONFUSABLE or CLEAN that is
    not in the report, a clause whose T or `cond` value does not exist (no estimates, or no non-gross estimates), or a scene of CONFUSABLE without a detector AUC
    makes the verdict False; nothing is skipped."""
    rates = rep["rates"]
    wrong = lambda scene, obj, c: rates.get(scene, {}).get(obj, {}).get(c, {}).get("wrong_body", {}).get("point")
    c1 = {"holds": True, "detail": {}}
    for scene, objs in CONFUSABLE.items():
        if scene not in rates:
            c1["detail"][f"{scene}/missing"] = {"ok": False}; c1["holds"] = False
            continue
        for obj in objs:
            t, p = wrong(scene, obj, "T"), wrong(scene, obj, cond)
            ok = t is not None and p is not None and (p <= 0.5 * t + EPS if t > 0 else p == 0.0)
            c1["detail"][f"{scene}/{obj}"] = {"T": t, cond: p, "ok": ok}; c1["holds"] &= ok
        overall = rep["scene_wrong_rate"].get(scene, {}).get(cond)
        c1["detail"][f"{scene}/all"] = {"wrong_body": overall, "ok": overall is not None and overall <= 0.10 + EPS}; c1["holds"] &= c1["detail"][f"{scene}/all"]["ok"]
    c2 = {"holds": True, "detail": {}}
    for scene, objs in CLEAN.items():
        if scene not in rates:
            c2["detail"][f"{scene}/missing"] = {"ok": False}; c2["holds"] = False
            continue
        for obj in objs:
            t, p = wrong(scene, obj, "T"), wrong(scene, obj, cond)
            ok = t is not None and p is not None and p <= t + 0.02 + EPS
            c2["detail"][f"{scene}/{obj}/wrong_body"] = {"T": t, cond: p, "ok": ok}; c2["holds"] &= ok
        med = rep["scene_median_err"].get(scene, {}); mt, mp = med.get("T"), med.get(cond)                    # pooled over the scene's non-gross estimates, as pre-declared
        ok = mt is not None and mp is not None and abs(mp - mt) <= 0.001 + EPS
        c2["detail"][f"{scene}/median_err"] = {"T": mt, cond: mp, "ok": ok}; c2["holds"] &= ok
        for obj, conds in rates[scene].items():                                                                # the bias along the camera direction stays per object
            bt, bp = conds.get("T", {}).get("bias_d_median"), conds.get(cond, {}).get("bias_d_median")
            ok = bt is not None and bp is not None and abs(bp - bt) <= 0.002 + EPS
            c2["detail"][f"{scene}/{obj}/bias"] = {"T": bt, cond: bp, "ok": ok}; c2["holds"] &= ok
    c3 = {"auc": None, "holds": True, "detail": {}}                                                         # every scene must have an AUC, and the weaker one must clear the bar
    for scene in CONFUSABLE:
        if scene not in rep["detector"]:
            c3["detail"][f"{scene}/missing"] = {"ok": False}; c3["holds"] = False
            continue
        a = rep["detector"][scene].get("auc_outside")
        ok = a is not None and a >= 0.8 - EPS
        c3["detail"][scene] = {"auc": a, "ok": ok}; c3["holds"] &= ok
    aucs = [d["auc"] for d in c3["detail"].values() if d.get("auc") is not None]
    c3["auc"] = min(aucs) if len(aucs) == len(CONFUSABLE) else None                                        # the weaker scene's AUC, only when every scene has one
    return {"C-1": c1, "C-2": c2, "C-3": c3}


def _f(v, nd=3):
    return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{nd}f}"


def render_markdown(rep: dict) -> str:
    v = verdicts(rep); L = ["# Grounding comparison report", "", f"Rows: {rep['n_rows']}. Conditions: {', '.join(rep['conditions'])}. Primary: {PRIMARY}.", ""]
    for scene, objs in rep["rates"].items():
        L += [f"## {scene}: wrong-body rate per prompt and condition (median error of non-gross estimates in mm) f<failed rate>", "", "| prompt | " + " | ".join(rep["conditions"]) + " |", "|---|" + "---|" * len(rep["conditions"])]
        for obj, conds in objs.items():
            L.append(f"| {obj} | " + " | ".join((f"{_f(conds[c]['wrong_body']['point'], 2)} ({_f(1000 * conds[c]['median_err'] if conds[c]['median_err'] is not None else None, 1)}) f{_f(conds[c]['failed']['point'], 2)}" if c in conds else "-") for c in rep["conditions"]) + " |")
        L += ["", f"Scene-wide wrong-body rate: {json.dumps({c: (None if r is None else round(r, 3)) for c, r in rep['scene_wrong_rate'][scene].items()})}",
              f"Duplicate claims: {json.dumps({c: (None if d['rate'] is None else round(d['rate'], 3)) for c, d in rep['duplicates'][scene].items()})}",
              f"Detector A (point outside T's mask): {json.dumps(rep['detector'][scene])}", ""]
        L += ["Confusion (T):", "```", json.dumps(rep["confusion"][scene]["T"], indent=1), "```", f"Confusion ({PRIMARY}):", "```", json.dumps(rep["confusion"][scene].get(PRIMARY, {}), indent=1), "```", ""]
        L += [f"Truth k per object: {json.dumps({c: rep['truth_k'][scene][c] for c in ('T', PRIMARY) if c in rep['truth_k'][scene]})}", ""]
    L += ["## Projection of closed-loop success (not a measurement)", "", "```", json.dumps(rep["projection"], indent=1), "```", "", "## Verdicts", ""]
    for k, d in v.items():
        L.append(f"- {k}: {d.get('holds')}" + (f" auc={_f(d.get('auc'))}" if k == "C-3" else "") + f" {json.dumps(d['detail'])}")
    expl = rep.get("verdicts_exploratory") or {}
    if expl:
        L += ["", "Exploratory C-1 (the primary's rule applied to the other conditions; the stage-2 gate may pass on one of them):", ""]
        L += [f"- C-1 [{c}] (exploratory): {d['holds']} {json.dumps(d['detail'])}" for c, d in expl.items()]
    return "\n".join(L) + "\n"


def paired_success_all(calls_a: pd.DataFrame, calls_b: pd.DataFrame, by_obj: bool = False, n_boot: int = 500, seed: int = 0):
    """Success of b minus a on the same calls (paired by call_id), parent-cluster bootstrap; overall or per grasped object."""
    m = calls_a[["call_id", "parent_id", "success", "obj"]].merge(calls_b[["call_id", "success"]], on="call_id", suffixes=("_a", "_b"))

    def one(g):
        if g.empty:
            return {"point": None, "ci": [None, None], "n": 0}
        d = g["success_b"].astype(float) - g["success_a"].astype(float)
        mean, lo, hi = cluster_bootstrap_mean(d.values, g["parent_id"].values, n_boot, seed)
        return {"point": mean, "ci": [lo, hi], "n": int(len(d)), "success_a": float(g["success_a"].mean()), "success_b": float(g["success_b"].mean())}
    return {obj: one(g) for obj, g in m.groupby("obj")} if by_obj else one(m)


def paired_success_plans(plans_a: pd.DataFrame, plans_b: pd.DataFrame, n_boot: int = 500, seed: int = 0) -> dict:
    """Success of b minus a on the same plans (paired by layout_id, k, plan on Run.plans, whose invalid plans load_run has dropped), parent-cluster bootstrap.
    A plan has an outcome in both runs whether or not its later calls were made, so this pairing keeps the plans whose preparation failed in one run only,
    whose later calls the call pairing drops."""
    key = ["layout_id", "k", "plan"]
    empty = {"point": None, "ci": [None, None], "n": 0, "success_a": None, "success_b": None}
    if plans_a.empty or plans_b.empty:
        return empty
    m = plans_a[key + ["parent_id", "success"]].merge(plans_b[key + ["success"]], on=key, suffixes=("_a", "_b"))
    if m.empty:
        return empty
    a, b = m["success_a"].astype(float), m["success_b"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean((b - a).values, m["parent_id"].values, n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(m)), "success_a": float(a.mean()), "success_b": float(b.mean())}


def _no_nan(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else v


def loop_report(text_dir: str, point_dir: str, scene: str) -> dict:
    """Stage 2 in one scene, point grounding against text grounding: success paired by call (C-4's pairing) and, beside it, by plan; the calls that only one
    run made; both runs' failure attribution with the calls it could not match to a perception record; identity among contacts; truth k per object.
    A rate that does not exist (a run without contact rows) is None, so the report holds no NaN."""
    from cap_pilot.methods import load_run
    from cap_pilot.amodal_stats import load_learning, load_estimates, identity_rate, no_contact_rate, truth_k_by_object as tk_runs
    dirs = {"text": text_dir, "point": point_dir}
    ra, rb = load_run(text_dir), load_run(point_dir)
    att = {n: attribute_calls(d) for n, d in dirs.items()}
    learn = {n: load_learning(d) for n, d in dirs.items()}
    ids_a, ids_b = set(ra.calls["call_id"]), set(rb.calls["call_id"])
    return {"scene": scene, "text": text_dir, "point": point_dir,
            "n_calls": {"text": int(len(ra.calls)), "point": int(len(rb.calls))},
            "n_unmatched": {n: a["n_unmatched"] for n, a in att.items()},
            "n_unpaired_calls": {"text": len(ids_a - ids_b), "point": len(ids_b - ids_a)},
            "paired_success": {"all": paired_success_all(ra.calls, rb.calls), "by_obj": paired_success_all(ra.calls, rb.calls, by_obj=True),
                               "plans": paired_success_plans(ra.plans, rb.plans)},
            "attribution": att,
            "identity": {n: {"identity_rate": _no_nan(identity_rate(l)), "no_contact_rate": _no_nan(no_contact_rate(l))} for n, l in learn.items()},
            "k_truth": {n: tk_runs(load_estimates(d)) for n, d in dirs.items()}}


def _failure_share(att: dict):
    """C-4's share: the failures with the target or a neighbour off its body (wrong body, no body or failed estimate) among the run's failures. None when it
    does not exist: no call was matched to a perception record (n_calls 0), or the run has no failure."""
    if not att["n_calls"] or not att["n_fail"]:
        return None
    return (att["fail_target_wrong"] + att["fail_nb_wrong"]) / att["n_fail"]


def loop_verdict(rep: dict) -> dict:
    """C-4 in one scene: the call-paired success difference has its CI above 0, and the point run's failure share is at most half of the text run's.
    Fails closed: no paired call, or a share that does not exist on either side, makes the verdict False."""
    ps = rep["paired_success"]["all"]
    st, sp = _failure_share(rep["attribution"]["text"]), _failure_share(rep["attribution"]["point"])
    ci_pos = ps["ci"][0] is not None and ps["ci"][0] > 0
    halved = st is not None and sp is not None and sp <= 0.5 * st + EPS
    return {"ci_above_zero": bool(ci_pos), "share_text": st, "share_point": sp, "share_halved": bool(halved), "holds": bool(ci_pos and halved)}


def render_loop_markdown(reps: dict) -> str:
    L = ["# Grounding in the closed loop", ""]
    for scene, rep in reps.items():
        v = loop_verdict(rep); ps, pp = rep["paired_success"]["all"], rep["paired_success"]["plans"]
        nc, nu, up = rep["n_calls"], rep["n_unmatched"], rep["n_unpaired_calls"]
        L += [f"## {scene}: {os.path.basename(rep['text'])} vs {os.path.basename(rep['point'])} ({ps['n']} paired calls; text run {nc['text']} calls, point run {nc['point']} calls)", "",
              f"Paired success point minus text, by call: {_f(ps['point'])} [{_f(ps['ci'][0])}, {_f(ps['ci'][1])}] (text {_f(ps.get('success_a'))}, point {_f(ps.get('success_b'))}; "
              f"{ps['n']} calls); unpaired calls: text {up['text']}, point {up['point']}",
              f"Paired success point minus text, by plan: {_f(pp['point'])} [{_f(pp['ci'][0])}, {_f(pp['ci'][1])}] (text {_f(pp['success_a'])}, point {_f(pp['success_b'])}; {pp['n']} plans)",
              "", "| object | point minus text | CI | n |", "|---|---|---|---|"]
        for obj, d in rep["paired_success"]["by_obj"].items():
            L.append(f"| {obj} | {_f(d['point'])} | [{_f(d['ci'][0])}, {_f(d['ci'][1])}] | {d['n']} |")
        L += ["", f"Calls without a perception record (not attributed): text {nu['text']} of {nc['text']}, point {nu['point']} of {nc['point']}",
              f"Failure attribution: text {json.dumps(rep['attribution']['text'])}", f"Failure attribution: point {json.dumps(rep['attribution']['point'])}",
              f"Identity-error rate among contacts and no-contact rate: {json.dumps(rep['identity'])}", f"Truth k per object: {json.dumps(rep['k_truth'])}",
              f"C-4: holds {v['holds']}, ci_above_zero {v['ci_above_zero']}, share_text {_f(v['share_text'])}, share_point {_f(v['share_point'])}, share_halved {v['share_halved']}", ""]
    return "\n".join(L) + "\n"
