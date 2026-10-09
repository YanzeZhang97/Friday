"""Item B: B2 against each k = 1 arm on the k = 0 pairs: paired mean and median differences of success, total time, agent time, questions
(cluster-bootstrap CIs; M's normal CIs for the replication); the lambda appendix; the exact replication of P's lambda_frozen.py procedure; the medians
against the v1.1 report. python3 -I item_B.py"""
import sys, os, math, random, statistics as st, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_B'); res = {}
REPORT_MEDIANS = {'scene1': {'B2': 46.5, 'B2-frozen': 37.725, 'B2-fixed': 44.15, 'B2-noproactive': 46.45, 'B2-noobserve': 43.85, 'B2-noverify': 46.4, 'B2-noask': 1.5, 'B2_agent': 30.6, 'B2-frozen_agent': 10.65, 'B2-fixed_agent': 8.9},
                  'scene2': {'B2': 30.175, 'B2-frozen': 29.85, 'B2-fixed': 29.975, 'B2-noproactive': 30.075, 'B2-noobserve': 30.0, 'B2-noverify': 29.9, 'B2-noask': 15.275, 'B2_agent': 0.3, 'B2-frozen_agent': 0.3, 'B2-fixed_agent': 0.3}}
M_EXPECT = {('scene1', 'B2-frozen'): {'success': (0.054, 0.014, 0.093), 'time': (-0.9, -2.5, 0.7), 'questions': (0.128, 0.087, 0.169)},
            ('scene1', 'B2-noproactive'): {'success': (-0.003, -0.027, 0.021), 'time': (-0.8, -1.6, -0.0), 'questions': (-0.012, -0.030, 0.007)},
            ('scene2', 'B2-frozen'): {'success': (0.042, -0.009, 0.092), 'time': (-0.5, -1.8, 0.9), 'questions': (0.049, 0.008, 0.089)},
            ('scene2', 'B2-noproactive'): {'success': (0.014, -0.033, 0.061), 'time': (-0.0, -1.4, 1.3), 'questions': (0.028, -0.011, 0.066)}}
P_EXPECT = {('scene1', 'B2-frozen'): {30: (0.084, 0.018, 0.150), 60: (0.069, 0.022, 0.118), 150: (0.060, 0.017, 0.102), 300: (0.057, 0.018, 0.099), 1000: (0.054, 0.015, 0.096), 'succ': (0.054, 0.015, 0.095), 'dtime': -0.9},
            ('scene1', 'B2-fixed'): {30: (0.536, 0.421, 0.656), 60: (0.286, 0.216, 0.359), 150: (0.136, 0.084, 0.189), 300: (0.086, 0.035, 0.136), 1000: (0.051, 0.001, 0.100), 'succ': (0.036, -0.012, 0.086), 'dtime': -15.0},
            ('scene1', 'B2-noproactive'): {30: (0.024, -0.002, 0.052), 60: (0.010, -0.012, 0.037), 150: (0.002, -0.021, 0.030), 300: (-0.000, -0.025, 0.028), 1000: (-0.002, -0.026, 0.025), 'succ': (-0.003, -0.027, 0.024), 'dtime': -0.8},
            ('scene2', 'B2-frozen'): {30: (0.058, -0.006, 0.115), 60: (0.050, -0.006, 0.100), 150: (0.045, -0.006, 0.094), 300: (0.043, -0.010, 0.092), 1000: (0.042, -0.012, 0.091), 'succ': (0.042, -0.014, 0.090), 'dtime': -0.5},
            ('scene2', 'B2-fixed'): {30: (0.352, 0.186, 0.527), 60: (0.214, 0.114, 0.318), 150: (0.131, 0.067, 0.200), 300: (0.104, 0.043, 0.168), 1000: (0.085, 0.024, 0.146), 'succ': (0.076, 0.021, 0.139), 'dtime': -8.3},
            ('scene2', 'B2-noproactive'): {30: (0.015, -0.039, 0.068), 60: (0.015, -0.033, 0.059), 150: (0.014, -0.032, 0.058), 300: (0.014, -0.035, 0.057), 1000: (0.014, -0.034, 0.057), 'succ': (0.014, -0.035, 0.056), 'dtime': -0.0}}

def p_procedure(b2, a, keys):
    """P's lambda_frozen.py, step for step: rows grouped by parent in sorted-key order; random.Random(20261008); 4000 resamples of parents; the same rng
    runs through value_s 30, 60, 150, 300, 1000 and then the success-only CI."""
    byp = collections.defaultdict(list)
    for k in keys:
        byp[b2[k]['parent']].append((b2[k]['success'] - a[k]['success'], b2[k]['time'] - a[k]['time']))
    parents = sorted(byp); rows = [x for p in parents for x in byp[p]]
    rng = random.Random(20261008); B = 4000; out = {}
    for value_s in (30, 60, 150, 300, 1000):
        lam = 1.0 / value_s; pt = st.mean([x[0] - lam * x[1] for x in rows]); boots = []
        for _ in range(B):
            samp = [rng.choice(parents) for _ in parents]
            boots.append(st.mean([x[0] - lam * x[1] for p in samp for x in byp[p]]))
        boots.sort(); out[value_s] = (pt, boots[int(0.025 * B)], boots[int(0.975 * B) - 1])
    boots = []
    for _ in range(B):
        samp = [rng.choice(parents) for _ in parents]
        boots.append(st.mean([x[0] for p in samp for x in byp[p]]))
    boots.sort(); out['succ'] = (st.mean([x[0] for x in rows]), boots[int(0.025 * B)], boots[int(0.975 * B) - 1])
    out['dtime'] = st.mean([x[1] for x in rows])
    return out

for scene in SCENES:
    b2 = episodes(scene, 'B2')
    for arm in K1_ARMS + SWEEP:
        a = episodes(scene, arm); keys = common_keys(b2, a); row = {}
        P(f"== {scene} B2 vs {arm}: {len(keys)} pairs (k = 0)")
        for field, unit in (('success', ''), ('time', ' s'), ('agent_time', ' s'), ('questions', '')):
            r = paired(b2, a, field, keys); row[field] = r
            P(f"   {field:10s} mean diff {r['mean']:+.3f}{unit} CI[{r['ci'][0]:+.3f},{r['ci'][1]:+.3f}] (normal [{r['normal_ci'][0]:+.3f},{r['normal_ci'][1]:+.3f}], sd {r['sd']:.3f}) | median diff {r['median_diff']:+.3f}{unit} | medians B2 {r['median_a']:.3f} arm {r['median_b']:.3f} | means B2 {r['mean_a']:.3f} arm {r['mean_b']:.3f}")
            if (scene, arm) in M_EXPECT and field in M_EXPECT[(scene, arm)]:
                e = M_EXPECT[(scene, arm)][field]; tol = 0.1 if field == 'time' else 0.001
                ok = abs(r['mean'] - e[0]) <= tol and abs(r['normal_ci'][0] - e[1]) <= tol * 10 and abs(r['normal_ci'][1] - e[2]) <= tol * 10
                P(f"      replication of M (lambda_value.txt; point ±{tol}, normal CI ±{tol*10}): {'OK' if ok else 'MISMATCH'} expected {e}")
        for key, expv in ((arm, REPORT_MEDIANS[scene].get(arm)), ('B2', REPORT_MEDIANS[scene]['B2']), (arm + '_agent', REPORT_MEDIANS[scene].get(arm + '_agent')), ('B2_agent', REPORT_MEDIANS[scene]['B2_agent'])):
            if expv is None:
                continue
            got = row['agent_time' if key.endswith('_agent') else 'time']['median_b' if key.startswith(arm) else 'median_a']
            P(f"      report median check {key}: report {expv} got {got:.3f} {'OK' if abs(got - expv) < 0.0005 else 'MISMATCH'}")
        row['V'] = {}
        for sec in (60, 150, 300, 1000):
            lam = 1.0 / sec
            d = np.array([(b2[k]['success'] - lam * b2[k]['time']) - (a[k]['success'] - lam * a[k]['time']) for k in keys]); lo, hi = cluster_boot_mean(d, [b2[k]['parent'] for k in keys])
            row['V'][sec] = (float(d.mean()), lo, hi)
            P(f"   appendix V = success - time/{sec}s: mean diff {d.mean():+.3f} CI[{lo:+.3f},{hi:+.3f}]")
        if (scene, arm) in P_EXPECT:
            pp = p_procedure(b2, a, keys); e = P_EXPECT[(scene, arm)]; bad = []
            for kk in (30, 60, 150, 300, 1000, 'succ'):
                g = pp[kk]; x = e[kk]
                if not (abs(g[0] - x[0]) <= 0.0015 and abs(g[1] - x[1]) <= 0.0015 and abs(g[2] - x[2]) <= 0.0015):
                    bad.append((kk, tuple(round(v, 3) for v in g), x))
            if abs(pp['dtime'] - e['dtime']) > 0.1:
                bad.append(('dtime', round(pp['dtime'], 2), e['dtime']))
            row['P_replication'] = dict(ok=not bad, mismatches=bad, got={str(k): v for k, v in pp.items()})
            P(f"   replication of P (lambda_frozen.txt, seed 20261008, same procedure): {'OK' if not bad else 'MISMATCH ' + str(bad)}; mean d_time {pp['dtime']:+.2f} s")
        res[f'{scene}/{arm}'] = row
P('')
P('== reading (pre-declared): mean vs median total-time difference B2 - B2-frozen and B2 - B2-fixed')
for scene in SCENES:
    for arm in ('B2-frozen', 'B2-fixed'):
        r = res[f'{scene}/{arm}']['time']
        dmed = r['median_a'] - r['median_b']   # E-5 compares the two arms' medians; the median of the paired differences is a different statistic, reported beside it
        sign = 'confirmed: mean CI includes 0 or lies below it while the difference of medians is positive' if (r['ci'][0] <= 0 and dmed > 0) else ('both positive' if r['mean'] > 0 and dmed > 0 else 'both non-positive' if r['mean'] <= 0 and dmed <= 0 else 'other')
        P(f"{scene} {arm}: mean {r['mean']:+.2f} s CI[{r['ci'][0]:+.2f},{r['ci'][1]:+.2f}]; medians B2 {r['median_a']:.3f} vs arm {r['median_b']:.3f} (difference of medians {dmed:+.3f}); median of the paired differences {r['median_diff']:+.3f} -> {sign}")
P.save(res)
