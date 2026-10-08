"""Read-only round-2 calculations for r2_R.
(1) MDE reconciliation: M's 80%-power MDE (2.8*sd/sqrt n) vs R's 95% CI half-width (1.96*sd/sqrt n), same sd.
(2) Power of K's admission gate (n=20, Beta(1,1), p10 >= 0.71 i.e. >=17/20 successes) and retirement (p90 < 0.45 i.e. <=6/20),
    and discrimination between two variants with 20 trials each.
(3) lambda break-even of B2 vs B2-frozen in v1.1 scene 1 using the report's per-episode medians."""
import json, math, random
from math import comb

# (1)
for scene, disc, diff, n in [('scene1', 0.137, 0.054, 336), ('scene2', 0.097, 0.042, 144)]:
    sd = math.sqrt(disc - diff * diff)
    print(f'{scene}: sd(paired diff) = {sd:.3f}; CI half-width(95%) = {1.96*sd/math.sqrt(n):.3f}; '
          f'80%-power MDE = {2.8*sd/math.sqrt(n):.3f}; n(80% power) for 0.02/0.03/0.05 = '
          f'{math.ceil((2.8*sd/0.02)**2)}/{math.ceil((2.8*sd/0.03)**2)}/{math.ceil((2.8*sd/0.05)**2)}')
sd = math.sqrt(0.137 - 0.054**2)
print('scene1 80%-power MDE at n=1008:', round(2.8*sd/math.sqrt(1008), 3), ' at n=2000:', round(2.8*sd/math.sqrt(2000), 3))

# (2)
def binom_tail(n, p, k):  # P(X >= k)
    return sum(comb(n, i) * p**i * (1-p)**(n-i) for i in range(k, n+1))
def binom_cdf(n, p, k):   # P(X <= k)
    return sum(comb(n, i) * p**i * (1-p)**(n-i) for i in range(0, k+1))
print('\nadmission gate (>=17/20 non-ambiguous successes): P(admit | true p)')
for p in [0.95, 0.9, 0.85, 0.8, 0.7]:
    print(f'  p={p}: {binom_tail(20, p, 17):.3f}   (n=16 after 20% ambiguity, >=14/16: {binom_tail(16, p, 14):.3f})')
print('retirement gate (<=6/20): P(retire | true p)')
for p in [0.3, 0.4, 0.5, 0.6]:
    print(f'  p={p}: {binom_cdf(20, p, 6):.3f}')
random.seed(0)
def p_dominate(p1, p2, n=20, draws=20000):
    # P(posterior P(theta1 > theta2) >= 0.95) under repeated experiments, Beta(1,1) priors, approx by MC
    hits = 0
    for _ in range(2000):
        s1 = sum(random.random() < p1 for _ in range(n)); s2 = sum(random.random() < p2 for _ in range(n))
        # posterior prob theta1 > theta2 by MC
        a1, b1, a2, b2 = 1+s1, 1+n-s1, 1+s2, 1+n-s2
        cnt = 0
        for _ in range(400):
            if random.betavariate(a1, b1) > random.betavariate(a2, b2): cnt += 1
        if cnt/400 >= 0.95: hits += 1
    return hits/2000
print('variant discrimination with 20 trials each: P(declare dominance at >=0.95 posterior)')
for p1, p2 in [(0.95, 0.75), (0.95, 0.85), (0.9, 0.8), (0.9, 0.6)]:
    print(f'  p1={p1} vs p2={p2}: {p_dominate(p1, p2):.2f}')

# (3)
rep = json.load(open('/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent11_report.json'))
def find(o, path=''):
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k == 'time_per_episode_median_s' or k == 'agent_time_per_episode_median_s':
                out.append((path + '/' + k, v))
            out += find(v, path + '/' + k)
    elif isinstance(o, list):
        for i, v in enumerate(o): out += find(v, path + f'[{i}]')
    return out
rows = [(p, v) for p, v in find(rep) if 'scene1' in p and ('frozen' in p or 'B2' in p.split('/')[-2] or 'B2_same_k' in p)]
for p, v in rows[:40]: print(p, v)
