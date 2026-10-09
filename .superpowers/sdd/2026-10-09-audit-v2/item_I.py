"""Item I: uniform-rule offline replay on v1.1 data. Replayable: (i) every update weight set to 1. Proxy for (iv): B2-noproactive (items A, B).
Statistics: prequential Brier and E-4 bins of the weight-1 replay against as-is; a decision proxy at every doubt step's first action (scores of the marked
check, the first view (tier S, A-S) and the question recomputed under the as-is and the weight-1 table states at that moment). python3 -I item_I.py"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
from item_C_lib import prior_p, parse_key, replay_with, bins_of, PRI
P = Log('item_I'); res = {}
N0 = 10.0
COST = PRI['costs_s']
def n_cands_bin(n):
    return '1' if n <= 1 else ('2' if n == 2 else '3+')
class Table:
    def __init__(self):
        self.t = {}
    def p(self, key):
        a, b = self.t.get(key) or (prior_p(key) * N0, (1 - prior_p(key)) * N0); return a / (a + b)
    def update(self, key, y, w):
        a, b = self.t.get(key) or (prior_p(key) * N0, (1 - prior_p(key)) * N0); self.t[key] = (a + w * y, b + w * (1 - y))
def key(routine, cond):
    return routine + '|' + ','.join(f'{k}={v}' for k, v in sorted(cond.items()))
def scores(tab, status, name_class, nbin, all_visible, tier):
    p0 = tab.p(key('GroundHome.right', {'status': status, 'name_class': name_class}))
    out = {}
    cond = {'n_cands': nbin, 'all_visible': all_visible}
    out['VerifyMarked'] = (tab.p(key('VerifyMarked.resolves', cond)) * tab.p(key('VerifyMarked.right', cond)) - p0) / COST['VerifyMarked']
    out['ObserveView'] = (tab.p(key('ObserveView.resolves', {'tier': tier})) * tab.p(key('ObserveView.right', {'tier': tier})) - p0) / COST['ObserveView']
    out['AskUser'] = (tab.p(key('AskUser.right', {})) - p0) / COST['AskUser']
    pos = {k: v for k, v in out.items() if v > 0}
    top = max(pos, key=pos.get) if pos else 'AskUser'
    return top, out
for scene in SCENES:
    S = load_jsonl(rundir(scene, 'B2') + '/steps.jsonl')
    wdist = collections.Counter(round(u['weight'], 3) for s in S for u in s['updates'])
    P(f"== {scene}: update weight distribution {dict(sorted(wdist.items()))}")
    asis, uni = Table(), Table()
    n_doubt = 0; validated = collections.Counter(); flips = 0; ambiguous = 0; flip_pairs = collections.Counter(); first_routine = collections.Counter()
    for s in S:
        if s['status_home'] in ('contested', 'unverified') and s['actions']:
            n_doubt += 1; a0 = s['actions'][0]; r0 = a0['routine']; first_routine[r0] += 1
            res0 = a0.get('result') if isinstance(a0.get('result'), dict) else {}
            name_class = 'confusable_unbound' if (s.get('shape_prior') is None and False) else 'plain'   # name_class only matters for status confirmed; doubts use the status rows
            # the number of live, markable candidates (decide.py's n_live): the marked check logs it as n_cands; a which-question marks exactly those candidates
            # (len(letters)); for a view first it is unknown and both n_cands_home and n_cands_home - 1 are tried
            if r0 == 'VerifyMarked' and str(res0.get('n_cands')) in ('1', '2', '3+'):
                nbins = [str(res0.get('n_cands'))]
            elif r0 == 'AskUser' and isinstance(res0.get('letters'), list) and res0.get('letters'):
                nbins = [n_cands_bin(len(res0['letters']))]
            else:
                nbins = sorted({n_cands_bin(int(s.get('n_cands_home') or 0)), n_cands_bin(max(1, int(s.get('n_cands_home') or 1) - 1))})
            av_options = [bool(res0.get('all_visible'))] if (r0 == 'VerifyMarked' and res0.get('all_visible') is not None) else [True, False]
            tier = str(res0.get('tier')) if (r0 == 'ObserveView' and res0.get('tier')) else (str((a0.get('params') or {}).get('tier')) if r0 == 'ObserveView' and (a0.get('params') or {}).get('tier') else 'S')
            tops_a = {scores(asis, s['status_home'], name_class, nb, av, tier)[0] for av in av_options for nb in nbins}
            tops_u = {scores(uni, s['status_home'], name_class, nb, av, tier)[0] for av in av_options for nb in nbins}
            # validation of the proxy: the as-is recomputed top must include the logged first routine (search views and ActRaised are not scored here)
            if r0 in ('VerifyMarked', 'ObserveView', 'AskUser') and not (a0.get('params') or {}).get('search'):
                validated['match' if r0 in tops_a else 'mismatch'] += 1
                if r0 not in tops_a and validated['mismatch'] <= 3:
                    P(f"   proxy mismatch example: {s['call_id']} status {s['status_home']} n_cands_home {s['n_cands_home']} nbins {nbins} logged {r0} recomputed {sorted(tops_a)} scores {scores(asis, s['status_home'], name_class, nbins[0], av_options[0], tier)[1]} logged p_r {a0.get('p_r')} score {a0.get('score')}")
            if len(tops_a) == 1 and len(tops_u) == 1:
                if tops_a != tops_u:
                    flips += 1; flip_pairs[(next(iter(tops_a)), next(iter(tops_u)))] += 1
            elif tops_a != tops_u:
                ambiguous += 1
        for u in s['updates']:
            y = 1.0 if u['success'] else 0.0; asis.update(u['key'], y, float(u['weight'])); uni.update(u['key'], y, 1.0)
    # prediction level
    seq = [(u['key'], 1.0 if u['success'] else 0.0, float(u['weight']), float(u['p_before']), s['parent_id'], int(s['state_index'])) for s in S for u in s['updates']]
    b_as, bins_as, f_as = bins_of(replay_with(seq, prior_p, N0)); b_un, bins_un, f_un = bins_of(replay_with(seq, prior_p, N0, weight_of=lambda k, w: 1.0))
    # final table differences
    diffs = sorted(((k, asis.p(k), uni.p(k)) for k in set(asis.t) | set(uni.t)), key=lambda x: -abs(x[1] - x[2]))[:6]
    res[scene] = dict(doubts=n_doubt, first_routine=dict(first_routine), proxy_validation=dict(validated), flips=flips, flip_pairs={str(k): v for k, v in flip_pairs.items()}, ambiguous=ambiguous,
                      flip_share=flips / n_doubt if n_doubt else None, brier_asis=b_as, brier_uniform=b_un, failing_asis=f_as, failing_uniform=f_un, largest_final_differences=diffs, weights=dict(sorted(wdist.items())))
    P(f"   doubts {n_doubt}; logged first routines {dict(first_routine)}; proxy validation (recomputed as-is top contains the logged routine) {dict(validated)}")
    P(f"   decision flips as-is vs weight-1 (unambiguous) {flips} ({flips/n_doubt:.4f} of doubts) {dict(flip_pairs)}; ambiguous (depends on the unknown all_visible or n_live) {ambiguous}")
    P(f"   prediction level: prequential Brier as-is {b_as:.4f} vs weight-1 {b_un:.4f} (delta {b_un-b_as:+.4f}); E-4 failing bins {f_as} vs {f_un}")
    P(f"   largest final-table differences (key, as-is p, weight-1 p): {[(k, round(a, 3), round(b, 3)) for k, a, b in diffs]}")
    reading = ('C3 not testable at k=1 in the living room at the prediction and decision level (flips < 1 % and |dBrier| < 0.005)' if (flips / n_doubt < 0.01 and abs(b_un - b_as) < 0.005) else f'distinguishable: flips {flips/n_doubt:.3f} of doubts is the predicted effect for C3 (compare with MDE80)')
    res[scene]['reading'] = reading; P(f"   reading: {reading}")
P.save(res)
