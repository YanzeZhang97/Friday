"""Offline memory statistics (spec §5.1 item 7), ported from Agent B's audit package v2: item C (`.superpowers/sdd/2026-10-09-audit-v2/item_C.py`,
leave-one-parent-out log-loss of the learned table against the routine constant and the declared prior; the outcome-permutation replay with the
prequential Brier score, the drift gap and the E-4 failing bins) and `k_scripts/composition_residual.py` (call success by role x the planner's own grasp
verdict, plus the residual between a target call after a successful preparation and a direct call of the same cell). The arithmetic, the bootstrap and
the random-number order are the audit's, so its numbers reproduce. Read-only over agent-visible rows; the evaluation truth (`call_success`) is used
only to score."""
from __future__ import annotations
import collections, math
import numpy as np
from cap_pilot.agent.registry import DEFAULT

SEED = 20261009          # the audit's seed (audit_lib.SEED)
N_BOOT = 4000            # the audit's bootstrap draws (audit_lib.B_BOOT)
N0 = 10.0                # the table's pseudo-count (capability.N0)
ROLES = ("direct", "relocation", "target_after_prep")


def parse_key(key: str) -> tuple:
    """'Act.success|clearance_bin=near,shape_bin=flat' -> ('Act.success', {'clearance_bin': 'near', 'shape_bin': 'flat'})."""
    r, _, c = key.partition("|"); d = {}
    for kv in (c.split(",") if c else []):
        k, _, v = kv.partition("="); d[k] = v
    return r, d


def prior_p(priors: dict, key: str) -> float:
    """The most specific prior whose condition is a subset of the key's condition (CapabilityTable.prior_for's rule)."""
    r, cond = parse_key(key); best, bn = None, -1
    for e in priors["entries"]:
        if e["routine"] != r:
            continue
        c = e.get("condition", {})
        if all(k in cond and str(cond[k]) == str(v) for k, v in c.items()) and len(c) > bn:
            best, bn = e, len(c)
    if best is None:
        raise KeyError(f"no prior for {key}")
    return float(best["p"])


def kind_label(key: str, kind_of=DEFAULT.kind_of_entry) -> str:
    """'B' (body), 'T' (tool) or 'other', from the registry's declarations."""
    return kind_of(key) or "other"


def update_stream(steps_rows: list) -> list:
    """The agent-visible update stream of a run: (key, y, w, p_before, parent_id, state_index) per table update, in the run's order."""
    out = []
    for s in steps_rows:
        for u in s["updates"]:
            out.append((u["key"], 1.0 if u["success"] else 0.0, float(u["weight"]), float(u["p_before"]), s["parent_id"], int(s["state_index"])))
    return out


def cluster_boot_mean(vals, parents, B: int = N_BOOT, seed: int = SEED) -> tuple:
    """Percentile 95 % CI of the mean under a cluster bootstrap by parent (parents resampled with replacement, all their rows kept); audit_lib's."""
    vals = np.asarray(vals, float); parents = np.asarray(parents)
    ps = np.unique(parents); idx = {p: i for i, p in enumerate(ps)}
    pi = np.array([idx[p] for p in parents])
    sums = np.bincount(pi, weights=vals, minlength=len(ps)); cnts = np.bincount(pi, minlength=len(ps)).astype(float)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(ps), size=(B, len(ps)))
    boots = sums[draws].sum(1) / cnts[draws].sum(1)
    return float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def logloss(p: float, y: float) -> float:
    p = min(max(p, 0.001), 0.999); return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def replay(stream: list, priors: dict, n0: float = N0) -> list:
    """The table's predictions replayed over the stream from the priors: (p_before, y, state_index) per update."""
    tab, out, cache = {}, [], {}
    for k, y, w, _pb, _par, si in stream:
        p0 = cache.get(k)
        if p0 is None:
            p0 = cache[k] = prior_p(priors, k)
        a, b = tab.get(k) or (p0 * n0, (1 - p0) * n0)
        out.append((a / (a + b), y, si)); tab[k] = (a + w * y, b + w * (1 - y))
    return out


def replay_stats(pts: list, n_states: int) -> tuple:
    """(prequential Brier, drift gap between the first and last third of the states, E-4 failing bins, the bins, the thirds' (pred, real) means)."""
    p = np.array([x[0] for x in pts]); y = np.array([x[1] for x in pts]); si = np.array([x[2] for x in pts])
    brier = float(np.mean((p - y) ** 2)); t1 = si < n_states / 3; t3 = si >= 2 * n_states / 3
    drift = float((p[t1].mean() - y[t1].mean()) - (p[t3].mean() - y[t3].mean()))
    idx = np.clip(np.floor(10 * p + 1e-9).astype(int), 0, 9); fails = 0; bins = []
    for i in range(10):
        m = idx == i
        if m.sum() >= 20:
            g = abs(p[m].mean() - y[m].mean()); bins.append((i / 10, int(m.sum()), round(float(p[m].mean()), 3), round(float(y[m].mean()), 3)))
            fails += int(g > 0.10 + 1e-9)
    return brier, drift, fails, bins, (float(p[t1].mean()), float(y[t1].mean()), float(p[t3].mean()), float(y[t3].mean()))


def lopo_logloss(stream: list, priors: dict, n0: float = N0, min_n: int = 20, kind_of=DEFAULT.kind_of_entry, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """Leave-one-parent-out log-loss per key with at least `min_n` updates and per kind: learned = the Beta posterior from the other parents under the
    run's prior and n0; const = the routine's pooled rate over the other parents; prior = the key's declared prior. Item C's `res[scene]`."""
    cls = lambda k: kind_label(k, kind_of)
    keys = collections.Counter(u[0] for u in stream); big = {k for k, n in keys.items() if n >= min_n}
    pcache = {k: prior_p(priors, k) for k in keys}
    tot = collections.defaultdict(lambda: [0.0, 0.0]); byp = collections.defaultdict(lambda: [0.0, 0.0]); rtot = collections.defaultdict(lambda: [0.0, 0.0]); rbyp = collections.defaultdict(lambda: [0.0, 0.0])
    for k, y, w, pb, par, si in stream:
        tot[k][0] += w * y; tot[k][1] += w; byp[(k, par)][0] += w * y; byp[(k, par)][1] += w
        r = k.split("|")[0]; rtot[r][0] += w * y; rtot[r][1] += w; rbyp[(r, par)][0] += w * y; rbyp[(r, par)][1] += w
    rows = []
    for k, y, w, pb, par, si in stream:
        if k not in big:
            continue
        p0 = pcache[k]; s_ = tot[k][0] - byp[(k, par)][0]; n_ = tot[k][1] - byp[(k, par)][1]
        p_l = (p0 * n0 + s_) / (n0 + n_); r = k.split("|")[0]; rs = rtot[r][0] - rbyp[(r, par)][0]; rn = rtot[r][1] - rbyp[(r, par)][1]
        p_c = rs / rn if rn > 0 else p0
        rows.append(dict(key=k, cls=cls(k), parent=par, y=y, l=logloss(p_l, y), c=logloss(p_c, y), pr=logloss(p0, y)))
    res = {"summary": {"n_updates": len(stream), "n_keys": len(keys), "n_big_keys": len(big), "big_updates": sum(keys[k] for k in big), "min_n": min_n,
                       "classes_of_big_keys": dict(collections.Counter(cls(k) for k in big))}, "keys": {}}
    for k in sorted(big, key=lambda k: (cls(k), k)):
        rk = [r for r in rows if r["key"] == k]; d = np.array([r["c"] - r["l"] for r in rk]); lo, hi = cluster_boot_mean(d, [r["parent"] for r in rk], n_boot, seed)
        res["keys"][k] = dict(n=len(rk), cls=cls(k), learned=float(np.mean([r["l"] for r in rk])), const=float(np.mean([r["c"] for r in rk])), prior=float(np.mean([r["pr"] for r in rk])),
                              const_minus_learned=(float(d.mean()), lo, hi), realised=float(np.mean([r["y"] for r in rk])), prior_p=pcache[k])
    for c in ("T", "B"):
        rc = [r for r in rows if r["cls"] == c]
        if not rc:
            continue
        d = np.array([r["c"] - r["l"] for r in rc]); lo, hi = cluster_boot_mean(d, [r["parent"] for r in rc], n_boot, seed)
        dp = np.array([r["pr"] - r["l"] for r in rc]); lo2, hi2 = cluster_boot_mean(dp, [r["parent"] for r in rc], n_boot, seed)
        verdict = ("HAS CONTENT beyond the routine constant (CI excludes 0)" if lo > 0 else
                   ("WORSE than the constant (CI below 0)" if hi < 0 else "no content beyond a constant demonstrated (CI includes 0)"))
        res[f"class_{c}"] = dict(n=len(rc), keys=len({r["key"] for r in rc}), learned=float(np.mean([r["l"] for r in rc])), const=float(np.mean([r["c"] for r in rc])),
                                 prior=float(np.mean([r["pr"] for r in rc])), const_minus_learned=(float(d.mean()), lo, hi), prior_minus_learned=(float(dp.mean()), lo2, hi2), verdict=verdict)
    return res


def permutation_replay(stream: list, priors: dict, n0: float, n_states: int, n_perm: int = 200, seed: int = SEED) -> dict:
    """The as-is replay's statistics against `n_perm` within-key shuffles of the outcomes (item C's permutation block): a statistic inside the shuffles'
    central 95 % is explained by the base rates and n0 alone; outside it, the order of the outcomes carries information the table does not model."""
    asis = replay(stream, priors, n0)
    b0, d0, f0, bins0, thirds = replay_stats(asis, n_states)
    out = {"asis": {"brier": b0, "drift": d0, "fails": f0, "bins": bins0, "thirds": thirds,
                    "max_abs_replay_minus_logged_p_before": float(max(abs(a[0] - u[3]) for a, u in zip(asis, stream))) if stream else 0.0}}
    rng = np.random.default_rng(seed); byk = collections.defaultdict(list)
    for i, u in enumerate(stream):
        byk[u[0]].append(i)
    perm = []
    for _ in range(n_perm):
        seq2 = list(stream)
        for k, idxs in byk.items():
            vals = [(stream[i][1], stream[i][2]) for i in idxs]; pm = rng.permutation(len(idxs))
            for j, i in enumerate(idxs):
                y, w = vals[pm[j]]; seq2[i] = (k, y, w, stream[i][3], stream[i][4], stream[i][5])
        perm.append(replay_stats(replay(seq2, priors, n0), n_states)[:3])
    ps = np.array(perm, float)
    for name, v, col in (("prequential Brier", b0, 0), ("drift gap", d0, 1), ("E-4 failing bins", f0, 2)):
        lo = float((ps[:, col] <= v).mean()); hi = float((ps[:, col] >= v).mean()); inside = lo >= 0.025 and hi >= 0.025
        out[name] = dict(asis=v, perm_mean=float(ps[:, col].mean()), perm_p5=float(np.percentile(ps[:, col], 5)), perm_p95=float(np.percentile(ps[:, col], 95)),
                         share_le=lo, share_ge=hi, inside_central_95=inside)
    return out


def composition_residual(steps_rows: list, steps_eval_rows: list, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """Call success (evaluation truth, scoring only) by role x the agent's own pre-execution grasp verdict (`grasp_ok_leaders` of the first executed act):
    role = direct | relocation (a preparation plan's first call) | target_after_prep. `residual` = rate(target_after_prep, gok True) - rate(direct, gok
    True) with a cluster-bootstrap CI by parent (NaN when a cell is empty): zero means the Clear plan's value composes from per-routine entries."""
    se = {r["call_id"]: r for r in steps_eval_rows}
    rows = []
    for r in steps_rows:
        acts = [a for a in r["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
        if not acts:
            continue
        gok = acts[0]["result"].get("grasp_ok_leaders")
        e = se.get(r["call_id"])
        if e is None:
            continue
        role = "direct" if r["plan"] == "direct" else ("relocation" if r["call_index"] == 0 else "target_after_prep")
        rows.append((role, gok, r.get("parent_id"), 1.0 if e["call_success"] else 0.0))
    cells = {}
    for role, gok, par, y in rows:
        c = cells.setdefault((role, gok), {"n": 0, "success": 0}); c["n"] += 1; c["success"] += int(y)
    for c in cells.values():
        c["rate"] = c["success"] / c["n"]
    after = [(par, y) for role, gok, par, y in rows if (role, gok) == ("target_after_prep", True)]
    direct = [(par, y) for role, gok, par, y in rows if (role, gok) == ("direct", True)]
    if not after or not direct:
        residual = {"estimate": float("nan"), "ci": (float("nan"), float("nan")), "n_after_prep": len(after), "n_direct": len(direct)}
    else:
        parents = sorted({p for p, _ in after} | {p for p, _ in direct}); idx = {p: i for i, p in enumerate(parents)}

        def sums(xs):
            s, n = np.zeros(len(parents)), np.zeros(len(parents))
            for p, y in xs:
                s[idx[p]] += y; n[idx[p]] += 1
            return s, n
        sa, na = sums(after); sb, nb = sums(direct)
        rng = np.random.default_rng(seed); draws = rng.integers(0, len(parents), size=(n_boot, len(parents)))
        with np.errstate(invalid="ignore", divide="ignore"):
            d = sa[draws].sum(1) / na[draws].sum(1) - sb[draws].sum(1) / nb[draws].sum(1)
        residual = {"estimate": float(np.mean([y for _, y in after]) - np.mean([y for _, y in direct])), "ci": (float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))),
                    "n_after_prep": len(after), "n_direct": len(direct), "n_boot": int(n_boot), "draws_without_a_cell": int(np.isnan(d).sum())}
    return {"cells": cells, "residual": residual}


LAMBDAS = (60.0, 150.0, 300.0, 1000.0)       # seconds per success (D15: the appendix re-scoring; no role in any decision)


def lambda_rescore(plans_rows: list, plans_eval_rows: list, lambdas=LAMBDAS) -> dict:
    """Commit 2 Task 7 (D15 appendix): per state the value V = success - time / lambda of the plan the agent ran (its truth success from plans.eval, its agent
    time from plans), averaged over the states, for each lambda in seconds per success. With several plan rows per state (the forced branches) the
    agent's chosen plan is the one flagged in `plan_candidates`, else the direct plan. Returns {lambda: {"mean_v", "n", "success_rate", "mean_time_s"}}."""
    ev = {(r["layout_id"], r["k"], r["plan"]): r for r in plans_eval_rows if not r.get("invalid")}
    chosen = {}
    for r in plans_rows:
        if r.get("invalid"):
            continue
        key = (r["layout_id"], r["k"])
        flagged = any(c.get("chosen") and c.get("plan") == r["plan"] for c in (r.get("plan_candidates") or []))
        if flagged or key not in chosen or (chosen[key]["plan"] != "direct" and r["plan"] == "direct" and not any(c.get("chosen") for c in (chosen[key].get("plan_candidates") or []))):
            chosen[key] = r
    out = {}
    for lam in lambdas:
        vs, ss, ts = [], [], []
        for key, r in chosen.items():
            e = ev.get((key[0], key[1], r["plan"]))
            if e is None:
                continue
            s = 1.0 if e.get("success") else 0.0; t = float(r.get("time_s", 0.0))
            vs.append(s - t / float(lam)); ss.append(s); ts.append(t)
        out[str(int(lam))] = {"mean_v": (float(np.mean(vs)) if vs else float("nan")), "n": len(vs), "success_rate": (float(np.mean(ss)) if ss else float("nan")), "mean_time_s": (float(np.mean(ts)) if ts else float("nan"))}
    return out
