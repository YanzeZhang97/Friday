"""The simulator's whole state is kept for the host, at the reset and at every step, and nowhere else."""

from __future__ import annotations

import hashlib

import numpy as np

from friday_agent.adapters.libero_runtime import _joint_table, _native_state
from support import Rig, joint_action


def _everything(value, found: set) -> set:
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(key)
            _everything(item, found)
    elif isinstance(value, list | tuple):
        for item in value:
            _everything(item, found)
    return found


def test_the_hosts_reset_row_holds_the_state_the_program_starts_from(tmp_path):
    rig = Rig(tmp_path, settle=2)

    rig.reset(seed=1)

    row = [row for row in rig.sink.resets if row["source"] == "episode"][0]
    state = row["sim_state"]
    assert isinstance(state, np.ndarray) and state.ndim == 1
    assert state[0] == 2 / 20.0  # after the two settle steps, not before them
    assert row["sim_state_sha256"] == hashlib.sha256(np.ascontiguousarray(state, dtype="<f8").tobytes()).hexdigest()
    assert row["joints"] == {"robot0_joint1": [0, 7], "robot0_gripper": [7, 9], "cabinet_drawer_joint": [9, 10]}


def test_two_resets_to_the_same_saved_state_have_the_same_digest_and_another_state_another(tmp_path):
    rig = Rig(tmp_path)
    digests = []
    for seed in (1, 1, 2):
        rig.reset(seed=seed)
        digests.append([row for row in rig.sink.resets if row["source"] == "episode"][-1]["sim_state_sha256"])

    assert digests[0] == digests[1] and digests[0] != digests[2]


def test_every_host_step_row_holds_the_state_after_that_step(tmp_path):
    rig = Rig(tmp_path, settle=2)
    rig.reset()

    rig.adapter.step(joint_action(rig.adapter, delta=0.01))
    rig.adapter.step(joint_action(rig.adapter, delta=0.01))

    states = [row["sim_state"] for row in rig.sink.steps]
    assert len(states) == 4 and all(isinstance(state, np.ndarray) for state in states)
    assert [float(state[0]) for state in states] == [1 / 20.0, 2 / 20.0, 3 / 20.0, 4 / 20.0]
    # The hidden drawer joint is in it: this is the host's.
    assert states[-1][1 + 9] == -0.002 * 4


def test_nothing_of_the_state_is_in_the_public_record_or_in_what_a_step_returns(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()

    result = rig.adapter.step(joint_action(rig.adapter, delta=0.01))

    names = _everything([dict(row) for row in rig.recorder.rows], set())
    assert not {"sim_state", "sim_state_sha256", "joints"} & names
    assert "sim_state" not in repr(result) and "cabinet_drawer_joint" not in repr(rig.recorder.rows)


def test_an_environment_that_tells_no_state_leaves_it_out(tmp_path):
    class Silent:
        pass

    assert _native_state(Silent()) is None and _joint_table(Silent()) is None


def test_a_state_that_cannot_be_read_is_told_by_the_type_of_the_exception(tmp_path):
    class Broken:
        def get_sim_state(self):
            raise RuntimeError("simulator text that names /a/host/path")

    told = _native_state(Broken())

    assert told == {"unreadable": "RuntimeError"}


def test_a_step_whose_state_cannot_be_read_is_still_a_step(tmp_path):
    rig = Rig(tmp_path)
    rig.reset()
    rig.env.get_sim_state = lambda: (_ for _ in ()).throw(RuntimeError("no state"))

    result = rig.adapter.step(joint_action(rig.adapter, delta=0.01))

    assert result.ok and rig.sink.steps[-1]["sim_state"] == {"unreadable": "RuntimeError"}
