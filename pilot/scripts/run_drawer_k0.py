"""Gate K0 of the kitchen drawer probe package (docs/capability-drawer-probe-predeclaration.md Section 4): label-free verdict agreement.
Scripted open and close executions on generated states whose objects stay out of the sweep zone and the approach corridor; the witnesses
W1 (hand displacement while engaged, added to W2's reading before the motion) and W2 (depth registration to the known cabinet model) are
recorded with the pre-declared verdict; the truth (the joint value) goes into the `eval` block only.
Usage: PILOT_GPU=0 pilot/run.sh python scripts/run_drawer_k0.py --out ../outputs/pilot/drawer_k0_top [--level top] [--n-open 100] [--n-close 100] [--seed 20261010]
Refuses a non-empty --out. Writes states.jsonl and meta.json."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "0"))
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import PrimitiveParams, stable_seed  # noqa: E402
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B  # noqa: E402
from cap_pilot.kitchen.scene_kitchen import KitchenScene  # noqa: E402
from cap_pilot.kitchen.world import ArticulatedWorld  # noqa: E402
from cap_pilot.kitchen.drawer import DrawerPrimitive, DrawerParams  # noqa: E402
from cap_pilot.kitchen.judges import VisualOpening, verdict_open, verdict_closed, w1_estimate  # noqa: E402
from cap_pilot.kitchen import layouts_kitchen as LK  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("scene.py", "kinematics.py", "collision.py", "planner.py", "primitive.py", "geometry2d.py", "layouts.py", "release.py", "perception.py",
          "kitchen/scenecfg_kitchen.py", "kitchen/scene_kitchen.py", "kitchen/world.py", "kitchen/drawer.py", "kitchen/judges.py", "kitchen/layouts_kitchen.py", "assets/kitchen_drawer_b.bddl")


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def _default(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    raise TypeError(str(type(o)))


def q_cmd_open(rng) -> tuple:
    """The pre-declared mixture of commanded openings: half full, a quarter near the threshold, a quarter partial."""
    u = rng.uniform()
    if u < 0.5:
        return -0.155, "full"
    if u < 0.75:
        return float(rng.choice([-0.145, -0.135])), "near_threshold"
    return float(rng.uniform(-0.12, -0.06)), "partial"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--level", default="top"); ap.add_argument("--n-open", type=int, default=100); ap.add_argument("--n-close", type=int, default=100)
    ap.add_argument("--seed", type=int, default=20261010); ap.add_argument("--r-box", default=None, help="x_lo,x_hi,y_lo,y_hi of R (defaults to layouts_kitchen.R_DEFAULT)")
    ap.add_argument("--w2", default="v1", choices=("v1", "v2"), help="W2 rule: v1 = the frozen global mode (Section 4); v2 = the outermost mode with the handle bar excluded (Amendments 5 (i) / 6); the other rule's median is recorded as q_hat_alt")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory")
    os.makedirs(out, exist_ok=True)
    cfg = KITCHEN_B; load_specs(cfg)
    s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
    prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(contact_close_steps=0), DrawerParams())
    vis = VisualOpening(s, cfg.cameras, rule=("outermost" if a.w2 == "v2" else "global"), exclude_bar=(a.w2 == "v2")); cab = s.cabinet; lv = a.level
    r_box = tuple(float(v) for v in a.r_box.split(",")) if a.r_box else LK.R_DEFAULT
    zones = LK.zones_from_scene(s, lv, r_box=r_box)
    pre = os.path.join(HERE, "..", "..", "docs", "capability-drawer-probe-predeclaration.md")
    meta = {"gate": "K0", "level": lv, "n_open": a.n_open, "n_close": a.n_close, "seed": a.seed, "r_box": list(r_box), "w2": a.w2, "zones": {k2: v for k2, v in zones.__dict__.items() if k2 != "sweep_rect"},
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_drawer_k0.py": _hash(os.path.abspath(__file__)),
            "predeclaration_sha1": _hash(pre) if os.path.exists(pre) else None, "drawer_params": prim.dp.__dict__, "primitive_params": prim.p.__dict__, "gpu": os.environ.get("PILOT_GPU"),
            "cabinet_pos": cab.pos.tolist(), "table_top": s.table_top}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1, default=_default)
    t_start = time.time(); n_done = 0
    jobs = [("open", i) for i in range(a.n_open)] + [("close", i) for i in range(a.n_close)]
    with open(os.path.join(out, "states.jsonl"), "a") as f:
        for skill, i in jobs:
            rng = np.random.default_rng([a.seed, 0 if skill == "open" else 1, i])
            lay = None
            for _ in range(10):
                lay = LK.sample_parent(rng, zones, cfg, prim.gripper_geom(), lv, None, hidden_p=0.0, clear_corridor=True)
                if lay is not None:
                    break
            rec = {"skill": skill, "index": i, "level": lv, "state_id": f"k0-{lv}-{skill}-{i:03d}"}
            if lay is None:
                rec["invalid"] = "no layout"; f.write(json.dumps(rec, default=_default) + "\n"); continue
            lay.layout_id = rec["state_id"]; lay.parent_id = rec["state_id"]
            poses, robot_q, rng_k = LK.perturb(lay, 0, s.home_q, cfg)
            if skill == "open":
                q0 = float(rng.uniform(-0.01, 0.005)); q_cmd, cls = q_cmd_open(rng)
            else:
                q0 = float(rng.uniform(-0.16, -0.10)); q_cmd, cls = cab.drawers[lv].range[1], "to_stop"
            chk = s.set_state(poses, drawer_q={l2: (q0 if l2 == lv else 0.0) for l2 in cab.drawers}, robot_q=robot_q)
            rec.update({"layout": lay.to_dict(), "q0_truth": q0, "q_cmd": q_cmd, "cmd_class": cls, "set_state_ok": chk.ok, "set_state": chk.message})
            if not chk.ok:
                rec["invalid"] = "set_state"; f.write(json.dumps(rec, default=_default) + "\n"); continue
            w.set_joints(s.drawer_state())
            t0 = time.time()
            w2b = vis.estimate(lv)
            if skill == "open":
                r = prim.execute_open(lv, q_cmd, rec["state_id"], rng_k, q_planned=s.drawer_q(lv))
            else:
                r = prim.execute_close(lv, rec["state_id"], rng_k, q_planned=s.drawer_q(lv))
            w2a = vis.estimate(lv)
            q1 = w1_estimate(w2b.q_hat, r.monitor.get("w1_dq", 0.0)) if r.monitor else None
            verdict = verdict_open(q1, w2a.q_hat) if skill == "open" else verdict_closed(q1, w2a.q_hat)
            q_truth = s.drawer_q(lv)
            rec.update({"record": r.d(), "w2_before": w2b.__dict__, "w2_after": w2a.__dict__, "w1_q": q1, "verdict": verdict, "wall": time.time() - t0,
                        "eval": {"q_truth_after": q_truth, "is_open": bool(q_truth < -0.14), "is_close": bool(q_truth > 0.0), "closed_band": bool(q_truth > -0.005),
                                 "w2_err": None if w2a.q_hat is None else float(w2a.q_hat - q_truth), "w1_err": None if q1 is None else float(q1 - q_truth),
                                 "w2_before_err": None if w2b.q_hat is None else float(w2b.q_hat - q0),
                                 "w2_alt_err": None if w2a.q_hat_alt is None else float(w2a.q_hat_alt - q_truth), "w2_before_alt_err": None if w2b.q_hat_alt is None else float(w2b.q_hat_alt - q0)}})
            f.write(json.dumps(rec, default=_default) + "\n"); f.flush(); n_done += 1
            if n_done % 10 == 0 or not r.success:
                print(f"[{n_done}/{len(jobs)}] {time.time()-t_start:.0f}s {rec['state_id']} {cls} q0 {q0:+.3f} cmd {q_cmd:+.3f} -> truth {q_truth:+.4f} W1 {q1} W2 {w2a.q_hat} verdict {verdict} success {r.success} stage {r.failure_stage} monitor {({k2: r.monitor[k2] for k2 in ('steps', 'stalled', 'slipped', 'hold_steps', 'touch_steps')} if r.monitor else {})}", flush=True)
    print(f"done: {n_done} states in {time.time()-t_start:.0f}s", flush=True)
    s.close()


if __name__ == "__main__":
    main()
