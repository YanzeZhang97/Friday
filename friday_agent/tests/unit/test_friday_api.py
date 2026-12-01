"""The public API of one episode: every motion tool is one action behind the lifecycle gate."""

from __future__ import annotations

import inspect
from collections.abc import Mapping

import numpy as np
import pytest
from cap_harness.api import CapApi
from cap_harness.contracts import ExecutionStatus, StepResult
from cap_harness.errors import ErrorCode

from friday_agent.adapters.libero_gated import REQUEST_EVENT_DEPTH, REQUEST_EVENT_TEXT, REQUEST_EVENTS
from friday_agent.api import MOTION_TOOLS, UPSTREAM_MOTION_TOOLS, FridayApi, tool_registry
from friday_agent.isolation import wire
from friday_agent.isolation.planner import ToolGate
from support import (
    DONE,
    Counting,
    Rig,
    Scripted,
    break_record,
    fingerprint,
    joint_action,
    says,
    tells_nothing_of_the_record,
    trajectory,
    valid_spec,
)

NAME = "joint_progress"
NATIVE_TEXT = "cabinet_drawer_joint out of range at 0.31"


def _target(rig, delta: float) -> np.ndarray:
    """The measured joints plus ``delta`` on the first joint: four control steps per 0.02 rad, at the pace of a path
    that is sent (0.005 rad a step from framework 0.34.0; the tests asked 0.05 rad while the servo took 0.0125 a step)."""
    target = np.array(rig.adapter.get_robot_state().joint_positions["primary"], dtype=np.float64)
    target[0] += delta
    return target


def _open(tmp_path, **options):
    rig = Rig(tmp_path, **options)
    rig.reset()
    return rig, rig.api()


def _monitored(tmp_path, *outputs, **options):
    """An open episode with one declared monitor that answers from a script."""
    rig = Rig(tmp_path, monitors=[(valid_spec(), Scripted(*outputs))], **options)
    rig.reset()
    return rig, rig.api()


def _plain(value):
    """Nested read-only mappings as plain dictionaries and sequences as lists, for comparison."""
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value


def _judged(step: int, goal: str = "not_supported") -> dict:
    """The judgement behind a request of the scripted monitor, as the request is told with it."""
    statuses = {"goal_status": goal, "progress_status": "opening"}
    return {"judged_at_step": step, **statuses, "deviation_events": []}


def _calls(rig, api) -> dict:
    """One ordinary call of every motion tool."""
    state = rig.adapter.get_robot_state()
    measured = np.array(state.joint_positions["primary"], dtype=np.float64)
    return {
        "step": lambda: api.step(joint_action(rig.adapter)),
        "execute_trajectory": lambda: api.execute_trajectory(trajectory(rig.adapter)),
        "set_gripper": lambda: api.set_gripper(0.0),
        "set_grippers": lambda: api.set_grippers({"primary": 0.0}),
        "move_to_joints": lambda: api.move_to_joints(measured),
        "move_to_pose": lambda: api.move_to_pose(state.end_effector_poses["primary"]),
        "move_synchronized": lambda: api.move_synchronized({"primary": measured}),
        "open_gripper": lambda: api.open_gripper(),
        "close_gripper": lambda: api.close_gripper(),
        "go_home": lambda: api.go_home(),
        "execute_release": lambda: api.execute_release(None),  # Friday's own (framework 0.35.0); nothing was checked here
    }


def test_each_tool_call_is_one_action_named_in_the_public_record(tmp_path):
    rig, api = _open(tmp_path)

    moved = api.move_to_joints(_target(rig, 0.02))
    homed = api.go_home()

    assert moved.ok and moved.steps_executed == 4
    assert homed.ok and homed.steps_executed == 4
    # go_home calls move_to_joints, which calls step: one action, named after the tool called.
    assert [row["action"] for row in rig.recorder.steps] == ["move_to_joints"] * 4 + ["go_home"] * 4
    assert rig.adapter.lifecycle.current_action() is None


def test_the_api_is_built_on_a_gated_adapter_with_an_open_episode(tmp_path):
    rig = Rig(tmp_path)

    with pytest.raises(RuntimeError, match="no episode is open"):
        FridayApi(rig.adapter)
    with pytest.raises(TypeError, match="GatedLiberoAdapter"):
        FridayApi(object())


def test_the_api_takes_no_upstream_recorder(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()

    with pytest.raises(TypeError, match="recorder"):
        FridayApi(rig.adapter, recorder=object())


def test_every_tool_registered_as_control_or_execution_is_a_motion_tool(tmp_path):
    _, api = _open(tmp_path)

    registry = api.register_tools(tool_registry())

    sending = {spec.name for spec in registry.all_specs() if spec.capability in ("control", "execution")}
    assert sending == set(MOTION_TOOLS) and len(MOTION_TOOLS) == 11  # upstream's ten, and the release that was checked (framework 0.35.0)


def test_a_cancellation_inside_a_tool_ends_it_and_is_reported_in_its_result(tmp_path):
    rig, api = _monitored(tmp_path, *[says()] * 5, says("cancel"), says())
    assert api.move_to_joints(_target(rig, 0.02)).ok  # four steps away from home

    result = api.go_home()

    assert not result.ok and result.status is ExecutionStatus.CANCELLED
    assert not result.truncated and not result.terminated
    assert result.error.code is ErrorCode.CANCELLED and result.error.recoverable
    assert _plain(result.error.details) == {
        "reason": f"cancel:{NAME}",
        "action": "go_home",
        "action_completed": False,
        "monitor_request": {"request": "cancel", "monitor": NAME, **_judged(6)},
    }
    assert result.steps_executed == 2  # the step the monitor objected to was sent, the next was not
    assert len(rig.env.actions) == 2 + 4 + 2
    assert result.final_observation.timestamp_s == rig.recorder.steps[-1]["time_s"]
    assert not rig.adapter.lifecycle.terminated
    assert api.go_home().ok  # a new action passes the gate


def test_a_cancelled_action_is_told_what_the_monitor_said_it_saw(tmp_path):
    raised = ({"event": "bottle_moved", "moved_m": 0.04, "from": (0.1, 0.2)}, "stalled")
    saw = says("cancel", deviation_events=raised, progress_status="no_significant_motion")
    rig, api = _monitored(tmp_path, says(), saw, says())

    result = api.move_to_joints(_target(rig, 0.02))

    assert not result.ok and result.error.code is ErrorCode.CANCELLED and result.steps_executed == 2
    asked = result.error.details["monitor_request"]
    assert _plain(asked) == {
        "request": "cancel",
        "monitor": NAME,
        "judged_at_step": 2,
        "goal_status": "not_supported",
        "progress_status": "no_significant_motion",
        "deviation_events": [{"event": "bottle_moved", "moved_m": 0.04, "from": [0.1, 0.2]}, "stalled"],
    }
    # As a program reads it: an event that is a mapping is one, and nothing of it can be changed.
    first, second = asked["deviation_events"]
    assert (first["event"], first["moved_m"], second) == ("bottle_moved", 0.04, "stalled")
    with pytest.raises(TypeError):
        first["event"] = "changed"
    # And it is a value that crosses to the process of the program as it is.
    crossed = wire.unpack(wire.pack(result))
    assert _plain(crossed.error.details["monitor_request"]) == _plain(asked)


def test_a_request_made_on_the_last_step_of_a_tool_still_reaches_the_program(tmp_path):
    rig, api = _monitored(tmp_path, *[says()] * 3, says("recover", recovery="stalled"), says())

    result = api.move_to_joints(_target(rig, 0.02))  # converges on its fourth step

    assert not result.ok and result.error.code is ErrorCode.CANCELLED
    assert _plain(result.error.details) == {
        "reason": "recover:retreat_and_retry",
        "action": "move_to_joints",
        "action_completed": True,
        "monitor_request": {
            "request": "recover",
            "monitor": NAME,
            "recovery": "retreat_and_retry",
            "granted": True,
            **_judged(4),
        },
    }
    assert result.steps_executed == 4
    assert result.final_errors["primary"] == pytest.approx(0.0, abs=1e-9)


def test_a_tool_cut_short_by_the_budget_is_truncated_and_never_terminated(tmp_path):
    rig, api = _open(tmp_path, budget=5, settle=2)

    result = api.move_to_joints(_target(rig, 0.02))

    assert not result.ok and result.truncated and not result.terminated
    assert result.status is ExecutionStatus.TRUNCATED
    assert result.error.code is ErrorCode.TRUNCATED and not result.error.recoverable
    assert _plain(result.error.details) == {
        "reason": "step_budget",
        "action": "move_to_joints",
        "action_completed": False,
    }
    assert result.steps_executed == 3 and result.final_observation is not None
    assert len(rig.env.actions) == 5


def test_a_tool_that_ends_on_the_last_step_of_the_budget_succeeds(tmp_path):
    rig, api = _open(tmp_path, budget=6, settle=2)

    result = api.move_to_joints(_target(rig, 0.02))

    assert result.ok and result.steps_executed == 4 and not result.truncated
    assert not rig.adapter.lifecycle.terminated  # no step was refused


@pytest.mark.parametrize("name", MOTION_TOOLS)
def test_after_the_end_of_the_episode_every_motion_tool_reports_it_and_sends_nothing(tmp_path, name):
    rig, api = _open(tmp_path)
    call = _calls(rig, api)[name]
    rig.adapter.terminate_external()
    sent = len(rig.env.actions)

    result = call()

    assert not result.ok and result.truncated and not result.terminated
    assert result.error.code is ErrorCode.TRUNCATED
    assert result.error.details["reason"] == "external"
    assert len(rig.env.actions) == sent
    if name != "step":
        assert result.steps_executed == 0
        assert (result.error.details["action"], result.error.details["action_completed"]) == (name, False)


def test_a_native_fault_inside_a_tool_ends_the_episode_without_the_native_text(tmp_path):
    rig, api = _open(tmp_path, settle=2, env_options={"fail_at_step": 4, "fail_message": NATIVE_TEXT})

    result = api.move_to_joints(_target(rig, 0.02))

    assert not result.ok and result.truncated
    assert _plain(result.error.details) == {
        "reason": "native_fault",
        "action": "move_to_joints",
        "action_completed": False,
        "action_error": {
            "code": "adapter_failed",
            "message": "the native control step failed",
            "details": {"fault": "native_step_failed", "exception_type": "RuntimeError"},
        },
    }
    assert result.steps_executed == 1
    # The task sentence names the cabinet and is public; the native message is not.
    assert "cabinet_drawer_joint" not in repr(result) and "out of range" not in repr(result)
    assert NATIVE_TEXT in rig.sink.faults[0]["message"]


def test_a_record_that_fails_inside_a_tool_ends_the_episode_without_the_text_of_the_record(tmp_path):
    rig, api = _open(tmp_path, settle=2)
    break_record(rig.recorder, "on_step", lambda row: row["step_index"] == 2)

    result = api.move_to_joints(_target(rig, 0.02))

    assert not result.ok and result.truncated and not result.terminated
    assert result.error.code is ErrorCode.TRUNCATED and not result.error.recoverable
    assert _plain(result.error.details) == {
        "reason": "host_fault",
        "action": "move_to_joints",
        "action_completed": False,
        "action_error": {
            "code": "adapter_failed",
            "message": "the public record of the episode could not be written",
            "details": {"fault": "public_record_failed", "exception_type": "OSError"},
        },
    }
    # The second step of the tool was sent; its record failed, so it is not counted as executed.
    assert result.steps_executed == 1
    assert len(rig.env.actions) == 2 + 2
    assert tells_nothing_of_the_record(result, rig.recorder.steps, rig.recorder.events)
    assert [failure["call"] for failure in rig.adapter.host_failures] == ["on_step"]
    assert not api.go_home().ok and len(rig.env.actions) == 2 + 2  # nothing is sent after it


def test_a_confirmed_declaration_inside_a_tool_ends_the_episode_and_names_the_outcome(tmp_path):
    rig, api = _monitored(tmp_path, says(), DONE)

    result = api.move_to_joints(_target(rig, 0.02))

    assert not result.ok and result.truncated
    assert _plain(result.error.details) == {
        "reason": "declared_done",
        "action": "move_to_joints",
        "action_completed": False,
        "monitor_request": {
            "request": "declare_done",
            "monitor": NAME,
            "outcome": "confirmed",
            "hold_steps_sent": 2,
            **_judged(2, goal="supported"),
        },
    }
    assert result.steps_executed == 2  # the tool's own commands; the hold is the adapter's
    assert len(rig.env.actions) == 2 + 2 + 2  # settle, two steps of the tool, the hold
    assert result.final_observation.timestamp_s == rig.recorder.steps[-1]["time_s"]  # after the hold
    assert rig.adapter.lifecycle.declaration == "done"


def test_a_result_that_carries_the_end_flag_of_the_simulator_is_not_passed_on(tmp_path, monkeypatch):
    rig, api = _open(tmp_path)
    observation = rig.adapter.get_observation()
    leaking = StepResult(ok=True, observation=observation, terminated=True)
    monkeypatch.setattr(rig.adapter, "step", lambda action: leaking)  # as if the gate were bypassed

    with pytest.raises(RuntimeError, match="behind the gate"):
        api.move_to_joints(_target(rig, 0.02))

    assert rig.adapter.lifecycle.current_action() is None


# ------------------------------------------------------------------ a single step as an action
def test_a_step_on_which_the_episode_ends_is_sent_and_says_that_it_was_the_last(tmp_path):
    rig, api = _monitored(tmp_path, says("stop_unknown", goal="unknown"))

    last = api.step(joint_action(rig.adapter))
    after = api.step(joint_action(rig.adapter))

    assert last.ok and last.observation is not None
    assert last.truncated and not last.terminated
    assert last.diagnostics["episode_end"] == "stop_unknown"
    assert last.diagnostics["monitor_request"]["request"] == "stop_unknown"
    assert not after.ok and after.truncated and after.diagnostics["episode_end"] == "stop_unknown"
    assert len(rig.env.actions) == 2 + 1


def test_a_step_that_uses_the_last_of_the_budget_is_an_ordinary_step(tmp_path):
    rig, api = _open(tmp_path, budget=3, settle=2)

    last = api.step(joint_action(rig.adapter))
    after = api.step(joint_action(rig.adapter))

    assert last.ok and not last.truncated and "episode_end" not in last.diagnostics
    assert after.truncated and after.error.details["reason"] == "step_budget"
    assert after.diagnostics["episode_end"] == "step_budget"


def test_a_failed_native_step_tells_that_the_episode_is_over(tmp_path):
    rig, api = _open(tmp_path, settle=2, env_options={"fail_at_step": 3, "fail_message": NATIVE_TEXT})

    failed = api.step(joint_action(rig.adapter))

    assert not failed.ok and failed.error.code is ErrorCode.ADAPTER_FAILED
    assert failed.truncated and failed.diagnostics["episode_end"] == "native_fault"
    assert "cabinet_drawer_joint" not in repr(failed) and "out of range" not in repr(failed)


def test_a_single_step_whose_host_record_fails_tells_that_the_episode_is_over(tmp_path):
    rig, api = _open(tmp_path, settle=2)
    break_record(rig.sink, "on_step")

    failed = api.step(joint_action(rig.adapter))
    after = api.step(joint_action(rig.adapter))

    assert not failed.ok and failed.error.code is ErrorCode.ADAPTER_FAILED and not failed.error.recoverable
    assert failed.error.message == "a host-side record of the episode could not be written"
    assert _plain(failed.error.details) == {"fault": "host_record_failed", "exception_type": "OSError"}
    assert failed.truncated and not failed.terminated
    assert failed.diagnostics["episode_end"] == "host_fault"
    assert not after.ok and after.truncated and after.diagnostics["episode_end"] == "host_fault"
    assert len(rig.env.actions) == 2 + 1  # the step whose record failed was sent, the next was not
    assert tells_nothing_of_the_record(failed, after, rig.recorder.steps, rig.recorder.events)


def test_a_cancel_request_on_a_single_step_is_told_in_its_result_and_the_next_step_passes(tmp_path):
    rig, api = _monitored(tmp_path, says("cancel"), says())

    asked = api.step(joint_action(rig.adapter))
    following = api.step(joint_action(rig.adapter))

    assert asked.ok and not asked.truncated
    told = _plain(asked.diagnostics["monitor_request"])
    assert told == {"request": "cancel", "monitor": NAME, **_judged(1)}
    assert following.ok and "monitor_request" not in following.diagnostics


def test_the_gate_of_the_planner_reads_how_the_episode_ended_from_the_results_of_the_motion_tools(tmp_path):
    rig, api = _open(tmp_path, budget=5, settle=2)
    cut_short = api.move_to_joints(_target(rig, 0.02))  # an action names the reason in its error
    gate = ToolGate()
    gate.after("move_to_joints", cut_short)
    assert cut_short.truncated and (gate.over, gate.ended) == (True, "step_budget")

    rig, api = _monitored(tmp_path, says("stop_unknown", goal="unknown"))
    last = api.step(joint_action(rig.adapter))  # a step that was sent: it carries no error
    after = api.step(joint_action(rig.adapter))  # and one that was not
    for result in (last, after):
        gate = ToolGate()
        gate.after("step", result)
        assert result.truncated and (gate.over, gate.ended) == (True, "stop_unknown")


def test_a_step_result_with_the_end_flag_of_the_simulator_is_not_passed_on(tmp_path, monkeypatch):
    rig, api = _open(tmp_path)
    observation = rig.adapter.get_observation()
    leaking = StepResult(ok=True, observation=observation, terminated=True)
    monkeypatch.setattr(rig.adapter, "step", lambda action: leaking)  # as if the gate were bypassed

    with pytest.raises(RuntimeError, match="behind the gate"):
        api.step(joint_action(rig.adapter))

    assert rig.adapter.lifecycle.current_action() is None


# ----------------------------------------------------------------------------- the step budget
def test_the_task_context_tells_the_step_budget_and_what_is_left_of_it(tmp_path):
    rig, api = _open(tmp_path, budget=60, settle=2)

    before = api.get_task_context()
    api.move_to_joints(_target(rig, 0.02))
    after = api.get_task_context()

    def budget(context):
        return tuple(
            context.metadata[key]
            for key in ("episode_max_steps", "episode_steps_used", "episode_steps_remaining")
        )

    assert budget(before) == (60, 2, 58)  # the settle steps of the reset are charged
    assert budget(after) == (60, 6, 54)
    assert after.language == "open the middle drawer of the cabinet"
    assert "seed" not in after.metadata and "init_state_index" not in after.metadata


# ------------------------------------------------------------------------ one API, one episode
@pytest.mark.parametrize("name", [*MOTION_TOOLS, "get_task_context"])
def test_the_api_of_an_earlier_episode_refuses(tmp_path, name):
    rig, api = _open(tmp_path)
    calls = {**_calls(rig, api), "get_task_context": api.get_task_context}
    rig.reset(seed=2)
    sent = len(rig.env.actions)

    with pytest.raises(RuntimeError, match="earlier episode"):
        calls[name]()

    assert len(rig.env.actions) == sent
    assert rig.adapter.lifecycle.current_action() is None


def test_the_api_is_built_before_the_first_control_step_or_is_told_the_home(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    home = np.array(rig.adapter.get_robot_state().joint_positions["primary"], dtype=np.float64)
    assert rig.adapter.step(joint_action(rig.adapter, delta=0.05)).ok

    with pytest.raises(RuntimeError, match="home"):
        rig.api()

    api = rig.api(home_joint_positions=home)
    assert api.go_home().ok
    assert np.allclose(rig.adapter.get_robot_state().joint_positions["primary"], home, atol=0.01)


def test_an_exception_inside_a_tool_leaves_no_action_open(tmp_path, monkeypatch):
    rig, api = _open(tmp_path)

    def broken():
        raise RuntimeError("state unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(rig.adapter, "get_robot_state", broken)
        with pytest.raises(RuntimeError, match="state unavailable"):
            api.move_to_joints(np.zeros(7))

    assert rig.adapter.lifecycle.current_action() is None
    assert api.move_to_joints(_target(rig, 0.02)).ok
    # The later call is an action of its own, not a part of the one that raised.
    assert [row["action"] for row in rig.recorder.steps] == ["move_to_joints"] * 4


# --------------------------------------------------------------------- what a program is given
def test_the_overrides_keep_the_signatures_of_upstream_and_are_what_a_program_is_given(tmp_path):
    rig, api = _open(tmp_path)

    for name in (*UPSTREAM_MOTION_TOOLS, "get_task_context"):
        assert inspect.signature(getattr(FridayApi, name)) == inspect.signature(getattr(CapApi, name)), name

    registry = api.register_tools(tool_registry())
    result = registry.get("move_to_joints")(_target(rig, 0.02))

    assert result.ok
    assert [row["action"] for row in rig.recorder.steps] == ["move_to_joints"] * 4


def test_the_documentation_of_every_motion_tool_tells_what_the_lifecycle_adds(tmp_path):
    _, api = _open(tmp_path)

    registry = api.register_tools(tool_registry())

    for name in MOTION_TOOLS:
        documented = registry.get_spec(name).docstring
        assert "Friday" in documented and "truncated" in documented and "terminated" in documented, name
        upstream = inspect.getdoc(getattr(CapApi, name, None))  # a tool that is Friday's own has no text of upstream's
        if upstream:
            assert documented.startswith(upstream), name  # upstream's text is kept
        # What a request of a monitor carries, with the bounds of the events it is told with.
        words = ("monitor_request", "judged_at_step", "goal_status", "progress_status", "deviation_events")
        assert all(word in documented for word in words), name
        told = " ".join(documented.split())
        assert f"the first {REQUEST_EVENTS} at most" in told, name
        assert f"longer than {REQUEST_EVENT_TEXT} characters" in told, name
        assert f"more than {REQUEST_EVENT_DEPTH} levels deep" in told, name
    assert "cancelled" in registry.get_spec("go_home").docstring
    assert "episode_end" in registry.get_spec("step").docstring
    assert "episode_steps_remaining" in registry.get_spec("get_task_context").docstring


# ------------------------------------------------------------------------- hidden evaluation
def _episode(tmp_path, success_from_step):
    rig = Rig(
        tmp_path,
        monitors=[(valid_spec(), Counting())],
        env_options={"success_from_step": success_from_step},
    )
    rig.reset()
    api = rig.api()
    results = [
        api.move_to_joints(_target(rig, 0.02)),
        api.set_gripper(0.0),
        api.step(joint_action(rig.adapter, delta=0.01)),
        api.execute_trajectory(trajectory(rig.adapter)),
        api.go_home(),
        api.get_task_context(),
    ]
    rig.adapter.record_final_evaluation()
    return rig, results


def test_what_the_host_knows_about_success_changes_nothing_a_program_can_see(tmp_path):
    never, never_results = _episode(tmp_path, None)
    early, early_results = _episode(tmp_path, 3)

    assert fingerprint(early_results) == fingerprint(never_results)
    assert fingerprint(early.recorder.rows) == fingerprint(never.recorder.rows)
    assert fingerprint(early.adapter.lifecycle.events) == fingerprint(never.adapter.lifecycle.events)
    assert fingerprint(early.env.actions) == fingerprint(never.env.actions)
    # The host does see the difference.
    assert (early.sink.final["task_success"], never.sink.final["task_success"]) == (True, False)
    assert [row["done"] for row in early.sink.steps] != [row["done"] for row in never.sink.steps]


def test_a_recovery_that_is_not_granted_ends_the_episode_and_the_tool_says_so(tmp_path):
    rig, api = _monitored(tmp_path, says(), says("recover", recovery="stalled"), max_recoveries=0)

    result = api.move_to_joints(_target(rig, 0.02))

    assert not result.ok and result.truncated and result.status is ExecutionStatus.TRUNCATED
    assert _plain(result.error.details) == {
        "reason": "recovery_budget",
        "action": "move_to_joints",
        "action_completed": False,
        "monitor_request": {
            "request": "recover",
            "monitor": NAME,
            "recovery": "retreat_and_retry",
            "granted": False,
            **_judged(2),
        },
    }
    assert result.steps_executed == 2
    assert len(rig.env.actions) == 2 + 2
    assert rig.adapter.lifecycle.declaration == "unknown"
