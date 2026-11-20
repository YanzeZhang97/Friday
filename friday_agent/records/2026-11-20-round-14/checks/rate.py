"""Agent A (operator), 2026-11-20: how fast the arm of this benchmark moves a joint in one control step (public records).
usage: rate.py RUN [RUN ...]
Per run: for each joint the largest change of the measured joint angle between two consecutive control steps, and the
largest over all joints; and the same against how far the commanded target was ahead of the measured angle."""
import json, sys
from pathlib import Path
import numpy as np
overall = []
for run in sys.argv[1:]:
    q, c = [], []
    with open(Path.home() / 'friday-runs/w0-libero/public' / run / 'record.jsonl') as f:
        for line in f:
            if '"record": "step"' not in line:
                continue
            row = json.loads(line)
            q.append(row['observation']['robot_state']['joint_positions']['primary']['$array']['data'])
            c.append(row['command'].get('joint_target') or [float('nan')] * 7)
    q, c = np.asarray(q, dtype=float), np.asarray(c, dtype=float)
    dq = np.abs(np.diff(q, axis=0))
    # error of the target against the measured angle before the step (c[k] is sent at step k; q[k] is measured after it)
    err = np.abs(c[1:] - q[:-1])
    big = err > 0.06
    ratio = dq[(err > 0.005) & (err < 0.04)] / err[(err > 0.005) & (err < 0.04)]
    print(f"{run:22s} steps {len(q):5d} largest change per joint {np.round(dq.max(axis=0), 4).tolist()} overall {dq.max():.4f}; with the target more than 0.06 rad ahead: median {np.median(dq[big]) if big.any() else float('nan'):.4f} (n {int(big.sum())}); change / error for errors 0.005..0.04: median {np.median(ratio):.3f}")
    overall.append(dq.max())
print('largest over the runs:', round(max(overall), 4))
