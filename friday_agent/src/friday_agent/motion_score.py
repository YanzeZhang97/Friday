"""The host's motion reference, applied to one episode. Host-only.

The benchmark's completion criterion is the simulator's own success predicate
and is not touched here. This module is the second, finer reference of the
first-drawer runbook (section 7.2): the value of one joint of the scene --
registered by the operator before the first development trajectory -- is read
from the host's record at every control step, so that the measurement is
continuous and any window can be scored after the fact::

    displacement_t = sign * (q_t - q_0)                 # from the first public frame
    delta          = displacement_t - displacement_(t-w)
    delta >  epsilon_q   -> opening
    delta < -epsilon_q   -> closing
    otherwise            -> no_significant_motion
    t < w                -> unknown (the window is not complete: not scored)

``window_steps`` and ``epsilon_q`` of the reference are the host's evaluation
reference. They are not a parameter of any monitor: a monitor's judgement of
progress is scored twice, over the window its own declaration names (with the
host's tolerance) and over the reference window, and both tables are kept.
A judgement of ``unknown`` is an abstention and is counted apart.

Nothing here is public. The joint, the sign, the tolerance, the series and
the labels stay below ``host_only``; no value of them goes to a role, a
hand-over or a recovery.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import load_array, read_rows

MOTION_FILE = "motion.json"
LABELS = ("opening", "closing", "no_significant_motion")


def _state(directory: Path, row: Mapping[str, Any]) -> Any:
    state = row.get("sim_state")
    if not isinstance(state, Mapping) or "$array" not in state:
        raise ValueError("a host row has no simulator state: the motion reference cannot be measured")
    return load_array(directory, state["$array"])


def motion_series(host_directory: Path | str, reference: Mapping[str, Any], *, settle_steps: int) -> dict[str, Any]:
    """The registered joint at every public control step, from the host's record.

    Public step 0 is the state the program started in (after the settle
    steps); ``displacement`` is counted from it, in the direction the
    reference calls opening.
    """
    directory = Path(host_directory)
    rows = read_rows(directory, HOST_RECORD)
    reset = next(row for row in rows if row["record"] == "reset" and row.get("source") == "episode")
    table = reset.get("joints") or {}
    if reference["joint"] not in table:
        raise ValueError(f"the motion reference names {reference['joint']!r}, which is not a joint of the scene")
    first, end = table[reference["joint"]]
    if end - first != 1:
        raise ValueError("the motion reference needs a joint with one position")
    index = 1 + first  # the state is the time, then the positions, then the velocities
    start = float(_state(directory, reset)[index])
    steps, values = [0], [start]
    for row in rows:
        if row["record"] == "step" and row["step"] > settle_steps:
            steps.append(row["step"] - settle_steps)
            values.append(float(_state(directory, row)[index]))
    return {
        "joint": reference["joint"],
        "unit": reference["unit"],
        "public_steps": steps,
        "q": values,
        "displacement": [reference["sign"] * (value - start) for value in values],
    }


def window_labels(displacement: Sequence[float], *, window: int, epsilon: float) -> list[str]:
    """The label of every step: the net change over the ``window`` steps that end at it."""
    labels = []
    for step, value in enumerate(displacement):
        if step < window:
            labels.append("unknown")
            continue
        delta = value - displacement[step - window]
        labels.append("opening" if delta > epsilon else "closing" if delta < -epsilon else "no_significant_motion")
    return labels


def _scored(judgements: list[tuple[int, str]], labels_by_step: Mapping[int, str]) -> dict[str, Any]:
    confusion: dict[str, int] = {}
    not_scorable = 0
    for step, said in judgements:
        truth = labels_by_step.get(step, "unknown")
        if truth == "unknown":
            not_scorable += 1
            continue
        key = f"{said}|{truth}"  # what the monitor said | what the host measured
        confusion[key] = confusion.get(key, 0) + 1
    return {"not_scorable": not_scorable, "confusion": confusion}


def score_motion(
    host_directory: Path | str,
    public_directory: Path | str,
    reference: Mapping[str, Any],
    *,
    monitor_windows: Mapping[str, int] | None = None,
    write: bool = True,
) -> dict[str, Any]:
    """Measure the episode against the motion reference and score what its monitors said of progress.

    ``monitor_windows`` gives, by monitor name, the window its declaration
    names (``progress_window_steps``). The result is written to ``motion.json``
    beside the host's record, readable by its owner only.
    """
    host_directory = Path(host_directory)
    public = read_rows(public_directory, PUBLIC_RECORD)
    public_reset = next(row for row in public if row["record"] == "reset")
    series = motion_series(host_directory, reference, settle_steps=public_reset["steps_charged_at_reset"])
    steps, displacement = series["public_steps"], series["displacement"]

    def labels(window: int) -> dict[int, str]:
        return dict(zip(steps, window_labels(displacement, window=window, epsilon=reference["epsilon_q"]), strict=True))

    reference_labels = labels(reference["window_steps"])
    monitors: dict[str, dict[str, Any]] = {}
    for row in public:
        if row["record"] != "monitor":
            continue
        entry = monitors.setdefault(row["monitor"], {"judgements": 0, "abstained": 0, "said": []})
        entry["judgements"] += 1
        if row.get("progress_status") in LABELS:
            entry["said"].append((row["step_index"], row["progress_status"]))
        else:
            entry["abstained"] += 1
    told: dict[str, Any] = {}
    for name, entry in monitors.items():
        window = (monitor_windows or {}).get(name)
        told[name] = {
            "window_steps": window,
            "judgements": entry["judgements"],
            "abstained": entry["abstained"],
            "over_its_own_window": None if window is None else _scored(entry["said"], labels(window)),
            "over_the_reference_window": _scored(entry["said"], reference_labels),
        }
    score = {
        "reference": dict(reference),
        "control_steps": len(steps) - 1,
        "net_displacement": displacement[-1],
        "max_displacement": max(displacement),
        "min_displacement": min(displacement),
        "reference_labels": {
            label: sum(1 for value in reference_labels.values() if value == label) for label in ("unknown", *LABELS)
        },
        "series": series,
        "monitors": told,
    }
    if write:
        path = host_directory / MOTION_FILE
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            json.dump(score, stream, indent=1, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return score
