"""D role, check 1b: pair agent v1 episodes (perceived geometry) with H1's transfer_v2 episodes
(truth geometry, executor M-v2, deterministic) on the same (layout, k, plan). Scene 1 only
(no truth-geometry run with the agent's states exists for scene 2; x_priv is a corrector condition).
Question: are B2's grasp-planning failures true geometric infeasibility, or belief/perception-induced?
"""
import json, collections, sys
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run, load, ROOT
BANDS = ['blocked', 'tight', 'near', 'free']
T = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + 'transfer_v2/plans.jsonl')}
for arm in ['B0', 'B1', 'B2']:
    rows = run('scene1', arm)
    miss = [r for r in rows if (r['layout'], r['k'], r['plan']) not in T]
    clmis = sum(1 for r in rows if (r['layout'], r['k'], r['plan']) in T and abs(T[(r['layout'], r['k'], r['plan'])]['clearance'] - r['clearance']) > 1e-9)
    print(f'===== scene1 {arm}: pairs missing {len(miss)}, clearance mismatches {clmis}')
    # agreement table: truth success x agent success, per plan type
    for pl in ['direct', 'prep_o1', 'prep_o2']:
        c = collections.Counter((T[(r['layout'], r['k'], r['plan'])]['success'], r['success']) for r in rows if r['plan'] == pl)
        print(f'  {pl:8s} truth&agent: TT {c[(True,True)]} TF {c[(True,False)]} FT {c[(False,True)]} FF {c[(False,False)]}')
    # B2 grasp-plan failures on target: truth outcome of same episode
    gp = [r for r in rows if r['cls'] == 'physical' and r['det'] and r['det'][0] == 'grasp_plan']
    by = collections.Counter()
    for r in gp:
        t = T[(r['layout'], r['k'], r['plan'])]
        by[(r['det'][1], r['band'], t['success'], t['failure_stage'])] += 1
    print('  grasp_plan failures (which call, band, truth success, truth failure stage):')
    for k, v in sorted(by.items(), key=lambda kv: -kv[1]):
        print('    ', k, v)
    # per band: truth per-plan success vs agent
    for b in BANDS:
        rb = [r for r in rows if r['band'] == b]
        ts = sum(T[(r['layout'], r['k'], r['plan'])]['success'] for r in rb) / len(rb)
        a = sum(r['success'] for r in rb) / len(rb)
        print(f'  {b:8s} per-plan success truth(M-v2) {ts:.3f}  {arm} {a:.3f}')
    # per-state any-plan under truth
    if arm == 'B2':
        st = collections.defaultdict(dict)
        for (lid, k, pl), p in T.items():
            st[(lid, k)][pl] = p
        for b in BANDS + ['all']:
            ss = [v for v in st.values() if b == 'all' or v['direct']['band'] == b]
            print(f"  truth {b:8s} states {len(ss)} direct {sum(v['direct']['success'] for v in ss)/len(ss):.3f} any-plan {sum(any(x['success'] for x in v.values()) for v in ss)/len(ss):.3f} mean-over-plans {sum(x['success'] for v in ss for x in v.values())/(3*len(ss)):.3f}")
        # truth: direct ok but prep fails (harm of forced prep under truth geometry)
        h1 = sum(v['direct']['success'] and not v['prep_o1']['success'] for v in st.values())
        h2 = sum(v['direct']['success'] and not v['prep_o2']['success'] for v in st.values())
        print(f'  truth: direct ok but prep_o1 fails {h1}, prep_o2 fails {h2}')
        fsx = collections.Counter((pl, p['failure_stage'], p.get('failure_call')) for (lid, k, pl), p in T.items() if not p['success'])
        print('  truth failures (plan, stage, failing call):', dict(fsx))
