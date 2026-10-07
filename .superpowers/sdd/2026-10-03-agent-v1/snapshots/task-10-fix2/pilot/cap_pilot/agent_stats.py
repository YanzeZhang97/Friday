"""Statistics of the agent evaluation (spec Section 9): success per plan and paired differences with cluster bootstrap by parent layout, the noise floor from
two identical runs, identity and cost metrics, calibration of the table, decision regret (a lower bound), drift, cold against warm, the gates E-1 to E-5
(fail closed, compared inclusively), markdown. Units: a state is (layout_id, k); an episode is one plan branch of a state, (layout_id, k, plan) (spec 4.4,
amended at pre-flight). A comparison with a run that has fewer perturbations (the k = 1 ablations and sweep) restricts B2 to that run's k values."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean

THRESHOLDS = {"E-1": {"lower_bound_at_least_delta": True}, "E-2": {"right_before_act_min": 0.90, "unit": "plan"},
              "E-3": {"extra_time_median_max_s": 6.0, "in_loop_questions_per_state_max": 1.0, "proactive_per_pair_per_environment_max": 1},
              "E-4": {"abs_calibration_gap_max": 0.10, "bin_n_min": 20}, "E-5": {"success_not_lower": True, "time_lower": True}}
EPS = 1e-9
RESOLUTION_ROUTINES = ("VerifyMarked", "ObserveView", "AskUser")
EPISODE = ["layout_id", "k", "plan"]
DECLARED_SCENES = ("scene1", "scene2")         # E-1 holds "in both scenes" (spec 9.4)


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def load_run(dir_: str) -> dict:
    """The run's tables. A missing run directory or plans.eval.jsonl raises FileNotFoundError: an analysis must not show an empty arm (R-58). An invalid
    layout (its settle check failed) has a row in plans.jsonl and plans.eval.jsonl but no plan to score: left out (R-50)."""
    if not os.path.isdir(dir_):
        raise FileNotFoundError(f"run directory not found: {dir_}")
    if not os.path.exists(os.path.join(dir_, "plans.eval.jsonl")):
        raise FileNotFoundError(f"plans.eval.jsonl not found: {os.path.join(dir_, 'plans.eval.jsonl')}")
    valid = lambda rows: [r for r in rows if not r.get("invalid")]
    return {"dir": dir_, "meta": (json.load(open(os.path.join(dir_, "meta.json"))) if os.path.exists(os.path.join(dir_, "meta.json")) else {}),
            "steps": pd.DataFrame(_rows(os.path.join(dir_, "steps.jsonl"))), "steps_eval": pd.DataFrame(_rows(os.path.join(dir_, "steps.eval.jsonl"))),
            "plans": pd.DataFrame(valid(_rows(os.path.join(dir_, "plans.jsonl")))), "plans_eval": pd.DataFrame(valid(_rows(os.path.join(dir_, "plans.eval.jsonl"))))}


def k_values(run: dict) -> set:
    pe = run["plans_eval"]
    return set(int(v) for v in pe["k"].unique()) if len(pe) and "k" in pe else set()


def restrict_k(run: dict, ks) -> dict:
    """The run limited to the perturbations `ks` (every table that has a k column)."""
    ks = set(int(k) for k in ks)
    out = dict(run)
    for key in ("steps", "steps_eval", "plans", "plans_eval"):
        df = run[key]
        out[key] = df[df["k"].isin(ks)] if len(df) and "k" in df else df
    return out


def _ci(values, groups, n_boot=1000, seed=0) -> dict:
    v = np.asarray(values, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def success_by_plan(plans_eval: pd.DataFrame) -> dict:
    if len(plans_eval) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    return _ci(plans_eval["success"].astype(float), plans_eval["parent_id"])


def paired_diff(a: dict, b: dict) -> dict:
    """a minus b, paired on (layout_id, k, plan): only the k values both runs have enter."""
    key = ["layout_id", "k", "plan"]
    if len(a["plans_eval"]) == 0 or len(b["plans_eval"]) == 0:
        return {"point": None, "ci": [None, None], "n_pairs": 0}
    m = a["plans_eval"][key + ["parent_id", "success"]].merge(b["plans_eval"][key + ["success"]], on=key, suffixes=("_a", "_b"))
    d = m["success_a"].astype(float) - m["success_b"].astype(float)
    out = _ci(d, m["parent_id"]); out["n_pairs"] = int(len(m)); return out


def noise_floor(a: dict, b: dict) -> float:
    pa, pb = success_by_plan(a["plans_eval"])["point"], success_by_plan(b["plans_eval"])["point"]
    return abs(pa - pb) if pa is not None and pb is not None else None


def identity_metrics(run: dict) -> dict:
    """E-2: per plan branch, right when every acted call in it had the target on its own body before acting; the share's denominator is the number of plan
    branches with an executed act (`plans_with_act`, of all `plans`: an abstaining branch is left out of the share, R-53); acted-on-wrong counted per step."""
    e = run["steps_eval"]
    if len(e) == 0:
        return {"target_right_before_act": {"point": None, "ci": [None, None], "n": 0}, "plans_with_act": 0, "plans": 0, "acted_on_wrong": {"n": 0, "count": 0, "rate": None}}
    acted = e[e["target_right_before_act"].notna()]
    if len(acted):
        per_plan = acted.groupby(EPISODE).agg(right=("target_right_before_act", lambda s: float(all(bool(v) for v in s))), parent_id=("parent_id", "first"))
        right = _ci(per_plan["right"], per_plan["parent_id"])
    else:
        right = {"point": None, "ci": [None, None], "n": 0}
    return {"target_right_before_act": right, "plans_with_act": int(right["n"]), "plans": int(e.groupby(EPISODE).ngroups),
            "acted_on_wrong": {"n": int(len(e)), "count": int(e["acted_on_wrong"].sum()), "rate": float(e["acted_on_wrong"].mean())}}


def abstention_metrics(run: dict) -> dict:
    """Spec 9.2 abstentions (R-53), per episode (layout_id, k, plan): the mean number of steps that abstained, the share of episodes in which no step acted
    (E-2's share leaves these out), and the agent's outcome counts over the steps."""
    s = run["steps"]
    if not len(s):
        return {"abstentions_per_episode": None, "share_episodes_without_act": None, "episodes": 0, "outcomes_agent": {}}
    g = s.groupby(EPISODE)
    return {"abstentions_per_episode": float(g["abstained"].sum().mean()), "share_episodes_without_act": float((~g["acted"].any()).mean()), "episodes": int(g.ngroups),
            "outcomes_agent": {str(o): int(n) for o, n in s["outcome_agent"].value_counts().sort_index().items()}}


def agent_time(actions) -> float:
    """The agent's own seconds in a step (E-3, R-49): the charged cost_s of every action except the executor's (Act, ActRaised), plus the checks recorded
    inside an Act record (the wrist yes/no, the blocked neighbours' VerifyMarked: pre_checks). The executor's simulated seconds are left out."""
    t = 0.0
    for x in actions or []:
        if x.get("routine") in ("Act", "ActRaised"):
            t += sum(float(c.get("cost_s") or 0.0) for c in (x.get("pre_checks") or []))
        else:
            t += float(x.get("cost_s") or 0.0)
    return t


def _time_per_episode(run: dict, agent_only: bool) -> pd.Series:
    """Seconds per episode (layout_id, k, plan): the agent's own time (agent_time) or the steps' total time_s (the executor's simulated seconds included)."""
    s = run["steps"]
    if not len(s):
        return pd.Series(dtype=float)
    t = s["actions"].apply(agent_time) if agent_only else s["time_s"].astype(float)
    return t.groupby([s[c] for c in EPISODE]).sum()


def _proactive(s: pd.DataFrame) -> tuple:
    """(unique clarification ids, the largest number of states one id was asked in): the step records repeat a state's entries; the tag names the state."""
    if not len(s) or "proactive" not in s:
        return 0, 0
    asked = {}
    for entries in s["proactive"]:
        for p in entries or []:
            if p.get("skipped"):                                       # no mark visible: nothing was asked, the budget stays unspent (R-16)
                continue
            asked.setdefault(p["id"], set()).add(p.get("tag"))
    return len(asked), max((len(t) for t in asked.values()), default=0)


def cost_metrics(run: dict, ref_run: dict | None) -> dict:
    """Time per episode, total and the agent's own (R-49); questions, proactive clarifications and resolution actions; against a reference run (B1 for E-3)
    the median difference paired by episode of the agent's own time (extra_time_median_s, read by E-3) and of the total time."""
    tt, ta = _time_per_episode(run, False), _time_per_episode(run, True); s = run["steps"]
    n_ids, max_per_pair = _proactive(s)
    out = {"time_per_episode_median_s": (float(tt.median()) if len(tt) else None), "agent_time_per_episode_median_s": (float(ta.median()) if len(ta) else None),
           "questions_per_state": (float(s.groupby(EPISODE)["questions"].sum().mean()) if len(s) else None),          # mean over episodes (spec 4.4)
           "proactive_questions": n_ids, "proactive_max_per_pair": max_per_pair,
           "resolution_actions_per_state": (float(s["actions"].apply(lambda a: sum(1 for x in a if x.get("resolution"))).groupby([s[c] for c in EPISODE]).sum().mean()) if len(s) else None)}   # the loop's own flag (R-37): an unavailable view or a skipped question is no resolution action
    if ref_run is not None:
        def extra(a, b):
            j = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
            return float((j["a"] - j["b"]).median()) if len(j) else None
        out["extra_time_median_s"] = extra(ta, _time_per_episode(ref_run, True))                  # the agent's own time, paired by episode (E-3, R-49)
        out["extra_total_time_median_s"] = extra(tt, _time_per_episode(ref_run, False))
    return out


def calibration(run: dict) -> dict:
    ups = [u for us in run["steps"]["updates"] for u in us] if len(run["steps"]) else []
    if not ups:
        return {"brier": None, "bins": [], "n": 0}
    p = np.array([u["p_before"] for u in ups], float); y = np.array([1.0 if u["success"] else 0.0 for u in ups])
    bins = []
    idx = np.clip(np.floor(10 * p + EPS).astype(int), 0, 9)          # one integer bin index per value, no float bin edges (R-47); p = 1.0 joins the last bin
    for i in sorted(set(idx.tolist())):
        m = idx == i
        bins.append({"lo": i / 10, "hi": (i + 1) / 10, "n": int(m.sum()), "predicted": float(p[m].mean()), "realised": float(y[m].mean())})
    by_routine = {}
    for r in sorted({u["routine"] for u in ups}):
        sel = [u for u in ups if u["routine"] == r]
        by_routine[r] = {"n": len(sel), "predicted": float(np.mean([u["p_before"] for u in sel])), "realised": float(np.mean([1.0 if u["success"] else 0.0 for u in sel]))}
    return {"brier": float(np.mean((p - y) ** 2)), "bins": bins, "n": int(len(ups)), "by_routine": by_routine}


def regret(run: dict) -> dict:
    """Decision regret per step: when some tried routine left the leader on the right body, the resolution cost spent minus the cost of the cheapest such
    routine, a lower bound on the regret against the oracle choice; when none did, the whole spent cost. Costs are the ones each action recorded (`cost_s`,
    a routine's largest charge), so a run's own ask cost counts. Steps and eval records are paired by call_id (R-57); no pair gives None."""
    s, e = run["steps"], run["steps_eval"]
    if len(s) == 0 or len(e) == 0:
        return {"n_steps": 0, "mean_regret_s": None, "median_regret_s": None}
    ev = {r["call_id"]: r for _, r in e.iterrows()}
    regs = []
    for _, a in s.iterrows():
        b = ev.get(a["call_id"])
        if b is None:
            continue
        res = [x for x in a["actions"] if x.get("routine") in RESOLUTION_ROUTINES]
        cost = {}
        for x in res:                                                          # the routine's full cost: the largest it was charged (an unavailable view or a skipped question charges less)
            cost[x["routine"]] = max(cost.get(x["routine"], 0.0), float(x.get("cost_s") or 0.0))
        spent = sum(float(x.get("cost_s") or 0.0) for x in res)
        right = [cost[r["routine"].split(":")[0]] for r in (b.get("resolution_landings") or []) if r.get("landing_after") == a["target"] and r["routine"].split(":")[0] in cost]
        regs.append(spent - min(right) if right else spent)
    if not regs:
        return {"n_steps": 0, "mean_regret_s": None, "median_regret_s": None}
    return {"n_steps": int(len(regs)), "mean_regret_s": float(np.mean(regs)), "median_regret_s": float(np.median(regs))}


def drift(run: dict) -> dict:
    s = run["steps"]
    if len(s) == 0:
        return {"first_third": None, "last_third": None}
    idx = s["state_index"]; q1, q2 = idx.quantile(1 / 3), idx.quantile(2 / 3)
    def cal(sub):
        ups = [u for us in sub["updates"] for u in us]
        return None if not ups else {"n": len(ups), "predicted": float(np.mean([u["p_before"] for u in ups])), "realised": float(np.mean([1.0 if u["success"] else 0.0 for u in ups]))}
    return {"first_third": cal(s[idx <= q1]), "last_third": cal(s[idx >= q2])}


def cold_warm(run: dict) -> dict:
    """Spec 9.2 cold against warm (R-62): success per plan and the agent's own time per episode with every state ("cold": the run's first state, which pays
    the proactive clarifications, included) and without the first state ("warm")."""
    pe = run["plans_eval"]
    if len(pe) == 0:
        return {"cold": {"n": 0}, "warm": {"n": 0}, "first_state_index": None, "agent_time_cold_median_s": None, "agent_time_warm_median_s": None}
    i0 = pe["state_index"].min(); first = pe["state_index"] == i0
    s = run["steps"]
    ta, tw = _time_per_episode(run, True), _time_per_episode({"steps": (s[s["state_index"] != i0] if len(s) else s)}, True)
    return {"cold": success_by_plan(pe), "warm": success_by_plan(pe[~first]), "first_state_index": int(i0),
            "agent_time_cold_median_s": (float(ta.median()) if len(ta) else None), "agent_time_warm_median_s": (float(tw.median()) if len(tw) else None)}


def ask_sweep(runs_by_cost: dict, b2: dict | None) -> dict:
    """The ask-cost sensitivity (spec 9.5): success and cost of each sweep run (k = 1), and B2 on the same k values as the point at B2's own ask cost."""
    out = {str(c): {"k": sorted(k_values(r)), "success": success_by_plan(r["plans_eval"]), "cost": cost_metrics(r, None)} for c, r in runs_by_cost.items()}
    ks = set().union(*[k_values(r) for r in runs_by_cost.values()]) if runs_by_cost else set()
    if b2 is not None and ks:
        r = restrict_k(b2, ks)
        out["B2_same_k"] = {"k": sorted(ks), "ask_cost": b2["meta"].get("ask_cost"), "success": success_by_plan(r["plans_eval"]), "cost": cost_metrics(r, None)}
    return out


def report(runs: dict, ask_sweep: dict | None) -> dict:
    rep = {"scenes": {}}
    for scene, arms in runs.items():
        R = {"success": {a: success_by_plan(r["plans_eval"]) for a, r in arms.items()}, "identity": {a: identity_metrics(r) for a, r in arms.items()},
             "abstention": {a: abstention_metrics(r) for a, r in arms.items()},
             "cost": {a: cost_metrics(r, arms.get("B1")) for a, r in arms.items()}, "paired": {}, "vs_B2": {},
             "calibration": (calibration(arms["B2"]) if "B2" in arms else None), "regret": (regret(arms["B2"]) if "B2" in arms else None),
             "drift": (drift(arms["B2"]) if "B2" in arms else None), "cold_warm": {a: cold_warm(r) for a, r in arms.items()},
             "delta": (noise_floor(arms["B2"], arms["B2rep"]) if "B2" in arms and "B2rep" in arms else None)}
        for a in arms:
            if a not in ("B0", "B1", "B2rep") and "B0" in arms:
                R["paired"][f"{a}-B0"] = paired_diff(arms[a], arms["B0"])
            if a not in ("B0", "B1", "B2rep") and "B1" in arms:
                R["paired"][f"{a}-B1"] = paired_diff(arms[a], arms["B1"])
            if a.startswith("B2-") and "B2" in arms:
                R["paired"][f"B2-{a}"] = paired_diff(arms["B2"], arms[a])
            if a != "B2" and "B2" in arms:                                  # B2 on the other run's k values only (the k = 1 runs)
                ks = k_values(arms[a]); b2 = restrict_k(arms["B2"], ks)
                R["vs_B2"][a] = {"k": sorted(ks), "b2_success": success_by_plan(b2["plans_eval"]),
                                 "b2_cost": cost_metrics(b2, restrict_k(arms["B1"], ks) if "B1" in arms else None)}
        rep["scenes"][scene] = R
    rep["ask_sweep"] = ask_sweep
    return rep


def gates(rep: dict) -> dict:
    scenes = rep.get("scenes", {})
    def e1(R):
        d, p = R.get("delta"), R["paired"].get("B2-B0")
        return None if d is None or p is None or p["ci"][0] is None else bool(p["ci"][0] + EPS >= d)
    def e2(R):
        i = R["identity"].get("B2"); i1 = R["identity"].get("B1")
        if not i or not i1 or i["target_right_before_act"]["point"] is None:
            return None
        return bool(i["target_right_before_act"]["point"] + EPS >= THRESHOLDS["E-2"]["right_before_act_min"] and i["acted_on_wrong"]["count"] < i1["acted_on_wrong"]["count"])
    def e3(R):
        c = R["cost"].get("B2")
        if not c or c.get("extra_time_median_s") is None or c.get("questions_per_state") is None:
            return None
        th = THRESHOLDS["E-3"]
        return bool(c["extra_time_median_s"] <= th["extra_time_median_max_s"] + EPS and c["questions_per_state"] <= th["in_loop_questions_per_state_max"] + EPS
                    and c["proactive_max_per_pair"] <= th["proactive_per_pair_per_environment_max"])
    def e4(R):
        cal = R.get("calibration")
        if not cal or not cal["bins"]:
            return None
        big = [b for b in cal["bins"] if b["n"] >= THRESHOLDS["E-4"]["bin_n_min"]]
        return None if not big else bool(all(abs(b["predicted"] - b["realised"]) <= THRESHOLDS["E-4"]["abs_calibration_gap_max"] + EPS for b in big))
    def e5(R):
        p, v, cf = R["paired"].get("B2-B2-fixed"), R.get("vs_B2", {}).get("B2-fixed"), R["cost"].get("B2-fixed")
        if p is None or p["ci"][0] is None or not v or not cf or v["b2_cost"]["time_per_episode_median_s"] is None or cf["time_per_episode_median_s"] is None:
            return None
        return bool(p["ci"][1] >= 0 and v["b2_cost"]["time_per_episode_median_s"] < cf["time_per_episode_median_s"])
    out = {}
    for name, fn in (("E-1", e1), ("E-2", e2), ("E-3", e3), ("E-4", e4), ("E-5", e5)):
        per = {s: fn(R) for s, R in scenes.items()}
        verdict = bool(per) and all(v is True for v in per.values())
        if name == "E-1" and per:                                          # both declared scenes present and passing; one missing: reported, not passed (R-54)
            verdict = None if any(sc not in per for sc in DECLARED_SCENES) else all(per[sc] is True for sc in DECLARED_SCENES)
        out[name] = {"per_scene": per, "verdict": verdict}
    return out


def fmt(x, nd=3):
    return "–" if x is None else f"{x:.{nd}f}"


def fci(c):
    return "–" if not c or c.get("point") is None else f"{c['point']:.3f} [{c['ci'][0]:.3f}, {c['ci'][1]:.3f}] (n={c.get('n', c.get('n_pairs'))})"


def render_markdown(rep: dict) -> str:
    L = ["# Agent v1 evaluation report", ""]
    g = gates(rep)
    L += ["## Gates", "", "| gate | verdict | per scene |", "|---|---|---|"] + [f"| {k} | {v['verdict']} | {json.dumps(v['per_scene'])} |" for k, v in g.items()] + [""]
    L += [f"E-1 needs both declared scenes ({', '.join(DECLARED_SCENES)}): None means one is missing (reported, not passed).", ""]
    for scene, R in rep.get("scenes", {}).items():
        L += [f"## {scene}", "", f"Noise floor δ (two B2 runs): {fmt(R.get('delta'))}", "",
              "| arm | success per plan | target right before act (per plan) | acted on wrong (steps) | time per episode, total / agent (s) | extra over B1, agent / total (s) | questions per episode | proactive (pairs) |",
              "|---|---|---|---|---|---|---|---|"]
        for a in R["success"]:
            i, c = R["identity"][a], R["cost"][a]
            L.append(f"| {a} | {fci(R['success'][a])} | {fci(i['target_right_before_act'])} | {i['acted_on_wrong']['count']} of {i['acted_on_wrong']['n']} | "
                     f"{fmt(c['time_per_episode_median_s'], 1)} / {fmt(c['agent_time_per_episode_median_s'], 1)} | {fmt(c.get('extra_time_median_s'), 1)} / {fmt(c.get('extra_total_time_median_s'), 1)} | "
                     f"{fmt(c['questions_per_state'], 2)} | {c['proactive_questions']} (max {c['proactive_max_per_pair']} per pair) |")
        L += ["", "| arm | plans with an executed act (E-2 denominator) | abstentions per episode | episodes without an act | agent outcomes (steps) |", "|---|---|---|---|---|"]
        L += [f"| {a} | {R['identity'][a]['plans_with_act']} of {R['identity'][a]['plans']} | {fmt(ab['abstentions_per_episode'], 2)} | {fmt(ab['share_episodes_without_act'], 2)} | "
              f"{json.dumps(ab['outcomes_agent'])} |" for a, ab in R["abstention"].items()]
        L += ["", "| paired difference | value |", "|---|---|"] + [f"| {k} | {fci(v)} |" for k, v in R["paired"].items()]
        if R.get("vs_B2"):
            L += ["", "| arm | its k | B2 on those k: success | B2 on those k: time per episode (s) |", "|---|---|---|---|"]
            L += [f"| {a} | {v['k']} | {fci(v['b2_success'])} | {fmt(v['b2_cost']['time_per_episode_median_s'], 1)} |" for a, v in R["vs_B2"].items()]
        cal = R.get("calibration")
        if cal and cal["bins"]:
            L += ["", f"Calibration (B2): Brier {fmt(cal['brier'])}, n = {cal['n']}", "", "| bin | n | predicted | realised |", "|---|---|---|---|"] + [f"| {b['lo']:.1f}-{b['hi']:.1f} | {b['n']} | {b['predicted']:.3f} | {b['realised']:.3f} |" for b in cal["bins"]]
        if R.get("regret"):
            L += ["", f"Regret (B2; a lower bound where a tried routine landed right, else the spent cost): mean {fmt(R['regret'].get('mean_regret_s'), 2)} s over {R['regret']['n_steps']} steps"]
        if R.get("cold_warm"):
            L += ["", "| arm | success, all states (cold) | success without the first state (warm) | agent time per episode, cold / warm (s) |", "|---|---|---|---|"]
            L += [f"| {a} | {fci(cw['cold'])} | {fci(cw['warm'])} | {fmt(cw.get('agent_time_cold_median_s'), 1)} / {fmt(cw.get('agent_time_warm_median_s'), 1)} |" for a, cw in R["cold_warm"].items()]
            L += [""]
    if rep.get("ask_sweep"):
        L += ["## Ask-cost sensitivity", "", "```", json.dumps(rep["ask_sweep"], indent=1), "```"]
    return "\n".join(L)
