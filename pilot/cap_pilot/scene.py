"""LIBERO living-room scene wrapper: deterministic layouts, bit-exact snapshots, geometry queries."""
from __future__ import annotations
import os
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", os.environ.get("CUDA_VISIBLE_DEVICES", "1")))
import mujoco  # noqa: E402
from libero import benchmark  # noqa: E402
from libero.envs import OffScreenRenderEnv  # noqa: E402
from libero.utils import get_libero_path  # noqa: E402
from cap_pilot.scenecfg import SceneConfig, SCENE1  # noqa: E402

TASK_SUITE, TASK_ID = "libero_90", 47          # scene-1 constants, kept for external readers; Scene reads its config
HOME_Q = np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, 0.785])
MOVABLE = ["cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"]
TABLE_TOP = 0.4368


@dataclass
class ObjectInfo:
    name: str
    joint_adr: int
    body_id: int
    geom_ids: list
    canonical_quat: np.ndarray   # wxyz orientation at layout yaw 0 (upright, native footprint orientation)
    rest_z: float                # body centre height when resting on the table
    half_xy: np.ndarray          # footprint half extents at yaw 0
    height: float


@dataclass
class WorldState:
    poses: dict                  # name -> (pos(3), quat_wxyz(4)) in world frame
    robot_q: np.ndarray


@dataclass
class LayoutCheck:
    ok: bool
    max_drift: float
    max_tilt: float
    message: str = ""


@dataclass
class Snapshot:
    phys: np.ndarray
    goal: np.ndarray | None
    grip: np.ndarray          # robosuite gripper ramp state, 2-vector: [1, -1] = fully open, [-1, 1] = fully closed
    grip_cmd: float           # the last gripper command sent (-1 open, +1 close)
    timestep: int
    cur_time: float


def quat_wxyz_to_rot(q) -> Rot:
    return Rot.from_quat([q[1], q[2], q[3], q[0]])


def rot_to_quat_wxyz(r: Rot) -> np.ndarray:
    x, y, z, w = r.as_quat()
    return np.array([w, x, y, z])


class Scene:
    def __init__(self, gpu: str | None = None, camera_size: int = 128, kp: float = 150.0, output_max: float = 0.10, seed: int = 0,
                 config: SceneConfig = SCENE1):
        if gpu is not None:
            bootstrap.setup(gpu)
        self.config, self.movable = config, list(config.movable)
        suite = benchmark.get_benchmark_dict(help=False)[config.suite]()      # bench plan Task 1: the config names the suite (default libero_90)
        task = suite.get_task(config.task_id)
        bddl = os.path.join(get_libero_path("bddl_files"), task.problem_folder, task.bddl_file)
        self.env = OffScreenRenderEnv(bddl_file_name=bddl, camera_heights=camera_size, camera_widths=camera_size,
                                      controller="JOINT_POSITION", horizon=10**8, control_freq=20,
                                      camera_depths=False, ignore_done=True)
        self.env.seed(seed)
        self.env.reset()
        self.env.set_init_state(suite.get_task_init_states(config.task_id)[0])
        self.sim = self.env.sim
        self.model = self.sim.model._model
        self.data = self.sim.data._data
        self.robot = self.env.env.robots[0]
        ctrl = self.robot.controller
        ctrl.kp = np.ones(7) * kp
        ctrl.kd = 2 * np.sqrt(ctrl.kp)
        ctrl.output_max = np.ones(7) * output_max
        ctrl.output_min = -np.ones(7) * output_max
        ctrl.action_scale = None          # force scale_action to recompute from the new output range
        self.control_freq = 20.0
        m = self.model
        jid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n)
        self.jadr = np.array([m.jnt_qposadr[jid(f"robot0_joint{i}")] for i in range(1, 8)])
        self.jdof = np.array([m.jnt_dofadr[jid(f"robot0_joint{i}")] for i in range(1, 8)])
        self.finger_adr = np.array([m.jnt_qposadr[jid(n)] for n in ("gripper0_finger_joint1", "gripper0_finger_joint2")])
        self.base_pos = self.data.xpos[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_base")].copy()
        self.hand_body = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot0_right_hand")
        gid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, n)
        self.pad_geoms = [gid("gripper0_finger1_pad_collision"), gid("gripper0_finger2_pad_collision")]
        self.finger_geoms = [[gid("gripper0_finger1_collision"), self.pad_geoms[0]], [gid("gripper0_finger2_collision"), self.pad_geoms[1]]]
        self.robot_geoms = {g for g in range(m.ngeom) if (mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or "").startswith(("robot0", "gripper0"))}
        self.site_contain = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "basket_1_contain_region")
        self.table_top = TABLE_TOP
        self.home_q = HOME_Q.copy()
        self._spec = mujoco.mjtState.mjSTATE_INTEGRATION
        self._state_size = mujoco.mj_stateSize(m, self._spec)
        self.grip_cmd = -1.0
        self.frame_hook = None              # optional callable invoked after every control step (video capture)
        for _ in range(40):                 # settle the native initial state
            self.step(np.zeros(7), -1.0)
        self.objects = {n: self._object_info(n) for n in self.movable}
        self.basket_rim_z = float(self._aabb("basket_1")[1][2])

    # ------------------------------------------------------------------ construction helpers
    def _collision_geoms(self, body_prefix: str) -> list:
        m = self.model
        out = []
        for g in range(m.ngeom):
            bn = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g]) or ""
            if bn.startswith(body_prefix) and (m.geom_contype[g] != 0 or m.geom_conaffinity[g] != 0):
                out.append(g)
        return out

    def _geom_world_aabb(self, g: int):
        m, d = self.model, self.data
        c = d.geom_xpos[g]
        R = d.geom_xmat[g].reshape(3, 3)
        if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
            ctr, he = m.geom_aabb[g][:3], m.geom_aabb[g][3:]
        elif m.geom_type[g] == mujoco.mjtGeom.mjGEOM_SPHERE:
            ctr, he = np.zeros(3), np.ones(3) * m.geom_size[g][0]
        else:
            ctr, he = np.zeros(3), m.geom_size[g].copy()
        corners = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * he + ctr
        w = (R @ corners.T).T + c
        return w.min(0), w.max(0)

    def _aabb(self, name: str):
        gids = self._collision_geoms(name)
        boxes = [self._geom_world_aabb(g) for g in gids]
        return np.min([b[0] for b in boxes], 0), np.max([b[1] for b in boxes], 0)

    def _object_info(self, name: str) -> ObjectInfo:
        m = self.model
        jid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, f"{name}_joint0")
        bid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, f"{name}_main")
        pos, quat = self.data.xpos[bid].copy(), self.data.xquat[bid].copy()
        r = quat_wxyz_to_rot(quat)
        yaw = r.as_euler("zyx")[0]
        canonical = rot_to_quat_wxyz(Rot.from_euler("z", -yaw) * r)
        lo, hi = self._aabb(name)
        ext = hi - lo
        c, s = abs(np.cos(yaw)), abs(np.sin(yaw))
        det = c * c - s * s
        if abs(det) > 0.2:
            hx = (c * ext[0] - s * ext[1]) / det / 2
            hy = (c * ext[1] - s * ext[0]) / det / 2
        else:
            hx = hy = ext[:2].mean() / 2
        return ObjectInfo(name, int(m.jnt_qposadr[jid]), bid, self._collision_geoms(name), canonical, float(pos[2]),
                          np.array([abs(hx), abs(hy)]), float(ext[2]))

    # ------------------------------------------------------------------ queries
    def object_pose(self, name: str):
        bid = self.objects[name].body_id
        return self.data.xpos[bid].copy(), self.data.xquat[bid].copy()

    def object_speed(self, name: str) -> float:
        m = self.model
        jid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, f"{name}_joint0")
        dof = m.jnt_dofadr[jid]
        return float(np.linalg.norm(self.data.qvel[dof:dof + 3]))

    def tilt_deg(self, name: str) -> float:
        q = self.object_pose(name)[1]
        qc = self.objects[name].canonical_quat
        rel = quat_wxyz_to_rot(q) * quat_wxyz_to_rot(qc).inv()
        z = rel.apply([0.0, 0.0, 1.0])
        return float(np.degrees(np.arccos(np.clip(z[2], -1.0, 1.0))))

    def robot_q(self) -> np.ndarray:
        return self.data.qpos[self.jadr].copy()

    def finger_opening(self) -> float:
        return float(self.data.qpos[self.finger_adr[0]] - self.data.qpos[self.finger_adr[1]])

    def hand_pose(self):
        return self.data.xpos[self.hand_body].copy(), self.data.xquat[self.hand_body].copy()

    def pad_xy(self) -> list:
        """World xy of the two finger pad centres (finger 1, finger 2), from the robot's own kinematics."""
        return [self.data.geom_xpos[g][:2].copy() for g in self.pad_geoms]

    def finger_contacts(self) -> list:
        """Per finger, the body names (non-robot) its geoms currently touch: the tactile signal."""
        d, m = self.data, self.model
        out = [[], []]
        for i in range(d.ncon):
            c = d.contact[i]
            for fi, geoms in enumerate(self.finger_geoms):
                for g in geoms:
                    other = c.geom2 if c.geom1 == g else (c.geom1 if c.geom2 == g else None)
                    if other is not None and other not in self.robot_geoms:
                        out[fi].append(mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[other]) or "")
        return out

    def set_grip_ramp(self, a: float) -> None:
        """Set the robosuite gripper ramp state directly: +1 fully open, -1 fully closed. A zero gripper command in step() leaves it."""
        self.robot.gripper.current_action = np.array([a, -a], dtype=float)

    def world_state(self) -> WorldState:
        return WorldState({n: self.object_pose(n) for n in self.movable}, self.robot_q())

    def contain_region(self):
        return (self.data.site_xpos[self.site_contain].copy(),
                self.data.site_xmat[self.site_contain].reshape(3, 3).copy(),
                self.model.site_size[self.site_contain].copy())

    def native_success(self) -> bool:
        return bool(self.env.check_success())

    # ------------------------------------------------------------------ control
    def step(self, delta7: np.ndarray, grip_cmd: float) -> None:
        """One 20 Hz control step. delta7 in [-1, 1] maps to +-output_max rad of goal increment; grip -1 open, +1 close."""
        self.grip_cmd = float(grip_cmd)
        self.env.step(np.concatenate([np.clip(np.asarray(delta7, float), -1.0, 1.0), [self.grip_cmd]]))
        if self.frame_hook is not None:
            self.frame_hook()

    # ------------------------------------------------------------------ layouts
    def set_layout(self, poses: dict, robot_q=None, settle_steps: int = 40) -> LayoutCheck:
        d = self.data
        for name, (x, y, yaw) in poses.items():
            info = self.objects[name]
            a = info.joint_adr
            q = rot_to_quat_wxyz(Rot.from_euler("z", yaw) * quat_wxyz_to_rot(info.canonical_quat))
            d.qpos[a:a + 3] = [x, y, info.rest_z + 0.002]
            d.qpos[a + 3:a + 7] = q
        d.qvel[:] = 0.0
        d.qacc_warmstart[:] = 0.0
        d.qpos[self.jadr] = self.home_q if robot_q is None else np.asarray(robot_q, float)
        d.qpos[self.finger_adr] = [0.04, -0.04]
        mujoco.mj_forward(self.model, d)
        self.robot.controller.goal_qpos = None
        self.robot.gripper.current_action = np.array([1.0, -1.0])   # fully open ramp state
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
        ok = (drift < 0.003) and (tilt < 3.0) and (not fell) and (placed < 0.01)
        return LayoutCheck(ok, drift, float(tilt), f"drift={drift:.4f} tilt={tilt:.1f} fell={fell} placed={placed:.4f}")

    # ------------------------------------------------------------------ snapshots
    def snapshot(self) -> Snapshot:
        s = np.zeros(self._state_size)
        mujoco.mj_getState(self.model, self.data, s, self._spec)
        g = self.robot.controller.goal_qpos
        return Snapshot(s, None if g is None else np.array(g), np.array(self.robot.gripper.current_action, dtype=float),
                        float(self.grip_cmd), int(self.env.env.timestep), float(self.env.env.cur_time))

    def restore(self, s: Snapshot) -> None:
        mujoco.mj_setState(self.model, self.data, s.phys, self._spec)
        mujoco.mj_forward(self.model, self.data)
        self.robot.controller.goal_qpos = None if s.goal is None else s.goal.copy()
        self.robot.gripper.current_action = s.grip.copy()
        self.grip_cmd = s.grip_cmd
        self.env.env.timestep = s.timestep
        self.env.env.cur_time = s.cur_time
        self.env.env._update_observables(force=True)

    # ------------------------------------------------------------------ rendering
    def render(self, camera: str = "agentview", size: int = 384) -> np.ndarray:
        return self.sim.render(camera_name=camera, width=size, height=size)[::-1]

    def close(self) -> None:
        self.env.close()
