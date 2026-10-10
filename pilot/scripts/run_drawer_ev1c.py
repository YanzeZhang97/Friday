"""E-V1c (docs/capability-drawer-probe-predeclaration.md Amendment 6): the known-geometry gate's chain with two zero-learning preparation
rules changed for the level's geometry, on the layouts of the frozen E-V1 run of that level:
  (1) temporary placements for relocated objects are drawn from the object zone R OUTSIDE the level's approach corridor (middle:
      x in [-0.40, -0.20] x y in [-0.12, 0.30]); the sweep rule, the corridor rule and the neighbour rule all use it;
  (2) the corridor rule is repeated until the open plan succeeds, at most --max-corridor times; the object moved is the one the planner's
      failed plan collided with most often (bookkeeping of DrawerPrimitive.plan_open, D-v1.1); if the planner names none, the nearest
      object inside the corridor box; if there is none, the chain stops.
Everything else as E-V1b (Amendment 1's neighbour rule on by default): the same skills, seeds, truth clauses and gate thresholds. W2 is
recorded with the v2 rule (outermost mode, bar excluded; Amendments 5 (i) / 6) and the v1 median beside it; the planner uses the true
drawer value (P6 on known geometry), so W2 decides nothing here.
Usage: PILOT_GPU=1 pilot/run.sh python scripts/run_drawer_ev1c.py --out ../outputs/pilot/drawer_ev1c_middle --level middle --layouts-from ../outputs/pilot/drawer_ev1_middle
Refuses a non-empty --out. Writes layouts.json (a copy), states.jsonl, meta.json."""
from __future__ import annotations
import argparse, dataclasses, hashlib, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import PrimitiveParams, Dest, stable_seed  # noqa: E402
from cap_pilot.scene import WorldState  # noqa: E402
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B  # noqa: E402
from cap_pilot.kitchen.scene_kitchen import KitchenScene  # noqa: E402
from cap_pilot.kitchen.world import ArticulatedWorld  # noqa: E402
from cap_pilot.kitchen.drawer import DrawerPrimitive, DrawerParams, drawer_dest  # noqa: E402
from cap_pilot.kitchen.judges import VisualOpening, verdict_open, verdict_closed, w1_estimate  # noqa: E402
from cap_pilot.kitchen import layouts_kitchen as LK  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("scene.py", "kinematics.py", "collision.py", "planner.py", "primitive.py", "geometry2d.py", "layouts.py", "release.py", "perception.py",
          "kitchen/scenecfg_kitchen.py", "kitchen/scene_kitchen.py", "kitchen/world.py", "kitchen/drawer.py", "kitchen/judges.py", "kitchen/layouts_kitchen.py", "assets/kitchen_drawer_b.bddl")
SWEEP_MARGIN = 0.02
Q_TARGET = -0.15
MAX_RELOC = 2                       # the sweep rule's cap, as frozen
R_OUT = {"middle": (-0.40, -0.20, -0.12, 0.30), "top": (-0.40, -0.17, -0.12, 0.30)}   # R minus the level's corridor box (Amendment 4)


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def _default(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(str(type(o)))


def plan_poses(scene, hidden, parking):
    """The planner's world: true poses of everything except the hidden object, believed at a parking spot (unobservable in the closed drawer)."""
    st = scene.world_state(); poses = dict(st.poses)
    if hidden is not None:
        info = scene.objects[hidden]
        poses[hidden] = (np.array([parking[0], parking[1], info.rest_z]), info.canonical_quat.copy())
    return WorldState(poses, st.robot_q.copy())


def side_effects(scene, pre_poses, moved: set) -> dict:
    out = {}
    for n in scene.movable:
        if n in moved:
            continue
        p, _ = scene.object_pose(n)
        out[n] = {"disp": float(np.linalg.norm(p[:2] - pre_poses[n][0][:2])), "tilt": float(scene.tilt_deg(n)), "off_table": bool(p[2] < scene.table_top - 0.05)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--level", default="middle"); ap.add_argument("--layouts-from", required=True)
    ap.add_argument("--k", type=int, default=3); ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-corridor", type=int, default=4, help="the corridor rule is repeated up to this many relocations per state")
    ap.add_argument("--tmp-zone", default="outside-corridor", choices=("outside-corridor", "r-tmp"))
    ap.add_argument("--no-neighbor-rule", dest="neighbor_rule", action="store_false", help="turn off Amendment 1's neighbour rule (on by default)")
    ap.add_argument("--w2", default="v2", choices=("v1", "v2"))
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory")
    os.makedirs(out, exist_ok=True)
    cfg = KITCHEN_B; load_specs(cfg)
    s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
    prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(contact_close_steps=0), DrawerParams())
    vis = VisualOpening(s, cfg.cameras, rule=("outermost" if a.w2 == "v2" else "global"), exclude_bar=(a.w2 == "v2")); cab = s.cabinet; lv = a.level
    zones = LK.zones_from_scene(s, lv)
    zones_tmp = dataclasses.replace(zones, r_tmp_box=R_OUT[lv]) if a.tmp_zone == "outside-corridor" else zones
    region_xy = cab.region_center(lv, 0.0)[:2]
    lays = LK.load(os.path.join(a.layouts_from, "layouts.json"))
    LK.save(lays, os.path.join(out, "layouts.json"))
    jobs = [(l, kk) for l in lays for kk in range(a.k)]
    if a.limit:
        jobs = jobs[: a.limit]
    far = cfg.parking[-1]
    pre = os.path.join(HERE, "..", "..", "docs", "capability-drawer-probe-predeclaration.md")
    meta = {"gate": "E-V1c", "amendment": 6, "level": lv, "n_layouts": len(lays), "k": a.k, "n_states": len(jobs), "layouts_from": a.layouts_from, "tmp_zone": a.tmp_zone, "r_out": R_OUT[lv],
            "max_corridor": a.max_corridor, "neighbor_rule": bool(a.neighbor_rule), "w2": a.w2, "q_target": Q_TARGET, "sweep_margin": SWEEP_MARGIN, "max_reloc": MAX_RELOC,
            "zones": {k2: v for k2, v in zones.__dict__.items() if k2 != "sweep_rect"}, "zones_tmp_r_tmp_box": list(zones_tmp.r_tmp_box),
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_drawer_ev1c.py": _hash(os.path.abspath(__file__)),
            "predeclaration_sha1": _hash(pre) if os.path.exists(pre) else None, "drawer_params": prim.dp.__dict__, "primitive_params": prim.p.__dict__, "gpu": os.environ.get("PILOT_GPU"),
            "cabinet_pos": cab.pos.tolist(), "table_top": s.table_top}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1, default=_default)
    t_start = time.time(); n_ok = 0

    def tmp_candidates(lay, kk, tag, obj, ps):
        return LK.temporary_placements(np.random.default_rng(stable_seed(lay.layout_id, kk, tag, obj)), zones_tmp, obj, {n: (p[0][0], p[0][1], 0.0) for n, p in ps.poses.items()}, 24)

    def first_valid(cands, ps, obj, lay, kk, tag):
        return next((c for c in cands if prim.rollout(ps, obj, Dest("region", "T", c, 0.02), stable_seed(lay.layout_id, kk, tag, obj, c)).all_ok), None)

    with open(os.path.join(out, "states.jsonl"), "a") as f:
        for idx, (lay, kk) in enumerate(jobs):
            t_state = time.time()
            poses, robot_q, rng = LK.perturb(lay, kk, s.home_q, cfg)
            z_surface = {lay.hidden: cab.drawers[lv].floor_top_z} if lay.hidden else None
            if lay.hidden:
                poses[lay.hidden] = (float(region_xy[0]) + (poses[lay.hidden][0] - lay.poses[lay.hidden][0]), float(region_xy[1]) + (poses[lay.hidden][1] - lay.poses[lay.hidden][1]), poses[lay.hidden][2])
            chk = s.set_state(poses, drawer_q={l2: 0.0 for l2 in cab.drawers}, robot_q=robot_q, z_surface=z_surface)
            rec = {"state_id": f"{lay.layout_id}-{kk}", "layout": lay.to_dict(), "k": kk, "level": lv, "set_state_ok": chk.ok, "set_state": chk.message, "calls": [], "chain": []}
            if not chk.ok:
                rec["invalid"] = True; f.write(json.dumps(rec, default=_default) + "\n"); continue
            pre_poses = {n: (v[0].copy(), v[1].copy()) for n, v in s.world_state().poses.items()}
            moved = set()
            w.set_joints(s.drawer_state())
            ps = plan_poses(s, lay.hidden, far)
            # (i) the zero-learning sweep rule on the planner's world (the hidden object is not in it), placements in the level's temporary zone
            clr = w.sweep_clearance(lv, 0.0, Q_TARGET, {n: p for n, p in ps.poses.items() if n != lay.hidden})
            blockers = sorted([n for n, v in clr.items() if v < SWEEP_MARGIN], key=lambda n: clr[n])
            rec["sweep_clearance"] = clr; rec["blockers"] = blockers
            ok = True; stop = None
            for j, obj in enumerate(blockers[:MAX_RELOC]):
                ps = plan_poses(s, lay.hidden, far)
                cands = tmp_candidates(lay, kk, "tmp", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "R")
                if chosen is None:
                    rec["chain"].append({"step": "relocate", "obj": obj, "candidates": len(cands), "valid_found": False}); ok = False; stop = "relocate_plan"; break
                r = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{rec['state_id']}-reloc{j}", rng, plan_state=ps)
                moved.add(obj)
                rec["calls"].append({"skill": "relocate", "obj": obj, "dest": list(chosen), "candidates": len(cands), "record": r.d()})
                rec["chain"].append({"step": "relocate", "obj": obj, "success": r.success, "stage": r.failure_stage})
                if not r.success:
                    ok = False; stop = "relocate"; break
            if ok:
                # (ii) open; the corridor rule repeated: move what the failed plan collided with, re-plan, up to --max-corridor times
                n_corr = 0; r = None
                while True:
                    w.set_joints(s.drawer_state()); ps = plan_poses(s, lay.hidden, far)
                    w2b = vis.estimate(lv)
                    r = prim.execute_open(lv, Q_TARGET, f"{rec['state_id']}-open{n_corr}", rng, q_planned=s.drawer_q(lv), poses_plan=ps.poses)
                    if r.success or r.failure_stage != "open_plan" or n_corr >= a.max_corridor:
                        break
                    named = {n: c for n, c in getattr(prim, "last_open_blockers", {}).items() if n in ps.poses and n != lay.hidden}
                    corr = sorted([(n, float(np.hypot(p[0][0] - cab.pos[0], p[0][1] - cab.face_pos(lv, 0.0)[1]))) for n, p in ps.poses.items() if n != lay.hidden and zones.in_corridor(LK.footprint(n, (p[0][0], p[0][1], 0.0)))], key=lambda t: t[1])
                    if named:
                        obj, rule = max(named.items(), key=lambda t: t[1])[0], "planner"
                    elif corr:
                        obj, rule = corr[0][0], "box"
                    else:
                        obj, rule = None, None
                    rec["chain"].append({"step": "open_plan_failed", "attempt": n_corr, "blockers_named": named, "corridor_objects": [c[0] for c in corr], "chosen": obj, "rule": rule})
                    if obj is None:
                        break
                    cands = tmp_candidates(lay, kk, f"tmpc{n_corr}", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "Rc")
                    if chosen is None:
                        rec["chain"].append({"step": "relocate_corridor", "obj": obj, "candidates": len(cands), "valid_found": False}); break
                    r2 = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{rec['state_id']}-relocc{n_corr}", rng, plan_state=ps); moved.add(obj); n_corr += 1
                    rec["calls"].append({"skill": "relocate", "obj": obj, "dest": list(chosen), "corridor": True, "rule": rule, "candidates": len(cands), "record": r2.d()})
                    rec["chain"].append({"step": "relocate_corridor", "obj": obj, "success": r2.success, "stage": r2.failure_stage, "rule": rule})
                    if not r2.success:
                        break
                if r is None or (not r.success and r.failure_stage != "open_plan" and False):
                    pass
                w2a = vis.estimate(lv)
                q1 = w1_estimate(w2b.q_hat, r.monitor.get("w1_dq", 0.0)) if r.monitor else None
                q_truth = s.drawer_q(lv)
                rec["calls"].append({"skill": "open", "record": r.d(), "w2_before": w2b.__dict__, "w2_after": w2a.__dict__, "w1_q": q1, "verdict": verdict_open(q1, w2a.q_hat),
                                     "eval": {"q_truth_after": q_truth, "is_open": bool(q_truth < -0.14), "side_effects": side_effects(s, pre_poses, moved)}})
                rec["chain"].append({"step": "open", "success": r.success, "stage": r.failure_stage, "truth_open": bool(q_truth < -0.14), "corridor_relocations": n_corr})
                if not r.success:
                    ok = False; stop = "open"
            if ok:
                w.set_joints(s.drawer_state()); ps = plan_poses(s, lay.hidden, far)
                if a.neighbor_rule:
                    gp = prim.plan_grasp(ps, lay.target, s.robot_q(), stable_seed(rec["state_id"], "gcheck"))
                    if gp is None:
                        px = ps.poses[lay.target][0]
                        others = [(n, float(np.linalg.norm(p[0][:2] - px[:2]))) for n, p in ps.poses.items() if n not in (lay.target, lay.hidden) and n not in moved and n in lay.neighbors]
                        rec["chain"].append({"step": "grasp_plan_failed", "neighbors_by_distance": sorted(others, key=lambda t: t[1])})
                        if others:
                            obj = min(others, key=lambda t: t[1])[0]
                            cands = tmp_candidates(lay, kk, "tmpn", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "Rn")
                            if chosen is not None:
                                r2 = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{rec['state_id']}-relocn", rng, plan_state=ps); moved.add(obj)
                                rec["calls"].append({"skill": "relocate", "obj": obj, "dest": list(chosen), "neighbor": True, "candidates": len(cands), "record": r2.d()})
                                rec["chain"].append({"step": "relocate_neighbor", "obj": obj, "success": r2.success, "stage": r2.failure_stage})
                                w.set_joints(s.drawer_state()); ps = plan_poses(s, lay.hidden, far)
                            else:
                                rec["chain"].append({"step": "relocate_neighbor", "obj": obj, "valid_found": False})
                r = prim.execute(lay.target, drawer_dest(lv), f"{rec['state_id']}-place", rng, plan_state=ps)
                moved.add(lay.target)
                pos = s.object_pose(lay.target)[0]
                in_region = prim.dest_check(lay.target, drawer_dest(lv), pos)
                rec["calls"].append({"skill": "place_in", "obj": lay.target, "record": r.d(), "eval": {"in_region": bool(in_region), "pos": pos.tolist(), "hidden_present": lay.hidden is not None,
                                                                                                       "hidden_pos": None if lay.hidden is None else s.object_pose(lay.hidden)[0].tolist(), "side_effects": side_effects(s, pre_poses, moved)}})
                rec["chain"].append({"step": "place_in", "success": r.success, "stage": r.failure_stage, "truth_in_region": bool(in_region)})
                if not r.success:
                    ok = False; stop = "place_in"
            if ok:
                w.set_joints(s.drawer_state()); ps = plan_poses(s, lay.hidden, far)
                w2b = vis.estimate(lv)
                r = prim.execute_close(lv, f"{rec['state_id']}-close", rng, q_planned=s.drawer_q(lv), poses_plan=ps.poses)
                w2a = vis.estimate(lv)
                q1 = w1_estimate(w2b.q_hat, r.monitor.get("w1_dq", 0.0)) if r.monitor else None
                q_truth = s.drawer_q(lv)
                rec["calls"].append({"skill": "close", "record": r.d(), "w2_before": w2b.__dict__, "w2_after": w2a.__dict__, "w1_q": q1, "verdict": verdict_closed(q1, w2a.q_hat),
                                     "close_blockers": dict(getattr(prim, "last_close_blockers", {})) if not r.success else {},
                                     "eval": {"q_truth_after": q_truth, "is_close": bool(q_truth > 0.0), "closed_band": bool(q_truth > -0.005), "side_effects": side_effects(s, pre_poses, moved)}})
                rec["chain"].append({"step": "close", "success": r.success, "stage": r.failure_stage, "truth_closed": bool(q_truth > 0.0)})
                if not r.success:
                    ok = False; stop = "close"
            q_final = s.drawer_q(lv); pos_x = s.object_pose(lay.target)[0]
            se = side_effects(s, pre_poses, moved | ({lay.hidden} if lay.hidden else set()))
            viol = any(v["disp"] > 0.05 or v["tilt"] > 45.0 or v["off_table"] for v in se.values())
            x_in = bool(prim.dest_check(lay.target, drawer_dest(lv), pos_x)) if q_final > -0.16 else False
            rec["eval"] = {"task_success": bool(x_in and q_final > 0.0 and not viol), "x_in_region_final": x_in, "q_final": q_final, "is_close_final": bool(q_final > 0.0),
                           "side_effect_violation": viol, "side_effects_final": se, "hidden": lay.hidden, "chain_ok": ok, "stop": stop}
            rec["wall"] = time.time() - t_state; rec["sim_seconds"] = sum(c["record"]["sim_seconds"] for c in rec["calls"] if "record" in c)
            f.write(json.dumps(rec, default=_default) + "\n"); f.flush()
            n_ok += int(rec["eval"]["task_success"])
            print(f"[{idx+1}/{len(jobs)}] {time.time()-t_start:.0f}s {rec['state_id']} blockers {blockers} chain {[(c['step'], c.get('success', c.get('chosen'))) for c in rec['chain']]} task {rec['eval']['task_success']} (so far {n_ok}) wall {rec['wall']:.1f}s", flush=True)
    print(f"done: {len(jobs)} states, task success {n_ok} in {time.time()-t_start:.0f}s", flush=True)
    s.close()


if __name__ == "__main__":
    main()
