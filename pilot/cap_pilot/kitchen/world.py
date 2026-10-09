"""Kinematic collision world with the cabinet's drawer joints (design notes Section 4; the prototype of spec §5.3's "joint state in the
collision world" slot). A subclass of the frozen `KinematicWorld`: the drawer openings are posed before every check, the mount's bodies
count as the robot base, the drawer whose handle the gripper holds is exempt from gripper contacts, and the drawer sweep can be
queried against the objects (signed distances) for the side-effect check."""
from __future__ import annotations
import numpy as np
import mujoco
from cap_pilot.collision import KinematicWorld, CheckContext, ROBOT_KINDS
from cap_pilot.kitchen.scene_kitchen import KitchenScene


class ArticulatedWorld(KinematicWorld):
    def __init__(self, scene: KitchenScene, kin):
        super().__init__(scene, kin)
        m = self.m
        cab = scene.cabinet
        level_of_body = {dr.body_id: lv for lv, dr in cab.drawers.items()}
        for g in range(m.ngeom):
            bn = self.body_names[m.geom_bodyid[g]]
            if bn.startswith("mount0"):
                self.category[g] = ("arm", 0)                       # the pedestal: immobile, treated as the base
            elif m.geom_bodyid[g] in level_of_body:
                self.category[g] = ("drawer", level_of_body[m.geom_bodyid[g]])
            elif bn.startswith(cab.name):
                self.category[g] = ("cabinet", -1)
        self.joint_adr = {lv: dr.qpos_adr for lv, dr in cab.drawers.items()}
        self.joints = {lv: 0.0 for lv in cab.drawers}                 # drawer openings used when posing the world
        self.grasped_level: str | None = None                          # drawer whose handle the gripper holds: gripper contacts with it are expected
        self.drawer_geoms = {lv: list(dr.geom_ids) for lv, dr in cab.drawers.items()}
        self.obj_geoms = {n: list(scene.objects[n].geom_ids) for n in scene.movable}
        self._fromto = np.zeros(6)

    # ------------------------------------------------------------------ posing
    def set_joints(self, q: dict) -> None:
        for lv, v in q.items():
            self.joints[lv] = float(v)

    def _pose_world(self, ctx: CheckContext, q7) -> None:
        d = self.d
        for lv, a in self.joint_adr.items():
            d.qpos[a] = self.joints[lv]
        super()._pose_world(ctx, q7)

    # ------------------------------------------------------------------ pair rules
    def _skip_pair(self, c1, c2, ctx: CheckContext) -> bool:
        k1, k2 = c1[0], c2[0]
        if self.grasped_level is not None and "drawer" in (k1, k2):
            dr, other = (c1, c2) if k1 == "drawer" else (c2, c1)
            if dr[1] == self.grasped_level and other[0] in ("hand", "finger"):
                return True                                          # holding this drawer's handle
        return super()._skip_pair(c1, c2, ctx)

    # ------------------------------------------------------------------ sweep queries (environment vs environment, not part of check())
    def drawer_object_distances(self, level: str, q: float, poses: dict, distmax: float = 0.15) -> dict:
        """Per object, the minimum signed distance between the drawer's geoms (at opening q) and the object's geoms (at `poses`);
        the robot is posed at home so that it is out of the way. Capped at distmax."""
        m, d = self.m, self.d
        saved = dict(self.joints)
        self.joints[level] = float(q)
        self._pose_world(CheckContext(poses=poses), self.scene.home_q)
        out = {}
        for n, gs in self.obj_geoms.items():
            if n not in poses:
                continue
            best = distmax
            for ga in self.drawer_geoms[level]:
                pa = d.geom_xpos[ga]
                for gb in gs:
                    if np.abs(d.geom_xpos[gb] - pa).max() > distmax + 0.15:
                        continue
                    dist = mujoco.mj_geomDistance(m, d, ga, gb, distmax, self._fromto)
                    if dist < best:
                        best = dist
            out[n] = float(best)
        self.joints = saved
        return out

    def sweep_clearance(self, level: str, q_from: float, q_to: float, poses: dict, steps: int = 9, distmax: float = 0.15) -> dict:
        """Per object, the minimum signed distance to the drawer over the opening path from q_from to q_to (sampled)."""
        out = {}
        for t in np.linspace(0.0, 1.0, steps):
            q = q_from + (q_to - q_from) * t
            for n, v in self.drawer_object_distances(level, q, poses, distmax).items():
                out[n] = min(out.get(n, distmax), v)
        return out
