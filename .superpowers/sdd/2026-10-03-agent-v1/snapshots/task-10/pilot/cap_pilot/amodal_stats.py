"""Pure analysis of the online amodal-corrector runs (design Section 8): paired learning curves, k trajectories, truth k,
residuals, signal accuracy, verdicts, markdown."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean
from cap_pilot.amodal import HD_EDGES, ELEV_EDGES

HALF_SLACK = {"cream_cheese_1": 0.00925, "alphabet_soup_1": 0.00425, "tomato_sauce_1": 0.00425}
CANS = ("alphabet_soup_1", "tomato_sauce_1")
GROSS_M = 0.03


def _rows(path):
    return [json.loads(l) for l in open(path) if l.strip()] if os.path.exists(path) else []


def with_tags(learn: pd.DataFrame) -> pd.DataFrame:
    """The perception tag of the estimate a learning row planned on: est0 for first calls, the call id otherwise."""
    if learn.empty or "tag" in learn.columns:
        return learn
    learn = learn.copy()
    learn["tag"] = [f"{r.layout_id}-{r.k}-est0" if int(r.call_index) == 0 else r.call_id for r in learn.itertuples()]
    return learn


def load_learning(out_dir: str) -> pd.DataFrame:
    return with_tags(pd.DataFrame(_rows(os.path.join(out_dir, "learning.jsonl"))))


def key_of_shape(shape: dict | None, hd_edges=HD_EDGES, elev_edges=ELEV_EDGES):
    """The binned key of a shape (the corrector's default edges), for runs that carried no corrector."""
    if not shape or shape.get("hd") is None or shape.get("elev_deg") is None:
        return None
    hd, el = float(shape["hd"]), float(shape["elev_deg"])
    return ["flat" if hd < hd_edges[0] else ("medium" if hd < hd_edges[1] else "tall"), "low" if el < elev_edges[0] else ("mid" if el < elev_edges[1] else "high")]


def load_estimates(out_dir: str) -> pd.DataFrame:
    rows = []
    for p in _rows(os.path.join(out_dir, "perception.jsonl")):
        for obj, e in p["estimates"].items():
            sh = e.get("shape") or {}
            err = e.get("err_xy"); raw = e.get("err_raw_xy")
            rows.append({"tag": p["tag"], "layout_id": p["layout_id"], "k": p["k"], "state_index": p.get("state_index"), "obj": obj, "key": (e.get("key") or key_of_shape(sh)),
                         "k_used": e.get("k_used"), "n_key": e.get("n_key"), "k_true": e.get("k_true"), "failed": e.get("failed"),
                         "err_norm": None if err is None else float(np.hypot(*err)), "err_raw_norm": None if raw is None else float(np.hypot(*raw)),
                         "err_xy": err, "err_raw_xy": raw, "hd": sh.get("hd"), "D": sh.get("D"), "H": sh.get("H"), "elev_deg": sh.get("elev_deg"), "top_visible": sh.get("top_visible"), "cam": sh.get("cam")})
    return pd.DataFrame(rows)


def windows(n: int, n_windows: int = 6) -> list:
    edges = np.linspace(0, n, n_windows + 1).round().astype(int)
    return [(int(edges[i]), int(edges[i + 1])) for i in range(n_windows)]


def _merge(run: pd.DataFrame, none: pd.DataFrame, priv: pd.DataFrame) -> pd.DataFrame:
    key = ["layout_id", "k", "plan"]
    m = run[key + ["parent_id", "state_index", "success"]].merge(none[key + ["success"]].rename(columns={"success": "success_none"}), on=key)
    return m.merge(priv[key + ["success"]].rename(columns={"success": "success_priv"}), on=key)


def _gain(m: pd.DataFrame):
    s_run, s_none, s_priv = float(m["success"].mean()), float(m["success_none"].mean()), float(m["success_priv"].mean())
    gain = None if s_priv - s_none <= 1e-12 else float((s_run - s_none) / (s_priv - s_none))
    return s_run, s_none, s_priv, gain


def paired_windows(run, none, priv, n_windows: int = 6) -> list:
    m = _merge(run, none, priv); n_states = int(run["state_index"].max()) + 1
    out = []
    for lo, hi in windows(n_states, n_windows):
        w = m[(m["state_index"] >= lo) & (m["state_index"] < hi)]
        s_run, s_none, s_priv, gain = _gain(w) if len(w) else (None, None, None, None)
        out.append({"window": [lo, hi], "n": int(len(w)), "success_run": s_run, "success_none": s_none, "success_priv": s_priv, "gain": gain})
    return out


def final_third(run, none, priv, n_boot: int = 500, seed: int = 0) -> dict:
    m = _merge(run, none, priv); n_states = int(run["state_index"].max()) + 1
    w = m[m["state_index"] >= n_states - n_states // 3]
    if w.empty:
        return {"n": 0, "states": [int(n_states - n_states // 3), int(n_states)], "success_run": None, "success_none": None, "success_priv": None, "gain": None,
                "diff_none": {"point": None, "ci": [None, None]}, "diff_priv": {"point": None, "ci": [None, None]}}
    s_run, s_none, s_priv, gain = _gain(w)
    d = w["success"].astype(float) - w["success_none"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d, w["parent_id"], n_boot, seed)
    dp = w["success"].astype(float) - w["success_priv"].astype(float)
    mp, lp, hp = cluster_bootstrap_mean(dp, w["parent_id"], n_boot, seed)
    return {"n": int(len(w)), "states": [int(n_states - n_states // 3), int(n_states)], "success_run": s_run, "success_none": s_none, "success_priv": s_priv, "gain": gain,
            "diff_none": {"point": mean, "ci": [lo, hi]}, "diff_priv": {"point": mp, "ci": [lp, hp]}}


def paired_diff_on_states(plans_a, plans_b, states, n_boot: int = 500, seed: int = 0) -> dict:
    """Mean over matched (layout, k, plan) on the given state indices of success_b - success_a, parent bootstrap."""
    key = ["layout_id", "k", "plan"]
    m = plans_a[key + ["parent_id", "state_index", "success"]].merge(plans_b[key + ["success"]], on=key, suffixes=("_a", "_b"))
    m = m[m["state_index"].isin(states)]
    d = m["success_b"].astype(float) - m["success_a"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d, m["parent_id"], n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(d)), "success_a": float(m["success_a"].mean()), "success_b": float(m["success_b"].mean())}


def k_trajectory(learn: pd.DataFrame, key) -> list:
    if learn.empty:
        return []
    sel = learn[learn["used"].fillna(False).astype(bool) & learn["key"].apply(lambda k: k is not None and tuple(k) == tuple(key))]
    return [(int(r["n"]), float(r["k_after"])) for _, r in sel.sort_values("state_index", kind="stable").iterrows()]


def settles_within(traj: list, k_true: float, tol: float = 0.05, from_n: int = 20) -> dict:
    """ok: every deviation from the `from_n`-th observation on is within tol. n_first_within: the first observation within tol.
    n_settled: the first observation from which every later one stays within tol (None if it never settles)."""
    devs = [(n, abs(k - k_true)) for n, k in traj]
    after = [d for n, d in devs if n >= from_n]
    first = next((n for n, d in devs if d <= tol), None)
    settled = next((devs[i][0] for i in range(len(devs)) if all(d <= tol for _, d in devs[i:])), None)
    return {"ok": bool(after) and max(after) <= tol, "n_first_within": first, "n_settled": settled, "max_dev_after": (max(after) if after else None),
            "n_total": len(traj), "k_true": k_true, "k_last": (traj[-1][1] if traj else None)}


def truth_k(estimates: pd.DataFrame, key) -> dict:
    if estimates.empty:
        return {"median": None, "n": 0, "iqr": None}
    sel = estimates[estimates["key"].apply(lambda k: k is not None and tuple(k) == tuple(key)) & estimates["k_true"].notna() & (estimates["err_raw_norm"] < GROSS_M)]
    return {"median": (float(sel["k_true"].median()) if len(sel) else None), "n": int(len(sel)),
            "iqr": (float(sel["k_true"].quantile(0.75) - sel["k_true"].quantile(0.25)) if len(sel) else None)}


def truth_k_by_object(estimates: pd.DataFrame) -> dict:
    out = {}
    if estimates.empty:
        return out
    for obj, g in estimates[estimates["k_true"].notna() & (estimates["err_raw_norm"] < GROSS_M)].groupby("obj"):
        out[obj] = {"median": float(g["k_true"].median()), "n": int(len(g)), "hd_median": (float(g["hd"].median()) if g["hd"].notna().any() else None)}
    return out


def residual_metrics(estimates: pd.DataFrame, learn: pd.DataFrame, objs, states, half_slack: float) -> dict:
    """Corrected error of the estimates whose grasp closed on the intended object, on the given states."""
    learn = with_tags(learn)
    good = learn[learn["intended_object"].fillna(False).astype(bool) & learn["obj"].isin(objs)] if len(learn) else learn
    pairs = set(zip(good["tag"], good["obj"])) if len(good) else set()          # the estimate the grasp of THAT object planned on
    sel = estimates[estimates["obj"].isin(objs) & estimates["state_index"].isin(states) & estimates["err_norm"].notna()]
    sel = sel[[(t, o) in pairs for t, o in zip(sel["tag"], sel["obj"])]]
    if sel.empty:
        return {"n": 0, "median_err": None, "p90_err": None, "frac_within": None, "median_raw": None}
    return {"n": int(len(sel)), "median_err": float(sel["err_norm"].median()), "p90_err": float(sel["err_norm"].quantile(0.9)),
            "frac_within": float((sel["err_norm"] <= half_slack).mean()), "median_raw": float(sel["err_raw_norm"].median())}


def signal_accuracy(learn: pd.DataFrame) -> dict:
    if learn.empty:
        return {"n": 0, "mad_all": None, "mad_clean": None, "n_clean": 0, "p90_all": None}
    sel = learn[learn["residual_u"].notna() & learn["true_residual_u"].notna()]
    if "intended_object" in sel.columns:
        sel = sel[sel["intended_object"].fillna(True).astype(bool)]
    dev = (sel["residual_u"] - sel["true_residual_u"]).abs()
    clean = dev[~sel["contact_at_start"].astype(bool)]
    return {"n": int(len(sel)), "mad_all": (float(dev.median()) if len(dev) else None), "mad_clean": (float(clean.median()) if len(clean) else None),
            "n_clean": int(len(clean)), "p90_all": (float(dev.quantile(0.9)) if len(dev) else None)}


def signal_bias_along_d(learn: pd.DataFrame, objs=None) -> dict:
    """Signed error of the contact-derived centre along the camera direction (positive = toward the camera), over grasps whose closing
    axis carries the bias (|d.u| >= 0.5) on the intended object: median of (residual_u - true_residual_u) * sign(du); also the
    per-row median of k_obs - k_true where both exist."""
    if learn.empty:
        return {"n": 0, "median_along_d": None, "median_along_d_clean": None, "n_clean": 0, "k_obs_minus_k_true_median": None}
    sel = learn[learn["residual_u"].notna() & learn["true_residual_u"].notna() & learn["du"].notna() & (learn["du"].abs() >= 0.5)]
    if "intended_object" in sel.columns:
        sel = sel[sel["intended_object"].fillna(True).astype(bool)]
    if objs is not None:
        sel = sel[sel["obj"].isin(list(objs))]
    along = (sel["residual_u"] - sel["true_residual_u"]) * np.sign(sel["du"])
    clean = along[~sel["contact_at_start"].astype(bool)]
    kk = sel[sel["k_obs"].notna() & sel["k_true"].notna()] if "k_obs" in sel.columns else sel.iloc[0:0]
    return {"n": int(len(sel)), "median_along_d": (float(along.median()) if len(along) else None), "median_along_d_clean": (float(clean.median()) if len(clean) else None),
            "n_clean": int(len(clean)), "k_obs_minus_k_true_median": (float((kk["k_obs"] - kk["k_true"]).median()) if len(kk) else None)}


def identity_rate(learn: pd.DataFrame) -> float:
    """Executed grasps that touched something other than the intended object, among grasps that touched anything."""
    if learn.empty:
        return float("nan")
    sel = learn[learn["intended_object"].notna() & learn["residual_u"].notna()]
    return float(1.0 - sel["intended_object"].astype(bool).mean()) if len(sel) else float("nan")


def no_contact_rate(learn: pd.DataFrame) -> float:
    """Executed grasps whose fingers touched nothing while closing (the estimate pointed at empty table)."""
    if learn.empty:
        return float("nan")
    sel = learn[learn["intended_object"].notna()]
    return float(sel["residual_u"].isna().mean()) if len(sel) else float("nan")


def object_success(calls_a: pd.DataFrame, calls_b: pd.DataFrame, n_boot: int = 500, seed: int = 0) -> dict:
    """Per grasped object, paired (by call_id) success of b minus a with a parent bootstrap."""
    m = calls_a[["call_id", "obj", "parent_id", "success"]].merge(calls_b[["call_id", "success"]], on="call_id", suffixes=("_a", "_b"))
    out = {}
    for obj, g in m.groupby("obj"):
        d = g["success_b"].astype(float) - g["success_a"].astype(float)
        mean, lo, hi = cluster_bootstrap_mean(d, g["parent_id"], n_boot, seed)
        out[obj] = {"point": mean, "ci": [lo, hi], "n": int(len(g)), "success_a": float(g["success_a"].mean()), "success_b": float(g["success_b"].mean())}
    return out


def verdicts(rep: dict) -> dict:
    runs = rep["runs"]
    binned = [r for n, r in runs.items() if n.startswith("o_binned")]
    a1 = bool(binned) and all(r["final"]["gain"] is not None and r["final"]["gain"] >= 0.8 and r["final"]["diff_none"]["ci"][0] is not None and r["final"]["diff_none"]["ci"][0] > 0 for r in binned)
    a2 = bool(binned) and all(bool(r.get("settle", {}).get("ok")) for r in binned)
    st = rep.get("structure") or {}
    a3 = bool(st) and st["binned_minus_global"]["ci"][0] > 0 and any(v["ci"][1] < 0 for v in st.get("object_harmed", {}).values())
    res = rep.get("residual") or {}
    a4 = bool(res) and res["binned"]["median_err"] is not None and res["binned"]["median_err"] <= 0.005 and bool(res["priv"]["frac_within"]) \
        and res["binned"]["frac_within"] >= 0.9 * res["priv"]["frac_within"]
    sa = rep.get("signal_accuracy") or {}
    a6 = bool(sa) and sa.get("mad_all") is not None and sa["mad_all"] <= 0.002 and sa.get("mad_clean") is not None and sa["mad_clean"] <= 0.001
    ne = rep.get("neutral") or {}
    within = lambda d: d is not None and (abs(d["point"]) <= 0.03 or d["ci"][0] <= 0.0 <= d["ci"][1])
    a7 = bool(ne) and within(ne.get("none_vs_p_raw")) and within(ne.get("priv_vs_p_corr"))
    return {"A-1": bool(a1), "A-2": bool(a2), "A-3": bool(a3), "A-4": bool(a4), "A-6": bool(a6), "A-7": bool(a7)}


def _f(v, nd=3):
    return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{nd}f}"


def _ci(d) -> str:
    if not d or d.get("point") is None:
        return "-"
    return f"{d['point']:+.3f} [{d['ci'][0]:+.3f}, {d['ci'][1]:+.3f}]"


def render_markdown(rep: dict) -> str:
    names = list(rep["runs"])
    L = ["# Amodal corrector report", "", f"States per run: {rep.get('n_states')}. Truth k (o_none, non-gross): {json.dumps(rep.get('truth_k'))}; by object: {json.dumps(rep.get('truth_k_by_object'))}", "",
         "## Learning curves: success per window (gain fraction), with none / priv on the same states", ""]
    L.append("| window | " + " | ".join(names) + " | none | priv |"); L.append("|---|" + "---|" * (len(names) + 2))
    ref = rep["runs"][names[0]]["windows"]
    for i, w0 in enumerate(ref):
        cells = []
        for n in names:
            w = rep["runs"][n]["windows"][i]
            cells.append(f"{_f(w['success_run'])} ({_f(w['gain'], 2)})")
        L.append(f"| {w0['window'][0]}-{w0['window'][1]} | " + " | ".join(cells) + f" | {_f(w0['success_none'])} | {_f(w0['success_priv'])} |")
    L += ["", "## Final third", "", "| run | success | none | priv | gain | diff vs none [CI] | diff vs priv [CI] |", "|---|---|---|---|---|---|---|"]
    for n in names:
        f = rep["runs"][n]["final"]
        L.append(f"| {n} | {_f(f['success_run'])} | {_f(f['success_none'])} | {_f(f['success_priv'])} | {_f(f['gain'], 2)} | {_ci(f['diff_none'])} | {_ci(f['diff_priv'])} |")
    L += ["", "## k per key", ""]
    for n in names:
        r = rep["runs"][n]
        L.append(f"- {n}: final k {json.dumps(r.get('k_final'))}; observations {json.dumps(r.get('n_obs'))}; settle (cans' key) {json.dumps(r.get('settle'))}; identity-error rate {_f(r.get('identity_rate'))}; gate reasons {json.dumps(r.get('reasons'))}")
    L += ["", "## Residuals (cans, intended object, final third)", "", "```", json.dumps(rep.get("residual"), indent=1), "```", "",
          "## Structure, signal, neutrality", "", "```", json.dumps({"structure": rep.get("structure"), "bandit": rep.get("bandit"), "param": rep.get("param"),
                                                                       "signal_accuracy": rep.get("signal_accuracy"), "signal_bias_along_d": rep.get("signal_bias"), "neutral": rep.get("neutral")}, indent=1), "```", "",
          "## Verdicts", ""] + [f"- {k}: {v}" for k, v in rep["verdicts"].items()]
    return "\n".join(L) + "\n"
