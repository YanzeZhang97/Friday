"""The LIBERO adapter behind the gate: what a reset and a step give, and to whom."""

from __future__ import annotations

import pytest
from cap_harness.contracts import Observation
from cap_harness.errors import ErrorCode

from friday_agent.adapters.libero_gated import GatedLiberoAdapter
from friday_agent.adapters.libero_runtime import HostFault
from friday_agent.lifecycle import LifecycleLimits, TerminationReason
from support import (
    RECORD_TEXT,
    Counting,
    Rig,
    Scripted,
    break_record,
    joint_action,
    says,
    tells_nothing_of_the_record,
    valid_spec,
)

NATIVE_TEXT = "cabinet_drawer_joint out of range at 0.31"
CHATTER = "cabinet_drawer_joint at 0.31"


def test_reset_charges_the_settle_steps_and_starts_public_time_at_zero(tmp_path):
    rig = Rig(tmp_path, budget=60, settle=2)

    rig.reset()

    lifecycle = rig.adapter.lifecycle
    assert (lifecycle.charged_steps, lifecycle.sent_steps, lifecycle.steps_remaining) == (2, 2, 58)
    assert len(rig.env.actions) == 2
    assert rig.adapter.current_time_s == 0.0
    assert rig.factory_calls[0]["horizon"] == 60


def test_the_native_horizon_must_be_the_declared_one(tmp_path):
    rig = Rig(tmp_path, budget=60, native_horizon=1000)

    with pytest.raises(RuntimeError, match="horizon"):
        rig.reset()

    assert rig.env.closed
    assert rig.env.actions == []
    with pytest.raises(RuntimeError, match="no episode"):
        rig.adapter.step(None)


def test_a_step_result_carries_no_reward_and_no_success_flag_whatever_the_host_knows(tmp_path):
    rig = Rig(tmp_path, settle=0, env_options={"success_from_step": 1})
    rig.reset()

    result = rig.adapter.step(joint_action(rig.adapter, delta=0.01))

    assert result.ok and result.error is None
    assert (result.terminated, result.truncated, result.reward) == (False, False, None)
    assert dict(result.diagnostics) == {"control_period_s": 0.05, "step_index": 1}
    assert rig.sink.steps[-1]["done"] is True and rig.sink.steps[-1]["reward"] == 1.0


@pytest.mark.parametrize(
    "use",
    [
        lambda adapter: adapter.native_env,
        lambda adapter: adapter.check_success(),
        lambda adapter: adapter.compute_reward(),
        lambda adapter: adapter.native_step(joint_action(adapter)),
    ],
    ids=["native_env", "check_success", "compute_reward", "native_step"],
)
def test_the_privileged_accessors_of_the_upstream_adapter_refuse(tmp_path, use):
    rig = Rig(tmp_path, env_options={"success_from_step": 1})
    rig.reset()

    with pytest.raises(PermissionError):
        use(rig.adapter)

    assert rig.env.success_calls == 0


def test_public_metadata_names_the_task_and_not_the_seed_the_saved_state_or_the_task_file(tmp_path):
    rig = Rig(tmp_path)

    observation = rig.reset(seed=2)

    metadata = rig.adapter.get_task_metadata()
    assert metadata["language"] == "open the middle drawer of the cabinet"
    for mapping in (metadata, rig.adapter.get_task_context().metadata, observation.task_context.metadata):
        assert "seed" not in mapping and "init_state_index" not in mapping
    public_reset = rig.recorder.resets[0]
    assert public_reset["task"]["language"] == "open the middle drawer of the cabinet"
    assert "seed" not in public_reset and "init_state_index" not in public_reset
    assert str(rig.bddl_path) not in repr({k: v for k, v in public_reset.items() if k != "observation"})
    host_reset = [row for row in rig.sink.resets if row["source"] == "episode"][0]
    assert (host_reset["seed"], host_reset["init_state_index"]) == (2, 1)
    assert host_reset["bddl_path"] == str(rig.bddl_path)


def test_steps_beyond_the_budget_return_a_truncated_result_and_send_nothing(tmp_path):
    rig = Rig(tmp_path, budget=5, settle=2)
    rig.reset()
    for _ in range(3):
        assert rig.adapter.step(joint_action(rig.adapter)).ok

    refused = [rig.adapter.step(joint_action(rig.adapter)) for _ in range(2)]

    for result in refused:
        assert not result.ok and result.truncated and not result.terminated
        assert result.error.code is ErrorCode.TRUNCATED
        assert result.error.details["reason"] == "step_budget"
        assert result.observation is None
    assert len(rig.env.actions) == 5
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.STEP_BUDGET


def test_a_native_exception_gives_a_fixed_public_error_and_ends_the_episode(tmp_path):
    rig = Rig(tmp_path, settle=2, env_options={"fail_at_step": 4, "fail_message": NATIVE_TEXT})
    rig.reset()
    assert rig.adapter.step(joint_action(rig.adapter)).ok

    failed = rig.adapter.step(joint_action(rig.adapter))
    after = rig.adapter.step(joint_action(rig.adapter))

    assert not failed.ok and failed.error.code is ErrorCode.ADAPTER_FAILED
    assert dict(failed.error.details) == {"fault": "native_step_failed", "exception_type": "RuntimeError"}
    public_text = repr((failed, after, rig.recorder.rows, rig.adapter.lifecycle.events))
    # The task sentence names the cabinet and is public; the native message is not.
    assert "cabinet_drawer_joint" not in public_text and "out of range" not in public_text
    assert NATIVE_TEXT in rig.sink.faults[0]["message"]
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.NATIVE_FAULT
    assert after.truncated and after.error.details["reason"] == "native_fault"
    assert len(rig.env.actions) == 4


def test_every_sent_step_is_written_to_the_public_record(tmp_path):
    rig = Rig(tmp_path, settle=2)
    rig.reset()

    rig.adapter.step(joint_action(rig.adapter, delta=0.01, gripper=0.0))
    rig.adapter.step(joint_action(rig.adapter, delta=0.01))

    rows = rig.recorder.steps
    assert [row["step_index"] for row in rows] == [1, 2]
    assert [row["time_s"] for row in rows] == pytest.approx([0.05, 0.10])
    assert [row["phase"] for row in rows] == ["action", "action"]
    assert [row["command"]["gripper_position"] for row in rows] == [0.0, None]
    assert all(isinstance(row["observation"], Observation) for row in rows)
    assert all(row["velocity_measured"] for row in rows)


def test_a_zero_filled_velocity_is_marked_in_the_public_record(tmp_path):
    rig = Rig(tmp_path, env_options={"drop_velocity": True})
    rig.reset()

    rig.adapter.step(joint_action(rig.adapter))

    assert rig.recorder.steps[0]["velocity_measured"] is False


def test_a_wall_clock_overrun_ends_the_episode(tmp_path):
    rig = Rig(tmp_path, wall_clock_s=10.0)
    rig.reset()
    assert rig.adapter.step(joint_action(rig.adapter)).ok
    sent = len(rig.env.actions)

    rig.clock.now = 10.5
    result = rig.adapter.step(joint_action(rig.adapter))

    assert result.truncated and result.error.details["reason"] == "wall_clock"
    assert len(rig.env.actions) == sent


def test_an_external_termination_stops_the_next_step(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    sent = len(rig.env.actions)

    rig.adapter.terminate_external()
    result = rig.adapter.step(joint_action(rig.adapter))

    assert result.truncated and result.error.details["reason"] == "external"
    assert len(rig.env.actions) == sent


def test_the_final_evaluation_goes_to_the_host_and_is_returned_to_nobody(tmp_path):
    rig = Rig(tmp_path, settle=0, env_options={"success_from_step": 1})
    rig.reset()
    rig.adapter.step(joint_action(rig.adapter))

    assert rig.adapter.record_final_evaluation() is None

    assert rig.sink.final == {"task_success": True, "native_steps": 1}


def test_a_second_reset_opens_a_new_episode_with_a_new_budget(tmp_path):
    rig = Rig(tmp_path, budget=5, settle=2)
    rig.reset()
    for _ in range(4):
        rig.adapter.step(joint_action(rig.adapter))
    assert rig.adapter.lifecycle.terminated

    rig.reset(seed=2)

    assert not rig.adapter.lifecycle.terminated
    assert rig.adapter.lifecycle.charged_steps == 2
    assert rig.adapter.step(joint_action(rig.adapter)).ok
    assert len(rig.recorder.resets) == 2


@pytest.mark.parametrize(
    ("mode", "monitor_names", "message"),
    [
        ("collection_only", ("a",), "collection_only"),
        ("monitored", (), "monitored"),
        ("monitored", ("a", "a"), "more than once"),
        ("replay", (), "mode"),
    ],
)
def test_the_mode_and_the_monitors_must_agree(tmp_path, mode, monitor_names, message):
    monitors = tuple((valid_spec(name=name), Counting()) for name in monitor_names)

    with pytest.raises(ValueError, match=message):
        Rig(tmp_path, monitors=monitors, mode=mode)


def test_the_limits_decide_the_horizon_and_the_settle_steps(tmp_path):
    limits = LifecycleLimits(step_budget=9, native_horizon=9, settle_steps=1, wall_clock_s=None, max_recoveries=0)
    rig = Rig(tmp_path)

    for option in ("horizon", "post_settle_steps", "run_observer"):
        with pytest.raises(TypeError):
            GatedLiberoAdapter(
                registry=rig.registry, env_factory=lambda **_: None, sink=rig.sink, limits=limits, **{option: 5}
            )


# ------------------------------------------------------------ records that cannot be written
def _monitored(tmp_path, *outputs, **options):
    rig = Rig(tmp_path, monitors=[(valid_spec(), Scripted(*outputs))], **options)
    rig.reset()
    return rig


@pytest.mark.parametrize(
    ("receiver", "method", "kind", "outputs", "sent"),
    [
        ("sink", "on_step", "host_record_failed", None, 1),
        ("recorder", "on_step", "public_record_failed", None, 1),
        ("recorder", "on_monitor", "public_record_failed", (says(),), 1),
        ("recorder", "on_event", "public_record_failed", (says("cancel"),), 1),
    ],
    ids=["host_step_row", "public_step_row", "public_monitor_row", "public_event_row"],
)
def test_a_record_that_fails_in_a_step_gives_a_fixed_public_error_and_ends_the_episode(
    tmp_path, receiver, method, kind, outputs, sent
):
    rig = Rig(tmp_path, settle=2) if outputs is None else _monitored(tmp_path, *outputs, settle=2)
    if outputs is None:
        rig.reset()
    break_record(getattr(rig, receiver), method)

    failed = rig.adapter.step(joint_action(rig.adapter))
    after = rig.adapter.step(joint_action(rig.adapter))

    assert not failed.ok and failed.error.code is ErrorCode.ADAPTER_FAILED
    assert dict(failed.error.details) == {"fault": kind, "exception_type": "OSError"}
    assert not failed.error.recoverable and failed.observation is None
    lifecycle = rig.adapter.lifecycle
    assert lifecycle.termination_reason is TerminationReason.HOST_FAULT
    assert after.truncated and after.error.details["reason"] == "host_fault"
    assert len(rig.env.actions) == 2 + sent
    assert tells_nothing_of_the_record(failed, after, rig.recorder.rows, lifecycle.events)
    failures = rig.adapter.host_failures
    assert (failures[0]["kind"], failures[0]["call"], failures[0]["message"]) == (kind, method, RECORD_TEXT)
    assert [event["fault"] for event in lifecycle.events if event["event"] == "host_fault"] == [kind] * len(
        failures
    )


def test_a_failed_record_is_told_in_the_public_record_by_its_kind_and_type_only(tmp_path):
    rig = Rig(tmp_path, settle=2)
    rig.reset()
    assert rig.adapter.step(joint_action(rig.adapter)).ok
    break_record(rig.sink, "on_step")

    rig.adapter.step(joint_action(rig.adapter))

    assert rig.recorder.events == [
        {
            "record": "event",
            "event": "host_fault",
            "fault": "host_record_failed",
            "exception_type": "OSError",
            "step_index": 1,
            "time_s": pytest.approx(0.05),
        }
    ]
    assert len(rig.adapter.host_failures) == 1


def test_a_public_record_that_stays_broken_is_counted_twice_and_told_once_to_the_program(tmp_path):
    rig = _monitored(tmp_path, says("cancel"), settle=2)
    break_record(rig.recorder, "on_event")

    failed = rig.adapter.step(joint_action(rig.adapter))

    assert dict(failed.error.details) == {"fault": "public_record_failed", "exception_type": "OSError"}
    # The request of the monitor, then the event that tells of the failure: neither could be written.
    assert [failure["row"]["event"] for failure in rig.adapter.host_failures] == ["monitor_request", "host_fault"]
    assert rig.recorder.events == []
    assert tells_nothing_of_the_record(failed, rig.recorder.rows, rig.adapter.lifecycle.events)


def test_a_record_that_fails_during_the_hold_ends_the_episode_and_leaves_no_action_open(tmp_path):
    from support import DONE

    rig = _monitored(tmp_path, DONE, settle=2)
    break_record(rig.recorder, "on_step", lambda row: row["phase"] == "hold")

    failed = rig.adapter.step(joint_action(rig.adapter))

    lifecycle = rig.adapter.lifecycle
    assert dict(failed.error.details) == {"fault": "public_record_failed", "exception_type": "OSError"}
    assert lifecycle.termination_reason is TerminationReason.HOST_FAULT
    assert lifecycle.declaration == "unknown"
    assert lifecycle.current_action() is None
    assert len(rig.env.actions) == 2 + 1 + 1  # settle, the step, the first hold step
    assert tells_nothing_of_the_record(failed, rig.recorder.rows, lifecycle.events)


@pytest.mark.parametrize(
    ("receiver", "when", "kind"),
    [
        ("sink", lambda row: row["source"] == "episode", "host_record_failed"),
        ("recorder", lambda row: True, "public_record_failed"),
    ],
    ids=["host_reset_row", "public_reset_row"],
)
def test_a_reset_whose_record_cannot_be_written_opens_no_episode(tmp_path, receiver, when, kind):
    rig = Rig(tmp_path)
    break_record(getattr(rig, receiver), "on_reset", when)

    with pytest.raises(HostFault) as caught:
        rig.reset()

    fault = caught.value
    assert (fault.kind, fault.exception_type) == (kind, "OSError")
    assert fault.__cause__ is None and fault.__context__ is None
    assert tells_nothing_of_the_record(fault, fault.args, rig.recorder.rows)
    with pytest.raises(RuntimeError, match="no episode"):
        rig.adapter.step(None)
    (failure,) = rig.adapter.host_failures
    assert (failure["kind"], failure["call"], failure["message"]) == (kind, "on_reset", RECORD_TEXT)


def test_a_host_record_that_fails_while_the_scene_settles_opens_no_episode(tmp_path):
    rig = Rig(tmp_path, settle=2)
    break_record(rig.sink, "on_step", lambda row: row["step"] == 2)

    with pytest.raises(HostFault):
        rig.reset()

    with pytest.raises(RuntimeError, match="no episode"):
        rig.adapter.step(None)
    (failure,) = rig.adapter.host_failures
    assert (failure["call"], failure["row"]["step"]) == ("on_step", 2)


def test_the_failed_records_of_the_gate_and_of_the_adapter_are_kept_in_one_list_over_the_resets(tmp_path):
    rig = Rig(tmp_path, settle=2)
    rig.reset()
    break_record(rig.recorder, "on_step")  # written by the adapter
    rig.adapter.step(joint_action(rig.adapter))
    rig.reset(seed=2)
    break_record(rig.sink, "on_step")  # written by the gate, before the adapter sees the step

    rig.adapter.step(joint_action(rig.adapter))

    assert [(failure["kind"], failure["call"]) for failure in rig.adapter.host_failures] == [
        ("public_record_failed", "on_step"),
        ("host_record_failed", "on_step"),
    ]


# ------------------------------------------------------------ what the native calls print
def test_what_the_native_calls_print_stays_with_the_host_from_creation_to_close(tmp_path, capsys):
    rig = Rig(tmp_path, settle=2, env_options={"chatter": CHATTER})

    rig.reset()
    rig.adapter.step(joint_action(rig.adapter))
    rig.adapter.record_final_evaluation()
    rig.adapter.close()

    assert capsys.readouterr() == ("", "")
    assert [(row["call"], row["step"]) for row in rig.sink.outputs] == [
        ("create", None),
        ("seed", None),
        ("reset", None),
        ("set_init_state", None),
        ("step", 1),
        ("step", 2),
        ("step", 3),
        ("check_success", None),
        ("close", None),
    ]
    created = rig.sink.outputs[0]
    assert (created["stdout"], created["stderr"]) == (f"{CHATTER} [create]\n", f"{CHATTER} [create] on stderr\n")
    assert CHATTER not in repr(rig.recorder.rows)


def test_creation_output_that_cannot_be_recorded_opens_no_episode_and_closes_the_environment(tmp_path, capsys):
    rig = Rig(tmp_path, env_options={"chatter": CHATTER})
    break_record(rig.sink, "on_output", lambda row: row["call"] == "create")

    with pytest.raises(HostFault) as caught:
        rig.reset()

    fault = caught.value
    assert (fault.kind, fault.exception_type) == ("host_record_failed", "OSError")
    assert tells_nothing_of_the_record(fault, fault.args)
    assert capsys.readouterr() == ("", "")
    assert rig.env.closed and rig.env.actions == []
    assert [row["call"] for row in rig.sink.outputs] == ["close"]
    with pytest.raises(RuntimeError, match="no episode"):
        rig.adapter.step(None)
    (failure,) = rig.adapter.host_failures
    assert (failure["call"], failure["row"]["call"]) == ("on_output", "create")


def test_an_environment_with_another_horizon_is_closed_and_what_it_printed_stays_with_the_host(tmp_path, capsys):
    rig = Rig(tmp_path, budget=60, native_horizon=1000, env_options={"chatter": CHATTER})

    with pytest.raises(RuntimeError, match="horizon"):
        rig.reset()

    assert capsys.readouterr() == ("", "")
    assert [row["call"] for row in rig.sink.outputs] == ["create", "close"]
    assert rig.env.closed


def test_a_close_that_fails_does_not_hide_why_the_environment_was_given_up(tmp_path):
    rig = Rig(tmp_path, budget=60, native_horizon=1000, env_options={"close_error": NATIVE_TEXT})

    with pytest.raises(RuntimeError, match="horizon") as caught:
        rig.reset()

    assert caught.value.__context__ is None and NATIVE_TEXT not in str(caught.value)
    assert rig.env.closed
    (fault,) = rig.sink.faults
    assert (fault["kind"], fault["exception_type"], fault["message"]) == (
        "native_close_failed",
        "RuntimeError",
        NATIVE_TEXT,
    )
    assert NATIVE_TEXT in fault["native_traceback"]
    assert rig.adapter.host_failures == ()


# ------------------------------------------------------------ events written by the host
def test_an_event_of_the_host_is_stamped_with_the_step_and_the_public_time(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    assert rig.adapter.step(joint_action(rig.adapter, delta=0.01)).ok

    rig.adapter.record_event("run_note", {"what": "manifest", "count": 2})

    assert rig.recorder.rows[-1] == {
        "record": "event",
        "event": "run_note",
        "what": "manifest",
        "count": 2,
        "step_index": 1,
        "time_s": rig.adapter.current_time_s,
    }
    assert rig.adapter.current_time_s > 0.0


def test_an_event_cannot_be_recorded_when_no_episode_is_open(tmp_path):
    rig = Rig(tmp_path)

    with pytest.raises(RuntimeError, match="no episode is open"):
        rig.adapter.record_event("run_note")

    assert rig.recorder.rows == []


@pytest.mark.parametrize("name", ["record", "event", "step_index", "time_s"])
def test_an_event_cannot_replace_its_name_or_its_stamp(tmp_path, name):
    rig = Rig(tmp_path)
    rig.reset()
    rows = len(rig.recorder.rows)

    with pytest.raises(ValueError, match=name):
        rig.adapter.record_event("run_note", {name: 0})

    assert len(rig.recorder.rows) == rows
    assert not rig.adapter.lifecycle.terminated


def test_an_event_that_cannot_be_recorded_ends_the_episode(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    break_record(rig.recorder, "on_event")

    with pytest.raises(HostFault) as fault:
        rig.adapter.record_event("run_note")

    assert (fault.value.kind, fault.value.exception_type) == ("public_record_failed", "OSError")
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.HOST_FAULT
    assert tells_nothing_of_the_record(str(fault.value))


# ------------------------------------------------------- the origin of a tool call of the program
def test_the_origin_of_a_tool_call_is_a_public_row_with_the_index_of_the_call(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    assert rig.adapter.step(joint_action(rig.adapter, delta=0.01)).ok

    # As the broker tells it: the functions of the program on the stack, outermost first, each with its line.
    rig.adapter.serving_call(3, "move_to_pose", (("press_execute", 41), ("turn", 12)))

    assert rig.adapter.call_index == 3
    assert rig.recorder.events == [
        {
            "record": "event",
            "event": "call_origin",
            "call_index": 3,
            "tool": "move_to_pose",
            "by": [["press_execute", 41], ["turn", 12]],
            "step_index": 1,
            "time_s": rig.adapter.current_time_s,
        }
    ]
    # What the host does for that call is stamped with the same index.
    assert rig.adapter.step(joint_action(rig.adapter, delta=0.01)).ok
    assert [row["call_index"] for row in rig.recorder.steps] == [None, 3]


def test_a_call_from_the_top_level_of_the_source_writes_no_origin(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    rows = len(rig.recorder.rows)

    rig.adapter.serving_call(0, "get_observation")
    rig.adapter.serving_call(1, "get_observation", ())

    assert rig.adapter.call_index == 1
    rig.adapter.serving_call(None, None, ())  # the program has ended
    assert rig.adapter.call_index is None and len(rig.recorder.rows) == rows


def test_no_origin_is_written_while_no_episode_is_open(tmp_path):
    rig = Rig(tmp_path)

    rig.adapter.serving_call(0, "get_observation", (("look", 3),))

    assert rig.adapter.call_index == 0 and rig.recorder.rows == []


def test_an_origin_that_cannot_be_recorded_ends_the_episode_and_is_not_raised_to_whoever_told_it(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    break_record(rig.recorder, "on_event")

    rig.adapter.serving_call(0, "move_to_joints", (("reach", 7),))

    assert rig.adapter.call_index == 0
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.HOST_FAULT
    (failure,) = rig.adapter.host_failures
    assert (failure["kind"], failure["row"]["event"]) == ("public_record_failed", "call_origin")
    after = rig.adapter.step(joint_action(rig.adapter))  # the tool that is served for the call says so
    assert after.truncated and after.error.details["reason"] == "host_fault"
    assert tells_nothing_of_the_record(after, rig.recorder.rows, rig.adapter.lifecycle.events)
