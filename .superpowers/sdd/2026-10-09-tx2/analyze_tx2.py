"""T-X2 analysis (pre-declaration docs/capability-tx2-predeclaration.md, Section 4): eligibility counts, blocked rates of M / J / M_near / M_P, the
learned prior L (leave-one-parent-out and online), paired differences with cluster-bootstrap CIs by parent, implied time, J's deliberation cost,
the kill rule and L's reading. python3 -I analyze_tx2.py <states.jsonl> [<states.jsonl> ...]"""
import sys, os, json, math, collections
import numpy as np
SEED = 20261009; B = 4000
RELOC_S = {'scene1': 16.2, 'scene2': 16.15}
FEATS = ['d_X', 'd_basket', 'd_T', 'd_nearest', 'x']

def load(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]

def cluster_boot_mean(vals, parents, seed=SEED):
    vals = np.asarray(vals, float); parents = np.asarray(parents); ps = np.unique(parents); idx = {p: i for i, p in enumerate(ps)}
    pi = np.array([idx[p] for p in parents]); sums = np.bincount(pi, weights=vals, minlength=len(ps)); cnts = np.bincount(pi, minlength=len(ps)).astype(float)
    rng = np.random.default_rng(seed); draws = rng.integers(0, len(ps), size=(B, len(ps))); boots = sums[draws].sum(1) / cnts[draws].sum(1)
    return float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))

def fit_logistic(X, y, lam=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + lam * np.r_[0, w[1:]]
        H = X.T @ (X * (p * (1 - p))[:, None]) + lam * np.diag(np.r_[0, np.ones(len(w) - 1)])
        step = np.linalg.solve(H + 1e-9 * np.eye(len(w)), g); w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w

def design(rows, mu=None, sd=None):
    X = np.array([[r[f] for f in FEATS] for r in rows], float); X = np.nan_to_num(X)
    if mu is None:
        mu, sd = X.mean(0), X.std(0) + 1e-9
    return np.hstack([np.ones((len(X), 1)), (X - mu) / sd]), mu, sd

def cand_rows(states, X_key):
    """training rows: every valid candidate of every eligible, attainable state: features + label blocked (task 2 infeasible under it)."""
    rows = []
    for s in states:
        X = s['other'] if X_key == 'other' else s['helper']
        for i, c in enumerate(s['candidates']):
            if c['valid']:
                rows.append(dict(state=(s['layout_id'], s['k']), parent=s['parent_id'], idx=i, blocked=0.0 if c['task2'][X]['ok'] else 1.0, **c['features']))
    return rows

def choose_L(s, X_key, w, mu, sd):
    X = s['other'] if X_key == 'other' else s['helper']
    valid = [i for i, c in enumerate(s['candidates']) if c['valid']]
    if not valid:
        return None
    Xd, _, _ = design([s['candidates'][i]['features'] for i in valid], mu, sd); p = 1 / (1 + np.exp(-Xd @ w))
    return valid[int(np.argmin(p))]

def analyse(states, scene, out):
    S = states; n = len(S); inval = [s for s in S if s.get('invalid')]; direct = [s for s in S if s.get('why') == 'direct feasible']
    nohelp = [s for s in S if s.get('why') == 'no helper placement']; elig = [s for s in S if s.get('eligible')]
    rules = collections.Counter(s['helper_rule'].split(' (')[0] for s in elig)
    agree = [(s['helper'] in (s.get('helpers_nominal_edit') or [])) for s in elig if s.get('diagnose') is not None]
    out.append(f"== {scene}: states {n}; invalid {len(inval)}; direct feasible {len(direct)}; not eligible, no helper placement {len(nohelp)}; ELIGIBLE {len(elig)}; helper rule {dict(rules)}; diagnose errors {sum(1 for s in elig if s.get('diagnose_error'))}; helper is among the nominal-edit helpers in {sum(agree)} of {len(agree)} states with a diagnose result")
    nv = [s['n_valid'] for s in elig]; nc = [s['sampler']['n_candidates'] for s in elig]
    if not elig:
        out.append('   no eligible state'); return {'n_states': n, 'invalid': len(inval), 'direct_feasible': len(direct), 'no_helper': len(nohelp), 'eligible': 0, 'variants': {}}
    out.append(f"   candidates per eligible state: {np.mean(nc):.1f} sampled (draws mean {np.mean([s['sampler']['draws'] for s in elig]):.0f}), valid mean {np.mean(nv):.1f} median {np.median(nv):.0f} min {min(nv)} max {max(nv)}; P region valid in {sum(1 for s in elig if s['p_region']['valid'])}; rollouts per eligible state mean {np.mean([s['n_rollouts'] for s in elig]):.0f}, wall mean {np.mean([s['wall'] for s in elig]):.1f} s")
    res = {'n_states': n, 'invalid': len(inval), 'direct_feasible': len(direct), 'no_helper': len(nohelp), 'eligible': len(elig), 'n_valid_mean': float(np.mean(nv)), 'variants': {}}
    for X_key, label in (('other', 'variant (i): X = the other neighbour'), ('self', 'variant (ii): X = the relocated object')):
        A = [s for s in elig if s['arms'][X_key]['attainable']]; un = len(elig) - len(A)
        out.append(f"-- {label}: attainable task 2 in {len(A)} of {len(elig)} eligible states ({un} unattainable, left out)")
        if not A:
            continue
        rows = cand_rows(A, X_key); n_rows = len(rows); base = np.mean([r['blocked'] for r in rows]) if rows else float('nan')
        out.append(f"   candidate rows {n_rows}; share of valid candidates that block task 2: {base:.3f}")
        # L leave-one-parent-out
        choice_L = {}
        parents = sorted({s['parent_id'] for s in A}); coef = []
        for p in parents:
            tr = [r for r in rows if r['parent'] != p]
            if len({r['blocked'] for r in tr}) < 2:
                w = None
            else:
                Xd, mu, sd = design(tr); w = fit_logistic(Xd, np.array([r['blocked'] for r in tr])); coef.append(w)
            for s in A:
                if s['parent_id'] == p:
                    choice_L[(s['layout_id'], s['k'])] = (choose_L(s, X_key, w, mu, sd) if w is not None else s['arms'][X_key]['M'])
        # L online: states in run order; fit on previous eligible-attainable states' candidates once 10 are available
        choice_Lon = {}; seen = []
        for s in sorted(A, key=lambda s: s['state_index']):
            key = (s['layout_id'], s['k'])
            if len(seen) >= 10:
                tr = [r for r in rows if r['state'] in seen]
                if len({r['blocked'] for r in tr}) >= 2:
                    Xd, mu, sd = design(tr); w = fit_logistic(Xd, np.array([r['blocked'] for r in tr])); choice_Lon[key] = choose_L(s, X_key, w, mu, sd)
                else:
                    choice_Lon[key] = s['arms'][X_key]['M']
            else:
                choice_Lon[key] = s['arms'][X_key]['M']
            seen.append(key)
        def blocked_of(s, i):
            X = s['other'] if X_key == 'other' else s['helper']
            c = s['p_region'] if i == 'P' else s['candidates'][i]
            return 0.0 if c['task2'][X]['ok'] else 1.0
        arms = {'M': lambda s: s['arms'][X_key]['M'], 'J': lambda s: s['arms'][X_key]['J'], 'M_near': lambda s: s['arms'][X_key]['M_near'], 'M_P': lambda s: s['arms'][X_key]['M_P'],
                'L_lopo': lambda s: choice_L[(s['layout_id'], s['k'])], 'L_online': lambda s: choice_Lon[(s['layout_id'], s['k'])]}
        bl = {a: np.array([blocked_of(s, f(s)) for s in A]) for a, f in arms.items()}; par = [s['parent_id'] for s in A]
        rates = {}
        for a in arms:
            lo, hi = cluster_boot_mean(bl[a], par); rates[a] = (float(bl[a].mean()), lo, hi)
            out.append(f"   blocked rate {a:8s} {bl[a].mean():.3f} [{lo:.3f}, {hi:.3f}]  ({int(bl[a].sum())} of {len(A)})")
        diffs = {}
        for a, b in (('M', 'J'), ('M', 'L_lopo'), ('L_lopo', 'J'), ('M_near', 'J'), ('M_P', 'J'), ('M', 'L_online')):
            d = bl[a] - bl[b]; lo, hi = cluster_boot_mean(d, par); diffs[f'{a}-{b}'] = (float(d.mean()), lo, hi)
            out.append(f"   paired diff {a} - {b}: {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}]")
        dMJ = diffs['M-J']; dt = dMJ[0] * RELOC_S[scene]
        jt = [s['arms'][X_key]['J_tried'] for s in A]
        out.append(f"   implied extra executor time per state (dblocked x {RELOC_S[scene]} s): {dt:+.2f} s; J's task-2 rollouts per state: mean {np.mean(jt):.2f} (M: 1); extra planner wall per state about {np.mean([s['wall'] for s in A]) * (np.mean(jt) - 1) / max(np.mean([s['n_rollouts'] for s in A]), 1):.2f} s")
        if X_key == 'other' and scene == 'scene1':
            fires = abs(dMJ[0]) < 0.03 and dt < 1.0
            incon = abs(dMJ[0]) < 0.03 and dMJ[2] > 0.06
            out.append(f"   KILL RULE (scene 1, variant i): |M - J| = {abs(dMJ[0]):.3f} {'<' if abs(dMJ[0]) < 0.03 else '>='} 0.03 and implied time {dt:.2f} s {'<' if dt < 1 else '>='} 1 s -> {'FIRES: no content to consolidate in the living room' if fires else 'does not fire: content present'}{' (inconclusive at this n: CI upper end above 0.06)' if incon else ''}")
            rM, rL = rates['M'][0], rates['L_lopo'][0]; dML = diffs['M-L_lopo']
            if fires:
                out.append("   L reading: not applicable (the kill rule fires)")
            else:
                ok = rL <= 0.5 * rM and dML[1] > 0
                out.append(f"   L reading: blocked_L {rL:.3f} vs 0.5 x blocked_M {0.5*rM:.3f}; M - L CI [{dML[1]:+.3f}, {dML[2]:+.3f}] -> {'learnable by a simple placement prior' if ok else 'content present but not learned by this prior'}")
        # per band
        byband = collections.defaultdict(list)
        for s, bm, bj, bn in zip(A, bl['M'], bl['J'], bl['M_near']):
            byband[s['band']].append((bm, bj, bn))
        out.append("   per band (n, blocked M / J / M_near): " + '; '.join(f"{b}: {len(v)}, {np.mean([x[0] for x in v]):.3f} / {np.mean([x[1] for x in v]):.3f} / {np.mean([x[2] for x in v]):.3f}" for b, v in sorted(byband.items())))
        if coef:
            cm = np.mean(np.array(coef), 0); out.append("   L (LOPO) mean standardised coefficients: " + ', '.join(f"{f} {c:+.2f}" for f, c in zip(['bias'] + FEATS, cm)))
        res['variants'][X_key] = dict(attainable=len(A), unattainable=un, rows=n_rows, base_block_share=float(base), rates=rates, diffs=diffs, implied_time_s=dt, J_tried_mean=float(np.mean(jt)))
    return res

if __name__ == '__main__':
    out = []; res = {}
    for p in sys.argv[1:]:
        S = load(p); scene = S[0]['scene'] if S else '?'
        res[scene] = analyse(S, scene, out)
    print('\n'.join(out))
    here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(os.path.join(here, 'out'), exist_ok=True)
    tag = '_'.join(sorted(res)) or 'none'
    with open(os.path.join(here, 'out', f'tx2_summary_{tag}.txt'), 'w') as f:
        f.write('\n'.join(out) + '\n')
    with open(os.path.join(here, 'out', f'tx2_summary_{tag}.json'), 'w') as f:
        json.dump(res, f, indent=1, default=lambda o: list(o) if isinstance(o, tuple) else str(o))
