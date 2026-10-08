"""Questions per episode, agent time and agent-side success in the first vs last third of the chain order (k = 0 states),
by arm, from plans.jsonl (agent-visible fields only). python3 -I q_drift.py from the Friday repo root."""
import json
for sc in ('scene1', 'scene2'):
    for arm in ('B2', 'B2-frozen', 'B2-noproactive', 'B2-noask'):
        rows = [json.loads(l) for l in open(f'outputs/pilot/agent11_{sc}_{arm}/plans.jsonl')]
        rows = sorted((r for r in rows if r.get('k') == 0), key=lambda r: r['state_index'])
        t = len(rows) // 3
        agg = lambda rs: (round(sum(r['questions'] for r in rs) / len(rs), 3), round(sum(r['time_s'] for r in rs) / len(rs), 1),
                          round(sum(1 for r in rs if r['success_agent']) / len(rs), 3))
        print(f'{sc} {arm:15s} n={len(rows)} first third (q/ep, time_s, succ_agent)={agg(rows[:t])} last third={agg(rows[-t:])}')
