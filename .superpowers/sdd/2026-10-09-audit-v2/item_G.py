"""Item G: question drift (first vs last third of the chain order, k = 0 states) and the question's precision (home leader already right).
Evaluation-only: steps.eval home_leader_landing. python3 -I item_G.py"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_G'); res = {}
EXP = {('scene1', 'B2'): (0.62, 0.77), ('scene2', 'B2'): (0.29, 0.46), ('scene1', 'B2-frozen'): (0.49, 0.56), ('scene2', 'B2-frozen'): (0.27, 0.33)}
for scene in SCENES:
    for arm in ('B2', 'B2-frozen', 'B2-noproactive', 'B2-noask'):
        rows = sorted((r for r in load_jsonl(rundir(scene, arm) + '/plans.jsonl') if r['k'] == 0), key=lambda r: r['state_index']); t = len(rows) // 3
        agg = lambda rs: (round(float(np.mean([r['questions'] for r in rs])), 3), round(float(np.mean([r['time_s'] for r in rs])), 1), round(float(np.mean([bool(r['success_agent']) for r in rs])), 3))
        f, l = agg(rows[:t]), agg(rows[-t:]); res[f'{scene}/{arm}/drift'] = dict(n=len(rows), first=f, last=l)
        chk = ''
        if (scene, arm) in EXP:
            e = EXP[(scene, arm)]; chk = ' replication ' + ('OK' if abs(f[0] - e[0]) < 0.005 and abs(l[0] - e[1]) < 0.005 else f'MISMATCH expected {e}')
        P(f"{scene} {arm:15s} k=0 n={len(rows)} first third (q/ep, time_s, succ_agent)={f} last third={l}{chk}")
P('')
for scene in SCENES:
    SA = load_jsonl(rundir(scene, 'B2') + '/steps.jsonl'); SE = {s['call_id']: s for s in load_jsonl(rundir(scene, 'B2') + '/steps.eval.jsonl')}
    by = collections.Counter(); right = collections.Counter(); fa = collections.Counter(); fa_r = collections.Counter(); anyq = [0, 0]
    for s in SA:
        ok = SE[s['call_id']]['home_leader_landing'] == s['target']
        by[s['status_home']] += 1; right[s['status_home']] += int(ok)
        if s['actions'] and s['actions'][0]['routine'] == 'AskUser' and s['actions'][0]['target'] == s['target']:
            fa[s['status_home']] += 1; fa_r[s['status_home']] += int(ok)
        asked = [a for a in s['actions'] if a['routine'] == 'AskUser' and (a.get('params') or {}).get('kind') == 'which' and not (a.get('result') or {}).get('skipped')]
        if asked:
            anyq[0] += 1; anyq[1] += int(ok)
    nfa = sum(fa.values()); rfa = sum(fa_r.values())
    res[f'{scene}/precision'] = dict(leader_right_by_status={k: (right[k], by[k]) for k in by}, first_action_question=dict(n=nfa, right=rfa, by_status={k: (fa_r[k], fa[k]) for k in fa}), any_which_question=dict(n=anyq[0], right=anyq[1]))
    P(f"{scene} home leader right by status (all steps): " + ', '.join(f"{k} {right[k]}/{by[k]}={right[k]/by[k]:.3f}" for k in sorted(by)))
    P(f"{scene} first-action question about the target: n={nfa}, leader already right {rfa} ({rfa/nfa:.3f}); by status " + ', '.join(f"{k} {fa_r[k]}/{fa[k]}={fa_r[k]/fa[k]:.3f}" for k in sorted(fa)) + f" | steps with any which-question: {anyq[0]}, already right {anyq[1]} ({anyq[1]/anyq[0]:.3f})")
    e = {'scene1': (642, 544, {'unverified': 0.978, 'contested': 0.812}), 'scene2': (121, 90, {'unverified': 0.93, 'contested': 0.641})}[scene]
    ok = nfa == e[0] and rfa == e[1] and all(abs(fa_r[k] / fa[k] - v) < 0.0015 for k, v in e[2].items())
    P(f"   replication of lambda_replay.txt (n, right, P(right|status)): {'OK' if ok else 'MISMATCH'}; reading: share of confirming questions {'>= 0.8' if rfa/nfa >= 0.8 else '< 0.8'} in {scene}")
P.save(res)
