"""Offline replay of one recorded living-room episode (agent v1.2, scene 1, Full arm, state standard-2026-027B k=2) for the talk example
(user's request 2026-10-12): (1) the home views with the recorded perception result (SAM3 mask -> 3D box, Molmo vote per camera) drawn in,
(2) an unannotated video of the physical process, replayed from the recorded decisions in the same simulator state.

Nothing here touches a GPU or a perception server: rendering is osmesa on the CPU, the beliefs come from the run's own store/episodes.jsonl,
and the executor is driven with the recorded call ids and planning poses (so the RRT seeds and the noise stream are the run's). The run's
outputs are read only; everything is written under outputs/pilot/example_027B2_video/. Run:  pilot/run.sh python <this file>"""
import os, sys, json, time, shutil, subprocess
os.environ["MUJOCO_GL"] = "osmesa"
os.environ["PYOPENGL_PLATFORM"] = "osmesa"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from cap_pilot import bootstrap  # noqa: F401
from cap_pilot.scene import Scene
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.harness import perturb_layout
from cap_pilot.kinematics import Kin
from cap_pilot.collision import KinematicWorld
from cap_pilot.planner import Planner
from cap_pilot.primitive import Primitive, PrimitiveParams, G_BASKET, P_REGION
from cap_pilot.perception import estimate_to_state, ObjectEstimate
from cap_pilot.bench.video import camera_geometry, project_world
from PIL import Image

ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
RUN = f"{ROOT}/outputs/pilot/agent12_scene1_Full"
OUT = f"{ROOT}/outputs/pilot/example_027B2_video"
LAYOUT, K = "standard-2026-027B", 2
SIZE, EVERY, FPS = 640, 2, 10          # a frame every 2 control steps at 20 Hz = 10 fps, real time
HOLD = {"home": 2.0, "ask": 2.0, "reperceive": 1.0, "end": 2.0}
COLORS = {"cream cheese box": "#d9822b", "alphabet soup": "#2b7bd9", "tomato sauce": "#3aa655"}
CAM_LABEL = {"agentview": "home camera", "robot0_eye_in_hand": "wrist camera"}


def episode():
    for l in open(f"{RUN}/store/episodes.jsonl"):
        r = json.loads(l)
        if r["layout_id"] == LAYOUT and r["k"] == K:
            return r
    raise SystemExit("episode not found")


def obb_corners(center, extent, yaw):
    c = np.asarray(center, float); e = np.asarray(extent, float) / 2.0
    R = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1.0]])
    pts = np.array([[sx * e[0], sy * e[1], sz * e[2]] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    return (R @ pts.T).T + c


EDGES = [(0, 1), (0, 2), (1, 3), (2, 3), (4, 5), (4, 6), (5, 7), (6, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def perception_figure(scene, ep, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    objs = ep["belief_home"]["objects"]
    cams = ("agentview", "robot0_eye_in_hand")
    fig, axes = plt.subplots(1, 2, figsize=(16, 8.6), dpi=100)
    for ax, cam in zip(axes, cams):
        rgb = scene.render(cam, 1024); Kc, R, t = camera_geometry(scene, cam, 1024)
        ax.imshow(rgb); ax.set_xticks([]); ax.set_yticks([]); ax.set_xlim(0, 1024); ax.set_ylim(1024, 0)
        ax.set_title(f"{CAM_LABEL[cam]} ({cam})", fontsize=12, loc="left")
        for name, ob in objs.items():
            col = COLORS.get(ob["prompt"], "#888888")
            voted_here = ob["votes"].get(f"{ep['belief_home']['step']}:{cam}")
            for c in ob["candidates"]:
                if c.get("extent") is None:
                    continue
                corners = obb_corners(c["center"], c["extent"], c.get("yaw") or 0.0)
                uv, ok = project_world(corners, Kc, R, t)
                if not ok.all():
                    continue
                excluded = c["id"] in (ob.get("excluded") or []) or c["id"] in (ob.get("refuted") or [])
                lw = 2.6 if c["id"] == voted_here else 1.2
                ls = "--" if excluded else "-"
                for a, b in EDGES:
                    ax.plot([uv[a, 0], uv[b, 0]], [uv[a, 1], uv[b, 1]], color=col, lw=lw, ls=ls, alpha=0.95)
                cu, _ = project_world([c["center"]], Kc, R, t)
                tag = f"{ob['prompt']} #{c['id'].split('#')[-1]}"
                if c["id"] == voted_here:
                    tag += "  <- this camera's vote"
                if excluded:
                    tag += "  (excluded by memory)"
                ax.text(cu[0, 0] + 8, cu[0, 1] - 8, tag, fontsize=9, color="white", fontweight="bold",
                        bbox=dict(fc=col, ec="none", alpha=0.85, pad=2))
    lines = ["Perception at the home pose: SAM3 mask -> 3D box from depth; Molmo point -> the box a camera votes for.",
             "Thick box = that camera's vote; dashed = a candidate the environment memory excludes (name binding / distinction fact)."]
    for name, ob in objs.items():
        votes = {k.split(":")[-1]: v.split("#")[-1] for k, v in ob["votes"].items()}
        lines.append(f"  {ob['prompt']}: status {ob['status']}; votes " + ", ".join(f"{CAM_LABEL.get(k, k)} -> #{v}" for k, v in votes.items()))
    fig.text(0.01, 0.01, "\n".join(lines), fontsize=10, family="monospace", va="bottom")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.95, bottom=0.17, wspace=0.02)
    fig.savefig(path); plt.close(fig)


class Capture:
    def __init__(self, scene, frames_dir, cams=("agentview", "robot0_eye_in_hand")):
        self.scene, self.dir, self.cams = scene, frames_dir, cams
        os.makedirs(frames_dir, exist_ok=True)
        self.n_ctrl = 0; self.n_frames = 0; self.phases = []
    def hook(self):
        self.n_ctrl += 1
        if self.n_ctrl % EVERY == 0:
            self.snap()
    def snap(self):
        for cam in self.cams:
            Image.fromarray(np.asarray(self.scene.render(cam, SIZE), np.uint8)).save(os.path.join(self.dir, f"{cam}_{self.n_frames:05d}.png"))
        self.n_frames += 1
    def hold(self, seconds, label):
        start = self.n_frames
        for _ in range(int(round(seconds * FPS))):
            self.snap()
        self.phases.append({"label": label, "frames": [start, self.n_frames]})
    def phase(self, label, fn):
        start = self.n_frames; t0 = time.time(); r = fn(); self.phases.append({"label": label, "frames": [start, self.n_frames], "wall_s": time.time() - t0}); return r


def planning_state(scene, cfg, canonical, planning_poses):
    ests = {}
    for name, p in planning_poses.items():
        e = ObjectEstimate(name=name, view="agentview"); e.center = np.array([p["xy"][0], p["xy"][1], 0.0]); e.yaw = p["yaw"]; e.failed = False
        ests[name] = e
    st, info = estimate_to_state(scene.world_state(), ests, canonical, fallback=None, box_like=cfg.box_like)
    return st


def main():
    ep = episode()
    if os.path.exists(OUT):
        raise SystemExit(f"refusing to overwrite {OUT}")
    os.makedirs(OUT)
    cfg = SCENES["scene1"]; load_specs(cfg); scene = Scene(config=cfg)
    kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
    prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=60))
    canonical = {n: o.canonical_quat for n, o in scene.objects.items()}
    lays = load(f"{ROOT}/outputs/pilot/transfer_v2/layouts.json")
    l = [x for x in lays if x.layout_id == LAYOUT][0]
    poses, robot_q, rng = perturb_layout(l, K, scene.home_q, cfg)
    chk = scene.set_layout(poses, robot_q=robot_q); assert chk.ok, chk.message
    truth0 = {n: [float(v) for v in p[0]] for n, p in scene.world_state().poses.items() if n in cfg.movable}
    # stills: raw home views and the perception result
    for cam in ("agentview", "robot0_eye_in_hand"):
        Image.fromarray(np.asarray(scene.render(cam, 1024), np.uint8)).save(f"{OUT}/home_{cam}.png")
    perception_figure(scene, ep, f"{OUT}/perception_home.png")
    # the video: hold (home perception) -> hold (the question) -> clear the blocker -> hold (re-perceive) -> grasp and place -> hold
    cap = Capture(scene, f"{OUT}/frames"); scene.frame_hook = cap.hook
    cap.hold(HOLD["home"], "home perception"); cap.hold(HOLD["ask"], "question to the task giver (no motion)")
    pp = ep["planner"]["planning_poses"]
    st = planning_state(scene, cfg, canonical, pp)
    rec_h = cap.phase("handler: clear_nearest_blocker (tomato_sauce_1 -> P)", lambda: prim.execute("tomato_sauce_1", P_REGION, f"{ep['call_id']}-h", rng, plan_state=st))
    cap.hold(HOLD["reperceive"], "re-perceive (no motion)")
    st2 = planning_state(scene, cfg, canonical, pp)           # the agent kept the neighbour's old belief pose after the move (belief_final)
    rec_a = cap.phase("act: cream_cheese_1 -> basket", lambda: prim.execute("cream_cheese_1", G_BASKET, ep["call_id"], rng, plan_state=st2))
    cap.hold(HOLD["end"], "verdict (no motion)")
    scene.frame_hook = None
    truth1 = {n: [float(v) for v in p[0]] for n, p in scene.world_state().poses.items() if n in cfg.movable}
    summary = {"layout_id": LAYOUT, "k": K, "call_id": ep["call_id"], "size": SIZE, "every": EVERY, "fps": FPS, "phases": cap.phases, "n_frames": cap.n_frames,
               "truth_before": truth0, "truth_after": truth1,
               "handler": {"success": rec_h.success, "failure_stage": rec_h.failure_stage, "stages": [{"name": s["name"], "ok": s["ok"]} for s in rec_h.stages], "steps": rec_h.control_steps, "cand_idx": rec_h.candidate_idx},
               "act": {"success": rec_a.success, "failure_stage": rec_a.failure_stage, "stages": [{"name": s["name"], "ok": s["ok"]} for s in rec_a.stages], "steps": rec_a.control_steps, "cand_idx": rec_a.candidate_idx},
               "recorded_runs": [{"skill": r["skill"], "call_id": r["call_id"], "phases": [{"name": p["name"], "ok": p["ok"], "steps": (p.get("signals") or {}).get("steps")} for p in r["phases"]]} for r in ep["runs"]]}
    json.dump(summary, open(f"{OUT}/replay_summary.json", "w"), indent=1)
    for cam, name in (("agentview", "process_agentview.mp4"), ("robot0_eye_in_hand", "process_wrist.mp4")):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{OUT}/frames/{cam}_%05d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", f"{OUT}/{name}"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{OUT}/frames/agentview_%05d.png", "-framerate", str(FPS), "-i", f"{OUT}/frames/robot0_eye_in_hand_%05d.png",
                    "-filter_complex", "hstack=inputs=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", f"{OUT}/process_two_cameras.mp4"], check=True)
    print(json.dumps({k: summary[k] for k in ("phases", "n_frames", "handler", "act", "truth_after")}, indent=1))
    scene.close()


if __name__ == "__main__":
    main()
