"""Contract, plan section 9.2, row "checks and cancellation inside a long action".

A public anomaly on the k-th step of an action cancels that action: the rest
of its commands is not sent. A recovery is a new action and passes the gate
again. What was already done, and the last observation, are kept.

Each kind of control loop that upstream has is exercised from program text:
a trajectory, a joint servo, the gripper, and going home.
"""

from __future__ import annotations

import pytest

from contract_sources import (
    LONG_ACTIONS,
    RECOVERY_ACTIONS,
    STEP_ANOMALY_MONITOR,
    STEPS_BEFORE,
    long_action_program,
)
from friday_agent.monitor_source import declare_monitor
from support import Rig, fingerprint, run_program, spec_for

NAME = "joint_progress"
SETTLE = 2
K = 3
NEVER = 999
RECOVERY_ASKED = {"request": "recover", "monitor": NAME, "recovery": "retreat_and_retry"}


def _episode(tmp_path, kind, *, at_step=K, **rig_options):
    spec = spec_for({"action": kind, "at_step": at_step})
    rig = Rig(tmp_path, monitors=((spec, declare_monitor(STEP_ANOMALY_MONITOR)),), **rig_options)
    report = run_program(rig, long_action_program(kind))
    assert report.valid and report.program.ok, report.program.error
    return rig, report, dict(report.program.result)


def _steps_of(rig, action):
    return [row for row in rig.recorder.steps if row["action"] == action]


@pytest.mark.parametrize("kind", LONG_ACTIONS)
def test_an_anomaly_on_the_kth_step_cancels_the_action_and_the_rest_is_not_sent(tmp_path, kind):
    whole_rig, _, whole = _episode(tmp_path, kind, at_step=NEVER)
    rig, report, told = _episode(tmp_path, kind)
    before = SETTLE + STEPS_BEFORE[kind]

    # Left alone, the action is longer than k steps and no recovery is tried.
    assert whole["long"]["ok"] and whole["recovery"] is None
    assert len(_steps_of(whole_rig, kind)) == whole["long"]["steps"] > K

    # The step on which the monitor objected was sent; the next one was not.
    long = dict(told["long"])
    assert (long["ok"], long["steps"], long["code"], long["truncated"]) == (False, K, "cancelled", False)
    assert long["reason"] == "recover:retreat_and_retry"
    assert dict(long["asked"]) == {**RECOVERY_ASKED, "granted": True}
    assert len(_steps_of(rig, kind)) == K
    recovery = dict(told["recovery"])
    assert len(rig.env.actions) == before + K + recovery["steps"]
    assert fingerprint(rig.env.actions[: before + K]) == fingerprint(whole_rig.env.actions[: before + K])

    # What was done is kept: the same k steps as without the anomaly, and the observation of the last of them.
    kept, reference = _steps_of(rig, kind), _steps_of(whole_rig, kind)[:K]
    assert fingerprint(kept) == fingerprint(reference)
    assert told["last_time"] == kept[-1]["time_s"]

    # The recovery is a new action: it passed the gate, was charged, and is named in the public record.
    assert recovery["ok"] and recovery["steps"] >= 1
    after = rig.recorder.steps[STEPS_BEFORE[kind] + K :]
    assert [row["action"] for row in after] == [RECOVERY_ACTIONS[kind]] * recovery["steps"]
    assert report.sealed == {
        "termination_reason": "program_end",
        "declaration": "unknown",
        "charged_steps": before + K + recovery["steps"],
        "sent_steps": before + K + recovery["steps"],
        "recoveries_used": 1,
    }
    lifecycle = rig.adapter.lifecycle.events
    assert [event["event"] for event in lifecycle] == ["recovery_granted", "cancel_action", "terminate_episode"]
    assert (lifecycle[0]["entry"], lifecycle[0]["step"]) == ("retreat_and_retry", before + K)
    assert (lifecycle[1]["actions"], lifecycle[1]["reason"]) == ([kind], "recover:retreat_and_retry")


@pytest.mark.parametrize("kind", LONG_ACTIONS)
def test_a_recovery_that_is_not_granted_ends_the_episode_and_a_new_action_sends_nothing(tmp_path, kind):
    rig, report, told = _episode(tmp_path, kind, max_recoveries=0)
    before = SETTLE + STEPS_BEFORE[kind]

    long = dict(told["long"])
    assert (long["ok"], long["steps"], long["code"], long["truncated"]) == (False, K, "truncated", True)
    assert long["reason"] == "recovery_budget"
    assert dict(long["asked"]) == {**RECOVERY_ASKED, "granted": False}
    assert dict(told["recovery"]) == {
        "ok": False,
        "steps": 0,
        "truncated": True,
        "code": "truncated",
        "reason": "recovery_budget",
        "asked": {},
    }
    assert len(rig.env.actions) == before + K
    assert (report.sealed["termination_reason"], report.sealed["recoveries_used"]) == ("recovery_budget", 0)


def test_a_granted_recovery_gets_no_step_beyond_the_budget(tmp_path):
    """Granted is not exempt: the new action is charged like every other one."""
    kind = "move_to_joints"
    rig, report, told = _episode(tmp_path, kind, budget=SETTLE + K + 1)

    assert dict(told["long"])["code"] == "cancelled"
    recovery = dict(told["recovery"])
    # Back from 0.0375 rad takes three steps; one was left.
    assert (recovery["ok"], recovery["steps"], recovery["code"], recovery["reason"]) == (
        False,
        1,
        "truncated",
        "step_budget",
    )
    assert len(rig.env.actions) == SETTLE + K + 1
    assert (report.sealed["termination_reason"], report.sealed["recoveries_used"]) == ("step_budget", 1)
