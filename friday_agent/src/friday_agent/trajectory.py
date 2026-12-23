"""A public record, exported for inspection the way ASPIRE v1 lays out a recorded run.

An offline role has file tools only: it cannot open the array archives of a
public record. This module turns one public record into files such a session
can read, and follows the conventions of ASPIRE v1's run artifacts
(``docs/run-artifacts.md`` and ``cap_harness.artifacts`` there) so that its
inspection workflow carries over::

    run.json                        task, limits, cameras, versions
    episode.json                    how the episode ended (never whether the task succeeded)
    source/program.py               the program that ran, when the caller gives it
    source/program-result.json      the program's own result and its tool calls
    trace/events.jsonl              span_start / span_end for every tool call and provider call
    trace/calls/call-NNNNNN-<name>/ input.json and output.json of each span
    episode/steps.jsonl, steps.csv  one row per control step: command and robot state
    media/keyframes/NNNNNN-<label>/ one PNG per camera before and after every motion call
    media/overlays/sam3-NNNNNN-*    the masks of a segmentation call over the frame it saw
    INDEX.md, index.json            which call has which steps, result and images
    digest.md                       how the episode ended and what its monitors judged, in runs of like judgements

What is reused. Keyframes and overlays are written by upstream's own recorder
code (``RunRecorder._keyframe`` and ``RunRecorder._segmentation_overlay``,
borrowed onto a small object that has the attributes they read), so names,
metadata and rendering are upstream's. The set of tools around which a
keyframe is taken is upstream's (a test compares it with upstream's source).

What differs, and why. (1) The source is the public record, after the
episode: nothing here runs during an episode and nothing reads the host's
record. There is no ``outcome.json`` and no ``evaluation/``. (2) There are no
videos; inside a motion call a frame is exported every ``frame_stride`` steps
under upstream's label for a still (``step-NNNN``). (3) Every image gets a
caption strip below the frame -- keyframe, call, step, time, camera -- and,
when the host gives a key, a four-character check code that exists in the
pixels only: a session that quotes it has received the image. The frame above
the strip is unchanged. (4) Depth is not exported: upstream attaches one
``.npy`` to its first keyframe, which a file tool cannot read. (5) The record
keeps a summary of a tool call's arguments, not the arguments; the request of
a provider call is kept in full. (6) ``terminated`` is left out of exported
results: behind the gate it is always false and says nothing.
"""

from __future__ import annotations

import contextlib
import csv
import dataclasses
import hashlib
import hmac
import io
import json
import threading
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from cap_harness.artifacts import RunRecorder, slug
from PIL import Image, ImageDraw, ImageFont

from friday_agent.api import MOTION_TOOLS  # the tools around which upstream's executor takes a keyframe, and Friday's own that sends control steps
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.providers import public_row
from friday_agent.rows import load_array, read_rows

STRIP_PX = 28
CHECK_ALPHABET = "BCDFGHJKLMNPQRSTVWXZ23456789"  # no vowels and no look-alikes: a code is never a word
PRIMARY = "primary"
PLANNER_EVENT = "skill_search"  # one row of the trace of the planner that ran a skill model (friday_agent.run)
_OTHER_EVENTS = ("run_manifest", "provider_call", "program_end", "episode_end", PLANNER_EVENT)


@dataclasses.dataclass(frozen=True)
class Export:
    """What an export wrote. ``codes`` (image path -> check code) is the host's: it is not in the export."""

    index: dict[str, Any]
    codes: dict[str, str]


class _UpstreamMedia:
    """Upstream's recorder code for keyframes and overlays, writing below a directory of ours."""

    _keyframe = RunRecorder._keyframe
    _segmentation_overlay = RunRecorder._segmentation_overlay

    def __init__(self, root: Path) -> None:
        self.root = root
        self.keyframe_index = 0
        self.overlay_index = 0
        self.step_count = 0
        self.depth_saved = True  # no depth .npy: a file tool cannot read it
        self.last_observation: Any = None


# ------------------------------------------------------------------------------- reading
def _values(node: Any) -> Any:
    """A small array of a row as nested lists; anything else as it is."""
    if isinstance(node, Mapping) and set(node) == {"$array"} and "data" in node["$array"]:
        return node["$array"]["data"]
    return node


def readable(value: Any) -> Any:
    """A part of a public row for a reader without array tools.

    A small array becomes a list; an archived array becomes its type, shape
    and digest (the form the record itself uses for the large arrays of a
    request); ``terminated`` is dropped.
    """
    if isinstance(value, list):
        return [readable(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    if set(value) == {"$array"}:
        reference = value["$array"]
        if "data" in reference:
            return reference["data"]
        return {"$array_of": reference["dtype"], "shape": reference["shape"], "sha256": reference["sha256"]}
    return {key: readable(item) for key, item in value.items() if key != "terminated"}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


class _Record:
    """The rows of one public record and the frames they refer to."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        # Rows of framework 0.4.0 and earlier can name a service of the host in a failure: told reduced.
        self.rows = [
            row if row.get("record") in ("reset", "step") else public_row(row)
            for row in read_rows(directory, PUBLIC_RECORD)
        ]
        self.reset = next(row for row in self.rows if row["record"] == "reset")
        self.steps = [row for row in self.rows if row["record"] == "step"]
        self.providers = [row for row in self.rows if row.get("event") == "provider_call"]
        self.monitors = [row for row in self.rows if row["record"] == "monitor"]
        self.program = next((row for row in self.rows if row.get("event") == "program_end"), None)
        self.end = next((row for row in self.rows if row.get("event") == "episode_end"), None)
        self.manifest = next((row["manifest"] for row in self.rows if row.get("event") == "run_manifest"), {})
        self._observations = {0: self.reset["observation"], **{row["step_index"]: row["observation"] for row in self.steps}}
        self.times = {0: self.reset.get("time_s", 0.0), **{row["step_index"]: row["time_s"] for row in self.steps}}

    @property
    def cameras(self) -> list[str]:
        return list(self.reset["observation"]["cameras"])

    def time_of(self, step: int) -> float:
        return float(self.times[step])

    def frame(self, step: int) -> SimpleNamespace:
        """The observation after ``step`` control steps, with the attributes upstream's recorder reads."""
        cameras = {
            name: SimpleNamespace(rgb=load_array(self.directory, camera["rgb"]["$array"]), frame=camera["frame"], depth_m=None)
            for name, camera in self._observations[step]["cameras"].items()
        }
        return SimpleNamespace(cameras=cameras)


# ------------------------------------------------------------------------------- linking
def _tool_name(call: Mapping[str, Any]) -> str:
    return str(call["tool"])


def _is_motion(call: Mapping[str, Any]) -> bool:
    return _tool_name(call) in MOTION_TOOLS


def _link(record: _Record) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]]]:
    """Which steps and which provider calls belong to which tool call.

    Rows written since framework 0.4.0 carry ``call_index``, the index of the
    tool call the host was serving. Rows without one are linked by their order:
    a provider call belongs to the tool of its own name, or else to the next
    motion call that sent steps, which then takes as many steps as its result
    says it executed.
    """
    calls = [dict(call) for call in (record.program or {}).get("calls", ())]
    linked = [{"call": call, "steps": [], "providers": []} for call in calls]
    by_index = {entry["call"]["index"]: entry for entry in linked}
    activity = [row for row in record.rows if row["record"] == "step" or row.get("event") == "provider_call"]
    unlinked: list[dict[str, Any]] = []
    if activity and all(row.get("call_index") is not None for row in activity):
        for row in activity:
            entry = by_index.get(row["call_index"])
            if entry is None:
                if row["record"] != "step":
                    unlinked.append(row)
            else:
                entry["steps" if row["record"] == "step" else "providers"].append(row)
        return linked, "recorded", unlinked

    position = 0
    for entry in linked:
        call = entry["call"]
        name = _tool_name(call).rsplit(".", 1)[-1]
        while position < len(activity) and activity[position].get("event") == "provider_call" and activity[position]["method"] == name:
            entry["providers"].append(activity[position])
            position += 1
        wanted = (call.get("outputs_summary") or {}).get("steps_executed") or 0
        if not _is_motion(call) or wanted <= 0:
            continue
        while position < len(activity) and len(entry["steps"]) < wanted:
            row = activity[position]
            entry["steps" if row["record"] == "step" else "providers"].append(row)
            position += 1
    unlinked.extend(row for row in activity[position:] if row.get("event") == "provider_call")
    return linked, "inferred", unlinked


# -------------------------------------------------------------------------------- images
def _font() -> Any:
    try:
        return ImageFont.load_default(size=15)
    except TypeError:  # an older Pillow: its fixed bitmap font
        return ImageFont.load_default()


def _check_code(key: bytes, name: str) -> str:
    digest = hmac.new(key, name.encode("utf-8"), hashlib.sha256).digest()
    return "".join(CHECK_ALPHABET[byte % len(CHECK_ALPHABET)] for byte in digest[:4])


_PLAIN_PNG = threading.RLock()


@contextlib.contextmanager
def _plain_png() -> Iterator[None]:
    """While upstream's renderer writes an overlay that :func:`_caption` opens and writes again at once: no ``optimize``.

    Upstream saves its overlay with ``optimize=True``, the smallest file Pillow can make and most of a second of one
    processor an image; the exporter then reads that file, adds the caption strip and writes the image again over it
    with ``compress_level=1``. A PNG holds its pixels without loss at every level, so what :func:`_caption` reads, and
    with it every byte of the export, is the same whether the file in between was made small or not, and nobody else
    reads that file. Here a save that asks for ``optimize`` in this thread is made at level 1 while the renderer runs;
    a save of another thread is left as it is.
    """
    with _PLAIN_PNG:
        save, thread = Image.Image.save, threading.get_ident()

        def plain(image: Image.Image, fp: Any, format: str | None = None, **params: Any) -> None:
            if threading.get_ident() == thread and params.get("optimize"):
                params = {**params, "optimize": False, "compress_level": 1}
            return save(image, fp, format, **params)

        Image.Image.save = plain  # type: ignore[method-assign]
        try:
            yield
        finally:
            Image.Image.save = save  # type: ignore[method-assign]


def _caption(path: Path, text: str, code: str | None) -> None:
    """Append the caption strip below the image at ``path``; the pixels above it stay as they are."""
    with Image.open(path) as opened:
        frame = opened.convert("RGB")
    canvas = Image.new("RGB", (frame.width, frame.height + STRIP_PX), (0, 0, 0))
    canvas.paste(frame, (0, 0))
    draw = ImageDraw.Draw(canvas)
    font = _font()
    top = frame.height + 5
    draw.text((6, top), text, fill=(255, 255, 255), font=font)
    if code is not None:
        label = f"chk {code}"
        width = int(draw.textlength(label, font=font)) + 12
        left = max(0, frame.width - width)
        draw.rectangle((left, frame.height, frame.width, frame.height + STRIP_PX), fill=(0, 0, 0))
        draw.text((left + 6, top), label, fill=(255, 220, 0), font=font)
    canvas.save(path, compress_level=1)


# -------------------------------------------------------------------------------- export
def export_trajectory(
    public_dir: Path | str,
    out_dir: Path | str,
    *,
    program_source: str | None = None,
    frame_stride: int = 20,
    check_key: bytes | None = None,
    features_recomputed: Sequence[Mapping[str, Any]] | None = None,
) -> Export:
    """Write the inspection export of the public record in ``public_dir`` to the new directory ``out_dir``.

    Only ``public_dir`` is read. ``check_key`` is the host's: with it every
    image gets a check code in its caption strip, and the codes are returned
    for the host and written nowhere in the export. ``features_recomputed``
    are the feature requests of the record told again under the present
    geometry description (:func:`friday_agent.replay.recompute_features`,
    itself made from ``public_dir`` only); they are written to
    ``trace/features-recomputed.jsonl``.
    """
    if type(frame_stride) is not int or frame_stride < 1:
        raise ValueError("frame_stride is a positive number of control steps")
    public_dir, out = Path(public_dir), Path(out_dir)
    out.mkdir(parents=True)  # FileExistsError when it was used: an export is written once
    record = _Record(public_dir)
    linked, linking, unlinked = _link(record)
    media = _UpstreamMedia(out)
    for name in ("media/keyframes", "media/overlays", "trace/calls", "episode", "source"):
        (out / name).mkdir(parents=True)
    codes: dict[str, str] = {}

    def stamp(path: Path, text: str) -> None:
        name = str(path.relative_to(out))
        code = None if check_key is None else _check_code(check_key, name)
        if code is not None:
            codes[name] = code
        _caption(path, text, code)

    def result_of(call: Mapping[str, Any]) -> dict[str, Any]:
        summary = call.get("outputs_summary") or {}
        return {
            "ok": call.get("ok"),
            "status": summary.get("status"),
            "steps_executed": summary.get("steps_executed"),
            "failure_code": call.get("failure_code"),
        }

    def keyframe(label: str, step: int, call: Mapping[str, Any], phase: str) -> str:
        media.last_observation, media.step_count = record.frame(step), step
        media._keyframe(label)
        directory = next(path for path in (out / "media/keyframes").iterdir() if path.name.startswith(f"{media.keyframe_index:06d}-"))
        metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        frame_rows = next(iter(media.last_observation.cameras.values())).rgb.shape[0]
        metadata.update(
            simulator_time_s=record.time_of(step),
            call_index=call["index"],
            tool=_tool_name(call),
            phase=phase,
            result=result_of(call),
            frame_rows=frame_rows,
            caption_strip_px=STRIP_PX,
        )
        _write_json(directory / "metadata.json", metadata)
        for camera in metadata["cameras"]:
            stamp(
                directory / metadata["cameras"][camera]["rgb"],
                f"{directory.name} | call {call['index']} {_tool_name(call)} | step {step} | t={record.time_of(step):.2f}s | {camera}",
            )
        return f"media/keyframes/{directory.name}"

    def overlay(row: Mapping[str, Any], call: Mapping[str, Any] | None) -> str | None:
        result = row.get("result")
        if not isinstance(result, Mapping) or result.get("$type") != "SegmentationSet" or not result.get("ok"):
            return None
        segmentations = [
            SimpleNamespace(
                mask=load_array(public_dir, item["mask"]["$array"]),
                label=item["label"],
                score=item["score"],
                camera_name=item["camera_name"],
                frame=item["frame"],
                box_xyxy=None if item.get("box_xyxy") is None else np.asarray(_values(item["box_xyxy"]), dtype=np.float64),
            )
            for item in result.get("segmentations", ())
        ]
        if not segmentations:
            return None
        step = row["step_index"]
        media.last_observation = record.frame(step)
        before = media.overlay_index
        with _plain_png():
            media._segmentation_overlay(SimpleNamespace(ok=True, segmentations=segmentations))
        if media.overlay_index == before:
            return None  # upstream's renderer found no camera for the masks
        stem = next(path.stem for path in (out / "media/overlays").glob(f"sam3-{media.overlay_index:06d}-*.json"))
        told = json.loads((out / "media/overlays" / f"{stem}.json").read_text(encoding="utf-8"))
        arguments = (row.get("request") or {}).get("args") or []
        prompt = next((item for item in arguments if isinstance(item, str)), None)
        told.update(
            step_index=step,
            simulator_time_s=record.time_of(step),
            call_index=None if call is None else call["index"],
            tool=None if call is None else _tool_name(call),
            provider=f"{row['provider']}.{row['method']}",
            prompt=prompt,
            caption_strip_px=STRIP_PX,
        )
        _write_json(out / "media/overlays" / f"{stem}.json", told)
        where = "no call" if call is None else f"call {call['index']} {_tool_name(call)}"
        stamp(out / "media/overlays" / f"{stem}.png", f"{stem} | {where} | step {step} | t={record.time_of(step):.2f}s | {prompt or ''}"[:120])
        return f"media/overlays/{stem}.png"

    # ---- the trace, the keyframes and the overlays, call by call
    events: list[dict[str, Any]] = []
    spans = 0

    def event(kind: str, **fields: Any) -> None:
        events.append({"event_index": len(events) + 1, "event": kind, **fields})

    def provider_span(row: Mapping[str, Any], parent: str | None, call: Mapping[str, Any] | None) -> tuple[str, str | None]:
        nonlocal spans
        spans += 1
        name = f"{row['provider']}.{row['method']}"
        span_id, directory = f"span-{spans:06d}", f"call-{spans:06d}-{slug(name)}"
        common = {"span_id": span_id, "parent_id": parent, "name": name, "category": "provider"}
        where = {"simulator_time_s": float(row["time_s"]), "step_index": row["step_index"], "call_index": None if call is None else call["index"]}
        _write_json(out / "trace/calls" / directory / "input.json", readable(row.get("request")))
        answer = readable(row.get("result")) if row.get("raised") is None else {"raised": row["raised"]}
        _write_json(out / "trace/calls" / directory / "output.json", answer)
        event("span_start", **common, **where)
        failed = row.get("ok") is False or row.get("raised") is not None
        event("span_end", **common, **where, ok=not failed, duration_s=row["wall_ms"] / 1000.0, raised=row.get("raised"))
        return directory, overlay(row, call)

    calls_told: list[dict[str, Any]] = []
    cursor = 0
    for entry in linked:
        call = entry["call"]
        spans += 1
        span_id, directory = f"span-{spans:06d}", f"call-{spans:06d}-{slug(_tool_name(call))}"
        steps = [row["step_index"] for row in entry["steps"]]
        start, end = cursor, (steps[-1] if steps else cursor)
        cursor = end
        common = {"span_id": span_id, "parent_id": None, "name": _tool_name(call), "category": "program", "call_index": call["index"]}
        _write_json(out / "trace/calls" / directory / "input.json", readable(call.get("inputs_summary")))
        summary = readable(call.get("outputs_summary") or {})
        _write_json(
            out / "trace/calls" / directory / "output.json",
            {
                **summary,
                "ok": call.get("ok"),
                "result_type": call.get("result_type"),
                "failure_code": call.get("failure_code"),
                "error_type": call.get("error_type"),
                "error_message": call.get("error_message"),
            },
        )
        told: dict[str, Any] = {
            "index": call["index"],
            "tool": _tool_name(call),
            "ok": call.get("ok"),
            "status": summary.get("status"),
            "failure_code": call.get("failure_code"),
            "error_type": call.get("error_type"),
            "duration_s": call.get("duration_s"),
            "steps": {"first": steps[0], "last": steps[-1], "count": len(steps)} if steps else None,
            "time_s": {"start": record.time_of(start), "end": record.time_of(end)},
            "span_id": span_id,
            "call_directory": f"trace/calls/{directory}",
            "provider_calls": [],
            "keyframes": [],
            "overlays": [],
        }
        event("span_start", **common, simulator_time_s=record.time_of(start), step_index=start)
        if _is_motion(call):
            told["keyframes"].append(keyframe(f"before-{_tool_name(call)}", start, call, "before"))
        for row in entry["providers"]:
            provider_directory, image = provider_span(row, span_id, call)
            told["provider_calls"].append(f"trace/calls/{provider_directory}")
            if image is not None:
                told["overlays"].append(image)
        if _is_motion(call):
            for step in steps:
                if step % frame_stride == 0 and start < step < end:
                    told["keyframes"].append(keyframe(f"step-{step:04d}", step, call, "during"))
            told["keyframes"].append(keyframe(f"after-{_tool_name(call)}", end, call, "after"))
        event(
            "span_end",
            **common,
            simulator_time_s=record.time_of(end),
            step_index=end,
            ok=call.get("ok"),
            duration_s=call.get("duration_s"),
            status=summary.get("status"),
            steps_executed=summary.get("steps_executed"),
            failure_code=call.get("failure_code"),
            error_type=call.get("error_type"),
        )
        calls_told.append(told)
    unlinked_told = []
    for row in unlinked:
        provider_directory, image = provider_span(row, None, None)
        unlinked_told.append({"call_directory": f"trace/calls/{provider_directory}", "overlay": image, "step_index": row["step_index"]})
    (out / "trace/events.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True, allow_nan=False) + "\n" for item in events), encoding="utf-8"
    )

    # ---- the steps
    call_of_step = {row["step_index"]: entry["call"]["index"] for entry in linked for row in entry["steps"]}
    step_rows = [_step_row(row, call_of_step.get(row["step_index"])) for row in record.steps]
    (out / "episode/steps.jsonl").write_text(
        "".join(json.dumps(item, sort_keys=True, allow_nan=False) + "\n" for item in step_rows), encoding="utf-8"
    )
    (out / "episode/steps.csv").write_text(_steps_table(step_rows), encoding="utf-8")
    if record.monitors:
        (out / "trace/monitors.jsonl").write_text(
            "".join(json.dumps(readable(row), sort_keys=True, allow_nan=False) + "\n" for row in record.monitors), encoding="utf-8"
        )
    recomputed = None if features_recomputed is None else [
        {key: value for key, value in row.items() if key != "recorded_candidates"} for row in features_recomputed
    ]
    if recomputed:
        (out / "trace/features-recomputed.jsonl").write_text(
            "".join(json.dumps(item, sort_keys=True, allow_nan=False) + "\n" for item in recomputed), encoding="utf-8"
        )
    planner_rows = _planner_rows(record)
    if planner_rows:
        (out / "trace/search.jsonl").write_text(
            "".join(json.dumps(readable(row), sort_keys=True, allow_nan=False) + "\n" for row in planner_rows), encoding="utf-8"
        )
    others = [row for row in record.rows if row["record"] == "event" and row.get("event") not in _OTHER_EVENTS]
    if others:
        (out / "trace/other-events.jsonl").write_text(
            "".join(json.dumps(readable(row), sort_keys=True, allow_nan=False) + "\n" for row in others), encoding="utf-8"
        )

    # ---- the run, the episode, the program
    first_camera = next(iter(record.reset["observation"]["cameras"].values()))
    period = record.time_of(record.steps[0]["step_index"]) - record.time_of(0) if record.steps else None
    run = {
        "source": "public record only",
        "task": record.reset.get("task"),
        "mode": record.reset.get("mode"),
        "limits": record.reset.get("limits"),
        "monitors": record.reset.get("monitors"),
        "framework_version": record.reset.get("framework_version"),
        "versions": {key: record.manifest.get(key) for key in ("bundle_hash", "program_hash", "tool_list_hash", "framework", "upstream")},
        "cameras": record.cameras,
        "camera_size": first_camera["rgb"]["$array"]["shape"][:2],
        "control_period_s": period,
        "capture": {"keyframe_stride_steps": frame_stride, "videos": False, "depth": "not exported", "caption_strip_px": STRIP_PX},
    }
    _write_json(out / "run.json", run)
    end = record.end or {}
    program = record.program or {}
    episode = {
        "termination_reason": end.get("termination_reason"),
        "declaration": end.get("declaration"),
        "control_steps": len(record.steps),
        "settle_steps": record.reset.get("steps_charged_at_reset"),
        "sent_steps": end.get("sent_steps"),
        "charged_steps": end.get("charged_steps"),
        "recoveries_used": end.get("recoveries_used"),
        "lifecycle_events": readable(end.get("lifecycle_events")),
        "program": {key: readable(program.get(key)) for key in ("ending", "ok", "error")},
        "monitor_judgements": len(record.monitors),
    }
    _write_json(out / "episode.json", episode)
    _write_json(
        out / "source/program-result.json",
        {key: readable(program.get(key)) for key in ("ok", "ending", "error", "result", "stdout", "calls")},
    )
    if program_source is not None:
        (out / "source/program.py").write_text(program_source, encoding="utf-8")

    index = {
        "source": "public record only",
        "linking": linking,
        "episode": {key: episode[key] for key in ("termination_reason", "declaration", "control_steps", "settle_steps")},
        "calls": calls_told,
        "provider_calls_outside_a_call": unlinked_told,
        "keyframes": media.keyframe_index,
        "overlays": media.overlay_index,
    }
    _write_json(out / "index.json", index)
    (out / "INDEX.md").write_text(_index_text(index, run), encoding="utf-8")
    (out / "digest.md").write_text(digest_text(record, episode), encoding="utf-8")
    (out / "README.md").write_text(
        _readme(
            run,
            linking,
            coded=check_key is not None,
            monitored=bool(record.monitors),
            recomputed=bool(recomputed),
            planned=bool(planner_rows),
            origins=any(row.get("event") == "call_origin" for row in others),
            actions=any(row.get("event") == "action_execution" for row in others),
            checks=any(row.get("event") == "motion_check" for row in others),
            # Framework 0.36.0: the rows of a followed path and of a release are told of a record that can hold them.
            followed="motion_tracking" in record.reset,
            given_starts=any(row.get("event") in ("motion_check", "release_check") and row.get("start") == "given" for row in others),
        ),
        encoding="utf-8",
    )
    return Export(index=index, codes=codes)


def _events_of(row: Mapping[str, Any]) -> str:
    names = sorted({str(event.get("event")) if isinstance(event, Mapping) else str(event) for event in row.get("deviation_events") or ()})
    return ", ".join(names) or "-"


def _cell(value: Any, limit: int = 220) -> str:
    text = " ".join(str(value).split()).replace("|", "/")
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _planner_rows(record: _Record) -> list[dict[str, Any]]:
    """The rows of the planner's trace, each with the control step it was written at."""
    return [
        {"step_index": row.get("step_index"), **dict(row.get("planner") or {})}
        for row in record.rows
        if row["record"] == "event" and row.get("event") == PLANNER_EVENT
    ]


def _planner_digest(rows: list[dict[str, Any]]) -> list[str]:
    """What the planner of a skill model did, in a short table; it restates rows of ``trace/search.jsonl``."""
    if not rows:
        return []
    start = next((row for row in rows if row.get("kind") == "start"), {})
    end = next((row for row in reversed(rows) if row.get("kind") == "end"), None)
    lines = [
        "## What the planner did",
        "",
        f"Ordering `{start.get('ordering')}`. One line per search, executed skill and revision; `trace/search.jsonl` has every",
        "candidate, condition, prediction and check in full.",
        "",
        "| step | what | detail |",
        "| --- | --- | --- |",
    ]
    for row in rows:
        kind, step = row.get("kind"), row.get("step_index")
        if kind == "observation":
            facts = row.get("facts") or {}
            lines.append(
                f"| {step} | observation {row.get('index')}{' (for ' + ', '.join(row['focus']) + ')' if row.get('focus') else ''} | "
                f"{len(facts)} facts known, unknown: {', '.join(row.get('unknown') or []) or 'none'}"
                f"{'; error: ' + _cell(row['error']) if row.get('error') else ''} |"
            )
        elif kind == "search":
            passes = row.get("passes") or []
            considered = sum(len(told.get("considered") or []) + (told.get("considered_omitted") or 0) for told in passes)
            complete = sum(len(told.get("complete") or []) for told in passes)
            chosen = row.get("chosen")
            sequence = "none" if chosen is None else " -> ".join(step_["skill"] for step_ in chosen["steps"])
            estimate = "" if chosen is None else f" (estimate {chosen['estimate']}, {chosen['cost_steps']:g} steps expected)"
            lines.append(
                f"| {step} | search {row.get('index')} | {considered} candidates considered in {len(passes)} pass{'es' if len(passes) != 1 else ''}, "
                f"{complete} complete sequences; chosen: {sequence}{estimate}; {_cell(row.get('why'))} |"
            )
        elif kind == "step":
            execution = row.get("execution") or {}
            effects = ", ".join(f"{effect['fact']} {effect['verdict']}" for effect in row.get("effects") or []) or "no predicted fact"
            deviations = "; deviations: " + "; ".join(_cell(item.get("what"), 80) for item in row["deviations"]) if row.get("deviations") else ""
            lines.append(
                f"| {step} | executed `{row.get('skill')}` | execution {execution.get('status')}"
                f"{' (' + str(execution['reason']) + ')' if execution.get('reason') else ''}; {effects}{deviations}; judged {row.get('judgement')} |"
            )
        elif kind == "revision":
            lines.append(
                f"| {step} | revision {row.get('index')} | after a step judged {row.get('after_judgement')}: "
                f"{' -> '.join(row.get('new_plan') or []) or 'nothing'} in place of {' -> '.join(row.get('remainder_of_last_plan') or []) or 'nothing'} |"
            )
        elif kind == "goal_observed":
            lines.append(f"| {step} | goal observed | {_cell(row.get('evidence'))} |")
        elif kind == "conclusion":
            # The model's own account at the end of the episode (framework 0.12.0): what it said, restated.
            requirements = "; ".join(f"{_cell(item.get('name'), 60)}: {item.get('status')}" for item in row.get("requirements") or []) or "none named"
            request = row.get("revision_request")
            asked = "none" if not request else _cell(request.get("what"), 120)
            lines.append(
                f"| {step} | the model's own account | task {row.get('task')}; requirements: {requirements}; revision request: {asked}"
                f"{'; raised: ' + _cell(row['error']) if row.get('error') else ''} |"
            )
    if end is not None:
        counters = end.get("counters") or {}
        shown = ", ".join(
            f"{name} {counters.get(name)}"
            for name in ("searches", "candidates", "generator_calls", "condition_evaluations", "solver_calls_planning", "perception_calls_planning", "execution_attempts", "revisions")
        )
        lines += ["", f"The planner ended: {_cell(end.get('why'))}. Counts: {shown}.", ""]
    else:
        lines += ["", "The planner wrote no `end` row: it did not run to its end.", ""]
    return lines


def digest_text(record: _Record, episode: Mapping[str, Any]) -> str:
    """A short table of what the monitors of an episode judged, made from its public record.

    Consecutive judgements of one monitor with the same goal status, the same
    request and the same events are one line: the steps of the first and the
    last, how many, and the monitor's own first evidence line at the first
    of them. It restates rows of ``trace/monitors.jsonl``; it adds no
    judgement of the host and nothing that is not in the record.
    """
    lines = [
        "# Digest of this episode",
        "",
        "Made from the public record of the episode by the exporter: a shorter way into the same rows. It is not a",
        "judgement of the host, and it does not say whether the task succeeded.",
        "",
        f"The episode ended by `{episode.get('termination_reason')}`, declaration `{episode.get('declaration')}`, after "
        f"{episode.get('control_steps')} control steps. The program ended `{(episode.get('program') or {}).get('ending')}`.",
        "",
    ]
    lines += _planner_digest(_planner_rows(record))
    if not record.monitors:
        lines += ["No monitor judged in this episode.", ""]
        return "\n".join(lines)
    by_monitor: dict[str, list[Mapping[str, Any]]] = {}
    for row in record.monitors:
        by_monitor.setdefault(row["monitor"], []).append(row)
    for name, rows in by_monitor.items():
        lines += [
            f"## Monitor `{name}`: {len(rows)} judgements",
            "",
            "One line for each run of like judgements (same goal status, same request, same events, both forced or not).",
            "The evidence is the monitor's own first evidence line at the first check of the run; `trace/monitors.jsonl`",
            "has every check in full.",
            "",
            "| steps | checks | goal status | request | events | evidence at the first check |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        groups: list[dict[str, Any]] = []
        for row in rows:
            key = (row["goal_status"], row["request"], _events_of(row), bool(row.get("forced")), bool(row["validity"]["valid"]))
            if groups and groups[-1]["key"] == key:
                groups[-1]["last"] = row["step_index"]
                groups[-1]["count"] += 1
                continue
            evidence = list(row.get("evidence_refs") or ())
            reasons = list(row["validity"].get("reasons") or ())
            groups.append(
                {
                    "key": key,
                    "first": row["step_index"],
                    "last": row["step_index"],
                    "count": 1,
                    "evidence": _cell(evidence[0]) if evidence else ("not valid: " + ", ".join(map(str, reasons)) if reasons else "-"),
                }
            )
        for group in groups:
            status, request, events, forced, _valid = group["key"]
            steps = str(group["first"]) if group["first"] == group["last"] else f"{group['first']}-{group['last']}"
            lines.append(
                f"| {steps} | {group['count']} | {status}{' (forced check)' if forced else ''} | {request} | {events} | {group['evidence']} |"
            )
        lines.append("")
    asked = [row for row in record.rows if row.get("event") == "monitor_request"]
    if asked:
        lines += ["## What the monitors' requests did", ""]
        for row in asked:
            outcome = f": {row['outcome']}" if row.get("outcome") else ""
            hold = f" (hold {row['hold_steps_sent']})" if row.get("hold_steps_sent") is not None else ""
            lines.append(f"- `{row.get('monitor')}` {row.get('request')} at step {row.get('step_index')}{outcome}{hold}")
        lines.append("")
    return "\n".join(lines)


def _step_row(row: Mapping[str, Any], call_index: int | None) -> dict[str, Any]:
    state = row["observation"]["robot_state"]
    pose = state["end_effector_poses"][PRIMARY]
    return {
        "step_index": row["step_index"],
        "simulator_time_s": float(row["time_s"]),
        "call_index": call_index,
        "action": row.get("action"),
        "phase": row.get("phase"),
        "command": readable(row.get("command")),
        "robot_state": {
            "joint_positions": _values(state["joint_positions"][PRIMARY]),
            "joint_velocities": _values(state["joint_velocities"][PRIMARY]),
            "gripper_position": state["gripper_positions"][PRIMARY],
            "end_effector_pose": {
                "position": _values(pose["position"]),
                "quaternion_wxyz": _values(pose["quaternion_wxyz"]),
                "frame": pose["frame"],
            },
        },
        "velocity_measured": row.get("velocity_measured"),
        "ok": True,
    }


def _steps_table(rows: list[dict[str, Any]]) -> str:
    """The steps as one line each, rounded to four decimals: short to read, not for exact numbers."""
    header = ["step", "time_s", "call", "tool"]
    header += [f"q{joint}" for joint in range(1, 8)] + [f"dq{joint}" for joint in range(1, 8)]
    header += ["gripper", "ee_x", "ee_y", "ee_z", "ee_qw", "ee_qx", "ee_qy", "ee_qz"]
    header += [f"target_q{joint}" for joint in range(1, 8)] + ["target_gripper"]
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(header)

    def short(value: Any) -> str:
        return "" if value is None else f"{float(value):.4f}"

    for row in rows:
        state, command = row["robot_state"], row["command"] or {}
        target = list(command.get("joint_target") or [])
        target += [None] * (7 - len(target))
        writer.writerow(
            [row["step_index"], f"{row['simulator_time_s']:.2f}", "" if row["call_index"] is None else row["call_index"], row["action"] or ""]
            + [short(value) for value in state["joint_positions"]]
            + [short(value) for value in state["joint_velocities"]]
            + [short(state["gripper_position"])]
            + [short(value) for value in state["end_effector_pose"]["position"]]
            + [short(value) for value in state["end_effector_pose"]["quaternion_wxyz"]]
            + [short(value) for value in target[:7]]
            + [short(command.get("gripper_position"))]
        )
    return text.getvalue()


def _index_text(index: Mapping[str, Any], run: Mapping[str, Any]) -> str:
    episode = index["episode"]
    lines = [
        "# Index of this episode",
        "",
        f"Task as the robot was told it: \"{(run.get('task') or {}).get('language')}\". "
        f"{episode['control_steps']} control steps after {episode['settle_steps']} settle steps; "
        f"ended by `{episode['termination_reason']}`, declaration `{episode['declaration']}`.",
        "",
        "| call | tool | result | steps | time (s) | keyframes | overlays |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for call in index["calls"]:
        result = "ok" if call["ok"] else f"failed: {call['failure_code'] or call['error_type'] or call['status']}"
        if call["status"] and call["ok"]:
            result = f"ok ({call['status']})"
        steps = "-" if call["steps"] is None else f"{call['steps']['first']}-{call['steps']['last']} ({call['steps']['count']})"
        keyframes = "<br>".join(name.rsplit("/", 1)[-1] for name in call["keyframes"]) or "-"
        overlays = "<br>".join(name.rsplit("/", 1)[-1] for name in call["overlays"]) or "-"
        lines.append(
            f"| {call['index']} | `{call['tool']}` | {result} | {steps} | "
            f"{call['time_s']['start']:.2f}-{call['time_s']['end']:.2f} | {keyframes} | {overlays} |"
        )
    lines += [
        "",
        "Inputs and outputs of a call: `trace/calls/` (the directory of each call is in `index.json`). "
        "Every control step: `episode/steps.csv`.",
        "",
    ]
    return "\n".join(lines)


def _readme(
    run: Mapping[str, Any],
    linking: str,
    *,
    coded: bool,
    monitored: bool = False,
    recomputed: bool = False,
    planned: bool = False,
    origins: bool = False,
    actions: bool = False,
    checks: bool = False,
    followed: bool = False,
    given_starts: bool = False,
) -> str:
    """``followed`` (framework 0.36.0): the record is of an episode whose joint paths were followed by measurement (its
    reset says so; frameworks 0.34.0 and later, unless the episode sent upstream's loops). Only then does the text tell
    of the rows such an episode writes; a record of upstream's loops is described as before framework 0.34.0."""
    height, width = run["camera_size"]
    code = (
        "and a four-character check code at its right end. When you rely on an image, quote its check code "
        "beside the file name: the code is in the pixels only."
        if coded
        else "(this export carries no check code)."
    )
    link = (
        "Steps and provider calls were recorded with the index of the tool call they belong to."
        if linking == "recorded"
        else "This record was written before rows carried the index of their tool call: steps and provider "
        "calls are assigned to calls by their order (a motion call takes as many steps as its result says it executed)."
    )
    monitor_rows = ""
    if monitored:
        monitor_rows += (
            "| `trace/monitors.jsonl` | every judgement of a monitor: the step, what it judged, its deviation events, "
            "its evidence references, what it asked for, and why a check was not valid |\n"
            "| `trace/other-events.jsonl` | the other rows of the record, among them every feature the host computed "
            "for a monitor (`event: feature`, with the value the monitor was given) and what a monitor's request did |\n"
        )
    if recomputed:
        monitor_rows += (
            "| `trace/features-recomputed.jsonl` | every feature request of this episode once more, with the geometry "
            "of each candidate as `monitor_guide.md` now defines it, computed from the mask and the depth image the "
            "record keeps of that request (`recomputed: false` with a reason where that could not be done). The values "
            "in `trace/other-events.jsonl` are what the monitor was given when the episode ran |\n"
        )
    if planned:
        monitor_rows += (
            "| `trace/search.jsonl` | the trace of the planner that ran the skill model, one row per event with the control "
            "step it happened at: `start` (the ordering, the bounds, each skill's conditions and effects with their "
            "reliabilities), `observation` (the facts `observe` returned), `search` (every candidate that was considered "
            "with the status and evidence of each condition, the facts each check read, the predicted facts, the estimate; "
            "the complete sequences; the one that was chosen and why), `step_start` and `step` (how the skill's execution "
            "ended, each predicted fact beside the observed one, the completion and deviation checks, the judgement), "
            "`revision`, `goal_observed`, `end` (the counts of the episode, and under `episode_end` the public reason by "
            "which the episode ended when it ended while the program ran) |\n"
        )
    if origins:
        # Framework 0.14.0: the record names the functions of the program that issued each tool call.
        monitor_rows += (
            "| `trace/other-events.jsonl`, rows `call_origin` | for every tool call made from a function of the program: "
            "`call_index` (the call of `INDEX.md`), `tool`, and `by`, the functions that were on the call stack, the "
            "outermost first, each with the line of `source/program.py` it was at. A call from the top level of the "
            "source has no such row |\n"
        )
    if actions:
        # Framework 0.21.2: every action is a row, also one that sent no trajectory.
        monitor_rows += (
            "| `trace/other-events.jsonl`, rows `action_execution` | one row at the end of every call of a tool that sends "
            "control steps (`move_to_pose`, `move_to_joints`, `execute_trajectory`, the gripper tools, `go_home`, `step`): "
            "`action` (the tool), `call_index`, `steps` (the control steps sent while it was open: its own, those of whatever "
            "it called underneath, and the steps the arm was held for after a declaration made during it), "
            "`outcome` (`completed`, `cancelled`, `episode_ended`, `failed` with `error_code`, `raised` with "
            "`exception_type`), for a cancelled or ended action `action_completed` (whether the tool had reached its own "
            "end), and `checked_path`: true only when what was sent is a path the planner that checks collisions issued. "
            "A servo of the joints, a straight line between two configurations, the gripper and a single step are not "
            "checked against the scene: their rows say `checked_path` false"
            + (
                " |\n"
                if not followed
                else ". From framework 0.34.0 a row also has `tracking` "
                "when the action sent a joint path (`followed`, `stalled`, `budget`, `interrupted`, `episode_ended`: how the last "
                "path it sent was followed by the measured joints), `tracking_waited_steps` and, for several paths, "
                "`tracked_paths`. That is another thing than `checked_path`: whether the arm was on the path, not whether the "
                "path was free. A row of `execute_release` has `checked_release` |\n"
                "| `trace/other-events.jsonl`, rows `motion_tracking` | from framework 0.34.0, one row for every joint path "
                "that was sent: `action`, `waypoints` (of the path as it was given), `points` (the control steps it was cut "
                "into), `points_not_asked`, `steps`, `waited_steps`, `max_lag_rad`, `lag_rad`, `outcome` |\n"
                "| `trace/other-events.jsonl`, rows `release_check` and `release_execution` | from framework 0.35.0, one row for "
                "every call of `check_release` (what was asked, the verdict `status`, and for a refusal `phase`, `kind`, `part`, "
                "`gap_m`, `scene_point`; for a validated one `release_window`, `clearance_m`, `unseen_share`) and of "
                "`execute_release` (`outcome`, `window_point`, `joint_error_rad`, `opening_steps`, the tracking of the retreat) |\n"
            )
        )
    if checks:
        # Framework 0.23.0: a path a program proposed and the planner that checks collisions only checked.
        monitor_rows += (
            "| `trace/other-events.jsonl`, rows `motion_check` | one row for every call of `check_motion`: `targets`, "
            "`carried`, `absent`, the verdict (`status`, `kind`), `waypoints` (the control steps the path is sent in), for a "
            "validated path `duration_s`, `hand_travel_m`, `max_line_deviation_m`, `max_orientation_deviation_deg` and "
            "`trajectory_sha256`, for a refused one `first_infeasible_point` and `at_fraction`. The action that sends a "
            "validated one has `checked_path` true and `checked_by` `check_motion` |\n"
        )
    if given_starts:
        monitor_rows += (
            "| `trace/other-events.jsonl`, those rows `motion_check` and `release_check` whose `start` is `given` | an answer about "
            "a start the arm was not at. Its `ok` is false whatever its `status`, it has no path, no `trajectory_sha256`, and "
            "nothing of it was sent: what is said of a validated path and of a validated release holds of the other rows |\n"
        )
    return f"""# How to read this episode

This is one finished episode, exported from its public record. It follows the layout of ASPIRE v1's
recorded runs. Start with `INDEX.md`.

| Path | What it is |
| --- | --- |
| `INDEX.md`, `index.json` | every tool call of the program with its result, its control steps and its images |
| `digest.md` | how the episode ended and, in a short table, what its monitors judged: one line for each run of like judgements, with the monitor's own evidence line. Made from the same record; a way in, not a replacement of the trace |
| `run.json` | the task as the robot was told it, the limits, the cameras, the versions |
| `episode.json` | how the episode ended: the reason, the number of steps, the declaration |
| `source/program.py` | the program that ran |
| `source/program-result.json` | what the program returned and the summary of each of its tool calls |
| `trace/events.jsonl` | one `span_start` and one `span_end` per tool call (`category: program`) and per perception or planning request made for it (`category: provider`, `parent_id` is the tool call), with the step and the simulator time |
| `trace/calls/call-NNNNNN-<name>/` | `input.json` and `output.json` of each span. For a tool call the record keeps a summary of the arguments (types, and the values of numbers given by keyword); for a provider request it keeps the request and the answer |
| `episode/steps.csv` | one line per control step: joint angles `q1..q7` (rad), joint velocities `dq1..dq7` (rad/s), gripper, end-effector pose in `robot_base`, and the commanded joint target; four decimals |
| `episode/steps.jsonl` | the same steps with every digit |
| `media/keyframes/NNNNNN-<label>/<camera>.png` | the camera frames immediately before (`before-<tool>`) and after (`after-<tool>`) every motion call, and every {run['capture']['keyframe_stride_steps']} steps inside one (`step-NNNN`); `metadata.json` beside them names the step, the time, the call and how the call ended |
| `media/overlays/sam3-NNNNNN-<camera>.png` | the masks a segmentation request returned, drawn over the frame it was given, each with its number, label and score; the `.json` beside it lists them |
{monitor_rows.rstrip()}

Images are PNG files, {width}x{height} pixels plus a caption strip of {STRIP_PX} pixels below the frame. The
strip names the keyframe, the call, the step, the simulator time and the camera, {code}

What is not here. This export does not say whether the task succeeded: the simulator's reward and
success flag are not part of a public record. There is no video and no depth image. A result never
carries `terminated`. A tool call that returned `ok: false` says what the tool reported, not why.

{link}
"""
