"""Agent A (operator), 2026-11-19: V3 (b) of round 13 in detail (CPU): on each blanked frame, what the SCENE camera alone
(the camera the hand-over reads, and the one that was blanked) shows under every pool candidate, beside what the
program itself recorded for it. usage: v3b_detail.py OUT_DIR"""
import importlib, json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline13 as off
OUT = Path(sys.argv[1])
sys.argv = [sys.argv[0], 'x', 'y']
v = importlib.import_module('verify13')
for label, run_name in (('drawer-two', 'r12-VD-both'), ('drawer-one', 'r12-VD-one')):
    report = json.loads((OUT / 'report.json').read_text())[label + '-blanked']
    rect = tuple(report['rectangle_rows_columns'])
    frame = off.Frame(run_name, 0, blank=(('agentview', rect),))
    top, seen, table = v.height_map(frame, cameras=('agentview',))
    top2, seen2, _t = v.height_map(frame)
    rows = json.loads((OUT / f'{label}-blanked.rows.json').read_text())
    s = next(r for r in rows if r.get('kind') == 'search')
    chosen = {(st['binding']['parameters'].get('place_x'), st['binding']['parameters'].get('place_y')) for st in (s.get('chosen') or {}).get('steps', []) if st['binding']['parameters'].get('place_x') is not None}
    told = {}
    for p in s['passes']:
        for g in p.get('generation', []):
            for item in g['pool']:
                par = item['binding']['parameters']
                q = (par['place_x'], par['place_y'])
                f1 = v.foot(top, seen, table, *q); f35 = v.foot(top, seen, table, *q, radius=0.035)
                told[q] = (f1, f35, v.foot(top2, seen2, table, *q), par.get('support'), par.get('unknown_ring'), par.get('place_class'), q in chosen)
    print(f'== {label}-blanked: rectangle {rect}; distinct pool places {len(told)}')
    for q, (f1, f35, both, support, ring, cls, ch) in sorted(told.items(), key=lambda kv: -(kv[1][0].get('no_point', 0))):
        print(f"   {q} class {cls}{' CHOSEN' if ch else ''}: scene camera alone, 0.03 m: {f1}; 0.035 m: {f35}; both cameras 0.03 m: {both}; the program's own: support {support}, unknown ring {ring}")
