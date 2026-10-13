"""Home-view grounding figure for the talk (user's request 2026-10-12): how the task's references are associated with candidate objects by SAM3
(text-prompted instances) and Molmo2 ("Point at <reference>"), one vote per camera, for the example state standard-2026-027B k=2.
One row per reference: the home camera, the wrist camera (home pose), and the association's outcome (votes, memory's exclusions, status).

Two data sources, same drawing:
  recorded (default): the run's own records. The run stored neither SAM3's masks nor Molmo's points (perception cache off, the home grounding record
      is not written), so an instance is stood in by the silhouette of the recorded 3D candidate projected into the re-rendered view, and the camera's
      point is drawn at the centre of the candidate it voted for (the real point lay inside that mask). Votes, exclusions, statuses are recorded.
  --live <dir>: the output of ground_home_live_027B2.py (real SAM3 masks and Molmo points on the same two views, run after the benchmark).
CPU rendering (osmesa). Run:  pilot/run.sh python <this file> [--live <dir>]  -> outputs/pilot/example_027B2_video/grounding_home[_live].png"""
import os, sys, json
os.environ["MUJOCO_GL"] = "osmesa"; os.environ["PYOPENGL_PLATFORM"] = "osmesa"; os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from cap_pilot import bootstrap  # noqa: F401
from cap_pilot.scene import Scene
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.harness import perturb_layout
from cap_pilot.perception import intrinsics, OPENCV_FROM_MUJOCO
from cap_pilot.bench.video import project_world
import mujoco
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.colors import to_rgb
from scipy.spatial import ConvexHull
from PIL import Image

ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
RUN = f"{ROOT}/outputs/pilot/agent12_scene1_Full"
OUT = f"{ROOT}/outputs/pilot/example_027B2_video"
LAYOUT, K = "standard-2026-027B", 2
W, H = 1600, 1024
CAMS = ("agentview", "robot0_eye_in_hand")
CAM_LABEL = {"agentview": "home camera", "robot0_eye_in_hand": "wrist camera (home pose)"}
PROMPTS = ("cream cheese box", "alphabet soup", "tomato sauce")
COLORS = {"cream cheese box": "#ff8c1a", "alphabet soup": "#3b8bff", "tomato sauce": "#2ecc71"}
WIT = {"agentview": "home camera", "robot0_eye_in_hand": "wrist camera", "exemplar": "appearance memory"}


def obb_corners(center, extent, yaw):
    c = np.asarray(center, float); e = np.asarray(extent, float) / 2.0
    R = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1.0]])
    pts = np.array([[sx * e[0], sy * e[1], sz * e[2]] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    return (R @ pts.T).T + c


def render_state():
    cfg = SCENES["scene1"]; load_specs(cfg); scene = Scene(config=cfg)
    l = [x for x in load(f"{ROOT}/outputs/pilot/transfer_v2/layouts.json") if x.layout_id == LAYOUT][0]
    poses, robot_q, _ = perturb_layout(l, K, scene.home_q, cfg); assert scene.set_layout(poses, robot_q=robot_q).ok
    imgs, geom = {}, {}
    for cam in CAMS:
        cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
        imgs[cam] = np.ascontiguousarray(scene.sim.render(camera_name=cam, width=W, height=H)[::-1])
        geom[cam] = (intrinsics(float(scene.model.cam_fovy[cid]), W, H), scene.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO, scene.data.cam_xpos[cid].copy())
    scene.close()
    return imgs, geom


def recorded_data(ep, geom):
    """(cam, prompt) -> {"instances": [{"id", "poly", "chosen", "excluded"}], "point": (u, v) | None, "point_note": str}; plus the per-prompt outcome."""
    objs = ep["belief_home"]["objects"]; step = ep["belief_home"]["step"]; data, outcome = {}, {}
    for p in PROMPTS:
        ob = next(o for o in objs.values() if o["prompt"] == p)
        excl = set(ob.get("excluded") or []) | set(ob.get("refuted") or [])
        for cam in CAMS:
            voted = ob["votes"].get(f"{step}:{cam}"); inst, point = [], None
            for c in ob["candidates"]:
                uv, ok = project_world(obb_corners(c["center"], c["extent"], c.get("yaw") or 0.0), *geom[cam])
                if not ok.all():
                    continue
                hull = ConvexHull(uv); cu, _ = project_world([c["center"]], *geom[cam])
                inst.append({"id": c["id"], "k": c["id"].split("#")[-1], "poly": uv[hull.vertices], "centre": cu[0], "chosen": c["id"] == voted, "excluded": c["id"] in excl,
                             "born_here": c["camera"] == cam})
                if c["id"] == voted:
                    point = cu[0]
            data[(cam, p)] = {"instances": inst, "point": point, "point_note": "point drawn at the voted candidate (its pixel position was not stored)"}
        votes = {WIT[k.split(":")[-1]]: v.split("#")[-1] for k, v in ob["votes"].items()}
        outcome[p] = {"votes": votes, "excluded": sorted(e.split("#")[-1] for e in excl), "status": ob["status"], "n_candidates": len(ob["candidates"])}
    return data, outcome


def live_data(d, ep):
    """ground_home_live_027B2.py output: masks as PNG files, points in 1600x1024 pixels, chosen instance, SAM3 scores; outcome from the live votes."""
    meta = json.load(open(f"{d}/grounding_live.json")); data, outcome = {}, {}
    for p in PROMPTS:
        for cam in CAMS:
            g = meta["cells"][f"{cam}|{p}"]; inst = []
            for i, r in enumerate(g["instances"]):
                m = np.asarray(Image.open(f"{d}/{r['mask_file']}")) > 0
                inst.append({"id": f"{p}#{i}", "k": str(i), "mask": m, "score": r["score"], "chosen": bool(r["chosen"]), "excluded": False, "born_here": True})
            data[(cam, p)] = {"instances": inst, "point": (None if g["point_hi"] is None else tuple(g["point_hi"])), "point_note": f"Molmo2: {g['raw']!r}; used = {g['used']}"}
        o = dict(meta["outcome"].get(p, {})); votes = dict(o.get("votes", {}))
        for cam in CAMS:                                   # a camera without a Molmo point voted by SAM3's top text score: show that instance, not "None"
            g = meta["cells"][f"{cam}|{p}"]; src = WIT[cam]
            if votes.get(src) in (None, "None") and g.get("instance_index") is not None:
                votes[src] = f"{g['instance_index']} (no Molmo point: top text score)"
        o["votes"] = votes; outcome[p] = o
    return data, outcome


def draw(imgs, data, outcome, path, live):
    fig = plt.figure(figsize=(30, 17), dpi=100)
    gs = fig.add_gridspec(3, 3, width_ratios=[1.0, 1.0, 0.62], left=0.005, right=0.995, top=0.905, bottom=0.005, wspace=0.02, hspace=0.10)
    for r, p in enumerate(PROMPTS):
        colr = COLORS[p]; rgb = np.array(to_rgb(colr))
        for c, cam in enumerate(CAMS):
            ax = fig.add_subplot(gs[r, c]); img = imgs[cam].astype(float) / 255.0; cell = data[(cam, p)]
            over = img.copy()
            for inst in cell["instances"]:
                if "mask" in inst:
                    a = 0.55 if inst["chosen"] else 0.28
                    over[inst["mask"]] = (1 - a) * over[inst["mask"]] + a * rgb
            ax.imshow(over); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.set_xticks([]); ax.set_yticks([])
            for inst in cell["instances"]:
                if "poly" in inst:
                    ax.add_patch(Polygon(inst["poly"], closed=True, fc=colr, ec=colr, alpha=(0.5 if inst["chosen"] else 0.22), lw=(3 if inst["chosen"] else 1.2), ls=("--" if inst["excluded"] else "-")))
                    cu = inst["centre"]
                else:
                    ys, xs = np.nonzero(inst["mask"]); cu = (xs.mean(), ys.mean()) if len(xs) else (0, 0)
                    if inst["chosen"] or inst.get("score", 0) > 0.3:
                        ax.contour(inst["mask"].astype(float), levels=[0.5], colors=[colr], linewidths=(3 if inst["chosen"] else 1.0))
                tag = f"#{inst['k']}" + (f"  score {inst['score']:.2f}" if "score" in inst else "") + ("   <- holds Molmo2's point: this camera's vote" if inst["chosen"] else "") + ("   excluded by memory" if inst["excluded"] else "")
                ax.text(cu[0] + 14, cu[1] - 16, tag, fontsize=12.5, color="white", fontweight="bold", bbox=dict(fc=colr, ec="none", alpha=0.92, pad=2.5))
            if cell["point"] is not None:
                ax.plot(cell["point"][0], cell["point"][1], "o", ms=26, mfc=colr, mec="white", mew=3.5, zorder=6); ax.plot(cell["point"][0], cell["point"][1], "o", ms=7, mfc="black", mec="black", zorder=7)
            ax.set_title(f'"{p}"  —  {CAM_LABEL[cam]}, {W}x{H}', fontsize=15, loc="left", color="#222222")
            for s in ax.spines.values():
                s.set_edgecolor(colr); s.set_linewidth(3)
        ax = fig.add_subplot(gs[r, 2]); ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        o = outcome[p]; lines = [f'"{p}"', ""]
        for src in ("home camera", "wrist camera", "appearance memory"):
            lines.append(f"{src + ':':22s} " + (f"candidate #{o['votes'][src]}" if src in o.get("votes", {}) else "no vote"))
        lines += ["", f"memory excludes:       " + (", ".join("#" + e for e in o["excluded"]) if o.get("excluded") else "nothing"), f"candidates:            {o.get('n_candidates', '?')}", "",
                  f"status:                {o.get('status', '?').upper()}"]
        ax.text(0.03, 0.97, "\n".join(lines), fontsize=17, family="monospace", va="top", color="#111111", bbox=dict(fc="#f4f4f4", ec=colr, lw=3, pad=12))
        note = {"contested": "the cameras disagree: the agent must verify, look again, or ask",
                "confirmed": "the leader has two independent supporters and no rival",
                "unverified": "one supporter only", "absent": "no candidate"}.get(o.get("status", ""), "")
        ax.text(0.03, 0.30, note, fontsize=14, va="top", color="#333333", wrap=True)
    src = ("real SAM3 masks and Molmo2 points on the same two views, re-run after the chain" if live else
           "the run's records; a mask is stood in by the recorded 3D candidate's silhouette, a point is drawn at the candidate it voted for")
    fig.suptitle("Home-view grounding: associating each reference of the task with candidate objects.\n"
                 "Per camera: SAM3 segments the text (filled = instance), Molmo2 answers \"Point at <reference>\" (dot); the highest-scored instance holding the point is that camera's vote.\n"
                 "Then the extent checks, the environment memory's bindings, an appearance witness and the status rule combine the two cameras.\n"
                 f"State standard-2026-027B k=2, agent v1.2 scene 1 Full.  Source: {src}.", fontsize=15, x=0.005, ha="left")
    fig.savefig(path); plt.close(fig); print("saved", path)


def main():
    live = sys.argv[sys.argv.index("--live") + 1] if "--live" in sys.argv else None
    ep = next(json.loads(l) for l in open(f"{RUN}/store/episodes.jsonl") if '"standard-2026-027B"' in l and json.loads(l)["k"] == K)
    imgs, geom = render_state()
    data, outcome = live_data(live, ep) if live else recorded_data(ep, geom)
    draw(imgs, data, outcome, f"{OUT}/grounding_home{'_live' if live else ''}.png", bool(live))


if __name__ == "__main__":
    main()
