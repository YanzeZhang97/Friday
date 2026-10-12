"""An extra, third-person view of the whole setup for the talk (user's request 2026-10-12): the arm, the table and the objects of the example
state (standard-2026-027B k=2) rendered from a free camera, with the two home cameras marked by a symbol and their field of view drawn as a
frustum to the table plane. The home camera 'agentview' is a virtual camera of the scene (no body), so the symbol stands in for it.
CPU rendering (osmesa), no server. Outputs: outputs/pilot/example_027B2_video/setup_view.png (marked) and setup_view_clean.png (bare render).
Run:  pilot/run.sh python <this file> [azimuth elevation distance]"""
import os, sys
os.environ["MUJOCO_GL"] = "osmesa"; os.environ["PYOPENGL_PLATFORM"] = "osmesa"; os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from cap_pilot import bootstrap  # noqa: F401
from cap_pilot.scene import Scene
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.harness import perturb_layout
from cap_pilot.perception import intrinsics, OPENCV_FROM_MUJOCO
import mujoco
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle
from PIL import Image

ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
OUT = f"{ROOT}/outputs/pilot/example_027B2_video"
LAYOUT, K = "standard-2026-027B", 2
W, H = 1600, 1000
CAMS = {"agentview": ("home camera (virtual, no body)", "#ffb000"), "robot0_eye_in_hand": ("wrist camera", "#00d1ff")}
CAP_W, CAP_H = 800, 512          # the agent's capture size: the frusta are drawn for this aspect


def free_view(scene, lookat, azimuth, elevation, distance):
    scene.model.vis.global_.offwidth = max(int(scene.model.vis.global_.offwidth), W)      # the model's offscreen buffer is 640 wide; this process's copy only
    scene.model.vis.global_.offheight = max(int(scene.model.vis.global_.offheight), H)
    r = mujoco.Renderer(scene.model, height=H, width=W)
    cam = mujoco.MjvCamera(); cam.type = mujoco.mjtCamera.mjCAMERA_FREE
    cam.lookat[:] = lookat; cam.azimuth = azimuth; cam.elevation = elevation; cam.distance = distance
    opt = mujoco.MjvOption(); opt.geomgroup[0] = 0                       # visual geoms only, as the scene's own renders: group 0 holds the collision shapes
    r.update_scene(scene.data, camera=cam, scene_option=opt); rgb = r.render().copy()
    c0, c1 = r.scene.camera[0], r.scene.camera[1]
    pos = (np.array(c0.pos) + np.array(c1.pos)) / 2.0; f = np.array(c0.forward, float); u = np.array(c0.up, float)
    f /= np.linalg.norm(f); u = u - f * (u @ f); u /= np.linalg.norm(u); rt = np.cross(f, u)
    Kf = intrinsics(float(scene.model.vis.global_.fovy), W, H)

    def proj(p):
        d = np.asarray(p, float) - pos; x, y, z = d @ rt, -(d @ u), d @ f
        return np.array([Kf[0, 0] * x / z + Kf[0, 2], Kf[1, 1] * y / z + Kf[1, 2]]), z > 0
    r.close()
    return rgb, proj


def frustum(scene, cam, depth_max=1.1):
    """The camera position and the four corner points of its 800x512 view, cut at the table plane or at depth_max along the ray."""
    cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
    pos = scene.data.cam_xpos[cid].copy(); R_cv = scene.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO
    Kc = intrinsics(float(scene.model.cam_fovy[cid]), CAP_W, CAP_H); Kinv = np.linalg.inv(Kc)
    corners = []
    for (uu, vv) in ((0, 0), (CAP_W, 0), (CAP_W, CAP_H), (0, CAP_H)):
        d = R_cv @ (Kinv @ np.array([uu, vv, 1.0])); d /= np.linalg.norm(d)
        t = (scene.table_top - pos[2]) / d[2] if d[2] < -1e-6 else np.inf
        corners.append(pos + min(t, depth_max) * d)
    axis = R_cv @ np.array([0, 0, 1.0]); t = (scene.table_top - pos[2]) / axis[2] if axis[2] < -1e-6 else depth_max
    return pos, corners, pos + min(t, depth_max) * axis


def main():
    az, el, dist = (float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) >= 4 else (135.0, -22.0, 2.3)
    cfg = SCENES["scene1"]; load_specs(cfg); scene = Scene(config=cfg)
    l = [x for x in load(f"{ROOT}/outputs/pilot/transfer_v2/layouts.json") if x.layout_id == LAYOUT][0]
    poses, robot_q, _ = perturb_layout(l, K, scene.home_q, cfg); assert scene.set_layout(poses, robot_q=robot_q).ok
    base = np.asarray(scene.base_pos, float); home_cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, "agentview")
    home_pos = scene.data.cam_xpos[home_cid].copy()
    lookat = (base + home_pos) / 2.0; lookat[2] = scene.table_top + 0.15
    print("base", base.round(3), "home camera", home_pos.round(3), "lookat", lookat.round(3), "view az/el/dist", az, el, dist)
    rgb, proj = free_view(scene, lookat, az, el, dist)
    Image.fromarray(rgb).save(f"{OUT}/setup_view_clean.png")
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.imshow(rgb); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    for cam, (label, col) in CAMS.items():
        pos, corners, hit = frustum(scene, cam)
        p0, ok0 = proj(pos)
        pc = [proj(c)[0] for c in corners]
        for c in pc:
            ax.plot([p0[0], c[0]], [p0[1], c[1]], color=col, lw=1.6, alpha=0.9)
        poly = np.array(pc + [pc[0]]); ax.plot(poly[:, 0], poly[:, 1], color=col, lw=2.2, alpha=0.95)
        ax.fill(poly[:, 0], poly[:, 1], color=col, alpha=0.10)
        # the camera symbol: a body with a lens, drawn in the image plane at the camera's position
        s = 26 if cam == "agentview" else 16
        ax.add_patch(FancyBboxPatch((p0[0] - s, p0[1] - s * 0.6), 2 * s, 1.2 * s, boxstyle="round,pad=2", fc=col, ec="black", lw=1.5, zorder=5))
        ax.add_patch(Circle((p0[0], p0[1]), s * 0.42, fc="white", ec="black", lw=1.5, zorder=6)); ax.add_patch(Circle((p0[0], p0[1]), s * 0.2, fc="black", zorder=7))
        ax.text(p0[0] + s + 12, p0[1] - s * 0.6, label, fontsize=15, color="white", fontweight="bold", va="bottom", bbox=dict(fc=col, ec="none", alpha=0.95, pad=4), zorder=8)
        print(f"{cam}: pos {pos.round(3)} axis hits table at {hit.round(3)}")
    pb, _ = proj(base + np.array([0, 0, 0.05]))
    ax.text(pb[0], pb[1] + 40, "Franka Panda, home pose", fontsize=14, color="white", ha="center", bbox=dict(fc="#444444", ec="none", alpha=0.85, pad=4))
    fig.savefig(f"{OUT}/setup_view.png"); plt.close(fig); print("saved", f"{OUT}/setup_view.png")
    scene.close()


if __name__ == "__main__":
    main()
