"""The campaign configuration: the approved W0 values, and what a batch has to say before it starts."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml

from friday_agent.campaign import (
    APPROVED_W0,
    BATCH_FIELDS,
    TOP_LEVEL,
    CampaignNotReady,
    load_campaign,
    require_batch_ready,
    unfilled_batch_fields,
    validate_campaign,
)
from support import w0_batch

SHIPPED = Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml"
PINNED_SECTIONS = (
    "implementation",
    "experiment",
    "access",
    "budget",
    "rehearsal",
    "development_clock",
    "after_development",
    "monitoring",
    "skill_search",
    "episode_limits",
    "follow_up",
    "closed_loop",
)


def _shipped() -> dict:
    return load_campaign(SHIPPED)


def _node(campaign: dict, path: str):
    *parents, last = path.split(".")
    node = campaign
    for name in parents:
        node = node[name]
    return node, last


def _changed(path: str, value) -> dict:
    """The shipped configuration with one entry replaced or added; ``path`` is dotted."""
    campaign = copy.deepcopy(_shipped())
    node, last = _node(campaign, path)
    node[last] = value
    return campaign


def _without(path: str) -> dict:
    """The shipped configuration with one entry removed."""
    campaign = copy.deepcopy(_shipped())
    node, last = _node(campaign, path)
    del node[last]
    return campaign


def _filled(**changes) -> dict:
    """The shipped configuration with the batch of the first W0 development run filled in."""
    campaign = copy.deepcopy(_shipped())
    campaign["batch"] = w0_batch(**changes)
    return campaign


def _leaves(value, path: str = "") -> list[tuple[str, object]]:
    if isinstance(value, dict):
        return [leaf for key, item in value.items() for leaf in _leaves(item, f"{path}.{key}" if path else key)]
    return [(path, value)]


def _another(value):
    """A value of the same type that differs: what an edit of one entry looks like."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if isinstance(value, float):
        return value + 0.5
    if isinstance(value, str):
        return value + "-edited"
    if isinstance(value, list):
        return value[:-1]
    assert value is None
    return 50_000


APPROVED_LEAVES = _leaves(dict(APPROVED_W0))
APPROVED_PATHS = [path for path, _ in APPROVED_LEAVES]


# ------------------------------------------------- the decisions of 2026-11-11 and 2026-11-12
def test_the_implementation_model_and_the_experimental_model_are_recorded_apart():
    campaign = _shipped()

    assert campaign["implementation"]["model"] == "claude-fable-5-2"
    assert campaign["implementation"]["effort"] == "max"  # the user's word of 2026-11-15; `xhigh` from 2026-11-14 until then
    assert campaign["implementation"]["usage_ledger"] == "separate"
    experiment = campaign["experiment"]
    assert (experiment["model"], experiment["effort"]) == ("claude-opus-5-5", "xhigh")
    # The last role is the lightweight review and curation of a skill model (the user's instruction of 2026-11-15, about 19:28 CST, item 3).
    assert experiment["roles"] == ["actor", "coordinator", "verifier", "final_report", "skill_reviewer", "proposer", "curator", "video_reviewer"]
    assert experiment["llm_calls_during_episodes"] == 0
    assert experiment["silent_model_switch"] is False
    assert experiment["record_per_session"] == ["model", "effort", "claude_code_version", "usage"]


def test_the_route_is_the_team_subscription_and_nothing_falls_back_by_itself():
    access = _shipped()["access"]

    assert access["route"] == "team_subscription"
    assert access["client"] == "official_claude_code"
    assert access["api_key_required"] is False
    assert access["isolated_config_dir"] == {"login": "subscription_first", "bare_mode": "optional"}
    assert access["isolation_verified_by"] == "tests"
    assert access["on_limit_or_expired_login"] == "save_progress_and_stop"
    assert access["automatic_fallback"] == {"api_billing": False, "extra_paid_usage": False, "other_model": False}


def test_the_budget_is_one_shared_allowance_counted_without_cache_reads():
    budget = _shipped()["budget"]

    assert budget["shared_tokens"] == 41_350_000
    # Raised twice on 2026-11-14 from the 2,000,000 of the budget decision, three times on 2026-11-15, once by the
    # instruction of 2026-11-19 (about 23:50 CST) and twice on 2026-11-25 (PROJECT.md D69, then D71); what was charged
    # before stays charged.
    assert budget["amendments"] == [
        {"date": "2026-11-14", "from_tokens": 2_000_000, "to_tokens": 3_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-14", "from_tokens": 3_000_000, "to_tokens": 4_500_000, "earlier_charges": "retained"},
        {"date": "2026-11-15", "from_tokens": 4_500_000, "to_tokens": 5_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-15", "from_tokens": 5_000_000, "to_tokens": 6_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-15", "from_tokens": 6_000_000, "to_tokens": 10_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-19", "from_tokens": 10_000_000, "to_tokens": 15_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-25", "from_tokens": 15_000_000, "to_tokens": 17_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-25", "from_tokens": 17_000_000, "to_tokens": 20_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-26", "from_tokens": 20_000_000, "to_tokens": 28_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-27", "from_tokens": 28_000_000, "to_tokens": 32_000_000, "earlier_charges": "retained"},
        {"date": "2026-11-29", "from_tokens": 32_000_000, "to_tokens": 33_000_000, "earlier_charges": "retained"},
        # The user's decision of 2026-11-30 (PROJECT.md D88): "Raise the cumulative ceiling to 35M tokens. The additional 2M
        # goes entirely to formal experiments, bringing the allocation to 33M formal and 2M diagnostic."
        {"date": "2026-11-30", "from_tokens": 33_000_000, "to_tokens": 35_000_000, "earlier_charges": "retained"},
        # The user's instruction of 2026-12-02 (PROJECT.md D93): "Raise the cumulative ceiling by 1.75M to 36.75M tokens, all of
        # the increase for formal work. Keep the diagnostic reserve intact."
        {"date": "2026-12-02", "from_tokens": 35_000_000, "to_tokens": 36_750_000, "earlier_charges": "retained"},
        # The user's decision of 2026-12-03 (PROJECT.md D96, item 4): "Raise the cumulative ceiling to 41.35M tokens. Allocate the
        # increase to formal work and preserve the diagnostic reserve."
        {"date": "2026-12-03", "from_tokens": 36_750_000, "to_tokens": 41_350_000, "earlier_charges": "retained"},
    ]
    # The user's decision of 2026-11-26 (PROJECT.md D73, decision 4): "Raise the cumulative authorization to 28M tokens, plan formal
    # work against 26M, and preserve the diagnostic reserve"; "The additional 2M between 26M and 28M is exclusively for
    # preregistered conditional diagnostics"; "Do not charge a formal repeat to the diagnostic reserve". The user's answer of
    # 2026-11-27 (PROJECT.md D74): "Raise the cumulative authorization to 32M tokens, with 30M for formal work and 2M reserved
    # for preregistered diagnostics."
    plan = budget["working_plan"]
    assert plan == {
        "formal_tokens": 39_350_000,
        "diagnostic_reserve_tokens": 2_000_000,
        "the_reserve_is_for": "preregistered_conditional_diagnostics_only",
        "a_diagnostic_registers": ["trigger", "question", "allowance_tokens"],
        "before_a_draw": "the_trigger_that_fired_is_recorded",
        "a_formal_repeat_is_charged_to": "the_formal_plan",
    }
    assert plan["formal_tokens"] + plan["diagnostic_reserve_tokens"] == budget["shared_tokens"]
    assert budget["counting"] == "cache_reads_excluded"
    assert budget["keep_full_usage"] is True
    assert budget["per_session_caps"] is None
    assert budget["enforcement"] == "session_estimate_then_reconcile"
    # The user asked to be told again at about this much cumulative use; it is below the ceiling and refuses nothing.
    assert budget["report_to_user_at_tokens"] == 9_000_000 < budget["shared_tokens"]
    assert budget["covers"] == [
        "rehearsal",
        "offline_analysis",
        "revisions",
        "all_experimental_roles",
        "subcalls",
        "retries",
        "final_report",
    ]


def test_two_rehearsals_are_approved_each_with_its_own_hour_and_none_starts_the_development_clock():
    """One by decision 4 of 2026-11-12; a second by the user's ruling of 2026-11-13, after the first."""
    campaign = _shipped()

    assert campaign["rehearsal"] == {
        "approved_count": 2,
        "wall_clock_minutes": 60,
        "counts_toward_budget": True,
        "starts_development_clock": False,
        "notify_user_before_launch": True,
    }
    clock = campaign["development_clock"]
    assert clock["hours"] == 8
    assert clock["starts_at"] == "earlier_of_first_offline_model_call_or_first_development_reset"
    assert clock["started_by_harness_work"] is False


def test_the_clock_amendment_of_2026_11_13_is_recorded_beside_the_original_rule():
    """The user's instruction of 2026-11-13, item 4: the original rule and start stay, the window starts later."""
    clock = _shipped()["development_clock"]

    assert clock["starts_at"] == "earlier_of_first_offline_model_call_or_first_development_reset"
    assert clock["amendment"] == {
        "date": "2026-11-13",
        "window_starts_at": "first_development_actor_session_after_interfaces_ready",
        "original_start_preserved": True,
        "charges_and_history_retained": True,
    }


def test_the_rounds_of_2026_11_14_each_have_four_hours_and_three_episodes_and_keep_what_came_before():
    """Round 2: the instruction of about 00:55 CST, item 4. Round 3: of about 17:30 CST, item 1. Round 4: of about 20:55 CST,
    item 8. Round 5: the instruction of 2026-11-15, about 02:35 CST, item 6, on the same terms. Round 6: the follow-up
    instruction of 2026-11-15, 09:49 CST, items 5, 6 and 8, on the same terms again. Round 7: the instruction of
    2026-11-15, about 19:28 CST, items 4 and 8, on the same terms once more, for the learning step that follows the
    probe of the closed loop. Round 8: the same instruction, items 7 and 8, for the reuse step: the same terms with one
    episode more (registered for the operator's look-only collection, which turned out to be no development reset).
    Round 9: the instruction of 2026-11-16, about 11:52 CST, items 2 to 8, for the revision of the shared skill
    package: two tasks and a case with a change during execution, so six hours and fourteen episodes.
    Round 10: the instruction of 2026-11-16, about 19:25 CST, items 2 to 7, for the response to a change after the
    shared skill's last check: the same two tasks, a change case with its two controls, at most two hand-overs, so
    six hours and fourteen episodes again.
    Round 11: the instruction of 2026-11-17, 01:28 CST, items 2 to 7, for the validity of a grasp at the point of
    action and the checks that go with the shared skill: two episodes of the bundles frozen in round 10 under the
    new framework and six for each of at most two hand-overs, two in reserve, so six hours and sixteen episodes.
    Round 12: the instruction of 2026-11-18, 00:16 CST, items 2 to 8, for the shared skill's own check before the
    close: a frozen-bundle test of ten episodes first, one episode of the earlier task's bundle under the new
    framework, six for the one hand-over that is allowed, three in reserve, so six hours and twenty episodes.
    Round 13: the instruction of 2026-11-19, about 04:00 CST, items 2 to 8, for placement candidates from the
    current scene, several of them kept for the planner, and experience to order them: two episodes of the bundles
    frozen in round 12 under the new framework, eight for the one hand-over that the allowance holds, two in
    reserve, so six hours and twelve episodes.
    Round 14: the instruction of 2026-11-19, about 23:50 CST, for the validation of motions: the readiness tests of
    the round-13 hand-over with its compatibility edits come before the first session, then the episodes of what one
    or two sessions hand over, and a reserve, so twelve hours and thirty-six episodes.
    Round 15: the instruction of 2026-11-20, about 15:40 CST, for the execution-state-planning loop: four episodes of
    the bundles frozen in round 14 under the new framework, eight for each of at most two hand-overs, four in
    reserve, so eight hours and twenty-four episodes.
    Round 16: the instruction of 2026-11-21, 20:23 CST, for continuing from the state actually reached: episodes of the
    bundles frozen in round 15 under the new framework, eight for each of at most two hand-overs, the rest in
    reserve, so eight hours and twenty-four episodes.
    Round 16B, the clock's seventeenth: the instruction of 2026-11-22 to Agent B, for the hand-off with the bottle held:
    two episodes of the baseline under the new framework, ten for each of at most two hand-overs, the rest in reserve,
    so eight hours and twenty-six episodes.
    The clock's eighteenth, which the user's count calls round 17: the instruction of 2026-11-22 to Agent B after the
    review of round 16, for planning after a hand-off: two episodes of the baseline under the new framework, twelve for
    each of at most two hand-overs, so eight hours and twenty-six episodes.
    The clock's nineteenth, which the user's count calls round 18: the instruction of 2026-11-23 to Agent B after the
    review of round 17, for the planner continuing when a skill ends early: three episodes of the baseline under the
    new framework, at most eleven for each of at most two hand-overs, so eight hours and twenty-six episodes.
    The clock's twentieth, which is not a round of the user's count: the instruction of 2026-11-24 to Agent B after the
    review of round 18, for a comparison of four cases before a round 19 is chosen, with no actor session; on the
    terms of the rounds before it, eight hours and twenty-six episodes."""
    rounds = _shipped()["development_clock"]["rounds"]

    # The clock's twenty-first is the frozen-transfer pilot of round 19 (the instructions of 2026-11-24 and 2026-11-25,
    # PROJECT.md D67 and D68): eight hours and one development episode, the look-only reset both sessions are given.
    # The clock's twenty-second is the comparison on three conditions after round 19 (the instruction of 2026-11-25,
    # PROJECT.md D69): eight hours and three development episodes, the look-only resets both sessions are given.
    # The clock's twenty-fifth to twenty-ninth are the study of three learning tasks, its sealed comparison and its one
    # conditional ablation (the decisions of 2026-11-26 and 2026-11-27, PROJECT.md D73 to D79).
    assert [entry["round"] for entry in rounds] == [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35]
    assert [entry["date"] for entry in rounds] == [
        "2026-11-14", "2026-11-14", "2026-11-14", "2026-11-15", "2026-11-15", "2026-11-15", "2026-11-16", "2026-11-16", "2026-11-16", "2026-11-17",
        "2026-11-18", "2026-11-19", "2026-11-20", "2026-11-20", "2026-11-21", "2026-11-22", "2026-11-22", "2026-11-23", "2026-11-24",
        "2026-11-25", "2026-11-25", "2026-11-25", "2026-11-25", "2026-11-27", "2026-11-27", "2026-11-27", "2026-11-27", "2026-11-27",
        "2026-11-29",
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-03",
    ]
    for entry in rounds:
        assert (entry["hours"], entry["development_episodes"]) == {8: (4, 4), 9: (6, 14), 10: (6, 14), 11: (6, 16), 12: (6, 20), 13: (6, 12), 14: (12, 36), 15: (8, 24), 16: (8, 24), 17: (8, 26), 18: (8, 26), 19: (8, 26), 20: (8, 26), 21: (8, 1), 22: (8, 3), 23: (8, 40), 24: (8, 1), 25: (12, 40), 26: (16, 48), 27: (16, 48), 28: (16, 2), 29: (8, 2), 30: (24, 40), 31: (24, 16), 32: (48, 60), 33: (48, 24), 34: (72, 4), 35: (336, 240)}.get(entry["round"], (4, 3))
        # The continuation of 2026-12-02 (round 33) is the Curator's loop alone: the first session of any role opens it.
        assert entry["starts_at"] == ("earlier_of_first_session_or_development_reset_after_readiness_checkpoint" if entry["round"] == 33 else "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint")
        assert entry["preparation_counts"] is False and entry["waiting_counts_once_started"] is True
        assert entry["previous_clock_preserved"] is True and entry["charges_and_history_retained"] is True


def test_what_follows_round_5_is_registered_with_its_windows_its_allocation_and_its_stopping_rules():
    """The follow-up instruction of 2026-11-15, 09:49 CST, items 3 to 6 and 8."""
    shipped = _shipped()
    follow = shipped["follow_up"]

    assert (follow["date"], follow["of_round"]) == ("2026-11-15", 5)
    # The limits of an episode stay, every earlier window stays, and the raised allowance widens nothing.
    assert follow["per_episode_limits"] == "as_registered_for_round_5" and follow["previous_windows"] == "unchanged"
    assert follow["widens_experimental_scope"] is False
    assert follow["deferred"] == ["three_bottle_cases", "lying_bottle_cases", "independent_learning_replication"]
    extension = follow["frozen_extension"]
    # Three starts, both frozen bundles on each, one variant run for the attribution, and no model session.
    assert extension["new_starts"] * extension["frozen_bundles_on_each_start"] == extension["episodes"] == 6
    assert (extension["attribution_comparison_variant_runs"], extension["model_sessions"]) == (1, 0)
    assert extension["window"] == "frozen_checks_stage_of_round_5_reopened_once"
    assert extension["stops_at"] == "the_registered_set" and extension["spare_replaces"] == "infrastructure_invalid_run_only"
    step = follow["learning_step"]
    # The learning step of that follow-up was round 6; a later round is registered after it and changes nothing of it.
    assert step["round"] == 6 and 6 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert (step["actor_sessions_planned"], step["report_session"], step["positive_control_required"]) == (1, False, True)
    assert step["retries"] == "within_the_remaining_allowance"
    assert step["validation_starts"] == "registered_apart_and_handed_to_no_actor"
    # No token is set aside for what needs no model: what is left goes to the focused revision and its retries.
    assert follow["token_allocation"] == {
        "frozen_extension": 0,
        "attribution_comparison": 0,
        "report_session": 0,
        "focused_revision_and_retries": "the_remaining_allowance",
    }


def test_the_search_of_a_skill_model_is_bounded_generic_and_without_a_model_or_the_simulators_state():
    """The instruction of 2026-11-14, about 20:55 CST, items 3, 4 and 7."""
    from friday_agent.isolation.planner import ORDERINGS, Bounds

    search = _shipped()["skill_search"]

    assert (search["mechanism_provided_by"], search["skills_candidates_conditions_effects_supplied_by"]) == ("framework", "actor")
    assert search["online_model_calls"] == 0 and search["simulator_state_access"] is False
    assert search["learned_conditions_exclude_candidates"] is False and search["predicted_effects_kept_apart_from_observed_facts"] is True
    assert tuple(search["orderings"]) == ORDERINGS
    # The planner's defaults are the campaign's values until round 4. Four bounds are raised from round 5 on (the
    # instruction of 2026-11-15, item 3): registered before collection, the same for the earlier and the revised model.
    earlier, bounds = Bounds(), Bounds.from_mapping(search["bounds"])
    changed = search["bounds_amendments"][0]["changed"]
    assert changed == {"max_depth": [3, 5], "max_expansions": [24, 120], "max_solver_calls": [60, 120], "max_execution_attempts": [4, 6]}
    # One bound more is raised from round 13 on (framework 0.18.0): the solver calls of observing and searching. A skill
    # with a pool has the reach of up to six candidates checked where there was one: one search over the five places
    # of the frozen model asked the solver 63 times (records/2026-11-18-round-12/planning-analysis.md) against 120
    # for a whole episode. Registered before collection and the same for every bundle that is compared.
    later = search["bounds_amendments"][1]
    assert later["changed"] == {"max_solver_calls": [120, 360]} and (later["date"], later["from_round"]) == ("2026-11-19", 13)
    assert later["registered_before_collection"] is True and later["same_for_earlier_and_revised_models"] is True
    assert later["earlier_results"] == "kept_under_their_bounds" and len(search["bounds_amendments"]) == 2
    for name, value in bounds.to_mapping().items():
        before, now = changed.get(name, [getattr(earlier, name)] * 2)
        now = later["changed"].get(name, [now, now])[1]
        assert (getattr(earlier, name), value) == (before, now)
    assert bounds.max_solver_calls == 360
    amendment = search["bounds_amendments"][0]
    assert (amendment["date"], amendment["from_round"]) == ("2026-11-15", 5)
    assert amendment["registered_before_collection"] is True and amendment["same_for_earlier_and_revised_models"] is True
    assert amendment["earlier_results"] == "kept_under_their_bounds"


def test_the_policy_of_a_search_is_versioned_by_itself_and_the_planner_that_checks_collisions_is_named():
    """The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "Version any search-policy changes
    separately", "Use the existing ASPIRE interfaces and cuRobo where suitable", "A timeout is not proof of permanent
    impossibility", "Compare frozen versions under the same backend and resource limits"."""
    from friday_agent import motion, motion_service
    from friday_agent.isolation.planner import Bounds, SearchPolicy
    from friday_agent.libero_episode import MOTION_BACKENDS, MOTION_TIMEOUT_S

    search = _shipped()["skill_search"]

    policy = SearchPolicy.from_mapping(search["policy"])
    assert (policy.version, policy.max_validations) == (2, 12)
    # An entry of its own: the bounds are what they were, and the planner reads the policy apart from them.
    assert "max_validations" not in search["bounds"] and Bounds.from_mapping(search["bounds"]).max_solver_calls == 360
    amendment = search["policy_amendments"][0]
    assert (amendment["date"], amendment["from_round"], amendment["changed"]) == ("2026-11-20", 14, {"version": [1, 2]})
    assert amendment["versioned_apart_from"] == ["the_bounds", "the_actors_learned_revision", "the_motion_interface"]
    assert amendment["registered_before_collection"] is True and amendment["same_for_every_bundle_that_is_compared"] is True
    assert amendment["earlier_results"] == "kept_under_the_first_policy" and amendment["a_bundle_composed_without_a_policy"] == "is_to_the_byte_what_it_was"

    planner = search["motion"]
    assert planner["backend"] in MOTION_BACKENDS and planner["from_round"] == 14 and planner["same_for_every_bundle_that_is_compared"] is True
    assert (planner["connect_timeout_s"], planner["answer_timeout_s"]) == MOTION_TIMEOUT_S and planner["retries_by_the_client"] == 0
    assert planner["carried_spheres_at_most"] == motion.CARRIED_SLOTS == motion_service.MAX_SPHERES
    assert planner["hold_orientation_max_deg"] == motion_service.HOLD_MAX_DEG and tuple(planner["verdicts"]) == motion.STATUSES
    assert planner["a_timeout_is"] == "unknown" and planner["an_issued_trajectory_is_sent"] == "at_most_once" and planner["counted_as"] == "solver_call"
    assert planner["simulator_state_access"] is False and planner["additional_sensors"] is False
    assert planner["unseen_space"] == "not_in_the_scene_and_not_checked"


def test_the_round_on_motion_validation_is_registered_before_collection():
    """The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60; in full in docs/agents/agent-a.md A-0079)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["motion_validation"]
    rounds = shipped["development_clock"]["rounds"]

    assert [entry for entry in rounds if entry["round"] == 14] == [{
        "round": 14,
        "date": "2026-11-20",
        "hours": 12,
        "development_episodes": 36,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }]
    assert (step["round"], step["date"], step["source_package"]) == (14, "2026-11-20", "the_registered_package_of_round_13")
    # The decisions.
    assert step["registered_outcome_of_round_13"].startswith("c1_not_met_under_its_registered_criterion")
    assert step["limitations_of_round_13_retained"] == ["carry_monitor", "uncertainty", "cost"] and step["carry_only_repair_session"] == "deferred"
    assert step["order"] == ["motion_interface", "readiness", "learning_from_the_resulting_evidence"]
    assert step["cumulative_token_limit"] == shipped["budget"]["amendments"][-9]["to_tokens"] == 15_000_000  # the allowance of that round
    # Motion integration.
    assert step["chain"] == ["scene_derived_candidates", "experience_based_prioritization", "task_search_and_motion_validation", "monitored_execution"]
    assert step["reused"] == ["existing_aspire_interfaces", "curobo"] and step["retained_of_friday"] == ["skill_model", "task_search", "execution_loop"]
    assert step["starts_with"] == ["free_space_movement", "carried_object_transport"] and step["carried_object_in_collision_checking"] is True
    assert step["additional_sensors"] is False and step["hidden_simulator_state"] is False
    assert step["selector_certifies_feasibility"] is False and step["a_timeout_is_proof_of_permanent_impossibility"] is False
    assert step["a_candidate_without_validated_motion"] == "search_considers_alternatives_within_a_bound"
    assert step["candidates_deferred_for_weak_experience_or_low_scores"] == "remain_recoverable"
    assert step["widening_stops_unconditionally_because_a_symbolic_plan_exists"] is False and step["search_policy_changes"] == "versioned_separately"
    assert step["full_plan_geometric_certification"] == "not_required"
    assert step["partly_unseen_placements"] == "may_remain_uncertain_candidates" and step["the_85_percent_rule_is_a_certificate_of_support_or_clearance"] is False
    assert step["evidence_required_for_execution"] == "registered" and step["universal_requirement_for_complete_raw_depth_coverage"] == "not_imposed_silently"
    # The learning boundary and the execution loop.
    assert step["harness_supplies"] == ["reliable_interfaces", "generic_checks", "structured_feedback"]
    assert step["actor_learns"] == ["scene_dependent_applicability_conditions", "candidate_priorities", "recovery_decisions"]
    assert step["compatibility_edits"] == "recorded_as_engineering_changes_not_actor_learning"
    assert step["planning_refusal_and_executed_motion_encountering_contact"] == "distinguished"
    assert step["a_refused_downward_movement_read_as_contact_followed_by_permission_to_release"] is False
    assert step["all_trajectories_retain"] == ["step_gate", "monitoring", "cancellation", "fresh_pre_close_check", "object_protection_evaluation", "completion_confirmation"]
    assert step["cancellation"] == "discards_the_remaining_motion" and step["remaining_motion_resent_silently"] is False and step["fallback_to_unchecked_interpolation"] is False
    assert step["generative_agent_calls_during_an_episode"] is False and shipped["experiment"]["llm_calls_during_episodes"] == 0
    assert step["collision_checking_establishes_grasp_stability"] is False and step["collision_checking_resolves_the_carry_failures_of_round_13_by_itself"] is False
    # Readiness and learning.
    assert step["readiness"] == ["cpu_contract_checks", "matched_start_simulator_tests"] and len(step["readiness_shows"]) == 3 and step["rejecting_everything_passes"] is False
    assert step["perturbations_registered_by"] == "action_phase" and step["perturbations_registered_by_historical_step_numbers"] is False
    assert step["our_diagnosis_given"] is False and step["repair_prescribed"] is False and step["actor_predicts"] == "the_consequences"
    assert step["evidence_wanted"] == ["experience", "agent_generated_model_revision", "changed_search_decisions", "validated_execution_on_new_starts"]
    assert step["compared"] == "frozen_versions_under_the_same_backend_and_resource_limits"
    assert step["reported_apart"] == ["complete_task_outcomes_including_object_protection", "computational_cost"]
    assert step["if_several_components_change"] == "attribution_is_limited_accordingly"
    # Scope and operation.
    assert step["deferred"] == ["perception_acceleration", "extra_roles", "smoothing", "full_dynamics_prediction"]
    assert step["user_notified_before"] == ["gpu_or_simulator_work", "service_starts", "experimental_model_sessions"]
    assert step["per_episode_limits"] == {
        "step_budget": shipped["episode_limits"]["step_budget"],
        "perception_requests_per_episode": shipped["monitoring"]["resource_limits"]["perception_requests_per_episode"],
    }
    assert step["search_policy_of_this_version"]["version"] == shipped["skill_search"]["policy"]["version"] == 2
    assert step["search_policy_of_this_version"]["an_unknown_validation"] == "set_aside_for_one_search_and_never_remembered"
    assert len(step["interface_of_this_version"]) == 7 and step["session_started_by_a_bundle"] is False


def test_the_limits_of_an_episode_from_round_5_on_are_registered_with_what_they_were():
    """The instruction of 2026-11-15, item 3: generic resource limits, changed before collection and for both models.
    The instruction of 2026-11-16, item 5: 4,500 control steps and 450 perception requests from round 9 on, registered
    before collection and the same for the bundles that are compared; what was run before keeps its limits."""
    limits = _shipped()["episode_limits"]

    assert (limits["step_budget"], limits["native_horizon"], limits["wall_clock_s"]) == (4500, 4500, 1800.0)
    assert limits["amendments"] == [
        {
            "date": "2026-11-15",
            "from_round": 5,
            "changed": {"step_budget": [2000, 3000], "native_horizon": [2000, 3000]},
            "registered_before_collection": True,
            "same_for_earlier_and_revised_models": True,
            "earlier_results": "kept_under_their_limits",
        },
        {
            "date": "2026-11-16",
            "from_round": 9,
            "changed": {"step_budget": [3000, 4500], "native_horizon": [3000, 4500]},
            "registered_before_collection": True,
            "same_for_earlier_and_revised_models": True,
            "earlier_results": "kept_under_their_limits",
        },
    ]
    monitoring = _shipped()["monitoring"]
    assert [entry["changed"] for entry in monitoring["resource_limits_amendments"]] == [
        {"perception_requests_per_episode": [200, 300]},
        {"perception_requests_per_episode": [300, 450]},
    ]
    assert [entry["from_round"] for entry in monitoring["resource_limits_amendments"]] == [5, 9]
    # The requests a monitor may make keep their proportion to the steps of an episode.
    assert monitoring["resource_limits"]["perception_requests_per_episode"] * 2000 == 200 * limits["step_budget"]


def test_a_report_is_compiled_from_the_actors_learning_records_and_no_full_trace_session_runs_by_default():
    """The instruction of 2026-11-14, about 17:30 CST, item 4."""
    after = _shipped()["after_development"]

    assert after["report"] == {
        "compiled_from": ["actor_learning_records", "structured_results", "detailed_evidence_where_necessary"],
        "full_trace_report_session_by_default": False,
        "host_only_evaluation_kept_apart_from_actor_visible_material": True,
    }
    assert (after["frozen_checks_minutes"], after["final_report_minutes"]) == (120, 60)  # the windows stay as they were


def test_monitoring_parameters_are_the_declarations_own_and_the_host_reference_is_not_imposed():
    """The user's instruction of 2026-11-13, items 2 and 3."""
    monitoring = _shipped()["monitoring"]

    assert monitoring["parameters_set_by"] == "monitor_declaration"
    assert monitoring["evolvable"] == ["thresholds", "temporal_windows", "confirmation_rules", "perception_schedules"]
    assert monitoring["host_reference_imposed_on_monitors"] is False
    assert monitoring["benchmark_completion_criteria"] == "fixed"
    assert monitoring["continuous_motion_measurements"] == "retained"
    assert monitoring["llm_calls_in_monitoring"] == 0
    assert monitoring["resource_limits"] == {
        "perception_requests_per_episode": 450,
        "perception_timeout_s": 5.0,
        "min_steps_between_perception_requests": 5,
    }


# ----------------------------------------- the file holds the approved values and nothing else
def test_the_shipped_file_holds_exactly_the_approved_values():
    campaign = _shipped()

    assert set(campaign) == set(TOP_LEVEL)
    assert set(APPROVED_W0) == {"schema_version", "campaign", *PINNED_SECTIONS}
    assert _leaves({name: campaign[name] for name in APPROVED_W0}) == APPROVED_LEAVES
    for (_path, approved), (_same_path, shipped) in zip(
        APPROVED_LEAVES, _leaves({name: campaign[name] for name in APPROVED_W0}), strict=True
    ):
        assert type(shipped) is type(approved)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        # The three edits the user named on 2026-11-13.
        ("experiment.effort", "low"),
        ("access.route", "api"),
        ("budget.shared_tokens", 4_000_000),
        ("budget.shared_tokens", 2_000_000),  # the number before the amendments of 2026-11-14 is not the limit any more
        ("budget.shared_tokens", 3_000_000),  # nor is the number between them
        ("budget.shared_tokens", 4_500_000),  # nor the number before the amendment of 2026-11-15
        ("budget.shared_tokens", 5_000_000),  # nor the number before the follow-up amendment of that day
        # And their neighbours.
        ("experiment.effort", "max"),
        ("experiment.model", "claude-fable-5-2"),
        ("experiment.model", "claude-sonnet-5-5"),
        ("implementation.effort", "xhigh"),
        ("implementation.model", "claude-opus-5-5"),
        ("access.client", "agent_sdk"),
        ("access.api_key_required", True),
        ("access.on_limit_or_expired_login", "switch_to_api"),
        ("budget.shared_tokens", 1_000_000),
        ("rehearsal.approved_count", 1),
        ("rehearsal.approved_count", 3),
        ("rehearsal.wall_clock_minutes", 120),
        ("development_clock.hours", 12),
    ],
)
def test_an_edit_of_a_decided_value_is_refused(path, value):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(path, value))

    assert path in str(refused.value)
    assert repr(value) in str(refused.value)


@pytest.mark.parametrize(("path", "approved"), APPROVED_LEAVES, ids=APPROVED_PATHS)
def test_every_approved_entry_is_held_to_its_value(path, approved):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(path, _another(approved)))

    assert path in str(refused.value)


@pytest.mark.parametrize("path", APPROVED_PATHS)
def test_every_approved_entry_has_to_be_there(path):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_without(path))

    assert path in str(refused.value)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        # Python compares these equal to the approved value; the file must not.
        ("budget.shared_tokens", 15_000_000.0),
        ("budget.shared_tokens", "15000000"),
        ("budget.report_to_user_at_tokens", 9_000_000.0),
        ("experiment.llm_calls_during_episodes", False),
        ("experiment.llm_calls_during_episodes", 0.0),
        ("rehearsal.approved_count", 2.0),
        ("rehearsal.wall_clock_minutes", 60.0),
        ("access.api_key_required", 0),
        ("experiment.silent_model_switch", 0),
        ("access.automatic_fallback.other_model", None),
        ("budget.per_session_caps", {}),
        ("budget.per_session_caps", False),
        ("schema_version", True),
        ("schema_version", "1"),
        ("development_clock.hours", 8.0),
    ],
)
def test_a_value_of_another_type_is_not_the_approved_value(path, value):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(path, value))

    assert path in str(refused.value)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("experiment.roles", ["actor", "coordinator", "verifier", "final_report"]),
        ("experiment.roles", ["actor", "coordinator", "verifier", "final_report", "skill_reviewer", "proposer", "curator", "video_reviewer", "planner"]),
        ("experiment.roles", ["coordinator", "actor", "verifier", "final_report", "skill_reviewer", "proposer", "curator", "video_reviewer"]),
        ("experiment.roles", ("actor", "coordinator", "verifier", "final_report", "skill_reviewer", "proposer", "curator", "video_reviewer")),
        ("experiment.roles", "actor"),
        ("experiment.record_per_session", ["model", "effort", "claude_code_version"]),
        ("budget.covers", ["rehearsal"]),
        ("budget.covers", None),
    ],
)
def test_a_list_is_held_to_its_entries_and_their_order(path, value):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(path, value))

    assert path in str(refused.value)


@pytest.mark.parametrize(
    "path",
    [
        "experiment.fallback_model",
        "access.api_key_env",
        "access.automatic_fallback.second_seat",
        "access.isolated_config_dir.token_file",
        "budget.extra_tokens",
        "rehearsal.second_rehearsal",
        "development_clock.extension_hours",
        "implementation.also_runs_roles",
        "overrides",
    ],
)
def test_an_entry_the_approved_configuration_does_not_have_is_refused(path):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(path, True))

    assert path in str(refused.value)


@pytest.mark.parametrize("section", [*PINNED_SECTIONS, "batch", "recorded", "schema_version", "campaign"])
def test_a_configuration_without_one_of_its_parts_is_refused(section):
    with pytest.raises(ValueError, match=section):
        validate_campaign(_without(section))


@pytest.mark.parametrize("section", [*PINNED_SECTIONS, "access.automatic_fallback", "batch", "recorded"])
@pytest.mark.parametrize("value", [None, [], "approved", 1])
def test_a_section_that_is_not_a_mapping_is_refused(section, value):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(section, value))

    assert section in str(refused.value)


@pytest.mark.parametrize("campaign", [None, [], "w0", 3])
def test_a_configuration_that_is_not_a_mapping_is_refused(campaign):
    with pytest.raises(ValueError, match="mapping"):
        validate_campaign(campaign)


def test_every_difference_is_named_in_the_one_refusal():
    campaign = _changed("experiment.effort", "low")
    campaign["access"]["route"] = "api"
    campaign["budget"]["shared_tokens"] = 4_000_000

    with pytest.raises(ValueError) as refused:
        validate_campaign(campaign)

    for path in ("experiment.effort", "access.route", "budget.shared_tokens"):
        assert path in str(refused.value)
    assert "'xhigh'" in str(refused.value)  # what was approved is said, too


def test_a_refusal_does_not_print_a_long_value_in_full():
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed("access.route", "x" * 5_000))

    assert len(str(refused.value)) < 600


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("recorded.date", None),
        ("recorded.date", ""),
        ("recorded.by", 7),
        ("recorded.sources", []),
        ("recorded.sources", "the user"),
        ("recorded.sources", ["the user", ""]),
        ("recorded.approved_by", "nobody"),
    ],
)
def test_the_record_of_where_the_values_come_from_is_checked(path, value):
    with pytest.raises(ValueError, match="recorded"):
        validate_campaign(_changed(path, value))


def test_loading_validates(tmp_path):
    path = tmp_path / "campaign.yaml"
    path.write_text(yaml.safe_dump(_changed("experiment.effort", "low")))

    with pytest.raises(ValueError, match="experiment.effort"):
        load_campaign(path)


@pytest.mark.parametrize("text", ["", "- a\n- b\n", "w0\n"])
def test_loading_refuses_a_file_that_is_not_a_configuration(tmp_path, text):
    path = tmp_path / "campaign.yaml"
    path.write_text(text)

    with pytest.raises(ValueError, match="mapping"):
        load_campaign(path)


# ----------------------------------------------------------------- not ready for a batch
def test_the_shipped_configuration_does_not_start_a_batch():
    campaign = _shipped()

    missing = unfilled_batch_fields(campaign)

    assert missing == tuple(name for name in BATCH_FIELDS if name != "agent_model")
    with pytest.raises(CampaignNotReady) as refused:
        require_batch_ready(campaign)
    assert refused.value.missing == missing


def test_the_first_development_batch_of_the_runbook_is_ready():
    campaign = _filled()

    validate_campaign(campaign)
    assert unfilled_batch_fields(campaign) == ()
    require_batch_ready(campaign)


@pytest.mark.parametrize("name", [name for name in BATCH_FIELDS if name != "agent_model"])
def test_one_field_left_open_keeps_the_batch_from_starting(name):
    campaign = _filled(**{name: None})

    validate_campaign(campaign)  # an open field is not a wrong field
    with pytest.raises(CampaignNotReady) as refused:
        require_batch_ready(campaign)
    assert refused.value.missing == (name,)


def test_the_agent_model_of_a_batch_is_the_experimental_model_and_cannot_be_left_open():
    for value in ("claude-fable-5-2", "claude-opus-5-5 ", None, 5):
        with pytest.raises(ValueError, match="batch.agent_model"):
            validate_campaign(_changed("batch.agent_model", value))


@pytest.mark.parametrize("name", BATCH_FIELDS)
def test_a_batch_has_to_name_every_field_even_while_it_is_open(name):
    with pytest.raises(ValueError, match=f"batch.{name}"):
        validate_campaign(_without(f"batch.{name}"))


def test_a_batch_field_nobody_defined_is_refused():
    with pytest.raises(ValueError, match="batch.extra_episodes"):
        validate_campaign(_changed("batch.extra_episodes", 3))


SHA_A = "a" * 64
SHA_B = "b" * 64

WRONG_BATCH_VALUES = [
    # task: benchmark, suite and task id, as upstream's registry resolves them
    ("task", "filled"),
    ("task", "libero_goal_swap:0"),
    ("task", {"benchmark": "libero-pro", "suite": "libero_goal_swap"}),
    ("task", {"benchmark": "libero-pro", "suite": "libero_goal_swap", "task_id": "0"}),
    ("task", {"benchmark": "libero-pro", "suite": "libero_goal_swap", "task_id": -1}),
    ("task", {"benchmark": "libero-pro", "suite": "libero_goal_swap", "task_id": True}),
    ("task", {"benchmark": "libero-pro", "suite": "libero goal swap", "task_id": 0}),
    ("task", {"benchmark": "", "suite": "libero_goal_swap", "task_id": 0}),
    ("task", {"benchmark": "libero-pro", "suite": "libero_goal_swap:0", "task_id": 0}),
    ("task", {"benchmark": "libero-pro", "suite": "libero_goal_swap", "task_id": 0, "bddl": "x.bddl"}),
    # difficulty: a label and the parameters that were actually set
    ("difficulty", "easy"),
    ("difficulty", {"label": "nominal"}),
    ("difficulty", {"label": "", "parameters": {}}),
    ("difficulty", {"label": "nominal", "parameters": None}),
    ("difficulty", {"label": "nominal", "parameters": {1: "x"}}),
    ("difficulty", {"label": "nominal", "parameters": {}, "note": "x"}),
    # snapshot: its name and the hash of the frozen bundle
    ("snapshot", "S0"),
    ("snapshot", {"id": "S0"}),
    ("snapshot", {"id": "latest", "bundle_hash": SHA_A}),
    ("snapshot", {"id": "S0", "bundle_hash": "abc"}),
    ("snapshot", {"id": "S0", "bundle_hash": SHA_A + "a"}),
    ("snapshot", {"id": "S0x", "bundle_hash": SHA_A}),
    ("snapshot", {"id": "S01", "bundle_hash": SHA_A}),
    ("snapshot", {"id": "S0", "bundle_hash": SHA_A.upper()}),
    ("snapshot", {"id": "S0", "bundle_hash": None}),
    ("snapshot", {"id": 0, "bundle_hash": SHA_A}),
    # init_mode: the two modes of upstream's adapter
    ("init_mode", "random"),
    ("init_mode", "Seeded"),
    ("init_mode", True),
    ("init_mode", ["seeded"]),
    # init_states: which initial states, each once
    ("init_states", 1),
    ("init_states", []),
    ("init_states", [1, 1]),
    ("init_states", [1, "2"]),
    ("init_states", [1, -2]),
    ("init_states", [1, 2.0]),
    ("init_states", [True]),
    ("init_states", (1,)),
    # init_identity: the audited identity of each of them
    ("init_identity", SHA_A),
    ("init_identity", {}),
    ("init_identity", {1: "abc"}),
    ("init_identity", {1: SHA_A + "a"}),
    ("init_identity", {True: SHA_A}),
    ("init_identity", {1: SHA_A, 2: SHA_A}),
    ("init_identity", {-1: SHA_A}),
    ("init_identity", {"1": SHA_A}),
    ("init_identity", {1: None}),
    # repeats
    ("repeats", 0),
    ("repeats", -1),
    ("repeats", 1.0),
    ("repeats", "3"),
    ("repeats", True),
    # episode_limits: what the lifecycle gate is given
    ("episode_limits", 2000),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": 1800}),
    ("episode_limits", {"step_budget": 0, "wall_clock_s": 1800, "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000.0, "wall_clock_s": 1800, "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": 0, "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": None, "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": float("inf"), "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": float("nan"), "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": "1800", "max_recoveries": 1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": 1800, "max_recoveries": -1}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": 1800, "max_recoveries": True}),
    ("episode_limits", {"step_budget": 2000, "wall_clock_s": 1800, "max_recoveries": 1, "horizon": 9}),
    # batch_limits
    ("batch_limits", 6000),
    ("batch_limits", {"episodes": 3, "control_steps": 6000}),
    ("batch_limits", {"episodes": 0, "control_steps": 6000, "wall_clock_s": 28800}),
    ("batch_limits", {"episodes": 3, "control_steps": "6000", "wall_clock_s": 28800}),
    ("batch_limits", {"episodes": 3, "control_steps": 6000, "wall_clock_s": -1}),
    ("batch_limits", {"episodes": 3, "control_steps": 6000, "wall_clock_s": True}),
    ("batch_limits", {"episodes": 3, "control_steps": 6000, "wall_clock_s": 28800, "tokens": 300_000}),
    # no_progress_stop
    ("no_progress_stop", 0),
    ("no_progress_stop", "two"),
    ("no_progress_stop", 2.0),
    ("no_progress_stop", False),
    # mode
    ("mode", "development"),
    ("mode", "Learning"),
    ("mode", ["learning"]),
    # reset_allowed
    ("reset_allowed", "yes"),
    ("reset_allowed", 1),
    ("reset_allowed", 0),
]


@pytest.mark.parametrize(("name", "value"), WRONG_BATCH_VALUES)
def test_a_batch_field_of_the_wrong_type_or_value_is_refused(name, value):
    with pytest.raises(ValueError) as refused:
        validate_campaign(_filled(**{name: value}))

    assert not isinstance(refused.value, CampaignNotReady)
    assert f"batch.{name}" in str(refused.value)


@pytest.mark.parametrize(("name", "value"), WRONG_BATCH_VALUES)
def test_a_wrong_field_is_refused_while_the_rest_of_the_batch_is_open(name, value):
    # The shipped file with one field filled in wrongly: it is refused when it is loaded,
    # it does not wait until the last field is filled.
    with pytest.raises(ValueError) as refused:
        validate_campaign(_changed(f"batch.{name}", value))

    assert f"batch.{name}" in str(refused.value)


def test_every_field_of_the_batch_has_a_wrong_value_in_the_table():
    assert {name for name, _ in WRONG_BATCH_VALUES} == set(BATCH_FIELDS) - {"agent_model"}


# ----------------------------------------------------------- fields that have to agree
def test_the_planned_episodes_fit_the_limit_of_the_batch():
    limits = {"episodes": 3, "control_steps": 6000, "wall_clock_s": 28800}

    validate_campaign(_filled(init_states=[1], init_identity={1: SHA_A}, repeats=3, batch_limits=limits))
    with pytest.raises(ValueError, match="batch.batch_limits.episodes"):
        validate_campaign(_filled(init_states=[1], init_identity={1: SHA_A}, repeats=4, batch_limits=limits))
    with pytest.raises(ValueError, match="batch.batch_limits.episodes"):
        validate_campaign(
            _filled(init_states=[1, 2], init_identity={1: SHA_A, 2: SHA_B}, repeats=2, batch_limits=limits)
        )


def test_one_episode_fits_the_limits_of_the_batch():
    with pytest.raises(ValueError, match="batch.batch_limits.control_steps"):
        validate_campaign(_filled(batch_limits={"episodes": 3, "control_steps": 1999, "wall_clock_s": 28800}))
    with pytest.raises(ValueError, match="batch.batch_limits.wall_clock_s"):
        validate_campaign(_filled(batch_limits={"episodes": 3, "control_steps": 6000, "wall_clock_s": 1799}))


def test_a_learning_batch_fits_the_development_clock():
    eight_hours = 8 * 3600

    validate_campaign(_filled(batch_limits={"episodes": 3, "control_steps": 6000, "wall_clock_s": eight_hours}))
    with pytest.raises(ValueError, match="development clock"):
        validate_campaign(
            _filled(batch_limits={"episodes": 3, "control_steps": 6000, "wall_clock_s": eight_hours + 1})
        )


def test_the_development_clock_binds_learning_batches_only():
    # A confirmation batch has its own limit (runbook, section 4); the development clock is not its clock.
    validate_campaign(
        _filled(
            mode="confirmation",
            reset_allowed=False,
            batch_limits={"episodes": 3, "control_steps": 6000, "wall_clock_s": 8 * 3600 + 1},
        )
    )


def test_each_initial_state_has_its_identity_and_no_two_share_one():
    two = {"episodes": 6, "control_steps": 12000, "wall_clock_s": 28800}

    validate_campaign(_filled(init_states=[1, 2], init_identity={1: SHA_A, 2: SHA_B}, batch_limits=two))
    with pytest.raises(ValueError, match="batch.init_identity"):  # one state without an identity
        validate_campaign(_filled(init_states=[1, 2], init_identity={1: SHA_A}, batch_limits=two))
    with pytest.raises(ValueError, match="batch.init_identity"):  # the same state under two numbers
        validate_campaign(_filled(init_states=[1, 2], init_identity={1: SHA_A, 2: SHA_A}, batch_limits=two))
    with pytest.raises(ValueError, match="batch.init_identity"):  # an identity for a state that is not run
        validate_campaign(_filled(init_states=[1], init_identity={1: SHA_A, 2: SHA_B}))
    with pytest.raises(ValueError, match="batch.init_identity"):  # the identity of another state
        validate_campaign(_filled(init_states=[1], init_identity={2: SHA_A}))


def test_a_confirmation_batch_allows_no_reset_beyond_the_start_of_each_episode():
    confirmation = dict(
        mode="confirmation",
        init_states=[1, 2, 3],
        init_identity={1: SHA_A, 2: SHA_B, 3: "c" * 64},
        repeats=1,
        batch_limits={"episodes": 3, "control_steps": 6000, "wall_clock_s": 7200},
    )

    validate_campaign(_filled(reset_allowed=False, **confirmation))
    with pytest.raises(ValueError, match="batch.reset_allowed"):
        validate_campaign(_filled(reset_allowed=True, **confirmation))


def test_fields_that_have_to_agree_wait_until_both_are_filled():
    # Four repeats do not fit three episodes, but the limit is still open: nothing to compare yet.
    validate_campaign(_filled(repeats=4, batch_limits=None))
    validate_campaign(_filled(init_identity=None, init_states=[1, 2], batch_limits=None))
    validate_campaign(_filled(mode=None, reset_allowed=True))


def test_readiness_checks_the_whole_configuration_first():
    campaign = _filled()
    campaign["experiment"]["effort"] = "low"

    with pytest.raises(ValueError, match="experiment.effort") as refused:
        require_batch_ready(campaign)
    assert not isinstance(refused.value, CampaignNotReady)


def test_what_follows_round_6_is_registered_before_collection_a_probe_and_a_conditional_learning_step():
    """The user's instruction of 2026-11-15, about 19:28 CST, items 3 to 6 and 8."""
    shipped = _shipped()
    loop = shipped["closed_loop"]

    assert (loop["date"], loop["after_round"]) == ("2026-11-15", 6)
    assert loop["per_episode_limits"] == "as_registered_for_round_5" and loop["previous_windows"] == "unchanged"
    assert loop["deferred"] == ["three_bottle_cases", "lying_bottle_cases", "independent_learning_replication"]
    # What the instruction rules out as a requirement of this step.
    assert loop["three_way_escalation_system"] == "not_a_required_milestone" and loop["active_perception_branch"] == "not_required"
    assert loop["self_launching_loop"] is False
    # Four things reported apart for every run, and what the host changed kept apart from what the robot did.
    assert loop["reported_apart"] == ["benchmark_completion", "object_protection", "agent_declaration", "episode_termination"]
    assert loop["host_changes"] == "kept_apart_from_effects_of_the_robot"
    probe = loop["frozen_probe"]
    assert probe["situations"] * probe["contexts"] == probe["episodes"] == 6 and probe["model_sessions"] == 0
    assert probe["window"] == "frozen_checks_stage_of_round_6_reopened_once" and probe["stops_at"] == "the_registered_set"
    assert probe["spare_replaces"] == "infrastructure_invalid_or_change_not_applied_only"
    step = loop["learning_step"]
    assert step["round"] == 7 and 7 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert step["condition"] == "the_frozen_bundle_does_not_handle_the_registered_situations"
    # The actor decides what needs changing; the review decides nothing; no bundle starts a session.
    assert (step["actor_sessions_planned"], step["diagnosis_or_repair_supplied"]) == (1, False)
    assert (step["review_sessions_planned"], step["review_decides"], step["session_started_by_a_bundle"]) == (1, "nothing", False)
    assert step["retries"] == "within_the_remaining_allowance" and step["report_session"] is False
    assert step["validation_starts"] == "fresh_registered_apart_and_handed_to_no_role"
    assert step["validation_conditions"] == "matched_to_the_probe"
    assert step["validation_cases"] * step["bundles_on_each_case"] == 16
    assert step["validation_window"] == "frozen_checks_stage_of_round_7_with_one_reopening_registered_in_advance"
    # The reviewing role of that step is one of the campaign's roles.
    assert "skill_reviewer" in shipped["experiment"]["roles"]


def test_the_reuse_step_is_registered_before_collection_a_fresh_actor_a_package_and_no_solution_of_the_source_task():
    """The user's instruction of 2026-11-15, about 19:28 CST, items 7 and 8, registered when its turn came (2026-11-16)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["reuse_step"]

    assert step["round"] == 8 and 8 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert (step["task"], step["plan"], step["source"]) == ("libero_goal_swap:2", "bottle-on-cabinet-collection", "the_frozen_record_of_round_7")
    # The limits of an episode are those of the loop: nothing is raised for the new task.
    assert shipped["closed_loop"]["per_episode_limits"] == "as_registered_for_round_5"
    # Who selects the package and who copies it: the selection writes no code.
    assert (step["curation_sessions_planned"], step["package_selected_by"]) == (1, "the_review_role_by_function_name")
    assert step["package_code_copied_by"] == "the_host_as_it_is"
    # "without the original whole-task solution or debugging history"; "may read the reusable skill code".
    assert (step["actor"], step["actor_sessions_planned"]) == ("fresh", 1)
    assert step["whole_task_solution_or_history_supplied"] is False and step["records_of_the_source_task_supplied"] is False
    assert step["reusable_skill_code_readable"] is True
    # "Record separately what it reused, parameterized, added, or rewrote."
    assert step["recorded_apart"] == ["reused_as_it_is", "parameterized", "added", "rewritten"]
    assert step["retries"] == "within_the_remaining_allowance" and step["report_session"] is False
    # Baselines come after the agent is complete: none is part of this step.
    assert step["comparison_without_the_package"] == "not_run"
    # One look-only collection, which is the episode the round has more than the seventh.
    eighth = next(entry for entry in shipped["development_clock"]["rounds"] if entry["round"] == 8)
    assert step["look_only_collections"] == 1 and eighth["development_episodes"] == 3 + step["look_only_collections"]
    assert step["validation_starts"] == "fresh_registered_apart_and_handed_to_no_role"
    assert step["validation_cases"] == "fixed_in_the_host_registration_before_the_actor_session"
    assert step["validation_window"] == "frozen_checks_stage_of_round_8" and step["session_started_by_a_bundle"] is False




def test_the_revision_of_the_shared_package_is_registered_before_collection_with_its_limits_and_how_reuse_is_read():
    """The instruction of 2026-11-16, about 11:52 CST (PROJECT.md D55), items 2 to 8."""
    shipped = _shipped()
    step = shipped["closed_loop"]["shared_revision"]

    assert (step["round"], step["date"]) == (9, "2026-11-16") and 9 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"]
    assert step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    # Item 2: the actor says which assumptions limit the package; nothing of ours and nothing host-only is supplied.
    assert step["assumptions_identified_by"] == "the_actor" and step["shared_artifact_revised_by"] == "the_actor"
    assert step["diagnosis_abstraction_formulas_thresholds_or_repair_supplied"] is False
    assert step["host_only_information_supplied"] is False
    # Items 3 and 6: one frozen package for both tasks; reuse is read from execution, helpers alone are not reuse of the
    # skill, and no call of an unsuitable function is asked for. The result of round 8 stays.
    assert step["shared_implementation_and_model"] == "one_frozen_package_for_both_tasks"
    assert step["task_goals_and_parameter_bindings"] == "may_differ"
    assert step["reuse_read_from"] == "execution_evidence_of_which_function_issued_each_command"
    assert step["calling_shared_helpers_alone_counts_as_reuse"] is False and step["legacy_function_calls_forced"] is False
    assert step["result_of_round_8_under_its_rule"] == "kept"
    # Item 5: the limits of the round are the campaign's, nothing extends them, and an earlier bundle that is compared
    # runs as a derived bundle with its declared shares raised; what was run before keeps its limits.
    assert step["per_episode_limits"] == {
        "step_budget": shipped["episode_limits"]["step_budget"],
        "perception_requests_per_episode": shipped["monitoring"]["resource_limits"]["perception_requests_per_episode"],
    } == {"step_budget": 4500, "perception_requests_per_episode": 450}
    assert step["automatic_extension_of_limits"] is False and step["earlier_results"] == "kept_under_their_limits"
    assert step["compared_earlier_bundles"].startswith("labelled_derived_bundles")
    # Item 4: what the framework corrects is recorded apart from what the actor learned.
    assert step["framework_corrections_recorded_apart_from_learned_revisions"] is True
    # Items 6 and 7: fresh starts, both bundles on each, one case with a change during execution and its two controls,
    # and the budget of the recovery checked before registration.
    assert step["validation_starts"] == "fresh_registered_apart_and_handed_to_no_role" and step["bundles_on_each_case"] == 2
    assert step["change_during_execution_cases"] == 1 and step["controls_of_the_change"] == ["unchanged", "irrelevant_change"]
    assert step["budget_of_the_recovery_checked_before_registration"] is True
    # Item 8: what is reported apart, and what is outside the round.
    assert step["reported_apart"] == ["task_completion", "declarations", "object_effects", "reuse", "resource_costs"]
    assert step["broad_baselines"] == "not_run" and step["session_started_by_a_bundle"] is False and step["report_session"] is False


def test_the_round_on_a_change_after_the_last_check_is_registered_before_collection_with_its_links_and_its_bounds():
    """The instruction of 2026-11-16, about 19:25 CST (PROJECT.md D56), items 2 to 7."""
    shipped = _shipped()
    step = shipped["closed_loop"]["interruption_response"]

    assert (step["round"], step["date"]) == (10, "2026-11-16") and 10 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"]
    assert step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    assert (step["source_package"], step["actor"]) == ("the_registered_package_of_round_9", "the_actor_of_round_9")
    # Item 2: one primary situation, after the skill's last relevant check, with its two controls; what the interface
    # can show in time and what a recovery needs are checked before anything is registered.
    assert step["primary_situations"] == 1
    assert step["change_occurs"] == "while_the_shared_skill_executes_after_its_last_relevant_check"
    assert step["controls_of_the_change"] == ["unchanged", "irrelevant_change"]
    assert step["observation_opportunity_and_recovery_budget_checked_before_registration"] is True
    # Item 3: the counterexample is the frozen bundle of round 9, run unchanged; the actor gets what it handed over and
    # the public records it may see, and nothing of ours.
    assert step["counterexample_from"] == "the_frozen_bundle_of_round_9_run_unchanged"
    assert step["handed"] == ["its_existing_artifacts", "permitted_public_execution_records"]
    assert step["diagnosis_thresholds_cancellation_patch_or_recovery_sequence_supplied"] is False
    assert step["host_only_information_or_researcher_interpretation_supplied"] is False
    assert step["revisable_by_the_actor"] == ["shared_skill_model", "execution_code", "monitors"]
    assert step["each_change_justified_by"] == "the_observations_the_actor_names"
    # Item 4: six links, each scored apart; a cancellation is no recovery, an invalid action has to stop and stay
    # stopped, and an irrelevant change must not interrupt. The judgements are the agent's, the mechanics the harness's.
    assert step["links_scored_apart"] == [
        "change_appears_in_permitted_observations",
        "invalid_condition_or_binding_recognized",
        "affected_action_interrupted",
        "interruption_handled_safely_and_state_updated",
        "viable_continuation_by_replanning_or_justified_response",
        "task_and_object_protection_met_then_correct_declaration",
    ]
    assert step["cancellation_alone_counts_as_recovery"] is False and step["silent_retry_of_the_invalid_action_checked"] is True
    assert step["unjustified_interruption_on_an_irrelevant_change_counts_against"] is True
    assert step["judgements_and_responses_supplied_by"] == "the_agent_generated_artifacts"
    assert step["harness_provides"] == ["reliable_observations", "interruption_mechanics", "reason_propagation", "bounded_execution"]
    # Item 5: frozen before validation; new starts and change timings; frozen versions compared on matched terms; a
    # regression set for both tasks; what was there before stays, and a later recovery erases nothing.
    assert step["frozen_before_validation"] is True and step["bundles_on_each_case"] == 2
    assert step["validation_starts_and_change_timings"] == "newly_registered_and_handed_to_no_role"
    assert step["compared"] == "frozen_versions_on_matched_starts_interventions_interfaces_and_limits"
    assert step["regression_tasks"] == step["tasks"]
    assert step["regression_reads"] == ["shared_skill_performs_the_common_manipulation", "completion", "declarations", "object_protection"]
    assert step["earlier_bundles_registrations_verdicts_and_records"] == "kept"
    assert step["later_recovery_erases_an_earlier_violation"] is False
    # Item 6: what stays bounded and what is put off; what is recorded meanwhile.
    assert step["review_role"] == "optional_existing_role_for_a_consistency_check"
    assert step["larger_multi_agent_architecture"] == "not_introduced" and step["causal_attribution_study"] == "not_part_of_this_round"
    assert step["deferred"] == ["perception_speed_optimization", "adaptive_perception", "lighter_replacement_models"]
    assert step["perception_latency_recorded_apart_from_control_time"] is True
    assert step["motion_smoothness"] == "recorded_as_an_unconfirmed_observation"
    # Item 7: the limits of an episode are the campaign's, for every bundle that is compared, and nothing extends them.
    assert step["per_episode_limits"] == {
        "step_budget": shipped["episode_limits"]["step_budget"],
        "perception_requests_per_episode": shipped["monitoring"]["resource_limits"]["perception_requests_per_episode"],
    } == {"step_budget": 4500, "perception_requests_per_episode": 450}
    assert step["automatic_extension_of_limits"] is False
    assert step["hand_overs_at_most"] == 2 and step["report_session"] is False and step["session_started_by_a_bundle"] is False
    assert step["validation_window"] == "frozen_checks_stage_of_round_10_with_one_reopening_registered_in_advance"


def test_the_round_on_the_validity_of_a_grasp_at_the_point_of_action_is_registered_before_collection():
    """The instruction of 2026-11-17, 01:28 CST (PROJECT.md D57; in full in docs/agents/agent-b.md B-0093), items 2 to 7."""
    shipped = _shipped()
    step = shipped["closed_loop"]["execution_validity"]

    assert (step["round"], step["date"]) == (11, "2026-11-17") and 11 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"]
    assert step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    assert (step["source_package"], step["actor"]) == ("the_registered_package_of_round_10", "the_actor_of_rounds_9_and_10")
    # Item 2: the actor diagnoses from what it may see, and nothing of ours is supplied; a validation record that is
    # released is development evidence from then on, and stays a validation record in the report of its round.
    assert step["handed"] == ["its_previous_artifacts", "permitted_public_records_of_round_10_with_the_inconsistent_responses_and_the_controls"]
    assert step["diagnosis_interpretation_patch_thresholds_confirmation_count_schedule_or_recovery_sequence_supplied"] is False
    assert step["released_validation_records_become"] == "development_evidence_with_their_original_status_kept_in_the_historical_report"
    assert step["next_validation_uses"] == "newly_registered_cases"
    # Item 3: validity at the point of action. Two kinds of response are legitimate and are reported apart; an
    # in-flight cancel is not required; a stop alone is not enough; no architecture and no perception call is prescribed.
    assert step["capability_required"] == "an_earlier_successful_check_does_not_stay_authoritative_after_newer_evidence_contradicts_it"
    assert step["response_required_before"] == "closing_at_the_invalid_target"
    assert step["legitimate_responses_reported_apart"] == ["preventing_the_invalid_next_action", "interrupting_the_action_under_way"]
    assert step["in_flight_cancel_required"] is False and step["a_stop_alone_counts"] is False
    assert step["after_a_stop_verified"] == ["state_updates", "justified_continuation_or_replanning", "task_completion", "object_protection", "correct_completion_declaration"]
    assert step["guard_architecture_prescribed"] is False and step["fresh_perception_call_before_every_closure_required"] is False
    assert step["validity_or_uncertainty_established_by"] == "the_agent_generated_artifacts"
    assert step["criteria_and_verdict_of_round_10"] == "unchanged"
    # Item 4: the checks go with the shared skill into both tasks; where they live is the actor's.
    assert step["shared_manipulation_tested_in"] == ["libero_goal_swap:2", "libero_goal_swap:0"]
    assert step["checks_read_in_each_task"] == ["actually_run", "apply_to_the_current_target_and_situation"]
    assert step["whole_task_monitors_required_identical"] is False and step["where_reusable_checks_live"] == "decided_by_the_actor"
    assert step["recorded_for_an_invalidated_condition"] == ["current_skill", "object_binding", "state_estimate", "subsequent_plan"]
    # Item 5: new starts and timings over the monitoring cycle, read with what the frozen revision really checks.
    assert step["validation_starts_and_change_timings"] == "newly_registered_covering_different_positions_in_the_monitoring_cycle"
    assert step["results_read_with"] == "the_actual_checking_behaviour_of_the_frozen_revision"
    assert step["observation_opportunity_established_before_registration"] is True
    assert step["controls_of_the_change"] == ["unchanged", "irrelevant_change"]
    assert step["frozen_before_validation"] is True and step["bundles_on_each_case"] == 2
    assert step["compared"] == "previous_and_revised_bundles_on_the_same_interfaces_limits_and_registered_situations"
    assert step["regression_tasks"] == step["tasks"]
    assert step["reported_apart"] == [
        "when_relevant_evidence_became_available",
        "when_an_invalid_or_uncertain_condition_was_recognized",
        "closure_prevented_or_cancellation_requested",
        "what_execution_did_afterward",
        "recovery_completion_object_effects_and_declarations",
    ]
    assert step["controlled_relocation"] == "allowed" and step["later_recovery_erases_an_earlier_violation"] is False
    assert step["earlier_bundles_registrations_and_results"] == "kept"
    # Item 6: what is put off, and what is not done in its place.
    assert step["deferred"] == ["perception_speed_optimization", "replacement_models", "phase_adaptive_request_allocation", "episode_budgets_scaled_by_planned_subtasks"]
    assert step["monitor_interval_or_confirmation_count_treated_as_fixed"] is False
    assert step["phase_adaptive_scheduling_introduced"] is False
    assert step["calls_routed_through_another_interface_to_evade_the_allowance"] is False
    assert step["a_missing_generic_interface"] == "exact_limitation_and_smallest_extension_reported_before_any_expansion"
    assert step["perception_latency_recorded_apart_from_control_time"] is True
    assert step["motion_smoothness"] == "recorded_as_an_unconfirmed_observation"
    # Item 7: the limits of an episode are the campaign's, for every bundle that is compared, and nothing extends them.
    assert step["per_episode_limits"] == {
        "step_budget": shipped["episode_limits"]["step_budget"],
        "perception_requests_per_episode": shipped["monitoring"]["resource_limits"]["perception_requests_per_episode"],
    } == {"step_budget": 4500, "perception_requests_per_episode": 450}
    assert step["automatic_extension_of_limits"] is False
    assert step["hand_overs_at_most"] == 2 and step["report_session"] is False and step["session_started_by_a_bundle"] is False
    assert step["validation_window"] == "frozen_checks_stage_of_round_11_with_one_reopening_registered_in_advance"


def test_the_round_on_the_shared_skills_own_check_before_the_close_is_registered_before_collection():
    """The instruction of 2026-11-18, 00:16 CST (PROJECT.md D58; in full in docs/agents/agent-b.md B-0098), items 2 to 8."""
    shipped = _shipped()
    step = shipped["closed_loop"]["shared_skill_gap"]

    assert (step["round"], step["date"]) == (12, "2026-11-18") and 12 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"]
    assert step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    assert step["source_package"] == "the_registered_package_of_round_11"
    assert step["criteria_and_results_of_earlier_rounds"] == "unchanged"
    # Item 2: a frozen-bundle test comes first, in the second task, with the change in the gap the monitor does not
    # cover and with controls in which the target is still there; everything is registered before collection.
    assert step["starts_with"] == "a_frozen_bundle_test_before_any_actor_session"
    assert step["frozen_test_task"] == "libero_goal_swap:2"
    assert step["frozen_test_change"] == "after_the_last_periodic_monitor_check_and_before_the_close"
    assert step["frozen_test_handled_by"] == "the_shared_skills_own_check"
    assert step["frozen_test_matched_controls"] == ["target_present_unchanged", "target_present_feasible_with_weak_or_partially_occluded_visual_evidence"]
    assert step["cases_timing_rules_and_scoring_registered_before_collection"] is True
    assert step["single_favourable_phase_of_the_monitor_schedule"] == "avoided"
    assert step["observation_interfaces"] == "existing_only"
    assert step["recorded_for_each_run"] == [
        "what_the_program_observed",
        "what_it_concluded",
        "whether_it_sent_the_close",
        "effect_on_skill_binding_state_and_subsequent_plan",
    ]
    assert step["what_the_program_knew_inferred_from_host_only_state"] is False
    # Item 3: at most one revision, and only after a failure of the frozen test; nothing of ours is supplied; both
    # existing camera views are in the supported interfaces and neither is mandated.
    assert step["actor_revisions_at_most"] == 1 and step["hand_overs_at_most"] == 1
    assert step["actor_revision_held"] == "only_if_the_frozen_test_reveals_a_failure"
    assert step["actor"] == "the_actor_of_rounds_9_to_11"
    assert step["handed"] == ["permitted_public_records", "task_requirements", "accurate_interface_documentation"]
    assert step["actor_states_expected_outcomes_before_execution"] is True
    assert step["diagnosis_threshold_camera_choice_confirmation_rule_or_recovery_sequence_supplied"] is False
    assert step["camera_views_available_through_the_supported_interfaces"] == ["agentview", "robot0_eye_in_hand"]
    assert step["wrist_camera_use_mandated"] is False and step["new_multi_view_system_built"] is False
    assert step["actor_may_revise"] == ["shared_skill_conditions", "state_interpretation", "checks", "execution_logic"]
    assert step["harness_provides"] == ["reliable_observations", "cancellation", "recording"]
    assert step["task_specific_remedy_embedded_in_the_harness"] is False
    assert step["shown_for_the_research_question"] == [
        "evidence_changes_a_condition_or_state_judgement",
        "a_binding_or_prediction_is_invalidated",
        "the_unchanged_planners_subsequent_composition_is_affected",
    ]
    # Item 4: fresh validation cases in both tasks, against the previous bundle, six outcomes apart.
    assert step["validation_cases"] == "freshly_registered_before_the_revised_bundle_runs"
    assert step["records_handed_to_the_actor_become"] == "development_evidence_and_no_longer_count_as_unseen_validation"
    assert step["validation_tasks"] == ["libero_goal_swap:2", "libero_goal_swap:0"] and step["bundles_on_each_validation_case"] == 2
    assert step["outcomes_evaluated_apart"] == [
        "prevention_of_an_invalid_close_when_the_bound_target_has_moved",
        "handling_of_insufficient_evidence_without_treating_uncertainty_as_established_truth",
        "no_unnecessary_interruption_on_unchanged_or_irrelevant_change_controls",
        "state_update_recovery_and_task_completion_after_an_interruption_or_refusal",
        "correct_completion_declarations_and_object_protection",
        "actual_use_of_the_shared_checks_in_both_tasks_with_the_previous_capabilities_retained",
    ]
    assert step["a_justified_refusal_counts_as_recovery_and_completion"] is False
    assert step["an_always_stop_policy_passes_by_avoiding_invalid_actions"] is False
    assert step["trajectory_level_object_effect_violations_kept_after_later_success"] is True
    assert step["generative_model_calls_during_execution"] is False
    # Item 5: the round stops after the registered validation; nothing opens a further revision by itself.
    assert step["stopping_point"] == "frozen_test_then_at_most_one_revision_then_the_registered_validation_then_the_report"
    assert step["another_revision_opened_automatically"] is False
    assert step["limiting_factor_of_observability_or_perception_latency"] == "identified_explicitly_and_not_made_a_prerequisite"
    # Item 6: motion continuity is recorded and nothing of motion changes; what stays deferred.
    assert step["motion_continuity"] == "recorded_as_a_separate_follow_up"
    assert step["motion_segmentation_controller_or_trajectory_generation_changed"] is False
    assert step["deferred"] == [
        "sam3_replacement",
        "perception_acceleration",
        "general_adaptive_perception_scheduling",
        "comparison_of_continuous_cancellable_execution",
        "episode_budgets_scaled_by_planned_subtasks",
    ]
    # Item 8: the limits of an episode are the campaign's, equal for the bundles that are compared.
    assert step["per_episode_limits"] == {
        "step_budget": shipped["episode_limits"]["step_budget"],
        "perception_requests_per_episode": shipped["monitoring"]["resource_limits"]["perception_requests_per_episode"],
    } == {"step_budget": 4500, "perception_requests_per_episode": 450}
    assert step["limits_equal_for_compared_bundles"] is True and step["automatic_extension_of_limits"] is False
    assert step["report_session"] is False and step["session_started_by_a_bundle"] is False
    assert step["validation_window"] == "frozen_checks_stage_of_round_12_with_one_reopening_registered_in_advance"
    # Item 7: what comes after the round.
    assert step["after_the_round"] == "a_cpu_only_planning_analysis_for_experience_guided_search_with_frozen_models_and_recorded_observations"


def test_the_round_on_placement_candidates_is_registered_before_collection():
    """The instruction of 2026-11-19, about 04:00 CST (PROJECT.md D59; in full in docs/agents/agent-a.md A-0075), items 2 to 8."""
    shipped = _shipped()
    step = shipped["closed_loop"]["placement_candidates"]

    assert (step["round"], step["date"]) == (13, "2026-11-19") and 13 in [entry["round"] for entry in shipped["development_clock"]["rounds"]]
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"]
    assert step["source_package"] == "the_registered_package_of_round_12"
    assert step["baseline"] == "the_bundles_frozen_in_round_12_with_their_fixed_places"
    assert step["criteria_and_results_of_earlier_rounds"] == "unchanged"
    # Item 2: what is borrowed, how it is handed, and what is not said of it.
    reference = step["external_reference"]
    assert reference["what"] == "excerpts_of_the_public_skill_library_of_aspire"
    assert reference["ideas_reused_with_attribution"] == ["scene_derived_placement_candidates", "geometric_ranking", "ik_filtering"]
    assert reference["handed_to_the_actor_as"] == "reference_material" and reference["recorded_as_external_assistance"] is True
    assert reference["scene_specific_destination_coordinates_supplied"] is False and reference["repair_prescribed"] is False
    assert reference["candidate_generation_described_as_absent_from_aspire"] is False
    # Item 3: what the actor revises, and how missing evidence and experience are to be treated.
    assert step["actor_revises"] == ["candidate_generation", "use_of_experience"]
    assert step["candidates_depend_on"] == ["the_current_scene", "the_object_being_moved"]
    assert step["considerations_named_by_the_user"] == ["support", "object_footprint", "occupied_space", "clearance", "reachability"]
    assert step["public_inputs_audited_first"] is True and step["missing_evidence"] == "remains_uncertain"
    assert step["an_area_without_a_detected_bottle_counts_as_observed_empty_support"] is False
    assert step["experience_generalizes_through"] == "relevant_scene_and_action_properties_where_supported"
    assert step["kept_apart"] == ["observed_outcomes", "geometric_heuristics", "hypotheses"]
    assert step["an_untested_preference_presented_as_an_established_success_estimate"] is False
    # Item 4: several alternatives for the planner, and the smallest change of its interface.
    assert step["alternatives_exposed_to_the_planner"] == "a_bounded_set_of_distinct_candidates_with_bindings_and_placement_parameters"
    assert step["a_dynamic_list_that_returns_only_the_first_feasible_location"] == "not_what_is_asked"
    assert step["predicted_states_include"] == "occupancy_created_by_earlier_planned_placements"
    assert step["experience_may"] == ["prioritize_candidates", "guide_an_initially_restricted_search_with_bounded_expansion_when_it_fails"]
    assert step["current_observed_constraints"] == "take_precedence_over_remembered_preferences"
    assert step["planner"] == "unchanged_where_its_interfaces_suffice"
    assert step["interface_extension"] == "the_smallest_necessary_change_documented_and_versioned_apart_from_the_actors_learned_revision"
    assert step["interface_extension_of_this_version"] == [
        "a_pool_of_candidates_restricted_by_the_planner",
        "a_cost_of_a_candidates_own",
        "rejected_candidates_recorded",
        "generator_calls_recorded_with_their_cost",
    ]
    # Item 5: what stays, and what is verified on the CPU before any simulator collection.
    assert step["runtime"] == ["frozen_programs", "perception_tools", "bounded_search"] and step["generative_model_calls_during_execution"] is False
    assert step["preserved"] == [
        "object_binding", "execution_condition_checks", "monitoring", "cancellation", "invalidation_of_stale_facts", "replanning", "completion_confirmation",
    ]
    assert step["mechanisms_use"] == "the_selected_candidates_actual_parameters"
    assert step["verified_on_the_cpu_before_simulator_collection"] == [
        "multiple_distinct_candidates_reach_the_planner",
        "hypothetical_placements_update_occupancy",
        "unknown_regions_are_not_silently_treated_as_safe",
        "candidate_generation_geometric_checks_ik_calls_and_search_have_explicit_bounds_and_recorded_costs",
        "existing_execution_and_monitor_contracts_remain_intact",
    ]
    assert step["deferred"] == ["perception_acceleration", "motion_smoothing"]
    assert step["planning_predictions"] == "checked_against_actual_execution_and_object_effects"
    # Item 6: two comparisons, registered before collection, on starts the actor was not handed.
    assert step["registered_before_collection"] == ["a_small_matched_validation_set", "two_comparisons"]
    assert step["comparisons"] == {
        "candidate_generation": ["the_frozen_fixed_position_version", "scene_derived_candidates_with_neutral_ordering"],
        "experience_guidance": [
            "the_same_pool_and_feasibility_checks_with_neutral_ordering",
            "the_same_pool_and_feasibility_checks_with_experience_guided_ordering_or_initial_restriction_and_expansion",
        ],
    }
    assert step["validation_includes"] == [
        "existing_locations_usable",
        "existing_locations_not_usable_while_another_placement_is_available",
        "two_objects_where_the_first_placement_affects_the_second",
        "a_preferred_candidate_unavailable",
    ]
    assert step["validation_starts"] == "new_and_not_handed_to_the_actor" and step["compared_bundles_frozen"] is True
    assert step["resource_limits"] == "equal_within_each_comparison"
    assert step["recorded"] == ["candidate_generation", "rejection", "ranking", "selection", "resulting_complete_plans", "execution_outcomes"]
    assert step["search_effort_reported_with"] == ["candidate_generation_costs", "ik_costs"]
    assert step["if_meaningful_alternative_plans_are_never_compared"] == "reported_as_a_limitation"
    assert step["more_candidates_alone_establish_improved_search"] is False
    assert step["a_finite_candidate_pool_establishes_global_optimality"] is False
    # Item 7: the regressions and what is reported apart.
    assert step["regressions"] == {
        "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
        "include": "representative_execution_change_cases_exercising_shared_pre_close_checks_and_recovery",
    }
    assert step["reported_apart"] == [
        "task_completion_together_with_object_protection",
        "completion_declarations_and_their_correctness",
        "detection_interruption_or_prevention_and_recovery",
        "prediction_accuracy_and_planning_and_search_costs",
    ]
    assert step["historical_records_frozen_results_and_original_acceptance_outcomes"] == "preserved"
    assert step["regressions_kept_visible_and_diagnosed_by"] == "the_actor_from_permitted_evidence"
    # Item 8: the allowance, what is reported before a session, and the limits of an episode.
    # Round 13 ran under the fifth amendment; the sixth (the instruction of 2026-11-19, about 23:50 CST) came after it.
    assert step["cumulative_token_limit"] == shipped["budget"]["amendments"][4]["to_tokens"] == 10_000_000
    assert step["before_the_next_actor_session_reported_to_the_user"] == ["remaining_allowance", "readiness_findings", "bounded_experiment_scope", "expected_usage"]
    assert step["if_the_necessary_work_does_not_fit"] == "the_shortfall_is_explained_before_the_allowance_is_exceeded"
    assert step["user_notified_before"] == ["gpu_runs", "service_starts", "model_sessions"]
    assert step["per_episode_limits"] == {
        "step_budget": shipped["episode_limits"]["step_budget"],
        "perception_requests_per_episode": shipped["monitoring"]["resource_limits"]["perception_requests_per_episode"],
    } == {"step_budget": 4500, "perception_requests_per_episode": 450}
    assert step["limits_equal_for_compared_bundles"] is True and step["automatic_extension_of_limits"] is False
    assert step["hand_overs_at_most"] == 1 and step["report_session"] is False and step["session_started_by_a_bundle"] is False
    assert step["validation_window"] == "frozen_checks_stage_of_round_13_with_one_reopening_registered_in_advance"



def test_the_round_on_the_execution_state_planning_loop_is_registered_before_collection():
    """The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61; in full in docs/agents/agent-a.md A-0086)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["execution_state"]
    rounds = shipped["development_clock"]["rounds"]

    assert [entry for entry in rounds if entry["round"] == 15] == [{
        "round": 15,
        "date": "2026-11-20",
        "hours": 8,
        "development_episodes": 24,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }]
    assert (step["round"], step["date"], step["source_package"]) == (15, "2026-11-20", "the_registered_package_of_round_14")
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"] and step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    # Item 1: what is kept.
    assert step["criteria_and_results_of_earlier_rounds"] == "unchanged" and step["previous_experiment_records"] == "kept_intact"
    assert step["acceptance_verdicts_limitations_and_frozen_results_of_round_14"] == "preserved"
    # Item 2: what the actor does and what it is given.
    assert step["priority"] == "the_remaining_execution_state_planning_loop"
    assert step["actor_uses"] == "the_permitted_public_failure_records"
    assert step["actor_diagnoses_and_revises"] == ["state_representation", "skill_preconditions", "recovery_logic"]
    assert step["actor_is_given"] == ["task_requirements", "accurate_interface_documentation"]
    assert step["our_causal_diagnosis_given"] is False and step["predicate_to_change_identified"] is False and step["recovery_sequence_prescribed"] is False
    assert step["actor_explains_its_changes_and_states_testable_expectations"] == "before_execution"
    # Item 3: the collision model.
    assert step["collision_model"] == "fixed_for_this_learning_comparison"
    assert step["collision_model_calibration"] == "a_separately_versioned_engineering_change_with_separate_evidence"
    assert step["to_establish"] == "whether_the_agent_can_handle_an_unsuccessful_or_partially_completed_skill_without_losing_track_of_the_actual_execution_state"
    # Item 4: the comparison.
    assert step["revised_bundle"] == "frozen_then_validated_on_newly_registered_starts"
    assert step["baseline"] == "under_the_same_framework_backend_and_resource_limits" and step["validation_set"] == "small"
    assert step["validation_exercises"] == ["the_relevant_failure_branch", "normal_execution", "regressions_on_both_existing_tasks"]
    assert step["checked"] == [
        "the_state_used_for_planning_remains_consistent_with_available_execution_and_observation_evidence",
        "subsequent_skills_are_selected_only_when_their_actual_prerequisites_hold",
        "recoverable_cases_reach_completion_with_object_protection_and_a_correct_completion_declaration",
        "cases_without_an_established_recovery_stop_appropriately_rather_than_continue_with_incompatible_actions",
    ]
    assert step["safe_stopping_and_successful_recovery"] == "reported_separately"
    assert step["a_trajectory_level_object_violation_is_preserved_when_the_task_later_completes"] is True
    # Scope and operation.
    assert step["this_round"] == "strengthens_the_existing_closed_loop" and step["deferred"] == ["perception_acceleration", "broader_optimization"]
    assert step["model_effort_and_subscription_route"] == "unchanged"
    assert step["cumulative_token_limit"] == 15_000_000
    assert step["user_notified_before"] == ["model_sessions", "gpu_runs", "service_starts"]
    assert step["ordinary_implementation_decisions"] == "made_independently"
    # What the framework adds for the round is engineering, versioned with it, and touches nothing of the planner.
    assert step["engineering_of_this_version"] == [
        "a_registered_fault_of_an_interface_the_checking_planner_silent_while_a_thing_is_carried",
        "the_robot_state_and_the_entries_of_the_history_documented_exactly",
    ]
    assert step["a_fault_of_an_interface_changes_the_collision_model_or_an_answered_request"] is False
    assert step["a_fault_of_an_interface_is_in_a_public_record_or_a_bundle"] is False
    assert step["perturbations_registered_by"] == "action_phase"
    assert step["per_episode_limits"] == shipped["closed_loop"]["motion_validation"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # Round 14's terms stay as they were registered.
    assert shipped["closed_loop"]["motion_validation"]["round"] == 14


ACTOR_INSTRUCTION_OF_ROUND_16 = (
    "Review the execution records and identify where your skills or plans cease to match what the robot observes. "
    "Revise your model so the robot can continue from the state it actually reaches, complete the task when feasible, "
    "and protect objects throughout execution. Explain the evidence for each change and state your testable "
    "expectations before running it."
)


def test_the_round_on_continuing_from_the_state_actually_reached_is_registered_before_collection():
    """The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62; in full in docs/agents/agent-a.md A-0093)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["reached_state_continuation"]
    rounds = [entry for entry in shipped["development_clock"]["rounds"] if entry["round"] == 16]

    assert rounds[-1] == {
        "round": 16,
        "date": "2026-11-21",
        "hours": 8,
        "development_episodes": 24,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    assert (step["round"], step["date"], step["source_package"]) == (16, "2026-11-21", "the_registered_package_of_round_15")
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"] and step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    # What is kept, and the models.
    assert step["previous_settings"] == "kept_unless_explicitly_changed" and step["previous_experiment_records"] == "kept_intact"
    assert step["frozen_bundles_and_historical_results_of_round_15"] == "preserved" and step["round_15_closed_with_its_attribution"] is True
    assert step["implementation_and_operator_model"] == {"model": "claude-opus-5-5", "effort": "max"}
    assert step["experimental_actor_and_offline_roles"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["cumulative_token_limit"] == 15_000_000
    assert step["during_episodes"] == ["the_frozen_code", "the_perception_tools", "the_bounded_planner"]
    assert step["generative_model_calls_during_episodes"] is False
    # Item 2: the interfaces first, on the CPU.
    assert step["interfaces_checked_on_the_cpu"] == "before_the_learning_session"
    assert step["generic_harness_fixes"] == "versioned_separately" and step["task_specific_repairs"] == "left_to_the_actor"
    # Item 3: the actor's instruction is the user's sentence, word for word; what stays out of its workspace.
    assert step["actor_instruction"] == ACTOR_INSTRUCTION_OF_ROUND_16
    assert step["actor_is_given"] == ["the_permitted_public_failure_records", "task_requirements", "limits", "accurate_interface_documentation"]
    assert step["kept_out_of_the_actor_workspace"] == ["the_cpu_diagnosis", "the_private_evaluation", "the_validation_cases", "the_rest_of_the_instruction"]
    assert step["reuse_of_earlier_candidates_or_expansion_of_the_search"] == "the_actors_decision"
    # Item 4: the comparison and its three cases.
    assert step["revised_bundle"] == "frozen_then_validated_on_fresh_starts"
    assert step["comparison"] == "a_small_matched_comparison_against_the_round_15_baseline_registered_in_advance"
    assert step["equal_for_both_bundles"] == ["framework", "curobo_backend", "execution_rules", "resource_limits"]
    assert step["feasibility_assumptions"] == "verified_from_the_actual_held_pose"
    assert step["host_side_cases"] == [
        "the_chosen_destination_becomes_occupied_after_pickup_and_at_least_one_earlier_candidate_remains_reachable_with_the_object_in_hand",
        "the_same_kind_of_change_with_no_earlier_candidate_feasible_from_the_held_pose_and_a_reachable_placement_outside_the_old_pool",
        "a_skill_returns_with_the_object_still_held_and_no_carried_path_validated_within_budget",
    ]
    # Item 5: execution and search apart.
    assert step["evaluated_apart"] == ["execution", "search"]
    assert step["execution_records"] == ["grasp_retained", "goal_reached", "completion_declared_correctly", "objects_protected_throughout_the_trajectory"]
    assert step["endings_distinguished"] == ["successful_recovery", "deliberate_safe_stopping", "retry_limit_exhaustion"]
    assert step["search_records"] == [
        "candidates_retained",
        "candidates_re_evaluated",
        "candidates_newly_generated",
        "motion_validation_calls",
        "control_steps",
        "extra_releases_or_re_grasps",
    ]
    assert step["regenerating_all_candidates_and_succeeding"] == "may_demonstrate_held_object_replanning"
    assert step["adaptive_search_credited"] == "only_when_the_traces_show_how_the_search_decision_changed_with_the_evidence"
    assert step["coordinate_equality_distinguishes_reuse_from_regeneration"] is False
    assert step["newly_selected_carried_paths"] == "validated_by_curobo_from_the_current_pose_with_the_object_attached_and_the_checked_trajectory_executed"
    assert step["a_refusal_a_timeout_or_a_cancellation"] == "keeps_its_meaning_through_the_caller"
    assert step["collision_model"] == "fixed" and step["collision_model_calibration"] == "a_separate_engineering_change_with_its_own_evidence"
    assert step["regressions"] == "retained_on_both_existing_tasks"
    assert step["user_notified_before"] == ["model_sessions", "gpu_runs", "service_starts", "development_runs"]
    assert step["ordinary_implementation_decisions"] == "made_independently"
    # What the framework adds is engineering, versioned apart, and touches no interface of a program and no collision model.
    assert step["engineering_of_this_version"] == [
        "a_failing_host_listener_made_visible_to_the_evaluator",
        "a_registered_shift_of_a_standing_thing_after_another_thing_was_taken_up",
    ]
    assert step["engineering_changes_the_collision_model_or_an_interface_of_a_program"] is False
    assert step["a_shift_after_a_lift_is_in_a_public_record_or_a_bundle"] is False
    assert step["perturbations_registered_by"] == "action_phase"
    assert step["per_episode_limits"] == shipped["closed_loop"]["execution_state"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # Round 15's terms stay as they were registered.
    assert shipped["closed_loop"]["execution_state"]["round"] == 15


def test_round_16b_on_the_hand_off_with_the_bottle_held_is_registered_before_collection():
    """The user's instruction of 2026-11-22 to Agent B (PROJECT.md D63; in full in docs/agents/agent-b.md B-0102)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["held_state_handoff"]
    rounds = [entry for entry in shipped["development_clock"]["rounds"] if entry["round"] == 17]

    assert rounds[-1] == {
        "round": 17,
        "date": "2026-11-22",
        "hours": 8,
        "development_episodes": 26,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    # The clock's seventeenth round is the round the user calls 16B.
    assert (step["round"], step["known_as"], step["date"], step["source_package"]) == (17, "16B", "2026-11-22", "the_registered_package_of_round_15")
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"] and step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    # What is kept: round 16 as it stands is 16A, its result stands, and nothing is frozen or committed as the final milestone.
    assert step["previous_settings"] == "kept_unless_explicitly_changed" and step["previous_experiment_records"] == "kept_intact"
    assert step["round_16_as_it_stands"] == "preserved_as_16A_and_kept_reproducible" and step["result_of_16A"] == "stands"
    assert step["freezing_or_committing_round_16_as_the_final_milestone"] == "held_off"
    assert step["brought_back_for_review_before_committing_either_version"] is True
    # The models, the cap and the ledger.
    assert step["implementation_and_harness_model"] == {"model": "claude-fable-5-2", "effort": "max"}
    assert step["if_that_model_is_unavailable"] == "pause_and_tell_the_user_before_switching_models"
    assert step["experimental_actor"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["cumulative_token_limit"] == 15_000_000
    assert step["same_ledger_including_all_16A_charges"] is True and step["reported_balance_entering_16B"] == 3_770_333
    assert step["generative_model_calls_during_episodes"] is False
    # Item 1: the hand-off on the CPU first.
    assert step["handoff_checked_on_the_cpu"] == "first" and step["cpu_check_starts_from"] == "the_round_15_baseline"
    assert step["cpu_check_traces"] == [
        "what_the_skill_returns_when_it_ends_with_the_bottle_still_in_the_gripper",
        "what_the_next_planner_invocation_can_observe",
        "which_actions_it_can_actually_consider",
        "a_handoff_within_the_same_episode_apart_from_a_fresh_program_on_the_same_camera_frame",
        "whether_cancellation_retains_its_meaning_through_the_caller",
    ]
    assert step["generic_interface_or_recording_defects"] == "fixed_and_versioned_separately"
    assert step["newly_selected_carried_paths"] == "validated_by_curobo_from_the_measured_arm_pose_with_the_bottle_attached"
    assert step["collision_model"] == "fixed" and step["collision_model_calibration"] == "kept_separate_from_this_comparison"
    # Item 2: the actor diagnoses and revises; no new actor-facing words were given, so the sentence of round 16 stands.
    assert step["actor_instruction"] == ACTOR_INSTRUCTION_OF_ROUND_16 == shipped["closed_loop"]["reached_state_continuation"]["actor_instruction"]
    assert step["actor_instruction_source"] == "the_users_sentence_of_round_16_unchanged_no_new_actor_facing_words_were_given"
    assert step["actor_is_given"] == ["the_task", "the_documented_interfaces", "the_public_development_records_allowed_by_the_protocol"]
    assert step["kept_out_of_the_actor_workspace"] == ["our_diagnosis", "host_feasibility_checks", "validation_cases"]
    assert step["the_actors_decision"] == ["retain_the_grasp", "put_the_bottle_down_safely", "reconsider_an_earlier_candidate", "generate_new_ones", "stop"]
    assert step["candidate_reuse_and_search_expansion"] == "questions_for_us_to_evaluate"
    assert step["the_choice_and_the_rule_for_making_it"] == "left_to_the_actor"
    # Item 3: the evidence first, then the freeze and the comparison.
    assert step["evidence_registered"] == "before_validation" and step["revised_bundle"] == "frozen_for_the_checks"
    assert step["comparison"] == "with_the_round_15_baseline_on_fresh_matched_starts_under_the_same_limits"
    assert step["regressions"] == "included_for_both_existing_tasks"
    assert step["recorded_of_a_handoff"] == [
        "whether_a_held_state_handoff_actually_occurred",
        "what_the_planner_knew_at_that_point",
        "which_candidates_it_considered",
        "what_it_executed",
    ]
    assert step["candidates_tracked_by"] == ["object_binding", "physical_location"]
    assert step["a_regenerated_coordinate_is_distinguishable_from_a_reused_candidate"] is True
    assert step["reported_separately"] == ["benchmark_completion", "object_protection_throughout_execution", "the_agents_completion_declaration"]
    assert step["a_handoff_that_never_occurs"] == "marks_the_capability_untested_even_if_the_task_succeeds"
    assert step["user_notified_before"] == ["model_sessions", "gpu_runs"]
    assert step["final_report"] == ["what_changed_in_the_harness", "what_friday_changed_from_experience", "which_decisions_the_frozen_runs_actually_exercised"]
    # What the framework adds is engineering, versioned apart, and touches no interface of a program and no collision model.
    assert step["engineering_of_this_version"] == [
        "every_action_that_sends_control_steps_is_a_row_of_the_record",
        "a_registered_fault_of_an_interface_the_checking_planner_silent_once_a_carried_thing_was_carried_away",
    ]
    assert step["engineering_changes_the_collision_model_or_an_interface_of_a_program"] is False
    assert step["a_fault_of_an_interface_is_in_a_public_record_or_a_bundle"] is False
    assert step["per_episode_limits"] == shipped["closed_loop"]["reached_state_continuation"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # Round 16's terms stay as they were registered.
    assert shipped["closed_loop"]["reached_state_continuation"]["round"] == 16


def test_the_round_on_planning_after_a_hand_off_is_registered_before_collection():
    """The user's instruction of 2026-11-22 to Agent B after the review of round 16 (PROJECT.md D64; in full in docs/agents/agent-b.md B-0106)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["planning_after_handoff"]
    rounds = shipped["development_clock"]["rounds"]

    assert rounds[-18] == {
        "round": 18,
        "date": "2026-11-22",
        "hours": 8,
        "development_episodes": 26,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    # The clock's eighteenth round is the round the user's count calls 17; its baseline is 16B.
    assert (step["round"], step["known_as"], step["date"]) == (18, "17", "2026-11-22")
    assert step["source_package"] == "the_registered_package_of_round_16B" and step["baseline"] == "the_frozen_bundles_of_round_16B"
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"] and step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    assert step["previous_settings"] == "kept_unless_explicitly_changed" and step["previous_experiment_records"] == "kept_intact"
    # The decisions on round 16.
    assert step["rounds_16A_and_16B"] == "committed_as_separately_identifiable_milestones"
    assert step["the_two_successful_descents_of_16B"] == "count_as_completed_placements_with_objects_protected"
    assert step["their_limitation_kept_with_the_outcome"] == "the_final_segment_had_no_fresh_curobo_verification"
    # The models, the cap and the ledger.
    assert step["implementation_model"] == {"model": "claude-fable-5-2", "effort": "xhigh"}
    assert step["experimental_actor"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["cumulative_token_limit"] == 15_000_000
    assert step["same_shared_ledger"] is True and step["reported_balance_entering_the_round"] == 3_449_058
    assert step["generative_model_calls_during_episodes"] is False
    # The objective, and what is the actor's.
    assert step["objective"] == "one_planning_loop_that_handles_ordinary_execution_and_the_state_left_behind_when_a_skill_ends_early"
    assert step["question"] == "whether_friday_can_learn_from_that_evidence_and_make_a_useful_next_decision_through_its_existing_planner"
    assert step["while"] == "preserving_the_behaviors_that_already_work"
    assert step["actor_instruction"] == ACTOR_INSTRUCTION_OF_ROUND_16 == shipped["closed_loop"]["held_state_handoff"]["actor_instruction"]
    assert step["actor_instruction_source"] == "the_users_sentence_of_round_16_unchanged_no_new_actor_facing_words_were_given"
    assert step["actor_is_given"] == ["the_task", "the_documented_interfaces", "the_permitted_public_development_records"]
    assert step["kept_out_of_the_actor_workspace"] == ["our_diagnosis", "host_feasibility_checks", "validation_cases"]
    assert step["up_to_the_actor"] == ["a_skill", "its_conditions", "the_state_representation", "candidate_generation"]
    assert step["reusing_an_earlier_candidate_or_widening_the_search"] == "decisions_for_us_to_observe"
    assert step["bottle_specific_recovery_policy_in_the_harness"] is False
    # The check-only interface: approved under a condition, which holds; three results; equal for both bundles.
    assert step["check_only_interface"] == {
        "approved_if": "the_existing_api_cannot_validate_a_proposed_short_segment",
        "the_existing_api_can": False,
        "a_skill_submits": "a_path_from_the_measured_arm_pose_with_the_carried_object_attached",
        "the_motion_is_executed": False,
        "results": ["a_validated_path", "a_rejected_path", "an_unanswered_request"],
        "versioned_and_tested": "separately",
        "documented_for_the_actor": True,
        "exposed_equally_to_both_bundles": True,
    }
    assert step["motion_checking"] == "curobo" and step["collision_model"] == "fixed" and step["collision_model_calibration"] == "kept_separate"
    # The validation.
    assert step["registered_before_development"] == "a_case_that_exercises_the_planner_after_a_skill_returns_with_the_object_still_held"
    assert step["a_feasible_continuation"] == "established_privately_with_how_far_it_was_verified"
    assert step["feasibility_claims_kept_apart"] == ["reaching_a_pose_above_a_destination", "completing_a_placement"]
    assert step["revised_bundle"] == "frozen" and step["comparison"] == "with_round_16B_on_fresh_matched_starts_under_equal_limits"
    assert step["regressions"] == "ordinary_ones_for_both_existing_tasks"
    assert step["the_trace_shows"] == ["what_state_reached_the_planner", "which_candidates_it_considered", "which_paths_were_checked", "what_the_robot_actually_did"]
    assert step["a_skill_that_resolves_the_problem_locally"] == "gets_the_task_credit_it_earns_and_post_handoff_planning_is_marked_untested_in_that_run"
    assert step["reported_separately"] == ["benchmark_completion", "object_protection_throughout_execution", "the_correctness_of_the_agents_declaration"]
    assert step["also_recorded"] == "any_disturbance_the_agent_missed_in_its_own_account_including_during_a_put_back"
    assert step["user_notified_before"] == ["model_sessions", "gpu_runs"] and step["brought_back_for_review_before_committing"] is True
    # What the framework adds is engineering and touches no collision model.
    assert step["engineering_of_this_round"] == [
        "the_check_of_a_path_a_program_proposes",
        "a_registered_fault_of_an_interface_can_be_registered_to_silence_checks_as_well_as_plans",
    ]
    assert step["engineering_changes_the_collision_model"] is False and step["a_fault_of_an_interface_is_in_a_public_record_or_a_bundle"] is False
    assert step["per_episode_limits"] == shipped["closed_loop"]["held_state_handoff"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # Round 16B's terms stay as they were registered.
    assert shipped["closed_loop"]["held_state_handoff"]["round"] == 17 and shipped["closed_loop"]["held_state_handoff"]["known_as"] == "16B"


def test_the_round_on_the_planner_continuing_after_an_early_end_of_a_skill_is_registered_before_collection():
    """The user's instruction of 2026-11-23 to Agent B after the review of round 17 (PROJECT.md D65; in full in docs/agents/agent-b.md B-0110)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["planner_continuation"]
    rounds = shipped["development_clock"]["rounds"]

    assert rounds[-17] == {
        "round": 19,
        "date": "2026-11-23",
        "hours": 8,
        "development_episodes": 26,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    # The clock's nineteenth round is the round the user's count calls 18; its baseline is the frozen revision of round 17.
    assert (step["round"], step["known_as"], step["date"]) == (19, "18", "2026-11-23")
    assert step["source_package"] == "the_registered_package_of_round_17" and step["baseline"] == "the_frozen_revision_of_round_17"
    assert step["tasks"] == ["libero_goal_swap:0", "libero_goal_swap:2"] and step["plans"] == ["drawer-collection", "bottle-on-cabinet-collection"]
    assert step["previous_settings"] == "kept_unless_explicitly_changed" and step["previous_experiment_records"] == "kept_intact"
    # The decisions on round 17.
    assert step["round_17"] == "committed_with_its_result_preserved_as_registered"
    assert step["the_host_evaluator"] == "fixed_in_a_separate_version_with_historical_scores_and_round_17s_documented_interpretation_preserved"
    assert step["deferred"] == [
        "the_cross_surface_scene_intervention_for_the_cabinet_top_task",
        "richer_diagnostics_identifying_what_a_rejected_path_collided_with",
    ]
    # The models, the cap and the ledger.
    assert step["implementation_model"] == {"model": "claude-fable-5-2", "effort": "xhigh"}
    assert step["experimental_actor"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["other_offline_experimental_roles"] == {"model": "claude-opus-5-5", "effort": "xhigh"}
    assert step["cumulative_token_limit"] == 15_000_000 == shipped["closed_loop"]["planning_after_handoff"]["cumulative_token_limit"]
    assert step["same_shared_ledger"] is True and step["balance_entering_the_round"] == 2_743_538
    assert step["generative_model_calls_during_episodes"] is False
    # The objective, and what plans the motion.
    assert step["objective"] == "the_existing_task_planner_takes_over_when_a_skill_ends_early"
    assert step["it_should"] == [
        "preserve_progress_supported_by_the_current_evidence",
        "use_its_ordinary_candidate_generation_filtering_and_task_search_loop_to_decide_what_to_do_next",
    ]
    assert step["trajectory_planning_and_path_validation"] == "curobo"
    # The one capability requirement of the round, in the user's words, word for word.
    assert step["actor_instruction"] == (
        "When a skill returns control before the task is complete, the existing task planner should be able to continue from the state "
        "supported by the latest observations and execution record, preserving progress already made. Diagnose the records and revise "
        "the shared skill model so the planner can select and execute a useful next action when one is feasible, while protecting "
        "objects. State what you expect to change before running the revision."
    )
    assert step["actor_instruction"] != shipped["closed_loop"]["planning_after_handoff"]["actor_instruction"]
    assert step["actor_is_given"] == ["its_permitted_public_records", "existing_interfaces", "ordinary_task_constraints"]
    assert step["kept_out_of_all_actor_readable_materials"] == [
        "the_contrast_between_the_two_registered_handoff_conditions",
        "our_strategy_hypotheses",
        "the_hosts_feasibility_probes",
    ]
    # What is registered on the host side before development, and how it is read.
    assert step["registered_before_development"] == "two_genuine_handoff_conditions_in_which_a_skill_ends_with_the_object_still_held"
    assert len(step["the_two_conditions"]) == 2 and step["acceptance_rule"] == "the_same_in_both_conditions"
    assert step["either_condition_can_pass_with"] == "any_feasible_strategy" and step["how_friday_reached_its_decision"] == "determined_from_the_traces"
    assert step["one_strategy_that_works_in_both"] == "reported_as_that_finding"
    assert step["adaptive_strategy_selection"] == "claimed_only_if_the_traces_demonstrate_it"
    # The validation.
    assert step["revised_bundle"] == "frozen" and step["comparison"] == "with_frozen_round_17_on_fresh_matched_starts_under_equal_limits"
    assert step["scored_separately"] == ["within_skill_recovery", "post_handoff_replanning"]
    assert step["for_a_genuine_handoff_the_record_shows"] == [
        "what_state_reached_the_task_planner",
        "which_candidates_it_considered",
        "what_it_selected",
        "what_curobo_checked",
        "what_the_robot_executed",
    ]
    assert step["milestones_reported_separately"] == [
        "a_useful_post_handoff_action",
        "stable_release_with_objects_protected",
        "completion_of_the_original_task_with_a_correct_declaration",
    ]
    assert step["a_checked_path_establishes"] == "motion_feasibility" and step["stable_placement_requires"] == "observed_execution_and_release"
    assert len(step["retained"]) == 3 and step["a_successful_handoff_claim_is_limited_to"] == "the_tested_object_in_gripper_intermediate_state"
    assert step["user_notified_before"] == ["model_sessions", "gpu_runs"]
    assert step["engineering_changes_the_collision_model"] is False and step["a_change_or_a_fault_is_in_a_public_record_or_a_bundle"] is False
    assert step["per_episode_limits"] == shipped["closed_loop"]["planning_after_handoff"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # Round 17's terms stay as they were registered.
    assert shipped["closed_loop"]["planning_after_handoff"]["round"] == 18 and shipped["closed_loop"]["planning_after_handoff"]["known_as"] == "17"


def test_the_comparison_of_earlier_placements_first_is_registered_before_collection():
    """The user's instruction of 2026-11-24 to Agent B after the review of round 18 (PROJECT.md D66; in full in docs/agents/agent-b.md B-0113)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["earlier_placements_first"]
    rounds = shipped["development_clock"]["rounds"]

    assert rounds[-16] == {
        "round": 20,
        "date": "2026-11-24",
        "hours": 8,
        "development_episodes": 26,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    # The clock's twentieth round is not a round of the user's count: a comparison before round 19 is chosen, of one task.
    assert (step["round"], step["known_as"], step["date"]) == (20, "the comparison before round 19", "2026-11-24")
    assert step["tasks"] == ["libero_goal_swap:0"] and step["plans"] == ["drawer-collection"]
    assert step["what_it_is"] == "a_four_case_comparison_before_the_round_19_objective_is_chosen"
    assert step["question"] == "whether_checking_earlier_placements_first_saves_meaningful_time_while_preserving_task_quality"
    # No actor session; the models, the cap and the ledger as they were.
    assert step["a_new_actor_session"] == "not_opened" and step["model_sessions"] == 0
    assert step["implementation_model"] == {"model": "claude-fable-5-2", "effort": "xhigh"}
    assert step["experimental_actor"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["cumulative_token_limit"] == 15_000_000 == shipped["closed_loop"]["planner_continuation"]["cumulative_token_limit"]
    assert step["same_shared_ledger"] is True and step["balance_entering_the_round"] == 2_181_703
    assert step["generative_model_calls_during_episodes"] is False
    # Round 18 and what stays deferred.
    assert step["round_18"] == "committed_in_two_scoped_commits_with_the_historical_results_preserved"
    assert len(step["deferred_and_unscheduled"]) == 2 and len(step["objectives_deferred_for_now"]) == 3
    # The two policies and who wrote the second.
    assert step["policies"] == {
        "direct_regeneration": "frozen_round_18_as_shipped",
        "earlier_candidates_first": "the_eligible_earlier_placements_checked_in_their_original_order_under_one_predefined_shortlist_rule_then_round_18_regeneration_if_needed",
    }
    assert step["earlier_candidates_first_is_written_by"] == "the_operator_as_an_engineering_variant_of_frozen_round_18_not_an_actor_revision"
    # The four cases, the rule and what neither policy is given.
    assert len(step["cases"]) == 4 and step["registered_before_timing"] == "the_early_hit_selection_rule"
    assert step["original_ranking"] == "for_the_held_bottle_in_the_actual_pre_pickup_state"
    assert step["original_destination"] == "skipped_if_public_evidence_already_establishes_that_it_failed"
    assert step["the_host_may"] == "verify_that_the_case_qualifies"
    assert step["neither_policy_receives"] == ["the_feasibility_labels", "the_rank_of_the_first_usable_placement"]
    assert step["both_policies_start_from"] == "the_same_held_state_snapshot_with_identical_observations_arm_pose_starting_caches_planner_settings_and_limits"
    assert step["candidates_from_hypothetical_later_search_states"] == "kept_separate"
    # What is timed and what is charged.
    assert step["wall_clock_times_from_handoff"] == [
        "time_to_select_the_next_task_action",
        "time_until_curobo_validates_both_the_carried_approach_and_the_descent_to_the_selected_placement",
    ]
    assert step["charged"] == ["screening", "failed_checks", "retries", "fallback"]
    assert step["also_recorded"] == ["the_rank_actually_reached", "ik_call_counts", "curobo_call_counts"]
    assert step["run_order"] == "alternated" and step["timings"] == "repeated_to_show_variability"
    # The execution and how it is reported.
    assert step["then"] == "each_policys_choice_is_executed_through_the_original_task"
    assert step["compared_in_execution"] == ["stable_release", "object_protection_throughout", "goal_completion", "correct_declaration", "remaining_control_steps"]
    assert step["the_four_paired_comparisons"] == "reported_separately"
    assert step["their_average"] == "cannot_tell_how_often_the_benefit_would_occur_in_practice"
    assert step["after_the_measurements"] == "a_recommendation_whether_candidate_reuse_deserves_round_19"
    assert step["user_notified_before"] == ["solver_services", "gpu_runs"]
    # The engineering of the comparison: a clock of the host, nothing a program or a record of the public side holds.
    assert step["engineering_of_this_comparison"] == ["a_host_only_wall_clock_of_every_public_row_written_beside_the_record"]
    assert step["wall_clock_times_are_in_a_public_record_or_a_bundle"] is False
    assert step["engineering_changes_the_collision_model"] is False and step["a_change_or_a_fault_is_in_a_public_record_or_a_bundle"] is False
    assert step["per_episode_limits"] == shipped["closed_loop"]["planner_continuation"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # Round 18's terms stay as they were registered.
    assert shipped["closed_loop"]["planner_continuation"]["round"] == 19 and shipped["closed_loop"]["planner_continuation"]["known_as"] == "18"


def test_the_frozen_transfer_pilot_of_round_19_is_registered_before_collection():
    """The user's instructions of 2026-11-24 and 2026-11-25 to Agent B (PROJECT.md D67, D68)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["frozen_transfer_pilot"]
    rounds = shipped["development_clock"]["rounds"]

    assert rounds[-15] == {
        "round": 21,
        "date": "2026-11-25",
        "hours": 8,
        "development_episodes": 1,  # the look-only reset both sessions are given; nothing handed over runs before it is frozen
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    assert (step["round"], step["known_as"], step["date"]) == (21, "19", "2026-11-25")
    assert step["tasks"] == ["libero_goal_swap:8"] and step["plans"] == ["bowl-on-plate-collection"] and step["instruction"] == "Put the bowl on the plate"
    # What the check of the interfaces found, in the user's words, and what was approved after it.
    assert step["strict_frozen_transfer"] == "the_existing_interfaces_could_not_express_the_new_goal_no_episodes_were_run"
    assert step["approved"] == "one_offline_preparation_session_per_method_followed_by_frozen_execution"
    # The starts.
    assert step["starts"] == {
        "count": 5,
        "kind": "distinct_native_starts",
        "selected_by": "a_documented_rule_fixed_in_advance",
        "same_for_both_methods": True,
        "objects": "kept_where_the_benchmark_places_them",
    }
    assert step["if_the_bottle_never_needs_to_move"] == "report_that_these_starts_did_not_test_bottle_skill_transfer"
    assert step["full_task_credit"] == "any_solution_that_satisfies_the_goal_and_protects_the_objects"
    # The preparation: the same for both, static checks only, frozen before a first run.
    preparation = step["preparation"]
    assert preparation["observation"] == "the_same_reset_only_public_observation_from_one_native_start_outside_the_five"
    assert preparation["the_observation_contains_no"] == ["actions", "outcome_labels", "obstacle_annotations"]
    assert preparation["the_same_for_both_methods"] == ["task_and_protection_instructions", "public_observation_access", "preparation_allowance", "execution_limits"]
    assert preparation["static_checks"] == "allowed" and preparation["each_submission_is_frozen"] == "before_its_first_target_task_rollout"
    assert preparation["target_task_rehearsal"] == "none"
    assert 2 * preparation["allowance_tokens_per_method"] <= step["balance_entering_the_round"]
    assert step["friday"] == {
        "may_write": ["the_task_specific_program", "declarations", "monitor"],
        "kept_frozen": ["the_round_18_shared_skill_package", "the_generic_task_planner"],
    }
    assert step["aspire"] == {"may": "generate_its_program_from_the_pinned_public_release", "release": "fa00f0e"}
    assert step["recorded"] == "what_each_session_receives_including_relevant_prior_examples"
    # The models, the cap and the ledger.
    assert step["preparation_sessions"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["implementation_model"] == {"model": "claude-fable-5-2", "effort": "xhigh"}
    assert step["cumulative_token_limit"] == 15_000_000 and step["same_shared_ledger"] is True
    assert step["generative_model_calls_during_episodes"] is False
    # The evaluation.
    assert step["before_either_session"].startswith("the_shared_host_evaluator_is_verified_to_distinguish_intentional_bowl_to_plate_placement")
    assert step["host_evaluation_of_object_effects"] == {"version": 3, "changed_for_the_pilot": False, "things_left_out_of_it": "none"}
    assert step["primary_outcome"] == "goal_satisfied_at_episode_end_with_objects_protected_throughout_execution"
    assert step["an_intentional_relocation_followed_by_stable_placement"] == "allowed"
    assert step["an_earlier_violation"] == "still_counts_if_the_final_scene_looks_correct"
    assert step["reported"] == ["all_five_paired_outcomes_individually", "native_benchmark_success", "object_effects", "completion_declarations_where_supported"]
    assert step["traced_for_friday"] == ["which_actions_came_from_a_frozen_skill", "whether_the_new_task_program_or_the_existing_task_planner_selected_that_skill"]
    assert step["also_recorded"] == ["researcher_decisions", "preparation_time", "model_costs", "execution_costs"]
    assert step["any_metric_suggested_by_the_results"] == "labelled_exploratory"
    assert step["kept_private"] == ["the_hosts_scene_annotations", "the_starts", "the_evaluation"]
    assert step["user_notified_before"] == ["model_sessions", "service_starts", "gpu_runs"]
    assert step["per_episode_limits"] == shipped["closed_loop"]["planner_continuation"]["per_episode_limits"]
    assert step["limits_equal_for_compared_bundles"] is True and step["session_started_by_a_bundle"] is False
    # The comparison before it stays as it was registered.
    assert shipped["closed_loop"]["earlier_placements_first"]["round"] == 20


def test_the_comparison_on_three_conditions_after_round_19_is_registered_before_collection():
    """The user's instruction of 2026-11-25 to Agent B after the review of round 19 (PROJECT.md D69; docs/agents/agent-b.md B-0119)."""
    shipped = _shipped()
    step = shipped["closed_loop"]["bowl_on_plate_conditions"]
    rounds = shipped["development_clock"]["rounds"]

    assert rounds[-14] == {
        "round": 22,
        "date": "2026-11-25",
        "hours": 8,
        "development_episodes": 3,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    assert (step["round"], step["known_as"], step["date"]) == (22, "the three-condition comparison after round 19", "2026-11-25")
    assert step["tasks"] == ["libero_goal_swap:8"] and step["instruction"] == "Put the bowl on the plate"
    # Round 19 is closed; its strict finding stays apart from this comparison.
    assert step["round_19"] == "closed_and_committed_in_two_milestones_with_the_registered_results_preserved"
    assert step["retained_separately"] == "round_19s_strict_frozen_interface_finding"
    # The audit of published scenes comes before any model session.
    assert step["scene_audit"]["before"] == "opening_model_sessions" and step["scene_audit"]["checked"] == ["SafeLIBERO", "LIBERO-Recover"]
    assert step["scene_audit"]["a_constructed_condition"] == "labelled_with_the_researcher_effort_recorded"
    # Three conditions of one instruction, established apart from the submissions, their labels with the host.
    assert list(step["conditions"]) == ["clear", "bypass_available", "clearance_required"]
    assert step["conditions_established"] == "independently_of_either_submission"
    assert step["a_failed_trajectory_search_alone"] == "cannot_establish_that_clearance_is_required"
    assert {"condition_labels", "feasibility_evidence", "expected_strategies"} <= set(step["kept_host_side"])
    # One matched preparation per method, one frozen submission for all three conditions, no model call in an episode.
    assert step["preparation"]["allowance_tokens_per_method"] == 1_000_000
    assert step["preparation"]["left_to_the_actor"] == ["grasp_choice", "routing", "relocation", "skill_selection"]
    assert step["frozen"] == "one_submission_per_method_across_all_three_conditions"
    assert step["execution"]["generative_model_calls_during_episodes"] is False
    assert step["reuse_of_a_frozen_skill"] == "counted_only_when_the_trace_shows_it_executed"
    # The revised quality rule: evaluation version 4, registered before collection.
    rule = step["quality_rule"]
    assert rule["registered"] == "before_collection" and rule["evaluation_version"] == 4
    assert rule["primary_outcome"] == "the_bowl_ends_on_the_plate_released_and_stable_with_objects_protected_throughout"
    assert rule["a_later_grasp"] == "cannot_erase_a_knock_that_occurred_before_the_grasp" and rule["the_same_evaluator_for_both_methods"] is True
    assert "the_original_all_object_result_alongside_the_new_primary_outcome" in step["reported"]
    # The models, and the ceiling raised on the same ledger.
    assert step["implementation_model"] == {"model": "claude-fable-5-2", "effort": "xhigh"}
    assert step["experimental_actor"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert step["cumulative_token_limit"] == shipped["budget"]["amendments"][-8]["to_tokens"] == 17_000_000  # the allowance of that round
    assert step["raised_from"] == 15_000_000 and step["same_shared_ledger"] is True and step["balance_entering_the_round"] == 2_866_536
    assert step["user_notified_before"] == ["model_sessions", "service_starts", "gpu_runs"]


def test_one_learning_cycle_of_three_roles_and_the_paired_test_of_the_library_are_registered_before_collection():
    """The user's instructions of 2026-11-25 to Agent B (PROJECT.md D70 and D71; docs/agents/agent-b.md B-0122 and B-0124)."""
    shipped = _shipped()
    cycle, test = shipped["closed_loop"]["learning_cycle"], shipped["closed_loop"]["library_downstream_test"]
    rounds = shipped["development_clock"]["rounds"]

    assert [(entry["round"], entry["hours"], entry["development_episodes"]) for entry in rounds if entry["round"] in (23, 24)] == [(23, 8, 40), (24, 8, 1)]
    assert (cycle["round"], test["round"]) == (23, 24) and cycle["instruction"] == "Put the bowl on the plate" and cycle["tasks"] == ["libero_goal_swap:8"]
    assert cycle["starts_from"] == {"task_part": "the_frozen_submission_of_session_0028", "library": "the_shared_package_of_round_18_released_as_L0"}
    assert cycle["actor_harness_version"] == test["preparation"]["actor_harness_version"] == 2
    # Up to two passes from the Proposer to the Actor, the second only on a specific question (the user's decision 1).
    assert cycle["passes"]["proposer_to_actor_at_most"] == 2 and cycle["limits"]["development_trials"] == 4
    assert cycle["passes"]["the_second_starts_only_if"] == "the_first_leaves_a_specific_question_whose_answer_could_change_the_skill_model"
    from friday_agent import learning_cycle

    # The terms of round 23 are as they were registered under framework 0.30.0. Framework 0.31.0 adds one trigger of a
    # second pass (a question the Actor leaves) for cycles registered after it; a registered round is not rewritten.
    assert tuple(cycle["passes"]["triggers_of_the_second"]) == ("contradicted_prediction", "task_not_completed", "untested_assumption")
    assert set(cycle["passes"]["triggers_of_the_second"]) < set(learning_cycle.SECOND_PASS_TRIGGERS)
    # The Curator's self-verification loop: three routes, the result back to the Curator that asked, no Actor session for a trial.
    loop = cycle["curator_verification"]
    assert tuple(loop["routes"]) == tuple(learning_cycle.ROUTING_RULE) and tuple(loop["verdicts"]) == learning_cycle.VERDICTS
    assert loop["results_returned_to"] == "the_curator_that_asked" and loop["a_verification_trial"] == "ends_at_the_curator_without_an_actor_session"
    assert loop["level_of_abstraction"] == "left_to_the_curator" and loop["an_unresolved_question"] == "recorded_and_the_claim_limited_accordingly"
    # The budget: the ceiling of 20,000,000 on the same ledger, the estimates, and the reserve for both downstream preparations.
    assert cycle["cumulative_token_limit"] == shipped["budget"]["amendments"][-7]["to_tokens"] == 20_000_000 and cycle["raised_from"] == 17_000_000
    assert cycle["balance_entering_the_round"] == 20_000_000 - 15_358_910 == 4_641_090 and cycle["same_shared_ledger"] is True
    estimates, later = cycle["estimates_tokens"], cycle["left_for_later_tokens"]
    assert later["pass_proposer"] == 2 * estimates["actor"] + estimates["curator"] + estimates["curator_return"]
    assert later["pass_actor"] == estimates["actor"] + estimates["curator"] + estimates["curator_return"] and later["adaptation"] == later["request"] == estimates["curator_return"]
    assert cycle["reserve_for_the_downstream_test_tokens"] == 1_600_000
    # Two passes, the Curator, an adaptation and one return fit what is left above the reserve, at the estimates.
    heavy = 2 * (estimates["proposer"] + estimates["actor"]) + estimates["curator"] + estimates["actor"] + estimates["curator_return"]
    assert heavy <= cycle["balance_entering_the_round"] - cycle["reserve_for_the_downstream_test_tokens"]
    assert cycle["experimental_roles"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert cycle["publication"]["by"] == "the_host" and cycle["publication"]["judgement_returned_to_a_role"] is False and cycle["publication"]["earlier_versions"] == "preserved"
    assert "the_follow_up_goal" in cycle["kept_host_side"] and cycle["generative_model_calls_during_episodes"] is False
    # The paired test: sealed until the cycle has ended, run only when the library changed, the same for both arms but the library.
    assert test["follow_up_goal"] == "registered_host_side_before_the_learning_cycle_and_sealed_from_the_three_roles_until_it_has_ended"
    assert test["runs_only_if"] == "the_released_library_changed" and test["preparation"]["differs"] == "the_library_snapshot_with_its_own_documentation"
    assert "learning_task_records" in test["preparation"]["kept_out_of_both"] and test["preparation"]["first_submission"] == "frozen_before_any_run"
    assert test["evaluation"]["traced"] == ["available", "registered", "selected", "executed", "verified"]
    assert cycle["quality_rule"] == test["quality_rule"] and cycle["quality_rule"]["primary_outcome"] == "the_goal_is_completed_with_objects_protected_throughout_the_episode"
    # Nothing in the repository names the follow-up goal: every task of the scene family has a plan, and the terms name none.
    assert "tasks" not in test and "instruction" not in test and "stove" not in json.dumps(test)


def test_the_study_of_three_learning_tasks_and_its_sealed_comparison_are_registered_before_collection():
    """The user's decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73 to D79; each in full in docs/agents/agent-a.md,
    A-0104, A-0110, A-0112, A-0114, A-0116, A-0117 and A-0118)."""
    from friday_agent import handling, learning_cycle, quality_principles, study as rules
    from friday_agent.libero_episode import plans
    from friday_agent.transfer_round import actor_harness

    shipped = _shipped()
    study = shipped["closed_loop"]["learning_study"]
    rounds = {entry["round"]: entry for entry in shipped["development_clock"]["rounds"]}
    # Five rounds of the development clock: three learning tasks, the sealed comparison, one conditional ablation. The pilot of
    # 2026-11-29 (PROJECT.md D83) is the round after them and no part of the study.
    # The independent trial of 2026-11-30 (PROJECT.md D88) is the round after the pilot and no part of the study either.
    # The cycle of the third version of the harness (2026-12-01, PROJECT.md D89) is the round after that trial.
    # The continuation from the hand-over of the Curator's session 0068 (2026-12-02, PROJECT.md D93) is the round after that cycle.
    assert study["rounds"] == [25, 26, 27, 28, 29] == sorted(rounds)[-11:-6] and sorted(rounds)[-6:] == [30, 31, 32, 33, 34, 35]
    # The comparison of first programs on a task that was never prepared (2026-12-03, PROJECT.md D96) is the round after the continuation.
    assert (rounds[34]['date'], rounds[34]['hours'], rounds[34]['development_episodes'], rounds[34]['starts_at']) == ('2026-12-03', 72, 4, 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint')
    assert (rounds[33]["date"], rounds[33]["hours"], rounds[33]["development_episodes"]) == ("2026-12-02", 48, 24) and {key: rounds[33][key] for key in rounds[32] if key not in ("round", "date", "hours", "development_episodes", "starts_at")} == {key: rounds[32][key] for key in rounds[32] if key not in ("round", "date", "hours", "development_episodes", "starts_at")}
    assert rounds[33]["starts_at"] == "earlier_of_first_session_or_development_reset_after_readiness_checkpoint"
    assert (rounds[32]["date"], rounds[32]["hours"], rounds[32]["development_episodes"]) == ("2026-12-01", 48, 60) and {key: rounds[32][key] for key in rounds[31] if key not in ("round", "date", "hours", "development_episodes")} == {key: rounds[31][key] for key in rounds[31] if key not in ("round", "date", "hours", "development_episodes")}
    assert rounds[31] == {
        "round": 31,
        "date": "2026-11-30",
        "hours": 24,
        "development_episodes": 16,
        "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
        "preparation_counts": False,
        "waiting_counts_once_started": True,
        "previous_clock_preserved": True,
        "charges_and_history_retained": True,
    }
    assert [(rounds[number]["hours"], rounds[number]["development_episodes"]) for number in study["rounds"]] == [(12, 40), (16, 48), (16, 48), (16, 2), (8, 2)]
    assert all(rounds[number]["previous_clock_preserved"] and rounds[number]["charges_and_history_retained"] for number in study["rounds"])
    # The round before it is not rewritten: the paired test after round 23 was not run, as its own terms say for a retained library.
    assert study["the_round_before_it"]["round"] == shipped["closed_loop"]["library_downstream_test"]["round"] == 24 and study["the_round_before_it"]["status"] == "not_run"
    assert shipped["closed_loop"]["library_downstream_test"]["if_the_library_is_retained"] == "the_curators_reasoning_is_recorded_and_the_two_preparations_are_skipped"
    # The three learning tasks in turn, each starting with the most recently released library (D73).
    first, second, third = study["learning_tasks"]
    assert [task["round"] for task in (first, second, third)] == [25, 26, 27] and [task["name"] for task in (first, second, third)] == ["T1", "T1.5", "T2"]
    assert (first["task"], first["plan"], first["instruction"]) == ("libero_goal_swap:8", "bowl-on-plate-collection", "Put the bowl on the plate")
    assert first["starts_from"] == {"task_part": "the_frozen_submission_of_session_0031", "library": "L0"}
    assert second["constructed"] is True and second["instruction"] == "Put the cream cheese box on the plate" and second["starts"] == "the_same_as_the_first_learning_task"
    assert (third["task"], third["plan"]) == ("libero_goal_swap:3", "bowl-in-top-drawer-saved-collection") and plans()[third["plan"]].task_id == 3
    # every learning task starts from saved starts, so that a development trial can be set up for it
    assert plans()[third["plan"]].init_mode == plans()[first["plan"]].init_mode == "saved"
    assert third["instruction"] == "Open the top layer of the drawer and put the bowl inside" and third["the_drawer_at_the_end"] == "open_or_closed"
    assert third["requirement"] == "By the end of the episode, the bowl must be released, upright, and stably supported inside the top drawer. Protect objects throughout the episode."
    assert all(task["starts_from"] == {"task_part": "none_the_actor_prepares_one", "library": "the_most_recently_released"} for task in (second, third))
    assert study["boundaries"]["each_learning_task_starts_with"] == "the_most_recently_released_library"
    assert "the_decision_including_a_version_retained_unchanged" in study["boundaries"]["saved_at_each"]
    # One frozen version of the public quality principles for the three roles, and a short preference by task (D77, D78).
    assert study["quality_principles"] == {
        "version": quality_principles.record()["version"], "sha256": quality_principles.record()["sha256"], "read_by": ["proposer", "actor", "curator"],
        "frozen": "before_learning", "a_task_adds": ["its_goal", "a_short_preference_only_where_acceptance_depends_on_it"],
    }
    assert [task["preference"] for task in (first, second, third)] == ["The bowl should end upright.", "The box should end lying flat.", "The bowl should end upright."]
    assert first["the_preference"] == "makes_an_existing_requirement_of_the_evaluator_explicit_to_the_roles_of_this_task_for_the_first_time"
    # The same materials for every new-task preparation and every arm; the historical examples and the operator's own findings are withheld (D73 to D75).
    materials = study["preparation_materials"]
    assert study["actor_harness_version"] == 4 and actor_harness(4)["version"] == 4
    assert materials["withheld_from_every_one"] == ["the_two_complete_historical_task_examples", "their_session_notes"]
    assert {"the_reason_for_the_order_of_the_tasks", "which_skill_to_register_or_use", "operator_findings_about_a_task"} <= set(materials["kept_out_of_role_facing_material"])
    # Two registered readings of the same trajectories, version 8 the primary one (D78, D79).
    scoring = study["scoring"]
    assert scoring["registered"] == "before_learning" and scoring["evaluation_version"] == 8 and scoring["primary_reading"] == "evaluation_version_8"
    assert scoring["sensitivity_reading"] == handling.SENSITIVITY_READING
    assert scoring["both_readings_use"] == ["the_same_trajectories", "the_same_release_reference", "the_same_observation_window"]
    assert scoring["every_other_requirement"] == "identical_in_both_readings" and scoring["additional_episodes_for_the_sensitivity_reading"] == 0
    assert scoring["outcomes"] == ["final_placement", "handling_quality", "primary"] and scoring["earlier_evaluations"] == "preserved_as_recorded"
    assert scoring["reported"] == ["paired_counts_by_task_and_arm", "how_many_verdicts_differ_by_the_tip_rule_alone", "the_measured_angle_of_each_such_case_in_the_host_report"]
    assert scoring["reference_values_the_measurement_procedure_and_measurements"] == "host_only" and scoring["the_same_evaluator_and_reference_for_every_task_version_and_arm"] is True
    assert not any(character.isdigit() for name in ("the_release_reference", "the_observation_window", "the_sensitivity_reading_differs_in") for character in scoring[name])   # no reference value
    # The cycles: up to two passes, the limits of the earlier cycle, and conditional steps one at a time (D74).
    assert study["passes"]["proposer_to_actor_at_most"] == 2 and study["limits"] == shipped["closed_loop"]["learning_cycle"]["limits"]
    assert set(study["roles"]) == {"proposer", "actor", "curator", "host"} and study["publication"]["rule"] == "friday_agent.library.decide"
    assert len(learning_cycle.SECOND_PASS_TRIGGERS) >= 3 and study["publication"]["judgement_returned_to_a_role"] is False
    # The sealed comparison: the branch locked by the host, two preparations for every included arm, every preparation kept (D73, D76, D77).
    comparison = study["sealed_comparison"]
    assert comparison["round"] == 28 and comparison["arms"] == ["no_library", "the_first_library", "the_final_library"] and comparison["arms"][0] == rules.NO_LIBRARY
    assert comparison["preparations_per_arm"] == rules.PREPARATIONS_PER_ARM == 2 and tuple(comparison["branches"]) == rules.BRANCHES
    assert comparison["a_submission_still_refused_after_the_permitted_correction"] == rules.NO_RUNNABLE_SUBMISSION
    assert comparison["of_no_runnable_submission"][0] == "its_assigned_starts_stay_in_the_denominator_of_the_primary_outcome_with_no_success"
    assert comparison["goal"] == "registered_on_the_host_and_sealed_from_the_learning_roles" and not {"task", "plan", "instruction", "tasks"} & set(comparison)
    assert comparison["traced"] == ["available", "registered", "selected", "executed", "verified"]
    # One conditional ablation, charged to the reserve and kept apart (D73, D74, D76).
    ablation = study["conditional_ablation"]
    assert ablation["round"] == 29 and ablation["at_most_targets"] == 1 and ablation["charged_to"] == "the_diagnostic_reserve" and ablation["if_none_qualifies"] == "skipped"
    assert ablation["ranking"][:2] == ["direct_paired_evidence", "support_across_distinct_development_starts"]
    # The budget: the authorization and the working plan of the same ledger, and what is kept for the sealed comparison (D74).
    budget = study["budget"]
    # The study was registered under the ceiling of 2026-11-27; the campaign's ceiling was raised on 2026-11-29 (PROJECT.md D82) and
    # on 2026-11-30 (PROJECT.md D88), on 2026-12-02 (PROJECT.md D93) and on 2026-12-03 (PROJECT.md D96).
    assert budget["cumulative_token_limit"] == 32_000_000 and shipped["budget"]["shared_tokens"] == 41_350_000 and budget["same_shared_ledger"] is True
    assert budget["formal_tokens"] == 30_000_000 and shipped["budget"]["working_plan"]["formal_tokens"] == 39_350_000 and budget["diagnostic_reserve_tokens"] == shipped["budget"]["working_plan"]["diagnostic_reserve_tokens"]
    assert budget["balance_entering_the_study"] == 32_000_000 - 16_169_627 and budget["formal_balance_entering_the_study"] == 30_000_000 - 16_169_627
    assert budget["kept_for_the_sealed_comparison_tokens"] == 3 * comparison["preparations_per_arm"] * budget["allowance_tokens_per_sealed_preparation"] == 6_000_000
    estimates = study["estimates_tokens"]
    planned = 3 * (estimates["proposer"] + estimates["actor"] + estimates["curator"]) + 2 * estimates["actor_new_task"] + 3 * estimates["curator_return"] + estimates["proposer"] + estimates["proposer"] + estimates["actor"]
    assert planned == 7_650_000 and planned <= budget["formal_balance_entering_the_study"] - budget["kept_for_the_sealed_comparison_tokens"]
    # The models, the route, the notices.
    assert study["implementation_model"] == {"model": "claude-fable-5-2", "effort": "xhigh"}
    assert study["experimental_roles"] == {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"}
    assert study["user_notified_before"] == ["model_sessions", "service_starts", "gpu_runs"] and study["generative_model_calls_during_episodes"] is False
    assert study["if_subscription_limits_are_reached"] == "progress_is_saved_and_nothing_switches_to_api_billing_paid_usage_or_another_model"
    assert "simulator_time_and_researcher_time_apart" in study["recorded"]


def test_every_task_of_the_scene_family_has_a_plan_so_that_the_code_singles_out_no_follow_up_goal():
    import hashlib

    from friday_agent.libero_episode import FAMILY_PLANS, plans

    listed = plans()
    assert {plan.task_id for plan in listed.values() if plan.suite == "libero_goal_swap"} == set(range(10))
    for name, task_id, task_name in FAMILY_PLANS:
        plan = listed[name]
        assert (plan.suite, plan.task_id, plan.task_name, plan.init_mode, plan.purpose) == ("libero_goal_swap", task_id, task_name, "saved", "development_collection")
        assert plan.program.name == "look_only.py" and hashlib.sha256(plan.program.read_bytes()).hexdigest() == plan.program_sha256
