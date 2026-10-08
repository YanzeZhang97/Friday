"""Read-only: paired per-plan differences B2 vs each k=1 ablation arm in the v1.1 runs,
discordance rates, and the minimal detectable effect (MDE) at the current n and the n
needed for a 0.02 / 0.03 / 0.05 effect. Evaluation fields (success) are used only to
score; nothing is written under outputs/."""
import json, math, os, sys
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot'
ARMS = ['B2-frozen', 'B2-noproactive', 'B2-noobserve', 'B2-noverify', 'B2-fixed', 'B2-noask']

def load(scene, arm):
    d = {}
    with open(os.path.join(ROOT, f'agent11_{scene}_{arm}', 'plans.eval.jsonl')) as f:
        for line in f:
            r = json.loads(line)
            d[(r['layout_id'], r['k'], r['plan'])] = bool(r['success'])
    return d

def mde_from(disc_rate, n, z=1.96):
    # paired binary: diff = (b - c)/n ; var(diff) ~ (b + c)/n^2 - diff^2/n ; approx (disc)/n at diff ~ 0
    return z * math.sqrt(disc_rate / n)

def n_for(effect, disc_rate, z=1.96):
    return math.ceil(z * z * disc_rate / (effect * effect))

print('scene arm n_pairs pB2 pArm diff b(B2 only) c(arm only) disc MDE_now n_for_0.02 n_for_0.03 n_for_0.05')
for scene in ['scene1', 'scene2']:
    b2 = load(scene, 'B2')
    for arm in ARMS:
        a = load(scene, arm)
        keys = [k for k in a if k in b2]
        n = len(keys)
        b = sum(1 for k in keys if b2[k] and not a[k])
        c = sum(1 for k in keys if a[k] and not b2[k])
        pb2 = sum(b2[k] for k in keys) / n
        pa = sum(a[k] for k in keys) / n
        disc = (b + c) / n
        print(scene, arm, n, f'{pb2:.3f}', f'{pa:.3f}', f'{(b-c)/n:+.3f}', b, c, f'{disc:.3f}',
              f'{mde_from(disc, n):.3f}', n_for(0.02, disc), n_for(0.03, disc), n_for(0.05, disc))
# per-state view for the same arms: a state = (layout_id, k); success if the chosen plan succeeded;
# for the ablation arms we only have the three forced plans, so report the 'direct' plan alone as a proxy
print()
print('direct-plan-only pairs (proxy for per-state):')
for scene in ['scene1', 'scene2']:
    b2 = load(scene, 'B2')
    for arm in ARMS:
        a = load(scene, arm)
        keys = [k for k in a if k in b2 and k[2] == 'direct']
        n = len(keys)
        b = sum(1 for k in keys if b2[k] and not a[k]); c = sum(1 for k in keys if a[k] and not b2[k])
        disc = (b + c) / n
        print(scene, arm, n, f'{(b-c)/n:+.3f}', f'disc {disc:.3f}', f'MDE {mde_from(disc, n):.3f}')
