"""Features computed by the host for a monitor, with fixed perception modules.

A monitor runs in its worker with no tool. Its declaration may ask the host
for a feature (:class:`friday_agent.monitoring.MonitorSpec`,
``feature_pipeline``): one of the fixed modules below, a camera and a text
prompt. The host computes it on the frame of each check of that monitor --
the simulation does not advance meanwhile, because the check is made between
two control steps -- and hands the result to the monitor as the input
``feature.<name>``, with the time of the frame it was computed on.

The modules call the same public tools a program is given (``segment_text``,
``mask_to_point_cloud``, ``estimate_geometry``), so that a monitor sees the
scene through the same perception as the program it watches. No model is
called: a module is code of this file.

What a module returns is evidence only as far as it goes. A candidate is what
the segmentation service returned for the prompt, with its score: which
candidate is the thing meant, if any, is the monitor's judgement. A request
that failed, that took longer than the limit, or that was not made because a
limit of requests was reached is handed over as *not valid*: the monitor
runner then judges ``unknown``. Every request is a public row.

The limits are the campaign's (``monitoring.resource_limits``): how many
requests an episode may make, how long one may take, and how many control
steps lie between two checks that ask for perception.
"""

from __future__ import annotations

import dataclasses
import time
from collections.abc import Callable, Mapping
from typing import Any

import numpy as np
from cap_harness.errors import ErrorCode

from friday_agent.geometry_stats import GEOMETRY_SCHEMA, NO_GEOMETRY, describe_points
from friday_agent.monitoring import FEATURE_INPUT, MonitorSpec, PublicInput

MAX_CANDIDATES = 5  # what upstream's recorder keeps of a segmentation, and what its overlay shows


@dataclasses.dataclass(frozen=True)
class FeatureLimits:
    """How much perception the monitors of one episode may ask for."""

    perception_requests_per_episode: int
    perception_timeout_s: float
    min_steps_between_perception_requests: int

    def __post_init__(self) -> None:
        for name in ("perception_requests_per_episode", "min_steps_between_perception_requests"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if isinstance(self.perception_timeout_s, bool) or not self.perception_timeout_s > 0:
            raise ValueError("perception_timeout_s must be a positive number of seconds")

    @classmethod
    def of_campaign(cls, campaign: Mapping[str, Any]) -> FeatureLimits:
        return cls(**campaign["monitoring"]["resource_limits"])


def feature_refusals(spec: MonitorSpec, limits: FeatureLimits | None, *, cameras: tuple[str, ...]) -> tuple[str, ...]:
    """Why the features of ``spec`` may not be computed in an episode; empty when they may, or when it asks for none."""
    requests = spec.feature_requests()
    if not requests:
        return ()
    if limits is None:
        return (f"feature_limits_not_given:{spec.name}",)
    reasons = []
    if spec.check_schedule["every_n_steps"] < limits.min_steps_between_perception_requests:
        reasons.append(
            f"perception_more_often_than_every_{limits.min_steps_between_perception_requests}_steps:{spec.name}"
        )
    reasons.extend(
        f"feature_camera_not_there:{spec.name}:{entry['name']}" for entry in requests if entry["camera"] not in cameras
    )
    return tuple(reasons)


def _floats(values: Any) -> tuple[float, ...]:
    return tuple(float(item) for item in np.asarray(values, dtype=np.float64).reshape(-1))


def candidate_of(
    index: int,
    segmentation: Any,
    *,
    cloud_of: Callable[[Any], Any],
    estimate_obb: Callable[[Any], Any],
) -> dict[str, Any]:
    """One candidate of a text segmentation, with the geometry of the points under its mask.

    What the segmentation says: ``index`` (its place in the service's order),
    ``score``, ``box_xyxy`` (x_min, y_min, x_max, y_max in pixels of the
    camera image) and ``mask_pixels``. What the depth under the mask says:
    the fields of :func:`friday_agent.geometry_stats.describe_points`, in the
    frame of the point cloud. A candidate whose mask has no point with a
    valid depth carries every geometry field as None, ``point_count`` 0 and
    ``geometry_error`` with the type of the exception.

    The same function serves a check during an episode and the recomputation
    of a recorded request from its recorded mask and depth
    (:mod:`friday_agent.replay`).
    """
    candidate: dict[str, Any] = {
        "index": index,
        "score": float(segmentation.score),
        "box_xyxy": None if segmentation.box_xyxy is None else _floats(segmentation.box_xyxy),
        "mask_pixels": int(np.count_nonzero(segmentation.mask)),
        **NO_GEOMETRY,
    }
    try:
        cloud = cloud_of(segmentation)
        candidate.update(describe_points(cloud.points, cloud.frame, estimate_obb=estimate_obb))
    except Exception as error:  # noqa: BLE001 - one candidate without geometry does not fail the feature
        candidate["geometry_error"] = type(error).__name__
    return candidate


def segment_text_geometry(host: FeatureHost, entry: Mapping[str, Any]) -> dict[str, Any]:
    """One text segmentation of the camera's newest frame, and the geometry of each candidate.

    The candidates are told by :func:`candidate_of`; ``geometry_schema`` says
    which description of the geometry the value carries. When the service
    answered and found nothing for the text, that is an answer: no candidate.
    """
    found = host._segment_text(entry["camera"], entry["prompt"])
    if not found.ok:
        nothing_found = found.error is not None and found.error.code == ErrorCode.NO_SEGMENTATION
        return {"ok": nothing_found, "candidates": (), "geometry_schema": GEOMETRY_SCHEMA}
    candidates = tuple(
        candidate_of(
            index,
            segmentation,
            cloud_of=lambda found_one: host._mask_to_point_cloud(found_one, entry["camera"]),
            estimate_obb=host._estimate_geometry,
        )
        for index, segmentation in enumerate(tuple(found.segmentations)[:MAX_CANDIDATES])
    )
    return {"ok": True, "candidates": candidates, "geometry_schema": GEOMETRY_SCHEMA}


# The fixed modules, by the name a declaration uses. Adding one is a change of the framework.
MODULES: Mapping[str, Callable[..., dict[str, Any]]] = {"segment_text_geometry": segment_text_geometry}


class FeatureHost:
    """Computes the declared features of the monitors of one episode, within the limits."""

    def __init__(
        self,
        *,
        segment_text: Callable[[str, str], Any],
        mask_to_point_cloud: Callable[[Any, str], Any],
        estimate_geometry: Callable[[Any], Any],
        limits: FeatureLimits,
        record: Callable[[dict[str, Any]], None],
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._segment_text = segment_text
        self._mask_to_point_cloud = mask_to_point_cloud
        self._estimate_geometry = estimate_geometry
        self.limits = limits
        self._record = record
        self._clock = clock
        self.start_episode()

    def start_episode(self) -> None:
        self._requests = 0
        self._per_feature: dict[tuple[str, str], int] = {}

    @property
    def requests_made(self) -> int:
        return self._requests

    def compute(self, spec: MonitorSpec, observation: Any) -> dict[str, PublicInput]:
        """The feature inputs of one check of ``spec`` on ``observation``; one public row per feature."""
        inputs: dict[str, PublicInput] = {}
        for entry in spec.feature_requests():
            inputs[f"{FEATURE_INPUT}{entry['name']}"] = self._one(spec, entry, observation)
        return inputs

    def _one(self, spec: MonitorSpec, entry: Mapping[str, Any], observation: Any) -> PublicInput:
        key = (spec.name, entry["name"])
        asked = {"module": entry["module"], "camera": entry["camera"], "prompt": entry["prompt"]}
        camera = observation.cameras.get(entry["camera"])
        time_s = getattr(camera, "timestamp_s", None)
        refused = None
        if camera is None:
            refused = "camera_not_there"
        elif self._requests >= self.limits.perception_requests_per_episode:
            refused = "request_limit:episode"
        elif self._per_feature.get(key, 0) >= entry.get("max_requests", self.limits.perception_requests_per_episode):
            refused = "request_limit:feature"
        if refused is not None:
            value = {**asked, "ok": False, "candidates": (), "geometry_schema": GEOMETRY_SCHEMA, "request_index": None}
            return self._told(spec, entry, value, time_s, valid=False, source=refused, wall_ms=0.0)

        self._requests += 1
        self._per_feature[key] = self._per_feature.get(key, 0) + 1
        started = self._clock()
        source = "perception"
        try:
            computed = MODULES[entry["module"]](self, entry)
        except Exception as error:  # noqa: BLE001 - a failed request is told by its type; its text can name a host endpoint
            computed = {"ok": False, "candidates": (), "geometry_schema": GEOMETRY_SCHEMA}
            source = f"provider_raised:{type(error).__name__}"
        elapsed = self._clock() - started
        if source == "perception" and not computed["ok"]:
            source = "provider_failed"
        if source == "perception" and elapsed > self.limits.perception_timeout_s:
            source = "timeout"
        value = {**asked, **computed, "request_index": self._requests}
        return self._told(spec, entry, value, time_s, valid=source == "perception", source=source, wall_ms=elapsed * 1000.0)

    def _told(
        self,
        spec: MonitorSpec,
        entry: Mapping[str, Any],
        value: dict[str, Any],
        time_s: float | None,
        *,
        valid: bool,
        source: str,
        wall_ms: float,
    ) -> PublicInput:
        self._record(
            {
                "monitor": spec.name,
                "feature": entry["name"],
                "module": entry["module"],
                "camera": entry["camera"],
                "prompt": entry["prompt"],
                "request_index": value["request_index"],
                "frame_time_s": time_s,
                "wall_ms": wall_ms,
                "valid": valid,
                "source": source,
                "value": value,
            }
        )
        if time_s is None:
            return PublicInput(value, float("nan"), valid=False, source="untimed")
        return PublicInput(value, float(time_s), valid=valid, source=source)
