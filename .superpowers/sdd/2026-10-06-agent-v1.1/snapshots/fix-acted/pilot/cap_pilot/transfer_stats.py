"""Pure analysis of the cross-object runs (design Section 4): per-object zero-shot tables, few-shot curves, paired residual
differences between structures, the parametric line's predictions, verdicts B-1..B-4, markdown."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.layouts import ObjectSpec
from cap_pilot.perception_stats import cluster_bootstrap_mean
from cap_pilot.amodal_stats import with_tags, load_learning, load_estimates, GROSS_M

FINGER_OPENING = 0.079
HELD_OUT = ("ketchup_1", "orange_juice_1", "milk_1", "butter_1")
TALL = ("ketchup_1", "orange_juice_1", "milk_1")
BUCKETS = (("0", 0, 0), ("1-5", 1, 5), ("6-10", 6, 10), ("11-20", 11, 20), ("21+", 21, 10**9))


def margin_of(spec: ObjectSpec, box_like: bool) -> float:
    """Half of the per-side finger margin: (opening - width) / 4, width across the closing axis."""
    w = min(spec.half_xy) if box_like else max(spec.half_xy)
    return float((FINGER_OPENING - 2.0 * w) / 4.0)


def _intended_pairs(learn: pd.DataFrame, objs) -> set:
    learn = with_tags(learn)
    if learn.empty:
        return set()
    good = learn[learn["intended_object"].fillna(False).astype(bool) & learn["obj"].isin(list(objs))]
    return set(zip(good["tag"], good["obj"]))


def _intended_estimates(est: pd.DataFrame, learn: pd.DataFrame, objs) -> pd.DataFrame:
    pairs = _intended_pairs(learn, objs)
    sel = est[est["obj"].isin(list(objs)) & est["err_norm"].notna()]
    return sel[[(t, o) in pairs for t, o in zip(sel["tag"], sel["obj"])]]


def bias_from_run(out_dir: str, objs) -> dict:
    """Per object, the median raw error vector (estimate minus truth, xy) over intended-object, non-gross estimates: the privileged ceiling's constant."""
    est, learn = load_estimates(out_dir), load_learning(out_dir)
    sel = _intended_estimates(est, learn, objs)
    sel = sel[sel["err_raw_norm"] < GROSS_M]
    out = {}
    for obj, g in sel.groupby("obj"):
        raw = np.array([[e[0], e[1]] for e in g["err_raw_xy"]])
        out[obj] = [float(np.median(raw[:, 0])), float(np.median(raw[:, 1]))]
    return out


def gain(success, none, priv):
    if success is None or none is None or priv is None or priv - none <= 1e-12:
        return None
    return float((success - none) / (priv - none))


def object_table(runs: dict, obj: str, margin: float, call_ids=None) -> dict:
    """runs: name -> (calls DataFrame or Run, learn, est). Residual over intended-object estimates of `obj`; success over its calls."""
    out = {}
    for name, (r, learn, est) in runs.items():
        calls = r.calls if hasattr(r, "calls") else r
        sel = _intended_estimates(est, learn, [obj])
        c = calls[calls["obj"] == obj]
        if call_ids is not None:
            c = c[c["call_id"].isin(call_ids)]
        out[name] = {"n": int(len(sel)), "median_err": (float(sel["err_norm"].median()) if len(sel) else None),
                     "p90_err": (float(sel["err_norm"].quantile(0.9)) if len(sel) else None),
                     "frac_within": (float((sel["err_norm"] <= margin).mean()) if len(sel) else None),
                     "median_raw": (float(sel["err_raw_norm"].median()) if len(sel) and sel["err_raw_norm"].notna().any() else None),
                     "n_calls": int(len(c)), "success": (float(c["success"].astype(float).mean()) if len(c) else None)}
    return out


def paired_success(calls_a: pd.DataFrame, calls_b: pd.DataFrame, obj: str, call_ids=None, n_boot: int = 500, seed: int = 0) -> dict:
    m = calls_a[calls_a["obj"] == obj][["call_id", "parent_id", "success"]].merge(calls_b[["call_id", "success"]], on="call_id", suffixes=("_a", "_b"))
    if call_ids is not None:
        m = m[m["call_id"].isin(call_ids)]
    if m.empty:
        return {"point": None, "ci": [None, None], "n": 0}
    d = m["success_b"].astype(float) - m["success_a"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d, m["parent_id"], n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(d)), "success_a": float(m["success_a"].mean()), "success_b": float(m["success_b"].mean())}


def paired_err_diff(run_a, run_b, obj: str, n_boot: int = 500, seed: int = 0) -> dict:
    """Corrected error of b minus a on the same estimates (paired by tag: the same layout, perturbation and call) of intended-object grasps in both runs."""
    (_, la, ea), (_, lb, eb) = run_a, run_b
    a = _intended_estimates(ea, la, [obj])[["tag", "layout_id", "err_norm"]]; b = _intended_estimates(eb, lb, [obj])[["tag", "err_norm"]]
    m = a.merge(b, on="tag", suffixes=("_a", "_b"))
    if m.empty:
        return {"point": None, "ci": [None, None], "n": 0}
    d = m["err_norm_b"] - m["err_norm_a"]
    mean, lo, hi = cluster_bootstrap_mean(d, m["layout_id"].str.replace(r"[AB]$", "", regex=True), n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(d))}


def fewshot_curve(learn: pd.DataFrame, est: pd.DataFrame, obj: str, margin: float) -> list:
    """Corrected error and success of `obj`'s grasps bucketed by the number of used observations in its key before each grasp."""
    learn = with_tags(learn)
    rows = learn[(learn["obj"] == obj)].copy()
    if rows.empty:
        return [{"bucket": b, "n": 0, "median_err": None, "frac_within": None, "success": None} for b, _, _ in BUCKETS]
    rows["n_before"] = rows["n"].fillna(0).astype(int) - rows["used"].fillna(False).astype(bool).astype(int)
    e = est[(est["obj"] == obj) & est["err_norm"].notna()][["tag", "err_norm"]]
    rows = rows.merge(e, on="tag", how="left")
    out = []
    for name, lo, hi in BUCKETS:
        g = rows[(rows["n_before"] >= lo) & (rows["n_before"] <= hi)]
        gi = g[g["intended_object"].fillna(False).astype(bool) & g["err_norm"].notna()]
        out.append({"bucket": name, "n": int(len(g)), "n_intended": int(len(gi)), "median_err": (float(gi["err_norm"].median()) if len(gi) else None),
                    "frac_within": (float((gi["err_norm"] <= margin).mean()) if len(gi) else None), "success": (float(g["success"].astype(float).mean()) if len(g) else None),
                    "call_ids": g["call_id"].tolist()})
    return out


def after_observations(learn: pd.DataFrame, calls: pd.DataFrame, est: pd.DataFrame, obj: str, key, n_obs: int = 5, margin: float | None = None) -> dict:
    """The few-shot window: every call on `obj` (planning failures included) from the state after the one in which the key received
    its n_obs-th used observation; success over those calls, corrected error over their intended-object estimates."""
    learn = with_tags(learn)
    used = learn[learn["used"].fillna(False).astype(bool) & learn["key"].apply(lambda k: k is not None and tuple(k) == tuple(key))].sort_values(["state_index", "call_id"], kind="stable") if len(learn) else learn
    if len(used) < n_obs:
        return {"state_from": None, "call_ids": [], "n_calls": 0, "success": None, "n_intended": 0, "median_err": None, "frac_within": None}
    state_from = int(used.iloc[n_obs - 1]["state_index"]) + 1
    c = calls[(calls["obj"] == obj) & (calls["state_index"] >= state_from)]
    ids = set(c["call_id"])
    good = learn[learn["call_id"].isin(ids) & learn["intended_object"].fillna(False).astype(bool)]
    pairs = set(zip(good["tag"], good["obj"]))
    e = est[(est["obj"] == obj) & est["err_norm"].notna()]; e = e[[(t, o) in pairs for t, o in zip(e["tag"], e["obj"])]]
    return {"state_from": state_from, "call_ids": sorted(ids), "n_calls": int(len(c)), "success": (float(c["success"].astype(float).mean()) if len(c) else None),
            "n_intended": int(len(e)), "median_err": (float(e["err_norm"].median()) if len(e) else None),
            "frac_within": (float((e["err_norm"] <= margin).mean()) if len(e) and margin is not None else None)}


def param_prediction(state: dict, hd: float) -> float:
    a, b = state.get("param") or (0.0, 0.0)
    return float(np.clip(a + b * hd, 0.0, 1.0))


def verdicts(rep: dict) -> dict:
    objs = rep["objects"]
    def med(obj, run):
        return (objs.get(obj, {}).get("runs", {}).get(run) or {}).get("median_err")
    def g(obj, run):
        return (objs.get(obj, {}).get("runs", {}).get(run) or {}).get("gain")
    tall = [o for o, d in objs.items() if d.get("tall")]
    b1_flat = med("butter_1", "x_binned_frozen") is not None and med("butter_1", "x_binned_frozen") <= 0.003 and med("butter_1", "x_param_frozen") is not None and med("butter_1", "x_param_frozen") <= 0.003
    b1_global = med("butter_1", "x_global_frozen") is not None and med("butter_1", "x_global_frozen") >= 0.008
    b1 = bool(b1_flat and b1_global)
    b2_binned = all(med(o, "x_binned_frozen") is not None and med(o, "x_none") is not None and abs(med(o, "x_binned_frozen") - med(o, "x_none")) <= 0.002 for o in tall)
    b2_param = all(med(o, "x_param_frozen") is not None and med(o, "x_none") and med(o, "x_param_frozen") <= 0.5 * med(o, "x_none") for o in tall)
    b2_gain = sum(1 for o in tall if (g(o, "x_param_frozen") or -1) >= 0.7) >= 2
    b2 = bool(tall) and b2_binned and b2_param and b2_gain
    fs = rep.get("fewshot", {})
    def few_ok(run):
        return all(((fs.get(run, {}).get(o, {}).get("after5") or {}).get("median_err") or 1.0) <= 0.005 and ((fs.get(run, {}).get(o, {}).get("after5") or {}).get("gain") or -1) >= 0.9 for o in tall)
    b3 = bool(tall) and few_ok("x_binned_online") and few_ok("x_param_online")
    order = all(med(o, "x_param_frozen") is not None and med(o, "x_global_frozen") is not None and med(o, "x_binned_frozen") is not None
                and med(o, "x_param_frozen") < med(o, "x_global_frozen") < med(o, "x_binned_frozen") for o in tall)
    pairs = all(((objs[o].get("pairs") or {}).get("param_vs_binned") or {}).get("ci", [None, None])[1] is not None and objs[o]["pairs"]["param_vs_binned"]["ci"][1] < 0 for o in tall)
    b4 = bool(b1_global and tall and order and pairs)
    return {"B-1": b1, "B-2": b2, "B-3": b3, "B-4": b4}


def _f(v, s=1000.0, nd=1):
    return "-" if v is None else f"{v * s:.{nd}f}"


def render_markdown(rep: dict) -> str:
    L = ["# Amodal corrector: cross-object report", "", f"Scene 2, {rep.get('n_states')} states per run. Parametric line from scene 1: {rep.get('param_line', {}).get('a_b')}", ""]
    for obj, d in rep["objects"].items():
        L += [f"## {obj} (hd {d.get('hd_median') and round(d['hd_median'], 2)}, truth k {d.get('truth_k', {}).get('median') and round(d['truth_k']['median'], 3)}, param prediction {d.get('k_pred') and round(d['k_pred'], 3)}, margin {_f(d.get('margin'))} mm)", "",
              "| run | n intended | raw median mm | corrected median mm | p90 mm | within margin | grasp success (n) | gain |", "|---|---|---|---|---|---|---|---|"]
        for run, r in d["runs"].items():
            L.append(f"| {run} | {r['n']} | {_f(r.get('median_raw'))} | {_f(r.get('median_err'))} | {_f(r.get('p90_err'))} | {'-' if r.get('frac_within') is None else f'{r['frac_within']:.2f}'} | {'-' if r.get('success') is None else f'{r['success']:.3f}'} ({r['n_calls']}) | {'-' if r.get('gain') is None else f'{r['gain']:.2f}'} |")
        if d.get("pairs"):
            L += ["", f"- paired corrected-error differences (mm): {json.dumps({k: (None if v['point'] is None else [round(v['point'] * 1000, 2), [round(x * 1000, 2) for x in v['ci']], v['n']]) for k, v in d['pairs'].items()})}"]
        L.append("")
    L += ["## Few-shot (online runs): by observations in the object's key before the grasp", ""]
    for run, per in rep.get("fewshot", {}).items():
        for obj, c in per.items():
            L.append(f"- {run} / {obj}: " + "; ".join(f"{b['bucket']}: n {b['n']}, err {_f(b.get('median_err'))} mm, success {'-' if b.get('success') is None else round(b['success'], 2)}" for b in c.get("curve", [])) + f"; after 5: {json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in (c.get('after5') or {}).items() if k != 'call_ids'})}")
    L += ["", "## Signal on the new shapes (x_none)", "", "```", json.dumps(rep.get("signal"), indent=1), "```", "", "## Verdicts", ""] + [f"- {k}: {v}" for k, v in rep["verdicts"].items()]
    return "\n".join(L) + "\n"
