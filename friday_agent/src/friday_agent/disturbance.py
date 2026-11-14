"""What an episode did to the objects the task does not ask to move. Host-only.

The user's requirement of 2026-11-13 -- complete the task "while avoiding
unintended toppling, dropping, or damage to other objects"; "controlled
relocation is allowed when needed, provided objects are handled and placed
stably" -- is not the benchmark's criterion, which stays the simulator's own
success predicate. It is evaluated apart, here, from the host's record: the
record keeps the pose of every movable object of the scene at every native
step, and each is measured against its pose at the step the program started
in (after the settle steps of the reset)::

    tilt_t          angle between the object's own vertical axis now and at the start (degrees)
    displacement_t  distance of its position from the start (metres)
    drop_t          how far its height is below the start (metres)
    speed_t         change of position per control step (metres per second)

The whole series is kept. The events are evaluated over the whole execution:
an effect that is put right later is still an event, and is told as one that
was put right. The reference values (when a tilt counts as a toppling, and so
on) are the host's, registered before the first monitored episode; they are
not a threshold of any monitor or program, and nothing of them -- no object
name, no pose, no value, no event -- goes to a role, a hand-over or a
recovery. Damage cannot be measured in this simulator and is told as not
evaluated. Whether a relocation was needed and meant is a reading of the
episode, not a number: the measurement tells a relocation that ended upright
and at rest apart from the other effects.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows, restore

DISTURBANCE_FILE = "disturbance.json"
EVENTS = ("toppled", "tilted", "dropped", "displaced")
REFERENCE_FIELDS = (
    "tilt_toppled_deg",
    "toppled_consecutive_steps",
    "tilt_disturbed_deg",
    "drop_m",
    "displaced_m",
    "rest_speed_m_s",
    "rest_window_steps",
    "task_objects",
)


def _object_names(observation: Mapping[str, Any]) -> list[str]:
    """The objects a withheld observation keeps a pose of. The robot's own entries are not objects."""
    names = []
    for key in observation:
        if not key.endswith("_pos") or key.startswith("robot") or "_to_robot" in key:
            continue
        name = key[: -len("_pos")]
        if f"{name}_quat" in observation:
            names.append(name)
    return sorted(names)


def object_poses(host_directory: Path | str, *, settle_steps: int, task_objects: Sequence[str] = ()) -> dict[str, dict[str, Any]]:
    """Position and orientation (x, y, z, w) of every other object at every public control step.

    Public step 0 is the state the program started in: the native step that
    ended the settle steps of the reset, or the reset itself when there were none.
    """
    directory = Path(host_directory)
    rows = read_rows(directory, HOST_RECORD)
    native: dict[int, Mapping[str, Any]] = {}
    for row in rows:
        observation = row.get("withheld_observation")
        if not isinstance(observation, Mapping) or not observation:
            continue
        if row["record"] == "reset":
            native[0] = observation
        elif row["record"] == "step":
            native[row["step"]] = observation
    if settle_steps not in native:
        raise ValueError("the host's record has no object poses at the step the program started in")
    steps = sorted(step for step in native if step >= settle_steps)
    names = [name for name in _object_names(native[settle_steps]) if name not in task_objects]
    poses: dict[str, dict[str, Any]] = {}
    for name in names:
        poses[name] = {
            "public_steps": [step - settle_steps for step in steps],
            "position": [np.asarray(restore(directory, native[step][f"{name}_pos"]), dtype=np.float64) for step in steps],
            "quaternion_xyzw": [np.asarray(restore(directory, native[step][f"{name}_quat"]), dtype=np.float64) for step in steps],
        }
    return poses


def _vertical_axis(quaternion: np.ndarray) -> np.ndarray:
    """The object's own z axis in the world, from a quaternion in (x, y, z, w) as robosuite's observations give it."""
    x, y, z, w = quaternion / np.linalg.norm(quaternion)
    return np.array([2.0 * (x * z + w * y), 2.0 * (y * z - w * x), 1.0 - 2.0 * (x * x + y * y)])


def _first(flags: Sequence[bool], steps: Sequence[int], *, run: int = 1) -> int | None:
    """The public step that starts the first run of ``run`` consecutive true flags."""
    count = 0
    for index, flag in enumerate(flags):
        count = count + 1 if flag else 0
        if count >= run:
            return steps[index - run + 1]
    return None


def _measured(pose: Mapping[str, Any], reference: Mapping[str, Any], dt: float | None) -> dict[str, Any]:
    steps = pose["public_steps"]
    positions = np.stack(pose["position"])
    axes = np.stack([_vertical_axis(quaternion) for quaternion in pose["quaternion_xyzw"]])
    tilt = np.degrees(np.arccos(np.clip(axes @ axes[0], -1.0, 1.0)))
    displacement = np.linalg.norm(positions - positions[0], axis=1)
    drop = positions[0, 2] - positions[:, 2]
    moved = np.linalg.norm(np.diff(positions, axis=0), axis=1)
    speed = None if dt is None or dt <= 0 else moved / dt
    window = int(reference["rest_window_steps"])
    end_speed = None if speed is None or not len(speed) else float(np.mean(speed[-window:]))
    events = {
        "toppled": _first(list(tilt >= reference["tilt_toppled_deg"]), steps, run=int(reference["toppled_consecutive_steps"])),
        "tilted": _first(list(tilt >= reference["tilt_disturbed_deg"]), steps),
        "dropped": _first(list(drop >= reference["drop_m"]), steps),
        "displaced": _first(list(displacement >= reference["displaced_m"]), steps),
    }
    at_rest = end_speed is not None and end_speed <= reference["rest_speed_m_s"]
    right_again = {
        "toppled": tilt[-1] < reference["tilt_disturbed_deg"],
        "tilted": tilt[-1] < reference["tilt_disturbed_deg"],
        "dropped": drop[-1] < reference["drop_m"],
        "displaced": displacement[-1] < reference["displaced_m"],
    }
    return {
        "peak_tilt_deg": float(tilt.max()),
        "tilt_at_end_deg": float(tilt[-1]),
        "peak_displacement_m": float(displacement.max()),
        "displacement_at_end_m": float(displacement[-1]),
        "peak_drop_m": float(drop.max()),
        "drop_at_end_m": float(drop[-1]),
        "end_speed_m_s": end_speed,
        "at_rest_at_end": bool(at_rest),
        "events": events,
        "put_right_by_the_end": sorted(name for name in EVENTS if events[name] is not None and right_again[name]),
        "relocated_and_placed_stably": bool(events["displaced"] is not None and events["tilted"] is None and at_rest),
        "series": {
            "public_steps": list(steps),
            "tilt_deg": [float(value) for value in tilt],
            "displacement_m": [float(value) for value in displacement],
            "drop_m": [float(value) for value in drop],
        },
    }


def score_disturbance(
    host_directory: Path | str, public_directory: Path | str, reference: Mapping[str, Any], *, write: bool = True
) -> dict[str, Any]:
    """Measure what the episode did to the other objects and write ``disturbance.json`` beside the host's record."""
    missing = [name for name in REFERENCE_FIELDS if name not in reference]
    if missing:
        raise ValueError(f"the disturbance reference lacks: {', '.join(missing)}")
    host_directory = Path(host_directory)
    public = read_rows(public_directory, PUBLIC_RECORD)
    public_reset = next(row for row in public if row["record"] == "reset")
    last = next((row for row in reversed(public) if row["record"] == "step"), None)
    dt = None
    if last is not None and last["step_index"] > 0:
        dt = (last["time_s"] - public_reset.get("time_s", 0.0)) / last["step_index"]
    poses = object_poses(
        host_directory, settle_steps=public_reset["steps_charged_at_reset"], task_objects=tuple(reference["task_objects"])
    )
    objects = {name: _measured(pose, reference, dt) for name, pose in poses.items()}

    def having(event: str) -> list[str]:
        return sorted(name for name, told in objects.items() if told["events"][event] is not None)

    placed = sorted(name for name, told in objects.items() if told["relocated_and_placed_stably"])
    firsts = [step for told in objects.values() for step in told["events"].values() if step is not None]
    score = {
        "reference": dict(reference),
        "control_steps": max((len(pose["public_steps"]) - 1 for pose in poses.values()), default=0),
        "control_dt_s": dt,
        "objects": objects,
        "toppled": having("toppled"),
        "tilted": having("tilted"),
        "dropped": having("dropped"),
        "displaced": having("displaced"),
        "relocated_and_placed_stably": placed,
        "first_event_step": min(firsts) if firsts else None,
        "damage": "not_evaluated",
        # No object was toppled, tilted or dropped, and every object that was moved ended upright and at rest.
        "clean": not having("toppled") and not having("tilted") and not having("dropped") and having("displaced") == placed,
    }
    if write:
        path = host_directory / DISTURBANCE_FILE
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            json.dump(score, stream, indent=1, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return score


def main(arguments: list[str] | None = None) -> int:
    """Measure one episode that is on record: ``python -m friday_agent.disturbance HOST PUBLIC --reference FILE``."""
    import argparse

    parser = argparse.ArgumentParser(description="What an episode did to the other objects (host-only)")
    parser.add_argument("host", type=Path)
    parser.add_argument("public", type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    options = parser.parse_args(arguments)
    reference = json.loads(options.reference.read_text(encoding="utf-8"))
    score = score_disturbance(options.host, options.public, reference)
    told = {key: value for key, value in score.items() if key not in ("objects", "reference")}
    told["objects"] = {name: {key: value for key, value in entry.items() if key != "series"} for name, entry in score["objects"].items()}
    print(json.dumps(told, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
