"""Statistics of the LIBERO-Pro benchmark runs (spec 2026-10-11 §3, §6; pre-declaration `docs/capability-bench-libero-predeclaration.md` §3–§4).

Reads a run directory of `scripts/run_bench_libero.py`: `plans.eval.jsonl` (truth columns `bddl_success`, `cf_success`, `side_effect_violation`),
`plans.jsonl` (the chosen plan), `steps.eval.jsonl` / `steps.jsonl` (the failing call's stage) and the driver log beside the directory (wall seconds per
state). One episode per locked initial state. Per task: exact binomial 95 % intervals. Per variant: the macro-average over the ten tasks with a
task-cluster bootstrap (B = 2000, fixed seed). Between arms: differences paired by (suite, task, variant, seed, protocol) with a parent-cluster
bootstrap. The headline is collision-free success; questions and time are co-reported; successes per hour is the abstract's scalar; the λ re-scoring
is an appendix (B-0048). Nothing here touches an agent decision or an agent-visible file."""
from __future__ import annotations
import json, os, re
import numpy as np
import pandas as pd
from scipy.stats import beta as _beta
from cap_pilot.perception_stats import cluster_bootstrap_mean

STATE_KEY = ["suite", "task", "variant", "seed", "protocol"]
VARIANTS = ("base", "swap", "task")
GRASP_STAGES = frozenset({"grasp_plan", "grasp_exec", "lift"})
TRANSPORT_STAGES = frozenset({"transport_plan", "transport_exec"})
PLACE_STAGES = frozenset({"release", "return"})
STAGES = ("success", "side_effect", "grounding", "grasp", "transport", "place", "predicate", "agent_stop", "no_act", "other", "instruction", "invalid")
STAGE_NOTE = {"success": "collision-free success", "side_effect": "LIBERO's predicate true, another object moved > tolerance, toppled or off the surface",
              "grounding": "the first failed call acted on the wrong object", "grasp": "grasp planning, grasp execution or lift failed",
              "transport": "transport planning or execution failed", "place": "release or return failed", "predicate": "every call succeeded by the pilot's rule but LIBERO's predicate is false",
              "agent_stop": "the call succeeded by the truth but the agent's verdict stopped the plan", "no_act": "the agent did not act (abstained, raised or found no feasible grasp)",
              "other": "unclassified failure stage", "instruction": "the instruction could not be parsed", "invalid": "the initial state failed the settle check"}
LAMBDAS = (60.0, 150.0, 300.0, 1000.0)
# ASPIRE Table 2 (seeds 1-50, 10 tasks macro-averaged, BDDL metric), as printed (spec §2 item 7); Pos = `_swap`, Task = `_task` (spec §2 item 3).
CITED = [("ASPIRE (cited)", 0.98, 0.95, "fix-loop LLM tokens as reported", "released `reset()` applies the first initial state for every seed"),
         ("CaP-Agent0 (cited)", 0.22, 0.18, "a program generated per seed, with retries", "as cited"),
         ("pi0.5 (cited)", 0.17, 0.01, "demonstration fine-tuning", "as cited"),
         ("pi0 (cited)", 0.00, 0.00, "demonstration fine-tuning", "as cited"),
         ("OpenVLA (cited)", 0.00, 0.00, "demonstration fine-tuning", "as cited")]
OUR_ADAPTATION = "episodes of own experience and answered questions; zero LLM tokens at run time"


def exact_ci(k: int, n: int, alpha: float = 0.05):
    """Clopper-Pearson interval of k successes in n."""
    if n == 0:
        return (None, None)
    lo = 0.0 if k == 0 else float(_beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(_beta.ppf(1 - alpha / 2, k + 1, n - k))
    return (lo, hi)


def _rows(path):
    return [json.loads(l) for l in open(path) if l.strip()] if os.path.exists(path) else []


def _key(r):
    return tuple(r.get(k) for k in STATE_KEY)


def short_task(task: str) -> str:
    return task.replace("pick_up_the_", "").replace("_and_place_it_in_the_basket", "")


WALL_LINE = re.compile(r"\[\s*[\d.]+s total,\s*([\d.]+)s this state;\s*\d+/\d+\]\s+(\S+)\s+(\S+)\s+arm=")


def wall_from_log(log_path):
    """Wall seconds per (layout_id, protocol) from the driver's progress lines; empty when the log is absent."""
    out = {}
    if not log_path or not os.path.exists(log_path):
        return out
    for line in open(log_path, errors="replace"):
        m = WALL_LINE.search(line)
        if m:
            out[(m.group(2), m.group(3))] = float(m.group(1))
    return out


def classify_stage(ep: dict, steps: list) -> str:
    """One label per episode (spec §6, Table B2): the truth columns first, then the first failed call's stage. `steps` are the state's steps.eval rows
    with `_acted` copied from steps.jsonl (None when unknown)."""
    if ep.get("invalid"):
        return "instruction" if "instruction" in str(ep.get("message", "")).lower() else "invalid"
    if ep.get("cf_success"):
        return "success"
    if ep.get("bddl_success") and ep.get("side_effect_violation"):
        return "side_effect"
    steps = sorted(steps, key=lambda r: (r.get("call_index") or 0))
    failed = [r for r in steps if r.get("outcome_agent") != "success" or not r.get("call_success")]
    if not failed:
        return "predicate"
    r = failed[0]
    if r.get("_acted") is False:
        return "no_act"
    if r.get("acted_on_wrong"):
        return "grounding"
    if r.get("call_success") and r.get("outcome_agent") != "success":
        return "agent_stop"
    fs = r.get("failure_stage") or (r.get("call") or {}).get("failure_stage")
    if fs in GRASP_STAGES:
        return "grasp"
    if fs in TRANSPORT_STAGES:
        return "transport"
    if fs in PLACE_STAGES:
        return "place"
    return "no_act" if fs is None else "other"


EP_COLS = STATE_KEY + ["layout_id", "parent_id", "state_index", "init_index", "target_name", "plan", "bddl_success", "cf_success", "side_effect_violation",
                       "raw_success", "time_s", "questions", "n_calls_attempted", "band", "clearance"]


def load_arm(dir_: str, log: str | None = None) -> dict:
    """The arm's episodes, one per state. Raises when the directory or plans.eval.jsonl is missing (an analysis must not show an empty arm) and when a
    state has several plan rows without a `chosen_plan` (the benchmark reports one plan per state)."""
    if not os.path.isdir(dir_):
        raise FileNotFoundError(f"run directory not found: {dir_}")
    pe = _rows(os.path.join(dir_, "plans.eval.jsonl"))
    if not pe:
        raise FileNotFoundError(f"plans.eval.jsonl missing or empty: {dir_}")
    meta = json.load(open(os.path.join(dir_, "meta.json"))) if os.path.exists(os.path.join(dir_, "meta.json")) else {}
    chosen = {_key(r): r["chosen_plan"] for r in _rows(os.path.join(dir_, "plans.jsonl")) if r.get("chosen_plan") is not None}
    steps_by = {}
    for r in _rows(os.path.join(dir_, "steps.eval.jsonl")):
        steps_by.setdefault((r.get("layout_id"), r.get("protocol"), r.get("plan")), []).append(r)
    acted_by = {r["call_id"]: r.get("acted") for r in _rows(os.path.join(dir_, "steps.jsonl")) if r.get("call_id")}
    wall = wall_from_log(log or (dir_.rstrip("/") + ".log"))
    groups = {}
    for r in pe:
        groups.setdefault(_key(r), []).append(r)
    eps = []
    for key, rows in groups.items():
        if len(rows) > 1:
            inv = [r for r in rows if r.get("invalid")]
            if inv:
                rows = inv[:1]
            else:
                cp = chosen.get(key)
                rows = [r for r in rows if r.get("plan") == cp] if cp is not None else []
                if len(rows) != 1:
                    raise ValueError(f"state {key}: {len(groups[key])} plan rows and no single chosen_plan in plans.jsonl; the benchmark reports one plan per state")
        r = rows[0]
        steps = steps_by.get((r.get("layout_id"), r.get("protocol"), r.get("plan")), [])
        for s in steps:
            s["_acted"] = acted_by.get(s.get("call_id"))
        ep = {c: r.get(c) for c in EP_COLS}
        ep["invalid"] = bool(r.get("invalid")); ep["message"] = r.get("message"); ep["stage"] = classify_stage(r, steps)
        ep["wall_s"] = wall.get((r.get("layout_id"), r.get("protocol")))
        eps.append(ep)
    df = pd.DataFrame(eps)
    for c in ("bddl_success", "cf_success", "side_effect_violation", "raw_success"):
        df[c] = df[c].map(lambda v: None if v is None else bool(v))
    for c in ("time_s", "questions", "wall_s", "clearance"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["state_index"], kind="stable").reset_index(drop=True) if df["state_index"].notna().all() else df.reset_index(drop=True)
    return {"dir": dir_, "meta": meta, "episodes": df, "ask_cost": float(meta.get("ask_cost", 30.0) or 30.0)}


def valid(ep: pd.DataFrame) -> pd.DataFrame:
    v = ep[~ep["invalid"].astype(bool)].copy()
    for c in ("bddl_success", "cf_success"):
        v[c] = v[c].astype(float)
    return v


def per_task(ep: pd.DataFrame) -> list:
    """Per (variant, task): counts, rates with exact intervals, mean questions and time, the stage counts."""
    rows = []
    for (variant, task), g in valid(ep).groupby(["variant", "task"], sort=True):
        n = int(len(g)); kc = int(g["cf_success"].sum()); kb = int(g["bddl_success"].sum())
        rows.append({"variant": variant, "task": task, "short": short_task(task), "n": n, "k_cf": kc, "cf": kc / n, "cf_ci": list(exact_ci(kc, n)),
                     "k_bddl": kb, "bddl": kb / n, "bddl_ci": list(exact_ci(kb, n)), "questions": float(g["questions"].mean()), "time_s": float(g["time_s"].mean()),
                     "wall_s": (float(g["wall_s"].mean()) if g["wall_s"].notna().all() else None),
                     "stages": {s: int((g["stage"] == s).sum()) for s in STAGES if (g["stage"] == s).any()}})
    return rows


def macro_block(g: pd.DataFrame, n_boot: int, seed: int, ask_cost: float) -> dict:
    """Macro-average over tasks (each task's rate weighted once) with a task-cluster bootstrap; micro rates, questions, time and successes per hour
    beside it. `sph_task_time` uses the agent's accounted time (planning, execution, answered questions at ask_cost); `sph_wall` uses measured wall
    seconds per state plus ask_cost per answered question (the pre-declaration's scalar), present only when the log covered every state."""
    v = valid(g)
    if v.empty:
        return {"n_tasks": 0, "n": 0, "n_invalid": int(g["invalid"].sum())}
    agg = v.groupby("task").agg(n=("cf_success", "size"), cf=("cf_success", "sum"), bddl=("bddl_success", "sum"), q=("questions", "sum"), t=("time_s", "sum"),
                                w=("wall_s", "sum"), w_ok=("wall_s", lambda s: bool(s.notna().all())))
    n, cf, bd, q, t, w = (agg[c].to_numpy(float) for c in ("n", "cf", "bddl", "q", "t", "w"))
    wall_ok = bool(agg["w_ok"].all())

    def stats(ix):
        d = {"cf_macro": float(np.mean(cf[ix] / n[ix])), "bddl_macro": float(np.mean(bd[ix] / n[ix])), "cf_micro": float(cf[ix].sum() / n[ix].sum()),
             "bddl_micro": float(bd[ix].sum() / n[ix].sum()), "questions": float(q[ix].sum() / n[ix].sum()), "time_s": float(t[ix].sum() / n[ix].sum()),
             "sph_task_time": (float(3600 * cf[ix].sum() / t[ix].sum()) if t[ix].sum() > 0 else np.nan)}
        if wall_ok:
            d["wall_s"] = float(w[ix].sum() / n[ix].sum()); d["sph_wall"] = float(3600 * cf[ix].sum() / (w[ix].sum() + ask_cost * q[ix].sum()))
        return d
    point = stats(np.arange(len(agg))); rng = np.random.default_rng(seed); draws = rng.integers(0, len(agg), size=(n_boot, len(agg)))
    boots = {k: np.empty(n_boot) for k in point}
    for b in range(n_boot):
        s = stats(draws[b])
        for k in point:
            boots[k][b] = s[k]
    out = {"n_tasks": int(len(agg)), "n": int(n.sum()), "n_invalid": int(g["invalid"].sum()),
           "stages": {s: int((v["stage"] == s).sum()) for s in STAGES if (v["stage"] == s).any()}}
    for k in point:
        out[k] = {"point": (None if np.isnan(point[k]) else point[k]), "ci": [float(np.nanpercentile(boots[k], 2.5)), float(np.nanpercentile(boots[k], 97.5))]}
    return out


def summarize(ep: pd.DataFrame, n_boot: int = 2000, seed: int = 20261011, ask_cost: float = 30.0) -> dict:
    out = {"all": macro_block(ep, n_boot, seed, ask_cost)}
    for v in VARIANTS:
        if (ep["variant"] == v).any():
            out[v] = macro_block(ep[ep["variant"] == v], n_boot, seed, ask_cost)
    return out


def paired(ep_a: pd.DataFrame, ep_b: pd.DataFrame, n_boot: int = 2000, seed: int = 20261011, cols=("cf_success", "bddl_success", "questions", "time_s")) -> dict:
    """a minus b on the states both arms ran (same suite, task, variant, seed and protocol), parent-cluster bootstrap (parent = suite__task)."""
    a, b = valid(ep_a), valid(ep_b)
    m = a[STATE_KEY + ["parent_id"] + list(cols)].merge(b[STATE_KEY + list(cols)], on=STATE_KEY, suffixes=("_a", "_b"))
    out = {"n_pairs": int(len(m)), "n_parents": int(m["parent_id"].nunique()) if len(m) else 0,
           "seeds": ([int(m["seed"].min()), int(m["seed"].max())] if len(m) else None)}
    for c in cols:
        if not len(m):
            out[c] = {"point": None, "ci": [None, None]}; continue
        d = m[c + "_a"].astype(float) - m[c + "_b"].astype(float)
        mean, lo, hi = cluster_bootstrap_mean(d.to_numpy(), m["parent_id"].to_numpy(), n_boot, seed)
        out[c] = {"point": mean, "ci": [lo, hi]}
    return out


def lambda_scan(ep_a: pd.DataFrame, ep_b: pd.DataFrame, lambdas=LAMBDAS, n_boot: int = 2000, seed: int = 20261011) -> dict:
    """Appendix only: a minus b of the objective success − time_s / λ (one success worth λ seconds), paired as `paired`."""
    a, b = valid(ep_a), valid(ep_b)
    m = a[STATE_KEY + ["parent_id", "cf_success", "time_s"]].merge(b[STATE_KEY + ["cf_success", "time_s"]], on=STATE_KEY, suffixes=("_a", "_b"))
    out = {"n_pairs": int(len(m)), "objective": "cf_success - time_s / lambda"}
    for lam in lambdas:
        if not len(m):
            out[str(lam)] = {"point": None, "ci": [None, None]}; continue
        d = (m["cf_success_a"] - m["time_s_a"] / lam) - (m["cf_success_b"] - m["time_s_b"] / lam)
        mean, lo, hi = cluster_bootstrap_mean(d.to_numpy(float), m["parent_id"].to_numpy(), n_boot, seed)
        out[str(lam)] = {"point": mean, "ci": [lo, hi]}
    return out


def macro_diff_unpaired(ep_a: pd.DataFrame, ep_b: pd.DataFrame, n_boot: int = 2000, seed: int = 20261011, col: str = "cf_success") -> dict:
    """a minus b of the macro rate over the tasks both arms ran, tasks resampled jointly (for arms on different initial states, e.g. protocol F vs L)."""
    a = valid(ep_a).groupby("task")[col].mean(); b = valid(ep_b).groupby("task")[col].mean()
    tasks = sorted(set(a.index) & set(b.index))
    if not tasks:
        return {"point": None, "ci": [None, None], "n_tasks": 0}
    av, bv = a.loc[tasks].to_numpy(float), b.loc[tasks].to_numpy(float)
    rng = np.random.default_rng(seed); draws = rng.integers(0, len(tasks), size=(n_boot, len(tasks))); boots = (av[draws] - bv[draws]).mean(axis=1)
    return {"point": float((av - bv).mean()), "ci": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))], "n_tasks": len(tasks)}


def meta_summary(meta: dict) -> dict:
    st = meta.get("stamps") or {}
    return {k: meta.get(k) for k in ("arm", "base_arm", "protocol", "suites", "n_states", "dev", "catalogue_hash", "specs_json", "camera_set", "core_version",
                                      "executor_version", "perception_version", "store_init", "policy", "recovery", "plan_choice", "ask_cost", "ask_allowed")} | \
        {"stamps_report": st.get("report"), "stamps_applied": st.get("applied"), "memory": meta.get("memory"), "seeds": ([min(meta["seeds"]), max(meta["seeds"]), len(meta["seeds"])] if meta.get("seeds") else None)}


def report(arms: dict, n_boot: int = 2000, seed: int = 20261011, lambdas=LAMBDAS) -> dict:
    """`arms`: name -> loaded arm (load_arm). Pairs every two arms that share states; the F-vs-L row is unpaired by task."""
    rep = {"settings": {"n_boot": n_boot, "seed": seed, "lambdas": list(lambdas), "interval": "exact binomial per task; task-cluster bootstrap per variant; parent-cluster bootstrap for paired differences"},
           "arms": {}, "paired": {}, "lambda_scan": {}, "unpaired": {}, "cited": [list(c) for c in CITED], "our_adaptation": OUR_ADAPTATION}
    for name, arm in arms.items():
        ep = arm["episodes"]
        rep["arms"][name] = {"dir": arm["dir"], "meta": meta_summary(arm["meta"]), "n_episodes": int(len(ep)), "n_invalid": int(ep["invalid"].sum()), "dev": bool(arm["meta"].get("dev")),
                             "summary": summarize(ep, n_boot, seed, arm["ask_cost"]), "per_task": per_task(ep)}
    names = list(arms)
    for i, a in enumerate(names):
        for b in names:
            if a == b:
                continue
            p = paired(arms[a]["episodes"], arms[b]["episodes"], n_boot, seed)
            if p["n_pairs"]:
                rep["paired"][f"{a} - {b}"] = p
                if a < b or f"{b} - {a}" not in rep["lambda_scan"]:
                    rep["lambda_scan"][f"{a} - {b}"] = lambda_scan(arms[a]["episodes"], arms[b]["episodes"], lambdas, n_boot, seed)
    if "full-noask-F" in arms and "full-noask" in arms:
        rep["unpaired"]["full-noask-F - full-noask"] = macro_diff_unpaired(arms["full-noask-F"]["episodes"], arms["full-noask"]["episodes"], n_boot, seed)
    rep["predictions"] = predictions(rep)
    return rep


def _pt(block, key):
    b = (block or {}).get(key)
    return None if not b else b.get("point")


def predictions(rep: dict) -> list:
    """The pre-declaration's §4 table checked mechanically; `met` is False for a miss and None when the arm has not run."""
    A = rep["arms"]; P = []

    def add(statement, prediction, observed, met, ci=None):
        P.append({"statement": statement, "prediction": prediction, "observed": observed, "met": met, "ci": ci})
    fn = A.get("full-noask"); fa = A.get("full-ask"); ff = A.get("full-noask-F"); fr = A.get("frozen-noask")
    base = fn["summary"].get("base") if fn else None
    p = _pt(base, "cf_macro")
    add("full-noask collision-free success, base variant, protocol L", ">= 0.60", p, (None if p is None else p >= 0.60), (base or {}).get("cf_macro", {}).get("ci") if base else None)
    for v in ("swap", "task"):
        pv = _pt(fn["summary"].get(v) if fn else None, "cf_macro")
        d = None if (pv is None or p is None) else pv - p
        add(f"{v} variant - base, full-noask collision-free success", "within +/- 0.10", d, (None if d is None else abs(d) <= 0.10))
    pr = rep["paired"].get("full-ask - full-noask")
    d = pr["cf_success"]["point"] if pr else None; q = _pt(fa["summary"]["all"] if fa else None, "questions")
    add("full-ask - full-noask collision-free success, seeds 1-20", ">= +0.10 at <= 1.5 questions per episode", (None if d is None else {"diff": d, "questions_per_episode": q}),
        (None if d is None or q is None else (d >= 0.10 and q <= 1.5)), pr["cf_success"]["ci"] if pr else None)
    u = rep["unpaired"].get("full-noask-F - full-noask")
    add("full-noask-F against full-noask on the same tasks (macro, unpaired)", "within +/- 0.05", u["point"] if u else None, (None if not u or u["point"] is None else abs(u["point"]) <= 0.05), u["ci"] if u else None)
    allb = fn["summary"]["all"] if fn else None
    d = None if allb is None or _pt(allb, "bddl_macro") is None else _pt(allb, "bddl_macro") - _pt(allb, "cf_macro")
    add("BDDL success - collision-free success, full-noask (macro over all variants)", "<= 0.05", d, (None if d is None else d <= 0.05))
    pr = rep["paired"].get("full-noask - frozen-noask")
    d = pr["cf_success"]["point"] if pr else None
    add("full-noask - frozen-noask collision-free success, seeds 1-20", ">= 0 (the interval may include 0)", d, (None if d is None else d >= 0), pr["cf_success"]["ci"] if pr else None)
    return P


def fmt(x, nd=3):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else (f"{x:.{nd}f}" if isinstance(x, (int, float, np.floating)) else str(x))


def fci(b, nd=3):
    if not b or b.get("point") is None:
        return "-"
    lo, hi = b.get("ci", [None, None])
    return f"{fmt(b['point'], nd)} [{fmt(lo, nd)}, {fmt(hi, nd)}]"


def render_markdown(rep: dict, figure: str | None = None) -> str:
    L = ["# LIBERO-Pro benchmark (libero_object): analysis", "",
         f"Intervals: {rep['settings']['interval']} (B = {rep['settings']['n_boot']}, seed {rep['settings']['seed']}). Primary outcome: collision-free success "
         "(LIBERO's BDDL predicate and no side-effect violation). BDDL success, time per episode (the agent's accounted seconds: planning, execution, answered questions "
         "charged at the ask cost) and questions per episode are co-reported. No λ in the headline; the λ re-scoring is the appendix.", ""]
    if any(a.get("dev") for a in rep["arms"].values()):
        L += ["**DEV RUN(S) PRESENT: jittered development states, never reported as results.**", ""]
    L += ["## Provenance", "", "| arm | protocol | states | invalid | catalogue | specs | camera set | store init | stamps use / weak prior / ignore | dir |", "|---|---|---|---|---|---|---|---|---|---|"]
    for name, a in rep["arms"].items():
        m = a["meta"]; sr = m.get("stamps_report") or {}
        L.append(f"| {name} | {m.get('protocol')} | {a['n_episodes']} | {a['n_invalid']} | {str(m.get('catalogue_hash'))[:12]} | {m.get('specs_json')} | {m.get('camera_set')} | "
                 f"{m.get('store_init') or 'none'} | {sr.get('use', '-')} / {sr.get('weak_prior', '-')} / {sr.get('ignore', '-')} | `{a['dir']}` |")
    L += ["", "## Table B1: per variant, macro-average over the tasks", "",
          "| arm | variant | n | BDDL success [95 %] | collision-free success [95 %] | time per episode (s) | questions per episode | successes per hour (task time) | successes per hour (wall + answers) | protocol | adaptation cost |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, a in rep["arms"].items():
        for v in ("all",) + VARIANTS:
            s = a["summary"].get(v)
            if not s or not s.get("n"):
                continue
            L.append(f"| {name} | {v} | {s['n']} | {fci(s['bddl_macro'])} | {fci(s['cf_macro'])} | {fci(s['time_s'], 1)} | {fci(s['questions'], 2)} | {fci(s['sph_task_time'], 1)} | "
                     f"{fci(s.get('sph_wall'), 1)} | {a['meta'].get('protocol')} | {rep['our_adaptation']} |")
    L += ["", "Cited rows (ASPIRE Table 2; BDDL metric as printed, no interval; Pos = swap variant, Task = task variant; base variant not reported there):", "",
          "| row | BDDL success, Pos | BDDL success, Task | collision-free success | adaptation cost | protocol |", "|---|---|---|---|---|---|"]
    for name, pos, task, cost, proto in rep["cited"]:
        cf = "not released" if name.startswith(("ASPIRE", "CaP")) else "to be measured by replay (separate spec)"
        L.append(f"| {name} | {pos:.2f} | {task:.2f} | {cf} | {cost} | {proto} |")
    L += ["", "Footnotes: (a) cited rows are the BDDL metric as printed; (b) ASPIRE's and CaP-Agent0's final programs are not released, so their collision-free column is "
          "'not released'; (c) ASPIRE's released `reset()` applies the first initial state for every seed, so protocol F is its matched counterpart (spec §2.5, §3).", ""]
    fn = rep["arms"].get("full-noask")
    if fn:
        L += ["## Table B2: per task, full-noask, collision-free success k/n [exact 95 %]", "", "| task | base | swap | task |", "|---|---|---|---|"]
        grid = {}
        for r in fn["per_task"]:
            grid.setdefault(r["short"], {})[r["variant"]] = r
        for t in sorted(grid):
            cells = []
            for v in VARIANTS:
                r = grid[t].get(v)
                cells.append("-" if not r else f"{r['k_cf']}/{r['n']} ({r['cf']:.2f}) [{r['cf_ci'][0]:.2f}, {r['cf_ci'][1]:.2f}]")
            L.append(f"| {t} | " + " | ".join(cells) + " |")
        L += ["", "Failure stages (full-noask; counts of episodes):", "", "| variant | " + " | ".join(STAGES) + " |", "|---|" + "---|" * len(STAGES)]
        for v in ("all",) + VARIANTS:
            s = fn["summary"].get(v)
            if s and s.get("n"):
                L.append(f"| {v} | " + " | ".join(str(s["stages"].get(st, 0)) for st in STAGES) + " |")
        L += ["", "Stage meanings: " + "; ".join(f"{k}: {v}" for k, v in STAGE_NOTE.items()) + ".", ""]
    if rep["paired"]:
        L += ["## Paired differences (a - b on the states both arms ran; parent-cluster bootstrap)", "",
              "| a - b | pairs | parents | seeds | collision-free success | BDDL success | questions | time (s) |", "|---|---|---|---|---|---|---|---|"]
        for k, p in rep["paired"].items():
            L.append(f"| {k} | {p['n_pairs']} | {p['n_parents']} | {p['seeds'][0]}-{p['seeds'][1] if p['seeds'] else ''} | {fci(p['cf_success'])} | {fci(p['bddl_success'])} | {fci(p['questions'], 2)} | {fci(p['time_s'], 1)} |")
        L.append("")
    if rep["unpaired"]:
        L += ["## Unpaired macro differences (tasks resampled jointly)", "", "| a - b | tasks | collision-free success |", "|---|---|---|"]
        for k, u in rep["unpaired"].items():
            L.append(f"| {k} | {u['n_tasks']} | {fci(u)} |")
        L.append("")
    fa = rep["arms"].get("full-ask")
    if fn and fa and "full-ask - full-noask" in rep["paired"]:
        p = rep["paired"]["full-ask - full-noask"]; s1 = fa["summary"]["all"]; s0 = fn["summary"]["all"]
        L += ["## Matched comparison: full-ask against full-noask (same states)", "",
              f"On the {p['n_pairs']} shared states, asking changes collision-free success by {fci(p['cf_success'])}, questions per episode by {fci(p['questions'], 2)} and time per episode by {fci(p['time_s'], 1)} s "
              f"(answers charged at the ask cost). Successes per hour of task time: full-ask {fci(s1['sph_task_time'], 1)} against full-noask {fci(s0['sph_task_time'], 1)} (full-noask over all its states). "
              "With two points per frontier, 'same success' and 'same time' readings are the paired differences above; no interpolation.", ""]
    if rep["lambda_scan"]:
        L += ["## Appendix: λ re-scoring (objective = collision-free success - time_s / λ; a - b, paired)", "", "| a - b | pairs | " + " | ".join(f"λ = {int(l)} s" for l in rep["settings"]["lambdas"]) + " |",
              "|---|---|" + "---|" * len(rep["settings"]["lambdas"])]
        for k, sc in rep["lambda_scan"].items():
            L.append(f"| {k} | {sc['n_pairs']} | " + " | ".join(fci(sc[str(float(l))]) for l in rep["settings"]["lambdas"]) + " |")
        L.append("")
    L += ["## Pre-declared predictions (docs/capability-bench-libero-predeclaration.md §4; a miss is a miss)", "", "| statement | predicted | observed | 95 % | met |", "|---|---|---|---|---|"]
    for q in rep["predictions"]:
        obs = q["observed"]
        obs_s = "not run" if obs is None else (", ".join(f"{k} {fmt(v)}" for k, v in obs.items()) if isinstance(obs, dict) else fmt(obs))
        ci = q.get("ci"); ci_s = "-" if not ci or ci[0] is None else f"[{fmt(ci[0])}, {fmt(ci[1])}]"
        L.append(f"| {q['statement']} | {q['prediction']} | {obs_s} | {ci_s} | {'not run' if q['met'] is None else ('met' if q['met'] else 'MISS')} |")
    if figure:
        L += ["", f"Figure: success and questions over the episode order: `{figure}`"]
    return "\n".join(L) + "\n"


def episode_order_figure(arms: dict, path: str, window: int = 50) -> str:
    """Collision-free success (running mean over `window` episodes) and cumulative questions against the episode order, per arm."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for name, arm in arms.items():
        v = valid(arm["episodes"]).sort_values("state_index")
        if v.empty:
            continue
        x = np.arange(1, len(v) + 1); y = v["cf_success"].to_numpy(float)
        run = np.array([y[max(0, i - window + 1):i + 1].mean() for i in range(len(y))])
        axes[0].plot(x, run, label=f"{name} (running mean, window {window})"); axes[1].plot(x, np.cumsum(v["questions"].to_numpy(float)), label=name)
    axes[0].set_ylabel("collision-free success"); axes[0].set_ylim(0, 1.02); axes[0].legend(fontsize=8); axes[0].grid(alpha=0.3)
    axes[1].set_ylabel("cumulative questions"); axes[1].set_xlabel("episode (learning order: task, variant, seed)"); axes[1].legend(fontsize=8); axes[1].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    return path
