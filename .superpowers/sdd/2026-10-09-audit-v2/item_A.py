"""Item A: power table (paired discordance, sd, 95 % half-width, MDE80) per k = 1 arm against B2 on the k = 0 pairs; per state and direct-only;
E's natural metric on the confusable different-bin sub-population; the per-class testability table. python3 -I item_A.py"""
import sys, os, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from audit_lib import *
P = Log('item_A'); res = {}
EXPECT = {('scene1', 'B2-frozen'): dict(diff=0.054, disc=0.137, sd=0.366, hw=0.039, mde=0.056), ('scene2', 'B2-frozen'): dict(diff=0.042, disc=0.097, sd=0.309, hw=0.050, mde=0.072)}
for scene in SCENES:
    b2 = episodes(scene, 'B2')
    for arm in K1_ARMS:
        a = episodes(scene, arm); keys = common_keys(b2, a); n = len(keys)
        s2 = np.array([b2[k]['success'] for k in keys]); sa = np.array([a[k]['success'] for k in keys]); d = s2 - sa
        b = int(((s2 == 1) & (sa == 0)).sum()); c = int(((s2 == 0) & (sa == 1)).sum()); disc = (b + c) / n; diff = float(d.mean())
        sd_pop = math.sqrt(max(disc - diff * diff, 0.0)); sd1 = float(d.std(ddof=1)); lo, hi = cluster_boot_mean(d, [b2[k]['parent'] for k in keys])
        st = collections.defaultdict(lambda: [[], []])
        for k in keys:
            st[(k[0], k[1])][0].append(b2[k]['success']); st[(k[0], k[1])][1].append(a[k]['success'])
        ds = np.array([np.mean(v[0]) - np.mean(v[1]) for v in st.values()])
        dk = [k for k in keys if k[2] == 'direct']; dd = np.array([b2[k]['success'] - a[k]['success'] for k in dk])
        row = dict(n=n, pB2=float(s2.mean()), pArm=float(sa.mean()), diff=diff, ci=(lo, hi), b=b, c=c, disc=disc, sd_pop=sd_pop, sd_n1=sd1,
                   hw95_now=hw95(sd1, n), mde80_now=mde80(sd1, n), mde80={m: mde80(sd1, m) for m in (144, 336, 432, 1008, 2000)},
                   n_for_80={e: math.ceil((2.8 * sd1 / e) ** 2) for e in (0.02, 0.03, 0.05)},
                   per_state=dict(n=len(ds), diff=float(ds.mean()), sd=float(ds.std(ddof=1)), mde80_now=mde80(float(ds.std(ddof=1)), len(ds))),
                   direct=dict(n=len(dk), diff=float(dd.mean()), disc=float((dd != 0).mean()), sd=float(dd.std(ddof=1)), mde80_now=mde80(float(dd.std(ddof=1)), len(dk))))
        res[f'{scene}/{arm}'] = row
        P(f"{scene} {arm:15s} n={n} pB2={row['pB2']:.3f} pArm={row['pArm']:.3f} diff={diff:+.3f} CI[{lo:+.3f},{hi:+.3f}] b={b} c={c} disc={disc:.3f} sd={sd1:.3f} (pop {sd_pop:.3f}) hw95={row['hw95_now']:.3f} MDE80={row['mde80_now']:.3f} | MDE80@k3({N3[scene]})={row['mde80'][N3[scene]]:.3f} @2000={row['mde80'][2000]:.3f} | n80 0.02/0.03/0.05={row['n_for_80'][0.02]}/{row['n_for_80'][0.03]}/{row['n_for_80'][0.05]} | per-state n={row['per_state']['n']} diff={row['per_state']['diff']:+.3f} MDE80={row['per_state']['mde80_now']:.3f} | direct n={row['direct']['n']} diff={row['direct']['diff']:+.3f} disc={row['direct']['disc']:.3f} MDE80={row['direct']['mde80_now']:.3f}")
        if (scene, arm) in EXPECT:
            e = EXPECT[(scene, arm)]
            ok = abs(diff - e['diff']) <= 0.001 and abs(disc - e['disc']) <= 0.001 and abs(sd_pop - e['sd']) <= 0.002 and abs(hw95(sd_pop, n) - e['hw']) <= 0.002 and abs(mde80(sd_pop, n) - e['mde']) <= 0.002
            P(f"   replication (R/M; diff, disc, sd_pop, hw95, MDE80 with sd_pop): {'OK' if ok else 'MISMATCH'}; expected {e}; got diff {diff:+.3f} disc {disc:.3f} sd_pop {sd_pop:.3f} hw {hw95(sd_pop, n):.3f} mde {mde80(sd_pop, n):.3f}")
P('')
P('== E natural metric: questions per step and confirmed-at-start, B2 vs B2-noproactive on common k = 0 steps; sub-population = called object in the confusable pair with different shape bins (ketchup_1 ~ tomato_sauce_1)')
PAIR = {'ketchup_1', 'tomato_sauce_1'}
for scene in SCENES:
    sb = {s['call_id']: s for s in load_jsonl(rundir(scene, 'B2') + '/steps.jsonl') if s['k'] == 0}
    sn = {s['call_id']: s for s in load_jsonl(rundir(scene, 'B2-noproactive') + '/steps.jsonl')}
    common = sorted(c for c in sn if c in sb); sub = [c for c in common if sb[c]['target'] in PAIR]
    for name, cs in (('all k=0 steps', common), ('pair sub-population', sub)):
        if not cs:
            P(scene, name, 'n=0'); continue
        q = np.array([sb[c]['questions'] - sn[c]['questions'] for c in cs], float); par = [sb[c]['parent_id'] for c in cs]
        conf_b = np.array([sb[c]['status_home'] == 'confirmed' for c in cs], float); conf_n = np.array([sn[c]['status_home'] == 'confirmed' for c in cs], float)
        lo, hi = cluster_boot_mean(q, par)
        res[f'{scene}/E-metric/{name}'] = dict(n=len(cs), q_b2=float(np.mean([sb[c]['questions'] for c in cs])), q_nopro=float(np.mean([sn[c]['questions'] for c in cs])), diff=float(q.mean()), ci=(lo, hi), sd=float(q.std(ddof=1)), mde80_now=mde80(float(q.std(ddof=1)), len(cs)) if len(cs) > 1 else None, confirmed_b2=float(conf_b.mean()), confirmed_nopro=float(conf_n.mean()), targets=sorted({sb[c]['target'] for c in cs}))
        r = res[f'{scene}/E-metric/{name}']
        P(f"{scene} [{name}] n_steps={r['n']} targets={r['targets']} questions/step B2={r['q_b2']:.3f} nopro={r['q_nopro']:.3f} diff={r['diff']:+.3f} CI[{lo:+.3f},{hi:+.3f}] sd={r['sd']:.3f} MDE80@n={r['mde80_now'] if r['mde80_now'] is None else round(r['mde80_now'], 3)} | confirmed-at-start B2={r['confirmed_b2']:.3f} nopro={r['confirmed_nopro']:.3f}")
P('')
P('== per-class testability (rule of the pre-declaration, Section 1): predicted |effect| >= MDE80 at n(k=1) -> testable at k=1; >= MDE80 at n(k=3) -> at k=3; else not testable')
for scene in SCENES:
    fr = res[f'{scene}/B2-frozen']; npo = res[f'{scene}/B2-noproactive']; n1 = fr['n']; n3 = N3[scene]
    def verdict(eff, sd):
        if sd is None or sd == 0:
            return 'no variance'
        m1, m3 = mde80(sd, n1), mde80(sd, n3)
        return ('testable at k=1' if abs(eff) >= m1 else 'testable at k=3' if abs(eff) >= m3 else 'not testable') + f' (MDE80 k1 {m1:.3f}, k3 {m3:.3f})'
    P(f"{scene} T+B (B2 - B2-frozen, success): effect {fr['diff']:+.3f} -> {verdict(fr['diff'], fr['sd_n1'])}")
    P(f"{scene} B alone (decision level): 0 by the code (Act.success read by no decision branch) -> not testable as a decision quantity; content judged in item C")
    P(f"{scene} T alone: the share of the frozen effect attributed to decision divergences by item F (pending)")
    P(f"{scene} E (B2 - B2-noproactive, success): effect {npo['diff']:+.3f} -> {verdict(npo['diff'], npo['sd_n1'])}")
    em = res.get(f'{scene}/E-metric/pair sub-population')
    if em:
        m1, m3 = mde80(em['sd'], em['n']), mde80(em['sd'], 3 * em['n'])
        v = 'testable at k=1' if abs(em['diff']) >= m1 else 'testable at k=3' if abs(em['diff']) >= m3 else 'not testable'
        P(f"{scene} E natural metric (questions/step on the pair sub-population, own n={em['n']}, k=3 equivalent {3*em['n']}): effect {em['diff']:+.3f} -> {v} (MDE80 at own n {m1:.3f}, at 3n {m3:.3f})")
    P(f"{scene} P: from item K's composition residual (pending)")
P.save(res)
