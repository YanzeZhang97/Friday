"""Statistics of the agent v1.2 evaluation chain (`docs/capability-agent-v12-predeclaration.md`; B's frozen amendment set
`docs/capability-agent-v12-predeclaration-amendments-B.md` sections B-D and G). Units: a state is (layout_id, k); the episode of a state is the plan
the agent chose (plans.jsonl `chosen_plan`); the forced-branch arms (Fullforced, B1) keep their three plan rows and enter the per-state tables with the
direct plan, flagged. Success per state is the chosen episode's truth success (plans.eval `success`). Questions and time per episode come from the
agent-visible plans.jsonl; the agent's own time from the steps' actions (agent_stats.agent_time). Paired differences merge on (layout_id, k) - a k = 1
arm pairs with Full's k = 0 states - with a parent-cluster bootstrap. Gates G-1..G-6 as the page (fail closed, inclusive, float tolerance 1e-9).
Amendment B: matched comparisons on the frontier never-ask / ask-if-contested / always-ask by linear interpolation, successes per hour. Section G:
each prediction checked mechanically, a miss printed as MISS. Memory content (G-6) through memory_stats; C4 through the stamps read rule offline."""
from __future__ import annotations
import json, os, re
import numpy as np
import pandas as pd
from cap_pilot import agent_stats as AS
from cap_pilot.perception_stats import cluster_bootstrap_mean
from cap_pilot.agent.stamps import read_rule

ARMS = ("Full", "Fullrep", "Fullforced", "B1", "Frozenall", "Commission", "Commission2", "noT", "noE", "A0", "neverask", "alwaysask", "askcontest", "oracleid")
ARM_QUESTION = {"Full": "headline", "Fullrep": "noise floor", "Fullforced": "continuity with v1.1 (per plan)", "B1": "open-loop precedent", "Frozenall": "C2: declared priors, nothing learned",
                "Commission": "parameters measured once (v1.1 store, frozen)", "Commission2": "parameters measured once (v1.1 store, frozen; loader of amendment 2)", "noT": "tool entries frozen", "noE": "no binding or exemplar reuse", "A0": "value of recovery",
                "neverask": "the frontier's left end (abstains)", "alwaysask": "the frontier's right end", "askcontest": "KnowNo's rule on our belief", "oracleid": "identity ceiling (evaluation only)"}
FRONTIER = ("neverask", "askcontest", "alwaysask")
SCENES = ("scene1", "scene2")
STATE = ["layout_id", "k"]
N_BOOT, SEED, EPS = 2000, 20261011, 1e-9
GATES = {"G-2": {"wrong_per_thousand_max": 5.0, "right_before_act_min": 0.99}, "G-3": {"m": 0.03}, "G-4": {"zero": 0.0}, "G-6": {"gap": 0.10, "bin_n_min": 20, "min_n": 20}}
LAMBDAS = (60.0, 150.0, 300.0, 1000.0)
PRIORS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent", "priors_v1.json")


def _rows(path):
    return [json.loads(l) for l in open(path) if l.strip()] if os.path.exists(path) else []


def load_arm(dir_: str) -> dict:
    """agent_stats.load_run plus the raw rows (memory_stats reads lists) and the store directory."""
    run = AS.load_run(dir_)
    for name in ("steps", "steps_eval", "plans", "plans_eval"):
        run[name + "_rows"] = _rows(os.path.join(dir_, name.replace("_eval", ".eval") + ".jsonl"))
    run["store_dir"] = os.path.join(dir_, "store")
    return run


def _ci(vals, groups, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    v = np.asarray(vals, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def episodes(run: dict) -> dict:
    """{'per_state': one row per state (the chosen plan; the direct plan for forced-branch arms), 'per_plan': every plan row, 'per_state_plan': how}."""
    pe, pl, s, se = run["plans_eval"], run["plans"], run["steps"], run["steps_eval"]
    key = STATE + ["plan"]
    if pe.empty:
        return {"per_state": pd.DataFrame(), "per_plan": pd.DataFrame(), "per_state_plan": "no rows"}
    if pe.duplicated(key).any():
        raise ValueError(f"duplicate (layout_id, k, plan) rows in plans.eval.jsonl: {pe[pe.duplicated(key)][key].head(3).to_dict('records')}")
    cols_pe = [c for c in ("parent_id", "state_index", "success", "raw_success", "side_effect_violation", "n_calls_attempted", "outcomes_agent") if c in pe]
    cols_pl = [c for c in ("questions", "time_s", "n_calls", "chosen_plan") if c in pl]
    m = pe[key + cols_pe].merge(pl[key + cols_pl], on=key, how="left")
    if len(s):
        sa = s.assign(agent_time=s["actions"].apply(AS.agent_time)).groupby(key).agg(agent_time=("agent_time", "sum"), acted=("acted", "any"), abstained=("abstained", "any"),
                                                                                       raised=("raised", "any"), n_steps=("call_id", "size")).reset_index()
        m = m.merge(sa, on=key, how="left")
    if len(se):
        def right(v):
            vals = [x for x in v if x is not None and not (isinstance(x, float) and np.isnan(x))]
            return float(all(bool(x) for x in vals)) if vals else np.nan
        ea = se.groupby(key).agg(wrong=("acted_on_wrong", lambda v: int(sum(bool(x) for x in v))), right_before_act=("target_right_before_act", right)).reset_index()
        m = m.merge(ea, on=key, how="left")
    per_plan = m.copy()
    if "chosen_plan" in m and m["chosen_plan"].notna().any():
        st, how = m[m["plan"] == m["chosen_plan"]], "chosen"
    elif m.groupby(STATE)["plan"].nunique().max() > 1:
        st, how = m[m["plan"] == "direct"], "direct (forced branches; per-plan numbers beside)"
    else:
        st, how = m, "single plan"
    return {"per_state": st.reset_index(drop=True), "per_plan": per_plan, "per_state_plan": how}


def arm_metrics(ep: pd.DataFrame, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    if ep.empty:
        return {"n_states": 0}
    g = ep["parent_id"]
    out = {"n_states": int(len(ep)), "k": sorted(int(k) for k in ep["k"].unique()), "success": _ci(ep["success"].astype(float), g, n_boot, seed),
           "questions": _ci(ep["questions"].astype(float), g, n_boot, seed), "time_s": _ci(ep["time_s"].astype(float), g, n_boot, seed), "time_median_s": float(ep["time_s"].median()),
           "successes_per_hour": (float(3600 * ep["success"].astype(float).sum() / ep["time_s"].sum()) if ep["time_s"].sum() > 0 else None)}
    if "agent_time" in ep:
        out["agent_time_s"] = _ci(ep["agent_time"].astype(float), g, n_boot, seed); out["agent_time_median_s"] = float(ep["agent_time"].median())
        out["share_without_act"] = float((~ep["acted"].astype(bool)).mean()); out["n_steps"] = int(ep["n_steps"].sum())
    if "wrong" in ep:
        out["wrong_count"] = int(ep["wrong"].sum()); out["wrong_per_thousand"] = (float(1000 * ep["wrong"].sum() / ep["n_steps"].sum()) if ep.get("n_steps") is not None and ep["n_steps"].sum() > 0 else None)
        r = ep["right_before_act"]; out["right_before_act"] = _ci(r[r.notna()], ep.loc[r.notna(), "parent_id"], n_boot, seed)
    return out


def paired(ep_a: pd.DataFrame, ep_b: pd.DataFrame, cols=("success", "questions", "time_s", "agent_time"), n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """a minus b on the states both arms ran, (layout_id, k): a k = 1 arm meets Full's k = 0 states only."""
    cols = [c for c in cols if c in ep_a and c in ep_b]
    if ep_a.empty or ep_b.empty:
        return {"n_pairs": 0, "k": [], **{c: {"point": None, "ci": [None, None], "n": 0} for c in cols}}
    m = ep_a[STATE + ["parent_id"] + cols].merge(ep_b[STATE + cols], on=STATE, suffixes=("_a", "_b"))
    out = {"n_pairs": int(len(m)), "k": sorted(int(k) for k in m["k"].unique()) if len(m) else []}
    for c in cols:
        out[c] = _ci(m[c + "_a"].astype(float) - m[c + "_b"].astype(float), m["parent_id"], n_boot, seed) if len(m) else {"point": None, "ci": [None, None], "n": 0}
    return out


def noise_floor(full: pd.DataFrame, rep: pd.DataFrame) -> dict:
    """δ = |success(Full) − success(Full-rep)| on the shared states, and the share of states with the same chosen plan and the same agent outcomes."""
    if full.empty or rep.empty:
        return {"delta": None, "n": 0, "decision_identical_share": None}
    m = full[STATE + ["success", "plan", "outcomes_agent"]].merge(rep[STATE + ["success", "plan", "outcomes_agent"]], on=STATE, suffixes=("_a", "_b"))
    if not len(m):
        return {"delta": None, "n": 0, "decision_identical_share": None}
    same = (m["plan_a"] == m["plan_b"]) & (m["outcomes_agent_a"].apply(json.dumps) == m["outcomes_agent_b"].apply(json.dumps))
    return {"delta": float(abs(m["success_a"].astype(float).mean() - m["success_b"].astype(float).mean())), "n": int(len(m)), "decision_identical_share": float(same.mean()),
            "success_full": float(m["success_a"].astype(float).mean()), "success_rep": float(m["success_b"].astype(float).mean())}


def question_slope(ep: pd.DataFrame, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """Least-squares slope of questions per episode against the episode index within the home (state_index), bootstrap over parents."""
    if ep.empty or len(ep) < 3 or ep["state_index"].nunique() < 2:
        return {"slope": None, "ci": [None, None], "n": int(len(ep))}
    x = ep["state_index"].astype(float).to_numpy(); y = ep["questions"].astype(float).to_numpy(); par = ep["parent_id"].to_numpy()

    def fit(ix):
        xx, yy = x[ix], y[ix]
        return float(np.polyfit(xx, yy, 1)[0]) if len(np.unique(xx)) > 1 else np.nan
    ug = np.unique(par); idx = {p: np.flatnonzero(par == p) for p in ug}; rng = np.random.default_rng(seed); boots = []
    for _ in range(n_boot):
        pick = rng.choice(ug, len(ug), replace=True); boots.append(fit(np.concatenate([idx[p] for p in pick])))
    slope = fit(np.arange(len(x)))
    return {"slope": slope, "per_100_episodes": 100 * slope, "ci": [float(np.nanpercentile(boots, 2.5)), float(np.nanpercentile(boots, 97.5))], "n": int(len(ep))}


def interp(xs, ys, x):
    """Piecewise-linear y at x over the points (xs, ys) sorted by x, duplicates averaged; None outside [min x, max x]."""
    pts = {}
    for a, b in zip(xs, ys):
        pts.setdefault(float(a), []).append(float(b))
    xs2 = sorted(pts); ys2 = [float(np.mean(pts[a])) for a in xs2]
    if x is None or not xs2 or x < xs2[0] - EPS or x > xs2[-1] + EPS:
        return None
    return float(np.interp(x, xs2, ys2))


def matched(metrics: dict) -> dict:
    """Amendment B: the baseline frontier never-ask → ask-if-contested → always-ask (questions, success, seconds per episode) read at Full's success, at
    Full's questions and at Full's time by linear interpolation; None when Full lies outside the frontier's range (then the nearest point is the reading)."""
    pts = [(a, metrics[a]["questions"]["point"], metrics[a]["success"]["point"], metrics[a]["time_s"]["point"]) for a in FRONTIER if metrics.get(a, {}).get("n_states")]
    F = metrics.get("Full")
    if len(pts) < 2 or not F or not F.get("n_states"):
        return {"available": False, "points": pts}
    q_f, s_f, t_f = F["questions"]["point"], F["success"]["point"], F["time_s"]["point"]
    q_at_s = interp([p[2] for p in pts], [p[1] for p in pts], s_f); t_at_s = interp([p[2] for p in pts], [p[3] for p in pts], s_f)
    s_at_q = interp([p[1] for p in pts], [p[2] for p in pts], q_f); s_at_t = interp([p[3] for p in pts], [p[2] for p in pts], t_f)
    return {"available": True, "points": pts, "full": {"questions": q_f, "success": s_f, "time_s": t_f},
            "same_success": {"frontier_questions": q_at_s, "questions_saved_by_full": (None if q_at_s is None else q_at_s - q_f), "frontier_seconds": t_at_s, "seconds_saved_by_full": (None if t_at_s is None else t_at_s - t_f)},
            "same_questions": {"frontier_success": s_at_q, "success_gained_by_full": (None if s_at_q is None else s_f - s_at_q)},
            "same_time": {"frontier_success": s_at_t, "success_gained_by_full": (None if s_at_t is None else s_f - s_at_t)}}


def memory_content(run: dict, n_perm: int = 200) -> dict:
    """G-6's pieces on the run (Full): leave-one-parent-out log-loss per kind, the within-key outcome permutation (M-perm), the composition residual, the
    calibration bins of the logged updates (agent_stats.calibration)."""
    from cap_pilot import memory_stats as MS
    from cap_pilot.agent.capability import load_priors
    priors = load_priors(PRIORS_PATH); stream = MS.update_stream(run["steps_rows"])
    cap = os.path.join(run["store_dir"], "capability.json"); n0 = float(json.load(open(cap)).get("n0", 10.0)) if os.path.exists(cap) else 10.0
    n_states = int(run["meta"].get("n_states") or len(run["plans_eval"]))
    out = {"n_updates": len(stream), "n0": n0}
    if stream:
        lopo = MS.lopo_logloss(stream, priors, n0=n0); out["lopo"] = {k: lopo[k] for k in ("summary", "class_T", "class_B") if k in lopo}
        perm = MS.permutation_replay(stream, priors, n0, n_states, n_perm=n_perm)
        out["permutation"] = {k: v for k, v in perm.items() if k != "asis"}; out["permutation"]["asis"] = {"brier": perm["asis"]["brier"], "drift": perm["asis"]["drift"], "fails": perm["asis"]["fails"]}
    comp = MS.composition_residual(run["steps_rows"], run["steps_eval_rows"])
    out["composition"] = {"residual": comp["residual"], "cells": {f"{k[0]}|gok={k[1]}": v for k, v in comp["cells"].items()}}
    cal = AS.calibration(run); out["calibration"] = {"brier": cal["brier"], "n": cal["n"], "bins": cal["bins"]}
    return out


def camera_set_statement(store_dir: str) -> dict:
    """C4 offline (amendment G): under the store's own stamps every entry is `use`; under the same stamps with another camera set, every T entry is
    `ignore` and every B / E entry `weak_prior` (the read rule); exceptions listed."""
    p = os.path.join(store_dir, "stamps.json")
    if not os.path.exists(p):
        return {"available": False}
    sc = json.load(open(p)); cur = sc.get("current") or {}; alt = dict(cur)
    alt["tool"] = re.sub(r"cams=[0-9a-f]+", "cams=00000000", cur.get("tool", "")) if "cams=" in cur.get("tool", "") else cur.get("tool", "") + "|cams=00000000"
    tally, exceptions = {}, []
    for key, e in (sc.get("entries") or {}).items():
        kind = e.get("kind") or "other"; r_same, r_alt = read_rule(e, cur), read_rule(e, alt)
        t = tally.setdefault(kind, {"n": 0, "use_same": 0, "use_alt": 0, "weak_prior_alt": 0, "ignore_alt": 0}); t["n"] += 1; t["use_same"] += int(r_same == "use"); t[r_alt + "_alt"] += 1
        if r_same != "use":
            exceptions.append({"key": key, "kind": kind, "rule": r_same, "under": "the store's own stamps"})
        if kind in ("T", "B", "E") and r_alt != ("ignore" if kind == "T" else "weak_prior"):
            exceptions.append({"key": key, "kind": kind, "rule": r_alt, "under": "another camera set"})
    return {"available": True, "current_tool": cur.get("tool"), "altered_tool": alt["tool"], "by_kind": tally, "exceptions": exceptions,
            "statement_holds": (not exceptions) and ("T" in tally) and ("B" in tally)}


def continuity(forced: dict, v11: dict) -> dict:
    """Fullforced against v1.1 B2 per plan, paired on (layout_id, k, plan) over the forced run's k values."""
    ks = AS.k_values(forced); v = AS.restrict_k(v11, ks); out = {"k": sorted(ks), "plans": {}}
    out["all"] = {"forced": AS.success_by_plan(forced["plans_eval"]), "v11": AS.success_by_plan(v["plans_eval"]), "diff": AS.paired_diff(forced, v)}
    for plan in sorted(forced["plans_eval"]["plan"].unique()):
        a = {"plans_eval": forced["plans_eval"][forced["plans_eval"]["plan"] == plan]}; b = {"plans_eval": v["plans_eval"][v["plans_eval"]["plan"] == plan]}
        out["plans"][plan] = {"forced": AS.success_by_plan(a["plans_eval"]), "v11": AS.success_by_plan(b["plans_eval"]), "diff": AS.paired_diff(a, b)}
    return out


def gates(rep: dict) -> dict:
    """G-1 reported; G-2..G-6 as the page, inclusive, fail closed (None = a missing input; the verdict needs every named scene True)."""
    S = rep["scenes"]

    def per(fn):
        return {sc: (fn(S[sc]) if sc in S else None) for sc in SCENES}

    def g2(R):
        m = R["metrics"].get("Full") or {}
        if m.get("wrong_per_thousand") is None or not m.get("right_before_act") or m["right_before_act"].get("point") is None:
            return None
        return bool(m["wrong_per_thousand"] <= GATES["G-2"]["wrong_per_thousand_max"] + EPS and m["right_before_act"]["point"] + EPS >= GATES["G-2"]["right_before_act_min"])

    def g3(R):
        p = R["paired"].get("Full - Frozenall")
        return None if not p or p["success"]["ci"][0] is None else bool(p["success"]["ci"][0] + EPS >= -GATES["G-3"]["m"])

    def g4a(R):
        p = R["paired"].get("Full - Frozenall")
        return None if not p or p["questions"]["ci"][1] is None else bool(p["questions"]["ci"][1] <= GATES["G-4"]["zero"] + EPS)

    def g4b(R):
        s = R["slope"].get("Full")
        return None if not s or s["ci"][1] is None else bool(s["ci"][1] <= 0 + EPS)

    def g5_lower_above_delta(R):
        p = R["paired"].get("Full - Frozenall"); d = (R.get("delta") or {}).get("delta")
        return None if not p or p["success"]["ci"][0] is None or d is None else bool(p["success"]["ci"][0] + EPS >= d)

    def g5_not_below_zero(R):
        p = R["paired"].get("Full - Frozenall")
        return None if not p or p["success"]["ci"][1] is None else bool(p["success"]["ci"][1] + EPS >= 0)

    def g6(R):
        mem = R.get("memory")
        if not mem or "lopo" not in mem:
            return None
        perm = mem["permutation"].get("prequential Brier"); cal = mem["calibration"]
        big = [b for b in cal["bins"] if b["n"] >= GATES["G-6"]["bin_n_min"]]
        gap_ok = bool(big) and all(abs(b["predicted"] - b["realised"]) <= GATES["G-6"]["gap"] + EPS for b in big)
        kinds = {}
        for c in ("T", "B"):
            x = mem["lopo"].get(f"class_{c}")
            if not x or x["n"] < GATES["G-6"]["min_n"]:
                kinds[c] = None; continue
            kinds[c] = bool(x["learned"] <= x["const"] + EPS and perm is not None and perm["asis"] <= perm["perm_mean"] + EPS and gap_ok)
        return {"T": kinds["T"], "B": kinds["B"], "calibration_gap_ok": gap_ok, "verdict": (all(v is True for v in kinds.values()))}
    out = {"G-1": {"per_scene": {sc: (S[sc].get("delta") if sc in S else None) for sc in SCENES}, "verdict": "reported"}}
    for name, fn in (("G-2", g2), ("G-3", g3)):
        p = per(fn); out[name] = {"per_scene": p, "verdict": all(p[sc] is True for sc in SCENES)}
    a, b = per(g4a), per(g4b); out["G-4"] = {"per_scene": {"questions_upper_below_zero": a, "slope_upper_below_zero": b}, "verdict": all(a[sc] is True for sc in SCENES) and any(b[sc] is True for sc in SCENES)}
    la, nb = per(g5_lower_above_delta), per(g5_not_below_zero)
    g5 = any(la[sc] is True and all(nb[o] is True for o in SCENES if o != sc) for sc in SCENES)
    out["G-5"] = {"per_scene": {"lower_bound_above_delta": la, "upper_bound_not_below_zero": nb}, "verdict": bool(g5)}
    p6 = per(g6); out["G-6"] = {"per_scene": p6, "verdict": all(isinstance(p6[sc], dict) and p6[sc]["verdict"] for sc in SCENES)}
    return out


def _pt(d, *path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def predictions(rep: dict) -> list:
    """Amendment G's living-room statements; `met` None when an input is missing. The benchmark rows live in the benchmark report."""
    S = rep["scenes"]; P = []

    def add(statement, prediction, observed, met, ci=None):
        P.append({"statement": statement, "prediction": prediction, "observed": observed, "met": met, "ci": ci})

    def pd_(scene, key, col="success"):
        return _pt(S.get(scene, {}), "paired", key, col)
    d = pd_("scene1", "Full - Frozenall"); add("Full − Frozen-all success, scene 1", ">= +0.04", _pt(d, "point"), None if _pt(d, "point") is None else _pt(d, "point") + EPS >= 0.04, _pt(d, "ci"))
    d = pd_("scene2", "Full - Frozenall"); add("Full − Frozen-all success, scene 2", ">= 0.00 (CI may include 0)", _pt(d, "point"), None if _pt(d, "point") is None else _pt(d, "point") + EPS >= 0.0, _pt(d, "ci"))
    d = pd_("scene1", "Full - neverask"); add("Full − never-ask success, scene 1", ">= +0.08", _pt(d, "point"), None if _pt(d, "point") is None else _pt(d, "point") + EPS >= 0.08, _pt(d, "ci"))
    for sc in SCENES:
        d = pd_(sc, "alwaysask - Full", "questions"); add(f"always-ask − Full questions per episode, {sc}", ">= +0.30", _pt(d, "point"), None if _pt(d, "point") is None else _pt(d, "point") + EPS >= 0.30, _pt(d, "ci"))
        d = pd_(sc, "alwaysask - Full"); add(f"always-ask − Full success, {sc}", "<= +0.05", _pt(d, "point"), None if _pt(d, "point") is None else _pt(d, "point") <= 0.05 + EPS, _pt(d, "ci"))
        ds = pd_(sc, "askcontest - Full"); dq = pd_(sc, "askcontest - Full", "questions")
        obs = None if _pt(ds, "point") is None else {"askcontest_minus_full_success": _pt(ds, "point"), "askcontest_minus_full_questions": _pt(dq, "point")}
        add(f"ask-if-contested vs Full, {sc}", "at equal or higher Full success, Full asks fewer by >= 0.05 per episode", obs,
            None if obs is None else (_pt(ds, "point") <= 0 + EPS and _pt(dq, "point") + EPS >= 0.05), _pt(dq, "ci"))
    d = pd_("scene1", "oracleid - Full"); add("oracle-identity − Full success, scene 1", "<= +0.12", _pt(d, "point"), None if _pt(d, "point") is None else _pt(d, "point") <= 0.12 + EPS, _pt(d, "ci"))
    slopes = {sc: _pt(S.get(sc, {}), "slope", "Full", "slope") for sc in SCENES}
    add("question-count slope of Full over episodes", "< 0 in at least one scene", slopes, None if all(v is None for v in slopes.values()) else any(v is not None and v < 0 for v in slopes.values()))
    c4 = {sc: _pt(S.get(sc, {}), "c4", "statement_holds") for sc in SCENES}
    add("camera set (C4, offline): T entries ignore, B / E entries weak_prior under another rig, no exception", "holds", c4, None if all(v is None for v in c4.values()) else all(v is True for v in c4.values() if v is not None))
    add("benchmark rows (full-noask >= 0.60; variants within 0.10; full-ask − full-noask >= +0.10 at <= 1.5 questions)", "see the benchmark report", "analyze_bench_libero.py", None)
    return P


def completeness(runs_found: dict, missing: dict) -> dict:
    return {"found": {sc: {a: int(len(r["plans_eval"])) for a, r in arms.items()} for sc, arms in runs_found.items()}, "missing": missing}


def report(runs: dict, v11: dict | None = None, missing: dict | None = None, n_boot: int = N_BOOT, seed: int = SEED, n_perm: int = 200, memory: bool = True) -> dict:
    rep = {"settings": {"n_boot": n_boot, "seed": seed, "n_perm": n_perm, "lambdas": list(LAMBDAS), "gates": GATES}, "completeness": completeness(runs, missing or {}), "scenes": {}}
    from cap_pilot.memory_stats import lambda_rescore
    for scene, arms in runs.items():
        E = {a: episodes(r) for a, r in arms.items()}
        R = {"metrics": {a: {**arm_metrics(E[a]["per_state"], n_boot, seed), "per_state_plan": E[a]["per_state_plan"], "question": ARM_QUESTION.get(a, "")} for a in arms},
             "paired": {}, "delta": None, "slope": {}, "matched": None, "memory": None, "c4": None, "lambda": {}, "continuity": None, "per_plan": {}}
        full = E.get("Full")
        if full is not None and not full["per_state"].empty:
            for a in arms:
                if a not in ("Full", "Fullrep"):
                    R["paired"][f"Full - {a}"] = paired(full["per_state"], E[a]["per_state"], n_boot=n_boot, seed=seed)
            for a in ("alwaysask", "askcontest", "oracleid", "neverask"):
                if a in E:
                    R["paired"][f"{a} - Full"] = paired(E[a]["per_state"], full["per_state"], n_boot=n_boot, seed=seed)
            if "Fullrep" in E:
                R["delta"] = noise_floor(full["per_state"], E["Fullrep"]["per_state"])
            if memory:
                R["memory"] = memory_content(arms["Full"], n_perm)
            R["c4"] = camera_set_statement(arms["Full"]["store_dir"])
        for a in arms:
            if a in ("Full", "Fullrep", "Frozenall", "Commission", "Commission2", "alwaysask", "askcontest"):
                R["slope"][a] = question_slope(E[a]["per_state"], n_boot, seed)
            if arms[a]["plans_rows"] and arms[a]["plans_eval_rows"]:
                R["lambda"][a] = lambda_rescore(arms[a]["plans_rows"], arms[a]["plans_eval_rows"], LAMBDAS)
            if E[a]["per_state_plan"].startswith("direct"):
                pp = E[a]["per_plan"]; R["per_plan"][a] = {plan: _ci(g["success"].astype(float), g["parent_id"], n_boot, seed) for plan, g in pp.groupby("plan")}
        R["matched"] = matched(R["metrics"])
        if "Fullforced" in arms and v11 and scene in v11:
            R["continuity"] = continuity(arms["Fullforced"], v11[scene])
        rep["scenes"][scene] = R
    rep["gates"] = gates(rep); rep["predictions"] = predictions(rep)
    return rep


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f"{x:.{nd}f}" if isinstance(x, (int, float, np.floating)) and not isinstance(x, bool) else str(x)


def fci(c, nd=3):
    if not c or c.get("point") is None:
        return "-"
    return f"{fmt(c['point'], nd)} [{fmt(c['ci'][0], nd)}, {fmt(c['ci'][1], nd)}]"


def render_markdown(rep: dict) -> str:
    L = ["# Agent v1.2 evaluation chain: analysis", "",
         f"Parent-cluster bootstrap B = {rep['settings']['n_boot']} (seed {rep['settings']['seed']}); success per state = the chosen episode's truth success; questions and time per episode from the agent-visible rows; "
         "the agent's own time from the actions' charged seconds. Gates compared inclusively, fail closed. No λ in any decision or headline (appendix only).", "",
         "## Completeness", "", "| scene | arm | rows in plans.eval.jsonl |", "|---|---|---|"]
    for sc, arms in rep["completeness"]["found"].items():
        for a, n in arms.items():
            L.append(f"| {sc} | {a} | {n} |")
    for sc, arms in (rep["completeness"].get("missing") or {}).items():
        for a, why in arms.items():
            L.append(f"| {sc} | {a} | **missing**: {why} |")
    L += ["", "## Gates", "", "| gate | verdict | per scene |", "|---|---|---|"]
    for g, v in rep["gates"].items():
        L.append(f"| {g} | {v['verdict']} | {json.dumps(v['per_scene'], default=str)} |")
    L += ["", "G-1 is reported (δ, and the share of states where Full-rep chose the same plan with the same agent outcomes); G-2 wrong-target steps per thousand ≤ 5 and target right before act ≥ 0.99 in both scenes; "
          "G-3 Full − Frozen-all success CI lower bound ≥ −0.03 in both; G-4 questions CI upper bound ≤ 0 in both and the Full slope's upper bound ≤ 0 in at least one; G-5 lower bound ≥ δ in one scene and the other's upper bound ≥ 0; "
          "G-6 per kind (n ≥ 20 updates): held-out log-loss ≤ the routine constant, the as-is prequential Brier ≤ the permuted mean (M-perm), calibration gap ≤ 0.10 in bins of n ≥ 20.", ""]
    for sc, R in rep["scenes"].items():
        L += [f"## {sc}", "", "| arm | question | states (k) | success per state | questions per episode | time per episode, mean [CI] / median (s) | agent time, mean / median (s) | wrong-target per 1000 steps | target right before act | no act | successes per hour | per-state plan |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for a, m in R["metrics"].items():
            if not m.get("n_states"):
                L.append(f"| {a} | {m.get('question', '')} | 0 | - | - | - | - | - | - | - | - | {m.get('per_state_plan')} |"); continue
            L.append(f"| {a} | {m['question']} | {m['n_states']} ({','.join(map(str, m['k']))}) | {fci(m['success'])} | {fci(m['questions'], 2)} | {fci(m['time_s'], 1)} / {fmt(m['time_median_s'], 1)} | "
                     f"{fci(m.get('agent_time_s'), 1)} / {fmt(m.get('agent_time_median_s'), 1)} | {fmt(m.get('wrong_per_thousand'), 1)} ({m.get('wrong_count', '-')} of {m.get('n_steps', '-')}) | {fci(m.get('right_before_act'))} | "
                     f"{fmt(m.get('share_without_act'), 2)} | {fmt(m.get('successes_per_hour'), 1)} | {m['per_state_plan']} |")
        if R.get("per_plan"):
            L += ["", "| forced-branch arm | plan | success per plan |", "|---|---|---|"] + [f"| {a} | {p} | {fci(c)} |" for a, pp in R["per_plan"].items() for p, c in pp.items()]
        if R.get("delta"):
            d = R["delta"]; L += ["", f"Noise floor δ (Full against Full-rep on {d['n']} shared states): {fmt(d['delta'])} (Full {fmt(d.get('success_full'))}, rep {fmt(d.get('success_rep'))}); decision-identical share {fmt(d['decision_identical_share'])}."]
        if R["paired"]:
            L += ["", "| paired difference (a − b, shared states) | pairs (k) | success | questions | time (s) | agent time (s) |", "|---|---|---|---|---|---|"]
            for k, p in R["paired"].items():
                L.append(f"| {k} | {p['n_pairs']} ({','.join(map(str, p['k']))}) | {fci(p.get('success'))} | {fci(p.get('questions'), 2)} | {fci(p.get('time_s'), 1)} | {fci(p.get('agent_time'), 1)} |")
        if R["slope"]:
            L += ["", "| arm | question-count slope per episode [CI] | per 100 episodes | n |", "|---|---|---|---|"]
            for a, s in R["slope"].items():
                L.append(f"| {a} | {fmt(s.get('slope'), 5)} [{fmt(s['ci'][0], 5)}, {fmt(s['ci'][1], 5)}] | {fmt(s.get('per_100_episodes'), 3)} | {s['n']} |")
        mt = R.get("matched")
        if mt and mt.get("available"):
            L += ["", "Matched comparisons (amendment B; the frontier never-ask → ask-if-contested → always-ask by linear interpolation; '-' = Full outside the frontier's range):", "",
                  "| point | questions per episode | success | seconds per episode |", "|---|---|---|---|"] + [f"| {p[0]} | {fmt(p[1], 2)} | {fmt(p[2])} | {fmt(p[3], 1)} |" for p in mt["points"]]
            f = mt["full"]; L.append(f"| **Full** | {fmt(f['questions'], 2)} | {fmt(f['success'])} | {fmt(f['time_s'], 1)} |")
            L += ["", f"At Full's success the frontier asks {fmt(mt['same_success']['frontier_questions'], 2)} per episode (Full saves {fmt(mt['same_success']['questions_saved_by_full'], 2)}) and takes {fmt(mt['same_success']['frontier_seconds'], 1)} s "
                  f"(Full saves {fmt(mt['same_success']['seconds_saved_by_full'], 1)} s); at Full's questions the frontier's success is {fmt(mt['same_questions']['frontier_success'])} (Full gains {fmt(mt['same_questions']['success_gained_by_full'])}); "
                  f"at Full's time {fmt(mt['same_time']['frontier_success'])} (Full gains {fmt(mt['same_time']['success_gained_by_full'])})."]
        elif mt:
            L += ["", f"Matched comparisons: not available (frontier points present: {[p[0] for p in mt['points']]})."]
        ct = R.get("continuity")
        if ct:
            L += ["", f"Continuity (Fullforced against v1.1 B2, k = {ct['k']}, paired per plan):", "", "| plan | Fullforced | v1.1 B2 | difference |", "|---|---|---|---|",
                  f"| all | {fci(ct['all']['forced'])} | {fci(ct['all']['v11'])} | {fci(ct['all']['diff'])} |"] + [f"| {p} | {fci(v['forced'])} | {fci(v['v11'])} | {fci(v['diff'])} |" for p, v in ct["plans"].items()]
        mem = R.get("memory")
        if mem:
            L += ["", f"Memory content (Full; {mem['n_updates']} updates, n0 {mem['n0']}):", ""]
            for c in ("class_T", "class_B"):
                x = (mem.get("lopo") or {}).get(c)
                if x:
                    L.append(f"- {c}: n = {x['n']} updates over {x['keys']} keys; held-out log-loss learned {fmt(x['learned'], 4)}, constant {fmt(x['const'], 4)}, prior {fmt(x['prior'], 4)}; constant − learned {fmt(x['const_minus_learned'][0], 4)} [{fmt(x['const_minus_learned'][1], 4)}, {fmt(x['const_minus_learned'][2], 4)}] → {x['verdict']}")
                else:
                    L.append(f"- {c}: no key with n ≥ 20 updates")
            pm = mem.get("permutation") or {}
            for name in ("prequential Brier", "drift gap", "E-4 failing bins"):
                v = pm.get(name)
                if v:
                    L.append(f"- M-perm, {name}: as-is {fmt(v['asis'], 4)}, permuted mean {fmt(v['perm_mean'], 4)} [p5 {fmt(v['perm_p5'], 4)}, p95 {fmt(v['perm_p95'], 4)}], inside the central 95 %: {v['inside_central_95']}")
            cr = mem["composition"]["residual"]
            if isinstance(cr, dict) and cr.get("estimate") is not None:
                L.append(f"- composition residual (target after a successful preparation − direct, planner verdict ok): {fmt(cr['estimate'])} [{fmt(cr['ci'][0])}, {fmt(cr['ci'][1])}] (n {cr['n_after_prep']} / {cr['n_direct']})")
            cal = mem["calibration"]
            if cal["bins"]:
                L += [f"- calibration of the logged updates: Brier {fmt(cal['brier'])}, n = {cal['n']}; bins (n ≥ 20): " + "; ".join(f"{b['lo']:.1f}-{b['hi']:.1f}: n {b['n']}, predicted {b['predicted']:.3f}, realised {b['realised']:.3f}" for b in cal["bins"] if b["n"] >= GATES["G-6"]["bin_n_min"])]
        c4 = R.get("c4")
        if c4 and c4.get("available"):
            L += ["", f"C4 offline (Full store, tool stamp `{c4['current_tool']}` against `{c4['altered_tool']}`): " + "; ".join(f"{k}: n {v['n']}, use under own {v['use_same']}, under another rig ignore {v['ignore_alt']} / weak prior {v['weak_prior_alt']} / use {v['use_alt']}" for k, v in c4["by_kind"].items())
                  + f". Statement holds: {c4['statement_holds']}" + (f"; exceptions: {c4['exceptions'][:5]}" if c4["exceptions"] else ".")]
        if R["lambda"]:
            L += ["", "Appendix: λ re-scoring (mean of success − time / λ per state, by arm):", "", "| arm | " + " | ".join(f"λ = {int(l)} s" for l in rep["settings"]["lambdas"]) + " |", "|---|" + "---|" * len(rep["settings"]["lambdas"])]
            for a, lam in R["lambda"].items():
                L.append(f"| {a} | " + " | ".join(fmt((lam.get(str(int(l))) or {}).get("mean_v"), 4) for l in rep["settings"]["lambdas"]) + " |")      # memory_stats keys the table by str(int(λ))
        L.append("")
    L += ["## Pre-declared predictions (amendment G; a miss is a miss)", "", "| statement | predicted | observed | 95 % | met |", "|---|---|---|---|---|"]
    for q in rep["predictions"]:
        obs = q["observed"]; obs_s = "not run" if obs is None else (json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in obs.items()}) if isinstance(obs, dict) else fmt(obs))
        ci = q.get("ci"); ci_s = "-" if not ci or ci[0] is None else f"[{fmt(ci[0])}, {fmt(ci[1])}]"
        L.append(f"| {q['statement']} | {q['prediction']} | {obs_s} | {ci_s} | {'not run' if q['met'] is None else ('met' if q['met'] else 'MISS')} |")
    return "\n".join(L) + "\n"
