"""Round 2, D (T's question): in scene 1 B2, the states where the two preparation branches end differently and 'nearest neighbour first'
picks the failing one. Do they share a geometric feature, and would a computed nominal edit have named the right neighbour?
Nearest by the agent's belief (geometry.center of the call-0 steps, as T did) and by the truth layout; features from the truth layout and
H1's truth-geometry rollouts of the nominal edit (transfer_v2/rollouts.jsonl R[plan].nominal_target.grasp_ok) -- evaluation-only diagnostics."""
import json, math, collections, sys
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
def load(p): return [json.loads(l) for l in open(p)]
L = {l['layout_id']: l for l in json.load(open(ROOT + 'transfer_v2/layouts.json'))}
RO = {(r['layout_id'], r['k']): r['R'] for r in load(ROOT + 'transfer_v2/rollouts.jsonl')}
SA = load(ROOT + 'agent_scene1_B2/steps.jsonl')
geo = {}
for s in SA:
    if s['call_index'] == 0 and s.get('geometry') and s['geometry'].get('center'):
        geo[(s['layout_id'], s['k'], s['plan'])] = s['geometry']['center'][:2]
st = collections.defaultdict(dict)
for r in run('scene1'):
    st[(r['layout'], r['k'])][r['plan']] = r
rows = []
for (lid, k), v in st.items():
    a, b = v['prep_o1']['success'], v['prep_o2']['success']
    if a == b:
        continue
    good = 'prep_o1' if a else 'prep_o2'
    l = L[lid]; tgt = l['target']; n1, n2 = l['neighbors']; P = l['poses']
    tx, ty, tyaw = P[tgt]
    d = {pl: math.dist((tx, ty), P[n][:2]) for pl, n in (('prep_o1', n1), ('prep_o2', n2))}
    near_truth = min(d, key=d.get)
    bt = geo.get((lid, k, 'direct')); b1 = geo.get((lid, k, 'prep_o1')); b2 = geo.get((lid, k, 'prep_o2'))
    near_belief = None if None in (bt, b1, b2) else ('prep_o1' if math.dist(bt, b1) <= math.dist(bt, b2) else 'prep_o2')
    # angle of each neighbour to the box's closing axis (local y); cans have four closing angles -> report None
    def axis_cos(n):
        if tgt != 'cream_cheese_1':
            return None
        ux, uy = P[n][0] - tx, P[n][1] - ty; dn = math.hypot(ux, uy)
        cx, cy = -math.sin(tyaw), math.cos(tyaw)
        return abs(ux * cx + uy * cy) / dn
    nom = {pl: RO[(lid, k)][pl]['nominal_target']['grasp_ok'] for pl in ('prep_o1', 'prep_o2')}
    nom_pick = None if nom['prep_o1'] == nom['prep_o2'] else ('prep_o1' if nom['prep_o1'] else 'prep_o2')
    rows.append(dict(lid=lid, k=k, good=good, near_truth=near_truth, near_belief=near_belief, ratio=min(d.values()) / max(d.values()),
                     band=v['direct']['band'], role=l['role_set'], tgt=tgt, cos_good=axis_cos(n1 if good == 'prep_o1' else n2),
                     cos_bad=axis_cos(n2 if good == 'prep_o1' else n1), nom_pick=nom_pick, direct_ok=v['direct']['success'],
                     bad_cls=(v['prep_o2'] if good == 'prep_o1' else v['prep_o1'])['cls'], bad_det=(v['prep_o2'] if good == 'prep_o1' else v['prep_o1'])['det']))
def med(x):
    x = sorted(x); n = len(x)
    return float('nan') if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))
print(f'states where the two prep branches differ: {len(rows)}')
for basis in ['near_belief', 'near_truth']:
    ok = [r for r in rows if r[basis] == r['good']]; bad = [r for r in rows if r[basis] is not None and r[basis] != r['good']]
    print(f'  nearest by {basis}: right {len(ok)}, wrong {len(bad)}, undefined {sum(1 for r in rows if r[basis] is None)}')
bad = [r for r in rows if r['near_belief'] is not None and r['near_belief'] != r['good']]
ok = [r for r in rows if r['near_belief'] == r['good']]
for name, g in [('nearest WRONG', bad), ('nearest right', ok)]:
    print(f'  {name}: n {len(g)}; distance ratio near/far median {med([r["ratio"] for r in g]):.2f}; box targets {sum(1 for r in g if r["tgt"]=="cream_cheese_1")}; '
          f'|cos| to closing axis, helpful vs other neighbour (box): {med([r["cos_good"] for r in g if r["cos_good"] is not None]):.2f} vs {med([r["cos_bad"] for r in g if r["cos_bad"] is not None]):.2f}; '
          f'truth nominal-edit rollout names the helpful neighbour {sum(1 for r in g if r["nom_pick"]==r["good"])}, the other {sum(1 for r in g if r["nom_pick"] and r["nom_pick"]!=r["good"])}, ties {sum(1 for r in g if r["nom_pick"] is None)}; '
          f'bands {dict(collections.Counter(r["band"] for r in g))}; direct ok {sum(r["direct_ok"] for r in g)}')
print('  the wrong picks, one line each (layout k, band, role, ratio, |cos| helpful/other, nominal pick ok?, direct ok, how the nearest prep failed):')
for r in bad:
    cg = '-' if r['cos_good'] is None else f"{r['cos_good']:.2f}"; cb = '-' if r['cos_bad'] is None else f"{r['cos_bad']:.2f}"
    print(f"    {r['lid']} k{r['k']} {r['band']:7s} {r['role']:8s} ratio {r['ratio']:.2f} cos {cg}/{cb} nominal {'right' if r['nom_pick']==r['good'] else ('tie' if r['nom_pick'] is None else 'WRONG')} "
          f"direct_ok {r['direct_ok']} nearest-prep failed as {r['bad_cls']} {r['bad_det']}")

print('\n--- restricted to the reactive case (T\'s 82): direct failed at zero-motion grasp planning on the target, and the prep branches differ')
gp_states = {(r['layout'], r['k']) for r in run('scene1') if r['plan'] == 'direct' and r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'target')}
rr = [r for r in rows if (r['lid'], r['k']) in gp_states]
for basis in ['near_belief', 'near_truth']:
    ok = [r for r in rr if r[basis] == r['good']]; bad = [r for r in rr if r[basis] is not None and r[basis] != r['good']]
    print(f'  nearest by {basis}: n {len(rr)}, right {len(ok)}, wrong {len(bad)}, undefined {sum(1 for r in rr if r[basis] is None)}')
bad = [r for r in rr if r['near_belief'] is not None and r['near_belief'] != r['good']]
ok = [r for r in rr if r['near_belief'] == r['good']]
for name, g in [('nearest WRONG', bad), ('nearest right', ok)]:
    box = [r for r in g if r['cos_good'] is not None]
    print(f'  {name}: n {len(g)}; ratio near/far median {med([r["ratio"] for r in g]):.2f}; box targets {len(box)}; helpful neighbour more aligned with the closing axis than the other: '
          f'{sum(1 for r in box if r["cos_good"] > r["cos_bad"])}/{len(box)} (median |cos| {med([r["cos_good"] for r in box]):.2f} vs {med([r["cos_bad"] for r in box]):.2f}); '
          f'truth nominal edit: names helpful {sum(1 for r in g if r["nom_pick"]==r["good"])}, other {sum(1 for r in g if r["nom_pick"] and r["nom_pick"]!=r["good"])}, tie {sum(1 for r in g if r["nom_pick"] is None)}; '
          f'how the nearest prep failed: {dict(collections.Counter(r["bad_cls"] if r["bad_cls"]!="physical" else r["bad_det"][0]+"@"+r["bad_det"][1] for r in g))}' if name == 'nearest WRONG' else
          f'  {name}: n {len(g)}; ratio near/far median {med([r["ratio"] for r in g]):.2f}; box targets {len(box)}; helpful more aligned with closing axis: {sum(1 for r in box if r["cos_good"] > r["cos_bad"])}/{len(box)}; '
          f'truth nominal edit names helpful {sum(1 for r in g if r["nom_pick"]==r["good"])}, other {sum(1 for r in g if r["nom_pick"] and r["nom_pick"]!=r["good"])}, tie {sum(1 for r in g if r["nom_pick"] is None)}')
# a computed rule: 'the neighbour more aligned with the box closing axis' vs 'nearest', on box targets in the reactive case
box = [r for r in rr if r['cos_good'] is not None]
print(f'  rule "most aligned with the closing axis" on box targets: right {sum(1 for r in box if r["cos_good"] > r["cos_bad"])}/{len(box)}; nearest (belief): right {sum(1 for r in box if r["near_belief"]==r["good"])}/{len(box)}')
