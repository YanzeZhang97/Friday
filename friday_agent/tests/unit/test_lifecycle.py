"""The lifecycle gate decides whether one more native control step may be sent."""

from __future__ import annotations

import pytest

from friday_agent.lifecycle import (
    EpisodeLifecycle,
    LifecycleLimits,
    StepRefused,
    TerminationReason,
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def make(clock: FakeClock | None = None, **overrides) -> EpisodeLifecycle:
    values = dict(step_budget=10, native_horizon=10, settle_steps=0, wall_clock_s=None, max_recoveries=1)
    values.update(overrides)
    lifecycle = EpisodeLifecycle(LifecycleLimits(**values), clock=clock or FakeClock())
    lifecycle.start_episode()
    return lifecycle


def send(lifecycle: EpisodeLifecycle, count: int = 1) -> None:
    for _ in range(count):
        lifecycle.authorise_step()
        lifecycle.step_sent()


def test_limits_require_budget_larger_than_settle_steps():
    with pytest.raises(ValueError, match="settle"):
        LifecycleLimits(step_budget=5, native_horizon=5, settle_steps=5, wall_clock_s=None, max_recoveries=0)


def test_limits_require_native_horizon_to_cover_the_budget():
    with pytest.raises(ValueError, match="native_horizon"):
        LifecycleLimits(step_budget=10, native_horizon=9, settle_steps=0, wall_clock_s=None, max_recoveries=0)


def test_a_step_before_the_episode_starts_is_a_programming_error():
    lifecycle = EpisodeLifecycle(
        LifecycleLimits(step_budget=3, native_horizon=3, settle_steps=0, wall_clock_s=None, max_recoveries=0)
    )
    with pytest.raises(RuntimeError, match="not started"):
        lifecycle.authorise_step()


def test_a_lifecycle_serves_exactly_one_episode():
    lifecycle = make()
    with pytest.raises(RuntimeError, match="single-use"):
        lifecycle.start_episode()


def test_every_authorised_step_is_charged_once():
    lifecycle = make()
    send(lifecycle, 4)
    assert lifecycle.charged_steps == 4
    assert lifecycle.sent_steps == 4
    assert lifecycle.steps_remaining == 6


def test_the_step_budget_latches_the_episode_for_good():
    lifecycle = make(step_budget=3, native_horizon=5)
    send(lifecycle, 3)
    for _ in range(4):  # asking again never helps
        with pytest.raises(StepRefused) as refused:
            lifecycle.authorise_step()
        assert refused.value.refusal.kind == "terminated"
        assert refused.value.refusal.reason == "step_budget"
    assert lifecycle.charged_steps == 3
    assert lifecycle.termination_reason is TerminationReason.STEP_BUDGET
    assert lifecycle.declaration == "unknown"


def test_cancel_refuses_the_rest_of_the_action_but_a_new_action_passes_the_gate_again():
    lifecycle = make()
    with lifecycle.action("execute_trajectory"):
        send(lifecycle, 2)
        assert lifecycle.cancel_action("monitor_cancel") is True
        with pytest.raises(StepRefused) as refused:
            lifecycle.authorise_step()
        assert refused.value.refusal.kind == "cancelled"
        assert refused.value.refusal.reason == "monitor_cancel"
    assert lifecycle.terminated is False
    with lifecycle.action("go_home"):
        send(lifecycle, 3)
    assert lifecycle.charged_steps == 5


def test_a_scope_opened_inside_a_cancelled_action_is_authorised_on_its_own():
    lifecycle = make()
    with lifecycle.action("execute_trajectory"):
        send(lifecycle, 1)
        lifecycle.cancel_action("declare_done")
        with lifecycle.action("hold"):
            send(lifecycle, 2)
        with pytest.raises(StepRefused):
            lifecycle.authorise_step()
    assert lifecycle.charged_steps == 3


def test_cancel_marks_every_open_scope():
    lifecycle = make()
    with lifecycle.action("outer"):
        with lifecycle.action("inner"):
            lifecycle.cancel_action("monitor_cancel")
            with pytest.raises(StepRefused):
                lifecycle.authorise_step()
        with pytest.raises(StepRefused):
            lifecycle.authorise_step()


def test_cancel_with_no_open_action_cancels_nothing():
    lifecycle = make()
    assert lifecycle.cancel_action("monitor_cancel") is False
    send(lifecycle, 1)


def test_terminate_refuses_hold_and_recovery_actions_too():
    lifecycle = make()
    with lifecycle.action("execute_trajectory"):
        send(lifecycle, 1)
        lifecycle.terminate_episode(TerminationReason.EXTERNAL)
    for name in ("hold", "recovery", "go_home"):
        with lifecycle.action(name):
            with pytest.raises(StepRefused) as refused:
                lifecycle.authorise_step()
            assert refused.value.refusal.kind == "terminated"
            assert refused.value.refusal.reason == "external"
    assert lifecycle.charged_steps == 1


def test_the_first_termination_reason_wins():
    lifecycle = make()
    lifecycle.terminate_episode(TerminationReason.DECLARED_DONE, declaration="done")
    lifecycle.terminate_episode(TerminationReason.EXTERNAL)
    assert lifecycle.termination_reason is TerminationReason.DECLARED_DONE
    assert lifecycle.declaration == "done"


def test_only_a_confirmed_declaration_may_be_recorded_as_done():
    lifecycle = make()
    with pytest.raises(ValueError, match="declaration"):
        lifecycle.terminate_episode(TerminationReason.STEP_BUDGET, declaration="done")


def test_wall_clock_expiry_latches_the_episode():
    clock = FakeClock()
    lifecycle = make(clock, wall_clock_s=30.0)
    send(lifecycle, 1)
    clock.now = 30.0
    with pytest.raises(StepRefused) as refused:
        lifecycle.authorise_step()
    assert refused.value.refusal.reason == "wall_clock"
    clock.now = 0.0  # a clock that moves back does not reopen the episode
    with pytest.raises(StepRefused):
        lifecycle.authorise_step()
    assert lifecycle.charged_steps == 1


def test_a_native_fault_latches_the_episode():
    lifecycle = make()
    lifecycle.authorise_step()
    lifecycle.native_fault("MujocoException")
    assert lifecycle.charged_steps == 1
    assert lifecycle.sent_steps == 0
    with pytest.raises(StepRefused) as refused:
        lifecycle.authorise_step()
    assert refused.value.refusal.reason == "native_fault"


def test_a_host_fault_latches_the_episode_and_names_only_its_kind_and_type():
    lifecycle = make()
    send(lifecycle)

    lifecycle.host_fault("host_record_failed", "OSError")

    assert lifecycle.termination_reason is TerminationReason.HOST_FAULT
    assert lifecycle.events[-2:] == [
        {"event": "host_fault", "step": 1, "fault": "host_record_failed", "exception_type": "OSError"},
        {"event": "terminate_episode", "step": 1, "reason": "host_fault", "declaration": "unknown"},
    ]
    with pytest.raises(StepRefused) as refused:
        lifecycle.authorise_step()
    assert refused.value.refusal.reason == "host_fault"
    assert (lifecycle.charged_steps, lifecycle.sent_steps) == (1, 1)


def test_recovery_requests_are_bounded_and_exhaustion_ends_the_episode_as_unknown():
    lifecycle = make(max_recoveries=1)
    assert lifecycle.request_recovery("retreat") is True
    assert lifecycle.recoveries_used == 1
    assert lifecycle.terminated is False
    assert lifecycle.request_recovery("retreat") is False
    assert lifecycle.termination_reason is TerminationReason.RECOVERY_BUDGET
    assert lifecycle.declaration == "unknown"


def test_seal_ends_an_open_episode_without_declaring_completion():
    lifecycle = make()
    send(lifecycle, 2)
    record = lifecycle.seal()
    assert record["termination_reason"] == "program_end"
    assert record["declaration"] == "unknown"
    assert record["charged_steps"] == 2
    with pytest.raises(StepRefused):
        lifecycle.authorise_step()


def test_seal_keeps_an_earlier_termination():
    lifecycle = make()
    lifecycle.terminate_episode(TerminationReason.DECLARED_DONE, declaration="done")
    record = lifecycle.seal()
    assert record["termination_reason"] == "declared_done"
    assert record["declaration"] == "done"


def test_public_events_record_cancel_and_termination_with_the_step_count():
    lifecycle = make()
    with lifecycle.action("execute_trajectory"):
        send(lifecycle, 2)
        lifecycle.cancel_action("monitor_cancel")
    lifecycle.terminate_episode(TerminationReason.STOP_UNKNOWN)
    kinds = [(event["event"], event["step"]) for event in lifecycle.events]
    assert ("cancel_action", 2) in kinds
    assert ("terminate_episode", 2) in kinds
