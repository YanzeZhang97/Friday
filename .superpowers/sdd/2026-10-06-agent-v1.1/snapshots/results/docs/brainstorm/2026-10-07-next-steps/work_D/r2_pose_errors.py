"""Round 2, D: pose errors in the planning state (belief plan_poses vs true pre_poses), eval-only diagnostic.
(a) systematic direction of neighbour errors (bias 1 is 'toward the camera'); neighbours are planned at their raw candidate centres
    (routines.plan_state uses cand.center unless the object has its own fitted pose; the amodal corrector runs only for the acted target).
(b) neighbour shift toward the target (gap shrinkage) in the four verdict x truth groups of scene 1 B2 direct calls.
(c) N's question: does the 30 mm 'target right' criterion hide the errors behind grasp_plan failures? Per arm, direct first executed
    attempts with the target right (leader within 30 mm), by band: grasp_plan failure rate and median target / worse-neighbour error."""
import json, collections, math
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
def load(p): return [json.loads(l) for l in open(p)]
T = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + 'transfer_v2/plans.jsonl')}
L = {l['layout_id']: l for l in json.load(open(ROOT + 'transfer_v2/layouts.json'))}
def med(x):
    x = sorted(x); n = len(x)
    return float('nan') if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))
def first_direct_calls(arm):
    SA = load(ROOT + f'agent_scene1_{arm}/steps.jsonl'); SE = {s['call_id']: s for s in load(ROOT + f'agent_scene1_{arm}/steps.eval.jsonl')}
    CE = {c['call_id']: c for c in load(ROOT + f'agent_scene1_{arm}/calls.eval.jsonl')}
    out = []
    for s in SA:
        if s['plan'] != 'direct' or s['call_index'] != 0:
            continue
        e = SE[s['call_id']]
        if not e['attempts']:
            continue
        att = e['attempts'][0]; c = CE[att['attempt_id']]
        ex = [a for a in s['actions'] if a['routine'] in ('Act', 'ActRaised') and isinstance(a.get('result'), dict) and a['result'].get('acted')]
        lay = L[s['layout_id']]; tgt = lay['target']
        rec = dict(layout=s['layout_id'], k=s['k'], band=e['band'], tgt=tgt, right=(att['leader_landing'] == tgt), gok=(ex[0]['result'].get('grasp_ok_leaders') if ex else None),
                   stage=c['failure_stage'], success=c['success'], truth=T[(s['layout_id'], s['k'], 'direct')]['success'])
        tp, tq = c['plan_poses'][tgt][0], c['pre_poses'][tgt][0]
        rec['et'] = math.dist(tp[:2], tq[:2])
        nb = []
        for o in lay['neighbors']:
            p, q = c['plan_poses'][o][0], c['pre_poses'][o][0]
            dx, dy = p[0] - q[0], p[1] - q[1]
            vx, vy = tq[0] - q[0], tq[1] - q[1]; d = math.hypot(vx, vy)
            nb.append(dict(err=math.hypot(dx, dy), dx=dx, dy=dy, toward=(dx * vx + dy * vy) / d, dist=d))
        rec['nb'] = nb
        rec['enb'] = max(n['err'] for n in nb)
        # the neighbour that is nearest to the target (truth): its shift toward the target
        nn = min(nb, key=lambda n: n['dist']); rec['nn_toward'] = nn['toward']; rec['nn_err'] = nn['err']
        out.append(rec)
    return out
R = {arm: first_direct_calls(arm) for arm in ['B0', 'B1', 'B2']}
print('(a) neighbour error vectors, scene 1 direct first attempts (neighbour leaders within 50 mm of their own body only):')
for arm, rows in R.items():
    v = [n for r in rows for n in r['nb'] if n['err'] < 0.05]
    mx = sum(n['dx'] for n in v) / len(v); my = sum(n['dy'] for n in v) / len(v)
    print(f'  {arm}: n {len(v)}  mean error vector ({1000*mx:+.1f}, {1000*my:+.1f}) mm, |mean| {1000*math.hypot(mx, my):.1f} mm, median |error| {1000*med([n["err"] for n in v]):.1f} mm;'
          f'  target error median {1000*med([r["et"] for r in rows if r["right"]]):.1f} mm (target right)')
print('(b) B2: nearest neighbour shift toward the target (mm, + = gap shrinks in the belief), by verdict x truth:')
for name, f in [('false refusal', lambda r: r['gok'] is False and r['truth']), ('true refusal', lambda r: r['gok'] is False and not r['truth']),
                ('false accept', lambda r: r['gok'] is True and not r['truth']), ('true accept', lambda r: r['gok'] is True and r['truth'])]:
    g = [r for r in R['B2'] if f(r)]
    sm = [r for r in g if r['nn_err'] < 0.05]
    print(f'  {name:14s} n {len(g):3d}: nearest-neighbour shift toward target median {1000*med([r["nn_toward"] for r in sm]):+5.1f} mm (n {len(sm)} with nn error < 50 mm); '
          f'gross neighbour error (> 50 mm, a neighbour leader on another body) {sum(1 for r in g if r["enb"] > 0.05)}')
print('(c) target-right direct first attempts: grasp_plan failure rate by band and arm, with median errors (mm)')
for band in ['blocked', 'tight', 'near', 'free']:
    line = []
    for arm in ['B0', 'B1', 'B2']:
        g = [r for r in R[arm] if r['right'] and r['band'] == band]
        gp = [r for r in g if r['stage'] == 'grasp_plan']; ok = [r for r in g if r['stage'] != 'grasp_plan']
        line.append(f"{arm} gp {len(gp)}/{len(g)}={len(gp)/len(g):.2f} [tgt {1000*med([r['et'] for r in gp]):4.1f} vs {1000*med([r['et'] for r in ok]):4.1f}; nb {1000*med([r['enb'] for r in gp]):5.1f} vs {1000*med([r['enb'] for r in ok]):5.1f}]")
    print(f'  {band:8s}', ' | '.join(line))
print('    [gp-failure median vs non-gp median]; truth-geometry direct succeeds in every tight/near/free state')
# target error above 10 mm while 'right' (inside the 30 mm criterion)
for arm in ['B0', 'B1', 'B2']:
    g = [r for r in R[arm] if r['right']]
    print(f'  {arm}: target-right attempts {len(g)}, of which target error 10-30 mm: {sum(1 for r in g if r["et"] >= 0.010)}; '
          f'grasp_plan failure rate with target error >= 10 mm: {sum(1 for r in g if r["et"] >= 0.010 and r["stage"]=="grasp_plan")}/{sum(1 for r in g if r["et"] >= 0.010)}, '
          f'< 10 mm: {sum(1 for r in g if r["et"] < 0.010 and r["stage"]=="grasp_plan")}/{sum(1 for r in g if r["et"] < 0.010)}')
