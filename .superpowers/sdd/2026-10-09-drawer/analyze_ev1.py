"""E-V1 analysis (pre-declaration Section 5): per-skill success on the truth criteria with exact binomial CIs, the chain, planner
conclusions against outcomes, side effects by O1's sweep band, the hidden-contents effect, times.
Usage: python3 -I analyze_ev1.py <states.jsonl> (system python; reads only)."""
import json, sys
from math import lgamma, log, exp
import numpy as np


def cp_interval(k, n, alpha=0.05):
    if n == 0:
        return (float("nan"), float("nan"))
    def logcomb(n_, k_): return lgamma(n_ + 1) - lgamma(k_ + 1) - lgamma(n_ - k_ + 1)
    def cdf(kk, p):
        if p <= 0: return 1.0
        if p >= 1: return 1.0 if kk >= n else 0.0
        return sum(exp(logcomb(n, i) + i * log(p) + (n - i) * log(1 - p)) for i in range(kk + 1))
    def upper(kk, a):
        lo, hi = 0.0, 1.0
        for _ in range(100):
            m = (lo + hi) / 2
            if cdf(kk, m) > a: lo = m
            else: hi = m
        return hi
    def lower(kk, a):
        if kk == 0: return 0.0
        lo, hi = 0.0, 1.0
        for _ in range(100):
            m = (lo + hi) / 2
            if 1 - cdf(kk - 1, m) < a: lo = m
            else: hi = m
        return lo
    return (lower(k, alpha / 2), upper(k, alpha / 2))


def rate(k, n):
    return {"k": k, "n": n, "rate": (k / n) if n else None, "ci95": cp_interval(k, n) if n else None}


def main():
    rows = [json.loads(l) for l in open(sys.argv[1])]
    valid = [r for r in rows if not r.get("invalid")]
    res = {"n_states": len(rows), "invalid": len(rows) - len(valid), "layouts": len({r["layout"]["layout_id"] for r in rows}), "parents": len({r["layout"]["parent_id"] for r in rows})}
    # per skill, counted when attempted (its precondition held when it started: the chain only runs a skill after the previous succeeded)
    def viol(c, r, exclude_contents):
        """Side-effect violation of a call. Literal pre-declared reading: every object other than the ones the chain moved on purpose. Contents
        reading: the drawer's contents (the hidden object H and the placed X) ride with the drawer and are not side effects."""
        skip = {r["layout"]["hidden"], r["layout"]["target"]} if exclude_contents else set()
        return any(v["disp"] > 0.05 or v["tilt"] > 45 or v["off_table"] for n, v in c["eval"]["side_effects"].items() if n not in skip)
    for skill, truth_key in (("open", "is_open"), ("close", "is_close"), ("place_in", "in_region")):
        calls = [(r, c) for r in valid for c in r["calls"] if c["skill"] == skill]
        ok_truth = sum(bool(c["eval"][truth_key]) and not viol(c, r, False) for r, c in calls)
        ok_truth_contents = sum(bool(c["eval"][truth_key]) and not viol(c, r, True) for r, c in calls)
        ok_exec = sum(bool(c["record"]["success"]) for _, c in calls)
        res[skill] = {"attempted": len(calls), "truth_success": rate(ok_truth, len(calls)), "truth_success_contents_excluded": rate(ok_truth_contents, len(calls)), "executor_success": rate(ok_exec, len(calls)),
                      "truth_only": rate(sum(bool(c["eval"][truth_key]) for _, c in calls), len(calls)),
                      "failure_stages": {}, "exec_says_ok_truth_fails": sum(bool(c["record"]["success"]) and not bool(c["eval"][truth_key]) for _, c in calls),
                      "exec_says_fail_truth_ok": sum((not c["record"]["success"]) and bool(c["eval"][truth_key]) for _, c in calls)}
        for _, c in calls:
            if not c["record"]["success"]:
                k = c["record"]["failure_stage"]; res[skill]["failure_stages"][k] = res[skill]["failure_stages"].get(k, 0) + 1
        if skill in ("open", "close"):
            res[skill]["verdicts"] = {}
            for _, c in calls:
                res[skill]["verdicts"][c["verdict"]] = res[skill]["verdicts"].get(c["verdict"], 0) + 1
            w2 = [abs(c["w2_after"]["q_hat"] - c["eval"]["q_truth_after"]) for _, c in calls if c["w2_after"]["q_hat"] is not None]
            w1 = [abs(c["w1_q"] - c["eval"]["q_truth_after"]) for _, c in calls if c["w1_q"] is not None]
            res[skill]["w2_abs_err_median_p90"] = (float(np.median(w2)), float(np.percentile(w2, 90))) if w2 else None
            res[skill]["w1_abs_err_median_p90"] = (float(np.median(w1)), float(np.percentile(w1, 90))) if w1 else None
            res[skill]["sim_seconds_mean"] = float(np.mean([c["record"]["sim_seconds"] for _, c in calls])) if calls else None
    # relocations
    rel = [(r, c) for r in valid for c in r["calls"] if c["skill"] == "relocate"]
    res["relocate"] = {"attempted": len(rel), "executor_success": rate(sum(c["record"]["success"] for _, c in rel), len(rel)), "states_with_blockers": sum(bool(r["blockers"]) for r in valid),
                       "corridor_relocations": sum(bool(c.get("corridor")) for _, c in rel), "relocate_plan_failures": sum(any(ch["step"] == "relocate" and ch.get("valid_found") is False for ch in r["chain"]) for r in valid)}
    # task
    res["task"] = {"success": rate(sum(r["eval"]["task_success"] for r in valid), len(valid)), "stop_stages": {}}
    for r in valid:
        k = r["eval"]["stop"]; res["task"]["stop_stages"][str(k)] = res["task"]["stop_stages"].get(str(k), 0) + 1
    # side effects of open by O1's sweep band (O1 in the sweep zone)
    res["open_side_effects_by_band"] = {}
    for band in ("blocked", "tight", "near", "free"):
        sub = [(r, c) for r in valid for c in r["calls"] if c["skill"] == "open" and r["layout"]["sweep_band"] == band and r["layout"]["o1_in_sweep"]]
        viol = sum(any(v["disp"] > 0.05 or v["tilt"] > 45 or v["off_table"] for v in c["eval"]["side_effects"].values()) for _, c in sub)
        res["open_side_effects_by_band"][band] = rate(viol, len(sub))
    res["open_side_effects_o1_outside_sweep"] = rate(sum(any(v["disp"] > 0.05 or v["tilt"] > 45 or v["off_table"] for v in c["eval"]["side_effects"].values()) for r in valid for c in r["calls"] if c["skill"] == "open" and not r["layout"]["o1_in_sweep"]),
                                                   sum(1 for r in valid for c in r["calls"] if c["skill"] == "open" and not r["layout"]["o1_in_sweep"]))
    # hidden contents: place_in failure with and without H
    pl = [(r, c) for r in valid for c in r["calls"] if c["skill"] == "place_in"]
    with_h = [c for _, c in pl if c["eval"]["hidden_present"]]; no_h = [c for _, c in pl if not c["eval"]["hidden_present"]]
    res["hidden"] = {"place_fail_with_H": rate(sum(not c["eval"]["in_region"] for c in with_h), len(with_h)), "place_fail_without_H": rate(sum(not c["eval"]["in_region"] for c in no_h), len(no_h)),
                     "states_with_H": sum(bool(r["layout"]["hidden"]) for r in valid)}
    res["wall_mean_s"] = float(np.mean([r["wall"] for r in valid])) if valid else None
    res["sim_seconds_mean"] = float(np.mean([r["sim_seconds"] for r in valid])) if valid else None
    print(json.dumps(res, indent=1, default=float))
    for skill, thr in (("open", 0.8), ("close", 0.9), ("place_in", 0.8)):
        for key, label in (("truth_success", "literal (every other object)"), ("truth_success_contents_excluded", "drawer contents excluded")):
            o = res[skill][key]
            if o["n"]:
                print(f"GATE E-V1 {skill} [{label}]: {o['k']}/{o['n']} = {o['rate']:.3f} CI {tuple(round(x, 3) for x in o['ci95'])} threshold {thr} -> {'PASS' if o['rate'] >= thr else 'FAIL'} (n {'>= 50 ok' if o['n'] >= 50 else '< 50 too few'})")


if __name__ == "__main__":
    main()
