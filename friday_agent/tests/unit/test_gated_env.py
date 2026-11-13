"""The gate between the native environment and whatever runs an episode."""

from __future__ import annotations

import sys

import numpy as np
import pytest

from friday_agent.adapters.fake import FakeNativeEnv, MemoryHostSink
from friday_agent.adapters.libero_runtime import GatedNativeEnv, HostFault, NativeFault
from friday_agent.lifecycle import EpisodeLifecycle, LifecycleLimits, StepRefused, TerminationReason
from friday_agent.public_feedback import public_observation_keys
from support import RECORD_TEXT, break_record, tells_nothing_of_the_record

CAMERAS = ("agentview", "robot0_eye_in_hand")
HOLD = np.zeros(8)
CHATTER = "cabinet_drawer_joint at 0.31"


def _lifecycle(budget: int = 50) -> EpisodeLifecycle:
    lifecycle = EpisodeLifecycle(
        LifecycleLimits(
            step_budget=budget, native_horizon=budget, settle_steps=0, wall_clock_s=None, max_recoveries=1
        )
    )
    lifecycle.start_episode()
    return lifecycle


def _gated(env: FakeNativeEnv | None = None, *, budget: int = 50):
    env = env if env is not None else FakeNativeEnv()
    sink = MemoryHostSink()
    lifecycle = _lifecycle(budget)
    gated = GatedNativeEnv(env, camera_names=CAMERAS, sink=sink, lifecycle=lambda: lifecycle)
    gated.reset()
    return gated, env, sink, lifecycle


def _told(sink: MemoryHostSink) -> list[tuple]:
    return [(row["call"], row["step"], row["raised"]) for row in sink.outputs]


def test_a_step_returns_the_public_observation_and_no_score():
    gated, _, _, _ = _gated(FakeNativeEnv(success_from_step=1))

    observation, reward, done, info = gated.step(HOLD)

    assert set(observation) <= public_observation_keys(CAMERAS)
    assert "robot0_joint_pos" in observation
    assert (reward, done, info) == (0.0, False, {})


def test_the_host_sink_keeps_what_the_step_withheld():
    gated, _, sink, _ = _gated(FakeNativeEnv(success_from_step=2))

    gated.step(HOLD)
    gated.step(HOLD)

    assert [row["step"] for row in sink.steps] == [1, 2]
    assert [row["done"] for row in sink.steps] == [False, True]
    assert [row["reward"] for row in sink.steps] == [0.0, 1.0]
    assert sink.steps[1]["info"]["success"] is True
    assert "cabinet_drawer_joint_pos" in sink.steps[0]["withheld_observation"]


def test_steps_beyond_the_budget_never_reach_the_native_environment():
    gated, env, _, lifecycle = _gated(budget=3)
    for _ in range(3):
        gated.step(HOLD)

    for _ in range(2):
        with pytest.raises(StepRefused):
            gated.step(HOLD)

    assert len(env.actions) == 3
    assert lifecycle.termination_reason is TerminationReason.STEP_BUDGET


def test_a_native_exception_ends_the_episode_and_its_text_stays_with_the_host():
    env = FakeNativeEnv(fail_at_step=2, fail_message="cabinet_drawer_joint out of range at 0.31")
    gated, env, sink, lifecycle = _gated(env)
    gated.step(HOLD)

    with pytest.raises(NativeFault) as caught:
        gated.step(HOLD)

    fault = caught.value
    assert (fault.kind, fault.exception_type) == ("native_step_failed", "RuntimeError")
    assert "cabinet" not in str(fault)
    assert fault.__cause__ is None and fault.__context__ is None
    assert "cabinet_drawer_joint" in sink.faults[0]["message"]
    assert lifecycle.termination_reason is TerminationReason.NATIVE_FAULT
    assert (lifecycle.charged_steps, lifecycle.sent_steps) == (2, 1)
    with pytest.raises(StepRefused):
        gated.step(HOLD)
    assert len(env.actions) == 2


def test_a_malformed_native_result_is_a_fault():
    gated, _, sink, lifecycle = _gated(FakeNativeEnv(malformed_at_step=1))

    with pytest.raises(NativeFault) as caught:
        gated.step(HOLD)

    assert caught.value.kind == "malformed_native_result"
    assert sink.faults[0]["kind"] == "malformed_native_result"
    assert lifecycle.termination_reason is TerminationReason.NATIVE_FAULT


@pytest.mark.parametrize("name", ["check_success", "env", "sim_state", "reward", "done", "get_state"])
def test_only_the_listed_attributes_of_the_native_environment_exist(name):
    gated, env, _, _ = _gated()
    assert hasattr(env, "check_success")

    with pytest.raises(AttributeError):
        getattr(gated, name)


def test_the_geometry_view_answers_for_the_robot_and_the_declared_cameras_only():
    gated, env, _, _ = _gated()
    sim = gated.sim

    assert np.allclose(sim.data.get_body_xpos("robot0_base"), env.sim.data.xpos[0])
    assert np.allclose(sim.data.get_camera_xpos("agentview"), env.sim.data.get_camera_xpos("agentview"))
    assert sim.model.camera_name2id("robot0_eye_in_hand") == 1
    assert float(sim.model.stat.extent) == float(env.sim.model.stat.extent)
    assert np.allclose(sim.model.cam_fovy, env.sim.model.cam_fovy)
    with pytest.raises(PermissionError):
        sim.data.get_body_xpos("cabinet_drawer")
    with pytest.raises(PermissionError):
        sim.data.get_camera_xpos("frontview")
    with pytest.raises(PermissionError):
        sim.model.camera_name2id("frontview")
    for holder, name in ((sim.data, "qpos"), (sim.data, "xpos"), (sim.model, "body_name2id"), (sim, "get_state")):
        with pytest.raises(AttributeError):
            getattr(holder, name)


def test_reset_and_init_state_return_projected_observations_and_tell_the_host():
    env = FakeNativeEnv()
    sink = MemoryHostSink()
    gated = GatedNativeEnv(env, camera_names=CAMERAS, sink=sink, lifecycle=lambda: None)

    first = gated.reset()
    second = gated.set_init_state(np.full(3, 0.2))

    for observation in (first, second):
        assert set(observation) <= public_observation_keys(CAMERAS)
        assert "robot0_joint_pos" in observation
    assert [row["source"] for row in sink.resets] == ["reset", "set_init_state"]
    assert "cabinet_drawer_joint_pos" in sink.resets[1]["withheld_observation"]


def test_seed_action_spec_and_close_pass_through():
    gated, env, _, _ = _gated()

    gated.seed(7)
    low, high = gated.action_spec
    gated.close()

    assert env.seed_value == 7
    assert np.array_equal(low, env.action_spec[0]) and np.array_equal(high, env.action_spec[1])
    assert env.closed


def test_the_final_evaluation_is_written_for_the_host_and_returned_to_nobody():
    gated, _, sink, _ = _gated(FakeNativeEnv(success_from_step=1))
    gated.step(HOLD)

    assert gated.record_final_evaluation() is None

    assert sink.final == {"task_success": True, "native_steps": 1}


def test_what_native_calls_print_goes_to_the_host_sink_and_not_to_the_streams_of_the_caller(capsys):
    env = FakeNativeEnv(chatter=CHATTER, success_from_step=1)
    created = capsys.readouterr()  # the construction is not behind the gate here: the fake does print
    assert "[create]" in created.out and "[create]" in created.err
    sink = MemoryHostSink()
    lifecycle = _lifecycle()
    gated = GatedNativeEnv(env, camera_names=CAMERAS, sink=sink, lifecycle=lambda: lifecycle)
    streams = (sys.stdout, sys.stderr)

    gated.seed(3)
    gated.reset()
    gated.set_init_state(np.full(3, 0.2))
    gated.step(HOLD)
    gated.record_final_evaluation()
    gated.close()

    assert capsys.readouterr() == ("", "")
    assert sys.stdout is streams[0] and sys.stderr is streams[1]
    assert _told(sink) == [
        ("seed", None, None),
        ("reset", None, None),
        ("set_init_state", None, None),
        ("step", 1, None),
        ("check_success", None, None),
        ("close", None, None),
    ]
    assert sink.outputs[3]["stdout"] == f"{CHATTER} [step]\n"
    assert sink.outputs[3]["stderr"] == f"{CHATTER} [step] on stderr\n"
    assert sink.final == {"task_success": True, "native_steps": 1}
    assert env.seed_value == 3 and env.closed


def test_a_native_call_that_prints_nothing_writes_no_output_row():
    gated, _, sink, _ = _gated()

    gated.step(HOLD)
    gated.record_final_evaluation()

    assert sink.outputs == []


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_a_native_call_that_prints_on_one_stream_only_writes_its_output_row(stream, capsys):
    def warn(index):
        print(f"{CHATTER} [{index}]", file=getattr(sys, stream))

    gated, _, sink, _ = _gated(FakeNativeEnv(on_step=warn))

    gated.step(HOLD)

    silent = "stderr" if stream == "stdout" else "stdout"
    assert [(row["call"], row["step"]) for row in sink.outputs] == [("step", 1)]
    assert sink.outputs[0][stream] == f"{CHATTER} [1]\n" and sink.outputs[0][silent] == ""
    assert capsys.readouterr() == ("", "")


def test_what_a_failing_step_printed_is_kept_beside_its_fault(capsys):
    env = FakeNativeEnv(chatter=CHATTER, fail_at_step=1, fail_message="cabinet_drawer_joint out of range")
    gated, _, sink, lifecycle = _gated(env)
    sink.outputs.clear()
    capsys.readouterr()

    with pytest.raises(NativeFault):
        gated.step(HOLD)

    assert capsys.readouterr() == ("", "")
    assert _told(sink) == [("step", 1, "RuntimeError")]
    assert sink.outputs[0]["stdout"] == f"{CHATTER} [step]\n"
    assert [(row["kind"], row["step"]) for row in sink.faults] == [("native_step_failed", 1)]
    assert (lifecycle.charged_steps, lifecycle.sent_steps) == (1, 0)


class _ResetFails(FakeNativeEnv):
    def reset(self):
        print("placing the cabinet_drawer failed")
        raise RuntimeError("cabinet_drawer could not be placed")


def test_a_native_reset_that_prints_and_raises_keeps_the_text_and_passes_the_exception_to_the_host(capsys):
    sink = MemoryHostSink()
    gated = GatedNativeEnv(_ResetFails(), camera_names=CAMERAS, sink=sink, lifecycle=lambda: None)
    streams = (sys.stdout, sys.stderr)

    with pytest.raises(RuntimeError, match="could not be placed"):
        gated.reset()

    assert capsys.readouterr() == ("", "")
    assert sys.stdout is streams[0] and sys.stderr is streams[1]
    assert sink.outputs == [
        {
            "call": "reset",
            "step": None,
            "stdout": "placing the cabinet_drawer failed\n",
            "stderr": "",
            "raised": "RuntimeError",
        }
    ]
    assert sink.resets == []


@pytest.mark.parametrize(
    ("method", "env_options", "counters"),
    [
        ("on_step", {}, (1, 1)),
        ("on_output", {"chatter": CHATTER}, (1, 1)),
        ("on_fault", {"fail_at_step": 1, "fail_message": "cabinet_drawer_joint out of range"}, (1, 0)),
        ("on_fault", {"malformed_at_step": 1}, (1, 1)),
    ],
    ids=["step_row", "output_row", "fault_row_of_a_failed_step", "fault_row_of_a_malformed_result"],
)
def test_a_host_record_that_fails_in_a_step_ends_the_episode_and_its_text_stays_with_the_host(
    method, env_options, counters
):
    gated, env, sink, lifecycle = _gated(FakeNativeEnv(**env_options))
    break_record(sink, method)

    with pytest.raises(HostFault) as caught:
        gated.step(HOLD)

    fault = caught.value
    assert (fault.kind, fault.exception_type) == ("host_record_failed", "OSError")
    assert str(fault) == "host_record_failed: OSError"
    assert fault.__cause__ is None and fault.__context__ is None
    assert tells_nothing_of_the_record(fault, fault.args, lifecycle.events)
    assert "cabinet" not in repr((fault, lifecycle.events))
    assert lifecycle.termination_reason is TerminationReason.HOST_FAULT
    assert (lifecycle.charged_steps, lifecycle.sent_steps) == counters
    (failure,) = gated.host_failures
    assert (failure["call"], failure["exception_type"], failure["message"]) == (method, "OSError", RECORD_TEXT)
    assert RECORD_TEXT in failure["traceback"]
    assert failure["row"]["step"] == 1
    with pytest.raises(StepRefused):
        gated.step(HOLD)
    assert len(env.actions) == 1


def test_a_reset_record_that_fails_is_a_host_fault_without_its_text():
    sink = MemoryHostSink()
    gated = GatedNativeEnv(FakeNativeEnv(), camera_names=CAMERAS, sink=sink, lifecycle=lambda: None)
    break_record(sink, "on_reset")

    with pytest.raises(HostFault) as caught:
        gated.reset()

    fault = caught.value
    assert (fault.kind, fault.exception_type) == ("host_record_failed", "OSError")
    assert fault.__cause__ is None and fault.__context__ is None
    assert tells_nothing_of_the_record(fault, fault.args)
    (failure,) = gated.host_failures
    assert (failure["call"], failure["message"]) == ("on_reset", RECORD_TEXT)
    assert failure["row"]["source"] == "reset"


def test_a_final_record_that_fails_is_a_host_fault_and_latches_the_episode():
    gated, _, sink, lifecycle = _gated(FakeNativeEnv(success_from_step=1))
    gated.step(HOLD)
    break_record(sink, "on_final")

    with pytest.raises(HostFault) as caught:
        gated.record_final_evaluation()

    assert tells_nothing_of_the_record(caught.value, lifecycle.events)
    assert lifecycle.termination_reason is TerminationReason.HOST_FAULT
    assert sink.final is None
    (failure,) = gated.host_failures
    assert failure["row"] == {"task_success": True, "native_steps": 1}


def test_an_output_record_that_fails_wins_over_the_exception_of_the_native_call():
    sink = MemoryHostSink()
    gated = GatedNativeEnv(_ResetFails(), camera_names=CAMERAS, sink=sink, lifecycle=lambda: None)
    break_record(sink, "on_output")

    with pytest.raises(HostFault) as caught:
        gated.reset()

    fault = caught.value
    assert fault.__cause__ is None and fault.__context__ is None
    assert tells_nothing_of_the_record(fault, fault.args)
    assert "cabinet" not in repr((fault, fault.args))
    (failure,) = gated.host_failures
    assert (failure["call"], failure["row"]["call"], failure["row"]["raised"]) == ("on_output", "reset", "RuntimeError")


def test_the_gate_writes_its_failed_records_into_the_list_it_is_given():
    shared: list = []
    sink = MemoryHostSink()
    gated = GatedNativeEnv(
        FakeNativeEnv(), camera_names=CAMERAS, sink=sink, lifecycle=lambda: None, failures=shared
    )
    break_record(sink, "on_reset")

    with pytest.raises(HostFault):
        gated.reset()

    assert [failure["call"] for failure in shared] == ["on_reset"]
    assert gated.host_failures == tuple(shared)
