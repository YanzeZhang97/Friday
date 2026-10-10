"""Videos for the user (2026-10-09 evening): the middle drawer's approach corridor and why the frozen chain's preparation rule fails.
Replays recorded E-V1 middle states (same layouts, seeds and code) with frame capture; one clip with the proposed rule. EGL on GPU 1.
Usage: PILOT_GPU=1 pilot/run.sh python <this> <outdir>"""
import os, sys, json, dataclasses, numpy as np
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import mujoco
import imageio.v2 as imageio
from PIL import Image, ImageDraw, ImageFont
from cap_pilot.layouts import load_specs
from cap_pilot.kinematics import Kin
from cap_pilot.planner import Planner
from cap_pilot.primitive import PrimitiveParams, Dest, stable_seed
from cap_pilot.scene import WorldState
from cap_pilot.kitchen.scenecfg_kitchen import KITCHEN_B
from cap_pilot.kitchen.scene_kitchen import KitchenScene
from cap_pilot.kitchen.world import ArticulatedWorld
from cap_pilot.kitchen.drawer import DrawerPrimitive, DrawerParams
from cap_pilot.kitchen import layouts_kitchen as LK
from cap_pilot.observe import look_at, rot_to_quat
from cap_pilot.perception import intrinsics, OPENCV_FROM_MUJOCO

REPO = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
FONT = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 24)
FONT_S = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 19)
W, H, FPS = 800, 512, 20
UP = np.array([0.0, 0.0, 1.0])
cfg = KITCHEN_B; load_specs(cfg)
s = KitchenScene(config=cfg); k = Kin(s.base_pos); w = ArticulatedWorld(s, k); pl = Planner(k, w)
prim = DrawerPrimitive(s, k, w, pl, PrimitiveParams(contact_close_steps=0), DrawerParams())
cab = s.cabinet; far = cfg.parking[-1]; Q_TARGET = -0.15
ZONES = {lv: LK.zones_from_scene(s, lv) for lv in ("top", "middle")}
lays = {l.layout_id: l for l in LK.load(f"{REPO}/outputs/pilot/drawer_ev1_middle/layouts.json")}
rows = {}
for line in open(f"{REPO}/outputs/pilot/drawer_ev1_middle/states.jsonl"):
    r = json.loads(line); rows[r["state_id"]] = r
cid = mujoco.mj_name2id(s.model, mujoco.mjtObj.mjOBJ_CAMERA, "sideview")
CAM = {}


def set_cam(pos, target, fovy=46.0):
    s.model.cam_pos[cid] = np.asarray(pos, float); s.model.cam_quat[cid] = rot_to_quat(look_at(np.asarray(pos, float), np.asarray(target, float), UP)); s.model.cam_fovy[cid] = fovy
    mujoco.mj_forward(s.model, s.data)
    CAM["K"] = intrinsics(fovy, W, H); CAM["R"] = s.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO; CAM["t"] = s.data.cam_xpos[cid].copy()


def project(pw):
    pc = CAM["R"].T @ (np.asarray(pw, float) - CAM["t"]); uv = CAM["K"] @ pc
    return (float(uv[0] / uv[2]), float(uv[1] / uv[2]))


def plan_poses(hidden):
    st = s.world_state(); poses = dict(st.poses)
    if hidden is not None:
        info = s.objects[hidden]; poses[hidden] = (np.array([far[0], far[1], info.rest_z]), info.canonical_quat.copy())
    return WorldState(poses, st.robot_q.copy())


def corridor_objects(ps, lv, hidden):
    z = ZONES[lv]
    return sorted([(n, float(np.hypot(p[0][0] - cab.pos[0], p[0][1] - cab.face_pos(lv, 0.0)[1]))) for n, p in ps.poses.items() if n != hidden and z.in_corridor(LK.footprint(n, (p[0][0], p[0][1], 0.0)))], key=lambda t: t[1])


REC = {"on": False, "n": 0, "every": 1, "caption": "", "sub": "", "boxes": (), "frames": []}
_orig_step = s.step


def box_poly(box, z):
    x0, x1, y0, y1 = box
    return [project((x0, y0, z)), project((x1, y0, z)), project((x1, y1, z)), project((x0, y1, z))]


def render_frame():
    rgb = s.sim.render(camera_name="sideview", width=W, height=H)[::-1]
    img = Image.fromarray(np.ascontiguousarray(rgb)); d = ImageDraw.Draw(img, "RGBA")
    for box, color, label in REC["boxes"]:
        poly = box_poly(box, s.table_top + 0.002)
        d.polygon(poly, outline=color + (255,), fill=color + (45,), width=3)
        ys = [p[1] for p in poly]; xs = [p[0] for p in poly]
        d.text((min(xs) + 6, (min(ys) - 24) if label.startswith("暂放区") is False else (max(ys) + 2)), label, font=FONT_S, fill=color + (255,))
    if REC["caption"]:
        d.rectangle([0, 0, W, 44 + (28 if REC["sub"] else 0)], fill=(0, 0, 0, 150))
        d.text((10, 8), REC["caption"], font=FONT, fill=(255, 255, 255, 255))
        if REC["sub"]: d.text((10, 44), REC["sub"], font=FONT_S, fill=(255, 230, 120, 255))
    return np.asarray(img)


def step_hook(delta7, grip_cmd):
    _orig_step(delta7, grip_cmd)
    if REC["on"]:
        if REC["n"] % REC["every"] == 0: REC["frames"].append(render_frame())
        REC["n"] += 1


s.step = step_hook


def hold(seconds, caption=None, sub=None):
    if caption is not None: REC["caption"] = caption
    if sub is not None: REC["sub"] = sub
    fr = render_frame()
    for _ in range(int(seconds * FPS)): REC["frames"].append(fr)


def write(name):
    path = os.path.join(OUT, name)
    imageio.mimwrite(path, REC["frames"], fps=FPS, codec="libx264", quality=8, macro_block_size=16)
    Image.fromarray(REC["frames"][0]).save(path.replace(".mp4", "_first.png")); Image.fromarray(REC["frames"][-1]).save(path.replace(".mp4", "_last.png"))
    print("wrote", path, len(REC["frames"]), "frames"); REC["frames"] = []


def load_state(state_id):
    lid, kk = state_id.rsplit("-", 1); kk = int(kk); lay = lays[lid]; lv = lay.level
    poses, robot_q, rng = LK.perturb(lay, kk, s.home_q, cfg)
    z_surface = {lay.hidden: cab.drawers[lv].floor_top_z} if lay.hidden else None
    if lay.hidden:
        region_xy = cab.region_center(lv, 0.0)[:2]
        poses[lay.hidden] = (float(region_xy[0]) + (poses[lay.hidden][0] - lay.poses[lay.hidden][0]), float(region_xy[1]) + (poses[lay.hidden][1] - lay.poses[lay.hidden][1]), poses[lay.hidden][2])
    REC["on"] = False
    chk = s.set_state(poses, drawer_q={l2: 0.0 for l2 in cab.drawers}, robot_q=robot_q, z_surface=z_surface); assert chk.ok, chk.message
    w.set_joints(s.drawer_state())
    return lay, kk, rng, poses


def relocate_corridor_rule(lay, kk, rng, lv, tag="tmpc", zone=None, idx=0):
    """The frozen chain's corridor rule (nearest corridor object, first valid temporary placement) or the same with another zone."""
    ps = plan_poses(lay.hidden); corr = corridor_objects(ps, lv, lay.hidden)
    if not corr: return None, None, corr
    obj = corr[0][0]; z = zone or ZONES[lv]
    cands = LK.temporary_placements(np.random.default_rng(stable_seed(lay.layout_id, kk, tag, obj) + idx), z, obj, {n: (p[0][0], p[0][1], 0.0) for n, p in ps.poses.items()}, 24)
    chosen = next((c for c in cands if prim.rollout(ps, obj, Dest("region", "T", c, 0.02), stable_seed(lay.layout_id, kk, "Rc", obj, c)).all_ok), None)
    if chosen is None: return obj, None, corr
    r = prim.execute(obj, Dest("region", "T", chosen, 0.02), f"{lay.layout_id}-{kk}-reloc-{tag}{idx}", rng, plan_state=ps)
    w.set_joints(s.drawer_state())
    return obj, (chosen, r.success), corr


def try_open(lay, kk, rng, lv):
    ps = plan_poses(lay.hidden); w.set_joints(s.drawer_state())
    r = prim.execute_open(lv, Q_TARGET, f"{lay.layout_id}-{kk}-open", rng, q_planned=s.drawer_q(lv), poses_plan=ps.poses)
    d = r.d(); return r, d["stages"][0]["detail"] if d["stages"] else ""


COR_M = ZONES["middle"].corridor_box; RTMP = ZONES["middle"].r_tmp_box; COR_T = ZONES["top"].corridor_box
R_OUT = (-0.40, -0.20, -0.12, 0.30)
set_cam((0.42, 1.10, 1.78), (-0.20, -0.02, 0.96))
BOX_M = [(COR_M, (255, 80, 80), "手臂到中层把手的过道（规划器的碰撞走廊）"), (RTMP, (80, 160, 255), "暂放区 R_tmp（几乎整个在过道里）")]

# ---------------- clip 1: the frozen rule fails (state 007B-0) ----------------
sid = "kitchen_b-middle-20261011-007B-0"; lay, kk, rng, poses0 = load_state(sid); lv = "middle"
REC["boxes"] = BOX_M; REC["frames"] = []; REC["on"] = True; REC["n"] = 0
ps = plan_poses(lay.hidden); corr = corridor_objects(ps, lv, lay.hidden)
r, detail = try_open(lay, kk, rng, lv)
hold(2.5, f"视频 1：E-V1 中层状态 {sid.split('-')[-2]}（冻结链）", f"过道里站着 {len(corr)} 个物体：{'、'.join(c[0].rsplit('_',1)[0] for c in corr)} → 规划器拒绝开中层抽屉（{'未执行' if not r.success else ''}）")
REC["caption"] = "规则：把过道里最近的一个挪到暂放区 R_tmp"; REC["sub"] = f"挪 {corr[0][0].rsplit('_',1)[0]}（这是预声明里的零学习走廊规则，只挪一次）"
obj, res, _ = relocate_corridor_rule(lay, kk, rng, lv)
in_cor = res is not None and ZONES[lv].in_corridor(LK.footprint(obj, (res[0][0], res[0][1], 0.0)))
hold(1.0)
ps = plan_poses(lay.hidden); corr2 = corridor_objects(ps, lv, lay.hidden)
r2, detail2 = try_open(lay, kk, rng, lv)
hold(3.0, "再试开抽屉：又被拒绝", f"挪过去的位置{'仍在过道里' if in_cor else '在过道外'}；过道里还有 {len(corr2)} 个物体 → 这一状态按冻结链记为“开失败”，链停止")
write("clip1_frozen_rule_fails.mp4")
print("clip1:", sid, "first refusal", detail[:120], "| relocated", obj, res, "in corridor", in_cor, "| second", detail2[:120])

# ---------------- clip 2: the proposed rule on the same state ----------------
lay, kk, rng, _ = load_state(sid)
REC["boxes"] = [(COR_M, (255, 80, 80), "过道"), (R_OUT, (80, 220, 120), "暂放区（提议）：过道之外的 R")]; REC["frames"] = []; REC["on"] = True; REC["n"] = 0
ps = plan_poses(lay.hidden); corr = corridor_objects(ps, lv, lay.hidden)
hold(2.0, f"视频 2：同一状态，提议的规则（E-V1c）", f"过道里 {len(corr)} 个物体 → 逐个挪到过道之外，直到过道清空（最多 4 次）")
zone_out = dataclasses.replace(ZONES[lv], r_tmp_box=R_OUT)
moved = []
for i in range(4):
    ps = plan_poses(lay.hidden); corr = corridor_objects(ps, lv, lay.hidden)
    if not corr: break
    REC["caption"] = f"挪第 {i+1} 个：{corr[0][0].rsplit('_',1)[0]} → 过道外"; REC["sub"] = f"过道里还剩 {len(corr)} 个"
    obj, res, _ = relocate_corridor_rule(lay, kk, rng, lv, tag="tmpo", zone=zone_out, idx=i)
    moved.append((obj, res))
    if res is None:
        hold(2.0, f"找不到 {obj} 的有效暂放位置", "（规划器在过道外的区域里没找到能放下的位置）"); break
ps = plan_poses(lay.hidden); corr = corridor_objects(ps, lv, lay.hidden)
REC["caption"] = f"过道清空（挪了 {len(moved)} 个）→ 开中层抽屉"; REC["sub"] = "注意手臂掠过台面的高度：这就是过道为什么这么宽"
r, detail = try_open(lay, kk, rng, lv)
hold(2.5, f"开抽屉{'成功' if r.success else '失败'}：真值开度 {-s.drawer_q(lv)*100:.1f} cm", f"同一个状态，冻结链失败、提议的规则成功" if r.success else f"规划器：{detail[:80]}")
write("clip2_proposed_rule.mp4")
cleared_poses = {n: (float(p[0][0]), float(p[0][1]), 0.0) for n, p in s.world_state().poses.items()}
print("clip2:", moved, "open", r.success, detail[:120])

# ---------------- clip 3: top vs middle on the cleared layout (side by side) ----------------
def open_clip(level, caption):
    REC["on"] = False
    chk = s.set_state(dict(cleared_poses), drawer_q={l2: 0.0 for l2 in cab.drawers}, robot_q=s.home_q); assert chk.ok, chk.message
    w.set_joints(s.drawer_state()); rng = np.random.default_rng(7)
    REC["boxes"] = [(ZONES[level].corridor_box, (255, 80, 80), f"{'顶' if level=='top' else '中'}层把手的过道")]; REC["frames"] = []; REC["on"] = True; REC["n"] = 0
    REC["caption"] = caption; REC["sub"] = ""
    hold(1.0)
    r, detail = try_open(lay, kk, rng, level)
    hold(1.5, caption, f"{'成功' if r.success else '失败'}，真值开度 {-s.drawer_q(level)*100:.1f} cm")
    fr = REC["frames"]; REC["frames"] = []; return fr

fr_top = open_clip("top", "视频 3 左：开顶层抽屉（手臂从物体上方过，过道窄）")
fr_mid = open_clip("middle", "视频 3 右：开中层抽屉（手臂低掠台面，过道宽）")
n = max(len(fr_top), len(fr_mid))
pad = lambda fr: fr + [fr[-1]] * (n - len(fr))
REC["frames"] = [np.concatenate([a, b], axis=1) for a, b in zip(pad(fr_top), pad(fr_mid))]
write("clip3_top_vs_middle.mp4")

# ---------------- clip 4: the toppled ketchup (state 005B-0, as recorded) ----------------
sid = "kitchen_b-middle-20261011-005B-0"; lay, kk, rng, _ = load_state(sid)
REC["boxes"] = BOX_M; REC["frames"] = []; REC["on"] = True; REC["n"] = 0
ps = plan_poses(lay.hidden); corr = corridor_objects(ps, lv, lay.hidden)
pre = {n: p[0].copy() for n, p in s.world_state().poses.items()}
r, detail = try_open(lay, kk, rng, lv)
hold(2.5, f"视频 4：状态 {sid.split('-')[-2]}，唯一一次“副作用”", f"过道里 {len(corr)} 个物体 → 先拒绝；规则挪最近的一个（{corr[0][0].rsplit('_',1)[0]}）")
REC["caption"] = f"挪 {corr[0][0].rsplit('_',1)[0]} 到暂放区"; REC["sub"] = ""
obj, res, _ = relocate_corridor_rule(lay, kk, rng, lv)
hold(0.8)
REC["caption"] = "再试开抽屉：这次规划成功，看番茄酱瓶（离抽屉路径 29 cm）"; REC["sub"] = "扫过规则按模型算它离抽屉 8 cm 以上，所以没挪"
r2, detail2 = try_open(lay, kk, rng, lv)
post = {n: p[0].copy() for n, p in s.world_state().poses.items()}
moved_objs = [(n, float(np.linalg.norm(post[n][:2] - pre[n][:2]))) for n in pre if np.linalg.norm(post[n][:2] - pre[n][:2]) > 0.03 and n != obj]
hold(3.0, f"开抽屉{'成功' if r2.success else '失败'}（真值 {-s.drawer_q(lv)*100:.1f} cm）", f"被碰的物体：{', '.join(f'{n.rsplit(chr(95),1)[0]} 移了 {d*100:.0f} cm' for n, d in moved_objs) or '无'}；倾倒：{', '.join(t.rsplit('_',1)[0] for t in r2.d()['toppled']) or '无'}")
write("clip4_toppled_ketchup.mp4")
print("clip4:", obj, res, "open2", r2.success, "moved", moved_objs, "toppled", r2.d()["toppled"])
