"""Transfer screen: generate stratified standard + role-swapped layouts, split by parent, collect all branches with
several worker processes, and merge the JSONL files. Usage:
  pilot/run.sh python scripts/run_transfer.py --out ../outputs/pilot/transfer --workers 4 [--bands blocked=12,tight=12,near=12,free=12]"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import generate, save, make_splits_stratified, DEFAULT_GRIPPER, GripperGeom  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def parse_bands(s: str) -> dict:
    return {kv.split("=")[0]: int(kv.split("=")[1]) for kv in s.split(",")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "outputs", "pilot", "transfer"))
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--bands", default="blocked=12,tight=12,near=12,free=12", help="parents per band, standard role set")
    ap.add_argument("--swap-bands", default="blocked=2,tight=2,near=2,free=2")
    ap.add_argument("--split", default="24,8,16")
    ap.add_argument("--perturbations", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--video-every", type=int, default=4)
    ap.add_argument("--video-fraction", type=float, default=0.05)
    ap.add_argument("--executor-json", default=None, help="executor.json of the gate run (uses its measured gripper geometry)")
    ap.add_argument("--layouts-only", action="store_true")
    ap.add_argument("--sigma-xy", type=float, default=0.0, help="perception noise on working-object xy (m); 0 = deterministic regime")
    ap.add_argument("--sigma-yaw", type=float, default=0.0, help="perception noise on working-object yaw (rad)")
    ap.add_argument("--layouts-from", default=None, help="reuse layouts.json and splits_stratified.json of a previous run")
    ap.add_argument("--perception", default="none", choices=["none", "sam3"], help="regime P: ASPIRE's SAM3 pose estimator instead of Gaussian noise")
    ap.add_argument("--perception-view", default="multiview", choices=["multiview", "agentview", "wrist"])
    ap.add_argument("--bias-json", default=None, help="per-object xy bias (metres) subtracted from the estimates (p_corr)")
    a = ap.parse_args()
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    if a.layouts_from:
        import shutil
        src = os.path.abspath(a.layouts_from)
        shutil.copy(os.path.join(src, "layouts.json"), os.path.join(out, "layouts.json"))
        sp_src = os.path.join(src, "splits_stratified.json") if os.path.exists(os.path.join(src, "splits_stratified.json")) else os.path.join(src, "splits.json")
        shutil.copy(sp_src, os.path.join(out, "splits.json"))
        if os.path.exists(os.path.join(src, "band_relabel.json")):
            shutil.copy(os.path.join(src, "band_relabel.json"), os.path.join(out, "band_relabel.json"))
        print("reusing layouts and splits from", src, flush=True)
        std = None
    if not a.layouts_from:
        g = DEFAULT_GRIPPER
        if a.executor_json:
            ex = json.load(open(a.executor_json)); g = GripperGeom(**ex["gripper"])
        std = generate(parse_bands(a.bands), "standard", a.seed, g)
        swap = generate(parse_bands(a.swap_bands), "swap", a.seed + 1, g)
        lays = std + swap
        save(lays, os.path.join(out, "layouts.json"))
        n_tr, n_va, n_te = (int(x) for x in a.split.split(","))
        by_band = {}
        for l in std:
            if l.variant == "A":
                by_band.setdefault(l.band, []).append(l.parent_id)
        splits = make_splits_stratified(by_band, (n_tr, n_va, n_te), seed=a.seed)
        splits["compositional"] = sorted({l.parent_id for l in swap})
        json.dump(splits, open(os.path.join(out, "splits.json"), "w"), indent=1)
        print(f"layouts: {len(std)} standard + {len(swap)} swap; splits: " + ", ".join(f"{k}={len(v)}" for k, v in splits.items()), flush=True)
    if a.layouts_only:
        return
    procs = []
    for w in range(a.workers):
        wdir = os.path.join(out, "workers", f"w{w}"); os.makedirs(wdir, exist_ok=True)
        cmd = [os.path.join(HERE, "..", "run.sh"), "python", os.path.join(HERE, "run_worker.py"), "--layouts", os.path.join(out, "layouts.json"),
               "--out", wdir, "--worker", str(w), "--workers", str(a.workers), "--perturbations", str(a.perturbations),
               "--video-every", str(a.video_every), "--video-fraction", str(a.video_fraction), "--sigma-xy", str(a.sigma_xy), "--sigma-yaw", str(a.sigma_yaw),
               "--perception", a.perception, "--perception-view", a.perception_view] + (["--bias-json", os.path.abspath(a.bias_json)] if a.bias_json else [])
        procs.append(subprocess.Popen(cmd, stdout=open(os.path.join(wdir, "log.txt"), "w"), stderr=subprocess.STDOUT))
        time.sleep(2)
    codes = [p.wait() for p in procs]
    print("worker exit codes", codes)
    for name in ("calls.jsonl", "plans.jsonl", "rollouts.jsonl", "features.jsonl", "perception.jsonl"):
        with open(os.path.join(out, name), "w") as f:
            for w in range(a.workers):
                p = os.path.join(out, "workers", f"w{w}", name)
                if os.path.exists(p):
                    f.write(open(p).read())
    ex0 = os.path.join(out, "workers", "w0", "executor.json")
    if os.path.exists(ex0):
        open(os.path.join(out, "executor.json"), "w").write(open(ex0).read())
    print("merged into", out)


if __name__ == "__main__":
    main()
