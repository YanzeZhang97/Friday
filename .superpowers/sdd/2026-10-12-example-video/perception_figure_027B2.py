"""The perception-result still for the talk example (state standard-2026-027B k=2, agent v1.2 scene 1 Full): a grid of the two home views x the
three prompts, each cell showing that prompt's recorded candidates (SAM3 mask -> 3D box from depth) and which candidate each camera's Molmo
point voted for; dashed = excluded by the environment memory. CPU rendering (osmesa), no server, the run's files read only.
Run:  pilot/run.sh python <this file>   -> outputs/pilot/example_027B2_video/perception_grid.png (whole frames) and perception_grid_zoom.png (cropped)"""
import os, json
os.environ["MUJOCO_GL"] = "osmesa"; os.environ["PYOPENGL_PLATFORM"] = "osmesa"; os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from cap_pilot import bootstrap  # noqa: F401
from cap_pilot.scene import Scene
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.harness import perturb_layout
from cap_pilot.bench.video import project_world
from cap_pilot.perception import intrinsics, OPENCV_FROM_MUJOCO
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
RUN = f"{ROOT}/outputs/pilot/agent12_scene1_Full"
OUT = f"{ROOT}/outputs/pilot/example_027B2_video"
LAYOUT, K = "standard-2026-027B", 2
W, H = 1600, 1024        # the agent's hi-res capture (perception.capture 800x512 at scale 2), the resolution of its marked images
CAMS = ("agentview", "robot0_eye_in_hand")
CAM_LABEL = {"agentview": "home camera", "robot0_eye_in_hand": "wrist camera (home pose)"}
PROMPTS = ("cream cheese box", "alphabet soup", "tomato sauce")
COLORS = {"cream cheese box": "#ff8c1a", "alphabet soup": "#3b8bff", "tomato sauce": "#2ecc71"}
EDGES = [(0, 1), (0, 2), (1, 3), (2, 3), (4, 5), (4, 6), (5, 7), (6, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def obb_corners(center, extent, yaw):
    c = np.asarray(center, float); e = np.asarray(extent, float) / 2.0
    R = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1.0]])
    pts = np.array([[sx * e[0], sy * e[1], sz * e[2]] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    return (R @ pts.T).T + c


def render_geom(scene, cam):
    import mujoco
    cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
    rgb = np.ascontiguousarray(scene.sim.render(camera_name=cam, width=W, height=H)[::-1])
    Kc = intrinsics(float(scene.model.cam_fovy[cid]), W, H); R_cv = scene.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO
    return rgb, (Kc, R_cv, scene.data.cam_xpos[cid].copy())


def main():
    ep = next(json.loads(l) for l in open(f"{RUN}/store/episodes.jsonl") if '"standard-2026-027B"' in l and json.loads(l)["k"] == K)
    objs = ep["belief_home"]["objects"]; step = ep["belief_home"]["step"]
    os.makedirs(OUT, exist_ok=True)
    cfg = SCENES["scene1"]; load_specs(cfg); scene = Scene(config=cfg)
    l = [x for x in load(f"{ROOT}/outputs/pilot/transfer_v2/layouts.json") if x.layout_id == LAYOUT][0]
    poses, robot_q, _ = perturb_layout(l, K, scene.home_q, cfg); assert scene.set_layout(poses, robot_q=robot_q).ok
    imgs, geom, crops = {}, {}, {}
    for cam in CAMS:
        imgs[cam], geom[cam] = render_geom(scene, cam)
        allc = []
        for ob in objs.values():
            for c in ob["candidates"]:
                uv, ok = project_world(obb_corners(c["center"], c["extent"], c.get("yaw") or 0.0), *geom[cam]); allc.append(uv[ok])
        allc = np.concatenate(allc); allc = allc[(allc[:, 0] > -200) & (allc[:, 0] < W + 200) & (allc[:, 1] > -200) & (allc[:, 1] < H + 200)]
        x0, y0 = np.clip(allc.min(0) - 100, 0, [W, H]); x1, y1 = np.clip(allc.max(0) + 100, 0, [W, H])
        crops[cam] = (float(x0), float(x1), float(y0), float(y1))
    for zoom in (False, True):
        draw(zoom, imgs, geom, crops, objs, step, f"{OUT}/perception_grid{'_zoom' if zoom else ''}.png")
    scene.close()


def draw(zoom, imgs, geom, crops, objs, step, path):
    fig, axes = plt.subplots(2, 3, figsize=((20, 12) if zoom else (27, 13)), dpi=100)
    for r, cam in enumerate(CAMS):
        x0, x1, y0, y1 = crops[cam] if zoom else (0, W, 0, H)
        for col, prompt in enumerate(PROMPTS):
            ax = axes[r, col]; ax.imshow(imgs[cam]); ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_xticks([]); ax.set_yticks([])
            ob = next(o for o in objs.values() if o["prompt"] == prompt); colr = COLORS[prompt]
            voted = ob["votes"].get(f"{step}:{cam}"); excl = set(ob.get("excluded") or []) | set(ob.get("refuted") or [])
            notes = []
            for c in ob["candidates"]:
                k = c["id"].split("#")[-1]
                uv, ok = project_world(obb_corners(c["center"], c["extent"], c.get("yaw") or 0.0), *geom[cam])
                if not ok.all():
                    continue
                lw = 3.2 if c["id"] == voted else 1.3; ls = "--" if c["id"] in excl else "-"
                for a, b in EDGES:
                    ax.plot([uv[a, 0], uv[b, 0]], [uv[a, 1], uv[b, 1]], color=colr, lw=lw, ls=ls, alpha=0.95, solid_capstyle="round")
                top = uv[[1, 3, 5, 7]].mean(0)
                ax.text(top[0], top[1] - 14, f"#{k}", fontsize=(13 if zoom else 15), color="white", fontweight="bold", ha="center", va="bottom",
                        bbox=dict(fc=colr, ec="none", alpha=0.9, pad=2.5))
                if x0 <= top[0] <= x1 and y0 <= top[1] <= y1:
                    pass
                else:
                    notes.append(f"#{k} outside this crop")
            vote_txt = f"Molmo vote in this view: #{voted.split('#')[-1]}" if voted else "no vote from this view"
            ex_txt = ("; memory excludes " + ", ".join("#" + e.split("#")[-1] for e in sorted(excl))) if excl else ""
            ax.set_title(f'"{prompt}" — {CAM_LABEL[cam]}, {W}x{H}\n{vote_txt}{ex_txt}', fontsize=(12 if zoom else 14), loc="left", color="#222222")
            for s in ax.spines.values():
                s.set_edgecolor(colr); s.set_linewidth(2)
    status = "; ".join(f'"{o["prompt"]}": {o["status"]}' for o in objs.values())
    fig.suptitle("Perception result at the home pose, as the agent recorded it. Every SAM3 mask becomes a 3D box from depth; a Molmo point picks the box a camera votes for.\n"
                 "Thick box = that camera's vote.  Dashed box = a candidate the environment memory rules out (name binding or distinction fact).\n"
                 "Status after voting: " + status + ".  Contested = the two cameras disagree, so the agent decides what to do next.",
                 fontsize=(12.5 if zoom else 15), x=0.01, ha="left")
    fig.subplots_adjust(left=0.01, right=0.99, top=(0.88 if zoom else 0.87), bottom=0.01, wspace=0.03, hspace=(0.14 if zoom else 0.16))
    fig.savefig(path); plt.close(fig); print("saved", path)


if __name__ == "__main__":
    main()
