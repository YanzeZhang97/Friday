"""D role, check 1e: reliability of the agent's own belief-world planning verdict (direct episodes, scene 1, B2 v1),
against the truth-geometry run of the same episode (transfer_v2, executor M-v2) and against the realised outcome. Evaluation only."""
import json, collections, sys
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run, load, ROOT
T = {(p['layout_id'], p['k'], p['plan']): p for p in load(ROOT + 'transfer_v2/plans.jsonl')}
rows = [r for r in run('scene1', 'B2') if r['plan'] == 'direct']
c = collections.Counter()
for r in rows:
    gp = r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'target')
    t = T[(r['layout'], r['k'], 'direct')]['success']
    c[('planner_no' if gp else 'planner_yes_or_other', 'truth_ok' if t else 'truth_no', r['cls'])] += 1
for k, v in sorted(c.items()):
    print(k, v)
no = [r for r in rows if r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'target')]
fi = sum(1 for r in no if T[(r['layout'], r['k'], 'direct')]['success'])
print(f'belief planner says no (grasp_plan on target): {len(no)}; truth-geometry direct would succeed: {fi} ({fi/len(no):.2f})')
yes = [r for r in rows if not (r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'target'))]
print('not a planning refusal:', len(yes), dict(collections.Counter(r['cls'] for r in yes)))
