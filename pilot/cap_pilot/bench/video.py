"""Pipeline video recorder (bench plan, user's request 2026-10-11 evening): captures what one episode of the agent saw, decided, planned and did,
so `scripts/compose_pipeline_video.py` can render it as a video. Rendering only: the recorder never changes the simulator's state or the agent's inputs.
The truth it stores (world poses for the viewer's map) is labelled as such and goes only into the video directory, never into agent rows."""
from __future__ import annotations
import json
import os
import numpy as np

HOME = ("agentview", "robot0_eye_in_hand")
COLORS = ["#d9822b", "#2b7bd9", "#3aa655", "#8e5bd9", "#c0392b", "#16a085", "#7f8c8d", "#d35400"]


def camera_geometry(scene, cam: str, size: int):
    """K, world-from-camera rotation (OpenCV convention) and camera position for a square render of `size` pixels (as perception.capture does)."""
    import mujoco
    from cap_pilot.perception import intrinsics, OPENCV_FROM_MUJOCO
    cid = mujoco.mj_name2id(scene.model, mujoco.mjtObj.mjOBJ_CAMERA, cam)
    K = intrinsics(float(scene.model.cam_fovy[cid]), size, size)
    R_cv = scene.data.cam_xmat[cid].reshape(3, 3) @ OPENCV_FROM_MUJOCO
    return K, R_cv, scene.data.cam_xpos[cid].copy()


def project_world(points, K, R_cv, t):
    """World points -> pixel (u, v) and a mask of the points in front of the camera."""
    p = np.asarray(points, float).reshape(-1, 3)
    cam = (R_cv.T @ (p - t).T).T
    ok = cam[:, 2] > 1e-6
    uv = np.full((len(p), 2), np.nan)
    if ok.any():
        uv[ok, 0] = K[0, 0] * cam[ok, 0] / cam[ok, 2] + K[0, 2]
        uv[ok, 1] = K[1, 1] * cam[ok, 1] / cam[ok, 2] + K[1, 2]
    return uv, ok


class VideoRecorder:
    def __init__(self, scene, out_dir: str, size: int = 640, every: int = 2):
        self.scene, self.out, self.size, self.every = scene, out_dir, int(size), int(every)
        os.makedirs(self.out, exist_ok=True)
        self.data = {"size": size, "perception": [], "plan_choice": None, "steps": [], "outcome": None, "truth_map": None, "execution": []}
        self._n_steps = 0
        self._frames = []

    # ---------------------------------------------------------------- perception snapshots
    def snapshot_perception(self, label: str, belief, working: list, cams=HOME) -> None:
        """The home views at display resolution with the belief's candidates projected into them, and the belief's summary."""
        entry = {"label": label, "images": {}, "objects": []}
        for cam in cams:
            rgb = self.scene.render(cam, self.size)
            K, R, t = camera_geometry(self.scene, cam, self.size)
            fn = f"{label}_{cam}.png"
            _save_png(os.path.join(self.out, fn), rgb)
            entry["images"][cam] = {"file": fn, "K": K.tolist(), "R_cv": R.tolist(), "t": t.tolist()}
        for i, name in enumerate(working):
            ob = belief.objects.get(name)
            if ob is None:
                continue
            lead = ob.leader()[0]
            cands = []
            for c in ob.candidates:
                pts = None
                if getattr(c, "points", None) is not None:
                    arr = np.asarray(c.points, float).reshape(-1, 3)
                    if len(arr):
                        idx = np.linspace(0, len(arr) - 1, min(len(arr), 150)).astype(int); pts = arr[idx].tolist()
                cands.append({"id": c.id, "center": [float(v) for v in c.center], "extent": (None if c.extent is None else [float(v) for v in c.extent]),
                              "shape_bin": c.shape_bin, "camera": c.camera, "image_id": c.image_id, "leader": bool(lead is not None and c.id == lead.id),
                              "excluded": c.id in ob.excluded, "refuted": c.id in ob.refuted, "points": pts})
            entry["objects"].append({"name": name, "prompt": ob.prompt, "status": ob.status, "name_class": ob.name_class, "color": COLORS[i % len(COLORS)],
                                     "votes": dict(ob.votes), "human": ob.human, "candidates": cands})
        self.data["perception"].append(entry)

    # ---------------------------------------------------------------- the agent's records
    def record_plan_choice(self, plan_row_extra: dict, conclusions: dict | None = None) -> None:
        self.data["plan_choice"] = {"row": plan_row_extra, "conclusions": ({f"{k[0]}/{k[1]}": v for k, v in (conclusions or {}).items()})}

    def record_step(self, rec: dict, call_records: list) -> None:
        self.data["steps"].append({"rec": _jsonable(rec), "calls": [cr.d() for cr in call_records], "exec_frames": [self._n_steps, len(self._frames)]})

    def record_outcome(self, eval_row: dict) -> None:
        self.data["outcome"] = _jsonable(eval_row)

    def record_truth_map(self, truth_poses: dict, belief_poses: dict | None, basket_xy=None, target: str | None = None) -> None:
        """The viewer's top-down map: true poses (evaluation only, labelled) and the belief's leaders."""
        self.data["truth_map"] = {"truth": {k: [float(v) for v in p] for k, p in truth_poses.items()}, "belief": belief_poses, "basket_xy": basket_xy, "target": target}

    # ---------------------------------------------------------------- execution frames
    def frame_hook(self) -> None:
        """Called by Scene.step after every control step: an agentview render every `every` steps, with the hand height and the finger opening."""
        self._n_steps += 1
        if self._n_steps % self.every:
            return
        rgb = self.scene.render("agentview", self.size)
        hand = self.scene.hand_pose()[0]
        self._frames.append((self._n_steps, rgb, float(hand[2]), float(self.scene.finger_opening())))

    def finalize(self) -> str:
        for i, (step, rgb, hz, fo) in enumerate(self._frames):
            fn = f"exec_{i:05d}.png"; _save_png(os.path.join(self.out, fn), rgb)
            self.data["execution"].append({"file": fn, "control_step": step, "hand_z": hz, "finger_opening": fo})
        self._frames = []
        p = os.path.join(self.out, "video_data.json")
        json.dump(self.data, open(p, "w"), indent=1)
        return p


def _save_png(path: str, rgb) -> None:
    from PIL import Image
    Image.fromarray(np.asarray(rgb, np.uint8)).save(path)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if hasattr(o, "to_dict"):
        return _jsonable(o.to_dict())
    if hasattr(o, "d") and callable(o.d):
        return _jsonable(o.d())
    if isinstance(o, (str, int, float, bool)) or o is None:
        return o
    return str(o)
