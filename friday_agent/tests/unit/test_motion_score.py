"""The host's motion reference: a continuous measurement of one joint, and labels made from it.

The stand-in environment has a hidden drawer joint that moves by -0.002 at
every native step, settle steps included. The reference of these tests calls
that direction "opening".
"""

from __future__ import annotations

import json
import os
import stat

import pytest

from friday_agent.host_record import DiskHostSink
from friday_agent.motion_score import MOTION_FILE, motion_series, score_motion, window_labels
from friday_agent.recording import DiskPublicRecorder
from support import Rig, Scripted, joint_action, permissive_umask, says, valid_spec

REFERENCE = {"joint": "cabinet_drawer_joint", "sign": -1, "unit": "m", "epsilon_q": 0.002, "window_steps": 5, "source": "test"}
STEPS = 12


def _episode(tmp_path, *outputs, monitored=True):
    host, public = tmp_path / "host_only" / "episode", tmp_path / "public" / "episode"
    sink, recorder = DiskHostSink(host), DiskPublicRecorder(public)
    monitors = [(valid_spec(), Scripted(*(outputs or (says(),))))] if monitored else ()
    rig = Rig(tmp_path, sink=sink, recorder=recorder, monitors=monitors, settle=2)
    rig.reset()
    with rig.adapter.lifecycle.action("servo"):
        for _ in range(STEPS):
            assert rig.adapter.step(joint_action(rig.adapter, delta=0.01)).ok
    recorder.close()
    sink.close()
    return host, public


def _still(progress: str) -> dict:
    return {**says(), "progress_status": progress}


# ------------------------------------------------------------------- the continuous measurement
def test_the_joint_is_measured_at_every_control_step_from_the_state_the_program_started_in(tmp_path):
    host, _ = _episode(tmp_path, monitored=False)

    series = motion_series(host, REFERENCE, settle_steps=2)

    assert series["public_steps"] == list(range(STEPS + 1))
    assert series["q"] == pytest.approx([-0.002 * (2 + step) for step in range(STEPS + 1)])
    # Displacement in the direction the reference calls opening, from the first public frame.
    assert series["displacement"] == pytest.approx([0.002 * step for step in range(STEPS + 1)])


def test_a_joint_that_the_scene_does_not_have_is_refused(tmp_path):
    host, _ = _episode(tmp_path, monitored=False)

    with pytest.raises(ValueError, match="not a joint of the scene"):
        motion_series(host, {**REFERENCE, "joint": "microwave_door"}, settle_steps=2)


# ----------------------------------------------------------------------------------- labels
def test_a_label_is_the_net_change_over_the_window_against_the_tolerance():
    displacement = [0.0, 0.001, 0.004, 0.004, 0.0045, 0.001, 0.001]

    assert window_labels(displacement, window=2, epsilon=0.002) == [
        "unknown",
        "unknown",
        "opening",
        "opening",
        "no_significant_motion",
        "closing",
        "closing",
    ]


def test_a_window_that_is_not_complete_gives_no_label():
    assert window_labels([0.0, 0.01, 0.02], window=5, epsilon=0.002) == ["unknown"] * 3


# ---------------------------------------------------------------------------------- scoring
def test_an_episode_without_a_monitor_is_measured_and_labelled_and_nothing_is_scored(tmp_path):
    host, public = _episode(tmp_path, monitored=False)

    score = score_motion(host, public, REFERENCE)

    assert score["monitors"] == {} and score["control_steps"] == STEPS
    assert score["net_displacement"] == pytest.approx(0.024) and score["max_displacement"] == pytest.approx(0.024)
    assert score["reference_labels"] == {"unknown": 5, "opening": 8, "closing": 0, "no_significant_motion": 0}
    assert len(score["series"]["q"]) == STEPS + 1  # the measurement itself is kept, not only its labels


def test_a_monitors_judgements_are_scored_over_its_own_window_and_over_the_reference_window(tmp_path):
    host, public = _episode(tmp_path, says())  # the stand-in monitor says "opening" at every step

    score = score_motion(host, public, REFERENCE, monitor_windows={"joint_progress": 4})

    told = score["monitors"]["joint_progress"]
    assert told["window_steps"] == 4 and told["judgements"] == STEPS and told["abstained"] == 0
    assert told["over_its_own_window"] == {"not_scorable": 3, "confusion": {"opening|opening": 9}}
    assert told["over_the_reference_window"] == {"not_scorable": 4, "confusion": {"opening|opening": 8}}


def test_a_judgement_that_differs_from_the_measurement_is_counted_as_what_it_said_against_what_was(tmp_path):
    host, public = _episode(tmp_path, _still("no_significant_motion"), _still("closing"), _still("no_significant_motion"))

    coarse = {**REFERENCE, "epsilon_q": 0.003}  # over one step the joint moves by 0.002: less than this tolerance
    told = score_motion(host, public, coarse, monitor_windows={"joint_progress": 1})["monitors"]["joint_progress"]

    assert told["over_its_own_window"]["confusion"] == {
        "no_significant_motion|no_significant_motion": 11,
        "closing|no_significant_motion": 1,
    }


def test_an_unknown_judgement_is_an_abstention_and_not_an_error(tmp_path):
    host, public = _episode(tmp_path, _still("unknown"))

    told = score_motion(host, public, REFERENCE, monitor_windows={"joint_progress": 4})["monitors"]["joint_progress"]

    assert told["abstained"] == STEPS and told["over_its_own_window"] == {"not_scorable": 0, "confusion": {}}


def test_a_monitor_whose_window_the_host_was_not_told_is_scored_over_the_reference_window_only(tmp_path):
    host, public = _episode(tmp_path, says())

    told = score_motion(host, public, REFERENCE)["monitors"]["joint_progress"]

    assert told["window_steps"] is None and told["over_its_own_window"] is None
    assert told["over_the_reference_window"]["confusion"] == {"opening|opening": 8}


# ------------------------------------------------------------------------------ where it goes
def test_the_score_is_written_beside_the_hosts_record_for_its_owner_only_and_nothing_public_changes(tmp_path):
    host, public = _episode(tmp_path, says())
    before = sorted((path.name, path.stat().st_size) for path in public.rglob("*") if path.is_file())

    with permissive_umask():
        score = score_motion(host, public, REFERENCE, monitor_windows={"joint_progress": 4})

    path = host / MOTION_FILE
    assert json.loads(path.read_text()) == json.loads(json.dumps(score))
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert sorted((item.name, item.stat().st_size) for item in public.rglob("*") if item.is_file()) == before
    assert score["reference"] == REFERENCE
