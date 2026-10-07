"""Kinematic collision queries on a private copy of the live MuJoCo model (posed objects, attached object, margins)."""
from __future__ import annotations
import copy
from dataclasses import dataclass, field
import numpy as np
import mujoco
from cap_pilot.scene import Scene, quat_wxyz_to_rot, rot_to_quat_wxyz
from cap_pilot.kinematics import Kin

ROBOT_KINDS = ("arm", "hand", "finger")


@dataclass
class CheckContext:
    poses: dict                              # name -> (pos, quat_wxyz) for every movable object
    attached: str | None = None              # object rigidly attached to the hand
    attached_rel: tuple | None = None        # (pos, quat_wxyz) of the object in the hand frame
    ignore_objects: tuple = ()               # objects whose contacts with the robot are ignored
    target: str | None = None                # object being grasped: gripper contacts with it use eps_target
    finger_opening: float = 0.08
    eps: float = 0.005                       # collision if contact distance < eps (safety margin)
    eps_table_finger: float = 0.001          # fingers may come closer to the table (flat-box grasps)
    eps_target: float = 0.0                  # gripper vs target: only penetration counts (near-contact is a grasp)


@dataclass
class CollisionResult:
    free: bool
    pairs: list = field(default_factory=list)   # (geom/body name 1, name 2, dist)


class KinematicWorld:
    def __init__(self, scene: Scene, kin: Kin):
        self.scene, self.kin = scene, kin
        try:
            self.m = copy.copy(scene.model)
        except Exception:
            self.m = mujoco.MjModel.from_xml_string(scene.sim.model.get_xml())
        self.d = mujoco.MjData(self.m)
        m = self.m
        self.body_names = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b) or "" for b in range(m.nbody)]
        self.category = []
        for g in range(m.ngeom):
            bn = self.body_names[m.geom_bodyid[g]]
            if bn.startswith("robot0_link"):
                self.category.append(("arm", int(bn[len("robot0_link"):])))
            elif bn in ("robot0_base", "mount0_base"):
                self.category.append(("arm", 0))
            elif bn in ("robot0_right_hand", "gripper0_right_gripper", "gripper0_eef"):
                self.category.append(("hand", -1))
            elif bn.startswith("gripper0"):
                self.category.append(("finger", -1))
            elif any(bn.startswith(o) for o in scene.movable):
                self.category.append(("object", next(o for o in scene.movable if bn.startswith(o))))
            elif "table" in bn:
                self.category.append(("table", -1))
            else:
                self.category.append(("static", -1))
        robot_geoms = [g for g in range(m.ngeom) if self.category[g][0] in ROBOT_KINDS]
        m.geom_margin[robot_geoms] = 0.02      # report contacts within 2 cm; eps decides what counts
        self.jadr, self.finger_adr = scene.jadr, scene.finger_adr
        self.obj_adr = {n: scene.objects[n].joint_adr for n in scene.movable}
        self.hand_body = scene.hand_body
        self._measure_gripper()

    # ------------------------------------------------------------------ measured constants
    def _world_aabb(self, g: int):
        m, d = self.m, self.d
        c = d.geom_xpos[g]
        R = d.geom_xmat[g].reshape(3, 3)
        if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
            ctr, he = m.geom_aabb[g][:3], m.geom_aabb[g][3:]
        else:
            ctr, he = np.zeros(3), m.geom_size[g].copy()
        cs = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * he + ctr
        w = (R @ cs.T).T + c
        return w.min(0), w.max(0)

    def _geom_world_vertices(self, g: int) -> np.ndarray:
        """Exact mesh vertices (or box corners) of a geom in world coordinates for the current kinematic pose."""
        m, d = self.m, self.d
        c = d.geom_xpos[g]
        R = d.geom_xmat[g].reshape(3, 3)
        if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
            mid = m.geom_dataid[g]
            v = m.mesh_vert[m.mesh_vertadr[mid]:m.mesh_vertadr[mid] + m.mesh_vertnum[mid]]
        else:
            he = m.geom_size[g]
            v = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * he
        return (R @ v.T).T + c

    def _measure_gripper(self) -> None:
        """Measured once at the home posture (hand pointing straight down, fingers fully open)."""
        m, d = self.m, self.d
        d.qpos[self.jadr] = self.scene.home_q
        d.qpos[self.finger_adr] = [0.04, -0.04]
        mujoco.mj_kinematics(m, d)
        hp, hq = d.xpos[self.hand_body].copy(), d.xquat[self.hand_body].copy()
        Rh = quat_wxyz_to_rot(hq)
        tcp = hp + Rh.apply([0.0, 0.0, self.kin.HAND_TO_TCP])
        active = lambda g: bool(m.geom_contype[g] or m.geom_conaffinity[g])
        finger_v = np.concatenate([self._geom_world_vertices(g) for g in range(m.ngeom) if self.category[g][0] == "finger" and active(g)])
        hand_v = np.concatenate([self._geom_world_vertices(g) for g in range(m.ngeom) if self.category[g][0] == "hand" and active(g)])
        # express in the hand frame so a slightly tilted home pose does not inflate the extents
        finger_h = Rh.inv().apply(finger_v - hp)
        hand_h = Rh.inv().apply(hand_v - hp)
        self.FINGERTIP_BELOW_PAD = float(finger_h[:, 2].max() - self.kin.HAND_TO_TCP)     # hand z points to the fingers
        self.HAND_BOTTOM_ABOVE_TCP = float(self.kin.HAND_TO_TCP - hand_h[:, 2].max())
        self.HAND_HALF_LEN = float(hand_h[:, 1].max() - hand_h[:, 1].min()) / 2       # hand y = closing axis
        self.HAND_HALF_W = float(hand_h[:, 0].max() - hand_h[:, 0].min()) / 2

    # ------------------------------------------------------------------ posing and queries
    def hand_pose_at(self, q7):
        m, d = self.m, self.d
        d.qpos[self.jadr] = q7
        mujoco.mj_kinematics(m, d)
        return d.xpos[self.hand_body].copy(), d.xquat[self.hand_body].copy()

    def _pose_world(self, ctx: CheckContext, q7) -> None:
        m, d = self.m, self.d
        d.qpos[self.jadr] = q7
        d.qpos[self.finger_adr] = [ctx.finger_opening / 2, -ctx.finger_opening / 2]
        for n, (p, q) in ctx.poses.items():
            a = self.obj_adr[n]
            d.qpos[a:a + 3] = p
            d.qpos[a + 3:a + 7] = q
        if ctx.attached is not None:
            mujoco.mj_kinematics(m, d)
            hp, hq = d.xpos[self.hand_body], d.xquat[self.hand_body]
            Rh = quat_wxyz_to_rot(hq)
            rp, rq = ctx.attached_rel
            a = self.obj_adr[ctx.attached]
            d.qpos[a:a + 3] = hp + Rh.apply(rp)
            d.qpos[a + 3:a + 7] = rot_to_quat_wxyz(Rh * quat_wxyz_to_rot(rq))
        mujoco.mj_kinematics(m, d)
        mujoco.mj_collision(m, d)

    def _is_robot(self, cat, ctx: CheckContext) -> bool:
        return cat[0] in ROBOT_KINDS or (cat[0] == "object" and cat[1] == ctx.attached)

    def _skip_pair(self, c1, c2, ctx: CheckContext) -> bool:
        r1, r2 = self._is_robot(c1, ctx), self._is_robot(c2, ctx)
        if not (r1 or r2):
            return True                                          # environment-environment contact
        if r1 and r2:                                            # robot self-contacts
            k1, k2 = c1[0], c2[0]
            if k1 == "arm" and k2 == "arm" and abs(c1[1] - c2[1]) <= 1:
                return True
            if {k1, k2} <= {"hand", "finger"}:
                return True
            if {k1, k2} == {"arm", "hand"} and max(c1[1], c2[1]) >= 6:
                return True
            if "object" in (k1, k2) and ({k1, k2} & {"hand", "finger"}):
                return True                                      # attached object vs gripper
            return False
        env = c2 if r1 else c1
        rob = c1 if r1 else c2
        if env[0] == "object" and env[1] in ctx.ignore_objects:
            return True
        if rob[0] == "arm" and rob[1] == 0 and env[0] in ("table", "static"):
            return True                                          # immobile base resting on its mount
        return False

    def _eps_for(self, c1, c2, ctx: CheckContext) -> float:
        kinds = {c1[0], c2[0]}
        objs = {c[1] for c in (c1, c2) if c[0] == "object"}
        if ctx.target is not None and ctx.target in objs and (kinds & {"hand", "finger"}):
            return ctx.eps_target
        if "table" in kinds and "finger" in kinds:
            return ctx.eps_table_finger
        return ctx.eps

    def check(self, q7, ctx: CheckContext) -> CollisionResult:
        self._pose_world(ctx, q7)
        m, d = self.m, self.d
        pairs = []
        for i in range(d.ncon):
            c = d.contact[i]
            g1, g2 = c.geom1, c.geom2
            c1, c2 = self.category[g1], self.category[g2]
            if self._skip_pair(c1, c2, ctx):
                continue
            if c.dist < self._eps_for(c1, c2, ctx):
                n1 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g1) or self.body_names[m.geom_bodyid[g1]]
                n2 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, g2) or self.body_names[m.geom_bodyid[g2]]
                pairs.append((n1, n2, float(c.dist)))
        return CollisionResult(len(pairs) == 0, pairs)
