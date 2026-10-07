"""Round 2, D (N's question 1): re-check F-A with two trigger definitions for the reactive rule.
 trigger_eval  : direct failed physically at grasp planning on the right target (my round-1 definition; uses the eval-only identity)
 trigger_agent : the direct episode's last step failed at the zero-motion grasp_plan stage (agent-visible; what a policy can use)
Nearest neighbour by truth layout poses (an upper bound of the agent's belief-based choice, as N noted)."""
import json, math, collections, sys
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
def load(p): return [json.loads(l) for l in open(p)]
for scene, lay in [('scene1', 'transfer_v2'), ('scene2', 'transfer_scene2')]:
    L = {l['layout_id']: l for l in json.load(open(ROOT + lay + '/layouts.json'))}
    SE = load(ROOT + f'agent_{scene}_B2/steps.eval.jsonl')
    last_stage = {}
    for s in sorted(SE, key=lambda s: s['call_index']):
        if s['plan'] == 'direct':
            last_stage[(s['layout_id'], s['k'])] = s['failure_stage']
    st = collections.defaultdict(dict)
    for r in run(scene):
        st[(r['layout'], r['k'])][r['plan']] = r
    for trig_name in ['trigger_eval', 'trigger_agent']:
        res = collections.defaultdict(lambda: collections.Counter())
        for (lid, k), v in st.items():
            b = v['direct']['band']
            l = L[lid]; t = l['poses'][l['target']]
            d = {pl: math.dist(t[:2], l['poses'][n][:2]) for pl, n in (('prep_o1', l['neighbors'][0]), ('prep_o2', l['neighbors'][1]))}
            first = min(d, key=d.get); second = 'prep_o2' if first == 'prep_o1' else 'prep_o1'
            ok_d = v['direct']['success']
            if trig_name == 'trigger_eval':
                trig = (not ok_d) and v['direct']['cls'] == 'physical' and v['direct']['det'] == ('grasp_plan', 'target')
            else:
                trig = (not ok_d) and last_stage.get((lid, k)) == 'grasp_plan'
            for bb in (b, 'all'):
                c = res[bb]; c['n'] += 1
                c['direct'] += ok_d
                c['nearest'] += ok_d or (trig and v[first]['success'])
                c['right'] += ok_d or (trig and (v[first]['success'] or v[second]['success']))
                c['oracle'] += any(x['success'] for x in v.values())
        for bb in ['all', 'blocked']:
            c = res[bb]; n = c['n']
            print(f"{scene} {trig_name:13s} {bb:7s} n {n:3d}: direct {c['direct']/n:.3f}  nearest {c['nearest']/n:.3f}  right neighbour {c['right']/n:.3f}  oracle {c['oracle']/n:.3f}")
