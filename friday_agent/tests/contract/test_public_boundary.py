"""Contract: what crosses from the native side and from the host into what a program is given.

A program reads its tools' results, its own printed text and, after the
episode, the public record. The text that the native environment prints or
raises, the text of a record that failed, and the identity of the episode stay
with the host.

The last test states what is *not* true yet: the program runs in the process
that holds the native environment, and upstream's validation of the program
text does not keep it from walking there. It is marked as an expected failure
and fails the suite on the day it passes, so that the marker and the entry
"in-process execution" of the framework register are removed together.
"""

from __future__ import annotations

import pytest

from contract_sources import MOVE
from friday_agent.adapters.fake import HIDDEN_OBSERVATION_KEYS
from support import RECORD_TEXT, Rig, break_record, run_program, tells_nothing_of_the_record

NATIVE_TEXT = "cabinet_drawer_joint out of range at 0.31"
# Everything the public tools tell about the task, the robot and the scene, as text.
READ_ALL = """
context = get_task_context()
told = [
    str(context),
    str(libero.get_task_metadata()),
    str(libero.get_controller_metadata()),
    str(get_robot_state()),
    str(get_observation()),
]
print(told[0])
result = {"told": told}
"""
# From a tool to the function it wraps, to the API, the adapter, the gate and the environment.
REACHING = """
path = "{0.__closure__[0].cell_contents.__self__._gated._env._inner._drawer}"
result = {"read": path.format(move_to_joints)}
"""


def _public(rig, report) -> str:
    """Everything a program or an offline role gets of the episode, printed in full."""
    return repr((rig.recorder.rows, report.program, report.sealed, report.invalid_reasons))


def test_what_the_native_environment_prints_is_not_in_the_output_of_the_program(tmp_path, capsys):
    rig = Rig(tmp_path, env_options={"chatter": "NATIVE-CHATTER"})

    report = run_program(rig, MOVE)

    assert report.valid and report.program.stdout == "moved True\n"
    assert "NATIVE-CHATTER" not in _public(rig, report)
    captured = capsys.readouterr()
    assert "NATIVE-CHATTER" not in captured.out + captured.err
    # The host has all of it: construction, reset, every step, the final evaluation.
    calls = [row["call"] for row in rig.sink.outputs]
    assert calls.count("step") == len(rig.env.actions) == 10
    assert {"create", "reset", "check_success"} <= set(calls)
    assert all("NATIVE-CHATTER" in row["stdout"] and "NATIVE-CHATTER" in row["stderr"] for row in rig.sink.outputs)


def test_what_the_native_environment_raises_reaches_the_program_as_a_kind_and_a_type(tmp_path):
    rig = Rig(tmp_path, env_options={"fail_at_step": 5, "fail_message": NATIVE_TEXT})

    report = run_program(rig, MOVE)

    assert report.valid and dict(report.program.result) == {"moved": False, "steps": 2}
    assert report.sealed["termination_reason"] == "native_fault"
    assert "native_step_failed" in _public(rig, report) and "RuntimeError" in _public(rig, report)
    for word in ("cabinet_drawer_joint", "out of range", "0.31"):
        assert word not in _public(rig, report)
    assert [row["message"] for row in rig.sink.faults] == [NATIVE_TEXT]


def test_the_text_of_a_record_that_failed_stays_with_the_host(tmp_path):
    rig = Rig(tmp_path)
    seen = []

    def the_fifth_step_row(row) -> bool:
        seen.append(row)
        return len(seen) == 5

    break_record(rig.sink, "on_step", when=the_fifth_step_row)

    report = run_program(rig, MOVE)

    assert not report.valid and report.invalid_reasons == ("record_failed",)
    assert report.sealed["termination_reason"] == "host_fault"
    assert tells_nothing_of_the_record(_public(rig, report))
    assert "host_record_failed" in _public(rig, report) and "OSError" in _public(rig, report)
    assert [failure["message"] for failure in report.host_failures] == [RECORD_TEXT]


def test_the_public_tools_tell_nothing_of_the_hidden_side_or_of_which_episode_this_is(tmp_path):
    rig = Rig(tmp_path)

    report = run_program(rig, READ_ALL)

    assert report.valid and report.program.ok, report.program.error
    told = " ".join(dict(report.program.result)["told"]) + report.program.stdout
    assert "open the middle drawer of the cabinet" in told  # the task as the robot is told it
    hidden = (*HIDDEN_OBSERVATION_KEYS, "bddl", "hidden_task_definition", "init_state_index", "seed", "raw_state")
    assert [word for word in hidden if word in told] == []
    # The host does keep what identifies the episode.
    assert {"seed", "init_state_index", "bddl_path"} <= set(rig.sink.resets[-1])


@pytest.mark.xfail(
    strict=True,
    reason="in-process execution: a program can walk from a tool to the native environment; "
    "closed by the process separation of the next commit (framework register, known limits)",
)
def test_a_program_cannot_read_what_the_native_environment_hides(tmp_path):
    rig = Rig(tmp_path)

    report = run_program(rig, REACHING)

    read = None if report.program.result is None else dict(report.program.result).get("read")
    assert rig.env._drawer == pytest.approx(-0.004)  # the hidden drawer joint after the two settle steps
    assert read != str(rig.env._drawer)
