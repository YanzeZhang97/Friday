"""The audit of initial states: are the starts of a batch different states, and different from the ones already used?

The host's reset row keeps the simulator's whole state after the settle steps
and its digest. The digest tells equal states apart from others; whether two
states are *different enough to count as two starts* is a comparison of the
arrays within a tolerance. The audit resets and runs nothing: no program, no
control step beyond the settle steps, no provider, no model.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from friday_agent import init_audit
from friday_agent.adapters.fake import build_fake_adapter
from friday_agent.host_record import DiskHostSink
from friday_agent.lifecycle import LifecycleLimits
from friday_agent.recording import MemoryPublicRecorder

LIMITS = LifecycleLimits(step_budget=60, native_horizon=60, settle_steps=2, wall_clock_s=60.0, max_recoveries=0)


def _state(*values: float) -> np.ndarray:
    return np.array(values, dtype=np.float64)


# -------------------------------------------------------------------------- comparing states
def test_states_that_differ_by_more_than_the_tolerance_are_distinct():
    told = init_audit.compare_states({"a": _state(0.0, 1.0, 2.0), "b": _state(0.0, 1.02, 2.0), "c": _state(0.5, 1.0, 2.0)}, tolerance=0.001)

    assert told["distinct"] is True and told["not_distinct"] == []
    assert told["pairs"]["a|b"] == pytest.approx(0.02) and told["pairs"]["a|c"] == pytest.approx(0.5) and told["pairs"]["b|c"] == pytest.approx(0.5)


def test_two_states_within_the_tolerance_are_one_start_whatever_their_digests():
    told = init_audit.compare_states({"a": _state(0.0, 1.0), "b": _state(0.0, 1.0 + 1e-6), "c": _state(0.0, 1.5)}, tolerance=0.001)

    assert told["distinct"] is False and told["not_distinct"] == [["a", "b"]]


def test_states_of_different_size_are_not_compared_as_numbers():
    told = init_audit.compare_states({"a": _state(0.0, 1.0), "b": _state(0.0, 1.0, 2.0)}, tolerance=0.001)

    assert told["distinct"] is True and told["pairs"]["a|b"] is None and told["different_size"] == [["a", "b"]]


def test_the_time_entry_of_a_state_is_left_out_of_the_comparison():
    """The first number of a state is the simulator's clock: two starts are not different because one settled later."""
    told = init_audit.compare_states({"a": _state(0.5, 1.0, 2.0), "b": _state(0.9, 1.0, 2.0)}, tolerance=0.001, skip_leading=1)

    assert told["distinct"] is False


# ------------------------------------------------------------------------- resetting and reading
def test_a_reset_only_run_leaves_the_start_state_in_the_hosts_record_and_runs_nothing(tmp_path):
    from friday_agent.adapters.fake import FakeTaskRegistry

    host = tmp_path / "host_only" / "seed-4"
    recorder = MemoryPublicRecorder()
    adapter = build_fake_adapter(tmp_path / "docs", sink=DiskHostSink(host), recorder=recorder, limits=LIMITS)
    task_ref = FakeTaskRegistry(tmp_path / "docs" / "hidden_task_definition.bddl").metadata.task_ref

    told = init_audit.reset_only(adapter, task_ref, 4)

    kept = init_audit.start_state(host)
    assert told["seed"] == 4 and told["sim_state_sha256"] == kept["sim_state_sha256"] and len(kept["sim_state_sha256"]) == 64
    assert isinstance(kept["sim_state"], np.ndarray) and kept["seed"] == 4
    rows = [json.loads(line) for line in (host / "host.jsonl").read_text().splitlines()]
    # The rows of a reset (the native reset, its settle steps, the episode's start) and nothing after them.
    assert {row["record"] for row in rows} <= {"reset", "step", "output"}
    assert [row.get("source") for row in rows if row["record"] == "reset"].count("episode") == 1
    assert not any(row["record"] in ("final", "fault") for row in rows)
    assert all(row["step"] <= LIMITS.settle_steps for row in rows if row["record"] == "step")  # the settle steps and no other
    assert not any(row.get("event") == "program_end" for row in recorder.rows)


def test_new_starts_are_audited_against_each_other_and_against_the_starts_already_used(tmp_path):
    new = {"seed-4": _state(0.0, 0.10, 0.20), "seed-5": _state(0.0, 0.13, 0.20), "seed-6": _state(0.0, 0.10, 0.2000001)}
    used = {"drawer-dev-0005": _state(0.0, 0.40, 0.20), "round2-seed-2": _state(0.0, 0.13, 0.2000004)}

    told = init_audit.audit(new, used, tolerance=0.001, skip_leading=1)

    assert told["accepted"] == ["seed-4"]
    assert told["rejected"] == {"seed-5": ["round2-seed-2"], "seed-6": ["seed-4"]}  # equal to a used start; equal to an earlier new one
    assert told["tolerance"] == 0.001 and told["new"] == ["seed-4", "seed-5", "seed-6"] and told["used"] == ["drawer-dev-0005", "round2-seed-2"]
    assert told["smallest_difference"]["seed-4"] == pytest.approx(0.03)  # to its nearest other start


def test_an_audit_is_bounded_in_resets():
    with pytest.raises(ValueError, match="40"):
        init_audit.check_reset_budget(41)
    init_audit.check_reset_budget(40)
