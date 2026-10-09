"""Round 2, D (T's question 1): how much does 'direct episode time + prep episode time' overstate the time of a composed reactive episode?
Scene 1 and 2 B2, the Clear-attributable states (direct failed at zero-motion grasp planning on the target, some prep branch succeeded).
Upper bound (T): direct episode time + time of the succeeding prep episode (nearest first if both succeed).
Lower bound: minus the prep episode's second call (the target) agent time, i.e. assume the target's identity work is not repeated.
Times are the agent records' time_s (agent charges + executor simulated seconds)."""
import json, collections, math, sys
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
def load(p): return [json.loads(l) for l in open(p)]
def med(x):
    x = sorted(x); n = len(x)
    return float('nan') if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))
for scene, lay in [('scene1', 'transfer_v2'), ('scene2', 'transfer_scene2')]:
    L = {l['layout_id']: l for l in json.load(open(ROOT + lay + '/layouts.json'))}
    PA = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + f'agent_{scene}_B2/plans.jsonl')}
    SA = load(ROOT + f'agent_{scene}_B2/steps.jsonl')
    CE = load(ROOT + f'agent_{scene}_B2/calls.eval.jsonl')
    sim = collections.defaultdict(float)
    for c in CE:
        sim[(c['layout_id'], c['k'], c['plan'], c['call_index'])] += c['sim_seconds']
    step = {(s['layout_id'], s['k'], s['plan'], s['call_index']): s for s in SA}
    st = collections.defaultdict(dict)
    for r in run(scene):
        st[(r['layout'], r['k'])][r['plan']] = r
    up, lo, dt, tq, prep_only, direct_ok_t = [], [], [], [], [], []
    for (lid, k), v in st.items():
        if v['direct']['success']:
            direct_ok_t.append(PA[(lid, k, 'direct')]['time_s'])
        if v['direct']['success'] or not (v['direct']['cls'] == 'physical' and v['direct']['det'] == ('grasp_plan', 'target')):
            continue
        goods = [pl for pl in ('prep_o1', 'prep_o2') if v[pl]['success']]
        if not goods:
            continue
        l = L[lid]; t = l['poses'][l['target']]
        dist = {pl: math.dist(t[:2], l['poses'][n][:2]) for pl, n in (('prep_o1', l['neighbors'][0]), ('prep_o2', l['neighbors'][1]))}
        pl = min(goods, key=lambda p: dist[p])
        d = PA[(lid, k, 'direct')]['time_s']; p = PA[(lid, k, pl)]['time_s']
        s1 = step.get((lid, k, pl, 1))
        target_agent = (s1['time_s'] - sim[(lid, k, pl, 1)]) if s1 else 0.0
        up.append(d + p); lo.append(d + p - target_agent); dt.append(d); tq.append(target_agent); prep_only.append(p)
    print(f'{scene}: Clear-attributable states {len(up)}; median direct (failed) episode {med(dt):.1f} s; median prep episode {med(prep_only):.1f} s; '
          f'median target-call agent time inside the prep episode {med(tq):.1f} s (share with > 25 s, i.e. a question: {sum(1 for x in tq if x > 25)}/{len(tq)})')
    print(f'   composed reactive episode: upper bound (T) median {med(up):.1f} s, mean {sum(up)/len(up):.1f} s; lower bound median {med(lo):.1f} s, mean {sum(lo)/len(lo):.1f} s;'
          f' for reference, successful direct episodes median {med(direct_ok_t):.1f} s')
