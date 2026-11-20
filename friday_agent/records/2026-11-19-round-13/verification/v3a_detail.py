"""Agent A (operator), 2026-11-19: V3 (a) of round 13 in detail (CPU): for every pool candidate of the searches on the
recorded starts as they are, what the frame shows under it by the registered reading (both cameras) and by the scene
camera alone (the camera the hand-over reads), with the program's own measures. usage: v3a_detail.py OUT_DIR"""
import collections, importlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline13 as off
OUT = Path(sys.argv[1])
sys.argv = [sys.argv[0], 'x', 'y']
v = importlib.import_module('verify13')
CASES = (('drawer-two', 'r12-VD-both', 0), ('drawer-one', 'r12-VD-one', 0), ('drawer-two-after', 'r12-VD-both', 851), ('bottle-suite', 'r12-C-none', 0), ('bottle-near', 'r12-E-none', 0))
for label, run_name, step in CASES:
    frame = off.Frame(run_name, step)
    both = v.height_map(frame); scene = v.height_map(frame, cameras=('agentview',))
    rows = json.loads((OUT / f'{label}.rows.json').read_text())
    s = next(r for r in rows if r.get('kind') == 'search')
    told = {}
    for p in s['passes']:
        for g in p.get('generation', []):
            for item in g['pool']:
                par = item['binding']['parameters']
                q = (par['place_x'], par['place_y'])
                told[q] = (v.foot(*both, *q), v.foot(*scene, *q), par.get('support'), par.get('unknown_ring'), par.get('place_class'), par.get('gap_cell'), par.get('gap_bottle'), par.get('inset'))
    def plain(f):
        return set(f) <= {'surface', 'raised_support_level'}
    n_both = sum(1 for t in told.values() if plain(t[0])); n_scene = sum(1 for t in told.values() if plain(t[1]))
    print(f'== {label}: distinct pool places {len(told)}; surface throughout by both cameras {n_both}, by the scene camera alone {n_scene}; program support values {sorted(collections.Counter(t[2] for t in told.values()).items())}')
    for q, t in sorted(told.items()):
        if not plain(t[0]) or not plain(t[1]) or (t[2] is not None and t[2] < 1.0):
            print(f'   {q} class {t[4]}: both cameras {t[0]}; scene camera alone {t[1]}; program: support {t[2]}, unknown ring {t[3]}, gap cell {t[5]}, gap bottle {t[6]}, inset {t[7]}')
