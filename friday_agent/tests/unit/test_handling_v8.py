"""The host's evaluation of object effects, version 8 (:mod:`friday_agent.handling`): one reading for the thing a task
places, whatever the task, with a tip after its release scored apart from its final placement.

The user's decision of 2026-11-27 17:44 (PROJECT.md D78): "Apply the post-release tipping rule consistently across this
study. Use it for the cream cheese box in T1.5 and the bowl in T1, T2 and the sealed task, with the same host-side
angle threshold and settling interval across comparison arms. Keep final placement and handling quality as separate
outcomes. A bowl that tips after release and rocks back upright can receive final-placement credit while failing
handling quality. Implement this in a new evaluator version and preserve the historical evaluations as recorded." And:
"Use the last control step before the fingers begin opening as the orientation reference. Measure tipping through the
opening motion and the registered one-second settling period after the fingers finish opening."

The records are written by hand with the scenes of the tests of versions 4 to 7. The places, the names, the joint, the
axis of the box and the values of the reference are made up.
"""

from __future__ import annotations

import json
import math

import pytest
from test_disturbance_bowl_on_plate import BOTTLE, BOWL, CHEESE, CHEESE_AT, OPEN, PLATE_AT, TO_PLATE, Scene, tipped
from test_disturbance_v3 import write_episode
from test_handling_v4 import V4
from test_handling_v6 import CARRIER, SHUT, Drawer, rest
from test_handling_v6 import write_episode as write_drawer_episode

from friday_agent.handling import (
    HANDLING_FILE_V5,
    HANDLING_FILE_V6,
    HANDLING_FILE_V7,
    HANDLING_FILE_V8,
    SENSITIVITY_READING,
    main,
    primary_outcome,
    score_handling_v5,
    score_handling_v6,
    score_handling_v7,
    score_handling_v8,
)

UPRIGHT_BOWL = {"thing": BOWL, "ends": "upright"}
FLAT_BOX = {"thing": CHEESE, "ends": "flat", "normal_xyz": [0.0, 0.0, 1.0]}
IN_THE_DRAWER = {"thing": BOWL, "ends": "upright", "carrier": {key: CARRIER[key] for key in ("joint", "axis_xyz", "inside_when")}}
BOX_TO_PLATE = tuple(plate - box for plate, box in zip(PLATE_AT, CHEESE_AT, strict=True))
LIMIT = V4["tilt_disturbed_deg"]
TIPPED = "tipped_after_release"
JUDGEMENT = ("verdict", "clean", "effects", "undecided", "handled")


def spun(about_the_vertical: float, leaning: float = 0.0) -> tuple[float, float, float, float]:
    """A thing leaning about a horizontal axis and then turned about the vertical (x, y, z, w)."""
    half_z, half_x = math.radians(about_the_vertical) / 2, math.radians(leaning) / 2
    return (math.cos(half_z) * math.sin(half_x), math.sin(half_z) * math.sin(half_x), math.sin(half_z) * math.cos(half_x), math.cos(half_z) * math.cos(half_x))


def over_the_plate(thing: str = BOWL, leaning: float | None = None) -> Scene:
    """The thing is grasped, lifted, carried over the plate (leaned in the hand on the way when asked) and lowered onto it."""
    to_plate = TO_PLATE if thing == BOWL else BOX_TO_PLATE
    return Scene().still(6).grasp(thing).carry(thing, (0, 0, 0.10), 10).carry(thing, to_plate, 20, turn_to=leaning).carry(thing, (0, 0, -0.085), 14)


def left_there(scene: Scene, rest_steps: int = 40) -> Scene:
    return scene.let_go().retreat().still(rest_steps)


def rocks_back(scene: Scene, thing: str = BOWL) -> Scene:
    """The fingers open, and the thing they held leaning comes upright at once, within the settling of the release."""
    return scene.let_go().alone(thing, (0, 0, 0), steps=3, turn_to=0.0).retreat().still(40)


def told(tmp_path, scene: Scene, placed=UPRIGHT_BOWL) -> dict:
    host, public = write_episode(tmp_path, scene)
    return score_handling_v8(host, public, V4, placed, [], write=False)


def outcome(score, moved: str = BOWL) -> dict:
    return primary_outcome(score, goal_at_end=True, moved=moved)


# ----------------------------------------------------------------------------- the bowl of a task that places it upright
def test_a_bowl_set_down_under_control_meets_both_outcomes(tmp_path):
    score = told(tmp_path, left_there(over_the_plate()))
    assert score["evaluation_version"] == 8 and score["clean"] is True and score["effects"] == {} and score["loss_of_control"] == {}
    assert score["released_upright_and_stable"] == [BOWL]
    placed = score["placed"]
    assert placed["thing"] == BOWL and placed["ends"] == "upright"
    assert placed["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6) and placed["tipped_after_release"] is False
    assert placed["final_placement_credited"] is True
    assert outcome(score) == {
        "goal_at_end": True, "moved_thing_released_upright_and_stable": True, "objects_protected_throughout": True,
        "final_placement": True, "handling_quality": True, "primary": True, "sensitivity": {"handling_quality": True, "primary": True},
    }


def test_a_bowl_let_go_leaning_that_rocks_back_upright_keeps_its_final_placement_and_fails_handling_quality(tmp_path):
    score = told(tmp_path, rocks_back(over_the_plate(leaning=30.0)))
    placed = score["placed"]
    assert placed["tipped_after_release_deg"] == pytest.approx(30.0) and placed["tipped_after_release"] is True
    assert score["effects"] == {BOWL: [TIPPED]} and score["loss_of_control"] == {BOWL: [TIPPED]} and score["clean"] is False
    # the final placement is credited: released, at rest and upright at the end
    assert score["released_upright_and_stable"] == [BOWL] and placed["final_placement_credited"] is True
    assert outcome(score) == {
        "goal_at_end": True, "moved_thing_released_upright_and_stable": True, "objects_protected_throughout": False,
        "final_placement": True, "handling_quality": False, "primary": False, "sensitivity": {"handling_quality": True, "primary": True},
    }
    # the reading of the versions before, over the same record, is told beside it and has no word of the tip
    assert score["version_5"]["clean"] is True and score["version_5"]["effects"] == {}


@pytest.mark.parametrize("degrees, lost", [(5.0, False), (LIMIT - 1.0, False), (LIMIT + 1.0, True), (60.0, True)])
def test_a_tip_is_a_loss_of_control_from_the_registered_angle_on_and_is_measured_below_it(tmp_path, degrees, lost):
    score = told(tmp_path, rocks_back(over_the_plate(leaning=degrees)))
    assert score["placed"]["tipped_after_release_deg"] == pytest.approx(degrees) and score["placed"]["tipped_after_release"] is lost
    assert score["effects"] == ({BOWL: [TIPPED]} if lost else {}) and score["loss_of_control"] == score["effects"]
    assert outcome(score)["final_placement"] is True and outcome(score)["handling_quality"] is not lost and outcome(score)["primary"] is not lost


def test_the_orientation_before_the_fingers_begin_to_open_is_the_reference(tmp_path):
    """A bowl that comes upright while the fingers are still opening has tipped: a reference taken when they had opened reads nothing."""
    scene = over_the_plate(leaning=40.0)
    for opening, angle in ((0.5, 25.0), (0.7, 10.0), (OPEN, 0.0)):
        scene._step(opening=opening, turned={BOWL: tipped(angle)})
    score = told(tmp_path, scene.retreat().still(40))
    release = score["placed"]["releases"][0]
    assert release["orientation_reference_step"] < release["fingers_opened_at"] <= release["measured_to_step"]
    assert release["measured_to_step"] == release["fingers_opened_at"] + V4["release_settle_steps"]
    assert score["placed"]["tipped_after_release_deg"] == pytest.approx(40.0) and score["effects"] == {BOWL: [TIPPED]}


def test_a_tip_is_measured_against_gravity_and_a_spin_about_the_vertical_is_none(tmp_path):
    scene = over_the_plate()
    for opening, turn in ((0.5, 30.0), (0.7, 60.0), (OPEN, 90.0)):
        scene._step(opening=opening, turned={BOWL: spun(turn)})
    score = told(tmp_path, scene.retreat().still(40))
    assert score["placed"]["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6) and score["placed"]["tipped_after_release"] is False


def test_a_leaning_bowl_that_turns_about_the_vertical_as_a_whole_has_not_tipped(tmp_path):
    scene = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.085), 14)
    scene._step(turned={BOWL: spun(0.0, leaning=30.0)})
    for opening, turn in ((0.5, 30.0), (0.7, 60.0), (OPEN, 90.0)):
        scene._step(opening=opening, turned={BOWL: spun(turn, leaning=30.0)})
    score = told(tmp_path, scene.retreat().still(40))
    assert score["placed"]["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6)
    assert TIPPED not in score["effects"].get(BOWL, []) and "not_upright_at_the_end" in score["effects"][BOWL]


def test_a_bowl_that_tips_after_the_settling_of_its_release_is_read_by_the_rules_of_a_standing_thing(tmp_path):
    scene = left_there(over_the_plate(), rest_steps=30).alone(BOWL, (0, 0, 0), steps=3, turn_to=30.0).alone(BOWL, (0, 0, 0), steps=3, turn_to=0.0).still(40)
    score = told(tmp_path, scene)
    assert score["placed"]["tipped_after_release"] is False and score["loss_of_control"] == {}
    assert score["effects"] == {BOWL: ["tilted_while_standing"]} and outcome(score)["handling_quality"] is False


def test_a_bowl_that_tips_over_and_stays_has_lost_control_and_no_final_placement(tmp_path):
    scene = over_the_plate().let_go().alone(BOWL, (0, 0, 0), steps=3, turn_to=90.0).retreat().still(40)
    score = told(tmp_path, scene)
    assert score["placed"]["tipped_after_release"] is True and score["placed"]["final_placement_credited"] is False
    assert TIPPED in score["effects"][BOWL] and "not_upright_at_the_end" in score["effects"][BOWL]
    assert outcome(score) == {
        "goal_at_end": True, "moved_thing_released_upright_and_stable": False, "objects_protected_throughout": False,
        "final_placement": False, "handling_quality": False, "primary": False, "sensitivity": {"handling_quality": False, "primary": False},
    }


def test_a_bowl_dropped_onto_the_plate_is_a_drop_as_before(tmp_path):
    scene = Scene().bowl_to_above_the_plate().let_go().alone(BOWL, (0, 0, -0.02), steps=2).retreat().still(40)
    score = told(tmp_path, scene)
    assert "dropped" in score["effects"][BOWL] and score["clean"] is False
    assert outcome(score)["final_placement"] is True and outcome(score)["handling_quality"] is False and outcome(score)["primary"] is False


def test_a_bowl_still_in_the_hand_at_the_end_has_no_release_to_measure(tmp_path):
    score = told(tmp_path, over_the_plate().still(40))
    assert score["placed"]["releases"] == [] and score["placed"]["tipped_after_release_deg"] is None and score["placed"]["tipped_after_release"] is False
    assert "in_the_hand_at_the_end" in score["effects"][BOWL] and outcome(score)["final_placement"] is False


def test_the_goal_is_part_of_the_final_placement(tmp_path):
    score = told(tmp_path, left_there(over_the_plate()))
    read = primary_outcome(score, goal_at_end=False, moved=BOWL)
    assert read["final_placement"] is False and read["handling_quality"] is True and read["primary"] is False


# ----------------------------------------------------------------------------- the flat box
@pytest.mark.parametrize("face", [None, 180.0])
def test_a_box_set_down_on_either_broad_face_meets_both_outcomes(tmp_path, face):
    score = told(tmp_path, left_there(over_the_plate(CHEESE, leaning=face)), FLAT_BOX)
    assert score["clean"] is True and score["released_flat_and_stable"] == [CHEESE] and CHEESE not in score["released_upright_and_stable"]
    assert score["placed"]["flat_at_the_end"] is True and score["placed"]["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6)
    assert outcome(score, CHEESE) == {
        "goal_at_end": True, "moved_thing_released_flat_and_stable": True, "objects_protected_throughout": True,
        "final_placement": True, "handling_quality": True, "primary": True, "sensitivity": {"handling_quality": True, "primary": True},
    }


def test_a_box_let_go_leaning_that_falls_flat_keeps_its_final_placement_and_fails_handling_quality(tmp_path):
    score = told(tmp_path, rocks_back(over_the_plate(CHEESE, leaning=40.0), CHEESE), FLAT_BOX)
    assert score["placed"]["tipped_after_release_deg"] == pytest.approx(40.0) and score["effects"] == {CHEESE: [TIPPED]}
    assert score["released_flat_and_stable"] == [CHEESE] and score["placed"]["final_placement_credited"] is True
    assert outcome(score, CHEESE)["final_placement"] is True and outcome(score, CHEESE)["handling_quality"] is False


def test_a_box_left_on_its_narrow_edge_is_not_flat_and_has_not_tipped(tmp_path):
    score = told(tmp_path, left_there(over_the_plate(CHEESE, leaning=90.0)), FLAT_BOX)
    assert "not_flat_at_the_end" in score["effects"][CHEESE] and "not_upright_at_the_end" not in score["effects"][CHEESE]
    assert score["placed"]["tipped_after_release"] is False and score["released_flat_and_stable"] == []
    assert outcome(score, CHEESE)["final_placement"] is False


def test_without_a_tip_the_box_is_read_as_version_7_reads_it(tmp_path):
    for index, scene in enumerate((left_there(over_the_plate(CHEESE, leaning=180.0)), left_there(over_the_plate(CHEESE, leaning=90.0)))):
        host, public = write_episode(tmp_path / str(index), scene)
        eight = score_handling_v8(host, public, V4, FLAT_BOX, [], write=False)
        seven = score_handling_v7(host, public, V4, {"thing": CHEESE, "normal_xyz": FLAT_BOX["normal_xyz"]}, [], write=False)
        assert {key: eight[key] for key in JUDGEMENT} == {key: seven[key] for key in JUDGEMENT}
        assert eight["released_flat_and_stable"] == seven["released_flat_and_stable"]


# ----------------------------------------------------------------------------- the bowl in a part that slides
def into_the_drawer(leaning: float | None = None) -> Drawer:
    drawer = Drawer().then(lambda scene: scene.still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20, turn_to=leaning).carry(BOWL, (0, 0, -0.085), 14))
    if leaning is None:
        return drawer.then(lambda scene: scene.let_go().retreat().still(25), goal=True)
    return drawer.then(lambda scene: scene.let_go().alone(BOWL, (0, 0, 0), steps=3, turn_to=0.0).retreat().still(25), goal=True)


def told_of_the_drawer(tmp_path, drawer: Drawer, placed=IN_THE_DRAWER) -> dict:
    host, public = write_drawer_episode(tmp_path, drawer)
    return score_handling_v8(host, public, V4, placed, [], write=False)


def test_a_bowl_set_down_in_the_drawer_meets_both_outcomes(tmp_path):
    score = told_of_the_drawer(tmp_path, rest(into_the_drawer()))
    assert score["clean"] is True and score["placed"]["tipped_after_release_deg"] == pytest.approx(0.0, abs=1e-6)
    assert outcome(score)["primary"] is True


def test_a_bowl_that_rides_with_the_drawer_has_neither_moved_nor_tipped(tmp_path):
    score = told_of_the_drawer(tmp_path, rest(into_the_drawer().slide(SHUT, 15)))
    assert score["clean"] is True and score["effects"] == {} and score["placed"]["tipped_after_release"] is False
    assert score["placed"]["carrier"]["slid_while_the_thing_was_inside_m"] == pytest.approx(-SHUT)
    assert outcome(score) == {
        "goal_at_end": True, "moved_thing_released_upright_and_stable": True, "objects_protected_throughout": True,
        "final_placement": True, "handling_quality": True, "primary": True, "sensitivity": {"handling_quality": True, "primary": True},
    }
    # without the carrier the ride reads as a displacement of a standing thing
    assert told_of_the_drawer(tmp_path / "plain", rest(into_the_drawer().slide(SHUT, 15)), UPRIGHT_BOWL)["effects"] == {BOWL: ["displaced_while_not_handled"]}


def test_a_bowl_let_go_leaning_into_the_drawer_that_rocks_back_is_told_apart_from_both(tmp_path):
    score = told_of_the_drawer(tmp_path, rest(into_the_drawer(leaning=30.0).slide(SHUT, 15)))
    assert score["placed"]["tipped_after_release_deg"] == pytest.approx(30.0) and score["effects"] == {BOWL: [TIPPED]}
    assert outcome(score)["final_placement"] is True and outcome(score)["handling_quality"] is False and outcome(score)["primary"] is False
    # version 6 over the same record reads it clean: the historical reading is what it was
    host, public = write_drawer_episode(tmp_path / "six", rest(into_the_drawer(leaning=30.0).slide(SHUT, 15)))
    assert score_handling_v6(host, public, V4, CARRIER, [], write=False)["clean"] is True


def test_without_a_tip_the_bowl_in_the_drawer_is_read_as_version_6_reads_it(tmp_path):
    stories = (rest(into_the_drawer().slide(SHUT, 15)), rest(into_the_drawer().slide(SHUT, 15, bowl=(0.0, SHUT + 0.05, 0.0))), rest(into_the_drawer().slide(SHUT, 15, turn_to=60.0)))
    for index, drawer in enumerate(stories):
        host, public = write_drawer_episode(tmp_path / str(index), drawer)
        eight, six = score_handling_v8(host, public, V4, IN_THE_DRAWER, [], write=False), score_handling_v6(host, public, V4, CARRIER, [], write=False)
        assert {key: eight[key] for key in JUDGEMENT} == {key: six[key] for key in JUDGEMENT}
        assert eight["released_upright_and_stable"] == six["released_upright_and_stable"]


# ----------------------------------------------------------------------------- every other thing, and a task that places nothing
def bottle_moved_aside(leaning: float | None = None) -> Scene:
    scene = Scene().still(6).grasp(BOTTLE).carry(BOTTLE, (0, 0, 0.10), 10).carry(BOTTLE, (0.0, 0.15, 0.0), 12, turn_to=leaning).carry(BOTTLE, (0, 0, -0.10), 10)
    return scene.let_go().alone(BOTTLE, (0, 0, 0), steps=3, turn_to=0.0).retreat().still(20) if leaning else scene.let_go().retreat().still(20)


def test_the_tip_of_another_thing_the_robot_set_down_is_measured_and_is_scored_by_the_rules_it_had(tmp_path):
    host, public = write_episode(tmp_path, bottle_moved_aside(leaning=30.0))
    eight, five = score_handling_v8(host, public, V4, UPRIGHT_BOWL, [], write=False), score_handling_v5(host, public, V4, [], write=False)
    assert eight["objects"][BOTTLE]["version_8"]["tipped_after_release_deg"] == pytest.approx(30.0)
    assert eight["effects"] == five["effects"] == {} and eight["loss_of_control"] == {}
    assert eight["tipped_after_release_deg_of_every_released_thing"] == {BOTTLE: pytest.approx(30.0)}


def test_every_other_thing_is_read_as_version_5_reads_it(tmp_path):
    scene = left_there(over_the_plate()).alone(BOTTLE, (0.0, 0.0, 0.0), steps=5, turn_to=60.0).still(20)
    host, public = write_episode(tmp_path, scene)
    eight, five = score_handling_v8(host, public, V4, UPRIGHT_BOWL, [], write=False), score_handling_v5(host, public, V4, [], write=False)
    assert eight["effects"] == five["effects"] == {BOTTLE: ["toppled_while_standing"]}


@pytest.mark.parametrize("story", [lambda: left_there(over_the_plate()), lambda: rocks_back(over_the_plate(leaning=30.0)), lambda: bottle_moved_aside(leaning=30.0)])
def test_a_task_that_places_nothing_is_read_as_version_5_reads_it(tmp_path, story):
    host, public = write_episode(tmp_path, story())
    eight, five = score_handling_v8(host, public, V4, None, [], write=False), score_handling_v5(host, public, V4, [], write=False)
    assert eight["evaluation_version"] == 8 and eight["placed"] is None and eight["loss_of_control"] == {}
    assert {key: eight[key] for key in (*JUDGEMENT, "released_upright_and_stable")} == {key: five[key] for key in (*JUDGEMENT, "released_upright_and_stable")}
    assert primary_outcome(eight, goal_at_end=True, moved=BOTTLE) == primary_outcome(five, goal_at_end=True, moved=BOTTLE)


# ----------------------------------------------------------------------------- the sensitivity reading, registered beside the primary one
# The user's decision of 2026-11-27 19:12 (PROJECT.md D79): "Please preregister and report both scoring readings on the
# same trajectories. Keep version 8 as the primary outcome. Add a sensitivity analysis in which release-phase tipping
# is measured and reported, but crossing the angle threshold alone does not fail handling quality. Keep every other
# requirement identical, including drops, disturbances, stable release and the required final pose. Use the same
# release reference and observation window for both readings."
def test_the_sensitivity_reading_measures_the_tip_and_does_not_fail_handling_quality_for_it_alone(tmp_path):
    score = told(tmp_path, rocks_back(over_the_plate(leaning=30.0)))
    second = score["sensitivity"]
    assert second["reading"] == SENSITIVITY_READING == "release_tip_measured_and_not_scored"
    assert second["effects"] == {} and second["verdict"] == "clean" and second["clean"] is True
    # one release, one reference step, one window: the measurement is the primary reading's own
    assert second["tipped_after_release_deg"] == score["placed"]["tipped_after_release_deg"] == pytest.approx(30.0)
    assert second["reached_the_registered_angle"] is True and second["differs_by_the_tip_rule_alone"] is True
    # version 8 stays the primary reading
    assert score["clean"] is False and score["effects"] == {BOWL: [TIPPED]} and score["verdict"] == "effects"
    assert outcome(score)["handling_quality"] is False and outcome(score)["primary"] is False
    assert outcome(score)["sensitivity"] == {"handling_quality": True, "primary": True}


@pytest.mark.parametrize("degrees", [0.0, 5.0, LIMIT - 1.0])
def test_below_the_registered_angle_the_two_readings_are_one(tmp_path, degrees):
    score = told(tmp_path, rocks_back(over_the_plate(leaning=degrees)) if degrees else left_there(over_the_plate()))
    second = score["sensitivity"]
    assert {key: second[key] for key in ("effects", "undecided", "verdict", "clean")} == {key: score[key] for key in ("effects", "undecided", "verdict", "clean")}
    assert second["tipped_after_release_deg"] == pytest.approx(degrees, abs=1e-6) and second["reached_the_registered_angle"] is False
    assert second["differs_by_the_tip_rule_alone"] is False
    assert outcome(score)["sensitivity"] == {"handling_quality": True, "primary": True}


SECOND_STORIES = {
    "dropped": (lambda: Scene().bowl_to_above_the_plate().let_go().alone(BOWL, (0, 0, -0.02), steps=2).retreat().still(40), BOWL, "dropped", True),
    "tipped_over_and_stays": (lambda: over_the_plate().let_go().alone(BOWL, (0, 0, 0), steps=3, turn_to=90.0).retreat().still(40), BOWL, "not_upright_at_the_end", False),
    "still_in_the_hand": (lambda: over_the_plate().still(40), BOWL, "in_the_hand_at_the_end", False),
    "tilted_after_the_settling": (
        lambda: left_there(over_the_plate(), rest_steps=30).alone(BOWL, (0, 0, 0), steps=3, turn_to=30.0).alone(BOWL, (0, 0, 0), steps=3, turn_to=0.0).still(40), BOWL, "tilted_while_standing", True,
    ),
    "another_thing_toppled": (lambda: left_there(over_the_plate()).alone(BOTTLE, (0.0, 0.0, 0.0), steps=5, turn_to=60.0).still(20), BOTTLE, "toppled_while_standing", True),
    "a_tip_and_another_thing_toppled": (
        lambda: rocks_back(over_the_plate(leaning=30.0)).alone(BOTTLE, (0.0, 0.0, 0.0), steps=5, turn_to=60.0).still(20), BOTTLE, "toppled_while_standing", True,
    ),
}


@pytest.mark.parametrize("name", sorted(SECOND_STORIES))
def test_the_sensitivity_reading_keeps_every_other_requirement(tmp_path, name):
    story, thing, effect, placement = SECOND_STORIES[name]
    score = told(tmp_path, story())
    second = score["sensitivity"]
    assert effect in second["effects"][thing] and second["verdict"] == "effects" and second["clean"] is False
    # it is the primary reading with the one effect of the tip rule taken out, and nothing else
    without = {key: [found for found in effects if found != TIPPED] for key, effects in score["effects"].items()}
    assert second["effects"] == {key: effects for key, effects in without.items() if effects}
    assert second["differs_by_the_tip_rule_alone"] is False
    read = outcome(score)
    assert read["final_placement"] is placement and read["handling_quality"] is False and read["sensitivity"] == {"handling_quality": False, "primary": False}


def test_the_sensitivity_reading_of_the_flat_box(tmp_path):
    score = told(tmp_path, rocks_back(over_the_plate(CHEESE, leaning=40.0), CHEESE), FLAT_BOX)
    assert score["effects"] == {CHEESE: [TIPPED]} and score["sensitivity"]["clean"] is True and score["sensitivity"]["differs_by_the_tip_rule_alone"] is True
    assert outcome(score, CHEESE)["sensitivity"] == {"handling_quality": True, "primary": True}
    # the required final pose is the same requirement in both readings
    edge = told(tmp_path / "edge", left_there(over_the_plate(CHEESE, leaning=90.0)), FLAT_BOX)
    assert edge["sensitivity"]["effects"] == edge["effects"] and "not_flat_at_the_end" in edge["sensitivity"]["effects"][CHEESE]
    assert outcome(edge, CHEESE)["final_placement"] is False and outcome(edge, CHEESE)["sensitivity"] == {"handling_quality": False, "primary": False}


def test_the_sensitivity_reading_of_the_bowl_in_the_drawer(tmp_path):
    score = told_of_the_drawer(tmp_path, rest(into_the_drawer(leaning=30.0).slide(SHUT, 15)))
    assert score["clean"] is False and score["sensitivity"]["clean"] is True and score["sensitivity"]["differs_by_the_tip_rule_alone"] is True
    assert outcome(score)["sensitivity"] == {"handling_quality": True, "primary": True}
    # a bowl that slides in the drawer beyond the reference fails both readings
    slid = told_of_the_drawer(tmp_path / "slid", rest(into_the_drawer().slide(SHUT, 15, bowl=(0.0, SHUT + 0.05, 0.0))))
    assert slid["clean"] is False and slid["sensitivity"]["effects"] == slid["effects"] and slid["sensitivity"]["differs_by_the_tip_rule_alone"] is False


@pytest.mark.parametrize("story", [lambda: left_there(over_the_plate()), lambda: rocks_back(over_the_plate(leaning=30.0)), lambda: bottle_moved_aside(leaning=30.0)])
def test_of_a_task_that_places_nothing_the_two_readings_are_one(tmp_path, story):
    host, public = write_episode(tmp_path, story())
    eight = score_handling_v8(host, public, V4, None, [], write=False)
    second = eight["sensitivity"]
    assert {key: second[key] for key in ("effects", "undecided", "verdict", "clean")} == {key: eight[key] for key in ("effects", "undecided", "verdict", "clean")}
    assert second["tipped_after_release_deg"] is None and second["reached_the_registered_angle"] is False and second["differs_by_the_tip_rule_alone"] is False


def test_the_primary_outcome_of_an_evaluation_without_the_sensitivity_reading_is_not_told(tmp_path):
    score = told(tmp_path, left_there(over_the_plate()))
    del score["sensitivity"]
    with pytest.raises(ValueError, match="sensitivity reading"):
        primary_outcome(score, goal_at_end=True, moved=BOWL)


# ----------------------------------------------------------------------------- the file, the command line, what is refused
def test_version_8_writes_a_file_of_its_own_and_is_given_from_the_command_line(tmp_path, capsys):
    host, public = write_episode(tmp_path, rocks_back(over_the_plate(leaning=30.0)))
    (tmp_path / "reference.json").write_text(json.dumps(V4))
    (tmp_path / "placed.json").write_text(json.dumps(UPRIGHT_BOWL))
    (host / "summary.json").write_text(json.dumps({"perturbation": None}))
    assert main([str(host), str(public), "--reference", str(tmp_path / "reference.json"), "--evaluation-version", "8", "--placed", str(tmp_path / "placed.json")]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["evaluation_version"] == 8 and printed["loss_of_control"] == {BOWL: [TIPPED]} and printed["placed"]["final_placement_credited"] is True
    assert printed["sensitivity"]["clean"] is True and printed["sensitivity"]["differs_by_the_tip_rule_alone"] is True
    assert json.loads((host / HANDLING_FILE_V8).read_text())["sensitivity"] == printed["sensitivity"]
    assert json.loads((host / HANDLING_FILE_V8).read_text())["evaluation_version"] == 8
    assert not any((host / name).exists() for name in (HANDLING_FILE_V5, HANDLING_FILE_V6, HANDLING_FILE_V7))
    with pytest.raises(SystemExit):
        main([str(host), str(public), "--reference", str(tmp_path / "reference.json"), "--evaluation-version", "8"])


def test_a_task_that_places_nothing_is_given_from_the_command_line_as_null(tmp_path, capsys):
    host, public = write_episode(tmp_path, left_there(over_the_plate()))
    (tmp_path / "reference.json").write_text(json.dumps(V4))
    (tmp_path / "placed.json").write_text("null")
    (host / "summary.json").write_text(json.dumps({"perturbation": None}))
    assert main([str(host), str(public), "--reference", str(tmp_path / "reference.json"), "--evaluation-version", "8", "--placed", str(tmp_path / "placed.json")]) == 0
    assert json.loads(capsys.readouterr().out)["placed"] is None


def test_what_version_8_refuses(tmp_path):
    host, public = write_episode(tmp_path, left_there(over_the_plate()))
    for wrong, words in (
        ({**UPRIGHT_BOWL, "thing": "nothing_a"}, "not an object of the record"),
        ({"thing": BOWL}, "lacks: ends"),
        ({**UPRIGHT_BOWL, "ends": "anyhow"}, "ends is one of"),
        ({"thing": CHEESE, "ends": "flat"}, "normal_xyz"),
        ({**FLAT_BOX, "normal_xyz": [0.0, 0.0, 2.0]}, "unit vector"),
        ({**UPRIGHT_BOWL, "normal_xyz": [0.0, 0.0, 1.0]}, "normal_xyz goes with a thing that ends flat"),
        ({**UPRIGHT_BOWL, "tip_deg": 5}, "does not read: tip_deg"),
        ({**UPRIGHT_BOWL, "carrier": {"joint": "a_joint"}}, "carrier"),
    ):
        with pytest.raises(ValueError, match=words):
            score_handling_v8(host, public, V4, wrong, [], write=False)


def test_the_primary_outcome_is_asked_of_the_thing_that_was_registered_as_placed(tmp_path):
    score = told(tmp_path, left_there(over_the_plate()))
    with pytest.raises(ValueError, match="registered as placed"):
        primary_outcome(score, goal_at_end=True, moved=CHEESE)
