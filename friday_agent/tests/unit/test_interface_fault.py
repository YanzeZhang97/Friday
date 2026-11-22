"""A registered fault of an interface: the planner that checks collisions gives no answer while a thing is carried.

The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61): "We need to establish whether the agent can
handle an unsuccessful or partially completed skill without losing track of the actual execution state", "Use a small
set that exercises the relevant failure branch", "Keep the current collision model fixed for this learning
comparison". A fault of the interface makes a skill end with the thing still in the hand on any start, and changes
nothing of the planner: a request that is not silenced is the one the client sent before. It is the host's, like a
perturbation of the scene: a program learns of it only through what the planner's answers say.
"""

from __future__ import annotations

import json

import pytest

from friday_agent import interface_fault
from friday_agent.interface_fault import InterfaceFault, InterfaceFaultSpec

SKILL = {"kind": "checking_planner_silent_while_carrying", "until": "end_of_skill", "wait_s": 0.5, "note": "for a test"}
EPISODE = {**SKILL, "until": "end_of_episode"}


def fault(mapping=SKILL, slept=None) -> InterfaceFault:
    return InterfaceFault(InterfaceFaultSpec.from_mapping(mapping), sleep=(slept.append if slept is not None else (lambda seconds: None)))


def start(index: int = 0, skill: str = "relocate") -> dict:
    return {"kind": "step_start", "index": index, "skill": skill, "key": "k", "binding": {}}


def end(index: int = 0, skill: str = "relocate") -> dict:
    return {"kind": "step", "index": index, "skill": skill, "key": "k", "judgement": "failed"}


# ------------------------------------------------------------------------- what is registered
def test_a_fault_is_exactly_its_kind_when_it_ends_how_long_the_host_waits_and_what_it_is_for():
    spec = InterfaceFaultSpec.from_mapping(SKILL)

    assert (spec.kind, spec.until, spec.wait_s) == ("checking_planner_silent_while_carrying", "end_of_skill", 0.5)
    assert spec.to_mapping() == SKILL


@pytest.mark.parametrize(
    "given, words",
    [
        ("a text", "exactly"),
        ({**SKILL, "extra": 1}, "exactly"),
        ({key: value for key, value in SKILL.items() if key != "until"}, "exactly"),
        ({**SKILL, "kind": "planner_slow"}, "kind"),
        ({**SKILL, "until": "tomorrow"}, "until"),
        ({**SKILL, "wait_s": -1}, "wait_s"),
        ({**SKILL, "wait_s": float("nan")}, "wait_s"),
        ({**SKILL, "wait_s": True}, "wait_s"),
        ({**SKILL, "wait_s": 120.0}, "wait_s"),
        ({**SKILL, "note": " "}, "what it is for"),
    ],
)
def test_what_is_not_a_fault_of_that_form_is_refused_with_the_reason(given, words):
    with pytest.raises(ValueError, match=words):
        InterfaceFaultSpec.from_mapping(given)


def test_a_registered_file_is_read_and_a_file_that_is_not_one_is_refused(tmp_path):
    good, bad, broken = tmp_path / "good.json", tmp_path / "bad.json", tmp_path / "broken.json"
    good.write_text(json.dumps(EPISODE), encoding="utf-8")
    bad.write_text(json.dumps({"kind": "carried_object_set_down"}), encoding="utf-8")
    broken.write_text("{", encoding="utf-8")

    assert interface_fault.load_spec(good).until == "end_of_episode"
    with pytest.raises(ValueError, match="exactly"):
        interface_fault.load_spec(bad)
    with pytest.raises(ValueError, match="not JSON"):
        interface_fault.load_spec(broken)


# ------------------------------------------------------------------------- when the planner is silent
def test_nothing_is_silenced_before_a_thing_is_carried_while_a_skill_is_executed():
    one = fault()

    assert one.silent(carried=False) is False  # the first observation, a search: nothing is carried
    assert one.silent(carried=True) is False  # a validation asks for a later state with a thing in the hand: no skill executes
    one.note(start())
    assert one.silent(carried=False) is False  # the approach of the skill: the hand is empty
    assert one.told() == {"started": None, "ended": None, "requests": 3, "silenced": 0}


def test_from_the_first_carried_request_of_an_executing_skill_every_carried_request_of_that_skill_is_silent():
    slept: list[float] = []
    one = fault(slept=slept)
    one.note(start(index=0, skill="relocate"))
    one.silent(carried=False)

    assert one.silent(carried=True) is True and one.silent(carried=True) is True
    assert one.silent(carried=False) is False  # a request that carries nothing is answered as ever
    assert slept == []  # asking whether it is silent does not wait; the client waits when it leaves the request unsent
    assert one.told() == {"started": {"request": 2, "step": 0, "skill": "relocate"}, "ended": None, "requests": 4, "silenced": 2}


def test_until_the_end_of_the_skill_the_planner_answers_again_once_that_skill_was_judged():
    one = fault(SKILL)
    one.note(start(index=1, skill="relocate"))
    assert one.silent(carried=True) is True
    one.note(end(index=0))  # the note of another step ends nothing
    assert one.silent(carried=True) is True
    one.note(end(index=1))

    assert one.silent(carried=True) is False  # the validation of the next search
    one.note(start(index=2, skill="set_down"))
    assert one.silent(carried=True) is False  # and the next skill: it does not start again
    assert one.told() == {"started": {"request": 1, "step": 1, "skill": "relocate"}, "ended": {"step": 1, "after_requests": 2}, "requests": 4, "silenced": 2}


def test_until_the_end_of_the_episode_the_planner_stays_silent_for_whatever_is_carried_in_every_phase():
    one = fault(EPISODE)
    one.note(start(index=0))
    assert one.silent(carried=True) is True
    one.note(end(index=0))

    assert one.silent(carried=True) is True  # the validation of the next search
    assert one.silent(carried=False) is False
    one.note(start(index=1, skill="grasp_handle"))
    assert one.silent(carried=True) is True
    assert one.told()["ended"] is None and one.told()["silenced"] == 3


def test_a_reset_starts_it_anew_and_the_wait_is_the_registered_one():
    slept: list[float] = []
    one = fault(EPISODE, slept=slept)
    one.note(start())
    assert one.silent(carried=True) is True
    one.wait()
    one.start_episode()

    assert slept == [0.5]
    assert one.told() == {"started": None, "ended": None, "requests": 0, "silenced": 0}
    assert one.silent(carried=True) is False  # no skill is executing after the reset


def test_notes_that_are_not_of_the_planners_form_change_nothing():
    one = fault()
    for row in (None, "step_start", {"kind": "search"}, {"kind": "step_start"}, {"kind": "step_start", "index": "0"}, {"kind": "step", "index": None}):
        one.note(row)

    assert one.silent(carried=True) is False


# ------------------------------------------------------------------------- registered cases
def test_a_situation_can_be_registered_with_a_fault_of_an_interface_and_its_cases_carry_it(tmp_path):
    import hashlib

    from friday_agent import skill_round

    host_only = tmp_path / "host_only"
    spec = tmp_path / "quiet.json"
    spec.write_text(json.dumps(SKILL), encoding="utf-8")
    digest = hashlib.sha256(spec.read_bytes()).hexdigest()

    told = skill_round.register_cases(
        host_only,
        "round-15",
        situations={
            "quiet": {"variation": "the suite's own scene", "intent": "a skill that ends with the thing in the hand", "scene": None, "interface_fault": str(spec)},
            "plain": {"variation": "the suite's own scene", "intent": "retention", "scene": None},
        },
        cases={"f-quiet": {"situation": "quiet", "seed": 3, "group": "validation"}, "n-1": {"situation": "plain", "seed": 9, "group": "validation"}},
        by="Agent A",
        note="before any episode of the round",
    )

    assert told["situations"]["quiet"]["interface_fault"] == str(spec) and told["situations"]["quiet"]["interface_fault_sha256"] == digest
    assert "interface_fault" not in told["situations"]["plain"]
    start = skill_round.case_start(host_only, "round-15", "f-quiet", groups=("validation",))["start"]
    assert start == {"seed": 3, "interface_fault": spec, "interface_fault_sha256": digest, "interface_fault_label": "quiet"}
    assert skill_round.case_start(host_only, "round-15", "n-1", groups=("validation",))["start"] == {"seed": 9}
    spec.write_text(json.dumps({**SKILL, "kind": "planner_slow"}), encoding="utf-8")
    with pytest.raises(ValueError, match="kind"):
        skill_round.register_cases(
            host_only, "round-16", situations={"quiet": {"variation": "v", "intent": "i", "scene": None, "interface_fault": str(spec)}}, cases={}, by="A", note="n"
        )
