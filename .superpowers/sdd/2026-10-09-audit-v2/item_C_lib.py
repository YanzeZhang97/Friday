"""Replay helpers shared by items E and I (the same machinery as item C, factored out)."""
import json, math, collections
from audit_lib import *
PRI = json.load(open('/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/priors_v1.json'))
import numpy as np

def parse_key(key):
    r, _, c = key.partition('|'); d = {}
    for kv in (c.split(',') if c else []):
        k, _, v = kv.partition('='); d[k] = v
    return r, d

_rows = {}
def prior_row(key):
    """(routine, json of the matched prior row's condition) for a key, as capability.prior_for matches it."""
    if key in _rows:
        return _rows[key]
    r, cond = parse_key(key); best, bn = None, -1
    for e in PRI['entries']:
        if e['routine'] != r:
            continue
        c = e.get('condition', {})
        if all(k in cond and str(cond[k]) == str(v) for k, v in c.items()) and len(c) > bn:
            best, bn = e, len(c)
    _rows[key] = (r, json.dumps(best.get('condition', {}), sort_keys=True), float(best['p'])); return _rows[key]

def prior_p(key):
    return prior_row(key)[2]

def stream(scene, arm='B2'):
    """(key, y, w, p_before_logged, parent, state_index) in run order."""
    out = []
    for s in load_jsonl(rundir(scene, arm) + '/steps.jsonl'):
        for u in s['updates']:
            out.append((u['key'], 1.0 if u['success'] else 0.0, float(u['weight']), float(u['p_before']), s['parent_id'], int(s['state_index'])))
    return out

def replay_with(seq, prior_of, n0, weight_of=None):
    """Sequential Beta replay. Returns (p_before, y, state_index, key) per update."""
    tab = {}; out = []
    for k, y, w, pb, par, si in seq:
        if weight_of is not None:
            w = weight_of(k, w)
        p0 = prior_of(k); a, b = tab.get(k) or (p0 * n0, (1 - p0) * n0)
        out.append((a / (a + b), y, si, k)); tab[k] = (a + w * y, b + w * (1 - y))
    return out

def bins_of(pts):
    p = np.array([x[0] for x in pts]); y = np.array([x[1] for x in pts])
    brier = float(np.mean((p - y) ** 2)); idx = np.clip(np.floor(10 * p + 1e-9).astype(int), 0, 9); bins = []
    for i in range(10):
        m = idx == i
        if m.sum() >= 20:
            bins.append((i / 10, int(m.sum()), float(p[m].mean()), float(y[m].mean())))
    fails = sum(1 for b in bins if abs(b[2] - b[3]) > 0.10 + 1e-9)
    return brier, bins, fails
