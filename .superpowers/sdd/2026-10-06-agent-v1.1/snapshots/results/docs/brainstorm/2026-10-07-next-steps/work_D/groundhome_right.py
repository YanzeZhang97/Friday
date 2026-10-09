"""D role, side check: is GroundHome.right's prior (0.30 contested/unverified, 0.94 confirmed) right in the loop? Eval-only join on home_leader_landing."""
import json, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
for sc in ['scene1', 'scene2']:
    SA = [json.loads(l) for l in open(ROOT + f'agent_{sc}_B2/steps.jsonl')]
    SE = {s['call_id']: s for s in map(json.loads, open(ROOT + f'agent_{sc}_B2/steps.eval.jsonl'))}
    c = collections.Counter(); r = collections.Counter(); n = 0; right = 0
    for s in SA:
        ok = SE[s['call_id']]['home_leader_landing'] == s['target']
        c[s['status_home']] += 1; r[s['status_home']] += int(ok)
        asked = [a for a in s['actions'] if a['routine'] == 'AskUser' and (a.get('params') or {}).get('kind') == 'which' and not (a.get('result') or {}).get('skipped')]
        if asked:
            n += 1; right += int(ok)
    print(sc, 'home leader right by status:', {k: f'{r[k]}/{c[k]}={r[k]/c[k]:.2f}' for k in c})
    print(sc, f'steps with a which-question: {n}; home leader already right: {right} ({right/n:.2f})')
