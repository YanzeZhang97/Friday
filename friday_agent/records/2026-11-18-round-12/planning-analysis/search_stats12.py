"""Agent B, 2026-11-18 (read-only; public records only; CPU): what the planner's recorded searches hold, over every public
run on record: how many searches, how many candidates each considered, how many were excluded and by what, how many
complete plans each pass found, whether complete plans of one search differ in estimate, in cost or in the sequence of
skills, and how far each search was from its bounds. usage: search_stats12.py [--by-run]"""
import collections, json, sys
from pathlib import Path
P = Path.home() / 'friday-runs/w0-libero/public'
tot = collections.Counter(); excl = collections.Counter(); per_run = []
multi = []; differ_est = []; differ_cost = []; differ_seq = []
max_exp = 0; max_solver = 0; bounds_seen = collections.Counter()
for d in sorted(P.iterdir()):
    f = d / 'record.jsonl'
    if not f.exists():
        continue
    rows = []
    with open(f) as fh:
        for line in fh:
            if '"skill_search"' not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get('event') == 'skill_search':
                rows.append(r)
    if not rows:
        continue
    tot['runs_with_a_planner'] += 1
    start = next((r['planner'] for r in rows if r['planner'].get('kind') == 'start'), {})
    b = start.get('bounds') or {}
    bounds_seen[json.dumps({k: b.get(k) for k in ('max_depth', 'initial_candidates', 'max_candidates', 'max_expansions', 'max_solver_calls')})] += 1
    n_search = 0
    for r in rows:
        p = r['planner']
        if p.get('kind') != 'search':
            continue
        n_search += 1; tot['searches'] += 1
        passes = p.get('passes') or []
        tot['passes'] += len(passes)
        if len(passes) > 1:
            tot['searches_widened'] += 1
        last = passes[-1] if passes else {}
        cons = last.get('considered') or []
        tot['considered_rows_last_pass'] += len(cons)
        for c in cons:
            if c.get('excluded_by'):
                excl[f"{c.get('skill')}.{c.get('excluded_by')}"] += 1; tot['excluded'] += 1
        comp = last.get('complete') or []
        tot['complete_plans_last_pass'] += len(comp)
        if not comp:
            tot['searches_without_a_plan'] += 1
        if last.get('stopped_by'):
            tot['passes_stopped_by_a_bound'] += 1
        max_exp = max(max_exp, max((q.get('expansions') or 0) for q in passes) if passes else 0)
        max_solver = max(max_solver, p.get('solver_calls') or 0)
        if len(comp) > 1:
            est = sorted({round(c.get('estimate') or 0, 4) for c in comp}); cost = sorted({c.get('cost_steps') for c in comp})
            seqs = sorted({'>'.join(s.get('skill') for s in c.get('steps', [])) for c in comp})
            sets = sorted({'+'.join(sorted(s.get('skill') for s in c.get('steps', []))) for c in comp})
            multi.append((d.name, p.get('index'), len(comp), est, cost, seqs))
            if len(est) > 1: differ_est.append((d.name, p.get('index'), est))
            if len(cost) > 1: differ_cost.append((d.name, p.get('index'), cost))
            if len(sets) > 1: differ_seq.append((d.name, p.get('index'), sets))
        depth = len((p.get('chosen') or {}).get('steps') or [])
        tot[f'chosen_depth_{depth}'] += 1
    per_run.append((d.name, n_search))
print(json.dumps(dict(tot), indent=1))
print('bounds on record:', dict(bounds_seen))
print('exclusions by condition:', dict(excl))
print('largest number of expansions in a pass:', max_exp, '; largest number of solver calls in a search:', max_solver)
print('searches with more than one complete plan:', len(multi))
print('  with different estimates:', len(differ_est), differ_est[:6])
print('  with different costs:', len(differ_cost), differ_cost[:6])
print('  with different sets of skills:', len(differ_seq), differ_seq[:6])
if '--by-run' in sys.argv:
    for m in multi: print('  ', m)
