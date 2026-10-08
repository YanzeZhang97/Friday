"""How many online attempts does a tentative program skill need under label-free gates, and how precise is the release?
Gate (r1_K step 7, unified with M's gate): Beta(1,1) prior; after each non-ambiguous verdict, once n >= 20:
release if p10 >= 0.7, retire if p90 < 0.5; cap 80 attempts. Verdicts: ambiguous with prob a (not counted);
otherwise observed success with prob p*(1-FN) + (1-p)*FP. Pure python, Monte Carlo. Usage: python3 -I release_sim.py"""
import math, random, functools

def betacf(a, b, x):
    MAXIT, EPS, FPMIN = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > FPMIN else FPMIN); h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
        c = 1.0 + aa / c; c = c if abs(c) > FPMIN else FPMIN
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
        c = 1.0 + aa / c; c = c if abs(c) > FPMIN else FPMIN
        de = d * c; h *= de
        if abs(de - 1.0) < EPS: break
    return h

def ibeta(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    return bt * betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1.0 - bt * betacf(b, a, 1 - x) / b

@functools.lru_cache(maxsize=None)
def q(a, b, p):
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if ibeta(a, b, mid) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def run(p, a, fp=0.0, fn=0.0, nmin=20, rel=0.7, ret=0.5, cap=80, rng=None):
    s = f = att = fails_true = 0
    po = p * (1 - fn) + (1 - p) * fp
    while att < cap:
        att += 1
        true_ok = rng.random() < p
        if not true_ok: fails_true += 1
        if rng.random() < a: continue
        # observed verdict conditional on truth
        obs = (rng.random() >= fn) if true_ok else (rng.random() < fp)
        s += obs; f += (not obs)
        n = s + f
        if n >= nmin:
            if q(1 + s, 1 + f, 0.10) >= rel: return "release", att, fails_true
            if q(1 + s, 1 + f, 0.90) < ret: return "retire", att, fails_true
    return "undecided", att, fails_true

rng = random.Random(7)
N = 4000
print("p_true  amb   P(rel) P(ret) P(und)  median_attempts  mean_true_failures_before_decision")
for p in (0.95, 0.9, 0.8, 0.7, 0.6, 0.4):
    for a in (0.05, 0.2):
        out = [run(p, a, rng=rng) for _ in range(N)]
        pr = sum(o[0] == "release" for o in out) / N; pt = sum(o[0] == "retire" for o in out) / N
        med = sorted(o[1] for o in out)[N // 2]; mf = sum(o[2] for o in out) / N
        print(f"{p:5.2f}  {a:4.2f}   {pr:5.3f}  {pt:5.3f}  {1-pr-pt:5.3f}   {med:4d}            {mf:5.1f}")

# release precision under verifier noise: candidate variants with true p drawn from a mix
print("\nrelease precision (released variants with true p >= 0.7) for a mix of variant qualities, amb=0.1")
mix = [0.9, 0.8, 0.7, 0.6, 0.5, 0.3]
for fp, fn in ((0.0, 0.0), (0.05, 0.05), (0.10, 0.05), (0.20, 0.05)):
    rel_good = rel_bad = 0
    for _ in range(N):
        p = rng.choice(mix)
        o = run(p, 0.1, fp=fp, fn=fn, rng=rng)
        if o[0] == "release":
            if p >= 0.7: rel_good += 1
            else: rel_bad += 1
    tot = rel_good + rel_bad
    print(f"FP={fp:.2f} FN={fn:.2f}: released {tot/N:.3f} of variants; precision {rel_good/max(tot,1):.3f}")

# outcome-permutation control: verdict stream shuffled across a good (0.9) and a bad (0.4) variant -> both see the pooled rate 0.65
print("\npermutation control: both variants see pooled success 0.65 (labels shuffled between them)")
out = [run(0.65, 0.1, rng=rng) for _ in range(N)]
print("P(release) under permutation:", sum(o[0] == "release" for o in out) / N, " P(retire):", sum(o[0] == "retire" for o in out) / N)
