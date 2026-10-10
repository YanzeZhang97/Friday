"""Explainer figure for the user (2026-10-09): why the top drawer passes over every object (no sweep side effect), what "landing on the
hidden object" looks like, where the hand's own side effects would come from, and why the middle handle cannot be pinched.
Renders the kitchen scene (CPU planning, EGL rendering on GPU 0) and composes six panels with Chinese captions.
Usage: PILOT_GPU=0 pilot/run.sh python ../.superpowers/sdd/2026-10-09-drawer/make_explainer_figure.py <out.png>"""
import os, sys, glob, numpy as np
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "0"))
import mujoco
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle
from cap_pilot.layouts import load_specs
from cap_pilot.kinematics import Kin
from cap_pilot.collision import CheckContext
from cap_pilot.planner import Planner
from cap_pilot.primitive import PrimitiveParams
from cap_pilot.scene import WorldState
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B
from cap_pilot.kitchen.scene_kitchen import KitchenScene
from cap_pilot.kitchen.world import ArticulatedWorld
from cap_pilot.kitchen.drawer import DrawerPrimitive, DrawerParams, drawer_dest, hand_quat_facing
from cap_pilot.observe import VirtualCamera, look_at, rot_to_quat

out = sys.argv[1]
fonts = glob.glob("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc") or glob.glob("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc")
FP = font_manager.FontProperties(fname=fonts[0]) if fonts else None
cfg = KITCHEN_B; load_specs(cfg)
s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(), DrawerParams()); cab = s.cabinet
UP = np.array([0.0, 0.0, 1.0])
parked = {n: (float(x), float(y), 0.0) for n, (x, y) in zip(cfg.graspable, cfg.parking)}


def shot(pos, target, W=900, H=640, fovy=42.0):
    with VirtualCamera(s, cam="sideview", fovy=fovy) as vc:
        fr = vc.capture(np.asarray(pos, float), rot_to_quat(look_at(pos, target, UP)), W=W, H=H)
    return fr.rgb


def set_robot(q):
    s.data.qpos[s.jadr] = np.asarray(q, float); s.data.qpos[s.finger_adr] = [0.04, -0.04]
    mujoco.mj_forward(s.model, s.data)


panels = {}
# ---- B: the open top drawer passes over the tallest objects
poses = dict(parked); poses.update({"ketchup_1": (0.00, -0.12, 0.0), "milk_1": (-0.09, -0.10, 0.0), "alphabet_soup_1": (0.09, -0.08, 0.0)})
assert s.set_state(poses, drawer_q={"top": -0.15, "middle": 0.0, "bottom": 0.0}).ok
panels["B"] = shot((0.72, -0.06, 0.985), (-0.02, -0.10, 1.02), fovy=34.0)
# ---- C / D: hidden object in the open drawer, then the blind drop of the butter onto it
poses = dict(parked); poses.update({"cream_cheese_1": (float(cab.region_center("top", -0.15)[0]), float(cab.region_center("top", -0.15)[1]), 0.0), "butter_1": (-0.25, 0.05, 0.0)})
assert s.set_state(poses, drawer_q={"top": -0.15, "middle": 0.0, "bottom": 0.0}, z_surface={"cream_cheese_1": cab.drawers["top"].floor_top_z}).ok
cam_c = ((0.32, 0.34, 1.52), (float(cab.region_center("top", -0.15)[0]), float(cab.region_center("top", -0.15)[1]), 1.07))
panels["C"] = shot(*cam_c)
w.set_joints(s.drawer_state())
st = s.world_state(); pp = dict(st.poses)
info = s.objects["cream_cheese_1"]; far = cfg.parking[-1]
pp["cream_cheese_1"] = (np.array([far[0], far[1], info.rest_z]), info.canonical_quat.copy())   # the planner does not know about the hidden object
rec = prim.execute("butter_1", drawer_dest("top"), "fig-place", np.random.default_rng(0), plan_state=WorldState(pp, st.robot_q.copy()))
zb = s.object_pose("butter_1")[0][2]; zc = s.object_pose("cream_cheese_1")[0][2]
panels["D"] = shot(*cam_c)
d_info = f"黄油中心 z {zb:.3f}，奶油奶酪 z {zc:.3f}，抽屉底 {cab.drawers['top'].floor_top_z:.3f}；执行器判定 {'成功' if rec.success else '失败：' + str(rec.failure_stage)}"
print(d_info)
# ---- E: the hand at the top handle with bottles beside the corridor (known geometry: the plan avoids them)
poses = dict(parked); poses.update({"ketchup_1": (-0.19, -0.05, 0.0), "milk_1": (0.19, -0.03, 0.0), "tomato_sauce_1": (-0.21, 0.08, 0.0)})
assert s.set_state(poses, drawer_q={"top": 0.0, "middle": 0.0, "bottom": 0.0}).ok
w.set_joints(s.drawer_state())
plan = prim.plan_open("top", 0.0, -0.15, s.home_q, 1, s.world_state().poses)
assert plan is not None, prim._last_fail.detail
set_robot(plan.approach[-1])
panels["E"] = shot((0.55, 0.50, 1.50), (0.0, -0.17, 1.05))
# ---- F: the middle handle: the lower finger meets the bottom bar on the approach
assert s.set_state(dict(parked), drawer_q={"top": 0.0, "middle": 0.0, "bottom": 0.0}).ok
w.set_joints(s.drawer_state())
a, c = prim.approach_axes(0.0); hq = hand_quat_facing(a, c)
bar = cab.bar_pos("middle", 0.0); pre = bar - a * 0.06
r = None
for init in [None] + k.SEEDS:
    t = k.ik_tcp(pre, hq, init=init)
    if t.ok: r = t; break
q = r.q; n = 13; q_col = None
for i in range(1, n):
    t = k.ik_tcp(pre + (bar - pre) * i / (n - 1), hq, prev=q)
    w.grasped_level = "middle"; free = w.check(t.q, CheckContext(poses=s.world_state().poses)).free; w.grasped_level = None
    q = t.q
    if not free:
        q_col = t.q; break
set_robot(q_col if q_col is not None else q)
panels["F"] = shot((0.60, -0.02, 0.98), (0.0, -0.19, 1.00), fovy=30.0)
s.close()

# ---- A: schematic cross-section (side view, metres)
fig = plt.figure(figsize=(24, 14.5), dpi=110)
gs = fig.add_gridspec(2, 3, hspace=0.30, wspace=0.05, left=0.03, right=0.99, top=0.92, bottom=0.03)
axA = fig.add_subplot(gs[0, 0])
table = 0.90
axA.add_patch(Rectangle((-0.75, table - 0.05), 1.5, 0.05, color="#c9a66b"))
# cabinet body (profile along y): y from -0.42 to -0.22, z 0.905..1.128
axA.add_patch(Rectangle((-0.42, 0.905), 0.20, 0.223, facecolor="#8b5a2b", edgecolor="k"))
# open top drawer: y from -0.22 to -0.07 (the panel), z 1.056..1.127
axA.add_patch(Rectangle((-0.40, 1.056), 0.33, 0.071, facecolor="#d9b68c", edgecolor="k", lw=1.5))
axA.add_patch(Rectangle((-0.075, 1.054), 0.006, 0.075, facecolor="#6b4423", edgecolor="k"))        # front panel
axA.add_patch(Rectangle((-0.055, 1.081), 0.016, 0.016, facecolor="#444", edgecolor="k"))         # handle bar
for name, y, h, wd, col in (("番茄酱瓶 0.146", -0.15, 0.1456, 0.037, "#b33"), ("牛奶盒 0.131", -0.03, 0.1312, 0.053, "#eee"), ("罐头 0.076", 0.09, 0.0762, 0.062, "#999"), ("奶酪盒 0.018", 0.20, 0.0179, 0.081, "#ff6")):
    axA.add_patch(Rectangle((y - wd / 2, table), wd, h, facecolor=col, edgecolor="k"))
    axA.text(y, table - 0.012, name, ha="center", va="top", fontsize=9, fontproperties=FP)
axA.axhline(1.056, color="b", ls="--", lw=1); axA.text(0.33, 1.058, "抽屉底面 1.056", color="b", fontsize=10, fontproperties=FP, va="bottom", ha="right")
axA.axhline(1.046, color="r", ls=":", lw=1); axA.text(0.33, 1.030, "最高物体顶 1.046（间隙 1 cm）", color="r", fontsize=10, fontproperties=FP, va="top", ha="right")
axA.annotate("", xy=(-0.07, 1.09), xytext=(-0.25, 1.09), arrowprops=dict(arrowstyle="->", lw=2, color="k")); axA.text(-0.16, 1.10, "拉开 0.15 m", ha="center", fontsize=10, fontproperties=FP)
axA.text(-0.32, 0.93, "柜体", fontsize=10, fontproperties=FP, color="w")
axA.set_xlim(-0.45, 0.35); axA.set_ylim(0.84, 1.17); axA.set_aspect("equal"); axA.set_xlabel("y（抽屉拉出方向 →），米", fontproperties=FP); axA.set_ylabel("z，米", fontproperties=FP)
axA.set_title("A  侧视剖面：顶层抽屉从所有物体头顶滑过，碰不到任何暂放物", fontproperties=FP, fontsize=13)
titles = {"B": "B  模拟器侧视：抽屉拉开 0.15 m，番茄酱 / 牛奶 / 罐头就在它正下方，\n没有接触——抽屉底面比最高的瓶子还高 1 cm",
          "C": "C  隐藏内容：抽屉里事先放了一块奶油奶酪\n（关着时看不见，规划器不知道它在）",
          "D": f"D  盲放结果：黄油落在奶油奶酪上面，比抽屉底高 {100*(zb - 0.0089 - cab.drawers['top'].floor_top_z):.1f} cm\n→ 按预声明的\"贴底静止\"判据算失败（东西其实进了抽屉）",
          "E": "E  手在顶层把手处，瓶子在走廊两侧：已知几何下规划器避开它们；\n位置有误差时可能蹭到——这是厨房里剩下的副作用来源",
          "F": "F  中层把手为什么抓不到：手指厚 2.6 cm、把手上下相距 7 cm，\n竖直夹持时下面那根手指碰到底层把手"}
for key, pos in (("B", gs[0, 1]), ("C", gs[0, 2]), ("D", gs[1, 0]), ("E", gs[1, 1]), ("F", gs[1, 2])):
    ax = fig.add_subplot(pos); ax.imshow(panels[key]); ax.set_axis_off(); ax.set_title(titles[key], fontproperties=FP, fontsize=11.5)
fig.suptitle("厨房抽屉探针包：两件事的图解（2026-10-09，LIBERO 木柜 + 顶层抽屉，已知几何）", fontproperties=FP, fontsize=16)
fig.savefig(out, dpi=110)
print("saved", out)
