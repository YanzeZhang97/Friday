"""Item D: label-free verdict agreement, living-room version of K0. Witnesses from the final verdict's evidence: W_stage (physical.placed), W_wrist
(vlm_yesno_wrist answer), W_identity (agreement: status confirmed). Ambiguity = share of executed attempts with an ambiguous final verdict.
Evaluation-only: steps.eval call_success. python3 -I item_D.py"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_lib import *
P = Log('item_D'); res = {}
def analyse(scene, arms, label):
    c = collections.Counter(); n_exec = 0; n_amb = 0
    for arm in arms:
        SE = {s['call_id']: s for s in load_jsonl(rundir(scene, arm) + '/steps.eval.jsonl')}
        for s in load_jsonl(rundir(scene, arm) + '/steps.jsonl'):
            if not s.get('acted'):
                continue
            n_exec += 1; v = s.get('verdict') or {}
            if s.get('outcome_agent') == 'ambiguous':
                n_amb += 1
            ev = {e['kind']: e['payload'] for e in v.get('evidence', [])}
            placed = ev.get('physical', {}).get('placed'); wrist = ev.get('vlm_yesno_wrist', {}).get('answer'); ident = ev.get('agreement', {}).get('status')
            truth = bool(SE[s['call_id']]['call_success']); out = s.get('outcome_agent')
            if placed is not None and wrist in ('yes', 'no'):
                c[('stage_wrist', bool(placed), wrist)] += 1
            if placed is not None:
                c[('stage_truth', bool(placed), truth)] += 1
            if wrist in ('yes', 'no'):
                c[('wrist_truth', wrist, truth)] += 1
            if ident is not None:
                c[('ident_truth', ident == 'confirmed', truth)] += 1
            c[('verdict_truth', out, truth)] += 1
    def rate(num, den):
        return num / den if den else float('nan')
    sw = {k: v for k, v in c.items() if k[0] == 'stage_wrist'}; n_sw = sum(sw.values())
    agree = rate(c[('stage_wrist', True, 'yes')] + c[('stage_wrist', False, 'no')], n_sw)
    p_yes_placed = rate(c[('stage_wrist', True, 'yes')], c[('stage_wrist', True, 'yes')] + c[('stage_wrist', True, 'no')])
    p_no_notplaced = rate(c[('stage_wrist', False, 'no')], c[('stage_wrist', False, 'no')] + c[('stage_wrist', False, 'yes')])
    st = {k: v for k, v in c.items() if k[0] == 'stage_truth'}; n_st = sum(st.values()); stage_acc = rate(c[('stage_truth', True, True)] + c[('stage_truth', False, False)], n_st)
    wt = {k: v for k, v in c.items() if k[0] == 'wrist_truth'}; n_wt = sum(wt.values()); wrist_acc = rate(c[('wrist_truth', 'yes', True)] + c[('wrist_truth', 'no', False)], n_wt)
    vt = {k: v for k, v in c.items() if k[0] == 'verdict_truth'}; n_vt = sum(vt.values()); verdict_acc = rate(c[('verdict_truth', 'success', True)] + c[('verdict_truth', 'failure', False)], n_vt)
    amb = rate(n_amb, n_exec)
    reading = ('consistent without labels (agreement >= 0.9 and ambiguity <= 0.2)' if agree >= 0.9 and amb <= 0.2 else f"shortfall: agreement {agree:.3f} {'<' if agree < 0.9 else '>='} 0.9, ambiguity {amb:.3f} {'>' if amb > 0.2 else '<='} 0.2; the disagreeing witness is the wrist yes/no (false 'no' on placed attempts {1-p_yes_placed:.3f})")
    r = dict(executed_steps=n_exec, ambiguous=n_amb, ambiguity=amb, n_stage_wrist=n_sw, agreement=agree, p_yes_given_placed=p_yes_placed, p_no_given_not_placed=p_no_notplaced,
             stage_vs_truth=dict(n=n_st, acc=stage_acc, table={str(k[1:]): v for k, v in st.items()}), wrist_vs_truth=dict(n=n_wt, acc=wrist_acc, table={str(k[1:]): v for k, v in wt.items()}),
             verdict_vs_truth=dict(n=n_vt, acc=verdict_acc, table={str(k[1:]): v for k, v in vt.items()}), identity_vs_truth={str(k[1:]): v for k, v in c.items() if k[0] == 'ident_truth'}, reading=reading)
    res[f'{scene}/{label}'] = r
    P(f"== {scene} [{label}] executed steps {n_exec}; ambiguous {n_amb} ({amb:.3f})")
    P(f"   W_stage vs W_wrist (n {n_sw}): agreement {agree:.3f}; P(yes | placed) {p_yes_placed:.3f}; P(no | not placed) {p_no_notplaced:.3f}; table {dict(sorted(((k[1], k[2]), v) for k, v in sw.items()))}")
    P(f"   vs truth (evaluation-only): stage {stage_acc:.3f} (n {n_st}); wrist {wrist_acc:.3f} (n {n_wt}); final verdict {verdict_acc:.3f} (n {n_vt}; table {dict(sorted(((k[1], k[2]), v) for k, v in vt.items()))}); identity confirmed vs truth {dict(sorted(((k[1], k[2]), v) for k, v in c.items() if k[0] == 'ident_truth'))}")
    P(f"   reading: {reading}")
for scene in SCENES:
    analyse(scene, ['B2'], 'B2')
    analyse(scene, K1_ARMS + SWEEP, 'pooled nine k=1 arms')
P.save(res)
