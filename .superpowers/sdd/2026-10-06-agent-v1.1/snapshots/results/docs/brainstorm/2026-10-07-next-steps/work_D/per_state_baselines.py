"""D role: per-state (agent-chosen plan) view of the existing runs. Direct-only success and the oracle 'any branch' bound per arm (v1).
This is what a per-state protocol would report for the existing arms without new runs."""
import collections, sys
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
for scene in ['scene1', 'scene2']:
    for arm in ['B0', 'B1', 'B2']:
        rows = run(scene, arm)
        st = collections.defaultdict(dict)
        for r in rows:
            st[(r['layout'], r['k'])][r['plan']] = r
        n = len(st)
        d = sum(v['direct']['success'] for v in st.values()) / n
        a = sum(any(x['success'] for x in v.values()) for v in st.values()) / n
        m = sum(x['success'] for v in st.values() for x in v.values()) / (3 * n)
        print(f'{scene} {arm}: states {n}  per-plan {m:.3f}  direct-only {d:.3f}  any-branch {a:.3f}')
