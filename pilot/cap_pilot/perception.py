"""ASPIRE's get_object_pose pipeline reproduced in-process: SAM3 masks -> depth points -> two-view merge -> DBSCAN -> open3d OBB.

Pure helpers first (no scene, no server); the scene-facing capture, Sam3Client and PoseEstimator follow."""
from __future__ import annotations
import time
from dataclasses import dataclass, field
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from cap_pilot.layouts import spec

PROMPTS = {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}
WORKING = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")
BOX_OBJECTS = ("cream_cheese_1",)
CAMS = ("agentview", "robot0_eye_in_hand")
VIEWS = ("multiview", "agentview", "wrist")
GROSS_ERR_M = 0.03
MERGE_THRESH_M = 0.01
MIN_POINTS = 10
OPENCV_FROM_MUJOCO = np.diag([1.0, -1.0, -1.0])     # MuJoCo camera (looks along -z, y up) -> OpenCV (z forward, y down)
MJOBJ_GEOM = 5


def intrinsics(fovy_deg: float, W: int, H: int) -> np.ndarray:
    f = 0.5 * H / np.tan(np.radians(fovy_deg) / 2.0)
    return np.array([[f, 0.0, 0.5 * W], [0.0, f, 0.5 * H], [0.0, 0.0, 1.0]])


def deproject(depth: np.ndarray, K: np.ndarray) -> np.ndarray:
    """One camera-frame point per pixel, row-major, OpenCV axes (x right, y down, z forward)."""
    H, W = depth.shape
    u, v = np.meshgrid(np.arange(W), np.arange(H), indexing="xy")
    z = depth.reshape(-1).astype(np.float64)
    x = (u.reshape(-1) - K[0, 2]) * z / K[0, 0]
    y = (v.reshape(-1) - K[1, 2]) * z / K[1, 1]
    return np.stack([x, y, z], axis=-1)


def project(pts_cam: np.ndarray, K: np.ndarray) -> np.ndarray:
    u = K[0, 0] * pts_cam[:, 0] / pts_cam[:, 2] + K[0, 2]
    v = K[1, 1] * pts_cam[:, 1] / pts_cam[:, 2] + K[1, 2]
    return np.stack([u, v], axis=-1)


def to_world(pts_cam: np.ndarray, R_cv: np.ndarray, t: np.ndarray) -> np.ndarray:
    return pts_cam @ np.asarray(R_cv).T + np.asarray(t)


def best_result(results: list) -> tuple:
    """ASPIRE takes the maximum-score SAM3 result. Returns (mask, score, score_gap); gap = best minus second best."""
    if not results:
        return None, 0.0, 0.0
    order = sorted(results, key=lambda r: r["score"], reverse=True)
    best = order[0]
    gap = float(best["score"]) - (float(order[1]["score"]) if len(order) > 1 else 0.0)
    return np.asarray(best["mask"], dtype=bool), float(best["score"]), float(gap)


def merge_views(pts_agent, pts_wrist, score_agent: float, score_wrist: float, thresh: float = MERGE_THRESH_M):
    """ASPIRE's rule: union when any agent point lies within `thresh` of a wrist point, else the higher-score view."""
    pa = np.asarray(pts_agent, dtype=np.float64).reshape(-1, 3)
    pw = np.asarray(pts_wrist, dtype=np.float64).reshape(-1, 3)
    if len(pa) and len(pw):
        if cKDTree(pw).query(pa, k=1)[0].min() < thresh:
            return np.concatenate([pa, pw]), "union"
        return (pw, "wrist") if score_wrist > score_agent else (pa, "agent")
    if len(pw):
        return pw, "wrist"
    return pa, "agent"


@dataclass
class OBB:
    center: np.ndarray
    R: np.ndarray
    extent: np.ndarray
    n_points: int
    points: np.ndarray | None = None     # the cleaned cloud the box was fitted to


def fit_obb(pts, rng) -> OBB | None:
    """DBSCAN (every cluster with >= 10 points survives), 0.1 mm jitter, statistical outlier removal, open3d OBB."""
    from sklearn.cluster import DBSCAN
    import open3d as o3d
    pts = np.asarray(pts, dtype=np.float64).reshape(-1, 3)
    if len(pts) < MIN_POINTS:
        return None
    labels = DBSCAN(eps=0.005, min_samples=MIN_POINTS).fit_predict(pts)
    kept = pts[labels != -1]
    if len(kept) < MIN_POINTS:
        return None
    kept = kept + rng.normal(0.0, 1e-4, kept.shape)
    pc = o3d.geometry.PointCloud()
    pc.points = o3d.utility.Vector3dVector(kept)
    pc, _ = pc.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    if len(pc.points) < MIN_POINTS:
        return None
    try:
        obb = pc.get_oriented_bounding_box()
    except RuntimeError:
        return None
    return OBB(np.asarray(obb.center, float).copy(), np.asarray(obb.R, float).copy(), np.asarray(obb.extent, float).copy(), int(len(pc.points)),
               np.asarray(pc.points, float).copy())


def yaw_from_obb(obb: OBB) -> float:
    """Angle in [0, pi) of the box axis with the largest horizontal extent (the footprint's long side)."""
    best, yaw = -1.0, 0.0
    for i in range(3):
        ax = obb.R[:, i]
        h = float(np.hypot(ax[0], ax[1]) * obb.extent[i])
        if h > best:
            best, yaw = h, float(np.arctan2(ax[1], ax[0]))
    return float(yaw % np.pi)


def truth_mask(seg: np.ndarray, geom_ids) -> np.ndarray:
    return (seg[..., 0] == MJOBJ_GEOM) & np.isin(seg[..., 1], np.asarray(list(geom_ids)))


def mask_iou(a: np.ndarray, b: np.ndarray) -> float:
    u = int((a | b).sum())
    return float((a & b).sum() / u) if u else 0.0


def max_footprint(name: str) -> float:
    return float(2.0 * max(spec(name).half_xy))


@dataclass
class ObjectEstimate:
    name: str
    view: str
    center: np.ndarray | None = None
    yaw: float | None = None
    R: np.ndarray | None = None
    extent: np.ndarray | None = None
    n_points: int = 0
    scores: dict = field(default_factory=dict)
    score_gap: dict = field(default_factory=dict)
    mask_px: dict = field(default_factory=dict)
    merge_mode: str = "none"
    failed: bool = True
    reason: str = ""
    time_s: float = 0.0
    points: np.ndarray | None = None          # cleaned cloud (not serialised)
    cam_xyz: dict = field(default_factory=dict) # camera positions of the captured frames
    center_raw: np.ndarray | None = None      # centre before any correction (set by the harness)
    shape: object = None                      # amodal.ShapeFeatures (set by the harness)
    corr_info: dict | None = None             # corrector output for this estimate (set by the harness)
    grounding: dict = field(default_factory=dict)   # per camera: how the mask was obtained (perception.CamGrounding.to_dict())

    def to_dict(self) -> dict:
        return {"name": self.name, "view": self.view, "center": None if self.center is None else [float(v) for v in self.center],
                "yaw": None if self.yaw is None else float(self.yaw), "extent": None if self.extent is None else [float(v) for v in self.extent],
                "R": None if self.R is None else np.asarray(self.R).tolist(), "n_points": int(self.n_points),
                "scores": {k: float(v) for k, v in self.scores.items()}, "score_gap": {k: float(v) for k, v in self.score_gap.items()},
                "mask_px": {k: int(v) for k, v in self.mask_px.items()}, "merge_mode": self.merge_mode, "failed": bool(self.failed),
                "reason": self.reason, "time_s": float(self.time_s),
                "cam_xyz": {k: [float(x) for x in v] for k, v in self.cam_xyz.items()},
                "center_raw": None if self.center_raw is None else [float(v) for v in self.center_raw],
                "shape": None if self.shape is None else self.shape.to_dict(), "corr_info": self.corr_info,
                "grounding": self.grounding}


def principal_camera(est: "ObjectEstimate") -> str:
    """The camera whose view dominates the cloud: the wrist camera for wrist-only estimates, the agentview otherwise."""
    return "robot0_eye_in_hand" if est.merge_mode == "wrist" else "agentview"


def self_signals(est: ObjectEstimate, max_footprint_m: float) -> dict:
    """What the agent can see of its own estimate. Never truth-derived."""
    ext_h = 0.0
    if est.extent is not None and est.R is not None:
        ext_h = max(float(np.hypot(est.R[0, i], est.R[1, i]) * est.extent[i]) for i in range(3))
    return {"p_score_agent": float(est.scores.get("agentview", 0.0)), "p_score_wrist": float(est.scores.get("robot0_eye_in_hand", 0.0)),
            "p_score_gap": float(max(est.score_gap.values())) if est.score_gap else 0.0, "p_n_points": float(est.n_points),
            "p_extent_ratio": float(ext_h / max_footprint_m) if max_footprint_m > 0 else 0.0,
            "p_merge_mode": {"agent": 0.0, "wrist": 1.0, "union": 2.0}.get(est.merge_mode, 0.0), "p_failed": float(bool(est.failed))}


# ---------------------------------------------------------------------- scene-facing part
import base64, io
import requests
from PIL import Image


class PerceptionUnavailable(RuntimeError):
    """The SAM3 service cannot be reached: fail fast instead of ASPIRE's silent [] after a retry storm."""


@dataclass
class CameraFrame:
    name: str
    rgb: np.ndarray
    depth: np.ndarray
    seg: np.ndarray | None
    K: np.ndarray
    R_cv: np.ndarray
    t: np.ndarray
    _pts: np.ndarray | None = None

    def points_world(self) -> np.ndarray:
        if self._pts is None:
            self._pts = to_world(deproject(self.depth, self.K), self.R_cv, self.t)
        return self._pts


def body_geoms(scene, name: str) -> list:
    bid = scene.objects[name].body_id
    return [g for g in range(scene.model.ngeom) if scene.model.geom_bodyid[g] == bid]


def capture(scene, cam: str, W: int = 800, H: int = 512, seg: bool = True) -> CameraFrame:
    import mujoco
    from robosuite.utils.camera_utils import get_real_depth_map
    cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
    rgb, d = scene.sim.render(camera_name=cam, width=W, height=H, depth=True)
    rgb = np.ascontiguousarray(rgb[::-1])
    depth = get_real_depth_map(scene.sim, np.ascontiguousarray(d[::-1])).astype(np.float32)
    seg_img = np.ascontiguousarray(scene.sim.render(camera_name=cam, width=W, height=H, segmentation=True)[::-1]) if seg else None
    K = intrinsics(float(scene.model.cam_fovy[cid]), W, H)
    R_cv = scene.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO
    return CameraFrame(cam, rgb, depth, seg_img, K, R_cv, scene.data.cam_xpos[cid].copy())


class Sam3Client:
    """ASPIRE's SAM3 FastAPI protocol (PNG in, uint8 masks out), with fast failure."""

    def __init__(self, url: str = "http://127.0.0.1:8114", timeout=(5.0, 120.0), transport=None):
        self.url, self.timeout, self.transport = url.rstrip("/"), timeout, transport      # transport: cap_pilot.replay (record / replay); None = live

    def alive(self) -> bool:
        if self.transport is not None:
            return self.transport.get_ok(self.url + "/health", 3.0)
        try:
            requests.get(self.url + "/health", timeout=3.0)      # 404 when alive (no such route), connection error when down
            return True
        except requests.RequestException:
            return False

    def _post(self, path: str, payload: dict) -> tuple:
        """(status code, JSON body or None); the live path is v1.1's request, the transport records or replays it."""
        if self.transport is not None:
            return self.transport.post(self.url + path, payload, self.timeout)
        r = requests.post(self.url + path, json=payload, timeout=self.timeout)
        return r.status_code, (r.json() if r.status_code == 200 else None)

    def segment(self, rgb: np.ndarray, prompt: str, cam: str | None = None) -> list:
        buf = io.BytesIO()
        Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB").save(buf, format="PNG")
        payload = {"image_base64": base64.b64encode(buf.getvalue()).decode("utf-8"), "text_prompt": prompt}
        try:
            status, body = self._post("/segment", payload)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"SAM3 at {self.url}: {e}") from e
        if status != 200:
            return []                                               # inference error: ASPIRE returns no result
        out = []
        for item in body["results"]:
            mask = np.frombuffer(base64.b64decode(item["mask_base64"]), dtype=np.uint8).reshape(tuple(item["shape"])).astype(bool)
            out.append({"mask": mask, "box": item["box"], "score": float(item["score"]), "label": item["label"]})
        return out

    def segment_point(self, rgb: np.ndarray, xy) -> list:
        """SAM3's point prompt (ASPIRE's /segment_point): the three multimask outputs as [{"mask", "score"}], best score first; [] when none."""
        buf = io.BytesIO()
        Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB").save(buf, format="PNG")
        payload = {"image_base64": base64.b64encode(buf.getvalue()).decode("utf-8"), "point_coords": [float(xy[0]), float(xy[1])]}
        try:
            status, d = self._post("/segment_point", payload)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"SAM3 at {self.url}: {e}") from e
        if status != 200:
            return []
        shape = tuple(int(v) for v in (d.get("masks_shape") or (0, 0, 0)))
        if not d.get("masks_base64") or len(shape) != 3 or shape[0] == 0:
            return []
        masks = np.frombuffer(base64.b64decode(d["masks_base64"]), dtype=np.dtype(d.get("masks_dtype", "uint8"))).reshape(shape)
        return [{"mask": np.asarray(m).astype(bool), "score": float(s)} for m, s in zip(masks, d["scores"])]


@dataclass
class CamGrounding:
    """How one camera's mask was obtained. used: text | point | text_fallback (no point or no point mask) | none (strict: no cloud) |
    point_instance (hybrid: the text instance under Molmo's point). flag (hybrid): None | point_outside_text | no_point."""
    used: str
    point: tuple | None = None       # pixel in the 1x frame handed to SAM3
    point_hi: tuple | None = None    # pixel in the Molmo frame when that frame was larger
    raw: str = ""                    # Molmo's answer text
    latency_s: float = 0.0
    rule: str | None = None
    n_masks: int = 0
    mask_scores: list = field(default_factory=list)
    mask_px: list = field(default_factory=list)
    n_instances: int = 0             # hybrid: text instances returned for the prompt
    instance_index: int | None = None   # hybrid: rank (by score, 0 = top) of the instance used; None when the mask is not a text instance
    flag: str | None = None          # hybrid: why the instance under the point was not used

    def to_dict(self) -> dict:
        return {"used": self.used, "point": None if self.point is None else [int(self.point[0]), int(self.point[1])],
                "point_hi": None if self.point_hi is None else [int(self.point_hi[0]), int(self.point_hi[1])], "raw": self.raw,
                "latency_s": float(self.latency_s), "rule": self.rule, "n_masks": int(self.n_masks),
                "mask_scores": [float(s) for s in self.mask_scores], "mask_px": [int(p) for p in self.mask_px],
                "n_instances": int(self.n_instances), "instance_index": (None if self.instance_index is None else int(self.instance_index)), "flag": self.flag}


class GroundedMasks(dict):
    """{cam: (mask, score, gap, dt)} as estimate_from_masks consumes it, carrying how each mask was obtained."""
    def __init__(self, masks: dict, grounding: dict):
        super().__init__(masks)
        self.grounding = dict(grounding)


class TextGrounder:
    """Today's grounding: SAM3 text prompt, maximum-score result (ASPIRE's fallback path)."""
    name, scale = "text", 1

    def __init__(self, sam3):
        self.sam3, self.last = sam3, {}

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> dict:
        out, self.last = {}, {}
        for cam, fr in frames.items():
            t0 = time.time()
            mask, score, gap = best_result(self.sam3.segment(fr.rgb, prompt, cam=cam))
            dt = time.time() - t0
            out[cam] = (mask, score, gap, dt)
            self.last[cam] = CamGrounding("text", latency_s=dt)
        return GroundedMasks(out, {cam: g.to_dict() for cam, g in self.last.items()})


class PoseEstimator:
    mode = "sam3_obb"

    def __init__(self, scene, client, prompts: dict | None = None, W: int = 800, H: int = 512, seed: int = 0, grounder=None):
        if prompts is None:
            prompts = getattr(getattr(scene, "config", None), "prompts", PROMPTS)
        self.scene, self.client, self.prompts, self.W, self.H = scene, client, dict(prompts), W, H
        self.rng = np.random.default_rng(seed)
        self.grounder = grounder if grounder is not None else TextGrounder(client)

    def capture_views(self, cams=CAMS, seg: bool = False, scale: int = 1) -> dict:
        return {c: capture(self.scene, c, self.W * scale, self.H * scale, seg) for c in cams}

    def masks(self, frames: dict, name: str, frames_hi: dict | None = None) -> dict:
        return self.grounder.masks(frames, self.prompts[name], frames_hi)

    def estimate_from_masks(self, frames: dict, name: str, masks: dict, view: str) -> ObjectEstimate:
        t0 = time.time()
        est = ObjectEstimate(name=name, view=view)
        est.cam_xyz = {cam: np.asarray(fr.t, float).tolist() for cam, fr in frames.items()}
        est.grounding = dict(getattr(masks, "grounding", {}))
        clouds = {}
        for cam, (mask, score, gap, dt) in masks.items():
            est.scores[cam], est.score_gap[cam] = float(score), float(gap)
            est.mask_px[cam] = int(mask.sum()) if mask is not None else 0
            if mask is not None and mask.any():
                clouds[cam] = frames[cam].points_world()[mask.ravel()]
        a = clouds.get("agentview", np.zeros((0, 3))); w = clouds.get("robot0_eye_in_hand", np.zeros((0, 3)))
        if view == "agentview":
            pts, mode = a, "agent"
        elif view == "wrist":
            pts, mode = w, "wrist"
        else:
            pts, mode = merge_views(a, w, est.scores.get("agentview", 0.0), est.scores.get("robot0_eye_in_hand", 0.0))
        est.merge_mode = mode
        obb = fit_obb(pts, self.rng) if len(pts) else None
        if obb is None:
            est.failed, est.reason = True, ("no_mask" if not len(pts) else "too_few_points")
        else:
            est.center, est.R, est.extent, est.n_points, est.points = obb.center, obb.R, obb.extent, obb.n_points, obb.points
            est.yaw, est.failed = yaw_from_obb(obb), False
        est.time_s = time.time() - t0 + sum(m[3] for m in masks.values())
        return est

    def _frames_hi(self, frames_hi, supplied: bool):
        """The larger frames a 2x grounder needs: the caller's, or rendered now when this call rendered the 1x frames too."""
        scale = int(getattr(self.grounder, "scale", 1))
        if frames_hi is not None or scale <= 1:
            return frames_hi
        if supplied:
            raise ValueError(f"{scale}x grounder needs frames_hi for caller-supplied frames")
        return self.capture_views(seg=False, scale=scale)

    def estimate(self, names, view: str = "multiview", frames: dict | None = None, frames_hi: dict | None = None) -> dict:
        supplied = frames is not None
        frames = frames or self.capture_views(seg=False)
        frames_hi = self._frames_hi(frames_hi, supplied)
        return {n: self.estimate_from_masks(frames, n, self.masks(frames, n, frames_hi), view) for n in names}

    def estimate_with_fallback(self, names, view: str = "multiview", frames: dict | None = None, frames_hi: dict | None = None) -> dict:
        """Per object: the configured view, then the other views in VIEWS order, until one succeeds."""
        supplied = frames is not None
        frames = frames or self.capture_views(seg=False)
        frames_hi = self._frames_hi(frames_hi, supplied)
        order = [view] + [v for v in VIEWS if v != view]
        out = {}
        for n in names:
            masks = self.masks(frames, n, frames_hi)
            e = None
            for v in order:
                e = self.estimate_from_masks(frames, n, masks, v)
                if not e.failed:
                    break
            out[n] = e
        return out


# ---------------------------------------------------------------------- estimate -> planning state
def _q_to_rot(q_wxyz) -> Rot:
    q = np.asarray(q_wxyz, dtype=float)
    return Rot.from_quat([q[1], q[2], q[3], q[0]])


def _rot_to_q(r: Rot) -> np.ndarray:
    x, y, z, w = r.as_quat()
    return np.array([w, x, y, z])


def estimate_to_state(true_state, estimates: dict, canonical: dict, fallback: dict | None = None, box_like=BOX_OBJECTS):
    """xy from the estimate, z and tilt from the truth; yaw from the box for BOX_OBJECTS, from the truth for cans.
    A failed estimate falls back to `fallback[name]` (a previous (p, q)); otherwise the object is listed in info['failed']
    and keeps the true pose only as a placeholder (the caller must not plan on it)."""
    poses = dict(true_state.poses)
    info = {"source": {}, "failed": []}
    for name, est in estimates.items():
        p, q = poses[name]
        if est is not None and not est.failed and est.center is not None:
            if name in box_like and est.yaw is not None:
                q_new = _rot_to_q(Rot.from_euler("z", float(est.yaw)) * _q_to_rot(canonical[name]))
            else:
                q_new = np.asarray(q, float).copy()
            poses[name] = (np.array([est.center[0], est.center[1], p[2]], dtype=float), q_new)
            info["source"][name] = est.view
        elif fallback is not None and name in fallback:
            poses[name] = (np.asarray(fallback[name][0], float).copy(), np.asarray(fallback[name][1], float).copy())
            info["source"][name] = "fallback"
        else:
            info["failed"].append(name)
            info["source"][name] = "none"
    return type(true_state)(poses, np.asarray(true_state.robot_q, float).copy()), info
