"""Item H: tool axis. B0 / B1 / B2 as three perception pipelines on the same states. Quantities per arm: body-class = Act.success realised rate per
(clearance_bin, shape_bin) cell on direct steps whose target was on its own body before acting (evaluation-only filter) and P(success | planner verdict);
tool-class = P(home leader on the target | target name). Stamp: body keeps across pipelines (the source arm's rate inside B2's 95 % Wilson interval, both
B0 -> B2 and B1 -> B2), tool relearns (outside). Score against 1000 random label assignments with the same label counts. python3 -I item_H.py"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_H'); res = {}
def first_act(s):
    for a in s['actions']:
        if a['routine'] in ('Act', 'ActRaised') and isinstance(a.get('result'), dict) and a['result'].get('acted'):
            return a
    return None
for scene in SCENES:
    shape = collections.defaultdict(set)
    for s in load_jsonl(rundir(scene, 'B2') + '/steps.jsonl'):
        for u in s['updates']:
            if u['key'].startswith('Act.success|'):
                cond = dict(kv.split('=') for kv in u['key'].split('|')[1].split(',')); shape[s['target']].add(cond['shape_bin'])
    shape = {k: sorted(v)[0] for k, v in shape.items()}
    Q = {}
    for arm in ('B0', 'B1', 'B2'):
        SE = {s['call_id']: s for s in load_jsonl(rundir(scene, arm) + '/steps.eval.jsonl')}; q = collections.defaultdict(lambda: [0, 0])
        for s in load_jsonl(rundir(scene, arm) + '/steps.jsonl'):
            e = SE[s['call_id']]
            if e.get('home_leader_landing') is not None:
                t = q[('tool', s['target'])]; t[1] += 1; t[0] += int(e['home_leader_landing'] == s['target'])
            if s['plan'] != 'direct':
                continue
            a = first_act(s)
            if a is None or not e.get('target_right_before_act'):
                continue
            ok = bool(e['call_success']); cell = (s.get('clearance_bin'), shape.get(s['target'], '?'))
            b = q[('body', cell)]; b[1] += 1; b[0] += int(ok)
            g = a['result'].get('grasp_ok_leaders')
            if g is not None:
                gg = q[('gok', bool(g))]; gg[1] += 1; gg[0] += int(ok)
        Q[arm] = q
    keys = sorted((k for k in Q['B2'] if all(k in Q[a] and Q[a][k][1] >= 20 for a in ('B0', 'B1', 'B2'))), key=str)
    label = {k: ('keep' if k[0] in ('body', 'gok') else 'relearn') for k in keys}; obs = {}
    for k in keys:
        s2, n2 = Q['B2'][k]; lo, hi = wilson(s2, n2); transfers = all(lo <= Q[a][k][0] / Q[a][k][1] <= hi for a in ('B0', 'B1')); obs[k] = transfers
        P(f"{scene} {k[0]:5s} {str(k[1]):36s} B0 {Q['B0'][k][0]:3d}/{Q['B0'][k][1]:3d}={Q['B0'][k][0]/Q['B0'][k][1]:.3f} B1 {Q['B1'][k][0]:3d}/{Q['B1'][k][1]:3d}={Q['B1'][k][0]/Q['B1'][k][1]:.3f} B2 {s2:3d}/{n2:3d}={s2/n2:.3f} [{lo:.3f},{hi:.3f}] -> {'transfers' if transfers else 'does not transfer':17s} stamp {label[k]:7s} -> {'match' if (label[k] == 'keep') == transfers else 'MISMATCH'}")
    if not keys:
        P(scene, 'no quantity with n >= 20 in all arms'); continue
    obs_arr = np.array([obs[k] for k in keys]); lab_arr = np.array([label[k] == 'keep' for k in keys]); score = float((lab_arr == obs_arr).mean())
    n_keep = int(lab_arr.sum()); rng = np.random.default_rng(SEED); null = []
    for _ in range(1000):
        lab = np.zeros(len(keys), bool); lab[rng.choice(len(keys), n_keep, replace=False)] = True; null.append((lab == obs_arr).mean())
    null = np.array(null); p95 = float(np.percentile(null, 95))
    reading = 'stamps predict transfer on the tool axis (score above the null 95th percentile)' if score > p95 else 'not distinguishable from random labelling on this axis'
    res[scene] = dict(n_quantities=len(keys), n_keep=n_keep, score=score, null_mean=float(null.mean()), null_p95=p95, null_max=float(null.max()), reading=reading,
                      quantities={str(k): dict(label=label[k], transfers=bool(obs[k]), rates={a: Q[a][k] for a in ('B0', 'B1', 'B2')}) for k in keys})
    P(f"{scene} stamp score {score:.3f} over {len(keys)} quantities ({n_keep} keep, {len(keys) - n_keep} relearn); random-label null mean {null.mean():.3f}, p95 {p95:.3f}, max {null.max():.3f} -> {reading}")
P.save(res)
