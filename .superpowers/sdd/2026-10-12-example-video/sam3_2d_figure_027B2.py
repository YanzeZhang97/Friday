"""The 2D-stage grounding figure in the style of the earlier "错法" figures (user's request 2026-10-12): for the example state standard-2026-027B k=2,
one panel per reference and camera with the true object outlines and SAM3's answer to the text prompt (its top-scored instance filled, the others
faint), optionally Molmo2's point and the instance holding it, and a top-down map of where the robot would believe each named object is versus
where it truly is. Two phases, so the labels can be changed without touching the servers again:
  --collect [--no-server] [--molmo]   renders the two home views (800x512, CPU), the truth masks (simulator segmentation, evaluation-only), and asks
                                      SAM3 (and, with --molmo, Molmo2) for each reference; --no-server writes the truth and frames only.
  --draw [--lang zh|en] [--crop] [--out DIR]   draws sam3_2d_<lang>.png (into outputs/pilot/example_027B2_video unless --out) from the collected data:
                                      the whole 800x512 frames (default since 2026-10-13, the user's "normal resolution"), or --crop for the earlier zoom.
  --panels [--lang zh|en] [--scale N] the same figure as single images for the user's own slide layout (request 2026-10-13): one PNG per camera x
                                      reference (whole frame, N x 800x512, default N=2) with the in-image labels and again without any text
                                      (*_plain.png), the two top-down maps, the raw frames, and captions.md with every title the grid figure has,
                                      into outputs/pilot/example_027B2_video/panels/sam3_2d_<lang>/.
Servers = GPU use: --collect without --no-server only after telling the user, never while a chain uses the servers."""
import os, sys, json, time, shutil
os.environ["MUJOCO_GL"] = "osmesa"; os.environ["PYOPENGL_PLATFORM"] = "osmesa"; os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from cap_pilot import bootstrap  # noqa: F401
from cap_pilot.scene import Scene, quat_wxyz_to_rot
from cap_pilot.scenecfg import SCENES
from cap_pilot.layouts import load, load_specs
from cap_pilot.harness import perturb_layout
from cap_pilot.perception import capture, truth_mask, body_geoms, Sam3Client, PerceptionUnavailable
from PIL import Image

ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
OUT = f"{ROOT}/outputs/pilot/example_027B2_video"
DATA = f"{OUT}/sam3_2d"
LAYOUT, K = "standard-2026-027B", 2
W, H = 800, 512
CAMS = ("agentview", "robot0_eye_in_hand")
SHORT = {"agentview": "home", "robot0_eye_in_hand": "wrist"}                                                          # file-name stems for the single panels
OBJECTS = {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}   # object -> the task's reference (prompt)
BY_PROMPT = {v: k for k, v in OBJECTS.items()}
EXTRA = ["ketchup_1"]                                                                                                 # on the table, not referenced
COLORS = {"cream cheese box": "#ff8c1a", "alphabet soup": "#3b8bff", "tomato sauce": "#2ecc71"}
TRUTH_COLORS = {"cream_cheese_1": "#ff8c1a", "alphabet_soup_1": "#3b8bff", "tomato_sauce_1": "#2ecc71", "ketchup_1": "#c0392b"}
NAMES = {"zh": {"cream_cheese_1": "奶酪盒", "alphabet_soup_1": "字母汤罐", "tomato_sauce_1": "番茄酱罐", "ketchup_1": "番茄酱瓶"},
         "en": {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet-soup can", "tomato_sauce_1": "tomato-sauce can", "ketchup_1": "ketchup bottle"}}
LABELS = {
    "zh": {"truth": "真的{name}", "cam": {"agentview": "家位相机", "robot0_eye_in_hand": "腕部相机"},
           "panel": "问 SAM3 “{prompt}” → 最高得分 {score:.2f}，色块是它的回答\n（{verdict}，位置差 {err:.0f} mm）", "panel_none": "问 SAM3 “{prompt}” → 没有回答",
           "right": "对了", "wrong": "认错了", "molmo": "Molmo2 指的点", "molmo_pick": "含住 Molmo2 点的实例", "other": "其他实例（淡色）",
           "map": "俯视地图：按 SAM3 最高分实例估计\n机器人以为的位置（虚线、×）对真实位置（实线、+）", "truth_pos": "真实位置（实线轮廓）", "belief_pos": "机器人以为的位置（虚线轮廓）",
           "cam_here": "{cam}在这边", "cam_above": "{cam}在正上方", "title": "2D 阶段：三个指称各问一次 SAM3。{summary}", "wrong_summary": "“{prompt}”被认到了{truth}上", "all_right": "三个都认对了"},
    "en": {"truth": "true {name}", "cam": {"agentview": "home camera", "robot0_eye_in_hand": "wrist camera"},
           "panel": "SAM3, \"{prompt}\" → top score {score:.2f}; the fill is its answer\n({verdict}, centre off by {err:.0f} mm)", "panel_none": "SAM3, \"{prompt}\" → no answer",
           "right": "right", "wrong": "wrong object", "molmo": "Molmo2's point", "molmo_pick": "instance holding Molmo2's point", "other": "other instances (faint)",
           "map": "top-down map from SAM3's top instance\nbelieved position (dashed, ×) versus true position (solid, +)",
           "truth_pos": "true position (solid outline)", "belief_pos": "believed position (dashed outline)",
           "cam_here": "{cam} is this way", "cam_above": "{cam} is straight above", "title": "The 2D stage: SAM3 asked once per reference. {summary}", "wrong_summary": "\"{prompt}\" landed on the {truth}", "all_right": "all three right"},
}


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def slug(prompt: str) -> str:
    return prompt.replace(" ", "-")


def collect(no_server: bool, with_molmo: bool):
    if os.path.exists(f"{DATA}/data.json") and not no_server:
        raise SystemExit(f"refusing to overwrite {DATA}")
    os.makedirs(DATA, exist_ok=True)
    cfg = SCENES["scene1"]; load_specs(cfg); scene = Scene(config=cfg)
    l = [x for x in load(f"{ROOT}/outputs/pilot/transfer_v2/layouts.json") if x.layout_id == LAYOUT][0]
    poses, robot_q, _ = perturb_layout(l, K, scene.home_q, cfg); assert scene.set_layout(poses, robot_q=robot_q).ok
    d = {"layout_id": LAYOUT, "k": K, "W": W, "H": H, "time": time.strftime("%F %T"), "truth": {}, "cams": {}, "server": not no_server, "molmo": with_molmo}
    for n in list(OBJECTS) + EXTRA:
        p, q = scene.object_pose(n); info = scene.objects[n]
        d["truth"][n] = {"xy": [float(p[0]), float(p[1])], "yaw": float(quat_wxyz_to_rot(q).as_euler("zyx")[0]), "half_xy": [float(v) for v in info.half_xy], "round": n != "cream_cheese_1"}
    sam3 = molmo = None
    if not no_server:
        sam3 = Sam3Client(arg("--sam3-url", "http://127.0.0.1:8114"))
        if not sam3.alive():
            raise PerceptionUnavailable("SAM3 not reachable")
        if with_molmo:
            from cap_pilot.grounding import MolmoClient, MOLMO_URL
            molmo = MolmoClient(arg("--molmo-url", MOLMO_URL))
            if not molmo.alive():
                raise PerceptionUnavailable("Molmo not reachable")
    for cam in CAMS:
        fr = capture(scene, cam, W, H, seg=True)
        Image.fromarray(fr.rgb).save(f"{DATA}/frame_{cam}.png"); np.save(f"{DATA}/depth_{cam}.npy", fr.depth)
        cell = {"K": fr.K.tolist(), "R_cv": fr.R_cv.tolist(), "t": fr.t.tolist(), "truth_masks": {}, "prompts": {}}
        for n in list(OBJECTS) + EXTRA:
            m = truth_mask(fr.seg, body_geoms(scene, n)); fn = f"truth_{cam}_{n}.png"; Image.fromarray((m * 255).astype(np.uint8)).save(f"{DATA}/{fn}")
            cell["truth_masks"][n] = fn
        pts = fr.points_world()
        for n, prompt in OBJECTS.items():
            rec = {"instances": [], "point": None, "raw": None}
            if sam3 is not None:
                res = sorted(sam3.segment(fr.rgb, prompt, cam=cam), key=lambda r: float(r["score"]), reverse=True)
                for i, r in enumerate(res[:8]):
                    m = np.asarray(r["mask"], bool); fn = f"sam3_{cam}_{n}_{i}.png"; Image.fromarray((m * 255).astype(np.uint8)).save(f"{DATA}/{fn}")
                    c = pts[m.ravel()][:, :2]; cxy = [float(v) for v in np.median(c, 0)] if len(c) else None
                    rec["instances"].append({"rank": i, "score": float(r["score"]), "label": r.get("label"), "box": r.get("box"), "mask_file": fn, "px": int(m.sum()), "centre_xy": cxy})
                if molmo is not None:
                    hi = capture(scene, cam, 2 * W, 2 * H, seg=False); ans = molmo.point(hi.rgb, prompt)
                    rec["raw"] = ans.raw; rec["point"] = None if ans.xy is None else [float(ans.xy[0]) / 2, float(ans.xy[1]) / 2]
                print(f"{cam:18s} {prompt:18s} instances={len(res)} top={res[0]['score'] if res else None} point={rec['point']}", flush=True)
            cell["prompts"][prompt] = rec
        d["cams"][cam] = cell
    json.dump(d, open(f"{DATA}/data.json", "w"), indent=1); print("collected", DATA)
    scene.close()


# ------------------------------------------------------------------------------------------------------------ drawing (shared by the grid and the single panels)
def mpl(lang: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    if lang == "zh":
        for f in ("Noto Sans CJK SC", "Noto Sans CJK JP", "WenQuanYi Zen Hei", "SimHei", "Source Han Sans SC"):
            if any(f == x.name for x in font_manager.fontManager.ttflist):
                plt.rcParams["font.family"] = f; break
        plt.rcParams["axes.unicode_minus"] = False
    return plt


def load_view(d, cam):
    """The saved frame (float RGB) and the truth masks of one camera."""
    img = np.asarray(Image.open(f"{DATA}/frame_{cam}.png")).astype(float) / 255.0
    tm = {n: np.asarray(Image.open(f"{DATA}/{fn}")) > 0 for n, fn in d["cams"][cam]["truth_masks"].items()}
    return img, tm


def overlay(ax, d, cam, prompt, img, tm, L, N, sf=1.0, text=True, label_fs=9.5):
    """One (camera, reference) panel on `ax`: the frame with SAM3's answer filled (the instance holding Molmo2's point when there is one, else the
    top-scored instance), the next three instances dotted, the true outlines (named when `text`), and Molmo2's point. `sf` scales text and line
    sizes with the panel's size on paper. Returns None when SAM3 gave nothing usable, else dict(shown, right, err, hit): the shown instance, whether
    it lies on the referenced object, its centre error in mm and the object it does lie on."""
    from matplotlib.colors import to_rgb
    rec = d["cams"][cam]["prompts"][prompt]; col = COLORS[prompt]; over = img.copy()
    inst = rec["instances"]; top = inst[0] if inst else None
    pick = next((i for i in inst if rec["point"] is not None and (np.asarray(Image.open(f"{DATA}/{i['mask_file']}")) > 0)[int(rec["point"][1]), int(rec["point"][0])]), None)
    shown = pick or top
    if shown is not None:
        m = np.asarray(Image.open(f"{DATA}/{shown['mask_file']}")) > 0; a = 0.55; over[m] = (1 - a) * over[m] + a * np.array(to_rgb(col))
    ax.imshow(over); ax.set_xticks([]); ax.set_yticks([])
    for i in inst[1:4]:
        mi = np.asarray(Image.open(f"{DATA}/{i['mask_file']}")) > 0
        ax.contour(mi.astype(float), levels=[0.5], colors=[col], linewidths=0.8 * sf, alpha=0.5, linestyles="dotted")
    for n, m in tm.items():
        if not m.any():
            continue
        ax.contour(m.astype(float), levels=[0.5], colors=[TRUTH_COLORS[n]], linewidths=1.8 * sf)
        if text:
            yy, xx = np.nonzero(m); ax.text(xx.mean(), yy.min() - 6, L["truth"].format(name=N[n]), fontsize=label_fs * sf, color=TRUTH_COLORS[n], ha="center", va="bottom", fontweight="bold",
                                           bbox=dict(fc="white", ec="none", alpha=0.75, pad=1.5 * sf))
    if rec["point"] is not None:
        ax.plot(rec["point"][0], rec["point"][1], "o", ms=16 * sf, mfc=col, mec="white", mew=2.5 * sf, zorder=6); ax.plot(rec["point"][0], rec["point"][1], "o", ms=4 * sf, mfc="black", mec="black", zorder=7)
    if shown is None or shown["centre_xy"] is None:
        return None
    n_true = BY_PROMPT[prompt]; t = d["truth"][n_true]["xy"]; err = 1000 * float(np.hypot(shown["centre_xy"][0] - t[0], shown["centre_xy"][1] - t[1]))
    m = np.asarray(Image.open(f"{DATA}/{shown['mask_file']}")) > 0
    hit = max(tm, key=lambda n: (m & tm[n]).sum()); right = hit == n_true and (m & tm[hit]).sum() > 0.3 * m.sum()
    return {"shown": shown, "right": right, "err": err, "hit": hit}


def panel_title(L, prompt, info):
    if info is None:
        return L["panel_none"].format(prompt=prompt)
    return L["panel"].format(prompt=prompt, score=info["shown"]["score"], verdict=(L["right"] if info["right"] else L["wrong"]), err=info["err"])


def map_panel(ax, d, cam, beliefs_cam, L, N):
    """The top-down map for one camera: true footprints (solid, +) and where that camera's shown instance puts each referenced object (dashed, x)."""
    from matplotlib.patches import Circle, Rectangle
    ax.set_aspect("equal")
    for n, t in d["truth"].items():
        x, y = 1000 * t["xy"][0], 1000 * t["xy"][1]; hx, hy = 1000 * t["half_xy"][0], 1000 * t["half_xy"][1]; colr = TRUTH_COLORS[n]
        if t["round"]:
            ax.add_patch(Circle((x, y), (hx + hy) / 2, fc=colr, ec=colr, alpha=0.25, lw=1.6)); ax.add_patch(Circle((x, y), (hx + hy) / 2, fill=False, ec=colr, lw=1.6))
        else:
            yaw = np.degrees(t["yaw"]); ax.add_patch(Rectangle((x - hx, y - hy), 2 * hx, 2 * hy, angle=yaw, rotation_point="center", fc=colr, ec=colr, alpha=0.25, lw=1.6))
            ax.add_patch(Rectangle((x - hx, y - hy), 2 * hx, 2 * hy, angle=yaw, rotation_point="center", fill=False, ec=colr, lw=1.6))
        ax.plot(x, y, "+", color="green", ms=13, mew=2.2); ax.text(x, y + max(hx, hy) + 8, L["truth"].format(name=N[n]), fontsize=10.5, color=colr, ha="center", va="bottom")
    for prompt, (bxy, right) in beliefs_cam.items():
        n = BY_PROMPT[prompt]; t = d["truth"][n]; x, y = 1000 * bxy[0], 1000 * bxy[1]; hx, hy = 1000 * t["half_xy"][0], 1000 * t["half_xy"][1]; colr = COLORS[prompt]
        if t["round"]:
            ax.add_patch(Circle((x, y), (hx + hy) / 2, fill=False, ec=colr, lw=2.0, ls="--"))
        else:
            ax.add_patch(Rectangle((x - hx, y - hy), 2 * hx, 2 * hy, angle=np.degrees(t["yaw"]), rotation_point="center", fill=False, ec=colr, lw=2.0, ls="--"))
        ax.plot(x, y, "x", color="black", ms=11, mew=2.2)
    ax.plot([], [], "+", color="green", ms=11, mew=2, label=L["truth_pos"]); ax.plot([], [], "x", color="black", ms=10, mew=2, label=L["belief_pos"]); ax.legend(loc="upper left", fontsize=10)
    pts = [1000 * np.array(v["xy"]) for v in d["truth"].values()] + [1000 * np.array(b[0]) for b in beliefs_cam.values()]
    pts = np.array(pts); lo, hi = pts.min(0) - 90, pts.max(0) + 90; c0 = (lo + hi) / 2; half = max(hi - lo) / 2
    ax.set_xlim(c0[0] - half, c0[0] + half); ax.set_ylim(c0[1] - half, c0[1] + half)
    tt = 1000 * np.array(d["cams"][cam]["t"])[:2]; v = tt - c0
    if np.linalg.norm(v) < 120:                                         # the wrist camera at the home pose looks straight down on the table
        ax.text(c0[0], c0[1] + 0.9 * half, L["cam_above"].format(cam=L["cam"][cam]), fontsize=10.5, color="gray", ha="center", va="center", bbox=dict(fc="white", ec="none", alpha=0.8, pad=1.5))
    else:
        v = v / np.linalg.norm(v); tip = c0 + 0.93 * half * v; tail = c0 + 0.78 * half * v
        ax.annotate("", xy=tip, xytext=tail, arrowprops=dict(arrowstyle="->", color="gray", lw=2.2))
        ax.text(*(c0 + 0.72 * half * v), L["cam_here"].format(cam=L["cam"][cam]), fontsize=10.5, color="gray", ha="center", va="center", bbox=dict(fc="white", ec="none", alpha=0.8, pad=1.5))
    ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)"); ax.grid(alpha=0.25)


def draw(lang: str, out_dir: str = OUT):
    plt = mpl(lang); L, N = LABELS[lang], NAMES[lang]
    d = json.load(open(f"{DATA}/data.json")); prompts = list(OBJECTS.values())
    ncol = len(prompts); crop = "--crop" in sys.argv; row_h = 5.4 if crop else 7.4 * H / W + 0.6; map_h = 6.6      # an image row holds a W x H frame plus its title
    fig = plt.figure(figsize=(7.4 * ncol, row_h * len(CAMS) + map_h), dpi=100)
    gs = fig.add_gridspec(len(CAMS) + 1, ncol, height_ratios=[row_h] * len(CAMS) + [map_h], left=0.02, right=0.98, top=0.94, bottom=0.04, wspace=0.05, hspace=0.16)
    wrong_notes, beliefs = [], {cam: {} for cam in CAMS}
    for r, cam in enumerate(CAMS):
        img, tm = load_view(d, cam)
        if crop:                                                      # --crop: the earlier zoom on the table objects
            ys, xs = np.nonzero(np.any([m for m in tm.values()], 0)); x0, x1 = max(0, xs.min() - 60), min(W, xs.max() + 60); y0, y1 = max(0, ys.min() - 50), min(H, ys.max() + 50)
        else:                                                         # default (user's request 2026-10-13): the whole frame at the agent's capture size, as the camera sees it
            x0, x1, y0, y1 = 0, W, 0, H
        for c, prompt in enumerate(prompts):
            ax = fig.add_subplot(gs[r, c])
            info = overlay(ax, d, cam, prompt, img, tm, L, N, label_fs=(11 if crop else 9.5))
            ax.set_xlim(x0, x1); ax.set_ylim(y1, y0)
            if info is not None:
                beliefs[cam][prompt] = (info["shown"]["centre_xy"], info["right"])
                if not info["right"]:
                    wrong_notes.append(L["wrong_summary"].format(prompt=prompt, truth=N[info["hit"]]))
            ax.set_title(panel_title(L, prompt, info), fontsize=11.5, loc="left")
            ax.text(x0 + 8, y1 - 8, L["cam"][cam], fontsize=11, color="white", va="bottom", bbox=dict(fc="#333333", ec="none", alpha=0.8, pad=3))
    # the map: one per camera
    for c, cam in enumerate(CAMS):
        ax = fig.add_subplot(gs[len(CAMS), c]); map_panel(ax, d, cam, beliefs[cam], L, N)
        ax.set_title(f"{L['cam'][cam]}: " + L["map"], fontsize=10.5, loc="left")
    if ncol > len(CAMS):
        ax = fig.add_subplot(gs[len(CAMS), len(CAMS):]); ax.axis("off")
        lines = [L["molmo"] + ": ●", L["molmo_pick"] + " = " + ("filled" if lang == "en" else "填色"), L["other"]] if d.get("molmo") else [L["other"]]
        ax.text(0.02, 0.95, "\n".join(lines), fontsize=12, va="top")
    summary = ("；" if lang == "zh" else "; ").join(dict.fromkeys(wrong_notes)) if wrong_notes else L["all_right"]
    fig.suptitle(L["title"].format(summary=summary), fontsize=15, x=0.02, ha="left")
    os.makedirs(out_dir, exist_ok=True); path = f"{out_dir}/sam3_2d_{lang}.png"; fig.savefig(path); plt.close(fig); print("saved", path)


def panels(lang: str, scale: int = 2):
    """Every cell of the grid figure as its own image, for the user's own layout (request 2026-10-13): whole frames at scale x 800x512, with the
    in-image labels and as *_plain.png without any text; the two maps; the raw frames; captions.md with the titles the grid figure puts over each cell."""
    plt = mpl(lang); L, N = LABELS[lang], NAMES[lang]
    d = json.load(open(f"{DATA}/data.json")); prompts = list(OBJECTS.values())
    out = f"{OUT}/panels/sam3_2d_{lang}"; os.makedirs(out, exist_ok=True)
    sf = (W / 100) / 7.4                 # the grid gives a panel 7.4 in of paper; a single panel gets W/100 in, so text and lines keep their size relative to the frame
    rows, beliefs, wrong_notes = [], {cam: {} for cam in CAMS}, []
    for cam in CAMS:
        img, tm = load_view(d, cam); shutil.copyfile(f"{DATA}/frame_{cam}.png", f"{out}/frame_{SHORT[cam]}.png")
        for prompt in prompts:
            info = None
            for text in (True, False):
                fig = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
                info = overlay(ax, d, cam, prompt, img, tm, L, N, sf=sf, text=text)
                ax.set_xlim(-0.5, W - 0.5); ax.set_ylim(H - 0.5, -0.5)                   # the whole frame, pixel for pixel
                if text:
                    ax.text(8, H - 8, L["cam"][cam], fontsize=11 * sf, color="white", va="bottom", bbox=dict(fc="#333333", ec="none", alpha=0.8, pad=3 * sf))
                fn = f"{SHORT[cam]}_{slug(prompt)}{'' if text else '_plain'}.png"; fig.savefig(f"{out}/{fn}", dpi=100 * scale); plt.close(fig)
            if info is not None:
                beliefs[cam][prompt] = (info["shown"]["centre_xy"], info["right"])
                if not info["right"]:
                    wrong_notes.append(L["wrong_summary"].format(prompt=prompt, truth=N[info["hit"]]))
            rows.append((f"{SHORT[cam]}_{slug(prompt)}.png", L["cam"][cam], f'"{prompt}"', panel_title(L, prompt, info).replace("\n", " ")))
    for cam in CAMS:
        fig = plt.figure(figsize=(6.6, 6.6), dpi=100); ax = fig.add_axes([0.13, 0.09, 0.84, 0.88]); map_panel(ax, d, cam, beliefs[cam], L, N)
        fn = f"map_{SHORT[cam]}.png"; fig.savefig(f"{out}/{fn}", dpi=100 * scale); plt.close(fig)
        rows.append((fn, L["cam"][cam], "all three", (f"{L['cam'][cam]}: " + L["map"]).replace("\n", "; ")))
    summary = ("；" if lang == "zh" else "; ").join(dict.fromkeys(wrong_notes)) if wrong_notes else L["all_right"]
    legend = [L["molmo"] + ": ●", L["molmo_pick"] + " = " + ("filled" if lang == "en" else "填色"), L["other"]] if d.get("molmo") else [L["other"]]
    md = [f"# 2D stage, state {LAYOUT} k={K}: the grid figure sam3_2d_{lang}.png as single images", "",
          f"Frames: the agent's {W}x{H} capture (SAM3 saw this size; Molmo2 saw the 2x frame and its point is scaled back), exported at {W * scale}x{H * scale} so the overlays stay crisp. "
          "Solid outlines are the true objects (simulator truth, evaluation only, never shown to the agent). The filled instance is SAM3's answer: the instance holding Molmo2's point when there is one, else its top-scored instance.", "",
          "Figure title: " + L["title"].format(summary=summary), "", "Legend: " + "; ".join(legend), "",
          "| file | camera | reference | caption (the panel's title in the grid figure) |", "|---|---|---|---|"]
    md += [f"| `{fn}` | {cam} | {ref} | {cap} |" for fn, cam, ref, cap in rows]
    md += ["", "Variants: `*_plain.png` = the same panel without any in-image text (fill, outlines and point only), for labels typed in the slide; "
           f"`frame_home.png`, `frame_wrist.png` = the raw {W}x{H} frames; `sam3_2d_{lang}.png` one level up = the assembled grid."]
    open(f"{out}/captions.md", "w").write("\n".join(md) + "\n"); print("saved", out, len(rows), "panels")


if __name__ == "__main__":
    if "--collect" in sys.argv:
        collect("--no-server" in sys.argv, "--molmo" in sys.argv)
    if "--draw" in sys.argv:
        draw(arg("--lang", "zh"), arg("--out", OUT))
    if "--panels" in sys.argv:
        panels(arg("--lang", "zh"), int(arg("--scale", 2)))
