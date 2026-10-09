"""D role, check 1c: band x plan breakdown of B2 (scene 1) against truth-geometry outcomes of the same episode,
and what makes a forced preparation fail when direct would have worked (the 'harm' of Clear)."""
import json, collections, sys
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run, load, ROOT
BANDS = ['blocked', 'tight', 'near', 'free']
T = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + 'transfer_v2/plans.jsonl')}
rows = run('scene1', 'B2')
def lab(r):
    return r['cls'] if r['cls'] != 'physical' else 'phys:' + r['det'][0] + '@' + r['det'][1]
print('B2 scene 1, per band x plan: truth-success x B2 class')
for b in BANDS:
    for pl in ['direct', 'prep_o1', 'prep_o2']:
        rr = [r for r in rows if r['band'] == b and r['plan'] == pl]
        c = collections.Counter((T[(r['layout'], r['k'], r['plan'])]['success'], lab(r)) for r in rr)
        tt = sum(T[(r['layout'], r['k'], r['plan'])]['success'] for r in rr)
        print(f'  {b:8s} {pl:8s} n={len(rr):3d} truth_succ={tt:3d} B2_succ={sum(r["success"] for r in rr):3d} ::', ', '.join(f'{("T" if k[0] else "F")}/{k[1]}={v}' for k, v in sorted(c.items(), key=lambda kv: -kv[1])))
# net decomposition of B2 failures by band: failures that truth-geometry would also have (forced-branch / protocol) vs excess
print('\nB2 failures by band: truth also fails (same episode) vs truth succeeds')
for b in BANDS:
    rr = [r for r in rows if r['band'] == b and not r['success']]
    both = sum(1 for r in rr if not T[(r['layout'], r['k'], r['plan'])]['success'])
    print(f'  {b:8s} B2 failures {len(rr):3d}: truth also fails {both:3d}, truth succeeds {len(rr)-both:3d}; B2 succ where truth fails {sum(1 for r in rows if r["band"]==b and r["success"] and not T[(r["layout"], r["k"], r["plan"])]["success"])}')
allf = [r for r in rows if not r['success']]
both = sum(1 for r in allf if not T[(r['layout'], r['k'], r['plan'])]['success'])
print(f'  all      B2 failures {len(allf)}: truth also fails {both}, truth succeeds {len(allf)-both}')
# harm: states where B2 direct succeeded but forced prep failed -> what failed
st = collections.defaultdict(dict)
for r in rows:
    st[(r['layout'], r['k'])][r['plan']] = r
harm = collections.Counter()
for v in st.values():
    if v['direct']['success']:
        for pl in ['prep_o1', 'prep_o2']:
            if not v[pl]['success']:
                harm[(v[pl]['band'], lab(v[pl]), T[(v[pl]['layout'], v[pl]['k'], pl)]['success'])] += 1
print('\nB2: direct succeeded but forced prep failed -> (band, B2 class, truth success of that prep episode)')
for k, val in sorted(harm.items(), key=lambda kv: -kv[1]):
    print('  ', k, val)
print('  total', sum(harm.values()))
