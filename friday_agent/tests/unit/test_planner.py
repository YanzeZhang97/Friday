"""The planner: bounded search over a skill model, execution, checks and bounded revision.

The world of these tests is a lamp that lights when it is switched on while it
is plugged into a live socket. Nothing here is a robot task: the tests are about
the generic mechanism.
"""

from __future__ import annotations

import dataclasses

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
