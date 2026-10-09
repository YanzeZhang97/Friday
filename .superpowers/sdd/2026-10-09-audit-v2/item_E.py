"""Item E: E-4 over-prediction, which mechanism. Replays B2's update stream under counterfactual priors / pseudo-counts (D's calib_replay.py scheme,
re-implemented for v1.1), plus mechanism 4: (4a) prior rows pooling cells of different realised rates, (4b) update keys against the conditions logged
in the actions. Reading rule: the single counterfactual that brings every n >= 20 bin within 0.10 in both scenes without raising Brier by > 0.005.
python3 -I item_E.py"""
import sys, os, math, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
from item_C_lib import prior_p, prior_row, parse_key, stream, replay_with, bins_of
P = Log('item_E'); res = {}
N_STATES = {'scene1': 336, 'scene2': 144}
def n_cands_bin(n):
    return '1' if n <= 1 else ('2' if n == 2 else '3+')
scen_results = {}
for scene in SCENES:
    U = stream(scene)
    keys = sorted({u[0] for u in U})
    real_cell = {k: float(np.mean([u[1] for u in U if u[0] == k])) for k in keys}
    rowkey = {k: prior_row(k) for k in keys}
    pooled = collections.defaultdict(list)
    for u in U:
        pooled[rowkey[u[0]]].append(u[1])
    real_row = {g: float(np.mean(v)) for g, v in pooled.items()}
    scen = {
        'as-is (priors_v1, N0=10)': (lambda k: prior_p(k), 10.0, None),
        'M3  N0=2, same priors': (lambda k: prior_p(k), 2.0, None),
        "M3' N0=1, same priors": (lambda k: prior_p(k), 1.0, None),
        'M1  prior = pooled prior-row realised rate (level fixed, pooling kept), N0=10': (lambda k: real_row[rowkey[k]], 10.0, None),
        'M1+M2 prior = each cell realised rate (level and pooling fixed), N0=10': (lambda k: real_cell[k], 10.0, None),
        'drop ObserveView.resolves (diagnostic)': (lambda k: prior_p(k), 10.0, lambda k: not k.startswith('ObserveView.resolves')),
        'Act.success only (diagnostic)': (lambda k: prior_p(k), 10.0, lambda k: k.startswith('Act.success')),
        'resolve entries only (diagnostic)': (lambda k: prior_p(k), 10.0, lambda k: '.resolves' in k),
    }
    out = {}
    for name, (pf, n0, keep) in scen.items():
        seq = [u for u in U if keep is None or keep(u[0])]
        pts = replay_with(seq, pf, n0)
        brier, bins, fails = bins_of(pts)
        out[name] = dict(n=len(pts), brier=brier, bins=bins, failing=[b for b in bins if abs(b[2] - b[3]) > 0.10 + 1e-9])
        P(f"{scene} {name:78s} n={len(pts):4d} Brier {brier:.4f} bins>=20 {len(bins)} failing {len(out[name]['failing'])}: {[(b[0], b[1], round(b[2]-b[3], 3)) for b in out[name]['failing']]}")
    # excess by routine inside the as-is failing bins
    pts = replay_with(U, prior_p, 10.0); fl = {b[0] for b in out['as-is (priors_v1, N0=10)']['failing']}
    contrib = collections.Counter(); cnt = collections.Counter()
    for (p, y, si, k) in pts:
        lo = min(math.floor(10 * p + 1e-9), 9) / 10
        if lo in fl:
            contrib[k.split('|')[0]] += (p - y); cnt[k.split('|')[0]] += 1
    tot = sum(contrib.values())
    P(f"{scene} excess (sum of p - y) inside the as-is failing bins by routine: " + ', '.join(f"{r} {v:.1f} over {cnt[r]} ({v/tot:.0%})" for r, v in contrib.most_common()))
    # 4a pooling
    by_row = collections.defaultdict(list)
    for k in keys:
        n = sum(1 for u in U if u[0] == k)
        if n >= 5:
            by_row[rowkey[k]].append((k.split('|', 1)[1] if '|' in k else '', n, round(real_cell[k], 2)))
    pool_flags = []
    for g, cells in by_row.items():
        if len(cells) > 1:
            spread = max(c[2] for c in cells) - min(c[2] for c in cells)
            pool_flags.append((g, spread, cells))
            P(f"{scene} 4a prior row {g} (p {prior_p(g[0] + '|' + g[1]) if False else ''}) covers cells {cells}: spread of realised rates {spread:.2f} {'> 0.20' if spread > 0.20 else ''}")
    # 4b key consistency
    mism = collections.Counter(); matched = collections.Counter(); unmatched = collections.Counter(); examples = []
    for s in load_jsonl(rundir(scene, 'B2') + '/steps.jsonl'):
        acts = s['actions']
        for u in s['updates']:
            r, cond = parse_key(u['key'])
            if r in ('ObserveView.available', 'ObserveView.resolves'):
                cands = [a for a in acts if a['routine'] == 'ObserveView' and isinstance(a.get('result'), dict) and a['result'].get('tier') is not None]
                tiers = {str(a['result']['tier']) for a in cands}
                if not cands:
                    unmatched[r] += 1
                elif cond.get('tier') in tiers:
                    matched[r] += 1
                else:
                    mism[r] += 1; examples.append((s['call_id'], u['key'], sorted(tiers)))
            elif r == 'VerifyMarked.resolves':
                cands = [a for a in acts if a['routine'] == 'VerifyMarked' and isinstance(a.get('result'), dict)]
                conds = {(str(a['result'].get('all_visible')), (str(a['result'].get('n_cands')) if str(a['result'].get('n_cands')) in ('1', '2', '3+') else n_cands_bin(int(a['result'].get('n_cands'))))) for a in cands if a['result'].get('n_cands') is not None}
                if not cands:
                    unmatched[r] += 1
                elif (cond.get('all_visible'), cond.get('n_cands')) in conds:
                    matched[r] += 1
                else:
                    mism[r] += 1; examples.append((s['call_id'], u['key'], sorted(conds)))
            elif r == 'Act.success':
                if cond.get('clearance_bin') == str(s.get('clearance_bin')):
                    matched[r] += 1
                else:
                    mism[r] += 1; examples.append((s['call_id'], u['key'], s.get('clearance_bin')))
    P(f"{scene} 4b key consistency (update key vs the action's logged conditions): matched {dict(matched)}; MISMATCHED {dict(mism) or 0}; no action to match {dict(unmatched) or 0}; examples {examples[:5]}")
    scen_results[scene] = out; res[scene] = dict(scenarios={k: {kk: vv for kk, vv in v.items() if kk != 'bins'} for k, v in out.items()}, excess={r: (v, cnt[r]) for r, v in contrib.items()}, pooling=[(list(g), s_, c) for g, s_, c in pool_flags], key_consistency=dict(matched=dict(matched), mismatched=dict(mism), unmatched=dict(unmatched)))
P('')
P('== reading rule: the single counterfactual that brings every n >= 20 bin within 0.10 in BOTH scenes without raising Brier by more than 0.005 over as-is')
base = {sc: scen_results[sc]['as-is (priors_v1, N0=10)']['brier'] for sc in SCENES}
qual = []
for name in scen_results['scene1']:
    if 'diagnostic' in name or name.startswith('as-is'):
        continue
    ok = all(len(scen_results[sc][name]['failing']) == 0 and scen_results[sc][name]['brier'] <= base[sc] + 0.005 for sc in SCENES)
    P(f"   {name:78s} -> {'QUALIFIES' if ok else 'does not qualify'}: " + '; '.join(f"{sc} failing {len(scen_results[sc][name]['failing'])} Brier {scen_results[sc][name]['brier']:.4f} (as-is {base[sc]:.4f})" for sc in SCENES))
    if ok:
        qual.append((min(scen_results[sc][name]['brier'] for sc in SCENES), name))
if qual:
    P(f"   dominant mechanism: {sorted(qual)[0][1]}" + (" (several qualify; lowest Brier chosen)" if len(qual) > 1 else ''))
else:
    P("   no single counterfactual qualifies -> 'no single dominant mechanism in v1.1' (F7 restated); the excess shares above are the finding")
res['dominant'] = sorted(qual)[0][1] if qual else None
P.save(res)
