"""D role, check 3d: cross-scene invariance of 'body capability' entries (agent-visible outcomes only).
(a) v1 Act.success cells (clearance_bin x shape_bin) per scene; (b) P(success | act not refused by the belief-world planner).
Approximation: a step with two executed attempts shares one final verdict for the refusal flag."""
import json, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
cells = {}
for sc in ['scene1', 'scene2']:
    c = collections.Counter(); s = collections.Counter(); nr = collections.Counter(); ns = collections.Counter()
    for st in map(json.loads, open(ROOT + f'agent_{sc}_B2/steps.jsonl')):
        v = st.get('verdict') or {}
        ph = next((e['payload'] for e in v.get('evidence', []) if e['kind'] == 'physical'), {})
        for u in st['updates']:
            if u['routine'] != 'Act.success':
                continue
            k = u['key'].split('|')[1]; c[k] += 1; s[k] += int(u['success'])
            refused = (not u['success']) and ph.get('failure_stage') == 'grasp_plan'
            role = 'neighbour' if (st['plan'] != 'direct' and st['call_index'] == 0) else 'target'
            if not refused:
                nr[role] += 1; ns[role] += int(u['success'])
    cells[sc] = (c, s)
    print(sc, 'P(success | act not refused by the planner):', {r: f'{ns[r]}/{nr[r]}={ns[r]/nr[r]:.3f}' for r in nr})
c1, s1 = cells['scene1']; c2, s2 = cells['scene2']
print('Act.success cell realised rate, scene1 vs scene2 (cells with n>=20 in both):')
for k in sorted(set(c1) & set(c2)):
    if c1[k] >= 20 and c2[k] >= 20:
        print(f'  {k:36s} scene1 {s1[k]}/{c1[k]}={s1[k]/c1[k]:.2f}   scene2 {s2[k]}/{c2[k]}={s2[k]/c2[k]:.2f}')
