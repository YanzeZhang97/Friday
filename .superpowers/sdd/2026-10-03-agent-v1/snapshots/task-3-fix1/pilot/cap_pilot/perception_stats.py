"""Pure statistics for the perception regime: Stage A summaries and verdicts, paired Brier and paired run differences."""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr
from cap_pilot.perception import GROSS_ERR_M, WORKING

SLACK = {"cream_cheese_1": 0.0185, "alphabet_soup_1": 0.0085, "tomato_sauce_1": 0.0085}
SIGNALS = ("p_extent_ratio", "p_score_agent", "p_score_wrist", "p_score_gap", "p_n_points")


def load_samples(path) -> pd.DataFrame:
    rows = [json.loads(l) for l in open(path) if l.strip()]
    df = pd.DataFrame([r for r in rows if not r.get("invalid")])
    df["ex"] = df["err_xy"].map(lambda v: v[0] if isinstance(v, list) else np.nan)
    df["ey"] = df["err_xy"].map(lambda v: v[1] if isinstance(v, list) else np.nan)
    return df


def cluster_bootstrap_mean(values, groups, n_boot: int = 1000, seed: int = 0):
    v = np.asarray(values, float); g = np.asarray(groups)
    if len(v) == 0:
        return None, None, None
    ug = np.unique(g); idx = {p: np.flatnonzero(g == p) for p in ug}
    rng = np.random.default_rng(seed); means = []
    for _ in range(n_boot):
        pick = rng.choice(ug, len(ug), replace=True)
        means.append(v[np.concatenate([idx[p] for p in pick])].mean())
    return float(v.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def auc(scores, labels):
    s = np.asarray(scores, float); y = np.asarray(labels, bool)
    if len(y) == 0 or y.all() or (~y).all():
        return None
    r = rankdata(s); n1 = int(y.sum()); n0 = len(y) - n1
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _ok(g: pd.DataFrame) -> pd.DataFrame:
    return g[(~g["failed"].astype(bool)) & g["err_norm"].notna()]


def summarize(df: pd.DataFrame, gross_m: float = GROSS_ERR_M, n_boot: int = 1000, seed: int = 0) -> dict:
    out = {}
    for (view, obj), g in df.groupby(["view", "obj"]):
        ok = _ok(g); ng = ok[ok["err_norm"] <= gross_m]
        rec = {"n": int(len(g)), "n_failed": int(len(g) - len(ok)), "fail_rate": (float(1 - len(ok) / len(g)) if len(g) else None),
               "gross_rate": (float((ok["err_norm"] > gross_m).mean()) if len(ok) else None), "n_nongross": int(len(ng)),
               "time_s": (float(ok["time_s"].mean()) if len(ok) else None)}
        if len(ng):
            bx = cluster_bootstrap_mean(ng["ex"], ng["parent_id"], n_boot, seed); by = cluster_bootstrap_mean(ng["ey"], ng["parent_id"], n_boot, seed + 1)
            var = (float(ng["ex"].var(ddof=1)), float(ng["ey"].var(ddof=1))) if len(ng) > 1 else (None, None)
            ye = ng["yaw_err"].dropna().abs() if "yaw_err" in ng else pd.Series([], dtype=float)
            rec.update({"med_err": float(ng["err_norm"].median()), "p90_err": float(ng["err_norm"].quantile(0.9)), "p95_err": float(ng["err_norm"].quantile(0.95)),
                        "bias_x": bx[0], "bias_x_ci": [bx[1], bx[2]], "bias_y": by[0], "bias_y_ci": [by[1], by[2]], "bias_norm": float(np.hypot(bx[0], by[0])),
                        "bias_along_cam": float(ng["err_along_cam"].mean()), "bias_perp": float(ng["err_perp"].mean()),
                        "sigma_x": (None if var[0] is None else float(np.sqrt(var[0]))), "sigma_y": (None if var[1] is None else float(np.sqrt(var[1]))),
                        "sigma_resid": (None if var[0] is None else float(np.sqrt(0.5 * (var[0] + var[1])))), "z_bias": float(ng["z_err"].mean()),
                        "yaw_err_med_deg": (float(np.degrees(ye.median())) if len(ye) else None), "yaw_err_p90_deg": (float(np.degrees(ye.quantile(0.9))) if len(ye) else None)})
        out[f"{view}|{obj}"] = rec
    return out


def self_signal_auc(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); y = ok["err_norm"] > gross_m; out = {}
    for s in SIGNALS:
        if s not in ok:
            continue
        a = auc(ok[s].fillna(0.0), y)
        out[s] = {"auc": (None if a is None else float(max(a, 1.0 - a))), "direction": (None if a is None else ("+" if a >= 0.5 else "-"))}
    return out


def occlusion_relation(df_view: pd.DataFrame, key: str = "agent", gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); col = f"occluded_frac_{key}"
    ok = ok[ok[col].notna()] if col in ok else ok.iloc[0:0]
    res = {"n": int(len(ok)), "spearman": None, "tercile_gross": [None, None, None], "tercile_med_err": [None, None, None], "tercile_edges": None,
           "n_occluded": int((ok[col] > 0).sum()) if len(ok) else 0, "by_obj": {}}
    for obj, g in ok.groupby("obj"):          # within-object comparison: occluded (fraction > 0) vs unoccluded estimates
        o, u = g[g[col] > 0], g[g[col] <= 0]
        res["by_obj"][obj] = {"n_occluded": int(len(o)), "n_unoccluded": int(len(u)),
                              "gross_occluded": (float((o["err_norm"] > gross_m).mean()) if len(o) else None),
                              "gross_unoccluded": (float((u["err_norm"] > gross_m).mean()) if len(u) else None),
                              "med_err_occluded": (float(o["err_norm"].median()) if len(o) else None), "med_err_unoccluded": (float(u["err_norm"].median()) if len(u) else None)}
    if len(ok) < 10 or ok[col].nunique() < 3:
        return res
    rho = spearmanr(ok[col], ok["err_norm"]).correlation
    res["spearman"] = None if np.isnan(rho) else float(rho)
    try:
        cats, edges = pd.qcut(ok[col], 3, labels=False, retbins=True, duplicates="drop")
    except ValueError:
        return res
    if cats.nunique() == 3:
        res["tercile_edges"] = [float(e) for e in edges]
        res["tercile_gross"] = [float((ok[cats == t]["err_norm"] > gross_m).mean()) for t in range(3)]
        res["tercile_med_err"] = [float(ok[cats == t]["err_norm"].median()) for t in range(3)]
    return res


def closeup_comparison(df: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    home = df[df["view"] == "multiview"].set_index(["layout_id", "k", "obj"])
    close = df[(df["view"] == "closeup") & (df["ik_ok"] == True)].set_index(["layout_id", "k", "obj"])  # noqa: E712
    idx = home.index.intersection(close.index)
    h, c = home.loc[idx], close.loc[idx]

    def block(h, c):
        gh = (h["failed"].astype(bool) | (h["err_norm"].fillna(np.inf) > gross_m)); gc = (c["failed"].astype(bool) | (c["err_norm"].fillna(np.inf) > gross_m))
        return {"n_pairs": int(len(h)), "gross_home": (float(gh.mean()) if len(h) else None), "gross_close": (float(gc.mean()) if len(c) else None),
                "med_home": (float(h["err_norm"].dropna().median()) if h["err_norm"].notna().any() else None),
                "med_close": (float(c["err_norm"].dropna().median()) if c["err_norm"].notna().any() else None),
                "T_look_median": (float(c["T_look"].dropna().median()) if c["T_look"].notna().any() else None)}
    out = block(h, c); out["by_obj"] = {}
    for obj in WORKING:
        sel = [i for i in idx if i[2] == obj]
        if sel:
            out["by_obj"][obj] = block(home.loc[sel], close.loc[sel])
    return out


def cross_object_correlation(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); ok = ok[ok["err_norm"] <= gross_m].copy()
    for ax in ("ex", "ey"):
        ok[ax] = ok[ax] - ok.groupby("obj")[ax].transform("mean")
    pairs, rx, ry, n = {}, [], [], 0
    px = ok.pivot_table(index=["layout_id", "k"], columns="obj", values="ex"); py = ok.pivot_table(index=["layout_id", "k"], columns="obj", values="ey")
    objs = [o for o in WORKING if o in px]
    for i in range(len(objs)):
        for j in range(i + 1, len(objs)):
            a, b = objs[i], objs[j]
            m = px[[a, b]].dropna()
            if len(m) >= 5:
                r1 = float(np.corrcoef(m[a], m[b])[0, 1]); m2 = py[[a, b]].dropna(); r2 = float(np.corrcoef(m2[a], m2[b])[0, 1])
                pairs[f"{a}~{b}"] = {"rx": r1, "ry": r2, "n": int(len(m))}; rx.append(r1); ry.append(r2); n = max(n, len(m))
    return {"rx": (float(np.mean(rx)) if rx else None), "ry": (float(np.mean(ry)) if ry else None), "n": int(n), "pairs": pairs}


def bias_r2(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M):
    ok = _ok(df_view); ng = ok[ok["err_norm"] <= gross_m]
    if len(ng) < 10:
        return None
    e = ng[["ex", "ey"]].to_numpy(float)
    ss_tot = float(((e - e.mean(axis=0)) ** 2).sum())
    resid = e - ng.groupby("obj")[["ex", "ey"]].transform("mean").to_numpy(float)
    return float(1.0 - (resid ** 2).sum() / ss_tot) if ss_tot > 0 else None


def u_equivalence(df_view: pd.DataFrame, gross_m: float = GROSS_ERR_M) -> dict:
    ok = _ok(df_view); ng = ok[ok["err_norm"] <= gross_m]
    var = [0.5 * (g["ex"].var(ddof=1) + g["ey"].var(ddof=1)) for _, g in ng.groupby("obj") if len(g) > 1]
    frac = {}
    for obj, g in ok.groupby("obj"):
        half = 0.5 * SLACK.get(obj, 0.0)
        frac[obj] = float((np.maximum(g["ex"].abs(), g["ey"].abs()) > half).mean())
    return {"sigma_pooled": (float(np.sqrt(np.mean(var))) if var else None), "frac_exceeds_half_slack": frac}


def verdicts(summary: dict, aucs: dict, occl: dict, close: dict) -> dict:
    mv = {k.split("|", 1)[1]: v for k, v in summary.items() if k.startswith("multiview|")}
    pa = False
    for rec in mv.values():
        if rec.get("n_nongross", 0) >= 10 and rec.get("sigma_resid"):
            excl = (not (rec["bias_x_ci"][0] <= 0.0 <= rec["bias_x_ci"][1])) or (not (rec["bias_y_ci"][0] <= 0.0 <= rec["bias_y_ci"][1]))
            pa = pa or (excl and rec["bias_norm"] >= 0.5 * rec["sigma_resid"])
    n_ok = sum(r["n"] - r["n_failed"] for r in mv.values()); n_gross = sum((r["gross_rate"] or 0.0) * (r["n"] - r["n_failed"]) for r in mv.values())
    gross_mv = float(n_gross / n_ok) if n_ok else None
    pa2 = bool(gross_mv is not None and gross_mv >= 0.05 and any(v["auc"] is not None and v["auc"] >= 0.8 for v in aucs.values()))
    tg = occl.get("tercile_gross") or [None, None, None]
    pb = bool((occl.get("spearman") is not None and occl["spearman"] >= 0.3) or
              (tg[0] is not None and tg[2] is not None and tg[2] >= 0.05 and tg[2] >= 2.0 * tg[0]))
    no_worse = (close.get("gross_close") is not None and close.get("gross_home") is not None and close["gross_close"] <= close["gross_home"])
    pc = bool(close.get("n_pairs", 0) > 0 and close.get("T_look_median") is not None and close["T_look_median"] <= 4.0 and no_worse and
              ((close["gross_home"] and close["gross_close"] <= 0.5 * close["gross_home"]) or
               (close["med_home"] and close["med_close"] is not None and close["med_close"] <= 0.7 * close["med_home"])))
    return {"P-a_bias": bool(pa), "P-a_self_diagnosis": pa2, "P-b_occlusion": pb, "P-c_lever": pc, "gross_rate_multiview": gross_mv}


def bias_json(summary: dict) -> dict:
    return {obj: [float(summary[f"multiview|{obj}"].get("bias_x", 0.0) or 0.0), float(summary[f"multiview|{obj}"].get("bias_y", 0.0) or 0.0)]
            for obj in WORKING if f"multiview|{obj}" in summary}


def paired_brier_diff(p_a, p_b, y, groups, n_boot: int = 500, seed: int = 0) -> dict:
    """Brier(a) - Brier(b) per call, parent bootstrap of the mean. Negative = a is better."""
    pa = np.asarray(p_a, float); pb = np.asarray(p_b, float); yy = np.asarray(y, float)
    d = (pa - yy) ** 2 - (pb - yy) ** 2
    m, lo, hi = cluster_bootstrap_mean(d, groups, n_boot, seed)
    return {"point": m, "ci": [lo, hi], "n": int(len(d))}


def paired_run_diff(plans_a: pd.DataFrame, plans_b: pd.DataFrame, lambdas, n_boot: int = 500, seed: int = 0) -> dict:
    """Mean over matched (layout, k, plan) of objective_b - objective_a with a parent bootstrap; objective = success - lam * sim_seconds."""
    key = ["layout_id", "k", "plan"]
    m = plans_a[key + ["parent_id", "success", "sim_seconds"]].merge(plans_b[key + ["success", "sim_seconds"]], on=key, suffixes=("_a", "_b"))
    out = {}
    for lam in lambdas:
        d = (m["success_b"].astype(float) - lam * m["sim_seconds_b"]) - (m["success_a"].astype(float) - lam * m["sim_seconds_a"])
        mean, lo, hi = cluster_bootstrap_mean(d, m["parent_id"], n_boot, seed)
        out[str(lam)] = {"point": mean, "ci": [lo, hi], "n": int(len(d))}
    return out


def render_markdown(rep: dict) -> str:
    L = [f"# Perception Stage A report ({rep['n_states']} states, {rep['n_rows']} rows)", ""]
    for view in rep["views"]:
        L += [f"## View: {view}", "", "| object | n | failed | gross | med err mm | p90 mm | bias x mm [CI] | bias y mm [CI] | along cam mm | sigma mm | z bias mm | yaw err med deg | s/est |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for obj in WORKING:
            r = rep["summary"].get(f"{view}|{obj}")
            if not r:
                continue
            f = lambda v, s=1000.0: "-" if v is None else f"{v*s:.1f}"
            ci = lambda k: "-" if r.get(k) is None else f"[{r[k][0]*1000:+.1f}, {r[k][1]*1000:+.1f}]"
            gross = "-" if r["gross_rate"] is None else f"{r['gross_rate']:.3f}"
            yaw = "-" if r.get("yaw_err_med_deg") is None else f"{r['yaw_err_med_deg']:.1f}"
            ts = "-" if r.get("time_s") is None else f"{r['time_s']:.2f}"
            L.append(f"| {obj} | {r['n']} | {r['n_failed']} | {gross} | {f(r.get('med_err'))} | {f(r.get('p90_err'))} | {f(r.get('bias_x'))} {ci('bias_x_ci')} | {f(r.get('bias_y'))} {ci('bias_y_ci')} | {f(r.get('bias_along_cam'))} | {f(r.get('sigma_resid'))} | {f(r.get('z_bias'))} | {yaw} | {ts} |")
        L.append("")
    L += ["## Structure (multiview)", "", f"- self-signal AUC for gross errors: {rep['self_signal_auc']}", f"- occlusion (agentview): {rep['occlusion']}",
          f"- close-up vs home multiview (paired): {rep['closeup']}", f"- cross-object correlation of bias-removed errors: {rep['cross_object']}",
          f"- variance explained by a per-object constant bias: {rep['bias_r2']}", f"- U-equivalence: {rep['u_equivalence']}", "",
          "## Verdicts", ""] + [f"- {k}: {v}" for k, v in rep["verdicts"].items()]
    return "\n".join(L) + "\n"
