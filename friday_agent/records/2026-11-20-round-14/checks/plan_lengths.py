"""Agent A (operator), 2026-11-20: how long the planner's paths are in joint space (public record only).
usage: plan_lengths.py RUN     For every answer of the checking planner in RUN: the waypoints, the net travel of each joint,
the largest step between two waypoints, and the number of control steps the path takes at 0.005 rad a step (friday_agent.api.paced)."""
import json, math, sys
from pathlib import Path
import numpy as np
pub = Path.home() / 'friday-runs/w0-libero/public' / sys.argv[1]


def array(node):
    a = node['$array']
    if 'data' in a:
        return np.asarray(a['data'], dtype=float).reshape(a['shape'])
    with np.load(pub / a['file']) as z:
        return np.asarray(z[a['key']], dtype=float)


with open(pub / 'record.jsonl') as f:
    for line in f:
        if '"plan_to_pose"' not in line:
            continue
        row = json.loads(line)
        if row.get('event') != 'provider_call' or not (row.get('result') or {}).get('ok'):
            continue
        t = row['result']['trajectory']
        q = array(t['joint_positions'])
        start = np.asarray(t['expected_start']['joint_positions']['primary']['$array']['data'], dtype=float)
        path = np.vstack([start, q])
        seg = np.abs(np.diff(path, axis=0)).max(axis=1)
        paced = int(sum(max(1, math.ceil(s / 0.005 - 1e-9)) for s in seg if s > 1e-12))
        along = np.abs(np.diff(path, axis=0)).sum(axis=0)
        print(f"step {row['step_index']:5d} waypoints {len(q):3d} net travel {np.round(np.abs(q[-1] - start), 2).tolist()} travelled {np.round(along, 2).tolist()} largest step {seg.max():.4f} -> {paced} control steps at 0.005 rad")
