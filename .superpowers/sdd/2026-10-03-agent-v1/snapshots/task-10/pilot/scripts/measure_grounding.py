"""Offline grounding comparison on the pilot states (design Section 2).
Usage: pilot/run.sh python scripts/measure_grounding.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/grounding_scene1
       pilot/run.sh python scripts/measure_grounding.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/grounding_scene2"""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL  # noqa: E402
from cap_pilot.grounding_measure import Memo, grounders_for, measure_state, CONDITIONS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene1", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--no-2x", action="store_true")
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    a = ap.parse_args()
    path = os.path.join(a.out, "grounding.jsonl")
    if os.path.exists(path) and os.path.getsize(path) > 0:        # Writer appends: a rerun into a used directory would duplicate every row
        raise SystemExit(f"{path} exists and is not empty; choose a fresh --out")
    os.makedirs(a.out, exist_ok=True)
    sam3, molmo = Sam3Client(a.sam3_url), MolmoClient(a.molmo_url)
    if not sam3.alive():
        raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}; pilot/serve_sam3.sh start")
    if not molmo.alive():
        raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
    cfg = SCENES[a.scene]; load_specs(cfg)
    scene = Scene(config=cfg)
    memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo); grounders = grounders_for(memo, with_2x=not a.no_2x)
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)][: (a.limit or None)]
    json.dump({"scene": a.scene, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "prompts": cfg.prompts, "W": est.W, "H": est.H,
               "with_2x": not a.no_2x, "conditions": {k: list(v) for k, v in CONDITIONS.items() if k in grounders}, "sam3": a.sam3_url, "molmo": a.molmo_url,
               "molmo_model": molmo.model, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in ("perception.py", "grounding.py", "grounding_measure.py", "harness.py", "scene.py")}},
              open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(path); t0 = time.time()
    for i, (l, k) in enumerate(jobs):
        poses, robot_q, _ = perturb_layout(l, k, scene.home_q, cfg)
        chk = scene.set_layout(poses, robot_q=robot_q)
        if not chk.ok:
            w.write({"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "invalid": True, "message": chk.message}); continue
        truth = {n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable}
        memo.clear()
        frames = est.capture_views(seg=False); frames_hi = None if a.no_2x else est.capture_views(seg=False, scale=2)
        working = list(cfg.ordered((l.target, *l.neighbors)))
        rows = measure_state(est, grounders, frames, frames_hi, working, cfg.prompts, truth, scene.table_top,
                             {"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "target": l.target})
        for r in rows:
            w.write(r)
        summ = ", ".join(f"{r['obj'][:6]}:" + "/".join(("ok" if r["conditions"][c]["landing"] == r["obj"] else r["conditions"][c]["landing"][:5]) for c in ("T", "P_whole")) for r in rows)
        print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k} calls={memo.n_calls} {summ}", flush=True)
    w.close(); scene.close(); print("done", a.out)


if __name__ == "__main__":
    main()
