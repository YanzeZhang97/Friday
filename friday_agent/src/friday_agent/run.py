"""Run entry: one program, one episode, one bundle.

:func:`run_episode` is the way a program is run on a gated adapter:

1. *Before anything is reset* the bundle of the run is named
   (:func:`episode_manifest`): program, declared monitors, public tool list,
   framework, upstream. A run that was asked for another bundle, or that
   requires validated monitors and has one whose validation does not name this
   bundle, is refused (:class:`RunRefused`) with nothing built and no row
   written.
2. The adapter is reset. A reset that fails opens no episode; the public
   record gets the kind of the fault and the type of the exception, the host
   sink gets the text.
3. The manifest is written to the public record, the public API of the episode
   is built, and the tools that were registered are compared with the tool
   list of the manifest. The program runs only if they are the same and the
   episode is still open.
4. The program is executed by ASPIRE v1's ``ProgramExecutor``, unchanged. What
   it returned, what it printed and the trace of its tool calls are written to
   the public record *before* the lifecycle is sealed, so that a program row
   that cannot be written shows in how the episode ended.
5. The lifecycle is sealed and the end of the episode is written with the
   lifecycle's events. Nothing public is written after that row.
6. Only then is the native success predicate evaluated, for the host sink.
   Its value is not returned, not in the report and not in the public record.

No part of the bundle is taken from one run into another: a run is one call
with one program text and the monitors the adapter was built with.

The entry does not own the adapter and does not close it. It runs the program
in this process: what keeps a program from the native environment here is the
public interface and upstream's validation of the program text, and, as
upstream says, process isolation is still required for code that is not
trusted. A program or a monitor that never returns is not interrupted here.

The :class:`EpisodeReport` is the host's. Its ``host_failures`` carry the text
of exceptions; the reasons, the sealed lifecycle and the program's result are
what the public record holds as well.
"""

from __future__ import annotations

import copy
import dataclasses
import traceback
from collections.abc import Mapping
from typing import Any

from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutionResult, ProgramExecutor

from friday_agent.adapters.libero_gated import GatedLiberoAdapter
from friday_agent.adapters.libero_runtime import HostFault, NativeFault
from friday_agent.api import FridayApi, public_tool_specs
from friday_agent.lifecycle import EpisodeLifecycle, TerminationReason
from friday_agent.versions import build_manifest, canonical_hash, tool_entries, validation_state

SKIPPED_ENDED = "episode_ended_before_the_program"
SKIPPED_TOOLS = "tool_list_changed_after_reset"


class RunRefused(Exception):
    """The run was refused before anything was reset. ``reasons`` say why."""

    def __init__(self, reasons: tuple[str, ...], manifest: Mapping[str, Any]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons
        self.manifest = manifest


@dataclasses.dataclass(frozen=True)
class EpisodeReport:
    """What the host keeps of one call of :func:`run_episode`.

    ``started`` is False when the reset failed. ``invalid_reasons`` is empty
    for an episode that can be counted: a program that failed, was rejected or
    was stopped by the lifecycle is still a valid episode. ``program`` is
    upstream's execution result, or None when no program was run. ``sealed``
    is the final record of the lifecycle, or None when no episode was opened.
    ``host_failures`` are the records of this run that could not be written;
    they are host-only.
    """

    started: bool
    invalid_reasons: tuple[str, ...]
    manifest: Mapping[str, Any]
    program: ProgramExecutionResult | None
    sealed: Mapping[str, object] | None
    host_failures: tuple[Mapping[str, Any], ...]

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
) -> EpisodeReport:
    """Run one program for one episode on ``adapter``; see the module documentation.

    ``api_options`` are the providers and defaults handed to the public API
    (segmentation, grasping, kinematics, planning). ``ValueError`` is raised
    for a bundle that cannot be named (a blank program, a monitor that carries
    no source) and :class:`RunRefused` for a bundle that may not run; both
    before anything is reset.
    """
    manifest = episode_manifest(adapter=adapter, program_source=program_source)
    bundle_hash = manifest["bundle_hash"]
    validation = {spec.name: validation_state(spec, bundle_hash) for spec, _ in adapter.monitors}
    refused: list[str] = []
    if expected_bundle_hash is not None and expected_bundle_hash != bundle_hash:
        refused.append("bundle_hash_mismatch")
    if require_validated:
        refused.extend(
            f"monitor_not_validated:{name}:{state}" for name, state in validation.items() if state != "validated"
        )
    if refused:
        raise RunRefused(tuple(refused), manifest)

    failures_before = len(adapter.host_failures)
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
        )
    except BaseException:
        # An interrupt, or a failure of the entry that it did not account for: whoever
        # catches it finds an episode that sends nothing more.
        lifecycle.terminate_episode(TerminationReason.EXTERNAL)
        raise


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
) -> EpisodeReport:
    program: ProgramExecutionResult | None = None
    program_row: dict[str, Any] | None = None
    skipped: str | None = None
    entry_failure: tuple[str, str, str] | None = None
    try:
        _record(adapter, "run_manifest", {"manifest": copy.deepcopy(manifest), "validation": dict(validation)})
        if lifecycle.terminated:
            # Ended from outside during the reset, or the manifest could not be recorded.
            skipped = SKIPPED_ENDED
        else:
            registry = FridayApi(adapter, **dict(api_options or {})).register_tools(ToolRegistry())
            registered = tool_entries(registry.all_specs(public_only=True))
            if canonical_hash(registered) != manifest["tool_list_hash"]:
                # The program would run with other tools than the bundle names.
                lifecycle.terminate_episode(TerminationReason.EXTERNAL)
                skipped = SKIPPED_TOOLS
            else:
                program = ProgramExecutor(registry).execute_program(program_source)
                program_row = _program_row(program)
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
        assert program_row is not None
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


def _program_row(program: ProgramExecutionResult) -> dict[str, Any]:
    """Upstream's execution result as a row of the public record."""
    error = program.error
    return {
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
