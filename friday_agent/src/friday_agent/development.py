"""The development cycle on the real simulator: inspect, revise, rerun.

One cycle is three steps of the host, each a command of its own so that the
operator can give notice between them:

1. ``prepare``: the workspace of an actor session is written -- the task, the
   documentation of the public tools, the guide to monitors, and each finished
   episode exported for inspection (:mod:`friday_agent.trajectory`). Nothing of
   the host's side goes in: no evaluation, no motion reference, no host path.
   What was handed is listed with its digests in the host's record.
2. ``actor``: one session of the actor on the subscription, through the role
   launcher and the shared ledger (phase ``development``: after the amendment
   of the development clock, the first such session opens the window). When it
   has ended the host takes its own copy of what the actor wrote, and reads
   the session's stream to tell which images reached it.
3. ``episode``: the next episode runs the host's copy of the actor's program
   (and of its monitor, when it handed one over) through
   :func:`friday_agent.libero_episode.run_plan`, as a development reset.

Before the episode the host looks at the program without running any of it
(:func:`program_refusal`): a source that upstream's validation would reject,
or that reads a name nothing gives it, is not run, and what is wrong with it
goes back to the actor instead of an episode being spent on it.

What an actor learns after an episode is the episode's public record, and --
one session later, when its own reading of that record is already with the
host -- one bit: whether the task was completed at the end
(:func:`end_of_episode_summary`; runbook section 5, step 4). Nothing else of
the host's evaluation is released.

Whether an image reached a session is told in two ways that do not depend on
what the session says of itself: the client's stream shows the read returning
an image block (:func:`image_reads`), and every exported image carries a check
code in its pixels that is in no text of the workspace
(:func:`delivery_report`).
"""

from __future__ import annotations

import argparse
import ast
import base64
import dataclasses
import hashlib
import hmac
import json
import os
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from cap_harness import runtime as upstream_runtime

from friday_agent import FRAMEWORK_VERSION
from friday_agent.features import FeatureLimits
from friday_agent.isolation.loading import SOURCE_FILE, executor_names, undefined_names
from friday_agent.ledger import LedgerRefusal, UsageLedger
from friday_agent.libero_episode import (
    DEFAULT_PYROKI_URL,
    DEFAULT_SAM3_URL,
    EpisodePlan,
    PlanRefused,
    plans,
    run_plan,
)
from friday_agent.monitoring import FEATURE_MODULES
from friday_agent.rehearsal import MAX_FILE_BYTES, Places, _monitor_guide, places
from friday_agent.roles import WORKSPACE, RoleHome, RoleRefused, RoleRequest, run_role_session
from friday_agent.trajectory import export_trajectory

ACTOR_WALL_CLOCK_S = 2400.0
ACTOR_ESTIMATE_TOKENS = 400_000
FIRST_BATCH_EPISODES = 3  # runbook section 4: seed 1, at most three episodes, the collection episode included
CONTINUATION_BATCH_EPISODES = 3  # runbook section 4: one continuation of at most three more episodes, activated once

ACTOR_SYSTEM = (
    "You are the actor of Friday, a robot manipulation agent. You work between episodes: you read the "
    "public record of finished episodes and write the code that runs in the next one. You have file "
    "tools only and cannot run code. Everything you may use is in /work; everything you hand over goes "
    "to /work/out."
)
ACTOR_PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""


@dataclasses.dataclass(frozen=True)
class Handover:
    """What one actor session was handed. ``codes`` are the host's: they are in no file of the workspace."""

    workspace: Path
    manifest: dict[str, Any]
    codes: dict[str, str]


# ----------------------------------------------------------------------------------- texts
def task_text(
    *,
    language: str,
    episodes: Sequence[str],
    limits: Mapping[str, Any],
    previous: bool,
    feedback: Sequence[str],
    monitor_required: bool = False,
    requirements: Sequence[str] = (),
) -> str:
    """The task of an actor session. It says what to do and what to hand over, and nothing an operator found.

    ``requirements`` are requirements of the task that the user gave besides
    the instruction of the benchmark; they are handed word for word.
    ``monitor_required`` makes the monitor a deliverable of the session.
    """
    listed = ", ".join(f"`episodes/{name}/`" for name in episodes)
    newest = episodes[-1]
    lines = [
        "# Development task for the actor",
        "",
        "The robot is a Franka arm at a table, with one camera that looks at the scene (`agentview`) and one in",
        f'its hand (`robot0_eye_in_hand`). It is told: "{language}".',
        "",
        f"{len(episodes)} episode{'s' if len(episodes) != 1 else ''} of this task "
        f"{'have' if len(episodes) != 1 else 'has'} been run. The next episode runs a program that you write now.",
        "During an episode nothing calls you or any other model: the program runs alone, once, from the same start.",
        "",
        "## What you are given",
        "",
        "- `api.md`: the Python a program may use and its public tools, with their signatures and descriptions.",
        f"- {listed}: the finished episode{'s, each' if len(episodes) != 1 else ','} exported from its public record. "
        "Read `README.md` there first, then `INDEX.md`. `source/program.py` is the program that ran. The images are "
        "PNG files: your Read tool shows them to you.",
        "- `monitor_guide.md`: how a monitor is written and declared. A monitor is "
        f"{'required' if monitor_required else 'optional'} in this session.",
    ]
    if previous:
        lines.append("- `previous/`: what you handed over in your last session (your reading, your changes, your program).")
    if feedback:
        lines.append("- `feedback.md`: what you are told of earlier episodes besides their records.")
    lines += [
        "",
        f"The limits of an episode: {limits['step_budget']} control steps, the {limits['settle_steps']} settle steps of the "
        f"reset included; {int(limits['wall_clock_s'] // 60)} minutes of wall clock; one run of the program.",
        "",
    ]
    if requirements:
        one = len(requirements) == 1
        lines += [
            f"## {'A requirement' if one else 'Requirements'} given by the user",
            "",
            f"Besides the instruction, the next episode has to meet {'this requirement' if one else 'these requirements'}, "
            "given by the user:",
            "",
            *(f"> {text}" for text in requirements),
            "",
            f"{'It was' if one else 'They were'} given after the episodes you are handed were run. Nothing here names a thing "
            "in the scene, a place or a",
            "remedy: what it concerns in this scene, and what to do about it, is for you to find in the records.",
            "",
        ]
    lines += [
        "## What to do",
        "",
        f"1. Inspect episode {newest}. Go call by call: what the program asked for, what the robot did (the steps",
        "   file), what the scene looked like before, during and after each motion (the keyframes), what each",
        "   perception request returned (the overlays). Find where the episode stopped getting closer to the",
        "   task, and what the record shows about it. Tie each observation to a call, a step and a time.",
    ]
    step = 2
    if requirements:
        lines += [
            f"{step}. Look in the records for what the robot's motion did to anything else than what the task asks to",
            "   move: when it happened (call, step, time), what changed, and in which images it shows. Give the",
            "   explanations you consider for each such effect, and the evidence for and against each.",
            f"{step + 1}. From that evidence, decide what to change so that the next episode completes the task and meets",
            "   what the user requires. The remedy is yours to choose: a different motion, a controlled relocation,",
            "   another strategy. For the remedy you choose, state the conditions under which it applies and the",
            "   observations in the next record that would refute it. A rule you would use again in another",
            "   episode is written as a rule with its conditions, and it comes from what the records show.",
        ]
        step += 2
    else:
        lines.append(f"{step}. From that evidence, decide what to change in the program so that the next episode gets further.")
        step += 1
    if monitor_required:
        lines += [
            f"{step}. Write a monitor that judges, during the episode and from the public observations only, whether the",
            "   task is complete. Its evidence, every threshold, its observation window, its confirmation rule and",
            "   its perception schedule are yours to derive from the records you have. `unknown` is a judgement:",
            "   where the evidence does not carry `supported`, the monitor says `unknown`. It is not asked to claim",
            "   that the task is complete; it is asked to be right when it does. Make the program and the monitor",
            "   work together: a monitor is called only while the program sends control steps, so the program has",
            "   to keep sending control steps while the monitor needs to look, keep in view what the monitor looks",
            "   at, and deal with the result of an action that the monitor cancelled or that ended with the",
            "   episode (`api.md`).",
            f"{step + 1}. Turn what you learned into checks that run during the episode: in the program, with its tools, and",
            "   in the monitor (`deviation_events` and `cancel`, see the guide) for an effect on something else in",
            "   the scene that is not wanted. They run as code on the public observations and the fixed perception",
            "   modules: no model is asked during an episode.",
        ]
        step += 2
    lines += [
        f"{step}. Write into `/work/out`" + (", the files that run first:" if monitor_required else ":"),
    ]
    program = [
        "   - `program.py`: the complete program of the next episode. It is run exactly as you write it.",
    ]
    monitor = (
        [
            "   - `monitor.py` and `monitor_spec.json`: required. Both are checked before the episode (the declaration",
            "     against the guide, the source against the Python a monitor may use), and a monitor that is refused",
            "     does not run: compare your declaration field by field with the guide.",
        ]
        if monitor_required
        else [
            "   - optional: `monitor.py` and `monitor_spec.json` (see the guide). Leave them out when you have no",
            "     monitor you can stand behind yet.",
        ]
    )
    analysis = [
        "   - `analysis.md`: your reading of the episode. Include a table of the images you relied on: the",
        "     file, its check code (four characters at the right end of the strip below the image), the step",
        "     and the call it belongs to, what you see in it, and the result of the action you connect it",
        "     with. Say what you could not tell from the record.",
    ]
    changes = [
        "   - `changes.md`: what you changed against the program that ran, the evidence for each change, what",
        "     you expect to see in the record of the next episode if the change works, and what would show",
        "     that it did not.",
    ]
    effects = [
        "   - `effects.md`: for each effect on something else in the scene that you found: the evidence (images",
        "     with their check codes, steps, calls), the explanations you considered, the remedy you chose and",
        "     why, the conditions under which it applies, the observations that would refute it, and the rule",
        "     you would use again, if there is one.",
    ]
    if monitor_required:
        lines += program + monitor + analysis + changes
    else:
        lines += analysis + program + changes + monitor
    if requirements:
        lines += effects
    lines += [
        "",
        "You are not told whether an episode counts as a success, except for what `feedback.md` says when it is",
        "there, and nothing else in `/work` says it: do not guess it. Report what the record shows.",
    ]
    if requirements:
        lines += [
            "You are not told how an episode is judged against what the user requires either.",
        ]
    lines.append("")
    return "\n".join(lines)


def monitor_guide(limits: FeatureLimits | None = None, *, max_recoveries: int | None = None) -> str:
    """How a monitor is written and declared on the real simulator: the rehearsal's guide and what 0.4.0 adds."""
    example = {"name": "block", "module": FEATURE_MODULES[0], "camera": "agentview", "prompt": "red block", "max_requests": 40}
    bounds = (
        "The limits are not yet set for this episode."
        if limits is None
        else f"An episode may make {limits.perception_requests_per_episode} perception requests for its monitors in all; "
        f"a monitor that asks for a feature may not judge more often than every "
        f"{limits.min_steps_between_perception_requests} control steps; a request that takes longer than "
        f"{limits.perception_timeout_s:g} s is not evidence."
    )
    if max_recoveries is None:
        recovery = "Whether an episode grants a recovery is a limit of the episode."
    elif max_recoveries == 0:
        recovery = (
            "The episodes of this task have no recovery allowance: a `recover` request is not granted and ends the "
            "episode (`recovery_budget`)."
        )
    else:
        recovery = f"An episode grants {max_recoveries} recover{'y' if max_recoveries == 1 else 'ies'}; one more request ends it."
    return f"""{_monitor_guide()}

# What a request does (framework {FRAMEWORK_VERSION})

A monitor is called only while the program sends control steps: on every `check_schedule.every_n_steps`-th
control step of an action of the program. Between actions, and after the program's last control step, no
monitor is called. A program that wants its monitor to judge a scene at rest has to keep sending control
steps while the monitor looks (the tool `step` sends one).

| `request` | What happens |
| --- | --- |
| `continue` | nothing: the action goes on |
| `cancel` and `observe` | the action in flight is cancelled. Its result has `ok=False` with the error code `cancelled`, `error.details["monitor_request"]` names the request and the monitor, and the program goes on with its next statement |
| `declare_done` | see above: cancel, hold, one more check, then the episode ends as declared done or the declaration is withdrawn |
| `stop_unknown` | the action is cancelled and the episode ends (`stop_unknown`): no further control step is sent |
| `recover` | needs an entry of `recovery_map`. {recovery} |

`deviation_events` is a tuple of plain values (texts, numbers, small mappings) that is written to the record
with the judgement. It is where a monitor says what it saw go wrong, for instance an effect on something
in the scene that was not wanted; it does nothing by itself, the `request` does.

# What a monitor may judge from (framework {FRAMEWORK_VERSION})

`required_inputs` names the inputs the monitor is given on each of its checks. A judgement is made only
when every one of them is there, is fresh (`validity_and_freshness.max_age_s`) and is newer than at the
monitor's last check; otherwise that check is `unknown` and the record says which input was missing.

| Input | What it is |
| --- | --- |
| `robot.joint_positions`, `robot.joint_velocities` | seven numbers each (rad, rad/s) |
| `robot.gripper_position`, `robot.commanded_gripper_position` | 0 closed to 1 open |
| `robot.end_effector_pose` | `position`, `quaternion_wxyz`, `frame` (`robot_base`) |
| `camera.<name>.rgb` | the frame as an array, height x width x 3, 0..255 |
| `camera.<name>.depth_m` | depth in metres, height x width |
| `camera.<name>.intrinsics`, `camera.<name>.pose` | the 3x3 camera matrix; the camera's pose in `robot_base` |
| `feature.<name>` | a feature the host computed for this check (below) |

`<name>` is `agentview` or `robot0_eye_in_hand`. An array can be indexed and sliced (`depth[200:260, 300:340]`),
compared and combined with `+ - * /`, and reduced with `.min() .max() .sum() .mean() .std() .any() .all()`,
`.argmin() .argmax()` and `.clip(a, b)`; `.shape` tells its size. There is no `import numpy`.

## Features the host computes

A monitor has no tool. For what it needs of the scene beyond the frames, its declaration can ask the host
for a feature: an entry of `feature_pipeline` that is a mapping, and `feature.<name>` among
`required_inputs`. For example:

```json
{json.dumps(example)}
```

- `module`: `{FEATURE_MODULES[0]}` is the one module there is. It runs the same text segmentation and the same
  geometry a program gets from `segment_text`, `mask_to_point_cloud` and `estimate_geometry`, on the frame
  of the check. No model is asked.
- The value: `{{"ok": true, "candidates": (...), "request_index": n, "camera": ..., "prompt": ...}}`. Each
  candidate has `index`, `score`, `box_xyxy` (pixels), `mask_pixels`, `point_count`, `center_xyz` and
  `extents_xyz` (metres, in `frame`, normally `robot_base`). The candidates are what the segmentation
  returned for the text, best score first, at most five; which of them is the thing you mean, if any,
  is the monitor's judgement. No candidate is an answer too (`candidates` is empty).
- The feature is computed on every check of the monitor (`check_schedule.every_n_steps`), and on the
  check after a hold. `max_requests` is optional and bounds this feature. {bounds}
  A request that failed, took too long or was beyond a limit makes that check `unknown`.
- Every request is a row of the public record (`trace/events.jsonl` of the exported episode).

## The parameters are yours

Every threshold, window, confirmation rule and schedule of a monitor is a parameter of its declaration:
`validity_and_freshness`, `window_and_conditions`, `check_schedule` (how often it judges, how long it holds
before a declaration stands), `progress_window_steps` (the window its `progress_status` speaks about) and
the features it asks for. Choose them from what the records show, give each its source in
`parameter_sources` (also `feature_pipeline.<name>`, and `feature_pipeline.<name>.max_requests` when you
give one), and change them in a later session when the record of an episode gives reason to. Nothing
prescribes their values.
"""


def end_of_episode_summary(name: str, evaluation: Mapping[str, Any]) -> str:
    """The one bit of an episode that an actor is told after its own reading of that episode is with the host."""
    if evaluation.get("complete") is not True or type(evaluation.get("task_success")) is not bool:
        return f"Episode {name}: the episode has no end-of-episode summary."
    return f"Episode {name}: at its end the task was {'completed' if evaluation['task_success'] else 'not completed'}."


# ---------------------------------------------------------------------------------- places
def _session_dir(where: Places, session: str) -> Path:
    if not session or not session.isalnum():
        raise ValueError("a session is named by letters and digits")
    return where.host_only / "dev" / session


def _workspace(where: Places, session: str) -> Path:
    _session_dir(where, session)
    return where.workspaces / f"dev-{session}-actor"


def _private_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        os.chmod(path, 0o600)
        json.dump(value, stream, indent=1, sort_keys=True, default=str)
        stream.write("\n")


def _own_files(source: Path) -> list[Path]:
    """The regular files below ``source`` that are a role's own: no link, nothing outside, nothing too large."""
    found = []
    root = source.resolve()
    for directory, names, files in os.walk(source, followlinks=False):
        names[:] = sorted(name for name in names if not (Path(directory) / name).is_symlink())
        for name in sorted(files):
            path = Path(directory) / name
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
                continue
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            found.append(path)
    return found


# --------------------------------------------------------------------------------- prepare
def prepare_workspace(
    where: Places,
    *,
    session: str,
    language: str,
    api_text: str,
    episodes: Mapping[str, tuple[Path, str | None]],
    limits: Mapping[str, Any],
    feature_limits: FeatureLimits | None = None,
    previous_out: Path | None = None,
    feedback: Sequence[str] = (),
    check_key: bytes | None = None,
    frame_stride: int = 20,
    tool_names: Sequence[str] = (),
    monitor_required: bool = False,
    requirements: Sequence[str] = (),
    max_recoveries: int | None = None,
) -> Handover:
    """Write the workspace of actor session ``session`` and the host's record of what was handed.

    ``episodes`` maps the name an episode has for the actor to its public
    record and the program that ran. ``previous_out`` is the host's copy of
    what the actor handed over in its last session. ``feedback`` are the
    lines the protocol releases (:func:`end_of_episode_summary`).
    ``requirements`` are requirements of the task given by the user; the
    host's record of the hand-over keeps each with its source.
    """
    directory, workspace = _session_dir(where, session), _workspace(where, session)
    workspace.mkdir(parents=True)  # FileExistsError: a session is prepared once
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = check_key if check_key is not None else os.urandom(16)
    (workspace / "out").mkdir()
    (workspace / "task.md").write_text(
        task_text(
            language=language,
            episodes=tuple(episodes),
            limits=limits,
            previous=previous_out is not None,
            feedback=feedback,
            monitor_required=monitor_required,
            requirements=tuple(requirements),
        ),
        encoding="utf-8",
    )
    (workspace / "api.md").write_text(api_text, encoding="utf-8")
    (workspace / "monitor_guide.md").write_text(monitor_guide(feature_limits, max_recoveries=max_recoveries), encoding="utf-8")
    if feedback:
        (workspace / "feedback.md").write_text(
            "# What you are told of earlier episodes besides their records\n\n" + "".join(f"- {line}\n" for line in feedback),
            encoding="utf-8",
        )
    if previous_out is not None:
        for path in _own_files(previous_out):
            target = workspace / "previous" / path.relative_to(previous_out)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target, follow_symlinks=False)
    codes: dict[str, str] = {}
    exported: dict[str, Any] = {}
    for name, (public_dir, program) in episodes.items():
        # A key of its own for every episode: images of the same name in two episodes get different codes.
        own_key = hmac.new(key, f"episode:{name}".encode(), hashlib.sha256).digest()
        done = export_trajectory(
            public_dir, workspace / "episodes" / name, program_source=program, frame_stride=frame_stride, check_key=own_key
        )
        codes.update({f"episodes/{name}/{path}": code for path, code in done.codes.items()})
        exported[name] = {"public_record": str(public_dir), "linking": done.index["linking"], "keyframes": done.index["keyframes"]}
    files = [
        {
            "path": str(path.relative_to(workspace)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    ]
    manifest = {
        "session": session,
        "framework_version": FRAMEWORK_VERSION,
        "workspace": str(workspace),
        "episodes": list(episodes),
        "exported": exported,
        "feedback": list(feedback),
        "previous": previous_out is not None,
        "files": files,
        "images": len(codes),
        "tool_names": list(tool_names),  # the tools a program of this hand-over has, for the check before an episode
        "monitor_required": bool(monitor_required),
        # A requirement of the task that is not the benchmark's: the host evaluates it apart from the task's own criterion.
        "requirements": [{"text": text, "source": "user"} for text in requirements],
    }
    _private_json(directory / "handover.json", manifest)
    _private_json(directory / "check_codes.json", codes)
    _private_json(directory / "check_key.json", {"key_hex": key.hex()})
    return Handover(workspace=workspace, manifest=manifest, codes=codes)


# ---------------------------------------------------------------------------------- actor
def image_reads(stream_path: Path | str) -> list[dict[str, Any]]:
    """The reads of PNG files in a session's stream, and whether each returned an image block.

    A read counts as delivered when the result of the tool call carries a
    block of type ``image``: that is what the model was sent. The path is
    told relative to the workspace.
    """
    asked: dict[str, str] = {}
    reads: dict[str, dict[str, Any]] = {}
    with open(stream_path, encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            content = (event.get("message") or {}).get("content") if isinstance(event, dict) else None
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use" and block.get("name") == "Read":
                    path = str((block.get("input") or {}).get("file_path", ""))
                    if path.lower().endswith(".png"):
                        asked[block.get("id", "")] = path
                        reads[block.get("id", "")] = {
                            "path": path.removeprefix(f"{WORKSPACE}/"),
                            "delivered": False,
                            "media_type": None,
                            "bytes": 0,
                        }
                elif block.get("type") == "tool_result" and block.get("tool_use_id") in asked:
                    inner = block.get("content")
                    for item in inner if isinstance(inner, list) else ():
                        if isinstance(item, dict) and item.get("type") == "image":
                            source = item.get("source") or {}
                            data = source.get("data") or ""
                            try:
                                size = len(base64.b64decode(data, validate=False))
                            except ValueError:
                                size = 0
                            reads[block["tool_use_id"]].update(delivered=True, media_type=source.get("media_type"), bytes=size)
    return list(reads.values())


def delivery_report(reads: Sequence[Mapping[str, Any]], codes: Mapping[str, str], texts: Mapping[str, str]) -> dict[str, Any]:
    """What the stream and the check codes say together about the images of a session.

    ``quoted_and_delivered`` are the images whose code the actor wrote down
    and whose read returned an image: for these the pixels reached the
    session. A code that was quoted for an image that was never read cannot
    have come from that image.
    """
    delivered = {read["path"] for read in reads if read["delivered"]}
    asked = {read["path"] for read in reads}
    written = "\n".join(texts.values())
    quoted = sorted(path for path, code in codes.items() if code in written)
    return {
        "read": len(asked),
        "delivered": len(delivered),
        "not_delivered": sorted(asked - delivered),
        "codes_quoted": len(quoted),
        "quoted_and_delivered": [path for path in quoted if path in delivered],
        "quoted_but_not_read": [path for path in quoted if path not in asked],
    }


def take_output(where: Places, session: str) -> list[dict[str, Any]]:
    """Copy what the actor wrote into ``out`` to the host's record of the session; tell each file with its digest."""
    source = _workspace(where, session) / "out"
    target = _session_dir(where, session) / "actor_out"
    target.mkdir(parents=True, mode=0o700)  # FileExistsError: taken once
    taken = []
    for path in _own_files(source):
        relative = path.relative_to(source)
        (target / relative).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = path.read_bytes()
        descriptor = os.open(target / relative, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            os.chmod(target / relative, 0o600)
            stream.write(data)
        taken.append({"path": str(relative), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    return sorted(taken, key=lambda entry: entry["path"])


def run_actor(
    where: Places,
    campaign: Mapping[str, Any],
    *,
    session: str,
    ledger: UsageLedger,
    home: RoleHome | None = None,
    wall_clock_s: float = ACTOR_WALL_CLOCK_S,
    estimate_tokens: int = ACTOR_ESTIMATE_TOKENS,
) -> dict[str, Any]:
    """Run the actor session of ``session`` and take what it wrote. Returns the host's summary (host-only)."""
    directory, workspace = _session_dir(where, session), _workspace(where, session)
    home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
    told: dict[str, Any] = {"session": session, "workspace": str(workspace)}
    try:
        result = run_role_session(
            RoleRequest(
                role="actor",
                phase="development",
                prompt=ACTOR_PROMPT,
                system_prompt=ACTOR_SYSTEM,
                workspace=workspace,
                wall_clock_s=wall_clock_s,
                estimate_tokens=estimate_tokens,
            ),
            campaign=campaign,
            ledger=ledger,
            home=home,
        )
    except (RoleRefused, LedgerRefusal) as refused:
        told.update(status="not_started", reasons=list(refused.reasons))
        _private_json(directory / "session.json", told)
        return told
    told.update(
        status=result.status,
        ledger_session=result.ledger_session,
        model_reported=result.model_reported,
        models_used=list(result.models_used),
        effort_sent=result.effort_sent,
        usage=None if result.usage is None else dict(result.usage),
        reconciled=result.reconciled,
        permission_denials=list(result.permission_denials),
        stream=str(result.stream_path),
        client_transcript=None if result.transcript_path is None else str(result.transcript_path),
        window={"started_at": ledger.development_window_started_at, "ends_at": ledger.development_window_ends_at},
        ledger=ledger.summary(),
    )
    told["handed_over"] = take_output(where, session)
    codes = json.loads((directory / "check_codes.json").read_text(encoding="utf-8"))
    kept = directory / "actor_out"
    texts = {
        entry["path"]: (kept / entry["path"]).read_text(encoding="utf-8", errors="replace")
        for entry in told["handed_over"]
        if entry["path"].endswith((".md", ".txt", ".json"))
    }
    told["images"] = delivery_report(image_reads(result.stream_path), codes, texts)
    _private_json(directory / "session.json", told)
    return told


# ------------------------------------------------------------------------------ the next episode
def program_refusal(source: str, tool_names: Sequence[str]) -> str | None:
    """Why ``source`` cannot run as a program, or None. Nothing of it is executed.

    The checks are the ones upstream's executor makes before it runs a
    program -- it parses, its validator walks the tree, it compiles -- and the
    one Friday makes for monitors: a name the source reads that neither it
    nor the executor nor the tools give would fail wherever it is reached.
    The text is about the source only, so it can go back to its writer.
    """
    if not isinstance(source, str) or not source.strip():
        return "program rejected: the program is empty"
    try:
        tree = ast.parse(source, mode="exec")
        upstream_runtime._ProgramValidator().visit(tree)
        compile(tree, SOURCE_FILE, "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        return f"program rejected: {error}"
    names = executor_names()
    given = (*names["builtins"], *names["constructors"], *(name.split(".")[0] for name in tool_names))
    missing = undefined_names(source, given)
    if missing:
        return (
            f"the program reads names that nothing gives it: {', '.join(missing)}. A program has the names it "
            "defines, `import math`, the built-in names and data classes listed in api.md, and its tools"
        )
    return None


def revision_plan(where: Places, *, session: str, name: str, seed_plan: EpisodePlan) -> EpisodePlan:
    """The plan of the episode that runs what the actor of ``session`` handed over.

    The program -- and the monitor, when both its source and its declaration
    were handed over -- are the host's copies, named by their digests: what
    the actor's workspace holds afterwards is not what runs.
    """
    kept = _session_dir(where, session) / "actor_out"
    program = kept / "program.py"
    if not program.is_file():
        raise ValueError("the actor handed over no program.py: there is nothing to run")

    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    monitor: dict[str, Any] = {}
    source, declaration = kept / "monitor.py", kept / "monitor_spec.json"
    handover = _session_dir(where, session) / "handover.json"
    required = handover.is_file() and json.loads(handover.read_text(encoding="utf-8")).get("monitor_required") is True
    missing = [path.name for path in (source, declaration) if not path.is_file()]
    if required and missing:
        raise ValueError(f"the session had to hand over a monitor and handed over no {' and no '.join(missing)}: no episode is planned")
    if source.is_file() and declaration.is_file():
        monitor = {
            "monitor_source": source,
            "monitor_source_sha256": digest(source),
            "monitor_spec": declaration,
            "monitor_spec_sha256": digest(declaration),
        }
    return dataclasses.replace(
        seed_plan,
        name=name,
        purpose="development_revision",
        program=program,
        program_sha256=digest(program),
        note=f"what the actor of development session {session} handed over",
        **monitor,
    )


# ------------------------------------------------------------------------- the two batches
def _continuation(where: Places) -> Path:
    return where.host_only / "dev" / "continuation.json"


def activate_continuation(where: Places, *, by: str, note: str, evidence: str, change: str, expected: str) -> dict[str, Any]:
    """Record that the one continuation batch is activated (runbook, section 4). It is activated once.

    The runbook asks for what triggered it, what is to be changed and what is
    expected to be seen. The record is the host's.
    """
    for name, value in (("by", by), ("note", note), ("evidence", evidence), ("change", change), ("expected", expected)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"the activation of the continuation batch needs {name}")
    told = {
        "entry": "continuation_batch_activated",
        "by": by,
        "note": note,
        "trigger_evidence": evidence,
        "object_of_change": change,
        "expected_observation": expected,
        "episodes": CONTINUATION_BATCH_EPISODES,
        "time": time.time(),
        "framework_version": FRAMEWORK_VERSION,
    }
    path = _continuation(where)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # FileExistsError: there is no third batch
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(told, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return told


def episodes_allowed(where: Places) -> int:
    """How many development episodes the batches on record allow in all, the collection episode included."""
    return FIRST_BATCH_EPISODES + (CONTINUATION_BATCH_EPISODES if _continuation(where).is_file() else 0)


# ------------------------------------------------------------------ freezing and the checks
def _frozen(where: Places) -> Path:
    return where.host_only / "dev" / "frozen.json"


def freeze_bundle(where: Places, *, session: str, episode: str, by: str, note: str) -> dict[str, Any]:
    """Freeze what ``session`` handed over, as it ran in the development episode ``episode``. Done once.

    The record names the bundle hash of that episode and the digests of the
    program and the monitor. A check on another seed runs the host's copy and
    is refused when it is not this bundle. Nothing is frozen from an episode
    that was not valid or that ran something else.
    """
    summary_path = where.host_only / episode / "summary.json"
    if not summary_path.is_file():
        raise ValueError(f"{episode} has no summary: there is no development episode to freeze from")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if summary.get("valid") is not True or not isinstance(summary.get("bundle_hash"), str):
        raise ValueError(f"{episode} is not a valid episode: nothing is frozen from it")
    kept = _session_dir(where, session) / "actor_out"
    digests = {}
    for field, name in (("program_sha256", "program.py"), ("monitor_source_sha256", "monitor.py"), ("monitor_spec_sha256", "monitor_spec.json")):
        path = kept / name
        digests[field] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    ran = summary.get("plan") or {}
    if any(ran.get(field) != digest for field, digest in digests.items()):
        raise ValueError(f"{episode} did not run what the session handed over: nothing is frozen from it")
    frozen = {
        "entry": "bundle_frozen",
        "session": session,
        "episode": episode,
        "bundle_hash": summary["bundle_hash"],
        **digests,
        "by": by,
        "note": note,
        "time": time.time(),
        "framework_version": FRAMEWORK_VERSION,
    }
    path = _frozen(where)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # FileExistsError: frozen once
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(frozen, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return frozen


def check_plan(where: Places, *, seed: int, name: str, seed_plan: EpisodePlan) -> EpisodePlan:
    """The plan of a check of the frozen bundle on ``seed``: the same task and layout, another seed.

    It is not a development episode: it enters nothing in the ledger and is
    not counted in a batch. The host's copy has to be what was frozen.
    """
    path = _frozen(where)
    if not path.is_file():
        raise ValueError("no bundle is frozen: a check runs a frozen bundle")
    frozen = json.loads(path.read_text(encoding="utf-8"))
    plan = revision_plan(where, session=frozen["session"], name=name, seed_plan=seed_plan)
    found = (plan.program_sha256, plan.monitor_source_sha256, plan.monitor_spec_sha256)
    if found != (frozen["program_sha256"], frozen["monitor_source_sha256"], frozen["monitor_spec_sha256"]):
        raise ValueError("the host's copy of the hand-over is not the frozen bundle: no check is planned")
    return dataclasses.replace(
        plan,
        purpose="frozen_check",
        seed=seed,
        expected_bundle_hash=frozen["bundle_hash"],
        note=f"same-layout check of the bundle frozen from {frozen['episode']} (session {frozen['session']}), seed {seed}",
    )


# ------------------------------------------------------------------------------------- CLI
def _real_documentation(plan: EpisodePlan) -> tuple[str, tuple[str, ...]]:
    """The documentation of the public tools on the real adapter, and their names. Nothing is built or reset."""
    from friday_agent.api import public_api_documentation, public_tool_specs
    from friday_agent.libero_episode import real_adapter
    from friday_agent.rehearsal import _NoSink

    adapter, _ = real_adapter(plan, sink=_NoSink(), recorder=None)
    return public_api_documentation(adapter), tuple(spec.name for spec in public_tool_specs(adapter))


def _public_reset(public_dir: Path) -> dict[str, Any]:
    with open(public_dir / "record.jsonl", encoding="utf-8") as stream:
        return json.loads(stream.readline())


def main(arguments: list[str] | None = None) -> int:
    from friday_agent.campaign import load_campaign

    parser = argparse.ArgumentParser(description="The development cycle on the real simulator: prepare, actor, episode")
    parser.add_argument(
        "command", choices=("amend", "ready", "continue", "prepare", "actor", "plan", "episode", "freeze", "check", "status")
    )
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--campaign", type=Path, default=Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    parser.add_argument("--session", default="0001")
    parser.add_argument("--episodes", default="0001=drawer-collection", help="NAME=RECORD[,NAME=RECORD...] the actor is handed")
    parser.add_argument("--programs", default="", help="NAME=FILE[,...]: the program that ran in each handed episode")
    parser.add_argument("--previous", help="the earlier session whose hand-over the actor is given back")
    parser.add_argument("--feedback", default="", help="RECORD[,RECORD...]: episodes whose end-of-episode bit is released")
    parser.add_argument("--name", help="the name of the episode to plan or run")
    parser.add_argument("--by")
    parser.add_argument("--note")
    parser.add_argument("--interfaces", default="")
    parser.add_argument("--estimate-tokens", type=int, default=ACTOR_ESTIMATE_TOKENS, help="what the session is expected to charge")
    parser.add_argument("--wall-clock-s", type=float, default=ACTOR_WALL_CLOCK_S, help="the wall clock of the actor session")
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--require-monitor", action="store_true", help="the session has to hand over a monitor")
    parser.add_argument("--requirement", action="append", default=[], help="a requirement of the task given by the user (repeatable)")
    parser.add_argument("--seed", type=int, help="check: the seed of the same layout the frozen bundle is run on")
    parser.add_argument("--evidence", help="continue: what triggered the continuation batch")
    parser.add_argument("--change", help="continue: what is to be changed")
    parser.add_argument("--expected", help="continue: what is expected to be seen")
    options = parser.parse_args(arguments)
    campaign = load_campaign(options.campaign)
    where = places(options.run_root, options.config_dir, options.ledger)
    ledger = UsageLedger.open(where.ledger, campaign=campaign)
    seed_plan = plans()["drawer-collection"]
    limits = {"step_budget": seed_plan.step_budget, "settle_steps": seed_plan.settle_steps, "wall_clock_s": seed_plan.wall_clock_s}

    def out(value: Any) -> int:
        print(json.dumps(value, indent=1, sort_keys=True, default=str))
        return 0

    if options.command == "status":
        return out(ledger.summary())
    if options.command == "amend":
        return out(ledger.amend_development_clock(by=options.by, note=options.note))
    if options.command == "ready":
        interfaces = tuple(item.strip() for item in options.interfaces.split(",") if item.strip())
        return out(
            ledger.declare_interfaces_ready(by=options.by, note=options.note, interfaces=interfaces, framework_version=FRAMEWORK_VERSION)
        )
    if options.command == "continue":
        return out(
            activate_continuation(
                where, by=options.by, note=options.note, evidence=options.evidence, change=options.change, expected=options.expected
            )
        )
    if options.command == "prepare":
        programs = dict(item.split("=", 1) for item in options.programs.split(",") if item)
        episodes: dict[str, tuple[Path, str | None]] = {}
        for item in options.episodes.split(","):
            name, record = item.split("=", 1)
            program = Path(programs[name]).read_text(encoding="utf-8") if name in programs else None
            episodes[name] = (where.public / record, program)
        feedback = []
        for record in (item for item in options.feedback.split(",") if item):
            evaluation = json.loads((where.host_only / record / "evaluation.json").read_text(encoding="utf-8"))
            actor_name = next(name for name, (public, _) in episodes.items() if public.name == record)
            feedback.append(end_of_episode_summary(actor_name, evaluation))
        first = next(iter(episodes.values()))[0]
        api_text, tool_names = _real_documentation(seed_plan)
        handed = prepare_workspace(
            where,
            session=options.session,
            language=_public_reset(first)["task"]["language"],
            api_text=api_text,
            tool_names=tool_names,
            episodes=episodes,
            limits=limits,
            feature_limits=FeatureLimits.of_campaign(campaign),
            previous_out=None if options.previous is None else _session_dir(where, options.previous) / "actor_out",
            feedback=tuple(feedback),
            monitor_required=options.require_monitor,
            requirements=tuple(options.requirement),
            max_recoveries=seed_plan.max_recoveries,
        )
        told = {
            key: handed.manifest[key]
            for key in ("session", "workspace", "episodes", "exported", "feedback", "previous", "images", "monitor_required", "requirements")
        }
        told["files"] = len(handed.manifest["files"])
        told["bytes"] = sum(entry["bytes"] for entry in handed.manifest["files"])
        return out(told)
    if options.command == "actor":
        told = run_actor(
            where,
            campaign,
            session=options.session,
            ledger=ledger,
            wall_clock_s=options.wall_clock_s,
            estimate_tokens=options.estimate_tokens,
        )
        return out({key: value for key, value in told.items() if key != "ledger"} | {"ledger": ledger.summary()})

    if options.command == "freeze":
        return out(freeze_bundle(where, session=options.session, episode=options.name, by=options.by, note=options.note))
    if options.command == "check":
        # A check of the frozen bundle: no model call, no entry in the ledger, not an episode of a batch.
        check = check_plan(where, seed=options.seed, name=options.name, seed_plan=seed_plan)
        if not options.launch:
            return out({"plan": check.describe(), "launched": False})
        try:
            summary = run_plan(
                check,
                where.root,
                sam3_url=os.environ.get("CAP_HARNESS_SAM3_URL", DEFAULT_SAM3_URL),
                pyroki_url=DEFAULT_PYROKI_URL,
                feature_limits=FeatureLimits.of_campaign(campaign),
            )
        except PlanRefused as refused:
            print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
            return 2
        return out(summary)

    plan = revision_plan(where, session=options.session, name=options.name, seed_plan=seed_plan)
    ran = sorted(path.name for path in where.public.iterdir() if path.name.startswith("drawer-"))
    tool_names = json.loads((_session_dir(where, options.session) / "handover.json").read_text(encoding="utf-8")).get("tool_names")
    if not tool_names:  # a hand-over that was prepared before the names were recorded
        tool_names = _real_documentation(seed_plan)[1]
    rejected = program_refusal(plan.program.read_text(encoding="utf-8"), tool_names)
    if options.command == "plan" or not options.launch:
        return out({"plan": plan.describe(), "development_episodes_on_record": ran, "program_refusal": rejected, "launched": False})
    if rejected is not None:
        # No episode is spent on a program that cannot run; what is wrong with it goes back to its writer.
        _private_json(_session_dir(where, options.session) / "program_refused.json", {"episode": options.name, "refusal": rejected})
        print(json.dumps({"refused": ["program_rejected_before_the_reset"], "notes": [rejected]}, indent=1))
        return 2
    allowed = episodes_allowed(where)
    if len(ran) >= allowed:
        reason = "first_development_batch_is_used_up" if allowed == FIRST_BATCH_EPISODES else "both_development_batches_are_used_up"
        return out({"refused": [reason], "development_episodes_on_record": ran}) or 2
    try:
        summary = run_plan(
            plan,
            where.root,
            sam3_url=os.environ.get("CAP_HARNESS_SAM3_URL", DEFAULT_SAM3_URL),
            pyroki_url=DEFAULT_PYROKI_URL,
            ledger=ledger,
            feature_limits=FeatureLimits.of_campaign(campaign),
        )
    except PlanRefused as refused:
        print(json.dumps({"refused": list(refused.reasons), "notes": list(refused.notes)}, indent=1))
        return 2
    return out(summary)


if __name__ == "__main__":
    sys.exit(main())
