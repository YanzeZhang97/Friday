"""Perception on recorded frames: ``look``, ``segment``, ``points``, ``measure`` and ``ik``, with no simulator alive.

A role looks at a frame it may see (:mod:`friday_one.frames`) with the functions a program is given at run time. The
frame is rebuilt from its public record and put behind :class:`FrameAdapter`, an environment adapter that gives that
one observation and its robot state and refuses every motion; upstream's ``CapApi`` is built on it with the
campaign's segmentation and inverse-kinematics providers, so that ``segment_text``, ``mask_to_point_cloud``,
``estimate_geometry`` and ``solve_ik`` are the very methods a program calls (``FridayApi`` overrides none of them).
The geometry of a mask is told by :func:`friday_agent.features.candidate_of`, the description a monitor's feature
gets of the same chain.

Every call of the five tools is charged 1 to the budget ``observation`` of the tool set. A call refused before any
work (a frame the conversation may not see, a step without images, a camera or a reference that is not there, a
service that gave no answer) is given back. What a call returns names its frame and the frame's class
(``observation`` for the look of the start, ``execution_feedback`` for a frame of a run); it holds no name, pose or
count of the simulator, nothing of a host record, and nothing of the task context. Its text is at most
:data:`MAX_TEXT_CHARACTERS` characters, it carries at most :data:`MAX_IMAGES` images of at most
:data:`MAX_LONG_SIDE` pixels on the long side, and it passes ``ctx.scan`` whole: a text with a word the role may
not be shown is withheld. Each call is a row of ``<host>/perception.jsonl``, with its class.

``probe`` (registered only when asked for by name) runs a snippet in the isolated worker of the program executor
(:mod:`friday_agent.isolation.worker`, served by :func:`friday_agent.broker.serve_program`) with only the public tools
that read and move nothing (:data:`PROBE_TOOLS`), served by the same ``CapApi`` on the stored frame. ``FridayApi``
itself cannot be put on a stored frame: it is built on a ``GatedLiberoAdapter`` with an open episode only, so its own
``check_motion``, ``check_release`` and checked ``plan_motion`` are not offered here.
"""

from __future__ import annotations

import collections
import dataclasses
import hashlib
import io
import json
import math
import os
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from cap_harness.api import CapApi
from cap_harness.contracts import CameraObservation, Observation, PointCloud, RobotState, TaskContext
from cap_harness.errors import ErrorCode
from cap_harness.geometry import pose_from_mapping

from friday_agent.features import candidate_of
from friday_agent.geometry_stats import describe_points
from friday_agent.providers import RecordedProvider, public_result
from friday_one import methods
from friday_one.channel import Refusal, ToolSet, image_block, text_block
from friday_one.frames import Frame, FrameRefused, FrameStore

OBSERVATION_BUDGET = "observation"
TOOL_NAMES = ("look", "segment", "points", "measure", "ik")
PROBE = "probe"  # registered only when asked for by name (design: the stretch)
# The tools a probe's snippet is given: upstream's public tools that read and move nothing, on the stored frame.
PROBE_TOOLS = (
    "get_observation",
    "get_robot_state",
    "segment_text",
    "segment_points",
    "mask_to_point_cloud",
    "crop_point_cloud",
    "estimate_geometry",
    "localize_object",
    "solve_ik",
)
PROBE_S = 60.0  # the wall clock of one snippet
MAX_STDOUT = 2000  # characters of what a snippet printed, its last ones
MAX_ITEMS = 200  # entries of one list or mapping of a snippet's result
INLINE_ELEMENTS = 64  # an array of a snippet's result with more elements is told by its shape and range
MAX_IMAGES = 2
MAX_LONG_SIDE = 800
MAX_TEXT_CHARACTERS = 24_000  # 8,000 tokens at three characters a token: the cap of a tool's text
MAX_MASKS = 10
MAX_PIXELS = 64
KEPT_REFERENCES = 64  # point sets a conversation can name in `measure`; the oldest goes first
DIGITS = 4  # metres to a tenth of a millimetre, radians to a tenth of a milliradian
POINTS_FRAME = "robot_base"
UNANSWERED = (ErrorCode.PROVIDER_UNAVAILABLE, ErrorCode.PROVIDER_ERROR, ErrorCode.TIMEOUT, ErrorCode.UNSUPPORTED)
_COLOURS = ((255, 64, 64), (64, 255, 64), (64, 128, 255), (255, 192, 64), (224, 64, 255))  # upstream's overlay colours


# ------------------------------------------------------------------------------ a stored frame as an adapter
class FrameAdapter:
    """One recorded observation as upstream's environment adapter: it gives that observation and moves nothing.

    ``get_observation``, ``get_robot_state`` and ``get_task_context`` give the frame's; ``reset``, ``step``,
    ``execute_trajectory``, ``set_gripper`` and ``set_grippers`` raise ``PermissionError``. No simulator stands behind it.
    """

    def __init__(self, observation: Observation) -> None:
        if not isinstance(observation, Observation):
            raise TypeError("a FrameAdapter holds an Observation")
        self._observation = observation

    @property
    def embodiment(self) -> str:
        return self._observation.robot_state.embodiment

    def get_observation(self) -> Observation:
        return self._observation

    def get_robot_state(self) -> RobotState:
        return self._observation.robot_state

    def get_task_context(self) -> TaskContext:
        if self._observation.task_context is None:
            raise RuntimeError("the recorded frame keeps no task context")
        return self._observation.task_context

    def _still(self, *args: Any, **kwargs: Any) -> Any:
        raise PermissionError("a recorded frame does not move: no motion, gripper or reset is sent from it")

    reset = step = execute_trajectory = set_gripper = set_grippers = _still

    def close(self) -> None:
        return None


def frame_api(observation: Observation, *, segmentation: Any = None, ik: Any = None) -> CapApi:
    """Upstream's API on one recorded observation, with the providers a program's episode is given (no planner, no grasps)."""
    return CapApi(
        FrameAdapter(observation),
        segmentation_provider=segmentation,
        ik_providers={} if ik is None else {"pyroki": ik},
        default_camera="agentview",
    )


# ------------------------------------------------------------------------------ plain values for a text
def plain(value: Any, digits: int = DIGITS) -> Any:
    """``value`` as JSON takes it: arrays and tuples as lists, numbers rounded to ``digits`` places, non-finite as None."""
    if value is None or type(value) in (bool, str):
        return value
    if isinstance(value, np.ndarray):
        return plain(value.tolist(), digits)
    if isinstance(value, np.generic):
        return plain(value.item(), digits)
    if type(value) is int:
        return value
    if isinstance(value, float):
        return round(value, digits) + 0.0 if math.isfinite(value) else None  # + 0.0: no "-0.0"
    if isinstance(value, Mapping):
        return {str(key): plain(item, digits) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [plain(item, digits) for item in value]
    if hasattr(value, "value") and isinstance(getattr(value, "value"), str):  # an enum of upstream (ErrorCode)
        return value.value
    return str(value)


def portable(value: Any, depth: int = 0) -> Any:
    """What a probe's snippet returned, as a text can carry it: a large array by its shape and range, a record by its fields."""
    if depth > 8:
        return "(nested too deep)"
    if value is None or type(value) in (bool, int):
        return value
    if isinstance(value, str):
        return value if len(value) <= MAX_STDOUT else value[:MAX_STDOUT] + " ..."
    if isinstance(value, float):
        return plain(value)
    if isinstance(value, np.generic):
        return portable(value.item(), depth + 1)
    if isinstance(value, np.ndarray):
        if value.size <= INLINE_ELEMENTS and value.dtype.kind in "biuf":
            return plain(value)
        told: dict[str, Any] = {"array": {"shape": list(value.shape), "dtype": str(value.dtype)}}
        if value.dtype.kind in "biuf" and value.size:
            finite = value[np.isfinite(value)] if value.dtype.kind == "f" else value
            if finite.size:
                told["array"].update(min=plain(float(finite.min())), max=plain(float(finite.max())), mean=plain(float(finite.mean())))
            if value.dtype.kind == "b":
                told["array"]["true"] = int(value.sum())
        return told
    if isinstance(value, Mapping):
        items = list(value.items())
        told = {str(key): portable(item, depth + 1) for key, item in items[:MAX_ITEMS]}
        if len(items) > MAX_ITEMS:
            told["(more entries)"] = len(items) - MAX_ITEMS
        return told
    if isinstance(value, list | tuple):
        told_items = [portable(item, depth + 1) for item in value[:MAX_ITEMS]]
        return told_items + ([f"(and {len(value) - MAX_ITEMS} more)"] if len(value) > MAX_ITEMS else [])
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"type": type(value).__name__, **{field.name: portable(getattr(value, field.name), depth + 1) for field in dataclasses.fields(value)}}
    if hasattr(value, "value") and isinstance(getattr(value, "value"), str):
        return value.value
    return f"({type(value).__name__})"


def _picture_of(value: Any) -> np.ndarray | None:
    """An image a snippet asked to be shown: colour (H x W x 3, 0-255 or 0-1) or one channel (a mask or a map, shown by its range)."""
    try:
        array = np.asarray(value)
    except Exception:  # noqa: BLE001 - not an image
        return None
    if array.ndim == 3 and array.shape[2] == 3 and array.dtype.kind in "uif" and array.size:
        values = np.nan_to_num(array.astype(np.float64))
        if array.dtype.kind == "f" and values.max() <= 1.0:
            values = values * 255.0  # a colour image of upstream's other convention, 0 to 1
        return np.uint8(np.rint(np.clip(values, 0.0, 255.0)))
    if array.ndim == 2 and array.dtype.kind in "buif" and array.size:
        values = np.nan_to_num(array.astype(np.float64))
        low, high = float(values.min()), float(values.max())
        shade = np.zeros_like(values) if high <= low else (values - low) / (high - low)
        return np.repeat(np.uint8(np.rint(shade * 255.0))[..., None], 3, axis=2)
    return None


def _png(picture: np.ndarray) -> tuple[bytes, float]:
    """A colour picture as PNG bytes, made smaller to at most MAX_LONG_SIDE on its long side; and the scale used."""
    from PIL import Image

    image = Image.fromarray(np.ascontiguousarray(picture, dtype=np.uint8))
    scale = 1.0
    if max(image.size) > MAX_LONG_SIDE:
        scale = MAX_LONG_SIDE / max(image.size)
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue(), scale


def _rgb8(camera: CameraObservation) -> np.ndarray:
    rgb = np.asarray(camera.rgb)
    if np.issubdtype(rgb.dtype, np.floating):
        rgb = np.rint(rgb * 255.0)
    return np.asarray(rgb, dtype=np.uint8)


def _depth_picture(depth: np.ndarray) -> np.ndarray:
    """Depth as brightness, near bright and far dark over the frame's own range; a pixel without a valid depth red."""
    valid = np.isfinite(depth) & (depth > 0.0)
    picture = np.zeros(depth.shape + (3,), dtype=np.uint8)
    if valid.any():
        near, far = float(depth[valid].min()), float(depth[valid].max())
        shade = np.zeros(depth.shape, dtype=np.float64)
        shade[valid] = 1.0 if far <= near else (far - depth[valid]) / (far - near)
        picture[...] = np.uint8(np.rint(shade * 235.0 + 20.0))[..., None]
    picture[~valid] = (255, 0, 0)
    return picture


def _overlay(camera: CameraObservation, masks: Sequence[tuple[str, Any]]) -> np.ndarray:
    """The colour frame with each mask tinted and boxed and its reference and score written over its box (as upstream draws one)."""
    from PIL import Image, ImageDraw

    picture = _rgb8(camera).copy()
    for number, (_, segmentation) in enumerate(masks):
        colour = np.array(_COLOURS[number % len(_COLOURS)])
        mask = np.asarray(segmentation.mask, dtype=bool)
        if mask.shape == picture.shape[:2]:
            picture[mask] = np.rint(0.68 * picture[mask] + 0.32 * colour).astype(np.uint8)
    image = Image.fromarray(picture)
    draw = ImageDraw.Draw(image)
    height, width = picture.shape[:2]
    for number, (reference, segmentation) in enumerate(masks):
        if segmentation.box_xyxy is None:
            continue
        colour = _COLOURS[number % len(_COLOURS)]
        x1, y1, x2, y2 = (int(value) for value in np.rint(np.asarray(segmentation.box_xyxy, dtype=np.float64)))
        x1, x2 = (int(value) for value in np.clip((x1, x2), 0, width - 1))
        y1, y2 = (int(value) for value in np.clip((y1, y2), 0, height - 1))
        draw.rectangle((x1, y1, x2, y2), outline=colour, width=2)
        words = f"{reference} {float(segmentation.score):.2f}"
        top = max(0, y1 - 13)
        draw.rectangle((x1, top, min(width - 1, x1 + 7 * len(words) + 4), top + 12), fill=(0, 0, 0))
        draw.text((x1 + 2, top), words, fill=colour)
    return np.asarray(image)


# ------------------------------------------------------------------------------ the tools
@dataclasses.dataclass
class _Points:
    """A point set a conversation made and can name again in ``measure``."""

    reference: str
    frame: str
    klass: str
    camera: str
    what: str
    points: np.ndarray  # N x 3, metres, in POINTS_FRAME


@dataclasses.dataclass
class _Told:
    """What one call returns before it is sealed: the text's fields, the pictures, and what the Host's row adds."""

    fields: dict[str, Any]
    pictures: list[np.ndarray] = dataclasses.field(default_factory=list)
    row: dict[str, Any] = dataclasses.field(default_factory=dict)


class Perception:
    """The perception tools of one conversation: its frames, its providers, its seal and its log.

    ``segmentation`` and ``ik`` are provider objects (upstream's ``Sam3Provider`` and ``PyRokiProvider`` or stand-ins
    with the same methods); without one, the provider is built from ``sam3_url`` / ``pyroki_url`` when it is first
    needed. Each is wrapped in :class:`friday_agent.providers.RecordedProvider`, as in an episode, so that a failure
    is told without the Host's address.
    """

    def __init__(
        self,
        frames: FrameStore,
        *,
        segmentation: Any = None,
        ik: Any = None,
        sam3_url: str | None = None,
        pyroki_url: str | None = None,
        scan: Callable[[str], list[str]] | None = None,
        log_path: Path | str | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if frames is None:
            raise ValueError("perception needs the conversation's frame store")
        self.frames = frames
        self._segmentation_given, self._ik_given = segmentation, ik
        self._sam3_url, self._pyroki_url = sam3_url, pyroki_url
        self._segmentation: Any = None
        self._ik: Any = None
        self.scan = scan if scan is not None else (lambda text: [])
        self.log_path = None if log_path is None else Path(log_path)
        self._clock = clock
        self._references: collections.OrderedDict[str, _Points] = collections.OrderedDict()
        self._probe_sandbox: Any = None
        self._calls = 0
        self._provider_rows: list[dict[str, Any]] = []
        self._lock = threading.RLock()

    @classmethod
    def of_context(cls, ctx: Any, **given: Any) -> Perception:
        """The perception of the conversation ``ctx`` (a :class:`friday_one.context.RoleContext`): its frames, its campaign's services, its seal, its host directory."""
        services = dict(getattr(getattr(ctx, "campaign", None), "services", None) or {})
        options: dict[str, Any] = {
            "sam3_url": services.get("sam3"),
            "pyroki_url": services.get("pyroki"),
            "scan": getattr(ctx, "scan", None),
            "log_path": None if getattr(ctx, "host", None) is None else Path(ctx.host) / "perception.jsonl",
        }
        options.update(given)
        return cls(ctx.frames, **options)

    # What gives the text of the program a run would execute; set where the option ``actor.probe_program`` offers it.
    program_to_run: Callable[[], str | None] | None = None

    # ------------------------------------------------------------------ providers
    def _record_provider(self, fields: Mapping[str, Any]) -> None:
        self._provider_rows.append({key: fields.get(key) for key in ("provider", "method", "wall_ms", "ok", "raised")})

    def _segmentation_provider(self) -> Any:
        if self._segmentation is None:
            provider = self._segmentation_given
            if provider is None:
                if not self._sam3_url:
                    raise Refusal("No segmentation service is configured for this conversation; the call was not charged.", spent=False)
                from cap_harness.providers.sam3.client import Sam3Provider

                provider = Sam3Provider(base_url=self._sam3_url)
            self._segmentation = RecordedProvider(provider, "sam3", self._record_provider)
        return self._segmentation

    def _ik_provider(self) -> Any:
        if self._ik is None:
            provider = self._ik_given
            if provider is None:
                if not self._pyroki_url:
                    raise Refusal("No inverse-kinematics service is configured for this conversation; the call was not charged.", spent=False)
                from cap_harness.providers.pyroki.client import PyRokiProvider

                provider = PyRokiProvider(base_url=self._pyroki_url)
            self._ik = RecordedProvider(provider, "pyroki", self._record_provider)
        return self._ik

    # ------------------------------------------------------------------ helpers
    def _frame(self, frame_id: Any, cameras: Sequence[str] | None = None) -> Frame:
        try:
            return self.frames.get(frame_id, cameras)
        except FrameRefused as refused:
            raise Refusal(refused.sentence, spent=False) from None

    def _keep(self, points: _Points) -> None:
        self._references[points.reference] = points
        while len(self._references) > KEPT_REFERENCES:
            self._references.popitem(last=False)

    def _named(self, reference: Any) -> _Points:
        if not isinstance(reference, str) or reference not in self._references:
            kept = ", ".join(self._references) or "none yet"
            raise Refusal(f"There is no point set {str(reference)[:40]!r} in this conversation (or it is older than the last {KEPT_REFERENCES}); the ones it can name are: {kept}.", spent=False)
        return self._references[reference]

    @staticmethod
    def _camera_of(frame: Frame, name: Any) -> CameraObservation:
        try:
            return frame.camera(name)
        except FrameRefused as refused:
            raise Refusal(refused.sentence, spent=False) from None

    # ------------------------------------------------------------------ look
    def look(self, arguments: Mapping[str, Any]) -> _Told:
        camera = arguments.get("camera")
        show = arguments.get("show", "colour")
        frame = self._frame(arguments.get("frame"), None if camera is None else [camera])
        names = list(frame.cameras)[:MAX_IMAGES]
        cameras: dict[str, Any] = {}
        pictures = []
        for name in names:
            seen = frame.camera(name)
            picture = _depth_picture(np.asarray(seen.depth_m, dtype=np.float64)) if show == "depth" else _rgb8(seen)
            pictures.append(picture)
            depth = np.asarray(seen.depth_m, dtype=np.float64)
            valid = depth[np.isfinite(depth) & (depth > 0.0)]
            height, width = depth.shape
            cameras[name] = {
                "shown": show,
                "width_px": width,
                "height_px": height,
                "image_scale": round(min(1.0, MAX_LONG_SIDE / max(width, height)), 4),
                "camera_frame": seen.frame,
                "pose_frame": seen.camera_pose.frame,
                "position_m": seen.camera_pose.position,
                "quaternion_wxyz": seen.camera_pose.quaternion_wxyz,
                "intrinsics": seen.intrinsics,
                "depth_m": {"valid_pixels": int(valid.size), "nearest": float(valid.min()) if valid.size else None, "farthest": float(valid.max()) if valid.size else None},
            }
        state = frame.robot_state
        arms = {
            arm: {
                "joint_names": list(state.joint_names[arm]),
                "joint_positions": state.joint_positions[arm],
                "joint_velocities": state.joint_velocities[arm],
                "gripper_position": float(state.gripper_positions[arm]),
                "end_effector_position_m": state.end_effector_poses[arm].position,
                "end_effector_quaternion_wxyz": state.end_effector_poses[arm].quaternion_wxyz,
            }
            for arm in state.arms
        }
        fields = {
            **frame.told(),
            "cameras": cameras,
            "robot_state": {"base_frame": state.base_frame, "arms": arms},
        }
        return _Told(fields, pictures, {"frame": frame.id, "class": frame.klass, "cameras": names, "show": show})

    # ------------------------------------------------------------------ segment
    def segment(self, arguments: Mapping[str, Any]) -> _Told:
        name = arguments.get("camera", "agentview")
        text = arguments.get("text")
        if not isinstance(text, str) or not text.strip():
            raise Refusal("`text` is what to segment: a non-empty string.", spent=False)
        frame = self._frame(arguments.get("frame"), [name])
        camera = self._camera_of(frame, name)
        provider = self._segmentation_provider()
        api = frame_api(frame.observation, segmentation=provider)
        try:
            found = public_result(api.segment_text(name, text), provider="sam3")
        except Exception as error:  # noqa: BLE001 - a provider that raised: no answer, told by its kind and given back
            raise Refusal(f"The segmentation service gave no answer ({type(error).__name__}); the call was not charged.", spent=False) from None
        base = {**frame.told(), "camera": name, "text": text}
        if not found.ok:
            code = found.error.code if found.error is not None else None
            if code in UNANSWERED:
                raise Refusal(f"The segmentation service gave no answer ({getattr(code, 'value', code)}); the call was not charged.", spent=False)
            error = {"code": getattr(code, "value", None), "message": found.error.message if found.error is not None else None}
            return _Told({**base, "ok": False, "error": error}, [], {"frame": frame.id, "class": frame.klass, "camera": name, "ok": False})
        with self._lock:
            self._calls += 1
            number = self._calls
        segmentations = tuple(found.segmentations)
        shown = segmentations[:MAX_MASKS]
        masks, drawn = [], []
        for index, segmentation in enumerate(shown):
            reference = f"s{number}.{index}"
            clouds: list[PointCloud] = []

            def cloud_of(one: Any, clouds: list[PointCloud] = clouds) -> PointCloud:
                cloud = api.mask_to_point_cloud(one, name)  # the program's call: robot_base is its default target
                clouds.append(cloud)
                return cloud

            candidate = candidate_of(index, segmentation, cloud_of=cloud_of, estimate_obb=api.estimate_geometry)
            told = {"ref": reference, **{key: value for key, value in candidate.items() if key not in ("index", "frame")}}
            masks.append(told)
            drawn.append((reference, segmentation))
            if clouds:
                self._keep(_Points(reference, frame.id, frame.klass, name, f"mask {index} of {text!r}", np.asarray(clouds[0].points, dtype=np.float64)))
        fields = {
            **base,
            "ok": True,
            "masks_found": len(segmentations),
            "points_frame": POINTS_FRAME,
            "masks": masks,
        }
        if len(segmentations) > len(shown):
            fields["masks_not_shown"] = len(segmentations) - len(shown)
        pictures = [_overlay(camera, drawn)] if arguments.get("overlay") else []
        return _Told(fields, pictures, {"frame": frame.id, "class": frame.klass, "camera": name, "ok": True, "masks": len(segmentations)})

    # ------------------------------------------------------------------ points
    def points(self, arguments: Mapping[str, Any]) -> _Told:
        name = arguments.get("camera", "agentview")
        pixels, box = arguments.get("pixels"), arguments.get("box")
        if (pixels is None) == (box is None):
            raise Refusal("Give either `pixels` (a list of [column, row]) or `box` ([x_min, y_min, x_max, y_max]).", spent=False)
        frame = self._frame(arguments.get("frame"), [name])
        camera = self._camera_of(frame, name)
        height, width = np.asarray(camera.depth_m).shape
        api = frame_api(frame.observation)
        base = {**frame.told(), "camera": name, "points_frame": POINTS_FRAME}
        if pixels is not None:
            if not isinstance(pixels, list) or not 1 <= len(pixels) <= MAX_PIXELS:
                raise Refusal(f"`pixels` is a list of 1 to {MAX_PIXELS} pairs [column, row].", spent=False)
            told = []
            for pixel in pixels:
                if not (isinstance(pixel, list) and len(pixel) == 2 and all(type(value) in (int, float) and math.isfinite(value) for value in pixel)):
                    raise Refusal("Each pixel is a pair [column, row] of numbers.", spent=False)
                column, row = int(round(pixel[0])), int(round(pixel[1]))
                if not (0 <= column < width and 0 <= row < height):
                    raise Refusal(f"The pixel [{column}, {row}] is outside the frame of {width} x {height} pixels.", spent=False)
                mask = np.zeros((height, width), dtype=bool)
                mask[row, column] = True
                try:
                    cloud = api.mask_to_point_cloud(mask, name)
                    told.append({"pixel": [column, row], "depth_m": float(camera.depth_m[row, column]), "xyz_m": cloud.points[0]})
                except ValueError:
                    told.append({"pixel": [column, row], "depth_m": None, "xyz_m": None})
            return _Told({**base, "pixels": told}, [], {"frame": frame.id, "class": frame.klass, "camera": name, "pixels": len(told)})
        if not (isinstance(box, list) and len(box) == 4 and all(type(value) in (int, float) and math.isfinite(value) for value in box)):
            raise Refusal("`box` is [x_min, y_min, x_max, y_max] in pixels.", spent=False)
        x1, y1, x2, y2 = (int(round(value)) for value in box)
        x1, x2 = max(0, min(x1, x2)), min(width - 1, max(x1, x2))
        y1, y2 = max(0, min(y1, y2)), min(height - 1, max(y1, y2))
        if x1 > x2 or y1 > y2:
            raise Refusal(f"The box is outside the frame of {width} x {height} pixels.", spent=False)
        mask = np.zeros((height, width), dtype=bool)
        mask[y1 : y2 + 1, x1 : x2 + 1] = True
        with self._lock:
            self._calls += 1
            reference = f"p{self._calls}"
        fields = {**base, "box_xyxy": [x1, y1, x2, y2], "box_pixels": int(mask.sum())}
        try:
            cloud = api.mask_to_point_cloud(mask, name)
        except ValueError as error:
            return _Told({**fields, "ok": False, "error": str(error)}, [], {"frame": frame.id, "class": frame.klass, "camera": name, "ok": False})
        description = describe_points(cloud.points, cloud.frame, estimate_obb=api.estimate_geometry)
        self._keep(_Points(reference, frame.id, frame.klass, name, f"box {[x1, y1, x2, y2]}", np.asarray(cloud.points, dtype=np.float64)))
        fields.update(ok=True, ref=reference, **{key: value for key, value in description.items() if key != "frame"})
        return _Told(fields, [], {"frame": frame.id, "class": frame.klass, "camera": name, "ok": True})

    # ------------------------------------------------------------------ measure
    def measure(self, arguments: Mapping[str, Any]) -> _Told:
        a = self._named(arguments.get("a"))
        has_b = arguments.get("b") is not None
        lower, upper = arguments.get("lower_xyz"), arguments.get("upper_xyz")
        has_region = lower is not None or upper is not None
        if has_b == has_region:
            raise Refusal("Give `b` (a second point set) or a region `lower_xyz` and `upper_xyz`, not both and not neither.", spent=False)
        fields: dict[str, Any] = {"a": _about(a), "points_frame": POINTS_FRAME}
        ca = a.points.mean(axis=0)
        if has_b:
            b = self._named(arguments.get("b"))
            fields["b"] = _about(b)
            cb = b.points.mean(axis=0)
            from scipy.spatial import cKDTree

            distances, nearest = cKDTree(b.points).query(a.points, k=1)
            closest = int(np.argmin(distances))
            a_xy = (a.points[:, :2].min(axis=0), a.points[:, :2].max(axis=0))
            b_xy = (b.points[:, :2].min(axis=0), b.points[:, :2].max(axis=0))
            overlap = np.clip(np.minimum(a_xy[1], b_xy[1]) - np.maximum(a_xy[0], b_xy[0]), 0.0, None)
            a_area = float(np.prod(a_xy[1] - a_xy[0]))
            fields.update(
                centroid_offset_xyz_m=cb - ca,
                centroid_distance_m=float(np.linalg.norm(cb - ca)),
                centroid_horizontal_distance_m=float(np.linalg.norm((cb - ca)[:2])),
                nearest_points_distance_m=float(distances[closest]),
                nearest_point_of_a_xyz_m=a.points[closest],
                nearest_point_of_b_xyz_m=b.points[int(nearest[closest])],
                a_lowest_z_m=float(a.points[:, 2].min()),
                a_p05_z_m=float(np.percentile(a.points[:, 2], 5.0)),
                b_highest_z_m=float(b.points[:, 2].max()),
                b_p95_z_m=float(np.percentile(b.points[:, 2], 95.0)),
                a_lowest_over_b_highest_m=float(a.points[:, 2].min() - b.points[:, 2].max()),
                a_p05_over_b_p95_m=float(np.percentile(a.points[:, 2], 5.0) - np.percentile(b.points[:, 2], 95.0)),
                xy_box_overlap_m2=float(np.prod(overlap)),
                xy_box_overlap_of_a=None if a_area <= 0.0 else float(np.prod(overlap) / a_area),
                a_centroid_xy_within_b_xy_box=bool(np.all(ca[:2] >= b_xy[0]) and np.all(ca[:2] <= b_xy[1])),
            )
            row = {"a": a.reference, "b": b.reference, "classes": sorted({a.klass, b.klass})}
        else:
            try:
                low = np.asarray(lower, dtype=np.float64).reshape(3)
                high = np.asarray(upper, dtype=np.float64).reshape(3)
            except (TypeError, ValueError):
                raise Refusal("`lower_xyz` and `upper_xyz` are three numbers each, in metres in the robot's base frame.", spent=False) from None
            if not (np.all(np.isfinite(low)) and np.all(np.isfinite(high)) and np.all(low < high)):
                raise Refusal("`lower_xyz` is below `upper_xyz` on every axis, both finite.", spent=False)
            inside = np.all((a.points >= low) & (a.points <= high), axis=1)
            outside_by = np.maximum(np.maximum(low - ca, ca - high), 0.0)
            fields.update(
                region={"lower_xyz_m": low, "upper_xyz_m": high},
                points_inside=int(inside.sum()),
                fraction_inside=float(inside.mean()),
                centroid_inside=bool(np.all(outside_by == 0.0)),
                centroid_distance_to_region_m=float(np.linalg.norm(outside_by)),
                a_lowest_z_m=float(a.points[:, 2].min()),
                a_highest_z_m=float(a.points[:, 2].max()),
            )
            row = {"a": a.reference, "region": True, "classes": [a.klass]}
        return _Told(fields, [], row)

    # ------------------------------------------------------------------ ik
    def ik(self, arguments: Mapping[str, Any]) -> _Told:
        frame_id = arguments.get("frame")
        try:
            state = self.frames.robot_state(frame_id)  # also of a step recorded without images: solve_ik reads nothing else
            about = self.frames.told(frame_id)
        except FrameRefused as refused:
            raise Refusal(refused.sentence, spent=False) from None
        klass = about["class"]
        arm = arguments.get("arm", "primary")
        if arm not in state.joint_positions:
            raise Refusal(f"The robot has no arm {str(arm)[:40]!r}; its arms are {', '.join(state.arms)}.", spent=False)
        asked = {"position": arguments.get("position"), "frame": state.base_frame}
        for name in ("quaternion_wxyz", "rpy_deg"):
            if arguments.get(name) is not None:
                asked[name] = arguments[name]
        try:
            target = pose_from_mapping(asked)
        except (TypeError, ValueError) as error:
            raise Refusal(f"The pose is not one: {error}. Give `position` and one of `quaternion_wxyz` or `rpy_deg`.", spent=False) from None
        provider = self._ik_provider()
        api = CapApi(StateAdapter(state), ik_providers={"pyroki": provider}, default_camera="agentview")
        try:
            solved = public_result(api.solve_ik(target, arm=arm), provider="pyroki")
        except Exception as error:  # noqa: BLE001 - a provider that raised: no answer, told by its kind and given back
            raise Refusal(f"The inverse-kinematics service gave no answer ({type(error).__name__}); the call was not charged.", spent=False) from None
        code = solved.error.code if solved.error is not None else None
        if not solved.ok and code in UNANSWERED:
            raise Refusal(f"The inverse-kinematics service gave no answer ({getattr(code, 'value', code)}); the call was not charged.", spent=False)
        start = np.asarray(state.joint_positions[arm], dtype=np.float64)
        fields: dict[str, Any] = {
            **about,
            "arm": arm,
            "target": {"position_m": target.position, "quaternion_wxyz": target.quaternion_wxyz, "frame": target.frame},
            "from_joint_positions": start,
            "ok": bool(solved.ok),
        }
        if solved.ok and solved.joint_positions is not None:
            change = np.asarray(solved.joint_positions, dtype=np.float64) - start
            fields.update(joint_positions=solved.joint_positions, largest_joint_change_rad=float(np.abs(change).max()), diagnostics=dict(solved.diagnostics))
        else:
            error = solved.error
            fields["error"] = None if error is None else {"code": getattr(error.code, "value", None), "message": error.message, "details": dict(error.details)}
        return _Told(fields, [], {"frame": frame_id, "class": klass, "ok": bool(solved.ok)})

    # ------------------------------------------------------------------ probe (the stretch)
    def _sandbox(self) -> Any:
        if self._probe_sandbox is None:
            from friday_agent.sandbox import IsolationUnavailable, verified_sandbox

            try:
                self._probe_sandbox = verified_sandbox()
            except IsolationUnavailable:
                raise Refusal("A snippet cannot be run on this Host: its isolation is not available. The call was not charged.", spent=False) from None
        return self._probe_sandbox

    def probe(self, arguments: Mapping[str, Any]) -> _Told:
        """A snippet run in the program executor's isolated worker, with the read-only public tools bound to one stored frame.

        The snippet is a program as a run executes it (upstream's validator, its builtins, Friday's names beside the
        tools; it sets ``result``). It is given only :data:`PROBE_TOOLS`, served on the Host by upstream's API on a
        :class:`FrameAdapter`: no motion tool is in its namespace, and the adapter would refuse one. A mapping result
        with ``images`` (up to two arrays) has them shown.
        """
        from cap_harness.registry import ToolRegistry

        from friday_agent.broker import ProcessLimits, WorkerLost, WorkerProtocolError, WorkerTimeout, host_tools, serve_program, started_workers

        code = arguments.get("code")
        if not isinstance(code, str) or not code.strip():
            raise Refusal("`code` is the snippet to run: a program that sets `result`.", spent=False)
        frame = self._frame(arguments.get("frame"))
        ahead = 0
        if arguments.get("program") and self.program_to_run is not None:
            program = self.program_to_run()
            if program is None:
                raise Refusal("`check` refuses the files of your workspace, so there is no program to put before the snippet. The call was not charged.", spent=False)
            program = program.rstrip("\n") + "\n"
            ahead, code = program.count("\n"), program + code
        sandbox = self._sandbox()
        given = frame.observation
        # Without the task's context: a probe reads the scene and the robot, nothing of the task's words.
        seen = Observation(cameras=dict(given.cameras), robot_state=given.robot_state, task_context=None, timestamp_s=given.timestamp_s)
        segmentation = self._segmentation_provider() if (self._segmentation_given is not None or self._sam3_url) else None
        ik = self._ik_provider() if (self._ik_given is not None or self._pyroki_url) else None
        registry = frame_api(seen, segmentation=segmentation, ik=ik).register_tools(ToolRegistry())
        specs = [spec for spec in registry.all_specs(public_only=True) if spec.name in PROBE_TOOLS]
        tools = {name: tool for name, tool in host_tools(registry).items() if name in PROBE_TOOLS}
        limits = ProcessLimits(program_s=PROBE_S)
        log_dir = None if self.log_path is None else self.log_path.parent
        try:
            with started_workers(sandbox, limits=limits, program_s=PROBE_S, with_monitors=False, log_dir=log_dir) as workers:
                outcome = serve_program(workers.program, source=code, specs=specs, tools=tools, program_s=PROBE_S, limits=limits)
        except (WorkerTimeout, WorkerLost, WorkerProtocolError, OSError) as error:
            raise Refusal(f"The snippet's process could not be started ({type(error).__name__}); the call was not charged.", spent=False) from None
        executed = outcome.result
        result = executed.result
        pictures: list[np.ndarray] = []
        if isinstance(result, Mapping) and "images" in result:
            shown = result["images"] if isinstance(result["images"], list | tuple) else [result["images"]]
            pictures = [picture for picture in (_picture_of(item) for item in shown[:MAX_IMAGES]) if picture is not None]
            result = {**{key: value for key, value in result.items() if key != "images"}, "images": f"{len(pictures)} shown"}
        stdout = executed.stdout or ""
        fields: dict[str, Any] = {
            **frame.told(),
            "ok": bool(executed.ok),
            "ending": outcome.ending,
            "result": portable(result),
            "stdout": stdout[-MAX_STDOUT:],
            "calls": [str(getattr(call, "tool", call)) for call in tuple(executed.calls)[:MAX_ITEMS]],
        }
        if ahead:
            fields["snippet_after_line"] = ahead
        if executed.error is not None:
            fields["error"] = {"code": getattr(executed.error.code, "value", None), "message": executed.error.message[:MAX_STDOUT]}
        return _Told(fields, pictures, {"frame": frame.id, "class": frame.klass, "ok": bool(executed.ok), "ending": outcome.ending, "served": list(outcome.served)})

    # ------------------------------------------------------------------ sealing and the row
    def run(self, tool: str, arguments: Mapping[str, Any]) -> list[dict[str, Any]]:
        """One call of ``tool``: its fields made a text, the seal applied, the pictures encoded, the row written."""
        if tool not in (*TOOL_NAMES, PROBE):
            raise ValueError(f"{tool!r} is not a perception tool")
        started = time.perf_counter()
        with self._lock:
            self._provider_rows = []
            try:
                told = getattr(self, tool)(arguments)
            except Refusal as refusal:
                self._log(tool, "refused", started, {"refusal": refusal.sentence, "spent": refusal.spent})
                if self.scan(refusal.sentence):
                    raise Refusal("The call was refused; its reason held words this conversation may not be shown.", spent=refusal.spent) from None
                raise
            except Exception as error:  # noqa: BLE001 - a fault of the Host: told by its kind only (its text can hold a path of the Host), not charged
                self._log(tool, "error", started, {"error_type": type(error).__name__, "error": str(error)[:2000]})
                raise Refusal(f"The tool failed on the Host ({type(error).__name__}); the Host has recorded why. The call was not charged.", spent=False) from None
            text = json.dumps(plain(told.fields), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            if len(text) > MAX_TEXT_CHARACTERS:
                text = text[: MAX_TEXT_CHARACTERS - 60] + f" ... (cut at {MAX_TEXT_CHARACTERS} characters)"
            if self.scan(text):
                # The words are not named, here or in the row: they are what may not be shown. The work was done, so it is charged.
                self._log(tool, "withheld", started, {**told.row, "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
                raise Refusal("The result of this call was withheld: it held words this conversation may not be shown. Nothing of it is shown.", spent=True)
            blocks = [text_block(text)]
            for picture in told.pictures[:MAX_IMAGES]:
                data, _ = _png(picture)
                blocks.append(image_block(data, "image/png"))
            self._log(tool, "ok", started, {**told.row, "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "text_characters": len(text), "images": len(blocks) - 1})
            return blocks

    def _log(self, tool: str, outcome: str, started: float, fields: Mapping[str, Any]) -> None:
        if self.log_path is None:
            return
        row = {"time": self._clock(), "tool": tool, "outcome": outcome, "seconds": round(time.perf_counter() - started, 6), "providers": list(self._provider_rows), **fields}
        line = json.dumps(row, sort_keys=True, ensure_ascii=False, default=repr) + "\n"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.log_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            data = memoryview(line.encode("utf-8"))
            while data:
                data = data[os.write(descriptor, data):]
        finally:
            os.close(descriptor)


class StateAdapter(FrameAdapter):
    """Only the robot state of a recorded frame, for ``solve_ik``: it gives no observation and moves nothing."""

    def __init__(self, state: RobotState) -> None:  # noqa: D107 - no observation: get_observation raises
        if not isinstance(state, RobotState):
            raise TypeError("a StateAdapter holds a RobotState")
        self._state = state

    @property
    def embodiment(self) -> str:
        return self._state.embodiment

    def get_observation(self) -> Observation:
        raise PermissionError("only the robot state of this frame is given here")

    def get_robot_state(self) -> RobotState:
        return self._state

    def get_task_context(self) -> TaskContext:
        raise RuntimeError("only the robot state of this frame is given here")


def _about(points: _Points) -> dict[str, Any]:
    return {"ref": points.reference, "frame": points.frame, "class": points.klass, "camera": points.camera, "what": points.what, "point_count": int(len(points.points))}


# ------------------------------------------------------------------------------ registration
_FRAME = {"type": "string", "description": "`start`, or `run:<name>@<step>` of a run you hold"}
_CAMERA = {"type": "string", "description": "camera name, e.g. agentview or robot0_eye_in_hand"}
_XYZ = {"type": "array", "items": {"type": "number"}}

DESCRIPTIONS = {
    "look": (
        "See a recorded frame: its colour image (or `show: depth`, near bright, no depth red), each camera's pose and "
        "intrinsics in the robot's base frame, and the robot state at that moment. Without `camera`, both cameras. "
        "`frame` is `start` (the scene at the reset of your registered start) or `run:<name>@<step>` of a run you hold; "
        "a frame you may not see is refused with the list of those you may. Pixel coordinates in every tool are "
        "[column, row] of the full frame (an image shown smaller is scaled by image_scale). No simulator runs. Costs "
        "1 observation."
    ),
    "segment": (
        "Text segmentation of a recorded frame with the service and call chain a program uses (segment_text, then "
        "mask_to_point_cloud and estimate_geometry). Per mask: score, mask_pixels, box_xyxy (pixels), and the geometry "
        "of its depth points in the robot's base frame: point_count, centroid, median, axis-aligned box, 5th-95th "
        "percentile sizes, oriented box (obb_size_m along its own axes; obb_axes_xyz[0] is the direction of largest "
        "spread). Each mask gets a reference `s<n>.<i>` for `measure`. `overlay: true` adds the frame with the masks "
        "drawn. Costs 1 observation."
    ),
    "points": (
        "The 3-D points behind pixels of a recorded frame, in the robot's base frame, as mask_to_point_cloud gives "
        "them: for up to 64 `pixels` ([column, row] each) the depth and point of each (null where the depth is not "
        "valid); or for a `box` [x_min, y_min, x_max, y_max] the geometry of all its points with a reference `p<n>` "
        "for `measure`. Costs 1 observation."
    ),
    "measure": (
        "Arithmetic on point sets you made with `segment` or `points` (references `a`, `b`): centroid offset and "
        "distance, nearest-point distance, the height of a's lowest points over b's highest, the overlap of their "
        "x-y boxes. Or one set against a box of the robot's base frame (`lower_xyz`, `upper_xyz`): points inside and "
        "the centroid's distance to it. Nothing is looked at again. Costs 1 observation."
    ),
    "ik": (
        "Whether solve_ik (the service a program uses) finds joint positions for a hand pose, solved from the robot's "
        "joint positions in a recorded frame. Nothing moves. `position` in metres in the robot's base frame, the pose "
        "move_to_pose takes; orientation as `quaternion_wxyz` or `rpy_deg`. Returns the solution and the largest "
        "joint change from the frame's joints with the residuals, or the failure. Costs 1 observation."
    ),
    "probe": (
        "Run a short program on a recorded frame, in the isolated worker your program runs in, with the tools that "
        "read and move nothing: get_observation, get_robot_state, segment_text, segment_points, mask_to_point_cloud, "
        "crop_point_cloud, estimate_geometry, localize_object, solve_ik; they see the frame. No motion tool exists "
        "there. Set `result`; a mapping result with `images` (up to two arrays) has them shown. Returns the result "
        "(large arrays by shape and range), what it printed, its tool calls, or its error. 60 s at most. Costs 1 "
        "observation."
    ),
}

PROBE_WITH_PROGRAM = (
    " With `program: true` the program a run of your workspace's files would execute, the kit included, stands before the snippet: a function of it that asks only "
    "these tools can be called on the frame. `snippet_after_line` says how many lines stand before the snippet."
)

SCHEMAS: dict[str, dict[str, Any]] = {
    "look": {
        "type": "object",
        "properties": {"frame": _FRAME, "camera": _CAMERA, "show": {"type": "string", "enum": ["colour", "depth"]}},
        "required": ["frame"],
        "additionalProperties": False,
    },
    "segment": {
        "type": "object",
        "properties": {"frame": _FRAME, "camera": _CAMERA, "text": {"type": "string"}, "overlay": {"type": "boolean"}},
        "required": ["frame", "text"],
        "additionalProperties": False,
    },
    "points": {
        "type": "object",
        "properties": {
            "frame": _FRAME,
            "camera": _CAMERA,
            "pixels": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
            "box": {"type": "array", "items": {"type": "number"}},
        },
        "required": ["frame"],
        "additionalProperties": False,
    },
    "measure": {
        "type": "object",
        "properties": {"a": {"type": "string"}, "b": {"type": "string"}, "lower_xyz": _XYZ, "upper_xyz": _XYZ},
        "required": ["a"],
        "additionalProperties": False,
    },
    "ik": {
        "type": "object",
        "properties": {"frame": _FRAME, "position": _XYZ, "quaternion_wxyz": _XYZ, "rpy_deg": _XYZ, "arm": {"type": "string"}},
        "required": ["frame", "position"],
        "additionalProperties": False,
    },
    "probe": {
        "type": "object",
        "properties": {"frame": _FRAME, "code": {"type": "string"}},
        "required": ["frame", "code"],
        "additionalProperties": False,
    },
}


def register(tools: ToolSet, ctx: Any, *, perception: Perception | None = None, names: Sequence[str] = TOOL_NAMES) -> Perception:
    """Register ``look``, ``segment``, ``points``, ``measure`` and ``ik`` (or those of ``names``) on ``tools`` for ``ctx``.

    ``probe`` is registered only when ``names`` names it. Each call is charged 1 to the budget ``observation``, which
    the tool set must have. ``perception`` (for tests, or
    to share one between registrations): what the tools use; without it the one in ``ctx.extra["perception"]``, else
    one made from ``ctx`` (:meth:`Perception.of_context`). It is kept in ``ctx.extra["perception"]`` and returned.
    """
    if OBSERVATION_BUDGET not in tools.budgets:
        raise ValueError(f"the perception tools are charged to the budget {OBSERVATION_BUDGET!r}, which this tool set does not have")
    extra = getattr(ctx, "extra", None)
    if perception is None and isinstance(extra, dict):
        perception = extra.get("perception")
    if perception is None:
        perception = Perception.of_context(ctx)
    if isinstance(extra, dict):
        extra["perception"] = perception
    for name in names:
        if name not in (*TOOL_NAMES, PROBE):
            raise ValueError(f"{name!r} is not a perception tool")

        def handler(arguments: dict[str, Any], call: Any, name: str = name) -> list[dict[str, Any]]:
            return perception.run(name, arguments)

        description, schema = DESCRIPTIONS[name], SCHEMAS[name]
        actor = extra.get("actor_tools") if isinstance(extra, dict) else None
        if name == PROBE and actor is not None and methods.value(ctx.campaign, "actor.probe_program") == "offered":
            perception.program_to_run = actor.program_to_run
            description, schema = description + PROBE_WITH_PROGRAM, {**schema, "properties": {**schema["properties"], "program": {"type": "boolean"}}}
        tools.register(
            name,
            description,
            schema,
            handler,
            charge=lambda arguments: {OBSERVATION_BUDGET: 1},
            annotations={"readOnlyHint": True},
        )
    return perception
