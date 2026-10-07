"""D role, check 1: failure class x geometry band for agent v1 B2 (read-only).
Reproduces the classification of docs/capability-agent-results.md Section 3 ("Where the plans fail"):
first class that applies, in order: wrong target; stopped without acting (abstained/infeasible);
stopped ambiguous; side effect only; physical failure with right target (by stage of the failing call).
Truth fields (band, clearance, success, acted_on_wrong, failure_stage) are evaluation-only.
Usage: python3 xtab.py [run_prefix]   (default agent_ ; e.g. agent11_ for in-progress v1.1)
"""
import json, collections, sys
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
PFX = sys.argv[1] if len(sys.argv) > 1 else 'agent_'
BANDS = ['blocked', 'tight', 'near', 'free']

def load(p):
    return [json.loads(l) for l in open(p)]

def classify(plan, steps):
    if plan['success']:
        return 'success', None
    if any(s['acted_on_wrong'] for s in steps):
        return 'wrong_target', None
    if any(s['outcome_agent'] in ('abstained', 'infeasible') for s in steps):
        return 'stopped_no_act', None
    if any(s['outcome_agent'] == 'ambiguous' for s in steps):
        return 'stopped_ambiguous', None
    if all(s['call_success'] for s in steps) and plan['side_effect_violation']:
        return 'side_effect_only', None
    fs = [s for s in steps if not s['call_success']]
    last = fs[-1] if fs else steps[-1]
    which = 'target' if (plan['plan'] == 'direct' or last['call_index'] == 1) else 'neighbour'
    return 'physical', (last['failure_stage'], which)

def run(scene, arm='B2'):
    d = ROOT + f'{PFX}{scene}_{arm}/'
    P = load(d + 'plans.eval.jsonl')
    S = load(d + 'steps.eval.jsonl')
    by = collections.defaultdict(list)
    for s in S:
        by[(s['layout_id'], s['k'], s['plan'])].append(s)
    for v in by.values():
        v.sort(key=lambda s: s['call_index'])
    rows = []
    for p in P:
        st = by[(p['layout_id'], p['k'], p['plan'])]
        c, det = classify(p, st)
        rows.append(dict(layout=p['layout_id'], parent=p['parent_id'], k=p['k'], plan=p['plan'], band=p['band'],
                         clearance=p['clearance'], success=p['success'], cls=c, det=det))
    return rows

if __name__ == '__main__':
    out = {}
    for scene in ['scene1', 'scene2']:
        rows = run(scene)
        print(f'===== {PFX}{scene}_B2: {len(rows)} episodes')
        cls = collections.Counter(r['cls'] for r in rows)
        print('classes:', dict(cls))
        phys = collections.Counter(r['det'] for r in rows if r['cls'] == 'physical')
        print('physical by (stage, which call):', dict(phys))
        # class x band
        print(f"{'band':8s} {'n_ep':>5s} {'succ':>6s} {'rate':>6s} | {'wrong':>5s} {'stop':>5s} {'amb':>4s} {'side':>4s} {'gp_tgt':>6s} {'gp_nb':>5s} {'oth_ph':>6s}")
        tab = {}
        for b in BANDS:
            rb = [r for r in rows if r['band'] == b]
            c = collections.Counter(r['cls'] for r in rb)
            gpt = sum(1 for r in rb if r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'target'))
            gpn = sum(1 for r in rb if r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'neighbour'))
            oth = c['physical'] - gpt - gpn
            tab[b] = dict(n=len(rb), succ=c['success'], wrong=c['wrong_target'], stop=c['stopped_no_act'], amb=c['stopped_ambiguous'],
                          side=c['side_effect_only'], gp_target=gpt, gp_neighbour=gpn, other_phys=oth)
            print(f"{b:8s} {len(rb):5d} {c['success']:6d} {c['success']/len(rb):6.3f} | {c['wrong_target']:5d} {c['stopped_no_act']:5d} {c['stopped_ambiguous']:4d} {c['side_effect_only']:4d} {gpt:6d} {gpn:5d} {oth:6d}")
        # band x plan success
        print('success by band x plan:')
        for b in BANDS:
            line = []
            for pl in ['direct', 'prep_o1', 'prep_o2']:
                rr = [r for r in rows if r['band'] == b and r['plan'] == pl]
                line.append(f"{pl} {sum(r['success'] for r in rr)}/{len(rr)}={sum(r['success'] for r in rr)/len(rr):.3f}")
            print(f'  {b:8s}', ' | '.join(line))
        # grasp-plan-on-target failures by band x plan
        print('grasp_plan(target) failures by band x plan:')
        for b in BANDS:
            print(f'  {b:8s}', {pl: sum(1 for r in rows if r['band'] == b and r['plan'] == pl and r['cls'] == 'physical' and r['det'] == ('grasp_plan', 'target')) for pl in ['direct', 'prep_o1', 'prep_o2']})
        # per-state: direct vs best-of-three (oracle plan choice) vs mean over plans
        st = collections.defaultdict(dict)
        for r in rows:
            st[(r['layout'], r['k'])][r['plan']] = r
        print('per-state upper bounds (states):')
        summ = {}
        for b in BANDS + ['all']:
            ss = [v for v in st.values() if b == 'all' or v['direct']['band'] == b]
            n = len(ss)
            dsucc = sum(v['direct']['success'] for v in ss)
            anys = sum(any(v[p]['success'] for p in v) for v in ss)
            mean_plan = sum(v[p]['success'] for v in ss for p in v) / (3 * n)
            # "direct first, on direct failure try the best prep" == any
            only_prep = sum((not v['direct']['success']) and (v['prep_o1']['success'] or v['prep_o2']['success']) for v in ss)
            both_prep_needed = sum((not v['direct']['success']) and (not v['prep_o1']['success']) and (not v['prep_o2']['success']) for v in ss)
            # direct failed at grasp_plan on target (free to detect), and some prep succeeded
            gp_rescue = sum((not v['direct']['success']) and v['direct']['det'] == ('grasp_plan', 'target') and (v['prep_o1']['success'] or v['prep_o2']['success']) for v in ss)
            # harm: direct succeeds but a prep plan fails
            harm1 = sum(v['direct']['success'] and not v['prep_o1']['success'] for v in ss)
            harm2 = sum(v['direct']['success'] and not v['prep_o2']['success'] for v in ss)
            summ[b] = dict(states=n, direct=dsucc / n, any_plan=anys / n, mean_over_plans=mean_plan,
                           rescued_by_prep=only_prep, none_works=both_prep_needed, gp_direct_then_prep_ok=gp_rescue,
                           direct_ok_prep1_fails=harm1, direct_ok_prep2_fails=harm2)
            print(f"  {b:8s} states {n:3d} direct {dsucc/n:.3f} any-plan {anys/n:.3f} mean-over-plans {mean_plan:.3f} | rescued-by-prep {only_prep} nothing-works {both_prep_needed} (direct gp-fail & prep ok {gp_rescue}) | direct ok but prep_o1 fails {harm1}, prep_o2 fails {harm2}")
        out[scene] = dict(classes=dict(cls), physical={f'{k[0]}|{k[1]}': v for k, v in phys.items()}, class_by_band=tab, per_state=summ)
    json.dump(out, open('/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_D/xtab_' + PFX.strip('_') + '.json', 'w'), indent=1)
