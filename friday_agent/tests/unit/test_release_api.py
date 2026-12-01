"""The two tools of a checked release in the public API: ``check_release`` and ``execute_release`` (framework 0.35.0).

The user's instruction of 2026-11-30 (PROJECT.md D86): "A checked result should apply to the actual finger motion and
withdrawal the robot will execute", "The harness supplies this capability. The Actor decides which placement to propose
and what to do with a refusal or an uncertain result."

The geometry of the check has its own tests (``test_release.py``). Here the check answers what a test tells it to, on
the stand-in arm of the other tests, and what is tested is what the API makes of an answer: what it asks the check,
what it gives the program, what it sends and refuses to send, and what it writes. Nothing here is a robot task.
"""

from __future__ import annotations

import numpy as np
import pytest
from cap_harness.contracts import PlanResult
from cap_harness.errors import ErrorCode

from friday_agent import api as api_module
from friday_agent.api import MOTION_TOOLS, RELEASE_PLANNER, RELEASE_TOLERANCE_RAD, UPSTREAM_MOTION_TOOLS, FridayApi, tool_registry
from friday_agent.isolation import planner
from friday_agent.tracking import paced
from support import Rig, Scripted, events_named, run_program, says, valid_spec
from test_motion_api import events

THING = [{"shape": "cylinder", "bottom": [0.6, 0.2, 0.10], "top": [0.6, 0.2, 0.16], "radius": 0.03}]
UNDER = [{"shape": "cylinder", "bottom": [0.6, 0.2, 0.05], "top": [0.6, 0.2, 0.07], "radius": 0.1}]
DOWN, OUT = 0.10, -0.06  # rad on the first joint: the descent, and where the retreat ends


class Checker:
    """What stands in for the check: it remembers what it was asked and answers as it was told to."""

    def __init__(self, status="validated", window_from=0.5, **more):
        self.status, self.window_from, self.more = status, window_from, more
        self.asked: list[dict] = []

    def __call__(self, **asked):
        self.asked.append(asked)
        if self.status != "validated":
            return {"status": self.status, **self.more}
        points, source = paced(asked["descent"], asked["start"])
        first = int(self.window_from * (len(points) - 1))
        plan = {"descent": points, "source": source, "window": (first, len(points) - 1), "withdrawal": np.asarray(asked["withdrawal"]).copy(), "opening": float(asked["opening"])}
        return {"status": "validated", "descent_points": len(points), "release_window": [first, len(points) - 1], "support_contact_at_point": first, "clearance_m": {"opening": 0.012}, "unseen_share": 0.0, **self.more, "_plan": plan}


def opened(tmp_path, monkeypatch, checker=None, **rig_options):
    rig = Rig(tmp_path, **{"budget": 600, **rig_options})
    rig.reset()
    checker = checker if checker is not None else Checker()
    monkeypatch.setattr(api_module.release_check, "check", checker)
    return rig, rig.api(), checker


def targets(api):
    start = np.array(api.get_robot_state().joint_positions["primary"], dtype=np.float64)
    first = np.eye(7)[0]
    return start, (start + first * DOWN).tolist(), (start + first * OUT).tolist()


def test_the_check_is_asked_with_what_is_measured_and_gives_back_a_descent_to_send(tmp_path, monkeypatch):
    rig, api, checker = opened(tmp_path, monkeypatch)
    start, down, out = targets(api)
    before = rig.adapter.lifecycle.sent_steps

    checked = api.check_release(down, out, carried=THING, support=UNDER)

    (asked,) = checker.asked
    assert np.allclose(asked["start"], start) and np.allclose(asked["descent"], [down]) and np.allclose(asked["withdrawal"], [out])
    assert asked["opening"] == pytest.approx(api.get_robot_state().gripper_positions["primary"])
    assert [thing.shape for thing in asked["carried"]] == ["cylinder"] and len(asked["support"]) == 1
    assert sorted(eye.name for eye in asked["eyes"]) == ["agentview", "robot0_eye_in_hand"] and asked["eyes"][0].depth_m.shape == (2, 2)
    assert rig.adapter.lifecycle.sent_steps == before  # nothing moved
    told = checked.diagnostics["release"]
    assert isinstance(checked, PlanResult) and checked.ok and told["status"] == "validated" and "_plan" not in told
    assert checked.trajectory.planner == RELEASE_PLANNER and checked.trajectory.collision_aware and len(checked.trajectory.joint_positions) == 20 == told["descent_points"]
    assert told["duration_s"] == pytest.approx(20 * rig.adapter.control_period_s)
    (row,) = events(rig, "release_check")
    assert (row["status"], row["ok"], row["descent_targets"], row["withdrawal_targets"], row["carried"], row["support"]) == ("validated", True, 1, 1, 1, 1)
    assert row["release_window"] == [9, 19] and row["planner"] == RELEASE_PLANNER and len(row["trajectory_sha256"]) == 64 and "_plan" not in row


def test_a_refusal_and_an_answer_that_is_none_reach_the_program_as_two_things_and_issue_nothing(tmp_path, monkeypatch):
    rig, api, _ = opened(tmp_path, monkeypatch, Checker("refused", phase="opening", kind="finger_scene_collision", part="right_finger", gap_m=0.001, scene_point=[0.5, 0.0, 0.2]))
    _, down, out = targets(api)
    refused = api.check_release(down, out, carried=THING, support=UNDER)
    monkeypatch.setattr(api_module.release_check, "check", Checker("unknown", kind="unobserved", unseen_share=0.4))
    unknown = api.check_release(down, out, carried=THING, support=UNDER)

    assert refused.ok is False and refused.trajectory is None and refused.error.code is ErrorCode.PLANNING_FAILED
    assert refused.diagnostics["release"]["kind"] == "finger_scene_collision" and refused.error.details["release"]["part"] == "right_finger"
    assert unknown.ok is False and unknown.trajectory is None and unknown.error.code is ErrorCode.PROVIDER_UNAVAILABLE
    assert unknown.diagnostics["release"] == {"status": "unknown", "kind": "unobserved", "unseen_share": 0.4}
    assert [(row["status"], row["kind"], row["ok"]) for row in events(rig, "release_check")] == [("refused", "finger_scene_collision", False), ("unknown", "unobserved", False)]
    assert api.execute_release(refused).error.code is ErrorCode.INVALID_REQUEST  # there is nothing to release with


def test_a_request_that_cannot_be_checked_is_told_before_anything_is_asked(tmp_path, monkeypatch):
    rig, api, checker = opened(tmp_path, monkeypatch)
    _, down, out = targets(api)

    nothing_held = api.check_release(down, out, support=UNDER)
    no_such_shape = api.check_release(down, out, carried=[{"shape": "box"}])
    too_many = api.check_release([down] * 9, out, carried=THING)
    not_joints = api.check_release([0.1, 0.2], out, carried=THING)

    for answer in (nothing_held, no_such_shape, too_many, not_joints):
        assert answer.ok is False and answer.error.code is ErrorCode.INVALID_REQUEST and answer.diagnostics["release"]["status"] == "unknown"
    assert checker.asked == [] and len(events(rig, "release_check")) == 4
    assert "carried" in nothing_held.error.message and not_joints.diagnostics["release"]["of"] == "descent"


def test_a_check_that_fails_is_an_answer_that_is_none(tmp_path, monkeypatch):
    def broken(**asked):
        raise RuntimeError("no")

    rig, api, _ = opened(tmp_path, monkeypatch, broken)
    _, down, out = targets(api)

    answer = api.check_release(down, out, carried=THING)

    assert answer.ok is False and answer.diagnostics["release"] == {"status": "unknown", "kind": "not_given"} and "RuntimeError" in answer.error.message


def test_the_descent_is_sent_like_a_checked_path_and_the_release_opens_and_retreats(tmp_path, monkeypatch):
    rig, api, _ = opened(tmp_path, monkeypatch)
    start, down, out = targets(api)
    api.close_gripper()
    checked = api.check_release(down, out, carried=THING, support=UNDER)

    lowered = api.execute_trajectory(checked.trajectory)
    released = api.execute_release(checked)

    state = api.get_robot_state()
    assert lowered.ok and released.ok
    assert np.allclose(state.joint_positions["primary"], out, atol=0.011) and state.gripper_positions["primary"] == pytest.approx(1.0)
    told = released.diagnostics["release"]
    assert told["outcome"] == "released" and told["window_point"] == 19 and told["joint_error_rad"] <= 0.01 and told["opening_steps"] > 0
    assert told["withdrawal"]["outcome"] == "followed" and told["withdrawal"]["points"] == 32  # 0.16 rad back at 0.005 rad a step
    assert released.steps_executed == told["opening_steps"] + told["withdrawal"]["steps"]
    rows = events(rig, "action_execution")[-2:]
    assert (rows[0]["action"], rows[0]["checked_path"], rows[0]["checked_by"], rows[0]["tracking"]) == ("execute_trajectory", True, "check_release", "followed")
    assert (rows[1]["action"], rows[1]["outcome"], rows[1]["checked_release"], rows[1]["checked_path"], rows[1]["tracking"]) == ("execute_release", "completed", True, False, "followed")
    assert rows[1]["steps"] == released.steps_executed
    (sent,) = events(rig, "release_execution")
    assert (sent["outcome"], sent["window_point"], sent["steps"]) == ("released", 19, released.steps_executed) and "withdrawal" in sent
    assert {row["action"] for row in rig.recorder.steps[-released.steps_executed :]} == {"execute_release"}  # one action, whatever it called underneath


def test_a_release_is_sent_only_where_its_check_holds_and_stays_unused_until_then(tmp_path, monkeypatch):
    rig, api, _ = opened(tmp_path, monkeypatch)
    start, down, out = targets(api)
    checked = api.check_release(down, out, carried=THING, support=UNDER)  # the window: the second half of the descent
    sent = rig.adapter.lifecycle.sent_steps

    early = api.execute_release(checked)  # the arm has not gone down at all

    assert early.ok is False and early.error.code is ErrorCode.STALE_PLAN and rig.adapter.lifecycle.sent_steps == sent
    told = early.error.details["release"]
    assert (told["outcome"], told["reason"], told["window_point"]) == ("refused", "arm_not_in_the_release_window", 9)
    assert told["joint_error_rad"] == pytest.approx(0.05, abs=1e-3) and told["tolerance_rad"] == RELEASE_TOLERANCE_RAD
    row = events(rig, "action_execution")[-1]
    assert (row["action"], row["outcome"], row["steps"], row["checked_release"], row["error_code"]) == ("execute_release", "failed", 0, False, "stale_plan")

    api.move_to_joints(start + np.eye(7)[0] * 0.07)  # stopped part of the way down, inside the window
    there = api.execute_release(checked)
    again = api.execute_release(checked)

    assert there.ok and there.diagnostics["release"]["window_point"] == 13
    assert again.ok is False and again.error.code is ErrorCode.INVALID_REQUEST and again.error.details["release"]["reason"] == "already_used"
    assert [row["outcome"] for row in events(rig, "release_execution")] == ["refused", "released", "refused"]


def test_a_hand_that_is_further_closed_than_it_was_checked_is_not_opened_on_that_check(tmp_path, monkeypatch):
    rig, api, _ = opened(tmp_path, monkeypatch)
    start, down, out = targets(api)
    checked = api.check_release(down, out, carried=THING)  # asked with the hand as the stand-in starts: three quarters open
    api.execute_trajectory(checked.trajectory)
    api.close_gripper()
    sent = rig.adapter.lifecycle.sent_steps

    stale = api.execute_release(checked)

    assert stale.ok is False and stale.error.code is ErrorCode.STALE_PLAN and stale.error.details["release"]["reason"] == "hand_further_closed"
    assert rig.adapter.lifecycle.sent_steps == sent


def test_only_a_validated_release_of_this_episode_is_taken(tmp_path, monkeypatch):
    rig, api, _ = opened(tmp_path, monkeypatch)
    _, down, out = targets(api)
    other_rig, other_api, _ = opened(tmp_path / "other", monkeypatch)
    foreign = other_api.check_release(targets(other_api)[1], targets(other_api)[2], carried=THING)

    for what in (foreign, foreign.trajectory, "a release", None):
        refused = api.execute_release(what)
        assert refused.ok is False and refused.error.code is ErrorCode.INVALID_REQUEST and refused.steps_executed == 0
    assert rig.adapter.lifecycle.sent_steps == rig.adapter.limits.settle_steps


def test_a_monitor_cancels_a_release_like_every_action(tmp_path, monkeypatch):
    monitor = Scripted(*[says()] * 24, says("cancel"), says())
    rig, api, _ = opened(tmp_path, monkeypatch, monitors=[(valid_spec(), monitor)])
    _, down, out = targets(api)
    checked = api.check_release(down, out, carried=THING)
    assert api.execute_trajectory(checked.trajectory).ok  # twenty control steps

    stopped = api.execute_release(checked)  # the monitor objects on the fifth step of the release

    row = events(rig, "action_execution")[-1]
    assert stopped.ok is False and stopped.error.code is ErrorCode.CANCELLED and stopped.error.details["monitor_request"]["request"] == "cancel"
    assert (row["action"], row["outcome"], row["steps"]) == ("execute_release", "cancelled", 5)
    assert api.execute_release(checked).error.details["release"]["reason"] == "already_used"  # what was left of it is not sent


def test_the_two_tools_are_public_and_told_as_what_they_are(tmp_path, monkeypatch):
    rig, api, _ = opened(tmp_path, monkeypatch)
    registry = api.register_tools(tool_registry())
    by_name = {spec.name: spec for spec in registry.all_specs(public_only=True)}

    assert by_name["check_release"].capability == "planning" and by_name["execute_release"].capability == "execution"
    assert MOTION_TOOLS == (*UPSTREAM_MOTION_TOOLS, "execute_release") == planner.MOTION_TOOLS
    assert planner.FRIDAY_TOOLS == ("check_motion", "check_release", "execute_release") and "check_release" in planner.SOLVER_TOOLS
    check, send = FridayApi.check_release.__doc__, FridayApi.execute_release.__doc__
    assert "What a check is not." in check and "`unobserved`" in check and "`release_window`" in check and "`finger_scene_collision`" in check
    assert "at most once" in send and "`stale_plan`" in send and "What tracking is not." in send
    for text in (check, send):
        assert "drawer" not in text and "bowl" not in text and "wall" not in text  # the notes name no thing of a scene
    # A program reaches them through the registry like every tool.
    _, down, out = targets(api)
    assert by_name["check_release"].function(down, out, carried=THING).ok


THROUGH_THE_SANDBOX = """
state = get_robot_state()
start = list(state.joint_positions["primary"])
down = list(start)
down[0] = down[0] + 0.05
checked = check_release(down, start, carried=[{"shape": "sphere", "center": [0.5, 0.0, 0.3], "radius": 0.03}])
told = checked.diagnostics["release"]
sent = execute_release(checked)
result = {"ok": checked.ok, "status": told["status"], "phase": told.get("phase"), "kind": told.get("kind"), "sent": sent.ok, "code": sent.error.code.value, "steps": sent.steps_executed}
"""


def test_a_program_in_its_sandbox_is_given_both_tools_and_the_real_check_answers_it(tmp_path):
    # The stand-in arm starts with every joint at zero, which the description of the real arm does not allow: the real
    # check says so, the answer crosses to the program, and a release that was not validated sends nothing.
    rig = Rig(tmp_path)

    report = run_program(rig, THROUGH_THE_SANDBOX)

    assert report.valid and report.program.ok, report.program.error
    assert dict(report.program.result) == {"ok": False, "status": "refused", "phase": "descent", "kind": "path_joint_limit", "sent": False, "code": "invalid_request", "steps": 0}
    assert [(row["status"], row["kind"]) for row in events_named(rig, "release_check")] == [("refused", "path_joint_limit")]
    assert [(row["action"], row["steps"], row["checked_release"]) for row in events_named(rig, "action_execution")] == [("execute_release", 0, False)]
