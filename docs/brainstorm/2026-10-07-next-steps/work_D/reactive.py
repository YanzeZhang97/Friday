"""D role, check 1d: how much of the 'Clear' headroom does a NON-learning reactive policy capture?
From B2's realised branch outcomes (forced branches, evaluation-only success), per state:
  direct      : run direct only
  R1 nearest  : run direct; if it failed at grasp planning on the target (zero motion, free to detect), run the prep of the nearer neighbour (nominal layout poses)
  R2 fallback : R1; if that prep failed at a planning stage (grasp/transport planning of neighbour or target), also count the other prep (approximation:
                the data has no 'both relocated' branch, and a failed transport-plan leaves the neighbour in hand)
  oracle      : any of the three branches succeeded
Policies only use agent-visible signals (the planner's failure stage); success is the simulator's (evaluation only)."""
import json, collections, sys, math
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
import xtab
from xtab import run, ROOT
xtab.PFX = sys.argv[1] if len(sys.argv) > 1 else 'agent_'   # e.g. agent11_ for the v1.1 re-run (in progress: reference only)
SCENES = sys.argv[2].split(',') if len(sys.argv) > 2 else ['scene1', 'scene2']
BANDS = ['blocked', 'tight', 'near', 'free']
for scene, lay in [(sc, {'scene1': 'transfer_v2', 'scene2': 'transfer_scene2'}[sc]) for sc in SCENES]:
    L = {l['layout_id']: l for l in json.load(open(ROOT + lay + '/layouts.json'))}
    rows = run(scene)
    st = collections.defaultdict(dict)
    for r in rows:
        st[(r['layout'], r['k'])][r['plan']] = r
    def nearer(lid):
        l = L[lid]; t = l['poses'][l['target']]; n1, n2 = l['neighbors']
        d = lambda n: math.hypot(l['poses'][n][0] - t[0], l['poses'][n][1] - t[1])
        return ('prep_o1', 'prep_o2') if d(n1) <= d(n2) else ('prep_o2', 'prep_o1')
    def planning_fail(r):
        return r['cls'] == 'physical' and r['det'][0] in ('grasp_plan', 'transport_plan')
    print(f'===== {xtab.PFX}{scene}_B2, per state')
    for b in BANDS + ['all']:
        ss = [(k, v) for k, v in st.items() if b == 'all' or v['direct']['band'] == b]
        n = len(ss); c = collections.Counter(); extra_clears = 0
        for (lid, k), v in ss:
            d = v['direct']['success']
            first, second = nearer(lid)
            trig = (not d) and v['direct']['cls'] == 'physical' and v['direct']['det'] == ('grasp_plan', 'target')
            r1 = d or (trig and v[first]['success'])
            r2 = r1 or (trig and planning_fail(v[first]) and v[second]['success'])
            c['direct'] += d; c['R1'] += r1; c['R2'] += r2; c['oracle'] += any(x['success'] for x in v.values())
            extra_clears += trig
        print(f"  {b:8s} states {n:3d}: direct {c['direct']/n:.3f}  R1 {c['R1']/n:.3f}  R2 {c['R2']/n:.3f}  oracle {c['oracle']/n:.3f}   (clears triggered {extra_clears})")
