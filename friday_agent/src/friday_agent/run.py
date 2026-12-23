"""Run entry: one program, one episode, one bundle.

:func:`run_episode` is the way a program is run on a gated adapter:

1. *Before anything is reset* the bundle of the run is named
   (:func:`episode_manifest`): program, declared monitors, public tool list,
   framework, upstream. A run that was asked for another bundle, or that
   requires validated monitors and has one whose validation does not name this
   bundle, is refused (:class:`RunRefused`) with nothing built and no row
   written. Then the worker processes of the run are started in the sandbox
   and the monitor worker loads every monitor source; a sandbox that does not
   hold, a worker that does not start and a monitor that is refused or does
   not load in time refuse the run in the same way.
2. The adapter is reset. A reset that fails opens no episode; the public
   record gets the kind of the fault and the type of the exception, the host
   sink gets the text.
3. The manifest is written to the public record, the public API of the episode
   is built, and the tools that were registered are compared with the tool
   list of the manifest. The program runs only if they are the same and the
   episode is still open.
4. The program is executed by ASPIRE v1's ``ProgramExecutor``, its code unchanged (framework 0.46.0: with the names Friday adds to what a source is given, ``isolation.loading.ADDED_NAMES``), in
   the program worker. The host runs each tool the program calls and answers
   with what a program may be given. What the program returned, what it
   printed and the trace of its tool calls are written to the public record
   *before* the lifecycle is sealed, so that a program row that cannot be
   written shows in how the episode ended. A program that does not end within
   its wall clock is killed and the episode ends by the wall clock.
5. The lifecycle is sealed and the end of the episode is written with the
   lifecycle's events. Nothing public is written after that row.
6. Only then is the native success predicate evaluated, for the host sink.
   Its value is not returned, not in the report and not in the public record.

No part of the bundle is taken from one run into another: a run is one call
with one program text and the monitors the adapter was built with.

The entry does not own the adapter and does not close it. No code of the
bundle runs in this process: the program and the monitors -- their loading
included -- run in worker processes (:mod:`friday_agent.broker`,
:mod:`friday_agent.sandbox`) that hold neither the native environment nor
anything of the host, and every wait for a worker has a deadline that kills
it. A monitor is therefore given as its source (``declare_monitor``); a
monitor that was loaded in this process is refused.

The :class:`EpisodeReport` is the host's. Its ``host_failures`` carry the text
of exceptions; the reasons, the sealed lifecycle and the program's result are
what the public record holds as well.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import traceback
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from cap_harness.runtime import ProgramExecutionResult

from cap_harness.libero.adapter import CAMERA_NAMES

from friday_agent.adapters.libero_gated import GatedLiberoAdapter
from friday_agent.adapters.libero_runtime import HostFault, NativeFault
from friday_agent.api import api_class, public_tool_specs, tool_registry
from friday_agent.broker import (
    MonitorRefused,
    ProcessLimits,
    ProgramOutcome,
    WorkerLost,
    WorkerProtocolError,
    Workers,
    WorkerTimeout,
    host_tools,
    serve_program,
    started_workers,
)
from friday_agent.features import FeatureHost, FeatureLimits, feature_refusals
from friday_agent.isolation.planner import ENTRY_POINT as PLANNER_ENTRY
from friday_agent.isolation.wire import NOT_SENT
from friday_agent.lifecycle import EpisodeLifecycle, TerminationReason
from friday_agent.monitor_source import MonitorSource
from friday_agent.sandbox import IsolationUnavailable, Sandbox, verified_sandbox
from friday_agent.versions import build_manifest, canonical_hash, tool_entries, validation_state

PLANNER_EVENT = "skill_search"  # the event of the public record that carries one row of a planner's trace
SKIPPED_ENDED = "episode_ended_before_the_program"
SKIPPED_TOOLS = "tool_list_changed_after_reset"


class RunRefused(Exception):
    """The run was refused before anything was reset. ``reasons`` say why.

    ``notes`` are for the host: what a worker said of a monitor source it
    refused, or why the sandbox is not available.
    """

    def __init__(self, reasons: tuple[str, ...], manifest: Mapping[str, Any], notes: tuple[str, ...] = ()) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons
        self.manifest = manifest
        self.notes = notes


@dataclasses.dataclass(frozen=True)
class EpisodeReport:
    """What the host keeps of one call of :func:`run_episode`.

    ``started`` is False when the reset failed. ``invalid_reasons`` is empty
    for an episode that can be counted: a program that failed, was rejected or
    was stopped by the lifecycle is still a valid episode. ``program`` is
    upstream's execution result, or None when no program was run. ``sealed``
    is the final record of the lifecycle, or None when no episode was opened.
    ``host_failures`` are the records of this run that could not be written;
    they are host-only. ``process`` says how the worker processes were used
    (how each ended, how much was sent to it and the digest of those bytes);
    it is host-only as well. ``listener_failures`` (framework 0.20.1) are the
    notes of the planner on which the host's own listener raised, each with
    the kind, index and skill of the note and the type and text of what was
    raised: host-only, and they neither end nor void the episode.
    ``shared_calls`` (framework 0.44.0): see :func:`run_episode`.
    """

    started: bool
    invalid_reasons: tuple[str, ...]
    manifest: Mapping[str, Any]
    program: ProgramExecutionResult | None
    sealed: Mapping[str, object] | None
    host_failures: tuple[Mapping[str, Any], ...]
    process: Mapping[str, Any] | None = None
    listener_failures: tuple[Mapping[str, Any], ...] = ()
    # Framework 0.44.0, host-only: the rows of the passive record of the program's calls into the functions of its skill library, in the
    # order they came; None when the run was not asked for one.
    shared_calls: tuple[Mapping[str, Any], ...] | None = None

    @property
    def valid(self) -> bool:
        return self.started and not self.invalid_reasons


def episode_manifest(*, adapter: GatedLiberoAdapter, program_source: str) -> dict[str, Any]:
    """The bundle that :func:`run_episode` would run, named without resetting anything."""
    return build_manifest(
        program_source=program_source,
        monitors=adapter.monitors,
        tool_specs=public_tool_specs(adapter),
    )


def run_episode(
    *,
    adapter: GatedLiberoAdapter,
    task_ref: Any,
    seed: int,
    program_source: str,
    expected_bundle_hash: str | None = None,
    require_validated: bool = False,
    api_options: Mapping[str, Any] | None = None,
    process_limits: ProcessLimits | None = None,
    sandbox: Sandbox | None = None,
    worker_log_dir: Path | None = None,
    before_reset: Callable[[], None] | None = None,
    feature_limits: FeatureLimits | None = None,
    planner: bool = False,
    on_planner_note: Callable[[dict[str, Any]], None] | None = None,
    shared_functions: Sequence[tuple[str, int]] | None = None,
    on_shared_call: Callable[[dict[str, Any]], None] | None = None,
    handed: str | None = None,
) -> EpisodeReport:
    """Run one program for one episode on ``adapter``; see the module documentation.

    ``planner`` says that ``program_source`` was composed from a skill model
    (:mod:`friday_agent.skill_model`): its entry is the planner of the program
    worker, and the rows of the planner's trace are written to the public
    record as events ``skill_search``. ``on_planner_note`` (framework 0.20.0)
    is the host's own listener to those rows, told each after it was written
    (a registered fault of an interface is told by it which skill executes:
    :mod:`friday_agent.interface_fault`); what it raises is the host's and
    does not end the episode, and the record is the same with and without it.

    ``handed`` (framework 1.0.1): what the Host hands the planner at the start
    of this run beside the program, as its JSON text
    (:func:`friday_agent.isolation.planner.with_handed`): the counts of its
    claims and the evidence of its steps from the runs on record. The program
    source and the bundle hash are what they are without it; the planner's
    ``start`` row names it by its SHA-256. None: nothing is handed.

    ``shared_functions`` (framework 0.44.0; the user's decision of 2026-12-06,
    PROJECT.md D114) asks for the host's passive record of the program's calls
    into the functions of its skill library: each as its name and the line its
    code starts at in ``program_source`` (:func:`friday_agent.shared_calls.targets`).
    Every entry into the code of one of them, and how it ended, is then kept in
    the report (``shared_calls``) and told to ``on_shared_call`` as it happens,
    with where in the run it happened: the number of tool calls served before
    it, and the step of the planner that was open. It is host-only: nothing of
    it is written to the public record, and the program is told nothing. A
    listener that raises does not end the episode. Without it the run is what
    it was: nothing is asked of the worker.

    ``api_options`` are the providers and defaults handed to the public API
    (segmentation, grasping, kinematics, planning); they are called by the
    host. ``process_limits`` are the deadlines of the worker processes; the
    wall clock of the program is ``process_limits.program_s`` or, without it,
    the wall clock of the episode. ``sandbox`` defaults to the sandbox of
    this process after its self-test. ``worker_log_dir`` is a host-only
    directory for what the worker processes print. ``before_reset`` is called
    by the host once, after every refusal that can be told without a reset and
    immediately before the reset (where a clock that starts at a reset is
    started); what it raises is raised to the caller and nothing is reset.
    ``feature_limits`` bound the perception the declared monitors may ask the
    host for (:mod:`friday_agent.features`); a declaration that asks for a
    feature is refused without them, or when it asks for more than they allow.

    ``ValueError`` is raised for a run that cannot be named or set up (a blank
    program, a monitor that is not declared by its source, no wall clock for
    the program) and :class:`RunRefused` for a run that may not start; both
    before anything is reset.
    """
    manifest = episode_manifest(adapter=adapter, program_source=program_source)
    in_process = [spec.name for spec, monitor in adapter.monitors if not isinstance(monitor, MonitorSource)]
    if in_process:
        raise ValueError(
            "a run takes its monitors as source text (declare_monitor), so that they are loaded and called "
            "in the monitor worker; given as functions of this process: " + ", ".join(in_process)
        )
    limits = process_limits if process_limits is not None else ProcessLimits()
    program_s = limits.program_s if limits.program_s is not None else adapter.limits.wall_clock_s
    if program_s is None:
        raise ValueError(
            "a program is not run without a wall clock: give ProcessLimits.program_s or a wall clock of the episode"
        )
    bundle_hash = manifest["bundle_hash"]
    validation = {spec.name: validation_state(spec, bundle_hash) for spec, _ in adapter.monitors}
    refused: list[str] = []
    if expected_bundle_hash is not None and expected_bundle_hash != bundle_hash:
        refused.append("bundle_hash_mismatch")
    if require_validated:
        refused.extend(
            f"monitor_not_validated:{name}:{state}" for name, state in validation.items() if state != "validated"
        )
    for spec, _ in adapter.monitors:
        refused.extend(feature_refusals(spec, feature_limits, cameras=tuple(CAMERA_NAMES)))
    if refused:
        raise RunRefused(tuple(refused), manifest)
    try:
        sandbox = sandbox if sandbox is not None else verified_sandbox()
    except IsolationUnavailable as error:
        raise RunRefused(("isolation_unavailable",), manifest, (str(error),)) from error

    workers_context = started_workers(
        sandbox, limits=limits, program_s=program_s, with_monitors=bool(adapter.monitors), log_dir=worker_log_dir
    )
    try:
        workers = workers_context.__enter__()
    except (WorkerTimeout, WorkerLost, WorkerProtocolError, OSError) as error:
        raise RunRefused((f"worker_not_started:{type(error).__name__}",), manifest, (str(error),)) from error
    try:
        _load_monitors_once(adapter, workers, manifest)
        adapter.bind_monitor_host(workers.monitors)
        report = _run_with_workers(
            adapter,
            task_ref=task_ref,
            seed=seed,
            manifest=manifest,
            validation=validation,
            program_source=program_source,
            api_options=api_options,
            workers=workers,
            program_s=program_s,
            limits=limits,
            before_reset=before_reset,
            feature_limits=feature_limits,
            planner=planner,
            on_planner_note=on_planner_note,
            shared_functions=shared_functions,
            on_shared_call=on_shared_call,
            handed=handed,
        )
    finally:
        adapter.bind_monitor_host(None)
        adapter.bind_feature_host(None)
        adapter.serving_call(None, None)
        workers_context.__exit__(None, None, None)
    # Told after the workers were ended: how each of them ended is part of it.
    return dataclasses.replace(report, process=workers.describe())


def _run_with_workers(
    adapter: GatedLiberoAdapter,
    *,
    task_ref: Any,
    seed: int,
    manifest: Mapping[str, Any],
    validation: Mapping[str, str],
    program_source: str,
    api_options: Mapping[str, Any] | None,
    workers: Workers,
    program_s: float,
    limits: ProcessLimits,
    before_reset: Callable[[], None] | None = None,
    feature_limits: FeatureLimits | None = None,
    planner: bool = False,
    on_planner_note: Callable[[dict[str, Any]], None] | None = None,
    shared_functions: Sequence[tuple[str, int]] | None = None,
    on_shared_call: Callable[[dict[str, Any]], None] | None = None,
    handed: str | None = None,
) -> EpisodeReport:
    failures_before = len(adapter.host_failures)
    if before_reset is not None:
        before_reset()
    try:
        adapter.reset(task_ref, seed)
    except Exception as exc:  # noqa: BLE001 - a failed reset is reported, not raised
        return _reset_failed(adapter, exc, traceback.format_exc(), manifest, failures_before)

    lifecycle = adapter.lifecycle
    try:
        return _run_open_episode(
                adapter,
                lifecycle,
                manifest=manifest,
                validation=validation,
                program_source=program_source,
                api_options=api_options,
                failures_before=failures_before,
                workers=workers,
                program_s=program_s,
                limits=limits,
                feature_limits=feature_limits,
                planner=planner,
                on_planner_note=on_planner_note,
                shared_functions=shared_functions,
                on_shared_call=on_shared_call,
                handed=handed,
            )
    except BaseException:
        # An interrupt, or a failure of the entry that it did not account for: whoever
        # catches it finds an episode that sends nothing more.
        lifecycle.terminate_episode(TerminationReason.EXTERNAL)
        raise


def _load_monitors_once(adapter: GatedLiberoAdapter, workers: Workers, manifest: Mapping[str, Any]) -> None:
    """Have the monitor worker load every monitor source before anything is reset.

    This is where a source that the validation refuses, or whose module-level
    code does not return, is found: in the worker, under its deadline. The
    reset loads the sources again for the episode.
    """
    if workers.monitors is None:
        return
    reasons: list[str] = []
    notes: list[str] = []
    for spec, monitor in adapter.monitors:
        try:
            workers.monitors.load(spec.name, monitor.source, spec.progress_window_steps)
        except MonitorRefused as error:
            reasons.append(f"monitor_refused:{spec.name}")
            notes.append(f"{spec.name}: {error}")
        except WorkerTimeout:
            reasons.append(f"monitor_load_timeout:{spec.name}")
            break  # the worker was killed: nothing more can be loaded
        except (WorkerLost, WorkerProtocolError) as error:
            reasons.append(f"monitor_worker_failed:{spec.name}:{type(error).__name__}")
            break
    if reasons:
        raise RunRefused(tuple(reasons), manifest, tuple(notes))


def _reset_failed(
    adapter: GatedLiberoAdapter,
    error: Exception,
    error_traceback: str,
    manifest: Mapping[str, Any],
    failures_before: int,
) -> EpisodeReport:
    if isinstance(error, NativeFault | HostFault):
        # Told to the host where it happened: by the gate, or in the list of failed records.
        kind, exception_type = error.kind, error.exception_type
    else:
        kind, exception_type = "reset_failed", type(error).__name__
        _tell_host_fault(adapter, kind, exception_type, message=str(error), traceback=error_traceback)
    try:
        # No episode is open: the row carries neither a step nor a time.
        adapter.tell_public("on_event", {"event": "reset_failed", "fault": kind, "exception_type": exception_type})
    except HostFault:
        pass  # kept in the list of failed records
    reasons = [f"reset_failed:{exception_type}"]
    host_failures = adapter.host_failures[failures_before:]
    if host_failures:
        reasons.append("record_failed")
    return EpisodeReport(
        started=False,
        invalid_reasons=tuple(reasons),
        manifest=manifest,
        program=None,
        sealed=None,
        host_failures=host_failures,
    )


def _run_open_episode(
    adapter: GatedLiberoAdapter,
    lifecycle: EpisodeLifecycle,
    *,
    manifest: Mapping[str, Any],
    validation: Mapping[str, str],
    program_source: str,
    api_options: Mapping[str, Any] | None,
    failures_before: int,
    workers: Workers,
    program_s: float,
    limits: ProcessLimits,
    feature_limits: FeatureLimits | None = None,
    planner: bool = False,
    on_planner_note: Callable[[dict[str, Any]], None] | None = None,
    shared_functions: Sequence[tuple[str, int]] | None = None,
    on_shared_call: Callable[[dict[str, Any]], None] | None = None,
    handed: str | None = None,
) -> EpisodeReport:
    program: ProgramExecutionResult | None = None
    outcome: ProgramOutcome | None = None
    program_row: dict[str, Any] | None = None
    skipped: str | None = None
    entry_failure: tuple[str, str, str] | None = None
    listener_failures: list[dict[str, Any]] = []
    # Framework 0.44.0, host-only: the rows of the watch of the skill library, each with the step of the planner that was open when it came.
    shared_rows: list[dict[str, Any]] | None = [] if shared_functions is not None else None
    open_step: dict[str, Any] = {}

    def noted(row: dict[str, Any]) -> None:
        if shared_rows is not None and type(row) is dict:
            if row.get("kind") == "step_start":
                open_step.clear()
                open_step.update(skill=row.get("skill"), index=row.get("index"))
            elif row.get("kind") == "step":
                open_step.clear()
        _noted(adapter, row, on_planner_note, listener_failures)

    def shared(row: dict[str, Any]) -> None:
        told = {**row, **({"under": dict(open_step)} if open_step else {})}
        shared_rows.append(told)
        if on_shared_call is not None:
            try:
                on_shared_call(copy.deepcopy(told))
            except Exception as exc:  # noqa: BLE001 - the host's own listener must not end the episode
                _tell_host_fault(adapter, "shared_call_listener_failed", type(exc).__name__, message=str(exc)[:500])
    try:
        _record(adapter, "run_manifest", {"manifest": copy.deepcopy(manifest), "validation": dict(validation)})
        if lifecycle.terminated:
            # Ended from outside during the reset, or the manifest could not be recorded.
            skipped = SKIPPED_ENDED
        else:
            api = api_class(adapter)(adapter, **dict(api_options or {}))  # FridayApi, or the tools of 0.33.1 on an adapter without tracking
            registry = api.register_tools(tool_registry())  # upstream's shared tools and Friday's own (framework 0.23.0)
            if feature_limits is not None and any(spec.feature_requests() for spec, _ in adapter.monitors):
                # The monitors' features come from the same perception tools the program is given.
                adapter.bind_feature_host(
                    FeatureHost(
                        segment_text=api.segment_text,
                        mask_to_point_cloud=api.mask_to_point_cloud,
                        estimate_geometry=api.estimate_geometry,
                        limits=feature_limits,
                        record=lambda row: adapter.record_event("feature", row),
                    )
                )
            registered = tool_entries(registry.all_specs(public_only=True))
            if canonical_hash(registered) != manifest["tool_list_hash"]:
                # The program would run with other tools than the bundle names.
                lifecycle.terminate_episode(TerminationReason.EXTERNAL)
                skipped = SKIPPED_TOOLS
            else:
                outcome = serve_program(
                    workers.program,
                    source=program_source,
                    specs=registry.all_specs(public_only=True),
                    tools=host_tools(registry),
                    program_s=program_s,
                    limits=limits,
                    on_call=adapter.serving_call,
                    planner=planner,
                    on_note=noted,
                    **({"shared": shared_functions, "on_shared": shared} if shared_functions is not None else {}),
                    **({"handed": handed} if handed is not None else {}),
                )
                program = outcome.result
                if outcome.ending == "timeout":
                    lifecycle.terminate_episode(TerminationReason.WALL_CLOCK)
                elif outcome.ending == "protocol":
                    lifecycle.terminate_episode(TerminationReason.EXTERNAL)
                program_row = _program_row(outcome)
    except Exception as exc:  # noqa: BLE001 - a failure of the entry ends the episode and is reported
        entry_failure = (type(exc).__name__, str(exc), traceback.format_exc())

    reasons: list[str] = []
    if entry_failure is not None:
        lifecycle.terminate_episode(TerminationReason.EXTERNAL)
        reasons.append(f"run_entry_failed:{entry_failure[0]}")
        _tell_host_fault(
            adapter, "run_entry_failed", entry_failure[0], message=entry_failure[1], traceback=entry_failure[2]
        )
        _record(adapter, "run_entry_failed", {"exception_type": entry_failure[0]})
    elif skipped is not None:
        if skipped == SKIPPED_TOOLS:
            reasons.append(skipped)
        _record(adapter, "program_skipped", {"reason": skipped})
    else:
        assert program_row is not None and outcome is not None
        if outcome.ending == "protocol":
            # The process of the program did what upstream's executor never does.
            reasons.append("worker_protocol_violation")
        elif outcome.ending == "result" and _calls_that_reached_the_host(outcome.result, planner=planner) != outcome.served:
            # The trace the program's process reports is not the calls the host served.
            reasons.append("program_trace_mismatch")
        if outcome.unsendable:
            reasons.append("tool_result_not_sendable")
            _tell_host_fault(
                adapter, "tool_result_not_sendable", "WireError", message=", ".join(outcome.unsendable)
            )
        _record(adapter, "program_end", program_row)

    sealed = lifecycle.seal()
    _record(
        adapter,
        "episode_end",
        {**sealed, "lifecycle_events": tuple(copy.deepcopy(event) for event in lifecycle.events)},
    )

    # The host's part. Nothing public is written from here on.
    evaluation_failure: tuple[str, str, str] | None = None
    try:
        adapter.record_final_evaluation()
    except HostFault:
        pass  # kept in the list of failed records
    except Exception as exc:  # noqa: BLE001 - told to the host, below
        evaluation_failure = (type(exc).__name__, str(exc), traceback.format_exc())
    if evaluation_failure is not None:
        reasons.append(f"final_evaluation_failed:{evaluation_failure[0]}")
        _tell_host_fault(
            adapter,
            "final_evaluation_failed",
            evaluation_failure[0],
            message=evaluation_failure[1],
            native_traceback=evaluation_failure[2],
        )

    host_failures = adapter.host_failures[failures_before:]
    if host_failures:
        reasons.append("record_failed")
    if skipped == SKIPPED_ENDED and not reasons:
        reasons.append(skipped)
    return EpisodeReport(
        started=True,
        invalid_reasons=tuple(reasons),
        manifest=manifest,
        program=program,
        sealed=sealed,
        host_failures=host_failures,
        listener_failures=tuple(listener_failures),
        shared_calls=None if shared_rows is None else tuple(shared_rows),
    )


def _noted(
    adapter: GatedLiberoAdapter,
    row: dict[str, Any],
    listener: Callable[[dict[str, Any]], None] | None,
    failures: list[dict[str, Any]] | None = None,
) -> None:
    """Write one row of the planner's trace to the public record, then tell the host's listener, when there is one.

    What the listener raises does not end the episode (framework 0.20.0). Since framework 0.20.1 it is not dropped
    either: it is kept in ``failures`` with the note it failed on, and told to the host's record as a fault
    ``listener_failed``. A listener that stages a test (a registered fault of an interface, a registered change) and
    failed has left the run in a situation other than the registered one, and the evaluator has to be able to see it
    (the user's instruction of 2026-11-21, PROJECT.md D62, item 2). Nothing of it reaches the public record.
    """
    plain = _plain(row)
    _record(adapter, PLANNER_EVENT, {"planner": plain})
    if listener is not None:
        try:
            listener(copy.deepcopy(plain))
        except Exception as exc:  # noqa: BLE001 - the host's own listener must not end the episode
            note = {name: plain.get(name) for name in ("kind", "index", "skill") if isinstance(plain, Mapping)}
            failure = {"row": note, "exception_type": type(exc).__name__, "message": str(exc)[:500]}
            if failures is not None:
                failures.append(failure)
            _tell_host_fault(
                adapter,
                "listener_failed",
                type(exc).__name__,
                message=str(exc)[:500],
                note=json.dumps(note, sort_keys=True, default=str),
                traceback=traceback.format_exc()[-4000:],
            )


def _record(adapter: GatedLiberoAdapter, event: str, fields: Mapping[str, Any]) -> None:
    """Write one event of the entry to the public record.

    A row that cannot be written has ended the episode and is kept in the
    adapter's list of failed records; the entry goes on to close the episode.
    """
    try:
        adapter.record_event(event, fields)
    except HostFault:
        pass


def _tell_host_fault(adapter: GatedLiberoAdapter, kind: str, exception_type: str, **text: str) -> None:
    try:
        adapter.tell_host("on_fault", {"kind": kind, "exception_type": exception_type, **text})
    except HostFault:
        pass  # kept in the list of failed records


def _calls_that_reached_the_host(program: ProgramExecutionResult, *, planner: bool = False) -> tuple[str, ...]:
    """The tools of the program's own trace, without the calls whose arguments could not be sent.

    Under a planner two more kinds of call never leave the worker: the entry of
    the planner itself, and a tool the planner's gate refused.
    """
    return tuple(
        call.tool
        for call in program.calls
        if not (
            call.ok is False
            and call.error_type == "TypeError"
            and (call.error_message or "").startswith(f"{call.tool}: {NOT_SENT}")
        )
        and not (planner and (call.tool == PLANNER_ENTRY or (call.ok is False and call.error_type == "ToolRefused")))
    )


def _program_row(outcome: ProgramOutcome) -> dict[str, Any]:
    """Upstream's execution result as a row of the public record, with how the host saw it end."""
    program = outcome.result
    error = program.error
    return {
        "ending": outcome.ending,
        "tools_served": outcome.served,
        "ok": program.ok,
        "error": (
            None
            if error is None
            else {"code": error.code.value, "message": error.message, "details": _plain(error.details)}
        ),
        "result": program.result,
        "stdout": program.stdout,
        "calls": tuple(
            {field.name: _plain(getattr(call, field.name)) for field in dataclasses.fields(call)}
            for call in program.calls
        ),
    }


def _plain(value: Any) -> Any:
    """Read-only mappings and sequences of upstream's trace as plain ones."""
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return tuple(_plain(item) for item in value)
    return value
