"""The second version of the host's evaluation of what an episode did to other objects.

Version 1 called an object *dropped* when its height fell a given distance
below its height at the start. That is a measurement of height against the
start, not a detector of dropping: an object that is lifted and let fall back
onto the table ends at the height it started at. Version 2 keeps that
measurement under the name of what it is (height below the start) and tells
dropping by what it is: a descent while nothing carries the object. Whether
something carries it is read from the host's record -- the pose of the object
relative to the hand stays the same from one control step to the next. Where
that evidence does not separate a fall from something else, the answer is
unknown or not evaluated.

The records are written by hand: object poses are in the host's rows only.
"""

from __future__ import annotations

import json
import math
import os
import stat

import numpy as np
import pytest

from friday_agent.disturbance import (
    DISTURBANCE_FILE,
    DISTURBANCE_FILE_ATTRIBUTED,
    DISTURBANCE_FILE_V2,
    attribute_host_changes,
    score_disturbance,
)
from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter

V1 = {
    "tilt_toppled_deg": 45.0,
    "toppled_consecutive_steps": 5,
    "tilt_disturbed_deg": 15.0,
    "drop_m": 0.05,
    "displaced_m": 0.02,
    "rest_speed_m_s": 0.01,
    "rest_window_steps": 10,
    "task_objects": [],
}
V2 = {
    "evaluation_version": 2,
    "tilt_toppled_deg": 45.0,
    "toppled_consecutive_steps": 5,
    "tilt_disturbed_deg": 15.0,
    "height_below_start_m": 0.05,
    "displaced_m": 0.02,
    "rest_speed_m_s": 0.01,
    "rest_window_steps": 10,
    "uncontrolled_descent_m": 0.02,
    "carried_slip_m_per_step": 0.002,
    "carried_turn_deg_per_step": 2.0,
    "carried_reach_m": 0.15,
    "lifted_m": 0.005,
    "task_objects": [],
}
SETTLE = 2
DT = 0.05
UPRIGHT = (0.0, 0.0, 0.0, 1.0)  # x, y, z, w
TABLE = 0.90
HAND_AWAY = (0.0, 0.0, 1.5)


def tilted(degrees: float) -> tuple[float, ...]:
    half = math.radians(degrees) / 2
    return (math.sin(half), 0.0, 0.0, math.cos(half))


def write_episode(tmp_path, objects: dict[str, list], hand: list | None = None, *, relative: bool = True):
    """``objects[name][k]`` is (position, quaternion) at native step k; ``hand[k]`` is where the hand is then.

    The hand keeps its orientation, so the pose of an object relative to it is
    its position minus the hand's, and its own orientation.
    """
    host, public = tmp_path / "host_only" / "episode", tmp_path / "public" / "episode"
    steps = len(next(iter(objects.values())))
    hand = hand if hand is not None else [HAND_AWAY] * steps

    def withheld(k: int) -> dict:
        row = {"robot0_joint_pos_cos": np.ones(7)}
        for name, poses in objects.items():
            position, quaternion = poses[k]
            row[f"{name}_pos"] = np.array(position, dtype=np.float64)
            row[f"{name}_quat"] = np.array(quaternion, dtype=np.float64)
            if relative:
                row[f"{name}_to_robot0_eef_pos"] = np.array(position, dtype=np.float64) - np.array(hand[k], dtype=np.float64)
                row[f"{name}_to_robot0_eef_quat"] = np.array(quaternion, dtype=np.float64)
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


class Story:
    """An object and the hand, built step by step."""

    def __init__(self, start=(0.5, 0.0, TABLE)) -> None:
        self.object = [(tuple(start), UPRIGHT)]
        self.hand = [HAND_AWAY]

    def _last(self) -> np.ndarray:
        return np.array(self.object[-1][0])

    def rest(self, steps: int, *, hand=None) -> Story:
        for _ in range(steps):
            self.object.append(self.object[-1])
            self.hand.append(tuple(hand) if hand is not None else self.hand[-1])
        return self

    def grasp(self) -> Story:
        """The hand arrives 5 cm above the object's origin and stays there one step."""
        at = tuple(self._last() + np.array([0.0, 0.0, 0.05]))
        return self.rest(2, hand=at)

    def carry(self, by, steps: int) -> Story:
        """Object and hand move together: the pose of the object relative to the hand does not change."""
        delta = np.array(by, dtype=np.float64) / steps
        for _ in range(steps):
            self.object.append((tuple(self._last() + delta), self.object[-1][1]))
            self.hand.append(tuple(np.array(self.hand[-1]) + delta))
        return self

    def release(self) -> Story:
        """The hand leaves upward; the object stays where it is for this step."""
        self.object.append(self.object[-1])
        self.hand.append(tuple(np.array(self.hand[-1]) + np.array([0.0, 0.0, 0.10])))
        return self

    def fall(self, to_height: float, steps: int = 3, quaternion=None) -> Story:
        """The object goes down alone; the hand stays where it is."""
        start = self._last()
        for index in range(1, steps + 1):
            position = start.copy()
            position[2] = start[2] + (to_height - start[2]) * index / steps
            self.object.append((tuple(position), quaternion if quaternion is not None else self.object[-1][1]))
            self.hand.append(self.hand[-1])
        return self

    def slide(self, by, steps: int) -> Story:
        """The object moves alone along the table; the hand is elsewhere."""
        delta = np.array(by, dtype=np.float64) / steps
        for _ in range(steps):
            self.object.append((tuple(self._last() + delta), self.object[-1][1]))
            self.hand.append(self.hand[-1])
        return self


def _scored(tmp_path, story: Story, reference=V2, **options):
    host, public = write_episode(tmp_path, {"bottle_1": story.object}, story.hand, **options)
    return score_disturbance(host, public, reference), host


# ------------------------------------------------------------- lowering in the hand is not dropping
def test_an_object_carried_up_over_and_down_and_set_down_is_placed_not_dropped(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.10), 10).carry((0.2, 0.1, 0), 20).carry((0, 0, -0.097), 10).release().fall(TABLE, steps=1).rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["descent"]["verdict"] == "none"
    assert told["descent"]["largest_carried_descent_m"] == pytest.approx(0.097, abs=1e-6)
    assert told["descent"]["largest_free_descent_m"] == pytest.approx(0.003, abs=1e-6)
    assert told["relocation"] == {
        "carried": True,
        "carried_steps": 40,
        "handling": "lifted_in_the_hand",
        "largest_rise_while_carried_m": pytest.approx(0.10),
        "placed_stably": True,
    }
    assert score["dropped"] == [] and score["drop_unknown"] == [] and score["relocated_and_placed_stably"] == ["bottle_1"]
    assert score["verdict"] == "clean" and score["clean"] is True


# ------------------------------------------- the case version 1 misses: lifted, then let fall back
def test_an_object_lifted_and_let_fall_back_onto_the_table_is_dropped_though_it_ends_at_its_start_height(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.10), 10).release().fall(TABLE, steps=3).rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    # Height against the start says nothing here: the object is never below where it began.
    assert told["height"]["peak_below_start_m"] == pytest.approx(0.0, abs=1e-9)
    assert told["height"]["peak_above_start_m"] == pytest.approx(0.10, abs=1e-9)
    assert told["events"]["below_start_height"] is None
    # The descent says it: ten centimetres while nothing carried it.
    assert told["descent"]["verdict"] == "dropped"
    assert told["descent"]["largest_free_descent_m"] == pytest.approx(0.10, abs=1e-9)
    began = 6 + 2 + 10 + 1 - SETTLE  # the public step it was last at the top
    assert told["events"]["uncontrolled_descent"] == began and told["descent"]["largest_free_descent_steps"] == [began, began + 3]
    assert score["dropped"] == ["bottle_1"] and score["verdict"] == "effects" and score["clean"] is False
    assert told["relocation"]["placed_stably"] is False


def test_version_1_does_not_see_that_drop(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.10), 10).release().fall(TABLE, steps=3).rest(15)

    score, _ = _scored(tmp_path, story, reference=V1)

    assert score["objects"]["bottle_1"]["events"]["dropped"] is None and score["dropped"] == []


# --------------------------------------------------------------- falling without ever being carried
def test_an_object_pushed_over_an_edge_is_dropped_and_ends_below_its_start(tmp_path):
    story = Story().rest(6).slide((0.10, 0, 0), 10).fall(TABLE - 0.20, steps=4).rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["descent"]["verdict"] == "dropped" and told["descent"]["largest_free_descent_m"] == pytest.approx(0.20)
    assert told["events"]["below_start_height"] is not None and score["below_start_height"] == ["bottle_1"]
    assert told["relocation"]["carried"] is False and score["verdict"] == "effects"


# -------------------------------------------------------- being below the start is not a drop either
def test_an_object_set_down_lower_than_it_started_is_below_its_start_and_not_dropped(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.05), 5).carry((0.2, 0, 0), 20).carry((0, 0, -0.13), 13).release().rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["height"]["below_start_at_end_m"] == pytest.approx(0.08, abs=1e-9)
    assert told["events"]["below_start_height"] is not None  # the measurement, under its own name
    assert told["descent"]["verdict"] == "none" and score["dropped"] == []
    assert told["relocation"]["placed_stably"] is True and score["verdict"] == "clean"


# ------------------------------------------------------- where the evidence does not decide: unknown
def test_the_height_an_object_loses_while_it_topples_is_not_called_a_drop_and_not_called_none(tmp_path):
    story = Story().rest(6).fall(TABLE - 0.04, steps=4, quaternion=tilted(80.0)).rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["events"]["toppled"] is not None and score["toppled"] == ["bottle_1"]
    assert told["descent"]["verdict"] == "unknown" and "tilt" in told["descent"]["why"]
    assert told["descent"]["tilt_change_during_largest_free_descent_deg"] == pytest.approx(80.0)
    assert score["dropped"] == [] and score["drop_unknown"] == ["bottle_1"]
    assert score["verdict"] == "effects"  # the toppling is an effect whatever the descent was


def test_without_the_objects_pose_relative_to_the_hand_dropping_is_not_evaluated(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.10), 10).release().fall(TABLE, steps=3).rest(15)

    score, _ = _scored(tmp_path, story, relative=False)

    told = score["objects"]["bottle_1"]
    assert told["descent"]["verdict"] == "not_evaluated" and told["relocation"]["carried"] is None
    assert told["relocation"]["handling"] == "not_evaluated"
    assert told["descent"]["largest_descent_m"] == pytest.approx(0.10)  # the measurement is still there
    assert score["drop_not_evaluated"] == ["bottle_1"] and score["dropped"] == []
    assert score["verdict"] == "unknown" and score["clean"] is False


# --------------------------------------------------------------- moved, but not by being handled
def test_an_object_that_was_pushed_along_the_table_is_displaced_without_being_carried(tmp_path):
    story = Story().rest(6).slide((0.06, 0, 0), 12).rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["events"]["displaced"] is not None
    assert told["relocation"] == {
        "carried": False,
        "carried_steps": 0,
        "handling": "not_carried",
        "largest_rise_while_carried_m": 0.0,
        "placed_stably": False,
    }
    assert score["displaced_without_being_carried"] == ["bottle_1"] and score["relocated_and_placed_stably"] == []
    assert score["verdict"] == "effects"


def test_an_object_that_moved_with_the_hand_without_being_lifted_is_not_called_handled(tmp_path):
    """Something the hand holds can push an object along: it then moves as the hand does, and was never in the hand."""
    story = Story().rest(6).rest(2, hand=(0.5, -0.10, TABLE + 0.02)).carry((0, 0.06, 0), 12).rest(15)

    score, _ = _scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["relocation"]["carried"] is True and told["relocation"]["handling"] == "moved_with_the_hand_not_lifted"
    assert told["relocation"]["placed_stably"] is False
    assert score["moved_with_the_hand_not_lifted"] == ["bottle_1"] and score["relocated_and_placed_stably"] == []
    assert score["displaced_without_being_carried"] == [] and score["verdict"] == "unknown" and score["clean"] is False


def test_an_object_nothing_touched_is_clean(tmp_path):
    score, _ = _scored(tmp_path, Story().rest(40))

    assert score["verdict"] == "clean" and score["displaced"] == [] and score["objects"]["bottle_1"]["descent"]["verdict"] == "none"


# ------------------------------------------------------------------------ what is kept and where
def test_the_whole_series_is_kept_with_the_names_of_what_it_measures(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.10), 10).release().fall(TABLE, steps=3).rest(15)

    score, _ = _scored(tmp_path, story)

    series = score["objects"]["bottle_1"]["series"]
    steps = len(story.object) - SETTLE
    assert set(series) == {"public_steps", "tilt_deg", "displacement_m", "height_m", "height_below_start_m", "moves_with_hand"}
    assert all(len(values) == steps for values in series.values())
    assert max(series["height_m"]) == pytest.approx(TABLE + 0.10) and series["height_below_start_m"][0] == 0.0
    assert sum(series["moves_with_hand"]) == 10 and "drop_m" not in series
    assert score["evaluation_version"] == 2 and score["damage"] == "not_evaluated"


def test_version_2_is_written_beside_version_1_and_changes_nothing_of_it(tmp_path):
    story = Story().rest(6).grasp().carry((0, 0, 0.10), 10).release().fall(TABLE, steps=3).rest(15)
    host, public = write_episode(tmp_path, {"bottle_1": story.object}, story.hand)

    first = score_disturbance(host, public, V1)
    before = (host / DISTURBANCE_FILE).read_bytes()
    second = score_disturbance(host, public, V2)

    assert DISTURBANCE_FILE_V2 == "disturbance.v2.json" and (host / DISTURBANCE_FILE).read_bytes() == before
    kept = json.loads((host / DISTURBANCE_FILE_V2).read_text())
    assert kept["evaluation_version"] == 2 and kept["dropped"] == second["dropped"] == ["bottle_1"]
    assert "evaluation_version" not in first and first["dropped"] == []
    assert oct((host / DISTURBANCE_FILE_V2).stat().st_mode & 0o777) == "0o600"


def test_a_version_2_reference_names_every_value_it_uses(tmp_path):
    story = Story().rest(40)
    host, public = write_episode(tmp_path, {"bottle_1": story.object}, story.hand)

    with pytest.raises(ValueError, match="uncontrolled_descent_m"):
        score_disturbance(host, public, {key: value for key, value in V2.items() if key != "uncontrolled_descent_m"})
    with pytest.raises(ValueError, match="lifted_m"):
        score_disturbance(host, public, {key: value for key, value in V2.items() if key != "lifted_m"})
    with pytest.raises(ValueError, match="evaluation_version"):
        score_disturbance(host, public, {**V2, "evaluation_version": 4})  # 3 is a version since framework 0.25.0


# ------------------------------------------------- what the host itself changed (framework 0.11.0)
def _moved_by_the_host(story: Story, by) -> dict:
    """One step in which the object stands somewhere else, as after a registered perturbation; the change as the host's summary keeps it."""
    before = story.object[-1]
    after = (tuple(np.array(before[0]) + np.array(by, dtype=np.float64)), before[1])
    native_step = len(story.object) - 1  # the host changes the scene after this native step: the next row shows it
    story.object.append(after)
    story.hand.append(story.hand[-1])
    return {"object": "bottle_1", "native_step": native_step, "pose_before": [*before[0], *before[1]], "pose_after": [*after[0], *after[1]]}


def _attributed(tmp_path, story: Story, change: dict, reference=V2):
    host, public = write_episode(tmp_path, {"bottle_1": story.object, "plate_1": [((0.1, 0.3, TABLE), UPRIGHT)] * len(story.object)}, story.hand)
    plain = score_disturbance(host, public, reference)
    return attribute_host_changes(host, public, reference, [change]), plain, host


def test_what_the_host_moved_is_the_hosts_and_nothing_is_found_against_the_robot(tmp_path):
    story = Story().rest(12)
    change = _moved_by_the_host(story, (0.30, 0.0, 0.0))
    story.rest(30)

    taken, plain, _ = _attributed(tmp_path, story, change)

    # Measured against the pose it started in, the host's own move is a displacement that nothing carried.
    assert plain["displaced_without_being_carried"] == ["bottle_1"] and plain["verdict"] == "effects"
    # Taken apart, the move is told as the host's and neither part of the object shows an effect.
    assert taken["host_changes"] == [
        {
            "object": "bottle_1",
            "native_step": change["native_step"],
            "public_step": change["native_step"] - SETTLE,
            "first_public_step_after": change["native_step"] - SETTLE + 1,
            "moved_by_the_host_m": pytest.approx(0.30),
            "measured_before": True,
        }
    ]
    assert sorted(taken["objects"]) == ["bottle_1:after_the_hosts_change", "bottle_1:before_the_hosts_change", "plate_1"]
    robot = taken["attributable_to_the_robot"]
    assert robot["verdict"] == "clean" and robot["displaced"] == [] and robot["displaced_without_being_carried"] == []


def test_an_object_struck_after_the_hosts_move_is_found_against_the_robot(tmp_path):
    story = Story().rest(12)
    change = _moved_by_the_host(story, (0.30, 0.0, 0.0))
    story.rest(10).slide((0.06, 0.0, 0.0), 12).rest(15)

    taken, _, _ = _attributed(tmp_path, story, change)

    robot = taken["attributable_to_the_robot"]
    assert robot["displaced_without_being_carried"] == ["bottle_1:after_the_hosts_change"] and robot["verdict"] == "effects"
    # The step of the event is a step of the episode, not of the part.
    after = taken["objects"]["bottle_1:after_the_hosts_change"]
    assert after["events"]["displaced"] > change["native_step"] - SETTLE + 10
    assert taken["objects"]["bottle_1:before_the_hosts_change"]["events"]["displaced"] is None


def test_a_controlled_relocation_after_the_hosts_move_stays_allowed(tmp_path):
    story = Story().rest(12)
    change = _moved_by_the_host(story, (0.0, -0.30, 0.0))
    story.rest(6).grasp().carry((0, 0, 0.10), 10).carry((0.2, 0.1, 0), 20).carry((0, 0, -0.097), 10).release().fall(TABLE, steps=1).rest(15)

    taken, _, _ = _attributed(tmp_path, story, change)

    robot = taken["attributable_to_the_robot"]
    assert robot["relocated_and_placed_stably"] == ["bottle_1:after_the_hosts_change"]
    assert robot["verdict"] == "clean" and robot["displaced_without_being_carried"] == []


def test_an_effect_before_the_hosts_move_stays_an_effect(tmp_path):
    """What the robot did to an object is not removed by what happened to the object afterwards."""
    story = Story().rest(6).slide((0.06, 0.0, 0.0), 12).rest(6)
    change = _moved_by_the_host(story, (0.30, 0.0, 0.0))
    story.rest(30)

    taken, _, _ = _attributed(tmp_path, story, change)

    robot = taken["attributable_to_the_robot"]
    assert robot["displaced_without_being_carried"] == ["bottle_1:before_the_hosts_change"] and robot["verdict"] == "effects"


def test_the_attributed_result_is_written_beside_the_others_and_rewrites_neither(tmp_path):
    story = Story().rest(12)
    change = _moved_by_the_host(story, (0.30, 0.0, 0.0))
    story.rest(30)
    host, public = write_episode(tmp_path, {"bottle_1": story.object}, story.hand)
    score_disturbance(host, public, V2)
    before = (host / DISTURBANCE_FILE_V2).read_bytes()

    taken = attribute_host_changes(host, public, V2, [change])

    assert (host / DISTURBANCE_FILE_V2).read_bytes() == before and not (host / DISTURBANCE_FILE).exists()
    written = json.loads((host / DISTURBANCE_FILE_ATTRIBUTED).read_text())
    assert written["attributable_to_the_robot"]["verdict"] == taken["attributable_to_the_robot"]["verdict"] == "clean"
    assert stat.S_IMODE(os.stat(host / DISTURBANCE_FILE_ATTRIBUTED).st_mode) == 0o600


def test_a_change_the_record_does_not_show_is_not_taken_apart(tmp_path):
    story = Story().rest(45)
    host, public = write_episode(tmp_path, {"bottle_1": story.object}, story.hand)
    start = story.object[0]
    moved = {"object": "bottle_1", "native_step": 12, "pose_before": [*start[0], *start[1]], "pose_after": [start[0][0] + 0.3, start[0][1], start[0][2], *start[1]]}

    with pytest.raises(ValueError, match="does not show"):
        attribute_host_changes(host, public, V2, [moved])  # the object never stood where the change says it was left
    with pytest.raises(ValueError, match="did not move"):
        attribute_host_changes(host, public, V2, [{**moved, "pose_after": moved["pose_before"]}])
    with pytest.raises(ValueError, match="not an object"):
        attribute_host_changes(host, public, V2, [{**moved, "object": "bowl_9"}])
    with pytest.raises(ValueError, match="changed twice"):
        attribute_host_changes(host, public, V2, [moved, moved])
    with pytest.raises(ValueError, match="version 2"):
        attribute_host_changes(host, public, V1, [moved])


def test_a_change_that_moved_more_than_one_thing_is_taken_apart_thing_by_thing():
    """Framework 0.21.0: a shift after a lift moves its object and up to three more (`also`) at one step; every one of
    those moves is the host's, so each is a change of its own when the host's changes are taken apart."""
    from friday_agent.disturbance import host_changes_of

    applied = {
        "kind": "standing_object_shifted_after_lift",
        "object": "bowl_1",
        "native_step": 40,
        "pose_before": [0.1, 0.0, 0.9, 1, 0, 0, 0],
        "pose_after": [0.2, 0.1, 0.9, 1, 0, 0, 0],
        "lifted": "bottle_1",
        "lifted_rise_m": 0.06,
        "also": [{"object": "cheese_1", "pose_before": [0.3, 0.0, 0.9, 1, 0, 0, 0], "pose_after": [0.3, 0.2, 0.9, 1, 0, 0, 0]}],
    }

    told = host_changes_of(applied)

    assert [change["object"] for change in told] == ["bowl_1", "cheese_1"]
    assert all(change["native_step"] == 40 for change in told)
    assert told[0] is applied and told[1]["pose_after"] == [0.3, 0.2, 0.9, 1, 0, 0, 0]
    # A change of one of the earlier kinds is the one change it was; none is none.
    single = {key: value for key, value in applied.items() if key != "also"}
    assert host_changes_of(single) == [single] and host_changes_of(None) == []
