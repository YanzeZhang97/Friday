"""Contract, plan section 9.2, row "freshness of data and judgement".

A frame that is shown again adds nothing to what a monitor has counted. A
required input that is missing or too old does not make a completion. An
action that returns normally does not make the task done.
"""

from __future__ import annotations

import pytest

from contract_sources import ALWAYS_DONE_MONITOR, MOVE, PROGRESS_MONITOR
from friday_agent.monitor_source import declare_monitor, load_monitor
from friday_agent.monitoring import MonitorRunner
from support import Rig, joints, run_program, spec_for, valid_spec

CLAIMING = MOVE + 'print("task complete")\nresult = {"done": True, "moved": moved.ok}\n'


def _update(runner, time_s, *, decision_time=None, step_index=1):
    return runner.update(
        inputs=joints(0.6, time_s),
        action_intent={},
        receipt={},
        decision_time=time_s if decision_time is None else decision_time,
        step_index=step_index,
    )


# ------------------------------------------------------------- repeated and stale frames
def test_a_frame_that_is_shown_again_adds_nothing_to_what_the_monitor_has_counted():
    runner = MonitorRunner(spec_for({"min_frames": 3, "angle_rad": 0.5}), load_monitor(PROGRESS_MONITOR))

    updates = [_update(runner, time_s) for time_s in (0.05, 0.05, 0.05, 0.10, 0.10, 0.15)]

    assert [update.goal_status for update in updates] == [
        "not_supported",
        "unknown",
        "unknown",
        "not_supported",
        "unknown",
        "supported",
    ]
    assert [update.request for update in updates] == ["continue"] * 5 + ["declare_done"]
    assert {update.validity["reasons"] for update in updates if update.goal_status == "unknown"} == {
        ("repeated_timestamp",)
    }
    assert [update.new_evidence for update in updates] == [True, False, False, True, False, True]


def test_an_input_that_is_too_old_does_not_make_a_completion():
    runner = MonitorRunner(valid_spec(), load_monitor(ALWAYS_DONE_MONITOR))  # max_age_s is 0.2

    old = _update(runner, 0.0, decision_time=0.5)
    fresh = _update(runner, 0.5, decision_time=0.55)

    assert (old.goal_status, old.request) == ("unknown", "continue")
    assert old.validity["reasons"] == ("stale_input:robot.joint_positions",)
    assert (fresh.goal_status, fresh.request) == ("supported", "declare_done")


# --------------------------------------------------------------------- missing inputs
def _always_done(tmp_path, required, **env_options):
    spec = valid_spec(required_inputs=required)
    rig = Rig(tmp_path, monitors=((spec, declare_monitor(ALWAYS_DONE_MONITOR)),), env_options=env_options)
    return rig, run_program(rig, MOVE)


def test_a_monitor_that_has_its_inputs_declares_at_once(tmp_path):
    """The reference for the two tests below: nothing but the missing input holds this monitor back."""
    rig, report = _always_done(tmp_path, ("robot.joint_positions", "robot.joint_velocities"))

    assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("declared_done", "done")
    assert report.sealed["sent_steps"] == 2 + 1 + 2  # settle, the first step of the action, the hold


@pytest.mark.parametrize(
    ("required", "env_options", "reason"),
    [
        (
            ("robot.joint_positions", "robot.joint_velocities"),
            {"drop_velocity": True},
            "missing_input:robot.joint_velocities",
        ),
        (("robot.joint_positions", "camera.sideview.rgb"), {}, "missing_input:camera.sideview.rgb"),
    ],
    ids=["measured-no-longer", "never-provided"],
)
def test_a_required_input_that_is_missing_keeps_the_judgement_unknown(tmp_path, required, env_options, reason):
    rig, report = _always_done(tmp_path, required, **env_options)

    rows = rig.recorder.monitors
    assert len(rows) == 8  # every step of the action was judged
    assert {row["goal_status"] for row in rows} == {"unknown"}
    assert {row["request"] for row in rows} == {"continue"}
    assert {tuple(row["validity"]["reasons"]) for row in rows} == {(reason,)}
    assert dict(report.program.result) == {"moved": True, "steps": 8}
    assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("program_end", "unknown")
    assert rig.adapter.monitor_requests == ()


# ------------------------------------------------------ a normal return is not completion
@pytest.mark.parametrize("monitored", [False, True], ids=["collection_only", "monitored"])
def test_an_action_that_returns_normally_does_not_make_the_task_done(tmp_path, monitored):
    # The monitor needs an angle that the move never reaches.
    monitors = ((spec_for({"min_frames": 3, "angle_rad": 0.5}), declare_monitor(PROGRESS_MONITOR)),) if monitored else ()
    rig = Rig(tmp_path, monitors=monitors, env_options={"success_from_step": 1})

    report = run_program(rig, CLAIMING)

    # The action succeeded, the program says that it is done, and the host's predicate holds.
    assert report.program.ok and dict(report.program.result) == {"done": True, "moved": True}
    assert report.program.stdout == "moved True\ntask complete\n"
    assert rig.sink.final["task_success"] is True
    # None of the three is a declaration.
    assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("program_end", "unknown")
    assert [event["event"] for event in rig.adapter.lifecycle.events] == ["terminate_episode"]
    if monitored:
        assert {row["goal_status"] for row in rig.recorder.monitors} == {"not_supported"}
