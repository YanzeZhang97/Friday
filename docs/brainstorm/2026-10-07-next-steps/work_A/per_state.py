import json, sys, collections
base='/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot'
for scene in ('scene1','scene2'):
    p=f'{base}/agent_{scene}_B2/plans.eval.jsonl'
    rows=[json.loads(l) for l in open(p)]
    keys=set(rows[0].keys())
    states=collections.defaultdict(dict)
    for r in rows:
        states[(r['layout_id'],r.get('k'))][r['plan']]=bool(r['success'])
    n=len(states)
    direct=sum(1 for s in states.values() if s.get('direct'))
    oracle=sum(1 for s in states.values() if any(s.values()))
    per_plan=sum(1 for r in rows if r['success'])/len(rows)
    # states where direct fails but some prep succeeds
    rescued=sum(1 for s in states.values() if not s.get('direct') and (s.get('prep_o1') or s.get('prep_o2')))
    only1=sum(1 for s in states.values() if not s.get('direct') and bool(s.get('prep_o1'))!=bool(s.get('prep_o2')))
    print(scene, 'episodes',len(rows),'states',n, 'plans/state',sorted(collections.Counter(len(s) for s in states.values()).items()))
    print('  per-plan success',round(per_plan,3),'| per-state direct',round(direct/n,3),'| oracle any-of-3',round(oracle/n,3),'| direct-fail&prep-rescue',rescued,'| of which exactly one prep works',only1)
    print('  fields:',sorted(k for k in keys if k in ('layout_id','k','plan','success','band','clearance','failure_stage','time_s','success_agent')))
