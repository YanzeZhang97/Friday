"""A registered fault of an interface says what it silences (framework 0.24.0): plans alone, or plans and checks.

The user's instruction of 2026-11-22 to Agent B (PROJECT.md D64): "register a case that genuinely exercises the
planner after a skill returns with the object still held". The two kinds of fault were registered when the planner
that checks collisions had one request, the plan it searches for. Framework 0.23.0 gave it a second, the check of a
path a program proposes, which the faults registered so far leave alone. A fault registered with ``silences``
``plans_and_checks`` gives no answer to either: a skill then cannot check its way out of the situation. A file
without the entry is the fault it was. The client under test is the real one on a stand-in session. Nothing here is
a robot task.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from cap_harness.contracts import Pose

from friday_agent.interface_fault import SILENCES, InterfaceFault, InterfaceFaultSpec, load_spec
from test_check_motion import free, line
from test_motion import BOTTLE, Session, context, planned, provider, scene, state

AWAY = {"kind": "checking_planner_silent_once_carried_away", "until": "end_of_skill", "wait_s": 0.5, "away_m": 0.05, "note": "for a test"}
FIRST = {"kind": "checking_planner_silent_while_carrying", "until": "end_of_skill", "wait_s": 0.5, "note": "for a test"}
BOTH = "plans_and_checks"
ORIGIN, PLACE = (0.46, -0.05, 0.27), (0.61, 0.25, 0.27)


def fault(mapping) -> InterfaceFault:
    return InterfaceFault(InterfaceFaultSpec.from_mapping(mapping), sleep=lambda seconds: None)


def at(position) -> object:
    held = state()
    names = ("base_frame", "joint_positions", "joint_velocities", "joint_names", "gripper_positions", "embodiment")
    pose = Pose(position=np.array(position, dtype=np.float64), quaternion_wxyz=np.array([0.0, 1.0, 0.0, 0.0]), frame="robot_base")
    return type(held)(**{name: getattr(held, name) for name in names}, end_effector_poses={"primary": pose})


# ------------------------------------------------------------------------- what is registered
def test_a_fault_without_the_entry_silences_plans_and_is_written_as_it_always_was(tmp_path):
    for mapping in (FIRST, AWAY):
        spec = InterfaceFaultSpec.from_mapping(mapping)
        assert spec.silences == "plans" and spec.to_mapping() == mapping  # no entry is added to a file registered before
    path = tmp_path / "fault.json"
    path.write_text(json.dumps(AWAY))
    assert load_spec(path).silences == "plans"


def test_a_fault_can_be_registered_to_silence_checks_as_well_and_says_so(tmp_path):
    assert SILENCES == ("plans", "plans_and_checks")
    for mapping in (FIRST, AWAY):
        spec = InterfaceFaultSpec.from_mapping({**mapping, "silences": BOTH})
        assert spec.silences == BOTH and spec.to_mapping() == {**mapping, "silences": BOTH}
    with pytest.raises(ValueError, match="silences is one of"):
        InterfaceFaultSpec.from_mapping({**AWAY, "silences": "checks"})
    with pytest.raises(ValueError, match="exactly"):
        InterfaceFaultSpec.from_mapping({**AWAY, "silences": BOTH, "more": 1})


# ------------------------------------------------------------------------- what it does to a check
def test_a_check_is_a_request_like_a_plan_for_a_fault_that_silences_both():
    one = fault({**AWAY, "silences": BOTH})
    one.note({"kind": "step_start", "index": 0, "skill": "relocate"})

    assert one.silent(carried=True, hand=ORIGIN, request="check") is False  # the first carried request of the skill: fixes the place
    assert one.silent(carried=True, hand=(0.47, -0.05, 0.30), request="check") is False  # not yet carried away
    assert one.silent(carried=True, hand=PLACE, request="check") is True  # carried away: a check starts the fault
    assert one.silent(carried=True, hand=PLACE, request="plan") is True
    assert one.silent(carried=False, hand=PLACE, request="check") is False  # nothing carried: answered as ever
    told = one.told()
    assert told["started"]["request"] == 3 and told["requests"] == 5 and told["silenced"] == 2 and told["checks"] == 4

    one.note({"kind": "step", "index": 0, "skill": "relocate", "judgement": "failed"})  # the skill has ended and been judged
    assert one.silent(carried=True, hand=PLACE, request="check") is False and one.silent(carried=True, hand=PLACE, request="plan") is False


def test_the_same_requests_under_a_fault_that_silences_plans_alone_leave_every_check_answered():
    one = fault(AWAY)
    one.note({"kind": "step_start", "index": 0, "skill": "relocate"})

    assert one.silent(carried=True, hand=ORIGIN, request="check") is False  # counted apart: it does not fix the place
    assert one.silent(carried=True, hand=PLACE, request="plan") is False  # so this plan is the first carried request, and is answered
    assert one.silent(carried=True, hand=PLACE, request="check") is False
    told = one.told()
    assert told["started"] is None and told["requests"] == 1 and told["silenced"] == 0 and told["checks"] == 2


def test_the_first_kind_silences_a_check_from_the_first_carried_request_when_it_is_registered_so():
    one = fault({**FIRST, "silences": BOTH})
    one.note({"kind": "step_start", "index": 2, "skill": "relocate"})

    assert one.silent(carried=True, request="check") is True and one.silent(carried=True, request="plan") is True
    assert one.told()["started"] == {"request": 1, "step": 2, "skill": "relocate"}


# ------------------------------------------------------------------------- through the client
def test_a_silenced_check_is_not_sent_and_reaches_the_caller_as_no_answer():
    slept: list[float] = []
    session = Session(planned(), free(12))
    asking = provider(session)
    asking.fault = InterfaceFault(InterfaceFaultSpec.from_mapping({**AWAY, "silences": BOTH}), sleep=slept.append)
    asking.fault.note({"kind": "step_start", "index": 0, "skill": "relocate"})

    with asking.extended(carried=[BOTTLE]):
        first = asking.plan_to_pose(at(ORIGIN), at(ORIGIN).end_effector_poses["primary"], scene=scene(), context=context())
        silenced = asking.check_path(at(PLACE), line(12), scene=scene(), context=context())
        asking.fault.note({"kind": "step", "index": 0, "skill": "relocate", "judgement": "failed"})
        afterwards = asking.check_path(at(PLACE), line(12), scene=scene(), context=context())

    assert first.ok and len(session.asked) == 2  # the silenced check was not sent
    assert (silenced["status"], silenced["kind"]) == ("unknown", "timeout") and slept == [0.5]
    assert "fault" not in json.dumps(silenced) and len(silenced["carried_spheres"]) == 4
    assert afterwards["status"] == "validated"  # after the skill the service answers again, also for a thing still in the hand
    assert asking.fault.told()["ended"] == {"step": 0, "after_requests": 2}
