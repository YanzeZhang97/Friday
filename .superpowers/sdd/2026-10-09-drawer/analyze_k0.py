"""K0 analysis (pre-declaration Section 4): agreement of the pre-declared verdicts with LIBERO's criteria, ambiguous rate, witness precision.
Usage: python3 -I analyze_k0.py <states.jsonl> [more states.jsonl ...]  (system python; reads only)."""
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


def apply_w1_definition(rows):
    """The pre-declared W1 is W2(before) + the hand's displacement while engaged; when the skill failed before any motion the displacement is 0,
    but the driver stored None (and hence 'ambiguous'). Recompute q1 and the verdict for those rows under the pre-declared definition; keep
    the recorded verdict beside it."""
    from importlib import util
    n_fixed = 0
    for r in rows:
        if "record" not in r:
            continue
        r["verdict_recorded"] = r["verdict"]
        if r["w1_q"] is None and not r["record"].get("monitor"):
            q2b = r["w2_before"]["q_hat"]
            if q2b is not None:
                r["w1_q"] = float(q2b); r["eval"]["w1_err"] = float(q2b - r["eval"]["q_truth_after"])
                q2a = r["w2_after"]["q_hat"]
                if r["skill"] == "open":
                    r["verdict"] = verdict_open(r["w1_q"], q2a)
                else:
                    r["verdict"] = verdict_closed(r["w1_q"], q2a)
                n_fixed += 1
    return n_fixed


OPEN_T, CLOSE_T, OPEN_BAND, CLOSE_BAND = -0.14, -0.005, 0.010, 0.005


def verdict_open(q1, q2, thresh=OPEN_T, band=OPEN_BAND):
    if q1 is None or q2 is None or abs(q2 - thresh) < band:
        return "ambiguous"
    o1, o2 = q1 < thresh, q2 < thresh
    return "open" if (o1 and o2) else ("not_open" if (not o1 and not o2) else "ambiguous")


def verdict_closed(q1, q2, thresh=CLOSE_T, band=CLOSE_BAND):
    if q1 is None or q2 is None or abs(q2 - thresh) < band:
        return "ambiguous"
    c1, c2 = q1 > thresh, q2 > thresh
    return "closed" if (c1 and c2) else ("not_closed" if (not c1 and not c2) else "ambiguous")


def summarize(rows, skill):
    rows = [r for r in rows if r.get("skill") == skill and "record" in r]
    out = {"skill": skill, "n": len(rows)}
    if not rows:
        return out
    out["verdicts_recorded"] = {}
    for r in rows:
        out["verdicts_recorded"][r.get("verdict_recorded", r["verdict"])] = out["verdicts_recorded"].get(r.get("verdict_recorded", r["verdict"]), 0) + 1
    truth_key = "is_open" if skill == "open" else "is_close"
    good = "open" if skill == "open" else "closed"; bad = "not_open" if skill == "open" else "not_closed"
    verdicts = [r["verdict"] for r in rows]
    amb = sum(v == "ambiguous" for v in verdicts)
    non_amb = [r for r in rows if r["verdict"] != "ambiguous"]
    agree = sum((r["verdict"] == good) == bool(r["eval"][truth_key]) for r in non_amb)
    out["ambiguous"] = amb; out["ambiguous_rate"] = amb / len(rows); out["ambiguous_ci"] = cp_interval(amb, len(rows))
    out["agreement"] = agree / max(1, len(non_amb)); out["agreement_n"] = len(non_amb); out["agreement_ci"] = cp_interval(agree, len(non_amb)) if non_amb else None
    # confusion on the non-ambiguous verdicts
    conf = {"verdict_good_truth_true": 0, "verdict_good_truth_false": 0, "verdict_bad_truth_true": 0, "verdict_bad_truth_false": 0}
    for r in non_amb:
        t = bool(r["eval"][truth_key]); v = r["verdict"] == good
        conf[f"verdict_{'good' if v else 'bad'}_truth_{'true' if t else 'false'}"] += 1
    out["confusion"] = conf
    if skill == "close":
        band = sum((r["verdict"] == good) == bool(r["eval"]["closed_band"]) for r in non_amb)
        out["agreement_with_band_criterion(q>-0.005)"] = band / max(1, len(non_amb))
    # witness precision
    w2 = np.array([r["eval"]["w2_err"] for r in rows if r["eval"]["w2_err"] is not None]); w1 = np.array([r["eval"]["w1_err"] for r in rows if r["eval"]["w1_err"] is not None])
    w2b = np.array([r["eval"]["w2_before_err"] for r in rows if r["eval"]["w2_before_err"] is not None])
    for name, arr in (("w2_after", w2), ("w1", w1), ("w2_before", w2b)):
        if len(arr):
            out[f"{name}_abs_err_median"] = float(np.median(np.abs(arr))); out[f"{name}_abs_err_p90"] = float(np.percentile(np.abs(arr), 90)); out[f"{name}_abs_err_max"] = float(np.abs(arr).max())
            out[f"{name}_bias"] = float(arr.mean()); out[f"{name}_n"] = int(len(arr))
    # each witness alone
    thr = -0.14 if skill == "open" else -0.005
    for name, key in (("w1_alone", "w1_q"), ("w2_alone", None)):
        ok = 0; n = 0
        for r in rows:
            q = r["w1_q"] if key else r["w2_after"]["q_hat"]
            if q is None: continue
            pred = (q < thr) if skill == "open" else (q > thr)
            ok += int(pred == bool(r["eval"][truth_key])); n += 1
        out[f"{name}_agreement"] = (ok / n) if n else None; out[f"{name}_n"] = n
    # executor side
    out["executor_success"] = sum(r["record"]["success"] for r in rows) / len(rows)
    out["stalled"] = sum(bool(r["record"]["monitor"].get("stalled")) for r in rows); out["slipped"] = sum(bool(r["record"]["monitor"].get("slipped")) for r in rows)
    out["failure_stages"] = {}
    for r in rows:
        if not r["record"]["success"]:
            k = r["record"]["failure_stage"]; out["failure_stages"][k] = out["failure_stages"].get(k, 0) + 1
    # by commanded class
    out["by_class"] = {}
    for cls in sorted({r["cmd_class"] for r in rows}):
        sub = [r for r in rows if r["cmd_class"] == cls]
        na = [r for r in sub if r["verdict"] != "ambiguous"]
        out["by_class"][cls] = {"n": len(sub), "ambiguous": sum(r["verdict"] == "ambiguous" for r in sub),
                                "agreement": (sum((r["verdict"] == good) == bool(r["eval"][truth_key]) for r in na) / len(na)) if na else None,
                                "truth_true": sum(bool(r["eval"][truth_key]) for r in sub)}
    # per camera W2 precision
    cams = {}
    for r in rows:
        for cam, d in r["w2_after"]["per_cam"].items():
            if d["q_hat"] is not None:
                cams.setdefault(cam, []).append(abs(d["q_hat"] - r["eval"]["q_truth_after"]))
    out["w2_per_cam_abs_err_median_p90_n"] = {c: (float(np.median(v)), float(np.percentile(v, 90)), len(v)) for c, v in cams.items()}
    out["side_effects"] = sum(any(v > 0.05 for v in r["record"]["side_effects"].values()) or bool(r["record"]["toppled"]) for r in rows)
    return out


def main():
    rows = []
    for p in sys.argv[1:]:
        rows += [json.loads(l) for l in open(p)]
    res = {"n_rows": len(rows), "invalid": sum("invalid" in r for r in rows), "w1_no_motion_rows_recomputed": apply_w1_definition(rows)}
    for skill in ("open", "close"):
        res[skill] = summarize(rows, skill)
    print(json.dumps(res, indent=1, default=float))
    # gate statement
    for skill in ("open", "close"):
        o = res[skill]
        if o.get("n"):
            print(f"GATE K0 {skill}: agreement {o['agreement']:.3f} (n {o['agreement_n']}, CI {o['agreement_ci']}) {'>= 0.9 PASS' if o['agreement'] >= 0.9 else '< 0.9 FAIL'}; ambiguous {o['ambiguous_rate']:.3f} {'<= 0.2 PASS' if o['ambiguous_rate'] <= 0.2 else '> 0.2 FAIL'}; "
                  f"W2 |err| median {o.get('w2_after_abs_err_median', float('nan')):.4f} {'<= 0.005 PASS' if o.get('w2_after_abs_err_median', 1) <= 0.005 else 'FAIL'}, p90 {o.get('w2_after_abs_err_p90', float('nan')):.4f} {'<= 0.01 PASS' if o.get('w2_after_abs_err_p90', 1) <= 0.01 else 'FAIL'}")


if __name__ == "__main__":
    main()
