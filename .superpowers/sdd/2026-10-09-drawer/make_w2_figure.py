"""Figure for the user (2026-10-09 evening): why W2 misreads the wide-open middle drawer. Renders the three W2 cameras with the
middle drawer open 16.0 cm (failure) and 15.0 cm (fine), overlays the registration-slab points, shows the per-camera histograms, a
cross-section schematic and the K0 data. EGL rendering only (PILOT_GPU=1); nothing is written to outputs/.
Usage: PILOT_GPU=1 pilot/run.sh python <this> <out.png> <k0_middle_states.jsonl>"""
import os, sys, json, glob, numpy as np
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle, FancyArrowPatch
from cap_pilot.layouts import load_specs
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B
from cap_pilot.kitchen.scene_kitchen import KitchenScene
from cap_pilot.kitchen.judges import VisualOpening, mode_offset
from cap_pilot.perception import capture

out, k0_path = sys.argv[1], sys.argv[2]
FP = font_manager.FontProperties(fname=glob.glob("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")[0])
FPB = font_manager.FontProperties(fname=glob.glob("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")[0])
cfg = KITCHEN_B; load_specs(cfg)
s = KitchenScene(config=cfg); cab = s.cabinet; lv = "middle"; dr = cab.drawers[lv]
parked = {n: (float(x), float(y), 0.0) for n, (x, y) in zip(cfg.graspable, cfg.parking)}
vis = VisualOpening(s, cfg.cameras)
outward = -cab.axis; face0 = cab.face_pos(lv, 0.0)
lo0, hi0 = dr.panel_aabb0
across = np.cross(outward, np.array([0.0, 0.0, 1.0])); across /= np.linalg.norm(across)
cx = float(((lo0 + hi0) / 2) @ across); half_x = float((hi0 - lo0) @ np.abs(across) / 2)
z_lo, z_hi = float(lo0[2]), float(hi0[2])
CAMS = ("robot0_eye_in_hand", "sideview", "agentview")
CN = {"robot0_eye_in_hand": "腕部相机（手在家位置，从上方斜看）", "sideview": "侧视相机（水平看面板）", "agentview": "agentview 相机（前方高处）"}


def slab(cam, W=800, H=512):
    fr = capture(s, cam, W, H, seg=False); pts = fr.points_world()
    ok = np.isfinite(pts).all(1) & (fr.depth.reshape(-1) > 0.05) & (fr.depth.reshape(-1) < 4.0)
    sv_all = (pts - face0) @ outward; av = pts @ across
    m = ok & (np.abs(av - cx) < half_x - vis.x_margin) & (pts[:, 2] > z_lo + vis.z_margin) & (pts[:, 2] < z_hi - vis.z_margin) & (sv_all > vis.s_lo) & (sv_all < vis.s_hi)
    sv = sv_all[m]; idx = np.flatnonzero(m); rows, cols = np.divmod(idx, W)
    s_face, n_mode = mode_offset(sv, vis.s_lo, vis.s_hi, vis.bin_m)
    return fr.rgb, sv, rows, cols, s_face, n_mode


def set_q(q):
    chk = s.set_state(dict(parked), drawer_q={"top": 0.0, "middle": q, "bottom": 0.0}, robot_q=s.home_q)
    assert chk.ok, chk.message
    return s.drawer_q(lv)


def overlay(ax, rgb, sv, rows, cols, opening, title):
    ax.imshow(rgb); ax.set_xticks([]); ax.set_yticks([])
    near_panel = np.abs(sv - opening) < 0.012; wall = sv < 0.0; other = ~near_panel & ~wall
    ax.scatter(cols[other], rows[other], s=0.6, c="gold", alpha=0.25, linewidths=0)
    ax.scatter(cols[near_panel], rows[near_panel], s=1.2, c="lime", alpha=0.7, linewidths=0)
    ax.scatter(cols[wall], rows[wall], s=1.2, c="red", alpha=0.8, linewidths=0)
    ax.set_title(title, fontproperties=FPB, fontsize=12)
    ax.text(0.01, 0.02, f"绿 = 面板前表面（{int(near_panel.sum())} 点）   红 = 抽屉盒内侧后壁（{int(wall.sum())} 点）   黄 = 窗口里的其它点", transform=ax.transAxes, fontproperties=FP, fontsize=9, color="white", bbox=dict(facecolor="black", alpha=0.55, pad=3))


fig = plt.figure(figsize=(19, 16))
gs = fig.add_gridspec(3, 3, height_ratios=[1.2, 0.75, 1.05], hspace=0.32, wspace=0.12)
# ---- row 1 + 2: wide open (the failure)
q_wide = set_q(-0.160); opening = -q_wide
wall_s = []
for j, cam in enumerate(CAMS):
    rgb, sv, rows, cols, s_face, n_mode = slab(cam)
    qhat = None if s_face is None else -s_face
    bad = qhat is None or abs(qhat - q_wide) > 0.05
    overlay(fig.add_subplot(gs[0, j]), rgb, sv, rows, cols, opening, f"{CN[cam]}\nW2 读数 {qhat:+.3f} m，真值 {q_wide:+.3f} m → {'读成“关着”（错）' if bad else '对'}")
    if bad and s_face is not None: wall_s.append(s_face)
    ax = fig.add_subplot(gs[1, j])
    ax.hist(sv * 100, bins=np.arange(-1.2, 20.01, 0.2), color="0.6")
    ax.axvline(opening * 100, color="lime", lw=2.5, label="面板真实位置")
    ax.axvline(s_face * 100, color="red" if bad else "green", ls="--", lw=2, label="众数 = W2 读到的位置")
    ax.axvline(vis.s_lo * 100, color="k", ls=":", lw=1.5, label="窗口内界 −1.2 cm")
    ax.set_xlabel("深度点离“关着时的面板面”的距离 s（cm，朝外为正）", fontproperties=FP, fontsize=10)
    ax.set_ylabel("点数", fontproperties=FP); ax.legend(prop=FP, fontsize=9, loc="upper center")
    ax.set_title(f"{CN[cam].split('（')[0]}的直方图：众数有 {n_mode} 点，落在 s = {s_face*100:+.1f} cm", fontproperties=FP, fontsize=11)
wall_mean = float(np.mean(wall_s)) if wall_s else -0.008
depth_tray = opening - wall_mean
# ---- row 3 left: cross-section schematic
ax = fig.add_subplot(gs[2, 0]); ax.set_aspect("equal"); ax.axis("off")
ax.set_xlim(-0.34, 0.40); ax.set_ylim(-0.08, 0.42)
ax.add_patch(Rectangle((-0.33, -0.05), 0.32, 0.30, facecolor="#d9c3a3", edgecolor="k"))                 # cabinet body (side view)
ax.text(-0.31, 0.27, "柜体（侧视剖面）", fontproperties=FP, fontsize=10)
ax.add_patch(Rectangle((vis.s_lo, 0.0), vis.s_hi - vis.s_lo, 0.075, facecolor="yellow", alpha=0.25, edgecolor="orange", ls="--")) # slab window
ax.text(0.0, 0.105, "W2 的配准窗口：s 从 −1.2 cm 到 +20 cm（黄色区），面板高度带", fontproperties=FP, fontsize=9, color="darkorange")
ax.add_patch(Rectangle((wall_mean, 0.0), depth_tray - 0.02, 0.006, facecolor="#8b5a2b"))                  # tray floor
ax.add_patch(Rectangle((wall_mean, 0.0), 0.012, 0.062, facecolor="red", edgecolor="k"))                   # back wall
ax.add_patch(Rectangle((opening - 0.02, -0.005), 0.02, 0.080, facecolor="lime", edgecolor="k"))           # panel
ax.add_patch(Rectangle((opening, 0.030), 0.024, 0.016, facecolor="0.3"))                                   # bar
ax.annotate("", xy=(opening, -0.03), xytext=(0.0, -0.03), arrowprops=dict(arrowstyle="<->", color="k"))
ax.text(opening / 2, -0.055, f"开度 {opening*100:.1f} cm", fontproperties=FP, fontsize=10, ha="center")
ax.text(wall_mean - 0.015, 0.16, f"后壁 s = {wall_mean*100:+.1f} cm\n（盒深 ≈ {depth_tray*100:.1f} cm）\n刚好在窗口内界 −1.2 cm 之内", fontproperties=FP, fontsize=9, color="red", ha="right")
ax.text(opening + 0.035, 0.03, "面板前表面\ns = 开度", fontproperties=FP, fontsize=9, color="green")
cam_p = (0.20, 0.36)
ax.plot(*cam_p, marker="s", color="k", ms=9); ax.text(cam_p[0] + 0.02, cam_p[1], "高处相机", fontproperties=FP, fontsize=10)
ax.add_patch(FancyArrowPatch(cam_p, (opening - 0.005, 0.075), arrowstyle="-|>", color="green", mutation_scale=12, lw=1.2))
ax.add_patch(FancyArrowPatch(cam_p, (wall_mean + 0.012, 0.04), arrowstyle="-|>", color="red", mutation_scale=12, lw=1.2))
ax.set_title("为什么会错：抽屉拉得够开时，盒子的后壁进入了窗口；\n高处相机越过面板看进盒子，后壁上的点比面板前表面的点多", fontproperties=FPB, fontsize=11)
# ---- row 3 middle: 15.0 cm opening, wrist camera is fine
q_ok = set_q(-0.150)
rgb, sv, rows, cols, s_face, n_mode = slab("robot0_eye_in_hand")
overlay(fig.add_subplot(gs[2, 1]), rgb, sv, rows, cols, -q_ok, f"同一腕部相机，开度 {-q_ok*100:.1f} cm：后壁在 s = {(-q_ok - depth_tray)*100:+.1f} cm，\n窗口内界之外 → 众数回到面板，读数 {-s_face:+.3f}（真值 {q_ok:+.3f}），对")
# ---- row 3 right: K0 data
ax = fig.add_subplot(gs[2, 2])
rows_k0 = [json.loads(l) for l in open(k0_path)]
col = {"robot0_eye_in_hand": "tab:blue", "sideview": "tab:green", "agentview": "tab:purple"}
data = {c: [] for c in CAMS}; med = []
for r in rows_k0:
    if r.get("invalid"): continue
    for key, tk in (("w2_before", "q_before"), ("w2_after", "q_after")):
        q = r["record"]["eval"][tk]
        if q >= -0.10: continue
        for c in CAMS:
            pc = r[key]["per_cam"].get(c)
            if pc and pc["q_hat"] is not None: data[c].append((-q * 100, abs(pc["q_hat"] - q) * 100))
        med.append((-q * 100, abs(r[key]["q_hat"] - q) * 100))
for c in CAMS:
    d = np.array(data[c]); ax.scatter(d[:, 0], d[:, 1], s=14, c=col[c], alpha=0.7, label=CN[c].split("（")[0])
m = np.array(med); ax.scatter(m[:, 0], m[:, 1], s=40, facecolors="none", edgecolors="k", label="三台相机的中位数（W2 读数）")
ax.axvline(15.5, color="red", ls="--"); ax.text(15.55, 8, "15.5 cm", color="red", fontproperties=FP)
ax.set_xlabel("抽屉真实开度（cm）", fontproperties=FP); ax.set_ylabel("W2 读数与真值之差（cm）", fontproperties=FP)
ax.set_title(f"K0 中层所有“抽屉开着”的读数（{len(med)} 次）：\n开度 ≥ 15.56 cm 全错 16.6 cm，≤ 15.52 cm 全对", fontproperties=FPB, fontsize=11)
ax.legend(prop=FP, fontsize=9, loc="center left"); ax.grid(alpha=0.3)
fig.suptitle("第一项检查（K0 中层）没过的主因：W2 深度配准在抽屉拉开超过 15.5 cm 时锁到了抽屉盒的后壁", fontproperties=FPB, fontsize=16, y=0.995)
fig.savefig(out, dpi=105, bbox_inches="tight")
print("saved", out, "q_wide", q_wide, "wall_s", wall_s, "tray depth", depth_tray)
