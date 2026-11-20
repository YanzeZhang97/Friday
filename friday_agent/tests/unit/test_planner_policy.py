"""Search policy 2 of the planner: the motions of the next step are validated before it is executed.

The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "The selector does not certify feasibility.
If a candidate produces no validated motion, search must be able to consider alternatives within a bound. Candidates
deferred for weak experience or low scores should remain recoverable. A timeout is not proof of permanent
impossibility. Do not unconditionally stop widening merely because a symbolic plan exists. Version any search-policy
changes separately. Validating the next skill's relevant motions and revalidating as the scene changes is sufficient
initially; full-plan geometric certification is not required."

The world is the lamp of ``test_planner``: nothing here is a robot task. A socket stands for a candidate, and the
"route" to a socket for the motions a step would need.
"""

from __future__ import annotations

import pytest

from friday_agent.isolation.planner import Planner, ToolGate, ToolRefused, key_of, run_skill_model

from test_planner import BOUNDS, Lamp, rows_of

POLICY = {"version": 2, "max_validations": 8}
ABC = ("a", "b", "c")


def with_routes(world: Lamp, routes, *, calls=None, read=("sockets",), required_plug=True, **changes):
    """The lamp's model whose ``plug_in`` declares ``validate``: ``routes`` says what the validation of a socket returns."""

    def validate(facts, binding):
        for name in read:
            facts.get(name)
        socket = binding["roles"]["socket"]
        if calls is not None:
            calls.append(socket)
        said = routes.get(socket, "validated")
        if callable(said):
            said = said(facts, binding)
        return said if isinstance(said, dict) else {"status": said, "evidence": f"the route to socket {socket}"}

    model = world.model(**changes)
    model["skills"][1] = {**model["skills"][1], "validate": validate}
    if required_plug:
        # Switching on without a plug is excluded here, so that every complete sequence starts by plugging in.
        model["skills"][0]["conditions"] = [{**model["skills"][0]["conditions"][0], "kind": "required", "basis": "definition"}]
    return model


def run2(world: Lamp, model, ordering: str = "guided", policy=POLICY, gate=None, **bounds):
    rows: list[dict] = []
    options = {"ordering": ordering, "bounds": {**BOUNDS, **bounds}}
    if policy is not None:
        options["policy"] = policy
    summary = run_skill_model(model, options, note=rows.append, gate=gate)
    return summary, rows


def key(socket: str) -> str:
    return key_of("plug_in", {"roles": {"socket": socket}, "parameters": {}})


def validations(rows, search=0):
    return [(item["binding"]["roles"]["socket"], item["status"]) for item in rows_of(rows, "search")[search]["validations"]]


# ------------------------------------------------------------------ the policy is its own, versioned entry
def test_without_a_policy_a_model_that_declares_a_validation_runs_as_it_did_row_for_row():
    plain_world, world = Lamp(plugged=None, live=ABC), Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    _, before = run2(plain_world, plain_world.model(), policy=None)
    summary, after = run2(world, with_routes(world, {"b": "refused"}, calls=calls, required_plug=False), policy=None)

    assert calls == [] and after == before  # the function is not called and no row differs
    assert "validations" not in summary["counters"] and world.log == plain_world.log


def test_version_1_is_the_search_as_it_was_and_the_entry_is_checked():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    _, as_before = run2(Lamp(plugged=None, live=ABC), Lamp(plugged=None, live=ABC).model(), policy=None)
    _, rows = run2(world, with_routes(world, {"b": "refused"}, calls=calls, required_plug=False), policy={"version": 1})
    assert calls == [] and [row["kind"] for row in rows] == [row["kind"] for row in as_before]

    for bad in ({"version": 3, "max_validations": 8}, {"version": 2}, {"version": 2, "max_validations": 0}, {"version": 2, "max_validations": 2.0},
                {"version": 2, "max_validations": 8, "more": 1}, {"version": "2", "max_validations": 8}, "2", {"version": 1, "max_validations": 8}):
        with pytest.raises(ValueError, match="search policy"):
            Planner(world.model(), {"ordering": "guided", "bounds": BOUNDS, "policy": bad})


def test_the_start_row_names_the_policy_only_when_one_is_given():
    world = Lamp(plugged="b")
    _, rows = run2(world, with_routes(world, {}))
    _, plain_rows = run2(Lamp(plugged="b"), Lamp(plugged="b").model(), policy=None)

    assert rows_of(rows, "start")[0]["search_policy"] == POLICY and "search_policy" not in rows_of(plain_rows, "start")[0]


# ------------------------------------------------------------------ validation before execution
def test_the_first_step_of_the_chosen_sequence_is_validated_before_it_is_executed():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    order: list[str] = []
    model = with_routes(world, {}, calls=calls)
    execute = model["skills"][1]["execute"]
    model["skills"][1]["validate"] = (lambda inner: lambda facts, binding: (order.append("validate"), inner(facts, binding))[1])(model["skills"][1]["validate"])
    model["skills"][1]["execute"] = lambda facts, binding: (order.append("execute"), execute(facts, binding))[1]

    summary, rows = run2(world, model)

    assert order == ["validate", "execute"] and calls == ["b"] and world.log == ["plug_in:b", "switch_on"]
    assert summary["goal_observed"] is True
    told = rows_of(rows, "search")[0]["validations"]
    assert [(item["skill"], item["key"], item["status"], item["evidence"]) for item in told] == [("plug_in", key("b"), "validated", "the route to socket b")]
    assert told[0]["reads"] == ["sockets"] and told[0]["reused"] is False
    # The second search chose a step of a skill that declares no validation: nothing is validated and nothing is said to be.
    assert rows_of(rows, "search")[1]["validations"] == [] and rows_of(rows, "search")[1]["chosen"]["steps"][0]["skill"] == "switch_on"
    assert summary["counters"]["validations"] == 1 and summary["counters"]["validations_refused"] == 0


def test_a_refused_first_step_is_set_aside_and_the_next_complete_sequence_is_validated_and_executed():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    summary, rows = run2(world, with_routes(world, {"b": "refused"}, calls=calls))

    # Experience prefers b; its route is refused; a is next in the guided order, is validated and is what is executed.
    assert calls == ["b", "a"] and validations(rows) == [("b", "refused"), ("a", "validated")]
    assert world.log == ["plug_in:a", "switch_on"] and summary["goal_observed"] is True
    search = rows_of(rows, "search")[0]
    assert search["chosen"]["steps"][0]["key"] == key("a") and "set aside" in search["why"]
    assert len(search["passes"]) == 1  # another complete sequence was at hand: nothing was widened for it
    counters = summary["counters"]
    assert (counters["validations"], counters["validations_refused"], counters["alternatives_after_validation"], counters["widened_after_validation"]) == (2, 1, 1, 0)
    assert counters["execution_attempts"] == 2 and counters["revisions"] == 0  # a refusal is no executed step and no revision


def test_the_neutral_ordering_takes_its_own_next_sequence_after_a_refusal():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    by_key = sorted(ABC, key=key)
    summary, rows = run2(world, with_routes(world, {by_key[0]: "refused"}, calls=calls), "neutral")

    assert calls == by_key[:2] and world.log[0] == f"plug_in:{by_key[1]}" and summary["goal_observed"] is True


def test_the_lists_are_widened_when_every_complete_sequence_of_the_restricted_pass_was_set_aside():
    # A complete sequence exists in the restricted pass and its estimate is above the line that widens: under the
    # earlier rule nothing would be widened. Its first step has no validated motion, so the lists are widened.
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    summary, rows = run2(world, with_routes(world, {"a": "refused"}, calls=calls), initial_candidates=1, max_candidates=3, widen_below=0.0)

    search = rows_of(rows, "search")[0]
    assert [told["limit"] for told in search["passes"]] == [1, 3]
    assert calls == ["a", "b"] and world.log[0] == "plug_in:b" and summary["goal_observed"] is True
    assert "widened" in search["why"] and summary["counters"]["widened_after_validation"] == 1


def test_nothing_is_widened_twice_and_rejecting_everything_executes_nothing():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    summary, rows = run2(world, with_routes(world, dict.fromkeys(ABC, "refused"), calls=calls), initial_candidates=1, max_candidates=3, widen_below=0.0)

    search = rows_of(rows, "search")[0]
    assert sorted(calls) == list(ABC) and len(search["passes"]) == 2 and search["chosen"] is None
    assert world.log == [] and summary["goal_observed"] is False
    assert summary["why"] == "no complete sequence has a first step with a validated motion: every one was refused"
    assert summary["counters"]["validations_refused"] == 3 and summary["counters"]["execution_attempts"] == 0


# ------------------------------------------------------------------ unknown is not refused
def test_a_validation_that_is_unknown_sets_the_candidate_aside_for_this_search_only():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    planner = Planner(with_routes(world, {"b": "unknown"}, calls=calls), {"ordering": "guided", "bounds": BOUNDS, "policy": POLICY})
    facts = planner.observe(None, None)

    chosen, _ = planner.search(facts)
    assert calls == ["b", "a"] and chosen.steps[0]["key"] == key("a")
    again, _ = planner.search(facts)

    # Nothing changed between the two searches. The validated a is not validated again; b, which was unknown and
    # not refused, is tried again.
    assert calls == ["b", "a", "b"] and again.steps[0]["key"] == key("a")
    assert planner.counters["validations_unknown"] == 2 and planner.counters["validation_reuses"] == 1


def test_when_nothing_is_validated_a_candidate_whose_validation_was_unknown_is_taken_without_one():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    summary, rows = run2(world, with_routes(world, {"b": {"status": "unknown", "evidence": "the planner did not answer in time"}, "a": "refused", "c": "refused"}, calls=calls))

    search = rows_of(rows, "search")[0]
    assert validations(rows) == [("b", "unknown"), ("a", "refused"), ("c", "refused")]
    assert search["chosen"]["steps"][0]["key"] == key("b") and "unknown" in search["why"] and "without" in search["why"]
    assert world.log[0] == "plug_in:b" and summary["counters"]["chosen_without_validation"] == 1


def test_a_function_that_raises_or_returns_no_status_is_unknown_and_never_a_refusal():
    def raising(facts, binding):
        raise RuntimeError("no answer")

    for said in (raising, lambda facts, binding: {"status": "fine"}, lambda facts, binding: None, lambda facts, binding: {"status": "fails"}):
        world = Lamp(plugged=None, live=ABC)
        model = with_routes(world, {})
        model["skills"][1]["validate"] = said
        summary, rows = run2(world, model)
        told = rows_of(rows, "search")[0]["validations"]
        assert {item["status"] for item in told} == {"unknown"} and summary["counters"]["validations_refused"] == 0
        assert world.log[0].startswith("plug_in:")  # taken without a validation, as an unknown one is


# ------------------------------------------------------------------ what is remembered, and until when
def test_a_refusal_holds_while_the_facts_the_validation_read_are_what_they_were():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    planner = Planner(with_routes(world, {"b": "refused"}, calls=calls), {"ordering": "guided", "bounds": BOUNDS, "policy": POLICY})
    facts = planner.observe(None, None)

    planner.search(facts)
    planner.search(facts)
    assert calls == ["b", "a"]  # the second search asked nothing again: b stays refused, a stays validated

    world.sockets = ["a", "b", "c", "d"]  # the scene changed in a fact the validation read
    changed = planner.observe(facts, None)
    chosen, _ = planner.search(changed)
    assert calls == ["b", "a", "b", "a"] and chosen.steps[0]["key"] == key("a")


def test_after_an_executed_step_everything_is_validated_again():
    # Plugging into a does not light the lamp here (only c is live), so a second plug is planned after the first.
    world = Lamp(plugged=None, live=("c",))
    calls: list[str] = []
    model = with_routes(world, {"b": "refused"}, calls=calls, read=())
    summary, rows = run2(world, model, max_execution_attempts=6, max_revisions=4)

    # The first search refused b and took a. After the executed steps the second plug is searched: b is asked again
    # although no fact its validation read changed (it read none), because a step was executed in between.
    assert calls[:2] == ["b", "a"] and calls.count("b") >= 2


def test_the_validations_of_an_episode_are_bounded_and_a_step_beyond_the_bound_is_told_as_not_validated():
    world = Lamp(plugged=None, live=ABC)
    calls: list[str] = []
    summary, rows = run2(world, with_routes(world, {"b": "refused"}, calls=calls), policy={"version": 2, "max_validations": 1})

    search = rows_of(rows, "search")[0]
    assert calls == ["b"] and validations(rows) == [("b", "refused")]
    assert search["chosen"]["steps"][0]["key"] == key("a") and "bound on validations" in search["why"]
    assert world.log[0] == "plug_in:a" and summary["counters"]["chosen_without_validation"] == 1


# ------------------------------------------------------------------ the phase of a validation
def test_a_validation_may_ask_a_solver_and_may_not_send_a_control_step():
    world = Lamp(plugged=None, live=ABC)
    gate = ToolGate()
    seen: list[str] = []

    def validate(facts, binding):
        seen.append(gate.phase)
        gate.before("plan_motion")  # counted as a solver call made while searching
        try:
            gate.before("execute_trajectory")
        except ToolRefused as refused:
            seen.append(str(refused))
        return {"status": "validated", "evidence": "planned"}

    model = with_routes(world, {})
    model["skills"][1]["validate"] = validate
    summary, rows = run2(world, model, gate=gate)

    assert seen[0] == "validate" and "`validate` phase" in seen[1]
    assert gate.planning["solver"] == 1 and rows_of(rows, "search")[0]["validations"][0]["solver_calls"] == 1
    assert summary["goal_observed"] is True


def test_what_a_validation_says_of_its_motions_is_kept_bounded_and_as_plain_data():
    world = Lamp(plugged=None, live=ABC)
    motions = [{"leg": "carry", "status": "refused", "kind": "goal_scene_collision", "wall_ms": 212.5}]
    summary, rows = run2(world, with_routes(world, {"b": {"status": "refused", "evidence": "the carry", "motions": motions}, "a": {"status": "validated", "evidence": "ok", "motions": [object()]}}))

    told = rows_of(rows, "search")[0]["validations"]
    assert told[0]["motions"] == motions  # plain data as it was given
    assert told[1]["motions"] is None  # what is not plain data is not kept
