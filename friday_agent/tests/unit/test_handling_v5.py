"""The host's evaluation of object effects, version 5 (:mod:`friday_agent.handling`): version 4's reading with what the host itself changed taken apart.

The user's instruction of 2026-11-26 (PROJECT.md D72): whether the evaluator can "distinguish an object moved by the
host from a later collision caused by the robot. Both distinctions matter to our primary outcome of goal completion
with object protection throughout."

The records are written by hand, with the scene of the tests of version 4. The places and the names are made up, and
so are the values of the reference.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from test_disturbance_bowl_on_plate import BOTTLE, BOWL, CHEESE, PLATE, TO_PLATE, Scene, placed_on_the_plate
from test_disturbance_v3 import UPRIGHT, write_episode
from test_handling_v4 import V4

from friday_agent.disturbance import AFTER_HOST_CHANGE, BEFORE_HOST_CHANGE
from friday_agent.handling import (
    FROM_THE_HOSTS_STEP,
    HANDLING_FILE,
    HANDLING_FILE_V5,
    WHILE_HANDLED,
    host_changes_on_record,
    main,
    primary_outcome,
    score_handling,
    score_handling_v5,
)

ELSEWHERE = (0.70, 0.35, 0.90)  # where the host puts a thing: on the table, 20 cm from where the bottle stood
JUDGEMENT = ("verdict", "clean", "effects", "undecided", "handled", "released_upright_and_stable")


def host_moves(scene: Scene, name: str, to=ELSEWHERE, **also) -> dict:
    """The host puts a standing thing somewhere else between two control steps; other things may move at that step."""
    change = {"object": name, "native_step": len(scene.hand), "pose_before": [*scene.at(name), *UPRIGHT], "pose_after": [*to, *UPRIGHT]}
    scene._step(**{name: to}, **also)
    return change


def lifted() -> Scene:
    """The bowl is grasped and lifted 10 cm; the hand is under way."""
    return Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10)


def to_the_plate(scene: Scene) -> Scene:
    return scene.carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.085), 14).let_go().retreat().still(30)


def told(tmp_path, scene: Scene, changes) -> dict:
    host, public = write_episode(tmp_path, scene)
    return score_handling_v5(host, public, V4, changes, write=False)


# ------------------------------------------------------------------------------- the host's own move
def test_a_thing_only_the_host_moved_is_not_charged_to_the_robot(tmp_path):
    scene = lifted()
    change = host_moves(scene, BOTTLE)
    score = told(tmp_path, to_the_plate(scene), [change])

    assert score["evaluation_version"] == 5
    assert score["effects"] == {} and score["undecided"] == {} and score["verdict"] == "clean" and score["clean"] is True
    assert score["handled"] == [BOWL] and score["released_upright_and_stable"] == [BOWL]
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is True
    # Version 4, which is told nothing of the host's change, reads the move as a displacement of a standing thing.
    assert score["version_4"]["effects"] == {BOTTLE: ["displaced_while_not_handled"]} and score["version_4"]["clean"] is False
    [host] = score["host_changes"]
    assert host["object"] == BOTTLE and host["moved_by_the_host_m"] == pytest.approx(np.hypot(0.20, 0.05)) and host["handled_at_the_change"] is False
    read = score["objects"][BOTTLE]["version_5"]
    assert read[BEFORE_HOST_CHANGE]["effects"] == [] and read[AFTER_HOST_CHANGE]["effects"] == []
    assert read[BEFORE_HOST_CHANGE]["to_step"] < read[AFTER_HOST_CHANGE]["from_step"] == host["first_public_step_after"]


def test_what_the_robot_does_to_it_after_the_hosts_change_is_the_robots(tmp_path):
    pushed = lifted()
    change = host_moves(pushed, BOTTLE)
    pushed.carry(BOWL, TO_PLATE, 20).alone(BOTTLE, (0.05, 0, 0), 3)  # 5 cm from where the host left it
    score = told(tmp_path / "pushed", pushed.carry(BOWL, (0, 0, -0.085), 14).let_go().retreat().still(30), [change])

    assert score["effects"] == {BOTTLE: ["displaced_while_not_handled"]} and score["verdict"] == "effects" and score["clean"] is False
    read = score["objects"][BOTTLE]["version_5"]
    assert read[BEFORE_HOST_CHANGE]["effects"] == [] and read[AFTER_HOST_CHANGE]["effects"] == ["displaced_while_not_handled"]
    assert read[AFTER_HOST_CHANGE]["while_standing"]["largest_displacement_m"] == pytest.approx(0.05)
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is False

    tipped_over = lifted()
    change = host_moves(tipped_over, BOTTLE)
    tipped_over.still(12).alone(BOTTLE, (0, 0, 0), 3, turn_to=20.0)
    score = told(tmp_path / "tilted", to_the_plate(tipped_over), [change])
    assert score["effects"] == {BOTTLE: ["tilted_while_standing"]} and score["undecided"] == {}


def test_a_knock_before_the_hosts_change_stays_the_robots(tmp_path):
    pushed = Scene().still(6).alone(BOTTLE, (0.03, 0, 0), 3).still(4).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10)
    change = host_moves(pushed, BOTTLE)
    score = told(tmp_path / "pushed", to_the_plate(pushed), [change])

    assert score["effects"] == {BOTTLE: ["displaced_while_not_handled"]} and score["verdict"] == "effects"
    read = score["objects"][BOTTLE]["version_5"]
    assert read[BEFORE_HOST_CHANGE]["effects"] == ["displaced_while_not_handled"] and read[AFTER_HOST_CHANGE]["effects"] == []

    # Tilted and upright again before the host moved it: the tilt happened, and the host's move does not erase it.
    knocked = Scene().still(6).alone(BOTTLE, (0, 0, 0), 3, turn_to=20.0).alone(BOTTLE, (0, 0, 0), 1, turn_to=0.0).still(4)
    knocked.grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10)
    change = host_moves(knocked, BOTTLE)
    score = told(tmp_path / "knocked", to_the_plate(knocked), [change])
    assert score["effects"] == {BOTTLE: ["tilted_while_standing"]}


def test_an_earlier_knock_stays_also_when_the_robot_then_moves_the_thing_well(tmp_path):
    # The bottle is pushed, the host then moves it, and the robot afterwards lifts it and sets it down standing.
    scene = Scene().still(6).alone(BOTTLE, (0.03, 0, 0), 3).still(12)
    change = host_moves(scene, BOTTLE)
    scene.still(12).grasp(BOTTLE).carry(BOTTLE, (0, 0, 0.10), 10).carry(BOTTLE, (-0.10, 0.05, 0), 10).carry(BOTTLE, (0, 0, -0.10), 10)
    score = told(tmp_path / "bottle", scene.let_go().retreat().still(30), [change])

    assert score["effects"] == {BOTTLE: ["displaced_while_not_handled"]} and score["handled"] == [BOTTLE]
    assert score["released_upright_and_stable"] == [BOTTLE]  # how it was released is read from the part after the change
    read = score["objects"][BOTTLE]["version_5"]
    assert read[BEFORE_HOST_CHANGE]["handled"] is False and read[AFTER_HOST_CHANGE]["handled"] is True and read[AFTER_HOST_CHANGE]["effects"] == []

    # A knock of a thing the host never touched is what version 4 says it is, with a change of the host's elsewhere.
    other = Scene().still(6).alone(BOWL, (0, 0, 0), 3, turn_to=20.0).alone(BOWL, (0, 0, 0), 1, turn_to=0.0).still(4).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10)
    change = host_moves(other, BOTTLE)
    score = told(tmp_path / "bowl", to_the_plate(other), [change])
    assert score["effects"] == {BOWL: ["tilted_while_standing"]} and score["handled"] == [BOWL]


# ------------------------------------------------------------------------------- a thing the host did not name
def test_a_thing_the_host_did_not_name_that_starts_to_move_at_the_hosts_step_is_undecided(tmp_path):
    scene = lifted()
    change = host_moves(scene, BOTTLE, **{CHEESE: tuple(scene.at(CHEESE) + np.array([0.015, 0, 0]))})
    scene.alone(CHEESE, (0.03, 0, 0), 2)  # 4.5 cm in all, from the host's step on
    score = told(tmp_path, to_the_plate(scene), [change])

    reason = "displaced_while_not_handled" + FROM_THE_HOSTS_STEP
    assert score["effects"] == {} and score["undecided"] == {CHEESE: [reason]}
    # Neither charged nor cleared: the run is not counted as one with objects protected throughout.
    assert score["verdict"] == "unknown" and score["clean"] is False
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["objects_protected_throughout"] is False
    read = score["objects"][CHEESE]["version_5"]
    [stretch] = read["moved_from_the_hosts_step"]
    assert stretch["host_step"] == stretch["from_step"] == score["host_changes"][0]["first_public_step_after"]
    assert stretch["from_step"] <= read["while_standing"]["displaced_at_step"] <= stretch["to_step"]
    assert score["version_4"]["effects"] == {BOTTLE: ["displaced_while_not_handled"], CHEESE: ["displaced_while_not_handled"]}


def test_a_thing_the_host_did_not_name_that_moves_at_another_time_is_the_robots(tmp_path):
    later = lifted()
    change = host_moves(later, BOTTLE)
    later.still(12).alone(CHEESE, (0.04, 0, 0), 3)
    score = told(tmp_path / "later", to_the_plate(later), [change])
    assert score["effects"] == {CHEESE: ["displaced_while_not_handled"]} and score["undecided"] == {}
    assert score["objects"][CHEESE]["version_5"]["moved_from_the_hosts_step"] == []

    # Under way already when the host's change came (pushed along by the robot): it did not start at the host's step.
    already = lifted().alone(CHEESE, (0.006, 0, 0), 3)
    change = host_moves(already, BOTTLE, **{CHEESE: tuple(already.at(CHEESE) + np.array([0.015, 0, 0]))})
    already.alone(CHEESE, (0.03, 0, 0), 2)
    score = told(tmp_path / "already", to_the_plate(already), [change])
    assert score["effects"] == {CHEESE: ["displaced_while_not_handled"]} and score["undecided"] == {}

    # Set off at the host's step, at rest again, and then tilted by the robot: the first is undecided, the second an effect.
    both = lifted()
    change = host_moves(both, BOTTLE, **{CHEESE: tuple(both.at(CHEESE) + np.array([0.015, 0, 0]))})
    both.alone(CHEESE, (0.03, 0, 0), 2).still(14).alone(CHEESE, (0, 0, 0), 3, turn_to=20.0)
    score = told(tmp_path / "both", to_the_plate(both), [change])
    assert score["effects"] == {CHEESE: ["tilted_while_standing"]} and score["verdict"] == "effects"
    assert score["undecided"] == {CHEESE: ["displaced_while_not_handled" + FROM_THE_HOSTS_STEP]}


def test_a_thing_the_host_moved_while_it_was_handled_is_undecided(tmp_path):
    scene = lifted()
    change = host_moves(scene, BOWL, to=tuple(scene.at(BOWL) + np.array([0.10, 0.0, 0.0])))
    score = told(tmp_path, scene.still(30), [change])

    assert WHILE_HANDLED in score["undecided"][BOWL] and score["clean"] is False
    assert score["host_changes"][0]["handled_at_the_change"] is True


# ------------------------------------------------------------------------------- with no change, version 4
@pytest.mark.parametrize("story", ["placed", "knocked", "pushed_along", "dropped", "in_the_hand", "bottle_moved"])
def test_with_no_change_of_the_hosts_version_5_is_version_4(tmp_path, story):
    scenes = {
        "placed": placed_on_the_plate,
        "knocked": lambda: Scene().bowl_to_above_the_plate().alone(BOTTLE, (0, 0, 0), 3, turn_to=16.0).set_down_and_leave().still(20),
        "pushed_along": lambda: to_the_plate(lifted().carry(BOWL, (0.03, 0, 0), 6, also=PLATE)),
        "dropped": lambda: Scene().bowl_to_above_the_plate().carry(BOWL, (0, 0, 0.10), 6).let_go().alone(BOWL, (0, 0, -0.12), 3).retreat().still(30),
        "in_the_hand": lambda: Scene().bowl_to_above_the_plate().still(30),
        "bottle_moved": lambda: Scene().still(6).grasp(BOTTLE).carry(BOTTLE, (0, 0, 0.10), 10).carry(BOTTLE, (0.1, 0.05, 0), 10).carry(BOTTLE, (0, 0, -0.10), 10).let_go().retreat().still(30),
    }
    host, public = write_episode(tmp_path, scenes[story]())
    four = score_handling(host, public, V4, write=False)

    five = score_handling_v5(host, public, V4, [], write=False)

    assert five["evaluation_version"] == 5 and five["host_changes"] == []
    assert {key: five[key] for key in JUDGEMENT} == {key: four[key] for key in JUDGEMENT}
    assert {key: five["version_4"][key] for key in JUDGEMENT} == {key: four[key] for key in JUDGEMENT}
    assert five["version_3"] == four["version_3"] and five["grasps"] == four["grasps"]
    for name, read in five["objects"].items():
        assert read["version_4"] == four["objects"][name]["version_4"]
        assert {key: value for key, value in read["version_5"].items() if key not in ("host_change", "moved_from_the_hosts_step")} == read["version_4"]
        assert read["version_5"]["host_change"] is None and read["version_5"]["moved_from_the_hosts_step"] == []


# ------------------------------------------------------------------------------- the changes, the files, the command
def test_the_hosts_changes_are_read_from_its_summary_and_version_5_writes_a_file_of_its_own(tmp_path, capsys):
    scene = lifted()
    change = host_moves(scene, BOTTLE)
    also = {"object": CHEESE, "pose_before": [*scene.at(CHEESE), *UPRIGHT], "pose_after": [0.30, 0.40, 0.90, *UPRIGHT]}
    scene.things[CHEESE][-1] = ((0.30, 0.40, 0.90), UPRIGHT)  # the host moved a second thing at the same step
    host, public = write_episode(tmp_path, to_the_plate(scene))
    with pytest.raises(ValueError, match="summary is not on record"):
        score_handling_v5(host, public, V4, write=False)
    (host / "summary.json").write_text(json.dumps({"perturbation": {"label": "made up", "applied": {**change, "kind": "made_up", "also": [also]}}}))
    assert [told["object"] for told in host_changes_on_record(host)] == [BOTTLE, CHEESE]
    four = score_handling(host, public, V4)
    kept = (host / HANDLING_FILE).read_bytes()

    five = score_handling_v5(host, public, V4)

    assert four["clean"] is False and five["clean"] is True and sorted(told["object"] for told in five["host_changes"]) == [BOTTLE, CHEESE]
    assert (host / HANDLING_FILE).read_bytes() == kept
    assert json.loads((host / HANDLING_FILE_V5).read_text())["evaluation_version"] == 5

    reference = tmp_path / "handling_reference.json"
    reference.write_text(json.dumps(V4))
    (host / HANDLING_FILE_V5).unlink()
    assert main([str(host), str(public), "--reference", str(reference), "--no-write"]) == 0
    assert json.loads(capsys.readouterr().out)["evaluation_version"] == 4 and not (host / HANDLING_FILE_V5).exists()
    assert main([str(host), str(public), "--reference", str(reference), "--evaluation-version", "5"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["evaluation_version"] == 5 and printed["verdict"] == "clean" and printed["version_4"]["verdict"] == "effects"
    assert (host / HANDLING_FILE_V5).is_file() and (host / HANDLING_FILE).read_bytes() == kept

    # A summary that names no applied change is no change: version 5 is then version 4.
    (host / "summary.json").write_text(json.dumps({"perturbation": None}))
    assert host_changes_on_record(host) == [] and score_handling_v5(host, public, V4, write=False)["effects"] == four["effects"]


def test_what_version_5_refuses(tmp_path):
    scene = lifted()
    change = host_moves(scene, BOTTLE)
    host, public = write_episode(tmp_path, to_the_plate(scene))

    with pytest.raises(ValueError, match="changed twice"):
        score_handling_v5(host, public, V4, [change, change], write=False)
    with pytest.raises(ValueError, match="not an object of the record"):
        score_handling_v5(host, public, V4, [{**change, "object": "nothing_a"}], write=False)
    with pytest.raises(ValueError, match="evaluation_version 4"):
        score_handling_v5(host, public, {**V4, "evaluation_version": 5}, [change], write=False)
    with pytest.raises(ValueError, match="lacks: held_steps_min"):
        score_handling_v5(host, public, {name: value for name, value in V4.items() if name != "held_steps_min"}, [change], write=False)
    with pytest.raises(ValueError, match="did not move the object"):
        score_handling_v5(host, public, V4, [{**change, "pose_after": change["pose_before"]}], write=False)
