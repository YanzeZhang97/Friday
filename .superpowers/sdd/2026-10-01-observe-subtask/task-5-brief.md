### Task 5: Measurement driver and smoke runs

**Files:**
- Create: `pilot/scripts/measure_observe.py`
- Verification: a two-state smoke run per scene (needs SAM3 on 8114 and Molmo on 8122 up: `pilot/serve_sam3.sh status`, `pilot/serve_molmo.sh status`; GPU 1 for the simulator)

**Interfaces:**
- Consumes: Task 3 (`reachability`, `PosedWristCapture`, `VirtualCamera`), Task 4 (`measure_state_observe`), Task 2 (`HybridGrounder`), `grounding_measure.Memo`, `perception.estimate_to_state`, `collision.CheckContext`, `kinematics.Kin`, `collision.KinematicWorld`, `harness.Writer`, `harness.perturb_layout`, `layouts.load`, `layouts.load_specs`, `scenecfg.SCENES`.
- Produces: `outputs/pilot/<out>/observe.jsonl` (one row per working object per state, `measure_state_observe`'s rows plus `invalid` rows for states that fail `set_layout`) and `meta.json` (`scene, layouts_from, n_states, prompts, W, H, control_frac, conditions, order, x_thresholds, sam3, molmo, molmo_model, started, code` hashes of the pinned files).

- [ ] **Step 1: Write the driver**

```python
# pilot/scripts/measure_observe.py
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
PINNED = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "scene.py", "kinematics.py", "collision.py")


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
               "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}}, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(path); t0 = time.time(); n_obs = 0
    for i, (l, k) in enumerate(jobs):
        poses, robot_q, _ = perturb_layout(l, k, scene.home_q, cfg)
        chk = scene.set_layout(poses, robot_q=robot_q)
        if not chk.ok:
            w.write({"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "invalid": True, "message": chk.message}); continue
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
    w.close(); scene.close(); print("done", a.out, "observed objects", n_obs)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Smoke-run both scenes on two states**

Run (servers up, nothing else talking to Molmo):

```
pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_smoke2 --limit 2 --control-frac 1.0
pilot/run.sh python scripts/measure_observe.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/observe_smoke1 --limit 2 --control-frac 1.0
```

Expected: each prints two state lines and `done`; `observe.jsonl` holds 6 rows per scene, each with `home`, `conditions` (H, T, P2x), `trigger`, and `observe` (every object observed because `--control-frac 1.0`): 9 views each with `reach`, `available`, `cam` (`hypothetical` True exactly when `available` is False), `adoption`. Then check with a short Python read: the per-state wall time printed (expect 60 to 120 s per state with every object observed; the real runs observe fewer objects), the share of available views per tier, that at least one `A-S` view resolved something, and that `conditions.H.grounding.*.instance_index` is present. Record the per-state time and the available share in the task report; Task 7 scales the run estimate from them.

- [ ] **Step 3: Check that the home frames are unchanged after an observation**

Run a one-off check (scratch, not committed) that captures `agentview` before and after one `measure_state_observe` call on a smoke state and compares the arrays with `np.array_equal`; expected identical. This repeats Task 3's restoration test with the full driver in the loop.

- [ ] **Step 4: Snapshot**

Run `snap.sh` with the message `observe: driver and smoke`.

---

