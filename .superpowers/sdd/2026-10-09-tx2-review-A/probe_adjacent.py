"""Post-hoc probe for the T-X2 review (Agent A): for every eligible state, place the helper O at the TIGHTEST placement the
pre-declared sampler admits (2 cm footprint gap) in 12 directions around the task-2 object X = O' and run the pre-declared
chain (reloc, task 1, task 2 both variants). Answers: could the sampler's admissible set contain blocking placements at all?
Writes only to the scratchpad. CPU planning only (EGL context as pilot/run.sh sets it)."""
import os, sys, json, math, time
import numpy as np
PILOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot"
sys.path.insert(0, PILOT)
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld
from cap_pilot.planner import Planner
from cap_pilot.primitive import Primitive, PrimitiveParams, Dest, G_BASKET, stable_seed
from cap_pilot.harness import perturb_layout
from cap_pilot import tx2

out_path, scene_name, layouts_from = sys.argv[1], sys.argv[2], sys.argv[3]
states_path = f"/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/tx2_{scene_name}/states.jsonl"
recs = [json.loads(l) for l in open(states_path)]
elig = [r for r in recs if r.get("eligible")]
cfg = SCENES[scene_name]; load_specs(cfg)
scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=60))
lays = {l.layout_id: l for l in load(os.path.join(layouts_from, "layouts.json"))}
ANGLES = 12
t0 = time.time(); n_roll = 0
with open(out_path, "w") as f:
    for si, r in enumerate(elig):
        lid, k = r["layout_id"], r["k"]; layout = lays[lid]
        poses, robot_q, _ = perturb_layout(layout, k, scene.home_q, cfg)
        chk = scene.set_layout(poses, robot_q=robot_q); assert chk.ok, chk.message
        s0 = scene.world_state(); T, O, Op = r["target"], r["helper"], r["other"]
        pT, pO, pX = (np.asarray(s0.poses[n][0][:2], float) for n in (T, O, Op))
        sampler = tx2.PlacementSampler(scene, s0, O)
        rec = {"layout_id": lid, "k": k, "parent_id": r["parent_id"], "T": T, "O": O, "Op": Op, "band": r["band"], "clearance": r["clearance"],
               "d_TO": float(np.linalg.norm(pT - pO)), "d_TOp": float(np.linalg.norm(pT - pX)), "d_OOp": float(np.linalg.norm(pO - pX)), "probes": []}
        # the half extents, for reference
        rec["half_xy"] = {n: [float(v) for v in scene.objects[n].half_xy] for n in (T, O, Op)}
        for j in range(ANGLES):
            th = 2 * math.pi * j / ANGLES; found = None
            for R in np.arange(0.04, 0.30, 0.0025):
                x, y = float(pX[0] + R * math.cos(th)), float(pX[1] + R * math.sin(th))
                if sampler.admissible(x, y):
                    found = (x, y, float(R)); break
            if found is None:
                rec["probes"].append({"angle": j, "admissible": False}); continue
            x, y, R = found; dest = Dest("region", "T", (x, y), tx2.REGION_HALF)
            p = {"angle": j, "admissible": True, "xy": [x, y], "d_X": R}
            rl = prim.rollout(s0, O, dest, stable_seed(lid, k, "tx2probe", "reloc", j)); n_roll += 1
            p["reloc_ok"] = bool(rl.all_ok)
            s1 = prim.nominal_state(s0, O, dest)
            t1 = prim.rollout(s1, T, G_BASKET, stable_seed(lid, k, "tx2probe", "task1", j)); n_roll += 1
            p["task1_ok"] = bool(t1.all_ok); p["valid"] = p["reloc_ok"] and p["task1_ok"]
            s2 = prim.nominal_state(s1, T, G_BASKET)
            t2o = prim.rollout(s2, Op, G_BASKET, stable_seed(lid, k, "tx2probe", "task2", Op, j)); n_roll += 1
            t2s = prim.rollout(s2, O, G_BASKET, stable_seed(lid, k, "tx2probe", "task2", O, j)); n_roll += 1
            p["task2_other_ok"] = bool(t2o.all_ok); p["task2_other_detail"] = t2o.detail
            p["task2_self_ok"] = bool(t2s.all_ok); p["task2_self_detail"] = t2s.detail
            rec["probes"].append(p)
        f.write(json.dumps(rec) + "\n"); f.flush()
        if (si + 1) % 10 == 0 or si == len(elig) - 1:
            print(f"[{si+1}/{len(elig)}] {time.time()-t0:.0f}s rollouts {n_roll}", flush=True)
scene.close()
print("done", flush=True)
