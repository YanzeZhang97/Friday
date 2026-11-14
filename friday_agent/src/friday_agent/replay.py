"""CPU diagnostics from a public record: feature requests told again, and a monitor judged again.

Nothing here resets a simulator, starts a service or asks a model, and nothing
reads the host's record. Both diagnostics take one public record directory.

**Feature requests told again** (:func:`recompute_features`). A public record
keeps, for every feature a monitor asked for, the segmentation request with
its masks and the frame it was made on with its depth, its camera matrix and
the camera's pose. From these the geometry of each candidate is computed
again with the function a live check uses
(:func:`friday_agent.features.candidate_of`), under the geometry description
of this framework version. For a record made by framework 0.5.0 or earlier --
which kept the centre and the sizes of the oriented box only -- this is how
the corrected description of the same requests is obtained, and
:func:`agreement_with_record` compares the oriented box computed now with the
one the record kept: the recomputation is exact when they are equal.

**A monitor judged again** (:func:`replay_monitor`). A monitor source and its
declaration are run over the control steps of a recorded episode: on every
step its schedule names, it is given the recorded public inputs of that step
and the features told again, through the same runner and in the same
sandboxed worker as in a run. This is *open loop*: the trajectory is the
recorded one, so a ``cancel`` or a ``declare_done`` the monitor asks for
changes nothing in it, no hold follows a declaration and no confirming check
is made. It says what the monitor would have judged on that record; it does
not say what a run with that monitor does. A check whose feature the record
does not hold (another text, another camera, a step without a request) is
``unknown`` and is counted as not replayable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from cap_harness import contracts
from cap_harness.geometry import estimate_oriented_bounding_box, mask_to_point_cloud

from friday_agent import FRAMEWORK_VERSION
from friday_agent.broker import MonitorRefused, ProcessLimits, started_workers
from friday_agent.features import MAX_CANDIDATES, candidate_of
from friday_agent.geometry_stats import GEOMETRY_FIELDS, GEOMETRY_SCHEMA
from friday_agent.monitor_source import declare_monitor
from friday_agent.monitoring import FEATURE_INPUT, MonitorRunner, MonitorSpec, PublicInput
from friday_agent.public_feedback import monitor_inputs
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import load_array, read_rows
from friday_agent.sandbox import Sandbox

BASE_FRAME = "robot_base"
EXACT_M = 1e-9
EXPORT_KEYS = (
    "step_index",
    "time_s",
    "monitor",
    "feature",
    "module",
    "camera",
    "prompt",
    "request_index",
    "recorded_valid",
    "recorded_source",
    "recorded_geometry_schema",
    "recomputed",
    "reason",
    "geometry_schema",
    "candidates",
)


# ------------------------------------------------------------------------------- reading
def _rebuild(directory: Path, node: Any) -> Any:
    """A part of a public row as the objects it was written from: arrays loaded, data classes built."""
    if isinstance(node, list):
        return [_rebuild(directory, item) for item in node]
    if not isinstance(node, dict):
        return node
    if set(node) == {"$array"}:
        return load_array(directory, node["$array"])
    if set(node) == {"$float"}:
        return float(node["$float"])
    if "$array_of" in node:
        raise ValueError("the row keeps the digest of this array, not the array")
    fields = {key: _rebuild(directory, value) for key, value in node.items() if key != "$type"}
    if "$type" in node:
        return getattr(contracts, node["$type"])(**fields)
    return fields


def _digest(node: Any) -> str | None:
    """What identifies the array a row names: its recorded digest, or the digest of its inline data."""
    if not isinstance(node, Mapping):
        return None
    if "$array_of" in node:
        return node.get("sha256")
    reference = node.get("$array")
    if not isinstance(reference, Mapping):
        return None
    if "sha256" in reference:
        return reference["sha256"]
    data = np.array(reference["data"], dtype=np.dtype(reference["dtype"])).reshape(tuple(reference["shape"]))
    return hashlib.sha256(np.ascontiguousarray(data).tobytes()).hexdigest()


class _Record:
    """The rows of one public record, by what the diagnostics look up."""

    def __init__(self, directory: Path | str) -> None:
        self.directory = Path(directory)
        self.rows = read_rows(self.directory, PUBLIC_RECORD)
        self.reset = next(row for row in self.rows if row["record"] == "reset")
        self.steps = {row["step_index"]: row for row in self.rows if row["record"] == "step"}
        self.features = [row for row in self.rows if row.get("event") == "feature"]
        self.segmentations = [
            row for row in self.rows if row.get("event") == "provider_call" and row.get("method") == "segment_text"
        ]

    def observation_node(self, step: int) -> Mapping[str, Any]:
        return self.reset["observation"] if step == 0 else self.steps[step]["observation"]

    def time_of(self, step: int) -> float:
        return float(self.reset.get("time_s", 0.0) if step == 0 else self.steps[step]["time_s"])


# ----------------------------------------------------------------- feature requests, told again
def _request_of(record: _Record, feature: Mapping[str, Any], used: set[int]) -> Mapping[str, Any] | None:
    """The segmentation request a feature row was made of: the last one before it, on its step, for its text and camera."""
    for row in reversed(record.segmentations):
        if row["seq"] >= feature["seq"] or row["seq"] in used or row["step_index"] != feature["step_index"]:
            continue
        arguments = (row.get("request") or {}).get("args") or []
        camera = next((item for item in arguments if isinstance(item, Mapping)), {})
        text = next((item for item in arguments if isinstance(item, str)), None)
        if text == feature["prompt"] and camera.get("frame") == f"camera/{feature['camera']}":
            return row
    return None


def recompute_features(public_dir: Path | str) -> list[dict[str, Any]]:
    """Every feature request of the record, with its candidates told under the present geometry description.

    Read: the feature row (what was asked, whether it was valid), the
    segmentation request it was made of (the masks, scores and boxes) and the
    frame of that control step (depth, camera matrix, camera pose). A request
    that was not made, that failed, or whose frame the record cannot tie to
    its masks is told with ``recomputed: False`` and the reason.
    """
    record = _Record(public_dir)
    told: list[dict[str, Any]] = []
    used: set[int] = set()
    cameras: dict[tuple[int, str], Any] = {}
    for feature in record.features:
        value = feature.get("value") or {}
        row: dict[str, Any] = {
            "step_index": feature["step_index"],
            "time_s": feature.get("time_s"),
            "monitor": feature.get("monitor"),
            "feature": feature.get("feature"),
            "module": feature.get("module"),
            "camera": feature["camera"],
            "prompt": feature["prompt"],
            "request_index": feature.get("request_index"),
            "recorded_valid": bool(feature.get("valid")),
            "recorded_source": feature.get("source"),
            "recorded_geometry_schema": value.get("geometry_schema", 1),
            "recorded_candidates": list(value.get("candidates") or ()),
            "recomputed": False,
            "reason": None,
            "geometry_schema": GEOMETRY_SCHEMA,
            "candidates": [],
        }
        told.append(row)
        if not value.get("ok"):
            row["reason"] = "the request gave no answer"
            continue
        request = _request_of(record, feature, used)
        if request is None:
            row["reason"] = "the record has no segmentation request for this feature on its step"
            continue
        used.add(request["seq"])
        step, name = feature["step_index"], feature["camera"]
        node = record.observation_node(step)["cameras"].get(name)
        asked = next((item for item in request["request"]["args"] if isinstance(item, Mapping)), {})
        if node is None or _digest(asked.get("depth_m")) != _digest(node.get("depth_m")):
            row["reason"] = "the frame of the request is not the frame of its control step"
            continue
        if (step, name) not in cameras:
            cameras[(step, name)] = _rebuild(record.directory, node)
        camera = cameras[(step, name)]
        result = request.get("result") or {}
        found = [
            contracts.Segmentation(
                mask=load_array(record.directory, item["mask"]["$array"]),
                label=item["label"],
                score=item["score"],
                camera_name=item["camera_name"],
                frame=item["frame"],
                box_xyxy=None if item.get("box_xyxy") is None else _rebuild(record.directory, item["box_xyxy"]),
            )
            for item in list(result.get("segmentations") or ())[:MAX_CANDIDATES]
        ]
        row["candidates"] = [
            candidate_of(
                index,
                segmentation,
                cloud_of=lambda one, camera=camera: mask_to_point_cloud(camera, one, target_frame=BASE_FRAME),
                estimate_obb=estimate_oriented_bounding_box,
            )
            for index, segmentation in enumerate(found)
        ]
        row["recomputed"] = True
    return told


def agreement_with_record(told: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """How far the geometry computed now is from what the record kept of the same candidates.

    For a record of framework 0.5.0 or earlier the oriented box is what can
    be compared: its centre (``center_xyz``) and its sizes (``extents_xyz``).
    For a later record every numeric field of the description is compared.
    """
    center = size = 0.0
    compared = 0
    for row in told:
        if not row["recomputed"]:
            continue
        for now, then in zip(row["candidates"], row["recorded_candidates"], strict=False):
            pairs: list[tuple[Any, Any]] = []
            if row["recorded_geometry_schema"] == 1:
                pairs = [(now["obb_center_xyz_m"], then.get("center_xyz")), (now["obb_size_m"], then.get("extents_xyz"))]
            else:
                pairs = [(now[name], then.get(name)) for name in GEOMETRY_FIELDS if name.endswith("_m")]
            if any(a is None or b is None for a, b in pairs):
                continue
            compared += 1
            for position, (a, b) in enumerate(pairs):
                difference = float(np.max(np.abs(np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64))))
                if position == 0:
                    center = max(center, difference)
                else:
                    size = max(size, difference)
    return {
        "requests": sum(1 for row in told if row["recomputed"]),
        "candidates_compared": compared,
        "max_center_difference_m": center,
        "max_size_difference_m": size,
        "exact": compared > 0 and center <= EXACT_M and size <= EXACT_M,
    }


def for_export(told: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The requests told again as an export keeps them: without the recorded candidates, which the export has already."""
    return [{key: row[key] for key in EXPORT_KEYS} for row in told]


# ------------------------------------------------------------------------ a monitor, judged again
def replay_monitor(
    public_dir: Path | str,
    *,
    source: str,
    spec: MonitorSpec,
    sandbox: Sandbox,
    limits: ProcessLimits | None = None,
    features: Sequence[Mapping[str, Any]] | None = None,
    as_recorded: bool = False,
) -> dict[str, Any]:
    """Judge the recorded episode again with ``source`` and ``spec``, open loop. See the top of this module.

    ``features`` are the requests told again (:func:`recompute_features`);
    they are computed when not given. The monitor runs in the sandboxed
    monitor worker, as in a run. ``as_recorded=True`` gives the monitor the
    candidates exactly as the record kept them instead of the candidates
    told again: with the monitor that ran, the judgements of the record
    have to come out again, which is the check of this replay
    (:func:`same_as_recorded`).
    """
    declared = declare_monitor(source)  # the checks a run makes before it loads a source; ValueError with what is wrong
    record = _Record(public_dir)
    told = list(features) if features is not None else recompute_features(public_dir)
    on_record = {(row["step_index"], row["camera"], row["prompt"]): row for row in told if row["recomputed"]}
    limits = limits if limits is not None else ProcessLimits(program_s=600.0)
    budget = record.reset.get("limits", {}).get("step_budget")
    settle = record.reset.get("steps_charged_at_reset", 0)
    judgements: list[dict[str, Any]] = []
    not_replayable = 0
    with started_workers(sandbox, limits=limits, program_s=limits.program_s or 600.0, with_monitors=True) as workers:
        try:
            remote = workers.monitors.load(spec.name, declared.source, spec.progress_window_steps)
        except MonitorRefused as refused:
            raise ValueError(f"the monitor was refused when it was loaded: {refused}") from refused
        runner = MonitorRunner(spec, remote)
        for step in sorted(record.steps):
            if not runner.due(step):
                continue
            row = record.steps[step]
            observation = _rebuild(record.directory, row["observation"])
            command = row.get("command") or {}
            inputs = monitor_inputs(
                observation,
                velocity_measured=bool(row.get("velocity_measured")),
                commanded_gripper=command.get("gripper_position"),
            )
            missing = False
            for entry in spec.feature_requests():
                asked = {"module": entry["module"], "camera": entry["camera"], "prompt": entry["prompt"]}
                kept = on_record.get((step, entry["camera"], entry["prompt"]))
                time_s = record.time_of(step)
                if kept is None:
                    missing = True
                    value = {**asked, "ok": False, "candidates": (), "geometry_schema": GEOMETRY_SCHEMA, "request_index": None}
                    inputs[f"{FEATURE_INPUT}{entry['name']}"] = PublicInput(value, time_s, valid=False, source="not_on_record")
                else:
                    value = {
                        **asked,
                        "ok": True,
                        "candidates": tuple(dict(candidate) for candidate in kept["recorded_candidates" if as_recorded else "candidates"]),
                        "geometry_schema": kept["recorded_geometry_schema"] if as_recorded else GEOMETRY_SCHEMA,
                        "request_index": kept["request_index"],
                    }
                    if as_recorded and kept["recorded_geometry_schema"] == 1:
                        del value["geometry_schema"]  # a value of that time carried none
                    inputs[f"{FEATURE_INPUT}{entry['name']}"] = PublicInput(value, time_s, valid=True, source="recorded")
            not_replayable += 1 if missing else 0
            update = runner.update(
                inputs=inputs,
                action_intent={
                    "action": row.get("action"),
                    "joint_target": tuple(float(value) for value in command.get("joint_target") or ()),
                    "gripper_target": command.get("gripper_position"),
                },
                receipt={
                    "ok": True,
                    "step_index": step,
                    "time_s": observation.timestamp_s,
                    "steps_remaining": None if budget is None else budget - settle - step,
                },
                decision_time=observation.timestamp_s,
                step_index=step,
            )
            if update is not None:
                judgements.append({**update.to_mapping(), "feature_on_record": not missing})
    events: Counter[str] = Counter()
    for judgement in judgements:
        for event in judgement["deviation_events"]:
            events[str(event.get("event")) if isinstance(event, Mapping) else str(event)] += 1
    declared_at = next((row["step_index"] for row in judgements if row["request"] == "declare_done"), None)
    return {
        "open_loop": True,
        "features": "as recorded" if as_recorded else "told again",
        "framework_version": FRAMEWORK_VERSION,
        "record": Path(public_dir).name,
        "monitor": spec.name,
        "monitor_code_hash": declared.code_hash,
        "spec_hash": spec.content_hash(),
        "checks": len(judgements),
        "not_replayable": not_replayable,
        "goal_status": dict(Counter(row["goal_status"] for row in judgements)),
        "requests": dict(Counter(row["request"] for row in judgements)),
        "invalid": dict(Counter(reason for row in judgements for reason in row["validity"]["reasons"])),
        "deviation_events": dict(events),
        "first_supported_step": next((row["step_index"] for row in judgements if row["goal_status"] == "supported"), None),
        "first_declare_done_step": declared_at,
        "judgements": judgements,
    }


def same_as_recorded(public_dir: Path | str, replayed: Mapping[str, Any]) -> dict[str, Any]:
    """Whether a replay with the candidates as recorded gives the judgements the record holds for that monitor.

    Compared per check: the step, the goal status, the progress status, the
    request, the deviation events and the evidence references. A check the
    record holds as forced (the one after a hold) is not part of a replay.
    """
    recorded = [
        row
        for row in read_rows(public_dir, PUBLIC_RECORD)
        if row["record"] == "monitor" and row.get("monitor") == replayed["monitor"] and not row.get("forced")
    ]
    keys = ("step_index", "goal_status", "progress_status", "request", "deviation_events", "evidence_refs")
    then = {row["step_index"]: {key: row.get(key) for key in keys} for row in recorded}
    now = {row["step_index"]: {key: json.loads(json.dumps(row.get(key))) for key in keys} for row in replayed["judgements"]}
    differing = sorted(step for step in set(then) | set(now) if then.get(step) != now.get(step))
    return {"recorded": len(then), "replayed": len(now), "differing_steps": differing, "same": not differing and bool(then)}


# ------------------------------------------------------------------------------------- CLI
def main(arguments: list[str] | None = None) -> int:
    """``python -m friday_agent.replay PUBLIC [--monitor FILE --spec FILE] [--out FILE]``."""
    from friday_agent.libero_episode import spec_from_json
    from friday_agent.sandbox import verified_sandbox

    parser = argparse.ArgumentParser(description="CPU diagnostics from a public record")
    parser.add_argument("public", type=Path)
    parser.add_argument("--monitor", type=Path, help="a monitor source to judge the record again with")
    parser.add_argument("--spec", type=Path, help="its declaration")
    parser.add_argument("--as-recorded", action="store_true", help="give the monitor the candidates as the record kept them")
    parser.add_argument("--out", type=Path, help="where the full result is written (a file of the host)")
    options = parser.parse_args(arguments)
    told = recompute_features(options.public)
    result: dict[str, Any] = {"record": options.public.name, "features": agreement_with_record(told)}
    result["features"]["requests_on_record"] = len(told)
    if options.monitor is not None:
        if options.spec is None:
            parser.error("--monitor needs --spec")
        spec = spec_from_json(options.spec.read_text(encoding="utf-8"))
        replayed = replay_monitor(
            options.public,
            source=options.monitor.read_text(encoding="utf-8"),
            spec=spec,
            sandbox=verified_sandbox(),
            features=told,
            as_recorded=options.as_recorded,
        )
        result["monitor"] = replayed
        if options.as_recorded:
            result["same_as_recorded"] = same_as_recorded(options.public, replayed)
    if options.out is not None:
        full = {**result, "features_recomputed": for_export(told)}
        options.out.write_text(json.dumps(full, indent=1, sort_keys=True, allow_nan=False, default=_plain) + "\n", encoding="utf-8")
    shown = dict(result)
    if "monitor" in shown:
        shown["monitor"] = {key: value for key, value in shown["monitor"].items() if key != "judgements"}
    print(json.dumps(shown, indent=1, sort_keys=True, default=_plain))
    return 0


def _plain(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    raise TypeError(f"{type(value).__name__} is not written to a result")


if __name__ == "__main__":
    sys.exit(main())
