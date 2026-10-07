"""Round 2, D (T's question 2): 'gripper closed on nothing -> refute the leader' events, v1 vs v1.1 (v1.1 runs are in progress: scene 2 done,
scene 1 B2 partial -> reference only). Agent-visible detection (physical evidence closed_on_nothing, or an action result 'leader refuted');
the first executed attempt's leader landing (eval-only) tells whether the refuted leader was on the target's own body."""
import json, collections, os
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
def load(p):
    out = []
    for l in open(p):
        try:
            out.append(json.loads(l))
        except json.JSONDecodeError:      # a file still being written by the running chain may end in a partial line
            pass
    return out
for pfx in ['agent_', 'agent11_']:
    for scene in ['scene1', 'scene2']:
        d = ROOT + f'{pfx}{scene}_B2/'
        if not os.path.exists(d + 'steps.eval.jsonl'):
            continue
        SE = {s['call_id']: s for s in load(d + 'steps.eval.jsonl')}
        SA = [s for s in load(d + 'steps.jsonl') if s['call_id'] in SE]
        n_states = len({(s['layout_id'], s['k']) for s in SA})
        ev = collections.Counter()
        for st in SA:
            v = st.get('verdict') or {}
            ph = next((e['payload'] for e in v.get('evidence', []) if e['kind'] == 'physical'), {})
            refuted = any(isinstance(a.get('result'), dict) and a['result'].get('retry') == 'leader refuted' for a in st['actions'])
            if ph.get('closed_on_nothing') or refuted:
                e = SE[st['call_id']]
                first = e['attempts'][0] if e['attempts'] else None
                right = (first['leader_landing'] == st['target']) if first else None
                ev[('refuted' if refuted else 'not refuted', 'leader on target' if right else 'leader elsewhere', st['outcome_agent'])] += 1
        tot = sum(ev.values())
        print(f'{pfx}{scene}_B2: states {n_states}; closed-on-nothing steps {tot} ({tot/max(n_states,1):.3f} per state)')
        for k, v in sorted(ev.items()):
            print('    ', k, v)
