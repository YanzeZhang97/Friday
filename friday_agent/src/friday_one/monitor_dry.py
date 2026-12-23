"""The Actor's monitor called before an episode, and what a monitor did in one (Friday 1.0.1, track A).

**The dry call** (:func:`dry_run`). ``check`` parsed a monitor and never ran it, and a check of a monitor that raises is
read as ``unknown`` and ``continue``: a monitor that raises at every check guards nothing and nothing says so. Here the
monitor is loaded by the monitor worker of an episode, in its sandbox, with the state object of an episode
(``isolation.loading.ShortTermState``), and judged by the runner of an episode (:class:`friday_agent.monitoring.MonitorRunner`)
on control steps a run the Actor holds recorded: the public inputs as they were, by the function that names them for a
run. Nothing is simulated and no service is asked. A feature the Host computes is the one input a record of another
monitor does not hold; it is given in the two forms an answer has, without a candidate and with one whose geometry is
computed from the recorded depth.

**What is concluded.** ``raises`` only when the monitor raised in *every* call made, over several recorded moments and both
forms of a feature: such a monitor has judged nothing by the first checks of a run. One that raises in some calls, or
answers what a run does not take, is told and not refused; no call at all (no record, an input the record does not hold, a
worker that was lost) concludes nothing.

**What is told of an error.** Its type, its line in the monitor and how many calls raised it. Its message can hold the values it was
raised on, and of the Host's look an Actor may see the reset alone (its frame ``start``), not the recorded steps after it. So no
message of a call on a recorded step leaves :func:`_dry_run`. The message told is that of one more call, made only when the monitor
raised, with a state of its own on the observation at the reset, and only where it raised the same type at the same line. That
call is no part of the judgement and is not counted.

**Health** (:func:`health`). Three recorded facts of a run's monitor, which decide nothing: it *ran* (checks that did not
raise), it *answered* (a goal or progress status other than ``unknown``), it *acted* (a deviation event, or a request other
than ``continue``). They are kept apart because each can hold without the next.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

CALLS = 6  # recorded control steps a dry call judges at most, spread over the record
CAMERA = "camera."


def _candidate(observation: Any, camera: str) -> dict[str, Any] | None:
    """A candidate as a check of a run is given one: a box in the middle of the recorded frame, with the geometry the Host's own functions compute from its depth."""
    from types import SimpleNamespace

    from cap_harness.geometry import estimate_oriented_bounding_box, mask_to_point_cloud

    from friday_agent.features import candidate_of

    seen = observation.cameras.get(camera)
    if seen is None:
        return None
    height, width = np.asarray(seen.depth_m).shape
    mask = np.zeros((height, width), dtype=bool)
    mask[height * 2 // 5:height * 3 // 5, width * 2 // 5:width * 3 // 5] = True
    box = (float(width * 2 // 5), float(height * 2 // 5), float(width * 3 // 5), float(height * 3 // 5))
    return candidate_of(0, SimpleNamespace(score=0.5, box_xyxy=box, mask=mask), estimate_obb=estimate_oriented_bounding_box,
                        cloud_of=lambda item: mask_to_point_cloud(item.mask, seen.depth_m, seen.intrinsics, seen.camera_pose))


def _moments(directory: Path) -> list[tuple[int, dict[str, Any], Mapping[str, Any], Any]]:
    """Up to :data:`CALLS` recorded control steps: ``(step, inputs, row, observation)``."""
    from friday_agent import replay
    from friday_agent.public_feedback import monitor_inputs

    record = replay._Record(directory)
    steps = sorted(record.steps)
    chosen = steps if len(steps) <= CALLS else [steps[round(index * (len(steps) - 1) / (CALLS - 1))] for index in range(CALLS)]
    told = []
    for step in chosen:
        row = record.steps[step]
        observation = replay._rebuild(record.directory, row["observation"])
        inputs = monitor_inputs(observation, velocity_measured=bool(row.get("velocity_measured")), commanded_gripper=(row.get("command") or {}).get("gripper_position"))
        told.append((step, inputs, row, observation))
    return told


def dry_run(source: str, spec_text: str, record: Path | str | None, *, sandbox: Any = None) -> dict[str, Any]:
    """``{conclusion: raises | some | answers | none, calls, raised, errors, not_taken, not_called, why}``. ``errors``: rows
    ``{type, line, calls, message}`` of the monitor's own exceptions, ``message`` that of the reset or None (see the module's text); ``not_taken``: outputs a run would not take, by
    reason; ``not_called``: reasons a check was made without a call. Never raises: ``why`` has what kept it from answering."""
    result: dict[str, Any] = {"conclusion": "none", "calls": 0, "raised": 0, "errors": [], "not_taken": {}, "not_called": {}, "why": None}
    if record is None:
        return {**result, "why": "no run is held"}
    try:
        return _dry_run(source, spec_text, Path(record), sandbox, result)
    except Exception as error:  # noqa: BLE001 - beside the check: what keeps it from answering is no finding about the monitor
        return {**result, "why": f"{type(error).__name__}: {str(error)[:300]}"}


def _judged(runner: Any, observation: Any, step: int, inputs: Mapping[str, Any], row: Mapping[str, Any], asked: Sequence[Mapping[str, Any]], form: bool) -> Any:
    """One check as a run makes it: the public inputs, and each feature the Host computes without a candidate or (``form``) with one."""
    from friday_agent.features import GEOMETRY_SCHEMA
    from friday_agent.monitoring import FEATURE_INPUT, PublicInput

    given = dict(inputs)
    for number, entry in enumerate(asked):
        candidate = _candidate(observation, entry["camera"]) if form else None
        value = {"module": entry["module"], "camera": entry["camera"], "prompt": entry["prompt"], "ok": True, "candidates": () if candidate is None else (candidate,),
                 "geometry_schema": GEOMETRY_SCHEMA, "request_index": number}
        given[f"{FEATURE_INPUT}{entry['name']}"] = PublicInput(value, observation.timestamp_s)
    command = row.get("command") or {}
    return runner.update(
        inputs=given, force=True, decision_time=observation.timestamp_s, step_index=step,
        action_intent={"action": row.get("action"), "joint_target": tuple(float(value) for value in command.get("joint_target") or ()), "gripper_target": command.get("gripper_position")},
        receipt={"ok": True, "step_index": step, "time_s": observation.timestamp_s, "steps_remaining": None})


def _messages_at_reset(record: Path, runner_of: Any, asked: Sequence[Mapping[str, Any]], forms: Sequence[bool]) -> dict[tuple[Any, Any], str]:
    """``(type, line) -> message`` of the errors a monitor raises on the observation at the reset of a record, the one frame of the
    Host's look an Actor may see; empty when it raises none there, is not called, or the call could not be made."""
    from friday_agent import replay
    from friday_agent.public_feedback import PRIMARY_ARM, monitor_inputs

    found: dict[tuple[Any, Any], str] = {}
    try:
        kept = replay._Record(record)
        observation = replay._rebuild(kept.directory, kept.observation_node(0))
        # Nothing is commanded yet: the hand's own opening stands for the command, so that a monitor that asks for one is called too.
        inputs = monitor_inputs(observation, velocity_measured=True, commanded_gripper=observation.robot_state.gripper_positions[PRIMARY_ARM])
        for form in forms:
            error = _judged(runner_of(), observation, 0, inputs, {}, asked, form).validity.get("error")
            if error is not None and error.get("message"):
                found.setdefault((error.get("type"), error.get("line")), str(error["message"]))
    except Exception:  # noqa: BLE001 - without it an error is told by its type and line
        return found
    return found


def _dry_run(source: str, spec_text: str, record: Path, sandbox: Any, result: dict[str, Any]) -> dict[str, Any]:
    from friday_agent.broker import MonitorRefused, ProcessLimits, started_workers
    from friday_agent.libero_episode import spec_from_json
    from friday_agent.monitoring import MonitorRunner

    spec = spec_from_json(spec_text)
    moments = _moments(record)
    if sandbox is None:
        from friday_agent.sandbox import verified_sandbox

        sandbox = verified_sandbox()
    asked = spec.feature_requests()
    forms = (False, True) if asked else (False,)  # a feature without a candidate, and with one
    errors: Counter[tuple[Any, Any]] = Counter()
    messages: dict[tuple[Any, Any], str] = {}
    not_taken: Counter[str] = Counter()
    not_called: Counter[str] = Counter()
    with started_workers(sandbox, limits=ProcessLimits(program_s=60.0), program_s=60.0, with_monitors=True) as workers:

        def runner_of() -> Any:  # a state of its own, as an episode has
            return MonitorRunner(spec, workers.monitors.load(spec.name, source, spec.progress_window_steps))

        for form in forms:
            try:
                runner = runner_of()
            except MonitorRefused as refused:
                return {**result, "why": f"the monitor was refused when it was loaded: {refused}"}
            for step, inputs, row, observation in moments:
                validity = _judged(runner, observation, step, inputs, row, asked, form).validity
                error = validity.get("error")
                reasons = [str(reason) for reason in validity["reasons"]]
                if error is not None:
                    errors[(error.get("type"), error.get("line"))] += 1  # never its message: it can hold what this step recorded
                elif any(reason.startswith("monitor_error:") for reason in reasons):
                    return {**result, "why": f"the monitor worker gave no answer ({reasons[0]})"}  # the worker's own trouble: nothing is said of the monitor
                elif any(reason.startswith("invalid_output:") for reason in reasons):
                    not_taken.update(reasons)
                elif reasons:
                    not_called.update(reasons)
                    continue
                result["calls"] += 1
        if errors:
            messages = _messages_at_reset(record, runner_of, asked, forms)
    result["raised"] = sum(errors.values())
    result["errors"] = [{"type": kind, "line": line, "calls": count, "message": messages.get((kind, line))} for (kind, line), count in errors.most_common(5)]
    result.update(not_taken=dict(not_taken), not_called=dict(not_called))
    if result["calls"]:
        result["conclusion"] = "answers" if not result["raised"] else "raises" if result["raised"] == result["calls"] else "some"
    return result


def _line(error: Mapping[str, Any]) -> str:
    where = f"monitor.py, line {error['line']}: " if error.get("line") else "monitor.py: "
    return f"{where}{error.get('type')}"


def refusals(told: Mapping[str, Any]) -> list[str]:
    """The refusal of a monitor that raised in every call of a dry run; empty otherwise."""
    if told["conclusion"] != "raises":
        return []
    return [_line(error) + (f": {error['message']}" if error["message"] else "")
            + f" (the monitor was called {told['calls']} times on recorded control steps, as a run calls it, and raised every time"
            + ("; " if error["calls"] == told["calls"] else f", {error['calls']} times with this error; ")
            + ("the text is that of a call on the frame at the reset; " if error["message"] else "") + "a check that raises is read as `unknown` and `continue`)" for error in told["errors"]]


def notes(told: Mapping[str, Any]) -> list[str]:
    """What a dry run saw that refuses nothing: of an error its type, its line and its count."""
    found = [f"{_line(error)} (raised in {error['calls']} of {told['calls']} calls on recorded control steps)" for error in told["errors"]] if told["conclusion"] == "some" else []
    if told["not_taken"]:
        found.append(f"monitor.py: a run does not take what the monitor returned on recorded control steps ({', '.join(sorted(told['not_taken']))}): it is read as `unknown` and `continue`")
    missing = sorted(reason for reason in told["not_called"] if reason.startswith("missing_input:"))
    if missing and not told["calls"]:
        found.append(f"monitor_spec.json: on recorded control steps the monitor was not called ({', '.join(missing)})")
    return found


# ------------------------------------------------------------------------------------------------ what a monitor did in a run
def health(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The recorded facts of a run's monitor from the rows of its public record (``record: monitor``; other rows are passed over):
    ``{checks, raised, not_judged, goal, progress, requests, deviations, errors, ran, answered, acted}``. ``not_judged``: checks
    that gave no judgement for another reason (a missing or stale input, an output a run does not take)."""
    goal: Counter[str] = Counter()
    progress: Counter[str] = Counter()
    requests: Counter[str] = Counter()
    errors: Counter[str] = Counter()
    checks = raised = not_judged = deviations = 0
    for row in rows:
        if row.get("record") != "monitor":
            continue
        checks += 1
        validity = row.get("validity") or {}
        reasons = [str(reason) for reason in validity.get("reasons") or ()]
        if validity.get("error") or any(reason.startswith("monitor_error:") for reason in reasons):
            raised += 1
            error = validity.get("error") or {}
            errors[f"{error.get('type') or reasons[0].partition(':')[2]}: {error.get('message') or ''}".strip().rstrip(":")] += 1
        elif validity.get("valid") is False:
            not_judged += 1
        goal[str(row.get("goal_status"))] += 1
        progress[str(row.get("progress_status"))] += 1
        requests[str(row.get("request"))] += 1
        deviations += bool(row.get("deviation_events"))
    decisive = any(name != "unknown" and count for told in (goal, progress) for name, count in told.items())
    return {"checks": checks, "raised": raised, "not_judged": not_judged, "goal": dict(goal), "progress": dict(progress), "requests": dict(requests), "deviations": deviations,
            "errors": dict(errors.most_common(3)), "ran": checks > raised, "answered": decisive, "acted": bool(deviations) or any(name != "continue" for name in requests)}


def health_of(record_dir: Path | str) -> dict[str, Any]:
    """:func:`health` of the public record of a run on disk; only the lines that can be a monitor's are parsed."""
    path = Path(record_dir) / "record.jsonl"

    def rows() -> Iterable[Mapping[str, Any]]:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                if '"monitor"' in line:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(row, dict):
                        yield row

    return health(rows())


def said(told: Mapping[str, Any]) -> str:
    """What a run's result says of its monitor, a line each: that it raised, and that it ran and judged nothing (no goal and no progress
    status but ``unknown``, no deviation event, no request but ``continue``). "" when neither holds."""
    lines = []
    if told["raised"]:
        lines.append(f"Your monitor raised in {told['raised']} of its {told['checks']} checks ({'; '.join(told['errors'])}): each was read as `unknown` and `continue`.")
    if told["ran"] and not told["answered"] and not told["acted"]:
        lines.append(f"Your monitor's `goal_status` and `progress_status` were `unknown` in {told['checks']} of its {told['checks']} checks.")
    return "\n".join(lines)


def oldest(directories: Sequence[Path | str]) -> Path | None:
    """The first of the held runs with a record: the Host's look of the registered start, short and with every input."""
    return next((Path(item) for item in directories if (Path(item) / "record.jsonl").is_file()), None)
