"""Gate G0 of the kitchen drawer probe package (docs/capability-drawer-probe-predeclaration.md Section 3): infrastructure checks, the reach
check per level, the reach grid for the placement zone R, and a smoke run of open / place_in / close whose figures are not used.
Usage: PILOT_GPU=0 pilot/run.sh python scripts/run_drawer_g0.py --out ../outputs/pilot/drawer_g0_smoke [--levels top,middle,bottom] [--smoke-states 2] [--skip-grid]
Refuses a non-empty --out. Writes report.json, smoke_calls.jsonl, grid.json and meta.json (module hashes)."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "0"))
import mujoco  # noqa: E402
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import CheckContext  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import PrimitiveParams, stable_seed  # noqa: E402
from cap_pilot.scene import WorldState  # noqa: E402
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B  # noqa: E402
from cap_pilot.kitchen.scene_kitchen import KitchenScene  # noqa: E402
from cap_pilot.kitchen.world import ArticulatedWorld  # noqa: E402
from cap_pilot.kitchen.drawer import DrawerPrimitive, DrawerParams, drawer_dest, hand_quat_facing  # noqa: E402
from cap_pilot.kitchen.judges import VisualOpening, verdict_open, verdict_closed, w1_estimate  # noqa: E402
from cap_pilot.kitchen import layouts_kitchen as LK  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("scene.py", "kinematics.py", "collision.py", "planner.py", "primitive.py", "predicates.py", "geometry2d.py", "scenecfg.py", "layouts.py", "release.py", "perception.py",
          "kitchen/scenecfg_kitchen.py", "kitchen/scene_kitchen.py", "kitchen/world.py", "kitchen/drawer.py", "kitchen/judges.py", "kitchen/layouts_kitchen.py", "assets/kitchen_drawer_b.bddl")


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def _default(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    raise TypeError(str(type(o)))


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--levels", default="top,middle,bottom"); ap.add_argument("--smoke-states", type=int, default=2)
    ap.add_argument("--skip-grid", action="store_true"); ap.add_argument("--reach-trials", type=int, default=20); ap.add_argument("--collision-samples", type=int, default=50)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory")
    os.makedirs(out, exist_ok=True)
    t_start = time.time()
    cfg = KITCHEN_B; load_specs(cfg)
    report = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "levels_requested": a.levels.split(",")}
    meta = {"code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_drawer_g0.py": _hash(os.path.abspath(__file__)),
            "predeclaration_sha1": _hash(os.path.join(HERE, "..", "..", "docs", "capability-drawer-probe-predeclaration.md")), "gpu": os.environ.get("PILOT_GPU")}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)

    # ---------------- G0-1 scene
    s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
    prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(contact_close_steps=0), DrawerParams())
    cab = s.cabinet
    report["G0-1"] = {"table_top": s.table_top, "base_pos": s.base_pos.tolist(), "base_quat": s.base_quat.tolist(), "cabinet_pos": cab.pos.tolist(), "cabinet_quat": cab.quat.tolist(),
                      "axis": cab.axis.tolist(), "top_z": cab.top_z, "half_width_x": cab.half_width_x,
                      "drawers": {lv: {"range": d.range, "floor_top_z": d.floor_top_z, "panel_face_offset": d.panel_face_offset, "bar_offset": d.bar_offset.tolist(),
                                       "bar_world_q0": cab.bar_pos(lv, 0.0).tolist(), "region_half": d.region_half.tolist(), "region_center_q0": cab.region_center(lv, 0.0).tolist(),
                                       "panel_aabb0": [d.panel_aabb0[0].tolist(), d.panel_aabb0[1].tolist()]} for lv, d in cab.drawers.items()},
                      "objects": {n: {"height": o.height, "half_xy": o.half_xy.tolist(), "rest_z": o.rest_z} for n, o in s.objects.items()},
                      "gripper": {"HAND_HALF_LEN": w.HAND_HALF_LEN, "HAND_HALF_W": w.HAND_HALF_W, "HAND_BOTTOM_ABOVE_TCP": w.HAND_BOTTOM_ABOVE_TCP, "FINGERTIP_BELOW_PAD": w.FINGERTIP_BELOW_PAD},
                      "cabinet_inside_init_region": bool(abs(cab.pos[0] - 0.0) <= 0.0101 and abs(cab.pos[1] + 0.30) <= 0.0101)}
    report["G0-1"]["cavity_height_top"] = float(min(s._geom_world_aabb(g)[0][2] for g in cab.base_geoms if s._geom_world_aabb(g)[0][2] > cab.drawers["top"].floor_top_z + 0.02) - cab.drawers["top"].floor_top_z)
    log(f"G0-1 scene: table_top {s.table_top:.4f} cabinet {np.round(cab.pos, 4).tolist()} cavity(top) {report['G0-1']['cavity_height_top']:.4f}")

    # ---------------- G0-2 kinematics
    rng = np.random.default_rng(20261009)
    errs = []
    for _ in range(20):
        q = np.clip(s.home_q + rng.normal(0, 0.5, 7), k.lower + 0.05, k.upper - 0.05)
        hp, hq = w.hand_pose_at(q); pp, pq = k.fk_hand(q)
        ang = float(np.degrees(2 * np.arccos(min(1.0, abs(float(np.dot(hq, pq)))))))
        errs.append((float(np.linalg.norm(hp - pp)), ang))
    errs = np.array(errs)
    ik_ok = 0; ik_tries = 0
    for lv in ("top", "middle"):
        for pitch in (0.0, 0.35):
            a_dir, c_dir = prim.approach_axes(pitch)
            hq = hand_quat_facing(a_dir, c_dir)
            tcp = cab.bar_pos(lv, 0.0) - a_dir * 0.06
            r = k.ik_tcp(tcp, hq); ik_tries += 1
            ik_ok += int(r.ok and np.linalg.norm(k.fk_tcp(r.q) - tcp) < 0.005)
    report["G0-2"] = {"fk_pos_max": float(errs[:, 0].max()), "fk_ang_max_deg": float(errs[:, 1].max()), "ik_pregrasp_ok": f"{ik_ok}/{ik_tries}",
                      "pass": bool(errs[:, 0].max() <= 0.001 and errs[:, 1].max() <= 1.0)}
    log(f"G0-2 FK max {errs[:, 0].max():.5f} m / {errs[:, 1].max():.3f} deg; horizontal IK at the handles {ik_ok}/{ik_tries}")

    # ---------------- G0-3 articulated world against the live simulator's contacts
    st = s.world_state(); dis = 0; n_checked = 0; detail = []
    for i in range(a.collision_samples):
        lv = str(rng.choice(["top", "middle", "bottom"])); qd = float(rng.uniform(-0.16, 0.01))
        pitch = float(rng.choice([0.0, 0.35, 0.7])); a_dir, c_dir = prim.approach_axes(pitch); hq = hand_quat_facing(a_dir, c_dir)
        tcp = cab.bar_pos(lv, qd) - a_dir * rng.uniform(-0.02, 0.10) + np.array([rng.uniform(-0.12, 0.12), 0.0, rng.uniform(-0.04, 0.04)])
        r = k.ik_tcp(tcp, hq)
        if not r.ok:
            continue
        w.set_joints({l2: 0.0 for l2 in cab.drawers}); w.set_joints({lv: qd}); w.grasped_level = None
        res = w.check(r.q, CheckContext(poses=st.poses, eps=0.0))
        kin_pen = [(p[0], p[1], round(p[2], 5)) for p in res.pairs if p[2] < -0.001 and (("cabinet" in p[0]) or ("cabinet" in p[1]))]   # penetrations deeper than 1 mm
        # live model
        d = s.data
        snap = s.snapshot()
        d.qpos[s.jadr] = r.q; d.qpos[s.finger_adr] = [0.04, -0.04]
        for l2 in cab.drawers:
            d.qpos[cab.drawers[l2].qpos_adr] = 0.0
        d.qpos[cab.drawers[lv].qpos_adr] = qd
        mujoco.mj_forward(s.model, d)
        live = set()
        for c in range(d.ncon):
            con = d.contact[c]
            b1 = mujoco.mj_id2name(s.model, mujoco.mjtObj.mjOBJ_BODY, s.model.geom_bodyid[con.geom1]) or ""
            b2 = mujoco.mj_id2name(s.model, mujoco.mjtObj.mjOBJ_BODY, s.model.geom_bodyid[con.geom2]) or ""
            rob = {b1.startswith(("robot0", "gripper0")), b2.startswith(("robot0", "gripper0"))}
            cabc = {b1.startswith(cab.name), b2.startswith(cab.name)}
            if con.dist < -0.001 and True in rob and True in cabc:
                live.add((b1, b2, round(float(con.dist), 5)))
        s.restore(snap)
        n_checked += 1
        agree = (len(kin_pen) > 0) == (len(live) > 0)
        dis += int(not agree)
        if not agree:
            kind = "false_negative" if live and not kin_pen else "false_positive"    # false negative: the live simulator penetrates, the kinematic world says free
            detail.append({"kind": kind, "level": lv, "q": qd, "kin": kin_pen[:3], "live": sorted(live)[:3], "robot_q": r.q.tolist(), "tcp": tcp.tolist(), "pitch": pitch, "ncon_live": int(d.ncon)})
    w.set_joints({lv: 0.0 for lv in cab.drawers})
    fn = sum(x["kind"] == "false_negative" for x in detail); fp = sum(x["kind"] == "false_positive" for x in detail)
    report["G0-3"] = {"n_checked": n_checked, "disagreements": dis, "false_negatives": fn, "false_positives": fp, "detail": detail[:10], "pass": fn == 0, "tolerance_m": 0.001,
                      "note": "pass = no configuration where the live simulator penetrates the cabinet and the kinematic world reports free; false positives (the kinematic world's 2 cm margin on robot geoms makes MuJoCo's box-box collider report spurious deep contacts for the small pad against a thin wall) are counted and reported"}
    log(f"G0-3 collision agreement: {n_checked - dis}/{n_checked} (false negatives {fn}, false positives {fp})")

    # ---------------- G0-4 joints
    errs4 = []
    for lv in cab.drawers:
        for qd in (-0.15, -0.07, 0.0):
            s.set_drawer_q(lv, qd); errs4.append(abs(s.drawer_q(lv) - qd))
            c_model = cab.region_center(lv, qd); c_live = s.data.site_xpos[cab.drawers[lv].region_site]
            errs4.append(float(np.linalg.norm(c_model - c_live)))
        s.set_drawer_q(lv, 0.0)
    report["G0-4"] = {"max_err": float(max(errs4)), "pass": max(errs4) < 1e-6}
    log(f"G0-4 joint round trip and region motion: max err {max(errs4):.2e}")

    # ---------------- G0-5 reach per level (objects parked away; drawer closed)
    parked = {n: (float(x), float(y), 0.0) for n, (x, y) in zip(cfg.graspable, cfg.parking)}
    assert s.set_state(parked).ok
    levels = a.levels.split(","); reach = {}
    for lv in levels:
        ok = 0; walls = []; cands = {}
        for t in range(a.reach_trials):
            q_start = s.home_q + np.random.default_rng(stable_seed("g0-reach", lv, t)).uniform(-0.005, 0.005, 7)
            w.set_joints({l2: 0.0 for l2 in cab.drawers})
            t0 = time.time()
            plan = prim.plan_open(lv, 0.0, -0.15, q_start, stable_seed("g0", lv, t), s.world_state().poses)
            walls.append(time.time() - t0)
            if plan is not None:
                ok += 1; key = f"p{plan.pitch:.2f}f{plan.flip:+.0f}"; cands[key] = cands.get(key, 0) + 1
            else:
                cands["fail:" + prim._last_fail.detail[:120]] = cands.get("fail:" + prim._last_fail.detail[:120], 0) + 1
        reach[lv] = {"ok": ok, "n": a.reach_trials, "reachable": ok >= int(np.ceil(0.9 * a.reach_trials)), "mean_plan_wall": float(np.mean(walls)), "candidates": cands}
        log(f"G0-5 reach {lv}: {ok}/{a.reach_trials} (mean plan {np.mean(walls):.2f} s) {cands}")
    report["G0-5"] = reach
    L = [lv for lv in levels if reach[lv]["reachable"]]
    report["L"] = L

    # ---------------- G0-7 reach grid for R (a low box alone, top-down grasp planning only)
    grid = {}
    if not a.skip_grid:
        obj = "cream_cheese_1"
        xs = np.arange(-0.50, 0.31, 0.05); ys = np.arange(-0.50, 0.31, 0.05)
        others = {n: p for n, p in parked.items() if n != obj}
        z_top = LK.zones_from_scene(s, "top") if "top" in cab.drawers else None
        for x in xs:
            for y in ys:
                fp = LK.footprint(obj, (x, y, 0.0))
                if not LK.on_table(fp) or (z_top is not None and z_top.in_cab(fp)):
                    grid[f"{x:.2f},{y:.2f}"] = "off"; continue
                poses = dict(others); poses[obj] = (float(x), float(y), 0.0)
                st = WorldState({**{n: (np.array([p[0], p[1], s.objects[n].rest_z]), s.objects[n].canonical_quat.copy()) for n, p in poses.items()}}, s.home_q.copy())
                w.set_joints({l2: 0.0 for l2 in cab.drawers})
                gp = prim.plan_grasp(st, obj, s.home_q, stable_seed("grid", x, y))
                grid[f"{x:.2f},{y:.2f}"] = "ok" if gp is not None else "no"
        reach_pts = [tuple(map(float, key.split(","))) for key, v in grid.items() if v == "ok"]
        if reach_pts:
            xs_r = [p[0] for p in reach_pts]; ys_r = [p[1] for p in reach_pts]
            report["G0-7"] = {"n_ok": len(reach_pts), "n_grid": len(grid), "x_range": [min(xs_r), max(xs_r)], "y_range": [min(ys_r), max(ys_r)]}
            log(f"G0-7 reach grid: {len(reach_pts)}/{len(grid)} points graspable; x {min(xs_r):.2f}..{max(xs_r):.2f} y {min(ys_r):.2f}..{max(ys_r):.2f}")
        json.dump(grid, open(os.path.join(out, "grid.json"), "w"), indent=0)

    # ---------------- G0-7b valid temporary placements per sweep-blocked state (the limited-zone statistic of the design; planning only)
    from cap_pilot.primitive import Dest
    if not a.skip_grid and L:
        lv = L[0]; zones = LK.zones_from_scene(s, lv); region_xy = cab.region_center(lv, 0.0)[:2]
        counts = []; n_states = 0
        for i in range(20):
            rng_l = np.random.default_rng([20261009, 77, i])
            lay = LK.sample_parent(rng_l, zones, cfg, prim.gripper_geom(), lv, ["blocked", "tight"][i % 2], hidden_p=0.0, cabinet_region_xy=region_xy)
            if lay is None:
                continue
            poses, robot_q, rng_k = LK.perturb(lay, 0, s.home_q, cfg)
            if not s.set_state(poses, drawer_q={l2: 0.0 for l2 in cab.drawers}, robot_q=robot_q).ok:
                continue
            st = s.world_state(); w.set_joints(s.drawer_state())
            o1 = lay.neighbors[0]
            cands = LK.temporary_placements(np.random.default_rng([20261009, 78, i]), zones, o1, lay.poses, 24)
            valid = 0
            for c in cands:
                if prim.rollout(st, o1, Dest("region", "T", c, 0.02), stable_seed("g0-7b", i, c)).all_ok:
                    valid += 1
            counts.append((len(cands), valid)); n_states += 1
        if counts:
            report["G0-7b"] = {"n_states": n_states, "r_box": list(zones.r_box), "mean_candidates": float(np.mean([c[0] for c in counts])), "mean_valid": float(np.mean([c[1] for c in counts])),
                               "min_valid": int(min(c[1] for c in counts)), "max_valid": int(max(c[1] for c in counts)), "counts": counts}
            log(f"G0-7b temporary placements for O1 in R (20 sweep-blocked states): candidates {np.mean([c[0] for c in counts]):.1f}/24, valid {np.mean([c[1] for c in counts]):.1f} (min {min(c[1] for c in counts)}, max {max(c[1] for c in counts)})")
    # ---------------- G0-6 smoke: open, place_in, close on generated states (figures not used)
    vis = VisualOpening(s, cfg.cameras)
    smoke = []
    with open(os.path.join(out, "smoke_calls.jsonl"), "w") as f:
        for lv in L:
            zones = LK.zones_from_scene(s, lv)
            region_xy = cab.region_center(lv, 0.0)[:2]
            lays = []
            for i in range(a.smoke_states):
                rng_l = np.random.default_rng([20261009, i, 7])
                lay = LK.sample_parent(rng_l, zones, cfg, prim.gripper_geom(), lv, "near" if i % 2 else None, hidden_p=0.0, cabinet_region_xy=region_xy)
                if lay is None:
                    continue
                lay.layout_id = f"smoke-{lv}-{i}"; lay.parent_id = lay.layout_id[:-1]
                lays.append(lay)
            for lay in lays:
                poses, robot_q, rng_k = LK.perturb(lay, 0, s.home_q, cfg)
                chk = s.set_state(poses, drawer_q={l2: 0.0 for l2 in cab.drawers}, robot_q=robot_q)
                rec = {"layout": lay.to_dict(), "set_state": chk.message, "ok": chk.ok, "calls": []}
                if not chk.ok:
                    smoke.append(rec); f.write(json.dumps(rec, default=_default) + "\n"); continue
                # open (planner believes the truth: known geometry)
                w.set_joints(s.drawer_state())
                q_before = s.drawer_q(lv)
                w2b = vis.estimate(lv)
                t0 = time.time()
                r_open = prim.execute_open(lv, -0.15, f"{lay.layout_id}-open", rng_k, q_planned=q_before)
                w2a = vis.estimate(lv)
                q1 = w1_estimate(w2b.q_hat, r_open.monitor.get("w1_dq", 0.0))
                rec["calls"].append({"skill": "open", "record": r_open.d(), "w2_before": w2b.__dict__, "w2_after": w2a.__dict__, "w1_q": q1,
                                     "verdict": verdict_open(q1, w2a.q_hat), "truth_q_after": s.drawer_q(lv), "wall": time.time() - t0})
                log(f"  smoke {lay.layout_id} open: success {r_open.success} stage {r_open.failure_stage} q {q_before:+.3f}->{s.drawer_q(lv):+.3f} W1 {q1} W2 {w2a.q_hat} verdict {rec['calls'][-1]['verdict']} steps {r_open.control_steps} wall {time.time()-t0:.1f}s")
                # place_in X (truth drawer value for planning); only when the drawer is open (the chain's precondition)
                w.set_joints(s.drawer_state())
                t0 = time.time()
                if not s.is_open(lv):
                    rec["calls"].append({"skill": "place_in", "skipped": "drawer not open"}); log(f"  smoke {lay.layout_id} place_in skipped (drawer not open)")
                    smoke.append(rec); f.write(json.dumps(rec, default=_default) + "\n"); f.flush(); continue
                r_place = prim.execute(lay.target, drawer_dest(lv), f"{lay.layout_id}-place", rng_k)
                pos = s.object_pose(lay.target)[0]
                rec["calls"].append({"skill": "place_in", "record": r_place.d(), "truth_in_region": prim.dest_check(lay.target, drawer_dest(lv), pos), "truth_pos": pos.tolist(), "wall": time.time() - t0})
                log(f"  smoke {lay.layout_id} place_in {lay.target}: success {r_place.success} stage {r_place.failure_stage} pos {np.round(pos, 3).tolist()} steps {r_place.control_steps} wall {time.time()-t0:.1f}s")
                # close
                w.set_joints(s.drawer_state())
                q_before = s.drawer_q(lv); w2b = vis.estimate(lv)
                t0 = time.time()
                r_close = prim.execute_close(lv, f"{lay.layout_id}-close", rng_k, q_planned=q_before)
                w2a = vis.estimate(lv)
                q1 = w1_estimate(w2b.q_hat, r_close.monitor.get("w1_dq", 0.0))
                rec["calls"].append({"skill": "close", "record": r_close.d(), "w2_before": w2b.__dict__, "w2_after": w2a.__dict__, "w1_q": q1,
                                     "verdict": verdict_closed(q1, w2a.q_hat), "truth_q_after": s.drawer_q(lv), "object_pos_after": s.object_pose(lay.target)[0].tolist(), "wall": time.time() - t0})
                log(f"  smoke {lay.layout_id} close: success {r_close.success} stage {r_close.failure_stage} q {q_before:+.3f}->{s.drawer_q(lv):+.3f} W1 {q1} W2 {w2a.q_hat} verdict {rec['calls'][-1]['verdict']} steps {r_close.control_steps} wall {time.time()-t0:.1f}s")
                smoke.append(rec); f.write(json.dumps(rec, default=_default) + "\n"); f.flush()
    report["G0-6"] = {"n_states": len(smoke), "summary": [{"id": r["layout"]["layout_id"], "calls": [(c["skill"], c.get("record", {}).get("success"), c.get("record", {}).get("failure_stage", c.get("skipped"))) for c in r["calls"]]} for r in smoke]}
    report["zones"] = {lv: LK.zones_from_scene(s, lv).__dict__ | {"sweep_rect": LK.zones_from_scene(s, lv).sweep_rect.tolist()} for lv in cab.drawers}
    report["wall_total"] = time.time() - t_start
    json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=1, default=_default)
    log(f"G0 done in {time.time()-t_start:.0f}s; report {os.path.join(out, 'report.json')}")
    s.close()


if __name__ == "__main__":
    main()
