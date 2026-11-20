"""Agent A (operator), 2026-11-19: the registered reading of a frame under a place (host_only/placement-candidates-round-13.addendum-verification-readings.json).
WRITTEN BY make_reading13.py from verify13.py (sha256 bf36c84aa1e02dbadf6fca8fdbf68dbe151fe1944dde1cf2749a67b1557ac564); not edited by hand."""
import collections, math
import numpy as np
from cap_harness import contracts
from cap_harness.geometry import mask_to_point_cloud

CELL, FOOT, ABOVE = 0.01, 0.03, 0.01


X0, X1, Y0, Y1 = 0.10, 1.10, -0.60, 0.60


CAMERAS = ('agentview', 'robot0_eye_in_hand')


OWN_R, OWN_BELOW = 0.12, 0.06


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


RAISED, AROUND, WIDE, SUPPORT_CELLS = 0.05, 0.10, 0.30, 150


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
    return int(round(k[1, 1] * pc[1] / pc[2] + k[1, 2])), int(round(k[0, 0] * pc[0] / pc[2] + k[0, 2]))
