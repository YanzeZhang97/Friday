"""Item J summary: agreement with the log, false-rejection / false-acceptance rates per variant, the headroom of correcting the neighbours, the particle
predictor against the single-point predictor, and the LOPO AUC of the false-refusal predictor under the debiased variant. python3 -I item_J_summary.py"""
import sys, os, json, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_J'); res = {}
HERE = os.path.dirname(os.path.abspath(__file__))
def auc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool); pos, neg = s[y], s[~y]
    if len(pos) == 0 or len(neg) == 0: return float('nan')
    return float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg]))
def fit(X, y, lam=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(200):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + lam * np.r_[0, w[1:]]
        H = X.T @ (X * (p * (1 - p))[:, None]) + lam * np.diag(np.r_[0, np.ones(len(w) - 1)]); w -= np.linalg.solve(H + 1e-9 * np.eye(len(w)), g)
    return w
def lopo(rows, feats, parents, y):
    X = np.array([[r[f] for f in feats] for r in rows], float); X = np.nan_to_num(X); mu, sd = X.mean(0), X.std(0) + 1e-9; X = np.hstack([np.ones((len(X), 1)), (X - mu) / sd])
    y = np.asarray(y, float); oof = np.zeros(len(rows))
    for p in sorted(set(parents)):
        te = np.array([pp == p for pp in parents]); w = fit(X[~te], y[~te]); oof[te] = 1 / (1 + np.exp(-X[te] @ w))
    return oof
def feats_from_detail(det):
    idx = [int(m.group(1)) / int(m.group(2)) for m in re.finditer(r'cartesian_collision@(\d+)/(\d+)', det or '')]
    return dict(mean_idx=float(np.mean(idx)) if idx else 0.0, max_idx=max(idx) if idx else 0.0, n_late=sum(1 for v in idx if v >= 0.75), tried=(det or '').count('cartesian_collision') + (det or '').count('no_pregrasp') + (det or '').count('cartesian_jump'))
for scene in ('scene1', 'scene2'):
    R = json.load(open(f'{HERE}/out/item_J_{scene}.json'))['records']
    agree = sum(r['as_logged']['grasp_ok'] == r['logged_grasp_ok'] for r in R)
    P(f"== {scene}: {len(R)} direct calls (first executed attempts; {sum(1 for r in R if r['call_id'].endswith('-r'))} of them re-planned without hypotheses after the first act was blocked, the '-r' ids); as-logged re-planning agrees with the logged verdict in {agree}/{len(R)}")
    res[scene] = dict(n=len(R), agreement=agree)
    for v in ('as_logged', 'neighbours_truth', 'neighbours_debiased'):
        rej = [r for r in R if not r[v]['grasp_ok']]; acc = [r for r in R if r[v]['grasp_ok']]
        line = f"   {v:20s} rejected {len(rej):3d} accepted {len(acc):3d}"
        if scene == 'scene1':
            fr = sum(1 for r in rej if r['truth_feasible']); fa = sum(1 for r in acc if not r['truth_feasible'])
            line += f" | false rejections {fr}/{len(rej)} = {fr/len(rej):.3f}; false acceptances {fa}/{len(acc)} = {fa/len(acc):.3f}"
            res[scene][v] = dict(rejected=len(rej), accepted=len(acc), false_rej=fr, false_acc=fa)
        else:
            res[scene][v] = dict(rejected=len(rej), accepted=len(acc))
        P(line)
    for v in ('neighbours_truth', 'neighbours_debiased'):
        r2a = [r for r in R if not r['as_logged']['grasp_ok'] and r[v]['grasp_ok']]; a2r = [r for r in R if r['as_logged']['grasp_ok'] and not r[v]['grasp_ok']]
        line = f"   flips as-logged -> {v}: rejected->accepted {len(r2a)}, accepted->rejected {len(a2r)}"
        if scene == 'scene1':
            line += f"; of the newly accepted, truth feasible {sum(1 for r in r2a if r['truth_feasible'])}; of the newly rejected, truth infeasible {sum(1 for r in a2r if not r['truth_feasible'])}"
        P(line); res[scene][f'flips_{v}'] = dict(rej_to_acc=len(r2a), acc_to_rej=len(a2r))
    if scene != 'scene1':
        continue
    # particle predictor among the as-logged rejections (the false-refusal question) and over all calls
    rej = [r for r in R if not r['as_logged']['grasp_ok']]; y_rej = [r['truth_feasible'] for r in rej]
    p32 = [r['particle_p32'] for r in rej]; p16 = [r['particle_p16'] for r in rej]
    # single-point predictor: LOPO logistic on reliab features (as logged), the 2026-10-07 recipe; rows from k_scripts/reliab_rows_agent11_scene1_B2.json
    rows = json.load(open(f'{HERE}/k_scripts/reliab_rows_agent11_scene1_B2.json'))
    # align by order: reliab rows are direct target calls in file order of steps.jsonl; map by (parent, clearance, gok) is ambiguous -> rebuild the same features from the variants file instead
    V = {r['call_id']: r for r in json.load(open(f'{HERE}/out/item_J_scene1_variants.json'))['records']}
    S = {s['call_id']: s for s in load_jsonl(rundir('scene1', 'B2') + '/steps.jsonl')}
    def step_of(cid):
        return S[cid[:-2] if cid.endswith('-r') else cid]   # a '-r' call is the first executed attempt after the hypotheses blocked the first act; its step record has the plain id
    C = {c['call_id']: c for c in load_jsonl(rundir('scene1', 'B2') + '/calls.eval.jsonl') if c.get('attempt', 0) == 0}
    def nn_dist(poses_src, c, tgt, layout_nb):
        pp = poses_src
        if tgt not in pp: return 0.0
        t = np.array(pp[tgt][0][:2]); ds = [np.linalg.norm(np.array(pp[n][0][:2]) - t) for n in pp if n not in (tgt, 'basket_1')]
        return float(min(ds)) if ds else 0.0
    def row_for(r, variant):
        c = C[r['call_id']]; s = step_of(r['call_id']); det = V[r['call_id']][variant]['detail'] if variant != 'as_logged_log' else c['stages'][0]['detail']
        f = feats_from_detail(det); f['is_free'] = 1.0 if s.get('clearance_bin') == 'free' else 0.0; f['nn_dist_belief'] = nn_dist(c['plan_poses'], c, r['target'], None)
        return f
    feats = ['mean_idx', 'n_late', 'nn_dist_belief', 'is_free']
    rows_log = [row_for(r, 'as_logged_log') for r in rej]; par = [step_of(r['call_id'])['parent_id'] for r in rej]
    oof_log = lopo(rows_log, feats, par, y_rej)
    a_single = auc([f['mean_idx'] for f in rows_log], y_rej); a_lopo = auc(oof_log, y_rej); a_p32 = auc(p32, y_rej); a_p16 = auc(p16, y_rej)
    b_lopo = float(np.mean((oof_log - np.array(y_rej, float)) ** 2)); b_p32 = float(np.mean((np.array(p32) - np.array(y_rej, float)) ** 2)); b_base = float(np.mean((np.mean(y_rej) - np.array(y_rej, float)) ** 2))
    P(f"   particle check among the {len(rej)} as-logged rejections ({sum(y_rej)} truth feasible): AUC p32 {a_p32:.3f}, p16 {a_p16:.3f} | single-point: mean collision index {a_single:.3f}, LOPO logistic (4 features) {a_lopo:.3f} | Brier p32 {b_p32:.4f}, LOPO {b_lopo:.4f}, base rate {b_base:.4f}")
    P(f"   p32 distribution among rejections: feasible-labelled mean {np.mean([p for p, y in zip(p32, y_rej) if y]):.3f}, infeasible-labelled mean {np.mean([p for p, y in zip(p32, y_rej) if not y]):.3f}; rejections with p32 >= 0.5: {sum(1 for p in p32 if p >= 0.5)}")
    y_all = [r['truth_feasible'] for r in R]; a_all_p32 = auc([r['particle_p32'] for r in R], y_all); a_all_gok = auc([1.0 if r['as_logged']['grasp_ok'] else 0.0 for r in R], y_all); a_all_deb = auc([1.0 if r['neighbours_debiased']['grasp_ok'] else 0.0 for r in R], y_all)
    P(f"   over all {len(R)} calls: AUC for truth feasibility of p32 {a_all_p32:.3f}, of the binary as-logged verdict {a_all_gok:.3f}, of the binary debiased verdict {a_all_deb:.3f}")
    d_auc = a_p32 - a_lopo; d_brier = b_lopo - b_p32
    reading_particle = 'not worth a task-layer slot (dAUC < 0.03 and dBrier < 0.005)' if (d_auc < 0.03 and d_brier < 0.005) else ('false rejections are mostly computable (dAUC >= 0.05)' if d_auc >= 0.05 else 'between the pre-declared thresholds: reported')
    # LOPO under the debiased variant: rejections under variant 3 with the debiased detail features
    rej3 = [r for r in R if not r['neighbours_debiased']['grasp_ok']]; y3 = [r['truth_feasible'] for r in rej3]
    rows3 = []
    for r in rej3:
        f = row_for(r, 'neighbours_debiased')
        c = C[r['call_id']]; bx, by = 0.0096, 0.0011; pp = {n: [list(v[0]), v[1]] for n, v in c['plan_poses'].items()}
        for n in pp:
            if n != r['target'] and n != 'basket_1': pp[n][0][0] -= bx; pp[n][0][1] -= by
        f['nn_dist_belief'] = nn_dist(pp, c, r['target'], None); rows3.append(f)
    par3 = [step_of(r['call_id'])['parent_id'] for r in rej3]; oof3 = lopo(rows3, feats, par3, y3); a3 = auc(oof3, y3)
    P(f"   under the debiased variant: {len(rej3)} rejections, {sum(y3)} false; LOPO logistic AUC {a3:.3f} (as logged {a_lopo:.3f}); single feature mean collision index {auc([f['mean_idx'] for f in rows3], y3):.3f}")
    reading_lopo = 'reliability is learnable (AUC >= 0.7)' if a3 >= 0.7 else ('body capability = computed check + constant (AUC < 0.6)' if a3 < 0.6 else 'between 0.6 and 0.7: reported')
    P(f"   readings: particle check -> {reading_particle}; LOPO under the debiased variant -> {reading_lopo}")
    res['scene1'].update(particle=dict(auc_p32=a_p32, auc_p16=a_p16, auc_single=a_single, auc_lopo=a_lopo, brier_p32=b_p32, brier_lopo=b_lopo, brier_base=b_base, auc_all_p32=a_all_p32, auc_all_gok=a_all_gok, auc_all_debiased=a_all_deb, reading=reading_particle), lopo_debiased=dict(n=len(rej3), false=sum(y3), auc=a3, reading=reading_lopo))
P.save(res)
