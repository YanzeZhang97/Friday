"""Stage A: ASPIRE's perception pipeline measured against the truth on the pilot states (no executor involved).
Usage: pilot/run.sh python pilot/scripts/measure_perception.py --layouts-from outputs/pilot/transfer_v2 --out outputs/pilot/perception_a"""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.layouts import load  # noqa: E402
from cap_pilot.harness import Writer  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable, PROMPTS, WORKING, CAMS  # noqa: E402
from cap_pilot.perception_measure import measure_state, LOOK_HEIGHT  # noqa: E402


def _hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]


def save_frames(scene, est, out_dir, tag):
    os.makedirs(out_dir, exist_ok=True)
    frames = est.capture_views(CAMS, seg=False)
    for cam, fr in frames.items():
        img = fr.rgb.copy()
        for name, colour in zip(WORKING, ((255, 0, 0), (0, 255, 0), (0, 0, 255))):
            mask = est.masks({cam: fr}, name)[cam][0]
            if mask is not None:
                img[mask] = (0.5 * img[mask] + 0.5 * np.array(colour)).astype(np.uint8)
        Image.fromarray(img).save(os.path.join(out_dir, f"{tag}_{cam}.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-closeup", action="store_true"); ap.add_argument("--no-oracle", action="store_true"); ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    client = Sam3Client(a.sam3_url)
    if not client.alive():
        raise PerceptionUnavailable(f"SAM3 server not reachable at {a.sam3_url}; run pilot/serve_sam3.sh start")
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)]
    if a.limit:
        jobs = jobs[:a.limit]
    scene = Scene(); kin = Kin(scene.base_pos); est = PoseEstimator(scene, client)
    canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
    here = os.path.dirname(os.path.abspath(__file__))
    json.dump({"layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "prompts": PROMPTS, "W": est.W, "H": est.H, "server": a.sam3_url,
               "look_height": LOOK_HEIGHT, "closeup": not a.no_closeup, "oracle": not a.no_oracle, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "code": {f: _hash(os.path.join(here, "..", "cap_pilot", f)) for f in ("perception.py", "perception_measure.py", "harness.py", "scene.py")}},
              open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(os.path.join(a.out, "perception_samples.jsonl"))
    t0 = time.time()
    for i, (lay, k) in enumerate(jobs):
        rows = measure_state(scene, kin, est, lay, k, canonical, with_closeup=not a.no_closeup, with_oracle=not a.no_oracle)
        for r in rows:
            w.write(r)
        if i < a.frames and not rows[0].get("invalid"):
            save_frames(scene, est, os.path.join(a.out, "frames"), f"{lay.layout_id}-{k}")
        ok = [r for r in rows if not r.get("invalid") and r["view"] == "multiview"]
        print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {lay.layout_id} k={k}: " + ", ".join(f"{r['obj'][:5]}={'F' if r['failed'] else f'{1000*r['err_norm']:.0f}mm'}" for r in ok), flush=True)
    w.close(); scene.close()
    print("done", a.out)


if __name__ == "__main__":
    main()
