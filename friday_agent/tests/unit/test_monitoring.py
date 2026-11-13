"""MonitorSpec declares what a monitor may use; MonitorRunner enforces it at run time."""

from __future__ import annotations

import numpy as np
import pytest

from friday_agent.monitoring import MonitorRunner, MonitorSpec, PublicInput, ShortTermState
from support import Counting, FakeClock, joints, valid_spec


def run(runner: MonitorRunner, inputs, *, decision_time: float, step_index: int = 1):
    return runner.update(
        inputs=inputs, action_intent={"tool": "step"}, receipt={"ok": True}, decision_time=decision_time,
        step_index=step_index,
    )


# ----------------------------------------------------------------------- spec
def test_every_numeric_parameter_needs_a_declared_source():
    sources = dict(valid_spec().parameter_sources)
    del sources["window_and_conditions.angle_rad"]
    with pytest.raises(ValueError, match="window_and_conditions.angle_rad"):
        valid_spec(parameter_sources=sources)


@pytest.mark.parametrize("path", ["target_binding", "window_and_conditions"])
def test_the_target_choice_and_the_condition_combination_need_a_source(path):
    sources = dict(valid_spec().parameter_sources)
    del sources[path]
    with pytest.raises(ValueError, match=path):
        valid_spec(parameter_sources=sources)


def test_a_source_names_actor_external_knowledge_or_human_input():
    sources = dict(valid_spec().parameter_sources)
    sources["target_binding"] = {"origin": "benchmark_threshold", "ref": "x"}
    with pytest.raises(ValueError, match="origin"):
        valid_spec(parameter_sources=sources)


def test_an_unfilled_deadline_needs_no_source_but_a_filled_one_does():
    with pytest.raises(ValueError, match="check_schedule.deadline_s"):
        valid_spec(check_schedule={"every_n_steps": 1, "deadline_s": 0.01})


def test_a_numeric_parameter_nested_in_a_mapping_or_a_sequence_needs_a_source():
    conditions = {"min_frames": 3, "angle_rad": 0.5, "band": {"low": 0.1}, "offsets": (0.0, 0.2)}
    with pytest.raises(ValueError) as error:
        valid_spec(window_and_conditions=conditions)
    assert "window_and_conditions.band.low" in str(error.value)
    assert "window_and_conditions.offsets" in str(error.value)


@pytest.mark.parametrize("value", [float("nan"), np.zeros(2), object()])
def test_spec_values_are_plain_finite_data(value):
    with pytest.raises(ValueError, match="target_binding"):
        valid_spec(target_binding={"kind": "robot_joint", "index": value})


@pytest.mark.parametrize(
    "overrides",
    [
        {"required_inputs": ()},
        {"progress_window_steps": 0},
        {"check_schedule": {"every_n_steps": 0, "deadline_s": None}},
        {"validity_and_freshness": {}},
        {"recovery_map": {"stalled": 3}},
        {"name": ""},
    ],
    ids=["no_inputs", "empty_window", "zero_schedule", "no_max_age", "recovery_not_a_name", "no_name"],
)
def test_a_spec_that_could_not_be_run_is_rejected(overrides):
    with pytest.raises(ValueError):
        valid_spec(**overrides)


def test_the_content_hash_follows_the_conditions_and_ignores_the_validation_status():
    base = valid_spec()
    validated = valid_spec(validation_status={"state": "validated", "manifest_hash": "abc"})
    changed = valid_spec(window_and_conditions={"min_frames": 3, "angle_rad": 0.6})
    assert validated.content_hash() == base.content_hash()
    assert changed.content_hash() != base.content_hash()


def test_a_spec_round_trips_through_a_plain_mapping():
    spec = valid_spec()
    again = MonitorSpec.from_mapping(spec.to_mapping())
    assert again == spec
    assert again.content_hash() == spec.content_hash()


# --------------------------------------------------------------------- runner
def test_the_monitor_receives_only_declared_inputs_and_only_copies():
    monitor = Counting()
    runner = MonitorRunner(valid_spec(), monitor)
    inputs = joints(0.1, 0.05)
    inputs["camera.agentview.rgb"] = PublicInput(np.zeros((2, 2, 3)), 0.05)
    run(runner, inputs, decision_time=0.05)
    seen = monitor.calls[0]
    assert set(seen["inputs"]) == {"robot.joint_positions"}
    seen["inputs"]["robot.joint_positions"][0] = 99.0
    assert inputs["robot.joint_positions"].value[0] == 0.1


def test_the_monitor_reads_its_declared_parameters_from_a_copy_of_the_spec():
    monitor = Counting()
    spec = valid_spec()
    run(MonitorRunner(spec, monitor), joints(0.1, 0.05), decision_time=0.05)
    parameters = monitor.calls[0]["parameters"]
    assert parameters["window_and_conditions"] == {"min_frames": 3, "angle_rad": 0.5}
    assert parameters["progress_window_steps"] == 4
    parameters["window_and_conditions"]["angle_rad"] = 0.0
    assert spec.window_and_conditions["angle_rad"] == 0.5


def test_a_missing_required_input_stays_unknown_and_the_monitor_is_not_asked():
    monitor = Counting()
    runner = MonitorRunner(valid_spec(), monitor)
    update = run(runner, {}, decision_time=0.05)
    assert (update.goal_status, update.progress_status, update.request) == ("unknown", "unknown", "continue")
    assert update.validity == {"valid": False, "reasons": ("missing_input:robot.joint_positions",)}
    assert monitor.calls == []


def test_an_input_marked_invalid_at_its_source_counts_as_missing():
    monitor = Counting()
    runner = MonitorRunner(valid_spec(), monitor)
    update = run(runner, joints(0.9, 0.05, valid=False, source="zero_filled"), decision_time=0.05)
    assert update.goal_status == "unknown"
    assert update.validity["reasons"] == ("missing_input:robot.joint_positions",)
    assert monitor.calls == []


def test_a_stale_input_stays_unknown():
    monitor = Counting()
    runner = MonitorRunner(valid_spec(), monitor)
    update = run(runner, joints(0.9, 0.05), decision_time=0.30)
    assert update.goal_status == "unknown"
    assert update.validity["reasons"] == ("stale_input:robot.joint_positions",)
    assert monitor.calls == []


def test_repeated_timestamps_add_no_evidence():
    monitor = Counting()
    runner = MonitorRunner(valid_spec(), monitor)
    updates = [run(runner, joints(0.9, 0.05), decision_time=0.05) for _ in range(5)]
    assert len(monitor.calls) == 1  # the same frame was counted once
    assert [update.goal_status for update in updates] == ["not_supported"] + ["unknown"] * 4
    assert all(update.request == "continue" for update in updates)
    assert updates[1].validity["reasons"] == ("repeated_timestamp",)
    assert updates[1].new_evidence is False
    second = run(runner, joints(0.9, 0.10), decision_time=0.10)
    third = run(runner, joints(0.9, 0.15), decision_time=0.15)
    assert second.goal_status == "not_supported"
    assert (third.goal_status, third.request, third.new_evidence) == ("supported", "declare_done", True)


def test_an_error_inside_the_monitor_becomes_unknown():
    def broken(public_observation, action_intent, public_receipt, short_term_state):
        raise KeyError("no such feature")

    update = run(MonitorRunner(valid_spec(), broken), joints(0.9, 0.05), decision_time=0.05)
    assert (update.goal_status, update.request) == ("unknown", "continue")
    assert update.validity["reasons"] == ("monitor_error:KeyError",)


def test_a_missed_deadline_becomes_unknown():
    clock = FakeClock()
    human = {"origin": "human_input", "ref": "preflight/timing.json"}
    spec = valid_spec(
        check_schedule={"every_n_steps": 1, "deadline_s": 0.01},
        parameter_sources={**valid_spec().parameter_sources, "check_schedule.deadline_s": human},
    )

    def slow(public_observation, action_intent, public_receipt, short_term_state):
        clock.now += 0.5
        return {"goal_status": "supported", "progress_status": "opening", "deviation_events": (),
                "evidence_refs": (), "request": "declare_done"}

    update = run(MonitorRunner(spec, slow, clock=clock), joints(0.9, 0.05), decision_time=0.05)
    assert (update.goal_status, update.request) == ("unknown", "continue")
    assert update.validity["reasons"] == ("deadline_overrun",)


def test_declare_done_is_only_accepted_together_with_supported():
    def eager(public_observation, action_intent, public_receipt, short_term_state):
        return {"goal_status": "not_supported", "progress_status": "opening", "deviation_events": (),
                "evidence_refs": (), "request": "declare_done"}

    update = run(MonitorRunner(valid_spec(), eager), joints(0.9, 0.05), decision_time=0.05)
    assert (update.goal_status, update.request) == ("unknown", "continue")
    assert update.validity["reasons"] == ("invalid_output:declare_done_without_supported",)


def test_recover_must_name_an_entry_of_the_recovery_map():
    def recovering(entry):
        def monitor(public_observation, action_intent, public_receipt, short_term_state):
            return {"goal_status": "not_supported", "progress_status": "no_significant_motion",
                    "deviation_events": ("stalled",), "evidence_refs": (), "request": "recover",
                    "recovery": entry}
        return monitor

    known = run(MonitorRunner(valid_spec(), recovering("stalled")), joints(0.1, 0.05), decision_time=0.05)
    assert (known.request, known.recovery) == ("recover", "stalled")
    assert known.deviation_events == ("stalled",)
    unknown = run(MonitorRunner(valid_spec(), recovering("improvise")), joints(0.1, 0.05), decision_time=0.05)
    assert (unknown.goal_status, unknown.request, unknown.recovery) == ("unknown", "continue", None)
    assert unknown.validity["reasons"] == ("invalid_output:recovery_not_in_recovery_map",)


@pytest.mark.parametrize(
    "field, value",
    [("goal_status", "success"), ("progress_status", "almost"), ("request", "ask_llm")],
)
def test_values_outside_the_enumerations_become_unknown(field, value):
    def monitor(public_observation, action_intent, public_receipt, short_term_state):
        output = {"goal_status": "not_supported", "progress_status": "opening", "deviation_events": (),
                  "evidence_refs": (), "request": "continue"}
        output[field] = value
        return output

    update = run(MonitorRunner(valid_spec(), monitor), joints(0.1, 0.05), decision_time=0.05)
    assert (update.goal_status, update.progress_status, update.request) == ("unknown", "unknown", "continue")
    assert update.validity["reasons"] == (f"invalid_output:{field}",)


@pytest.mark.parametrize("output", [None, "supported", ("supported", "continue")])
def test_an_output_that_is_not_a_mapping_becomes_unknown(output):
    def monitor(public_observation, action_intent, public_receipt, short_term_state):
        return output

    update = run(MonitorRunner(valid_spec(), monitor), joints(0.1, 0.05), decision_time=0.05)
    assert (update.goal_status, update.request) == ("unknown", "continue")
    assert update.validity["reasons"] == ("invalid_output:not_a_mapping",)


def test_the_update_carries_the_observation_and_decision_times():
    update = run(MonitorRunner(valid_spec(), Counting()), joints(0.1, 0.05), decision_time=0.10, step_index=2)
    assert (update.observation_time, update.decision_time, update.step_index) == (0.05, 0.10, 2)
    assert update.validity == {"valid": True, "reasons": ()}


def test_the_short_term_window_holds_at_most_progress_window_steps_entries():
    state = ShortTermState(window_steps=4)
    for value in range(10):
        state.window.append(value)
    assert list(state.window) == [6, 7, 8, 9]


def test_updates_follow_the_check_schedule():
    monitor = Counting()
    sources = {**valid_spec().parameter_sources}
    runner = MonitorRunner(valid_spec(check_schedule={"every_n_steps": 3, "deadline_s": None},
                                      parameter_sources=sources), monitor)
    results = [run(runner, joints(0.1, 0.05 * step), decision_time=0.05 * step, step_index=step)
               for step in range(1, 7)]
    assert [result is not None for result in results] == [False, False, True, False, False, True]
    assert len(monitor.calls) == 2


# ------------------------------------------------ declared hold, forced checks
def test_declare_done_needs_a_declared_bounded_hold():
    spec = valid_spec(check_schedule={"every_n_steps": 1, "deadline_s": None})
    runner = MonitorRunner(spec, Counting(), clock=FakeClock())

    updates = [run(runner, joints(0.6, 0.05 * n), decision_time=0.05 * n, step_index=n) for n in (1, 2, 3)]

    assert (updates[-1].goal_status, updates[-1].request) == ("unknown", "continue")
    assert updates[-1].validity["reasons"] == ("invalid_output:declare_done_without_declared_hold",)


@pytest.mark.parametrize("value", [0, -1, 1.5, True, "2"])
def test_the_declared_hold_is_a_positive_number_of_steps(value):
    with pytest.raises(ValueError, match="confirm_hold_steps"):
        valid_spec(check_schedule={"every_n_steps": 1, "deadline_s": None, "confirm_hold_steps": value})


def test_the_declared_hold_needs_a_source():
    sources = dict(valid_spec().parameter_sources)
    del sources["check_schedule.confirm_hold_steps"]
    with pytest.raises(ValueError, match="check_schedule.confirm_hold_steps"):
        valid_spec(parameter_sources=sources)


def test_a_forced_update_ignores_the_schedule_and_still_needs_fresh_inputs():
    spec = valid_spec(check_schedule={"every_n_steps": 5, "deadline_s": None, "confirm_hold_steps": 2})
    monitor = Counting()
    runner = MonitorRunner(spec, monitor, clock=FakeClock())

    skipped = run(runner, joints(0.6, 0.05), decision_time=0.05, step_index=1)
    forced = runner.update(
        inputs=joints(0.6, 0.10), action_intent={}, receipt={}, decision_time=0.10, step_index=2, force=True
    )
    repeated = runner.update(
        inputs=joints(0.6, 0.10), action_intent={}, receipt={}, decision_time=0.10, step_index=3, force=True
    )

    assert skipped is None
    assert forced is not None and forced.new_evidence
    assert len(monitor.calls) == 1
    assert repeated.validity["reasons"] == ("repeated_timestamp",)
