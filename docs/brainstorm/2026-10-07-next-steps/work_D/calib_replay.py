"""D role, check 3: which capability entries the data pulls down, and which mechanism drives E-4's failing bins.
Offline replay of each cell's logged outcome sequence (steps.jsonl 'updates', agent-visible) under alternative priors / pseudo-counts.
Caveat: the replay keeps the logged action sequence; a different table would have chosen other actions (policy feedback is not modelled).
Mechanisms (PROJECT.md 6.4, B-0010): (1) prior level, (2) prior pooled over conditions, (3) N0 = 10 adapts slowly; plus (4) drift of the
process (other learners change Act's success during the run) and (5) the v1 search-view booking defect."""
import json, collections, math, sys
import numpy as np
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
PRI = json.load(open('/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/priors_v1.json'))
PFX = sys.argv[1] if len(sys.argv) > 1 else 'agent_'
EPS = 1e-9

def prior_row(routine, cond):
    best, bn = None, -1
    for e in PRI['entries']:
        if e['routine'] != routine:
            continue
        c = e.get('condition', {})
        if all(k in cond and str(cond[k]) == str(v) for k, v in c.items()) and len(c) > bn:
            best, bn = e, len(c)
    return best

def parse_cond(key):
    r, _, c = key.partition('|')
    d = {}
    for kv in c.split(',') if c else []:
        k, _, v = kv.partition('=')
        d[k] = v
    return r, d

def gate(points):
    """points: list of (p, y). Returns bins as the pre-declared E-4 computes them."""
    p = np.array([q for q, _ in points]); y = np.array([float(t) for _, t in points])
    idx = np.clip(np.floor(10 * p + EPS).astype(int), 0, 9)
    bins = []
    for i in sorted(set(idx.tolist())):
        m = idx == i
        bins.append((i / 10, int(m.sum()), float(p[m].mean()), float(y[m].mean())))
    big = [b for b in bins if b[1] >= 20]
    fail = [b for b in big if abs(b[2] - b[3]) > 0.10 + EPS]
    brier = float(np.mean((p - y) ** 2))
    return bins, big, fail, brier

def replay(seqs, prior_of, n0):
    pts = []
    for key, seq in seqs.items():
        p0 = prior_of(key)
        a, n = p0 * n0, n0
        for (w, y, _pb, _meta) in seq:
            pts.append((a / n, y, key))
            a += w * y; n += w
    return pts

for scene in ['scene1', 'scene2']:
    S = [json.loads(l) for l in open(ROOT + f'{PFX}{scene}_B2/steps.jsonl')]
    seqs = collections.OrderedDict()
    for s in S:
        for u in s['updates']:
            seqs.setdefault(u['key'], []).append((u['weight'], 1.0 if u['success'] else 0.0, u['p_before'], (s['plan'], s['call_index'], s['state_index'])))
    # validate the replay against the logged p_before
    def p_prior(key):
        r, c = parse_cond(key); return prior_row(r, c)['p']
    A = replay(seqs, p_prior, 10.0)
    logged = [(pb, y, k) for k, seq in seqs.items() for (w, y, pb, _m) in seq]
    maxdiff = max(abs(a[0] - l[0]) for a, l in zip(A, logged))
    print(f'===== {PFX}{scene}_B2: {sum(len(v) for v in seqs.values())} updates in {len(seqs)} cells; replay vs logged p_before max |diff| = {maxdiff:.2e}')
    # per cell table
    print(f"  {'cell':74s} {'n':>4s} {'prior':>6s} {'pred':>6s} {'real':>6s} {'gap':>6s} {'final':>6s} | real by thirds")
    rows = []
    for k, seq in seqs.items():
        y = np.array([t for _, t, _, _ in seq]); pb = np.array([q for _, _, q, _ in seq])
        th = np.array_split(y, 3) if len(y) >= 3 else [y]
        w = np.array([q for q, _, _, _ in seq])
        final = (p_prior(k) * 10 + (w * y).sum()) / (10 + w.sum())
        rows.append((k, len(y), p_prior(k), pb.mean(), y.mean(), pb.mean() - y.mean(), final, [round(float(t.mean()), 2) for t in th if len(t)]))
    for r in sorted(rows, key=lambda r: -(r[5] * r[1])):
        print(f"  {r[0]:74s} {r[1]:4d} {r[2]:6.2f} {r[3]:6.3f} {r[4]:6.3f} {r[5]:+6.3f} {r[6]:6.3f} | {r[7]}")
    # contribution of each routine to the failing bins (as-is)
    bins, big, fail, brier = gate([(p, y) for p, y, _ in A])
    print(f'  as-is: Brier {brier:.3f}; bins n>=20: {len(big)}; failing: {[(b[0], b[1], round(b[2],3), round(b[3],3)) for b in fail]}')
    failing_lo = {round(b[0], 1) for b in fail}
    contrib = collections.Counter(); cnt = collections.Counter()
    for p, y, k in A:
        lo = round(min(math.floor(10 * p + EPS), 9) / 10, 1)
        if lo in failing_lo:
            contrib[parse_cond(k)[0]] += (p - y); cnt[parse_cond(k)[0]] += 1
    tot = sum(contrib.values())
    print('  excess (sum of p - y) inside the failing bins, by routine:', {r: f'{v:.1f} over {cnt[r]} ({v/tot:.0%})' for r, v in contrib.most_common()})
    # counterfactual replays
    real_cell = {k: float(np.mean([t for _, t, _, _ in seq])) for k, seq in seqs.items()}
    rowkey = {}
    for k in seqs:
        r, c = parse_cond(k); pr = prior_row(r, c); rowkey[k] = (r, json.dumps(pr.get('condition', {}), sort_keys=True))
    pooled = collections.defaultdict(list)
    for k, seq in seqs.items():
        pooled[rowkey[k]] += [t for _, t, _, _ in seq]
    real_row = {g: float(np.mean(v)) for g, v in pooled.items()}
    scen = {
        'B  N0=2, same priors': (lambda k: p_prior(k), 2.0, None),
        'B2 N0=1, same priors': (lambda k: p_prior(k), 1.0, None),
        'C  prior = cell realised (oracle level, unpooled), N0=10': (lambda k: real_cell[k], 10.0, None),
        'E  prior = pooled row realised (oracle level, pooled), N0=10': (lambda k: real_row[rowkey[k]], 10.0, None),
        'D  as-is without ObserveView.resolves': (lambda k: p_prior(k), 10.0, 'ObserveView.resolves'),
        'F  as-is, Act.success only': (lambda k: p_prior(k), 10.0, '!Act.success'),
        'G  as-is, resolve entries only': (lambda k: p_prior(k), 10.0, '!resolves'),
    }
    for name, (pf, n0, drop) in scen.items():
        if drop is None:
            sq = seqs
        elif drop.startswith('!'):
            sq = {k: v for k, v in seqs.items() if drop[1:] in k}
        else:
            sq = {k: v for k, v in seqs.items() if not k.startswith(drop)}
        pts = replay(sq, pf, n0)
        bins, big, fail, brier = gate([(p, y) for p, y, _ in pts])
        print(f'  {name:62s}: n {len(pts):4d} Brier {brier:.3f}; bins n>=20 {len(big)}, failing {len(fail)}: {[(b[0], b[1], round(b[2]-b[3], 3)) for b in fail]}')
    # pooled-row spread: realised rates of cells sharing one prior row
    print('  pooling: prior rows covering cells with different realised rates (cells with n>=5):')
    by_row = collections.defaultdict(list)
    for k, seq in seqs.items():
        if len(seq) >= 5:
            by_row[rowkey[k]].append((k.split('|')[1], len(seq), round(real_cell[k], 2)))
    for g, cells in by_row.items():
        if len(cells) > 1:
            print('   ', g[0], g[1], 'prior', round(PRI_p := [e['p'] for e in PRI['entries'] if e['routine'] == g[0] and json.dumps(e.get('condition', {}), sort_keys=True) == g[1]][0], 2), '->', cells)
