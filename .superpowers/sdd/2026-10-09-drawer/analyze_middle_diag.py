#!/usr/bin/env python3
"""Diagnosis of the middle-level K0 and E-V1 / E-V1b runs (Agent B, 2026-10-09 evening).

Read-only on outputs/pilot/drawer_{k0,ev1,ev1b}_middle/states.jsonl; evaluation-only fields are
read here for the report only. Usage: python3 -I analyze_middle_diag.py [repo root]
"""
import json, sys, statistics as st
from collections import Counter

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
COR = {'top': (-0.17, 0.03, -0.23, 0.22), 'middle': (-0.20, 0.07, -0.23, 0.27)}
RTMP = (-0.26, 0.08, -0.12, 0.06)
R = (-0.40, 0.08, -0.12, 0.30)

def inbox(p, b):
    return b[0] <= p[0] <= b[1] and b[2] <= p[1] <= b[3]

def load(name):
    return [json.loads(l) for l in open(f'{ROOT}/outputs/pilot/{name}/states.jsonl')]

def k0(level='middle'):
    rows = load(f'drawer_k0_{level}')
    valid = [r for r in rows if not r.get('invalid')]
    print(f'== K0 {level}: rows {len(rows)} valid {len(valid)}')
    def tkey(key): return 'q_before' if key == 'w2_before' else 'q_after'
    def wrong(r, key): return abs(r[key]['q_hat'] - r['record']['eval'][tkey(key)]) > 0.05
    for skill in ['open', 'close']:
        rs = [r for r in valid if r['skill'] == skill]
        print(f'-- {skill}: n {len(rs)}')
        for key in ['w2_before', 'w2_after']:
            wr = [r for r in rs if wrong(r, key)]
            grp = [r for r in rs if r['record']['eval'][tkey(key)] < -0.10]
            line = f'   {key}: readings >5 cm off {len(wr)}/{len(rs)}'
            if wr:
                vals = [r[key]['q_hat'] for r in wr]
                line += f' (q_hat of the wrong ones: {min(vals):+.4f}..{max(vals):+.4f}, median {st.median(vals):+.4f}; truth there {min(r["record"]["eval"][tkey(key)] for r in wr):+.4f}..{max(r["record"]["eval"][tkey(key)] for r in wr):+.4f})'
            print(line)
            if grp:
                line = f'      with the drawer truly open (n {len(grp)}): per camera >5 cm off:'
                for cam in ['robot0_eye_in_hand', 'sideview', 'agentview']:
                    n_wr = sum(1 for r in grp if abs(r[key]['per_cam'][cam]['q_hat'] - r['record']['eval'][tkey(key)]) > 0.05)
                    line += f' {cam} {n_wr}/{len(grp)};'
                print(line)
                ncams = Counter(sum(1 for p in r[key]['per_cam'].values() if abs(p['q_hat'] - r['record']['eval'][tkey(key)]) > 0.05) for r in wr)
                print(f'      wrong medians by number of wrong cameras: {dict(ncams)}')
                for rule in ['sideview', 'robot0_eye_in_hand', 'agentview', 'most_open_camera']:
                    ok = 0
                    for r in rs:
                        pc = r[key]['per_cam']
                        est = min(p['q_hat'] for p in pc.values()) if rule == 'most_open_camera' else pc[rule]['q_hat']
                        ok += abs(est - r['record']['eval'][tkey(key)]) <= 0.01
                    print(f'      counterfactual on the recorded per-camera values, rule "{rule}": within 1 cm in {ok}/{len(rs)}')
        if skill == 'open':
            c = Counter()
            for r in rs:
                c[(r['cmd_class'], 'slipped' if r['record']['monitor']['slipped'] else 'no slip',
                   'W2 wrong' if wrong(r, 'w2_after') else 'W2 ok', r['verdict'],
                   'truly open' if r['record']['eval']['is_open'] else 'truly not open')] += 1
            for k, v in sorted(c.items()): print('   ', k, v)
            sl = [r for r in rs if r['record']['monitor']['slipped']]
            print(f'   slipped {len(sl)}: q0 {min(r["q0_truth"] for r in sl):+.4f}..{max(r["q0_truth"] for r in sl):+.4f}; largest q0 without slip {max(r["q0_truth"] for r in rs if not r["record"]["monitor"]["slipped"]):+.4f}; W1 of slipped {min(r["w1_q"] for r in sl):+.3f}..{max(r["w1_q"] for r in sl):+.3f}; truth after {min(r["record"]["eval"]["q_after"] for r in sl):+.4f}..{max(r["record"]["eval"]["q_after"] for r in sl):+.4f}; verdicts {dict(Counter(r["verdict"] for r in sl))}')
            e = sorted(abs(r['eval']['w1_err']) for r in rs if not r['record']['monitor']['slipped'])
            print(f'   W1 |err| without slips: median {e[len(e)//2]:.4f} p90 {e[int(0.9*len(e))]:.4f} max {e[-1]:.4f}; bias {st.mean(r["eval"]["w1_err"] for r in rs if not r["record"]["monitor"]["slipped"]):+.4f}')
            amb = [r for r in rs if r['verdict'] == 'ambiguous']
            print(f'   ambiguous {len(amb)}: W2 wrong {sum(1 for r in amb if wrong(r, "w2_after"))}; W2 inside the ±1 cm band {sum(1 for r in amb if not wrong(r, "w2_after") and abs(r["w2_after"]["q_hat"] + 0.14) < 0.01)}; other {sum(1 for r in amb if not wrong(r, "w2_after") and abs(r["w2_after"]["q_hat"] + 0.14) >= 0.01)}')
            near = [r for r in rs if r['cmd_class'] == 'near_threshold']
            print(f'   near-threshold class: n {len(near)}, ambiguous {sum(1 for r in near if r["verdict"]=="ambiguous")}, slipped {sum(1 for r in near if r["record"]["monitor"]["slipped"])}; share of valid rows {len(near)/len(rs):.3f}')
            print(f'   side effects > 5 cm {sum(1 for r in rs if any(v > 0.05 for v in r["record"]["side_effects"].values()))}, toppled {sum(1 for r in rs if r["record"]["toppled"])}, stalled {sum(r["record"]["monitor"]["stalled"] for r in rs)}, sim s mean {st.mean(r["record"]["sim_seconds"] for r in rs):.2f}')
        else:
            big = [r for r in rs if abs(r['eval']['w1_err']) > 0.05]
            print(f'   verdicts {dict(Counter(r["verdict"] for r in rs))}; slipped {sum(r["record"]["monitor"]["slipped"] for r in rs)}; stalled {sum(r["record"]["monitor"]["stalled"] for r in rs)}; sim s mean {st.mean(r["record"]["sim_seconds"] for r in rs):.2f}')
            print(f'   W1 |err| > 5 cm in {len(big)} rows; all of them have a wrong W2-before reading: {all(wrong(r, "w2_before") for r in big)}; their verdicts {dict(Counter(r["verdict"] for r in big))}')

def ev1(name, level='middle'):
    rows = load(name)
    cor = COR[level]
    print(f'\n== {name}: {len(rows)} states, invalid {sum(1 for r in rows if not r["set_state_ok"])}, with hidden object {sum(1 for r in rows if r["layout"]["hidden"])}')
    steps = Counter(); dest = Counter(); ncor = Counter(); classes = Counter(); reasons = Counter()
    first_ref = 0; final_fail = 0; exec_open = 0; exec_ok = 0; truth_ok = 0; se_counter = []
    place = Counter(); place_rows = []; close_reasons = Counter(); reloc = Counter()
    sweep_fired = 0; task = 0
    for r in rows:
        ch = r['chain']; calls = r['calls']; hid = r['layout']['hidden']
        task += bool(r['eval']['task_success'])
        for s in ch: steps[s['step']] += 1
        if r['blockers']: sweep_fired += 1
        for c in calls:
            if c['skill'] == 'relocate':
                kind = 'corridor' if c.get('corridor') else ('neighbour' if c.get('neighbor') else 'sweep')
                reloc[(kind, 'ok' if c['record']['success'] else 'fail')] += 1
                dest[(kind, 'inside corridor' if inbox(c['dest'], cor) else 'outside corridor')] += 1
        fr = [s for s in ch if s['step'] == 'open_plan_failed']
        if fr:
            first_ref += 1; ncor[len(fr[0].get('corridor_objects', []))] += 1
        opens = [c for c in calls if c['skill'] == 'open']
        if opens:
            last = opens[-1]['record']
            if not last['success'] and last['failure_stage'] == 'open_plan':
                final_fail += 1
                for part in (last['stages'][0].get('detail') or '').split(';'):
                    if ':' in part: reasons[part.split(':', 1)[1].split('@')[0]] += 1
                n0 = len(fr[0].get('corridor_objects', [])) if fr else -1
                cr = [c for c in calls if c['skill'] == 'relocate' and c.get('corridor')]
                if n0 == 0: cls = 'refused with no object in the corridor box'
                elif not cr: cls = 'corridor object present, no relocation possible (no valid placement or plan)'
                elif not cr[-1]['record']['success']: cls = 'the corridor relocation itself failed'
                elif inbox(cr[-1]['dest'], cor): cls = 'the relocated blocker landed inside the corridor again'
                elif n0 >= 2: cls = 'blocker moved out, but 2 or more objects stood in the corridor'
                else: cls = 'blocker moved out, 1 corridor object, still refused'
                classes[cls] += 1
            if last['stages'][0]['ok']:
                exec_open += 1; exec_ok += last['success']
                moved = [o for o, v in last['side_effects'].items() if v > 0.05 and o != hid]
                topp = [t for t in last['toppled'] if t != hid]
                if last['eval']['is_open'] and not moved and not topp: truth_ok += 1
                if moved or topp:
                    se_counter.append((r['state_id'], r['layout']['sweep_band'], moved, topp, round(r['layout']['sweep_clearance'], 3), round(min(r['sweep_clearance'].values()), 3), r['blockers']))
        for c in calls:
            if c['skill'] == 'place_in':
                rec = c['record']; executed = rec.get('failure_stage') in (None, 'release')
                place[('H present' if hid else 'no H', 'executed' if executed else 'refused at ' + str(rec.get('failure_stage')), 'ok' if rec['success'] else 'fail')] += 1
                if executed:
                    x = rec['obj']; post = rec['post_poses'].get(x); pre = rec['pre_poses'].get(x)
                    h_disp = rec['side_effects'].get(hid) if hid else None
                    det = [s.get('detail') for s in rec['stages'] if s['name'] == 'release']
                    place_rows.append((hid is not None, rec['success'], round(post[0][2], 4) if post else None, round(h_disp, 3) if h_disp is not None else None, (det[0] or '')[:80] if det else ''))
            if c['skill'] == 'close' and not c['record']['success']:
                d = c['record']['stages'][0].get('detail') or ''
                close_reasons[d.split(';')[0].split(':')[-1].split('@')[0] if d else c['record']['failure_stage']] += 1
    print('chain steps:', dict(steps), '| sweep rule fired in', sweep_fired, 'states | task success', task)
    print('relocations (kind, outcome):', dict(reloc)); print('relocation destinations vs the level corridor:', dict(dest))
    print(f'first open refusals {first_ref}; objects in the corridor box at that moment: {dict(sorted(ncor.items()))}')
    print(f'final open plan failures {final_fail}:'); [print(f'    {v:3d}  {k}') for k, v in classes.most_common()]
    print('refusal reasons over the pitch/side combinations at the final attempt:', dict(reasons.most_common()))
    print(f'executed opens {exec_open}: executor ok {exec_ok}; truly open with no counter side effect {truth_ok}')
    print('executed opens with a counter side effect (state, band, moved, toppled, planar clearance, 3-D sweep clearance, sweep blockers):'); [print('   ', s) for s in se_counter]
    print('place_in:'); [print(f'    {v:3d}  {k}') for k, v in sorted(place.items())]
    print('executed place_in rows (H present, success, X final z, H displacement, release detail):')
    for p in sorted(place_rows, key=lambda t: (not t[0], t[1])): print('   ', p)
    print('close refusals by first reason:', dict(close_reasons))

if __name__ == '__main__':
    k0('middle')
    ev1('drawer_ev1_middle'); ev1('drawer_ev1b_middle')
