"""Round 2, D: a computed (non-learning) choice of the neighbour under the one-preparation scope: for a box target, the neighbour most aligned
with the box's closing axis (finger sweep); for a can target, the nearest. Agent-visible trigger (direct's last step failed at grasp_plan).
Geometry from the truth layout (upper bound of a belief-based rule; eval-only)."""
import json, math, collections, sys
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
def load(p): return [json.loads(l) for l in open(p)]
for scene, lay, box in [('scene1', 'transfer_v2', {'cream_cheese_1'}), ('scene2', 'transfer_scene2', {'cream_cheese_1', 'butter_1'})]:
    L = {l['layout_id']: l for l in json.load(open(ROOT + lay + '/layouts.json'))}
    SE = load(ROOT + f'agent_{scene}_B2/steps.eval.jsonl')
    last = {}
    for s in sorted(SE, key=lambda s: s['call_index']):
        if s['plan'] == 'direct':
            last[(s['layout_id'], s['k'])] = s['failure_stage']
    st = collections.defaultdict(dict)
    for r in run(scene):
        st[(r['layout'], r['k'])][r['plan']] = r
    c = collections.Counter()
    for (lid, k), v in st.items():
        l = L[lid]; tgt = l['target']; tx, ty, tyaw = l['poses'][tgt]
        nb = {'prep_o1': l['neighbors'][0], 'prep_o2': l['neighbors'][1]}
        dist = {pl: math.dist((tx, ty), l['poses'][n][:2]) for pl, n in nb.items()}
        nearest = min(dist, key=dist.get)
        if tgt in box:
            cx, cy = -math.sin(tyaw), math.cos(tyaw)
            def cosv(n):
                ux, uy = l['poses'][n][0] - tx, l['poses'][n][1] - ty; d = math.hypot(ux, uy)
                return abs(ux * cx + uy * cy) / d
            axis = max(nb, key=lambda pl: cosv(nb[pl]))
        else:
            axis = nearest
        ok = v['direct']['success']; trig = (not ok) and last.get((lid, k)) == 'grasp_plan'
        c['n'] += 1; c['direct'] += ok
        c['nearest'] += ok or (trig and v[nearest]['success'])
        c['axis'] += ok or (trig and v[axis]['success'])
        c['right'] += ok or (trig and (v['prep_o1']['success'] or v['prep_o2']['success']))
    n = c['n']
    print(f"{scene}: direct {c['direct']/n:.3f}  nearest {c['nearest']/n:.3f}  closing-axis rule {c['axis']/n:.3f}  right neighbour (one Clear) {c['right']/n:.3f}")
