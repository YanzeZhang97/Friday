"""Item C: held-out log-loss of the learned table against the routine constant and the prior (leave-one-parent-out; cross-scene), and the
outcome-permutation replay (200 permutations: prequential Brier, drift gap, E-4 failing bins). Data: B2's agent-visible update stream. python3 -I item_C.py"""
import sys, os, math, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_C'); res = {}
PRI = json.load(open('/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/priors_v1.json'))
N0 = 10.0
T_ROUTINES = ('ObserveView', 'VerifyMarked', 'GroundHome', 'AskUser', 'YesNoCheck')
N_STATES = {'scene1': 336, 'scene2': 144}

def parse_key(key):
    r, _, c = key.partition('|'); d = {}
    for kv in (c.split(',') if c else []):
        k, _, v = kv.partition('='); d[k] = v
    return r, d

_pcache = {}
def prior_p(key):
    if key in _pcache:
        return _pcache[key]
    r, cond = parse_key(key); best, bn = None, -1
    for e in PRI['entries']:
        if e['routine'] != r:
            continue
        c = e.get('condition', {})
        if all(k in cond and str(cond[k]) == str(v) for k, v in c.items()) and len(c) > bn:
            best, bn = e, len(c)
    _pcache[key] = float(best['p']); return _pcache[key]

def cls(key):
    return 'B' if key.startswith('Act.success') else ('T' if key.split('.')[0] in T_ROUTINES else 'other')

def stream(scene):
    out = []
    for s in load_jsonl(rundir(scene, 'B2') + '/steps.jsonl'):
        for u in s['updates']:
            out.append((u['key'], 1.0 if u['success'] else 0.0, float(u['weight']), float(u['p_before']), s['parent_id'], int(s['state_index'])))
    return out

def ll(p, y):
    p = min(max(p, 0.001), 0.999); return -(y * math.log(p) + (1 - y) * math.log(1 - p))

def replay(seq):
    tab = {}; out = []
    for k, y, w, par, si in seq:
        p0 = prior_p(k); a, b = tab.get(k) or (p0 * N0, (1 - p0) * N0)
        out.append((a / (a + b), y, si)); tab[k] = (a + w * y, b + w * (1 - y))
    return out

def stats(pts, n_states):
    p = np.array([x[0] for x in pts]); y = np.array([x[1] for x in pts]); si = np.array([x[2] for x in pts])
    brier = float(np.mean((p - y) ** 2)); t1 = si < n_states / 3; t3 = si >= 2 * n_states / 3
    drift = float((p[t1].mean() - y[t1].mean()) - (p[t3].mean() - y[t3].mean()))
    idx = np.clip(np.floor(10 * p + 1e-9).astype(int), 0, 9); fails = 0; bins = []
    for i in range(10):
        m = idx == i
        if m.sum() >= 20:
            g = abs(p[m].mean() - y[m].mean()); bins.append((i / 10, int(m.sum()), round(float(p[m].mean()), 3), round(float(y[m].mean()), 3)))
            fails += int(g > 0.10 + 1e-9)
    return brier, drift, fails, bins, (float(p[t1].mean()), float(y[t1].mean()), float(p[t3].mean()), float(y[t3].mean()))

for scene in SCENES:
    U = stream(scene); keys = collections.Counter(u[0] for u in U); big = {k for k, n in keys.items() if n >= 20}
    tot = collections.defaultdict(lambda: [0.0, 0.0]); byp = collections.defaultdict(lambda: [0.0, 0.0]); rtot = collections.defaultdict(lambda: [0.0, 0.0]); rbyp = collections.defaultdict(lambda: [0.0, 0.0])
    for k, y, w, pb, par, si in U:
        tot[k][0] += w * y; tot[k][1] += w; byp[(k, par)][0] += w * y; byp[(k, par)][1] += w
        r = k.split('|')[0]; rtot[r][0] += w * y; rtot[r][1] += w; rbyp[(r, par)][0] += w * y; rbyp[(r, par)][1] += w
    rows = []
    for k, y, w, pb, par, si in U:
        if k not in big:
            continue
        p0 = prior_p(k); s_ = tot[k][0] - byp[(k, par)][0]; n_ = tot[k][1] - byp[(k, par)][1]
        p_l = (p0 * N0 + s_) / (N0 + n_); r = k.split('|')[0]; rs = rtot[r][0] - rbyp[(r, par)][0]; rn = rtot[r][1] - rbyp[(r, par)][1]
        p_c = rs / rn if rn > 0 else p0
        rows.append(dict(key=k, cls=cls(k), parent=par, y=y, l=ll(p_l, y), c=ll(p_c, y), pr=ll(p0, y)))
    P(f"== {scene}: {len(U)} updates in {len(keys)} keys; {len(big)} keys with >= 20 updates ({sum(keys[k] for k in big)} updates); classes of the big keys: {collections.Counter(cls(k) for k in big)}")
    P(f"   leave-one-parent-out log-loss per key (learned = Beta posterior from the other parents under the run's prior and N0 = 10; const = the routine's pooled rate over the other parents; prior = the key's prior)")
    res[scene] = {'keys': {}}
    for k in sorted(big, key=lambda k: (cls(k), k)):
        rk = [r for r in rows if r['key'] == k]; d = np.array([r['c'] - r['l'] for r in rk]); lo, hi = cluster_boot_mean(d, [r['parent'] for r in rk])
        res[scene]['keys'][k] = dict(n=len(rk), learned=float(np.mean([r['l'] for r in rk])), const=float(np.mean([r['c'] for r in rk])), prior=float(np.mean([r['pr'] for r in rk])), const_minus_learned=(float(d.mean()), lo, hi), realised=float(np.mean([r['y'] for r in rk])), prior_p=prior_p(k))
        P(f"   {cls(k)} {k:66s} n={len(rk):4d} realised {np.mean([r['y'] for r in rk]):.3f} prior {prior_p(k):.2f} | logloss learned {np.mean([r['l'] for r in rk]):.3f} const {np.mean([r['c'] for r in rk]):.3f} prior {np.mean([r['pr'] for r in rk]):.3f} | const-learned {d.mean():+.3f} [{lo:+.3f},{hi:+.3f}]")
    for c in ('T', 'B'):
        rc = [r for r in rows if r['cls'] == c]
        if not rc:
            P(f"   class {c}: no key with >= 20 updates"); continue
        d = np.array([r['c'] - r['l'] for r in rc]); lo, hi = cluster_boot_mean(d, [r['parent'] for r in rc]); dp = np.array([r['pr'] - r['l'] for r in rc]); lo2, hi2 = cluster_boot_mean(dp, [r['parent'] for r in rc])
        verdict = 'HAS CONTENT beyond the routine constant (CI excludes 0)' if lo > 0 else ('WORSE than the constant (CI below 0)' if hi < 0 else 'no content beyond a constant demonstrated (CI includes 0)')
        res[scene][f'class_{c}'] = dict(n=len(rc), keys=len({r['key'] for r in rc}), learned=float(np.mean([r['l'] for r in rc])), const=float(np.mean([r['c'] for r in rc])), prior=float(np.mean([r['pr'] for r in rc])), const_minus_learned=(float(d.mean()), lo, hi), prior_minus_learned=(float(dp.mean()), lo2, hi2), verdict=verdict)
        P(f"   CLASS {c}: n={len(rc)} keys={len({r['key'] for r in rc})} logloss learned {np.mean([r['l'] for r in rc]):.4f} const {np.mean([r['c'] for r in rc]):.4f} prior {np.mean([r['pr'] for r in rc]):.4f} | const-learned {d.mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] | prior-learned {dp.mean():+.4f} CI[{lo2:+.4f},{hi2:+.4f}] -> {verdict}")
    other = 'scene1' if scene == 'scene2' else 'scene2'; UO = stream(other)
    toto = collections.defaultdict(lambda: [0.0, 0.0]); rtoto = collections.defaultdict(lambda: [0.0, 0.0])
    for k, y, w, pb, par, si in UO:
        toto[k][0] += w * y; toto[k][1] += w; r = k.split('|')[0]; rtoto[r][0] += w * y; rtoto[r][1] += w
    for c in ('T', 'B'):
        rc = [(k, y) for k, y, w, pb, par, si in U if cls(k) == c and k in big]
        if not rc:
            continue
        lx, lc, lp, lo_ = [], [], [], []
        for k, y in rc:
            p0 = prior_p(k); s_, n_ = toto.get(k, [0.0, 0.0]); r = k.split('|')[0]; rs, rn = rtoto.get(r, [0.0, 0.0])
            lx.append(ll((p0 * N0 + s_) / (N0 + n_), y)); lc.append(ll(rs / rn if rn > 0 else p0, y)); lp.append(ll(p0, y))
        res[scene][f'cross_{c}'] = dict(n=len(rc), other_table=float(np.mean(lx)), other_const=float(np.mean(lc)), prior=float(np.mean(lp)), keys_unseen_in_other=sum(1 for k, y in rc if toto.get(k, [0, 0])[1] == 0))
        P(f"   cross-scene class {c}: {scene}'s big-key updates (n {len(rc)}) predicted by {other}'s final table: logloss {np.mean(lx):.4f} | by {other}'s routine constant {np.mean(lc):.4f} | by the prior {np.mean(lp):.4f} | updates whose key {other} never saw: {res[scene][f'cross_{c}']['keys_unseen_in_other']}")
    seq = [(k, y, w, par, si) for k, y, w, pb, par, si in U]; asis = replay(seq)
    maxdiff = max(abs(a[0] - u[3]) for a, u in zip(asis, U)); P(f"   replay validation: max |replayed - logged p_before| = {maxdiff:.2e}")
    b0, d0, f0, bins0, thirds = stats(asis, N_STATES[scene])
    P(f"   as-is: prequential Brier {b0:.4f}; thirds (pred, real) first ({thirds[0]:.3f}, {thirds[1]:.3f}) last ({thirds[2]:.3f}, {thirds[3]:.3f}); drift gap {d0:+.4f}; E-4 failing bins {f0}: {[b for b in bins0 if abs(b[2]-b[3]) > 0.10]}")
    rng = np.random.default_rng(SEED); byk = collections.defaultdict(list)
    for i, u in enumerate(seq):
        byk[u[0]].append(i)
    perm = []
    for it in range(200):
        seq2 = list(seq)
        for k, idxs in byk.items():
            vals = [(seq[i][1], seq[i][2]) for i in idxs]; pm = rng.permutation(len(idxs))
            for j, i in enumerate(idxs):
                y, w = vals[pm[j]]; seq2[i] = (k, y, w, seq[i][3], seq[i][4])
        perm.append(stats(replay(seq2), N_STATES[scene])[:3])
    ps = np.array(perm, float); res[scene]['permutation'] = {}
    for name, v, col in (('prequential Brier', b0, 0), ('drift gap', d0, 1), ('E-4 failing bins', f0, 2)):
        lo = float((ps[:, col] <= v).mean()); hi = float((ps[:, col] >= v).mean()); inside = lo >= 0.025 and hi >= 0.025
        res[scene]['permutation'][name] = dict(asis=v, perm_mean=float(ps[:, col].mean()), perm_p5=float(np.percentile(ps[:, col], 5)), perm_p95=float(np.percentile(ps[:, col], 95)), share_le=lo, share_ge=hi, inside_central_95=inside)
        P(f"   permutation (200, within-key shuffles): {name}: as-is {v:+.4f}; permuted mean {ps[:, col].mean():+.4f} [p5 {np.percentile(ps[:, col], 5):+.4f}, p95 {np.percentile(ps[:, col], 95):+.4f}]; share <= as-is {lo:.3f}, >= as-is {hi:.3f} -> {'inside the central 95 %: explained by base rates and N0 alone' if inside else 'OUTSIDE the central 95 %: the order of outcomes carries information the table does not model'}")
P.save(res)
