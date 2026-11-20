"""Agent A (operator), 2026-11-19: write reading13.py, the registered reading of a frame under a place, by cutting its
constants and functions out of verify13.py (the file whose digest the second addendum of the registration holds), so
that the readers of the runs use the same text and not a copy made by hand. usage: make_reading13.py"""
import ast, hashlib
from pathlib import Path
here = Path(__file__).resolve().parent
src = (here / 'verify13.py').read_text()
tree = ast.parse(src)
want_names = {'CELL', 'FOOT', 'ABOVE', 'X0', 'X1', 'Y0', 'Y1', 'CAMERAS', 'OWN_R', 'OWN_BELOW', 'RAISED', 'AROUND', 'WIDE', 'SUPPORT_CELLS'}
want_funcs = ('height_map', 'support_level', 'foot', 'pixel_of')
parts = []
for node in tree.body:
    if isinstance(node, ast.Assign):
        names = set()
        for t in node.targets:
            names |= {e.id for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name)}
        if names & want_names:
            parts.append(ast.get_source_segment(src, node))
    elif isinstance(node, ast.FunctionDef) and node.name in want_funcs:
        parts.append(ast.get_source_segment(src, node))
head = ('"""Agent A (operator), 2026-11-19: the registered reading of a frame under a place (host_only/placement-candidates-round-13.addendum-verification-readings.json).\n'
        'WRITTEN BY make_reading13.py from verify13.py (sha256 ' + hashlib.sha256(src.encode()).hexdigest() + '); not edited by hand."""\n'
        'import collections, math\nimport numpy as np\nfrom cap_harness import contracts\nfrom cap_harness.geometry import mask_to_point_cloud\n\n')
(here / 'reading13.py').write_text(head + '\n\n\n'.join(parts) + '\n')
print('reading13.py', len(parts), 'parts;', 'verify13.py sha256', hashlib.sha256(src.encode()).hexdigest())
