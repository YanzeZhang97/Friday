"""A second registered fault of an interface (framework 0.22.0): the planner that checks collisions gives no answer
once a carried thing has been carried away from where it was first carried.

The user's instruction of 2026-11-22 to Agent B (round 16B): "trace what happens when a skill ends with the bottle
still in the gripper" and "If the handoff never occurs, mark that capability as untested". The first kind (round 15)
is silent from the first carried request of a skill: the hand is then still over the place the thing was taken from,
and a bundle that can put the thing back there along the way it came never ends a skill holding it (round 16A). The
second kind leaves the first carried path of a skill alone and is silent from the first carried request that is made
with the hand away from where that skill first carried the thing. Like the first it is the host's, changes nothing of
the planner, and is told to a program only through the planner's answers. Nothing here is a robot task.
"""

from __future__ import annotations

import json

import pytest

from friday_agent import interface_fault
from friday_agent.interface_fault import InterfaceFault, InterfaceFaultSpec

AWAY = {"kind": "checking_planner_silent_once_carried_away", "until": "end_of_skill", "wait_s": 0.5, "away_m": 0.05, "note": "for a test"}
FIRST = {"kind": "checking_planner_silent_while_carrying", "until": "end_of_skill", "wait_s": 0.5, "note": "for a test"}
ORIGIN, LIFTED, PLACE = (0.46, -0.05, 0.13), (0.46, -0.05, 0.27), (0.61, 0.25, 0.27)


def fault(mapping=AWAY) -> InterfaceFault:
    return InterfaceFault(InterfaceFaultSpec.from_mapping(mapping), sleep=lambda seconds: None)


def start(index: int = 0, skill: str = "relocate") -> dict:
    return {"kind": "step_start", "index": index, "skill": skill, "key": "k", "binding": {}}


def end(index: int = 0, skill: str = "relocate") -> dict:
    return {"kind": "step", "index": index, "skill": skill, "key": "k", "judgement": "failed"}


# ------------------------------------------------------------------------- what is registered
def test_the_second_kind_is_registered_with_the_distance_that_counts_as_carried_away():
    spec = InterfaceFaultSpec.from_mapping(AWAY)

    assert (spec.kind, spec.until, spec.wait_s, spec.away_m) == ("checking_planner_silent_once_carried_away", "end_of_skill", 0.5, 0.05)
    assert spec.to_mapping() == AWAY
    # A fault of the first kind is the four entries it was, as every registered file of rounds 15 and 16 has them.
    assert InterfaceFaultSpec.from_mapping(FIRST).to_mapping() == FIRST and InterfaceFaultSpec.from_mapping(FIRST).away_m is None


@pytest.mark.parametrize(
    "given, words",
    [
        ({key: value for key, value in AWAY.items() if key != "away_m"}, "exactly"),
        ({**FIRST, "away_m": 0.05}, "exactly"),
        ({**AWAY, "away_m": 0.0}, "away_m"),
        ({**AWAY, "away_m": -0.1}, "away_m"),
        ({**AWAY, "away_m": True}, "away_m"),
        ({**AWAY, "away_m": float("inf")}, "away_m"),
        ({**AWAY, "away_m": 2.0}, "away_m"),
        ({**AWAY, "extra": 1}, "exactly"),
    ],
)
def test_what_is_not_a_fault_of_the_second_form_is_refused_with_the_reason(given, words):
    with pytest.raises(ValueError, match=words):
        InterfaceFaultSpec.from_mapping(given)


def test_a_registered_file_of_the_second_kind_is_read(tmp_path):
    path = tmp_path / "away.json"
    path.write_text(json.dumps(AWAY), encoding="utf-8")

    assert interface_fault.load_spec(path).away_m == 0.05


# ------------------------------------------------------------------------- when the planner is silent
def test_the_first_carried_path_of_a_skill_is_answered_and_the_planner_is_silent_once_the_thing_is_away():
    one = fault()
    one.note(start(index=0))

    assert one.silent(carried=False, hand=ORIGIN) is False  # the approach: nothing is carried
    assert one.silent(carried=True, hand=LIFTED) is False  # the carry is asked over the place the thing was taken from
    assert one.silent(carried=True, hand=LIFTED) is False  # asked again from there: still not away
    assert one.silent(carried=True, hand=PLACE) is True  # the way down, asked with the thing carried away
    assert one.silent(carried=True, hand=LIFTED) is True  # once started it holds wherever the hand is
    assert one.silent(carried=False, hand=PLACE) is False  # a request that carries nothing is answered as ever
    told = one.told()
    assert told["started"] == {"request": 4, "step": 0, "skill": "relocate", "hand_away_m": 0.3354}
    assert told["first_carried_at"] == [0.46, -0.05, 0.27] and (told["requests"], told["silenced"], told["ended"]) == (6, 2, None)


def test_a_lift_straight_up_is_not_away_whatever_its_height():
    one = fault()
    one.note(start())

    assert one.silent(carried=True, hand=ORIGIN) is False  # asked at the grasp height
    assert one.silent(carried=True, hand=(0.46, -0.05, 0.60)) is False  # and far above it: the distance is horizontal
    assert one.silent(carried=True, hand=(0.46 + 0.049, -0.05, 0.27)) is False  # within the registered distance
    assert one.silent(carried=True, hand=(0.46 + 0.051, -0.05, 0.27)) is True


def test_a_request_whose_start_is_not_told_does_not_start_it_and_is_silent_once_it_started():
    one = fault()
    one.note(start())

    assert one.silent(carried=True, hand=None) is False  # no reference is taken from a request that tells no hand
    assert one.silent(carried=True, hand=LIFTED) is False
    assert one.silent(carried=True, hand=None) is False  # where the hand is is not known: not known to be away
    assert one.silent(carried=True, hand=PLACE) is True
    assert one.silent(carried=True, hand=None) is True


def test_until_the_end_of_the_skill_the_next_search_and_the_next_skill_are_answered_wherever_the_hand_is():
    one = fault()
    one.note(start(index=0))
    one.silent(carried=True, hand=LIFTED)
    assert one.silent(carried=True, hand=PLACE) is True
    one.note(end(index=0))

    assert one.silent(carried=True, hand=PLACE) is False  # the validation of the next search, the thing still in the hand
    one.note(start(index=1, skill="set_down"))
    assert one.silent(carried=True, hand=PLACE) is False  # and the next skill, which starts with the thing away
    assert one.silent(carried=True, hand=ORIGIN) is False
    assert one.told()["ended"] == {"step": 0, "after_requests": 2} and one.told()["silenced"] == 1


def test_a_skill_that_ends_before_the_thing_is_away_starts_nothing_and_the_next_skill_has_its_own_reference():
    one = fault()
    one.note(start(index=0))
    assert one.silent(carried=True, hand=LIFTED) is False
    one.note(end(index=0))
    one.note(start(index=1, skill="set_down"))

    assert one.silent(carried=True, hand=PLACE) is False  # the first carried request of this skill: its own reference
    assert one.silent(carried=True, hand=LIFTED) is True  # away from where this skill first carried the thing
    assert one.told()["started"]["step"] == 1 and one.told()["first_carried_at"] == [0.61, 0.25, 0.27]


def test_no_skill_executing_starts_nothing_and_a_reset_forgets_the_reference():
    one = fault({**AWAY, "until": "end_of_episode"})

    assert one.silent(carried=True, hand=LIFTED) is False and one.silent(carried=True, hand=PLACE) is False  # a validation: no skill executes
    one.note(start())
    one.silent(carried=True, hand=LIFTED)
    assert one.silent(carried=True, hand=PLACE) is True
    one.note(end())
    assert one.silent(carried=True, hand=PLACE) is True  # to the end of the episode
    one.start_episode()
    assert one.told() == {"started": None, "ended": None, "requests": 0, "silenced": 0, "first_carried_at": None}


def test_the_first_kind_is_what_it_was_and_takes_no_notice_of_the_hand():
    one = fault(FIRST)
    one.note(start())

    assert one.silent(carried=True, hand=LIFTED) is True and one.silent(carried=True) is True
    assert one.told() == {"started": {"request": 1, "step": 0, "skill": "relocate"}, "ended": None, "requests": 2, "silenced": 2}
