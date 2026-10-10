"""Probe part (d): sequential arrival in the strip, planning only (pre-declaration Section 6 (d)), on the states of arm A0 of the probe.
Eligible: a state in which the chain relocated an object O to the strip (the first sweep- or corridor-rule relocation). Task 1 = open(D) and
place X; task 2, revealed after task 1: (i) put X' (the low object among the other neighbours) into the same drawer, (ii) return O to its original
spot. The candidates are the chain's own 24 draws for O (same seeds); valid = O's relocation, the open plan and X's placement all feasible by
rollout; arms M (first valid in the sampled order: the chain's rule), J (first valid with task 2 feasible), M_near (the valid one nearest to O's
original position), M_P (the first valid among the frozen R_tmp zone's draws). blocked(arm) = task 2 infeasible with O at the arm's placement.
No physics after the layout is set; no perception; the planner's drawer value is the truth (planning only).
Usage: PILOT_GPU=1 pilot/run.sh python scripts/run_drawer_probe_d.py --states-from ../outputs/pilot/drawer_probe_a0_middle --level middle --out ../outputs/pilot/drawer_probe_d_middle"""
from __future__ import annotations
import argparse, dataclasses, hashlib, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _k, _v in (("OMP_NUM_THREADS", "6"), ("OPENBLAS_NUM_THREADS", "6"), ("MKL_NUM_THREADS", "6"), ("XLA_FLAGS", "--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=6")):
    os.environ.setdefault(_k, _v)          # several probe runs share the 48-core host (Section 6, resources)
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
from cap_pilot.kitchen import layouts_kitchen as LK  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
Q_TARGET = -0.16
Q_OTHER_OPEN = -0.16
R_OUT = {"middle": (-0.40, -0.20, -0.12, 0.30), "top": (-0.40, -0.17, -0.12, 0.30)}
OTHER = {"middle": "top", "top": "middle"}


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--states-from", required=True); ap.add_argument("--level", required=True, choices=("top", "middle")); ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory")
    os.makedirs(out, exist_ok=True)
    cfg = KITCHEN_B; load_specs(cfg)
    s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
    prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(contact_close_steps=0), DrawerParams(place_criterion="closable", q_open_target=Q_TARGET))
    cab = s.cabinet; lv = a.level; other = OTHER[lv]
    zones = LK.zones_from_scene(s, lv, q_target=Q_TARGET)
    zones_tmp = dataclasses.replace(zones, r_tmp_box=R_OUT[lv])
    region_xy = cab.region_center(lv, 0.0)[:2]
    far = cfg.parking[-1]
    rows = [json.loads(l) for l in open(os.path.join(a.states_from, "states.jsonl"))]
    lays = {l.layout_id: l for l in LK.load(os.path.join(a.states_from, "layouts.json"))}
    if a.limit:
        rows = rows[: a.limit]
    pre = os.path.join(HERE, "..", "..", "docs", "capability-drawer-probe-predeclaration.md")
    meta = {"gate": "probe-d", "level": lv, "states_from": os.path.abspath(a.states_from), "n_states": len(rows), "q_target": Q_TARGET, "r_out": R_OUT[lv], "r_tmp_frozen": list(zones.r_tmp_box),
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "scripts/run_drawer_probe_d.py": _hash(os.path.abspath(__file__)), "kitchen/drawer.py": _hash(os.path.join(HERE, "..", "cap_pilot", "kitchen", "drawer.py")),
            "predeclaration_sha1": _hash(pre) if os.path.exists(pre) else None, "gpu": os.environ.get("PILOT_GPU")}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1, default=_default)
    t_start = time.time(); n_elig = 0

    def plan_state(hidden):
        st = s.world_state(); poses = dict(st.poses)
        if hidden is not None:
            info = s.objects[hidden]
            poses[hidden] = (np.array([far[0], far[1], info.rest_z]), info.canonical_quat.copy())
        return WorldState(poses, st.robot_q.copy())

    with open(os.path.join(out, "states.jsonl"), "a") as f:
        for idx, r in enumerate(rows):
            t_state = time.time()
            rec = {"state_id": r["state_id"], "layout_id": r["layout"]["layout_id"], "parent_id": r["layout"]["parent_id"], "k": r["k"], "level": lv, "other_open": r.get("other_open", False)}
            if r.get("invalid"):
                rec.update(eligible=False, why="invalid state"); f.write(json.dumps(rec, default=_default) + "\n"); continue
            relocs = [c for c in r["calls"] if c["skill"] == "relocate" and c.get("rule") in ("sweep", "planner", "box")]
            if not relocs:
                rec.update(eligible=False, why="no strip relocation"); f.write(json.dumps(rec, default=_default) + "\n"); continue
            first = relocs[0]; O = first["obj"]; rule = first["rule"]
            earlier = [c for c in r["calls"][: r["calls"].index(first)] if c["skill"] == "relocate"]
            lay = lays[r["layout"]["layout_id"]]; kk = r["k"]
            poses, robot_q, _ = LK.perturb(lay, kk, s.home_q, cfg)
            z_surface = {lay.hidden: cab.drawers[lv].floor_top_z} if lay.hidden else None
            if lay.hidden:
                poses[lay.hidden] = (float(region_xy[0]) + (poses[lay.hidden][0] - lay.poses[lay.hidden][0]), float(region_xy[1]) + (poses[lay.hidden][1] - lay.poses[lay.hidden][1]), poses[lay.hidden][2])
            drawer_q0 = {l2: 0.0 for l2 in cab.drawers}
            chk = s.set_state(poses, drawer_q=drawer_q0, robot_q=robot_q, z_surface=z_surface)
            if not chk.ok:
                rec.update(eligible=False, why="state did not settle"); f.write(json.dumps(rec, default=_default) + "\n"); continue
            w.set_joints(drawer_q0)                     # planning only: the other drawer closed (the chain's close-first rule's end state)
            st = plan_state(lay.hidden)
            for c in earlier:                           # the chain's earlier relocations as nominal edits
                st = prim.nominal_state(st, c["obj"], Dest("region", "T", tuple(c["dest"]), 0.02))
            X = lay.target
            lows = [n for n in lay.neighbors if n != O and n in cfg.low_objects and n != lay.hidden]
            Xp = lows[0] if lows else None
            o_orig = (float(st.poses[O][0][0]), float(st.poses[O][0][1]))
            tag = "tmp" if rule == "sweep" else "tmpc0"
            poses_xy = {n: (p[0][0], p[0][1], 0.0) for n, p in st.poses.items()}
            cands = LK.temporary_placements(np.random.default_rng(stable_seed(lay.layout_id, kk, tag, O)), zones_tmp, O, poses_xy, 24)
            cands_P = LK.temporary_placements(np.random.default_rng(stable_seed(lay.layout_id, kk, "tmpP", O)), zones, O, poses_xy, 24)
            n_roll = [0]

            def roll(state, obj, dest, *tg):
                n_roll[0] += 1
                rr = prim.rollout(state, obj, dest, stable_seed(lay.layout_id, kk, "probe-d", *tg))
                return {"ok": bool(rr.all_ok), "grasp_ok": bool(rr.grasp_ok), "transport_ok": bool(rr.transport_ok), "wall": float(rr.wall)}

            def evaluate(c, tg):
                t0 = time.time()
                outc = {"xy": [float(c[0]), float(c[1])], "valid": False, "task2": {}}
                dest = Dest("region", "T", (float(c[0]), float(c[1])), 0.02)
                outc["reloc"] = roll(st, O, dest, "reloc", tg)
                if not outc["reloc"]["ok"]:
                    outc["wall"] = time.time() - t0; return outc
                s1 = prim.nominal_state(st, O, dest)
                w.set_joints(drawer_q0)
                plan = prim.plan_open(lv, 0.0, Q_TARGET, s.home_q, stable_seed(lay.layout_id, kk, "probe-d", "open", tg), s1.poses)
                outc["open_ok"] = plan is not None
                if plan is None:
                    outc["wall"] = time.time() - t0; return outc
                w.set_joints({**drawer_q0, lv: Q_TARGET})
                outc["place_x"] = roll(s1, X, drawer_dest(lv), "place", tg)
                if not outc["place_x"]["ok"]:
                    w.set_joints(drawer_q0); outc["wall"] = time.time() - t0; return outc
                outc["valid"] = True
                s2 = prim.nominal_state(s1, X, drawer_dest(lv))
                if Xp is not None:
                    outc["task2"]["other"] = roll(s2, Xp, drawer_dest(lv), "t2other", tg)
                outc["task2"]["self"] = roll(s2, O, Dest("region", "T", o_orig, 0.02), "t2self", tg)
                w.set_joints(drawer_q0)
                outc["wall"] = time.time() - t0
                return outc

            rec["candidates"] = [evaluate(c, i) for i, c in enumerate(cands)]
            rec["candidates_P"] = [evaluate(c, f"P{i}") for i, c in enumerate(cands_P)]
            valid = [i for i, c in enumerate(rec["candidates"]) if c["valid"]]
            valid_P = [i for i, c in enumerate(rec["candidates_P"]) if c["valid"]]
            rec.update(helper=O, rule=rule, other_task_object=Xp, x=X, o_orig=o_orig, n_candidates=len(cands), n_valid=len(valid), n_candidates_P=len(cands_P), n_valid_P=len(valid_P), n_earlier_relocations=len(earlier))
            if not valid and not valid_P:
                rec.update(eligible=False, why="no valid placement", n_rollouts=n_roll[0], wall=time.time() - t_state); f.write(json.dumps(rec, default=_default) + "\n"); continue
            rec["eligible"] = True; n_elig += 1
            arms = {}
            for variant in (["other", "self"] if Xp is not None else ["self"]):
                arm = {}
                feas = [i for i in valid if rec["candidates"][i]["task2"][variant]["ok"]]
                arm["attainable"] = bool(feas) or any(rec["candidates_P"][i]["task2"][variant]["ok"] for i in valid_P)
                arm["M"] = valid[0] if valid else None
                arm["J"] = feas[0] if feas else None
                arm["J_tried"] = (valid.index(feas[0]) + 1) if feas else len(valid)
                arm["J_time"] = float(sum(rec["candidates"][i]["wall"] for i in range(0, (feas[0] + 1) if feas else len(cands))))
                arm["M_near"] = min(valid, key=lambda i: float(np.hypot(rec["candidates"][i]["xy"][0] - o_orig[0], rec["candidates"][i]["xy"][1] - o_orig[1]))) if valid else None
                arm["M_P"] = valid_P[0] if valid_P else None

                def blocked(i, table):
                    return None if i is None else (not table[i]["task2"][variant]["ok"])
                arm["blocked"] = {"M": blocked(arm["M"], rec["candidates"]), "J": blocked(arm["J"], rec["candidates"]), "M_near": blocked(arm["M_near"], rec["candidates"]), "M_P": blocked(arm["M_P"], rec["candidates_P"])}
                arms[variant] = arm
            rec.update(arms=arms, n_rollouts=n_roll[0], wall=time.time() - t_state)
            f.write(json.dumps(rec, default=_default) + "\n"); f.flush()
            print(f"[{idx+1}/{len(rows)}] {time.time()-t_start:.0f}s {r['state_id']} O {O} ({rule}) valid {len(valid)}/{len(cands)} P {len(valid_P)} arms {{{', '.join(f'{v}: ' + str(arms[v]['blocked']) for v in arms)}}} wall {rec['wall']:.1f}s", flush=True)
    print(f"done: {len(rows)} states, eligible {n_elig} in {time.time()-t_start:.0f}s", flush=True)
    s.close()


if __name__ == "__main__":
    main()
