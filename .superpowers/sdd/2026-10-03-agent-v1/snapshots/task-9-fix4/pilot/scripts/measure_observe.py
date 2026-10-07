"""Offline measurement of the observe subtask (design docs/superpowers/specs/2026-10-01-observe-subtask-design.md, Sections 2 to 5).
Usage: pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_scene2
       pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_scene1
One process at a time (one Molmo client). Refuses a non-empty <out>/observe.jsonl."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable, TextGrounder, estimate_to_state  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL, HybridGrounder, PointGrounder  # noqa: E402
from cap_pilot.grounding_measure import Memo  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld, CheckContext  # noqa: E402
from cap_pilot.observe import reachability, PosedWristCapture, VirtualCamera, ORDER  # noqa: E402
from cap_pilot.observe_measure import measure_state_observe, X_THRESHOLDS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "scene.py", "kinematics.py", "collision.py", "harness.py", "primitive.py", "amodal.py", "scenecfg.py")


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def make_observe_fn(scene, kin, world, est, true_state, canonical, box_like):
    """The script's observe_fn (observe_measure's contract): reachability against the planning state built from the H estimates (as the harness
    would build it: xy from the estimate, z and tilt from the truth, box yaw from the estimate, a failed estimate keeps the true pose as a
    placeholder) and against the true state; the real wrist camera posed at the accepted configuration, else the virtual camera."""
    ctx_true = CheckContext(poses=true_state.poses); cache = {}

    def observe(cam_pos, cam_quat, h_ests):
        if "ctx" not in cache:
            st, _ = estimate_to_state(true_state, h_ests, canonical, fallback=None, box_like=box_like)
            cache["ctx"] = CheckContext(poses=st.poses)
        reach = reachability(kin, world, cam_pos, cam_quat, cache["ctx"], ctx_true)
        if reach["available"]:
            with PosedWristCapture(scene) as pw:
                f1 = pw.capture(reach["q"], 1, est.W, est.H); f2 = pw.capture(reach["q"], 2, est.W, est.H)
        else:
            with VirtualCamera(scene) as vc:
                f1 = vc.capture(cam_pos, cam_quat, 1, est.W, est.H); f2 = vc.capture(cam_pos, cam_quat, 2, est.W, est.H)
        return reach, f1, f2
    return observe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene2", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--control-frac", type=float, default=0.2, help="share of the untriggered working objects observed as controls (seeded per object)")
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    a = ap.parse_args()
    path = os.path.join(a.out, "observe.jsonl")
    if os.path.exists(path) and os.path.getsize(path) > 0:        # Writer appends: a rerun into a used directory would duplicate every row
        raise SystemExit(f"{path} exists and is not empty; choose a fresh --out")
    os.makedirs(a.out, exist_ok=True)
    sam3, molmo = Sam3Client(a.sam3_url), MolmoClient(a.molmo_url)
    if not sam3.alive():
        raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}; pilot/serve_sam3.sh start")
    if not molmo.alive():
        raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
    cfg = SCENES[a.scene]; load_specs(cfg)
    scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin)
    canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
    memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo)
    hybrid = HybridGrounder(memo, memo, scale=2)
    grounders = {"H": hybrid, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)][: (a.limit or None)]
    json.dump({"scene": a.scene, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "prompts": cfg.prompts, "W": est.W, "H": est.H,
               "control_frac": a.control_frac, "conditions": list(grounders), "order": list(ORDER), "x_thresholds": list(X_THRESHOLDS), "sam3": a.sam3_url,
               "molmo": a.molmo_url, "molmo_model": molmo.model, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "perturbations": a.perturbations,
               "code": {**{f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/measure_observe.py": _hash(os.path.abspath(__file__))}},
              open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(path); t0 = time.time(); n_obs = n_invalid = 0
    try:
        for i, (l, k) in enumerate(jobs):
            poses, robot_q, _ = perturb_layout(l, k, scene.home_q, cfg)
            chk = scene.set_layout(poses, robot_q=robot_q)
            if not chk.ok:
                w.write({"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "invalid": True, "message": chk.message}); n_invalid += 1
                print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k} INVALID {chk.message}", flush=True)
                continue
            true_state = scene.world_state()
            truth = {n: p[0] for n, p in true_state.poses.items() if n in cfg.movable}
            memo.clear()
            frames = est.capture_views(seg=False); frames_hi = est.capture_views(seg=False, scale=2)
            working = list(cfg.ordered((l.target, *l.neighbors)))
            meta = {"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "target": l.target, "band": l.band, "clearance": float(l.clearance)}
            rows = measure_state_observe(est, memo, hybrid, grounders, frames, frames_hi, working, cfg.prompts, truth, scene.table_top, meta,
                                         make_observe_fn(scene, kin, world, est, true_state, canonical, cfg.box_like), control_frac=a.control_frac)
            for r in rows:
                w.write(r)
            obs = [r for r in rows if r["observe"] is not None]; n_obs += len(obs)
            summ = ", ".join(f"{r['obj'][:6]}:" + ("ok" if r["conditions"]["H"]["landing"] == r["obj"] else r["conditions"]["H"]["landing"][:5]) +
                             ("" if r["observe"] is None else f"/{r['observe']['reason'][:4]}:" + ("res" if r["observe"]["adoption"]["resolved"] else "unres")) for r in rows)
            print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k} calls={memo.n_calls} observed={len(obs)} {summ}", flush=True)
        print("done", a.out, "observed objects", n_obs, "invalid states", n_invalid)
    finally:
        w.close(); scene.close()


if __name__ == "__main__":
    main()
