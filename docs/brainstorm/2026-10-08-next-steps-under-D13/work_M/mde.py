"""Paired-difference SD and minimum detectable effect (80% power, two-sided 5%) for the memory ablation arms, from the
v1 / v1.1 plans.eval.jsonl files (read-only; `success` is the evaluation truth, used here only for power planning).
Run with the system interpreter: python3 -I mde.py  (cwd = Friday repo root)."""
import json, math, collections, os

def load(d):
    return [json.loads(l) for l in open(os.path.join(d, 'plans.eval.jsonl'))]

def succ_map(d):
    return {(r.get('layout_id'), r.get('k'), r.get('plan')): (1.0 if r.get('success') else 0.0) for r in load(d)}

def per_state(m):
    st = collections.defaultdict(list)
    for (lid, k, plan), v in m.items():
        st[(lid, k)].append(v)
    return {s: sum(v) / len(v) for s, v in st.items()}

def paired(a, b, label):
    common = [k for k in a if k in b]
    d = [a[k] - b[k] for k in common]
    n = len(d); mean = sum(d) / n; sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1)); se = sd / math.sqrt(n)
    print(f'{label}: n={n} mean={mean:.3f} sd={sd:.3f} 95%CI~[{mean-1.96*se:.3f},{mean+1.96*se:.3f}]')
    return sd

for pre, ver in (('agent', 'v1'), ('agent11', 'v1.1')):
    for sc in ('scene1', 'scene2'):
        base = f'outputs/pilot/{pre}_{sc}_'
        B2, B1, Fz, NA, NP = (succ_map(base + a) for a in ('B2', 'B1', 'B2-frozen', 'B2-noask', 'B2-noproactive'))
        print(f'--- {ver} {sc}')
        sd_plan = paired(B2, Fz, ' per-episode B2 - B2-frozen')
        paired(B2, NP, ' per-episode B2 - B2-noproactive'); paired(B2, NA, ' per-episode B2 - B2-noask'); paired(B2, B1, ' per-episode B2 - B1')
        sd_state = paired(per_state(B2), per_state(Fz), ' per-state(3-plan mean) B2 - B2-frozen')
        for n in (144, 336, 1008, 2000):
            print(f'   MDE(80%) per-episode sd={sd_plan:.2f}: n={n}: {2.8*sd_plan/math.sqrt(n):.3f}   | 3-plan-mean sd={sd_state:.2f}: {2.8*sd_state/math.sqrt(n):.3f}')
