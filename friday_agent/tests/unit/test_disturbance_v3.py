"""The third version of the host's evaluation of what an episode did to other objects (framework 0.25.0).

Version 2 took a thing that had been lifted in the hand and was at rest at
the end of the episode for placed stably. Rest is not support: a bottle the
gripper still holds, in a hand that holds still, is at rest. Round 17 met
that on a run which ended with a bottle motionless in the gripper. Version 3
keeps what version 2 measures and adds whether the hand has let go: since the
last step the thing moved with the hand, the hand left it or the fingers
opened. These tests tell a bottle held motionless in the gripper apart from
one released and standing on a surface, and show that nothing version 2 wrote
or would write is changed.

The records are written by hand: object poses are in the host's rows only,
the opening of the gripper is the public record's measured one.
"""

from __future__ import annotations

import json
import os
import stat

import numpy as np
import pytest
from test_completion_score import write_episode as write_scored_episode

from friday_agent.disturbance import (
    DISTURBANCE_FILE_ATTRIBUTED,
    DISTURBANCE_FILE_ATTRIBUTED_V3,
    DISTURBANCE_FILE_V2,
    DISTURBANCE_FILE_V3,
    REFERENCE_FIELDS_V3,
    attribute_host_changes,
    gripper_openings,
    score_disturbance,
)
from friday_agent.host_record import HOST_RECORD
from friday_agent.outcomes import outcome_row
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter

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
    "carried_reach_m": 0.25,
    "lifted_m": 0.005,
    "task_objects": [],
}
V3 = {**V2, "evaluation_version": 3, "released_separation_m": 0.02, "released_opening": 0.1}
SETTLE = 2
DT = 0.05
UPRIGHT = (0.0, 0.0, 0.0, 1.0)  # x, y, z, w
TABLE = 0.90
SHELF = 0.95
HAND_AWAY = (0.0, 0.0, 1.5)
OPEN, CLOSED_ON_BOTTLE, CLOSED_ON_NOTHING = 1.0, 0.18, 0.0


class Story:
    """Things, the hand and the fingers, built control step by control step (index 0 is the reset)."""

    def __init__(self, start=(0.5, 0.0, TABLE), **others) -> None:
        self.things = {"bottle_1": [(tuple(start), UPRIGHT)]} | {name: [(tuple(at), UPRIGHT)] for name, at in others.items()}
        self.hand = [HAND_AWAY]
        self.opening = [OPEN]

    def _at(self, name="bottle_1") -> np.ndarray:
        return np.array(self.things[name][-1][0])

    def _step(self, *, bottle=None, hand=None, opening=None, **moved) -> None:
        for name, poses in self.things.items():
            if name == "bottle_1" and bottle is not None:
                poses.append((tuple(bottle), poses[-1][1]))
            elif name in moved:
                poses.append((tuple(moved[name]), poses[-1][1]))
            else:
                poses.append(poses[-1])
        self.hand.append(tuple(hand) if hand is not None else self.hand[-1])
        self.opening.append(self.opening[-1] if opening is None else opening)

    def still(self, steps: int) -> Story:
        """Nothing moves: the things, the hand and the fingers stay as they are."""
        for _ in range(steps):
            self._step()
        return self

    def grasp(self) -> Story:
        """The open hand arrives 5 cm above the bottle's origin; the fingers close and stop on the bottle."""
        at = self._at() + np.array([0.0, 0.0, 0.05])
        self._step(hand=at)
        for opening in (0.7, 0.4, CLOSED_ON_BOTTLE, CLOSED_ON_BOTTLE):
            self._step(opening=opening)
        return self

    def carry(self, by, steps: int) -> Story:
        """Bottle and hand move together: the pose of the bottle in the frame of the hand does not change."""
        delta = np.array(by, dtype=np.float64) / steps
        for _ in range(steps):
            self._step(bottle=self._at() + delta, hand=np.array(self.hand[-1]) + delta)
        return self

    def open_fingers(self) -> Story:
        """The fingers open where the hand is; the hand does not move."""
        for opening in (0.4, 0.7, OPEN):
            self._step(opening=opening)
        return self

    def retreat(self, by=(0.0, 0.0, 0.10), steps: int = 5) -> Story:
        """The hand moves away alone."""
        delta = np.array(by, dtype=np.float64) / steps
        for _ in range(steps):
            self._step(hand=np.array(self.hand[-1]) + delta)
        return self

    def fall(self, to_height: float, steps: int = 3) -> Story:
        """The bottle goes down alone; the hand stays where it is."""
        start = self._at()
        for index in range(1, steps + 1):
            position = start.copy()
            position[2] = start[2] + (to_height - start[2]) * index / steps
            self._step(bottle=position)
        return self

    def host_moves(self, name: str, to) -> Story:
        """The host puts another thing somewhere else between two control steps."""
        self._step(**{name: to})
        return self


def write_episode(tmp_path, story: Story, *, openings: bool = True, relative: bool = True):
    """The host's record (poses of every thing, also in the frame of the hand) and the public one (the gripper's opening)."""
    host, public = tmp_path / "host_only" / "episode", tmp_path / "public" / "episode"
    steps = len(story.hand)

    def withheld(k: int) -> dict:
        row = {"robot0_joint_pos_cos": np.ones(7)}
        for name, poses in story.things.items():
            position, quaternion = poses[k]
            row[f"{name}_pos"] = np.array(position, dtype=np.float64)
            row[f"{name}_quat"] = np.array(quaternion, dtype=np.float64)
            if relative:
                row[f"{name}_to_robot0_eef_pos"] = np.array(position, dtype=np.float64) - np.array(story.hand[k], dtype=np.float64)
                row[f"{name}_to_robot0_eef_quat"] = np.array(quaternion, dtype=np.float64)
        return row

    def observed(k: int) -> dict:
        return {"observation": {"robot_state": {"gripper_positions": {"primary": story.opening[k]}}}} if openings else {}

    writer = RowWriter(host, HOST_RECORD, private=True)
    writer.write("reset", {"source": "reset", "withheld_observation": withheld(0)})
    for k in range(1, steps):
        writer.write("step", {"step": k, "done": False, "reward": 0.0, "info": {}, "withheld_observation": withheld(k)})
    writer.close()
    writer = RowWriter(public, PUBLIC_RECORD)
    writer.write("reset", {"steps_charged_at_reset": SETTLE, "time_s": 0.0, **observed(SETTLE)})
    for k in range(SETTLE + 1, steps):
        writer.write("step", {"step_index": k - SETTLE, "time_s": (k - SETTLE) * DT, **observed(k)})
    writer.close()
    return host, public


def scored(tmp_path, story: Story, reference=V3, **options):
    host, public = write_episode(tmp_path, story, **options)
    return score_disturbance(host, public, reference), host, public


def lifted_and_carried_to_above_the_shelf() -> Story:
    """The bottle is grasped, lifted 12 cm, carried sideways and lowered to 3 mm above a shelf 5 cm higher than the table."""
    return Story().still(6).grasp().carry((0, 0, 0.12), 12).carry((0.2, 0.1, 0), 20).carry((0, 0, -0.067), 10)


def held_motionless() -> Story:
    """...and then the hand holds still, fingers closed on the bottle, to the end of the episode."""
    return lifted_and_carried_to_above_the_shelf().still(20)


def released_and_standing() -> Story:
    """...and then the bottle is lowered onto the shelf, the fingers open, the hand leaves, and the bottle stands."""
    return lifted_and_carried_to_above_the_shelf().carry((0, 0, -0.003), 2).open_fingers().retreat().still(15)


# ------------------------------------------------------- held motionless is not placed; released and standing is
def test_a_bottle_held_motionless_in_the_gripper_at_the_end_is_carried_and_not_placed(tmp_path):
    score, _, _ = scored(tmp_path, held_motionless())

    told = score["objects"]["bottle_1"]
    assert told["at_rest_at_end"] is True  # it is at rest: that is what version 2 read
    release = told["relocation"]["release"]
    assert release["verdict"] == "in_the_hand"
    assert release["hand_left"] is False and release["separation_from_the_hand_since_m"] == pytest.approx(0.0, abs=1e-9)
    assert release["fingers_opened"] is False
    assert release["gripper_opening_at_last_carried_step"] == CLOSED_ON_BOTTLE and release["gripper_opening_at_end"] == CLOSED_ON_BOTTLE
    assert told["relocation"]["in_the_hand_at_end"] is True and told["relocation"]["placed_stably"] is False
    assert score["evaluation_version"] == 3
    assert score["in_the_hand_at_the_end"] == ["bottle_1"]
    assert score["carried_and_not_placed_stably"] == ["bottle_1"] and score["relocated_and_placed_stably"] == []
    assert score["verdict"] == "effects" and score["clean"] is False


def test_a_bottle_released_and_standing_on_a_surface_is_placed_stably(tmp_path):
    score, _, _ = scored(tmp_path, released_and_standing())

    told = score["objects"]["bottle_1"]
    assert told["at_rest_at_end"] is True
    release = told["relocation"]["release"]
    assert release["verdict"] == "released" and release["why"].endswith("the hand left and the fingers opened")
    assert release["hand_left"] is True and release["separation_from_the_hand_since_m"] == pytest.approx(0.10)
    assert release["fingers_opened"] is True
    assert (release["gripper_opening_at_last_carried_step"], release["gripper_opening_at_end"]) == (CLOSED_ON_BOTTLE, OPEN)
    assert told["relocation"]["in_the_hand_at_end"] is False and told["relocation"]["placed_stably"] is True
    assert score["in_the_hand_at_the_end"] == [] and score["carried_and_not_placed_stably"] == []
    assert score["relocated_and_placed_stably"] == ["bottle_1"]
    assert score["verdict"] == "clean" and score["clean"] is True


def test_the_two_endings_are_told_apart_under_one_reference_where_version_2_told_them_alike(tmp_path):
    """The same lift, carry and lowering; one ends in the closed gripper, the other standing on the shelf."""
    held, _, _ = scored(tmp_path / "held", held_motionless())
    standing, _, _ = scored(tmp_path / "standing", released_and_standing())
    held_v2, _, _ = scored(tmp_path / "held-v2", held_motionless(), V2)
    standing_v2, _, _ = scored(tmp_path / "standing-v2", released_and_standing(), V2)

    # Both are at rest at the end, which is all version 2 asked: it called both placed, and both episodes clean.
    assert held_v2["relocated_and_placed_stably"] == standing_v2["relocated_and_placed_stably"] == ["bottle_1"]
    assert held_v2["verdict"] == standing_v2["verdict"] == "clean"
    # Version 3 tells them apart.
    assert (held["verdict"], standing["verdict"]) == ("effects", "clean")
    assert (held["relocated_and_placed_stably"], standing["relocated_and_placed_stably"]) == ([], ["bottle_1"])
    assert (held["in_the_hand_at_the_end"], standing["in_the_hand_at_the_end"]) == (["bottle_1"], [])
    # Every measurement the two versions share is the same number for the same record.
    for now, before in ((held, held_v2), (standing, standing_v2)):
        a, b = now["objects"]["bottle_1"], before["objects"]["bottle_1"]
        for name in ("peak_tilt_deg", "displacement_at_end_m", "end_speed_m_s", "at_rest_at_end", "height", "descent", "events", "series"):
            assert a[name] == b[name], name


# ------------------------------------------------------------------- each kind of evidence of a release, alone
def test_fingers_that_opened_around_a_standing_bottle_have_released_it_though_the_hand_did_not_leave(tmp_path):
    story = lifted_and_carried_to_above_the_shelf().carry((0, 0, -0.003), 2).open_fingers().still(15)

    score, _, _ = scored(tmp_path, story)

    release = score["objects"]["bottle_1"]["relocation"]["release"]
    assert release["verdict"] == "released" and release["why"].endswith("the fingers opened")
    assert release["hand_left"] is False and release["fingers_opened"] is True
    assert score["relocated_and_placed_stably"] == ["bottle_1"] and score["verdict"] == "clean"


def test_a_hand_that_left_has_released_the_bottle_where_the_record_keeps_no_opening(tmp_path):
    score, _, _ = scored(tmp_path, released_and_standing(), openings=False)

    release = score["objects"]["bottle_1"]["relocation"]["release"]
    assert score["gripper_openings_read"] == 0
    assert release["verdict"] == "released" and release["why"].endswith("the hand left")
    assert release["hand_left"] is True and release["fingers_opened"] is None
    assert score["relocated_and_placed_stably"] == ["bottle_1"] and score["verdict"] == "clean"


def test_without_an_opening_a_bottle_the_hand_did_not_leave_is_in_the_hand_and_the_result_says_what_was_not_read(tmp_path):
    score, _, _ = scored(tmp_path, held_motionless(), openings=False)

    release = score["objects"]["bottle_1"]["relocation"]["release"]
    assert release["verdict"] == "in_the_hand" and release["fingers_opened"] is None
    assert "keeps no opening of the gripper" in release["why"]
    assert score["in_the_hand_at_the_end"] == ["bottle_1"] and score["verdict"] == "effects"


def test_a_hand_that_left_and_closed_on_nothing_afterwards_has_released_the_bottle(tmp_path):
    story = released_and_standing()
    for opening in (0.5, CLOSED_ON_NOTHING):
        story._step(opening=opening)
    story.still(12)

    score, _, _ = scored(tmp_path, story)

    release = score["objects"]["bottle_1"]["relocation"]["release"]
    assert release["verdict"] == "released" and release["hand_left"] is True and release["fingers_opened"] is False
    assert score["verdict"] == "clean"


# ------------------------------------------------------------------------- what else follows from the release
def test_a_bottle_held_still_within_two_centimetres_of_where_it_stood_is_in_the_hand_all_the_same(tmp_path):
    """Version 2 found nothing: not displaced by its reference, so neither placed nor unsettled."""
    story = Story().still(6).grasp().carry((0, 0, 0.012), 6).still(20)

    v2, _, _ = scored(tmp_path / "v2", story, V2)
    v3, _, _ = scored(tmp_path / "v3", story)

    assert v2["verdict"] == "clean" and v2["carried_and_not_placed_stably"] == [] and v2["displaced"] == []
    assert v3["displaced"] == [] and v3["in_the_hand_at_the_end"] == ["bottle_1"]
    assert v3["carried_and_not_placed_stably"] == ["bottle_1"] and v3["verdict"] == "effects"


def test_a_bottle_let_go_in_the_air_is_released_and_dropped_not_placed(tmp_path):
    story = Story().still(6).grasp().carry((0, 0, 0.12), 12).carry((0.2, 0.1, 0), 20).open_fingers().fall(TABLE).still(15)

    score, _, _ = scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["relocation"]["release"]["verdict"] == "released"
    assert told["descent"]["verdict"] == "dropped" and told["relocation"]["placed_stably"] is False
    assert score["dropped"] == ["bottle_1"] and score["in_the_hand_at_the_end"] == [] and score["verdict"] == "effects"


def test_a_bottle_set_down_and_taken_up_again_is_in_the_hand_at_the_end(tmp_path):
    story = released_and_standing()
    back = story._at() + np.array([0.0, 0.0, 0.05])
    story._step(hand=back)
    for opening in (0.6, CLOSED_ON_BOTTLE):
        story._step(opening=opening)
    story.carry((0, 0, 0.08), 8).still(15)

    score, _, _ = scored(tmp_path, story)

    release = score["objects"]["bottle_1"]["relocation"]["release"]
    assert release["verdict"] == "in_the_hand" and release["last_carried_step"] == len(story.hand) - 1 - 15 - SETTLE
    assert score["in_the_hand_at_the_end"] == ["bottle_1"] and score["relocated_and_placed_stably"] == []


def test_a_bottle_still_moving_with_the_hand_at_the_end_is_in_the_hand(tmp_path):
    story = lifted_and_carried_to_above_the_shelf().carry((0.1, 0, 0), 10)

    score, _, _ = scored(tmp_path, story)

    told = score["objects"]["bottle_1"]
    assert told["at_rest_at_end"] is False and told["relocation"]["release"]["verdict"] == "in_the_hand"
    assert score["carried_and_not_placed_stably"] == ["bottle_1"] and score["in_the_hand_at_the_end"] == ["bottle_1"]


def test_a_thing_nothing_lifted_has_no_release_to_evaluate_and_is_clean(tmp_path):
    story = held_motionless()
    story.things["plate_1"] = [((0.2, 0.3, TABLE), UPRIGHT)] * len(story.hand)

    score, _, _ = scored(tmp_path, story)

    plate = score["objects"]["plate_1"]["relocation"]
    assert plate["release"]["verdict"] == "not_applicable" and plate["in_the_hand_at_end"] is False
    assert score["in_the_hand_at_the_end"] == ["bottle_1"]


def test_without_the_pose_relative_to_the_hand_the_release_is_not_evaluated(tmp_path):
    score, _, _ = scored(tmp_path, held_motionless(), relative=False)

    told = score["objects"]["bottle_1"]
    assert told["relocation"]["release"]["verdict"] == "not_evaluated" and told["relocation"]["in_the_hand_at_end"] is False
    assert score["in_the_hand_at_the_end"] == [] and score["drop_not_evaluated"] == ["bottle_1"] and score["verdict"] == "unknown"


# ----------------------------------------------------------------------------- nothing on record is rewritten
def test_version_3_is_written_beside_version_2_and_changes_nothing_of_it(tmp_path):
    host, public = write_episode(tmp_path, held_motionless())
    before = score_disturbance(host, public, V2)
    kept = (host / DISTURBANCE_FILE_V2).read_bytes()

    after = score_disturbance(host, public, V3)

    assert (host / DISTURBANCE_FILE_V2).read_bytes() == kept
    assert json.loads(kept)["relocated_and_placed_stably"] == ["bottle_1"] == before["relocated_and_placed_stably"]
    written = host / DISTURBANCE_FILE_V3
    assert json.loads(written.read_text())["in_the_hand_at_the_end"] == ["bottle_1"] == after["in_the_hand_at_the_end"]
    assert stat.S_IMODE(os.stat(written).st_mode) == 0o600


def test_a_version_2_reference_is_evaluated_as_it_was(tmp_path):
    """The fields of a version 2 result are the ones it had: nothing of the release is added to it."""
    score, host, _ = scored(tmp_path, held_motionless(), V2)

    assert score["evaluation_version"] == 2 and "in_the_hand_at_the_end" not in score and "gripper_openings_read" not in score
    assert set(score["objects"]["bottle_1"]["relocation"]) == {"carried", "carried_steps", "handling", "largest_rise_while_carried_m", "placed_stably"}
    assert not (host / DISTURBANCE_FILE_V3).exists()


def test_a_version_3_reference_names_every_value_it_uses(tmp_path):
    host, public = write_episode(tmp_path, held_motionless())
    assert REFERENCE_FIELDS_V3[-2:] == ("released_separation_m", "released_opening")
    for missing in ("released_separation_m", "released_opening", "lifted_m"):
        reference = {name: value for name, value in V3.items() if name != missing}
        with pytest.raises(ValueError, match=missing):
            score_disturbance(host, public, reference)
    with pytest.raises(ValueError, match="not a version"):
        score_disturbance(host, public, V3 | {"evaluation_version": 4})


def test_a_dry_evaluation_writes_no_file(tmp_path):
    host, public = write_episode(tmp_path, held_motionless())

    score = score_disturbance(host, public, V3, write=False)

    assert score["in_the_hand_at_the_end"] == ["bottle_1"] and not (host / DISTURBANCE_FILE_V3).exists()


# ------------------------------------------------------------------------------- with a change of the host's
def test_what_the_host_moved_is_taken_apart_under_version_3_and_the_held_bottle_stays_the_robots(tmp_path):
    story = Story(bowl_1=(0.2, 0.3, TABLE)).still(6).grasp().carry((0, 0, 0.12), 12).carry((0.1, 0.05, 0), 10)
    change_at = len(story.hand)  # the native step whose row first shows the bowl where the host put it
    story.host_moves("bowl_1", (0.7, 0.1, TABLE)).carry((0.1, 0.05, 0), 10).carry((0, 0, -0.067), 10).still(20)
    host, public = write_episode(tmp_path, story)
    change = {"object": "bowl_1", "native_step": change_at, "pose_before": [0.2, 0.3, TABLE, 1, 0, 0, 0], "pose_after": [0.7, 0.1, TABLE, 1, 0, 0, 0]}
    v2 = attribute_host_changes(host, public, V2, [change])
    kept = (host / DISTURBANCE_FILE_ATTRIBUTED).read_bytes()

    v3 = attribute_host_changes(host, public, V3, [change])

    assert v2["attributable_to_the_robot"]["verdict"] == "clean"  # the defect, with the host's change taken apart as well
    robot = v3["attributable_to_the_robot"]
    assert v3["evaluation_version"] == 3 and robot["evaluation_version"] == 3
    assert robot["in_the_hand_at_the_end"] == ["bottle_1"] and robot["carried_and_not_placed_stably"] == ["bottle_1"]
    assert robot["verdict"] == "effects" and robot["displaced_without_being_carried"] == []
    assert [told["object"] for told in v3["host_changes"]] == ["bowl_1"]
    assert (host / DISTURBANCE_FILE_ATTRIBUTED).read_bytes() == kept
    assert json.loads((host / DISTURBANCE_FILE_ATTRIBUTED_V3).read_text())["attributable_to_the_robot"]["verdict"] == "effects"
    with pytest.raises(ValueError, match="version 2 or a version 3"):
        attribute_host_changes(host, public, {name: value for name, value in V2.items() if name != "evaluation_version"}, [change])


# ----------------------------------------------------------------------------------- the reading of the fingers
def test_the_openings_are_read_from_the_public_rows_that_carry_one():
    def state(value):
        return {"observation": {"robot_state": {"gripper_positions": {"primary": value}}}}

    rows = [
        {"record": "reset", **state(0.97)},
        {"record": "event", "event": "skill"},
        {"record": "step", "step_index": 1, **state(1.0)},
        {"record": "step", "step_index": 2},
        {"record": "step", "step_index": 3, "observation": {"robot_state": {"gripper_positions": {"secondary": 0.5}}}},
        {"record": "step", "step_index": 4, **state(True)},
        {"record": "step", "step_index": 5, **state(0.18)},
    ]

    assert gripper_openings(rows) == {0: 0.97, 1: 1.0, 5: 0.18}
    assert gripper_openings([{"record": "reset", "steps_charged_at_reset": 2}]) == {}


# --------------------------------------------------------------------------------------- the table of outcomes
def test_the_table_of_outcomes_reads_version_3_where_a_run_was_scored_under_it_and_names_the_version(tmp_path):
    host, public = write_scored_episode(tmp_path, steps=12, held_from=None, checks=[], requests=[], ending="steps_exhausted", declaration=None)
    summary = {"started": True, "valid": True, "plan": {"purpose": "frozen_check", "seed": 4}, "identity": {"framework": {"version": "0.25.0"}}, "llm_calls": 0}
    (host / "summary.json").write_text(json.dumps(summary))
    thing = {"events": {}, "descent": {"largest_free_descent_m": 0.0}}
    v2 = {"evaluation_version": 2, "verdict": "clean", "damage": "not_evaluated", "control_dt_s": DT, "relocated_and_placed_stably": ["bottle_1"], "objects": {"bottle_1": thing}}
    (host / "disturbance.v2.json").write_text(json.dumps(v2))

    before = outcome_row(host, public)["objects"]

    v3 = v2 | {"evaluation_version": 3, "verdict": "effects", "relocated_and_placed_stably": [], "carried_and_not_placed_stably": ["bottle_1"], "in_the_hand_at_the_end": ["bottle_1"]}
    (host / "disturbance.v3.json").write_text(json.dumps(v3))
    after = outcome_row(host, public)["objects"]

    assert (before["evaluation_version"], before["verdict"], before["in_the_hand_at_the_end"]) == (2, "clean", None)
    assert before["relocated_and_placed_stably"] == ["bottle_1"]
    assert (after["evaluation_version"], after["verdict"], after["in_the_hand_at_the_end"]) == (3, "effects", ["bottle_1"])
    assert after["carried_and_not_placed_stably"] == ["bottle_1"] and after["relocated_and_placed_stably"] == []
