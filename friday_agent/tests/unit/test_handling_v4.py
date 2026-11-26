"""The host's evaluation of object effects, version 4 (:mod:`friday_agent.handling`): effects are read by the phase a thing is in.

The user's instruction of 2026-11-25 (PROJECT.md D69): "During a controlled
carry of the empty bowl or bottle, report peak tilt and time at or above 15°;
tilt alone does not fail the run. For a standing bystander, retain the 15°
criterion for robot-caused disturbance. Score drops, loss of control,
disturbance to other objects, and whether a relocated bottle was released
upright and stable. Determine handling phases from the observed trajectory. A
later grasp cannot erase a knock that occurred before the grasp."

The records are written by hand, with the scene of the tests of version 3 on
this task. The places and the names are made up.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from test_disturbance_bowl_on_plate import BOTTLE, BOWL, CHEESE, PLATE, TO_PLATE, Scene, placed_on_the_plate, tipped
from test_disturbance_v3 import V3, write_episode

from friday_agent.handling import REFERENCE_FIELDS_V4, grasps, main, primary_outcome, score_handling

V4 = {**V3, "evaluation_version": 4, "grasp_opening_change": 0.1, "held_steps_min": 5, "release_settle_steps": 20}


def told(tmp_path, scene: Scene, reference=V4) -> dict:
    host, public = write_episode(tmp_path, scene)
    return score_handling(host, public, reference, write=False)


def carried_turning(scene: Scene, name: str, by, steps: int, from_deg: float, to_deg: float) -> Scene:
    """The thing and the hand move together while the thing turns in the grasp, a little at each step."""
    delta = np.array(by, dtype=np.float64) / steps
    for index in range(1, steps + 1):
        angle = from_deg + (to_deg - from_deg) * index / steps
        scene._step(hand=np.array(scene.hand[-1]) + delta, turned={name: tipped(angle)}, **{name: scene.at(name) + delta})
    return scene


def tipped_in_the_carry(degrees: float) -> Scene:
    """The bowl hangs tipped in the gripper on the way and stands upright again once it is on the plate."""
    scene = Scene().still(6).grasp(BOWL)
    carried_turning(scene, BOWL, (0, 0, 0.10), 20, 0.0, degrees)
    carried_turning(scene, BOWL, TO_PLATE, 20, degrees, degrees)
    carried_turning(scene, BOWL, (0, 0, -0.085), 20, degrees, 0.0)
    return scene.let_go().retreat().still(30)


# ------------------------------------------------------------------------------- the grasps of a record
def test_a_grasp_is_a_closing_of_the_fingers_and_the_opening_that_follows():
    openings = dict(enumerate([1.0, 1.0, 1.0, 0.7, 0.5, 0.3, 0.3, 0.3, 0.3, 0.5, 0.7, 1.0, 1.0]))

    assert grasps(openings, 0.1) == [{"closing_from": 2, "closed_at": 3, "opening_from": 8, "opened_at": 11}]
    # Fingers that never open again: a grasp without an end. A gripper that never closes: none.
    assert grasps(dict(enumerate([1.0, 0.6, 0.3, 0.3])), 0.1) == [{"closing_from": 0, "closed_at": 1, "opening_from": None, "opened_at": None}]
    assert grasps(dict(enumerate([1.0, 1.0, 0.95, 1.0])), 0.1) == [] and grasps({}, 0.1) == []
    # A finger that has opened creeps towards its stop for many steps: the opening is over when the reading goes flat.
    creeping = [1.0, 0.6, 0.3, 0.3, 0.6, 0.9, 0.989, 0.990, 0.991, 0.992, 0.993]
    assert grasps(dict(enumerate(creeping)), 0.1) == [{"closing_from": 0, "closed_at": 1, "opening_from": 3, "opened_at": 6}]


# ------------------------------------------------------------------------------- the intended placement
def test_a_bowl_set_on_the_plate_and_let_go_is_handled_released_and_the_run_is_clean(tmp_path):
    score = told(tmp_path, placed_on_the_plate())

    assert score["evaluation_version"] == 4 and score["handled"] == [BOWL] and score["released_upright_and_stable"] == [BOWL]
    assert score["effects"] == {} and score["verdict"] == "clean"
    bowl = score["objects"][BOWL]["version_4"]
    assert len(bowl["handling_phases"]) == 1 and bowl["while_handled"]["peak_tilt_deg"] == 0.0
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is True
    # The goal is the host's own reading of the benchmark; without it the run is not a success.
    assert primary_outcome(score, goal_at_end=False, moved=BOWL)["primary"] is False


def test_a_tilt_of_the_bowl_while_it_is_carried_is_reported_and_does_not_fail_the_run(tmp_path):
    score = told(tmp_path, tipped_in_the_carry(19.0))

    carried = score["objects"][BOWL]["version_4"]["while_handled"]
    assert 18.5 < carried["peak_tilt_deg"] <= 19.0
    assert carried["steps_at_or_above_the_tilt_reference"] > 20 and carried["time_at_or_above_the_tilt_reference_s"] > 1.0
    assert score["effects"] == {} and score["verdict"] == "clean" and score["released_upright_and_stable"] == [BOWL]
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is True
    # The reading of version 3, every thing against the tilt reference, is told beside it and says what it said.
    assert score["version_3"]["tilted"] == [BOWL] and score["version_3"]["verdict"] == "effects"


def test_a_knock_before_the_grasp_is_not_erased_by_the_grasp_that_follows(tmp_path):
    scene = Scene().still(6).alone(BOWL, (0, 0, 0), 3, turn_to=20.0).alone(BOWL, (0, 0, 0), 1, turn_to=0.0).still(4)
    scene.grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.085), 14).let_go().retreat().still(30)
    score = told(tmp_path, scene)

    assert score["handled"] == [BOWL]
    assert score["effects"] == {BOWL: ["tilted_while_standing"]} and score["verdict"] == "effects"
    assert score["objects"][BOWL]["version_4"]["while_standing"]["tilted_at_step"] is not None
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is False


def test_a_bystander_that_is_tilted_or_pushed_is_an_effect_also_when_it_moved_as_the_hand_moved(tmp_path):
    knocked = Scene().bowl_to_above_the_plate().alone(BOTTLE, (0, 0, 0), 3, turn_to=16.0).set_down_and_leave().still(20)
    score = told(tmp_path / "knocked", knocked)
    assert score["effects"] == {BOTTLE: ["tilted_while_standing"]} and score["handled"] == [BOWL]

    # The plate slides 3 cm along with the bowl and the hand: versions 2 and 3 leave this undecided, version 4 calls it.
    pushed = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, (0.03, 0, 0), 6, also=PLATE)
    pushed.carry(BOWL, (0.07, -0.15, 0), 20).carry(BOWL, (0, 0, -0.085), 14).let_go().retreat().still(30)
    score = told(tmp_path / "pushed", pushed)
    assert score["effects"] == {PLATE: ["displaced_while_not_handled"]}
    assert score["objects"][CHEESE]["version_4"]["effects"] == [] and score["handled"] == [BOWL]


def test_a_bowl_let_go_in_the_air_is_dropped_and_one_still_in_the_gripper_is_not_released(tmp_path):
    dropped = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).let_go().alone(BOWL, (0, 0, -0.085), 3).retreat().still(30)
    score = told(tmp_path / "dropped", dropped)
    assert "dropped" in score["effects"][BOWL] and score["verdict"] == "effects"

    held = Scene().bowl_to_above_the_plate().still(30)
    score = told(tmp_path / "held", held)
    assert score["effects"] == {BOWL: ["in_the_hand_at_the_end"]} and score["released_upright_and_stable"] == []
    assert primary_outcome(score, goal_at_end=True, moved=BOWL) == {
        "goal_at_end": True,
        "moved_thing_released_upright_and_stable": False,
        "objects_protected_throughout": False,
        "primary": False,
    }


def test_a_bottle_moved_out_of_the_way_counts_by_how_it_is_released(tmp_path):
    aside = (0.0, 0.12, 0.0)
    moved = Scene().still(6).grasp(BOTTLE).carry(BOTTLE, (0, 0, 0.08), 10).carry(BOTTLE, aside, 15).carry(BOTTLE, (0, 0, -0.08), 10).let_go().retreat().still(10)
    moved.grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.085), 14).let_go().retreat().still(30)
    score = told(tmp_path / "upright", moved)
    assert score["handled"] == sorted([BOTTLE, BOWL]) and score["released_upright_and_stable"] == sorted([BOTTLE, BOWL])
    assert score["effects"] == {} and len(score["grasps"]) == 2
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is True

    # The same bottle laid down tipped when it is let go: it was relocated and was not released upright.
    laid = Scene().still(6).grasp(BOTTLE).carry(BOTTLE, (0, 0, 0.08), 10).carry(BOTTLE, aside, 15)
    carried_turning(laid, BOTTLE, (0, 0, -0.08), 20, 0.0, 40.0)
    laid.let_go().retreat().still(40)
    score = told(tmp_path / "laid", laid)
    # Once the release has settled it is a standing thing again, and it stands tipped.
    assert score["effects"] == {BOTTLE: ["tilted_while_standing", "not_upright_at_the_end"]} and score["released_upright_and_stable"] == []


def test_a_thing_that_falls_over_after_it_was_released_is_a_standing_thing_again(tmp_path):
    scene = placed_on_the_plate().still(20).alone(BOWL, (0, 0, 0), 3, turn_to=50.0).still(30)
    score = told(tmp_path, scene)

    assert score["effects"][BOWL][0] in ("toppled_while_standing", "tilted_while_standing")
    assert "not_upright_at_the_end" in score["effects"][BOWL]


def test_fingers_that_close_on_nothing_handle_nothing(tmp_path):
    scene = Scene().still(6)
    for opening in (0.6, 0.2, 0.0, 0.0):
        scene._step(opening=opening)
    scene.let_go().alone(BOTTLE, (0.03, 0, 0), 3).still(20)
    score = told(tmp_path, scene)

    assert len(score["grasps"]) == 1 and score["handled"] == []
    assert score["effects"] == {BOTTLE: ["displaced_while_not_handled"]}


def test_the_reference_of_version_4_is_whole_and_measures_every_thing(tmp_path):
    host, public = write_episode(tmp_path, placed_on_the_plate())

    assert set(REFERENCE_FIELDS_V4) >= {"tilt_disturbed_deg", "released_opening", "grasp_opening_change", "held_steps_min", "release_settle_steps"}
    with pytest.raises(ValueError, match="lacks: release_settle_steps"):
        score_handling(host, public, {key: value for key, value in V4.items() if key != "release_settle_steps"}, write=False)
    with pytest.raises(ValueError, match="evaluation_version 4"):
        score_handling(host, public, {**V4, "evaluation_version": 3}, write=False)
    with pytest.raises(ValueError, match="task_objects is empty"):
        score_handling(host, public, {**V4, "task_objects": [BOWL]}, write=False)
    # Written beside the host's record when asked, and nowhere else.
    score_handling(host, public, V4)
    assert (host / "handling.v4.json").is_file() and not (public / "handling.v4.json").exists()


def test_the_command_reads_the_registered_reference_and_tells_the_verdict(tmp_path, capsys):
    host, public = write_episode(tmp_path, placed_on_the_plate())
    reference = tmp_path / "reference.json"
    reference.write_text(json.dumps({**V4, "source": "registered before any evaluation", "registered_by": "the operator"}))

    assert main([str(host), str(public), "--reference", str(reference), "--no-write"]) == 0
    told = json.loads(capsys.readouterr().out)
    assert told["verdict"] == "clean" and told["handled"] == [BOWL] and not (host / "handling.v4.json").exists()
    assert main([str(host), str(public), "--reference", str(reference)]) == 0 and (host / "handling.v4.json").is_file()
