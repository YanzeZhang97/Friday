"""Round 2, D: is the B2 neighbour offset an 'uncorrected non-acted object' effect? For every executed call (scene 1 and 2, B0/B1/B2),
planar error of the acted object vs the other working-set objects (leaders within 50 mm only), mean error vector. Eval-only diagnostic."""
import json, math, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
def load(p): return [json.loads(l) for l in open(p)]
def med(x):
    x = sorted(x); n = len(x)
    return float('nan') if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))
for scene, lay in [('scene1', 'transfer_v2'), ('scene2', 'transfer_scene2')]:
    L = {l['layout_id']: l for l in json.load(open(ROOT + lay + '/layouts.json'))}
    for arm in ['B0', 'B1', 'B2']:
        acted, other = [], []
        for c in load(ROOT + f'agent11_{scene}_{arm}/calls.eval.jsonl'):
            l = L[c['layout_id']]; work = [l['target']] + list(l['neighbors'])
            for o in work:
                p, q = c['plan_poses'][o][0], c['pre_poses'][o][0]
                e = (p[0] - q[0], p[1] - q[1])
                if math.hypot(*e) < 0.05:
                    (acted if o == c['obj'] else other).append(e)
        def s(v):
            mx = sum(a for a, _ in v) / len(v); my = sum(b for _, b in v) / len(v)
            return f'n {len(v):4d} mean ({1000*mx:+5.1f},{1000*my:+5.1f}) mm, median |e| {1000*med([math.hypot(*e) for e in v]):4.1f} mm'
        print(f'{scene} {arm}: acted object {s(acted)} | other working-set objects {s(other)}')
