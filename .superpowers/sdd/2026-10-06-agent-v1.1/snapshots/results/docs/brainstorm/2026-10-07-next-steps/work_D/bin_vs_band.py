"""D role, check 3c: agent clearance_bin (belief, agent-visible) vs the layout's true band (eval-only), direct-plan acts of B2 (v1)."""
import json, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
for sc in ['scene1', 'scene2']:
    SA = [json.loads(l) for l in open(ROOT + f'agent_{sc}_B2/steps.jsonl')]
    SE = {s['call_id']: s for s in map(json.loads, open(ROOT + f'agent_{sc}_B2/steps.eval.jsonl'))}
    m = collections.Counter(); ok = collections.Counter()
    for s in SA:
        if s['plan'] != 'direct' or not s['acted']:
            continue
        b = SE[s['call_id']]['band']; cb = s['clearance_bin']
        m[(b, cb)] += 1; ok[(b, cb)] += int(s['outcome_agent'] == 'success')
    print('=====', sc, 'direct acts: rows = true band, cols = agent clearance_bin; n (agent-success rate)')
    cols = ['blocked', 'tight', 'near', 'free']
    print('         ' + ' '.join(f'{c:>13s}' for c in cols))
    for b in cols:
        print(f'{b:8s} ' + ' '.join(f"{m[(b, c)]:4d} ({(ok[(b, c)] / m[(b, c)] if m[(b, c)] else 0):.2f})  " for c in cols))
    print('exact agreement', sum(m[(b, b)] for b in cols), '/', sum(m.values()))
