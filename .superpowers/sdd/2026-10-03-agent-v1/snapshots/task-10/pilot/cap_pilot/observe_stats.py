"""Statistics of the observe-subtask measurement (design Section 4): trigger, resolution under the adoption rule and its variants,
reachability, the value of availability, the pre-declared verdicts D-1 to D-4 (fail closed), markdown."""
from __future__ import annotations
import json
from collections import Counter
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean
from cap_pilot.amodal_stats import _rows
from cap_pilot.observe import ORDER, TIER, AGREE_M
from cap_pilot.observe_measure import adoption
from cap_pilot.grounding import landing

SEMANTIC = {("tomato sauce", "ketchup_1"), ("butter", "cream_cheese_1")}
RULES = ("W", "X2", "X3", "X4", "D", "W_or_X3", "primary")
VARIANTS = {"primary": ORDER, "family_only": tuple(n for n in ORDER if not n.startswith("A-")), "S_only": tuple(n for n in ORDER if TIER[n] == "S")}
CONDITIONS = ("H", "T", "P2x")
EPS = 1e-9
RENDER_REACH_S = 0.5      # per view: the stated allowance for the render pair and the reachability check in the time projection (cost.observation_time_s_per_resolved_doubt)
# The numbers of the pre-declared clauses D-1 to D-4, each compared inclusively up to EPS by `verdicts`; Task 7 diffs this table against the pre-declaration.
THRESHOLDS = {"D-1": {"recall_min": 0.70, "rate_max": 0.40},
              "D-2": {"resolved_min": 0.50, "precision_min": 0.80, "first_view_share_min": 0.60},
              "D-3": {"precision_min": 0.90, "control_own_kept_min": 0.95},
              "D-4": {"S_available_free_min": 0.90, "C_collides_max": 0.05}}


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


def _num(x):
    """A float, or None for a missing or non-finite value: the report is dumped with allow_nan=False."""
    return None if x is None or not np.isfinite(x) else float(x)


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


def conditions_frame(rows: list) -> pd.DataFrame:
    """One record per (working object, condition H / T / P2x): where that condition's merged home estimate lands, by truth (evaluation only)."""
    out = []
    for r in rows:
        for c in CONDITIONS:
            h = r["conditions"].get(c)
            if h is not None:
                kind = kind_of(r["prompt"], r["obj"], h["landing"])
                out.append({"parent_id": r["parent_id"], "condition": c, "kind": kind, "own": kind == "own"})
    return pd.DataFrame(out)


def views_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        ob = r.get("observe")
        if not ob:
            continue
        cands = [np.asarray(c["center"], float)[:2] for c in ob.get("candidates") or []]
        for v in ob["views"]:
            rc, ce, mo = v["reach"], v["cam"]["chosen_estimate"], v["cam"]["molmo"]
            out.append({"scene": r["scene"], "parent_id": r["parent_id"], "layout_id": r["layout_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"], "band": r.get("band"),
                        "reason": ob["reason"], "view": v["name"], "tier": TIER[v["name"]], "ik_ok": bool(rc["ik_ok"]), "free_est": rc["free_est"], "free_true": rc["free_true"],
                        "available": bool(v["available"]), "hypothetical": bool(v["hypothetical"]), "has_estimate": ce is not None,
                        "own": (None if ce is None else ce["landing"] == r["obj"]),
                        "agrees": bool(ce is not None and any(np.linalg.norm(np.asarray(ce["center"], float)[:2] - c) <= AGREE_M for c in cands)),      # within AGREE_M of a stored candidate: the adoption rule's test
                        "pairs_true": tuple(sorted({"|".join(sorted((str(p[0]), str(p[1])))) for p in (rc.get("pairs_true") or [])})),               # the colliding body pairs in truth, "a|b"
                        "molmo_none": mo["kind"] == "none", "latency_s": mo["latency_s"], "wall_s": mo.get("wall_s")})
    return pd.DataFrame(out)


def trigger_table(df: pd.DataFrame) -> dict:
    out = {}
    off = df["off_body"].astype(bool)
    for rule in RULES:
        fired = df[rule].astype(bool)
        out[rule] = {"rate": _ci(fired, df["parent_id"]), "recall": _ci(fired[off], df.loc[off, "parent_id"]), "false_alarm": _ci(fired[~off], df.loc[~off, "parent_id"])}
    out["per_prompt"] = {p: {"n": int(len(g)), "n_off_body": int(g["off_body"].sum()), "off_body": float(g["off_body"].mean()), "primary_rate": float(g["primary"].mean()),
                             "recall": (float(g.loc[g["off_body"], "primary"].mean()) if g["off_body"].any() else None)} for p, g in df.groupby("prompt")}     # n: objects; n_off_body: recall's denominator
    return out


def _agreed(res: pd.DataFrame) -> dict:
    """Who the adopting view agreed with, among resolved doubts: a home estimate of Molmo's choice, of the text's top instance, or an earlier observed view."""
    w = res["with"].astype(str)
    return {"molmo": int(w.str.endswith("chosen_estimate").sum()), "text": int(w.str.endswith("text_top_estimate").sum()), "view": int(w.str.startswith("view:").sum())}


def _block(g: pd.DataFrame) -> dict:
    """One subset's resolution: resolved fraction, precision, first-view share (and its CI), views used (distribution and mean over the resolved), adopting views, and who the observation
    agreed with (`agreed_with`; `agreed_with_w_fired` restricted to the doubts whose trigger had W)."""
    res = g[g["resolved"]]
    return {"n": int(len(g)), "resolved": _ci(g["resolved"].astype(float), g["parent_id"]), "precision": _ci(res["own"].astype(float), res["parent_id"]),
            "first_view_share": (float(res["first"].mean()) if len(res) else None), "first_view_ci": _ci(res["first"].astype(float), res["parent_id"]),
            "views_used": {str(k): int(v) for k, v in g["n_views"].value_counts().sort_index().items()}, "views_used_mean": (float(res["n_views"].mean()) if len(res) else None),
            "adopting_view": {str(k): int(v) for k, v in res["view"].value_counts().items()},
            "agreed_with": _agreed(res), "agreed_with_w_fired": _agreed(res[res["W"]])}


def resolution_table(rows: list, order=ORDER, tol: float = AGREE_M) -> dict:
    """The adoption rule re-run on the stored records (any order, any tolerance), judged by truth: resolved fraction, precision, views used.
    control_wrong_confirmed: among the controls whose home estimate is off its body, the share whose adoption resolves on a body other than their own (an unresolved one is not confirmed)."""
    recs = []
    for r in rows:
        ob = r.get("observe")
        if not ob or ob["reason"] not in ("triggered", "control"):
            continue
        truth = {n: tuple(v) for n, v in r["truth_xy"].items()}
        ad = adoption(ob["candidates"], ob["views"], order=order, tol=tol)
        own = None if ad["center"] is None else (landing(ad["center"], truth, r["obj"]) == r["obj"])
        recs.append({"parent_id": r["parent_id"], "prompt": r["prompt"], "reason": ob["reason"], "kind": kind_of(r["prompt"], r["obj"], r["conditions"]["H"]["landing"]), "W": bool(r["trigger"]["W"]),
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
        kept = (~own_ctrl["resolved"]) | own_ctrl["own"].fillna(False).astype(bool)      # unresolved keeps the home estimate; resolved-own keeps it too
        out["control_own_kept"] = _ci(kept.astype(float), own_ctrl["parent_id"])
        wrong_ctrl = ctrl[ctrl["kind"] != "own"]
        confirmed = wrong_ctrl["resolved"] & ~wrong_ctrl["own"].fillna(False).astype(bool)      # resolved on a body other than its own; an unresolved wrong control is in the denominator, not confirmed
        out["control_wrong_confirmed"] = _ci(confirmed.astype(float), wrong_ctrl["parent_id"])
    return out


def _top_pairs(pair_sets, k: int = 5) -> dict:
    """The k most frequent colliding body pairs ("a|b", the two names sorted) over records, each pair counted once per record; most frequent first, ties by name."""
    c = Counter(p for ps in pair_sets for p in ps)
    return {p: int(n) for p, n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:k]}


def reachability_table(vf: pd.DataFrame) -> dict:
    """Per view (over the records that exist for it: a single-candidate doubt has no S180 / S0 / C180 / C0 record, its A views stand in): n; IK-reachable share; free_est_rate = available
    among the IK-reachable records (free against the planning state); available; collides in truth given available, with the five most frequent colliding body pairs (truth); and
    among the available records: the share on the doubt's own body (those with an estimate) and the share that agree with a stored candidate (a record without an estimate agrees with nothing)."""
    out = {"per_view": {}, "by_band": {}}
    for view, g in vf.groupby("view"):
        av, ik = g[g["available"]], g[g["ik_ok"]]
        ow = av[av["own"].notna()]
        out["per_view"][view] = {"n": int(len(g)), "ik_ok": float(g["ik_ok"].mean()), "free_est_rate": _ci(ik["available"].astype(float), ik["parent_id"]), "available": _ci(g["available"].astype(float), g["parent_id"]),
                                 "collides_in_truth_given_available": _ci((av["free_true"] == False).astype(float), av["parent_id"]),   # noqa: E712
                                 "colliding_pairs_true": _top_pairs(av.loc[av["free_true"] == False, "pairs_true"]),   # noqa: E712
                                 "own_when_available": _ci(ow["own"].astype(float), ow["parent_id"]), "agrees_when_available": _ci(av["agrees"].astype(float), av["parent_id"])}
    for tier in ("S", "C"):
        g = vf[vf["tier"] == tier]; av = g[g["available"]]
        out[tier] = {"available_and_free_true": _ci((g["available"] & (g["free_true"] == True)).astype(float), g["parent_id"]),   # noqa: E712
                     "collides_in_truth_given_available": _ci((av["free_true"] == False).astype(float), av["parent_id"])}   # noqa: E712
    out["by_band"] = {str(b): float(g["available"].mean()) for b, g in vf.groupby("band")}
    return out


def value_of_availability(rows: list, tol: float = AGREE_M) -> dict:
    """Among the doubts the primary rule leaves unresolved or resolves wrongly: with every view treated as available, does the rule resolve
    through a view that was unavailable, and rightly. Plus where unavailability sits: the share of a doubt's stored records that are unavailable, by band and by crowding
    (other bodies within 10 cm, truth), pooled over the triggered doubts only, each doubt weighing the same whatever its number of records (seven or eleven), with the doubts' number."""
    n_bad = n_res = n_right = 0; by_band = {}; by_crowd = {}
    for r in rows:
        ob = r.get("observe")
        if not ob or ob["reason"] != "triggered" or not ob["views"]:
            continue
        truth = {n: tuple(v) for n, v in r["truth_xy"].items()}
        share = sum(1 for v in ob["views"] if not v["available"]) / len(ob["views"])
        crowd = sum(1 for n, t in truth.items() if n != r["obj"] and n != "basket_1" and np.linalg.norm(np.asarray(t[:2]) - np.asarray(truth[r["obj"]][:2])) < 0.10)
        by_band.setdefault(str(r.get("band")), []).append(share); by_crowd.setdefault(str(crowd), []).append(share)
        ad = adoption(ob["candidates"], ob["views"], tol=tol)
        if ad["resolved"] and landing(ad["center"], truth, r["obj"]) == r["obj"]:
            continue
        n_bad += 1
        ad2 = adoption(ob["candidates"], [dict(v, available=True) for v in ob["views"]], tol=tol)
        if ad2["resolved"] and any(v["name"] == ad2["adopted_view"] and not v["available"] for v in ob["views"]):
            n_res += 1; n_right += int(landing(ad2["center"], truth, r["obj"]) == r["obj"])
    return {"n_bad": n_bad, "hypothetical_resolves": n_res, "hypothetical_resolves_rightly": n_right,
            "unavailable_share_by_band_doubt_weighted": {b: float(np.mean(v)) for b, v in sorted(by_band.items())}, "n_doubts_by_band": {b: len(v) for b, v in sorted(by_band.items())},
            "unavailable_share_by_crowding_doubt_weighted": {c: float(np.mean(v)) for c, v in sorted(by_crowd.items())}, "n_doubts_by_crowding": {c: len(v) for c, v in sorted(by_crowd.items())}}


def report(rows_by_scene: dict) -> dict:
    """Per scene the tables of Section 4; plus "verdicts". Three entries need a word:
    - home_kinds_by_condition / own_body_share_by_condition: where each home condition (H, T, P2x) lands the working objects, by truth, with a parent-cluster CI on the own-body rate.
    - cost.records_per_observed_object counts the stored view records of an observed object (eleven for two or more candidates, seven for one), not the views taken;
      cost.views_used_mean is the mean number of views the primary rule takes over the doubts it resolves.
    - cost.observation_time_s_per_resolved_doubt is a PROJECTION, not a measurement: the mean over the resolved doubts of n_views_used x (molmo_wall_mean_s + render_reach_allowance_s),
      molmo_wall_mean_s the mean of cam.molmo.wall_s over the scene's view records and render_reach_allowance_s (0.5 s) a stated allowance for the render pair and the reachability check."""
    rep = {}
    for s, rows in rows_by_scene.items():
        df, vf, cf = objects_frame(rows), views_frame(rows), conditions_frame(rows)
        resolution = {name: resolution_table(rows, order=order) for name, order in VARIANTS.items()}
        prim = resolution["primary"]["all_doubts"]
        vmean = None if prim is None else prim["views_used_mean"]
        wall = None if vf.empty else _num(pd.to_numeric(vf["wall_s"], errors="coerce").mean())
        by_cond = {c: cf[cf["condition"] == c] for c in CONDITIONS} if not cf.empty else {}
        rep[s] = {"n_objects": int(len(df)), "n_primary": int(df["primary"].sum()), "n_observed": int(df["observed"].sum()), "n_triggered": int((df["reason"] == "triggered").sum()),
                  "n_control": int((df["reason"] == "control").sum()), "home_kinds": {str(k): int(v) for k, v in df["kind"].value_counts().items()},
                  "home_kinds_by_condition": {c: {str(k): int(v) for k, v in g["kind"].value_counts().items()} for c, g in by_cond.items() if len(g)},
                  "own_body_share_by_condition": {c: _ci(g["own"].astype(float), g["parent_id"]) for c, g in by_cond.items() if len(g)},
                  "trigger": trigger_table(df), "resolution": resolution,
                  "resolution_tol": {f"{int(round(t * 100))}cm": resolution_table(rows, tol=t) for t in (0.02, 0.04)},
                  "reachability": (reachability_table(vf) if not vf.empty else None), "value_of_availability": value_of_availability(rows),
                  "cost": {"records_per_observed_object": (float(vf.groupby(["layout_id", "k", "obj"]).size().mean()) if not vf.empty else None), "views_used_mean": vmean,
                           "molmo_latency_mean_s": (_num(pd.to_numeric(vf["latency_s"], errors="coerce").mean()) if not vf.empty else None), "molmo_wall_mean_s": wall,
                           "render_reach_allowance_s": RENDER_REACH_S,
                           "observation_time_s_per_resolved_doubt": (None if vmean is None or wall is None else float(vmean * (wall + RENDER_REACH_S))),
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
    """D-1 to D-4 of the pre-declaration (the numbers are THRESHOLDS), each over both scenes; a missing scene (its detail is None) or a missing value fails the clause."""
    scenes = ("scene1", "scene2")
    T = THRESHOLDS
    out = {k: {"holds": False, "detail": {}} for k in T}
    ok = {k: [] for k in out}
    for s in scenes:
        r = rep.get(s)
        if not isinstance(r, dict):
            for k in ok:
                out[k]["detail"][s] = None; ok[k].append(False)
            continue
        rec, rate = _pt(r, "trigger", "primary", "recall", "point"), _pt(r, "trigger", "primary", "rate", "point")
        out["D-1"]["detail"][s] = {"recall": rec, "rate": rate}
        ok["D-1"].append(rec is not None and rate is not None and rec >= T["D-1"]["recall_min"] - EPS and rate <= T["D-1"]["rate_max"] + EPS)
        la = _pt(r, "resolution", "primary", "lookalike_or_nowhere")
        res, prec, first = _pt(la, "resolved", "point"), _pt(la, "precision", "point"), _pt(la, "first_view_share")
        out["D-2"]["detail"][s] = {"resolved": res, "precision": prec, "first_view_share": first}
        ok["D-2"].append(all(v is not None for v in (res, prec, first)) and res >= T["D-2"]["resolved_min"] - EPS and prec >= T["D-2"]["precision_min"] - EPS
                         and first >= T["D-2"]["first_view_share_min"] - EPS)
        pa, kept = _pt(r, "resolution", "primary", "all_doubts", "precision", "point"), _pt(r, "resolution", "primary", "control_own_kept", "point")
        out["D-3"]["detail"][s] = {"precision": pa, "control_own_kept": kept}
        ok["D-3"].append(pa is not None and kept is not None and pa >= T["D-3"]["precision_min"] - EPS and kept >= T["D-3"]["control_own_kept_min"] - EPS)
        sa, cc = _pt(r, "reachability", "S", "available_and_free_true", "point"), _pt(r, "reachability", "C", "collides_in_truth_given_available", "point")
        out["D-4"]["detail"][s] = {"S_available_free": sa, "C_collides_given_available": cc}
        ok["D-4"].append(sa is not None and cc is not None and sa >= T["D-4"]["S_available_free_min"] - EPS and cc <= T["D-4"]["C_collides_max"] + EPS)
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
        L += [f"## {s}: {r['n_objects']} working objects, {r['n_primary']} fired the primary trigger, {r['n_triggered']} observed as triggered, {r['n_control']} observed as controls; "
              f"home landings {json.dumps(r['home_kinds'])}", ""]
        if r["own_body_share_by_condition"]:
            L += ["| home estimate by condition | own body | landings |", "|---|---|---|"]
            L += [f"| {c} | {_ci_s(d)} | {json.dumps(r['home_kinds_by_condition'][c])} |" for c, d in r["own_body_share_by_condition"].items()]
            L.append("")
        L += ["| trigger rule | rate | recall (off-body) | false alarm (own body) |", "|---|---|---|---|"]
        for rule in RULES:
            t = r["trigger"][rule]
            L.append(f"| {rule} | {_ci_s(t['rate'])} | {_ci_s(t['recall'])} | {_ci_s(t['false_alarm'])} |")
        L += ["", "| resolution (primary order) | n | resolved | precision | first-view share | views used | adopting view | agreed with | agreed with, W fired |", "|---|---|---|---|---|---|---|---|---|"]
        res = r["resolution"]["primary"]
        for name, b in (("all doubts", res["all_doubts"]), ("look-alike or no body", res["lookalike_or_nowhere"]), *((f"doubts: {k}", v) for k, v in res["doubts"].items()), ("control", res["control"])):
            if b:
                L.append(f"| {name} | {b['n']} | {_ci_s(b['resolved'])} | {_ci_s(b['precision'])} | {_ci_s(b['first_view_ci'])} | {json.dumps(b['views_used'])} | {json.dumps(b['adopting_view'])} | "
                         f"{json.dumps(b['agreed_with'])} | {json.dumps(b['agreed_with_w_fired'])} |")
        L += [f"control: own-body home estimates kept {_ci_s(res['control_own_kept'])}; wrong home estimates confirmed by agreement {_ci_s(res['control_wrong_confirmed'])}", ""]
        for name in ("family_only", "S_only"):
            b = r["resolution"][name]["all_doubts"]
            if b:
                L.append(f"variant {name}: all doubts resolved {_ci_s(b['resolved'])}, precision {_ci_s(b['precision'])}")
        for name, rt in r["resolution_tol"].items():
            b = rt["all_doubts"]
            if b:
                L.append(f"variant adoption tolerance {name}: all doubts resolved {_ci_s(b['resolved'])}, precision {_ci_s(b['precision'])}")
        if res["per_prompt"]:
            L += ["", "| doubts by prompt (primary order) | n | resolved | precision |", "|---|---|---|---|"]
            L += [f"| {p} | {b['n']} | {_ci_s(b['resolved'])} | {_ci_s(b['precision'])} |" for p, b in res["per_prompt"].items()]
        if r["reachability"]:
            rt = r["reachability"]
            L += ["", "| view | n | IK ok | free vs planning given IK ok | available | collides in truth given available | own body when available | agrees with a candidate when available |", "|---|---|---|---|---|---|---|---|"]
            for view in ORDER:
                p = rt["per_view"].get(view)
                if p:
                    L.append(f"| {view} | {p['n']} | {_f(p['ik_ok'])} | {_ci_s(p['free_est_rate'])} | {_ci_s(p['available'])} | {_ci_s(p['collides_in_truth_given_available'])} | "
                             f"{_ci_s(p['own_when_available'])} | {_ci_s(p['agrees_when_available'])} |")
            L.append("")
            L += [f"colliding body pairs in truth, available views, five most frequent: {view} {json.dumps(rt['per_view'][view]['colliding_pairs_true'])}"
                  for view in ORDER if rt["per_view"].get(view, {}).get("colliding_pairs_true")]
            L += [f"S tier available and free in truth {_ci_s(rt['S']['available_and_free_true'])}; C tier collides in truth given available {_ci_s(rt['C']['collides_in_truth_given_available'])}; availability by band {json.dumps(rt['by_band'])}"]
        v, c = r["value_of_availability"], r["cost"]
        L += ["", f"Value of availability: {v['n_bad']} doubts unresolved or resolved wrongly; a hypothetical view would have resolved {v['hypothetical_resolves']}, rightly {v['hypothetical_resolves_rightly']}; "
              f"unavailable share of a doubt's records (doubt-weighted, triggered doubts only) by band {json.dumps(v['unavailable_share_by_band_doubt_weighted'])} over {json.dumps(v['n_doubts_by_band'])} doubts, "
              f"by crowding {json.dumps(v['unavailable_share_by_crowding_doubt_weighted'])} over {json.dumps(v['n_doubts_by_crowding'])} doubts",
              f"Cost: {json.dumps(c)}",
              f"Projection (not a measurement): observation time per resolved doubt {_f(c['observation_time_s_per_resolved_doubt'], 1)} s = mean views used {_f(c['views_used_mean'], 2)} x "
              f"(Molmo wall time per view {_f(c['molmo_wall_mean_s'], 2)} s + {c['render_reach_allowance_s']} s allowance for the render pair and the reachability check)", ""]
    L += ["## Verdicts", ""]
    for k, v in rep["verdicts"].items():
        L.append(f"- {k}: holds {v['holds']}; {json.dumps(v['detail'])}")
    return "\n".join(L) + "\n"
