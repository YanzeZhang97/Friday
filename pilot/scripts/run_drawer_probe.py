"""The drawer probe (docs/capability-drawer-probe-predeclaration.md Section 6, frozen 2026-10-10): the amended chain of E-V1c on the E-V1 layouts of
both levels, with the planner's drawer values read from W2 (P6), the place criterion "closable" (D-b), the state variable "another drawer starts
open" with the close-first rule (D-d), the named-blocker rule for refused closes, q_target -0.16, under four arms:
  a0   known geometry (planning on the true poses; the drawer values still from W2);
  a5   Gaussian planar noise sigma = 5 mm and 2 deg yaw on every movable object's planning pose, drawn afresh before each planning call;
  a10  the same with sigma = 10 mm;
  b    perception: planning poses from the SAM3 pipeline (text grounding, agentview + wrist merge, OBB yaw for the box-like objects, true z and tilt)
       before each planning call; the SAM3 calls recorded once (--cache-mode record) and replayed afterwards (--cache-mode replay).
Truth is read only by the evaluation writer: every call record is split into the agent-visible `record` and a `truth` block; the state's `eval`
block is truth. Usage:
  PILOT_GPU=1 pilot/run.sh python scripts/run_drawer_probe.py --arm a0 --level middle --out ../outputs/pilot/drawer_probe_a0_middle --layouts-from ../outputs/pilot/drawer_ev1_middle
  PILOT_GPU=1 pilot/run.sh python scripts/run_drawer_probe.py --arm b --level top --k 1 --cache-mode record --cache-dir ../outputs/pilot/drawer_probe_cache --out ...
Refuses a non-empty --out. Writes layouts.json (a copy), states.jsonl, meta.json."""
from __future__ import annotations
import argparse, dataclasses, hashlib, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _k, _v in (("OMP_NUM_THREADS", "6"), ("OPENBLAS_NUM_THREADS", "6"), ("MKL_NUM_THREADS", "6"), ("XLA_FLAGS", "--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=6")):
    os.environ.setdefault(_k, _v)          # several probe runs share the 48-core host (Section 6, resources)
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from scipy.spatial.transform import Rotation as Rot  # noqa: E402
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import PrimitiveParams, Dest, stable_seed  # noqa: E402
from cap_pilot.scene import WorldState, quat_wxyz_to_rot, rot_to_quat_wxyz  # noqa: E402
from cap_pilot.collision import CheckContext  # noqa: E402
from cap_pilot.release import resting_on_table  # noqa: E402
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B  # noqa: E402
from cap_pilot.kitchen.scene_kitchen import KitchenScene  # noqa: E402
from cap_pilot.kitchen.world import ArticulatedWorld  # noqa: E402
from cap_pilot.kitchen.drawer import DrawerPrimitive, DrawerParams, drawer_dest  # noqa: E402
from cap_pilot.kitchen.judges import VisualOpening, verdict_open, verdict_closed, w1_estimate  # noqa: E402
from cap_pilot.kitchen import layouts_kitchen as LK  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = ("scene.py", "kinematics.py", "collision.py", "planner.py", "primitive.py", "geometry2d.py", "layouts.py", "release.py", "perception.py", "replay.py",
          "kitchen/scenecfg_kitchen.py", "kitchen/scene_kitchen.py", "kitchen/world.py", "kitchen/drawer.py", "kitchen/judges.py", "kitchen/layouts_kitchen.py", "assets/kitchen_drawer_b.bddl")
SWEEP_MARGIN = 0.02
Q_TARGET = -0.16                    # Section 6 (revised 2026-10-10 from -0.155)
Q_OTHER_OPEN = -0.16                # the other drawer's opening when the state variable is on
MAX_RELOC = 2                       # the sweep rule's cap, as frozen
R_OUT = {"middle": (-0.40, -0.20, -0.12, 0.30), "top": (-0.40, -0.17, -0.12, 0.30)}   # R minus the level's corridor box (Amendment 6)
OTHER = {"middle": "top", "top": "middle"}
SIGMA = {"a0": 0.0, "a5": 0.005, "a10": 0.010, "b": 0.0, "be": 0.0, "bea": 0.0}
ASK_DISAGREE = 0.05                 # arm bea: a name is "contested" when it lost its best instance in some camera, its estimate failed, or its two cameras disagree by more than this (m)
YAW_SIGMA_DEG = 2.0
TRUTH_KEYS = ("truth_eval", "side_effects", "toppled", "off_table", "post_poses", "pre_poses", "contact")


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


def split_record(d: dict) -> tuple:
    """(agent-visible record, truth block): the truth keys of the executor's record are moved out of the agent's sight."""
    vis = {k: v for k, v in d.items() if k not in TRUTH_KEYS}
    truth = {k: v for k, v in d.items() if k in TRUTH_KEYS}
    return vis, truth


def side_effects(scene, pre_poses, moved: set) -> dict:
    out = {}
    for n in scene.movable:
        if n in moved:
            continue
        p, _ = scene.object_pose(n)
        out[n] = {"disp": float(np.linalg.norm(p[:2] - pre_poses[n][0][:2])), "tilt": float(scene.tilt_deg(n)), "off_table": bool(p[2] < scene.table_top - 0.05)}
    return out


class Belief:
    """What the planner is given: object poses by arm (truth / noised / perceived) and drawer values from W2 (P6)."""

    def __init__(self, arm: str, scene, cfg, vis, hidden, parking, est=None, working=None):
        self.arm, self.s, self.cfg, self.vis, self.hidden, self.parking, self.est = arm, scene, cfg, vis, hidden, parking, est
        self.working = list(working) if working is not None else [n for n in scene.movable if n != hidden]   # arm B perceives the layout's working set; parked objects are believed at their spots (the living room's convention)
        self.sigma = SIGMA[arm]
        self.joints = {lv: 0.0 for lv in scene.cabinet.drawers}
        self.w2 = {}
        self.prev_est = {}
        self.canonical = {n: o.canonical_quat for n, o in scene.objects.items()}

    def estimate_distinct(self, names, ask: bool, truth) -> tuple:
        """v1.1-style environment knowledge in the grounding (Amendment 8): the working names are distinct objects, so per camera no SAM3
        instance serves two names — the (name, instance) pairs are taken greedily by score, a name whose best instance is taken gets its next
        free instance (overlap IoU > 0.5 counts as the same instance), none left = no mask for that camera. With `ask`, a name is contested when
        it did not get its best instance in some camera, its estimate failed, or its agentview and wrist estimates disagree by more than
        ASK_DISAGREE (the smoke of 14:49 showed SAM3's score gaps are small for every name, so a gap rule asks about everything); one question per contested name per planning call,
        answered by the task giver (P3) with the true pose (applied by the caller). Returns (estimates, info)."""
        from cap_pilot.perception import VIEWS, mask_iou
        frames = self.est.capture_views(seg=False)
        per_cam = {}
        for cam, fr in frames.items():
            results = {n: sorted(self.est.client.segment(fr.rgb, self.est.prompts[n], cam=cam), key=lambda r: -float(r["score"])) for n in names}
            taken = []; chosen = {}
            pairs = sorted(((float(r["score"]), n, i) for n, rs in results.items() for i, r in enumerate(rs)), reverse=True)
            for score, n, i in pairs:
                if n in chosen:
                    continue
                m = results[n][i]["mask"]
                if any(mask_iou(m, t) > 0.5 for t in taken):
                    continue
                chosen[n] = (i, score); taken.append(m)
            per_cam[cam] = {"results": results, "chosen": chosen}
        ests = {}; contested = {}; lost = {}; disagree = {}
        for n in names:
            masks = {}
            for cam, fr in frames.items():
                rs = per_cam[cam]["results"][n]; ch = per_cam[cam]["chosen"].get(n)
                if ch is None or not rs:
                    masks[cam] = (None, 0.0, 0.0, 0.0); continue
                i, score = ch
                gap = score - (float(rs[i + 1]["score"]) if i + 1 < len(rs) else 0.0)
                masks[cam] = (rs[i]["mask"], score, gap, 0.0)
                if i > 0:
                    lost[n] = lost.get(n, 0) + 1; contested[n] = True
            e = None
            for v in ["multiview"] + [vv for vv in VIEWS if vv != "multiview"]:
                e = self.est.estimate_from_masks(frames, n, masks, v)
                if not e.failed:
                    break
            ests[n] = e
            ea = self.est.estimate_from_masks(frames, n, masks, "agentview"); ew = self.est.estimate_from_masks(frames, n, masks, "wrist")
            if not ea.failed and not ew.failed and ea.center is not None and ew.center is not None:
                d = float(np.linalg.norm(np.asarray(ea.center[:2]) - np.asarray(ew.center[:2])))
                disagree[n] = d
                if d > ASK_DISAGREE:
                    contested[n] = True
        answers = {}
        if ask:
            for n in names:
                if contested.get(n) or (ests[n] is not None and ests[n].failed):
                    answers[n] = [float(truth.poses[n][0][0]), float(truth.poses[n][0][1])]
        info = {"lost_best_instance": lost, "camera_disagreement_m": {k: round(v, 3) for k, v in disagree.items()}, "contested": sorted(contested), "answers": answers, "n_questions": len(answers),
                "chosen_scores": {cam: {n: round(v[1], 3) for n, v in d["chosen"].items()} for cam, d in per_cam.items()}}
        return ests, info

    def read_drawers(self, levels=("top", "middle")) -> dict:
        """W2 v2 for the levels the family actuates; the bottom drawer is believed closed (never actuated). Falls back to the bookkeeping value."""
        out = {}
        for lv in levels:
            r = self.vis.estimate(lv)
            self.w2[lv] = r
            if r.q_hat is not None:
                self.joints[lv] = float(np.clip(r.q_hat, *self.s.cabinet.drawers[lv].range))
            out[lv] = {"q_hat": r.q_hat, "n_cams": r.n_cams_used, "used": self.joints[lv]}
        return out

    def after_actuation(self, lv: str, q_planned: float, w1_dq: float) -> None:
        """The executor's belief after a pull / push when W2 after the skill is unavailable: W2-before plus W1's displacement."""
        self.joints[lv] = float(np.clip(q_planned + w1_dq, *self.s.cabinet.drawers[lv].range))

    def _truth_state(self) -> WorldState:
        st = self.s.world_state(); poses = dict(st.poses)
        if self.hidden is not None:
            info = self.s.objects[self.hidden]
            poses[self.hidden] = (np.array([self.parking[0], self.parking[1], info.rest_z]), info.canonical_quat.copy())
        return WorldState(poses, st.robot_q.copy())

    def plan_state(self, state_id: str, tag: str) -> tuple:
        """(WorldState for planning, info). The hidden object is believed parked (unobservable in the closed drawer) in every arm."""
        st = self._truth_state()
        if self.arm in ("a0",):
            return st, {"source": "truth"}
        if self.arm in ("a5", "a10"):
            rng = np.random.default_rng(stable_seed(state_id, tag, "noise"))
            poses = dict(st.poses)
            for n in self.s.movable:
                if n == self.hidden:
                    continue
                p, q = poses[n]
                dp = np.array([rng.normal(0.0, self.sigma), rng.normal(0.0, self.sigma), 0.0])
                dq = rot_to_quat_wxyz(Rot.from_euler("z", np.radians(rng.normal(0.0, YAW_SIGMA_DEG))) * quat_wxyz_to_rot(q))
                poses[n] = (np.asarray(p, float) + dp, dq)
            return WorldState(poses, st.robot_q.copy()), {"source": "noise", "sigma": self.sigma, "yaw_sigma_deg": YAW_SIGMA_DEG}
        # arms b / be / bea: perception before the planning call
        from cap_pilot.perception import estimate_to_state
        names = [n for n in self.working if n != self.hidden]
        t0 = time.time()
        assign_info = None
        if self.arm == "b":
            ests = self.est.estimate_with_fallback(names)
        else:
            ests, assign_info = self.estimate_distinct(names, ask=(self.arm == "bea"), truth=st)
        pstate, info = estimate_to_state(st, ests, self.canonical, fallback=self.prev_est, box_like=self.cfg.box_like)
        if assign_info is not None:
            for n, p in assign_info.get("answers", {}).items():        # the task giver's answer (P3): the asked name takes the true planar pose and yaw
                pstate.poses[n] = (np.asarray(st.poses[n][0], float).copy(), np.asarray(st.poses[n][1], float).copy())
                info["source"][n] = "asked"
            info["assignment"] = assign_info
        err = {}
        for n in names:
            e = ests[n]
            if e is not None and not e.failed and e.center is not None:
                self.prev_est[n] = (np.asarray(pstate.poses[n][0], float).copy(), np.asarray(pstate.poses[n][1], float).copy())
                err[n] = float(np.linalg.norm(np.asarray(e.center[:2]) - st.poses[n][0][:2]))
        info.update({"source": "perception", "unperceived": list(info.get("failed", [])), "planar_err_truth": err, "wall": time.time() - t0,
                     "scores": {n: ests[n].scores for n in names if ests[n] is not None}, "merge_mode": {n: ests[n].merge_mode for n in names if ests[n] is not None}})
        return pstate, info


def margins(w, cab, lv: str, q_from: float, q_to: float, poses: dict, hidden) -> dict:
    """The accepted plan's clearance class for T1 / T2: the nearest counter object's clearance to the drawer's swept volume (planning poses)."""
    clr = w.sweep_clearance(lv, q_from, q_to, {n: p for n, p in poses.items() if n != hidden})
    if not clr:
        return {"sweep_min": None, "sweep_bin": "none"}
    m = min(clr.values())
    return {"sweep_min": float(m), "sweep_bin": ("<2cm" if m < 0.02 else "2-5cm" if m < 0.05 else ">5cm"), "per_object": {k: float(v) for k, v in clr.items()}}


def nearest_other(poses: dict, obj: str, exclude=()) -> dict:
    px = np.asarray(poses[obj][0][:2])
    d = sorted((float(np.linalg.norm(np.asarray(p[0][:2]) - px)), n) for n, p in poses.items() if n != obj and n not in exclude)
    if not d:
        return {"dist": None, "bin": "none", "name": None}
    dist, name = d[0]
    return {"dist": dist, "bin": ("<6cm" if dist < 0.06 else "6-10cm" if dist < 0.10 else ">10cm"), "name": name}


def dest_clearance(scene, poses: dict, obj: str, xy) -> dict:
    """Approximate clearance of a temporary destination: centre distance to the nearest other footprint minus both half-diagonals."""
    best = None
    hd_obj = float(np.linalg.norm(scene.objects[obj].half_xy))
    for n, p in poses.items():
        if n == obj:
            continue
        d = float(np.linalg.norm(np.asarray(p[0][:2]) - np.asarray(xy))) - hd_obj - float(np.linalg.norm(scene.objects[n].half_xy))
        best = d if best is None or d < best else best
    return {"clearance": best, "bin": ("none" if best is None else "<2cm" if best < 0.02 else "2-4cm" if best < 0.04 else ">4cm")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--level", default="middle", choices=("top", "middle")); ap.add_argument("--layouts-from", required=True)
    ap.add_argument("--arm", required=True, choices=("a0", "a5", "a10", "b", "be", "bea"))
    ap.add_argument("--k", type=int, default=3); ap.add_argument("--limit", type=int, default=None); ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--other-p", type=float, default=0.3); ap.add_argument("--max-corridor", type=int, default=4); ap.add_argument("--max-close-reloc", type=int, default=2)
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--cache-mode", default="off", choices=("off", "record", "replay"))
    ap.add_argument("--cache-dir", default=None); ap.add_argument("--tool-tag", default="drawer-probe-b")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        raise SystemExit(f"{out} exists and is not an empty directory")
    os.makedirs(out, exist_ok=True)
    cfg = KITCHEN_B; load_specs(cfg)
    s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
    prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(contact_close_steps=0), DrawerParams(place_criterion="closable", q_open_target=Q_TARGET))
    vis = VisualOpening(s, cfg.cameras, rule="outermost", exclude_bar=True); cab = s.cabinet; lv = a.level; other = OTHER[lv]
    zones = LK.zones_from_scene(s, lv, q_target=Q_TARGET)
    zones_tmp = dataclasses.replace(zones, r_tmp_box=R_OUT[lv])
    region_xy = cab.region_center(lv, 0.0)[:2]
    est = None; transport = None; client = None
    if a.arm in ("b", "be", "bea"):
        from cap_pilot.perception import Sam3Client, PoseEstimator, PerceptionUnavailable
        if a.cache_mode != "off":
            from cap_pilot.replay import RecordingTransport, ReplayTransport
            if not a.cache_dir:
                raise SystemExit("--cache-mode record/replay needs --cache-dir")
            transport = (RecordingTransport if a.cache_mode == "record" else ReplayTransport)(os.path.abspath(a.cache_dir), a.tool_tag)
        client = Sam3Client(a.sam3_url, transport=transport)
        if not client.alive():
            raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}")
        est = PoseEstimator(s, client, prompts=cfg.prompts)
    lays = LK.load(os.path.join(a.layouts_from, "layouts.json"))
    LK.save(lays, os.path.join(out, "layouts.json"))
    jobs = [(l, kk) for l in lays for kk in range(a.k)][a.start:]
    if a.limit:
        jobs = jobs[: a.limit]
    far = cfg.parking[-1]
    pre = os.path.join(HERE, "..", "..", "docs", "capability-drawer-probe-predeclaration.md")
    meta = {"gate": "probe", "section": 6, "arm": a.arm, "sigma": SIGMA[a.arm], "yaw_sigma_deg": (YAW_SIGMA_DEG if a.arm in ("a5", "a10") else 0.0), "level": lv, "other": other, "other_p": a.other_p,
            "n_layouts": len(lays), "k": a.k, "n_states": len(jobs), "start": a.start, "layouts_from": a.layouts_from, "r_out": R_OUT[lv], "max_corridor": a.max_corridor, "max_close_reloc": a.max_close_reloc,
            "q_target": Q_TARGET, "q_other_open": Q_OTHER_OPEN, "sweep_margin": SWEEP_MARGIN, "max_reloc": MAX_RELOC, "place_criterion": "closable", "w2": "v2", "p6": "W2 for top and middle; bottom believed closed",
            "zones": {k2: v for k2, v in zones.__dict__.items() if k2 != "sweep_rect"}, "zones_tmp_r_tmp_box": list(zones_tmp.r_tmp_box),
            "perception": (None if a.arm not in ("b", "be", "bea") else {"sam3_url": a.sam3_url, "cache_mode": a.cache_mode, "cache_dir": (None if a.cache_dir is None else os.path.abspath(a.cache_dir)), "tool_tag": a.tool_tag, "prompts": cfg.prompts, "box_like": sorted(cfg.box_like)}),
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in PINNED}, "scripts/run_drawer_probe.py": _hash(os.path.abspath(__file__)),
            "predeclaration_sha1": _hash(pre) if os.path.exists(pre) else None, "drawer_params": prim.dp.__dict__, "primitive_params": prim.p.__dict__, "gpu": os.environ.get("PILOT_GPU"),
            "cabinet_pos": cab.pos.tolist(), "table_top": s.table_top}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1, default=_default)
    t_start = time.time(); n_ok = 0

    def tmp_candidates(lay, kk, tag, obj, ps):
        return LK.temporary_placements(np.random.default_rng(stable_seed(lay.layout_id, kk, tag, obj)), zones_tmp, obj, {n: (p[0][0], p[0][1], 0.0) for n, p in ps.poses.items()}, 24)

    last_rollout_fail = {"details": []}

    def first_valid(cands, ps, obj, lay, kk, tag):
        last_rollout_fail["details"] = []
        for c in cands:
            rr = prim.rollout(ps, obj, Dest("region", "T", c, 0.02), stable_seed(lay.layout_id, kk, tag, obj, c))
            if rr.all_ok:
                return c
            if len(last_rollout_fail["details"]) < 3:
                last_rollout_fail["details"].append(rr.detail[:160])
        return None

    def call_entry(skill, rec_d, **extra):
        vis_d, truth_d = split_record(rec_d)
        e = {"skill": skill, "record": vis_d, "truth": truth_d}
        e.update(extra)
        return e

    def close_first(rec, state_id, lay, kk, rng, bel, other, moved, pre_poses, why):
        """The close-first rule (D-d): W2 says the other drawer is open and a plan of the chain was refused; close it, with the named-blocker rule
        (at most --max-close-reloc relocations) when the close plan itself is refused. Returns the close's executor success."""
        n_cr = 0; ro = None
        while True:
            w.set_joints(bel.joints); ps_o, pinfo_o = bel.plan_state(state_id, f"closeother{n_cr}")
            w2b_o = bel.w2[other]
            ro = prim.execute_close(other, f"{state_id}-closeother{n_cr}", rng, q_planned=bel.joints[other], poses_plan=ps_o.poses)
            if ro.success or ro.failure_stage != "close_plan" or n_cr >= a.max_close_reloc:
                break
            named = {n: c for n, c in getattr(prim, "last_close_blockers", {}).items() if n in ps_o.poses and n not in (lay.hidden, lay.target)}
            rec["chain"].append({"step": "close_other_plan_failed", "attempt": n_cr, "blockers_named": named})
            if not named:
                break
            obj = max(named.items(), key=lambda t: t[1])[0]
            cands = tmp_candidates(lay, kk, f"tmpo{n_cr}", obj, ps_o); chosen = first_valid(cands, ps_o, obj, lay, kk, "Ro")
            if chosen is None:
                rec["chain"].append({"step": "relocate_close_other", "obj": obj, "candidates": len(cands), "valid_found": False, "rollout_fail": list(last_rollout_fail["details"])}); break
            r2 = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{state_id}-reloco{n_cr}", rng, plan_state=ps_o); moved.add(obj); n_cr += 1
            rec["calls"].append(call_entry("relocate", r2.d(), obj=obj, dest=list(chosen), rule="close_other", candidates=len(cands), plan_info=pinfo_o, margin=dest_clearance(s, ps_o.poses, obj, chosen)))
            rec["chain"].append({"step": "relocate_close_other", "obj": obj, "success": r2.success, "stage": r2.failure_stage})
            if not r2.success:
                break
        q1o = w1_estimate(w2b_o.q_hat, ro.monitor.get("w1_dq", 0.0)) if ro.monitor and w2b_o.q_hat is not None else None
        if ro.monitor:
            bel.after_actuation(other, ro.q_planned, ro.monitor.get("w1_dq", 0.0))
        bel.read_drawers()
        rec["calls"].append(call_entry("close_other", ro.d(), level=other, why=why, w2_before=w2b_o.__dict__, w2_after=bel.w2[other].__dict__, w1_q=q1o, verdict=verdict_closed(q1o, bel.w2[other].q_hat), plan_info=pinfo_o,
                                       close_blockers=dict(getattr(prim, "last_close_blockers", {})) if not ro.success else {}, close_relocations=n_cr,
                                       truth_drawer={"q_after": s.drawer_q(other), "is_close": bool(s.drawer_q(other) > 0.0), "side_effects": side_effects(s, pre_poses, moved)}))
        rec["chain"].append({"step": "close_other", "level": other, "why": why, "success": ro.success, "stage": ro.failure_stage, "truth_closed": bool(s.drawer_q(other) > 0.0), "close_relocations": n_cr})
        return bool(ro.success)

    with open(os.path.join(out, "states.jsonl"), "a") as f:
        for idx, (lay, kk) in enumerate(jobs):
            t_state = time.time()
            poses, robot_q, rng = LK.perturb(lay, kk, s.home_q, cfg)
            other_open = bool(np.random.default_rng(stable_seed(lay.layout_id, kk, "other")).random() < a.other_p)
            z_surface = {lay.hidden: cab.drawers[lv].floor_top_z} if lay.hidden else None
            if lay.hidden:
                poses[lay.hidden] = (float(region_xy[0]) + (poses[lay.hidden][0] - lay.poses[lay.hidden][0]), float(region_xy[1]) + (poses[lay.hidden][1] - lay.poses[lay.hidden][1]), poses[lay.hidden][2])
            drawer_q0 = {l2: 0.0 for l2 in cab.drawers}
            if other_open:
                drawer_q0[other] = Q_OTHER_OPEN
            chk = s.set_state(poses, drawer_q=drawer_q0, robot_q=robot_q, z_surface=z_surface)
            state_id = f"{lay.layout_id}-{kk}"
            rec = {"state_id": state_id, "layout": lay.to_dict(), "k": kk, "level": lv, "arm": a.arm, "other_open": other_open, "set_state_ok": chk.ok, "set_state": chk.message, "calls": [], "chain": []}
            if not chk.ok:
                rec["invalid"] = True; f.write(json.dumps(rec, default=_default) + "\n"); continue
            pre_poses = {n: (v[0].copy(), v[1].copy()) for n, v in s.world_state().poses.items()}
            moved = set()
            bel = Belief(a.arm, s, cfg, vis, lay.hidden, far, est, working=[lay.target] + [n for n in lay.neighbors if n != lay.hidden])
            rec["belief_drawers_0"] = bel.read_drawers(); w.set_joints(bel.joints)
            ps, pinfo = bel.plan_state(state_id, "sweep")
            rec["plan_info_sweep"] = pinfo
            # (1) the sweep rule on the planner's world
            clr = w.sweep_clearance(lv, bel.joints[lv], Q_TARGET, {n: p for n, p in ps.poses.items() if n != lay.hidden})
            blockers = sorted([n for n, v in clr.items() if v < SWEEP_MARGIN], key=lambda n: clr[n])
            rec["sweep_clearance"] = clr; rec["blockers"] = blockers
            rec["sweep_clearance_truth"] = w.sweep_clearance(lv, s.drawer_q(lv), Q_TARGET, {n: p for n, p in s.world_state().poses.items() if n != lay.hidden})
            ok = True; stop = None; closed_first = False
            for j, obj in enumerate(blockers[:MAX_RELOC]):
                w.set_joints(bel.joints); ps, pinfo = bel.plan_state(state_id, f"reloc{j}")
                cands = tmp_candidates(lay, kk, "tmp", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "R")
                if chosen is None and not closed_first and bel.joints[other] < -0.05:
                    rec["chain"].append({"step": "relocate_plan_refused", "obj": obj, "candidates": len(cands), "rollout_fail": list(last_rollout_fail["details"])})
                    closed_first = True
                    if close_first(rec, state_id, lay, kk, rng, bel, other, moved, pre_poses, "relocation refused"):
                        w.set_joints(bel.joints); ps, pinfo = bel.plan_state(state_id, f"reloc{j}c")
                        cands = tmp_candidates(lay, kk, "tmp", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "R")
                if chosen is None:
                    rec["chain"].append({"step": "relocate", "obj": obj, "candidates": len(cands), "valid_found": False, "rollout_fail": list(last_rollout_fail["details"])}); ok = False; stop = "relocate_plan"; break
                r = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{state_id}-reloc{j}", rng, plan_state=ps); moved.add(obj)
                rec["calls"].append(call_entry("relocate", r.d(), obj=obj, dest=list(chosen), rule="sweep", candidates=len(cands), plan_info=pinfo, margin=dest_clearance(s, ps.poses, obj, chosen)))
                rec["chain"].append({"step": "relocate", "obj": obj, "success": r.success, "stage": r.failure_stage, "rule": "sweep"})
                if not r.success:
                    ok = False; stop = "relocate"; break
            if ok:
                # (2) open with the close-first rule (D-d) and the corridor rule repeated on the planner-named blocker (Amendment 6)
                n_corr = 0; counterfactual = None; r = None
                while True:
                    rec.setdefault("belief_drawers_before_open", []).append(bel.read_drawers()); w.set_joints(bel.joints)
                    ps, pinfo = bel.plan_state(state_id, f"open{n_corr}{'c' if closed_first else ''}")
                    mg = margins(w, cab, lv, bel.joints[lv], Q_TARGET, ps.poses, lay.hidden)
                    w2b = bel.w2[lv]
                    mg_truth = margins(w, cab, lv, s.drawer_q(lv), Q_TARGET, dict(s.world_state().poses), lay.hidden)
                    r = prim.execute_open(lv, Q_TARGET, f"{state_id}-open{n_corr}{'c' if closed_first else ''}", rng, q_planned=bel.joints[lv], poses_plan=ps.poses)
                    if r.success or r.failure_stage != "open_plan":
                        break
                    named = {n: c for n, c in getattr(prim, "last_open_blockers", {}).items() if n in ps.poses and n != lay.hidden}
                    # (f) the counterfactual on the planner only, once, when the other drawer is truly open: would the plan be accepted believing it closed, and would it collide
                    if other_open and counterfactual is None:
                        saved = dict(bel.joints); believed = dict(bel.joints); believed[other] = 0.0; w.set_joints(believed)
                        plan_cf = prim.plan_open(lv, bel.joints[lv], Q_TARGET, s.robot_q(), stable_seed(state_id, "cf"), ps.poses)
                        would_collide = None
                        if plan_cf is not None:
                            w.set_joints(s.drawer_state())            # the true joints
                            ctx = CheckContext(poses=ps.poses, finger_opening=prim.dp.approach_opening)
                            with prim._posed(lv, bel.joints[lv], False):
                                would_collide = not all(pl._free(np.asarray(q, float), ctx) for q in list(plan_cf.path_to_pre) + list(plan_cf.approach))
                        w.set_joints(saved)
                        counterfactual = {"accepted_believing_other_closed": plan_cf is not None, "would_collide_with_true_joints": would_collide}
                        rec["chain"].append({"step": "counterfactual_other_closed", **counterfactual})
                    if not closed_first and bel.joints[other] < -0.05:
                        closed_first = True
                        if close_first(rec, state_id, lay, kk, rng, bel, other, moved, pre_poses, "open refused"):
                            continue
                    if n_corr >= a.max_corridor:
                        break
                    corr = sorted([(n, float(np.hypot(p[0][0] - cab.pos[0], p[0][1] - cab.face_pos(lv, 0.0)[1]))) for n, p in ps.poses.items() if n != lay.hidden and zones.in_corridor(LK.footprint(n, (p[0][0], p[0][1], 0.0)))], key=lambda t: t[1])
                    if named:
                        obj, rule = max(named.items(), key=lambda t: t[1])[0], "planner"
                    elif corr:
                        obj, rule = corr[0][0], "box"
                    else:
                        obj, rule = None, None
                    rec["chain"].append({"step": "open_plan_failed", "attempt": n_corr, "blockers_named": named, "corridor_objects": [c[0] for c in corr], "chosen": obj, "rule": rule, "closed_first": closed_first})
                    if obj is None:
                        break
                    cands = tmp_candidates(lay, kk, f"tmpc{n_corr}", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "Rc")
                    if chosen is None:
                        rec["chain"].append({"step": "relocate_corridor", "obj": obj, "candidates": len(cands), "valid_found": False, "rollout_fail": list(last_rollout_fail["details"])}); break
                    r2 = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{state_id}-relocc{n_corr}", rng, plan_state=ps); moved.add(obj); n_corr += 1
                    rec["calls"].append(call_entry("relocate", r2.d(), obj=obj, dest=list(chosen), rule=rule, corridor=True, candidates=len(cands), plan_info=pinfo, margin=dest_clearance(s, ps.poses, obj, chosen)))
                    rec["chain"].append({"step": "relocate_corridor", "obj": obj, "success": r2.success, "stage": r2.failure_stage, "rule": rule})
                    if not r2.success:
                        break
                q1 = w1_estimate(w2b.q_hat, r.monitor.get("w1_dq", 0.0)) if r.monitor and w2b.q_hat is not None else None
                if r.monitor:
                    bel.after_actuation(lv, r.q_planned, r.monitor.get("w1_dq", 0.0))
                rd = bel.read_drawers(); w2a = bel.w2[lv]
                q_truth = s.drawer_q(lv)
                rec["calls"].append(call_entry("open", r.d(), w2_before=w2b.__dict__, w2_after=w2a.__dict__, w1_q=q1, verdict=verdict_open(q1, w2a.q_hat), plan_info=pinfo, margin=mg,
                                               margin_truth=mg_truth,
                                               truth_drawer={"q_truth_after": q_truth, "is_open": bool(q_truth < -0.14), "side_effects": side_effects(s, pre_poses, moved)}))
                rec["chain"].append({"step": "open", "success": r.success, "stage": r.failure_stage, "truth_open": bool(q_truth < -0.14), "corridor_relocations": n_corr, "closed_first": closed_first})
                if not r.success:
                    ok = False; stop = "open"
            if ok:
                # (3) the neighbour rule (Amendment 1), (4) place_in with the closable criterion (D-b)
                w.set_joints(bel.joints); ps, pinfo = bel.plan_state(state_id, "place")
                gp = prim.plan_grasp(ps, lay.target, s.robot_q(), stable_seed(state_id, "gcheck"))
                if gp is None:
                    px = ps.poses[lay.target][0]
                    others = [(n, float(np.linalg.norm(p[0][:2] - px[:2]))) for n, p in ps.poses.items() if n not in (lay.target, lay.hidden) and n not in moved and n in lay.neighbors]
                    rec["chain"].append({"step": "grasp_plan_failed", "neighbors_by_distance": sorted(others, key=lambda t: t[1])})
                    if others:
                        obj = min(others, key=lambda t: t[1])[0]
                        cands = tmp_candidates(lay, kk, "tmpn", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "Rn")
                        if chosen is not None:
                            r2 = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{state_id}-relocn", rng, plan_state=ps); moved.add(obj)
                            rec["calls"].append(call_entry("relocate", r2.d(), obj=obj, dest=list(chosen), rule="neighbor", neighbor=True, candidates=len(cands), plan_info=pinfo, margin=dest_clearance(s, ps.poses, obj, chosen)))
                            rec["chain"].append({"step": "relocate_neighbor", "obj": obj, "success": r2.success, "stage": r2.failure_stage})
                            w.set_joints(bel.joints); ps, pinfo = bel.plan_state(state_id, "place2")
                        else:
                            rec["chain"].append({"step": "relocate_neighbor", "obj": obj, "valid_found": False, "rollout_fail": list(last_rollout_fail["details"])})
                near = nearest_other(ps.poses, lay.target, exclude=(lay.hidden,) if lay.hidden else ())
                r = prim.execute(lay.target, drawer_dest(lv), f"{state_id}-place", rng, plan_state=ps); moved.add(lay.target)
                pos, quat = s.object_pose(lay.target)
                closable = prim.closable_inside(lay.target, lv, pos, quat); resting = prim.resting_inside(lay.target, lv, pos)
                rec["calls"].append(call_entry("place_in", r.d(), obj=lay.target, plan_info=pinfo, margin=near, w2_bin_before=("<14.5" if bel.joints[lv] > -0.145 else "14.5-15.5" if bel.joints[lv] > -0.155 else ">15.5"), believed_q=bel.joints[lv],
                                               truth_place={"closable": bool(closable), "resting_frozen": bool(resting), "pos": pos.tolist(), "quat": np.asarray(quat).tolist(), "hidden_present": lay.hidden is not None,
                                                            "hidden_pos": None if lay.hidden is None else s.object_pose(lay.hidden)[0].tolist(), "q_truth": s.drawer_q(lv), "side_effects": side_effects(s, pre_poses, moved)}))
                rec["chain"].append({"step": "place_in", "success": r.success, "stage": r.failure_stage, "truth_closable": bool(closable), "truth_resting_frozen": bool(resting)})
                if not r.success:
                    ok = False; stop = "place_in"
            if ok:
                # (5) close with the named-blocker rule
                n_cr = 0
                while True:
                    rd = bel.read_drawers(); w.set_joints(bel.joints); ps, pinfo = bel.plan_state(state_id, f"close{n_cr}")
                    w2b = bel.w2[lv]
                    r = prim.execute_close(lv, f"{state_id}-close{n_cr}", rng, q_planned=bel.joints[lv], poses_plan=ps.poses)
                    if r.success or r.failure_stage != "close_plan" or n_cr >= a.max_close_reloc:
                        break
                    named = {n: c for n, c in getattr(prim, "last_close_blockers", {}).items() if n in ps.poses and n not in (lay.hidden, lay.target)}
                    rec["chain"].append({"step": "close_plan_failed", "attempt": n_cr, "blockers_named": named})
                    if not named:
                        break
                    obj = max(named.items(), key=lambda t: t[1])[0]
                    cands = tmp_candidates(lay, kk, f"tmpx{n_cr}", obj, ps); chosen = first_valid(cands, ps, obj, lay, kk, "Rx")
                    if chosen is None:
                        rec["chain"].append({"step": "relocate_close", "obj": obj, "candidates": len(cands), "valid_found": False, "rollout_fail": list(last_rollout_fail["details"])}); break
                    r2 = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{state_id}-relocx{n_cr}", rng, plan_state=ps); moved.add(obj); n_cr += 1
                    rec["calls"].append(call_entry("relocate", r2.d(), obj=obj, dest=list(chosen), rule="close", candidates=len(cands), plan_info=pinfo, margin=dest_clearance(s, ps.poses, obj, chosen)))
                    rec["chain"].append({"step": "relocate_close", "obj": obj, "success": r2.success, "stage": r2.failure_stage})
                    if not r2.success:
                        break
                q1 = w1_estimate(w2b.q_hat, r.monitor.get("w1_dq", 0.0)) if r.monitor and w2b.q_hat is not None else None
                if r.monitor:
                    bel.after_actuation(lv, r.q_planned, r.monitor.get("w1_dq", 0.0))
                rd = bel.read_drawers(); w2a = bel.w2[lv]
                q_truth = s.drawer_q(lv)
                rec["calls"].append(call_entry("close", r.d(), w2_before=w2b.__dict__, w2_after=w2a.__dict__, w1_q=q1, verdict=verdict_closed(q1, w2a.q_hat), plan_info=pinfo,
                                               margin={"bar_nearest": nearest_other({**{n: p for n, p in ps.poses.items() if n not in (lay.hidden, lay.target)}, "__bar__": (cab.bar_pos(lv, bel.joints[lv]), None)}, "__bar__")},
                                               w2_bin_before=("<14.5" if w2b.q_hat is None or w2b.q_hat > -0.145 else "14.5-15.5" if w2b.q_hat > -0.155 else ">15.5"),
                                               close_blockers=dict(getattr(prim, "last_close_blockers", {})) if not r.success else {}, close_relocations=n_cr,
                                               truth_drawer={"q_truth_after": q_truth, "is_close": bool(q_truth > 0.0), "closed_band": bool(q_truth > -0.005), "side_effects": side_effects(s, pre_poses, moved),
                                                             "x_pos": s.object_pose(lay.target)[0].tolist()}))
                rec["chain"].append({"step": "close", "success": r.success, "stage": r.failure_stage, "truth_closed": bool(q_truth > 0.0), "close_relocations": n_cr})
                if not r.success:
                    ok = False; stop = "close"
            # the state's truth
            q_final = s.drawer_q(lv); pos_x, quat_x = s.object_pose(lay.target)
            se = side_effects(s, pre_poses, moved | ({lay.hidden} if lay.hidden else set()))
            viol = any(v["disp"] > 0.05 or v["tilt"] > 45.0 or v["off_table"] for v in se.values())
            x_closable = bool(prim.closable_inside(lay.target, lv, pos_x, quat_x))
            x_resting = bool(prim.resting_inside(lay.target, lv, pos_x))
            x_in_region = bool(np.all(np.abs(pos_x[:2] - s.region_box(lv)[0][:2]) < s.region_box(lv)[1][:2] + 0.01))
            h_inside = None if lay.hidden is None else bool(np.all(np.abs(s.object_pose(lay.hidden)[0][:2] - s.region_box(lv)[0][:2]) < s.region_box(lv)[1][:2] + 0.01))
            believed_x_in = bool(ok)     # the chain's own bookkeeping: every executor check passed
            rec["eval"] = {"task_success": bool(x_closable and q_final > 0.0 and not viol), "x_closable_final": x_closable, "x_resting_frozen_final": x_resting, "x_in_region_final": x_in_region,
                           "q_final": q_final, "is_close_final": bool(q_final > 0.0), "other_q_final": s.drawer_q(other), "side_effect_violation": viol, "side_effects_final": se, "hidden": lay.hidden,
                           "hidden_inside_final": h_inside, "believed_x_in_drawer": believed_x_in, "chain_ok": ok, "stop": stop}
            rec["belief_drawers_final"] = {lv2: bel.joints[lv2] for lv2 in bel.joints}
            rec["wall"] = time.time() - t_state; rec["sim_seconds"] = sum(c["record"]["sim_seconds"] for c in rec["calls"] if "record" in c)
            f.write(json.dumps(rec, default=_default) + "\n"); f.flush()
            n_ok += int(rec["eval"]["task_success"])
            print(f"[{idx+1}/{len(jobs)}] {time.time()-t_start:.0f}s {state_id} other_open {other_open} blockers {blockers} chain {[(c['step'], c.get('success', c.get('chosen'))) for c in rec['chain']]} task {rec['eval']['task_success']} (so far {n_ok}) wall {rec['wall']:.1f}s", flush=True)
    if transport is not None and hasattr(transport, "counts"):
        print("perception cache", a.cache_mode, transport.counts, flush=True)
    print(f"done: {len(jobs)} states, task success {n_ok} in {time.time()-t_start:.0f}s", flush=True)
    s.close()


if __name__ == "__main__":
    main()
