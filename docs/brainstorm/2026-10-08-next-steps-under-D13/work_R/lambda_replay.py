"""Read-only offline lambda replay on the v1.1 B2 runs.
For every step whose FIRST action is an in-loop AskUser about the step's own target, the logged
decision inputs are (p_now, p_r, cost_s). The v1 rule asks whenever (p_r - p_now)/cost > 0.
A lambda rule asks only if (p_r - p_now) - lambda*cost > 0.
Two sources for p_now: (a) the logged prior (0.30, never updated), (b) the empirical rate at which the
home leader was already on the target, per status (evaluation field home_leader_landing, used only to
score). Dropped questions whose leader was right cost nothing; dropped questions whose leader was wrong
are counted as a lost success (upper bound: the question would have fixed identity, the act then
succeeds with the residual ~0.95)."""
import json, os
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot'
LAMBDAS = [0.0, 1/1000, 1/300, 1/100, 1/50, 1/30, 1/10]   # per second; 1/x = "one success is worth x seconds"
RESID = 0.95

def run(scene):
    steps = os.path.join(ROOT, f'agent11_{scene}_B2', 'steps.jsonl')
    evals = os.path.join(ROOT, f'agent11_{scene}_B2', 'steps.eval.jsonl')
    ev = {}
    with open(evals) as f:
        for line in f:
            r = json.loads(line); ev[r['call_id']] = r
    n_eps = 0; rows = []
    with open(steps) as f:
        for line in f:
            r = json.loads(line); n_eps += 1
            if not r['actions']: continue
            a = r['actions'][0]
            if a['routine'] != 'AskUser' or a['target'] != r['target']: continue
            e = ev[r['call_id']]
            right = (e['home_leader_landing'] == e['target'])
            rows.append(dict(status=r['status_home'], p_now=a['p_now'], p_r=a['p_r'], cost=a['cost_s'], right=right))
    # empirical p_now per status (evaluation-only use)
    emp = {}
    for s in set(x['status'] for x in rows):
        xs = [x for x in rows if x['status'] == s]
        emp[s] = sum(x['right'] for x in xs) / len(xs)
    print(f'== {scene}: steps {n_eps}, first-action in-loop questions about the target {len(rows)}; '
          f'leader already right {sum(x["right"] for x in rows)} ({sum(x["right"] for x in rows)/len(rows):.2f})')
    print('   empirical P(leader right | status) =', {k: round(v, 3) for k, v in emp.items()},
          ' counts =', {s: sum(1 for x in rows if x['status']==s) for s in emp})
    print('   lambda(1/s)  1-success=sec | logged p_now: asks kept, dropped(right/wrong) | empirical p_now: asks kept, dropped(right/wrong), dSucc/ep, dTime/ep(s), d(S - lambda*T)/ep')
    for lam in LAMBDAS:
        kept_l = [x for x in rows if (x['p_r'] - x['p_now']) - lam * x['cost'] > 0]
        drop_l = [x for x in rows if x not in kept_l]
        kept_e = [x for x in rows if (x['p_r'] - emp[x['status']]) - lam * x['cost'] > 0]
        drop_e = [x for x in rows if x not in kept_e]
        dsucc = -RESID * sum(1 for x in drop_e if not x['right']) / n_eps
        dtime = -sum(x['cost'] for x in drop_e) / n_eps
        obj = dsucc - lam * dtime
        sec = 'inf' if lam == 0 else f'{1/lam:.0f}'
        print(f'   {lam:.4f}  {sec:>5} | {len(kept_l):4d} kept, dropped {sum(1 for x in drop_l if x["right"])}/{sum(1 for x in drop_l if not x["right"])} '
              f'| {len(kept_e):4d} kept, dropped {sum(1 for x in drop_e if x["right"])}/{sum(1 for x in drop_e if not x["right"])}, '
              f'{dsucc:+.3f}, {dtime:+.1f}, {obj:+.3f}')

for scene in ['scene1', 'scene2']:
    run(scene)
