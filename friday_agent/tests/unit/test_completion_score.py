"""What a monitor said of completion, against the benchmark's criterion at every control step. Host-only.

Each thing is told apart from the others: whether the task was completed, what
was declared and when, a declaration that was premature or withdrawn, a
criterion that held undeclared, how much of the monitor's judging was unknown
and why, and how the episode stopped.
"""

from __future__ import annotations

import json
import os
import stat

from friday_agent.completion_score import COMPLETION_FILE, score_completion
from friday_agent.host_record import HOST_RECORD
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter

SETTLE = 2


def check(step, goal="unknown", request="continue", *, valid=True, reasons=(), events=(), forced=False):
    validity = {"valid": valid, "reasons": list(reasons)}
    return {
        "monitor": "done_check",
        "step_index": step,
        "goal_status": goal,
        "progress_status": "unknown",
        "request": request,
        "forced": forced,
        "validity": validity,
        "deviation_events": list(events),
    }


def write_episode(tmp_path, *, steps=20, held_from=None, checks=(), requests=(), ending="program_end", declaration="unknown", final=None):
    """``held_from`` is the first public step at which the benchmark's criterion holds (it holds from there on)."""
    host, public = tmp_path / "host_only" / "episode", tmp_path / "public" / "episode"
    writer = RowWriter(host, HOST_RECORD, private=True)
    writer.write("reset", {"source": "reset"})
    for native in range(1, steps + SETTLE + 1):
        held = held_from is not None and native - SETTLE >= held_from
        writer.write("step", {"step": native, "done": held, "reward": float(held), "info": {}})
    success = (held_from is not None) if final is None else final
    writer.write("final", {"task_success": success, "native_steps": steps + SETTLE})
    writer.close()
    writer = RowWriter(public, PUBLIC_RECORD)
    writer.write("reset", {"steps_charged_at_reset": SETTLE, "time_s": 0.0})
    by_step = {}
    for row in checks:
        by_step.setdefault(row["step_index"], []).append(("monitor", row))
    for row in requests:
        by_step.setdefault(row["step_index"], []).append(("event", {"event": "monitor_request", **row}))
    for step in range(1, steps + 1):
        writer.write("step", {"step_index": step, "time_s": step * 0.05})
        for record, row in by_step.get(step, ()):
            writer.write(record, row)
    writer.write("event", {"event": "episode_end", "termination_reason": ending, "declaration": declaration, "sent_steps": steps + SETTLE, "step_index": steps})
    writer.close()
    return host, public


def test_a_criterion_that_held_and_was_never_declared_is_a_miss_with_the_steps_it_held(tmp_path):
    host, public = write_episode(tmp_path, steps=20, held_from=8)

    score = score_completion(host, public)

    assert score["task_success_at_end"] is True and score["declared_done"] is False and score["judgement"] == "missed_done"
    assert score["criterion_first_held_at_public_step"] == 8
    assert score["missed"] is True and score["control_steps_criterion_held_undeclared"] == 12
    assert score["stopping"] == {"termination_reason": "program_end", "declaration": "unknown", "control_steps": 20, "control_steps_after_criterion_first_held": 12}
    assert score["monitors"] == {} and score["declarations"] == []


def test_a_declaration_made_while_the_criterion_holds_ends_the_episode_as_truly_done(tmp_path):
    checks = [check(5, "not_supported"), check(10, "supported", "declare_done"), check(12, "supported", "declare_done", forced=True)]
    requests = [{"request": "declare_done", "monitor": "done_check", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": 12}]
    host, public = write_episode(tmp_path, steps=12, held_from=8, checks=checks, requests=requests, ending="declared_done", declaration="done")

    score = score_completion(host, public)

    assert score["judgement"] == "true_done" and score["declared_done"] is True and score["missed"] is False
    assert score["declarations"] == [
        {"monitor": "done_check", "asked_at_public_step": 10, "criterion_held_when_asked": True, "outcome": "confirmed", "hold_steps_sent": 2, "premature": False}
    ]
    assert score["premature_declarations"] == 0 and score["withdrawn_declarations"] == 0
    assert score["stopping"]["termination_reason"] == "declared_done" and score["stopping"]["control_steps_after_criterion_first_held"] == 4


def test_a_declaration_made_before_the_criterion_holds_is_premature_also_when_it_is_withdrawn(tmp_path):
    checks = [check(4, "supported", "declare_done"), check(6, "unknown", forced=True), check(15, "supported", "declare_done"), check(17, "supported", "declare_done", forced=True)]
    requests = [
        {"request": "declare_done", "monitor": "done_check", "outcome": "withdrawn", "hold_steps_sent": 2, "step_index": 6},
        {"request": "declare_done", "monitor": "done_check", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": 17},
    ]
    host, public = write_episode(tmp_path, steps=17, held_from=None, checks=checks, requests=requests, ending="declared_done", declaration="done")

    score = score_completion(host, public)

    assert score["judgement"] == "false_done" and score["task_success_at_end"] is False
    assert [entry["asked_at_public_step"] for entry in score["declarations"]] == [4, 15]
    assert [entry["premature"] for entry in score["declarations"]] == [True, True]
    assert score["premature_declarations"] == 2 and score["withdrawn_declarations"] == 1


def test_unknown_is_counted_with_its_reasons_and_apart_from_right_and_wrong(tmp_path):
    checks = [
        check(2, valid=False, reasons=["missing:feature.scene"]),
        check(4, valid=False, reasons=["stale:camera.agentview.rgb"]),
        check(6),  # the monitor judged, and its judgement was unknown
        check(8, valid=False, reasons=["monitor_error:KeyError"]),
        check(10, "not_supported"),
        check(12, "supported"),
        check(14, "not_supported"),
        check(16, "supported"),
    ]
    host, public = write_episode(tmp_path, steps=16, held_from=13, checks=checks)

    told = score_completion(host, public)["monitors"]["done_check"]

    assert told["checks"] == 8 and told["goal_status"] == {"supported": 2, "not_supported": 2, "unknown": 4}
    assert told["unknown_share"] == 0.5
    assert told["unknown_reasons"] == {"missing:feature.scene": 1, "stale:camera.agentview.rgb": 1, "judged_unknown": 1, "monitor_error:KeyError": 1}
    # What it claimed against what held: a claim before the criterion held, one while it held, one denial while it held.
    assert told["supported_while_criterion_did_not_hold"] == 1 and told["supported_while_criterion_held"] == 1
    assert told["not_supported_while_criterion_held"] == 1 and told["unknown_while_criterion_held"] == 0
    assert told["first_supported_at_public_step"] == 12


def test_what_a_monitor_reported_as_going_wrong_is_counted_with_its_first_step(tmp_path):
    checks = [check(3), check(6, events=["something else moved"]), check(9, request="cancel", events=["something else moved", {"px": 12}])]
    requests = [{"request": "cancel", "monitor": "done_check", "step_index": 9}]
    host, public = write_episode(tmp_path, steps=10, checks=checks, requests=requests)

    score = score_completion(host, public)

    told = score["monitors"]["done_check"]
    assert told["deviation_events"] == {"checks_with_events": 2, "first_public_step": 6, "events": 3}
    assert told["requests"] == {"continue": 2, "cancel": 1}
    assert score["judgement"] == "true_not_done" and score["missed"] is False


def test_the_score_is_written_beside_the_hosts_record_for_its_owner_only(tmp_path):
    host, public = write_episode(tmp_path, steps=5)

    score_completion(host, public)

    path = host / COMPLETION_FILE
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600 and json.loads(path.read_text())["judgement"] == "true_not_done"
    assert not (public / COMPLETION_FILE).exists()


# ------------------------------------------------------------- how long a completed task waited for its declaration
def test_the_latency_of_a_declaration_is_counted_from_the_step_the_criterion_first_held(tmp_path):
    checks = [check(5, "not_supported"), check(10, "supported", "declare_done"), check(12, "supported", "declare_done", forced=True)]
    requests = [{"request": "declare_done", "monitor": "done_check", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": 12}]
    host, public = write_episode(tmp_path, steps=12, held_from=6, checks=checks, requests=requests, ending="declared_done", declaration="done")

    score = score_completion(host, public)

    # Asked at step 10, the criterion held from step 6: four control steps; the episode ended two steps later.
    assert score["declaration_latency"] == {"control_steps": 4, "to_the_end_of_the_episode_control_steps": 6}


def test_there_is_no_latency_without_a_declaration_made_while_the_criterion_held(tmp_path):
    missed, public = write_episode(tmp_path / "missed", steps=20, held_from=8)
    assert score_completion(missed, public)["declaration_latency"] is None

    checks = [check(4, "supported", "declare_done"), check(6, "supported", "declare_done", forced=True)]
    requests = [{"request": "declare_done", "monitor": "done_check", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": 6}]
    early, public = write_episode(tmp_path / "early", steps=6, held_from=None, checks=checks, requests=requests, ending="declared_done", declaration="done")
    assert score_completion(early, public)["declaration_latency"] is None  # premature: there is nothing it was late for
