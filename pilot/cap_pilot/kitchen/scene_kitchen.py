"""LIBERO kitchen scene wrapper for the drawer probe package: the pilot's `Scene` without the basket and the constant table top, plus the
articulated cabinet fixture (privilege P5: its pose is read from the simulator after reset) with drawer joint read / write and the
handle, front-panel and region geometry at the current opening. A new module; `cap_pilot.scene` is not edited."""
from __future__ import annotations
import os
from dataclasses import dataclass, field
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", os.environ.get("CUDA_VISIBLE_DEVICES", "0")))
import mujoco  # noqa: E402
from libero.envs import OffScreenRenderEnv  # noqa: E402
from cap_pilot.scene import Scene, ObjectInfo, WorldState, LayoutCheck, HOME_Q, quat_wxyz_to_rot, rot_to_quat_wxyz  # noqa: E402
from cap_pilot.kitchen.scenecfg_kitchen import KitchenConfig, KITCHEN_B  # noqa: E402


@dataclass
class DrawerInfo:
    level: str
    joint: str
    qpos_adr: int
    dof_adr: int
    range: tuple                 # (lo, hi) of the slide joint; open = q < -0.14, closed = q > 0 (LIBERO's criteria)
    body_id: int
    geom_ids: list               # collision geoms of the drawer body (panel, walls, floor, handle bar and posts)
    panel_geom: int              # the front panel (outermost large box)
    bar_geom: int                # the handle bar (the long thin box)
    post_geoms: list             # the two handle posts
    floor_geom: int              # the drawer floor (lowest large box)
    region_site: int             # the LIBERO region site that moves with the drawer
    floor_top_z: float           # world z of the floor's top face (at any q; the slide is horizontal)
    panel_face_offset: float     # outward distance from the drawer body origin to the panel's outer face, at q = 0 (metres along -axis)
    bar_offset: np.ndarray       # bar centre relative to the drawer body origin at q = 0 (world frame)
    region_half: np.ndarray      # world-axis-aligned half extents of the region box
    region_offset: np.ndarray    # region centre relative to the drawer body origin at q = 0 (world frame)
    panel_aabb0: tuple = None    # (lo, hi) world AABB of the front panel at q = 0
    bar_aabb0: tuple = None      # (lo, hi) world AABB of the handle bar at q = 0


@dataclass
class CabinetInfo:
    name: str
    body_id: int
    pos: np.ndarray              # world position of the cabinet root (P5)
    quat: np.ndarray             # wxyz
    R: np.ndarray                # rotation matrix
    axis: np.ndarray             # slide axis in world coordinates (q increases along it; the drawers open along -axis)
    base_geoms: list             # collision geoms of the fixed body (walls, top plate)
    drawers: dict = field(default_factory=dict)   # level -> DrawerInfo
    top_z: float = 0.0           # world z of the cabinet's top plate (max z of the base geoms)
    half_width_x: float = 0.0    # half extent of the cabinet along world x (from the base geoms)

    def face_pos(self, level: str, q: float) -> np.ndarray:
        """World position of the front panel's outer face centre at opening q."""
        d = self.drawers[level]
        origin = self.pos + self.axis * q
        return origin + (-self.axis) * d.panel_face_offset + np.array([0.0, 0.0, 0.0])

    def bar_pos(self, level: str, q: float) -> np.ndarray:
        d = self.drawers[level]
        return self.pos + self.axis * q + d.bar_offset

    def region_center(self, level: str, q: float) -> np.ndarray:
        d = self.drawers[level]
        return self.pos + self.axis * q + d.region_offset


class KitchenScene(Scene):
    """Scene built from our own kitchen BDDL (KitchenConfig.bddl). Objects as `Scene`; the cabinet as `self.cabinet`."""

    def __init__(self, gpu: str | None = None, camera_size: int = 128, kp: float = 150.0, output_max: float = 0.10, seed: int = 0,
                 config: KitchenConfig = KITCHEN_B):
        if gpu is not None:
            bootstrap.setup(gpu)
        self.config, self.movable = config, list(config.movable)
        self.env = OffScreenRenderEnv(bddl_file_name=config.bddl, camera_heights=camera_size, camera_widths=camera_size,
                                      controller="JOINT_POSITION", horizon=10**8, control_freq=20, camera_depths=False, ignore_done=True)
        self.env.seed(seed)
        self.env.reset()
        self.sim = self.env.sim
        self.model = self.sim.model._model
        self.data = self.sim.data._data
        self.robot = self.env.env.robots[0]
        ctrl = self.robot.controller
        ctrl.kp = np.ones(7) * kp
        ctrl.kd = 2 * np.sqrt(ctrl.kp)
        ctrl.output_max = np.ones(7) * output_max
        ctrl.output_min = -np.ones(7) * output_max
        ctrl.action_scale = None
        self.control_freq = 20.0
        m = self.model
        jid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n)
        self.jadr = np.array([m.jnt_qposadr[jid(f"robot0_joint{i}")] for i in range(1, 8)])
        self.jdof = np.array([m.jnt_dofadr[jid(f"robot0_joint{i}")] for i in range(1, 8)])
        self.finger_adr = np.array([m.jnt_qposadr[jid(n)] for n in ("gripper0_finger_joint1", "gripper0_finger_joint2")])
        self.base_pos = self.data.xpos[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_base")].copy()
        self.base_quat = self.data.xquat[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_base")].copy()
        self.hand_body = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_right_hand")
        gid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, n)
        self.pad_geoms = [gid("gripper0_finger1_pad_collision"), gid("gripper0_finger2_pad_collision")]
        self.finger_geoms = [[gid("gripper0_finger1_collision"), self.pad_geoms[0]], [gid("gripper0_finger2_collision"), self.pad_geoms[1]]]
        bname = lambda g: mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or ""
        self.robot_geoms = {g for g in range(m.ngeom) if bname(g).startswith(("robot0", "gripper0", "mount0"))}
        self.site_contain = -1
        tg = gid("table_collision")
        if tg < 0:
            raise RuntimeError("table_collision geom not found in the kitchen model")
        self.table_geom = tg
        self.table_top = float(self.data.geom_xpos[tg][2] + m.geom_size[tg][2])
        self.home_q = HOME_Q.copy()
        self._spec = mujoco.mjtState.mjSTATE_INTEGRATION
        self._state_size = mujoco.mj_stateSize(m, self._spec)
        self.grip_cmd = -1.0
        self.frame_hook = None
        for _ in range(40):
            self.step(np.zeros(7), -1.0)
        self.objects = {n: self._object_info(n) for n in self.movable}
        self.basket_rim_z = None
        self.cabinet = self._cabinet_info(config.cabinet, config.levels)

    # ------------------------------------------------------------------ the cabinet
    def _cabinet_info(self, cab: str, levels) -> CabinetInfo:
        m, d = self.model, self.data
        name = lambda t, i: mujoco.mj_id2name(m, t, i) or ""
        B, G, J, S = mujoco.mjtObj.mjOBJ_BODY, mujoco.mjtObj.mjOBJ_GEOM, mujoco.mjtObj.mjOBJ_JOINT, mujoco.mjtObj.mjOBJ_SITE
        main = mujoco.mj_name2id(m, B, f"{cab}_main")
        if main < 0:
            raise RuntimeError(f"cabinet body {cab}_main not found")
        pos, quat = d.xpos[main].copy(), d.xquat[main].copy()
        R = quat_wxyz_to_rot(quat).as_matrix()
        active = lambda g: bool(m.geom_contype[g] or m.geom_conaffinity[g])
        level_bodies = {lv: mujoco.mj_name2id(m, B, f"{cab}_cabinet_{lv}") for lv in levels}
        base_geoms = [g for g in range(m.ngeom) if active(g) and name(B, m.geom_bodyid[g]).startswith(cab) and m.geom_bodyid[g] not in level_bodies.values()]
        info = CabinetInfo(cab, main, pos, quat, R, np.zeros(3), base_geoms)
        info.top_z = float(max(self._geom_world_aabb(g)[1][2] for g in base_geoms))
        xs = [self._geom_world_aabb(g) for g in base_geoms]
        info.half_width_x = float((max(b[1][0] for b in xs) - min(b[0][0] for b in xs)) / 2)
        # the joints must be at zero for the offsets below; they are after reset (LIBERO starts the drawers closed), assert it
        for lv in levels:
            j = mujoco.mj_name2id(m, J, f"{cab}_{lv}_level")
            if j < 0:
                raise RuntimeError(f"drawer joint {cab}_{lv}_level not found")
            qadr = int(m.jnt_qposadr[j])
            if abs(float(d.qpos[qadr])) > 1e-6:
                raise RuntimeError(f"drawer {lv} not at q = 0 after reset (q = {d.qpos[qadr]:.4f})")
            if not info.axis.any():
                info.axis = R @ m.jnt_axis[j]                   # the slide axis in world coordinates (shared by the three drawers)
            bid = level_bodies[lv]
            geoms = [g for g in range(m.ngeom) if active(g) and m.geom_bodyid[g] == bid]
            big = [g for g in geoms if float(m.geom_size[g].max()) > 0.1]
            outward = -info.axis
            panel = max(big, key=lambda g: float(d.geom_xpos[g] @ outward))
            floor = min(big, key=lambda g: float(d.geom_xpos[g][2]))
            bar = [g for g in geoms if 0.03 < float(m.geom_size[g].max()) < 0.06]       # the handle bar: a thin box about 9 cm long
            posts = [g for g in geoms if float(m.geom_size[g].max()) < 0.02]            # the two handle posts
            if len(bar) != 1 or len(posts) != 2:
                raise RuntimeError(f"handle geometry of {lv}: bar {bar} posts {posts}")
            bar = bar[0]
            site = mujoco.mj_name2id(m, S, f"{cab}_{lv}_region")
            origin = pos.copy()                                  # body origin coincides with the cabinet root at q = 0
            lo, hi = self._geom_world_aabb(panel)
            # outer face: the AABB face in the outward direction
            face_pt = np.where(outward > 0, hi, lo)
            panel_face_offset = float((face_pt - origin) @ outward)
            # region box: world AABB of the site box
            Rs = d.site_xmat[site].reshape(3, 3); hs = m.site_size[site]
            corners = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * hs
            w = (Rs @ corners.T).T
            region_half = w.max(0)
            info.drawers[lv] = DrawerInfo(lv, f"{cab}_{lv}_level", qadr, int(m.jnt_dofadr[j]), (float(m.jnt_range[j][0]), float(m.jnt_range[j][1])),
                                          bid, geoms, int(panel), int(bar), [int(p) for p in posts], int(floor), int(site),
                                          float(self._geom_world_aabb(floor)[1][2]), panel_face_offset, d.geom_xpos[bar].copy() - origin,
                                          region_half, d.site_xpos[site].copy() - origin,
                                          (lo.copy(), hi.copy()), tuple(a.copy() for a in self._geom_world_aabb(bar)))
        return info

    def drawer_q(self, level: str) -> float:
        return float(self.data.qpos[self.cabinet.drawers[level].qpos_adr])

    def drawer_state(self) -> dict:
        return {lv: self.drawer_q(lv) for lv in self.cabinet.drawers}

    def set_drawer_q(self, level: str, q: float) -> None:
        dr = self.cabinet.drawers[level]
        lo, hi = dr.range
        self.data.qpos[dr.qpos_adr] = float(np.clip(q, lo, hi))
        self.data.qvel[dr.dof_adr] = 0.0
        mujoco.mj_forward(self.model, self.data)

    def level_body_name(self, level: str) -> str:
        return f"{self.cabinet.name}_cabinet_{level}"

    def is_open(self, level: str) -> bool:
        return self.drawer_q(level) < -0.14

    def is_closed(self, level: str) -> bool:
        return self.drawer_q(level) > 0.0

    def contain_region(self):
        raise RuntimeError("the kitchen scene has no basket; use the drawer regions")

    def region_box(self, level: str):
        """(centre, half extents) of the drawer's region box in world axes at the current opening."""
        dr = self.cabinet.drawers[level]
        return self.data.site_xpos[dr.region_site].copy(), dr.region_half.copy()

    def object_rest_offset(self, name: str) -> float:
        """Height of the object's body centre above the surface it rests on (measured at reset on the table)."""
        return float(self.objects[name].rest_z - self.table_top)

    # ------------------------------------------------------------------ state setting
    def set_state(self, poses: dict, drawer_q: dict | None = None, robot_q=None, z_surface: dict | None = None, settle_steps: int = 40) -> LayoutCheck:
        """Place objects (name -> (x, y, yaw)) resting on the table, or on the surface height z_surface[name] (e.g. a drawer floor);
        set drawer openings; put the robot at robot_q (home when None); settle; check drift, tilt, falls and placement as `set_layout`."""
        d = self.data
        drawer_q = drawer_q or {}
        for lv, q in drawer_q.items():
            dr = self.cabinet.drawers[lv]
            d.qpos[dr.qpos_adr] = float(np.clip(q, *dr.range)); d.qvel[dr.dof_adr] = 0.0
        for name, (x, y, yaw) in poses.items():
            info = self.objects[name]
            a = info.joint_adr
            q = rot_to_quat_wxyz(Rot.from_euler("z", yaw) * quat_wxyz_to_rot(info.canonical_quat))
            surf = self.table_top if not z_surface or name not in z_surface else float(z_surface[name])
            d.qpos[a:a + 3] = [x, y, surf + self.object_rest_offset(name) + 0.002]
            d.qpos[a + 3:a + 7] = q
        d.qvel[:] = 0.0
        d.qacc_warmstart[:] = 0.0
        d.qpos[self.jadr] = self.home_q if robot_q is None else np.asarray(robot_q, float)
        d.qpos[self.finger_adr] = [0.04, -0.04]
        mujoco.mj_forward(self.model, d)
        self.robot.controller.goal_qpos = None
        self.robot.gripper.current_action = np.array([1.0, -1.0])
        self.grip_cmd = -1.0
        self.env.env._update_observables(force=True)
        for _ in range(settle_steps):
            self.step(np.zeros(7), -1.0)
        mid = {n: self.object_pose(n)[0] for n in poses}
        for _ in range(10):
            self.step(np.zeros(7), -1.0)
        drift = max(float(np.linalg.norm(self.object_pose(n)[0] - mid[n])) for n in poses)
        tilt = max(self.tilt_deg(n) for n in poses)
        fell = any(self.object_pose(n)[0][2] < self.table_top - 0.05 for n in poses)
        placed = max(float(np.linalg.norm(self.object_pose(n)[0][:2] - np.array(poses[n][:2]))) for n in poses)
        q_err = max([abs(self.drawer_q(lv) - float(np.clip(q, *self.cabinet.drawers[lv].range))) for lv, q in drawer_q.items()] or [0.0])
        ok = (drift < 0.003) and (tilt < 3.0) and (not fell) and (placed < 0.01) and (q_err < 0.003)
        return LayoutCheck(ok, drift, float(tilt), f"drift={drift:.4f} tilt={tilt:.1f} fell={fell} placed={placed:.4f} drawer_q_err={q_err:.4f}")

    def set_layout(self, poses: dict, robot_q=None, settle_steps: int = 40) -> LayoutCheck:
        return self.set_state(poses, None, robot_q, None, settle_steps)
