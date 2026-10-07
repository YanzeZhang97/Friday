"""D role: paired differences on the direct branch only (the plain task 'put X in the basket'), cluster bootstrap by parent layout
(1000 resamples, seed 0, as agent_stats). Evaluation-only success. Exploratory, not a pre-declared comparison."""
import collections, sys, random
sys.path.insert(0, '/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D')
from xtab import run
def direct(scene, arm):
    return {(r['layout'], r['k']): (r['parent'], float(r['success'])) for r in run(scene, arm) if r['plan'] == 'direct'}
for scene in ['scene1', 'scene2']:
    D = {a: direct(scene, a) for a in ['B0', 'B1', 'B2']}
    for a, b in [('B2', 'B1'), ('B2', 'B0'), ('B1', 'B0')]:
        by = collections.defaultdict(list)
        for k, (par, s) in D[a].items():
            by[par].append(s - D[b][k][1])
        pars = sorted(by); rng = random.Random(0)
        est = sum(sum(v) for v in by.values()) / sum(len(v) for v in by.values())
        bs = []
        for _ in range(1000):
            smp = [rng.choice(pars) for _ in pars]
            bs.append(sum(sum(by[p]) for p in smp) / sum(len(by[p]) for p in smp))
        bs.sort()
        print(f'{scene} direct-only {a}-{b}: {est:+.3f} [{bs[24]:+.3f}, {bs[974]:+.3f}] ({sum(len(v) for v in by.values())} states, {len(pars)} parents)')
