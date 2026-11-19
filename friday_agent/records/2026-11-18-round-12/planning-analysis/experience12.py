"""Agent B, 2026-11-18 (read-only; public records only; CPU): what experience the records hold about the alternatives of
the shared relocation: for every executed relocation on record, the place it set the bottle down at, how it ended, how
many control steps it took and how far it carried. usage: experience12.py"""
import collections, json, math
from pathlib import Path
P = Path.home() / 'friday-runs/w0-libero/public'
by_place = collections.defaultdict(lambda: collections.Counter())
rows_out = []
for d in sorted(P.iterdir()):
    f = d / 'record.jsonl'
    if not f.exists():
        continue
    started = {}
    with open(f) as fh:
        for line in fh:
            if '"skill_search"' not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get('event') != 'skill_search':
                continue
            p = r['planner']
            if p.get('kind') == 'step_start' and 'relocat' in str(p.get('skill')):
                started[p.get('index')] = (r.get('step_index'), p)
            elif p.get('kind') == 'step' and p.get('index') in started:
                s0, st = started.pop(p['index'])
                par = (st.get('binding') or {}).get('parameters') or {}
                if 'place_x' not in par:
                    continue
                place = (round(par['place_x'], 2), round(par['place_y'], 2))
                surface = 'raised' if (par.get('surface_dz') or 0) > 0.01 else 'table'
                status = (p.get('execution') or {}).get('status')
                dist = math.hypot(par['place_x'] - par['x'], par['place_y'] - par['y'])
                by_place[(surface, place)][status] += 1
                rows_out.append((d.name, surface, place, status, p.get('judgement'), (r.get('step_index') or 0) - (s0 or 0), round(dist, 3)))
print('executed relocations on record:', len(rows_out), 'in', len({r[0] for r in rows_out}), 'runs')
for k, c in sorted(by_place.items(), key=lambda kv: -sum(kv[1].values())):
    print(f'   {k[0]:6s} place {k[1]}: {dict(c)}')
done = [r for r in rows_out if r[3] == 'done' and r[1] == 'table']
if done:
    steps = sorted(r[5] for r in done); dists = sorted(r[6] for r in done)
    print(f'   on the table, done: {len(done)}; control steps {steps[0]} to {steps[-1]} (median {steps[len(steps)//2]}); carry distance {dists[0]} to {dists[-1]} m')
    n = len(done); mx = sum(r[6] for r in done) / n; my = sum(r[5] for r in done) / n
    sxx = sum((r[6] - mx) ** 2 for r in done); sxy = sum((r[6] - mx) * (r[5] - my) for r in done)
    if sxx > 0:
        print(f'   least squares, steps = a + b * distance: b = {sxy / sxx:.0f} steps per metre, a = {my - sxy / sxx * mx:.0f}')
raised = [r for r in rows_out if r[3] == 'done' and r[1] == 'raised']
if raised:
    steps = sorted(r[5] for r in raised)
    print(f'   on a raised surface, done: {len(raised)}; control steps {steps[0]} to {steps[-1]} (median {steps[len(steps)//2]})')
