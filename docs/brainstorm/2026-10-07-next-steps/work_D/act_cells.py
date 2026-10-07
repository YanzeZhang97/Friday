"""D role, check 3b: what the Act.success cells mix. Agent-visible split (role of the call in the plan: direct target / neighbour relocation /
target after relocation; and whether the failure was a zero-motion grasp-planning verdict) and, eval-only, the true band of the layout."""
import json, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
for scene in ['scene1', 'scene2']:
    SA = [json.loads(l) for l in open(ROOT + f'agent_{scene}_B2/steps.jsonl')]
    SE = {s['call_id']: s for s in map(json.loads, open(ROOT + f'agent_{scene}_B2/steps.eval.jsonl'))}
    agg = collections.defaultdict(lambda: collections.Counter())
    stage_of = collections.Counter()
    for s in SA:
        role = 'direct' if s['plan'] == 'direct' else ('neighbour' if s['call_index'] == 0 else 'target_after_prep')
        v = s.get('verdict') or {}
        ph = next((e['payload'] for e in v.get('evidence', []) if e['kind'] == 'physical'), {})
        for u in s['updates']:
            if u['routine'] != 'Act.success':
                continue
            cell = u['key'].split('|')[1]
            band = SE[s['call_id']]['band']
            agg[(cell, role)]['n'] += 1
            agg[(cell, role)]['succ'] += int(u['success'])
            agg[(cell, 'band=' + band)]['n'] += 1
            agg[(cell, 'band=' + band)]['succ'] += int(u['success'])
            if not u['success']:
                stage_of[ph.get('failure_stage') or ('closed_on_nothing' if ph.get('closed_on_nothing') else 'other')] += 1
    print(f'===== {scene}: Act.success failures by agent-visible stage: {dict(stage_of)}')
    cells = sorted({c for c, _ in agg})
    for c in cells:
        parts = []
        for r in ['direct', 'neighbour', 'target_after_prep', 'band=blocked', 'band=tight', 'band=near', 'band=free']:
            a = agg.get((c, r))
            if a and a['n']:
                parts.append(f"{r} {a['succ']}/{a['n']}={a['succ']/a['n']:.2f}")
        print(f'  {c:36s}', ' | '.join(parts))
