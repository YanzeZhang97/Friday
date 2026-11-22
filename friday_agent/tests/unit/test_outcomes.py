"""The outcomes of runs side by side, for the report of a round. Host-only.

A row tells each thing apart and decides nothing: it is read from what the
host's scorers wrote, from the completion score and from the monitor's rows.
"""

from __future__ import annotations

import json
import os
import stat

import pytest
from test_completion_score import check, write_episode

from friday_agent.outcomes import CANCEL_WINDOW_STEPS, cancellations, outcome_row, outcome_table


def _scores(host, *, steps, displacement=None, objects=None, valid=True, started=True, purpose="frozen_check", seed=4):
    """What the host's scorers leave beside the record of a run."""
    summary = {
        "started": started,
        "valid": valid,
        "invalid_reasons": [] if valid else ["provider_down"],
        "bundle_hash": "b" * 64,
        "plan": {"purpose": purpose, "seed": seed},
        "identity": {"framework": {"version": "0.7.0"}},
        "protocol": {"native_steps": steps + 2, "provider_calls": {"sam3.segment_text": {"calls": 3, "failed": 0}}},
        "wall": {"seconds": 12.5},
        "gpu": {"peak_minus_before_mib": {"0": 800}},
        "resources": {"host_cpu_s": 7.0},
        "llm_calls": 0,
    }
    host.mkdir(parents=True, exist_ok=True)
    (host / "summary.json").write_text(json.dumps(summary))
    if displacement is not None:
        series = {"public_steps": list(range(len(displacement))), "displacement": list(displacement), "unit": "m"}
        (host / "motion.json").write_text(json.dumps({"max_displacement": max(displacement), "net_displacement": displacement[-1], "series": series}))
    if objects is not None:
        told = {
            "evaluation_version": 2,
            "verdict": "clean" if not any(entry.get("toppled") for entry in objects.values()) else "disturbed",
            "damage": "not_evaluated",
            "control_dt_s": 0.05,
            "toppled": [name for name, entry in objects.items() if entry.get("toppled")],
            "relocated_and_placed_stably": [name for name, entry in objects.items() if entry.get("displaced")],
            "objects": {
                name: {"events": {"toppled": entry.get("toppled"), "displaced": entry.get("displaced")}, "descent": {"largest_free_descent_m": entry.get("fall", 0.0)}}
                for name, entry in objects.items()
            },
        }
        (host / "disturbance.v2.json").write_text(json.dumps(told))


def test_a_row_tells_completion_declaration_latency_stopping_unknowns_objects_and_resources_apart(tmp_path):
    checks = [check(5, "unknown"), check(10, "not_supported"), check(14, "supported", "declare_done"), check(16, "supported", "declare_done", forced=True)]
    requests = [{"request": "declare_done", "monitor": "done_check", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": 16}]
    host, public = write_episode(tmp_path, steps=16, held_from=8, checks=checks, requests=requests, ending="declared_done", declaration="done")
    _scores(host, steps=16, displacement=[0.0] * 8 + [0.15] * 9, objects={"a_thing": {"displaced": 3, "fall": 0.001}})

    row = outcome_row(host, public)

    assert (row["run"], row["purpose"], row["seed"], row["valid"], row["framework_version"]) == ("episode", "frozen_check", 4, True, "0.7.0")
    assert row["task"] == {"completed_at_end": True, "criterion_first_held_at_step": 8}
    declared = row["declarations"]
    assert (declared["asked"], declared["correct"], declared["premature"], declared["withdrawn"], declared["missed"]) == (1, 1, 0, 0, False)
    assert declared["declared_done_at_end"] is True and declared["steps_completed_and_undeclared"] is None
    assert row["latency"] == {"declaration_steps": 6, "declaration_s": 0.3, "stop_steps_after_completion": 8, "stop_s_after_completion": 0.4}
    assert row["stopping"] == {"termination_reason": "declared_done", "control_steps": 16}
    told = row["monitors"]["done_check"]
    assert told["checks"] == 4 and told["goal_status"] == {"supported": 2, "not_supported": 1, "unknown": 1} and told["unknown_share"] == 0.25
    assert row["cancellations"] == []
    assert row["objects"]["verdict"] == "clean" and row["objects"]["relocated_and_placed_stably"] == ["a_thing"]
    assert row["objects"]["largest_free_descent_m"] == {"a_thing": 0.001} and row["objects"]["toppled"] == []
    assert row["registered_joint"] == {"largest_displacement": 0.15, "at_end": 0.15}
    assert row["resources"]["wall_s"] == 12.5 and row["resources"]["llm_calls"] == 0 and row["resources"]["native_steps"] == 18


def test_a_completion_that_was_not_declared_is_told_as_missed_with_the_steps_and_no_latency(tmp_path):
    host, public = write_episode(tmp_path, steps=20, held_from=8, checks=[check(12, "unknown"), check(18, "unknown")])
    _scores(host, steps=20, objects={})

    row = outcome_row(host, public)

    assert row["declarations"]["missed"] is True and row["declarations"]["steps_completed_and_undeclared"] == 12
    assert row["declarations"]["asked"] == 0 and row["declarations"]["correct"] == 0
    assert row["latency"]["declaration_steps"] is None and row["latency"]["declaration_s"] is None
    assert row["latency"]["stop_steps_after_completion"] == 12 and row["latency"]["stop_s_after_completion"] == 0.6
    assert row["monitors"]["done_check"]["unknown_share"] == 1.0 and row["monitors"]["done_check"]["unknown_while_criterion_held"] == 2


def test_a_premature_declaration_is_not_a_correct_one(tmp_path):
    checks = [check(4, "supported", "declare_done"), check(6, "supported", "declare_done", forced=True)]
    requests = [{"request": "declare_done", "monitor": "done_check", "outcome": "confirmed", "hold_steps_sent": 2, "step_index": 6}]
    host, public = write_episode(tmp_path, steps=6, held_from=None, checks=checks, requests=requests, ending="declared_done", declaration="done")
    _scores(host, steps=6)

    row = outcome_row(host, public)

    assert (row["declarations"]["asked"], row["declarations"]["correct"], row["declarations"]["premature"]) == (1, 0, 1)
    assert row["task"]["completed_at_end"] is False and row["latency"]["declaration_steps"] is None
    assert row["objects"] is None and row["registered_joint"] is None  # not scored: told as absent, not as clean


def test_a_cancel_is_told_with_what_the_monitor_reported_and_what_the_host_measured_and_is_not_judged(tmp_path):
    events = [{"event": "pull_stalled", "why": "joints still"}]
    checks = [check(6, "unknown", "cancel", events=events), check(18, "unknown", "cancel", events=["thing_fell"])]
    host, public = write_episode(tmp_path, steps=20, held_from=None, checks=checks)
    displacement = [0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06] + [0.06] * 14  # moving until step 6, at rest after it
    _scores(host, steps=20, displacement=displacement, objects={"a_thing": {"toppled": 9}, "another": {"displaced": 19}})

    first, second = outcome_row(host, public)["cancellations"]

    assert (first["step"], first["reported_events"], first["goal_status"]) == (6, ["pull_stalled"], "unknown")
    joint = first["registered_joint"]
    assert joint["steps_before"] == 6 and joint["change_over_the_steps_before"] == pytest.approx(0.06) and joint["displacement"] == 0.06
    assert first["object_events_by_then"] == []  # the thing toppled at step 9: after this cancel
    assert second["reported_events"] == ["thing_fell"]
    assert second["registered_joint"]["steps_before"] == CANCEL_WINDOW_STEPS == 10
    assert second["registered_joint"]["change_over_the_steps_before"] == 0.0
    assert (second["registered_joint"]["largest_displacement_by_then"], second["registered_joint"]["largest_first_reached_at_step"]) == (0.06, 6)
    assert second["object_events_by_then"] == [{"object": "a_thing", "event": "toppled", "step": 9}]  # step 19 is after it
    assert "false" not in first and "warranted" not in first  # the reading is the operator's, in the report


def test_a_cancel_without_host_measurements_says_so_and_a_forced_row_is_not_a_request(tmp_path):
    public = [
        {"record": "monitor", "monitor": "m", "step_index": 5, "request": "cancel", "goal_status": "unknown", "deviation_events": []},
        {"record": "monitor", "monitor": "m", "step_index": 7, "request": "cancel", "goal_status": "unknown", "forced": True},
        {"record": "monitor", "monitor": "m", "step_index": 9, "request": "continue", "goal_status": "unknown"},
    ]

    found = cancellations(public, None, None)

    assert [entry["step"] for entry in found] == [5]
    assert found[0]["registered_joint"] is None and found[0]["object_events_by_then"] is None and found[0]["reported_events"] == []


def test_a_run_that_was_refused_before_the_reset_has_a_row_without_an_episode(tmp_path):
    host = tmp_path / "host_only" / "refused"
    _scores(host, steps=0, valid=False, started=False)

    row = outcome_row(host, tmp_path / "public" / "refused")

    assert row["started"] is False and row["valid"] is False and row["invalid_reasons"] == ["provider_down"]
    assert "task" not in row and "declarations" not in row


def test_a_table_is_written_once_under_its_label_and_is_private(tmp_path):
    host, _ = write_episode(tmp_path, steps=10, held_from=4)
    _scores(host, steps=10, objects={})

    table = outcome_table(tmp_path, ["episode"], label="round-3-validation", by="Agent A")

    path = tmp_path / "host_only" / "reports" / "round-3-validation-outcomes.json"
    kept = json.loads(path.read_text())
    assert kept["runs"]["episode"] == table["runs"]["episode"] and kept["label"] == "round-3-validation"
    assert kept["written_by"] == "Agent A" and kept["cancel_window_steps"] == CANCEL_WINDOW_STEPS
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    with pytest.raises(FileExistsError):
        outcome_table(tmp_path, ["episode"], label="round-3-validation", by="Agent A")  # an earlier table is never replaced
    assert not list((tmp_path / "public").rglob("*outcomes*"))  # nothing of it is public


@pytest.mark.parametrize(("runs", "label"), [([], "a"), (["episode", "episode"], "a"), (["episode"], ""), (["episode"], "../x"), (["episode"], "a b")])
def test_a_table_names_its_runs_once_and_has_a_plain_label(tmp_path, runs, label):
    with pytest.raises(ValueError):
        outcome_table(tmp_path, runs, label=label, by="Agent A")


def test_what_the_planner_of_a_skill_model_did_is_told_from_its_trace():
    from friday_agent.outcomes import search_told

    def row(**planner):
        return {"record": "event", "event": "skill_search", "planner": planner}

    rows = [
        row(kind="start", ordering="neutral"),
        row(kind="search", index=0, passes=[{"considered": [{}, {}], "considered_omitted": 3}, {"considered": [{}]}],
            chosen={"steps": [{"skill": "a"}, {"skill": "b"}], "estimate": 0.4}),
        row(kind="step_start", index=0, skill="a", binding={"roles": {"thing": "x"}, "parameters": {}}),
        row(kind="step", index=0, skill="a", execution={"status": "cancelled", "reason": "r"},
            effects=[{"fact": "f", "verdict": "contradicted"}], deviations=[{"what": "moved"}], judgement="deviated"),
        row(kind="revision", index=1, after_judgement="deviated", remainder_of_last_plan=["b"], new_plan=["c"]),
        row(kind="search", index=1, passes=[{"considered": []}], chosen=None),
        row(kind="end", goal_observed=False, why="no sequence", counters={"searches": 2, "execution_attempts": 1}),
        {"record": "event", "event": "program_end"},
    ]

    told = search_told(rows)

    assert told["ordering"] == "neutral" and told["ran_to_its_end"] is True and told["goal_observed"] is False
    assert told["plans"] == [["a", "b"], None] and told["estimates"] == [0.4, None] and told["widened"] == [True, False]
    assert told["candidates_considered"] == 6
    assert told["steps"] == [
        {"skill": "a", "binding": {"roles": {"thing": "x"}, "parameters": {}}, "execution": "cancelled", "reason": "r",
         "effects": {"f": "contradicted"}, "deviations": ["moved"], "judgement": "deviated"}
    ]
    assert told["revisions"] == [{"after": "deviated", "from": ["b"], "to": ["c"]}]
    assert told["counters"] == {"searches": 2, "execution_attempts": 1}
    assert search_told([{"record": "event", "event": "program_end"}]) is None
    # The model's own account, when it gave one, is told as its row holds it; without one the row says so by None.
    assert told["own_account"] is None
    said = {"kind": "conclusion", "task": "incomplete", "requirements": [{"name": "r", "status": "violated", "evidence": "step 3"}],
            "revision_request": None, "evidence": "e", "problems": [], "error": None}
    assert search_told([*rows, row(**said)])["own_account"] == {key: value for key, value in said.items() if key != "kind"}
    assert search_told(rows[:4])["ran_to_its_end"] is False


def test_the_limits_a_run_reached_are_told_apart_from_everything_else():
    from friday_agent.outcomes import limits_reached, search_told

    def planner(**told):
        return {"record": "event", "event": "skill_search", "planner": told}

    def feature(name, step, source):
        return {"record": "event", "event": "feature", "monitor": "m", "feature": name, "step_index": step, "source": source, "valid": source == "perception"}

    rows = [
        planner(kind="start", ordering="guided"),
        planner(kind="search", index=0, passes=[{"considered": [], "stopped_by": "max_expansions"}, {"considered": [], "stopped_by": None}], chosen=None),
        planner(kind="search", index=1, passes=[{"considered": []}], chosen=None),
        feature("a", 1980, "perception"),
        feature("a", 2000, "request_limit:feature"),
        feature("a", 2020, "request_limit:feature"),
        feature("b", 2020, "request_limit:episode"),
        planner(kind="end", goal_observed=False, why="the bound on executed steps is reached (6)", counters={}),
    ]

    told = limits_reached(rows, "step_budget", search_told(rows))

    assert told["step_budget"] is True and told["planner_bound"] == "the bound on executed steps is reached (6)"
    assert told["search_passes_stopped"] == {"stopped": 1, "passes": 3}
    assert told["monitor_requests_refused"] == {
        "m.a": {"requests": 2, "first_step": 2000, "limit": "request_limit:feature"},
        "m.b": {"requests": 1, "first_step": 2020, "limit": "request_limit:episode"},
    }
    # A run that reached none: a fixed program that ended by itself.
    assert limits_reached([feature("a", 20, "perception")], "program_end", None) == {
        "step_budget": False,
        "planner_bound": None,
        "search_passes_stopped": {"stopped": 0, "passes": 0},
        "monitor_requests_refused": {},
    }


def test_a_row_names_the_situation_of_a_perturbed_run_and_what_the_host_did_in_it(tmp_path):
    checks = [check(5, "unknown"), check(10, "not_supported")]
    host, public = write_episode(tmp_path, steps=12, held_from=None, checks=checks, requests=[], ending="program_end", declaration="unknown")
    _scores(host, steps=12)
    summary = json.loads((host / "summary.json").read_text())
    applied = {"kind": "carried_object_set_down", "object": "a_thing", "native_step": 7}
    summary["plan"].update(perturbation_label="slip", step_budget=3000, search_bounds={"max_depth": 5})
    summary["perturbation"] = {"label": "slip", "applied": applied, "error": None}
    (host / "summary.json").write_text(json.dumps(summary))

    row = outcome_row(host, public)

    assert row["situation"] == "slip" and row["perturbation"] == {"label": "slip", "applied": applied, "error": None}
    # Whether the host made the registered change is told at the top of the row, also for a summary of an earlier framework.
    assert row["registered_change"] == "applied"
    for told, expected in (({"label": "slip", "applied": None, "error": None}, "not_applied"), ({"label": "slip", "applied": None, "error": "KeyError"}, "failed:KeyError")):
        (host / "summary.json").write_text(json.dumps({**summary, "perturbation": told}))
        assert outcome_row(host, public)["registered_change"] == expected
    (host / "summary.json").write_text(json.dumps({**summary, "perturbation": {"label": "slip", "applied": None, "error": None}, "registered_change": "not_applied"}))
    assert outcome_row(host, public)["registered_change"] == "not_applied"
    assert row["limits"] == {"step_budget": 3000, "search_bounds": {"max_depth": 5}}
    assert row["limits_reached"]["step_budget"] is False and row["limits_reached"]["monitor_requests_refused"] == {}
    # A run without one says so by saying nothing.
    plain_host, plain_public = write_episode(tmp_path / "plain", steps=12, held_from=None, checks=checks, requests=[], ending="program_end", declaration="unknown")
    _scores(plain_host, steps=12)
    assert outcome_row(plain_host, plain_public)["perturbation"] is None and outcome_row(plain_host, plain_public)["situation"] is None
    assert outcome_row(plain_host, plain_public)["registered_change"] is None


def test_a_row_names_the_situation_of_a_run_with_a_fault_of_an_interface_and_what_the_host_did_in_it(tmp_path):
    checks = [check(5, "unknown"), check(10, "not_supported")]
    host, public = write_episode(tmp_path, steps=12, held_from=None, checks=checks, requests=[], ending="program_end", declaration="unknown")
    _scores(host, steps=12)
    summary = json.loads((host / "summary.json").read_text())
    told = {"label": "f-quiet", "started": {"request": 4, "step": 0, "skill": "relocate"}, "ended": None, "requests": 9, "silenced": 5}
    summary["plan"].update(interface_fault_label="f-quiet")
    summary["interface_fault"] = told
    (host / "summary.json").write_text(json.dumps(summary))

    row = outcome_row(host, public)

    assert row["situation"] == "f-quiet" and row["interface_fault"] == told
    # Whether the registered fault started is told like a change of the scene that was or was not made.
    assert row["registered_fault"] == "started"
    (host / "summary.json").write_text(json.dumps({**summary, "interface_fault": {**told, "started": None, "silenced": 0}}))
    assert outcome_row(host, public)["registered_fault"] == "not_started"
    # A run without one says so by saying nothing.
    plain_host, plain_public = write_episode(tmp_path / "plain", steps=12, held_from=None, checks=checks, requests=[], ending="program_end", declaration="unknown")
    _scores(plain_host, steps=12)
    plain = outcome_row(plain_host, plain_public)
    assert plain["interface_fault"] is None and plain["registered_fault"] is None and plain["situation"] is None


def test_a_row_tells_a_fault_whose_listener_failed_and_how_many_notes_the_listener_failed_on(tmp_path):
    # Framework 0.20.1 (PROJECT.md D62, item 2): a failed listener is visible to the evaluator.
    checks = [check(5, "unknown"), check(10, "not_supported")]
    host, public = write_episode(tmp_path, steps=12, held_from=None, checks=checks, requests=[], ending="program_end", declaration="unknown")
    _scores(host, steps=12)
    summary = json.loads((host / "summary.json").read_text())
    told = {"label": "f-quiet", "started": {"request": 4, "step": 0, "skill": "relocate"}, "ended": None, "requests": 9, "silenced": 5, "listener_failures": 2}
    summary["plan"].update(interface_fault_label="f-quiet")
    summary["interface_fault"] = told
    summary["host_listener"] = {"failures": 2, "first": {"row": {"kind": "step", "index": 0}, "exception_type": "RuntimeError", "message": "boom"}}
    (host / "summary.json").write_text(json.dumps(summary))

    row = outcome_row(host, public)

    # A fault whose listener failed may have started and ended at other points than registered: it is not read as one that ran.
    assert row["registered_fault"] == "listener_failed" and row["host_listener_failures"] == 2
    (host / "summary.json").write_text(json.dumps({**summary, "interface_fault": {**told, "listener_failures": 0}, "host_listener": {"failures": 0, "first": None}}))
    quiet = outcome_row(host, public)
    assert quiet["registered_fault"] == "started" and quiet["host_listener_failures"] == 0
    plain_host, plain_public = write_episode(tmp_path / "plain", steps=12, held_from=None, checks=checks, requests=[], ending="program_end", declaration="unknown")
    _scores(plain_host, steps=12)
    assert outcome_row(plain_host, plain_public)["host_listener_failures"] is None
