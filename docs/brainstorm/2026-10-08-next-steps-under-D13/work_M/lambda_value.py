"""Round 2: (1) the value V = success - lambda*time of B2 against B2-frozen / B2-noproactive on the k = 0 states, for several
lambda (seconds per success), paired with a normal-approximation CI; (2) the paired SD of the per-episode time difference (power of a
time metric); (3) question rate and episode counts per target name (the sub-population where environment knowledge can act).
Read-only on outputs/pilot/agent11_*; `success` of plans.eval.jsonl is evaluation truth, used only for this power/value audit.
python3 -I lambda_value.py from the Friday repo root."""
import json, math, collections, os

def rows(d, f):
    return [json.loads(l) for l in open(os.path.join(d, f))]

def episodes(d):
    ev = {(r['layout_id'], r['k'], r['plan']): r for r in rows(d, 'plans.eval.jsonl')}
    ag = {(r['layout_id'], r['k'], r['plan']): r for r in rows(d, 'plans.jsonl')}
    out = {}
    for key, r in ag.items():
        if key in ev and r.get('k') == 0:
            out[key] = {'s': 1.0 if ev[key].get('success') else 0.0, 't': float(r['time_s']), 'q': int(r['questions']), 'name': r.get('target_name')}
    return out

def paired(a, b, f):
    d = [f(a[k]) - f(b[k]) for k in a if k in b]
    n = len(d); m = sum(d) / n; sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1)); se = sd / math.sqrt(n)
    return n, m, sd, m - 1.96 * se, m + 1.96 * se

for sc in ('scene1', 'scene2'):
    base = f'outputs/pilot/agent11_{sc}_'
    B2 = episodes(base + 'B2'); FZ = episodes(base + 'B2-frozen'); NP = episodes(base + 'B2-noproactive')
    print(f'===== {sc}  (k = 0 episodes: {len(B2)})')
    for lab, arm in (('B2 - B2-frozen', FZ), ('B2 - B2-noproactive', NP)):
        n, m, sd, lo, hi = paired(B2, arm, lambda e: e['s']); print(f' {lab}: success  n={n} mean={m:+.3f} sd={sd:.3f} CI=[{lo:+.3f},{hi:+.3f}]')
        n, m, sd, lo, hi = paired(B2, arm, lambda e: e['t']); print(f' {lab}: time_s   mean={m:+.1f} s sd={sd:.1f} CI=[{lo:+.1f},{hi:+.1f}]  -> MDE80 of a time metric at n: {2.8*sd/math.sqrt(n):.1f} s')
        n, m, sd, lo, hi = paired(B2, arm, lambda e: e['q']); print(f' {lab}: questions mean={m:+.3f} sd={sd:.3f} CI=[{lo:+.3f},{hi:+.3f}]')
        for sec in (60, 100, 150, 300, 1000):
            lam = 1.0 / sec
            n, m, sd, lo, hi = paired(B2, arm, lambda e: e['s'] - lam * e['t'])
            print(f'   V at {sec:4d} s/success: mean={m:+.3f} sd={sd:.3f} CI=[{lo:+.3f},{hi:+.3f}]  MDE80={2.8*sd/math.sqrt(n):.3f}')
    byname = collections.defaultdict(lambda: [0, 0, 0.0])
    for e in B2.values():
        c = byname[e['name']]; c[0] += 1; c[1] += e['q']; c[2] += e['s']
    print(' B2 per target name: n episodes, questions/episode, success:', {k: (v[0], round(v[1] / v[0], 2), round(v[2] / v[0], 2)) for k, v in sorted(byname.items())})
