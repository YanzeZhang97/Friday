"""ASPIRE's VLM-pointing grounding beside the pilot's text-prompt grounding: Molmo points at the named object, SAM3 segments
at that pixel (get_object_3d_points_and_masks_from_language). Pure helpers first; the Molmo client and the grounders follow."""
from __future__ import annotations
import base64, io, time
from dataclasses import dataclass
import numpy as np
import requests
from PIL import Image
from cap_pilot.perception import PerceptionUnavailable, best_result, CamGrounding, GroundedMasks, TextGrounder

MOLMO_URL = "http://127.0.0.1:8122/v1"
MOLMO_MODEL = "allenai/Molmo2-8B"
RULES = ("max_score", "largest")
FALLBACKS = ("text", "none")


def parse_point(text: str, W: int, H: int):
    """ASPIRE's parsing (Molmo2 <points coords>, Molmo1 <point x y>, legacy, plain pairs), first point, as a pixel of a W x H image,
    clipped to the frame; None when the answer holds no point (e.g. "There are none.") or malformed coords (ASPIRE's parser raises)."""
    from aspire.sim.cap.integrations.vision.molmo import _parse_points
    try:
        pts, norm = _parse_points(text or "")
    except (ValueError, IndexError):
        return None
    if not pts:
        return None
    x, y = pts[0]
    return (min(max(int(x / norm * W), 0), W - 1), min(max(int(y / norm * H), 0), H - 1))


def scale_point(xy, factor: float):
    """A point found in an image `factor` times larger than the base frame, mapped to the base frame."""
    return None if xy is None else (int(round(xy[0] / factor)), int(round(xy[1] / factor)))


def choose_mask(results: list, rule: str) -> tuple:
    """(mask, score, gap) from SAM3's point-prompt outputs. max_score: ASPIRE's choice; largest: the mask with most pixels, the
    whole object rather than a part. gap = best minus second score, by score, as for text masks."""
    if rule not in RULES:
        raise ValueError(f"unknown mask rule {rule!r}; one of {RULES}")
    if not results:
        return None, 0.0, 0.0
    by_score = sorted(results, key=lambda r: float(r["score"]), reverse=True)
    gap = float(by_score[0]["score"]) - (float(by_score[1]["score"]) if len(by_score) > 1 else 0.0)
    pick = by_score[0] if rule == "max_score" else max(results, key=lambda r: int(np.asarray(r["mask"], bool).sum()))
    return np.asarray(pick["mask"], dtype=bool), float(pick["score"]), gap


def point_in_mask(mask, xy):
    if mask is None or xy is None:
        return None
    x, y = int(xy[0]), int(xy[1]); H, W = mask.shape
    return bool(0 <= x < W and 0 <= y < H and mask[y, x])


def pixel_world(frame, xy) -> np.ndarray:
    """The world point under a pixel of a captured frame, through its depth image (clipped to the frame)."""
    H, W = frame.depth.shape
    x = min(max(int(xy[0]), 0), W - 1); y = min(max(int(xy[1]), 0), H - 1)
    return frame.points_world().reshape(H, W, 3)[y, x].copy()


def landing(xy, truth_xy: dict, own: str, tol: float = 0.03) -> str:
    """Which body a planar point lies on: `own` when within tol of it, else the nearest other body within tol, else '<nowhere>'."""
    if xy is None:
        return "<none>"
    p = np.asarray(xy, float)[:2]
    d = {n: float(np.linalg.norm(p - np.asarray(t, float)[:2])) for n, t in truth_xy.items()}
    if own in d and d[own] < tol:
        return own
    n = min(d, key=d.get)
    return n if d[n] < tol else "<nowhere>"


@dataclass
class PointAnswer:
    xy: tuple | None
    raw: str
    latency_s: float


class MolmoClient:
    """ASPIRE's Molmo pointing call on the vLLM OpenAI endpoint: "Point at {prompt}", greedy, first point."""

    def __init__(self, url: str = MOLMO_URL, model: str = MOLMO_MODEL, timeout=(5.0, 120.0), transport=None):
        self.url, self.model, self.timeout, self.transport = url.rstrip("/"), model, timeout, transport

    def alive(self) -> bool:
        if self.transport is not None:
            return self.transport.get_ok(self.url + "/models", 3.0, want=200)
        try:
            return requests.get(self.url + "/models", timeout=3.0).status_code == 200
        except requests.RequestException:
            return False

    def _post(self, path: str, payload: dict) -> tuple:
        if self.transport is not None:
            return self.transport.post(self.url + path, payload, self.timeout)
        r = requests.post(self.url + path, json=payload, timeout=self.timeout)
        return r.status_code, (r.json() if r.status_code == 200 else None)

    def point(self, rgb, prompt: str) -> PointAnswer:
        img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); W, H = img.size
        buf = io.BytesIO(); img.save(buf, format="PNG")
        payload = {"model": self.model,
                   "messages": [{"role": "user", "content": [{"type": "text", "text": f"Point at {prompt}"},
                                                             {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
                   "max_tokens": 1024, "temperature": 0.0, "stop": ["<|endoftext|>"]}
        t0 = time.time()
        try:
            status, body = self._post("/chat/completions", payload)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"Molmo at {self.url}: {e}") from e
        dt = time.time() - t0                                       # the call alone: parse_point's first-use ASPIRE import is not latency
        text = ""
        if status == 200:
            text = ((body.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return PointAnswer(parse_point(text, W, H), text, dt)


class PointGrounder:
    """ASPIRE's grounding: Molmo points at the object in each camera, SAM3 segments at the point. `rule` picks among SAM3's three
    masks; `fallback` is ASPIRE's (`text`: that camera's text mask when there is no point or no point mask) or `none` (strict:
    that camera contributes no cloud); `scale` > 1 hands Molmo a larger render of the same view and maps the point back."""

    def __init__(self, molmo, sam3, rule: str = "largest", fallback: str = "text", scale: int = 1):
        if rule not in RULES or fallback not in FALLBACKS or int(scale) < 1:
            raise ValueError(f"rule {rule!r}, fallback {fallback!r}, scale {scale!r}")
        self.molmo, self.sam3, self.rule, self.fallback, self.scale = molmo, sam3, rule, fallback, int(scale)
        self.last = {}

    @property
    def name(self) -> str:
        return "point" + ("" if self.scale == 1 else f"{self.scale}x") + ("_whole" if self.rule == "largest" else "") + ("_strict" if self.fallback == "none" else "")

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> dict:
        if self.scale > 1:
            for cam, fr in frames.items():
                want = (self.scale * fr.rgb.shape[0], self.scale * fr.rgb.shape[1])
                if not frames_hi or cam not in frames_hi or frames_hi[cam].rgb.shape[:2] != want:
                    raise ValueError(f"{self.name} needs frames_hi rendered at {self.scale}x ({want[1]}x{want[0]} for {cam!r})")
        out, self.last = {}, {}
        for cam, fr in frames.items():
            t0 = time.time()
            src = frames_hi[cam] if self.scale > 1 else fr
            ans = self.molmo.point(src.rgb, prompt)
            factor = src.rgb.shape[1] / fr.rgb.shape[1]
            xy = ans.xy if self.scale == 1 else scale_point(ans.xy, factor)
            if xy is not None:                                      # a point at the far edge of the 2x frame maps to x == W of the 1x frame
                xy = (min(xy[0], fr.rgb.shape[1] - 1), min(xy[1], fr.rgb.shape[0] - 1))
            info = CamGrounding("none", point=xy, point_hi=(ans.xy if self.scale > 1 else None), raw=ans.raw, rule=self.rule)
            results = self.sam3.segment_point(fr.rgb, xy) if xy is not None else []
            if results:
                mask, score, gap = choose_mask(results, self.rule)
                info.used, info.n_masks = "point", len(results)
                info.mask_scores = [float(r["score"]) for r in results]
                info.mask_px = [int(np.asarray(r["mask"], bool).sum()) for r in results]
            elif self.fallback == "text":
                mask, score, gap = best_result(self.sam3.segment(fr.rgb, prompt, cam=cam))
                info.used = "text_fallback"
            else:
                mask, score, gap = None, 0.0, 0.0
            info.latency_s = time.time() - t0
            out[cam] = (mask, score, gap, info.latency_s)
            self.last[cam] = info
        return GroundedMasks(out, {cam: g.to_dict() for cam, g in self.last.items()})


def instance_containing(results: list, xy):
    """(rank, result) of the highest-scored SAM3 text instance whose mask holds the pixel, rank into the results sorted by score descending;
    (None, None) when no instance holds it, there are none, or there is no point."""
    if xy is None or not results:
        return None, None
    order = sorted(results, key=lambda r: float(r["score"]), reverse=True)
    for rank, r in enumerate(order):
        if point_in_mask(np.asarray(r["mask"], bool), xy):
            return rank, r
    return None, None


@dataclass
class CamChoice:
    mask: np.ndarray | None
    score: float
    gap: float
    info: CamGrounding
    text: list                       # the text instances, sorted by score descending
    point_results: list | None       # SAM3's point-prompt masks when they were asked for, else None


class HybridGrounder:
    """Design D (observe subtask): Molmo's identity on SAM3's whole text masks. Per camera, the text prompt's instances and Molmo's point on a
    `scale`x render; the mask is the highest-scored instance holding the point. No instance holds it: the top-scored point-prompt mask at the
    point (flag point_outside_text; the top text instance if SAM3 returns no point mask). No point: the top-scored text instance (flag no_point)."""

    def __init__(self, molmo, sam3, scale: int = 2):
        if int(scale) < 1:
            raise ValueError(f"scale {scale!r}")
        self.molmo, self.sam3, self.scale = molmo, sam3, int(scale)
        self.last = {}

    @property
    def name(self) -> str:
        return "hybrid" + ("" if self.scale == 1 else f"{self.scale}x")

    def ground_camera(self, fr, src, prompt: str, cam: str) -> CamChoice:
        """One camera: fr is the 1x frame (SAM3, depth), src the frame Molmo sees (fr itself at scale 1)."""
        t0 = time.time()
        text = sorted(self.sam3.segment(fr.rgb, prompt, cam=cam), key=lambda r: float(r["score"]), reverse=True)
        top_mask, top_score, top_gap = best_result(text)
        ans = self.molmo.point(src.rgb, prompt)
        factor = src.rgb.shape[1] / fr.rgb.shape[1]
        xy = ans.xy if self.scale == 1 else scale_point(ans.xy, factor)
        if xy is not None:
            xy = (min(xy[0], fr.rgb.shape[1] - 1), min(xy[1], fr.rgb.shape[0] - 1))
        info = CamGrounding("text", point=xy, point_hi=(ans.xy if self.scale > 1 else None), raw=ans.raw, rule="instance", n_instances=len(text))
        point_results = None
        if xy is None:
            mask, score, gap = top_mask, top_score, top_gap
            info.flag, info.instance_index = "no_point", (0 if text else None)
        else:
            rank, inst = instance_containing(text, xy)
            if inst is not None:
                mask, score, gap = np.asarray(inst["mask"], bool), float(inst["score"]), top_gap
                info.used, info.instance_index = "point_instance", rank
            else:
                point_results = self.sam3.segment_point(fr.rgb, xy)
                info.flag = "point_outside_text"
                if point_results:
                    mask, score, gap = choose_mask(point_results, "max_score")
                    info.used, info.n_masks = "point", len(point_results)
                    info.mask_scores = [float(r["score"]) for r in point_results]
                    info.mask_px = [int(np.asarray(r["mask"], bool).sum()) for r in point_results]
                else:
                    mask, score, gap = top_mask, top_score, top_gap
                    info.used = "text_fallback"
        info.latency_s = time.time() - t0
        return CamChoice(mask, float(score), float(gap), info, text, point_results)

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> GroundedMasks:
        if self.scale > 1:
            for cam, fr in frames.items():
                want = (self.scale * fr.rgb.shape[0], self.scale * fr.rgb.shape[1])
                if not frames_hi or cam not in frames_hi or frames_hi[cam].rgb.shape[:2] != want:
                    raise ValueError(f"{self.name} needs frames_hi rendered at {self.scale}x ({want[1]}x{want[0]} for {cam!r})")
        out, self.last = {}, {}
        for cam, fr in frames.items():
            ch = self.ground_camera(fr, frames_hi[cam] if self.scale > 1 else fr, prompt, cam)
            out[cam] = (ch.mask, ch.score, ch.gap, ch.info.latency_s)
            self.last[cam] = ch.info
        return GroundedMasks(out, {cam: g.to_dict() for cam, g in self.last.items()})


GROUNDINGS = ("text", "point", "point_whole", "point2x", "point2x_whole", "point_whole_strict", "point2x_whole_strict", "hybrid2x")
_POINT_SPECS = {"point": ("max_score", "text", 1), "point_whole": ("largest", "text", 1), "point2x": ("max_score", "text", 2),
                "point2x_whole": ("largest", "text", 2), "point_whole_strict": ("largest", "none", 1), "point2x_whole_strict": ("largest", "none", 2)}


def build_grounder(name: str, sam3, molmo=None):
    """A grounder by its run name (`--grounding`)."""
    if name == "text":
        return TextGrounder(sam3)
    if name not in _POINT_SPECS and name != "hybrid2x":
        raise ValueError(f"unknown grounding {name!r}; one of {GROUNDINGS}")
    if molmo is None:
        raise ValueError(f"grounding {name!r} needs a Molmo client")
    if name == "hybrid2x":
        return HybridGrounder(molmo, sam3, scale=2)
    rule, fallback, scale = _POINT_SPECS[name]
    return PointGrounder(molmo, sam3, rule=rule, fallback=fallback, scale=scale)
