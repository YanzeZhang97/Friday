"""Agent A (operator), 2026-11-19: the detail readings of the verifications of round 13 that verify13.py does not print
(CPU; reads the rows verify13.py wrote and the recorded frames): usage: verify13_detail.py OUT_DIR SESSION_DRAWER
  V2   every pool offered after a planned relocation to P: the distance of each of its places from P; what the first
       relocation predicts (the fact that holds P)
  V3b  for the two blanked searches: where each pool place and each cell of its foot (0.03 m) falls in the scene
       camera's image, against the blanked rectangle; what the remembered places were turned down for
  V5   the parameters the execution reads from a binding (by the syntax tree) against the parameters of the chosen binding"""
import ast, importlib, json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline13 as off
OUT, SESSION = Path(sys.argv[1]), sys.argv[2]
sys.argv = [sys.argv[0], 'x', 'y']
v = importlib.import_module('verify13')


def search_of(label):
    rows = json.loads((OUT / f'{label}.rows.json').read_text())
    return next(r for r in rows if r.get('kind') == 'search')


def place(binding):
    p = binding.get('parameters') or {}
    return None if p.get('place_x') is None else (float(p['place_x']), float(p['place_y']))


# ---- V2
s = search_of('drawer-two')
ids = {c['id']: c for p in s['passes'] for c in p['considered']}
near, n_pools = [], 0
for p in s['passes']:
    for g in p.get('generation', []):
        if not g['after']:
            continue
        n_pools += 1
        earlier = [place(ids[a]['binding']) for a in g['after'] if a in ids and place(ids[a]['binding']) is not None]
        for item in g['pool']:
            q = place(item['binding'])
            for e in earlier:
                near.append((round(math.hypot(q[0] - e[0], q[1] - e[1]), 4), e, q))
print(f"V2: pools offered after a planned relocation: {n_pools}; pool places against the earlier planned place: {len(near)}; smallest distance {min(near)[0] if near else None} m (P {min(near)[1] if near else None}, offered {min(near)[2] if near else None}); within 0.04 m: {sum(1 for d, _e, _q in near if d < 0.04)}")
first = next(c for c in ids.values() if c.get('depth') == 1 and 'pool_rank' in c and c.get('predicted'))
print('V2: the first relocation considered:', place(first['binding']), '| predicted facts:', {k: (json.dumps(val)[:200]) for k, val in first['predicted'].items()})
depth2 = [c for c in ids.values() if c.get('depth', 1) >= 2 and 'pool_rank' in c]
print('V2: candidates considered at depth 2 or deeper with a pool rank:', len(depth2), '| conditions of one:', [(k['name'], k['status'], k['kind'], k['basis']) for k in depth2[0]['conditions']] if depth2 else None)

# ---- V3 (b)
for label, run_name in (('drawer-two', 'r12-VD-both'), ('drawer-one', 'r12-VD-one')):
    report = json.loads((OUT / 'report.json').read_text())[label + '-blanked']
    r0, r1, c0, c1 = report['rectangle_rows_columns']
    frame = off.Frame(run_name, 0)
    _top, _seen, table = v.height_map(frame)
    sb = search_of(label + '-blanked')
    inside_centre, inside_foot, total = [], [], 0
    for p in sb['passes']:
        for g in p.get('generation', []):
            for item in g['pool']:
                q = place(item['binding']); total += 1
                row, col = v.pixel_of(frame, q[0], q[1], table)
                if r0 <= row < r1 and c0 <= col < c1:
                    inside_centre.append(q)
                hit = 0
                for dx in range(-3, 4):
                    for dy in range(-3, 4):
                        if math.hypot(dx * 0.01, dy * 0.01) <= 0.03:
                            rr, cc = v.pixel_of(frame, q[0] + dx * 0.01, q[1] + dy * 0.01, table)
                            hit += r0 <= rr < r1 and c0 <= cc < c1
                if hit:
                    inside_foot.append((q, hit))
    seeds = sorted({(tuple(place(r['binding'])), r['why'][:150]) for p in sb['passes'] for g in p.get('generation', []) for r in g['rejected'] if r['why'].startswith('remembered')})
    cond = sorted({(place(c['binding']), k['name'], k['status']) for p in sb['passes'] for c in p['considered'] if place(c['binding']) is not None for k in c['conditions'] if k['name'] == 'place_observed'})
    print(f"V3b {label}: rectangle rows {r0}:{r1} columns {c0}:{c1}; pool places in all generation entries {total}; with the centre inside the rectangle {sorted(set(inside_centre))}; with a cell of the foot inside {sorted(set(inside_foot))}")
    print(f"     remembered places turned down: {seeds}")
    print(f"     place_observed of the candidates considered: {sorted({(name, status) for _q, name, status in cond})}; candidates considered with a place: {len(cond)}")
    ch = sb.get('chosen') or {}
    print('     chosen:', [(st['skill'], place(st['binding']), (st['binding'].get('parameters') or {}).get('place_class')) for st in ch.get('steps', [])], 'estimate', ch.get('estimate'))

# ---- V5: the parameters the execution reads
src = (off.ROOT / 'host_only' / 'dev' / SESSION / 'assembled' / 'program.py').read_text()
tree = ast.parse(src)
funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def par_reads(node):
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == 'par' and len(sub.args) >= 2 and isinstance(sub.args[1], ast.Constant):
            out.add((sub.args[1].value, len(sub.args) >= 3 or bool(sub.keywords)))
    return out


chosen = s['chosen']['steps'][0]['binding']['parameters']
for name in ('relocate_execute', 'relocate_completion', 'relocate_predict', 'relocate_predict_hand', 'relocate_predict_placed', 'relocate_reachable', 'relocate_carry_clear', 'relocate_place_observed', 'relocate_place_tried', 'relocate_place_similar', 'relocate_upright', 'bound_bottle', 'relocate_deviation'):
    if name in funcs:
        reads = par_reads(funcs[name])
        missing = sorted(k for k, has_default in reads if k not in chosen)
        print(f"V5 {name}: reads {sorted(k for k, _d in reads)}; not in the chosen binding: {missing}")
print('V5 the chosen binding has:', sorted(chosen))
