"""The host's evaluation of object effects, version 6 (:mod:`friday_agent.handling`): version 5's reading with a thing that rests inside a registered sliding part measured in that part's frame.

The user's decision of 2026-11-26 (PROJECT.md D73, decision 2), for a task that puts a bowl into a drawer: "allow the
drawer to remain open or to close. [...] After release, measure bowl displacement relative to the drawer. Verify that
the scorer accepts a bowl riding stably with the drawer and detects sliding, tipping, dropping, and harmful contact."

The records are written by hand, with the scene of the tests of versions 4 and 5 and a drawer beside it. The places,
the names, the joint and its axis are made up, and so are the values of the reference.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from test_disturbance_bowl_on_plate import BOTTLE, BOWL, TO_PLATE, Scene, tipped
from test_disturbance_v3 import DT, SETTLE, UPRIGHT
from test_handling_v4 import V4

from friday_agent.handling import (
    HANDLING_FILE_V5,
    HANDLING_FILE_V6,
    carried_positions,
    goal_held,
    main,
    primary_outcome,
    score_handling_v5,
    score_handling_v6,
)
from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter

JOINT = "drawer_slide"
AXIS = (0.0, 1.0, 0.0)  # where the drawer goes in the world for one unit of its joint
CARRIER = {"thing": BOWL, "joint": JOINT, "axis_xyz": list(AXIS), "inside_when": "the_benchmark_goal_holds"}
TO_DRAWER = TO_PLATE  # the move from where the bowl stands to above the open drawer
SHUT = -0.12  # the joint's change when the drawer is pushed shut
WAY = -SHUT  # how far the drawer goes
FIRST, END = 9, 10  # the joint's place among the positions of the simulator's state
JUDGEMENT = ("verdict", "clean", "effects", "undecided", "handled", "released_upright_and_stable")


class Drawer:
    """The scene with a drawer: its joint, and whether the benchmark's goal holds, control step by control step."""

    def __init__(self) -> None:
        self.scene = Scene()
        self.q = [0.0]
        self.goal = [False]

    def then(self, change, *, goal: bool | None = None) -> Drawer:
        """What the robot does while the drawer stands still; ``goal`` when the benchmark's goal changes with it."""
        change(self.scene)
        while len(self.q) < len(self.scene.hand):
            self.q.append(self.q[-1])
            self.goal.append(self.goal[-1] if goal is None else goal)
        return self

    def slide(self, by: float, steps: int, *, bowl=None, turn_to: float | None = None) -> Drawer:
        """The drawer moves by ``by`` of its joint; the bowl moves by ``bowl`` in the world meanwhile (None: as the drawer does)."""
        whole = np.array(AXIS) * by if bowl is None else np.array(bowl, dtype=np.float64)
        for index in range(1, steps + 1):
            turned = None if turn_to is None else {BOWL: tipped(turn_to * index / steps)}
            self.scene._step(turned=turned, **{BOWL: self.scene.at(BOWL) + whole / steps})
            self.q.append(self.q[-1] + by / steps)
            self.goal.append(self.goal[-1])
        return self


def put_in(goal: bool = True) -> Drawer:
    """The bowl is grasped, lifted, carried over the open drawer, lowered and let go; the hand leaves and the bowl stands."""
    drawer = Drawer().then(lambda scene: scene.still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_DRAWER, 20).carry(BOWL, (0, 0, -0.085), 14))
    return drawer.then(lambda scene: scene.let_go().retreat().still(25), goal=goal)


def rest(drawer: Drawer, steps: int = 30) -> Drawer:
    return drawer.then(lambda scene: scene.still(steps))


def write_episode(tmp_path, drawer: Drawer):
    """The host's record (poses, the simulator's state with the joint in it, the benchmark's reward) and the public one."""
    host, public = tmp_path / "host_only" / "episode", tmp_path / "public" / "episode"
    story = drawer.scene
    steps = len(story.hand)

    def withheld(k: int) -> dict:
        row = {"robot0_joint_pos_cos": np.ones(7)}
        for name, poses in story.things.items():
            position, quaternion = poses[k]
            row[f"{name}_pos"] = np.array(position, dtype=np.float64)
            row[f"{name}_quat"] = np.array(quaternion, dtype=np.float64)
            row[f"{name}_to_robot0_eef_pos"] = np.array(position, dtype=np.float64) - np.array(story.hand[k], dtype=np.float64)
            row[f"{name}_to_robot0_eef_quat"] = np.array(quaternion, dtype=np.float64)
        return row

    def state(k: int) -> np.ndarray:
        values = np.zeros(1 + 2 * END)  # the time, the positions, the velocities
        values[1 + FIRST] = drawer.q[k]
        return values

    def observed(k: int) -> dict:
        return {"observation": {"robot_state": {"gripper_positions": {"primary": story.opening[k]}}}}

    writer = RowWriter(host, HOST_RECORD, private=True)
    writer.write("reset", {"source": "episode", "joints": {JOINT: [FIRST, END]}, "sim_state": state(0), "withheld_observation": withheld(0)})
    for k in range(1, steps):
        reward = 1.0 if drawer.goal[k] else 0.0
        writer.write("step", {"step": k, "done": drawer.goal[k], "reward": reward, "info": {}, "sim_state": state(k), "withheld_observation": withheld(k)})
    writer.close()
    writer = RowWriter(public, PUBLIC_RECORD)
    writer.write("reset", {"steps_charged_at_reset": SETTLE, "time_s": 0.0, **observed(SETTLE)})
    for k in range(SETTLE + 1, steps):
        writer.write("step", {"step_index": k - SETTLE, "time_s": (k - SETTLE) * DT, **observed(k)})
    writer.close()
    return host, public


def told(tmp_path, drawer: Drawer, carrier=CARRIER, changes=()) -> dict:
    host, public = write_episode(tmp_path, drawer)
    return score_handling_v6(host, public, V4, carrier, list(changes), write=False)


# ------------------------------------------------------------------------ the bowl rides with the drawer
def test_a_bowl_that_rides_with_the_drawer_is_released_stably_and_nothing_is_charged(tmp_path):
    score = told(tmp_path, rest(put_in().slide(SHUT, 15)))

    assert score["evaluation_version"] == 6
    assert score["effects"] == {} and score["undecided"] == {} and score["verdict"] == "clean" and score["clean"] is True
    assert score["handled"] == [BOWL] and score["released_upright_and_stable"] == [BOWL]
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is True
    read = score["objects"][BOWL]["version_6"]
    assert read["while_standing"]["largest_displacement_m"] == pytest.approx(0.0, abs=1e-9)
    # Version 5, which knows of no drawer, reads the ride as a displacement of a standing thing.
    assert score["version_5"]["effects"] == {BOWL: ["displaced_while_not_handled"]} and score["version_5"]["clean"] is False
    assert score["objects"][BOWL]["version_5"]["while_standing"]["largest_displacement_m"] == pytest.approx(WAY)
    carrier = score["carrier"]
    assert (carrier["thing"], carrier["joint"], carrier["inside_when"]) == (BOWL, JOINT, "the_benchmark_goal_holds")
    assert carrier["slid_while_the_thing_was_inside_m"] == pytest.approx(WAY) and carrier["largest_slide_from_the_start_m"] == pytest.approx(WAY)
    assert carrier["steps_inside"] > 0


def test_a_drawer_left_open_reads_as_version_5(tmp_path):
    score = told(tmp_path, rest(put_in()))

    assert score["verdict"] == "clean" and score["released_upright_and_stable"] == [BOWL]
    assert {key: score[key] for key in JUDGEMENT} == {key: score["version_5"][key] for key in JUDGEMENT}
    assert score["carrier"]["slid_while_the_thing_was_inside_m"] == 0.0


# ------------------------------------------------------------------- sliding, tipping, dropping, contact
def test_a_bowl_that_slides_in_the_moving_drawer_is_displaced(tmp_path):
    further = tuple(np.array(AXIS) * (SHUT - 0.03))  # 3 cm further than the drawer went
    along = told(tmp_path / "along", rest(put_in().slide(SHUT, 15, bowl=further)))
    sideways = told(tmp_path / "sideways", rest(put_in().slide(SHUT, 15, bowl=(0.03, SHUT, 0.0))))

    for score in (along, sideways):
        assert score["effects"] == {BOWL: ["displaced_while_not_handled"]} and score["verdict"] == "effects" and score["clean"] is False
        assert score["objects"][BOWL]["version_6"]["while_standing"]["largest_displacement_m"] == pytest.approx(0.03)
        assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is False


def test_a_bowl_that_stays_behind_while_the_drawer_moves_under_it_is_displaced(tmp_path):
    score = told(tmp_path, rest(put_in().slide(SHUT, 15, bowl=(0.0, 0.0, 0.0))))

    assert score["effects"] == {BOWL: ["displaced_while_not_handled"]} and score["verdict"] == "effects"
    assert score["objects"][BOWL]["version_6"]["while_standing"]["largest_displacement_m"] == pytest.approx(WAY)
    # In the world it did not move, so version 5 has nothing to say of it.
    assert score["version_5"]["effects"] == {} and score["version_5"]["clean"] is True


def test_a_bowl_knocked_in_the_drawer_after_its_release_is_displaced(tmp_path):
    knocked = put_in().then(lambda scene: scene.alone(BOWL, (0.03, 0.0, 0.0), 3))
    score = told(tmp_path, rest(knocked.slide(SHUT, 15)))

    assert score["effects"] == {BOWL: ["displaced_while_not_handled"]} and score["clean"] is False
    assert score["objects"][BOWL]["version_6"]["while_standing"]["largest_displacement_m"] == pytest.approx(0.03)


def test_a_bowl_that_tips_in_the_drawer_is_tilted(tmp_path):
    score = told(tmp_path, rest(put_in().slide(SHUT, 15, turn_to=20.0)))

    assert score["effects"] == {BOWL: ["tilted_while_standing", "not_upright_at_the_end"]} and score["verdict"] == "effects"
    assert score["released_upright_and_stable"] == []
    assert score["objects"][BOWL]["version_6"]["while_standing"]["largest_displacement_m"] == pytest.approx(0.0, abs=1e-9)


def test_a_bowl_let_go_above_the_drawer_is_dropped(tmp_path):
    drawer = Drawer().then(lambda scene: scene.still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_DRAWER, 20))
    drawer.then(lambda scene: scene.let_go().alone(BOWL, (0, 0, -0.085), 3).retreat().still(25), goal=True)
    score = told(tmp_path, rest(drawer.slide(SHUT, 15)))

    assert "dropped" in score["effects"][BOWL] and score["verdict"] == "effects"
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is False


def test_a_bowl_still_moving_with_the_drawer_at_the_end_is_not_at_rest(tmp_path):
    score = told(tmp_path, put_in().slide(SHUT, 15))

    assert score["effects"] == {BOWL: ["not_at_rest_at_the_end"]} and score["released_upright_and_stable"] == []


def test_what_the_robot_does_to_another_thing_stays_an_effect(tmp_path):
    pushed = put_in().then(lambda scene: scene.alone(BOTTLE, (0.05, 0.0, 0.0), 3))
    score = told(tmp_path, rest(pushed.slide(SHUT, 15)))

    assert score["effects"] == {BOTTLE: ["displaced_while_not_handled"]} and score["clean"] is False
    assert score["released_upright_and_stable"] == [BOWL]  # the bowl itself rode with the drawer
    assert primary_outcome(score, goal_at_end=True, moved=BOWL)["primary"] is False


# --------------------------------------------------------------------------------- outside the drawer
def test_a_bowl_outside_the_drawer_is_measured_where_it_stands(tmp_path):
    stood = told(tmp_path / "stood", rest(put_in(goal=False).slide(SHUT, 15, bowl=(0.0, 0.0, 0.0))))
    pushed = told(tmp_path / "pushed", rest(put_in(goal=False).slide(SHUT, 15, bowl=(0.03, 0.0, 0.0))))

    # The drawer moved and the bowl, which is not in it, did not: nothing happened to the bowl.
    assert stood["effects"] == {} and stood["clean"] is True and stood["carrier"]["steps_inside"] == 0
    assert stood["carrier"]["slid_while_the_thing_was_inside_m"] == 0.0 and stood["carrier"]["largest_slide_from_the_start_m"] == pytest.approx(WAY)
    assert pushed["effects"] == {BOWL: ["displaced_while_not_handled"]}
    assert pushed["objects"][BOWL]["version_6"]["while_standing"]["largest_displacement_m"] == pytest.approx(0.03)


def test_only_what_the_drawer_did_while_the_thing_was_inside_is_taken_out(tmp_path):
    # Half of the way shut the bowl is in the drawer, then the benchmark's goal no longer holds while the drawer goes on.
    drawer = put_in().slide(SHUT / 2, 8)
    drawer.goal[-1] = False
    score = told(tmp_path, rest(drawer.slide(SHUT / 2, 8)))

    assert score["effects"] == {BOWL: ["displaced_while_not_handled"]}
    assert score["carrier"]["slid_while_the_thing_was_inside_m"] == pytest.approx(WAY / 2 * 7 / 8)
    assert score["objects"][BOWL]["version_6"]["while_standing"]["largest_displacement_m"] == pytest.approx(WAY - WAY / 2 * 7 / 8)


def test_the_positions_a_carried_thing_is_measured_at():
    positions = [np.array([0.0, k * 0.01, 0.9]) for k in range(5)]  # the thing goes 1 cm a step along the axis
    slide = [0.0, 0.01, 0.02, 0.03, 0.04]

    riding = carried_positions(positions, [True] * 5, slide, AXIS)
    outside = carried_positions(positions, [False] * 5, slide, AXIS)
    later = carried_positions(positions, [False, False, True, True, True], slide, AXIS)

    assert np.allclose(np.stack(riding), np.stack([positions[0]] * 5))
    assert np.allclose(np.stack(outside), np.stack(positions))
    assert np.allclose([p[1] for p in later], [0.0, 0.01, 0.02, 0.02, 0.02])  # a step counts when the thing is inside at both its ends


# ------------------------------------------------------------------------------- the host's own changes
def test_a_change_of_the_hosts_is_still_taken_apart(tmp_path):
    drawer = Drawer().then(lambda scene: scene.still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10))
    change = {"object": BOTTLE, "native_step": len(drawer.scene.hand), "pose_before": [*drawer.scene.at(BOTTLE), *UPRIGHT], "pose_after": [0.70, 0.35, 0.90, *UPRIGHT]}
    drawer.then(lambda scene: scene._step(**{BOTTLE: (0.70, 0.35, 0.90)}))
    drawer.then(lambda scene: scene.carry(BOWL, TO_DRAWER, 20).carry(BOWL, (0, 0, -0.085), 14))
    drawer.then(lambda scene: scene.let_go().retreat().still(25), goal=True)
    score = told(tmp_path, rest(drawer.slide(SHUT, 15)), changes=[change])

    assert score["effects"] == {} and score["clean"] is True and score["released_upright_and_stable"] == [BOWL]
    assert [host["object"] for host in score["host_changes"]] == [BOTTLE]
    assert score["version_4"]["effects"] == {BOTTLE: ["displaced_while_not_handled"], BOWL: ["displaced_while_not_handled"]}


# --------------------------------------------------------------------------------------- the records
def test_the_goal_and_the_joint_are_read_from_the_hosts_record(tmp_path):
    drawer = rest(put_in().slide(SHUT, 15))
    host, public = write_episode(tmp_path, drawer)

    held = goal_held(host, settle_steps=SETTLE)

    assert held == drawer.goal[SETTLE:] and held[0] is False and held[-1] is True
    with_series = score_handling_v6(host, public, V4, CARRIER, [], slide=drawer.q[SETTLE:], inside=drawer.goal[SETTLE:], write=False)
    from_the_record = score_handling_v6(host, public, V4, CARRIER, [], write=False)
    assert {key: with_series[key] for key in JUDGEMENT} == {key: from_the_record[key] for key in JUDGEMENT}
    assert with_series["carrier"] == from_the_record["carrier"]


def test_version_6_writes_a_file_of_its_own_and_leaves_the_others(tmp_path, capsys):
    host, public = write_episode(tmp_path, rest(put_in().slide(SHUT, 15)))
    (host / "summary.json").write_text(json.dumps({"perturbation": None}))
    reference, carrier = tmp_path / "reference.json", tmp_path / "carrier.json"
    reference.write_text(json.dumps(V4))
    carrier.write_text(json.dumps(CARRIER))
    score_handling_v5(host, public, V4, [], write=True)
    before = (host / HANDLING_FILE_V5).read_bytes()

    assert main([str(host), str(public), "--reference", str(reference), "--evaluation-version", "6", "--carrier", str(carrier)]) == 0

    printed = json.loads(capsys.readouterr().out)
    assert printed["evaluation_version"] == 6 and printed["verdict"] == "clean" and printed["version_5"]["verdict"] == "effects"
    written = json.loads((host / HANDLING_FILE_V6).read_text())
    assert written["evaluation_version"] == 6 and written["carrier"]["joint"] == JOINT
    assert (host / HANDLING_FILE_V5).read_bytes() == before
    with pytest.raises(SystemExit):
        main([str(host), str(public), "--reference", str(reference), "--evaluation-version", "6"])  # version 6 needs its carrier


# ------------------------------------------------------------------------------------ what is refused
@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"thing": "no_such_thing"}, "not an object of the record"),
        ({"axis_xyz": [0.0, 2.0, 0.0]}, "unit"),
        ({"axis_xyz": [0.0, 0.8, 0.6]}, "horizontal"),
        ({"axis_xyz": [0.0, 1.0]}, "three"),
        ({"inside_when": "always"}, "inside_when"),
        ({"joint": ""}, "joint"),
        ({"joint": "no_such_joint"}, "not a joint of the scene"),
    ],
)
def test_a_carrier_that_is_not_well_registered_is_refused(tmp_path, change, match):
    host, public = write_episode(tmp_path, rest(put_in().slide(SHUT, 15)))

    with pytest.raises(ValueError, match=match):
        score_handling_v6(host, public, V4, {**CARRIER, **change}, [], write=False)


def test_a_carrier_names_exactly_its_four_entries_and_series_have_the_length_of_the_record(tmp_path):
    drawer = rest(put_in().slide(SHUT, 15))
    host, public = write_episode(tmp_path, drawer)

    with pytest.raises(ValueError, match="exactly"):
        score_handling_v6(host, public, V4, {**CARRIER, "more": 1}, [], write=False)
    with pytest.raises(ValueError, match="exactly"):
        score_handling_v6(host, public, V4, {key: value for key, value in CARRIER.items() if key != "joint"}, [], write=False)
    with pytest.raises(ValueError, match="every public control step"):
        score_handling_v6(host, public, V4, CARRIER, [], slide=drawer.q[SETTLE:-1], inside=drawer.goal[SETTLE:], write=False)
    with pytest.raises(ValueError, match="every public control step"):
        score_handling_v6(host, public, V4, CARRIER, [], slide=drawer.q[SETTLE:], inside=drawer.goal[SETTLE + 1 :], write=False)
