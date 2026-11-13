"""Monitors loaded from source text through upstream's restricted executor."""

from __future__ import annotations

import dataclasses

import pytest

from friday_agent import versions
from friday_agent.monitor_source import LoadedMonitor, load_monitor
from friday_agent.monitoring import MonitorRunner, ShortTermState
from support import Rig, joint_action, joints, valid_spec

SOURCE = """
import math

def angle(public_observation):
    return float(public_observation["inputs"]["robot.joint_positions"][0])

def monitor(public_observation, action_intent, public_receipt, short_term_state):
    count = short_term_state.values.get("frames", 0) + (1 if math.fabs(angle(public_observation)) >= 0.5 else 0)
    short_term_state.values["frames"] = count
    reached = count >= 3
    return {
        "goal_status": "supported" if reached else "not_supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "declare_done" if reached else "continue",
    }
"""


def _observation(angle: float) -> dict:
    return {"inputs": {"robot.joint_positions": [angle]}}


def test_a_loaded_monitor_runs_the_function_of_its_source():
    monitor = load_monitor(SOURCE)
    state = ShortTermState(window_steps=4)
    outputs = [monitor(_observation(angle), {}, {}, state) for angle in (0.1, 0.6, -0.7, 0.8)]
    assert [output["request"] for output in outputs] == ["continue", "continue", "continue", "declare_done"]
    assert state.values == {"frames": 3}


def test_a_loaded_monitor_carries_its_source_and_the_hash_of_it():
    monitor = load_monitor(SOURCE)
    assert isinstance(monitor, LoadedMonitor)
    assert monitor.source == SOURCE
    assert monitor.code_hash == versions.text_hash(SOURCE)
    with pytest.raises(dataclasses.FrozenInstanceError):
        monitor.source = "def monitor(a, b, c, d):\n    return {}\n"


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("", "non-empty"),
        ("   \n", "non-empty"),
        ("x = 1\n", "define a function named monitor"),
        ("monitor = 3\n", "define a function named monitor"),
        ("def monitor(observation):\n    return {}\n", "four positional arguments"),
        ("import os\ndef monitor(a, b, c, d):\n    return {}\n", "rejected"),
        ("def _helper():\n    return 1\ndef monitor(a, b, c, d):\n    return {'v': _helper()}\n", "rejected"),
        ("def monitor(a, b, c, d):\n    return a.__class__\n", "rejected"),
        ("def monitor(a, b, c, d):\n    return {}\nraise ValueError('at load')\n", "ValueError: at load"),
    ],
    ids=["empty", "blank", "no-monitor", "not-a-function", "arity", "import", "private", "dunder", "raises-at-load"],
)
def test_a_source_that_does_not_give_a_monitor_is_refused(source, message):
    with pytest.raises(ValueError, match=message):
        load_monitor(source)


@pytest.mark.parametrize(
    ("call", "name"),
    [("get_observation()", "get_observation"), ("open('/etc/hostname').read()", "open"), ("isinstance(1, int)", "isinstance")],
    ids=["tool", "file", "builtin-not-given"],
)
def test_a_monitor_has_neither_a_tool_of_the_program_nor_a_file_nor_a_name_it_was_not_given(call, name):
    """Its judgement comes from the declared public inputs: a source that reaches for more is refused,
    before anything of it runs, and is told which name it does not have and which names it has."""
    source = (
        "def monitor(public_observation, action_intent, public_receipt, short_term_state):\n"
        f"    {call}\n"
        "    return {}\n"
    )
    with pytest.raises(ValueError, match=f"reads names that nothing gives it: {name}\\.") as refused:
        load_monitor(source)
    assert "abs, all, any" in str(refused.value)


def test_a_monitor_that_fails_at_a_call_is_unknown_and_its_error_is_told_with_its_line():
    source = (
        "def monitor(public_observation, action_intent, public_receipt, short_term_state):\n"
        "    inputs = public_observation['inputs']\n"
        "    return {'goal_status': inputs['not.declared']}\n"
    )
    runner = MonitorRunner(valid_spec(), load_monitor(source))
    update = runner.update(
        inputs=joints(0.6, 0.05), action_intent={}, receipt={}, decision_time=0.05, step_index=1
    )
    assert update.goal_status == "unknown"
    assert update.request == "continue"
    assert update.validity["reasons"] == ("monitor_error:KeyError",)
    assert update.validity["error"] == {"type": "KeyError", "message": "'not.declared'", "line": 3}
    assert update.to_mapping()["validity"] == {
        "valid": False,
        "reasons": ["monitor_error:KeyError"],
        "error": {"type": "KeyError", "message": "'not.declared'", "line": 3},
    }


def test_a_fresh_copy_does_not_share_what_the_source_keeps_between_calls():
    """Module-level names of the source would otherwise outlive the episode."""
    source = (
        "seen = []\n"
        "def monitor(public_observation, action_intent, public_receipt, short_term_state):\n"
        "    seen.append(1)\n"
        "    return {'calls': len(seen)}\n"
    )
    monitor = load_monitor(source)
    assert [monitor({}, {}, {}, None)["calls"] for _ in range(3)] == [1, 2, 3]
    fresh = monitor.fresh()
    assert fresh.code_hash == monitor.code_hash and fresh.source == monitor.source
    assert fresh({}, {}, {}, None)["calls"] == 1
    assert monitor({}, {}, {}, None)["calls"] == 4


# --------------------------------------------------------- on the gated adapter
def test_the_adapter_tells_which_monitors_it_was_given(tmp_path):
    spec, monitor = valid_spec(), load_monitor(SOURCE)
    rig = Rig(tmp_path, monitors=((spec, monitor),))
    assert rig.adapter.monitors == ((spec, monitor),)


def test_a_loaded_monitor_keeps_nothing_from_one_episode_to_the_next(tmp_path):
    source = (
        "seen = []\n"
        "def monitor(public_observation, action_intent, public_receipt, short_term_state):\n"
        "    seen.append(1)\n"
        "    return {'goal_status': 'not_supported', 'progress_status': 'opening', 'deviation_events': (),\n"
        "            'evidence_refs': (str(len(seen)),), 'request': 'continue'}\n"
    )
    rig = Rig(tmp_path, monitors=((valid_spec(), load_monitor(source)),))
    for _ in range(2):
        rig.reset()
        for _ in range(3):
            assert rig.adapter.step(joint_action(rig.adapter, delta=0.01)).ok
    assert [list(row["evidence_refs"]) for row in rig.recorder.monitors] == [["1"], ["2"], ["3"]] * 2


def test_a_monitor_that_cannot_be_loaded_again_leaves_no_episode_open(tmp_path):
    class LoadsOnce:
        source = SOURCE

        def __init__(self) -> None:
            self.loads = 0

        def __call__(self, public_observation, action_intent, public_receipt, short_term_state):
            return {}

        def fresh(self):
            self.loads += 1
            if self.loads > 1:
                raise ValueError("the source can no longer be loaded")
            return self

    rig = Rig(tmp_path, monitors=((valid_spec(), LoadsOnce()),))
    rig.reset()
    earlier = rig.adapter.lifecycle

    with pytest.raises(ValueError, match="no longer be loaded"):
        rig.reset()

    # Neither a new episode nor the earlier one: nothing can be stepped.
    with pytest.raises(RuntimeError, match="no episode is open"):
        rig.adapter.lifecycle
    assert rig.env.reset_calls == 1 and not earlier.terminated
