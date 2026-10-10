"""Probe part (d), sequential arrival in the strip (pre-declaration Section 6 (d)): per level and task-2 variant, the blocked rates of the arms
M, J, M_near, M_P with exact binomial (Clopper-Pearson) bounds and the parent-cluster bootstrap of M - J; the kill rule as T-X2
(blocked(M) - blocked(J) < 0.03 and J's planning time < 1 s). Usage: python3 -I analyze_probe_d.py <states.jsonl> [<states.jsonl> ...]"""
import json, sys
import numpy as np
from scipy.stats import beta
B, SEED = 2000, 20261010


def load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def cp(k, n, alpha=0.05):
    if n == 0:
        return (None, None)
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1)); hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return (round(lo, 3), round(hi, 3))


def cluster_boot_diff(a, b, parents, seed=SEED):
    a = np.asarray(a, float); b = np.asarray(b, float); parents = np.asarray(parents); ps = np.unique(parents); idx = {p: i for i, p in enumerate(ps)}
    pi = np.array([idx[p] for p in parents]); d = a - b
    sums = np.bincount(pi, weights=d, minlength=len(ps)); cnts = np.bincount(pi, minlength=len(ps)).astype(float)
    rng = np.random.default_rng(seed); draws = rng.integers(0, len(ps), size=(B, len(ps))); boots = sums[draws].sum(1) / cnts[draws].sum(1)
    return (round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3))


def analyse(rows, label):
    valid = [r for r in rows if not r.get("invalid")]
    elig = [r for r in valid if r.get("eligible")]
    why = {}
    for r in valid:
        if not r.get("eligible"):
            why[r.get("why")] = why.get(r.get("why"), 0) + 1
    print(f"== {label}: states {len(valid)}, eligible {len(elig)} (not eligible: {why}); helper rule: { {k: sum(1 for r in elig if r['rule'] == k) for k in ('sweep', 'planner', 'box')} }; "
          f"valid placements per eligible state: mean {np.mean([r['n_valid'] for r in elig]) if elig else None:.1f} of {np.mean([r['n_candidates'] for r in elig]) if elig else None:.1f}; frozen-zone valid {np.mean([r['n_valid_P'] for r in elig]) if elig else None:.1f}")
    for variant in ("other", "self"):
        sub = [r for r in elig if variant in r["arms"]]
        if not sub:
            print(f"   variant {variant}: no eligible state"); continue
        att = [r for r in sub if r["arms"][variant]["attainable"]]
        print(f"   variant {variant} ({'X-prime into the drawer' if variant == 'other' else 'O back to its spot'}): eligible {len(sub)}, task 2 attainable by some placement {len(att)}")
        rates = {}
        for arm in ("M", "J", "M_near", "M_P"):
            vals = [(r["arms"][variant]["blocked"][arm], r["parent_id"]) for r in sub if r["arms"][variant]["blocked"][arm] is not None]
            k = sum(1 for v, _ in vals if v); n = len(vals)
            rates[arm] = (k, n, round(k / n, 3) if n else None, cp(k, n))
        print("      blocked (k, n, rate, exact 95%):", rates)
        pairs = [(r["arms"][variant]["blocked"]["M"], r["arms"][variant]["blocked"]["J"], r["parent_id"]) for r in sub if r["arms"][variant]["blocked"]["M"] is not None and r["arms"][variant]["blocked"]["J"] is not None]
        if pairs:
            m = [float(p[0]) for p in pairs]; j = [float(p[1]) for p in pairs]; par = [p[2] for p in pairs]
            diff = float(np.mean(m) - np.mean(j)); ci = cluster_boot_diff(m, j, par)
            jt = [r["arms"][variant]["J_time"] for r in sub]
            kill = diff < 0.03 and float(np.median(jt)) < 1.0
            print(f"      M - J blocked difference {diff:.3f} (paired n {len(pairs)}, parent bootstrap 95% {ci}); J planning time median {np.median(jt):.2f} s, p90 {np.percentile(jt, 90):.2f} s, tried median {np.median([r['arms'][variant]['J_tried'] for r in sub]):.0f} candidates; "
                  f"KILL RULE {'FIRES' if kill else 'does not fire'} (|M - J| < 0.03 and time < 1 s)")
    print("   rollouts per state mean", round(np.mean([r.get("n_rollouts", 0) for r in elig]), 1) if elig else None, "; wall per eligible state mean", round(np.mean([r["wall"] for r in elig]), 1) if elig else None, "s")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        analyse(load(p), p)
