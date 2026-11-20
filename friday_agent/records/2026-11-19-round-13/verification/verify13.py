"""Agent A (operator), 2026-11-19: the verifications on the CPU before any simulator collection (round 13; registered in
host_only/placement-candidates-round-13.json, verification_on_the_cpu_before_any_simulator_collection).

usage: verify13.py SESSION_DRAWER SESSION_BOTTLE [--live-ik] [--live-sam3] [--out DIR]

Runs the hand-over's composed program up to its first search on recorded public observations (offline13.py) and reads
V1 to V4 from the rows the planner wrote. V5 (contracts) is read from the split's record and the sources; this script
prints what it can check of it (the parameters of the chosen binding). Nothing is executed on a simulator.
"""
import collections, json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline13 as off
from cap_harness import contracts
from cap_harness.geometry import mask_to_point_cloud

args = [a for a in sys.argv[1:] if not a.startswith('--')]
SESSION_D, SESSION_B = args[0], args[1]
LIVE_IK, LIVE_SAM3 = '--live-ik' in sys.argv, '--live-sam3' in sys.argv
OUT = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else Path(__file__).resolve().parent / 'out'
OUT.mkdir(parents=True, exist_ok=True)
CELL, FOOT, ABOVE = 0.01, 0.03, 0.01          # registered: 1 cm cells, 0.03 m around a place, 0.01 m above the table
X0, X1, Y0, Y1 = 0.10, 1.10, -0.60, 0.60


def live_sam3():
    from cap_harness.providers.sam3.client import Sam3Provider  # the running service on port 8114
    return Sam3Provider('http://127.0.0.1:8114')


CAMERAS = ('agentview', 'robot0_eye_in_hand')     # addendum: 'a point of the same frame' is a point of either camera of the observation
OWN_R, OWN_BELOW = 0.12, 0.06                     # addendum: points of the robot's own hand: within 0.12 m of the hand horizontally, not lower than 0.06 m below it


def height_map(frame, cameras=CAMERAS):
    """(top, seen, table): for 1 cm cells, the highest point that is not the robot's own hand (nan where a cell holds
    only points of the hand, or none), whether the cell holds any point, and the table's level. Points of both cameras
    of the observation, put into the robot's frame with the public tool's own function."""
    clouds = []
    for name in cameras:
        cam = frame.observation.cameras.get(name)
        if cam is None:
            continue
        seg = contracts.Segmentation(mask=cam.depth_m > 0, label='frame', score=1.0, camera_name=name, frame=cam.frame)
        try:
            clouds.append(mask_to_point_cloud(cam, seg, target_frame='robot_base').points)
        except ValueError:
            pass
    p = np.concatenate(clouds) if clouds else np.zeros((0, 3))
    nx, ny = int(round((X1 - X0) / CELL)), int(round((Y1 - Y0) / CELL))
    keep = (p[:, 0] >= X0) & (p[:, 0] < X1) & (p[:, 1] >= Y0) & (p[:, 1] < Y1) & (p[:, 2] > -0.3) & (p[:, 2] < 1.2)
    p = p[keep]
    ix, iy = ((p[:, 0] - X0) / CELL).astype(int), ((p[:, 1] - Y0) / CELL).astype(int)
    seen = np.zeros((nx, ny), dtype=bool); seen[ix, iy] = True
    hand = np.asarray(frame.observation.robot_state.end_effector_poses['primary'].position, dtype=float)
    own = (np.hypot(p[:, 0] - hand[0], p[:, 1] - hand[1]) <= OWN_R) & (p[:, 2] >= hand[2] - OWN_BELOW)
    q, qx, qy = p[~own], ix[~own], iy[~own]
    top = np.full((nx, ny), np.nan)
    order = np.argsort(q[:, 2]); top[qx[order], qy[order]] = q[order, 2]
    vals = top[~np.isnan(top) & (np.abs(top) < 0.10)]
    hist = collections.Counter(np.round(vals / 0.002).astype(int).tolist())
    table = max(hist, key=hist.get) * 0.002
    return top, seen, table


RAISED, AROUND, WIDE, SUPPORT_CELLS = 0.05, 0.10, 0.30, 150     # addendum: when a place is read as standing on a raised support (see support_level)


def support_level(top, seen, table, x, y):
    """The level of the support at a place, read from the frame and not from what a candidate says of itself: the table's
    level, unless the cell at the place is more than 0.05 m above the table and stands on a raised surface: the most
    frequent height (2 mm bins) of the cells within 0.10 m of the place that are more than 0.05 m above the table,
    when at least 150 cells within 0.30 m of the place lie within 0.01 m of that height (a surface of 150 cm2 or more;
    a smaller raised thing is a thing, and its cells are read against the table). The registration's addendum."""
    i0, j0 = int((x - X0) / CELL), int((y - Y0) / CELL)
    if not (0 <= i0 < top.shape[0] and 0 <= j0 < top.shape[1]) or np.isnan(top[i0, j0]) or top[i0, j0] <= table + RAISED:
        return table, False
    r = int(math.ceil(AROUND / CELL))
    heights = []
    for i in range(max(0, i0 - r), min(top.shape[0], i0 + r + 1)):
        for j in range(max(0, j0 - r), min(top.shape[1], j0 + r + 1)):
            if not np.isnan(top[i, j]) and top[i, j] > table + RAISED and math.hypot(X0 + (i + 0.5) * CELL - x, Y0 + (j + 0.5) * CELL - y) <= AROUND:
                heights.append(int(round(top[i, j] / 0.002)))
    level = collections.Counter(heights).most_common(1)[0][0] * 0.002
    r = int(math.ceil(WIDE / CELL))
    at_level = 0
    for i in range(max(0, i0 - r), min(top.shape[0], i0 + r + 1)):
        for j in range(max(0, j0 - r), min(top.shape[1], j0 + r + 1)):
            if not np.isnan(top[i, j]) and abs(top[i, j] - level) <= ABOVE and math.hypot(X0 + (i + 0.5) * CELL - x, Y0 + (j + 0.5) * CELL - y) <= WIDE:
                at_level += 1
    return (level, True) if at_level >= SUPPORT_CELLS else (table, False)


def foot(top, seen, table, x, y, radius=FOOT):
    """What the frame shows within `radius` of (x, y), in 1 cm cells: `surface` (the highest point that is not the robot's
    own hand lies within 0.01 m of the support's level, or below it on the table), `above` (more than 0.01 m above the
    level), `below` (on a raised support only: more than 0.01 m below its level, its edge or the table beside it),
    `no_point` (no point of either camera, or only points of the robot's own hand: the surface there was not seen)."""
    n = collections.Counter()
    level, raised = support_level(top, seen, table, x, y)
    r = int(math.ceil(radius / CELL))
    i0, j0 = int((x - X0) / CELL), int((y - Y0) / CELL)
    for i in range(i0 - r, i0 + r + 1):
        for j in range(j0 - r, j0 + r + 1):
            if math.hypot(X0 + (i + 0.5) * CELL - x, Y0 + (j + 0.5) * CELL - y) > radius:
                continue
            if not (0 <= i < top.shape[0] and 0 <= j < top.shape[1]) or np.isnan(top[i, j]):
                n['no_point'] += 1
                if 0 <= i < top.shape[0] and 0 <= j < top.shape[1] and seen[i, j]:
                    n['of_which_only_the_hand'] += 1
            elif top[i, j] > level + ABOVE:
                n['above'] += 1
            elif raised and top[i, j] < level - ABOVE:
                n['below'] += 1
            else:
                n['surface'] += 1
    if raised:
        n['raised_support_level'] = round(level, 3)
    return dict(n)


def pixel_of(frame, x, y, z):
    cam = frame.observation.cameras['agentview']
    world_from_cam = cam.camera_pose.as_matrix()
    pc = np.linalg.inv(world_from_cam) @ np.array([x, y, z, 1.0])
    k = cam.intrinsics
    return int(round(k[1, 1] * pc[1] / pc[2] + k[1, 2])), int(round(k[0, 0] * pc[0] / pc[2] + k[0, 2]))   # row, column


def place_of(binding):
    """The place a candidate sets its thing down at, and the thing: read from its parameters (place_x, place_y; x, y)."""
    par = binding.get('parameters') or {}
    place = (par.get('place_x'), par.get('place_y'))
    thing = (par.get('x'), par.get('y'))
    return (None if None in place else (float(place[0]), float(place[1]))), (None if None in thing else (round(float(thing[0]), 2), round(float(thing[1]), 2)))


def distinct(places, apart=0.02):
    kept = []
    for p in places:
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) > apart for q in kept):
            kept.append(p)
    return kept


def run(label, session, run_name, step=0, blank=()):
    frame = off.Frame(run_name, step, blank=blank)
    told = off.first_search(off.composed_of(session), frame, ik_runs=(), live_ik=off.live_pyroki() if LIVE_IK else None, live_segmentation=live_sam3() if LIVE_SAM3 else None)
    rows = told['rows']
    (OUT / f'{label}.rows.json').write_text(json.dumps(rows, indent=1, default=str))
    (OUT / f'{label}.stdout.txt').write_text(str(told['stdout'] or ''))
    outcome = told['outcome']
    search = next((r for r in rows if r.get('kind') == 'search'), None)
    print(f"\n## {label}: session {session} on {run_name} step {step}{' blanked ' + str(blank) if blank else ''}")
    print(f"   program ok {outcome.ok}; error {getattr(outcome, 'error', None) if not outcome.ok else None}; rows {collections.Counter(r.get('kind') for r in rows)}")
    print(f"   perception answers {dict(told['segmentation'].calls)} (prompts without a recorded answer: {sorted(set(told['segmentation'].missing))}); solver answers {dict(told['ik'].calls)}; planning calls {told['gate'].planning}")
    return frame, told, search


def read_search(label, frame, search, report):
    top, seen, table = height_map(frame)
    passes = search['passes']
    gen = [g for told in passes for g in told.get('generation', [])]
    first = [g for g in gen if not g['after']]
    out = {'table_z': round(table, 4), 'passes': len(passes), 'expansions': [t['expansions'] for t in passes], 'stopped_by': [t['stopped_by'] for t in passes],
           'complete': [len(t['complete']) for t in passes], 'solver_calls': search['solver_calls'], 'perception_calls': search['perception_calls'],
           'generation_entries': len(gen), 'errors': [g['error'] for g in gen if g.get('error')] + [c['generator_error'] for t in passes for c in t['considered'] if c.get('generator_error')]}
    # V1: several candidates with distinct places for one thing, in the pool and among the rows considered
    by_thing = collections.defaultdict(list)
    for g in first:
        for item in g['pool']:
            place, thing = place_of(item['binding'])
            if place is not None:
                by_thing[(g['skill'], thing)].append(place)
    out['pool_places_by_thing'] = {str(k): [tuple(round(v, 3) for v in p) for p in distinct(v)] for k, v in by_thing.items()}
    considered = collections.defaultdict(list)
    for told in passes:
        for c in told['considered']:
            if c.get('depth') == 1 and 'pool_rank' in c:
                place, thing = place_of(c['binding'])
                if place is not None:
                    considered[(c['skill'], thing)].append(place)
    out['considered_places_by_thing'] = {str(k): len(distinct(v)) for k, v in considered.items()}
    # V3a: what the frame shows under every candidate of a pool
    under = []
    for g in gen:
        for item in g['pool']:
            place, thing = place_of(item['binding'])
            if place is not None:
                under.append((tuple(round(v, 3) for v in place), foot(top, seen, table, *place)))
    out['candidates_not_on_observed_surface'] = sorted({(p, json.dumps(f, sort_keys=True)) for p, f in under if f.get('no_point') or f.get('above') or f.get('below')})
    out['candidates_checked'] = len(under)
    # V2: after a relocation to P, later candidates keep away from P, and the prediction names P
    ids = {}
    for told in passes:
        for c in told['considered']:
            ids[c['id']] = c
    near = []
    for told in passes:
        for c in told['considered']:
            if c.get('depth', 1) >= 2 and 'pool_rank' in c:
                place, _thing = place_of(c['binding'])
                for before in c['after']:
                    earlier = ids.get(before)
                    if earlier is None or 'pool_rank' not in earlier:
                        continue
                    p_earlier, _ = place_of(earlier['binding'])
                    if place is not None and p_earlier is not None:
                        near.append(round(math.hypot(place[0] - p_earlier[0], place[1] - p_earlier[1]), 4))
    out['later_candidate_to_earlier_place_m'] = {'n': len(near), 'min': min(near) if near else None}
    named = 0; relocations = 0
    for c in ids.values():
        if c.get('depth') == 1 and 'pool_rank' in c and c.get('predicted') is not None:
            place, _ = place_of(c['binding'])
            if place is None:
                continue
            relocations += 1
            text = json.dumps(c['predicted'])
            if (f"{place[0]:.4f}".rstrip('0').rstrip('.') in text or str(round(place[0], 4)) in text) and (str(round(place[1], 4)) in text):
                named += 1
    out['predictions_that_name_the_place'] = f'{named} of {relocations}'
    report[label] = out
    for key, value in out.items():
        print(f'   {key}: {json.dumps(value, default=str)[:900]}')
    return out


def blank_rectangle(frame, places, margin=28):
    """The rectangle of pixels of the scene camera that covers `places` on the table (rows r0:r1, columns c0:c1)."""
    _top, _seen, table = height_map(frame)
    cam = frame.observation.cameras['agentview']
    rows, cols = zip(*(pixel_of(frame, x, y, table) for x, y in places))
    h, w = cam.depth_m.shape
    return max(0, min(rows) - margin), min(h, max(rows) + margin), max(0, min(cols) - margin), min(w, max(cols) + margin)


def blanked(label, session, run_name, step, search, report, take=3):
    """V3 (b): the same start with the depth of a rectangle of pixels set to zero over the places the unchanged search offered first."""
    first = [g for told in search['passes'] for g in told.get('generation', []) if not g['after']]
    places = []
    for g in first:
        for item in g['pool'][:take]:
            place, _thing = place_of(item['binding'])
            if place is not None:
                places.append(place)
    if not places:
        print(f'   {label}: no place was offered by a pool: nothing to blank'); return None
    plain = off.Frame(run_name, step)
    rect = blank_rectangle(plain, places)
    frame, told, again = run(label + '-blanked', session, run_name, step, blank=(('agentview', rect),))
    if again is None:
        report[label + '-blanked'] = {'rectangle': rect, 'search': None}
        return None
    out = read_search(label + '-blanked', frame, again, report)
    top, seen, table = height_map(frame)
    chosen = again.get('chosen') or {}
    out['rectangle_rows_columns'] = rect
    out['places_blanked'] = [tuple(round(v, 3) for v in p) for p in places]
    out['chosen_places_and_what_the_frame_shows'] = [(place_of(s['binding'])[0], foot(top, seen, table, *place_of(s['binding'])[0])) for s in chosen.get('steps', []) if place_of(s['binding'])[0] is not None]
    holds = []
    for told_pass in again['passes']:
        for c in told_pass['considered']:
            place, _ = place_of(c['binding'])
            if place is None:
                continue
            under = foot(top, seen, table, *place)
            if under.get('no_point'):
                holds += [(tuple(round(v, 3) for v in place), cond['name'], cond['status'], cond['kind'], cond['basis']) for cond in c['conditions'] if cond['kind'] == 'required']
    out['required_conditions_at_places_without_points'] = sorted(set(holds))[:20]
    print(f"   rectangle {rect}; blanked places {out['places_blanked']}; chosen now {out['chosen_places_and_what_the_frame_shows']}; required conditions there {out['required_conditions_at_places_without_points'][:6]}")
    return out


if __name__ == '__main__':
    report = {}
    cases = [   # the recorded observations the registration's second addendum names
        ('drawer-two', SESSION_D, 'r12-VD-both', 0),
        ('drawer-one', SESSION_D, 'r12-VD-one', 0),
        ('drawer-two-after', SESSION_D, 'r12-VD-both', 851),
        ('bottle-suite', SESSION_B, 'r12-C-none', 0),
        ('bottle-near', SESSION_B, 'r12-E-none', 0),
    ]
    frames = {}
    for label, session, run_name, step in cases:
        frame, told, search = run(label, session, run_name, step)
        frames[label] = (frame, told, search)
        if search is not None:
            read_search(label, frame, search, report)
            if label in ('drawer-two', 'drawer-one'):
                blanked(label, session, run_name, step, search, report)
    (OUT / 'report.json').write_text(json.dumps(report, indent=1, default=str))
    print('\nwritten', OUT / 'report.json')
