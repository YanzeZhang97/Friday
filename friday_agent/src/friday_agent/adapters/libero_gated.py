"""LIBERO adapter behind the gate.

``GatedLiberoAdapter`` is ASPIRE v1's ``LiberoAdapter`` with four changes:

* it never holds the native environment. Its environment factory is wrapped,
  so that the adapter is handed a
  :class:`~friday_agent.adapters.libero_runtime.GatedNativeEnv`; the reward,
  the success predicate, the ``done`` flag derived from it, the info mapping
  and the object states go to the host sink and nowhere else;
* every native step -- settle, action, hold -- is authorised and charged by
  the :class:`~friday_agent.lifecycle.EpisodeLifecycle` of the episode;
* in ``monitored`` mode the declared monitors judge every sent step, and their
  requests cancel the action in flight, ask for a recovery, declare the task
  done (after a bounded hold and a second look) or stop the episode as unknown.
  A request is told -- to the public record and to the program whose action it
  met -- with the judgement behind it: the step, the two statuses and a
  bounded copy of the deviation events the monitor raised;
* a record that cannot be written -- by the host sink or by the public
  recorder -- ends the episode. The program is told the kind of the record and
  the type of the exception; the text of the exception stays in
  ``host_failures``.

Upstream's action loops (trajectory, joint servo, gripper, go home) are not
copied: they call ``self.step`` once per control period, and a step that the
lifecycle refuses comes back as a failed result that ends the loop. This
changes when upstream's loops stop -- never on the simulator's success -- so
numbers obtained here are not a reproduction of the upstream interface.
"""

from __future__ import annotations

import copy
import json
import time
import traceback
from collections.abc import Callable, Iterable, Mapping
from types import MappingProxyType
from typing import Any

import numpy as np
from cap_harness import contracts as upstream_contracts
from cap_harness.contracts import ArmCommand, Observation, RobotAction, StepResult, TaskContext
from cap_harness.libero.adapter import CAMERA_NAMES, PRIMARY_ARM, LiberoAdapter, _load_offscreen_render_env

from friday_agent import FRAMEWORK_VERSION
from friday_agent.adapters.libero_runtime import (
    GatedNativeEnv,
    HostFault,
    HostSink,
    NativeFault,
    native_call,
    tell,
)
from friday_agent.lifecycle import EpisodeLifecycle, LifecycleLimits, StepRefused, TerminationReason
from friday_agent.monitor_source import MonitorSource
from friday_agent.monitoring import MonitorFunction, MonitorRunner, MonitorSpec, MonitorUpdate
from friday_agent.public_feedback import (
    JOINT_VELOCITY_KEY,
    fault_step_result,
    monitor_inputs,
    public_step_result,
    refused_step_result,
)
from friday_agent.recording import MemoryPublicRecorder, PublicRecorder

MODES = ("collection_only", "monitored")
# Decided for Friday (framework register, entry "episode identity"): a program that can
# read which seed or which saved state it runs on can answer per episode instead of from
# what it perceives. Both stay with the host.
WITHHELD_METADATA = ("seed", "init_state_index")
_FIXED_BY_LIMITS = ("horizon", "post_settle_steps", "run_observer")
# When several monitors ask for different things on the same step, the most cautious
# request is the one acted on. ``declare_done`` comes last: it never overrides a doubt.
_REQUEST_ORDER = ("stop_unknown", "recover", "cancel", "observe", "declare_done")
_SET_BY_THE_RECORD = ("record", "event", "step_index", "time_s")
# Requests the host makes while it serves a tool call of the program: told with the index of that call.
_STAMPED_WITH_THE_CALL = ("provider_call", "feature")
# What a request of a monitor tells of the deviation events behind it: so many of them, and one as it is
# only while its JSON text has at most so many characters and it is nested at most so many levels deep.
REQUEST_EVENTS = 8
REQUEST_EVENT_TEXT = 600
REQUEST_EVENT_DEPTH = 8


def _nested_beyond(value: Any, levels: int) -> bool:
    """Whether the mappings and lists of plain data are nested more than ``levels`` deep."""
    if not isinstance(value, dict | list):
        return False
    items = value.values() if isinstance(value, dict) else value
    return levels == 0 or any(_nested_beyond(item, levels - 1) for item in items)


def _withheld(value: Any, found: set[str]) -> None:
    """The keys of the mappings in ``value`` that upstream keeps out of what a program is given, added to ``found``."""
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and upstream_contracts._is_sensitive_diagnostic_key(key):
                found.add(key)
            else:
                _withheld(item, found)
    elif isinstance(value, list | tuple):
        for item in value:
            _withheld(item, found)


def _grounds(update: MonitorUpdate) -> dict[str, object]:
    """The judgement behind a request of a monitor, as it is told with the request.

    It is what the monitor said it saw: the step it judged, its two statuses
    and a plain copy of its deviation events. The copy is bounded: the first
    :data:`REQUEST_EVENTS` events, and an event whose JSON text is longer than
    :data:`REQUEST_EVENT_TEXT` characters, or that is nested more than
    :data:`REQUEST_EVENT_DEPTH` levels deep, as that text cut to that length.
    The judgement itself is in the record in full, as every judgement is.

    Upstream's public view of a result drops, from every mapping a program is
    given, the entries whose key it takes for something of the simulator. An
    event of a monitor is made from public inputs only, but its keys are its
    writer's, and one can read so. When an entry of an event will not reach
    the program for that reason, its key is told under
    ``entries_not_passed_to_a_program``: a reason that was withheld is then
    not taken for a reason that was not given. The entry is absent when
    nothing is withheld.
    """
    events: list[object] = []
    for event in update.to_mapping()["deviation_events"][:REQUEST_EVENTS]:
        text = json.dumps(event, sort_keys=True, ensure_ascii=False)
        as_it_is = len(text) <= REQUEST_EVENT_TEXT and not _nested_beyond(event, REQUEST_EVENT_DEPTH)
        events.append(event if as_it_is else text[:REQUEST_EVENT_TEXT])
    told: dict[str, object] = {
        "judged_at_step": update.step_index,
        "goal_status": update.goal_status,
        "progress_status": update.progress_status,
        "deviation_events": events,
    }
    withheld: set[str] = set()
    _withheld([event for event in events if not isinstance(event, str)], withheld)
    if withheld:
        told["entries_not_passed_to_a_program"] = sorted(withheld)
    return told


def _native_horizon(inner: Any) -> Any:
    horizon = getattr(inner, "horizon", None)
    if horizon is None and getattr(inner, "env", None) is not None:
        horizon = getattr(inner.env, "horizon", None)
    return horizon


class GatedLiberoAdapter(LiberoAdapter):
    """``LiberoAdapter`` whose native environment is reachable through the gate only."""

    # Upstream's adapter-level ``set_grippers`` builds its command with the default
    # embodiment ("robosuite") and is then refused by the adapter's own embodiment check.
    # Without it ``CapApi.set_grippers`` falls back to one ``step`` with the right
    # embodiment (framework register, entry "set_grippers").
    set_grippers = None  # type: ignore[assignment]

    def __init__(
        self,
        *,
        registry: Any,
        env_factory: Callable[..., Any] | Any | None = None,
        sink: HostSink,
        limits: LifecycleLimits,
        recorder: PublicRecorder | None = None,
        monitors: Iterable[tuple[MonitorSpec, MonitorFunction]] = (),
        mode: str = "collection_only",
        lifecycle_clock: Callable[[], float] = time.monotonic,
        monitor_clock: Callable[[], float] = time.perf_counter,
        perturbation: Any = None,
        **adapter_options: Any,
    ) -> None:
        # A registered perturbation of the episode, or None (:mod:`friday_agent.perturbation`). Host-only.
        self._perturbation = perturbation
        for name in _FIXED_BY_LIMITS:
            if name in adapter_options:
                raise TypeError(f"{name} is fixed by the gated adapter and its limits, not by the caller")
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        monitors = tuple(monitors)
        if mode == "collection_only" and monitors:
            raise ValueError("collection_only runs no monitor: declare none, or use mode 'monitored'")
        if mode == "monitored" and not monitors:
            raise ValueError("monitored needs at least one declared monitor")
        names = [spec.name for spec, _ in monitors]
        if len(set(names)) != len(names):
            raise ValueError("a monitor name is declared more than once")
        self.mode = mode
        self._limits = limits
        self._sink = sink
        self._recorder: PublicRecorder = recorder if recorder is not None else MemoryPublicRecorder()
        self._monitors = monitors
        self._lifecycle_clock = lifecycle_clock
        self._monitor_clock = monitor_clock
        self._lifecycle: EpisodeLifecycle | None = None
        # Records that could not be written, by the gate or by this adapter. Host-only.
        self._host_failures: list[dict[str, Any]] = []
        self._runners: tuple[MonitorRunner, ...] = ()
        self._monitor_host: Any = None
        self._feature_host: Any = None
        self._call_index: int | None = None
        self._spec_hashes: dict[str, str] = {}
        self._commanded_gripper: float | None = None
        self._latest_observation: Observation | None = None
        self._monitor_requests: list[Mapping[str, object]] = []
        self._public_context: TaskContext | None = None
        self._public_context_source: TaskContext | None = None
        super().__init__(
            registry=registry,
            env_factory=self._gated_factory(env_factory),
            horizon=limits.native_horizon,
            post_settle_steps=limits.settle_steps,
            run_observer=None,
            **adapter_options,
        )

    # ------------------------------------------------------------ environment
    def _gated_factory(self, inner_factory: Callable[..., Any] | Any | None) -> Callable[..., GatedNativeEnv]:
        def factory(**kwargs: Any) -> GatedNativeEnv:
            created: list[Any] = []

            def create() -> Any:
                source = inner_factory if inner_factory is not None else _load_offscreen_render_env()
                created.append(source(**kwargs) if callable(source) else source)
                return created[0]

            unrecorded: HostFault | None = None
            try:
                # Loading and building a simulator prints; what it prints goes to the host sink.
                inner = native_call(
                    "create", create, sink=self._sink, failures=self._host_failures, lifecycle=self._lifecycle
                )
            except HostFault as fault:
                unrecorded = fault
            if unrecorded is not None:
                if created:
                    self._give_up(created[0])
                raise unrecorded
            if inner is None:
                raise RuntimeError("env_factory returned None")
            found = _native_horizon(inner)
            declared = self._limits.native_horizon
            if isinstance(found, bool) or not isinstance(found, int | np.integer) or int(found) != declared:
                self._give_up(inner)
                raise RuntimeError(
                    f"the native horizon is {found!r} and the declared one is {declared}: refusing to run"
                )
            return GatedNativeEnv(
                inner,
                camera_names=CAMERA_NAMES,
                sink=self._sink,
                lifecycle=lambda: self._lifecycle,
                failures=self._host_failures,
                perturbation=self._perturbation,
            )

        return factory

    def _give_up(self, inner: Any) -> None:
        """Close an environment that will not be used; the caller raises why it is given up.

        What the close prints, and what it raises, go to the host sink.
        """
        close = getattr(inner, "close", None)
        if not callable(close):
            return
        failure: tuple[str, str, str] | None = None
        try:
            native_call(
                "close", close, sink=self._sink, failures=self._host_failures, lifecycle=self._lifecycle
            )
        except HostFault:
            return  # kept in the list of failed records
        except Exception as exc:  # noqa: BLE001 - told to the host, below
            failure = (type(exc).__name__, str(exc), traceback.format_exc())
        if failure is None:
            return
        try:
            self.tell_host(
                "on_fault",
                {
                    "kind": "native_close_failed",
                    "exception_type": failure[0],
                    "message": failure[1],
                    "native_traceback": failure[2],
                },
            )
        except HostFault:
            pass  # kept in the list of failed records

    # ----------------------------------------------------------------- records
    @property
    def perturbation_told(self) -> dict[str, Any] | None:
        """What the registered perturbation of the episode did, for the host's summary; None without one."""
        if self._perturbation is None:
            return None
        return {"applied": self._perturbation.applied, "error": self._perturbation.error}

    @property
    def host_failures(self) -> tuple[dict[str, Any], ...]:
        """Records that could not be written since the adapter was built, oldest first. Host-only.

        Each entry keeps the row and the exception of its receiver. An episode
        with an entry of its own cannot be accounted for.
        """
        return tuple(self._host_failures)

    def tell_host(self, method: str, row: Mapping[str, Any]) -> None:
        """Write one row to the host sink; a row that cannot be written ends the open episode."""
        tell(
            self._sink,
            method,
            row,
            kind="host_record_failed",
            failures=self._host_failures,
            lifecycle=self._lifecycle,
        )

    def tell_public(self, method: str, row: Mapping[str, Any]) -> None:
        """Write one row to the public record; a row that cannot be written ends the open episode."""
        tell(
            self._recorder,
            method,
            row,
            kind="public_record_failed",
            failures=self._host_failures,
            lifecycle=self._lifecycle,
        )

    def record_event(self, event: str, fields: Mapping[str, Any] | None = None) -> None:
        """Write one event of the open episode to the public record.

        The record stamps it with the step index and the public time; a caller
        cannot set the name or the stamp through ``fields``.
        """
        self._require_lifecycle()
        given = dict(fields or {})
        for name in _SET_BY_THE_RECORD:
            if name in given:
                raise ValueError(f"{name} is set by the record, not by the caller of record_event")
        if event in _STAMPED_WITH_THE_CALL:
            given.setdefault("call_index", self._call_index)
        self.tell_public(
            "on_event",
            {"event": event, **given, "step_index": self._elapsed_steps, "time_s": self.current_time_s},
        )

    # ----------------------------------------------------- refused upstream API
    @property
    def native_env(self) -> Any:
        raise PermissionError("the native environment is not reachable through the gated adapter")

    def native_step(self, action: RobotAction) -> StepResult:
        raise PermissionError("native_step returns the reward and the success flag: use step")

    def compute_reward(self) -> float | None:
        raise PermissionError("the reward stays with the host sink")

    def check_success(self) -> bool:
        raise PermissionError("the success predicate is evaluated for the host sink only")

    # ------------------------------------------------------------------ public
    @property
    def lifecycle(self) -> EpisodeLifecycle:
        return self._require_lifecycle()

    def _require_lifecycle(self) -> EpisodeLifecycle:
        if self._lifecycle is None:
            raise RuntimeError("no episode is open: reset the gated adapter first")
        return self._lifecycle

    @property
    def limits(self) -> LifecycleLimits:
        """The limits every episode of this adapter is opened with."""
        return self._limits

    @property
    def monitors(self) -> tuple[tuple[MonitorSpec, MonitorFunction], ...]:
        """The declared monitors, in the order they were declared in."""
        return self._monitors

    @property
    def latest_observation(self) -> Observation | None:
        """The observation after the newest sent step of the open episode, hold steps included."""
        return self._latest_observation

    @property
    def monitor_requests(self) -> tuple[Mapping[str, object], ...]:
        """What the monitors asked for in the open episode, on what grounds and to what effect, oldest first."""
        return tuple(self._monitor_requests)

    def get_task_context(self) -> TaskContext:
        context = super().get_task_context()
        if self._public_context_source is not context:
            self._public_context = TaskContext(
                suite=context.suite,
                task_id=context.task_id,
                task_name=context.task_name,
                language=context.language,
                family=context.family,
                metadata={key: value for key, value in context.metadata.items() if key not in WITHHELD_METADATA},
            )
            self._public_context_source = context
        assert self._public_context is not None
        return self._public_context

    def get_task_metadata(self) -> Mapping[str, object]:
        upstream = super().get_task_metadata()
        return MappingProxyType({key: value for key, value in upstream.items() if key not in WITHHELD_METADATA})

    # ---------------------------------------------------------------- monitors
    def bind_monitor_host(self, host: Any) -> None:
        """Say where monitors that are declared by their source are loaded and called.

        ``host.load(name, source, window_steps)`` returns the function to call.
        The run entry binds the monitor worker of the run before the reset and
        unbinds it (``None``) when the run is over.
        """
        self._monitor_host = host

    def bind_feature_host(self, host: Any) -> None:
        """Say who computes the features the declarations ask the host for (``None``: nobody).

        ``host.compute(spec, observation)`` returns the feature inputs of one
        check. Without a host a declared feature is a missing input and the
        judgement is ``unknown``. The run entry binds one for the episode it
        opened and unbinds it when the run is over.
        """
        self._feature_host = host

    def serving_call(self, index: int | None, name: str | None, by: Iterable[tuple[str, int]] = ()) -> None:
        """The run entry's word on which tool call of the program the host is serving (``None``: none).

        ``by`` are the functions of the program that were on the stack when it
        made the call, outermost first, each with its line in the source. A
        call that came from a function is written to the public record as an
        event ``call_origin`` before the tool is run, so that the record says
        which functions of the program issued each command. A call from the
        top level of the source writes nothing, and nothing is written while
        no episode is open. A row that cannot be written ends the episode,
        like every other row, and is kept in the list of failed records.
        """
        self._call_index = index
        frames = [[function, line] for function, line in by]
        if index is None or not frames or self._lifecycle is None:
            return
        try:
            self.record_event("call_origin", {"call_index": index, "tool": name, "by": frames})
        except HostFault:
            pass  # kept in the list of failed records

    @property
    def call_index(self) -> int | None:
        return self._call_index

    def _monitor_of_this_episode(self, spec: MonitorSpec, function: Any) -> MonitorFunction:
        if isinstance(function, MonitorSource):
            # Loaded in the monitor worker: its module-level code never runs in this process.
            if self._monitor_host is None:
                raise RuntimeError(
                    f"monitor {spec.name} is declared by its source and runs only under the run entry"
                )
            return self._monitor_host.load(spec.name, function.source, spec.progress_window_steps)
        # A function of this process (tests, trusted code). When it was loaded from source it is
        # loaded again, so that nothing it keeps outlives an episode.
        return function.fresh() if callable(getattr(function, "fresh", None)) else function

    # ------------------------------------------------------------------- reset
    def reset(self, task_ref: Any, seed: int) -> Observation:
        """Open a new episode: new lifecycle, new monitor state, settle steps charged."""
        self._lifecycle = None
        # A monitor loaded from source is loaded again, so that nothing it keeps outlives an episode.
        self._runners = tuple(
            MonitorRunner(spec, self._monitor_of_this_episode(spec, function), clock=self._monitor_clock)
            for spec, function in self._monitors
        )
        lifecycle = EpisodeLifecycle(self._limits, clock=self._lifecycle_clock)
        lifecycle.start_episode()
        self._lifecycle = lifecycle
        self._spec_hashes = {spec.name: spec.content_hash() for spec, _ in self._monitors}
        self._commanded_gripper = None
        self._latest_observation = None
        self._monitor_requests = []
        self._call_index = None
        if self._feature_host is not None:
            self._feature_host.start_episode()
        try:
            observation = super().reset(task_ref, seed)
            metadata = self.task_metadata
            self.tell_host(
                "on_reset",
                {
                    "source": "episode",
                    "task_ref": metadata.task_ref,
                    "seed": self.seed,
                    "init_mode": self.init_mode,
                    "init_state_index": self.selected_init_state_index,
                    "bddl_path": str(metadata.bddl_path),
                    # After the settle steps: what the program starts from.
                    **self._require_env().host_initial_state(),
                },
            )
            self.tell_public(
                "on_reset",
                {
                    "task": {
                        "suite": metadata.suite_name,
                        "task_id": metadata.task_id,
                        "task_name": metadata.task_name,
                        "family": metadata.family,
                        "language": metadata.language,
                    },
                    "mode": self.mode,
                    "limits": {
                        "step_budget": self._limits.step_budget,
                        "settle_steps": self._limits.settle_steps,
                        "wall_clock_s": self._limits.wall_clock_s,
                        "max_recoveries": self._limits.max_recoveries,
                    },
                    "monitors": [
                        {"name": name, "spec_hash": digest} for name, digest in self._spec_hashes.items()
                    ],
                    "framework_version": FRAMEWORK_VERSION,
                    "steps_charged_at_reset": lifecycle.charged_steps,
                    "time_s": observation.timestamp_s,
                    "observation": observation,
                },
            )
        except BaseException:
            # No episode is open after a failed reset, or after one whose records could not
            # be written: nothing can be stepped.
            self._lifecycle = None
            raise
        self._latest_observation = observation
        return observation

    # -------------------------------------------------------------------- step
    def step(self, action: RobotAction) -> StepResult:
        """Send one control period through the gate and let the monitors judge it."""
        self._require_lifecycle()
        if action.embodiment != self.embodiment:
            raise ValueError(f"action embodiment {action.embodiment!r} does not match {self.embodiment!r}")
        try:
            return self._step(action)
        except HostFault as fault:
            kind, exception_type = fault.kind, fault.exception_type
        # A record of this step could not be written and the lifecycle has ended the episode.
        # The program gets the kind of the record and the type of the exception, as the
        # public record does if it can still be written.
        try:
            self._event("host_fault", kind, exception_type)
        except HostFault:
            pass  # kept in the list of failed records
        return fault_step_result(kind, exception_type=exception_type)

    def _step(self, action: RobotAction) -> StepResult:
        result = self._send(action, phase="action")
        if not result.ok or not self._runners:
            return result
        asked = self._judge(action)
        if asked is None:
            return result
        outcome = self._apply(*asked)
        latest = self._latest_observation
        assert latest is not None
        # After a hold the newest observation is the one of the last hold step.
        return public_step_result(
            latest,
            control_period_s=self.control_period_s,
            step_index=self._elapsed_steps,
            monitor_request=outcome,
        )

    def _send(self, action: RobotAction, *, phase: str) -> StepResult:
        lifecycle = self._require_lifecycle()
        refusal = lifecycle.refusal()
        if refusal is not None:
            return refused_step_result(refusal)
        env = self._require_env()
        if self._action_bounds is None:  # pragma: no cover - established by reset
            raise RuntimeError("LIBERO action bounds are unavailable")
        native_action = self._codec.encode(action, self.get_robot_state(), action_spec=self._action_bounds)
        try:
            native_result = env.step(native_action)
        except StepRefused as refused:
            return refused_step_result(refused.refusal)
        except NativeFault as fault:
            self._event("native_fault", fault.kind, fault.exception_type)
            return fault_step_result(fault.kind, exception_type=fault.exception_type)

        # A returned native step advanced one control period, whatever follows.
        self._elapsed_steps += 1
        observation: Observation | None = None
        failure: tuple[str, str, str] | None = None
        try:
            (
                self._raw_observation,
                self._last_reward,
                self._last_terminated,
                self._last_truncated,
                self._last_native_info,
            ) = self._unpack_native_result(native_result)
            observation = self.get_observation()
        except Exception as exc:  # noqa: BLE001 - an unusable observation ends the episode
            failure = (type(exc).__name__, str(exc), traceback.format_exc())
        if failure is not None or observation is None:
            kind = "observation_normalisation_failed"
            exception_type = failure[0] if failure is not None else "MissingObservation"
            self.tell_host(
                "on_fault",
                {
                    "kind": kind,
                    "exception_type": exception_type,
                    "step": lifecycle.charged_steps,
                    "message": failure[1] if failure is not None else "",
                    "native_traceback": failure[2] if failure is not None else "",
                },
            )
            lifecycle.native_fault(exception_type)
            self._event("native_fault", kind, exception_type)
            return fault_step_result(kind, exception_type=exception_type)

        self._latest_observation = observation
        command = action.arms[PRIMARY_ARM]
        if command.gripper_position is not None:
            self._commanded_gripper = float(command.gripper_position)
        scope = lifecycle.current_action()
        self.tell_public(
            "on_step",
            {
                "step_index": self._elapsed_steps,
                "time_s": observation.timestamp_s,
                "phase": phase,
                "action": None if scope is None else scope.name,
                "call_index": self._call_index,
                "command": {
                    "joint_target": tuple(float(value) for value in command.target),
                    "gripper_position": (
                        None if command.gripper_position is None else float(command.gripper_position)
                    ),
                },
                "velocity_measured": JOINT_VELOCITY_KEY in self._raw_observation,
                "observation": observation,
            },
        )
        return public_step_result(
            observation, control_period_s=self.control_period_s, step_index=self._elapsed_steps
        )

    def _event(self, event: str, kind: str, exception_type: str) -> None:
        """Write a fault to the public record: its kind and the type of the exception."""
        self.record_event(event, {"fault": kind, "exception_type": exception_type})

    # ---------------------------------------------------------------- monitors
    def _ask(self, runner: MonitorRunner, action: RobotAction, *, force: bool = False) -> MonitorUpdate | None:
        """Give one monitor the public inputs of the newest step and record its judgement."""
        lifecycle = self._require_lifecycle()
        observation = self._latest_observation
        assert observation is not None
        scope = lifecycle.current_action()
        inputs = monitor_inputs(
            observation,
            velocity_measured=JOINT_VELOCITY_KEY in self._raw_observation,
            commanded_gripper=self._commanded_gripper,
        )
        if self._feature_host is not None and runner.due(self._elapsed_steps, force):
            # Computed by the host on the frame of this check; the simulation waits meanwhile.
            inputs.update(self._feature_host.compute(runner.spec, observation))
        update = runner.update(
            inputs=inputs,
            action_intent={
                "action": None if scope is None else scope.name,
                "joint_target": tuple(float(value) for value in action.arms[PRIMARY_ARM].target),
                "gripper_target": self._commanded_gripper,
            },
            receipt={
                "ok": True,
                "step_index": self._elapsed_steps,
                "time_s": observation.timestamp_s,
                "steps_remaining": lifecycle.steps_remaining,
            },
            decision_time=observation.timestamp_s,
            step_index=self._elapsed_steps,
            force=force,
        )
        if update is not None:
            name = runner.spec.name
            self.tell_public(
                "on_monitor",
                {
                    "monitor": name,
                    "spec_hash": self._spec_hashes[name],
                    "forced": force,
                    "call_index": self._call_index,
                    **update.to_mapping(),
                },
            )
        return update

    def _judge(self, action: RobotAction) -> tuple[MonitorRunner, MonitorUpdate, RobotAction] | None:
        """Ask every monitor about the step that was just sent; return the request to act on."""
        chosen: tuple[int, MonitorRunner, MonitorUpdate] | None = None
        for runner in self._runners:
            update = self._ask(runner, action)
            if update is None or update.request == "continue":
                continue
            rank = _REQUEST_ORDER.index(update.request)
            if chosen is None or rank < chosen[0]:
                chosen = (rank, runner, update)
        return None if chosen is None else (chosen[1], chosen[2], action)

    def _apply(self, runner: MonitorRunner, update: MonitorUpdate, action: RobotAction) -> dict[str, object]:
        """Turn one monitor request into what the lifecycle does next."""
        lifecycle = self._require_lifecycle()
        name = runner.spec.name
        request = update.request
        outcome: dict[str, object] = {"request": request, "monitor": name, **_grounds(update)}
        if request in ("cancel", "observe"):
            lifecycle.cancel_action(f"{request}:{name}")
        elif request == "recover":
            assert update.recovery is not None
            entry = runner.spec.recovery_map[update.recovery]
            granted = lifecycle.request_recovery(entry)
            outcome.update(recovery=entry, granted=granted)
            if granted:
                # The program in flight learns the entry from the reason of the cancellation
                # and starts the recovery as a new action, which passes the gate again.
                lifecycle.cancel_action(f"recover:{entry}")
        elif request == "stop_unknown":
            lifecycle.cancel_action(f"stop_unknown:{name}")
            lifecycle.terminate_episode(TerminationReason.STOP_UNKNOWN)
        elif request == "declare_done":
            lifecycle.cancel_action(f"declare_done:{name}")
            outcome.update(self._hold_and_look_again(runner))
        else:  # pragma: no cover - the runner only lets the declared requests through
            raise RuntimeError(f"unhandled monitor request: {request!r}")
        # The record, the list of the episode and the result of the step each hold a copy of their own.
        self.record_event("monitor_request", copy.deepcopy(outcome))
        self._monitor_requests.append(MappingProxyType(copy.deepcopy(outcome)))
        return outcome

    def _hold_and_look_again(self, runner: MonitorRunner) -> dict[str, object]:
        """Hold the arm for the declared number of steps, then ask the declaring monitor once more.

        The declaration stands only if every hold step was sent and the monitor,
        on the observation after the hold, again reports ``supported`` and asks
        for ``declare_done``. The monitors are not run during the hold.
        """
        lifecycle = self._require_lifecycle()
        steps = runner.spec.check_schedule["confirm_hold_steps"]
        hold = RobotAction(
            arms={
                PRIMARY_ARM: ArmCommand(
                    mode="joint_position",
                    target=np.array(self.get_robot_state().joint_positions[PRIMARY_ARM], dtype=np.float64),
                    gripper_position=self._commanded_gripper,
                    embodiment=self.embodiment,
                )
            }
        )
        sent = 0
        with lifecycle.action("hold"):
            for _ in range(steps):
                if not self._send(hold, phase="hold").ok:
                    break
                sent += 1
            if sent < steps:
                return {"outcome": "interrupted", "hold_steps_sent": sent}
            second = self._ask(runner, hold, force=True)
        confirmed = second is not None and second.goal_status == "supported" and second.request == "declare_done"
        if confirmed:
            lifecycle.terminate_episode(TerminationReason.DECLARED_DONE, declaration="done")
        return {"outcome": "confirmed" if confirmed else "withdrawn", "hold_steps_sent": sent}

    # ------------------------------------------------------------- host's part
    def terminate_external(self) -> None:
        """End the episode from outside (operator, supervising process)."""
        self._require_lifecycle().terminate_episode(TerminationReason.EXTERNAL)

    def record_final_evaluation(self) -> None:
        """Have the native success predicate evaluated for the host sink; return nothing."""
        self._require_env().record_final_evaluation()
