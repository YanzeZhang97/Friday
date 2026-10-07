"""Branching data collection: per layout x perturbation, snapshot the initial state and execute the three plans.

Writes calls.jsonl (attempted M calls), plans.jsonl (full plans), rollouts.jsonl (ex-ante R on initial and nominal
states) and features.jsonl (phi_cheap/phi_full for initial, nominal and actual-post-preparation states).
"""
from __future__ import annotations
import json
import os
import time
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.scene import Scene, WorldState, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.scenecfg import SceneConfig, SCENE1, SCENES
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable, estimate_to_state, self_signals, max_footprint, principal_camera
from cap_pilot.grounding import MolmoClient, build_grounder, MOLMO_URL, GROUNDINGS
from cap_pilot.amodal import shape_features, observation_from_contact
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld
from cap_pilot.planner import Planner
from cap_pilot.primitive import Primitive, PrimitiveParams, P_REGION, G_BASKET, stable_seed
from cap_pilot.layouts import Layout, full_poses, load_specs
from cap_pilot.features import phi_cheap, phi_full, poses_to_triples

PLANS = [("direct", []), ("prep_o1", [0]), ("prep_o2", [1])]


def _json_default(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    raise TypeError(str(type(o)))


class Writer:
    def __init__(self, path):
        self.f = open(path, "a")

    def write(self, rec):
        self.f.write(json.dumps(rec, default=_json_default) + "\n")
        self.f.flush()

    def close(self):
        self.f.close()



def perturb_layout(layout: Layout, k: int, home_q: np.ndarray, config: SceneConfig = SCENE1):
    """The per-repetition jitter of the runs: +-3 mm, +-2 deg on the working objects, +-0.005 rad on the home configuration."""
    rng = np.random.default_rng(stable_seed(layout.layout_id, k))
    poses = {}
    for n, (x, y, yaw) in layout.poses.items():
        poses[n] = (x + rng.uniform(-0.003, 0.003), y + rng.uniform(-0.003, 0.003), yaw + np.radians(rng.uniform(-2.0, 2.0)))
    poses = full_poses(poses, config)
    robot_q = np.asarray(home_q, float) + rng.uniform(-0.005, 0.005, 7)
    return poses, robot_q, rng


def intended_object(obj: str, bodies) -> bool:
    """Truth diagnostic: the fingers touched the intended object and no other movable object (fixtures such as the table ignored)."""
    movable = [b for b in bodies if b and b.endswith("_main")]
    return bool(movable) and all(b == f"{obj}_main" for b in movable)


class Harness:
    ESTIMATED = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")   # fixtures (basket, ketchup) are known exactly

    def __init__(self, out_dir: str, gpu: str | None = None, video_every: int = 0, seed: int = 0, params: PrimitiveParams | None = None,
                 sigma_xy: float = 0.0, sigma_yaw: float = 0.0, perception=None, perception_view: str = "multiview", bias_xy: dict | None = None,
                 sam3_url: str = "http://127.0.0.1:8114", corrector=None, contact_close_steps: int = 0, scene: str = "scene1",
                 grounding: str = "text", molmo_url: str = MOLMO_URL):
        assert not (corrector is not None and bias_xy), "bias_xy and a corrector are mutually exclusive"
        assert grounding in GROUNDINGS, f"unknown grounding {grounding!r}; one of {GROUNDINGS}"
        os.makedirs(out_dir, exist_ok=True)
        self.out, self.video_every = out_dir, video_every
        self.sigma_xy, self.sigma_yaw = float(sigma_xy), float(sigma_yaw)
        params = params or PrimitiveParams()
        if contact_close_steps:
            params.contact_close_steps = int(contact_close_steps)
        self.corrector, self.state_index = corrector, None
        self._est0, self._raw_est = {}, {}
        self.cfg = SCENES[scene] if isinstance(scene, str) else scene
        load_specs(self.cfg)
        self._working = tuple(self.ESTIMATED)          # replaced per layout by target + neighbours
        self.scene = Scene(gpu=gpu, seed=seed, config=self.cfg)
        self.kin = Kin(self.scene.base_pos)
        self.world = KinematicWorld(self.scene, self.kin)
        self.planner = Planner(self.kin, self.world)
        self.prim = Primitive(self.scene, self.kin, self.world, self.planner, params)
        self.gripper = self.prim.gripper_geom()
        self.canonical = {n: o.canonical_quat for n, o in self.scene.objects.items()}
        self.base_xy = self.scene.base_pos[:2]
        self.perception_view = perception_view
        self.bias_xy = {n: np.asarray(v, float)[:2] for n, v in (bias_xy or {}).items()}
        self._last_est, self._failed_objects, self._sig, self._cur = {}, [], {}, (None, None)
        self.grounding, self.molmo_url = grounding, (molmo_url if grounding != "text" else None)
        if perception == "sam3":
            client = Sam3Client(sam3_url)
            if not client.alive():
                self.scene.close()
                raise PerceptionUnavailable(f"SAM3 server not reachable at {sam3_url}; start it with pilot/serve_sam3.sh start")
            molmo = None
            if grounding != "text":
                molmo = MolmoClient(molmo_url)
                if not molmo.alive():
                    self.scene.close()
                    raise PerceptionUnavailable(f"Molmo server not reachable at {molmo_url}; start it with pilot/serve_molmo.sh start")
            self.perception = PoseEstimator(self.scene, client, grounder=build_grounder(grounding, client, molmo))
        elif callable(perception):
            self.perception = perception(self.scene)
        else:
            self.perception = perception
        self.w_calls, self.w_plans, self.w_roll, self.w_feat, self.w_percep, self.w_learn = (Writer(os.path.join(out_dir, n)) for n in ("calls.jsonl", "plans.jsonl", "rollouts.jsonl", "features.jsonl", "perception.jsonl", "learning.jsonl"))
        self._frames, self._step_count = [], 0
        with open(os.path.join(out_dir, "executor.json"), "w") as f:
            json.dump({"params": self.prim.p.__dict__, "gripper": self.gripper.__dict__, "table_top": self.scene.table_top, "scene": self.cfg.name,
                       "sigma_xy": self.sigma_xy, "sigma_yaw": self.sigma_yaw,
                       "perception": {"mode": (getattr(self.perception, "mode", "custom") if self.perception is not None else "none"),
                                      "view": self.perception_view, "W": getattr(self.perception, "W", None), "H": getattr(self.perception, "H", None),
                                      "prompts": getattr(self.perception, "prompts", None), "bias_xy": {n: v.tolist() for n, v in self.bias_xy.items()},
                                      "server": getattr(getattr(self.perception, "client", None), "url", None),
                                      "grounding": self.grounding, "molmo": self.molmo_url},
                       "corrector": (None if self.corrector is None else self.corrector.describe()),
                       "basket_rim_z": self.scene.basket_rim_z, "home_q": self.scene.home_q.tolist(),
                       "controller": {"kp": float(self.scene.robot.controller.kp[0]), "output_max": float(self.scene.robot.controller.output_max[0])},
                       "objects": {n: {"half_xy": o.half_xy.tolist(), "height": o.height, "rest_z": o.rest_z, "canonical_quat": o.canonical_quat.tolist()} for n, o in self.scene.objects.items()}},
                      f, indent=1, default=_json_default)

    # ------------------------------------------------------------------ perturbations
    def perturb(self, layout: Layout, k: int):
        return perturb_layout(layout, k, self.scene.home_q, self.cfg)

    def _exclude(self) -> set:
        """Fixtures and parked objects: never neighbours in the features."""
        return set(self.cfg.fixtures) | {n for n in self.cfg.graspable if n not in self._working}

    @staticmethod
    def dest_of(name: str):
        return G_BASKET if name == "G" else P_REGION

    # ------------------------------------------------------------------ perception model (regime U)
    def estimate(self, state: WorldState, rng, tag: str = "") -> WorldState:
        """The agent's estimate of the world: the perception pipeline when configured, else Gaussian xy/yaw noise (regime U), else the truth."""
        if self.perception is not None:
            ests = self.perception.estimate_with_fallback(list(self._working), self.perception_view)
            for n, e in ests.items():
                if e.failed or e.center is None:
                    continue
                e.center_raw = np.asarray(e.center, float).copy()
                if n in self.bias_xy:
                    e.center = e.center - np.array([self.bias_xy[n][0], self.bias_xy[n][1], 0.0])
                if e.points is not None and len(e.points) and e.cam_xyz:
                    cam = principal_camera(e)
                    e.shape = shape_features(e.points, e.center_raw, e.cam_xyz[cam], cam, self.scene.table_top)
                    if self.corrector is not None:
                        cxy, e.corr_info = self.corrector.correct(e.center_raw[:2], e.shape)
                        e.center = np.array([cxy[0], cxy[1], e.center_raw[2]], float)
            st, info = estimate_to_state(state, ests, self.canonical, fallback=self._last_est or None, box_like=self.cfg.box_like)
            for n in ests:
                if info["source"].get(n) not in ("fallback", "none"):
                    self._last_est[n] = st.poses[n]
            self._failed_objects = list(info["failed"])
            self._sig = {n: self_signals(e, max_footprint(n)) for n, e in ests.items()}
            if tag.endswith("est0"):
                self._est0 = dict(ests)
            self._raw_est = dict(ests)
            self.w_percep.write({"tag": tag, "layout_id": self._cur[0], "k": self._cur[1], "state_index": self.state_index, "view": self.perception_view, "info": info,
                                 "estimates": {n: self._percep_row(e, state.poses[n][0]) for n, e in ests.items()}})
            return st
        if self.sigma_xy == 0.0 and self.sigma_yaw == 0.0:
            return WorldState(dict(state.poses), state.robot_q.copy())
        poses = dict(state.poses)
        for n in self._working:
            p, q = poses[n]
            dp = np.array([rng.normal(0.0, self.sigma_xy), rng.normal(0.0, self.sigma_xy), 0.0])
            dq = rot_to_quat_wxyz(Rot.from_euler("z", rng.normal(0.0, self.sigma_yaw)) * quat_wxyz_to_rot(q))
            poses[n] = (p + dp, dq)
        return WorldState(poses, state.robot_q.copy())

    def _percep_row(self, e, true_pos) -> dict:
        """perception.jsonl entry: the estimate, the correction bookkeeping and the truth diagnostics (analysis only)."""
        d = e.to_dict()
        tx, ty = float(true_pos[0]), float(true_pos[1])
        d.update({"true_xy": [tx, ty], "err_xy": None, "err_raw_xy": None, "k_used": None, "n_key": None, "key": None, "arm": None, "k_true": None})
        if e.failed or e.center is None:
            return d
        d["err_xy"] = [float(e.center[0] - tx), float(e.center[1] - ty)]
        raw = e.center_raw if e.center_raw is not None else e.center
        d["err_raw_xy"] = [float(raw[0] - tx), float(raw[1] - ty)]
        if e.corr_info is not None:
            d.update({"k_used": e.corr_info["k"], "n_key": e.corr_info["n"], "key": e.corr_info["key"], "arm": e.corr_info.get("arm")})
        if e.shape is not None and e.shape.D > 1e-9:
            d["k_true"] = float(((raw[0] - tx) * e.shape.d_xy[0] + (raw[1] - ty) * e.shape.d_xy[1]) / e.shape.D)
        return d

    def _learn(self, rec, obj: str, plan: str, ci: int) -> None:
        """One learning row per executed call with a contact log; the corrector is updated from agent-visible quantities only."""
        contact = rec.contact
        if contact is None:
            return
        e = (self._est0 if ci == 0 else self._raw_est).get(obj)
        row = {"call_id": rec.call_id, "layout_id": self._cur[0], "k": self._cur[1], "plan": plan, "call_index": ci, "state_index": self.state_index, "obj": obj,
               "key": None, "k_before": None, "k_after": None, "n": None, "used": False, "reason": "", "k_obs": None, "residual_u": None, "du": None,
               "gap_final": contact.get("gap_final"), "w_est_u": None, "w_all_u": None, "w_band_u": None, "contact_at_start": bool(any(contact.get("contact_at_start", []))),
               "held_after_lift": bool(contact.get("held_after_lift")), "success": bool(rec.success), "failure_stage": rec.failure_stage,
               "true_residual_u": None, "true_residual_u_pre": None, "intended_object": None, "k_true": None, "err_raw_norm": None}
        row["intended_object"] = intended_object(obj, contact.get("truth_body", []))
        if e is None or e.failed or e.shape is None or e.points is None or e.center_raw is None:
            row["reason"] = "no_estimate"; self.w_learn.write(row); return
        visible = {k: v for k, v in contact.items() if not k.startswith("truth")}      # the learner sees no truth diagnostics
        zg = float(self.prim.grasp_height(obj))
        obs = observation_from_contact(visible, e.center_raw, e.points, e.shape, z_band=(zg - 0.015, zg + 0.015))
        c_true = np.asarray(rec.pre_poses[obj][0], float)[:2]
        err_raw = e.center_raw[:2] - c_true
        row["err_raw_norm"] = float(np.linalg.norm(err_raw))
        row["k_true"] = float((err_raw @ np.asarray(e.shape.d_xy, float)) / e.shape.D) if e.shape.D > 1e-9 else None
        if obs is not None:
            u = np.asarray(contact["u_xy"], float)
            c_close = np.asarray(contact.get("truth_xy_at_close") or c_true, float)[:2]      # where the object was when the ramp started
            row.update({"residual_u": obs.residual_u, "du": obs.du, "w_est_u": obs.w_est_u, "w_all_u": obs.w_all_u, "w_band_u": obs.w_band_u,
                        "true_residual_u": float((c_close - e.center_raw[:2]) @ u), "true_residual_u_pre": float((c_true - e.center_raw[:2]) @ u)})
        if self.corrector is None:
            row["reason"] = "no_corrector"
        elif self.corrector.signal == "binary":
            res = self.corrector.reward(e.shape, e.corr_info or {}, bool(contact.get("held_after_lift")))
            row.update({k: res[k] for k in ("key", "k_before", "k_after", "n", "used", "reason")})
        elif obs is None:
            k0, n0 = self.corrector.coefficient(e.shape)
            row.update({"key": list(self.corrector.key(e.shape)), "k_before": k0, "k_after": k0, "n": n0, "reason": "no_contact"})
        else:
            res = self.corrector.observe(e.shape, obs)
            row.update({k: res[k] for k in ("key", "k_before", "k_after", "n", "used", "reason", "k_obs")})
        self.w_learn.write(row)

    @property
    def noisy(self) -> bool:
        return self.sigma_xy > 0.0 or self.sigma_yaw > 0.0 or self.perception is not None

    # ------------------------------------------------------------------ video
    def _start_video(self):
        if not self.video_every:
            return
        self._frames, self._step_count = [], 0

        def hook():
            self._step_count += 1
            if self._step_count % self.video_every == 0:
                self._frames.append(self.scene.render("agentview", 256))
        self.scene.frame_hook = hook

    def _end_video(self, name: str):
        if not self.video_every:
            return None
        self.scene.frame_hook = None
        if not self._frames:
            return None
        os.makedirs(os.path.join(self.out, "videos"), exist_ok=True)
        path = os.path.join(self.out, "videos", f"{name}.mp4")
        try:
            import imageio.v2 as imageio
            imageio.mimwrite(path, self._frames, fps=10, macro_block_size=1)
        except Exception as e:  # pragma: no cover - codec availability
            path = os.path.join(self.out, "videos", f"{name}_frames.npz")
            np.savez_compressed(path, frames=np.stack(self._frames[::4]))
        self._frames = []
        return path

    # ------------------------------------------------------------------ one layout x perturbation
    def run_layout(self, layout: Layout, k: int) -> list:
        t_start = time.time()
        self._working = self.cfg.ordered((layout.target, *layout.neighbors))     # scene order: keeps the estimator's draws as in the earlier runs
        poses, robot_q, rng = self.perturb(layout, k)
        chk = self.scene.set_layout(poses, robot_q=robot_q)
        if not chk.ok:
            rec = {"layout_id": layout.layout_id, "parent_id": layout.parent_id, "k": k, "invalid": True, "message": chk.message}
            self.w_plans.write(rec)
            return [rec]
        snap = self.scene.snapshot()
        s_true = self.scene.world_state()
        self._last_est, self._failed_objects, self._sig, self._cur = {}, [], {}, (layout.layout_id, k)
        s0 = self.estimate(s_true, np.random.default_rng(stable_seed(layout.layout_id, k, "est0")), tag=f"{layout.layout_id}-{k}-est0")    # the agent's initial view
        if self._failed_objects:
            recs = [{"layout_id": layout.layout_id, "parent_id": layout.parent_id, "k": k, "plan": plan, "invalid": True, "perception_failed": True,
                     "failed_objects": list(self._failed_objects)} for plan, _ in PLANS]
            for r in recs:
                self.w_plans.write(r)
            return recs
        tri0 = poses_to_triples(s0.poses, self.canonical)
        T = layout.target
        base = {"layout_id": layout.layout_id, "parent_id": layout.parent_id, "variant": layout.variant, "role_set": layout.role_set,
                "band": layout.band, "clearance": layout.clearance, "k": k, "sigma_xy": self.sigma_xy, "sigma_yaw": self.sigma_yaw, "state_index": self.state_index}
        # ---- ex-ante features and planner rollouts (initial state and nominal post-preparation states)
        f_dir = phi_cheap(tri0, T, "G", self.base_xy, self.gripper, exclude=self._exclude(), config=self.cfg)
        R_dir = self.prim.rollout(s0, T, G_BASKET, seed=stable_seed(layout.layout_id, k, "R0")).d()
        self.w_feat.write({**base, "kind": "initial_direct", "obj": T, "dest": "G", "plan": "direct", "phi_cheap": f_dir, "phi_full": phi_full(f_dir, R_dir), "phi_percep": dict(self._sig.get(T, {}))})
        roll = {**base, "R": {"direct": {"initial": R_dir}}, "R_wall_total": R_dir["wall"]}
        for j, plan in ((0, "prep_o1"), (1, "prep_o2")):
            O = layout.neighbors[j]
            f_prep = phi_cheap(tri0, O, "P", self.base_xy, self.gripper, exclude=self._exclude(), config=self.cfg)
            R_prep = self.prim.rollout(s0, O, P_REGION, seed=stable_seed(layout.layout_id, k, "Rp", j)).d()
            nominal = self.prim.nominal_state(s0, O, P_REGION)
            tri_n = poses_to_triples(nominal.poses, self.canonical)
            f_nom = phi_cheap(tri_n, T, "G", self.base_xy, self.gripper, exclude=self._exclude(), config=self.cfg)
            R_nom = self.prim.rollout(nominal, T, G_BASKET, seed=stable_seed(layout.layout_id, k, "Rn", j)).d()
            roll["R"][plan] = {"prep": R_prep, "nominal_target": R_nom}
            roll["R_wall_total"] += R_prep["wall"] + R_nom["wall"]
            self.w_feat.write({**base, "kind": "initial_prep", "obj": O, "dest": "P", "plan": plan, "phi_cheap": f_prep, "phi_full": phi_full(f_prep, R_prep), "phi_percep": dict(self._sig.get(O, {}))})
            self.w_feat.write({**base, "kind": "nominal_target", "obj": T, "dest": "G", "plan": plan, "phi_cheap": f_nom, "phi_full": phi_full(f_nom, R_nom), "phi_percep": dict(self._sig.get(T, {}))})
        self.w_roll.write(roll)
        # ---- the three executed branches from the identical initial state
        out = []
        for plan, prep_idx in PLANS:
            self.scene.restore(snap)
            calls = [(layout.neighbors[j], "P") for j in prep_idx] + [(T, "G")]
            self._start_video()
            recs, ok, steps, sim_s, plan_wall, viol = [], True, 0, 0.0, 0.0, False
            for ci, (obj, dn) in enumerate(calls):
                call_id = f"{layout.layout_id}-{k}-{plan}-{ci}"
                if ci == 0:
                    pstate = s0 if self.noisy else None
                else:
                    now = self.scene.world_state()
                    pstate = self.estimate(now, np.random.default_rng(stable_seed(layout.layout_id, k, call_id, "est")), tag=call_id) if self.noisy else None
                    # diagnostic: features of the (estimated) actual post-preparation state
                    tri_a = poses_to_triples((pstate or now).poses, self.canonical)
                    f_act = phi_cheap(tri_a, obj, dn, self.base_xy, self.gripper, exclude=self._exclude(), config=self.cfg)
                    self.w_feat.write({**base, "kind": "actual_target", "obj": obj, "dest": dn, "plan": plan, "phi_cheap": f_act, "phi_full": phi_full(f_act, {}), "phi_percep": dict(self._sig.get(obj, {}))})
                rec = self.prim.execute(obj, self.dest_of(dn), call_id, rng, plan_state=pstate)
                self._learn(rec, obj, plan, ci)
                d = rec.d()
                d.update(base)
                d.update({"plan": plan, "call_index": ci})
                self.w_calls.write(d)
                recs.append(rec)
                steps += rec.control_steps
                sim_s += rec.sim_seconds
                plan_wall += rec.plan_wall
                viol = viol or any(v > self.prim.p.side_effect_tol for v in rec.side_effects.values()) or bool(rec.toppled) or bool(rec.off_table)
                if not rec.success:
                    ok = False
                    break
            video = self._end_video(f"{layout.layout_id}-{k}-{plan}")
            prec = {**base, "plan": plan, "success": bool(ok and not viol), "raw_success": bool(ok),
                    "n_calls_attempted": len(recs), "calls": [r.call_id for r in recs],
                    "sim_seconds": sim_s, "control_steps": steps, "plan_wall": plan_wall, "side_effect_violation": viol,
                    "native_success": recs[-1].native_success if recs else None,
                    "prep_success": (recs[0].success if prep_idx else None),
                    "target_attempted": len(recs) == len(calls),
                    "target_success": (recs[-1].success if len(recs) == len(calls) else None),
                    "failure_stage": (None if ok else recs[-1].failure_stage),
                    "failure_call": (None if ok else len(recs) - 1), "video": video, "wall": time.time() - t_start}
            self.w_plans.write(prec)
            out.append(prec)
        if self.corrector is not None:
            with open(os.path.join(self.out, "corrector_state.json"), "w") as f:
                json.dump(self.corrector.state(), f, indent=1)
        return out

    def close(self):
        for w in (self.w_calls, self.w_plans, self.w_roll, self.w_feat, self.w_percep, self.w_learn):
            w.close()
        self.scene.close()
