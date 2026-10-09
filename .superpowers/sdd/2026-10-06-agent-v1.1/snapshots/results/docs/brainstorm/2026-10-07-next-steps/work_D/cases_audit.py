"""D role, check 4: can the agent-visible case library support failure-mode accounting?
Reads store/cases.jsonl (agent-visible) and, for evaluation only, joins steps.eval.jsonl to see what the agent could and could not tell apart."""
import json, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
for scene in ['scene1', 'scene2']:
    C = [json.loads(l) for l in open(ROOT + f'agent_{scene}_B2/store/cases.jsonl')]
    SE = {s['call_id']: s for s in map(json.loads, open(ROOT + f'agent_{scene}_B2/steps.eval.jsonl'))}
    SA = [json.loads(l) for l in open(ROOT + f'agent_{scene}_B2/steps.jsonl')]
    print(f'===== {scene}: cases {len(C)} (steps {len(SA)}, non-success steps {sum(1 for s in SA if s["outcome_agent"] != "success")})')
    print(' outcome:', dict(collections.Counter(c['outcome'] for c in C)))
    print(' verdict.reason:', dict(collections.Counter((c['verdict'] or {}).get('reason') for c in C).most_common(12)))
    def phys(c):
        v = c['verdict'] or {}
        for e in v.get('evidence', []):
            if e['kind'] == 'physical':
                return e['payload']
        return None
    print(' physical evidence present:', sum(1 for c in C if phys(c) is not None), 'of', len(C))
    print(' agent-visible failure_stage:', dict(collections.Counter((phys(c) or {}).get('failure_stage') for c in C)))
    print(' closed_on_nothing true:', sum(1 for c in C if (phys(c) or {}).get('closed_on_nothing')))
    print(' refuted non-empty:', sum(1 for c in C if c['belief'].get('refuted')), '; human answer present:', sum(1 for c in C if c['belief'].get('human')))
    # join to eval: does the agent-visible information separate identity errors from physical ones?
    j = collections.Counter()
    for c in C:
        e = SE.get(c['call_id'])
        if e is None:
            j['no eval row'] += 1; continue
        truth = 'wrong_target' if e['acted_on_wrong'] else ('right_target' if e['attempts'] else 'no_act')
        j[(c['outcome'], (phys(c) or {}).get('failure_stage'), bool((phys(c) or {}).get('closed_on_nothing')), truth)] += 1
    print(' (agent outcome, agent-visible stage, closed_on_nothing, TRUTH identity) [eval-only join]:')
    for k, v in sorted(j.items(), key=lambda kv: -kv[1]):
        print('   ', k, v)
    # which fields are present in the case actions' result for Act
    rk = collections.Counter()
    for c in C:
        for a in c['actions']:
            if a['routine'] in ('Act', 'ActRaised'):
                for k in (a.get('result') or {}):
                    rk[k] += 1
    print(' Act result keys in cases:', dict(rk))
    # is the planner's reason (collision / IK / which obstacle) visible anywhere agent-side?
    hit = 0
    for s in SA:
        if 'cartesian_collision' in json.dumps(s) or 'ik_fail' in json.dumps(s).lower():
            hit += 1
    print(' agent-visible step records mentioning the planner reason (cartesian_collision / ik):', hit)
    CE = [json.loads(l) for l in open(ROOT + f'agent_{scene}_B2/calls.eval.jsonl')]
    det = collections.Counter()
    for r in CE:
        if r['failure_stage'] == 'grasp_plan':
            st = r['stages'][0]['detail'] if r['stages'] else ''
            kinds = sorted(set(x.split(':')[1].split('@')[0] if ':' in x else x for x in st.split(';')))
            det[tuple(kinds)] += 1
    print(' eval-only calls.eval grasp_plan detail kinds:', dict(det))
