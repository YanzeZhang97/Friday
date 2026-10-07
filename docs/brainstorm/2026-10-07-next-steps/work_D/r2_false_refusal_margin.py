"""Round 2, D: are the 27 false refusals the near-margin states that a ~10 mm neighbour offset can flip? Truth-geometry finger clearance of the
best direct grasp candidate (H1 features.jsonl, initial_direct, phi_cheap.best_clr; evaluation-only) by verdict x truth group, scene 1 B2."""
import json, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
def load(p): return [json.loads(l) for l in open(p)]
F = {(f['layout_id'], f['k']): f['phi_cheap'] for f in load(ROOT + 'transfer_v2/features.jsonl') if f['kind'] == 'initial_direct'}
T = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + 'transfer_v2/plans.jsonl')}
def med(x):
    x = sorted(x); n = len(x)
    return float('nan') if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))
g = collections.defaultdict(list)
for s in load(ROOT + 'agent_scene1_B2/steps.jsonl'):
    if s['plan'] != 'direct' or s['call_index'] != 0:
        continue
    ex = [a for a in s['actions'] if a['routine'] in ('Act', 'ActRaised') and isinstance(a.get('result'), dict) and a['result'].get('acted')]
    if not ex:
        continue
    gok = ex[0]['result'].get('grasp_ok_leaders'); truth = T[(s['layout_id'], s['k'], 'direct')]['success']
    g[(gok, truth)].append(F[(s['layout_id'], s['k'])]['best_hand_clr'])
for (gok, truth), name in [((False, True), 'false refusal'), ((False, False), 'true refusal'), ((True, False), 'false accept'), ((True, True), 'true accept')]:
    v = g[(gok, truth)]
    print(f'{name:14s} n {len(v):3d}: truth best_hand_clr median {1000*med(v):+6.1f} mm; share in [0, 12) mm: {sum(1 for x in v if 0 <= x < 0.012)}/{len(v)}; share < 0: {sum(1 for x in v if x < 0)}/{len(v)}')
