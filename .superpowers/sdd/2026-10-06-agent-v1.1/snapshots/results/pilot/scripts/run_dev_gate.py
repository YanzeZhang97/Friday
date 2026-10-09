"""Development gate (protocol Section 9): 6 standard layouts x 3 plans x 3 perturbations, plus role-swapped executor
validation calls M(soup, G) and M(cheese, P). Usage: pilot/run.sh python scripts/run_dev_gate.py [--out DIR] [--seed N]"""
from __future__ import annotations
import argparse
import json
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import numpy as np  # noqa: E402
from cap_pilot.harness import Harness  # noqa: E402
from cap_pilot.layouts import generate, save  # noqa: E402
from cap_pilot.primitive import P_REGION, G_BASKET, stable_seed  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "outputs", "pilot", "dev_gate"))
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--perturbations", type=int, default=3)
    ap.add_argument("--video-every", type=int, default=4)
    ap.add_argument("--skip-swap", action="store_true")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    h = Harness(out, video_every=a.video_every)
    lays = [l for l in generate({"blocked": 2, "tight": 1, "near": 1, "free": 2}, "standard", a.seed, h.gripper) if l.variant == "A"]
    save(lays, os.path.join(out, "layouts.json"))
    t0 = time.time()
    for l in lays:
        for k in range(a.perturbations):
            recs = h.run_layout(l, k)
            print(f"[{time.time()-t0:7.1f}s] {l.layout_id} band={l.band} clr={l.clearance:+.3f} k={k}: " +
                  ", ".join(f"{r.get('plan')}={'OK' if r.get('success') else 'x:' + str(r.get('failure_stage'))}" for r in recs), flush=True)
    if not a.skip_swap:
        swaps = [l for l in generate({"near": 2, "free": 1}, "swap", a.seed + 1, h.gripper) if l.variant == "A"]
        save(swaps, os.path.join(out, "swap_validation_layouts.json"))
        for l in swaps:
            for k in range(a.perturbations):
                poses, rq, rng = h.perturb(l, k)
                chk = h.scene.set_layout(poses, robot_q=rq)
                if not chk.ok:
                    print("swapval invalid layout", l.layout_id, k, chk.message); continue
                snap = h.scene.snapshot()
                base = {"layout_id": l.layout_id, "parent_id": l.parent_id, "variant": l.variant, "role_set": l.role_set, "band": l.band, "clearance": l.clearance, "k": k}
                r1 = h.prim.execute("alphabet_soup_1", G_BASKET, f"{l.layout_id}-{k}-swapval-0", rng)
                d = r1.d(); d.update(base); d.update({"plan": "swapval_soupG", "call_index": 0}); h.w_calls.write(d)
                h.scene.restore(snap)
                r2 = h.prim.execute("cream_cheese_1", P_REGION, f"{l.layout_id}-{k}-swapval-1", rng)
                d = r2.d(); d.update(base); d.update({"plan": "swapval_cheeseP", "call_index": 0}); h.w_calls.write(d)
                print(f"[{time.time()-t0:7.1f}s] swapval {l.layout_id} k={k}: soup->G {'OK' if r1.success else 'x:' + str(r1.failure_stage)}, cheese->P {'OK' if r2.success else 'x:' + str(r2.failure_stage)}", flush=True)
    h.close()
    print("done", out)


if __name__ == "__main__":
    main()
