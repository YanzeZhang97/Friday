"""Round 2, D re-checks R's claims (independent implementation; read-only).
(1) 2x2 of the agent's belief-world grasp verdict (grasp_ok_leaders of the first executed act of the direct call) vs the truth-geometry
    outcome of the same state (H1 transfer_v2), scene 1 B2; and the 27 false refusals broken down by perception error
    (belief plan_poses vs true pre_poses of the first executed attempt; eval-only diagnostic).
(2) 'luck' inside the any-of-3 oracle.
(3) R's prequential Brier claims (gok key) and the cross-scene transfer, decomposed into gok=False (tautological) and gok=True (residual) rows."""
import json, collections, math
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
N0 = 10.0

def load(p):
    return [json.loads(l) for l in open(p)]

def yaw_of(q):          # quaternion (w, x, y, z), z-rotation for upright objects
    w, x, y, z = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))

def angdiff(a, b, period):
    d = (a - b) % period
    return min(d, period - d)

T = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + 'transfer_v2/plans.jsonl')}
L = {l['layout_id']: l for l in json.load(open(ROOT + 'transfer_v2/layouts.json'))}
SA = load(ROOT + 'agent_scene1_B2/steps.jsonl')
SE = {s['call_id']: s for s in load(ROOT + 'agent_scene1_B2/steps.eval.jsonl')}
CE = {c['call_id']: c for c in load(ROOT + 'agent_scene1_B2/calls.eval.jsonl')}

print('=== (1) 2x2, scene 1 B2 direct call 0 (first executed act) vs truth-geometry direct outcome')
tab = collections.Counter(); rows = []
for s in SA:
    if s['plan'] != 'direct' or s['call_index'] != 0:
        continue
    ex = [a for a in s['actions'] if a['routine'] in ('Act', 'ActRaised') and isinstance(a.get('result'), dict) and a['result'].get('acted')]
    gok = ex[0]['result'].get('grasp_ok_leaders') if ex else None
    truth = T[(s['layout_id'], s['k'], 'direct')]['success']
    tab[(gok, truth)] += 1
    e = SE[s['call_id']]
    if not e['attempts']:
        continue
    c = CE[e['attempts'][0]['attempt_id']]
    lay = L[s['layout_id']]; tgt = lay['target']; n1, n2 = lay['neighbors']
    def err(o):
        (p, _), (q, _) = c['plan_poses'][o], c['pre_poses'][o]
        return math.dist(p[:2], q[:2])
    pt, qt = c['plan_poses'][tgt], c['pre_poses'][tgt]
    period = math.pi if tgt == 'cream_cheese_1' else None
    yerr = angdiff(yaw_of(pt[1]), yaw_of(qt[1]), period) if period else 0.0
    # signed error of the target along the direction to its nearest neighbour (positive = estimate moved toward that neighbour)
    def toward(o):
        tx, ty = qt[0][:2]; ox, oy = c['pre_poses'][o][0][:2]
        d = math.dist((tx, ty), (ox, oy)); ux, uy = (ox - tx) / d, (oy - ty) / d
        return (pt[0][0] - tx) * ux + (pt[0][1] - ty) * uy
    near = min((n1, n2), key=lambda o: math.dist(qt[0][:2], c['pre_poses'][o][0][:2]))
    rows.append(dict(gok=gok, truth=truth, band=e['band'], tgt=tgt, et=err(tgt), e1=err(n1), e2=err(n2), emax_nb=max(err(n1), err(n2)),
                     yaw=math.degrees(yerr), toward=toward(near)))
for k, v in sorted(tab.items(), key=str):
    print(f'  belief gok={k[0]!s:5s} truth direct ok={k[1]!s:5s}: {v}')

def med(x):
    x = sorted(x); n = len(x)
    return float('nan') if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))
def q90(x):
    x = sorted(x); return float('nan') if not x else x[min(len(x) - 1, int(0.9 * len(x)))]
groups = [('false refusal (gok F, truth ok)', lambda r: r['gok'] is False and r['truth']),
          ('true refusal (gok F, truth F)', lambda r: r['gok'] is False and not r['truth']),
          ('false accept (gok T, truth F)', lambda r: r['gok'] is True and not r['truth']),
          ('true accept (gok T, truth ok)', lambda r: r['gok'] is True and r['truth'])]
print('  perception error of the first executed attempt (median / 90th pct): target xy mm, worse neighbour xy mm, box yaw deg, target shift toward nearest neighbour mm')
for name, f in groups:
    g = [r for r in rows if f(r)]
    print(f"  {name:32s} n={len(g):3d}  target {1000*med([r['et'] for r in g]):5.1f}/{1000*q90([r['et'] for r in g]):5.1f}  nb {1000*med([r['emax_nb'] for r in g]):5.1f}/{1000*q90([r['emax_nb'] for r in g]):5.1f}  "
          f"yaw {med([r['yaw'] for r in g if r['tgt']=='cream_cheese_1']):4.1f}/{q90([r['yaw'] for r in g if r['tgt']=='cream_cheese_1']):4.1f}  toward {1000*med([r['toward'] for r in g]):+5.1f}  "
          f"bands {dict(collections.Counter(r['band'] for r in g))}  targets {dict(collections.Counter(r['tgt'] for r in g))}")
fr = [r for r in rows if r['gok'] is False and r['truth']]
print('  the 27 false refusals, one line each (target err mm, worse-neighbour err mm, yaw deg, toward-nearest mm, band):')
for r in sorted(fr, key=lambda r: -r['et']):
    print(f"    {1000*r['et']:5.1f} {1000*r['emax_nb']:5.1f} {r['yaw']:5.1f} {1000*r['toward']:+6.1f} {r['band']}")
# simple attribution rule for the false refusals: which error is largest relative to a 5 mm / 5 deg scale
attr = collections.Counter()
for r in fr:
    cand = {'target xy': r['et'] / 0.005, 'neighbour xy': r['emax_nb'] / 0.005, 'yaw': r['yaw'] / 5.0}
    attr[max(cand, key=cand.get) if max(cand.values()) >= 1 else 'all small (<5 mm, <5 deg)'] += 1
print('  dominant error per false refusal (scaled by 5 mm / 5 deg):', dict(attr))

print('\n=== (2) luck inside the any-of-3 oracle (B2 v1)')
import sys
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
for scene in ['scene1', 'scene2']:
    st = collections.defaultdict(dict)
    for r in run(scene):
        st[(r['layout'], r['k'])][r['plan']] = r
    n = len(st); c = collections.Counter()
    for (lid, k), v in st.items():
        d = v['direct']
        if d['success']:
            c['direct ok'] += 1; continue
        rescued = v['prep_o1']['success'] or v['prep_o2']['success']
        if not rescued:
            c['nothing works'] += 1; continue
        if d['cls'] == 'physical' and d['det'] == ('grasp_plan', 'target'):
            if scene == 'scene1':
                c['Clear-attributable, truth direct infeasible' if not T[(lid, k, 'direct')]['success'] else 'Clear-attributable, truth direct feasible (false refusal)'] += 1
            else:
                c['Clear-attributable'] += 1
        else:
            c['luck: direct failed for a non-Clear reason (' + (d['cls'] if d['cls'] != 'physical' else d['det'][0]) + ')'] += 1
    print(f'  {scene}: states {n}', {k: f'{v} ({v/n:.3f})' for k, v in sorted(c.items())})

print('\n=== (3) R prequential Brier, independent implementation, and its decomposition')
def pairs(scene):
    out = []
    for s in load(ROOT + f'agent_{scene}_B2/steps.jsonl'):
        ups = [u for u in s['updates'] if u['routine'] == 'Act.success']
        ex = [a for a in s['actions'] if a['routine'] in ('Act', 'ActRaised') and isinstance(a.get('result'), dict) and a['result'].get('acted')]
        for u, a in zip(ups, ex[:len(ups)]):     # an ambiguous verdict (no update) only ever follows the updated act
            out.append(dict(key=u['key'].split('|')[1], y=1.0 if u['success'] else 0.0, w=u['weight'], gok=a['result'].get('grasp_ok_leaders')))
    return out
def preq(rows, fn, init=None, prior=0.88, sel=None):
    t = dict(init or {}); se = collections.Counter(); n = collections.Counter()
    for r in rows:
        k = fn(r); a, b = t.get(k, (prior * N0, (1 - prior) * N0)); p = a / (a + b)
        grp = 'gokT' if r['gok'] else 'gokF'
        se[grp] += (p - r['y']) ** 2; n[grp] += 1
        t[k] = (a + r['w'] * r['y'], b + r['w'] * (1 - r['y']))
    tot = (se['gokT'] + se['gokF']) / (n['gokT'] + n['gokF'])
    return tot, se, n, t
P = {sc: pairs(sc) for sc in ['scene1', 'scene2']}
for sc in ['scene1', 'scene2']:
    rows = P[sc]
    base_T = sum(r['y'] for r in rows if r['gok']) / sum(1 for r in rows if r['gok'])
    const_T = sum((base_T - r['y']) ** 2 for r in rows if r['gok']) / sum(1 for r in rows if r['gok'])
    print(f"  {sc}: rows {len(rows)} (gok F {sum(1 for r in rows if not r['gok'])}, gok T {sum(1 for r in rows if r['gok'])}); residual base rate | gok T = {base_T:.3f}; constant-in-hindsight Brier on gok T rows = {const_T:.4f}")
    for name, fn in [('v1 key', lambda r: r['key']), ('gok only', lambda r: r['gok']), ('v1 key + gok', lambda r: (r['key'], r['gok']))]:
        tot, se, n, _ = preq(rows, fn)
        print(f"    {name:13s}: all-rows Brier {tot:.4f} | on gok F rows {se['gokF']/n['gokF']:.4f} (n {n['gokF']}) | on gok T rows {se['gokT']/n['gokT']:.4f} (n {n['gokT']})")
for src, dst in [('scene1', 'scene2'), ('scene2', 'scene1')]:
    for name, fn in [('v1 key', lambda r: r['key']), ('gok only', lambda r: r['gok']), ('v1 key + gok', lambda r: (r['key'], r['gok']))]:
        _, _, _, tsrc = preq(P[src], fn)
        f_tot, f_se, f_n, _ = preq(P[dst], fn)
        x_tot, x_se, x_n, _ = preq(P[dst], fn, init=tsrc)
        print(f"  {src}->{dst} {name:13s}: all rows fresh {f_tot:.4f} -> transferred {x_tot:.4f} | gok F rows {f_se['gokF']/f_n['gokF']:.4f} -> {x_se['gokF']/x_n['gokF']:.4f} | gok T rows {f_se['gokT']/f_n['gokT']:.4f} -> {x_se['gokT']/x_n['gokT']:.4f}")
