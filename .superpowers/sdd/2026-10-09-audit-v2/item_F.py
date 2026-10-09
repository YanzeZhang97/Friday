"""Item F: frozen-arm decision audit. B2 vs B2-frozen on the common k = 0 steps: where the action sequences diverge, why (table / starting status /
cascade), and what share of the episodes whose success differs contain a table-caused divergence. python3 -I item_F.py"""
import sys, os, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_F'); res = {}
def sig(a):
    pr = a.get('params') or {}
    return (a['routine'], pr.get('kind'), pr.get('view'), bool(pr.get('search')))
for scene in SCENES:
    sb = {s['call_id']: s for s in load_jsonl(rundir(scene, 'B2') + '/steps.jsonl') if s['k'] == 0}
    sf = {s['call_id']: s for s in load_jsonl(rundir(scene, 'B2-frozen') + '/steps.jsonl')}
    eb = episodes(scene, 'B2'); ef = episodes(scene, 'B2-frozen')
    common = sorted(c for c in sf if c in sb)
    cls = collections.Counter(); pairs = collections.Counter(); ep_class = collections.defaultdict(set); details = []
    for c in common:
        b, f = sb[c], sf[c]; ep = (b['layout_id'], b['k'], b['plan'])
        A, F = [sig(a) for a in b['actions']], [sig(a) for a in f['actions']]
        j = next((i for i in range(min(len(A), len(F))) if A[i] != F[i]), None)
        if j is None and len(A) != len(F):
            j = min(len(A), len(F))
        if j is None:
            k, code = 'iv none', 'iv'
        elif b['status_home'] != f['status_home'] or b['n_cands_home'] != f['n_cands_home']:
            k, code = 'ii start differs', 'ii'
        elif j == 0:
            k, code = 'i table (first action)', 'i'
        else:
            k, code = 'iii cascade (later action)', 'iii'
        cls[k] += 1; ep_class[ep].add(code)
        if j is not None:
            ab = b['actions'][j] if j < len(b['actions']) else None; af = f['actions'][j] if j < len(f['actions']) else None
            pairs[(code, (ab or {}).get('routine', 'END'), (af or {}).get('routine', 'END'))] += 1
            if k.startswith('i ') and len(details) < 6:
                details.append((c, b['status_home'], (ab['routine'], ab.get('p_r'), ab.get('score')), (af['routine'] if af else None, (af or {}).get('p_r'), (af or {}).get('score'))))
    # outcome attribution
    diff_eps = [k for k in common_keys(eb, ef) if eb[k]['success'] != ef[k]['success']]
    with_i = sum(1 for e in diff_eps if 'i' in ep_class.get(e, set()))
    with_any = sum(1 for e in diff_eps if ep_class.get(e, set()) - {'iv'}); with_ii = sum(1 for e in diff_eps if 'ii' in ep_class.get(e, set())); with_iii = sum(1 for e in diff_eps if 'iii' in ep_class.get(e, set()))
    share = with_i / len(diff_eps) if diff_eps else float('nan')
    reading = 'supported (>= 0.8)' if share >= 0.8 else ('mostly (0.5-0.8)' if share >= 0.5 else 'the deficit arises mainly outside the decision rule (< 0.5)')
    res[scene] = dict(common_steps=len(common), classes=dict(cls), first_divergent_pairs={str(k): v for k, v in pairs.most_common()}, episodes_success_differs=len(diff_eps), with_table_divergence=with_i, with_any_divergence=with_any, share_table=share, reading=reading, examples=details)
    P(f"== {scene}: common k=0 steps {len(common)}; divergence classes {dict(cls)}")
    P(f"   first divergent action pairs (class, B2 routine -> frozen routine): {pairs.most_common(12)}")
    P(f"   examples of class i: {details[:4]}")
    P(f"   episodes whose success differs: {len(diff_eps)} (B2 better in {sum(1 for e in diff_eps if eb[e]['success'] > ef[e]['success'])}); with a table-caused (class i) divergence {with_i} ({share:.2f}); with a start-differs (ii) divergence {with_ii}; with a cascade (iii) {with_iii}; with any divergence {with_any} -> {reading}")
P.save(res)
