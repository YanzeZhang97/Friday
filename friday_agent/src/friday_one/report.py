"""What a practice run tells its Actor: its own public record, read through a whitelist, and nothing else.

The rule (design A §1.2, kept by the merged design §3): *a practice run tells nothing that is not already in the run's
public record*. Everything here is read from one file, ``record.jsonl`` of the run's public directory; no array archive
is opened, no file of the host is read, and a directory below ``host_only`` is refused before anything is opened. What
the report holds, and nothing else:

``ended``      how the episode ended: ``returned`` | ``raised`` (the exception's type and message as the record has them) |
               ``step_limit`` | ``time_limit`` | ``monitor_declared_done`` | ``monitor_stopped_unknown`` |
               ``recovery_limit`` | ``fault`` (what the record says of it) | ``incomplete`` (no end on record) |
               ``refused_before_start`` (no reset on record)
``steps``      the public control steps, and the simulated seconds at the last of them
``result``     the program's own return value (at most :data:`RESULT_CHARS` characters of JSON), and the end of what it
               printed (:data:`STDOUT_CHARS`)
``plan``       the planner's own rows of the run (``skill_search``): the skills it chose, each predicted effect with what
               was observed and its verdict, each step's judgement, its own account at the end
``calls``      per tool of the program and per provider: calls and failures (the ordered log is :func:`call_log`)
``monitor``    the rows of the program's own monitors
``frames``     the frame ids of the run whose images the record keeps at a key step (:func:`key_steps`), as
               ``run:<name>@<step>`` (step 0: the reset of the run)

No reading of a clock of the host is kept (``wall_ms``, ``duration_s``, ``plan_wall_s``): two executions of one program
from one start give the same report, and a report can be compared byte for byte. The success predicate, the
evaluations, object poses, simulator state and every file of ``host_only`` are outside what is read here; the
non-interference test of ``tests/unit/test_one_episodes_report.py`` holds the module to that.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

PUBLIC_RECORD = "record"  # friday_agent.recording.PUBLIC_RECORD: the rows of a public record are record.jsonl
HOST_ONLY = "host_only"
RESULT_CHARS = 16_000
STDOUT_CHARS = 4_000
KEY_STRIDE = 40
"""Every so many control steps a frame is kept, also inside a motion call (design §5)."""
IMAGE_FIELDS = ("rgb", "depth_m")
"""The arrays of a camera in a step row that a lean record keeps only at a key step."""
WALL_KEYS = frozenset({"wall_ms", "duration_s", "plan_wall_s"})
"""Readings of the host's clock in public rows: left out of a report, which holds simulated time only."""
PLAN_KINDS = ("start", "step_start", "step", "goal_observed", "revision", "end", "conclusion")
"""The rows of the planner a report carries; ``observation`` and ``search`` rows are counted, not carried."""
_TERMINATIONS = {
    "step_budget": "step_limit",
    "wall_clock": "time_limit",
    "declared_done": "monitor_declared_done",
    "stop_unknown": "monitor_stopped_unknown",
    "recovery_budget": "recovery_limit",
    "native_fault": "fault",
    "host_fault": "fault",
    "external": "fault",
}
_MOTION_EVENTS = ("motion_plan", "motion_check", "motion_execution", "motion_tracking", "action_execution", "release_check", "release_execution")


class NotPublic(ValueError):
    """A directory that is not a public record was given to a reader of public records."""


# ------------------------------------------------------------------------------- reading
def public_rows(public_dir: Path | str) -> list[dict[str, Any]] | None:
    """The rows of the public record in ``public_dir`` as written, or None where there is none. Refuses ``host_only``."""
    directory = Path(public_dir)
    for parts in (directory.parts, directory.resolve().parts):
        if HOST_ONLY in parts:
            raise NotPublic(f"{directory} is below {HOST_ONLY}: a report is read from the public record only")
    path = directory / f"{PUBLIC_RECORD}.jsonl"
    if not path.is_file():
        return None
    with open(path, encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def without_wall(value: Any) -> Any:
    """``value`` without any reading of the host's clock (:data:`WALL_KEYS`), at any depth."""
    if isinstance(value, Mapping):
        return {key: without_wall(item) for key, item in value.items() if key not in WALL_KEYS}
    if isinstance(value, list):
        return [without_wall(item) for item in value]
    return value


def readable(value: Any) -> Any:
    """A part of a public row for a reader without array tools: a small array as numbers, a large one as its type, shape and digest."""
    if isinstance(value, list):
        return [readable(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    if set(value) == {"$array"} and isinstance(value["$array"], Mapping):
        reference = value["$array"]
        if "data" in reference:
            return reference["data"]
        return {"$array_of": reference["dtype"], "shape": reference["shape"], "sha256": reference.get("sha256")}
    return {key: readable(item) for key, item in value.items() if key != "terminated"}


def _bounded(value: Any, limit: int) -> Any:
    text = json.dumps(value, sort_keys=True, allow_nan=False, default=str)
    if len(text) <= limit:
        return value
    return {"truncated": True, "characters": len(text), "head": text[:limit]}


# ------------------------------------------------------------------------------- frames
def reads_observation(row: Mapping[str, Any]) -> bool:
    """Whether a row that follows a step says that something read that step's observation.

    A monitor's judgement, a feature the host computed for a monitor, and a segmentation that answered (design §5:
    "at each successful ``segment_text``, where a monitor read an observation"). Each is told after the step it read.
    """
    if row.get("record") == "monitor":
        return True
    event = row.get("event")
    if event == "feature":
        return True
    return event == "provider_call" and row.get("method") == "segment_text" and row.get("ok") is True


def key_steps(rows: Sequence[Mapping[str, Any]], *, stride: int = KEY_STRIDE) -> list[int]:
    """The control steps whose frames a lean record keeps (design §5), from the rows of a record.

    The last step of every tool call that sent steps (the end of a motion call, and the start of the next one); the
    last step of the episode; every step a monitor, a feature or a segmentation that answered read; and every step
    that is a multiple of ``stride``. The reset (step 0) is kept by every record and is not listed here.
    """
    if type(stride) is not int or stride < 1:
        raise ValueError("the stride of key steps is a positive number of control steps")
    kept: set[int] = set()
    held: Mapping[str, Any] | None = None
    for row in rows:
        if row.get("record") == "step":
            if held is not None and held.get("call_index") != row.get("call_index"):
                kept.add(held["step_index"])
            held = row
            if row["step_index"] % stride == 0:
                kept.add(row["step_index"])
        elif held is not None and reads_observation(row):
            kept.add(held["step_index"])
    if held is not None:
        kept.add(held["step_index"])
    return sorted(kept)


def _images_kept(row: Mapping[str, Any]) -> bool:
    """Whether a reset or step row holds the images of its cameras (a lean row holds their digests instead)."""
    observation = row.get("observation")
    cameras = observation.get("cameras") if isinstance(observation, Mapping) else None
    if not isinstance(cameras, Mapping) or not cameras:
        return False
    return all(isinstance(camera.get(field), Mapping) and "$array" in camera[field] for camera in cameras.values() for field in IMAGE_FIELDS if field in camera)


def frame_ids(name: str, rows: Sequence[Mapping[str, Any]], *, stride: int = KEY_STRIDE) -> list[str]:
    """The ids of the frames of run ``name`` a role may now look at: the reset and the key steps whose images are on record."""
    by_step = {row["step_index"]: row for row in rows if row.get("record") == "step"}
    found = []
    reset = next((row for row in rows if row.get("record") == "reset"), None)
    if reset is not None and _images_kept(reset):
        found.append(f"run:{name}@0")
    found.extend(f"run:{name}@{step}" for step in key_steps(rows, stride=stride) if step in by_step and _images_kept(by_step[step]))
    return found


# ------------------------------------------------------------------------------- the report
def _ended(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if not any(row.get("record") == "reset" for row in rows):
        return {"how": "refused_before_start"}
    program = next((row for row in rows if row.get("event") == "program_end"), None)
    end = next((row for row in rows if row.get("event") == "episode_end"), None)
    told: dict[str, Any] = {}
    if end is None:
        how = "incomplete"
    else:
        termination = end.get("termination_reason")
        told["termination"] = termination
        told["declaration"] = end.get("declaration")
        if termination == "program_end":
            ending = None if program is None else program.get("ending")
            if ending == "result" and program.get("ok") is True:
                how = "returned"
            elif ending == "result":
                how = "raised"
            elif ending == "timeout":
                how = "time_limit"
            else:
                how = "fault"
        else:
            how = _TERMINATIONS.get(termination, "fault")
    if program is not None:
        told["program_ending"] = program.get("ending")
        error = program.get("error")
        if isinstance(error, Mapping):
            details = error.get("details") if isinstance(error.get("details"), Mapping) else {}
            told["error"] = {"code": error.get("code"), "type": details.get("exception_type"), "message": str(error.get("message") or "")[:2000]}
    faults = [row for row in rows if row.get("event") in ("host_fault", "native_fault")]
    if faults:
        told["faults"] = [{"event": row["event"], "fault": row.get("fault"), "exception_type": row.get("exception_type"), "step": row.get("step_index")} for row in faults]
    return {"how": how, **told}


def _counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    program = next((row for row in rows if row.get("event") == "program_end"), None)
    tools: dict[str, dict[str, int]] = {}
    for call in (program or {}).get("calls") or ():
        if not isinstance(call, Mapping):
            continue
        entry = tools.setdefault(str(call.get("tool")), {"calls": 0, "failed": 0})
        entry["calls"] += 1
        entry["failed"] += int(call.get("ok") is False)
    providers: dict[str, dict[str, int]] = {}
    for row in rows:
        if row.get("event") == "provider_call":
            entry = providers.setdefault(f"{row.get('provider')}.{row.get('method')}", {"calls": 0, "failed": 0})
            entry["calls"] += 1
            entry["failed"] += int(row.get("ok") is not True)
    return {"tools": dict(sorted(tools.items())), "providers": dict(sorted(providers.items()))}


def practice_report(public_dir: Path | str, *, name: str | None = None, stride: int = KEY_STRIDE) -> dict[str, Any]:
    """The report of one run, from the run's public record only (see the module's note). ``name``: the run's name, else the directory's."""
    directory = Path(public_dir)
    name = directory.name if name is None else name
    rows = public_rows(directory)
    if rows is None:
        return {"run": name, "ended": {"how": "refused_before_start"}, "steps": {"count": 0, "simulated_s": 0.0}, "result": None, "plan": [], "calls": {"tools": {}, "providers": {}}, "monitor": [], "frames": []}
    steps = [row for row in rows if row.get("record") == "step"]
    program = next((row for row in rows if row.get("event") == "program_end"), None)
    end = next((row for row in rows if row.get("event") == "episode_end"), None)
    planner = [row["planner"] for row in rows if row.get("event") == "skill_search" and isinstance(row.get("planner"), Mapping)]
    kinds: dict[str, int] = {}
    for row in planner:
        kinds[str(row.get("kind"))] = kinds.get(str(row.get("kind")), 0) + 1
    stdout = "" if program is None else str(program.get("stdout") or "")
    return {
        "run": name,
        "ended": _ended(rows),
        "steps": {
            "count": len(steps),
            "charged": None if end is None else end.get("charged_steps"),
            "simulated_s": float(steps[-1]["time_s"]) if steps else 0.0,
        },
        "result": None if program is None else _bounded(readable(without_wall(program.get("result"))), RESULT_CHARS),
        "stdout_tail": stdout[-STDOUT_CHARS:],
        "plan": {"rows": [readable(without_wall(row)) for row in planner if row.get("kind") in PLAN_KINDS], "kinds": dict(sorted(kinds.items()))},
        "calls": _counts(rows),
        "monitor": [readable(without_wall({key: value for key, value in row.items() if key not in ("record", "seq")})) for row in rows if row.get("record") == "monitor"],
        "frames": frame_ids(name, rows, stride=stride),
    }


def call_log(public_dir: Path | str) -> list[dict[str, Any]]:
    """The ordered log of what the program asked of the host, from the public record only: its tool calls, the
    provider calls made for them, and the host's rows about the motions it sent. No reading of the host's clock."""
    rows = public_rows(public_dir) or []
    program = next((row for row in rows if row.get("event") == "program_end"), None)
    told: list[dict[str, Any]] = []
    for call in (program or {}).get("calls") or ():
        if isinstance(call, Mapping):
            told.append({"kind": "tool", **readable(without_wall(dict(call)))})
    for row in rows:
        event = row.get("event")
        if event == "provider_call" or event in _MOTION_EVENTS or event == "feature":
            told.append({"kind": event, **readable(without_wall({key: value for key, value in row.items() if key not in ("record", "event")}))})
    # Tool calls are told in their own order; host rows by their place in the record.
    tools = [item for item in told if item["kind"] == "tool"]
    others = [item for item in told if item["kind"] != "tool"]
    return tools + others


def digest(report: Mapping[str, Any]) -> str:
    """The SHA-256 of a report's canonical JSON: two reports are the same report when their digests are."""
    return hashlib.sha256(json.dumps(report, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def text(report: Mapping[str, Any]) -> str:
    """The report as the canonical JSON text a tool result carries."""
    return json.dumps(report, sort_keys=True, allow_nan=False, indent=1)
