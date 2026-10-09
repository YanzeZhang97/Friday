"""Shared loaders and statistics for the zero-GPU audit package v2 (Agent B, 2026-10-08/09). Read-only on outputs/pilot/agent11_*.
Evaluation-only fields: plans.eval `success`, steps.eval landings, calls.eval poses; they are loaded here and used only to score."""
import json, os, math, collections
import numpy as np
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot'
PFX = 'agent11_'
K1_ARMS = ['B2-noask', 'B2-noobserve', 'B2-noverify', 'B2-fixed', 'B2-frozen', 'B2-noproactive']
SWEEP = ['ask3', 'ask10', 'ask100']
SCENES = ['scene2', 'scene1']
SEED = 20261009
B_BOOT = 4000
N3 = {'scene1': 1008, 'scene2': 432}

def rundir(scene, arm, pfx=PFX):
    return f'{ROOT}/{pfx}{scene}_{arm}'

def load_jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]

def episodes(scene, arm, pfx=PFX):
    """key (layout_id, k, plan) -> parent, state_index, target, success (EVAL), success_agent, time (total s, plans.jsonl time_s),
    agent_time (the episode's steps' charged agent time, see agent_time()), questions."""
    d = rundir(scene, arm, pfx)
    ev = {(r['layout_id'], r['k'], r['plan']): r for r in load_jsonl(d + '/plans.eval.jsonl')}
    at = collections.defaultdict(float)
    for s in load_jsonl(d + '/steps.jsonl'):
        at[(s['layout_id'], s['k'], s['plan'])] += agent_time(s)
    out = {}
    for r in load_jsonl(d + '/plans.jsonl'):
        key = (r['layout_id'], r['k'], r['plan']); e = ev[key]
        out[key] = dict(parent=r['parent_id'], k=r['k'], plan=r['plan'], state_index=r['state_index'], target=r['target_name'],
                        success=1.0 if e['success'] else 0.0, success_agent=1.0 if r['success_agent'] else 0.0,
                        time=float(r['time_s']), agent_time=float(at.get(key, 0.0)), questions=int(r['questions']))
    return out

def agent_time(step):
    """The agent's charged time of a step (E-3's definition): every action's cost except the executor's; for Act / ActRaised the pre-checks' costs
    (the wrist yes/no, a blocked neighbour's marked check). The same formula as rows_v11.py of the v1.1 workspace."""
    t = 0.0
    for a in step['actions']:
        if a['routine'] in ('Act', 'ActRaised'):
            t += sum(float(c.get('cost_s') or 0.0) for c in (a.get('pre_checks') or []))
        else:
            t += float(a.get('cost_s') or 0.0)
    return t

def common_keys(a, b):
    return sorted(k for k in b if k in a)

def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)

def cluster_boot_mean(vals, parents, B=B_BOOT, seed=SEED):
    """Percentile 95 % CI of the mean under a cluster bootstrap by parent (parents resampled with replacement, all their rows kept)."""
    vals = np.asarray(vals, float); parents = np.asarray(parents)
    ps = np.unique(parents); idx = {p: i for i, p in enumerate(ps)}
    pi = np.array([idx[p] for p in parents])
    sums = np.bincount(pi, weights=vals, minlength=len(ps)); cnts = np.bincount(pi, minlength=len(ps)).astype(float)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(ps), size=(B, len(ps)))
    boots = sums[draws].sum(1) / cnts[draws].sum(1)
    return float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))

def paired(a, b, field, keys=None):
    keys = keys if keys is not None else common_keys(a, b)
    d = np.array([a[k][field] - b[k][field] for k in keys], float)
    par = [a[k]['parent'] for k in keys]
    n = len(d); mean = float(d.mean()); sd = float(d.std(ddof=1)) if n > 1 else float('nan')
    lo, hi = cluster_boot_mean(d, par)
    va = [a[k][field] for k in keys]; vb = [b[k][field] for k in keys]
    return dict(n=n, mean=mean, sd=sd, ci=(lo, hi), normal_ci=(mean - 1.96 * sd / math.sqrt(n), mean + 1.96 * sd / math.sqrt(n)),
                median_diff=float(np.median(d)), median_a=float(np.median(va)), median_b=float(np.median(vb)), mean_a=float(np.mean(va)), mean_b=float(np.mean(vb)))

def mde80(sd, n):
    return 2.8 * sd / math.sqrt(n)

def hw95(sd, n):
    return 1.96 * sd / math.sqrt(n)

class Log:
    def __init__(self, name):
        self.lines = []; self.name = name
    def __call__(self, *a):
        s = ' '.join(str(x) for x in a); print(s); self.lines.append(s)
    def save(self, extra=None):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, 'out', self.name + '.txt'), 'w') as f:
            f.write('\n'.join(self.lines) + '\n')
        if extra is not None:
            with open(os.path.join(here, 'out', self.name + '.json'), 'w') as f:
                json.dump(extra, f, indent=1, default=lambda o: (list(o) if isinstance(o, (tuple, set)) else str(o)))
