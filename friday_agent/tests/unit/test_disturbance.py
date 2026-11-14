"""What an episode did to the objects the task does not ask to move: measured by the host, from its own record.

The user's requirement of 2026-11-13 (other objects are not toppled, dropped or
damaged; a controlled relocation is allowed) is evaluated apart from the
benchmark's criterion. These tests write a host record and a public record by
hand: object poses are in the host's rows only.
"""

from __future__ import annotations

import json
import math
import os
import stat

import numpy as np
import pytest

from friday_agent.disturbance import DISTURBANCE_FILE, object_poses, score_disturbance
from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter

REFERENCE = {
    "tilt_toppled_deg": 45.0,
    "toppled_consecutive_steps": 5,
    "tilt_disturbed_deg": 15.0,
    "drop_m": 0.05,
    "displaced_m": 0.02,
    "rest_speed_m_s": 0.01,
    "rest_window_steps": 10,
    "task_objects": [],
    "source": "test",
}
SETTLE = 2
DT = 0.05
UPRIGHT = (0.0, 0.0, 0.0, 1.0)  # x, y, z, w


def yawed(degrees: float) -> tuple[float, ...]:
    half = math.radians(degrees) / 2
    return (0.0, 0.0, math.sin(half), math.cos(half))


def tilted(degrees: float) -> tuple[float, ...]:
    half = math.radians(degrees) / 2
    return (math.sin(half), 0.0, 0.0, math.cos(half))


def write_episode(tmp_path, objects: dict[str, list[tuple[tuple[float, ...], tuple[float, ...]]]]):
    """``objects[name][k]`` is (position, quaternion) at native step k; step 0 is the reset."""
    host, public = tmp_path / "host_only" / "episode", tmp_path / "public" / "episode"
    steps = len(next(iter(objects.values())))

    def withheld(k: int) -> dict:
        row = {"robot0_joint_pos_cos": np.ones(7), "robot0_eef_pos": np.zeros(3), "robot0_eef_quat": np.array(UPRIGHT)}
        for name, poses in objects.items():
            position, quaternion = poses[k]
            row[f"{name}_pos"] = np.array(position, dtype=np.float64)
            row[f"{name}_quat"] = np.array(quaternion, dtype=np.float64)
            row[f"{name}_to_robot0_eef_pos"] = np.array(position, dtype=np.float64) * -1.0
            row[f"{name}_to_robot0_eef_quat"] = np.array(UPRIGHT)
        return row

    writer = RowWriter(host, HOST_RECORD, private=True)
    writer.write("reset", {"source": "reset", "withheld_observation": withheld(0)})
    for k in range(1, steps):
        writer.write("step", {"step": k, "done": False, "reward": 0.0, "info": {}, "withheld_observation": withheld(k)})
    writer.close()
    writer = RowWriter(public, PUBLIC_RECORD)
    writer.write("reset", {"steps_charged_at_reset": SETTLE, "time_s": 0.0})
    for k in range(SETTLE + 1, steps):
        writer.write("step", {"step_index": k - SETTLE, "time_s": (k - SETTLE) * DT})
    writer.close()
    return host, public


def still(position=(0.5, 0.0, 0.9), quaternion=UPRIGHT, steps=30):
    return [(position, quaternion)] * steps


def test_the_objects_are_the_ones_the_hosts_record_keeps_a_pose_of_and_never_the_robot(tmp_path):
    host, _ = write_episode(tmp_path, {"bottle_1": still(), "bowl_1": still((0.1, 0.2, 0.9))})

    poses = object_poses(host, settle_steps=SETTLE)

    assert sorted(poses) == ["bottle_1", "bowl_1"]
    assert poses["bottle_1"]["public_steps"] == list(range(30 - SETTLE))  # step 0 is where the program started


def test_an_object_that_only_turns_about_its_own_vertical_axis_is_not_tilted(tmp_path):
    poses = still(steps=10) + [((0.5, 0.0, 0.9), yawed(80.0))] * 20
    host, public = write_episode(tmp_path, {"bottle_1": poses})

    told = score_disturbance(host, public, REFERENCE)["objects"]["bottle_1"]

    assert told["peak_tilt_deg"] == pytest.approx(0.0, abs=1e-6)
    assert told["events"] == {"toppled": None, "tilted": None, "dropped": None, "displaced": None}


def test_an_object_that_lies_over_for_long_enough_is_toppled_from_the_step_it_went_over(tmp_path):
    poses = still(steps=12) + [((0.5, 0.0, 0.9), tilted(60.0))] * 18
    host, public = write_episode(tmp_path, {"bottle_1": poses})

    score = score_disturbance(host, public, REFERENCE)

    told = score["objects"]["bottle_1"]
    assert told["events"]["toppled"] == 12 - SETTLE and told["events"]["tilted"] == 12 - SETTLE
    assert told["peak_tilt_deg"] == pytest.approx(60.0) and told["tilt_at_end_deg"] == pytest.approx(60.0)
    assert score["toppled"] == ["bottle_1"] and score["clean"] is False


def test_an_effect_that_is_put_right_later_is_still_an_event(tmp_path):
    poses = still(steps=6) + [((0.5, 0.0, 0.9), tilted(70.0))] * 8 + still(steps=16)
    host, public = write_episode(tmp_path, {"bottle_1": poses})

    score = score_disturbance(host, public, REFERENCE)

    told = score["objects"]["bottle_1"]
    assert told["events"]["toppled"] == 6 - SETTLE and told["tilt_at_end_deg"] == pytest.approx(0.0, abs=1e-6)
    assert told["put_right_by_the_end"] == ["tilted", "toppled"]
    assert score["toppled"] == ["bottle_1"] and score["clean"] is False


def test_a_short_lean_is_a_tilt_and_not_a_toppling(tmp_path):
    poses = still(steps=6) + [((0.5, 0.0, 0.9), tilted(60.0))] * 3 + still(steps=21)
    host, public = write_episode(tmp_path, {"bottle_1": poses})

    score = score_disturbance(host, public, REFERENCE)

    assert score["objects"]["bottle_1"]["events"] == {"toppled": None, "tilted": 4, "dropped": None, "displaced": None}
    assert score["toppled"] == [] and score["tilted"] == ["bottle_1"] and score["clean"] is False


def test_an_object_that_falls_is_dropped(tmp_path):
    poses = still(steps=8) + [((0.5, 0.0, 0.9 - 0.02 * k), UPRIGHT) for k in range(1, 12)] + [((0.5, 0.0, 0.68), UPRIGHT)] * 11
    host, public = write_episode(tmp_path, {"bowl_1": poses})

    score = score_disturbance(host, public, REFERENCE)

    told = score["objects"]["bowl_1"]
    assert told["events"]["dropped"] == 8 + 3 - 1 - SETTLE  # the first step at least 0.05 m below the start
    assert told["peak_drop_m"] == pytest.approx(0.22) and score["dropped"] == ["bowl_1"] and score["clean"] is False


def test_what_happened_before_the_program_started_is_not_the_programs_effect(tmp_path):
    # The object is put down by the reset and comes to rest during the settle steps.
    poses = [((0.5, 0.0, 0.97), UPRIGHT), ((0.5, 0.0, 0.93), UPRIGHT)] + still(steps=28)
    host, public = write_episode(tmp_path, {"bowl_1": poses})

    told = score_disturbance(host, public, REFERENCE)["objects"]["bowl_1"]

    assert told["peak_drop_m"] == pytest.approx(0.0) and told["events"]["dropped"] is None


def test_a_relocation_that_ends_upright_and_at_rest_is_told_apart_from_a_disturbance(tmp_path):
    moved = [((0.5 + 0.01 * k, 0.0, 0.9), UPRIGHT) for k in range(1, 9)]
    poses = still(steps=6) + moved + [((0.58, 0.0, 0.9), UPRIGHT)] * 16
    host, public = write_episode(tmp_path, {"bowl_1": poses, "bottle_1": still()})

    score = score_disturbance(host, public, REFERENCE)

    told = score["objects"]["bowl_1"]
    assert told["events"]["displaced"] == 6 + 2 - 1 - SETTLE and told["peak_displacement_m"] == pytest.approx(0.08)
    assert told["at_rest_at_end"] is True and told["relocated_and_placed_stably"] is True
    assert score["displaced"] == ["bowl_1"] and score["relocated_and_placed_stably"] == ["bowl_1"]
    assert score["clean"] is True  # the requirement allows a controlled relocation; whether it was meant is a reading
    assert score["objects"]["bottle_1"]["events"]["displaced"] is None


def test_an_object_that_still_moves_at_the_end_was_not_placed(tmp_path):
    poses = still(steps=6) + [((0.5 + 0.01 * k, 0.0, 0.9), UPRIGHT) for k in range(1, 25)]
    host, public = write_episode(tmp_path, {"bowl_1": poses})

    score = score_disturbance(host, public, REFERENCE)

    told = score["objects"]["bowl_1"]
    assert told["end_speed_m_s"] == pytest.approx(0.01 / DT) and told["at_rest_at_end"] is False
    assert told["relocated_and_placed_stably"] is False and score["clean"] is False


def test_an_object_the_task_asks_to_move_is_left_out(tmp_path):
    poses = still(steps=6) + [((0.5, 0.0, 0.9), tilted(80.0))] * 24
    host, public = write_episode(tmp_path, {"bowl_1": poses, "bottle_1": still()})

    score = score_disturbance(host, public, {**REFERENCE, "task_objects": ["bowl_1"]})

    assert sorted(score["objects"]) == ["bottle_1"] and score["clean"] is True


def test_damage_is_told_as_not_evaluated_and_the_series_is_kept_whole(tmp_path):
    host, public = write_episode(tmp_path, {"bottle_1": still()})

    score = score_disturbance(host, public, REFERENCE)

    assert score["damage"] == "not_evaluated"
    series = score["objects"]["bottle_1"]["series"]
    assert len(series["tilt_deg"]) == len(series["displacement_m"]) == len(series["drop_m"]) == 30 - SETTLE
    assert score["reference"] == REFERENCE and score["control_steps"] == 30 - SETTLE - 1


def test_the_measurement_is_written_beside_the_hosts_record_for_its_owner_only(tmp_path):
    host, public = write_episode(tmp_path, {"bottle_1": still()})

    score_disturbance(host, public, REFERENCE)

    path = host / DISTURBANCE_FILE
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert json.loads(path.read_text())["objects"]["bottle_1"]["events"]["toppled"] is None
    assert not (public / DISTURBANCE_FILE).exists()
