"""The planner: bounded search over a skill model, execution, checks and bounded revision.

The world of these tests is a lamp that lights when it is switched on while it
is plugged into a live socket. Nothing here is a robot task: the tests are about
the generic mechanism.
"""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from friday_agent.isolation.planner import (
    Bounds,
    Facts,
    Planner,
    ToolGate,
    ToolRefused,
    key_of,
    plain,
    reliability,
    run_skill_model,
)

BOUNDS = Bounds().to_mapping()


class Lamp:
    """The world: which sockets are live, where the plug is, whether the lamp is lit."""

    def __init__(self, *, plugged: str | None, live=("b",), sockets=("a", "b", "c"), hidden_plug: bool = False) -> None:
        self.plugged, self.live, self.sockets, self.lit = plugged, set(live), list(sockets), False
        self.hidden_plug = hidden_plug  # the first look does not show where the plug is
        self.looks = 0
        self.log: list[str] = []

    # -- the functions of the model
    def observe(self, previous, focus):
        self.looks += 1
        facts = {"sockets": list(self.sockets), "lit": {"value": self.lit, "evidence": "the lamp as seen"}}
        if not self.hidden_plug or focus:
            facts["plugged_into"] = self.plugged if self.plugged is not None else "nothing"
        return facts

    def goal(self, facts):
        return {"status": "holds" if facts.get("lit") is True else "fails", "evidence": f"lit={facts.get('lit')}"}

    def plug_candidates(self, facts, limit, history):
        tried = {entry["binding"]["roles"]["socket"] for entry in history if entry["skill"] == "plug_in" and entry["judgement"] != "as_predicted"}
        return [{"roles": {"socket": socket}, "parameters": {}, "evidence": "a socket in view"} for socket in facts.get("sockets", []) if socket not in tried][:limit]

    def socket_known_live(self, facts, binding):
        # Experience: socket b worked in two records; nothing is known of the others.
        return "holds" if binding["roles"]["socket"] == "b" else "unknown"

    def plug_predict(self, facts, binding):
        return {"plugged_into": binding["roles"]["socket"]}

    def plug_execute(self, facts, binding):
        self.log.append(f"plug_in:{binding['roles']['socket']}")
        self.plugged = binding["roles"]["socket"]
        return {"status": "done", "evidence": "pushed in"}

    def switch_candidates(self, facts, limit, history):
        return [{"roles": {}, "parameters": {}, "evidence": "one switch"}]

    def is_plugged(self, facts, binding):
        where = facts.get("plugged_into")
        if where is None:
            return {"status": "unknown", "evidence": "the plug is not in view"}
        return {"status": "holds" if where != "nothing" else "fails", "evidence": f"plugged into {where}"}

    def switch_predict(self, facts, binding):
        return {"lit": True}

    def switch_execute(self, facts, binding):
        self.log.append("switch_on")
        self.lit = self.plugged in self.live
        return {"status": "done"}

    def model(self, **changes):
        plug = {
            "name": "plug_in",
            "candidates": self.plug_candidates,
            "conditions": [
                {"name": "socket_known_live", "kind": "advisory", "basis": "learned", "check": self.socket_known_live, "support": ["r1", "r2"], "counterexamples": []},
            ],
            "effects": [{"name": "plugged", "predict": self.plug_predict, "support": ["r1", "r2", "r3"], "counterexamples": []}],
            "execute": self.plug_execute,
            "cost_steps": 100,
        }
        switch = {
            "name": "switch_on",
            "candidates": self.switch_candidates,
            "conditions": [
                {"name": "plugged", "kind": "advisory", "basis": "learned", "check": self.is_plugged, "observe": ["plugged_into"], "support": ["r4", "r5", "r6"], "counterexamples": []},
            ],
            "effects": [{"name": "lit", "predict": self.switch_predict, "support": ["r1", "r2", "r3", "r4"], "counterexamples": []}],
            "execute": self.switch_execute,
            "cost_steps": 10,
        }
        model = {"observe": self.observe, "goal": self.goal, "finish": None, "skills": [switch, plug]}
        model.update(changes)
        return model


def run(world: Lamp, ordering: str = "guided", model=None, **bounds):
    rows: list[dict] = []
    summary = run_skill_model(
        model if model is not None else world.model(), {"ordering": ordering, "bounds": {**BOUNDS, **bounds}}, note=rows.append
    )
    return summary, rows


def rows_of(rows, kind):
    return [row for row in rows if row["kind"] == kind]


# ------------------------------------------------------------------ the two situations
def test_the_same_model_chooses_the_direct_sequence_where_its_condition_holds():
    world = Lamp(plugged="b")
    summary, rows = run(world)
    assert summary["goal_observed"] is True and summary["plans"] == [["switch_on"]]
    assert world.log == ["switch_on"]
    assert summary["counters"]["execution_attempts"] == 1 and summary["counters"]["revisions"] == 0


def test_the_same_model_composes_a_preparation_where_the_condition_fails():
    world = Lamp(plugged=None)
    summary, rows = run(world)
    assert summary["goal_observed"] is True
    assert summary["plans"] == [["plug_in", "switch_on"], ["switch_on"]]
    assert world.log == ["plug_in:b", "switch_on"]  # the socket its experience supports, not the first in view
    assert summary["counters"]["revisions"] == 0  # the second search returned the remainder of the first plan
    search = rows_of(rows, "search")[0]
    listed = {(row["skill"], row["binding"]["roles"].get("socket"), tuple(row["after"])): row for row in search["passes"][0]["considered"]}
    direct = listed[("switch_on", None, ())]
    assert direct["conditions"][0]["status"] == "fails" and direct["excluded_by"] is None  # learned: ranked down, not excluded
    assert direct["estimate"] < search["chosen"]["estimate"]
    # The later skill's condition was judged on the fact the earlier skill predicts, and says so.
    after_plug = next(row for row in search["passes"][0]["considered"] if row["skill"] == "switch_on" and row["after"])
    read = after_plug["conditions"][0]["reads"][0]
    assert read["fact"] == "plugged_into" and read["source"] == "predicted" and read["by"] == after_plug["after"][0]


def test_predictions_are_compared_with_what_is_observed_and_never_stored_as_observed():
    world = Lamp(plugged=None)
    _summary, rows = run(world)
    first, second = rows_of(rows, "step")
    assert first["effects"] == [
        {"fact": "plugged_into", "effect": "plugged", "predicted": "b", "observed": "b", "tolerance": 0.0, "verdict": "confirmed"}
    ]
    assert first["judgement"] == "as_predicted" and second["judgement"] == "as_predicted"
    observed = rows_of(rows, "observation")
    assert observed[0]["facts"]["lit"]["value"] is False and observed[1]["facts"]["lit"]["value"] is False  # predicted lit=True is not in it
    assert observed[-1]["facts"]["lit"] == {"value": True, "evidence": "the lamp as seen"}


# ------------------------------------------------------------------------ the orderings
def test_neutral_ordering_ignores_experience_and_pays_for_it_in_attempts():
    live = ("a", "b", "c")  # whichever socket the order of the keys takes first, it works
    guided, _ = run(Lamp(plugged=None, live=live), "guided")
    world = Lamp(plugged=None, live=live)
    neutral, rows = run(world, "neutral")
    assert neutral["goal_observed"] is True
    assert neutral["plans"][0] == ["switch_on"]  # the shortest sequence, whatever its condition says
    assert rows_of(rows, "step")[0]["judgement"] == "failed"  # predicted lit, observed not lit
    assert neutral["counters"]["execution_attempts"] > guided["counters"]["execution_attempts"]
    assert neutral["counters"]["revisions"] >= 1


def test_both_orderings_consider_the_same_candidates_in_the_first_search():
    def considered(ordering):
        _, rows = run(Lamp(plugged=None), ordering)
        return sorted((row["skill"], row["key"], len(row["after"])) for row in rows_of(rows, "search")[0]["passes"][0]["considered"])

    assert considered("guided") == considered("neutral")


def test_a_sequence_that_failed_is_not_chosen_again_while_another_is_complete():
    world = Lamp(plugged=None, live=())  # nothing lights the lamp
    summary, rows = run(world, "neutral")
    assert summary["goal_observed"] is False
    assert summary["plans"][0] == ["switch_on"] and summary["plans"][1] == ["plug_in", "switch_on"]


# ----------------------------------------------------------------- hard and soft conditions
def test_only_a_required_condition_on_a_hard_basis_excludes():
    world = Lamp(plugged=None)
    model = world.model()
    plug = model["skills"][1]
    plug["conditions"].append({"name": "within_reach", "kind": "required", "basis": "geometry", "check": lambda facts, binding: binding["roles"]["socket"] != "b"})
    summary, rows = run(world, model=model)
    excluded = [row for row in rows_of(rows, "search")[0]["passes"][0]["considered"] if row["excluded_by"]]
    assert {row["binding"]["roles"]["socket"] for row in excluded} == {"b"} and all("predicted" not in row for row in excluded)
    assert world.log[0] in ("plug_in:a", "plug_in:c")


def test_a_required_condition_that_is_learned_is_used_as_advisory():
    world = Lamp(plugged=None)
    model = world.model()
    model["skills"][0]["conditions"][0].update(kind="required", basis="learned")
    summary, rows = run(world, model=model)
    start = rows_of(rows, "start")[0]
    assert start["skills"][0]["conditions"][0] == {"name": "plugged", "kind": "advisory", "declared_kind": "required", "basis": "learned", "reliability": 0.8}
    assert summary["goal_observed"] is True
    assert all(row["excluded_by"] is None for row in rows_of(rows, "search")[0]["passes"][0]["considered"])


def test_an_unknown_required_condition_does_not_exclude():
    world = Lamp(plugged=None)
    model = world.model()
    model["skills"][1]["conditions"].append({"name": "within_reach", "kind": "required", "basis": "solver", "check": lambda facts, binding: None})
    summary, _ = run(world, model=model)
    assert summary["goal_observed"] is True and "plug_in:b" in world.log


# -------------------------------------------------------- unknown: observation and widening
def test_an_unknown_condition_names_facts_that_are_observed_again_before_acting():
    world = Lamp(plugged="b", hidden_plug=True)
    summary, rows = run(world)
    observations = rows_of(rows, "observation")
    assert observations[0]["focus"] is None and "plugged_into" not in observations[0]["facts"]
    assert observations[1]["focus"] == ["plugged_into"] and observations[1]["facts"]["plugged_into"]["value"] == "b"
    assert summary["counters"]["focus_observations"] == 1 and summary["plans"] == [["switch_on"]]
    assert world.log == ["switch_on"]


def test_focus_observations_are_bounded():
    world = Lamp(plugged="b", hidden_plug=True)
    summary, _ = run(world, max_focus_observations=0)
    assert summary["counters"]["focus_observations"] == 0 and summary["counters"]["observations"] <= 1 + summary["counters"]["execution_attempts"]


def test_candidate_lists_are_widened_when_the_first_pass_leaves_doubt():
    world = Lamp(plugged=None, live=("d",), sockets=("a", "c", "d"))
    model = world.model()
    # Experience now speaks for socket d, which a list of two does not reach.
    model["skills"][1]["conditions"][0]["check"] = lambda facts, binding: "holds" if binding["roles"]["socket"] == "d" else "fails"
    summary, rows = run(world, model=model, initial_candidates=2, max_candidates=3, widen_below=0.6)
    search = rows_of(rows, "search")[0]
    assert [told["limit"] for told in search["passes"]] == [2, 3]
    assert "widened" in search["why"] and world.log[0] == "plug_in:d"


# ------------------------------------------------------------------ feedback and revision
def test_a_contradicted_prediction_invalidates_what_rested_on_it_and_the_plan_is_revised():
    world = Lamp(plugged=None, live=("a", "b", "c"))
    model = world.model()

    def slips(facts, binding):
        world.log.append(f"plug_in:{binding['roles']['socket']}")
        if binding["roles"]["socket"] == "b" and world.log.count("plug_in:b") == 1:
            return {"status": "done"}  # reports done; the plug is not in
        world.plugged = binding["roles"]["socket"]
        return {"status": "done"}

    model["skills"][1]["execute"] = slips
    summary, rows = run(world, model=model)
    first = rows_of(rows, "step")[0]
    assert first["effects"][0]["verdict"] == "contradicted" and first["judgement"] == "failed"
    assert first["invalidated"] and first["invalidated"][0]["condition"] == "plugged" and first["invalidated"][0]["fact"] == "plugged_into"
    revision = rows_of(rows, "revision")[0]
    assert revision["after_judgement"] == "failed" and revision["remainder_of_last_plan"] == ["switch_on"]
    assert summary["goal_observed"] is True and summary["counters"]["revisions"] == 1
    assert world.log[1] != "plug_in:b"  # the generator was given the history and offered other sockets


def test_revisions_and_executed_steps_are_bounded():
    world = Lamp(plugged="b", live=())
    summary, _ = run(world, max_revisions=1)
    assert summary["goal_observed"] is False and summary["why"].startswith("the bound on revisions")
    # switch_on fails; the one revision plugs in elsewhere and switches on again, which is its remainder; then the bound.
    assert summary["plans"] == [["switch_on"], ["plug_in", "switch_on"], ["switch_on"]]
    assert summary["counters"]["execution_attempts"] == 3 and summary["counters"]["revisions"] == 1
    world = Lamp(plugged="b", live=())
    summary, _ = run(world, max_execution_attempts=1, max_revisions=2)
    assert summary["why"].startswith("the bound on executed steps") and summary["counters"]["execution_attempts"] == 1


def test_a_deviation_and_a_failing_completion_check_are_judged():
    world = Lamp(plugged="b")
    model = world.model()
    model["skills"][0]["deviation"] = lambda before, after, binding: [{"what": "the fuse blew", "evidence": "smoke"}]
    _, rows = run(world, model=model, max_revisions=0)
    assert rows_of(rows, "step")[0]["judgement"] == "deviated" and rows_of(rows, "step")[0]["deviations"][0]["what"] == "the fuse blew"
    world = Lamp(plugged="b")
    model = world.model()
    model["skills"][0]["completion"] = lambda before, after, binding: {"status": "fails", "evidence": "dim"}
    _, rows = run(world, model=model, max_revisions=0)
    assert rows_of(rows, "step")[0]["judgement"] == "failed" and rows_of(rows, "step")[0]["completion"] == {"status": "fails", "evidence": "dim"}


def test_a_cancelled_execution_is_judged_by_what_the_model_declares_for_its_reason():
    world = Lamp(plugged="b")
    model = world.model()

    def stopped(facts, binding):
        world.lit = True
        return {"status": "cancelled", "reason": "end_stop", "evidence": "the monitor cancelled the move"}

    model["skills"][0]["execute"] = stopped
    model["skills"][0]["after_cancel"] = {"end_stop": "check"}
    summary, rows = run(world, model=model)
    assert rows_of(rows, "step")[0]["judgement"] == "as_predicted" and summary["goal_observed"] is True
    world = Lamp(plugged="b")
    model = world.model()
    model["skills"][0]["execute"] = stopped
    _, rows = run(world, model=model, max_revisions=0)
    assert rows_of(rows, "step")[0]["judgement"] == "failed"  # a reason the model does not declare


def test_functions_of_a_model_that_raise_are_told_and_do_not_end_the_episode():
    world = Lamp(plugged=None)
    model = world.model()
    model["skills"][1]["candidates"] = lambda facts, limit, history: 1 / 0
    summary, rows = run(world, model=model)
    errors = [row for row in rows_of(rows, "search")[0]["passes"][0]["considered"] if "generator_error" in row]
    assert errors and "ZeroDivisionError" in errors[0]["generator_error"]
    assert summary["plans"][0] == ["switch_on"]  # what is left


def test_finish_runs_once_when_the_goal_is_observed():
    world = Lamp(plugged="b")
    calls = []
    summary, rows = run(world, model=world.model(finish=lambda facts: calls.append(facts.get("lit"))))
    assert calls == [True] and rows_of(rows, "goal_observed")[0]["finish"] is True


# ------------------------------------------------- the model's own account (framework 0.12.0)
KINDS_OF_THE_PREPARATION_RUN = [
    "start", "observation", "search", "step_start", "observation", "step", "search", "step_start", "observation", "step", "goal_observed", "end",
]


def test_a_model_without_an_account_runs_as_before_row_for_row():
    """The rows of a model that names no `conclude` are what they were before the entry existed: the same kinds in the same order."""
    summary, rows = run(Lamp(plugged=None))

    assert [row["kind"] for row in rows] == KINDS_OF_THE_PREPARATION_RUN
    assert "conclusion" not in summary and set(summary) == {"goal_observed", "why", "episode_end", "plans", "counters"}
    # Naming none is the same as not having the entry.
    again, again_rows = run(Lamp(plugged=None), model=Lamp(plugged=None).model(conclude=None))
    assert [row["kind"] for row in again_rows] == KINDS_OF_THE_PREPARATION_RUN and "conclusion" not in again


def test_the_account_of_a_model_is_recorded_once_at_the_end_and_decides_nothing():
    world = Lamp(plugged=None)
    seen = []

    def conclude(facts, history, end):
        seen.append((facts.get("lit"), [entry["skill"] for entry in history], dict(end)))
        history.clear()  # what it is handed is a copy
        end["plans"].append(["made up"])
        return {
            "task": "complete",
            "requirements": [{"name": "nothing else switched", "status": "held", "evidence": "no other lamp lit at any look"}],
            "revision_request": {"what": "the condition of plug_in", "why": "socket a was never tried", "evidence": ["step 0", "search 0"]},
            "evidence": "lit after switch_on",
        }

    summary, rows = run(world, model=world.model(conclude=conclude))

    assert [row["kind"] for row in rows] == [*KINDS_OF_THE_PREPARATION_RUN, "conclusion"]  # after the planner's own end, once
    assert len(seen) == 1 and seen[0][0] is True and seen[0][1] == ["plug_in", "switch_on"]
    assert seen[0][2]["goal_observed"] is True and seen[0][2]["why"] == "the goal is observed"
    told = rows[-1]
    assert told["task"] == "complete" and told["error"] is None and told["problems"] == []
    assert told["requirements"] == [{"name": "nothing else switched", "status": "held", "evidence": "no other lamp lit at any look"}]
    assert told["revision_request"] == {"what": "the condition of plug_in", "why": "socket a was never tried", "evidence": ["step 0", "search 0"]}
    assert summary["conclusion"] == {key: value for key, value in told.items() if key != "kind"}
    # What the function did to its arguments reached nothing, and nothing was executed after it.
    assert summary["plans"] == [["plug_in", "switch_on"], ["switch_on"]] and world.log == ["plug_in:b", "switch_on"]
    assert rows_of(rows, "end")[0]["plans"] == [["plug_in", "switch_on"], ["switch_on"]]


def test_an_account_is_given_at_every_ending_also_where_the_goal_was_not_reached():
    world = Lamp(plugged=None, live=())  # no socket is live: nothing reaches the goal
    summary, rows = run(
        world,
        model=world.model(conclude=lambda facts, history, end: {"task": "incomplete", "evidence": end["why"], "revision_request": None}),
    )

    assert summary["goal_observed"] is False and rows[-1]["kind"] == "conclusion" and rows[-2]["kind"] == "end"
    assert summary["conclusion"]["task"] == "incomplete" and summary["conclusion"]["evidence"] == summary["why"]
    assert summary["conclusion"]["requirements"] == [] and summary["conclusion"]["revision_request"] is None


def test_an_account_sends_no_control_step_and_one_that_raises_is_told():
    world = Lamp(plugged="b")
    gate = ToolGate(Bounds())
    phases = []

    def moves(facts, history, end):
        phases.append(gate.phase)
        gate.before("get_observation")  # looking is allowed
        gate.before("move_to_pose")  # moving is not

    rows: list[dict] = []
    summary = Planner(world.model(conclude=moves), {"ordering": "guided", "bounds": BOUNDS}, gate=gate, note=rows.append).run()

    assert phases == ["conclude"] and gate.execution["motion"] == 0 and gate.phase == "idle"
    told = summary["conclusion"]
    assert told["task"] == "unknown" and "ToolRefused" in told["error"] and "`conclude` phase" in told["error"]
    assert summary["goal_observed"] is True  # the episode is what it was


def test_an_account_that_is_not_of_the_form_is_kept_as_bounded_text_and_says_so():
    from friday_agent.isolation.planner import ACCOUNT_TEXT, account

    told = account({"task": "done", "requirements": [{"name": "r", "status": "kept"}, "words"], "revision_request": "later", "evidence": "x" * 5000})
    assert told["task"] == "unknown" and told["requirements"] == [{"name": "r", "status": "unknown", "evidence": ""}]
    assert told["revision_request"] is None and len(told["evidence"]) == ACCOUNT_TEXT
    assert [problem.split(" is ")[0] for problem in told["problems"]] == ["task", "requirements[0].status", "requirements[1]", "revision_request"]
    words = account("the lamp is lit")
    assert words["task"] == "unknown" and words["evidence"] == "the lamp is lit" and "no mapping" in words["problems"][0]
    request = account({"task": "unknown", "revision_request": {"what": "w", "why": "y", "evidence": "one pointer"}})
    assert request["revision_request"] == {"what": "w", "why": "y", "evidence": ["one pointer"]} and request["problems"] == []
    with pytest.raises(ValueError, match="conclude is not a function"):
        Planner(Lamp(plugged="b").model(conclude="conclude"), {"ordering": "guided", "bounds": BOUNDS})


# ----------------------------------------------------------------------------- the gate
def test_the_gate_refuses_motion_outside_execution_and_everything_while_loading():
    gate = ToolGate(Bounds())
    with pytest.raises(ToolRefused, match="while the source is loaded"):
        gate.before("get_observation")
    gate.phase = "search"
    gate.before("get_observation")
    with pytest.raises(ToolRefused, match="`search` phase"):
        gate.before("move_to_pose")
    gate.phase = "execute"
    gate.before("move_to_pose")
    assert gate.execution["motion"] == 1


def test_the_gate_bounds_solver_and_perception_calls_of_observation_and_search():
    gate = ToolGate(dataclasses.replace(Bounds(), max_solver_calls=2, max_perception_calls=1))
    gate.phase = "search"
    gate.before("solve_ik")
    gate.before("solve_ik")
    with pytest.raises(ToolRefused, match="solver calls"):
        gate.before("solve_ik")
    gate.phase = "observe"
    gate.before("segment_text")
    with pytest.raises(ToolRefused, match="perception calls"):
        gate.before("segment_text")
    gate.phase = "execute"
    gate.before("solve_ik")
    gate.before("segment_text")
    assert gate.planning == {"solver": 2, "perception": 1} and gate.execution["solver"] == 1


def test_the_gate_learns_the_end_of_the_episode_from_a_truncated_motion():
    gate = ToolGate(Bounds())
    gate.after("get_observation", type("R", (), {"truncated": True})())
    assert gate.over is False
    gate.after("move_to_pose", type("R", (), {"truncated": True})())
    assert gate.over is True


def test_a_planner_stops_when_the_episode_is_over():
    world = Lamp(plugged=None)
    gate = ToolGate(Bounds())
    model = world.model()
    inner = model["skills"][1]["execute"]

    def ends(facts, binding):
        gate.over = True
        return inner(facts, binding)

    model["skills"][1]["execute"] = ends
    rows: list[dict] = []
    summary = Planner(model, {"ordering": "guided", "bounds": BOUNDS}, gate=gate, note=rows.append).run()
    assert summary["why"] == "the episode ended" and world.log == ["plug_in:b"]


# ------------------------------------------------- how the episode ended (framework 0.14.0)
# What the gate reads of the result of a motion tool when the episode has ended: an action names the public
# reason in the details of its error, a single step in its diagnostics.
ACTION_AT_THE_END = SimpleNamespace(truncated=True, error=SimpleNamespace(details={"reason": "declared_done", "action": "move_to_pose"}), diagnostics={})
STEP_AT_THE_END = SimpleNamespace(truncated=True, error=None, diagnostics={"step_index": 7, "episode_end": "step_budget"})


def test_the_gate_keeps_the_public_reason_of_the_end_as_the_first_truncated_result_names_it():
    gate = ToolGate(Bounds())
    assert gate.ended is None
    # A cancelled action carries a reason as well, and is not the end of the episode.
    gate.after("move_to_pose", SimpleNamespace(truncated=False, error=SimpleNamespace(details={"reason": "cancel:watch"}), diagnostics={}))
    assert gate.over is False and gate.ended is None
    gate.after("get_observation", ACTION_AT_THE_END)  # no tool that sends control steps
    assert gate.over is False and gate.ended is None
    gate.after("move_to_pose", ACTION_AT_THE_END)
    assert gate.over is True and gate.ended == "declared_done"
    gate.after("step", STEP_AT_THE_END)
    assert gate.ended == "declared_done"  # the first reason is the one that is kept
    single = ToolGate(Bounds())
    single.after("step", STEP_AT_THE_END)
    assert single.over is True and single.ended == "step_budget"


@pytest.mark.parametrize(
    "result",
    [
        type("R", (), {"truncated": True})(),
        SimpleNamespace(truncated=True, error=None, diagnostics=None),
        SimpleNamespace(truncated=True, error=SimpleNamespace(details=None), diagnostics={"episode_end": 7}),
        SimpleNamespace(truncated=True, error=SimpleNamespace(details={"reason": ""}), diagnostics={}),
        SimpleNamespace(truncated=True, error=SimpleNamespace(details=["reason"]), diagnostics="episode_end"),
    ],
    ids=["no fields", "nothing in them", "no text", "an empty text", "no mappings"],
)
def test_a_truncated_result_that_names_no_reason_ends_the_episode_without_one(result):
    gate = ToolGate(Bounds())
    gate.after("go_home", result)
    assert gate.over is True and gate.ended is None


@pytest.mark.parametrize(
    ("tool", "result", "reason"),
    [("move_to_pose", ACTION_AT_THE_END, "declared_done"), ("step", STEP_AT_THE_END, "step_budget")],
    ids=["an action", "a single step"],
)
def test_the_end_row_says_by_which_public_reason_the_episode_ended(tool, result, reason):
    world = Lamp(plugged=None)
    gate = ToolGate(Bounds())
    model = world.model()
    inner = model["skills"][1]["execute"]
    handed: list = []

    def ends(facts, binding):
        gate.before(tool)
        gate.after(tool, result)  # as the stand-in of the tool does with what the host answered
        return inner(facts, binding)

    model["skills"][1]["execute"] = ends
    model["conclude"] = lambda facts, history, end: handed.append(end["episode_end"]) or {"task": "unknown"}
    rows: list[dict] = []
    summary = Planner(model, {"ordering": "guided", "bounds": BOUNDS}, gate=gate, note=rows.append).run()

    end = rows_of(rows, "end")[0]
    assert end["why"] == summary["why"] == "the episode ended"  # the words of the planner are what they were
    assert end["episode_end"] == summary["episode_end"] == reason
    assert rows_of(rows, "step")[0]["episode_over"] is True and world.log == ["plug_in:b"]
    assert handed == [reason]  # the model's own account receives it in the summary of the end


def test_an_episode_that_the_planner_ended_by_itself_names_no_reason_of_an_end():
    reached, reached_rows = run(Lamp(plugged="b"))
    bounded, bounded_rows = run(Lamp(plugged="b", live=()), max_execution_attempts=1)

    assert reached["why"] == "the goal is observed" and bounded["why"].startswith("the bound on executed steps")
    for summary, rows in ((reached, reached_rows), (bounded, bounded_rows)):
        assert summary["episode_end"] is None and rows_of(rows, "end")[0]["episode_end"] is None


def test_an_end_of_the_episode_met_by_finish_is_told_beside_the_observed_goal():
    world = Lamp(plugged="b")
    gate = ToolGate(Bounds())

    def finish(facts):
        gate.before("go_home")
        gate.after("go_home", ACTION_AT_THE_END)

    summary = Planner(world.model(finish=finish), {"ordering": "guided", "bounds": BOUNDS}, gate=gate).run()

    assert summary["goal_observed"] is True and summary["why"] == "the goal is observed"
    assert summary["episode_end"] == "declared_done"


# ------------------------------------------------------------------------- small pieces
def test_reliability_is_laplace_smoothed():
    assert reliability([], []) == 0.5 and reliability(["a", "b"], []) == 0.75 and reliability(["a"], ["b", "c", "d"]) == pytest.approx(2 / 6)


def test_keys_ignore_evidence_and_round_numbers():
    one = key_of("s", {"roles": {"thing": "a"}, "parameters": {"x": 0.12341}, "evidence": "seen"})
    assert one == key_of("s", {"roles": {"thing": "a"}, "parameters": {"x": 0.12344}, "evidence": "other"})
    assert one != key_of("s", {"roles": {"thing": "a"}, "parameters": {"x": 0.1236}})


def test_plain_refuses_what_is_not_data():
    import numpy as np

    assert plain({"a": np.array([1.0, 2.0]), "b": (np.float64(3.0), "x")}) == {"a": [1.0, 2.0], "b": [3.0, "x"]}
    with pytest.raises(ValueError):
        plain(object())
    with pytest.raises(ValueError):
        plain(float("nan"))


def test_facts_hand_out_copies():
    facts = Facts({"place": {"value": [1, 2], "source": "observed", "evidence": "", "by": None}})
    facts.get("place").append(3)
    assert facts.get("place") == [1, 2] and facts.source("place") == "observed" and facts.known("other") is False


def test_bounds_and_ordering_are_checked():
    with pytest.raises(ValueError):
        Bounds(max_depth=0)
    with pytest.raises(ValueError):
        Bounds(initial_candidates=7, max_candidates=6)
    with pytest.raises(ValueError):
        Bounds.from_mapping({"max_depth": 3})
    with pytest.raises(ValueError, match="ordering"):
        Planner(Lamp(plugged="b").model(), {"ordering": "best", "bounds": BOUNDS})
    with pytest.raises(ValueError, match="skill model"):
        Planner({"observe": None}, {"ordering": "guided", "bounds": BOUNDS})


def test_a_generator_is_called_once_in_a_search_for_the_facts_it_read():
    world = Lamp(plugged=None)
    calls = []
    model = world.model()
    inner = model["skills"][0]["candidates"]

    def counted(facts, limit, history):
        calls.append(limit)
        return inner(facts, limit, history)

    model["skills"][0]["candidates"] = counted  # reads no fact: the same on every node of a search
    summary, rows = run(world, model=model)
    assert len(calls) == summary["counters"]["searches"]  # one pass each, one call per pass
    assert summary["counters"]["generator_reuses"] > 0
    listed = [row for row in rows_of(rows, "search")[0]["passes"][0]["considered"] if row["skill"] == "switch_on"]
    assert len(listed) > 1  # and still considered after every node


# ------------------------------------------------------------------ a pool of candidates (framework 0.18.0)
# The user's instruction of 2026-11-19 (PROJECT.md D59), item 4: "Retain a bounded set of distinct candidates",
# "Experience may prioritize candidates or guide an initially restricted search, with bounded expansion when that
# search fails", and item 6: "the same scene-derived candidate pool and feasibility checks, with neutral versus
# experience-guided ordering or initial restriction and expansion". A skill that declares `pool` hands the planner
# its whole bounded pool, in the order the model prefers, and the planner makes the restriction of a pass: in the
# model's order when guided, in the order of the keys when neutral. Nothing changes for a skill without the entry.
SIX = ("a", "b", "c", "d", "e", "f")


def pooled(world: Lamp, order=SIX, *, asked=None, cost=None, rejected=(), tool=None, **changes):
    """The lamp's model with a pool of sockets: the generator lists every socket in ``order``, whatever ``limit`` is."""

    def candidates(facts, limit, history):
        if asked is not None:
            asked.append(limit)
        if tool is not None:
            tool()
        found = []
        for socket in order:
            item = {"roles": {"socket": socket}, "parameters": {}, "evidence": f"socket {socket}"}
            if cost is not None and socket in cost:
                item["cost_steps"] = cost[socket]
            if socket in rejected:
                item["rejected"] = f"socket {socket} is behind the shelf"
            found.append(item)
        return found

    model = world.model(**changes)
    model["skills"][1] = {**model["skills"][1], "candidates": candidates, "pool": True}
    # Nothing the model has learned separates the sockets here: what orders them is the order of the pool.
    model["skills"][1]["conditions"] = [{**model["skills"][1]["conditions"][0], "check": lambda facts, binding: "holds"}]
    return model


def considered(rows, search=0, index=0, skill="plug_in", depth=1):
    told = rows_of(rows, "search")[search]["passes"][index]
    return [row["binding"]["roles"]["socket"] for row in told["considered"] if row["skill"] == skill and row["depth"] == depth]


def test_a_pool_is_asked_for_whole_and_the_planner_restricts_a_pass_in_the_models_order():
    world = Lamp(plugged=None, live=("e",), sockets=SIX)
    asked: list[int] = []
    order = ("e", "c", "a", "f", "b", "d")  # what the model prefers, best first
    summary, rows = run(world, model=pooled(world, order, asked=asked))

    assert set(asked) == {BOUNDS["max_candidates"]}  # never the limit of a pass: the pool is the generator's whole list
    assert considered(rows) == ["e", "c", "a"]  # the first pass: the first three of the model's order
    assert rows_of(rows, "search")[0]["passes"][0]["limit"] == BOUNDS["initial_candidates"]
    assert world.log[0] == "plug_in:e"


def test_under_neutral_a_pool_is_restricted_in_the_order_of_the_keys_whatever_the_model_prefers():
    def first_pass(order, ordering):
        world = Lamp(plugged=None, live=SIX, sockets=SIX)
        _, rows = run(world, ordering, model=pooled(world, order))
        return considered(rows)

    forwards, backwards = ("a", "b", "c", "d", "e", "f"), ("f", "e", "d", "c", "b", "a")
    by_key = sorted(SIX, key=lambda socket: key_of("plug_in", {"roles": {"socket": socket}, "parameters": {}}))[:3]

    assert first_pass(forwards, "neutral") == first_pass(backwards, "neutral") == by_key
    assert first_pass(forwards, "guided") == ["a", "b", "c"] and first_pass(backwards, "guided") == ["f", "e", "d"]


def test_both_orderings_have_the_same_pool_once_the_lists_are_widened_and_the_generator_is_not_asked_again():
    def widened(ordering):
        world = Lamp(plugged=None, live=("e",), sockets=SIX)
        asked: list[int] = []
        summary, rows = run(world, ordering, model=pooled(world, ("e", "c", "a", "f", "b", "d"), asked=asked), widen_below=1.0)
        search = rows_of(rows, "search")[0]
        assert [told["limit"] for told in search["passes"]] == [BOUNDS["initial_candidates"], BOUNDS["max_candidates"]]
        return sorted(considered(rows, index=1)), len(asked), summary["counters"]["searches"]

    guided, neutral = widened("guided"), widened("neutral")

    assert guided[0] == neutral[0] == sorted(SIX)  # the same pool under both orderings
    assert guided[1] == guided[2] and neutral[1] == neutral[2]  # one call in a search: the second pass uses the first's pool


def test_a_pool_longer_than_the_bound_is_cut_in_the_models_order_and_the_record_says_so():
    world = Lamp(plugged=None, live=("a",), sockets=SIX)
    summary, rows = run(world, model=pooled(world, SIX), initial_candidates=2, max_candidates=4, widen_below=1.0)
    told = rows_of(rows, "search")[0]["passes"][0]["generation"][0]

    assert [item["key"] for item in told["pool"]] == [key_of("plug_in", {"roles": {"socket": socket}, "parameters": {}}) for socket in "abcd"]
    assert told["returned"] == 6 and told["dropped_beyond_the_pool"] == 2 and told["asked"] == 4
    assert considered(rows, index=1) == ["a", "b", "c", "d"]


def test_a_candidate_of_a_pool_can_carry_its_own_cost_and_the_cheapest_of_equal_estimates_is_chosen():
    world = Lamp(plugged=None, live=SIX, sockets=SIX)
    model = pooled(world, ("a", "b", "c"), cost={"a": 300, "b": 40, "c": 200})
    model["skills"][1]["conditions"] = []  # nothing separates the sockets but what each costs
    summary, rows = run(world, model=model)
    search = rows_of(rows, "search")[0]
    listed = {row["binding"]["roles"]["socket"]: row for row in search["passes"][0]["considered"] if row["skill"] == "plug_in"}

    assert world.log[0] == "plug_in:b"
    assert search["chosen"]["cost_steps"] == 40 + 10  # the candidate's own cost and the switch's
    assert {socket: row["cost_steps"] for socket, row in listed.items()} == {"a": 300.0, "b": 40.0, "c": 200.0}
    assert sorted(plan["cost_steps"] for plan in search["passes"][0]["complete"] if len(plan["steps"]) == 2) == [50.0, 210.0, 310.0]
    # Under the neutral ordering no cost is used: the shortest sequence, candidates in the order of their keys.
    neutral_world = Lamp(plugged=None, live=SIX, sockets=SIX)
    other = pooled(neutral_world, ("a", "b", "c"), cost={"a": 300, "b": 40, "c": 200})
    other["skills"][1]["conditions"] = []
    run(neutral_world, "neutral", model=other)
    first = sorted(("a", "b", "c"), key=lambda socket: key_of("plug_in", {"roles": {"socket": socket}, "parameters": {}}))[0]
    assert "plug_in:" + first in neutral_world.log


def test_a_candidate_without_a_cost_of_its_own_costs_what_the_skill_declares():
    world = Lamp(plugged=None, live=SIX, sockets=SIX)
    summary, rows = run(world, model=pooled(world, ("a", "b"), cost={"b": -1}))  # a cost that is no cost is not used
    search = rows_of(rows, "search")[0]

    assert {plan["cost_steps"] for plan in search["passes"][0]["complete"] if len(plan["steps"]) == 2} == {110.0}
    assert all("cost_steps" not in row for row in search["passes"][0]["considered"] if row["skill"] == "plug_in")


def test_what_a_pool_rejected_is_recorded_with_its_reason_and_is_never_considered():
    world = Lamp(plugged=None, live=("c",), sockets=SIX)
    summary, rows = run(world, model=pooled(world, ("a", "b", "c", "d"), rejected=("a", "d")), widen_below=1.0)
    search = rows_of(rows, "search")[0]
    told = search["passes"][0]["generation"][0]

    assert considered(rows) == ["b", "c"] and considered(rows, index=1) == ["b", "c"]
    assert [(item["binding"]["roles"]["socket"], item["why"]) for item in told["rejected"]] == [
        ("a", "socket a is behind the shelf"),
        ("d", "socket d is behind the shelf"),
    ]
    assert told["returned"] == 4 and [item["rank"] for item in told["pool"]] == [0, 1]
    assert summary["counters"]["candidates_rejected"] == 2 * summary["counters"]["pool_generator_calls"]


def test_every_generator_call_of_a_pool_is_recorded_with_what_it_cost_and_reused_calls_are_not_listed_again():
    gate = ToolGate()
    world = Lamp(plugged=None, live=("e",), sockets=SIX)
    rows: list[dict] = []
    model = pooled(world, ("e", "c", "a", "f", "b", "d"), tool=lambda: [gate.before("solve_ik"), gate.before("solve_ik"), gate.before("segment_text")])
    summary = run_skill_model(model, {"ordering": "guided", "bounds": {**BOUNDS, "widen_below": 1.0}}, gate=gate, note=rows.append)
    search = rows_of(rows, "search")[0]
    first, second = search["passes"]

    assert [(told["skill"], told["after"], told["asked"], told["solver_calls"], told["perception_calls"]) for told in first["generation"]] == [
        ("plug_in", [], BOUNDS["max_candidates"], 2, 1)
    ]
    assert [item["rank"] for item in first["generation"][0]["pool"]] == [0, 1, 2, 3, 4, 5]
    assert second["generation"] == []  # the wider pass asked no generator again: the pool of the first pass was used
    assert search["solver_calls"] == 2 and search["perception_calls"] == 1
    counters = summary["counters"]
    assert counters["pool_generator_calls"] == counters["searches"] and counters["solver_calls_generation"] == 2 * counters["searches"]
    assert counters["perception_calls_generation"] == counters["searches"] and counters["pool_candidates"] == 6 * counters["searches"]
    # Each candidate that is considered says where it stood in the model's order.
    assert [row["pool_rank"] for row in first["considered"] if row["skill"] == "plug_in" and row["depth"] == 1] == [0, 1, 2]


def test_a_model_without_a_pool_runs_as_before_row_for_row():
    world = Lamp(plugged=None)
    summary, rows = run(world)
    search = rows_of(rows, "search")[0]

    assert all("generation" not in told for told in search["passes"])
    assert all("pool_rank" not in row and "cost_steps" not in row for told in search["passes"] for row in told["considered"])
    assert not {"pool_generator_calls", "pool_candidates", "candidates_rejected", "solver_calls_generation", "perception_calls_generation"} & set(summary["counters"])
    # A generator without the entry is asked for the limit of a pass, and an entry `rejected` means nothing to it.
    asked: list[int] = []
    other = Lamp(plugged=None, live=("d",), sockets=("a", "c", "d"))
    model = other.model()
    inner = model["skills"][1]["candidates"]

    def counted(facts, limit, history):
        asked.append(limit)
        return [{**item, "rejected": "no"} for item in inner(facts, limit, history)]

    model["skills"][1]["candidates"] = counted
    model["skills"][1]["conditions"][0]["check"] = lambda facts, binding: "holds" if binding["roles"]["socket"] == "d" else "fails"
    summary, rows = run(other, model=model, initial_candidates=2, max_candidates=3, widen_below=0.6)
    assert asked[:2] == [2, 3] and other.log[0] == "plug_in:d"


def test_the_pool_of_a_skill_is_declared_as_true_or_false():
    world = Lamp(plugged="b")
    model = world.model()
    model["skills"][1]["pool"] = "yes"
    with pytest.raises(ValueError, match="pool"):
        Planner(model, {"ordering": "guided", "bounds": BOUNDS})
