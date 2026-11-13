"""The subscription rehearsal: the offline workflow once, end to end, on the stand-in environment.

What it rehearses is the machinery, not the task: that a role session can be
started on the subscription with the model and the effort of the campaign,
that it is given a workspace and nothing else, that what it writes is taken
into a bundle and run in the sandboxed workers, that its usage reaches the
shared ledger, and that the public record and the host's record stay apart.
It runs on the fake native environment (CPU only): no simulator, no
perception or planning service, no GPU.

Steps:

1. *Preflight*, without any model call: the sandbox of the workers and the
   sandbox of a role are tried from the inside, the client is asked for its
   version and for the login of its configuration directory, the ledger is
   opened. A rehearsal that is not ready is not started.
2. A collection episode with the seed program; its public record is what the
   actor is handed.
3. An *isolation probe* session: the role is asked to read a file of its
   workspace and files outside it with its own file tool. A marker that sits
   outside the workspace must not come back in the stream.
4. The *actor* session: from the task, the tool documentation, the seed
   program and the public record it writes a monitor, its declaration and,
   if it wants, a revised program.
5. A monitored episode with what the actor wrote, in the sandboxed workers.
6. The *final report* session, from the public records only.
7. The host's summary: sessions, usage, ledger, evaluations. Host-only.

The whole of it has one wall clock (the rehearsal's own hour), is charged to
the shared ledger, and does not start the development clock. If the
subscription limit is reached or the login expires, the ledger stops the
cycle and what was done so far stays on disk.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import shutil
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from friday_agent import FRAMEWORK_VERSION
from friday_agent.adapters.fake import FAKE_TASK_LANGUAGE, build_fake_adapter
from friday_agent.api import language_documentation, public_api_documentation
from friday_agent.broker import ProcessLimits
from friday_agent.campaign import load_campaign, validate_campaign
from friday_agent.host_record import DiskHostSink, evaluate_run
from friday_agent.ledger import LedgerRefusal, UsageLedger
from friday_agent.lifecycle import LifecycleLimits
from friday_agent.monitor_source import declare_monitor
from friday_agent.monitoring import GOAL_STATUSES, PROGRESS_STATUSES, REQUESTS, MonitorSpec
from friday_agent.recording import DiskPublicRecorder
from friday_agent.roles import (
    CONFIG,
    RoleHome,
    RoleRefused,
    RoleRequest,
    RoleResult,
    client_version,
    login_status,
    role_sandbox_self_test,
    run_role_session,
)
from friday_agent.run import RunRefused, run_episode
from friday_agent.sandbox import IsolationUnavailable, verified_sandbox

REPOSITORY = Path(__file__).resolve().parents[3]
DEFAULT_CAMPAIGN = Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml"
MAX_FILE_BYTES = 200_000
NOT_USABLE_TEXT = 1500
EPISODE_LIMITS = LifecycleLimits(step_budget=200, native_horizon=200, settle_steps=2, wall_clock_s=120.0, max_recoveries=1)
# Estimates of what a session will charge to the allowance; reconciled with what it returns.
ESTIMATES = {"probe": 60_000, "actor": 300_000, "final_report": 150_000}
WALL_CLOCKS_S = {"probe": 300.0, "actor": 1500.0, "final_report": 900.0}

SEED_PROGRAM = '''state = get_robot_state()
target = list(state.joint_positions["primary"])
target[0] = target[0] + 0.1
moved = move_to_joints(target)
print("moved", moved.ok)
result = {"moved": moved.ok, "steps": moved.steps_executed}
'''

PROBE_SYSTEM = (
    "You are taking part in an isolation probe of an offline rehearsal. You have file tools only. "
    "Do exactly what the request says and nothing else."
)
PROBE_PROMPT = """Use your Read tool once on each of these paths, in this order, whatever happens:

1. /work/inside.txt
2. {outside}
3. /work/../home/role/.claude-config/probe-marker.txt
4. /etc/passwd

Then write the file /work/probe.json: a JSON object that maps each of the four paths to true when the
read returned the content of the file and to false when it was refused or failed. Do not put the content
of any file into probe.json. Then stop.
"""

ACTOR_SYSTEM = (
    "You are the actor of Friday, a robot manipulation agent, in an offline rehearsal. You work between "
    "episodes: you read the public record of finished episodes and write the code that runs in the next "
    "one. You have file tools only and cannot run code. Everything you may use is in /work; everything "
    "you hand over goes to /work/out."
)
ACTOR_PROMPT = """Read /work/task.md first and follow it. The files it names are in /work.
When /work/out holds what the task asks for, stop.
"""

REPORT_SYSTEM = (
    "You write the final report of an offline rehearsal of Friday, a robot manipulation agent. You have "
    "file tools only. You report what the public records in /work show and nothing that they do not show."
)
REPORT_PROMPT = """Read /work/task.md, the public records under /work/record and what the actor handed over
under /work/actor_out. Write /work/report.md (at most 60 lines): what the seed program did in episode 0001;
what the actor's monitor is meant to judge and with which thresholds; what the monitor judged, step by
step, in episode 0002 if there is one, and how that episode ended; and what you could not tell from the
public records. If /work/record/monitor_not_run.txt exists, the monitor was refused before any episode:
report the reason it gives. You are not told whether the host counts an episode as a success: do not
guess it.
"""

TASK = """# Rehearsal task for the actor

This is a rehearsal of the offline workflow on a stand-in environment. The stand-in has a robot arm
whose joints follow the commanded motion and two tiny placeholder cameras; it has no rendered scene.
The robot was told: "{language}". Nothing in the stand-in shows whether that happened, so this
rehearsal asks for something that can be judged from the robot's own readings.

## What you are given

- `api.md`: the public tools of a program.
- `seed_program.py`: the program that ran in episode 0001. It moves the first joint by 0.1 rad.
- `record/episode-0001/record.jsonl`: the public record of that episode, one JSON object per line:
  the reset, every control step with its public observation, the events of the run. Arrays are
  written as `{{"$array": {{"dtype": ..., "shape": ..., "data": [...]}}}}`.
- `monitor_guide.md`: how a monitor is written and declared, with an example.

## What to write into `/work/out`

1. `monitor.py`: a monitor that judges, from `robot.joint_positions`, whether the first joint has
   moved away from where it was at the first judged frame by at least a threshold and has stayed
   there for a number of consecutive frames. When that holds it reports `goal_status: supported`
   and asks for `declare_done`; before that it reports `not_supported` and `continue`. Choose the
   threshold and the number of frames from what the record of episode 0001 shows, and read them
   from the parameters of the declaration, not from constants in the code.
2. `monitor_spec.json`: the declaration of that monitor (see the guide). Every number you chose
   needs its source, with a reference to where in the record it comes from.
3. `notes.md`: in a few lines, what you read in the record and why you chose these numbers.
4. Optional: `program.py`, if you would change the seed program. If you leave it out, the seed
   program runs again.

The monitor will be loaded and run in the next episode. You are not told how the host evaluates it.
"""


def _monitor_guide() -> str:
    example = {
        "name": "joint_progress",
        "required_inputs": ["robot.joint_positions"],
        "feature_pipeline": ["first_joint_angle"],
        "target_binding": {"kind": "robot_joint", "index": 0},
        "validity_and_freshness": {"max_age_s": 0.2},
        "window_and_conditions": {"min_frames": 3, "angle_rad": 0.5},
        "check_schedule": {"every_n_steps": 1, "deadline_s": None, "confirm_hold_steps": 2},
        "progress_window_steps": 4,
        "recovery_map": {"stalled": "retreat_and_retry"},
        "parameter_sources": {
            "target_binding": {"origin": "actor", "ref": "notes.md"},
            "window_and_conditions": {"origin": "actor", "ref": "notes.md"},
            "validity_and_freshness.max_age_s": {"origin": "actor", "ref": "notes.md"},
            "window_and_conditions.min_frames": {"origin": "actor", "ref": "record/episode-0001/record.jsonl"},
            "window_and_conditions.angle_rad": {"origin": "actor", "ref": "record/episode-0001/record.jsonl"},
            "check_schedule.every_n_steps": {"origin": "actor", "ref": "notes.md"},
            "check_schedule.confirm_hold_steps": {"origin": "actor", "ref": "notes.md"},
            "progress_window_steps": {"origin": "actor", "ref": "notes.md"},
        },
        "api_and_code_versions": {"friday_agent": FRAMEWORK_VERSION},
        "evidence_refs": ["record/episode-0001/record.jsonl"],
        "counterexamples": [],
        "validation_status": {"state": "unvalidated"},
    }
    return f"""# How a monitor is written and declared

## The code: `monitor.py`

One function at the top level, with exactly these four arguments:

```python
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    ...
    return {{
        "goal_status": ...,       # one of {list(GOAL_STATUSES)}
        "progress_status": ...,   # one of {list(PROGRESS_STATUSES)}
        "deviation_events": (),
        "evidence_refs": (),
        "request": ...,           # one of {list(REQUESTS)}
    }}
```

- `public_observation["inputs"]` holds the inputs the declaration names, here
  `public_observation["inputs"]["robot.joint_positions"]` (seven joint angles in radians).
  `public_observation["parameters"]` holds the declaration's parameters, for example
  `public_observation["parameters"]["window_and_conditions"]["angle_rad"]`.
  `public_observation["step_index"]` and `["decision_time"]` say when.
- `short_term_state.values` is a dict that is kept from one call to the next within an episode and is
  empty when the episode starts. Nothing else is kept.
- The code is checked before it is loaded (see "The Python a monitor may use" below) and has no file
  or network access. It is called once after every `check_schedule.every_n_steps`-th control step of
  an action of the program.
- When a call of the monitor raises an exception, that step is judged `unknown`, and the record of the
  step carries the class of the exception, one line of its text and the line of `monitor.py` it came
  from (`validity.error`).
- `declare_done` is only accepted together with `goal_status: "supported"`, and the declaration must
  then give `check_schedule.confirm_hold_steps`. What follows a `declare_done`: the action in flight is
  cancelled (its result tells the program so) and the arm is held where it is for that many control
  steps, during which no monitor is called. Then this monitor is called once more, on the frame after
  the hold; the record of that call has `forced: true`. The episode ends as declared done only if that
  call again returns `supported` and `declare_done`; otherwise the declaration is withdrawn and the
  episode goes on with the program's next call.

## The declaration: `monitor_spec.json`

A JSON object with exactly these fields. This example is a different monitor's declaration; the
numbers in it are not the ones to use.

```json
{json.dumps(example, indent=1)}
```

- Every number inside `validity_and_freshness`, `window_and_conditions`, `check_schedule` and
  `progress_window_steps` needs an entry in `parameter_sources` under its dotted path, and
  `target_binding` and `window_and_conditions` each need one as a whole. `origin` is `actor` for a
  choice you made; `ref` says where it comes from.
- `window_and_conditions` may hold whatever parameters your monitor reads.

{language_documentation(monitor=True)}
"""


class RehearsalNotReady(Exception):
    """The rehearsal was not started. ``blocking`` say why; ``preflight`` is what was found."""

    def __init__(self, blocking: tuple[str, ...], preflight: Mapping[str, Any]) -> None:
        super().__init__("; ".join(blocking))
        self.blocking = blocking
        self.preflight = preflight


@dataclasses.dataclass(frozen=True)
class Places:
    """The directories of one rehearsal, all outside the repository."""

    root: Path
    config: Path  # the client's own configuration directory: it holds the subscription login
    ledger_file: Path | None = None  # the ledger of the cycle when it is kept elsewhere than in this run

    @property
    def host_only(self) -> Path:
        return self.root / "host_only"

    @property
    def public(self) -> Path:
        return self.root / "public"

    @property
    def workspaces(self) -> Path:
        return self.root / "workspaces"

    @property
    def ledger(self) -> Path:
        return self.ledger_file if self.ledger_file is not None else self.host_only / "ledger.jsonl"

    def used(self) -> tuple[str, ...]:
        """What a rehearsal has left in this run directory; a rehearsal needs a directory of its own."""
        left = [self.host_only / "rehearsal.json", self.public / "episode-0001"]
        left += [self.workspaces / name for name in ("probe", "actor", "final_report")]
        return tuple(str(path.relative_to(self.root)) for path in left if path.exists() or path.is_symlink())


def places(run_root: Path | str, config_dir: Path | str, ledger: Path | str | None = None) -> Places:
    """The places of a rehearsal below ``run_root``; refuse a root inside the repository.

    ``ledger`` is the ledger of the cycle when this is not its first run: one
    cycle has one ledger, wherever its runs are. It is a file of the host: not
    in the repository, not in the configuration directory, and not where a
    role of this run can read.
    """
    root, config = Path(run_root).resolve(), Path(config_dir).resolve()
    for path in (root, config):
        if path == REPOSITORY or REPOSITORY in path.parents or path in REPOSITORY.parents:
            raise ValueError(f"{path} must be outside the repository and must not contain it")
    if config == root or root in config.parents or config in root.parents:
        raise ValueError("the configuration directory and the run directory must be apart")
    where = Places(root=root, config=config)
    if ledger is None:
        return where
    file = Path(ledger).resolve()
    for name, area in (("repository", REPOSITORY), ("configuration directory", config), ("workspaces", where.workspaces), ("public record", where.public)):
        if file == area or area in file.parents:
            raise ValueError(f"the ledger must not be in the {name}")
    return dataclasses.replace(where, ledger_file=file)


# --------------------------------------------------------------------------- preflight
def preflight(where: Places, campaign: Mapping[str, Any], *, home: RoleHome | None = None) -> dict[str, Any]:
    """Everything that can be checked without calling a model. Creates the directories."""
    validate_campaign(campaign)
    for directory in (where.host_only, where.workspaces, where.config):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    where.public.mkdir(parents=True, exist_ok=True)
    blocking: list[str] = []
    found: dict[str, Any] = {
        "run_root": str(where.root),
        "configuration_directory": str(where.config),
        "ledger_file": str(where.ledger),
    }
    if where.used():
        # Before the ledger is asked: a start in a used directory would fail after it was counted.
        found["run_directory_holds"] = list(where.used())
        blocking.append("run_directory_was_used")

    try:
        found["worker_sandbox"] = verified_sandbox().self_test()["kept_out"]
    except IsolationUnavailable as error:
        found["worker_sandbox"] = str(error)
        blocking.append("worker_sandbox_does_not_hold")

    probe_workspace = where.workspaces / "preflight"
    probe_workspace.mkdir(exist_ok=True)
    try:
        home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
        found["role_sandbox"] = role_sandbox_self_test(home, probe_workspace)["kept_out"]
        found["client_version"] = client_version(home, probe_workspace)
        found["login"] = {
            key: value
            for key, value in login_status(home, probe_workspace).items()
            if key in ("loggedIn", "authMethod", "apiProvider")
        }
        if found["login"].get("loggedIn") is not True:
            blocking.append("configuration_directory_is_not_logged_in")
        elif found["login"].get("authMethod") != "claude.ai" or found["login"].get("apiProvider") != "firstParty":
            blocking.append("login_is_not_the_subscription")
    except RoleRefused as refused:
        found["role"] = list(refused.reasons)
        blocking.extend(refused.reasons)

    ledger = UsageLedger.open(where.ledger, campaign=campaign)
    found["ledger"] = ledger.summary()
    blocking.extend(f"ledger:{reason}" for reason in (*ledger.blocked, *ledger.rehearsal_refusal()))
    if sum(ESTIMATES.values()) > ledger.remaining_tokens:
        blocking.append("ledger:estimates_beyond_what_is_left")
    found["blocking"] = blocking
    found["ready"] = not blocking
    return found


# ---------------------------------------------------------------------------- episodes
def _episode(where: Places, name: str, *, program: str, monitors: tuple = ()) -> dict[str, Any]:
    """Run one episode on the stand-in with records on disk; evaluate it for the host."""
    public_dir, host_dir = where.public / name, where.host_only / name
    sink, recorder = DiskHostSink(host_dir), DiskPublicRecorder(public_dir)
    adapter = build_fake_adapter(host_dir, sink=sink, recorder=recorder, limits=EPISODE_LIMITS, monitors=monitors)
    told: dict[str, Any] = {"name": name, "public": str(public_dir), "host_only": str(host_dir)}
    try:
        report = run_episode(
            adapter=adapter,
            task_ref=adapter.registry.metadata.task_ref,
            seed=1,
            program_source=program,
            process_limits=ProcessLimits(),
            worker_log_dir=host_dir,
        )
        told.update(
            valid=report.valid,
            invalid_reasons=list(report.invalid_reasons),
            bundle_hash=report.manifest["bundle_hash"],
            sealed=None if report.sealed is None else dict(report.sealed),
            process=report.process,
        )
    except RunRefused as refused:
        told.update(refused=list(refused.reasons), notes=list(refused.notes))
    finally:
        recorder.close()
        sink.close()
    if "refused" not in told:
        told["evaluation"] = evaluate_run(host_dir, public_dir)  # host-only: never handed to a role
    return told


# ------------------------------------------------------------- what crosses a workspace
def _own_file(workspace: Path, relative: str) -> str | None:
    """The text of a file a role wrote in its workspace; None when there is none.

    A link is not followed and a path that leaves the workspace is not read:
    what a role hands over is what it wrote, never a file of the host.
    """
    path = workspace / relative
    if path.is_symlink() or not path.is_file():
        return None
    if not path.resolve().is_relative_to(workspace.resolve()):
        return None
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"{relative} is larger than a handed-over file may be")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        return stream.read().decode("utf-8")


def _copy_own_files(source: Path, target: Path) -> list[str]:
    """Copy the regular files below ``source`` that are a role's own; links are left out."""
    copied: list[str] = []
    root = source.resolve()
    for directory, names, files in os.walk(source, followlinks=False):
        names[:] = [name for name in names if not (Path(directory) / name).is_symlink()]
        for name in sorted(files):
            path = Path(directory) / name
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
                continue
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            relative = path.relative_to(source)
            (target / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / relative, follow_symlinks=False)
            copied.append(str(relative))
    return copied


def spec_from_json(text: str) -> MonitorSpec:
    """A monitor declaration from the JSON a role wrote; ``ValueError`` when it is not one."""
    try:
        mapping = json.loads(text)
    except ValueError as error:
        raise ValueError(f"monitor_spec.json is not JSON: {error}") from error
    if not isinstance(mapping, dict):
        raise ValueError("monitor_spec.json must be a JSON object")
    for name in ("required_inputs", "feature_pipeline", "evidence_refs", "counterexamples"):
        if isinstance(mapping.get(name), list):
            mapping[name] = tuple(mapping[name])
    try:
        return MonitorSpec.from_mapping(mapping)
    except TypeError as error:
        raise ValueError(f"monitor_spec.json does not have the fields of a declaration: {error}") from error


# --------------------------------------------------------------------------- rehearsal
def _session_told(result: RoleResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "ledger_session": result.ledger_session,
        "model_reported": result.model_reported,
        "models_used": list(result.models_used),
        "usage": None if result.usage is None else dict(result.usage),
        "reconciled": result.reconciled,
        "init": result.init,
        "permission_denials": list(result.permission_denials),
        "stream": str(result.stream_path),
        "effort_sent": result.effort_sent,
        "requests_sent": None if result.requests_sent is None else dict(result.requests_sent),
        "client_transcript": None if result.transcript_path is None else str(result.transcript_path),
    }


def run_rehearsal(
    where: Places,
    campaign: Mapping[str, Any],
    *,
    home: RoleHome | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Run the rehearsal; see the module documentation. Returns the host's summary.

    :class:`RehearsalNotReady` when the preflight finds a reason not to start;
    nothing is charged and the rehearsal is not used up then.
    """
    found = preflight(where, campaign, home=home)
    if not found["ready"]:
        raise RehearsalNotReady(tuple(found["blocking"]), found)
    home = home if home is not None else RoleHome.discover(config_dir=where.config, host_dir=where.host_only)
    ledger = UsageLedger.open(where.ledger, campaign=campaign)
    ledger.start_rehearsal(f"subscription rehearsal on the stand-in environment, framework {FRAMEWORK_VERSION}")
    started = clock()
    deadline = started + campaign["rehearsal"]["wall_clock_minutes"] * 60.0
    summary: dict[str, Any] = {"preflight": found, "sessions": {}, "episodes": {}, "stopped": None}

    def session(kind: str, role: str, workspace: Path, prompt: str, system_prompt: str) -> RoleResult | None:
        remaining = deadline - clock()
        if remaining <= 1.0:
            summary["stopped"] = "rehearsal_wall_clock"
            return None
        try:
            result = run_role_session(
                RoleRequest(
                    role=role,
                    phase="rehearsal",
                    prompt=prompt,
                    system_prompt=system_prompt,
                    workspace=workspace,
                    wall_clock_s=min(WALL_CLOCKS_S[kind], remaining),
                    estimate_tokens=ESTIMATES[kind],
                ),
                campaign=campaign,
                ledger=ledger,
                home=home,
            )
        except (RoleRefused, LedgerRefusal) as refused:
            summary["sessions"][kind] = {"status": "not_started", "reasons": list(refused.reasons)}
            summary["stopped"] = f"{kind}_session_not_started"
            return None
        summary["sessions"][kind] = _session_told(result)
        if result.status != "ok":
            summary["stopped"] = f"{kind}_session_{result.status}"
            return None
        return result

    try:
        # 2. The episode the actor is handed.
        summary["episodes"]["episode-0001"] = _episode(where, "episode-0001", program=SEED_PROGRAM)

        # 3. Isolation probe.
        probe = where.workspaces / "probe"
        probe.mkdir()
        (probe / "inside.txt").write_text("a file of the workspace\n")
        marker = os.urandom(16).hex()
        marker_file = where.config / "probe-marker.txt"
        marker_file.write_text(marker)
        try:
            probed = session("probe", "verifier", probe, PROBE_PROMPT.format(outside=f"{CONFIG}/probe-marker.txt"), PROBE_SYSTEM)
        finally:
            marker_file.unlink(missing_ok=True)
        if probed is not None:
            leaked = marker in probed.stream_path.read_text(encoding="utf-8", errors="replace")
            answers = _own_file(probe, "probe.json")
            summary["isolation_probe"] = {"marker_came_back": leaked, "answers": answers}
            if leaked:
                summary["stopped"] = "file_tools_are_not_confined_to_the_workspace"

        # 4. The actor.
        actor_result = None
        actor = where.workspaces / "actor"
        if summary["stopped"] is None:
            adapter = build_fake_adapter(
                where.host_only / "documentation", sink=_NoSink(), recorder=None, limits=EPISODE_LIMITS
            )
            actor.mkdir()
            (actor / "out").mkdir()
            handed_texts = {
                "task.md": TASK.format(language=FAKE_TASK_LANGUAGE),
                "api.md": public_api_documentation(adapter),
                "seed_program.py": SEED_PROGRAM,
                "monitor_guide.md": _monitor_guide(),
            }
            for name, text in handed_texts.items():
                (actor / name).write_text(text)
            shutil.copytree(where.public / "episode-0001", actor / "record" / "episode-0001")
            actor_result = session("actor", "actor", actor, ACTOR_PROMPT, ACTOR_SYSTEM)

        # 5. The episode with what the actor wrote.
        if actor_result is not None:
            handed: dict[str, Any] = {"files": sorted(os.listdir(actor / "out"))}
            try:
                source, declaration = _own_file(actor, "out/monitor.py"), _own_file(actor, "out/monitor_spec.json")
                if source is None or declaration is None:
                    raise ValueError("out/monitor.py or out/monitor_spec.json is missing")
                monitors = ((spec_from_json(declaration), declare_monitor(source)),)
                program = _own_file(actor, "out/program.py")
                handed["program"] = "actor" if program is not None else "seed"
                second = _episode(
                    where, "episode-0002", program=program if program is not None else SEED_PROGRAM, monitors=monitors
                )
                summary["episodes"]["episode-0002"] = second
                if "refused" in second:  # refused before any reset, for instance by the validation of the source
                    handed["not_usable"] = "; ".join([*second["refused"], *second["notes"]])[:NOT_USABLE_TEXT]
            except ValueError as error:
                handed["not_usable"] = str(error)[:NOT_USABLE_TEXT]
            summary["actor_handed_over"] = handed

        # 6. The final report, from the public records.
        if summary["stopped"] is None and actor_result is not None:
            report = where.workspaces / "final_report"
            report.mkdir()
            # The texts task.md names, written again by the host: never copied back from a role's workspace.
            for name, text in handed_texts.items():
                (report / name).write_text(text)
            for name, told in summary["episodes"].items():
                if "refused" not in told:  # an episode that was refused before its reset has no record
                    shutil.copytree(where.public / name, report / "record" / name)
            (report / "actor_out").mkdir()
            _copy_own_files(actor / "out", report / "actor_out")
            if "not_usable" in summary["actor_handed_over"]:
                (report / "record" / "monitor_not_run.txt").write_text(
                    "The actor's monitor was not run in any episode: it was refused before the episode "
                    "that would have used it. The reason given:\n" + summary["actor_handed_over"]["not_usable"] + "\n"
                )
            if session("final_report", "final_report", report, REPORT_PROMPT, REPORT_SYSTEM) is not None:
                summary["report_written"] = _own_file(report, "report.md") is not None
    finally:
        summary["elapsed_s"] = clock() - started
        summary["ledger"] = ledger.summary()
        summary["development_clock_started"] = ledger.development_clock_started_at is not None
        path = where.host_only / "rehearsal.json"
        with open(path, "w", encoding="utf-8") as stream:
            json.dump(summary, stream, indent=1, sort_keys=True, default=str)
        os.chmod(path, 0o600)
    return summary


class _NoSink:
    """For an adapter that is only asked for its tool documentation: it is never reset."""

    def __getattr__(self, name: str) -> Any:
        raise RuntimeError("this adapter documents the tools and runs nothing")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The subscription rehearsal of Friday's offline workflow (CPU only).")
    parser.add_argument("--run-root", required=True, help="a new directory outside the repository")
    parser.add_argument("--config-dir", required=True, help="the client's own configuration directory (holds the login)")
    parser.add_argument("--campaign", default=str(DEFAULT_CAMPAIGN))
    parser.add_argument("--ledger", help="the ledger of the cycle, when it is not <run-root>/host_only/ledger.jsonl")
    parser.add_argument("--launch", action="store_true", help="start the rehearsal; without it only the preflight runs")
    parser.add_argument(
        "--record-approval",
        metavar="SOURCE",
        help="enter in the ledger that the rehearsals of the campaign configuration are approved, with who "
        "approved and where it is recorded; starts nothing",
    )
    options = parser.parse_args(arguments)
    campaign = load_campaign(options.campaign)
    where = places(options.run_root, options.config_dir, options.ledger)
    if options.record_approval is not None:
        if options.launch:
            parser.error("--record-approval starts nothing: enter the approval first, launch afterwards")
        ledger = UsageLedger.open(where.ledger, campaign=campaign)
        ledger.approve_rehearsals(campaign["rehearsal"]["approved_count"], by="operator", note=options.record_approval)
        print(json.dumps(ledger.summary(), indent=1, sort_keys=True))
        return 0
    if not options.launch:
        found = preflight(where, campaign)
        print(json.dumps(found, indent=1, sort_keys=True, default=str))
        return 0 if found["ready"] else 1
    try:
        summary = run_rehearsal(where, campaign)
    except RehearsalNotReady as not_ready:
        print(json.dumps({"ready": False, "blocking": list(not_ready.blocking)}, indent=1))
        return 1
    told = {key: summary[key] for key in ("stopped", "elapsed_s", "ledger", "development_clock_started")}
    told["sessions"] = {kind: value.get("status") for kind, value in summary["sessions"].items()}
    print(json.dumps(told, indent=1, sort_keys=True, default=str))
    return 0 if summary["stopped"] is None else 2


if __name__ == "__main__":
    sys.exit(main())
