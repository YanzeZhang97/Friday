"""What the gated adapter does with the judgements of the declared monitors."""

from __future__ import annotations

import json

import numpy as np
import pytest
from cap_harness.errors import ErrorCode

from friday_agent.adapters.libero_gated import REQUEST_EVENT_DEPTH, REQUEST_EVENT_TEXT, REQUEST_EVENTS
from friday_agent.features import FeatureHost
from friday_agent.lifecycle import TerminationReason
from support import DONE, Rig, Scripted, joint_action, says, valid_spec
from test_features import LIMITS, Tools
from test_features import _spec as feature_spec

NAME = "joint_progress"


def _rig(tmp_path, *outputs, **options):
    monitor = Scripted(*outputs)
    rig = Rig(tmp_path, monitors=[(valid_spec(), monitor)], **options)
    rig.reset()
    return rig, monitor


def _step(rig, **command):
    return rig.adapter.step(joint_action(rig.adapter, **command))


def _judged(step: int, goal: str = "not_supported") -> dict:
    """The judgement behind a request of the scripted monitor, as the request is told with it."""
    return {"judged_at_step": step, "goal_status": goal, "progress_status": "opening", "deviation_events": []}


def test_the_monitors_judge_every_action_step_and_their_rows_are_public(tmp_path):
    rig, monitor = _rig(tmp_path, says())

    with rig.adapter.lifecycle.action("servo"):
        for _ in range(3):
            assert _step(rig, delta=0.01, gripper=0.0).ok

    assert len(monitor.calls) == 3  # not during the two settle steps
    rows = rig.recorder.monitors
    assert [row["step_index"] for row in rows] == [1, 2, 3]
    assert all(row["monitor"] == NAME and row["spec_hash"] == valid_spec().content_hash() for row in rows)
    assert all(row["request"] == "continue" and row["goal_status"] == "not_supported" for row in rows)
    assert all(row["forced"] is False for row in rows)
    first = monitor.calls[0]
    assert len(first["observation"]["inputs"]["robot.joint_positions"]) == 7
    assert first["intent"]["action"] == "servo" and len(first["intent"]["joint_target"]) == 7
    assert first["intent"]["gripper_target"] == 0.0
    assert first["receipt"] == {"ok": True, "step_index": 1, "time_s": 0.05, "steps_remaining": 57}


def test_a_cancel_request_stops_the_action_in_flight_and_a_new_action_passes(tmp_path):
    rig, _ = _rig(tmp_path, says(), says("cancel"), says())

    with rig.adapter.lifecycle.action("servo"):
        first = _step(rig)
        second = _step(rig)
        third = _step(rig)
    with rig.adapter.lifecycle.action("retreat"):
        fourth = _step(rig)

    assert first.ok and "monitor_request" not in first.diagnostics
    assert second.ok
    assert dict(second.diagnostics["monitor_request"]) == {"request": "cancel", "monitor": NAME, **_judged(2)}
    assert not third.ok and third.error.code is ErrorCode.CANCELLED and not third.truncated
    assert third.error.details["reason"] == f"cancel:{NAME}"
    assert fourth.ok
    assert len(rig.env.actions) == 2 + 3  # settle, two steps of the servo, one of the retreat
    assert not rig.adapter.lifecycle.terminated
    assert [row["event"] for row in rig.recorder.events] == ["monitor_request"]


def test_an_observe_request_cancels_the_action_with_its_own_reason(tmp_path):
    rig, _ = _rig(tmp_path, says("observe"))

    with rig.adapter.lifecycle.action("servo"):
        _step(rig)
        refused = _step(rig)

    assert refused.error.code is ErrorCode.CANCELLED
    assert refused.error.details["reason"] == f"observe:{NAME}"


def test_a_recover_request_spends_a_recovery_and_names_the_declared_entry(tmp_path):
    rig, _ = _rig(tmp_path, says("recover", recovery="stalled"), max_recoveries=1)

    with rig.adapter.lifecycle.action("servo"):
        asked = _step(rig)
        refused = _step(rig)

    assert dict(asked.diagnostics["monitor_request"]) == {
        "request": "recover",
        "monitor": NAME,
        "recovery": "retreat_and_retry",
        "granted": True,
        **_judged(1),
    }
    assert refused.error.code is ErrorCode.CANCELLED
    assert refused.error.details["reason"] == "recover:retreat_and_retry"
    assert rig.adapter.lifecycle.recoveries_used == 1

    with rig.adapter.lifecycle.action("retreat_and_retry"):
        again = _step(rig)  # the monitor asks for a second recovery: none is left
        after = _step(rig)

    assert again.ok and again.diagnostics["monitor_request"]["granted"] is False
    assert after.truncated and after.error.details["reason"] == "recovery_budget"
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.RECOVERY_BUDGET
    assert rig.adapter.lifecycle.declaration == "unknown"


def test_stop_unknown_ends_the_episode_without_a_declaration_of_done(tmp_path):
    rig, _ = _rig(tmp_path, says("stop_unknown", goal="unknown"))

    with rig.adapter.lifecycle.action("servo"):
        asked = _step(rig)
        after = _step(rig)

    assert asked.ok and asked.diagnostics["monitor_request"]["request"] == "stop_unknown"
    assert after.truncated and after.error.details["reason"] == "stop_unknown"
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.STOP_UNKNOWN
    assert rig.adapter.lifecycle.declaration == "unknown"
    assert len(rig.env.actions) == 2 + 1


def test_declare_done_holds_the_arm_and_stands_after_a_second_look(tmp_path):
    rig, monitor = _rig(tmp_path, says(), DONE)

    with rig.adapter.lifecycle.action("servo"):
        _step(rig, delta=0.01, gripper=0.0)
        declared = _step(rig, delta=0.01)
        after = _step(rig)

    assert declared.ok
    assert dict(declared.diagnostics["monitor_request"]) == {
        "request": "declare_done",
        "monitor": NAME,
        "outcome": "confirmed",
        "hold_steps_sent": 2,
        **_judged(2, goal="supported"),
    }
    assert declared.diagnostics["step_index"] == 4  # the observation is the one after the hold
    # The row of the request is written after the hold and still says which step the monitor judged.
    (asked,) = rig.recorder.events
    assert (asked["event"], asked["judged_at_step"], asked["step_index"]) == ("monitor_request", 2, 4)
    assert [row["phase"] for row in rig.recorder.steps] == ["action", "action", "hold", "hold"]
    held = rig.recorder.steps[2]["command"]
    measured_at_declaration = rig.recorder.steps[1]["observation"].robot_state.joint_positions["primary"]
    assert np.allclose(held["joint_target"], measured_at_declaration)
    assert held["gripper_position"] == 0.0  # the last commanded jaw target
    assert len(monitor.calls) == 3  # two action steps and the second look; none during the hold
    assert [row["forced"] for row in rig.recorder.monitors] == [False, False, True]
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.DECLARED_DONE
    assert rig.adapter.lifecycle.declaration == "done"
    assert after.truncated and after.error.details["reason"] == "declared_done"
    assert len(rig.env.actions) == 2 + 2 + 2


def test_a_declaration_that_the_second_look_does_not_support_is_withdrawn(tmp_path):
    rig, _ = _rig(tmp_path, DONE, says())

    with rig.adapter.lifecycle.action("servo"):
        declared = _step(rig)
        refused = _step(rig)
    with rig.adapter.lifecycle.action("servo"):
        resumed = _step(rig)

    assert declared.diagnostics["monitor_request"]["outcome"] == "withdrawn"
    assert refused.error.code is ErrorCode.CANCELLED
    assert refused.error.details["reason"] == f"declare_done:{NAME}"
    assert resumed.ok
    assert not rig.adapter.lifecycle.terminated
    assert rig.adapter.lifecycle.declaration is None


def test_a_hold_cut_short_by_the_budget_leaves_the_declaration_unconfirmed(tmp_path):
    rig, monitor = _rig(tmp_path, DONE, budget=4, settle=2)

    with rig.adapter.lifecycle.action("servo"):
        declared = _step(rig)

    assert dict(declared.diagnostics["monitor_request"]) == {
        "request": "declare_done",
        "monitor": NAME,
        "outcome": "interrupted",
        "hold_steps_sent": 1,
        **_judged(1, goal="supported"),
    }
    assert len(monitor.calls) == 1  # no second look without the whole hold
    assert rig.adapter.lifecycle.termination_reason is TerminationReason.STEP_BUDGET
    assert rig.adapter.lifecycle.declaration == "unknown"
    assert len(rig.env.actions) == 4


def test_the_most_cautious_request_of_several_monitors_wins(tmp_path):
    hopeful, cautious = Scripted(DONE), Scripted(says("cancel"))
    rig = Rig(
        tmp_path,
        monitors=[(valid_spec(), hopeful), (valid_spec(name="deviation_watch"), cautious)],
    )
    rig.reset()

    with rig.adapter.lifecycle.action("servo"):
        asked = _step(rig)
        refused = _step(rig)

    assert dict(asked.diagnostics["monitor_request"]) == {
        "request": "cancel",
        "monitor": "deviation_watch",
        **_judged(1),
    }
    assert refused.error.details["reason"] == "cancel:deviation_watch"
    assert len(rig.env.actions) == 2 + 1  # no hold was started
    assert not rig.adapter.lifecycle.terminated
    assert len(rig.recorder.monitors) == 2  # both judgements are on record


# -------------------------------------------------- what a request tells of the judgement behind it
def test_a_request_is_told_with_what_the_monitor_said_it_saw(tmp_path):
    raised = ({"event": "bottle_moved", "moved_m": 0.04, "from": (0.1, 0.2)}, "stalled")
    saw = says("cancel", deviation_events=raised, progress_status="no_significant_motion")
    rig, _ = _rig(tmp_path, says(), saw)

    with rig.adapter.lifecycle.action("servo"):
        _step(rig)
        asked = _step(rig)

    told = {
        "request": "cancel",
        "monitor": NAME,
        "judged_at_step": 2,
        "goal_status": "not_supported",
        "progress_status": "no_significant_motion",
        "deviation_events": [{"event": "bottle_moved", "moved_m": 0.04, "from": [0.1, 0.2]}, "stalled"],
    }
    assert dict(asked.diagnostics["monitor_request"]) == told
    # The public row of the request and the list of the episode carry the same, each a copy of its own.
    (row,) = rig.recorder.events
    stamp = {"step_index": 2, "time_s": pytest.approx(0.1)}
    assert row == {"record": "event", "event": "monitor_request", **told, **stamp}
    assert [dict(request) for request in rig.adapter.monitor_requests] == [told]
    asked.diagnostics["monitor_request"]["deviation_events"][0]["event"] = "changed by whoever was given it"
    assert row["deviation_events"] == told["deviation_events"]
    assert rig.adapter.monitor_requests[0]["deviation_events"] == told["deviation_events"]
    # The judgement itself is in the record as every judgement is.
    assert rig.recorder.monitors[1]["deviation_events"] == told["deviation_events"]


def test_the_events_told_with_a_request_are_bounded_in_number_in_length_and_in_depth(tmp_path):
    def nested(levels: int):
        value = "leaf"
        for _ in range(levels):
            value = [value]
        return value

    long = {"event": "noise", "text": "x" * 700}
    deep, at_the_bound = nested(REQUEST_EVENT_DEPTH + 1), nested(REQUEST_EVENT_DEPTH)
    raised = (long, "y" * 700, deep, at_the_bound, *[{"event": f"e{index}"} for index in range(9)])
    rig, _ = _rig(tmp_path, says("cancel", deviation_events=raised))

    with rig.adapter.lifecycle.action("servo"):
        asked = _step(rig)

    told = asked.diagnostics["monitor_request"]["deviation_events"]
    assert len(told) == REQUEST_EVENTS == 8  # the first of the thirteen
    # An event whose JSON text is too long is told as that text, cut.
    assert told[0] == json.dumps(long, sort_keys=True)[:REQUEST_EVENT_TEXT]
    assert len(told[0]) == REQUEST_EVENT_TEXT == 600 and told[1] == '"' + "y" * 599
    # So is one that is nested too deeply; one at the bound is told as it is.
    assert told[2] == json.dumps(deep) and told[3] == at_the_bound
    assert told[4:] == [{"event": f"e{index}"} for index in range(4)]
    assert rig.recorder.events[0]["deviation_events"] == told
    assert len(rig.recorder.monitors[0]["deviation_events"]) == 13  # the judgement is on record in full


def test_an_entry_of_an_event_that_will_not_reach_a_program_is_named_with_the_request(tmp_path):
    """Upstream's public view drops entries by their key. What is withheld is told, so that it is not taken for not given."""
    raised = ({"event": "moved", "object_pose_shift": 0.04, "moved_m": 0.04, "inner": {"_scratch": 1, "kept": 2}}, {"success": False})
    rig, _ = _rig(tmp_path, says("cancel", deviation_events=raised))

    with rig.adapter.lifecycle.action("servo"):
        asked = _step(rig)

    told = asked.diagnostics["monitor_request"]
    assert told["entries_not_passed_to_a_program"] == ["_scratch", "object_pose_shift", "success"]
    # The record keeps the events whole, and names the same keys.
    (row,) = rig.recorder.events
    assert row["deviation_events"][0]["object_pose_shift"] == 0.04 and row["entries_not_passed_to_a_program"] == told["entries_not_passed_to_a_program"]
    # What upstream gives a program of such a mapping: the entries are gone, their keys are still named.
    from cap_harness.contracts import _public_diagnostics

    given = _public_diagnostics({"monitor_request": dict(told)})["monitor_request"]
    assert dict(given["deviation_events"][0]) == {"event": "moved", "moved_m": 0.04, "inner": {"kept": 2}} and dict(given["deviation_events"][1]) == {}
    assert tuple(given["entries_not_passed_to_a_program"]) == ("_scratch", "object_pose_shift", "success")


def test_a_request_whose_events_all_reach_a_program_names_no_withheld_entry(tmp_path):
    rig, _ = _rig(tmp_path, says("cancel", deviation_events=({"event": "moved", "moved_m": 0.04},)))

    with rig.adapter.lifecycle.action("servo"):
        asked = _step(rig)

    assert "entries_not_passed_to_a_program" not in asked.diagnostics["monitor_request"]


def test_a_failing_monitor_is_recorded_as_unknown_and_requests_nothing(tmp_path):
    rig, _ = _rig(tmp_path, ValueError("the monitor's own text"))

    with rig.adapter.lifecycle.action("servo"):
        result = _step(rig)
        following = _step(rig)

    assert result.ok and following.ok and "monitor_request" not in result.diagnostics
    row = rig.recorder.monitors[0]
    assert row["goal_status"] == "unknown" and row["request"] == "continue"
    assert row["validity"] == {
        "valid": False,
        "reasons": ["monitor_error:ValueError"],
        # Told for whoever revises the monitor; the line is known for a monitor loaded from source.
        "error": {"type": "ValueError", "message": "the monitor's own text", "line": None},
    }


def test_the_short_term_state_of_a_monitor_does_not_survive_a_reset(tmp_path):
    seen: list[int] = []

    def counting(public_observation, action_intent, public_receipt, short_term_state):
        short_term_state.values["frames"] = short_term_state.values.get("frames", 0) + 1
        seen.append(short_term_state.values["frames"])
        return says()

    rig = Rig(tmp_path, monitors=[(valid_spec(), counting)])
    rig.reset()
    _step(rig)
    _step(rig)
    rig.reset()
    _step(rig)

    assert seen == [1, 2, 1]


def test_a_step_that_was_not_sent_is_not_judged(tmp_path):
    rig, monitor = _rig(tmp_path, says(), budget=3, settle=2)

    assert _step(rig).ok
    assert _step(rig).truncated

    assert len(monitor.calls) == 1


# ------------------------------------------------------------- features the host computes
def _watching(tmp_path, *, bind=True, **spec_options):
    tools, monitor = Tools(), Scripted(says())
    rig = Rig(tmp_path, monitors=[(feature_spec(**spec_options), monitor)])
    if bind:
        rig.adapter.bind_feature_host(
            FeatureHost(
                segment_text=tools.segment_text,
                mask_to_point_cloud=tools.mask_to_point_cloud,
                estimate_geometry=tools.estimate_geometry,
                limits=LIMITS,
                record=lambda row: rig.adapter.record_event("feature", row),
            )
        )
    rig.reset()
    return rig, monitor, tools


def test_a_monitor_is_given_its_declared_feature_on_the_frame_of_each_of_its_checks(tmp_path):
    rig, monitor, tools = _watching(tmp_path, every=5)

    with rig.adapter.lifecycle.action("servo"):
        for _ in range(10):
            assert _step(rig, delta=0.01).ok

    assert len(tools.segmented) == 2 and len(monitor.calls) == 2  # asked on the judged steps and on no other
    rows = rig.recorder.monitors
    assert [row["step_index"] for row in rows] == [5, 10] and all(row["validity"]["valid"] for row in rows)
    given = [call["observation"]["inputs"]["feature.handle"] for call in monitor.calls]
    assert [item["request_index"] for item in given] == [1, 2] and len(given[0]["candidates"]) == 2
    assert [call["observation"]["times"]["feature.handle"] for call in monitor.calls] == [0.25, 0.5]
    told = [row for row in rig.recorder.events if row["event"] == "feature"]
    assert [(row["step_index"], row["monitor"], row["feature"], row["valid"]) for row in told] == [
        (5, NAME, "handle", True),
        (10, NAME, "handle", True),
    ]


def test_a_feature_that_nobody_computes_is_a_missing_input_and_the_judgement_is_unknown(tmp_path):
    rig, monitor, _ = _watching(tmp_path, bind=False, every=5)

    with rig.adapter.lifecycle.action("servo"):
        for _ in range(5):
            assert _step(rig, delta=0.01).ok

    (row,) = rig.recorder.monitors
    assert monitor.calls == [] and row["goal_status"] == "unknown"
    assert row["validity"]["reasons"] == ["missing_input:feature.handle"]


def test_the_requests_of_an_episode_are_counted_anew_after_a_reset(tmp_path):
    rig, _, tools = _watching(tmp_path, every=5)
    for _ in range(2):
        with rig.adapter.lifecycle.action("servo"):
            for _ in range(20):
                assert _step(rig, delta=0.001).ok
        rig.reset()

    told = [row for row in rig.recorder.events if row["event"] == "feature"]
    assert len(tools.segmented) == 8 and all(row["valid"] for row in told)  # four an episode: the limit of LIMITS
    assert [row["request_index"] for row in told] == [1, 2, 3, 4, 1, 2, 3, 4]
