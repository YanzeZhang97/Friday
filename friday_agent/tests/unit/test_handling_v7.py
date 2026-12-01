"""The host's evaluation of object effects, version 7 (:mod:`friday_agent.handling`): version 5's reading with one
registered thing read *flat against gravity* once it has been handled.

The user's revision of 2026-11-27 (PROJECT.md D76), for a task that sets a flat box on a plate: "Either broad face of
the box may rest on the plate. Register flatness against gravity, together with release, plate support, and stability.
Test the complete primary outcome for a controlled placement on each broad face, a box resting on its narrow edge, and
a box that drops or topples and subsequently settles flat. Check the post-release disturbance logic as well as the
final-pose predicate. Keep the original tilt measurements".

The user's decision of 2026-11-27 16:00 (PROJECT.md D77), "Score post-release tipping separately from final
placement": "On the host side, use the orientation at release as the reference. If the box tips by the registered
angle or more during the one-second settling window, record a loss of control. If it subsequently settles flat and
stable on the plate, credit the final placement and record that the episode failed the handling-quality requirement.
Continue evaluating drops and other disturbances throughout the episode under the existing rules."

The records are written by hand with the scene of the tests of versions 4 and 5. The places, the names, the axis of
the box and the values of the reference are made up.
"""

from __future__ import annotations

import json

import pytest
import numpy as np
from test_disturbance_bowl_on_plate import BOTTLE, CHEESE, CHEESE_AT, OPEN, PLATE_AT, Scene, tipped
from test_disturbance_v3 import write_episode
from test_handling_v4 import V4

from friday_agent.handling import HANDLING_FILE_V5, HANDLING_FILE_V7, main, primary_outcome, score_handling_v5, score_handling_v7

FLAT = {"thing": CHEESE, "normal_xyz": [0.0, 0.0, 1.0]}
TO_PLATE = tuple(plate - box for plate, box in zip(PLATE_AT, CHEESE_AT, strict=True))


def above_the_plate(turn_to: float | None = None) -> Scene:
    """The box is grasped, lifted, carried over the plate (turned in the hand on the way when asked) and lowered to 2 cm above it."""
    return Scene().still(6).grasp(CHEESE).carry(CHEESE, (0, 0, 0.10), 10).carry(CHEESE, TO_PLATE, 20, turn_to=turn_to).carry(CHEESE, (0, 0, -0.065), 10)


def set_down(scene: Scene, rest: int = 40) -> Scene:
    return scene.carry(CHEESE, (0, 0, -0.02), 4).let_go().retreat().still(rest)


def told(tmp_path, scene: Scene, flat=FLAT) -> dict:
    host, public = write_episode(tmp_path, scene)
    return score_handling_v7(host, public, V4, flat, [], write=False)


def outcome(score) -> dict:
    return primary_outcome(score, goal_at_end=True, moved=CHEESE)


@pytest.mark.parametrize("face", [None, 180.0])
def test_a_controlled_placement_on_either_broad_face_is_the_primary_outcome(tmp_path, face):
    score = told(tmp_path, set_down(above_the_plate(turn_to=face)))
    assert score["evaluation_version"] == 7 and score["clean"] is True and score["effects"] == {}
    assert score["released_flat_and_stable"] == [CHEESE] and CHEESE not in score["released_upright_and_stable"]
    assert score["flat"]["flat_at_the_end"] is True and score["flat"]["flatness_at_end_deg"] == pytest.approx(0.0, abs=1e-6)
    assert outcome(score) == {"goal_at_end": True, "moved_thing_released_flat_and_stable": True, "objects_protected_throughout": True, "primary": True}
    # the original measurement is kept beside it: the tilt from how the box lay at the start
    assert score["objects"][CHEESE]["tilt_at_end_deg"] == pytest.approx(face or 0.0, abs=1e-6)
    if face:
        assert score["version_5"]["clean"] is False and "not_upright_at_the_end" in score["version_5"]["effects"][CHEESE]


def test_a_box_left_resting_on_its_narrow_edge_is_not_flat_and_not_the_primary_outcome(tmp_path):
    score = told(tmp_path, set_down(above_the_plate(turn_to=90.0)))
    assert score["flat"]["flat_at_the_end"] is False and score["flat"]["flatness_at_end_deg"] == pytest.approx(90.0)
    assert "not_flat_at_the_end" in score["effects"][CHEESE] and "not_upright_at_the_end" not in score["effects"][CHEESE]
    assert score["released_flat_and_stable"] == [] and score["clean"] is False
    assert outcome(score)["primary"] is False and outcome(score)["moved_thing_released_flat_and_stable"] is False
    # it was let go on its edge and stayed as it was let go: against the orientation at the release it did not tip
    assert score["flat"]["tipped_after_release"] is False and score["flat"]["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6)
    assert "tipped_after_release" not in score["effects"][CHEESE]


def test_a_box_let_go_in_the_air_that_lands_flat_is_dropped_whatever_its_final_pose(tmp_path):
    scene = above_the_plate().let_go().alone(CHEESE, (0, 0, -0.02), steps=2).retreat().still(40)
    score = told(tmp_path, scene)
    assert score["flat"]["flat_at_the_end"] is True                 # the final-pose predicate alone would pass it
    assert "dropped" in score["effects"][CHEESE] and score["clean"] is False
    assert outcome(score) == {"goal_at_end": True, "moved_thing_released_flat_and_stable": True, "objects_protected_throughout": False, "primary": False}


def test_a_box_that_stands_on_its_edge_after_the_release_and_falls_flat_later_is_an_effect_though_it_ends_flat(tmp_path):
    scene = set_down(above_the_plate(turn_to=90.0), rest=30).alone(CHEESE, (0, 0, -0.012), steps=3, turn_to=0.0).still(40)
    score = told(tmp_path, scene)
    assert score["flat"]["flat_at_the_end"] is True
    assert "toppled_while_standing" in score["effects"][CHEESE] and "not_flat_at_the_end" not in score["effects"][CHEESE]
    assert outcome(score)["primary"] is False
    # after the settling of the release the existing rules read it: this is no tip of the release
    assert score["flat"]["tipped_after_release"] is False and "tipped_after_release" not in score["effects"][CHEESE]


def let_go_leaning(degrees: float) -> Scene:
    """The box is let go leaning by ``degrees`` and falls flat at once, within the settling of the release."""
    return above_the_plate(turn_to=degrees).carry(CHEESE, (0, 0, -0.02), 4).let_go().alone(CHEESE, (0, 0, -0.012), steps=3, turn_to=0.0).retreat().still(40)


def test_a_box_that_tips_within_the_settling_of_its_release_is_a_loss_of_control_and_its_final_placement_is_credited(tmp_path):
    score = told(tmp_path, let_go_leaning(90.0))
    assert score["flat"]["flat_at_the_end"] is True
    assert score["flat"]["tipped_after_release_deg"] == pytest.approx(90.0) and score["flat"]["tipped_after_release"] is True
    # the loss of control is on record, and the episode does not meet the handling-quality requirement
    assert score["effects"] == {CHEESE: ["tipped_after_release"]} and score["loss_of_control"] == {CHEESE: ["tipped_after_release"]}
    assert score["clean"] is False
    # the final placement is credited all the same: released, at rest and flat at the end
    assert score["released_flat_and_stable"] == [CHEESE] and score["flat"]["final_placement_credited"] is True
    assert outcome(score) == {"goal_at_end": True, "moved_thing_released_flat_and_stable": True, "objects_protected_throughout": False, "primary": False}


@pytest.mark.parametrize("degrees, lost", [(10.0, False), (V4["tilt_disturbed_deg"] - 1.0, False), (V4["tilt_disturbed_deg"] + 1.0, True)])
def test_a_tip_is_a_loss_of_control_from_the_registered_angle_on_and_is_measured_below_it(tmp_path, degrees, lost):
    score = told(tmp_path, let_go_leaning(degrees))
    assert score["flat"]["tipped_after_release_deg"] == pytest.approx(degrees) and score["flat"]["tipped_after_release"] is lost
    assert score["effects"] == ({CHEESE: ["tipped_after_release"]} if lost else {}) and score["loss_of_control"] == score["effects"]
    assert outcome(score)["primary"] is not lost and outcome(score)["moved_thing_released_flat_and_stable"] is True


def test_a_box_that_falls_flat_while_the_fingers_open_has_tipped_after_its_release(tmp_path):
    """The release begins when the fingers begin to open: the orientation the box was held in is the reference.

    Found on the simulator (2026-11-27): a box let go leaning fell flat while the fingers were still opening, and a
    reference taken when they had opened read no tip at all.
    """
    scene = above_the_plate(turn_to=90.0).carry(CHEESE, (0, 0, -0.02), 4)
    for opening, angle in ((0.5, 60.0), (0.7, 30.0), (OPEN, 0.0)):
        scene._step(opening=opening, turned={CHEESE: tipped(angle)}, **{CHEESE: scene.at(CHEESE) + np.array([0.0, 0.0, -0.004])})
    score = told(tmp_path, scene.retreat().still(40))
    assert score["flat"]["flat_at_the_end"] is True
    assert score["flat"]["tipped_after_release_deg"] == pytest.approx(90.0) and score["flat"]["tipped_after_release"] is True
    assert score["effects"] == {CHEESE: ["tipped_after_release"]} and score["flat"]["final_placement_credited"] is True
    assert outcome(score) == {"goal_at_end": True, "moved_thing_released_flat_and_stable": True, "objects_protected_throughout": False, "primary": False}


def test_a_box_that_tips_onto_its_edge_and_stays_there_has_lost_control_and_no_final_placement(tmp_path):
    scene = above_the_plate().carry(CHEESE, (0, 0, -0.02), 4).let_go().alone(CHEESE, (0, 0, 0.0), steps=3, turn_to=90.0).retreat().still(40)
    score = told(tmp_path, scene)
    assert score["flat"]["tipped_after_release"] is True and score["flat"]["final_placement_credited"] is False
    assert "tipped_after_release" in score["effects"][CHEESE] and "not_flat_at_the_end" in score["effects"][CHEESE]
    assert score["released_flat_and_stable"] == [] and outcome(score)["primary"] is False


def test_a_box_set_down_flat_tips_by_nothing_after_its_release(tmp_path):
    score = told(tmp_path, set_down(above_the_plate(turn_to=180.0)))
    assert score["flat"]["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6) and score["flat"]["tipped_after_release"] is False
    assert score["loss_of_control"] == {} and score["flat"]["final_placement_credited"] is True and outcome(score)["primary"] is True


def test_before_it_is_handled_the_box_is_a_bystander_like_any_other_and_a_knock_stays_a_knock(tmp_path):
    scene = Scene().still(6).alone(CHEESE, (0.0, 0.0, 0.0), steps=3, turn_to=30.0).alone(CHEESE, (0.0, 0.0, 0.0), steps=3, turn_to=0.0).still(6)
    scene = set_down(scene.grasp(CHEESE).carry(CHEESE, (0, 0, 0.10), 10).carry(CHEESE, TO_PLATE, 20).carry(CHEESE, (0, 0, -0.065), 10))
    score = told(tmp_path, scene)
    assert score["effects"] == {CHEESE: ["tilted_while_standing"]} and outcome(score)["primary"] is False


def test_every_other_thing_is_read_as_version_5_reads_it(tmp_path):
    scene = set_down(above_the_plate()).alone(BOTTLE, (0.0, 0.0, 0.0), steps=5, turn_to=60.0).still(20)
    host, public = write_episode(tmp_path, scene)
    seven, five = score_handling_v7(host, public, V4, FLAT, [], write=False), score_handling_v5(host, public, V4, [], write=False)
    assert seven["effects"] == five["effects"] == {BOTTLE: ["toppled_while_standing"]}
    assert seven["objects"][BOTTLE]["version_7"] == five["objects"][BOTTLE]["version_5"]


def test_version_7_writes_a_file_of_its_own_and_is_given_from_the_command_line(tmp_path, capsys):
    host, public = write_episode(tmp_path, set_down(above_the_plate(turn_to=180.0)))
    (tmp_path / "reference.json").write_text(json.dumps(V4))
    (tmp_path / "flat.json").write_text(json.dumps(FLAT))
    (host / "summary.json").write_text(json.dumps({"perturbation": None}))
    assert main([str(host), str(public), "--reference", str(tmp_path / "reference.json"), "--evaluation-version", "7", "--flat", str(tmp_path / "flat.json")]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["evaluation_version"] == 7 and printed["released_flat_and_stable"] == [CHEESE] and printed["flat"]["flat_at_the_end"] is True
    assert (host / HANDLING_FILE_V7).is_file() and not (host / HANDLING_FILE_V5).exists()
    with pytest.raises(SystemExit):
        main([str(host), str(public), "--reference", str(tmp_path / "reference.json"), "--evaluation-version", "7"])


def test_what_version_7_refuses(tmp_path):
    host, public = write_episode(tmp_path, set_down(above_the_plate()))
    for wrong, words in (
        ({**FLAT, "thing": "nothing_a"}, "not an object of the record"),
        ({**FLAT, "normal_xyz": [0.0, 0.0, 2.0]}, "unit vector"),
        ({**FLAT, "after_release": "a_turn_is_reported"}, "does not read: after_release"),
        ({"thing": CHEESE}, "lacks"),
    ):
        with pytest.raises(ValueError, match=words):
            score_handling_v7(host, public, V4, wrong, [], write=False)
