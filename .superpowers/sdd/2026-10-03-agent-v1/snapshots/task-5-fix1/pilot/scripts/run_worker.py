"""One data-collection worker: runs every (layout, k) assigned by index modulo. Launched by run_transfer.py."""
from __future__ import annotations
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.harness import Harness  # noqa: E402
from cap_pilot.layouts import load  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--worker", type=int, default=0); ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--video-every", type=int, default=0)
    ap.add_argument("--video-fraction", type=float, default=0.0)
    ap.add_argument("--sigma-xy", type=float, default=0.0); ap.add_argument("--sigma-yaw", type=float, default=0.0)
    ap.add_argument("--perception", default="none", choices=["none", "sam3"]); ap.add_argument("--perception-view", default="multiview", choices=["multiview", "agentview", "wrist"])
    ap.add_argument("--bias-json", default=None)
    a = ap.parse_args()
    lays = load(a.layouts)
    jobs = [(l, k) for l in lays for k in range(a.perturbations)]
    mine = [j for i, j in enumerate(jobs) if i % a.workers == a.worker]
    bias = json.load(open(a.bias_json)) if a.bias_json else None
    h = Harness(a.out, video_every=a.video_every, sigma_xy=a.sigma_xy, sigma_yaw=a.sigma_yaw,
                perception=(None if a.perception == "none" else a.perception), perception_view=a.perception_view, bias_xy=bias)
    t0 = time.time()
    for n, (l, k) in enumerate(mine):
        if a.video_every and a.video_fraction < 1.0:
            h.video_every = a.video_every if (hash((l.layout_id, k)) % 1000) / 1000.0 < a.video_fraction else 0
        recs = h.run_layout(l, k)
        print(f"[w{a.worker} {time.time()-t0:7.1f}s {n+1}/{len(mine)}] {l.layout_id} {l.band} k={k}: " +
              ", ".join(f"{r.get('plan')}={'OK' if r.get('success') else 'x:' + str(r.get('failure_stage'))}" for r in recs), flush=True)
    h.close()
    print("worker done", a.worker)


if __name__ == "__main__":
    main()
