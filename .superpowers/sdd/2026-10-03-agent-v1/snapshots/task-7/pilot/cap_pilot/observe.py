"""The observe subtask's geometry and simulator helpers (docs/superpowers/specs/2026-10-01-observe-subtask-design.md): viewpoints relative
to a doubt, the wrist camera's mount, reachability of a viewing pose, rendering the wrist camera with the arm posed, a virtual camera for
the viewpoints the arm cannot take. Pure geometry first; the simulator helpers (Task 3) follow."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation as Rot

WRIST_CAM = "robot0_eye_in_hand"
WRIST_FOVY = 75.0
WRIST_MOUNT = (np.array([0.05, 0.0, 0.0]), np.array([0.0, 0.7071067811865476, 0.7071067811865476, 0.0]))   # camera in the hand frame (pos, quat wxyz), read from the model
AGREE_M = 0.03               # two planar centres within this are "the same body" (dedup, cross-view agreement, adoption)
ROLLS_DEG = (0.0, 45.0, -45.0, 90.0, -90.0, 180.0)
IK_POS_TOL, IK_ANG_TOL_DEG = 0.006, 4.0            # the planner's Cartesian-path acceptance
UP = np.array([0.0, 0.0, 1.0])


@dataclass(frozen=True)
class ViewSpec:
    name: str
    tier: str                    # "S": 0.35 m, above every object whatever the estimate; "C": 0.22 m, among the objects
    azimuth_deg: float | None    # relative to the agentview's horizontal viewing direction u (0: the agentview's side, 180: the robot's); None: top-down
    elevation_deg: float         # of the viewing line above the table plane
    distance: float


FAMILY = (ViewSpec("S180", "S", 180.0, 55.0, 0.35), ViewSpec("S90", "S", 90.0, 55.0, 0.35), ViewSpec("S-90", "S", -90.0, 55.0, 0.35),
          ViewSpec("S0", "S", 0.0, 55.0, 0.35), ViewSpec("C180", "C", 180.0, 60.0, 0.22), ViewSpec("C0", "C", 0.0, 60.0, 0.22),
          ViewSpec("Ctop", "C", None, 90.0, 0.22))
A_SPECS = (ViewSpec("A-S", "S", None, 55.0, 0.35), ViewSpec("A-C", "C", None, 60.0, 0.22))
A_NAMES = ("A-S", "A-S2", "A-C", "A-C2")      # candidate-aware views: robot's side, then the mirrored side, S tier then C tier
ORDER = A_NAMES + tuple(v.name for v in FAMILY)
TIER = {**{n: ("S" if n.startswith("A-S") else "C") for n in A_NAMES}, **{v.name: v.tier for v in FAMILY}}


def rot_to_quat(R) -> np.ndarray:
    x, y, z, w = Rot.from_matrix(np.asarray(R, float)).as_quat()
    return np.array([w, x, y, z])


def quat_to_rot(q) -> np.ndarray:
    q = np.asarray(q, float)
    return Rot.from_quat([q[1], q[2], q[3], q[0]]).as_matrix()


def look_at(cam_pos, target, up) -> np.ndarray:
    """MuJoCo camera orientation (columns x, y, z; the camera looks along -z with y up) at cam_pos looking at target, the image's up along `up`."""
    f = np.asarray(target, float) - np.asarray(cam_pos, float); f = f / np.linalg.norm(f)
    x = np.cross(f, np.asarray(up, float)); n = np.linalg.norm(x)
    if n < 1e-9:
        raise ValueError("up is parallel to the viewing direction")
    x = x / n; y = np.cross(x, f)
    return np.column_stack([x, y, -f])


def horizontal_dir(cam_pos, c) -> np.ndarray:
    """Unit horizontal vector from a camera position to c (for the agentview: the family's u)."""
    d = np.asarray(c, float)[:2] - np.asarray(cam_pos, float)[:2]; n = np.linalg.norm(d)
    if n < 1e-9:
        raise ValueError("the camera is above c: no horizontal viewing direction")
    return np.array([d[0] / n, d[1] / n, 0.0])


def _pose_toward(target, d_h, elevation_deg, distance) -> tuple:
    """Camera `distance` from target along a viewing line of horizontal direction d_h (toward the target) raised by elevation_deg."""
    th = np.radians(elevation_deg); target = np.asarray(target, float)
    pos = target - distance * np.cos(th) * np.asarray(d_h, float) + np.array([0.0, 0.0, distance * np.sin(th)])
    return pos, rot_to_quat(look_at(pos, target, UP))


def camera_pose(c, u, spec: ViewSpec) -> tuple:
    """(pos, quat wxyz) of a family view of the object with estimated centre c, u the agentview's horizontal viewing direction."""
    c = np.asarray(c, float); u = np.asarray(u, float)
    if spec.azimuth_deg is None:                                   # top-down: straight above c; the image's up along u
        pos = c + np.array([0.0, 0.0, spec.distance])
        return pos, rot_to_quat(look_at(pos, c, u))
    phi = np.radians(spec.azimuth_deg); cph, sph = np.cos(phi), np.sin(phi)
    ru = np.array([cph * u[0] - sph * u[1], sph * u[0] + cph * u[1], 0.0])        # R(phi) u: the viewing direction's horizontal part
    return _pose_toward(c, ru, spec.elevation_deg, spec.distance)


def candidate_views(cands: list, u) -> list:
    """A-S, A-S2, A-C, A-C2 for a doubt's candidates ({"center": [x, y(, z)], ...}): with two or more, look at the midpoint of the two farthest
    apart along the horizontal directions perpendicular to their line, first from the side nearer the robot (the one opposite the agentview,
    d . u < 0: A-S, A-C) and then from the mirrored side (A-S2, A-C2); with one candidate, the S180 / S0 / C180 / C0 family views of it
    (`same_as` names them). The target height is the candidates' z when given, else 0.47 (the table's objects). The mirrored side exists
    because the two-state smoke found the robot-side view unreachable for objects near the base."""
    if not cands:
        return []
    pts = [np.asarray(c["center"], float) for c in cands]
    z = float(np.mean([p[2] for p in pts if len(p) > 2])) if any(len(p) > 2 for p in pts) else 0.47
    u = np.asarray(u, float); out = []
    fam = {v.name: v for v in FAMILY}
    if len(pts) == 1 or max(np.linalg.norm(pts[i][:2] - pts[j][:2]) for i in range(len(pts)) for j in range(i + 1, len(pts))) < 1e-6:
        c = np.array([pts[0][0], pts[0][1], z])
        for spec, robot_side, mirrored in zip(A_SPECS, ("S180", "C180"), ("S0", "C0")):
            for name, same in ((spec.name, robot_side), (spec.name + "2", mirrored)):
                pos, q = camera_pose(c, u, fam[same])
                out.append({"name": name, "cam_pos": pos, "cam_quat": q, "c1": c, "c2": None, "same_as": same})
        return out
    i, j = max(((i, j) for i in range(len(pts)) for j in range(i + 1, len(pts))), key=lambda ij: np.linalg.norm(pts[ij[0]][:2] - pts[ij[1]][:2]))
    c1, c2 = np.array([pts[i][0], pts[i][1], z]), np.array([pts[j][0], pts[j][1], z]); m = (c1 + c2) / 2.0
    line = (c2 - c1)[:2]; line = line / np.linalg.norm(line)
    perp = np.array([-line[1], line[0], 0.0])
    d_h = perp if float(np.dot(perp, u)) < 0.0 else -perp          # viewing direction pointing against u: the camera sits on the robot's side
    for spec in A_SPECS:
        for name, d in ((spec.name, d_h), (spec.name + "2", -d_h)):
            pos, q = _pose_toward(m, d, spec.elevation_deg, spec.distance)
            out.append({"name": name, "cam_pos": pos, "cam_quat": q, "c1": c1, "c2": c2, "same_as": None})
    return out


def hand_pose_from_camera(cam_pos, cam_quat, roll_deg: float = 0.0) -> tuple:
    """The hand pose that puts the wrist camera at (cam_pos, cam_quat) after rolling the camera about its viewing axis by roll_deg."""
    Rc = quat_to_rot(cam_quat) @ Rot.from_euler("z", -np.radians(roll_deg)).as_matrix()   # the camera looks along its -z, so a right-handed roll about the viewing direction is -roll about the camera's z
    pm, qm = WRIST_MOUNT
    Rh = Rc @ quat_to_rot(qm).T
    return np.asarray(cam_pos, float) - Rh @ pm, rot_to_quat(Rh)


def camera_from_hand(hand_pos, hand_quat) -> tuple:
    """Where the wrist camera is for a hand pose (the forward map of the mount; tests and probes)."""
    Rh = quat_to_rot(hand_quat); pm, qm = WRIST_MOUNT
    return np.asarray(hand_pos, float) + Rh @ pm, rot_to_quat(Rh @ quat_to_rot(qm))


def _pairs(res) -> list:
    return [[str(a), str(b), float(d)] for a, b, d in list(res.pairs)[:5]]


def reachability(kin, world, cam_pos, cam_quat, ctx_est, ctx_true, rolls=ROLLS_DEG) -> dict:
    """Can the wrist camera take this viewing pose. Over the rolls about the viewing axis (a positive roll_deg is a right-handed rotation
    about the viewing direction, the hand's +z) and the IK seeds, the first configuration that meets the planner's thresholds and is free
    against the planning state (ctx_est) makes the view available; it is then also checked against the true state (evaluation). Without
    any accepted IK solution: ik_ok False. With solutions but none free: the first solution, available False, the truth check not made (None)."""
    first = None; n_ik = 0
    for roll in rolls:
        hp, hq = hand_pose_from_camera(cam_pos, cam_quat, roll)
        for init in [None] + list(kin.SEEDS):
            r = kin.ik_hand(hp, hq, init=init); n_ik += 1
            if not (r.pos_err < IK_POS_TOL and r.ang_err_deg < IK_ANG_TOL_DEG and kin.within_limits(r.q)):
                continue
            ce = world.check(r.q, ctx_est)
            rec = {"ik_ok": True, "available": False, "roll_deg": float(roll), "q": [float(v) for v in r.q], "pos_err": float(r.pos_err),
                   "ang_err": float(r.ang_err_deg), "free_est": bool(ce.free), "pairs_est": _pairs(ce), "free_true": None, "pairs_true": [], "n_ik": n_ik}
            if first is None:
                first = rec
            if ce.free:
                ct = world.check(r.q, ctx_true)
                rec.update({"available": True, "free_true": bool(ct.free), "pairs_true": _pairs(ct), "n_ik": n_ik})
                return rec
    if first is not None:
        first["n_ik"] = n_ik
        return first
    return {"ik_ok": False, "available": False, "roll_deg": None, "q": None, "pos_err": None, "ang_err": None, "free_est": None, "pairs_est": [],
            "free_true": None, "pairs_true": [], "n_ik": n_ik}


class PosedWristCapture:
    """Render the real wrist camera with the arm posed at a configuration, without stepping physics. The simulator state saved on entry
    is restored on exit, so the scene's objects and the controller are exactly as before."""

    def __init__(self, scene):
        self.scene, self._snap = scene, None

    def __enter__(self):
        self._snap = self.scene.snapshot()
        return self

    def capture(self, q, scale: int = 1, W: int = 800, H: int = 512):
        import mujoco
        from cap_pilot.perception import capture
        d = self.scene.data
        d.qpos[self.scene.jadr] = np.asarray(q, float)
        d.qpos[self.scene.finger_adr] = [0.04, -0.04]
        mujoco.mj_forward(self.scene.model, d)
        return capture(self.scene, WRIST_CAM, W * scale, H * scale, seg=False)

    def __exit__(self, *exc):
        self.scene.restore(self._snap)
        return False


class VirtualCamera:
    """A world-attached spare camera moved to a pose, with the wrist camera's field of view: the frame a wrist camera would see at a pose
    the arm cannot take (no fingers, no arm). The camera's model fields are restored on exit."""

    def __init__(self, scene, cam: str = "sideview", fovy: float = WRIST_FOVY):
        import mujoco
        self.scene, self.cam, self.fovy = scene, cam, float(fovy)
        self.cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
        if self.cid < 0 or scene.model.cam_bodyid[self.cid] != 0:
            raise ValueError(f"{cam!r} is not a world-attached camera of the model")
        self._saved = None

    def __enter__(self):
        m = self.scene.model
        self._saved = (m.cam_pos[self.cid].copy(), m.cam_quat[self.cid].copy(), float(m.cam_fovy[self.cid]))
        return self

    def capture(self, pos, quat, scale: int = 1, W: int = 800, H: int = 512):
        import mujoco
        from cap_pilot.perception import capture
        m = self.scene.model
        m.cam_pos[self.cid] = np.asarray(pos, float); m.cam_quat[self.cid] = np.asarray(quat, float); m.cam_fovy[self.cid] = self.fovy
        mujoco.mj_forward(m, self.scene.data)
        return capture(self.scene, self.cam, W * scale, H * scale, seg=False)

    def __exit__(self, *exc):
        import mujoco
        m = self.scene.model
        m.cam_pos[self.cid], m.cam_quat[self.cid], m.cam_fovy[self.cid] = self._saved
        mujoco.mj_forward(m, self.scene.data)
        return False
