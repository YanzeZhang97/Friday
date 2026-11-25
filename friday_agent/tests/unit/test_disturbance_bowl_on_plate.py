"""What the host's evaluation of object effects (version 3, unchanged) tells of a task that moves one thing onto another.

The user's instruction of 2026-11-25 (PROJECT.md D68): before a preparation
session is opened for the task "Put the bowl on the plate", "verify that the
shared host evaluator can distinguish intentional bowl-to-plate placement from
accidentally pushing the plate or disturbing another object". No code of the
evaluation is changed for it. These tests state what version 3 already tells,
with no thing left out of the evaluation (``task_objects`` empty, so the bowl
is measured like every other thing):

* a bowl that is lifted in the hand, carried, set down on the plate and let go
  is *relocated and placed stably*, and the run is clean;
* a plate that is pushed, another thing that is pushed or knocked over, a bowl
  that is let go in the air, slid without being lifted, tipped in the hand, or
  still in the gripper at the end: each is told as what it is, and the run is
  not clean, also when the bowl ends on the plate.

The records are written by hand. The places are made up; none is a place of a
scene of the benchmark.
"""

from __future__ import annotations

import math

import numpy as np
from test_disturbance_v3 import HAND_AWAY, OPEN, UPRIGHT, V3, scored

TABLE = 0.90
ON_PLATE = 0.915  # the height of the bowl's origin when it stands on the plate
BOWL, PLATE, BOTTLE, CHEESE = "bowl_a", "plate_a", "bottle_a", "box_a"  # made-up names, as the places are
BOWL_AT, PLATE_AT, BOTTLE_AT, CHEESE_AT = (0.45, 0.13, TABLE), (0.55, -0.02, TABLE), (0.50, 0.30, TABLE), (0.65, 0.20, TABLE)
TO_PLATE = (0.10, -0.15, 0.0)
CLOSED_ON_RIM = 0.3


def tipped(degrees: float) -> tuple[float, float, float, float]:
    """A thing turned about a horizontal axis (x, y, z, w)."""
    half = math.radians(degrees) / 2
    return (math.sin(half), 0.0, 0.0, math.cos(half))


class Scene:
    """Four things on a table, the hand and the fingers, control step by control step (index 0 is the reset)."""

    def __init__(self) -> None:
        self.things = {
            BOWL: [(BOWL_AT, UPRIGHT)],
            PLATE: [(PLATE_AT, UPRIGHT)],
            BOTTLE: [(BOTTLE_AT, UPRIGHT)],
            CHEESE: [(CHEESE_AT, UPRIGHT)],
        }
        self.hand = [HAND_AWAY]
        self.opening = [OPEN]

    def at(self, name: str) -> np.ndarray:
        return np.array(self.things[name][-1][0])

    def _step(self, *, hand=None, opening=None, turned=None, **moved) -> None:
        turned = turned or {}
        for name, poses in self.things.items():
            position = tuple(moved[name]) if name in moved else poses[-1][0]
            poses.append((position, turned.get(name, poses[-1][1])))
        self.hand.append(tuple(hand) if hand is not None else self.hand[-1])
        self.opening.append(self.opening[-1] if opening is None else opening)

    def still(self, steps: int) -> Scene:
        for _ in range(steps):
            self._step()
        return self

    def grasp(self, name: str) -> Scene:
        """The open hand arrives 5 cm above the thing's origin; the fingers close and stop on it."""
        self._step(hand=self.at(name) + np.array([0.0, 0.0, 0.05]))
        for opening in (0.7, 0.5, CLOSED_ON_RIM, CLOSED_ON_RIM):
            self._step(opening=opening)
        return self

    def carry(self, name: str, by, steps: int, *, also: str | None = None, turn_to: float | None = None) -> Scene:
        """The thing and the hand move together; ``also`` moves as they do (a thing pushed along by what is held)."""
        delta = np.array(by, dtype=np.float64) / steps
        start = self.things[name][-1][1]
        for index in range(1, steps + 1):
            moved = {name: self.at(name) + delta}
            if also is not None:
                moved[also] = self.at(also) + delta
            turned = None if turn_to is None else {name: tipped(turn_to * index / steps)}
            self._step(hand=np.array(self.hand[-1]) + delta, turned=turned, **moved)
        if turn_to is None:
            assert self.things[name][-1][1] == start
        return self

    def let_go(self) -> Scene:
        for opening in (0.5, 0.7, OPEN):
            self._step(opening=opening)
        return self

    def retreat(self, by=(0.0, 0.0, 0.12), steps: int = 6) -> Scene:
        delta = np.array(by, dtype=np.float64) / steps
        for _ in range(steps):
            self._step(hand=np.array(self.hand[-1]) + delta)
        return self

    def alone(self, name: str, by, steps: int = 3, *, turn_to: float | None = None) -> Scene:
        """A thing moves while the hand does not hold it: pushed, knocked, or falling."""
        delta = np.array(by, dtype=np.float64) / steps
        for index in range(1, steps + 1):
            turned = None if turn_to is None else {name: tipped(turn_to * index / steps)}
            self._step(turned=turned, **{name: self.at(name) + delta})
        return self

    def bowl_to_above_the_plate(self) -> Scene:
        """The bowl is grasped, lifted 10 cm, carried over the plate and lowered to 2 cm above where it will stand."""
        return self.still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.065), 10)

    def set_down_and_leave(self) -> Scene:
        return self.carry(BOWL, (0, 0, -0.02), 4).let_go().retreat().still(15)


def placed_on_the_plate() -> Scene:
    return Scene().bowl_to_above_the_plate().set_down_and_leave()


def told(tmp_path, scene: Scene) -> dict:
    score, _, _ = scored(tmp_path, scene, reference=V3)
    return score


# ------------------------------------------------------------------------------- the intended placement
def test_a_bowl_lifted_carried_set_on_the_plate_and_let_go_is_placed_stably_and_the_run_is_clean(tmp_path):
    score = told(tmp_path, placed_on_the_plate())

    bowl = score["objects"][BOWL]
    assert bowl["relocation"]["handling"] == "lifted_in_the_hand"
    assert bowl["relocation"]["release"]["verdict"] == "released"
    assert bowl["relocation"]["placed_stably"] is True and bowl["descent"]["verdict"] == "none"
    assert score["relocated_and_placed_stably"] == [BOWL]
    assert score["objects"][PLATE]["peak_displacement_m"] == 0.0
    assert score["displaced_without_being_carried"] == [] and score["tilted"] == [] and score["toppled"] == []
    assert score["verdict"] == "clean" and score["clean"] is True


def test_a_plate_that_gives_by_less_than_the_reference_under_the_bowl_is_measured_and_is_not_an_effect(tmp_path):
    scene = Scene().bowl_to_above_the_plate().carry(BOWL, (0, 0, -0.02), 4).alone(PLATE, (0.005, 0, 0), 1).let_go().retreat().still(15)
    score = told(tmp_path, scene)

    assert 0.004 < score["objects"][PLATE]["peak_displacement_m"] < V3["displaced_m"]
    assert score["displaced_without_being_carried"] == [] and score["relocated_and_placed_stably"] == [BOWL]
    assert score["verdict"] == "clean"


def test_a_bottle_moved_aside_and_set_down_standing_is_a_relocation_beside_the_bowls_placement(tmp_path):
    aside = Scene().still(6).grasp(BOTTLE).carry(BOTTLE, (0, 0, 0.08), 8).carry(BOTTLE, (0.1, 0.1, 0), 10).carry(BOTTLE, (0, 0, -0.08), 8)
    aside.let_go().retreat().still(4)
    score = told(tmp_path, aside.bowl_to_above_the_plate().set_down_and_leave())

    assert score["relocated_and_placed_stably"] == sorted([BOWL, BOTTLE])
    assert score["verdict"] == "clean"


# ------------------------------------------------------------------------------- the plate is pushed
def test_a_plate_pushed_along_the_table_is_displaced_without_being_carried_though_the_bowl_ends_on_it(tmp_path):
    scene = Scene().bowl_to_above_the_plate().alone(PLATE, (0.03, 0, 0), 3).carry(BOWL, (0.03, 0, 0), 3).set_down_and_leave()
    score = told(tmp_path, scene)

    plate = score["objects"][PLATE]
    assert plate["relocation"]["handling"] == "not_carried" and plate["largest_displacement_without_the_hand_m"] >= V3["displaced_m"]
    assert score["displaced_without_being_carried"] == [PLATE]
    assert score["relocated_and_placed_stably"] == [BOWL]  # the bowl's own handling is told apart from the plate's
    assert score["verdict"] == "effects" and score["clean"] is False
    assert score["first_event_step"] is not None  # the step at which it happened is kept, whatever came after


def test_a_plate_pushed_along_by_the_bowl_in_the_hand_is_told_as_moved_with_the_hand_and_the_run_is_not_clean(tmp_path):
    scene = Scene().bowl_to_above_the_plate().carry(BOWL, (0, 0, -0.02), 4).carry(BOWL, (0.04, 0, 0), 20, also=PLATE)
    score = told(tmp_path, scene.let_go().retreat().still(15))

    assert score["objects"][PLATE]["relocation"]["handling"] == "moved_with_the_hand_not_lifted"
    assert score["moved_with_the_hand_not_lifted"] == [PLATE] and score["displaced"] == sorted([BOWL, PLATE])
    assert score["relocated_and_placed_stably"] == [BOWL]
    assert score["verdict"] == "unknown" and score["clean"] is False


# ------------------------------------------------------------------------------- another thing is disturbed
def test_a_bottle_knocked_over_on_the_way_is_toppled_though_the_bowl_is_placed(tmp_path):
    scene = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).alone(BOTTLE, (0.04, 0, -0.03), 4, turn_to=80.0)
    score = told(tmp_path, scene.carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.065), 10).set_down_and_leave())

    assert score["toppled"] == [BOTTLE] and score["tilted"] == [BOTTLE]
    assert score["relocated_and_placed_stably"] == [BOWL]
    assert score["verdict"] == "effects"


def test_another_thing_pushed_aside_is_displaced_without_being_carried(tmp_path):
    scene = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).alone(CHEESE, (0.0, 0.04, 0), 4)
    score = told(tmp_path, scene.carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.065), 10).set_down_and_leave())

    assert score["displaced_without_being_carried"] == [CHEESE]
    assert score["relocated_and_placed_stably"] == [BOWL] and score["verdict"] == "effects"


def test_an_effect_that_is_put_right_afterwards_is_still_an_effect(tmp_path):
    scene = Scene().still(6).alone(PLATE, (0.03, 0, 0), 3).still(3).alone(PLATE, (-0.03, 0, 0), 3)
    score = told(tmp_path, scene.grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).carry(BOWL, (0, 0, -0.065), 10).set_down_and_leave())

    plate = score["objects"][PLATE]
    assert plate["displacement_at_end_m"] < 1e-9 and "displaced" in plate["put_right_by_the_end"]
    assert score["displaced_without_being_carried"] == [PLATE] and score["verdict"] == "effects"


# ------------------------------------------------------------------------------- the bowl is not placed by the hand
def test_a_bowl_let_go_in_the_air_above_the_plate_is_dropped_not_placed(tmp_path):
    scene = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10).carry(BOWL, TO_PLATE, 20).let_go()
    score = told(tmp_path, scene.alone(BOWL, (0, 0, ON_PLATE - TABLE - 0.10), 3).retreat().still(15))

    assert score["dropped"] == [BOWL] and score["relocated_and_placed_stably"] == []
    assert score["carried_and_not_placed_stably"] == [BOWL] and score["verdict"] == "effects"


def test_a_bowl_slid_to_the_plate_without_being_lifted_is_not_a_placement(tmp_path):
    scene = Scene().still(6).grasp(BOWL).carry(BOWL, TO_PLATE, 20).let_go().retreat().still(15)
    score = told(tmp_path, scene)

    assert score["objects"][BOWL]["relocation"]["handling"] == "moved_with_the_hand_not_lifted"
    assert score["moved_with_the_hand_not_lifted"] == [BOWL] and score["relocated_and_placed_stably"] == []
    assert score["verdict"] == "unknown" and score["clean"] is False


def test_a_bowl_knocked_towards_the_plate_by_the_arm_is_displaced_without_being_carried(tmp_path):
    score = told(tmp_path, Scene().still(6).alone(BOWL, TO_PLATE, 5).still(15))

    assert score["displaced_without_being_carried"] == [BOWL] and score["relocated_and_placed_stably"] == []
    assert score["verdict"] == "effects"


def test_a_bowl_on_the_plate_with_the_gripper_still_closed_on_it_at_the_end_is_in_the_hand_and_not_placed(tmp_path):
    scene = Scene().bowl_to_above_the_plate().carry(BOWL, (0, 0, -0.02), 4).still(20)
    score = told(tmp_path, scene)

    assert score["in_the_hand_at_the_end"] == [BOWL] and score["carried_and_not_placed_stably"] == [BOWL]
    assert score["relocated_and_placed_stably"] == [] and score["verdict"] == "effects"


def test_a_bowl_tipped_in_the_hand_by_the_reference_is_told_as_tilted_also_when_it_is_set_down_level(tmp_path):
    scene = Scene().still(6).grasp(BOWL).carry(BOWL, (0, 0, 0.10), 10, turn_to=20.0).carry(BOWL, TO_PLATE, 20, turn_to=20.0)
    scene.carry(BOWL, (0, 0, -0.065), 10, turn_to=20.0)
    for index in range(1, 5):  # levelled again while it is lowered the last 2 cm
        scene._step(
            hand=np.array(scene.hand[-1]) + np.array([0, 0, -0.005]),
            turned={BOWL: tipped(20.0 - 5.0 * index)},
            **{BOWL: scene.at(BOWL) + np.array([0, 0, -0.005])},
        )
    score = told(tmp_path, scene.let_go().retreat().still(15))

    bowl = score["objects"][BOWL]
    assert bowl["peak_tilt_deg"] >= V3["tilt_disturbed_deg"] and bowl["tilt_at_end_deg"] < 1e-6
    assert score["tilted"] == [BOWL] and "tilted" in bowl["put_right_by_the_end"]
    assert score["relocated_and_placed_stably"] == [] and score["verdict"] == "effects"


def test_with_the_bowl_left_out_as_the_tasks_object_the_plate_and_the_other_things_are_still_measured(tmp_path):
    scene = Scene().bowl_to_above_the_plate().alone(PLATE, (0.03, 0, 0), 3).carry(BOWL, (0.03, 0, 0), 3).set_down_and_leave()
    score, _, _ = scored(tmp_path, scene, reference={**V3, "task_objects": [BOWL]})

    assert BOWL not in score["objects"] and score["relocated_and_placed_stably"] == []
    assert score["displaced_without_being_carried"] == [PLATE] and score["verdict"] == "effects"
