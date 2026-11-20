"""Agent A (operator), 2026-11-19 (CPU; recorded observations; nothing executed): the first search of the hand-over under
the two orderings, side by side: the pool keys of the first generation, what each pass considered, the complete
sequences and the choice. A readiness reading for the second comparison; no result of it. usage: neutral_preview.py SESSION_D SESSION_B"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline13 as off
SD, SB = sys.argv[1], sys.argv[2]
live = off.live_pyroki()
def place(b):
    p = b.get('parameters') or {}
    return (p.get('place_x'), p.get('place_y'), p.get('place_class')) if p.get('place_x') is not None else None
for label, session, run, step in (('drawer-two', SD, 'r12-VD-both', 0), ('drawer-one', SD, 'r12-VD-one', 0), ('drawer-two-after', SD, 'r12-VD-both', 851), ('bottle-suite', SB, 'r12-C-none', 0)):
    keys = {}
    for ordering in ('guided', 'neutral'):
        frame = off.Frame(run, step)
        told = off.first_search(off.composed_of(session, ordering=ordering), frame, live_ik=live)
        s = next((r for r in told['rows'] if r.get('kind') == 'search'), None)
        if s is None:
            print(label, ordering, 'no search row; outcome ok', told['outcome'].ok, getattr(told['outcome'], 'error', None)); continue
        first = [g for p in s['passes'] for g in p.get('generation', []) if not g['after']]
        keys[ordering] = sorted({c['key'] for g in first for c in g['pool']})
        ch = s.get('chosen') or {}
        print(f"== {label} {ordering}: passes {len(s['passes'])}, expansions {[p['expansions'] for p in s['passes']]}, stopped {[p['stopped_by'] for p in s['passes']]}, complete {[len(p['complete']) for p in s['passes']]}, solver calls {s['solver_calls']}")
        print(f"   first pass considered at depth 1 with a pool rank: {[(c.get('pool_rank'), place(c['binding'])) for c in s['passes'][0]['considered'] if c.get('depth') == 1 and 'pool_rank' in c]}")
        print(f"   chosen: estimate {ch.get('estimate')}, cost {ch.get('cost_steps')}: {[(st['skill'], place(st['binding'])) for st in ch.get('steps', [])]}")
    if len(keys) == 2:
        print(f"   pools of the first generation: same keys under both orderings: {keys['guided'] == keys['neutral']} ({len(keys['guided'])} and {len(keys['neutral'])})")
