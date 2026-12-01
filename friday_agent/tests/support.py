"""Helpers shared by the unit and the contract tests."""

from __future__ import annotations

import dataclasses
import enum
from collections.abc import Mapping

import numpy as np

from friday_agent.monitoring import MonitorSpec, PublicInput

ACTOR = {"origin": "actor", "ref": "analysis/episode-0001.md"}

# What a failing record says: a host path and the name of what the host stores there.
RECORD_TEXT = "[Errno 28] No space left on device: '/srv/friday/host_only/run-0007/outcome.jsonl'"
RECORD_WORDS = ("Errno", "No space", "/srv/friday", "host_only", "outcome.jsonl")


def valid_spec(**overrides) -> MonitorSpec:
    fields = dict(
        name="joint_progress",
        required_inputs=("robot.joint_positions",),
        feature_pipeline=("first_joint_angle",),
        target_binding={"kind": "robot_joint", "index": 0},
        validity_and_freshness={"max_age_s": 0.2},
        window_and_conditions={"min_frames": 3, "angle_rad": 0.5},
        check_schedule={"every_n_steps": 1, "deadline_s": None, "confirm_hold_steps": 2},
        progress_window_steps=4,
        recovery_map={"stalled": "retreat_and_retry"},
        parameter_sources={
            "target_binding": ACTOR,
            "window_and_conditions": ACTOR,
            "validity_and_freshness.max_age_s": ACTOR,
            "window_and_conditions.min_frames": ACTOR,
            "window_and_conditions.angle_rad": ACTOR,
            "check_schedule.every_n_steps": ACTOR,
            "check_schedule.confirm_hold_steps": ACTOR,
            "progress_window_steps": ACTOR,
        },
        api_and_code_versions={"friday_agent": "0.1.0"},
        evidence_refs=("public/trajectories/episode-0001.jsonl",),
        counterexamples=(),
        validation_status={"state": "unvalidated"},
    )
    fields.update(overrides)
    return MonitorSpec(**fields)


def joints(angle: float, time_s: float, **extra) -> dict[str, PublicInput]:
    return {"robot.joint_positions": PublicInput(np.array([angle] + [0.0] * 6), time_s, **extra)}


class Counting:
    """Test monitor: supported after ``min_frames`` updates at or above the angle."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def __call__(self, public_observation, action_intent, public_receipt, short_term_state):
        self.calls.append(public_observation)
        angle = float(public_observation["inputs"]["robot.joint_positions"][0])
        count = short_term_state.values.get("frames", 0) + (1 if angle >= 0.5 else 0)
        short_term_state.values["frames"] = count
        supported = count >= 3
        return {
            "goal_status": "supported" if supported else "not_supported",
            "progress_status": "opening",
            "deviation_events": (),
            "evidence_refs": (),
            "request": "declare_done" if supported else "continue",
        }


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class Rig:
    """A gated adapter on the fake native environment, with everything a test looks at."""

    def __init__(
        self,
        tmp_path,
        *,
        budget: int = 60,
        settle: int = 2,
        wall_clock_s: float | None = None,
        max_recoveries: int = 1,
        monitors=(),
        mode: str | None = None,
        env_options: dict | None = None,
        native_horizon: int | None = None,
        sink=None,
        recorder=None,
        **adapter_options,
    ) -> None:
        from friday_agent.adapters.fake import FakeNativeEnv, FakeTaskRegistry, MemoryHostSink
        from friday_agent.adapters.libero_gated import GatedLiberoAdapter
        from friday_agent.lifecycle import LifecycleLimits
        from friday_agent.recording import MemoryPublicRecorder

        self.envs: list = []
        self.factory_calls: list[dict] = []
        self.sink = sink if sink is not None else MemoryHostSink()
        self.recorder = recorder if recorder is not None else MemoryPublicRecorder()
        self.clock = FakeClock()
        self.bddl_path = tmp_path / "hidden_task_definition.bddl"
        self.registry = FakeTaskRegistry(self.bddl_path)
        self.task_ref = self.registry.metadata.task_ref

        def factory(**kwargs):
            self.factory_calls.append(dict(kwargs))
            horizon = kwargs["horizon"] if native_horizon is None else native_horizon
            env = FakeNativeEnv(horizon=horizon, **(env_options or {}))
            self.envs.append(env)
            return env

        self.adapter = GatedLiberoAdapter(
            registry=self.registry,
            env_factory=factory,
            sink=self.sink,
            limits=LifecycleLimits(
                step_budget=budget,
                native_horizon=budget,
                settle_steps=settle,
                wall_clock_s=wall_clock_s,
                max_recoveries=max_recoveries,
            ),
            recorder=self.recorder,
            monitors=monitors,
            mode=mode if mode is not None else ("monitored" if monitors else "collection_only"),
            lifecycle_clock=self.clock,
            **adapter_options,
        )

    @property
    def env(self):
        return self.envs[-1]

    def reset(self, seed: int = 1):
        return self.adapter.reset(self.task_ref, seed)

    def api(self, **options):
        """The public API of the episode that is open on the adapter."""
        from friday_agent.api import api_class

        return api_class(self.adapter)(self.adapter, **options)  # as the run entry builds it (framework 0.36.0)


def joint_action(adapter, *, delta: float = 0.0, gripper: float | None = None):
    """One control-period command: the measured joints plus ``delta`` on the first joint."""
    from cap_harness.contracts import ArmCommand, RobotAction

    target = np.array(adapter.get_robot_state().joint_positions["primary"], dtype=np.float64)
    target[0] += delta
    return RobotAction(
        arms={
            "primary": ArmCommand(
                mode="joint_position", target=target, gripper_position=gripper, embodiment="libero"
            )
        }
    )


def trajectory(adapter, *, steps: int = 4, delta: float = 0.005):
    """A joint trajectory from the measured state: ``delta`` rad per control step on the first joint.

    The default is the pace of a path that is sent (framework 0.34.0): a waypoint is then a control step. It was
    0.0125 rad, the most the stand-in arm turns in a step, while a trajectory was sent a waypoint a step.
    """
    from cap_harness.contracts import Trajectory

    state = adapter.get_robot_state()
    start = np.array(state.joint_positions["primary"], dtype=np.float64)
    first_joint = np.eye(len(start))[0]
    return Trajectory(
        joint_positions=np.stack([start + first_joint * delta * (k + 1) for k in range(steps)]),
        dt_s=adapter.control_period_s,
        joint_names=tuple(state.joint_names["primary"]),
        planner="test",
        collision_aware=False,
        expected_start=state,
        embodiment="libero",
    )


def says(request: str = "continue", goal: str = "not_supported", **extra) -> dict:
    """One monitor output."""
    return {
        "goal_status": goal,
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": request,
        **extra,
    }


DONE = says("declare_done", goal="supported")


class Scripted:
    """Test monitor: answers its k-th call with the k-th scripted output; the last one repeats."""

    def __init__(self, *outputs) -> None:
        self.outputs = outputs
        self.calls: list[dict] = []

    def __call__(self, public_observation, action_intent, public_receipt, short_term_state):
        self.calls.append(
            {"observation": public_observation, "intent": action_intent, "receipt": public_receipt}
        )
        output = self.outputs[min(len(self.calls), len(self.outputs)) - 1]
        if isinstance(output, Exception):
            raise output
        return output


def fingerprint(value):
    """Everything readable in ``value`` as nested tuples, so that two runs compare exactly."""
    if isinstance(value, np.ndarray):
        return ("array", value.dtype.str, value.shape, value.tobytes())
    if isinstance(value, np.generic):
        return ("scalar", value.item())
    if isinstance(value, enum.Enum):
        return ("enum", type(value).__name__, value.value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = tuple((f.name, fingerprint(getattr(value, f.name))) for f in dataclasses.fields(value))
        return (type(value).__name__, fields)
    if isinstance(value, Mapping):
        return ("mapping", tuple(sorted((str(key), fingerprint(item)) for key, item in value.items())))
    if isinstance(value, (list, tuple)):
        return ("sequence", tuple(fingerprint(item) for item in value))
    if isinstance(value, (set, frozenset)):
        return ("set", tuple(sorted(str(item) for item in value)))
    return value


def break_record(receiver, method: str, when=lambda row: True) -> None:
    """Make one receiving method of a host sink or a public recorder fail like a full disk."""
    original = getattr(receiver, method)

    def failing(row):
        if when(row):
            raise OSError(RECORD_TEXT)
        return original(row)

    setattr(receiver, method, failing)


def tells_nothing_of_the_record(*values) -> bool:
    """True when none of the values, printed in full, carries a word of ``RECORD_TEXT``."""
    text = repr(values)
    return not any(word in text for word in RECORD_WORDS)


def spec_for(conditions: dict, **overrides) -> MonitorSpec:
    """A valid declaration with these conditions; every number in them has the actor as its source."""
    sources = dict(valid_spec().parameter_sources)
    for key, value in conditions.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            sources[f"window_and_conditions.{key}"] = ACTOR
    return valid_spec(window_and_conditions=conditions, parameter_sources=sources, **overrides)


PROGRAM_SECONDS = 60.0


def run_program(rig: Rig, program: str, **options):
    """Run one program for one episode on the rig, through the run entry (workers in the sandbox)."""
    from friday_agent.broker import ProcessLimits
    from friday_agent.run import run_episode

    options.setdefault("process_limits", ProcessLimits(program_s=PROGRAM_SECONDS, monitor_callback_s=30.0))
    return run_episode(adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=program, **options)


def events_named(rig: Rig, name: str) -> list[dict]:
    """The events of that name in the public record, oldest first."""
    return [row for row in rig.recorder.events if row["event"] == name]


def untouched(rig: Rig) -> bool:
    """True when nothing was built, reset or recorded on the rig."""
    sink = rig.sink
    return (
        rig.envs == []
        and rig.factory_calls == []
        and rig.recorder.rows == []
        and (sink.resets, sink.steps, sink.faults, sink.outputs, sink.final) == ([], [], [], [], None)
    )


def w0_batch(**changes) -> dict:
    """The batch of the first W0 development run, with the runbook's design defaults.

    The two hashes are placeholders of the right form: nothing was audited or frozen for them.
    """
    batch = {
        "task": {"benchmark": "libero-pro", "suite": "libero_goal_swap", "task_id": 0},
        "difficulty": {"label": "nominal", "parameters": {}},
        "snapshot": {"id": "S0", "bundle_hash": "0" * 64},
        "init_mode": "seeded",
        "init_identity": {1: "a" * 64},
        "init_states": [1],
        "repeats": 3,
        "episode_limits": {"step_budget": 2000, "wall_clock_s": 1800, "max_recoveries": 1},
        "batch_limits": {"episodes": 3, "control_steps": 6000, "wall_clock_s": 28800},
        "no_progress_stop": 2,
        "mode": "learning",
        "reset_allowed": True,
        "agent_model": "claude-opus-5-5",
    }
    batch.update(changes)
    return batch


class permissive_umask:
    """Run a block with umask 022, so that a file is private only when the code made it so."""

    def __enter__(self):
        import os

        self._previous = os.umask(0o022)
        return self

    def __exit__(self, *exc):
        import os

        os.umask(self._previous)


# ------------------------------------------------------------- workers that misbehave
WORKER_PRELUDE = """
import os, sys, time
sys.path.insert(0, "/site")
from friday_isolation import wire
from cap_harness.runtime import CallTrace, ProgramExecutionResult
out = os.fdopen(1, "wb", buffering=0)
inp = os.fdopen(0, "rb", buffering=0)

def send(message):
    out.write(wire.frame(message))

def receive():
    return wire.unpack(wire.read_frame(inp))

def ready(mode=None):
    send({"op": "ready", "mode": mode or sys.argv[1], "limits": {}, "pid": os.getpid(), "root": []})
"""


def scripted_sandbox(*, program: str | None = None, monitors: str | None = None):
    """The real sandbox, with a worker of our own writing in place of Friday's.

    ``program`` and ``monitors`` are the bodies of the scripts that run, inside the same
    sandbox, in place of the program worker and the monitor worker; a mode without a script
    runs Friday's worker. This is how a test plays a worker that was taken over.
    """
    import dataclasses

    from friday_agent.sandbox import Sandbox, verified_sandbox

    scripts = {"program": program, "monitors": monitors}

    @dataclasses.dataclass(frozen=True)
    class Scripted(Sandbox):
        def worker_argv(self, mode: str, **limits) -> list[str]:
            if scripts[mode] is None:
                return super().worker_argv(mode, **limits)
            return self.argv(WORKER_PRELUDE + scripts[mode], mode)

    real = verified_sandbox()
    return Scripted(
        bwrap=real.bwrap, python_home=real.python_home, python_relative=real.python_relative, binds=real.binds
    )
