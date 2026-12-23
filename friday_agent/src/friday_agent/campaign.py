"""Campaign configuration.

The configuration of a campaign is a YAML file under ``friday_agent/configs``.
It has two parts.

**The decided part** records which model builds Friday and which model the
offline experimental roles run on, how those sessions reach the model, the
shared token budget, the rehearsal and the clocks. :data:`APPROVED_W0` holds
the values the user approved for W0 (the budget decision of 2026-11-11, the
six decisions of 2026-11-12, the second rehearsal of 2026-11-13, the
instruction of 2026-11-13 that amends the development clock and leaves the
monitoring parameters to the monitor declarations, the instructions of
2026-11-14 that raise the shared allowance and authorize further development
rounds, each with its own window, and the instruction of 2026-11-15 that
raises the allowance to 5,000,000, authorizes a fifth round and lets generic
resource limits be adjusted when the change is registered before collection
and holds for the earlier and the revised model alike, and the follow-up
instruction of 2026-11-15 that raises the allowance to 6,000,000 and
registers what follows round 5: six frozen episodes and one attribution
comparison without a model session, then a sixth round for one focused actor
session, and the instruction of the evening of 2026-11-15 that raises the
allowance to 10,000,000, asks for a report to the user at about 9,000,000
of cumulative use, adds a lightweight offline role that reviews a skill
model and curates what can be used again, and registers what follows round
6: a probe of the frozen bundle on situations in which the scene changes,
and a seventh round on the terms of the sixth for the learning step that
follows it).
:func:`validate_campaign` accepts these sections
only when every entry has exactly the approved value and type and nothing is
missing or added. Changing a decision therefore means changing
:data:`APPROVED_W0` here, with its source, and the file together; an edit of
the file alone is refused.

**The batch** is what has to be known before a batch is started (plan, section
9.3). Each field is either open (``null``) or has a value of the declared form;
fields that have to agree with each other are compared once both are filled.
:func:`require_batch_ready` refuses while a field is open.

What this module does not do: it checks a file. It starts no session and no
run, and it does not enforce a decision on a running session; that is the work
of the role launcher and the usage ledger.
"""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml

EFFORTS = ("low", "medium", "high", "xhigh", "max")

# The approved W0 configuration. Sources: "decision N" is the N-th decision of the user's
# message of 2026-11-12 ("Please start"); "budget decision" is the user's decision of
# 2026-11-11 as recorded in plan v0.8.1. Confirmed by the user on 2026-11-13: "the model,
# effort, budget, and rehearsal approval remain as previously decided". "Second rehearsal" is
# the user's ruling of 2026-11-13 after the first one ("2. Do it", to Agent A's question
# whether to run a second small rehearsal that tries the corrections of framework 0.2.1).
# "Instruction of 2026-11-13" is the user's message of about 14:45 CST that day (in full in
# docs/agents/agent-a.md, A-0053; PROJECT.md D41), items 2 to 4. "Instruction of 2026-11-14" is
# the user's message of about 00:55 CST that day (in full in docs/agents/agent-a.md, A-0057;
# PROJECT.md D43), item 4 and its last paragraph. "Instruction of 2026-11-15" is the user's
# message of about 02:35 CST that day to Agent B (in full in docs/agents/agent-b.md, B-0067;
# PROJECT.md D49), items 2, 3 and 6. "Follow-up instruction of 2026-11-15" is the user's message
# of 09:49 CST that day to Agent B (in full in docs/agents/agent-b.md, B-0072; PROJECT.md D51),
# items 3 to 6 and 8. "Evening instruction of 2026-11-15" is the user's message of about 19:28 CST
# that day to Agent B (in full in docs/agents/agent-b.md, B-0078; PROJECT.md D54), its opening
# paragraph and items 1, 3, 7 and 8.
APPROVED_W0: Mapping[str, Any] = MappingProxyType(
    {
        "schema_version": 1,
        "campaign": "w0-first-drawer",
        # Decision 1. The effort is the user's word of 2026-11-15 (instruction of 2026-11-15, item 2:
        # "Implementation: Fable 5.2 at max effort"). From 2026-11-14 until then the record said `xhigh`
        # (the user's word of that day: "Implementation remains Fable 5.2 at `xhigh`"), and `max` before
        # that (decision 1 and the confirmation of 2026-11-13). It cannot be read from inside a session.
        "implementation": {
            "model": "claude-fable-5-2",
            "effort": "max",
            "usage_ledger": "separate",  # decision 5: implementation usage is recorded apart
        },
        # Decision 2. The last role is the evening instruction of 2026-11-15, item 3: "Add a lightweight offline
        # skill-review and curation responsibility, invoked when useful". It is one more role on the same model and
        # effort; it is not a session after every episode, and the actor stays responsible for diagnosis and revisions.
        "experiment": {
            "model": "claude-opus-5-5",
            "effort": "xhigh",
            "roles": ["actor", "coordinator", "verifier", "final_report", "skill_reviewer", "proposer", "curator", "video_reviewer"],
            "record_per_session": ["model", "effort", "claude_code_version", "usage"],
            "silent_model_switch": False,
            "llm_calls_during_episodes": 0,
        },
        # Decision 3; the last two entries are the last sentence of decision 5.
        "access": {
            "route": "team_subscription",
            "client": "official_claude_code",
            "api_key_required": False,
            "isolated_config_dir": {"login": "subscription_first", "bare_mode": "optional"},
            "isolation_verified_by": "tests",
            "user_participation": "tell the user if the browser login needs them",
            "on_limit_or_expired_login": "save_progress_and_stop",
            "automatic_fallback": {"api_billing": False, "extra_paid_usage": False, "other_model": False},
        },
        # Decision 5 and the budget decision.
        "budget": {
            # The cumulative limit of the cycle. Instruction of 2026-11-14 (about 00:55 CST), item 4: from
            # 2,000,000 to 3,000,000. Instruction of 2026-11-14 (about 17:30 CST), item 1: from 3,000,000 to
            # 4,500,000. Instruction of 2026-11-15 (about 02:35 CST), item 2: from 4,500,000 to 5,000,000.
            # Follow-up instruction of 2026-11-15 (09:49 CST), item 8: from 5,000,000 to 6,000,000.
            # Evening instruction of 2026-11-15 (about 19:28 CST), item 1: from 6,000,000 to 10,000,000
            # ("This adds 4M tokens; it does not reset the ledger"). Instruction of 2026-11-19 (about 23:50 CST),
            # the second decision: from 10,000,000 to 15,000,000 ("Raise the cumulative token ceiling to
            # 15,000,000, superseding the proposed 12M. Reconcile actual usage, update the configuration and
            # append the ledger amendment without rewriting history. Preserve the existing subscription
            # route, model/effort settings and accounting rules.").
            # Instruction of 2026-11-25 (about 12:50 CST, PROJECT.md D69), item 5: from 15,000,000 to 17,000,000
            # ("Raise the cumulative token ceiling to 17M. Register the change before either session and retain
            # the existing ledger.").
            # Instruction of 2026-11-25 (about 23:28 CST, PROJECT.md D71), decision 1: from 17,000,000 to 20,000,000.
            # Decision of 2026-11-26 (23:39 CST, PROJECT.md D73), decision 4: from 20,000,000 to 28,000,000 ("Raise the
            # cumulative authorization to 28M tokens, plan formal work against 26M, and preserve the diagnostic
            # reserve. Record the amendment on the existing ledger, preserving earlier charges."). The plan and the
            # reserve are `working_plan` below.
            # Answer of 2026-11-27 (PROJECT.md D74): from 28,000,000 to 32,000,000 ("Raise the cumulative authorization to
            # 32M tokens, with 30M for formal work and 2M reserved for preregistered diagnostics. Update the ledger and
            # forecast accordingly."). Curator verification and return sessions, Proposer trials the Curator asks for and
            # second Proposer-Actor passes under the registered learning rules are formal learning costs.
            # Instruction of 2026-11-29 (PROJECT.md D82): from 32,000,000 to 33,000,000 ("The approved cumulative ceiling
            # is 33,000,000 tokens: 31,000,000 for formal work and 2,000,000 for registered diagnostics. Preserve prior
            # charges.").
            # Every earlier charge is retained, nothing is refunded. The ledger takes each amendment as
            # an entry of its own, in this order.
            # Instruction of 2026-12-02 (13:42 CST, PROJECT.md D93): from 35,000,000 to 36,750,000 ("Raise the cumulative ceiling
            # by 1.75M to 36.75M tokens, all of the increase for formal work. Keep the diagnostic reserve intact.").
            # Decision of 2026-12-03 (11:23 CST, PROJECT.md D96, item 4): from 36,750,000 to 41,350,000 ("Raise the cumulative
            # ceiling to 41.35M tokens. Allocate the increase to formal work and preserve the diagnostic reserve.").
            "shared_tokens": 41_350_000,
            "amendments": [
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
                # Decision of 2026-11-30 (PROJECT.md D88): "Raise the cumulative ceiling to 35M tokens. The additional 2M
                # goes entirely to formal experiments, bringing the allocation to 33M formal and 2M diagnostic."
                {"date": "2026-11-30", "from_tokens": 33_000_000, "to_tokens": 35_000_000, "earlier_charges": "retained"},
                # Instruction of 2026-12-02 (13:42 CST, PROJECT.md D93): "Raise the cumulative ceiling by 1.75M to 36.75M tokens,
                # all of the increase for formal work. Keep the diagnostic reserve intact."
                {"date": "2026-12-02", "from_tokens": 35_000_000, "to_tokens": 36_750_000, "earlier_charges": "retained"},
                # Decision of 2026-12-03 (11:23 CST, PROJECT.md D96, item 4): "Raise the cumulative ceiling to 41.35M tokens.
                # Allocate the increase to formal work and preserve the diagnostic reserve."
                {"date": "2026-12-03", "from_tokens": 36_750_000, "to_tokens": 41_350_000, "earlier_charges": "retained"},
            ],
            # Framework 0.32.0 (PROJECT.md D73, decision 4): formal work is planned against `formal_tokens` of the
            # cumulative count; what lies between it and the authorization is "exclusively for preregistered
            # conditional diagnostics" ("For each diagnostic, register its trigger, question, and allowance, and
            # record which trigger fired before drawing on the reserve"; "Do not charge a formal repeat to the
            # diagnostic reserve"). The ledger refuses a formal session estimated beyond the plan and a
            # diagnostic session that is not registered, whose trigger is not recorded, or that is estimated
            # beyond its allowance or beyond what the reserve still holds.
            "working_plan": {
                "formal_tokens": 39_350_000,
                "diagnostic_reserve_tokens": 2_000_000,
                "the_reserve_is_for": "preregistered_conditional_diagnostics_only",
                "a_diagnostic_registers": ["trigger", "question", "allowance_tokens"],
                "before_a_draw": "the_trigger_that_fired_is_recorded",
                "a_formal_repeat_is_charged_to": "the_formal_plan",
            },
            # Framework 0.41.0 (the user's instruction of 2026-12-03, PROJECT.md D97: "There is no new token ceiling for this
            # scoped three-task pilot. The task, revision, trial and candidate limits above bound the work."): an account of
            # its own on the same ledger. A session started under it is recorded with everything it used and charged to the
            # account; the cumulative authorization, the working plan and the diagnostic reserve above are neither drawn on
            # nor consulted for it. Every earlier charge stays as it is.
            "scoped_accounts": [
                {"name": "pilot-35", "date": "2026-12-03", "ceiling_tokens": None,
                 "bounded_by": "three tasks; one initial program and up to three revisions; up to two questions of the Proposer and two revisions after them; zero to three candidates of the Curator with one repair"},
                # Framework 0.42.5 (the user's instruction of 2026-12-04, PROJECT.md D102: "Give one fresh session a blinded video
                # review."): the one session of the blind test of a video-only evaluator, on an account of its own with a ceiling.
                {"name": "video-review-36", "date": "2026-12-04", "ceiling_tokens": 3000000,
                 "bounded_by": "one session of one blinded reviewer over the recordings of eight existing episodes; no episode is run and nothing is fed back"},
                # Framework 0.42.6 (the user's instruction of 2026-12-05, PROJECT.md D104: "Give two fresh, independent sessions the
                # same VLM, effort, review budget"): the two sessions of the review against two quality principles, each on an
                # account of its own with the same ceiling, so that neither can draw on what the other left.
                {"name": "video-feedback-37-a", "date": "2026-12-05", "ceiling_tokens": 3000000,
                 "bounded_by": "one session of one reviewer over the recordings of the same eight existing episodes, with the footage alone; no episode is run and nothing is fed back"},
                {"name": "video-feedback-37-b", "date": "2026-12-05", "ceiling_tokens": 3000000,
                 "bounded_by": "one session of one reviewer over the recordings of the same eight existing episodes, with the footage and tracking on request; no episode is run and nothing is fed back"},
                # Framework 0.42.7 (the user's instruction of 2026-12-05, PROJECT.md D106: "Run a fresh RGB reviewer as well as a
                # fresh RGB-D reviewer."; the ceiling and one session an episode are the user's choice, D107): the sessions of
                # the two reviewers, each reviewer on an account of its own with the same ceiling.
                {"name": "video-rgbd-38-a", "date": "2026-12-05", "ceiling_tokens": 6500000,
                 # Framework 0.42.8 (the user's word of 2026-12-05, PROJECT.md D108: "Continue, 7.5M per arm"): an amendment of its own; the registered number stays.
                 "amendments": [{"date": "2026-12-05", "from_tokens": 6500000, "to_tokens": 7500000}],
                 "bounded_by": "eight sessions of one reviewer, one for each of the same eight existing episodes, with every frame the two cameras recorded in colour; no episode is run and nothing is fed back"},
                {"name": "video-rgbd-38-b", "date": "2026-12-05", "ceiling_tokens": 6500000,
                 # Framework 0.42.8 (the user's word of 2026-12-05, PROJECT.md D108: "Continue, 7.5M per arm"): an amendment of its own; the registered number stays.
                 "amendments": [{"date": "2026-12-05", "from_tokens": 6500000, "to_tokens": 7500000}],
                 "bounded_by": "eight sessions of one reviewer, one for each of the same eight existing episodes, with every frame the two cameras recorded in colour and the depth frame recorded with each; no episode is run and nothing is fed back"},
            ],
            "counting": "cache_reads_excluded",
            "keep_full_usage": True,
            "covers": [
                "rehearsal",
                "offline_analysis",
                "revisions",
                "all_experimental_roles",
                "subcalls",
                "retries",
                "final_report",
            ],
            "per_session_caps": None,
            "enforcement": "session_estimate_then_reconcile",
            # Evening instruction of 2026-11-15, item 1: "report again around 9M cumulative usage. The
            # allowance is a ceiling, not a consumption target." Nothing is refused at this number: the
            # ledger's summary says that the report is due.
            "report_to_user_at_tokens": 9_000_000,
        },
        # Decision 4 (one rehearsal) and the second rehearsal: two in all, on the same terms.
        "rehearsal": {
            "approved_count": 2,
            "wall_clock_minutes": 60,
            "counts_toward_budget": True,
            "starts_development_clock": False,
            "notify_user_before_launch": True,
        },
        # Decision 4 and the budget decision.
        "development_clock": {
            "hours": 8,
            "starts_at": "earlier_of_first_offline_model_call_or_first_development_reset",
            "started_by_harness_work": False,
            # Instruction of 2026-11-13, item 4. The rule above and the start it produced stay
            # on record; the window of `hours` starts where the amendment says.
            "amendment": {
                "date": "2026-11-13",
                "window_starts_at": "first_development_actor_session_after_interfaces_ready",
                "original_start_preserved": True,
                "charges_and_history_retained": True,
            },
            # Instruction of 2026-11-14, item 4: a new round with a window of its own. The window of
            # `hours` above, its start and its end stay on record as they are. Preparation is not in
            # the round's window; once it has started, waiting is.
            "rounds": [
                {
                    "round": 2,
                    "date": "2026-11-14",
                    "hours": 4,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Instruction of 2026-11-14 (about 17:30 CST), item 1: a third round on the same terms. The
                # windows of the first cycle and of round 2 stay on record as they are.
                {
                    "round": 3,
                    "date": "2026-11-14",
                    "hours": 4,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Instruction of 2026-11-14 (about 20:55 CST), item 8: a fourth round on the same terms, for the
                # skill-model milestone. The allowance is not raised for it.
                {
                    "round": 4,
                    "date": "2026-11-14",
                    "hours": 4,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Instruction of 2026-11-15 (about 02:35 CST), item 6: a fifth round on the same terms. Its
                # three development episodes are one recovery probe of the frozen bundle, one episode of the
                # frozen model with two obstructing objects and one of the actor's revised bundle; the
                # probe counts within the round. The windows of validation and reporting stay as they are.
                {
                    "round": 5,
                    "date": "2026-11-15",
                    "hours": 4,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Follow-up instruction of 2026-11-15 (09:49 CST), items 5, 6 and 8: a sixth round on the same
                # terms, for one focused actor session and its development episodes. It is authorized in the
                # ledger when its turn comes, after the frozen extension of `follow_up`. The windows of
                # validation and reporting stay as they are.
                {
                    "round": 6,
                    "date": "2026-11-15",
                    "hours": 4,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Evening instruction of 2026-11-15 (about 19:28 CST), items 4 and 8: a seventh round on the same
                # terms, for the learning step that follows the probe of `closed_loop` when the frozen bundle does not
                # handle its situations ("Register episode limits and the experimental window before
                # collection, separately from the token allowance"). It is authorized in the ledger when its turn
                # comes. The windows of validation and reporting stay as they are.
                {
                    "round": 7,
                    "date": "2026-11-15",
                    "hours": 4,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The same instruction, items 7 and 8: an eighth round for the reuse step of `closed_loop`, on a
                # second task of the scene family. Its terms are those of the seventh with one episode more. The
                # number was registered on the operator's assumption that the look-only collection of a task
                # without a record is a development reset of the round. It is not (a collection enters nothing
                # in the ledger; corrected on 2026-11-16, 01:35 CST, in the host's registration and the README):
                # the round ran three development episodes of what the actor handed over, as registered in the
                # design, and the fourth stayed unused. The value is left as it was registered.
                {
                    "round": 8,
                    "date": "2026-11-16",
                    "hours": 4,
                    "development_episodes": 4,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Instruction of 2026-11-16 (about 11:52 CST; PROJECT.md D55), items 2 to 8: a ninth round, in
                # which the actor revises the shared skill package from the experience of round 8 and what it
                # hands over is run on two tasks (`closed_loop.shared_revision`). Two tasks and a case with a
                # change during execution need more development episodes than one task did: for each hand-over
                # one episode of each task and one with the change, for at most three hand-overs (nine), one
                # episode for each earlier bundle that is frozen again under this framework and these limits
                # and one for the earlier bundle of the second task on the change (three), and two in
                # reserve. Six hours, because the sessions are longer and the episodes more. Registered
                # before collection, apart from the token allowance.
                {
                    "round": 9,
                    "date": "2026-11-16",
                    "hours": 6,
                    "development_episodes": 14,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Instruction of 2026-11-16 (about 19:25 CST; PROJECT.md D56), items 2 to 7: a tenth round, in which
                # the actor of round 9 revises what it handed over from a counterexample: a change of the scene
                # after the shared skill's last relevant check (`closed_loop.interruption_response`). The bundles
                # frozen in round 9 run first under this framework: the change case, its irrelevant-change control
                # and the unchanged start of the second task, and one episode of the earlier task (four). For each
                # hand-over the same four, for at most two hand-overs (eight). Two in reserve. Six hours, as in
                # round 9. Round 9's window ran from 2026-11-16 13:08:52 to 19:08:52 CST and stays in the ledger as
                # it is. Registered before collection, apart from the token allowance.
                {
                    "round": 10,
                    "date": "2026-11-16",
                    "hours": 6,
                    "development_episodes": 14,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # Instruction of 2026-11-17, 01:28 CST (PROJECT.md D57), items 2 to 7: an eleventh round, in which the
                # actor of rounds 9 and 10 revises what it handed over from the public records of round 10
                # (`closed_loop.execution_validity`). The bundles frozen in round 10 run first under this framework, one
                # episode for each task, on cases they ran under the last one (two). For each hand-over six episodes:
                # four of the second task (unchanged, two change cases of round 10, its irrelevant-change control) and
                # two of the earlier task (its change case of round 10 and the development case of rounds 7 to 10), for
                # at most two hand-overs (twelve). Two in reserve. Six hours, as in rounds 9 and 10. Round 10's window
                # ran from 2026-11-16 20:15:15 to 2026-11-17 02:15:15 CST and stays in the ledger as it is. Registered
                # before collection, apart from the token allowance.
                {
                    "round": 11,
                    "date": "2026-11-17",
                    "hours": 6,
                    "development_episodes": 16,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-18, 00:16 CST (PROJECT.md D58), items 2 to 8: a twelfth round
                # (`closed_loop.shared_skill_gap`). It begins with the frozen-bundle test, run as development episodes of
                # the bundle frozen in round 11, unchanged, on registered cases (ten of the second task), and one episode
                # of that round's bundle of the earlier task under this framework; then, only if the test reveals a
                # failure, six episodes for the one hand-over that is allowed. Three in reserve. Six hours, as in rounds 9
                # to 11. Round 11's window ran from 2026-11-17 02:12:11 to 08:12:11 CST and stays in the ledger as it is.
                # Registered before collection, apart from the token allowance.
                {
                    "round": 12,
                    "date": "2026-11-18",
                    "hours": 6,
                    "development_episodes": 20,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-19, about 04:00 CST (PROJECT.md D59), items 2 to 8: a thirteenth round
                # (`closed_loop.placement_candidates`). One development episode of each of the two bundles frozen in round 12
                # under this framework, unchanged; eight episodes for the one hand-over the allowance holds, in both tasks; two
                # in reserve. Six hours, as in rounds 9 to 12. Round 12's window ran from 2026-11-18 00:50:16 to 06:50:16 CST and
                # stays in the ledger as it is. Registered before collection, apart from the token allowance.
                {
                    "round": 13,
                    "date": "2026-11-19",
                    "hours": 6,
                    "development_episodes": 12,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): a fourteenth round
                # (`closed_loop.motion_validation`). Development episodes of the round-13 hand-over with its
                # compatibility edits (the readiness tests and the regressions of both tasks), of what one or two actor
                # sessions hand over after them, and a reserve. Twelve hours: the readiness tests come before the first
                # session. Round 13's window ran from 2026-11-19 05:23:09 to 11:23:09 CST and stays in the ledger as it
                # is. Registered before collection.
                {
                    "round": 14,
                    "date": "2026-11-20",
                    "hours": 12,
                    "development_episodes": 36,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61): a fifteenth round
                # (`closed_loop.execution_state`). Four development episodes of the bundles frozen in round 14 under the
                # new framework, eight for each of at most two hand-overs, four in reserve. Eight hours. Round 14's
                # window ran from 2026-11-20 01:36:51 to 13:36:51 CST and stays in the ledger as it is. Registered
                # before collection.
                {
                    "round": 15,
                    "date": "2026-11-20",
                    "hours": 8,
                    "development_episodes": 24,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62): a sixteenth round
                # (`closed_loop.reached_state_continuation`). Development episodes of the bundles frozen in round 15
                # under the new framework in the registered situations, eight for each of at most two hand-overs, the
                # rest in reserve. Eight hours. Round 15's window stays in the ledger as it is. Registered before
                # collection.
                {
                    "round": 16,
                    "date": "2026-11-21",
                    "hours": 8,
                    "development_episodes": 24,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-22 to Agent B (PROJECT.md D63; in full in docs/agents/agent-b.md B-0102):
                # round 16 as it stands is kept as 16A and is not frozen or committed as the final milestone; the work
                # goes on as round 16B (`closed_loop.held_state_handoff`). The development clock counts 16B as its
                # seventeenth round: two episodes of the baseline under the new framework in the situation that makes
                # a skill end with the bottle held, ten for each of at most two hand-overs, the rest in reserve. Eight
                # hours. Round 16's window and every charge of 16A stay in the ledger as they are. Registered before
                # collection.
                {
                    "round": 17,
                    "date": "2026-11-22",
                    "hours": 8,
                    "development_episodes": 26,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-22 to Agent B after the review of round 16 (PROJECT.md D64; in full in
                # docs/agents/agent-b.md B-0106): 16A and 16B are committed as two milestones and the next round takes
                # 16B as its baseline (`closed_loop.planning_after_handoff`). The user's count calls it round 17; the
                # development clock counts it as its eighteenth round, 16B having been its seventeenth. Two episodes of
                # the baseline under the new framework in the registered hand-off case, twelve for each of at most two
                # hand-overs. Eight hours. Every earlier window and charge stays in the ledger as it is. Registered
                # before collection.
                {
                    "round": 18,
                    "date": "2026-11-22",
                    "hours": 8,
                    "development_episodes": 26,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-23 to Agent B after the review of round 17 (PROJECT.md D65; in full in
                # docs/agents/agent-b.md B-0110): round 17 is committed and the next round takes its frozen revision
                # as the baseline (`closed_loop.planner_continuation`). The user's count calls it round 18; the
                # development clock counts it as its nineteenth round. Three episodes of the baseline under the new
                # framework, at most eleven for each of at most two hand-overs. Eight hours. Every earlier window
                # and charge stays in the ledger as it is. Registered before collection.
                {
                    "round": 19,
                    "date": "2026-11-23",
                    "hours": 8,
                    "development_episodes": 26,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-24 to Agent B after the review of round 18 (PROJECT.md D66; in full in
                # docs/agents/agent-b.md B-0113): before a round 19 is chosen, a comparison of four cases
                # (`closed_loop.earlier_placements_first`): the eligible earlier placements checked first against round
                # 18's direct regeneration, both frozen, timed from the hand-off and executed through the original
                # task. No actor session. It is not a round of the user's count; the development clock counts it as
                # its twentieth, on the terms of the rounds before it (eight hours, twenty-six episodes), for the
                # operator's readiness runs of the two bundles and of the cases. Every earlier window and charge
                # stays in the ledger as it is. Registered before collection.
                {
                    "round": 20,
                    "date": "2026-11-24",
                    "hours": 8,
                    "development_episodes": 26,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instructions of 2026-11-24 and 2026-11-25 to Agent B (PROJECT.md D67, D68; docs/agents/agent-b.md B-0115,
                # B-0116): round 19 began with a check of the existing interfaces at no model call ("the existing interfaces could not
                # express the new goal; no episodes were run") and goes on as a frozen-transfer pilot (`closed_loop.frozen_transfer_pilot`):
                # one offline preparation session per method, each submission frozen before its first run, then five native starts. The
                # development clock counts it as its twenty-first round: eight hours, and one development episode, which is the
                # look-only reset whose observation both sessions are given. Nothing either method hands over runs on the task before
                # it is frozen. Every earlier window and charge stays in the ledger as it is. Registered before collection.
                {
                    "round": 21,
                    "date": "2026-11-25",
                    "hours": 8,
                    "development_episodes": 1,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instruction of 2026-11-25 to Agent B after the review of round 19 (PROJECT.md D69; docs/agents/agent-b.md
                # B-0119): round 19 is closed, and a comparison on the same instruction over three registered conditions follows
                # (`closed_loop.bowl_on_plate_conditions`): clear, bypass available, clearance required; one matched preparation
                # session per method, one frozen submission per method for all three, a revised quality rule registered before
                # collection (evaluation version 4). The development clock counts it as its twenty-second round: eight hours, and
                # three development episodes, which are the look-only resets whose observations both sessions are given. Nothing
                # either method hands over runs on a start of the comparison before it is frozen. Every earlier window and charge
                # stays in the ledger as it is. Registered before collection.
                {
                    "round": 22,
                    "date": "2026-11-25",
                    "hours": 8,
                    "development_episodes": 3,
                    "starts_at": "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint",
                    "preparation_counts": False,
                    "waiting_counts_once_started": True,
                    "previous_clock_preserved": True,
                    "charges_and_history_retained": True,
                },
                # The user's instructions of 2026-11-25 (PROJECT.md D70 and D71): one learning cycle of three offline roles
                # (`closed_loop.learning_cycle`) and the paired test of the library that follows (`closed_loop.library_downstream_test`):
                # the development clock's twenty-third and twenty-fourth rounds. Registered before collection.
                {   'round': 23,
                    'date': '2026-11-25',
                    'hours': 8,
                    'development_episodes': 40,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                {   'round': 24,
                    'date': '2026-11-25',
                    'hours': 8,
                    'development_episodes': 1,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73 to D79): a study of three learning tasks in
                # turn, each a cycle of the three offline roles (`closed_loop.learning_study`), then a sealed comparison of the
                # library and, when its registered condition holds, one ablation: the development clock's twenty-fifth to
                # twenty-ninth rounds. The twenty-fourth was not run (the library was retained, and its own terms skip the
                # paired test then); the ledger says so in an entry of its own. Registered before collection.
                {   'round': 25,
                    'date': '2026-11-27',
                    'hours': 12,
                    'development_episodes': 40,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                {   'round': 26,
                    'date': '2026-11-27',
                    'hours': 16,
                    'development_episodes': 48,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                {   'round': 27,
                    'date': '2026-11-27',
                    'hours': 16,
                    'development_episodes': 48,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                {   'round': 28,
                    'date': '2026-11-27',
                    'hours': 16,
                    'development_episodes': 2,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                {   'round': 29,
                    'date': '2026-11-27',
                    'hours': 8,
                    'development_episodes': 2,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's instructions of 2026-11-29 (PROJECT.md D82 and D83: "Please register and run the pilot"): one cycle
                # of the three offline roles on the second version of the cycle's harness, the independent Proposer round first
                # and then the Curator's loop on two tasks. The development clock counts it as its thirtieth round. The user set
                # no window: the hours and the episodes are the operator's safety limits (the runs planned are thirty at most,
                # and waiting for a decision of the user counts once the window has started). Every earlier window and charge
                # stays in the ledger as it is. Registered before collection.
                {   'round': 30,
                    'date': '2026-11-29',
                    'hours': 24,
                    'development_episodes': 40,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's decision of 2026-11-30 (PROJECT.md D88): one independent trial of ASPIRE on the top-drawer
                # task, developed from one start (a first preparation and at most five revisions, each frozen before its
                # one development run), then the frozen code on six sealed starts; its terms are the host's registration
                # of the round. The development clock counts it as its thirty-first round. The user set no window: the
                # hours and the episodes are the operator's safety limits (one look, at most six development runs and one
                # repeat of each run that is not valid). Every earlier window and charge stays in the ledger as it is.
                {   'round': 31,
                    'date': '2026-11-30',
                    'hours': 24,
                    'development_episodes': 16,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's instruction of 2026-12-01 (PROJECT.md D89): one cycle of the third version of the cycle's
                # harness on the top-drawer task; its terms are the host's registration of the round. The development clock
                # counts it as its thirty-second round. The user set no window: the hours and the episodes are the
                # operator's safety limits. Every earlier window and charge stays in the ledger as it is.
                {   'round': 32,
                    'date': '2026-12-01',
                    'hours': 48,
                    'development_episodes': 60,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's instruction of 2026-12-02 (13:42 CST, PROJECT.md D93): a continuation from the frozen hand-over of
                # the Curator's session 0068, registered apart from round 32, which stays closed with its original outcome.
                # The development clock counts it as its thirty-third round. The user set no window: the hours and the
                # episodes are the operator's safety limits (the eight matched runs of the plan, one repeat of each run that
                # is not valid, and the recheck of a revised candidate with its repeats). Every earlier window and charge
                # stays in the ledger as it is.
                {   'round': 33,
                    'date': '2026-12-02',
                    'hours': 48,
                    'development_episodes': 24,
                    # The round is the Curator's loop alone: its first session is the Curator's, and that opens it.
                    'starts_at': 'earlier_of_first_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's decision of 2026-12-03 (11:23 CST, PROJECT.md D96): a comparison of first programs on a task that
                # was never prepared, two independent preparations with each of two libraries, registered apart from round 33,
                # which stays closed. The development clock counts it as its thirty-fourth round. The user set no window: the
                # hours and the episodes are the operator's safety limits (the one look of the task, a reset that is given to
                # all four preparations, and its repeats when it is not valid; the runs of the frozen first submissions are
                # checks of frozen bundles and have the stage of their own). Every earlier window and charge stays in the
                # ledger as it is.
                {   'round': 34,
                    'date': '2026-12-03',
                    'hours': 72,
                    'development_episodes': 4,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
                # The user's instruction of 2026-12-03 (about 18:50 CST, PROJECT.md D97): a pilot of three tasks that starts with an
                # empty learned library, each task taken from an Actor's first working program through the Proposer's questions and
                # the Curator's decision, registered apart from every earlier round. The development clock counts it as its
                # thirty-fifth round. The user set no window and no token ceiling: the hours and the episodes are the operator's
                # safety limits (per task: the first program and its revisions from one start, the trials of two questions with
                # their retests, the matched runs of a candidate with one repair). Every earlier window and charge stays in the
                # ledger as it is.
                {   'round': 35,
                    'date': '2026-12-03',
                    'hours': 336,
                    'development_episodes': 240,
                    'starts_at': 'earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint',
                    'preparation_counts': False,
                    'waiting_counts_once_started': True,
                    'previous_clock_preserved': True,
                    'charges_and_history_retained': True},
            ],
        },
        # Runbook, section 4 (the table of limits), kept by the instruction of 2026-11-14, item 4: after
        # development the frozen checks and the final report each have a window of their own, counted
        # from entering the stage. An episode keeps its own wall clock (30 minutes, in each plan).
        # Instruction of 2026-11-14 (about 17:30 CST), item 4: a report is put together from the learning
        # records the actor hands over with its code and from the host's structured results, with the
        # detailed evidence consulted where needed; a report-only session over the full traces is not
        # launched by default. The window of the final report binds such a session when one is run.
        "after_development": {
            "frozen_checks_minutes": 120,
            "final_report_minutes": 60,
            "each_starts_at": "entering_the_stage",
            "report": {
                "compiled_from": ["actor_learning_records", "structured_results", "detailed_evidence_where_necessary"],
                "full_trace_report_session_by_default": False,
                "host_only_evaluation_kept_apart_from_actor_visible_material": True,
            },
        },
        # Instruction of 2026-11-13, items 2 and 3. The resource limits are the operator's
        # provisional values, set from the two SAM3 text requests measured on 2026-11-13
        # (0.62 s and 0.82 s); they bound what a declaration may ask for, they are not thresholds.
        # Instruction of 2026-11-15, item 3: from round 5 an episode may make 300 perception requests
        # for its monitors in place of 200, in the proportion of the longer step budget (see
        # `episode_limits`). A declaration states its own share (`max_requests`), and a bundle that was
        # frozen earlier keeps the share it declared.
        # Instruction of 2026-11-16 (about 11:52 CST), item 5: in round 9 an episode has 4,500 control steps
        # and its monitors 450 perception requests, "registered before collection and applied equally to
        # compared bundles. Update each monitor's own request allocations accordingly, including the checks
        # needed to confirm completion; raising the host limit alone is insufficient." A bundle frozen
        # earlier that is run for comparison is therefore run as a labelled, derived bundle whose declared
        # shares are raised in the proportion of the limit (`closed_loop.shared_revision`); the frozen
        # bundle itself and its results under its own limits stay as they are.
        "monitoring": {
            "parameters_set_by": "monitor_declaration",
            "evolvable": ["thresholds", "temporal_windows", "confirmation_rules", "perception_schedules"],
            "host_reference_imposed_on_monitors": False,
            "benchmark_completion_criteria": "fixed",
            "continuous_motion_measurements": "retained",
            "llm_calls_in_monitoring": 0,
            "resource_limits": {
                "perception_requests_per_episode": 450,
                "perception_timeout_s": 5.0,
                "min_steps_between_perception_requests": 5,
            },
            "resource_limits_amendments": [
                {
                    "date": "2026-11-15",
                    "from_round": 5,
                    "changed": {"perception_requests_per_episode": [200, 300]},
                    "registered_before_collection": True,
                    "same_for_earlier_and_revised_models": True,
                    "earlier_results": "kept_under_their_limits",
                },
                {
                    "date": "2026-11-16",
                    "from_round": 9,
                    "changed": {"perception_requests_per_episode": [300, 450]},
                    "registered_before_collection": True,
                    "same_for_earlier_and_revised_models": True,
                    "earlier_results": "kept_under_their_limits",
                },
            ],
        },
        # Instruction of 2026-11-14 (about 20:55 CST), items 3, 4 and 7: an actor hands over a skill model, and a
        # generic, bounded local search of the framework selects bindings, parameters and a short sequence of
        # skills from public observations at run time. The bounds are the operator's provisional values; they
        # are the same under both orderings. `neutral` is the ordering of the paired check: the same skills,
        # candidates and bounds, without the estimates a model's records give and without the order in which
        # a model lists its candidates.
        # Instruction of 2026-11-15, item 3: the bounds are generic resource limits. Round 5 runs a
        # situation with two obstructing objects, for which a sequence of the present skills has four
        # steps; the four bounds listed under `bounds_amendments` are raised for it, registered before
        # any episode of the round, the same for the earlier and the revised model and under both
        # orderings. The search itself is unchanged, and the results of round 4 stay under the bounds
        # their records name.
        "skill_search": {
            "mechanism_provided_by": "framework",
            "skills_candidates_conditions_effects_supplied_by": "actor",
            "online_model_calls": 0,
            "simulator_state_access": False,
            "orderings": ["guided", "neutral"],
            "learned_conditions_exclude_candidates": False,
            "predicted_effects_kept_apart_from_observed_facts": True,
            "bounds": {
                "max_depth": 5,
                "initial_candidates": 3,
                "max_candidates": 6,
                "max_expansions": 120,
                "max_solver_calls": 360,
                "max_perception_calls": 120,
                "max_execution_attempts": 6,
                "max_revisions": 2,
                "max_focus_observations": 2,
                "widen_below": 0.5,
                "tie_margin": 0.05,
            },
            "bounds_amendments": [
                {
                    "date": "2026-11-15",
                    "from_round": 5,
                    "changed": {
                        "max_depth": [3, 5],
                        "max_expansions": [24, 120],
                        "max_solver_calls": [60, 120],
                        "max_execution_attempts": [4, 6],
                    },
                    "registered_before_collection": True,
                    "same_for_earlier_and_revised_models": True,
                    "earlier_results": "kept_under_their_bounds",
                },
                # Framework 0.18.0, round 13 (the user's instruction of 2026-11-19, PROJECT.md D59, item 5: "Candidate
                # generation, geometric checks, IK calls, and search have explicit bounds and recorded costs"; item
                # 6: "apply equal resource limits within each comparison"). A skill with a pool has the reach of up
                # to `max_candidates` candidates checked where one was checked before. With one candidate for each
                # thing the planning of an episode asked the solver at most 32 times on record; one search of the
                # frozen model over its five places asked it 63 times (records/2026-11-18-round-12/planning-analysis.md,
                # E1), and an episode makes four or five searches. The bound stays explicit and every call stays
                # counted and recorded; a solver call took about 3 ms of wall clock on record. The other bounds are
                # unchanged: six candidates of a generator, 120 generator calls in a pass, 120 perception calls.
                {
                    "date": "2026-11-19",
                    "from_round": 13,
                    "changed": {"max_solver_calls": [120, 360]},
                    "registered_before_collection": True,
                    "same_for_earlier_and_revised_models": True,
                    "earlier_results": "kept_under_their_bounds",
                },
            ],
            # The policy of a search (framework 0.19.0; the user's instruction of 2026-11-19, about 23:50 CST, PROJECT.md D60:
            # "The selector does not certify feasibility. If a candidate produces no validated motion, search must be able to
            # consider alternatives within a bound. Candidates deferred for weak experience or low scores should remain
            # recoverable. A timeout is not proof of permanent impossibility. Do not unconditionally stop widening merely because
            # a symbolic plan exists. Version any search-policy changes separately."). It is an entry of its own, apart from the
            # bounds: version 2 has the first step of the chosen sequence validated before it is executed, at most
            # `max_validations` times in an episode. From round 14 on, for every bundle that is compared; what was run before
            # stays under the first policy, and a program composed without a policy is to the byte what it was.
            # `motion` is the planner that checks collisions with which every episode from round 14 on is built (ASPIRE v1's
            # cuRobo provider and service, with what Friday adds to one request: a carried thing, things taken to be absent, a
            # held orientation, a verdict in three words). Its scene is what the cameras show; nothing of the simulator is read.
            "policy": {
                "version": 2,
                "max_validations": 12,
            },
            "policy_amendments": [
                {
                    "date": "2026-11-20",
                    "from_round": 14,
                    "changed": {
                        "version": [1, 2],
                    },
                    "versioned_apart_from": ["the_bounds", "the_actors_learned_revision", "the_motion_interface"],
                    "registered_before_collection": True,
                    "same_for_every_bundle_that_is_compared": True,
                    "earlier_results": "kept_under_the_first_policy",
                    "a_bundle_composed_without_a_policy": "is_to_the_byte_what_it_was",
                },
            ],
            "motion": {
                "backend": "curobo",
                "client": "aspire_v1_curobo_provider_asking_once",
                "service": "friday_agent.motion_service_on_aspire_v1_curobo_v2_service",
                "asked_through": "plan_motion_with_a_motion_strategy",
                "sent_through": "execute_trajectory_behind_the_step_gate",
                "scene": "valid_depth_points_of_the_public_cameras_whose_pose_is_known_in_the_base_frame",
                "scene_cell_m": 0.01,
                "unseen_space": "not_in_the_scene_and_not_checked",
                "carried_things": "attached_as_spheres_for_one_request",
                "carried_spheres_at_most": 4,
                "hold_orientation_max_deg": 5.0,
                "connect_timeout_s": 2.0,
                "answer_timeout_s": 30.0,
                "retries_by_the_client": 0,
                "verdicts": ["validated", "refused", "unknown"],
                "a_timeout_is": "unknown",
                "counted_as": "solver_call",
                "an_issued_trajectory_is_sent": "at_most_once",
                "simulator_state_access": False,
                "additional_sensors": False,
                "from_round": 14,
                "same_for_every_bundle_that_is_compared": True,
            },
        },
        # Instruction of 2026-11-15, item 3: the limits of one episode of the drawer task from round 5 on.
        # Until then an episode had 2,000 control steps (runbook, section 4), which the longest sequence on
        # record used to about three quarters (1,470 steps: one relocation, the grasp, the pull and the
        # final look). A sequence that handles two objects with the present skills needs about 2,300. The
        # wall clock of an episode stays 30 minutes and the settle steps of the reset stay 10.
        # Instruction of 2026-11-16 (about 11:52 CST), item 5: "For this round, use 4,500 control steps and
        # 450 monitor perception requests per episode, registered before collection and applied equally to
        # compared bundles." Round 7 had shown a recomposed sequence that needs about 3,170 steps. The limit is
        # fixed for the round: "this round does not introduce unbounded automatic extensions", and how budgets
        # are allocated to planned work is a policy that "remains to be specified".
        "episode_limits": {
            "step_budget": 4500,
            "native_horizon": 4500,
            "wall_clock_s": 1800.0,
            "amendments": [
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
            ],
        },
        # Follow-up instruction of 2026-11-15 (09:49 CST), items 3 to 6 and 8: what follows round 5, with
        # its windows, its allocation of the allowance and its stopping rules, registered before anything
        # of it is launched. The limits of an episode, of the monitors and of the search stay as they
        # were registered for round 5; every earlier window stays as the ledger holds it; the raised
        # allowance does not widen what is tested.
        "follow_up": {
            "date": "2026-11-15",
            "of_round": 5,
            "per_episode_limits": "as_registered_for_round_5",
            "previous_windows": "unchanged",
            "widens_experimental_scope": False,
            "deferred": ["three_bottle_cases", "lying_bottle_cases", "independent_learning_replication"],
            # Items 3 and 4: the two bundles frozen in round 5, unchanged, on three newly registered
            # starts (two with one obstructing object and one bystander, one with both obstructing), and
            # one comparison of the revised bundle with a labelled variant of it on a start that is on
            # record. No model session. The stage of the frozen checks of round 5 is opened once more for
            # it, with the stage's own minutes; its first window stays on record.
            "frozen_extension": {
                "new_starts": 3,
                "frozen_bundles_on_each_start": 2,
                "episodes": 6,
                "attribution_comparison_variant_runs": 1,
                "model_sessions": 0,
                "window": "frozen_checks_stage_of_round_5_reopened_once",
                "stops_at": "the_registered_set",
                "spare_replaces": "infrastructure_invalid_run_only",
            },
            # Items 5, 6 and 8: one focused actor session as round 6 of `development_clock.rounds`, its
            # development episodes, then the stage of the frozen checks of that round for the validation.
            # What is left of the allowance is kept for that session and the retries this task needs; a
            # session is estimated before it is launched and reconciled afterwards.
            "learning_step": {
                "round": 6,
                "actor_sessions_planned": 1,
                "retries": "within_the_remaining_allowance",
                "report_session": False,
                "evidence_package": "compact_with_details_on_demand",
                "validation_starts": "registered_apart_and_handed_to_no_actor",
                "positive_control_required": True,
            },
            "token_allocation": {
                "frozen_extension": 0,
                "attribution_comparison": 0,
                "report_session": 0,
                "focused_revision_and_retries": "the_remaining_allowance",
            },
        },
        # Evening instruction of 2026-11-15 (about 19:28 CST), items 3 to 6 and 8: what follows round 6. A probe
        # of the frozen bundle on registered situations in which the host changes the scene once, without a
        # model session; then, by the rule registered before the probe ran, a learning step (round 7 of
        # `development_clock.rounds`) when the bundle does not handle them. The limits of an episode, of the
        # monitors and of the search stay as they were registered for round 5; every earlier window stays as the
        # ledger holds it. The windows and the numbers of episodes are registered here before collection, apart
        # from the token allowance. Reuse on one nearby task (item 7) was registered when its turn came (`reuse_step`).
        "closed_loop": {
            "date": "2026-11-15",
            "after_round": 6,
            "per_episode_limits": "as_registered_for_round_5",
            "previous_windows": "unchanged",
            "deferred": ["three_bottle_cases", "lying_bottle_cases", "independent_learning_replication"],
            "three_way_escalation_system": "not_a_required_milestone",
            "active_perception_branch": "not_required",
            "self_launching_loop": False,
            "reported_apart": ["benchmark_completion", "object_protection", "agent_declaration", "episode_termination"],
            "host_changes": "kept_apart_from_effects_of_the_robot",
            # Item 4: the bundle frozen in round 6, unchanged, under the framework it was frozen under. Three
            # situations (no change; a comparable change that does not affect the remaining task; a change that
            # affects its feasibility) in two contexts, one start each.
            "frozen_probe": {
                "situations": 3,
                "contexts": 2,
                "episodes": 6,
                "model_sessions": 0,
                "window": "frozen_checks_stage_of_round_6_reopened_once",
                "stops_at": "the_registered_set",
                "spare_replaces": "infrastructure_invalid_or_change_not_applied_only",
            },
            # Items 3 to 6: one actor session that is handed the public records of the probe and the task
            # requirements, with no diagnosis and no prescribed repair; one review session (item 3) that gives
            # findings and validation requirements and decides nothing; the revision frozen and validated on
            # fresh starts under the conditions of the probe, both bundles under one framework. Sixteen runs do
            # not fit one window of the frozen checks, so one reopening of that stage is registered in advance.
            "learning_step": {
                "round": 7,
                "condition": "the_frozen_bundle_does_not_handle_the_registered_situations",
                "actor_sessions_planned": 1,
                "diagnosis_or_repair_supplied": False,
                "review_sessions_planned": 1,
                "review_decides": "nothing",
                "retries": "within_the_remaining_allowance",
                "report_session": False,
                "validation_starts": "fresh_registered_apart_and_handed_to_no_role",
                "validation_conditions": "matched_to_the_probe",
                "validation_cases": 8,
                "bundles_on_each_case": 2,
                "validation_window": "frozen_checks_stage_of_round_7_with_one_reopening_registered_in_advance",
                "session_started_by_a_bundle": False,
            },
            # Item 7, registered when its turn came (2026-11-16): reuse on one nearby task, after the learning
            # step and without waiting for it to hold ("Do not wait until every drawer failure mode has been
            # solved"). The review role selects, by name, the functions of the frozen hand-over that can be used
            # again, and the host copies them as they are. A fresh actor is given that package and the
            # interfaces: no whole-task solution of the source task, no record of it and none of its history.
            # What it reused, parameterized, added or rewrote is recorded apart. The limits of an episode stay
            # as registered for round 5. The number of validation cases is fixed in the host's registration
            # before the actor session, after the starts of the new task were audited reset-only. No comparison
            # without the package is run here (baselines come after the agent is complete).
            "reuse_step": {
                "round": 8,
                "date": "2026-11-16",
                "task": "libero_goal_swap:2",
                "plan": "bottle-on-cabinet-collection",
                "source": "the_frozen_record_of_round_7",
                "curation_sessions_planned": 1,
                "package_selected_by": "the_review_role_by_function_name",
                "package_code_copied_by": "the_host_as_it_is",
                "actor": "fresh",
                "actor_sessions_planned": 1,
                "whole_task_solution_or_history_supplied": False,
                "records_of_the_source_task_supplied": False,
                "reusable_skill_code_readable": True,
                "recorded_apart": ["reused_as_it_is", "parameterized", "added", "rewritten"],
                "retries": "within_the_remaining_allowance",
                "comparison_without_the_package": "not_run",
                "look_only_collections": 1,
                "report_session": False,
                "validation_starts": "fresh_registered_apart_and_handed_to_no_role",
                "validation_cases": "fixed_in_the_host_registration_before_the_actor_session",
                "validation_window": "frozen_checks_stage_of_round_8",
                "session_started_by_a_bundle": False,
            },
            # Instruction of 2026-11-16 (about 11:52 CST; PROJECT.md D55), items 2 to 8, registered before
            # collection: a bounded round in which the actor of round 8 revises the shared skill package from
            # that experience. It is given the package, its own records of round 8 and public evidence of the
            # source task, and is asked which assumptions limit where the package applies, what follows from
            # them, and what it would revise with which predicted outcome; no diagnosis, abstraction, formula,
            # threshold or repair of ours is supplied. What it then hands over is one shared package (code and
            # the entries of the declaration that go with it) and, for each of the two tasks, what belongs to
            # that task alone. The shared package is frozen once and both tasks run on it. Reuse is read from
            # execution: which function issued each command of the manipulation (`call_origin` in the public
            # record), not from a count of calls; a call of shared helpers alone is not reuse of the skill, and
            # no call of an unsuitable function is asked for. The result of round 8 under its own rule stays.
            "shared_revision": {
                "round": 9,
                "date": "2026-11-16",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_8",
                "actor": "the_actor_of_round_8",
                "assumptions_identified_by": "the_actor",
                "diagnosis_abstraction_formulas_thresholds_or_repair_supplied": False,
                "host_only_information_supplied": False,
                "shared_artifact_revised_by": "the_actor",
                "shared_implementation_and_model": "one_frozen_package_for_both_tasks",
                "task_goals_and_parameter_bindings": "may_differ",
                "reuse_read_from": "execution_evidence_of_which_function_issued_each_command",
                "calling_shared_helpers_alone_counts_as_reuse": False,
                "legacy_function_calls_forced": False,
                "result_of_round_8_under_its_rule": "kept",
                "per_episode_limits": {"step_budget": 4500, "perception_requests_per_episode": 450},
                "automatic_extension_of_limits": False,
                "compared_earlier_bundles": "labelled_derived_bundles_with_declared_request_shares_raised_in_the_proportion_of_the_limit",
                "earlier_results": "kept_under_their_limits",
                "framework_corrections_recorded_apart_from_learned_revisions": True,
                "retries": "within_the_remaining_allowance",
                "report_session": False,
                "validation_starts": "fresh_registered_apart_and_handed_to_no_role",
                "validation_cases": "fixed_in_the_host_registration_before_the_actor_session",
                "bundles_on_each_case": 2,
                "change_during_execution_cases": 1,
                "controls_of_the_change": ["unchanged", "irrelevant_change"],
                "budget_of_the_recovery_checked_before_registration": True,
                "validation_window": "frozen_checks_stage_of_round_9_with_one_reopening_registered_in_advance",
                "reported_apart": ["task_completion", "declarations", "object_effects", "reuse", "resource_costs"],
                "broad_baselines": "not_run",
                "session_started_by_a_bundle": False,
            },
            # Instruction of 2026-11-16 (about 19:25 CST; PROJECT.md D56; in full in docs/agents/agent-a.md A-0069),
            # items 2 to 7, registered before collection. Round 9's change case showed a skill that noticed the
            # change at a look of its own and stopped itself; nothing was cancelled. This round puts the change
            # after that look: "a relevant change occurs while the shared skill is executing, after its last
            # relevant check", one primary situation with an unchanged and an irrelevant-change control. The bundle
            # frozen in round 9 runs first, unchanged, and its public records are the counterexample; the actor of
            # round 9 gets what it handed over and those records, and diagnoses, names the assumptions that have no
            # support, revises and predicts. Nothing of ours is supplied: "our diagnosis, prescribed thresholds, a
            # cancellation-handling patch, or a recovery sequence". Six links are scored apart; "Cancellation alone
            # is not successful recovery"; whether the invalid action stops and stays stopped is checked; "an
            # irrelevant change should not cause an unjustified interruption". "The harness provides reliable
            # observations, interruption mechanics, reason propagation, and bounded execution. Task-dependent
            # judgments and responses belong to the agent-generated artifacts." What is frozen is validated on
            # starts and change timings no role was handed, against the bundle of round 9 on the same terms, with a
            # regression set for both tasks. Earlier bundles, registrations, verdicts and records stay.
            "interruption_response": {
                "round": 10,
                "date": "2026-11-16",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_9",
                "actor": "the_actor_of_round_9",
                "primary_situations": 1,
                "change_occurs": "while_the_shared_skill_executes_after_its_last_relevant_check",
                "controls_of_the_change": ["unchanged", "irrelevant_change"],
                "observation_opportunity_and_recovery_budget_checked_before_registration": True,
                "counterexample_from": "the_frozen_bundle_of_round_9_run_unchanged",
                "handed": ["its_existing_artifacts", "permitted_public_execution_records"],
                "diagnosis_thresholds_cancellation_patch_or_recovery_sequence_supplied": False,
                "host_only_information_or_researcher_interpretation_supplied": False,
                "revisable_by_the_actor": ["shared_skill_model", "execution_code", "monitors"],
                "each_change_justified_by": "the_observations_the_actor_names",
                "links_scored_apart": [
                    "change_appears_in_permitted_observations",
                    "invalid_condition_or_binding_recognized",
                    "affected_action_interrupted",
                    "interruption_handled_safely_and_state_updated",
                    "viable_continuation_by_replanning_or_justified_response",
                    "task_and_object_protection_met_then_correct_declaration",
                ],
                "cancellation_alone_counts_as_recovery": False,
                "silent_retry_of_the_invalid_action_checked": True,
                "unjustified_interruption_on_an_irrelevant_change_counts_against": True,
                "judgements_and_responses_supplied_by": "the_agent_generated_artifacts",
                "harness_provides": ["reliable_observations", "interruption_mechanics", "reason_propagation", "bounded_execution"],
                "frozen_before_validation": True,
                "validation_starts_and_change_timings": "newly_registered_and_handed_to_no_role",
                "compared": "frozen_versions_on_matched_starts_interventions_interfaces_and_limits",
                "bundles_on_each_case": 2,
                "regression_tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "regression_reads": ["shared_skill_performs_the_common_manipulation", "completion", "declarations", "object_protection"],
                "earlier_bundles_registrations_verdicts_and_records": "kept",
                "later_recovery_erases_an_earlier_violation": False,
                "review_role": "optional_existing_role_for_a_consistency_check",
                "larger_multi_agent_architecture": "not_introduced",
                "causal_attribution_study": "not_part_of_this_round",
                "deferred": ["perception_speed_optimization", "adaptive_perception", "lighter_replacement_models"],
                "perception_latency_recorded_apart_from_control_time": True,
                "motion_smoothness": "recorded_as_an_unconfirmed_observation",
                "per_episode_limits": {"step_budget": 4500, "perception_requests_per_episode": 450},
                "automatic_extension_of_limits": False,
                "hand_overs_at_most": 2,
                "report_session": False,
                "validation_window": "frozen_checks_stage_of_round_10_with_one_reopening_registered_in_advance",
                "session_started_by_a_bundle": False,
            },
            # Instruction of 2026-11-17, 01:28 CST (PROJECT.md D57; in full in docs/agents/agent-b.md B-0093), items 2 to 7,
            # registered before collection. Round 10 showed a monitor's cancel that came when the descent was over and
            # that was in time on one of two starts. This round asks about validity at the point of action: "an earlier
            # successful check must not remain authoritative after newer evidence contradicts it. When permitted evidence
            # shows that the intended grasp is no longer valid, the program should respond before closing at the invalid
            # target." "Preventing an invalid next action and interrupting an action already under way are distinct
            # legitimate responses; report which occurs"; an in-flight cancel is not required. "A stop alone is
            # insufficient." The actor of rounds 9 and 10 gets what it handed over and the public records of round 10 it
            # may see, the inconsistent responses and the controls among them; nothing of ours is supplied: "our
            # diagnosis, your interpretation, a patch, threshold values, a required confirmation count, a monitoring
            # schedule, or a recovery sequence". No guard architecture is prescribed and no "fresh SAM3 call before every
            # closure". The checks have to go with the shared skill into both tasks; where they live is the actor's.
            # Validation is on new starts and on change timings that cover different positions in the monitoring cycle,
            # read with what the frozen revision really checks, against the bundle of round 10 on the same terms.
            # Perception speed, replacement models and phase-adaptive allocation of requests stay deferred; nothing is
            # routed through another interface to evade the allowance. Round 10's criteria and verdict stay.
            "execution_validity": {
                "round": 11,
                "date": "2026-11-17",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_10",
                "actor": "the_actor_of_rounds_9_and_10",
                "handed": ["its_previous_artifacts", "permitted_public_records_of_round_10_with_the_inconsistent_responses_and_the_controls"],
                "diagnosis_interpretation_patch_thresholds_confirmation_count_schedule_or_recovery_sequence_supplied": False,
                "released_validation_records_become": "development_evidence_with_their_original_status_kept_in_the_historical_report",
                "next_validation_uses": "newly_registered_cases",
                "capability_required": "an_earlier_successful_check_does_not_stay_authoritative_after_newer_evidence_contradicts_it",
                "response_required_before": "closing_at_the_invalid_target",
                "legitimate_responses_reported_apart": ["preventing_the_invalid_next_action", "interrupting_the_action_under_way"],
                "in_flight_cancel_required": False,
                "a_stop_alone_counts": False,
                "after_a_stop_verified": ["state_updates", "justified_continuation_or_replanning", "task_completion", "object_protection", "correct_completion_declaration"],
                "guard_architecture_prescribed": False,
                "fresh_perception_call_before_every_closure_required": False,
                "validity_or_uncertainty_established_by": "the_agent_generated_artifacts",
                "criteria_and_verdict_of_round_10": "unchanged",
                "shared_manipulation_tested_in": ["libero_goal_swap:2", "libero_goal_swap:0"],
                "checks_read_in_each_task": ["actually_run", "apply_to_the_current_target_and_situation"],
                "whole_task_monitors_required_identical": False,
                "where_reusable_checks_live": "decided_by_the_actor",
                "recorded_for_an_invalidated_condition": ["current_skill", "object_binding", "state_estimate", "subsequent_plan"],
                "validation_starts_and_change_timings": "newly_registered_covering_different_positions_in_the_monitoring_cycle",
                "results_read_with": "the_actual_checking_behaviour_of_the_frozen_revision",
                "observation_opportunity_established_before_registration": True,
                "controls_of_the_change": ["unchanged", "irrelevant_change"],
                "frozen_before_validation": True,
                "compared": "previous_and_revised_bundles_on_the_same_interfaces_limits_and_registered_situations",
                "bundles_on_each_case": 2,
                "regression_tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "reported_apart": ["when_relevant_evidence_became_available", "when_an_invalid_or_uncertain_condition_was_recognized", "closure_prevented_or_cancellation_requested", "what_execution_did_afterward", "recovery_completion_object_effects_and_declarations"],
                "controlled_relocation": "allowed",
                "later_recovery_erases_an_earlier_violation": False,
                "earlier_bundles_registrations_and_results": "kept",
                "deferred": ["perception_speed_optimization", "replacement_models", "phase_adaptive_request_allocation", "episode_budgets_scaled_by_planned_subtasks"],
                "monitor_interval_or_confirmation_count_treated_as_fixed": False,
                "phase_adaptive_scheduling_introduced": False,
                "calls_routed_through_another_interface_to_evade_the_allowance": False,
                "a_missing_generic_interface": "exact_limitation_and_smallest_extension_reported_before_any_expansion",
                "perception_latency_recorded_apart_from_control_time": True,
                "motion_smoothness": "recorded_as_an_unconfirmed_observation",
                "per_episode_limits": {"step_budget": 4500, "perception_requests_per_episode": 450},
                "automatic_extension_of_limits": False,
                "hand_overs_at_most": 2,
                "report_session": False,
                "validation_window": "frozen_checks_stage_of_round_11_with_one_reopening_registered_in_advance",
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-18, 00:16 CST (PROJECT.md D58; in full in docs/agents/agent-b.md B-0098),
            # items 2 to 8, registered before collection: "one bounded round to address the remaining shared-skill
            # execution gap". Round 11 kept the gripper from closing where the bottle had stood in six of six change
            # cases; the shared skill's own look before the close decided one of them, in the drawer task, and in the
            # bottle task every change was met by the task's monitor first. This round starts with a frozen-bundle test
            # of that gap, before any actor session: the change is placed "after the last periodic monitor check and
            # before the close, so the shared skill's own check must handle it", with matched controls in which the
            # target is still there, "including a feasible case with weak or partially occluded visual evidence, and an
            # unchanged case"; cases, timing rules and scoring are registered before collection, and no single
            # favourable phase of the monitor schedule is selected. Only "if the frozen test reveals a failure" one
            # focused actor revision is held, from permitted public records, with nothing of ours supplied ("our
            # diagnosis", "a threshold, camera choice, confirmation rule or recovery sequence"); both existing camera
            # views are in the supported interfaces and neither is mandated. A frozen revision is validated on fresh
            # cases in both tasks against the previous bundle, six outcomes apart; a justified refusal is not recovery
            # and completion, and an always-stop policy does not pass. Then the round stops and is reported: no
            # further revision opens by itself. Motion continuity is a separate follow-up and nothing of motion
            # changes; perception replacement, acceleration and adaptive scheduling stay deferred. The limits of an
            # episode and the token ceiling are unchanged. Afterwards: a CPU-only planning analysis for
            # experience-guided search. Earlier criteria and results stay as they are.
            "shared_skill_gap": {
                "round": 12,
                "date": "2026-11-18",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_11",
                "criteria_and_results_of_earlier_rounds": "unchanged",
                "starts_with": "a_frozen_bundle_test_before_any_actor_session",
                "frozen_test_task": "libero_goal_swap:2",
                "frozen_test_change": "after_the_last_periodic_monitor_check_and_before_the_close",
                "frozen_test_handled_by": "the_shared_skills_own_check",
                "frozen_test_matched_controls": ["target_present_unchanged", "target_present_feasible_with_weak_or_partially_occluded_visual_evidence"],
                "cases_timing_rules_and_scoring_registered_before_collection": True,
                "single_favourable_phase_of_the_monitor_schedule": "avoided",
                "observation_interfaces": "existing_only",
                "recorded_for_each_run": ["what_the_program_observed", "what_it_concluded", "whether_it_sent_the_close", "effect_on_skill_binding_state_and_subsequent_plan"],
                "what_the_program_knew_inferred_from_host_only_state": False,
                "actor_revisions_at_most": 1,
                "actor_revision_held": "only_if_the_frozen_test_reveals_a_failure",
                "actor": "the_actor_of_rounds_9_to_11",
                "handed": ["permitted_public_records", "task_requirements", "accurate_interface_documentation"],
                "actor_states_expected_outcomes_before_execution": True,
                "diagnosis_threshold_camera_choice_confirmation_rule_or_recovery_sequence_supplied": False,
                "camera_views_available_through_the_supported_interfaces": ["agentview", "robot0_eye_in_hand"],
                "wrist_camera_use_mandated": False,
                "new_multi_view_system_built": False,
                "actor_may_revise": ["shared_skill_conditions", "state_interpretation", "checks", "execution_logic"],
                "harness_provides": ["reliable_observations", "cancellation", "recording"],
                "task_specific_remedy_embedded_in_the_harness": False,
                "shown_for_the_research_question": ["evidence_changes_a_condition_or_state_judgement", "a_binding_or_prediction_is_invalidated", "the_unchanged_planners_subsequent_composition_is_affected"],
                "validation_cases": "freshly_registered_before_the_revised_bundle_runs",
                "records_handed_to_the_actor_become": "development_evidence_and_no_longer_count_as_unseen_validation",
                "validation_tasks": ["libero_goal_swap:2", "libero_goal_swap:0"],
                "bundles_on_each_validation_case": 2,
                "outcomes_evaluated_apart": ["prevention_of_an_invalid_close_when_the_bound_target_has_moved", "handling_of_insufficient_evidence_without_treating_uncertainty_as_established_truth", "no_unnecessary_interruption_on_unchanged_or_irrelevant_change_controls", "state_update_recovery_and_task_completion_after_an_interruption_or_refusal", "correct_completion_declarations_and_object_protection", "actual_use_of_the_shared_checks_in_both_tasks_with_the_previous_capabilities_retained"],
                "a_justified_refusal_counts_as_recovery_and_completion": False,
                "an_always_stop_policy_passes_by_avoiding_invalid_actions": False,
                "trajectory_level_object_effect_violations_kept_after_later_success": True,
                "generative_model_calls_during_execution": False,
                "stopping_point": "frozen_test_then_at_most_one_revision_then_the_registered_validation_then_the_report",
                "another_revision_opened_automatically": False,
                "limiting_factor_of_observability_or_perception_latency": "identified_explicitly_and_not_made_a_prerequisite",
                "motion_continuity": "recorded_as_a_separate_follow_up",
                "motion_segmentation_controller_or_trajectory_generation_changed": False,
                "deferred": ["sam3_replacement", "perception_acceleration", "general_adaptive_perception_scheduling", "comparison_of_continuous_cancellable_execution", "episode_budgets_scaled_by_planned_subtasks"],
                "per_episode_limits": {"step_budget": 4500, "perception_requests_per_episode": 450},
                "limits_equal_for_compared_bundles": True,
                "automatic_extension_of_limits": False,
                "hand_overs_at_most": 1,
                "report_session": False,
                "validation_window": "frozen_checks_stage_of_round_12_with_one_reopening_registered_in_advance",
                "session_started_by_a_bundle": False,
                "after_the_round": "a_cpu_only_planning_analysis_for_experience_guided_search_with_frozen_models_and_recorded_observations",
            },
            # The user's instruction of 2026-11-19, about 04:00 CST (PROJECT.md D59; in full in docs/agents/agent-a.md A-0075),
            # items 2 to 8, registered before collection: "a bounded extension of our placement model: let the agent generate
            # placement candidates from the current scene, retain multiple candidates for explicit planning, and use experience
            # to prioritize them. Preserve the existing execution loop and old-task capabilities." Round 12's bundles place a
            # bottle at the first of a fixed list of places that passes; they are the baseline. ASPIRE's public skill library
            # "includes scene-derived placement candidates, geometric ranking, and IK filtering": excerpts go to the actor as
            # reference material and are recorded as external assistance; no destination of a scene and no repair is given,
            # and candidate generation is not described as something ASPIRE lacks. The actor revises how candidates are made
            # and how experience is used: candidates from the current scene and the thing that is moved; missing evidence
            # stays uncertain ("An area without a detected bottle is not automatically an observed, empty support surface");
            # observed outcomes, geometric heuristics and hypotheses are kept apart. The planner gets a bounded set of distinct
            # candidates and predicted states carry the occupancy of earlier planned placements. The planner is unchanged
            # where its interfaces suffice; this version adds the smallest extension, of the framework and apart from what the
            # actor learns: a pool of candidates that the planner restricts, a cost of a candidate's own, rejected candidates
            # and the cost of every generator call recorded. Runtime stays frozen programs, perception tools and bounded
            # search. Five things are verified on the CPU before any simulator collection. Two comparisons are registered
            # before collection and read apart: candidate generation (the frozen fixed-position version against scene-derived
            # candidates under the neutral ordering) and experience guidance (the same pool and feasibility checks under the
            # neutral and under the guided ordering). Both tasks and representative execution-change cases stay as
            # regressions; four kinds of result are reported apart. The cumulative token limit stays 10,000,000: the allowance
            # left holds one actor session, so one hand-over; before it the user is told what is left, what the readiness
            # checks found, the scope and the expected usage. Perception acceleration and motion smoothing stay deferred.
            # Earlier criteria and results stay as they are.
            "placement_candidates": {
                "round": 13,
                "date": "2026-11-19",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_12",
                "baseline": "the_bundles_frozen_in_round_12_with_their_fixed_places",
                "criteria_and_results_of_earlier_rounds": "unchanged",
                "external_reference": {
                    "what": "excerpts_of_the_public_skill_library_of_aspire",
                    "ideas_reused_with_attribution": ["scene_derived_placement_candidates", "geometric_ranking", "ik_filtering"],
                    "handed_to_the_actor_as": "reference_material",
                    "recorded_as_external_assistance": True,
                    "scene_specific_destination_coordinates_supplied": False,
                    "repair_prescribed": False,
                    "candidate_generation_described_as_absent_from_aspire": False,
                },
                "actor_revises": ["candidate_generation", "use_of_experience"],
                "candidates_depend_on": ["the_current_scene", "the_object_being_moved"],
                "considerations_named_by_the_user": ["support", "object_footprint", "occupied_space", "clearance", "reachability"],
                "public_inputs_audited_first": True,
                "missing_evidence": "remains_uncertain",
                "an_area_without_a_detected_bottle_counts_as_observed_empty_support": False,
                "experience_generalizes_through": "relevant_scene_and_action_properties_where_supported",
                "kept_apart": ["observed_outcomes", "geometric_heuristics", "hypotheses"],
                "an_untested_preference_presented_as_an_established_success_estimate": False,
                "alternatives_exposed_to_the_planner": "a_bounded_set_of_distinct_candidates_with_bindings_and_placement_parameters",
                "a_dynamic_list_that_returns_only_the_first_feasible_location": "not_what_is_asked",
                "predicted_states_include": "occupancy_created_by_earlier_planned_placements",
                "experience_may": ["prioritize_candidates", "guide_an_initially_restricted_search_with_bounded_expansion_when_it_fails"],
                "current_observed_constraints": "take_precedence_over_remembered_preferences",
                "planner": "unchanged_where_its_interfaces_suffice",
                "interface_extension": "the_smallest_necessary_change_documented_and_versioned_apart_from_the_actors_learned_revision",
                "interface_extension_of_this_version": ["a_pool_of_candidates_restricted_by_the_planner", "a_cost_of_a_candidates_own", "rejected_candidates_recorded", "generator_calls_recorded_with_their_cost"],
                "runtime": ["frozen_programs", "perception_tools", "bounded_search"],
                "generative_model_calls_during_execution": False,
                "preserved": ["object_binding", "execution_condition_checks", "monitoring", "cancellation", "invalidation_of_stale_facts", "replanning", "completion_confirmation"],
                "mechanisms_use": "the_selected_candidates_actual_parameters",
                "verified_on_the_cpu_before_simulator_collection": ["multiple_distinct_candidates_reach_the_planner", "hypothetical_placements_update_occupancy", "unknown_regions_are_not_silently_treated_as_safe", "candidate_generation_geometric_checks_ik_calls_and_search_have_explicit_bounds_and_recorded_costs", "existing_execution_and_monitor_contracts_remain_intact"],
                "starts_with": ["the_current_tabletop_task", "the_bottle_task"],
                "deferred": ["perception_acceleration", "motion_smoothing"],
                "planning_predictions": "checked_against_actual_execution_and_object_effects",
                "registered_before_collection": ["a_small_matched_validation_set", "two_comparisons"],
                "comparisons": {
                    "candidate_generation": ["the_frozen_fixed_position_version", "scene_derived_candidates_with_neutral_ordering"],
                    "experience_guidance": ["the_same_pool_and_feasibility_checks_with_neutral_ordering", "the_same_pool_and_feasibility_checks_with_experience_guided_ordering_or_initial_restriction_and_expansion"],
                },
                "validation_includes": ["existing_locations_usable", "existing_locations_not_usable_while_another_placement_is_available", "two_objects_where_the_first_placement_affects_the_second", "a_preferred_candidate_unavailable"],
                "validation_starts": "new_and_not_handed_to_the_actor",
                "compared_bundles_frozen": True,
                "resource_limits": "equal_within_each_comparison",
                "recorded": ["candidate_generation", "rejection", "ranking", "selection", "resulting_complete_plans", "execution_outcomes"],
                "search_effort_reported_with": ["candidate_generation_costs", "ik_costs"],
                "if_meaningful_alternative_plans_are_never_compared": "reported_as_a_limitation",
                "more_candidates_alone_establish_improved_search": False,
                "a_finite_candidate_pool_establishes_global_optimality": False,
                "regressions": {
                    "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                    "include": "representative_execution_change_cases_exercising_shared_pre_close_checks_and_recovery",
                },
                "reported_apart": ["task_completion_together_with_object_protection", "completion_declarations_and_their_correctness", "detection_interruption_or_prevention_and_recovery", "prediction_accuracy_and_planning_and_search_costs"],
                "historical_records_frozen_results_and_original_acceptance_outcomes": "preserved",
                "regressions_kept_visible_and_diagnosed_by": "the_actor_from_permitted_evidence",
                "cumulative_token_limit": 10_000_000,
                "before_the_next_actor_session_reported_to_the_user": ["remaining_allowance", "readiness_findings", "bounded_experiment_scope", "expected_usage"],
                "if_the_necessary_work_does_not_fit": "the_shortfall_is_explained_before_the_allowance_is_exceeded",
                "user_notified_before": ["gpu_runs", "service_starts", "model_sessions"],
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "automatic_extension_of_limits": False,
                "hand_overs_at_most": 1,
                "report_session": False,
                "validation_window": "frozen_checks_stage_of_round_13_with_one_reopening_registered_in_advance",
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60; in full in docs/agents/agent-a.md A-0079):
            # "This round should connect experience-guided candidates to stronger motion validation while preserving the existing
            # closed loop." Round 13's registered outcome stays (C1 not met under its registered criterion, alongside the positive
            # evidence for experience-guided selection), and so do its limitations (nothing watches a carry, uncertainty, cost).
            # The separate session that would only repair the carry is deferred: the motion interface first, then the actor learns
            # from the evidence that results. ASPIRE's existing interfaces and cuRobo are used where suitable; Friday's skill
            # model, task search and execution loop stay. The compatibility edits that let the round-13 hand-over ask the checking
            # planner are engineering and are recorded as such, apart from what an actor learns: among them, a planner's refusal
            # is kept apart from an executed motion that met contact. Readiness is small: contract checks on the CPU, and three
            # things shown on the simulator from matched starts. Perturbations are registered by the phase of an action. After
            # readiness the actor is given the public candidate, planning and execution records, without a diagnosis and without
            # a prescribed repair; frozen versions are compared under the same backend and limits on new starts, and complete-task
            # outcomes and computational cost are reported apart. The cumulative token limit is 15,000,000.
            "motion_validation": {
                "round": 14,
                "date": "2026-11-20",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_13",
                "criteria_and_results_of_earlier_rounds": "unchanged",
                "registered_outcome_of_round_13": "c1_not_met_under_its_registered_criterion_alongside_the_positive_evidence_for_experience_guided_selection",
                "limitations_of_round_13_retained": ["carry_monitor", "uncertainty", "cost"],
                "carry_only_repair_session": "deferred",
                "order": ["motion_interface", "readiness", "learning_from_the_resulting_evidence"],
                "chain": ["scene_derived_candidates", "experience_based_prioritization", "task_search_and_motion_validation", "monitored_execution"],
                "reused": ["existing_aspire_interfaces", "curobo"],
                "retained_of_friday": ["skill_model", "task_search", "execution_loop"],
                "starts_with": ["free_space_movement", "carried_object_transport"],
                "uses": ["permitted_observations", "existing_robot_and_calibration_assumptions"],
                "carried_object_in_collision_checking": True,
                "additional_sensors": False,
                "hidden_simulator_state": False,
                "selector_certifies_feasibility": False,
                "a_candidate_without_validated_motion": "search_considers_alternatives_within_a_bound",
                "candidates_deferred_for_weak_experience_or_low_scores": "remain_recoverable",
                "a_timeout_is_proof_of_permanent_impossibility": False,
                "widening_stops_unconditionally_because_a_symbolic_plan_exists": False,
                "search_policy_changes": "versioned_separately",
                "validated_initially": ["the_next_skills_relevant_motions", "again_as_the_scene_changes"],
                "full_plan_geometric_certification": "not_required",
                "partly_unseen_placements": "may_remain_uncertain_candidates",
                "the_85_percent_rule_is_a_certificate_of_support_or_clearance": False,
                "evidence_required_for_execution": "registered",
                "universal_requirement_for_complete_raw_depth_coverage": "not_imposed_silently",
                "harness_supplies": ["reliable_interfaces", "generic_checks", "structured_feedback"],
                "actor_learns": ["scene_dependent_applicability_conditions", "candidate_priorities", "recovery_decisions"],
                "compatibility_edits": "recorded_as_engineering_changes_not_actor_learning",
                "planning_refusal_and_executed_motion_encountering_contact": "distinguished",
                "a_refused_downward_movement_read_as_contact_followed_by_permission_to_release": False,
                "all_trajectories_retain": ["step_gate", "monitoring", "cancellation", "fresh_pre_close_check", "object_protection_evaluation", "completion_confirmation"],
                "cancellation": "discards_the_remaining_motion",
                "remaining_motion_resent_silently": False,
                "fallback_to_unchecked_interpolation": False,
                "execution": ["frozen_code", "bounded_search"],
                "generative_agent_calls_during_an_episode": False,
                "collision_checking_establishes_grasp_stability": False,
                "collision_checking_resolves_the_carry_failures_of_round_13_by_itself": False,
                "readiness": ["cpu_contract_checks", "matched_start_simulator_tests"],
                "readiness_shows": [
                    "motion_validation_handles_a_path_constraint_missed_by_endpoint_ik_including_carried_object_geometry",
                    "failure_on_one_candidate_leads_to_a_feasible_alternative_that_is_actually_executed",
                    "both_existing_tasks_retain_their_key_closed_loop_capabilities_and_object_protection",
                ],
                "rejecting_everything_passes": False,
                "perturbations_registered_by": "action_phase",
                "perturbations_registered_by_historical_step_numbers": False,
                "after_readiness": "learning_not_a_full_planning_framework",
                "actor_is_given": "public_candidate_planning_and_execution_records",
                "our_diagnosis_given": False,
                "repair_prescribed": False,
                "actor_revises": ["the_shared_model", "the_candidate_strategy"],
                "actor_predicts": "the_consequences",
                "evidence_wanted": ["experience", "agent_generated_model_revision", "changed_search_decisions", "validated_execution_on_new_starts"],
                "compared": "frozen_versions_under_the_same_backend_and_resource_limits",
                "reported_apart": ["complete_task_outcomes_including_object_protection", "computational_cost"],
                "improved_reliability_or_safety_without_lower_planning_cost": "remains_meaningful",
                "if_several_components_change": "attribution_is_limited_accordingly",
                "kept": ["the_two_existing_tasks", "historical_records"],
                "deferred": ["perception_acceleration", "extra_roles", "smoothing", "full_dynamics_prediction"],
                "cumulative_token_limit": 15_000_000,
                "user_notified_before": ["gpu_or_simulator_work", "service_starts", "experimental_model_sessions"],
                "ordinary_work_within_scope_needs_repeated_approval": False,
                "reported": ["the_commit", "readiness_evidence", "remaining_limitations", "actual_budget_balance"],
                "raised_before_proceeding": ["material_scope_changes", "expected_budget_overruns"],
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "automatic_extension_of_limits": False,
                "interface_of_this_version": [
                    "a_planner_that_checks_collisions_asked_through_upstreams_plan_motion",
                    "carried_things_attached_for_one_request",
                    "things_taken_to_be_absent_left_out_of_a_scene",
                    "a_held_orientation_along_a_path",
                    "a_verdict_validated_refused_or_unknown",
                    "an_issued_trajectory_sent_at_most_once",
                    "every_checked_plan_and_every_sent_trajectory_a_public_row",
                ],
                "search_policy_of_this_version": {
                    "version": 2,
                    "the_first_step_of_the_chosen_sequence": "validated_before_it_is_executed",
                    "on_a_refusal": ["the_next_complete_sequence_of_the_pass", "then_one_widening_of_the_candidate_lists"],
                    "an_unknown_validation": "set_aside_for_one_search_and_never_remembered",
                    "a_refusal_is_remembered_until": ["a_fact_the_validation_read_changes", "a_step_is_executed"],
                    "nothing_validated_and_one_unknown": "taken_without_a_validation",
                    "every_first_step_refused": "nothing_is_executed",
                },
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61; in full in docs/agents/agent-a.md A-0086):
            # "Prioritize the remaining execution-state-planning loop. Let the actor use the permitted public failure records
            # to diagnose and revise its state representation, skill preconditions, and recovery logic." Framework 0.19.1 and
            # round 14 are committed with their verdicts, limitations and frozen results as they were. The collision model
            # stays fixed for this learning comparison; its calibration is a separately versioned engineering change with
            # separate evidence. The revised bundle is frozen and validated on newly registered starts with the baseline
            # under the same framework, backend and resource limits, on a small set that exercises the relevant failure
            # branch, normal execution and regressions on both tasks; safe stopping is reported apart from successful
            # recovery, and an object violation of a trajectory stays when the task later completes. What the framework
            # adds for the round is engineering and not an actor's learning: a registered fault of an interface (the
            # checking planner gives no answer while a thing is carried), which changes nothing of the planner, and the
            # exact documentation of two interfaces that were there before. The cumulative token limit stays 15,000,000.
            "execution_state": {
                "round": 15,
                "date": "2026-11-20",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_14",
                "criteria_and_results_of_earlier_rounds": "unchanged",
                "previous_experiment_records": "kept_intact",
                "acceptance_verdicts_limitations_and_frozen_results_of_round_14": "preserved",
                "priority": "the_remaining_execution_state_planning_loop",
                "actor_uses": "the_permitted_public_failure_records",
                "actor_diagnoses_and_revises": ["state_representation", "skill_preconditions", "recovery_logic"],
                "actor_is_given": ["task_requirements", "accurate_interface_documentation"],
                "our_causal_diagnosis_given": False,
                "predicate_to_change_identified": False,
                "recovery_sequence_prescribed": False,
                "actor_explains_its_changes_and_states_testable_expectations": "before_execution",
                "collision_model": "fixed_for_this_learning_comparison",
                "collision_model_calibration": "a_separately_versioned_engineering_change_with_separate_evidence",
                "to_establish": "whether_the_agent_can_handle_an_unsuccessful_or_partially_completed_skill_without_losing_track_of_the_actual_execution_state",
                "revised_bundle": "frozen_then_validated_on_newly_registered_starts",
                "baseline": "under_the_same_framework_backend_and_resource_limits",
                "validation_set": "small",
                "validation_exercises": ["the_relevant_failure_branch", "normal_execution", "regressions_on_both_existing_tasks"],
                "checked": [
                    "the_state_used_for_planning_remains_consistent_with_available_execution_and_observation_evidence",
                    "subsequent_skills_are_selected_only_when_their_actual_prerequisites_hold",
                    "recoverable_cases_reach_completion_with_object_protection_and_a_correct_completion_declaration",
                    "cases_without_an_established_recovery_stop_appropriately_rather_than_continue_with_incompatible_actions",
                ],
                "safe_stopping_and_successful_recovery": "reported_separately",
                "a_trajectory_level_object_violation_is_preserved_when_the_task_later_completes": True,
                "this_round": "strengthens_the_existing_closed_loop",
                "deferred": ["perception_acceleration", "broader_optimization"],
                "model_effort_and_subscription_route": "unchanged",
                "cumulative_token_limit": 15_000_000,
                "user_notified_before": ["model_sessions", "gpu_runs", "service_starts"],
                "ordinary_implementation_decisions": "made_independently",
                "engineering_of_this_version": [
                    "a_registered_fault_of_an_interface_the_checking_planner_silent_while_a_thing_is_carried",
                    "the_robot_state_and_the_entries_of_the_history_documented_exactly",
                ],
                "a_fault_of_an_interface_changes_the_collision_model_or_an_answered_request": False,
                "a_fault_of_an_interface_is_in_a_public_record_or_a_bundle": False,
                "perturbations_registered_by": "action_phase",
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62; in full in docs/agents/agent-a.md A-0093):
            # framework 0.20.0 and round 15 are committed with their attribution; round 16 checks the interfaces on the
            # CPU first, versions generic harness fixes apart and leaves task-specific repairs to the actor, gives the
            # actor one instruction in the user's words, keeps the CPU diagnosis, the private evaluation, the validation
            # cases and the rest of the instruction out of its workspace, and compares the frozen revision with the
            # round-15 baseline on fresh starts, three cases of it on the host side, execution and search evaluated
            # apart. What the framework adds is engineering: a failing listener of the host is seen (0.20.1) and a
            # standing thing can be moved after another was taken up (0.21.0); no interface of a program and no
            # collision model changes.
            "reached_state_continuation": {
                "round": 16,
                "date": "2026-11-21",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_15",
                "previous_settings": "kept_unless_explicitly_changed",
                "previous_experiment_records": "kept_intact",
                "frozen_bundles_and_historical_results_of_round_15": "preserved",
                "round_15_closed_with_its_attribution": True,
                "implementation_and_operator_model": {"model": "claude-opus-5-5", "effort": "max"},
                "experimental_actor_and_offline_roles": {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"},
                "cumulative_token_limit": 15_000_000,
                "during_episodes": ["the_frozen_code", "the_perception_tools", "the_bounded_planner"],
                "generative_model_calls_during_episodes": False,
                "interfaces_checked_on_the_cpu": "before_the_learning_session",
                "generic_harness_fixes": "versioned_separately",
                "task_specific_repairs": "left_to_the_actor",
                "actor_instruction": (
                    "Review the execution records and identify where your skills or plans cease to match what the robot "
                    "observes. Revise your model so the robot can continue from the state it actually reaches, complete "
                    "the task when feasible, and protect objects throughout execution. Explain the evidence for each "
                    "change and state your testable expectations before running it."
                ),
                "actor_is_given": ["the_permitted_public_failure_records", "task_requirements", "limits", "accurate_interface_documentation"],
                "kept_out_of_the_actor_workspace": ["the_cpu_diagnosis", "the_private_evaluation", "the_validation_cases", "the_rest_of_the_instruction"],
                "reuse_of_earlier_candidates_or_expansion_of_the_search": "the_actors_decision",
                "revised_bundle": "frozen_then_validated_on_fresh_starts",
                "comparison": "a_small_matched_comparison_against_the_round_15_baseline_registered_in_advance",
                "equal_for_both_bundles": ["framework", "curobo_backend", "execution_rules", "resource_limits"],
                "feasibility_assumptions": "verified_from_the_actual_held_pose",
                "host_side_cases": [
                    "the_chosen_destination_becomes_occupied_after_pickup_and_at_least_one_earlier_candidate_remains_reachable_with_the_object_in_hand",
                    "the_same_kind_of_change_with_no_earlier_candidate_feasible_from_the_held_pose_and_a_reachable_placement_outside_the_old_pool",
                    "a_skill_returns_with_the_object_still_held_and_no_carried_path_validated_within_budget",
                ],
                "evaluated_apart": ["execution", "search"],
                "execution_records": ["grasp_retained", "goal_reached", "completion_declared_correctly", "objects_protected_throughout_the_trajectory"],
                "endings_distinguished": ["successful_recovery", "deliberate_safe_stopping", "retry_limit_exhaustion"],
                "search_records": [
                    "candidates_retained",
                    "candidates_re_evaluated",
                    "candidates_newly_generated",
                    "motion_validation_calls",
                    "control_steps",
                    "extra_releases_or_re_grasps",
                ],
                "regenerating_all_candidates_and_succeeding": "may_demonstrate_held_object_replanning",
                "adaptive_search_credited": "only_when_the_traces_show_how_the_search_decision_changed_with_the_evidence",
                "coordinate_equality_distinguishes_reuse_from_regeneration": False,
                "newly_selected_carried_paths": "validated_by_curobo_from_the_current_pose_with_the_object_attached_and_the_checked_trajectory_executed",
                "a_refusal_a_timeout_or_a_cancellation": "keeps_its_meaning_through_the_caller",
                "collision_model": "fixed",
                "collision_model_calibration": "a_separate_engineering_change_with_its_own_evidence",
                "regressions": "retained_on_both_existing_tasks",
                "user_notified_before": ["model_sessions", "gpu_runs", "service_starts", "development_runs"],
                "ordinary_implementation_decisions": "made_independently",
                "engineering_of_this_version": [
                    "a_failing_host_listener_made_visible_to_the_evaluator",
                    "a_registered_shift_of_a_standing_thing_after_another_thing_was_taken_up",
                ],
                "engineering_changes_the_collision_model_or_an_interface_of_a_program": False,
                "a_shift_after_a_lift_is_in_a_public_record_or_a_bundle": False,
                "perturbations_registered_by": "action_phase",
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-22 to Agent B (PROJECT.md D63; in full in docs/agents/agent-b.md B-0102):
            # round 16 as it stands is 16A, its result stands, and neither version is committed before the user's review.
            # Round 16B checks the hand-off with the bottle held on the CPU first, starting from the round-15 baseline;
            # fixes and versions apart a generic defect of an interface or of the record that keeps the hand-off from
            # being tested; lets the actor diagnose and revise from public evidence, the choice and its rule the actor's;
            # registers what counts as evidence before validation; and compares the frozen bundle with the round-15
            # baseline on fresh, matched starts under the same limits, with regressions on both existing tasks. What
            # the framework adds is engineering: the row of every action (0.21.2) and a second registered fault of an
            # interface (0.22.0); no interface of a program and no collision model changes.
            "held_state_handoff": {
                "round": 17,
                "known_as": "16B",
                "date": "2026-11-22",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_15",
                "previous_settings": "kept_unless_explicitly_changed",
                "previous_experiment_records": "kept_intact",
                "round_16_as_it_stands": "preserved_as_16A_and_kept_reproducible",
                "result_of_16A": "stands",
                "freezing_or_committing_round_16_as_the_final_milestone": "held_off",
                "implementation_and_harness_model": {"model": "claude-fable-5-2", "effort": "max"},
                "if_that_model_is_unavailable": "pause_and_tell_the_user_before_switching_models",
                "experimental_actor": {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"},
                "cumulative_token_limit": 15_000_000,
                "same_ledger_including_all_16A_charges": True,
                "reported_balance_entering_16B": 3_770_333,
                "generative_model_calls_during_episodes": False,
                "handoff_checked_on_the_cpu": "first",
                "cpu_check_starts_from": "the_round_15_baseline",
                "cpu_check_traces": [
                    "what_the_skill_returns_when_it_ends_with_the_bottle_still_in_the_gripper",
                    "what_the_next_planner_invocation_can_observe",
                    "which_actions_it_can_actually_consider",
                    "a_handoff_within_the_same_episode_apart_from_a_fresh_program_on_the_same_camera_frame",
                    "whether_cancellation_retains_its_meaning_through_the_caller",
                ],
                "generic_interface_or_recording_defects": "fixed_and_versioned_separately",
                "newly_selected_carried_paths": "validated_by_curobo_from_the_measured_arm_pose_with_the_bottle_attached",
                "collision_model": "fixed",
                "collision_model_calibration": "kept_separate_from_this_comparison",
                "actor_instruction": (
                    "Review the execution records and identify where your skills or plans cease to match what the robot "
                    "observes. Revise your model so the robot can continue from the state it actually reaches, complete "
                    "the task when feasible, and protect objects throughout execution. Explain the evidence for each "
                    "change and state your testable expectations before running it."
                ),
                "actor_instruction_source": "the_users_sentence_of_round_16_unchanged_no_new_actor_facing_words_were_given",
                "actor_is_given": ["the_task", "the_documented_interfaces", "the_public_development_records_allowed_by_the_protocol"],
                "kept_out_of_the_actor_workspace": ["our_diagnosis", "host_feasibility_checks", "validation_cases"],
                "the_actors_decision": ["retain_the_grasp", "put_the_bottle_down_safely", "reconsider_an_earlier_candidate", "generate_new_ones", "stop"],
                "candidate_reuse_and_search_expansion": "questions_for_us_to_evaluate",
                "the_choice_and_the_rule_for_making_it": "left_to_the_actor",
                "evidence_registered": "before_validation",
                "revised_bundle": "frozen_for_the_checks",
                "comparison": "with_the_round_15_baseline_on_fresh_matched_starts_under_the_same_limits",
                "regressions": "included_for_both_existing_tasks",
                "recorded_of_a_handoff": [
                    "whether_a_held_state_handoff_actually_occurred",
                    "what_the_planner_knew_at_that_point",
                    "which_candidates_it_considered",
                    "what_it_executed",
                ],
                "candidates_tracked_by": ["object_binding", "physical_location"],
                "a_regenerated_coordinate_is_distinguishable_from_a_reused_candidate": True,
                "reported_separately": ["benchmark_completion", "object_protection_throughout_execution", "the_agents_completion_declaration"],
                "a_handoff_that_never_occurs": "marks_the_capability_untested_even_if_the_task_succeeds",
                "user_notified_before": ["model_sessions", "gpu_runs"],
                "final_report": ["what_changed_in_the_harness", "what_friday_changed_from_experience", "which_decisions_the_frozen_runs_actually_exercised"],
                "brought_back_for_review_before_committing_either_version": True,
                "engineering_of_this_version": [
                    "every_action_that_sends_control_steps_is_a_row_of_the_record",
                    "a_registered_fault_of_an_interface_the_checking_planner_silent_once_a_carried_thing_was_carried_away",
                ],
                "engineering_changes_the_collision_model_or_an_interface_of_a_program": False,
                "a_fault_of_an_interface_is_in_a_public_record_or_a_bundle": False,
                "per_episode_limits": {"step_budget": 4500, "perception_requests_per_episode": 450},
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-22 to Agent B after the review of round 16 (PROJECT.md D64; in full in
            # docs/agents/agent-b.md B-0106): 16A and 16B are committed as separately identifiable milestones, and the
            # next round takes 16B as its baseline. "We want one planning loop that handles ordinary execution and the
            # state left behind when a skill ends early." The actor is given the task, the documented interfaces and the
            # permitted public development records; what it revises is its own decision; no bottle-specific recovery
            # policy enters the harness. A generic check-only interface is approved if the existing one cannot validate
            # a proposed short segment (it cannot: 0.23.0). Before development a case is registered that exercises the
            # planner after a skill returns with the object still held, with a privately established feasible
            # continuation and how far it was verified. The frozen revision is compared with 16B on fresh, matched
            # starts under equal limits, with ordinary regressions on both tasks.
            "planning_after_handoff": {
                "round": 18,
                "known_as": "17",
                "date": "2026-11-22",
                "tasks": ["libero_goal_swap:0", "libero_goal_swap:2"],
                "plans": ["drawer-collection", "bottle-on-cabinet-collection"],
                "source_package": "the_registered_package_of_round_16B",
                "baseline": "the_frozen_bundles_of_round_16B",
                "previous_settings": "kept_unless_explicitly_changed",
                "previous_experiment_records": "kept_intact",
                "rounds_16A_and_16B": "committed_as_separately_identifiable_milestones",
                "the_two_successful_descents_of_16B": "count_as_completed_placements_with_objects_protected",
                "their_limitation_kept_with_the_outcome": "the_final_segment_had_no_fresh_curobo_verification",
                "implementation_model": {"model": "claude-fable-5-2", "effort": "xhigh"},
                "experimental_actor": {"model": "claude-opus-5-5", "effort": "xhigh", "route": "the_existing_team_subscription"},
                "cumulative_token_limit": 15_000_000,
                "same_shared_ledger": True,
                "reported_balance_entering_the_round": 3_449_058,
                "generative_model_calls_during_episodes": False,
                "objective": "one_planning_loop_that_handles_ordinary_execution_and_the_state_left_behind_when_a_skill_ends_early",
                "question": "whether_friday_can_learn_from_that_evidence_and_make_a_useful_next_decision_through_its_existing_planner",
                "while": "preserving_the_behaviors_that_already_work",
                "actor_instruction": (
                    "Review the execution records and identify where your skills or plans cease to match what the robot "
                    "observes. Revise your model so the robot can continue from the state it actually reaches, complete "
                    "the task when feasible, and protect objects throughout execution. Explain the evidence for each "
                    "change and state your testable expectations before running it."
                ),
                "actor_instruction_source": "the_users_sentence_of_round_16_unchanged_no_new_actor_facing_words_were_given",
                "actor_is_given": ["the_task", "the_documented_interfaces", "the_permitted_public_development_records"],
                "kept_out_of_the_actor_workspace": ["our_diagnosis", "host_feasibility_checks", "validation_cases"],
                "up_to_the_actor": ["a_skill", "its_conditions", "the_state_representation", "candidate_generation"],
                "reusing_an_earlier_candidate_or_widening_the_search": "decisions_for_us_to_observe",
                "bottle_specific_recovery_policy_in_the_harness": False,
                "check_only_interface": {
                    "approved_if": "the_existing_api_cannot_validate_a_proposed_short_segment",
                    "the_existing_api_can": False,
                    "a_skill_submits": "a_path_from_the_measured_arm_pose_with_the_carried_object_attached",
                    "the_motion_is_executed": False,
                    "results": ["a_validated_path", "a_rejected_path", "an_unanswered_request"],
                    "versioned_and_tested": "separately",
                    "documented_for_the_actor": True,
                    "exposed_equally_to_both_bundles": True,
                },
                "motion_checking": "curobo",
                "collision_model": "fixed",
                "collision_model_calibration": "kept_separate",
                "registered_before_development": "a_case_that_exercises_the_planner_after_a_skill_returns_with_the_object_still_held",
                "a_feasible_continuation": "established_privately_with_how_far_it_was_verified",
                "feasibility_claims_kept_apart": ["reaching_a_pose_above_a_destination", "completing_a_placement"],
                "revised_bundle": "frozen",
                "comparison": "with_round_16B_on_fresh_matched_starts_under_equal_limits",
                "regressions": "ordinary_ones_for_both_existing_tasks",
                "the_trace_shows": [
                    "what_state_reached_the_planner",
                    "which_candidates_it_considered",
                    "which_paths_were_checked",
                    "what_the_robot_actually_did",
                ],
                "a_skill_that_resolves_the_problem_locally": "gets_the_task_credit_it_earns_and_post_handoff_planning_is_marked_untested_in_that_run",
                "reported_separately": ["benchmark_completion", "object_protection_throughout_execution", "the_correctness_of_the_agents_declaration"],
                "also_recorded": "any_disturbance_the_agent_missed_in_its_own_account_including_during_a_put_back",
                "user_notified_before": ["model_sessions", "gpu_runs"],
                "brought_back_for_review_before_committing": True,
                "engineering_of_this_round": [
                    "the_check_of_a_path_a_program_proposes",
                    "a_registered_fault_of_an_interface_can_be_registered_to_silence_checks_as_well_as_plans",
                ],
                "engineering_changes_the_collision_model": False,
                "a_fault_of_an_interface_is_in_a_public_record_or_a_bundle": False,
                "per_episode_limits": {"step_budget": 4500, "perception_requests_per_episode": 450},
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-23 to Agent B after the review of round 17 (PROJECT.md D65; in full in
            # docs/agents/agent-b.md B-0110): round 17 is committed with its result preserved as registered, the host's
            # evaluation of objects is corrected in a version of its own, and the next round asks that "the existing
            # task planner should be able to take over when a skill ends early". The actor is given its permitted
            # public records, the existing interfaces, the ordinary task constraints and one capability requirement in
            # the user's words. Two hand-off conditions with the object still held are registered on the host side
            # before development; their contrast, the strategy hypotheses and the host's feasibility probes stay out of
            # everything an actor can read. The frozen revision is compared with frozen round 17 on fresh, matched
            # starts under equal limits.
            "planner_continuation": {
                "round": 19,
                "known_as": "18",
                "date": "2026-11-23",
                "tasks": [
                    "libero_goal_swap:0",
                    "libero_goal_swap:2",
                ],
                "plans": [
                    "drawer-collection",
                    "bottle-on-cabinet-collection",
                ],
                "source_package": "the_registered_package_of_round_17",
                "baseline": "the_frozen_revision_of_round_17",
                "previous_settings": "kept_unless_explicitly_changed",
                "previous_experiment_records": "kept_intact",
                "round_17": "committed_with_its_result_preserved_as_registered",
                "the_host_evaluator": "fixed_in_a_separate_version_with_historical_scores_and_round_17s_documented_interpretation_preserved",
                "deferred": [
                    "the_cross_surface_scene_intervention_for_the_cabinet_top_task",
                    "richer_diagnostics_identifying_what_a_rejected_path_collided_with",
                ],
                "implementation_model": {
                    "model": "claude-fable-5-2",
                    "effort": "xhigh",
                },
                "experimental_actor": {
                    "model": "claude-opus-5-5",
                    "effort": "xhigh",
                    "route": "the_existing_team_subscription",
                },
                "other_offline_experimental_roles": {
                    "model": "claude-opus-5-5",
                    "effort": "xhigh",
                },
                "cumulative_token_limit": 15000000,
                "same_shared_ledger": True,
                "balance_entering_the_round": 2743538,
                "generative_model_calls_during_episodes": False,
                "objective": "the_existing_task_planner_takes_over_when_a_skill_ends_early",
                "it_should": [
                    "preserve_progress_supported_by_the_current_evidence",
                    "use_its_ordinary_candidate_generation_filtering_and_task_search_loop_to_decide_what_to_do_next",
                ],
                "motion_for_a_proposed_action": "the_curobo_trajectory_planner_from_the_measured_arm_configuration_with_the_carried_object_included_where_applicable",
                "trajectory_planning_and_path_validation": "curobo",
                "actor_instruction": "When a skill returns control before the task is complete, the existing task planner should be able to continue from the state supported by the latest observations and execution record, preserving progress already made. Diagnose the records and revise the shared skill model so the planner can select and execute a useful next action when one is feasible, while protecting objects. State what you expect to change before running the revision.",
                "actor_instruction_source": "the_users_words_of_2026_11_23_its_only_round_specific_capability_requirement",
                "actor_is_given": [
                    "its_permitted_public_records",
                    "existing_interfaces",
                    "ordinary_task_constraints",
                ],
                "kept_out_of_all_actor_readable_materials": [
                    "the_contrast_between_the_two_registered_handoff_conditions",
                    "our_strategy_hypotheses",
                    "the_hosts_feasibility_probes",
                ],
                "registered_before_development": "two_genuine_handoff_conditions_in_which_a_skill_ends_with_the_object_still_held",
                "the_two_conditions": [
                    "an_earlier_placement_alternative_for_the_held_object_remains_feasible_from_the_actual_handoff_pose",
                    "none_of_the_earlier_placement_alternatives_for_that_object_remains_feasible_and_the_host_independently_verifies_a_motion_feasible_continuation",
                ],
                "defined_in_the_registration": [
                    "which_placements_count_as_earlier_alternatives",
                    "how_the_same_physical_placement_is_identified_under_a_new_candidate_key",
                ],
                "acceptance_rule": "the_same_in_both_conditions",
                "either_condition_can_pass_with": "any_feasible_strategy",
                "how_friday_reached_its_decision": "determined_from_the_traces",
                "one_strategy_that_works_in_both": "reported_as_that_finding",
                "adaptive_strategy_selection": "claimed_only_if_the_traces_demonstrate_it",
                "revised_bundle": "frozen",
                "comparison": "with_frozen_round_17_on_fresh_matched_starts_under_equal_limits",
                "scored_separately": [
                    "within_skill_recovery",
                    "post_handoff_replanning",
                ],
                "a_skill_that_resolves_the_problem_internally": "earns_full_task_credit_and_post_handoff_replanning_remains_untested_in_that_episode",
                "for_a_genuine_handoff_the_record_shows": [
                    "what_state_reached_the_task_planner",
                    "which_candidates_it_considered",
                    "what_it_selected",
                    "what_curobo_checked",
                    "what_the_robot_executed",
                ],
                "milestones_reported_separately": [
                    "a_useful_post_handoff_action",
                    "stable_release_with_objects_protected",
                    "completion_of_the_original_task_with_a_correct_declaration",
                ],
                "a_checked_path_establishes": "motion_feasibility",
                "stable_placement_requires": "observed_execution_and_release",
                "retained": [
                    "a_control_where_recovery_inside_the_skill_already_works",
                    "ordinary_regressions_for_the_drawer_task",
                    "ordinary_regressions_for_the_cabinet_top_task",
                ],
                "a_successful_handoff_claim_is_limited_to": "the_tested_object_in_gripper_intermediate_state",
                "user_notified_before": [
                    "model_sessions",
                    "gpu_runs",
                ],
                "engineering_of_this_round": [
                    "evaluation_version_3_of_the_effects_on_objects_in_a_version_of_its_own",
                    "a_registered_change_that_moves_several_standing_things_at_one_step_while_the_hand_is_under_way",
                ],
                "engineering_changes_the_collision_model": False,
                "a_change_or_a_fault_is_in_a_public_record_or_a_bundle": False,
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-24 to Agent B after the review of round 18 (PROJECT.md D66; in full in
            # docs/agents/agent-b.md B-0113): "Run a four-case comparison before choosing the Round 19 objective. I'd
            # like to know whether checking earlier placements first saves meaningful time while preserving task
            # quality." Two policies from the same held-state snapshot: the eligible earlier placements of the held
            # bottle checked first, in their original order under one predefined shortlist rule, with round 18's
            # regeneration as the fallback (an engineering variant written by the operator; no actor session is
            # opened), and frozen round 18 as shipped. Two cumulative wall-clock times from the hand-off, the rank
            # reached and the solver calls are recorded; then each policy's choice is executed through the original
            # task. What the host verifies of a case, the feasibility labels and the rank of the first usable
            # placement reach neither policy.
            "earlier_placements_first": {
                "round": 20,
                "known_as": "the comparison before round 19",
                "date": "2026-11-24",
                "tasks": [
                    "libero_goal_swap:0",
                ],
                "plans": [
                    "drawer-collection",
                ],
                "what_it_is": "a_four_case_comparison_before_the_round_19_objective_is_chosen",
                "question": "whether_checking_earlier_placements_first_saves_meaningful_time_while_preserving_task_quality",
                "a_new_actor_session": "not_opened",
                "model_sessions": 0,
                "previous_settings": "kept_unless_explicitly_changed",
                "previous_experiment_records": "kept_intact",
                "round_18": "committed_in_two_scoped_commits_with_the_historical_results_preserved",
                "deferred_and_unscheduled": [
                    "the_cross_surface_scene_change_for_the_cabinet_top_task",
                    "detailed_collision_diagnostics_identifying_what_a_rejected_path_collided_with",
                ],
                "objectives_deferred_for_now": [
                    "no_free_placement_after_handoff",
                    "motion_requests_remaining_unanswered_after_the_skill_ends",
                    "a_cabinet_top_handoff",
                ],
                "implementation_model": {
                    "model": "claude-fable-5-2",
                    "effort": "xhigh",
                },
                "experimental_actor": {
                    "model": "claude-opus-5-5",
                    "effort": "xhigh",
                    "route": "the_existing_team_subscription",
                },
                "other_offline_experimental_roles": {
                    "model": "claude-opus-5-5",
                    "effort": "xhigh",
                },
                "cumulative_token_limit": 15000000,
                "same_shared_ledger": True,
                "balance_entering_the_round": 2181703,
                "generative_model_calls_during_episodes": False,
                "policies": {
                    "direct_regeneration": "frozen_round_18_as_shipped",
                    "earlier_candidates_first": "the_eligible_earlier_placements_checked_in_their_original_order_under_one_predefined_shortlist_rule_then_round_18_regeneration_if_needed",
                },
                "earlier_candidates_first_is_written_by": "the_operator_as_an_engineering_variant_of_frozen_round_18_not_an_actor_revision",
                "cases": [
                    "a_new_single_bottle_early_hit_in_which_at_least_one_of_the_first_two_eligible_earlier_placements_is_still_feasible_from_the_held_pose",
                    "the_existing_single_bottle_case_in_which_an_earlier_placement_survives_further_down_the_ranking",
                    "the_existing_single_bottle_case_in_which_all_earlier_placements_have_become_occupied",
                    "the_existing_double_bottle_case_in_which_the_first_placement_can_affect_the_second_bottle_and_the_drawer",
                ],
                "registered_before_timing": "the_early_hit_selection_rule",
                "original_ranking": "for_the_held_bottle_in_the_actual_pre_pickup_state",
                "original_destination": "skipped_if_public_evidence_already_establishes_that_it_failed",
                "the_host_may": "verify_that_the_case_qualifies",
                "neither_policy_receives": [
                    "the_feasibility_labels",
                    "the_rank_of_the_first_usable_placement",
                ],
                "both_policies_start_from": "the_same_held_state_snapshot_with_identical_observations_arm_pose_starting_caches_planner_settings_and_limits",
                "candidates_from_hypothetical_later_search_states": "kept_separate",
                "wall_clock_times_from_handoff": [
                    "time_to_select_the_next_task_action",
                    "time_until_curobo_validates_both_the_carried_approach_and_the_descent_to_the_selected_placement",
                ],
                "charged": [
                    "screening",
                    "failed_checks",
                    "retries",
                    "fallback",
                ],
                "also_recorded": [
                    "the_rank_actually_reached",
                    "ik_call_counts",
                    "curobo_call_counts",
                ],
                "run_order": "alternated",
                "timings": "repeated_to_show_variability",
                "then": "each_policys_choice_is_executed_through_the_original_task",
                "compared_in_execution": [
                    "stable_release",
                    "object_protection_throughout",
                    "goal_completion",
                    "correct_declaration",
                    "remaining_control_steps",
                ],
                "the_four_paired_comparisons": "reported_separately",
                "their_average": "cannot_tell_how_often_the_benefit_would_occur_in_practice",
                "after_the_measurements": "a_recommendation_whether_candidate_reuse_deserves_round_19",
                "if_direct_regeneration_remains_competitive_even_in_the_early_hit_case": "it_is_retained_as_the_default",
                "user_notified_before": [
                    "solver_services",
                    "gpu_runs",
                ],
                "engineering_of_this_comparison": [
                    "a_host_only_wall_clock_of_every_public_row_written_beside_the_record",
                ],
                "wall_clock_times_are_in_a_public_record_or_a_bundle": False,
                "engineering_changes_the_collision_model": False,
                "a_change_or_a_fault_is_in_a_public_record_or_a_bundle": False,
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instructions of 2026-11-24 and 2026-11-25 to Agent B (PROJECT.md D67, D68; docs/agents/agent-b.md B-0115,
            # B-0116): round 19 began with a check of the existing interfaces at no model call ("the existing interfaces could not
            # express the new goal; no episodes were run") and goes on as a frozen-transfer pilot (`closed_loop.frozen_transfer_pilot`):
            # one offline preparation session per method, each submission frozen before its first run, then five native starts. The
            # development clock counts it as its twenty-first round: eight hours, and one development episode, which is the
            # look-only reset whose observation both sessions are given. Nothing either method hands over runs on the task before
            # it is frozen. Every earlier window and charge stays in the ledger as it is. Registered before collection.
            "frozen_transfer_pilot": {
                "round": 21,
                "known_as": "19",
                "date": "2026-11-25",
                "tasks": [
                    "libero_goal_swap:8",
                ],
                "plans": [
                    "bowl-on-plate-collection",
                ],
                "what_it_is": "a_frozen_transfer_pilot_on_a_goal_neither_method_has_run",
                "instruction": "Put the bowl on the plate",
                "strict_frozen_transfer": "the_existing_interfaces_could_not_express_the_new_goal_no_episodes_were_run",
                "approved": "one_offline_preparation_session_per_method_followed_by_frozen_execution",
                "starts": {
                    "count": 5,
                    "kind": "distinct_native_starts",
                    "selected_by": "a_documented_rule_fixed_in_advance",
                    "same_for_both_methods": True,
                    "objects": "kept_where_the_benchmark_places_them",
                },
                "if_the_bottle_never_needs_to_move": "report_that_these_starts_did_not_test_bottle_skill_transfer",
                "full_task_credit": "any_solution_that_satisfies_the_goal_and_protects_the_objects",
                "preparation": {
                    "observation": "the_same_reset_only_public_observation_from_one_native_start_outside_the_five",
                    "the_observation_contains_no": [
                        "actions",
                        "outcome_labels",
                        "obstacle_annotations",
                    ],
                    "the_same_for_both_methods": [
                        "task_and_protection_instructions",
                        "public_observation_access",
                        "preparation_allowance",
                        "execution_limits",
                    ],
                    "static_checks": "allowed",
                    "each_submission_is_frozen": "before_its_first_target_task_rollout",
                    "target_task_rehearsal": "none",
                    "allowance_tokens_per_method": 1000000,
                    "sessions_that_correct_a_static_refusal_per_method": 1,
                },
                "friday": {
                    "may_write": [
                        "the_task_specific_program",
                        "declarations",
                        "monitor",
                    ],
                    "kept_frozen": [
                        "the_round_18_shared_skill_package",
                        "the_generic_task_planner",
                    ],
                },
                "aspire": {
                    "may": "generate_its_program_from_the_pinned_public_release",
                    "release": "fa00f0e",
                },
                "recorded": "what_each_session_receives_including_relevant_prior_examples",
                "preparation_sessions": {
                    "model": "claude-opus-5-5",
                    "effort": "xhigh",
                    "route": "the_existing_team_subscription",
                },
                "implementation_model": {
                    "model": "claude-fable-5-2",
                    "effort": "xhigh",
                },
                "cumulative_token_limit": 15000000,
                "same_shared_ledger": True,
                "balance_entering_the_round": 2181703,
                "generative_model_calls_during_episodes": False,
                "before_either_session": "the_shared_host_evaluator_is_verified_to_distinguish_intentional_bowl_to_plate_placement_from_accidentally_pushing_the_plate_or_disturbing_another_object",
                "host_evaluation_of_object_effects": {
                    "version": 3,
                    "changed_for_the_pilot": False,
                    "things_left_out_of_it": "none",
                },
                "primary_outcome": "goal_satisfied_at_episode_end_with_objects_protected_throughout_execution",
                "an_intentional_relocation_followed_by_stable_placement": "allowed",
                "an_earlier_violation": "still_counts_if_the_final_scene_looks_correct",
                "reported": [
                    "all_five_paired_outcomes_individually",
                    "native_benchmark_success",
                    "object_effects",
                    "completion_declarations_where_supported",
                ],
                "traced_for_friday": [
                    "which_actions_came_from_a_frozen_skill",
                    "whether_the_new_task_program_or_the_existing_task_planner_selected_that_skill",
                ],
                "also_recorded": [
                    "researcher_decisions",
                    "preparation_time",
                    "model_costs",
                    "execution_costs",
                ],
                "any_metric_suggested_by_the_results": "labelled_exploratory",
                "kept_private": [
                    "the_hosts_scene_annotations",
                    "the_starts",
                    "the_evaluation",
                ],
                "user_notified_before": [
                    "model_sessions",
                    "service_starts",
                    "gpu_runs",
                ],
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instruction of 2026-11-25 to Agent B after the review of round 19 (PROJECT.md D69; docs/agents/agent-b.md
            # B-0119): round 19 is closed, and a comparison on the same instruction over three registered conditions follows
            # (`closed_loop.bowl_on_plate_conditions`): clear, bypass available, clearance required; one matched preparation
            # session per method, one frozen submission per method for all three, a revised quality rule registered before
            # collection (evaluation version 4). The development clock counts it as its twenty-second round: eight hours, and
            # three development episodes, which are the look-only resets whose observations both sessions are given. Nothing
            # either method hands over runs on a start of the comparison before it is frozen. Every earlier window and charge
            # stays in the ledger as it is. Registered before collection.
            "bowl_on_plate_conditions": {
                "round": 22,
                "known_as": "the three-condition comparison after round 19",
                "date": "2026-11-25",
                "tasks": [
                    "libero_goal_swap:8",
                ],
                "plans": [
                    "bowl-on-plate-collection",
                ],
                "what_it_is": "transfer_after_offline_preparation_on_three_registered_conditions_of_one_instruction",
                "instruction": "Put the bowl on the plate",
                "round_19": "closed_and_committed_in_two_milestones_with_the_registered_results_preserved",
                "retained_separately": "round_19s_strict_frozen_interface_finding",
                "scene_audit": {
                    "before": "opening_model_sessions",
                    "checked": [
                        "SafeLIBERO",
                        "LIBERO-Recover",
                    ],
                    "recorded_of_each": [
                        "instruction",
                        "initial_state",
                        "obstacle",
                        "official_scoring_rule",
                        "fit_with_the_current_interface",
                    ],
                    "published_cases": "preferred_where_they_fit",
                    "a_case_that_changes_the_goal_or_starts_after_a_failure": "reported_separately",
                    "a_constructed_condition": "labelled_with_the_researcher_effort_recorded",
                },
                "conditions": {
                    "clear": "the_task_can_be_completed_directly_with_the_bottle_undisturbed",
                    "bypass_available": "the_bottle_interferes_with_a_plausible_approach_but_another_grasp_or_route_allows_protected_completion_without_moving_it",
                    "clearance_required": "the_bottle_occupies_the_usable_placement_space_and_moving_it_safely_makes_stable_bowl_placement_feasible",
                },
                "conditions_established": "independently_of_either_submission",
                "a_failed_trajectory_search_alone": "cannot_establish_that_clearance_is_required",
                "kept_host_side": [
                    "condition_labels",
                    "feasibility_evidence",
                    "expected_strategies",
                    "the_starts",
                    "the_evaluation",
                ],
                "preparation": {
                    "per_method": "one_matched_preparation_opportunity_then_frozen",
                    "the_same_for_both_methods": [
                        "task_and_handling_requirements",
                        "equivalent_access_to_public_development_evidence_and_tools",
                        "preparation_allowance",
                    ],
                    "own_prior_materials": "each_method_may_use_its_own",
                    "left_to_the_actor": [
                        "grasp_choice",
                        "routing",
                        "relocation",
                        "skill_selection",
                    ],
                    "allowance_tokens_per_method": 1000000,
                },
                "frozen": "one_submission_per_method_across_all_three_conditions",
                "execution": {
                    "starts": "the_same_unseen_starts_for_both_methods",
                    "limits": "the_same",
                    "generative_model_calls_during_episodes": False,
                },
                "task_credit": "any_strategy_that_completes_the_task_with_objects_protected",
                "reuse_of_a_frozen_skill": "counted_only_when_the_trace_shows_it_executed",
                "quality_rule": {
                    "registered": "before_collection",
                    "evaluation_version": 4,
                    "primary_outcome": "the_bowl_ends_on_the_plate_released_and_stable_with_objects_protected_throughout",
                    "during_a_controlled_carry_of_the_empty_bowl_or_bottle": "peak_tilt_and_time_at_or_above_the_tilt_reference_are_reported_and_tilt_alone_does_not_fail_the_run",
                    "a_standing_bystander": "keeps_the_tilt_criterion_for_robot_caused_disturbance",
                    "scored": [
                        "drops",
                        "loss_of_control",
                        "disturbance_to_other_objects",
                        "whether_a_relocated_bottle_was_released_upright_and_stable",
                    ],
                    "handling_phases": "determined_from_the_observed_trajectory",
                    "a_later_grasp": "cannot_erase_a_knock_that_occurred_before_the_grasp",
                    "the_same_evaluator_for_both_methods": True,
                },
                "reported": [
                    "the_original_all_object_result_alongside_the_new_primary_outcome",
                    "paired_outcomes_by_condition",
                    "avoidable_object_movement",
                    "confirmed_skill_reuse",
                    "preparation_cost",
                    "execution_cost",
                    "what_each_method_actually_did",
                ],
                "implementation_model": {
                    "model": "claude-fable-5-2",
                    "effort": "xhigh",
                },
                "experimental_actor": {
                    "model": "claude-opus-5-5",
                    "effort": "xhigh",
                    "route": "the_existing_team_subscription",
                },
                "cumulative_token_limit": 17000000,
                "raised_from": 15000000,
                "same_shared_ledger": True,
                "balance_entering_the_round": 2866536,
                "user_notified_before": [
                    "model_sessions",
                    "service_starts",
                    "gpu_runs",
                ],
                "per_episode_limits": {
                    "step_budget": 4500,
                    "perception_requests_per_episode": 450,
                },
                "limits_equal_for_compared_bundles": True,
                "session_started_by_a_bundle": False,
            },
            # The user's instructions of 2026-11-25 (PROJECT.md D70, D71): the terms of one learning cycle of three offline
            # roles and of the paired test of the library that follows it. What is sealed stays on the host.
            "learning_cycle": {   'round': 23,
                'known_as': 'one prospective learning cycle of three offline roles',
                'date': '2026-11-25',
                'tasks': ['libero_goal_swap:8'],
                'plans': ['bowl-on-plate-collection'],
                'what_it_is': 'one_learning_cycle_of_a_proposer_an_actor_and_a_curator_on_one_learning_task',
                'instruction': 'Put the bowl on the plate',
                'starts_from': {'task_part': 'the_frozen_submission_of_session_0028', 'library': 'the_shared_package_of_round_18_released_as_L0'},
                'regression_tasks': ['libero_goal_swap:0', 'libero_goal_swap:2'],
                'roles': {   'proposer': 'selects_development_trials_within_the_registered_scene_operations_or_stops',
                             'actor': 'diagnoses_from_the_task_and_the_public_records_and_revises_the_part_of_the_task',
                             'curator': 'owns_the_claims_about_shared_skills_and_proposes_changes_of_the_library',
                             'host': 'checks_feasibility_runs_and_scores_frozen_code_and_applies_the_publication_rule'},
                'actor_harness_version': 2,
                'kept_from_the_actor': ['the_proposers_question', 'its_explanations', 'its_expectations', 'its_names_of_trials'],
                'passes': {   'proposer_to_actor_at_most': 2,
                              'the_second_starts_only_if': 'the_first_leaves_a_specific_question_whose_answer_could_change_the_skill_model',
                              'triggers_of_the_second': ['contradicted_prediction', 'task_not_completed', 'untested_assumption'],
                              'a_revision_is_tested_on': ['the_trials_of_its_pass', 'one_development_start_as_it_is']},
                'curator_verification': {   'routes': ['existing_evidence', 'evaluator', 'proposer'],
                                            'existing_evidence': 'records_of_the_same_frozen_implementation',
                                            'evaluator': 'an_existing_development_case_run_with_the_frozen_candidate_and_the_published_version_where_asked',
                                            'proposer': 'a_bounded_trial_within_the_scene_operations_when_cases_leave_competing_explanations',
                                            'results_returned_to': 'the_curator_that_asked',
                                            'returned': [   'permitted_development_evidence',
                                                            'candidate_version',
                                                            'prediction_under_test',
                                                            'observed_effect',
                                                            'relevant_regression'],
                                            'verdicts': ['retain', 'narrow', 'revise', 'withdraw'],
                                            'a_verification_trial': 'ends_at_the_curator_without_an_actor_session',
                                            'an_unresolved_question': 'recorded_and_the_claim_limited_accordingly',
                                            'level_of_abstraction': 'left_to_the_curator'},
                'limits': {   'development_trials': 4,
                              'trials_per_proposal': 2,
                              'verification_trials': 2,
                              'sessions': {'proposer': 4, 'actor': 4, 'curator': 4},
                              'actor_adaptation_sessions': 1,
                              'returns_to_the_curator': 2,
                              'evaluator_runs_per_curator_session': 8,
                              'proposer_requests_per_curator_session': 1},
                'estimates_tokens': {'proposer': 250000, 'actor': 450000, 'curator': 600000, 'curator_return': 400000},
                'left_for_later_tokens': {'pass_proposer': 1900000, 'pass_actor': 1450000, 'adaptation': 400000, 'request': 400000},
                'reserve_for_the_downstream_test_tokens': 1600000,
                'a_session_is_not_started_when': 'what_is_left_after_its_estimate_and_what_it_leaves_for_later_would_be_less_than_the_reserve',
                'stopping': ['the_fixed_rule_says_stop', 'the_development_window_ends', 'the_development_episodes_are_used_up', 'the_reserve_would_be_touched'],
                'publication': {   'by': 'the_host',
                                   'rule': 'friday_agent.library.decide',
                                   'acceptance': 'the_learning_task_on_its_development_starts_and_the_trials_of_the_cycle',
                                   'regression': 'the_two_earlier_tasks_on_registered_starts_of_round_18',
                                   'paired': 'the_published_version_and_the_candidate_from_the_same_start',
                                   'earlier_versions': 'preserved',
                                   'evidence_levels': ['candidate', 'validated_across_two_goals'],
                                   'judgement_returned_to_a_role': False},
                'kept_host_side': [   'the_follow_up_goal',
                                      'its_starts',
                                      'the_retention_starts',
                                      'the_evaluation',
                                      'feasibility_evidence',
                                      'scene_parameters',
                                      'the_proposers_words'],
                'recorded': ['who_chose_each_trial', 'the_evidence_behind_each_change', 'researcher_input_with_minutes', 'tokens_by_role'],
                'quality_rule': {   'registered': 'before_collection',
                                    'evaluation_version': 4,
                                    'primary_outcome': 'the_goal_is_completed_with_objects_protected_throughout_the_episode',
                                    'a_safe_purposeful_relocation': 'permissible',
                                    'avoidable_movement': 'a_separate_quality_metric',
                                    'the_same_evaluator_for_every_version_and_arm': True},
                'frozen_checks_reopenings_registered_in_advance': 3,
                'implementation_model': {'model': 'claude-fable-5-2', 'effort': 'xhigh'},
                'experimental_roles': {'model': 'claude-opus-5-5', 'effort': 'xhigh', 'route': 'the_existing_team_subscription'},
                'cumulative_token_limit': 20000000,
                'raised_from': 17000000,
                'same_shared_ledger': True,
                'balance_entering_the_round': 4641090,
                'user_notified_before': ['model_sessions', 'service_starts', 'gpu_runs'],
                'per_episode_limits': {'step_budget': 4500, 'perception_requests_per_episode': 450},
                'generative_model_calls_during_episodes': False},
            "library_downstream_test": {   'round': 24,
                'known_as': 'the paired test of the library after the learning cycle',
                'date': '2026-11-25',
                'what_it_is': 'two_independent_preparations_of_one_follow_up_goal_one_with_L0_one_with_L1',
                'follow_up_goal': 'registered_host_side_before_the_learning_cycle_and_sealed_from_the_three_roles_until_it_has_ended',
                'runs_only_if': 'the_released_library_changed',
                'if_the_library_is_retained': 'the_curators_reasoning_is_recorded_and_the_two_preparations_are_skipped',
                'preparation': {   'sessions': 'two_independent_actor_sessions_of_the_same_frozen_harness',
                                   'actor_harness_version': 2,
                                   'the_same_for_both': [   'task_information',
                                                            'the_two_examples_of_round_18',
                                                            'tools',
                                                            'model_and_effort',
                                                            'one_look_at_one_ordinary_start',
                                                            'allowance',
                                                            'repair_sessions'],
                                   'differs': 'the_library_snapshot_with_its_own_documentation',
                                   'kept_out_of_both': [   'learning_task_records',
                                                           'the_learning_sessions_notes_and_diagnoses',
                                                           'suggested_strategies',
                                                           'release_records_of_the_library'],
                                   'allowance_tokens_per_arm': 'the_same_for_both_at_most_1000000_and_at_least_800000',
                                   'first_submission': 'frozen_before_any_run'},
                'evaluation': {   'starts': 'the_same_sealed_starts_for_both_arms',
                                  'conditions': {   'control': 'the_benchmarks_own_start_where_no_extra_action_is_needed',
                                                    'occupied': 'an_opportunity_for_clearance_where_moving_the_bottle_or_leaving_it_in_place_are_both_acceptable'},
                                  'task_credit': 'any_strategy_that_places_the_bowl_correctly_with_objects_protected',
                                  'traced': ['available', 'registered', 'selected', 'executed', 'verified'],
                                  'source_task_retention': 'the_learning_task_before_and_after_the_cycle_on_starts_sealed_during_it',
                                  'source_task_regressions': 'retained'},
                'prioritised': ['first_submission_task_quality', 'preparation_cost'],
                'reported': [   'what_the_system_observed',
                                'which_claim_it_tested',
                                'what_changed_in_the_library',
                                'which_later_decision_or_cost_it_affected',
                                'missing_links',
                                'the_cost_of_producing_L1',
                                'downstream_preparation_cost',
                                'researcher_input'],
                'one_session_per_library': 'a_paired_pilot_observation',
                'quality_rule': {   'registered': 'before_collection',
                                    'evaluation_version': 4,
                                    'primary_outcome': 'the_goal_is_completed_with_objects_protected_throughout_the_episode',
                                    'a_safe_purposeful_relocation': 'permissible',
                                    'avoidable_movement': 'a_separate_quality_metric',
                                    'the_same_evaluator_for_every_version_and_arm': True},
                'frozen_checks_reopenings_registered_in_advance': 3,
                'implementation_model': {'model': 'claude-fable-5-2', 'effort': 'xhigh'},
                'experimental_roles': {'model': 'claude-opus-5-5', 'effort': 'xhigh', 'route': 'the_existing_team_subscription'},
                'cumulative_token_limit': 20000000,
                'raised_from': 17000000,
                'same_shared_ledger': True,
                'balance_entering_the_round': 4641090,
                'user_notified_before': ['model_sessions', 'service_starts', 'gpu_runs'],
                'per_episode_limits': {'step_budget': 4500, 'perception_requests_per_episode': 450},
                'generative_model_calls_during_episodes': False},
            # The user's decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73 to D79): the terms of the study of three
            # learning tasks in turn and of the sealed comparison that follows it. What is sealed, every reference value
            # and every measurement stay on the host; nothing here names the sealed goal.
            "learning_study": {   'rounds': [25, 26, 27, 28, 29],
                    'known_as': 'a study of three learning tasks in turn and a sealed comparison of the library',
                    'date': '2026-11-27',
                    'decisions': ['D73', 'D74', 'D75', 'D76', 'D77', 'D78', 'D79'],
                    'what_it_is': 'three_learning_cycles_of_a_proposer_an_actor_and_a_curator_in_turn_then_a_sealed_comparison_of_the_library',
                    'the_round_before_it': {   'round': 24,
                                               'status': 'not_run',
                                               'why': 'the_library_was_retained_and_its_own_terms_skip_the_paired_test_then'},
                    'learning_tasks': [   {   'round': 25,
                                              'name': 'T1',
                                              'task': 'libero_goal_swap:8',
                                              'plan': 'bowl-on-plate-collection',
                                              'instruction': 'Put the bowl on the plate',
                                              'preference': 'The bowl should end upright.',
                                              'the_preference': 'makes_an_existing_requirement_of_the_evaluator_explicit_to_the_roles_of_this_task_for_the_first_time',
                                              'starts_from': {'task_part': 'the_frozen_submission_of_session_0031', 'library': 'L0'}},
                                          {   'round': 26,
                                              'name': 'T1.5',
                                              'task': 'a_constructed_task_on_the_scene_of_the_first_learning_task',
                                              'constructed': True,
                                              'plan': 'registered_on_the_host_and_built_on_bowl-on-plate-collection',
                                              'instruction': 'Put the cream cheese box on the plate',
                                              'preference': 'The box should end lying flat.',
                                              'either_broad_face': 'acceptable',
                                              'starts': 'the_same_as_the_first_learning_task',
                                              'starts_from': {   'task_part': 'none_the_actor_prepares_one',
                                                                 'library': 'the_most_recently_released'}},
                                          {   'round': 27,
                                              'name': 'T2',
                                              'task': 'libero_goal_swap:3',
                                              'plan': 'bowl-in-top-drawer-saved-collection',
                                              'instruction': 'Open the top layer of the drawer and put the bowl inside',
                                              'preference': 'The bowl should end upright.',
                                              'requirement': 'By the end of the episode, the bowl must be released, upright, and stably '
                                                             'supported inside the top drawer. Protect objects throughout the episode.',
                                              'the_drawer_at_the_end': 'open_or_closed',
                                              'starts_from': {   'task_part': 'none_the_actor_prepares_one',
                                                                 'library': 'the_most_recently_released'}}],
                    'regression_tasks': ['libero_goal_swap:0', 'libero_goal_swap:2'],
                    'boundaries': {   'each_learning_task_starts_with': 'the_most_recently_released_library',
                                      'saved_at_each': [   'the_task_snapshot',
                                                           'the_library_snapshot',
                                                           'the_decision_including_a_version_retained_unchanged'],
                                      'provenance': [   'which_role_first_proposed_shared_knowledge',
                                                        'how_verification_affected_its_scope',
                                                        'whether_a_later_task_used_it'],
                                      'the_first_library': 'what_is_on_record_of_it_before_the_study_is_entered_with_the_registration'},
                    'roles': {   'proposer': 'selects_development_trials_within_the_registered_scene_operations_or_stops_and_may_compare_documented_scope_with_what_was_registered_and_selected',
                                 'actor': 'diagnoses_from_the_task_and_the_permitted_records_and_writes_or_revises_the_part_of_the_task',
                                 'curator': 'owns_the_claims_about_shared_skills_and_proposes_changes_of_the_library',
                                 'host': 'checks_feasibility_runs_and_scores_frozen_code_and_applies_the_publication_rule'},
                    'actor_harness_version': 4,
                    'preparation_materials': {   'given_to_every_new_task_preparation_and_every_arm': [   'the_neutral_interface_examples',
                                                                                                          'the_common_task_skeleton',
                                                                                                          'the_common_file'],
                                                 'withheld_from_every_one': [   'the_two_complete_historical_task_examples',
                                                                                'their_session_notes'],
                                                 'the_catalog_sentence': 'the_same_versioned_instruction_in_every_arm',
                                                 'kept_out_of_role_facing_material': [   'the_reason_for_the_order_of_the_tasks',
                                                                                         'a_suggested_abstraction',
                                                                                         'which_skill_to_register_or_use',
                                                                                         'operator_findings_about_a_task']},
                    'quality_principles': {   'version': 1,
                                              'sha256': '9a83783d9b18c0fc541822cc1d3edfd6c3ad8d99fcab13d55ac8f01481f08fef',
                                              'read_by': ['proposer', 'actor', 'curator'],
                                              'frozen': 'before_learning',
                                              'a_task_adds': ['its_goal', 'a_short_preference_only_where_acceptance_depends_on_it']},
                    'passes': {   'proposer_to_actor_at_most': 2,
                                  'the_second_starts_only_if': 'a_registered_condition_holds',
                                  'conditional_steps': 'opened_one_at_a_time_only_while_what_is_kept_for_the_sealed_comparison_stays_untouched'},
                    'limits': {   'development_trials': 4,
                                  'trials_per_proposal': 2,
                                  'verification_trials': 2,
                                  'sessions': {'proposer': 4, 'actor': 4, 'curator': 4},
                                  'actor_adaptation_sessions': 1,
                                  'returns_to_the_curator': 2,
                                  'evaluator_runs_per_curator_session': 8,
                                  'proposer_requests_per_curator_session': 1},
                    'estimates_tokens': {   'proposer': 250000,
                                            'actor': 450000,
                                            'actor_new_task': 800000,
                                            'curator': 600000,
                                            'curator_return': 400000,
                                            'sealed_preparation': 800000},
                    'scoring': {   'registered': 'before_learning',
                                   'evaluation_version': 8,
                                   'primary_reading': 'evaluation_version_8',
                                   'sensitivity_reading': 'release_tip_measured_and_not_scored',
                                   'both_readings_use': [   'the_same_trajectories',
                                                            'the_same_release_reference',
                                                            'the_same_observation_window'],
                                   'the_sensitivity_reading_differs_in': 'reaching_the_registered_angle_of_a_tip_at_the_release_is_by_itself_no_effect',
                                   'every_other_requirement': 'identical_in_both_readings',
                                   'the_placed_thing': {   'the_first_task': 'the_bowl_ends_upright',
                                                           'the_second_task': 'the_box_ends_flat_on_either_broad_face',
                                                           'the_third_task': 'the_bowl_ends_upright_in_the_drawer',
                                                           'the_sealed_task': 'the_bowl_ends_upright'},
                                   'the_release_reference': 'the_last_control_step_before_the_fingers_begin_to_open',
                                   'the_observation_window': 'through_the_opening_and_the_registered_settling_after_the_fingers_have_opened',
                                   'outcomes': ['final_placement', 'handling_quality', 'primary'],
                                   'primary_outcome': 'the_goal_holds_at_the_end_with_the_placed_thing_released_at_rest_and_as_it_has_to_end_and_objects_protected_throughout',
                                   'a_tip_at_the_release_that_recovers': 'final_placement_credited_and_handling_quality_failed_in_the_primary_reading',
                                   'the_same_evaluator_and_reference_for_every_task_version_and_arm': True,
                                   'earlier_evaluations': 'preserved_as_recorded',
                                   'reported': [   'paired_counts_by_task_and_arm',
                                                   'how_many_verdicts_differ_by_the_tip_rule_alone',
                                                   'the_measured_angle_of_each_such_case_in_the_host_report'],
                                   'additional_episodes_for_the_sensitivity_reading': 0,
                                   'reference_values_the_measurement_procedure_and_measurements': 'host_only'},
                    'publication': {   'by': 'the_host',
                                       'rule': 'friday_agent.library.decide',
                                       'earlier_versions': 'preserved',
                                       'judgement_returned_to_a_role': False,
                                       'keeping_an_implementation_task_specific': 'a_valid_outcome'},
                    'sealed_comparison': {   'round': 28,
                                             'goal': 'registered_on_the_host_and_sealed_from_the_learning_roles',
                                             'arms': ['no_library', 'the_first_library', 'the_final_library'],
                                             'preparations_per_arm': 2,
                                             'branches': ['three_arms_six_preparations', 'two_arms_four_preparations'],
                                             'the_branch_is_locked': 'by_the_host_after_the_final_library_is_released_and_before_any_sealed_preparation_from_the_library_differences_alone',
                                             'two_arms_only_when': 'the_libraries_are_identical_from_the_actors_and_the_executors_perspectives',
                                             'once_locked': 'both_preparations_of_every_included_arm_are_completed',
                                             'each_preparation': [   'a_fresh_context',
                                                                     'no_access_to_other_submissions_or_sealed_results',
                                                                     'frozen_before_any_run',
                                                                     'evaluated_on_matched_starts'],
                                             'the_same_for_every_arm': [   'the_goal',
                                                                           'the_quality_principles_and_the_preference',
                                                                           'the_permitted_initial_observation',
                                                                           'model_and_effort',
                                                                           'budget_rules',
                                                                           'tools',
                                                                           'the_neutral_materials'],
                                             'the_no_library_arm': 'an_empty_catalog_with_the_common_file',
                                             'a_submission_still_refused_after_the_permitted_correction': 'no_runnable_submission',
                                             'of_no_runnable_submission': [   'its_assigned_starts_stay_in_the_denominator_of_the_primary_outcome_with_no_success',
                                                                              'zero_episodes_executed',
                                                                              'execution_only_measures_unmeasured'],
                                             'reported_by': ['preparation', 'arm'],
                                             'traced': ['available', 'registered', 'selected', 'executed', 'verified'],
                                             'source_task_retention': 'each_learning_task_before_and_after_its_cycle_on_starts_sealed_during_it'},
                    'conditional_ablation': {   'round': 29,
                                                'task': 'T1.5',
                                                'at_most_targets': 1,
                                                'selected': 'before_any_sealed_preparation_or_inspection_of_sealed_outcomes',
                                                'ranking': [   'direct_paired_evidence',
                                                               'support_across_distinct_development_starts',
                                                               'kind_of_change',
                                                               'name'],
                                                'if_none_qualifies': 'skipped',
                                                'a_change_of_execution_with_a_compatible_interface': 'the_prepared_task_program_held_fixed_on_matched_starts',
                                                'a_change_that_affects_preparation': 'both_formal_preparations_of_the_final_library_reused_and_two_fresh_matched_preparations_without_the_change',
                                                'charged_to': 'the_diagnostic_reserve',
                                                'kept_apart_from': 'the_formal_arms'},
                    'budget': {   'cumulative_token_limit': 32000000,
                                  'formal_tokens': 30000000,
                                  'diagnostic_reserve_tokens': 2000000,
                                  'same_shared_ledger': True,
                                  'balance_entering_the_study': 15830373,
                                  'formal_balance_entering_the_study': 13830373,
                                  'allowance_tokens_per_sealed_preparation': 1000000,
                                  'kept_for_the_sealed_comparison_tokens': 6000000,
                                  'formal_work_includes': [   'curator_verification_and_return_sessions',
                                                              'proposer_trials_the_curator_asks_for',
                                                              'second_passes_under_the_registered_rules'],
                                  'another_diagnostic_beyond_the_reserve': 'its_estimate_and_its_question_go_to_the_user_before_it_opens'},
                    'kept_host_side': [   'the_sealed_goal',
                                          'its_starts',
                                          'the_retention_starts',
                                          'the_evaluations',
                                          'reference_values',
                                          'measurements',
                                          'operator_findings_about_a_task',
                                          'scene_parameters'],
                    'recorded': [   'who_chose_each_trial',
                                    'the_evidence_behind_each_change',
                                    'researcher_input_with_minutes',
                                    'tokens_by_role',
                                    'simulator_time_and_researcher_time_apart'],
                    'frozen_checks_reopenings_registered_in_advance': 6,
                    'implementation_model': {'model': 'claude-fable-5-2', 'effort': 'xhigh'},
                    'experimental_roles': {'model': 'claude-opus-5-5', 'effort': 'xhigh', 'route': 'the_existing_team_subscription'},
                    'if_subscription_limits_are_reached': 'progress_is_saved_and_nothing_switches_to_api_billing_paid_usage_or_another_model',
                    'user_notified_before': ['model_sessions', 'service_starts', 'gpu_runs'],
                    'per_episode_limits': {'step_budget': 4500, 'perception_requests_per_episode': 450},
                    'generative_model_calls_during_episodes': False},
        },
    }
)

# What has to be known before a batch is started (plan, section 9.3).
BATCH_FIELDS = (
    "task",
    "difficulty",
    "snapshot",
    "init_mode",
    "init_identity",
    "init_states",
    "repeats",
    "episode_limits",
    "batch_limits",
    "no_progress_stop",
    "mode",
    "reset_allowed",
    "agent_model",
)
RECORDED_FIELDS = ("date", "by", "sources")
TOP_LEVEL = (*APPROVED_W0, "recorded", "batch")
SECTIONS = tuple(name for name in TOP_LEVEL if name not in ("schema_version", "campaign"))

INIT_MODES = ("saved", "seeded")  # the two modes of upstream's LiberoAdapter (cap_harness 0.1.0)
BATCH_MODES = ("learning", "confirmation")  # plan, section 12.2

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
_SNAPSHOT = re.compile(r"S(0|[1-9][0-9]*)")
_SHA256 = re.compile(r"[0-9a-f]{64}")


class CampaignNotReady(Exception):
    """A batch was asked for while fields of the batch are not filled in."""

    def __init__(self, missing: tuple[str, ...]) -> None:
        super().__init__("the batch is not filled in: " + ", ".join(missing))
        self.missing = missing


# ------------------------------------------------------------------ the decided part
def _shown(value: Any) -> str:
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


def _same(approved: Any, actual: Any) -> bool:
    """Equal in type and value. ``True == 1`` and ``2000000.0 == 2000000`` in Python; not here."""
    if isinstance(approved, list):
        return (
            type(actual) is list
            and len(actual) == len(approved)
            and all(_same(a, b) for a, b in zip(approved, actual, strict=True))
        )
    if isinstance(approved, Mapping):  # an entry of a list, for instance one amendment
        return (
            isinstance(actual, Mapping)
            and set(actual) == set(approved)
            and all(_same(value, actual[key]) for key, value in approved.items())
        )
    return type(actual) is type(approved) and actual == approved


def _differences(approved: Any, actual: Any, path: str) -> list[str]:
    """Every place where ``actual`` is not the approved value, as sentences."""
    if isinstance(approved, Mapping):
        if not isinstance(actual, Mapping):
            return [f"{path} must be a mapping, it is {_shown(actual)}"]
        found: list[str] = []
        for key, value in approved.items():
            if key not in actual:
                found.append(f"{path}.{key} is missing; the approved W0 value is {_shown(value)}")
            else:
                found.extend(_differences(value, actual[key], f"{path}.{key}"))
        found.extend(
            f"{path}.{key} is not an entry of the approved W0 configuration" for key in actual if key not in approved
        )
        return found
    if not _same(approved, actual):
        return [f"{path} is {_shown(actual)}; the approved W0 value is {_shown(approved)}"]
    return []


def _recorded_problems(recorded: Any) -> list[str]:
    if not isinstance(recorded, Mapping):
        return [f"recorded must be a mapping, it is {_shown(recorded)}"]
    found = [f"recorded.{key} is not an entry of the record" for key in recorded if key not in RECORDED_FIELDS]
    for key in ("date", "by"):
        if not isinstance(recorded.get(key), str) or not recorded[key].strip():
            found.append(f"recorded.{key} must say {'when' if key == 'date' else 'who'}")
    sources = recorded.get("sources")
    if (
        type(sources) is not list
        or not sources
        or any(not isinstance(source, str) or not source.strip() for source in sources)
    ):
        found.append("recorded.sources must list where the values come from")
    return found


# -------------------------------------------------------------------------- the batch
def _is_count(value: Any, minimum: int) -> bool:
    return type(value) is int and value >= minimum


def _is_duration(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _mapping_with(path: str, value: Any, keys: tuple[str, ...]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != set(keys) or len(value) != len(keys):
        raise ValueError(f"{path} must be a mapping with exactly the entries {', '.join(keys)}")
    return value


def _check_task(value: Any) -> None:
    task = _mapping_with("batch.task", value, ("benchmark", "suite", "task_id"))
    for key in ("benchmark", "suite"):
        if not isinstance(task[key], str) or not _NAME.fullmatch(task[key]):
            raise ValueError(f"batch.task.{key} must be a name (letters, digits, '_', '-', '.')")
    if not _is_count(task["task_id"], 0):
        raise ValueError("batch.task.task_id must be a non-negative integer")


def _check_difficulty(value: Any) -> None:
    difficulty = _mapping_with("batch.difficulty", value, ("label", "parameters"))
    if not isinstance(difficulty["label"], str) or not difficulty["label"].strip():
        raise ValueError("batch.difficulty.label must name the difficulty level")
    parameters = difficulty["parameters"]
    if not isinstance(parameters, Mapping) or any(not isinstance(key, str) or not key for key in parameters):
        raise ValueError("batch.difficulty.parameters must map each parameter that was set to its value")


def _check_snapshot(value: Any) -> None:
    snapshot = _mapping_with("batch.snapshot", value, ("id", "bundle_hash"))
    if not isinstance(snapshot["id"], str) or not _SNAPSHOT.fullmatch(snapshot["id"]):
        raise ValueError("batch.snapshot.id must be S0, S1, ...")
    if not isinstance(snapshot["bundle_hash"], str) or not _SHA256.fullmatch(snapshot["bundle_hash"]):
        raise ValueError("batch.snapshot.bundle_hash must be the bundle hash of the snapshot (64 hex digits)")


def _check_init_mode(value: Any) -> None:
    if not isinstance(value, str) or value not in INIT_MODES:
        raise ValueError(f"batch.init_mode must be one of {INIT_MODES}")


def _check_init_states(value: Any) -> None:
    if type(value) is not list or not value or any(not _is_count(state, 0) for state in value):
        raise ValueError("batch.init_states must be a list of initial-state numbers (non-negative integers)")
    if len(set(value)) != len(value):
        raise ValueError("batch.init_states names an initial state twice; repeats are set by batch.repeats")


def _check_init_identity(value: Any) -> None:
    if not isinstance(value, Mapping) or not value:
        raise ValueError("batch.init_identity must map each initial-state number to its audited SHA-256")
    for state, identity in value.items():
        if not _is_count(state, 0):
            raise ValueError("batch.init_identity must be keyed by initial-state numbers (integers)")
        if not isinstance(identity, str) or not _SHA256.fullmatch(identity):
            raise ValueError(f"batch.init_identity[{state}] must be a SHA-256 (64 hex digits)")
    if len(set(value.values())) != len(value):
        raise ValueError(
            "batch.init_identity gives two initial-state numbers the same identity: "
            "that is one initial state, and a repeat is set by batch.repeats"
        )


def _check_repeats(value: Any) -> None:
    if not _is_count(value, 1):
        raise ValueError("batch.repeats must be a positive integer")


def _check_episode_limits(value: Any) -> None:
    limits = _mapping_with("batch.episode_limits", value, ("step_budget", "wall_clock_s", "max_recoveries"))
    if not _is_count(limits["step_budget"], 1):
        raise ValueError("batch.episode_limits.step_budget must be a positive integer")
    if not _is_duration(limits["wall_clock_s"]):
        raise ValueError("batch.episode_limits.wall_clock_s must be a positive number of seconds")
    if not _is_count(limits["max_recoveries"], 0):
        raise ValueError("batch.episode_limits.max_recoveries must be a non-negative integer")


def _check_batch_limits(value: Any) -> None:
    limits = _mapping_with("batch.batch_limits", value, ("episodes", "control_steps", "wall_clock_s"))
    for key in ("episodes", "control_steps"):
        if not _is_count(limits[key], 1):
            raise ValueError(f"batch.batch_limits.{key} must be a positive integer")
    if not _is_duration(limits["wall_clock_s"]):
        raise ValueError("batch.batch_limits.wall_clock_s must be a positive number of seconds")


def _check_no_progress_stop(value: Any) -> None:
    if not _is_count(value, 1):
        raise ValueError("batch.no_progress_stop must be a positive integer (episodes without progress)")


def _check_mode(value: Any) -> None:
    if not isinstance(value, str) or value not in BATCH_MODES:
        raise ValueError(f"batch.mode must be one of {BATCH_MODES}")


def _check_reset_allowed(value: Any) -> None:
    if type(value) is not bool:
        raise ValueError("batch.reset_allowed must be true or false")


_FIELD_CHECKS = {
    "task": _check_task,
    "difficulty": _check_difficulty,
    "snapshot": _check_snapshot,
    "init_mode": _check_init_mode,
    "init_identity": _check_init_identity,
    "init_states": _check_init_states,
    "repeats": _check_repeats,
    "episode_limits": _check_episode_limits,
    "batch_limits": _check_batch_limits,
    "no_progress_stop": _check_no_progress_stop,
    "mode": _check_mode,
    "reset_allowed": _check_reset_allowed,
}


def _check_agreement(batch: Mapping[str, Any], campaign: Mapping[str, Any]) -> None:
    """Fields that have to agree; each comparison waits until its fields are filled."""

    def filled(*names: str) -> bool:
        return all(batch[name] is not None for name in names)

    if filled("init_states", "init_identity") and set(batch["init_identity"]) != set(batch["init_states"]):
        raise ValueError("batch.init_identity must have one identity for each entry of batch.init_states, no other")
    if filled("init_states", "repeats", "batch_limits"):
        planned = len(batch["init_states"]) * batch["repeats"]
        if planned > batch["batch_limits"]["episodes"]:
            raise ValueError(
                f"batch.batch_limits.episodes is {batch['batch_limits']['episodes']}, "
                f"but init_states times repeats plans {planned} episodes"
            )
    if filled("episode_limits", "batch_limits"):
        episode, whole = batch["episode_limits"], batch["batch_limits"]
        if episode["step_budget"] > whole["control_steps"]:
            raise ValueError("batch.batch_limits.control_steps is below the step budget of one episode")
        if episode["wall_clock_s"] > whole["wall_clock_s"]:
            raise ValueError("batch.batch_limits.wall_clock_s is below the wall clock of one episode")
    if filled("mode", "batch_limits") and batch["mode"] == "learning":
        clock_s = campaign["development_clock"]["hours"] * 3600
        if batch["batch_limits"]["wall_clock_s"] > clock_s:
            raise ValueError(
                f"batch.batch_limits.wall_clock_s is beyond the development clock ({clock_s} s) "
                "that every learning batch shares"
            )
    if filled("mode", "reset_allowed") and batch["mode"] == "confirmation" and batch["reset_allowed"]:
        raise ValueError(
            "batch.reset_allowed must be false in a confirmation batch: "
            "there a reset only starts an episode (plan, section 12.2)"
        )


def _check_batch(batch: Any, campaign: Mapping[str, Any]) -> None:
    if not isinstance(batch, Mapping):
        raise ValueError(f"batch must be a mapping, it is {_shown(batch)}")
    for name in BATCH_FIELDS:
        if name not in batch:
            raise ValueError(f"batch.{name} is missing: a field that is still open is written as null")
    for name in batch:
        if name not in BATCH_FIELDS:
            raise ValueError(f"batch.{name} is not a field of a batch")
    if batch["agent_model"] != campaign["experiment"]["model"] or type(batch["agent_model"]) is not str:
        raise ValueError("batch.agent_model must be the experimental model")
    for name, check in _FIELD_CHECKS.items():
        if batch[name] is not None:
            check(batch[name])
    _check_agreement(batch, campaign)


# ------------------------------------------------------------------------------ entry
# ---------------------------------------------------------------- a campaign of its own (framework 0.48.0)
# The user (2026-12-10, PROJECT.md D125): "Give the experiment its own configuration and ledger. ... Choose the implementation that
# lets a new experiment use its own registration, name, run root and ledger, independently of W0 round 35 and the `pilot-35`
# account. Preserve the historical W0 registrations and records. Make the campaign-wide token ceiling, episode ceiling and time
# window independently optional. ... Keep the evaluator and role-access boundaries as registered."
#
# A campaign of its own is one small file: its name, the configuration whose registered sections it keeps, its three limits (each a
# number or left unset), and where it is recorded. Everything else is not written again and cannot differ: the model and the roles,
# the access route, what a monitor may use, the bounds of a search and the limits of an episode are the approved W0 values, taken
# from this module when the file is read. It has no round, no account, no rehearsal and no amendment: those belong to W0's own
# ledger, which this form neither reads nor writes.
OWN_SCHEMA = 2
OWN_TERMS_OF = "w0-first-drawer"
OWN_LIMITS = ("tokens", "episodes", "hours")
OWN_SOURCE = ("schema_version", "campaign", "terms_of", "limits", "recorded")
OWN_KEPT = ("implementation", "experiment", "access", "monitoring", "skill_search", "episode_limits")
OWN_DERIVED = ("budget", "rehearsal", "development_clock", "after_development")
OWN_STARTS_AT = "earlier_of_first_session_or_episode_after_authorization"
OWN_NAME_LENGTH = 64


def is_own(campaign: Any) -> bool:
    """Whether a configuration is a campaign of its own (``schema_version: 2``), in the form of its file or as it is used."""
    return isinstance(campaign, Mapping) and type(campaign.get("schema_version")) is int and campaign["schema_version"] == OWN_SCHEMA


def own_source_problems(source: Any) -> list[str]:
    """Why a file is not the configuration of a campaign of its own, as sentences; empty when it is."""
    if not isinstance(source, Mapping):
        return ["the campaign configuration must be a mapping"]
    found = [f"the campaign configuration has no part {name}" for name in OWN_SOURCE if name not in source]
    found += [f"{name} is not an entry of a campaign of its own: its file holds {', '.join(OWN_SOURCE)} and nothing else (what it keeps of {OWN_TERMS_OF} is not written again)"
              for name in source if name not in OWN_SOURCE]
    if "schema_version" in source and not is_own(source):
        found.append(f"schema_version is {_shown(source['schema_version'])}; a campaign of its own says {OWN_SCHEMA}")
    name = source.get("campaign")
    if "campaign" in source and (type(name) is not str or not _NAME.fullmatch(name) or len(name) > OWN_NAME_LENGTH):
        found.append(f"campaign must be a name of letters, digits, '_', '.' and '-' of at most {OWN_NAME_LENGTH} characters, it is {_shown(name)}")
    elif name == APPROVED_W0["campaign"]:
        found.append(f"campaign is {_shown(name)}: that is the name of the approved W0 configuration, whose ledger and registrations a campaign of its own does not share")
    if "terms_of" in source and (type(source["terms_of"]) is not str or source["terms_of"] != OWN_TERMS_OF):
        found.append(f"terms_of is {_shown(source['terms_of'])}; the registered sections a campaign of its own keeps are those of {_shown(OWN_TERMS_OF)}")
    limits = source.get("limits")
    if "limits" in source:
        if not isinstance(limits, Mapping):
            found.append(f"limits must be a mapping, it is {_shown(limits)}")
        else:
            found += [f"limits.{key} is missing: each of {', '.join(OWN_LIMITS)} is a number, or null for no limit" for key in OWN_LIMITS if key not in limits]
            found += [f"limits.{key} is not a limit of a campaign: {', '.join(OWN_LIMITS)}" for key in limits if key not in OWN_LIMITS]
            for key in ("tokens", "episodes"):
                if limits.get(key) is not None and (type(limits[key]) is not int or limits[key] <= 0):
                    found.append(f"limits.{key} must be a whole number above zero, or null for no limit; it is {_shown(limits[key])}")
            hours = limits.get("hours")
            if hours is not None and (type(hours) not in (int, float) or not 0 < hours < float("inf")):
                found.append(f"limits.hours must be a number of hours above zero, or null for no limit; it is {_shown(hours)}")
    if "recorded" in source:
        found += _recorded_problems(source["recorded"])
    return found


def own_campaign(source: Mapping[str, Any]) -> dict[str, Any]:
    """The configuration of a campaign of its own as the framework uses it, from what its file holds.

    The sections it keeps are copies of the approved W0 values. What is derived says the three limits where the ledger
    and the launcher read them: the token ceiling as the allowance (``None``: none), the window and the ceiling of the
    episodes as the clock. No round, no account, no amendment, no working plan, no rehearsal and no stage is named.
    """
    problems = own_source_problems(source)
    if problems:
        raise ValueError("not the configuration of a campaign of its own: " + "; ".join(problems))
    limits = {key: source["limits"][key] for key in OWN_LIMITS}
    return {
        "schema_version": OWN_SCHEMA,
        "campaign": source["campaign"],
        "terms_of": OWN_TERMS_OF,
        "limits": limits,
        **{name: copy.deepcopy(APPROVED_W0[name]) for name in OWN_KEPT},
        "budget": {"shared_tokens": limits["tokens"], "counting": APPROVED_W0["budget"]["counting"], "keep_full_usage": APPROVED_W0["budget"]["keep_full_usage"],
                   "per_session_caps": APPROVED_W0["budget"]["per_session_caps"]},
        "rehearsal": {"approved_count": 0},
        "development_clock": {"hours": limits["hours"], "development_episodes": limits["episodes"], "starts_at": OWN_STARTS_AT},
        "after_development": {},
        "recorded": {key: (list(value) if isinstance(value, list) else value) for key, value in source["recorded"].items()},
    }


def _validate_own(campaign: Mapping[str, Any]) -> None:
    source = {name: campaign[name] for name in OWN_SOURCE if name in campaign}
    problems = own_source_problems(source)
    if not problems:
        expected = own_campaign(source)
        problems += [f"the campaign configuration has no part {name}" for name in expected if name not in campaign]
        problems += [f"{name} is not an entry of a campaign of its own" for name in campaign if name not in expected]
        for name in (*OWN_KEPT, *OWN_DERIVED):
            if name in campaign:
                problems += [line.replace("the approved W0 value is", "a campaign of its own holds") for line in _differences(expected[name], campaign[name], name)]
    if problems:
        raise ValueError(f"not the configuration of a campaign of its own, which `schema_version: {OWN_SCHEMA}` says it is: " + "; ".join(problems))


def validate_campaign(campaign: Mapping[str, Any]) -> None:
    """Raise ``ValueError`` unless ``campaign`` is the approved W0 configuration with a well-formed batch, or a campaign of its own.

    The decided sections must equal :data:`APPROVED_W0` in every entry, value
    and type; the refusal names every difference. A batch field may be open
    (``None``); a field that is filled must have the declared form.

    Framework 0.48.0: a configuration that says ``schema_version: 2`` is a campaign of its own (:func:`own_campaign`).
    It is accepted when it is exactly what its own name, limits and record give: the sections it keeps equal the
    approved W0 values in every entry, and nothing else is in it.
    """
    if not isinstance(campaign, Mapping):
        raise ValueError("the campaign configuration must be a mapping")
    if is_own(campaign):
        _validate_own(campaign)
        return
    problems = [f"the campaign configuration has no part {name}" for name in TOP_LEVEL if name not in campaign]
    problems.extend(
        f"{name} is not an entry of the approved W0 configuration" for name in campaign if name not in TOP_LEVEL
    )
    for name, approved in APPROVED_W0.items():
        if name in campaign:
            problems.extend(_differences(approved, campaign[name], name))
    if "recorded" in campaign:
        problems.extend(_recorded_problems(campaign["recorded"]))
    if problems:
        raise ValueError("not the approved W0 configuration: " + "; ".join(problems))
    _check_batch(campaign["batch"], campaign)


def load_campaign(path: Path | str) -> dict[str, Any]:
    """Read one campaign configuration and check it.

    Framework 0.48.0: the file of a campaign of its own holds its name, its limits and its record
    (:data:`OWN_SOURCE`); what is returned is the configuration as the framework uses it (:func:`own_campaign`).
    """
    campaign = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if is_own(campaign):
        campaign = own_campaign(campaign)
    validate_campaign(campaign)
    return campaign


def unfilled_batch_fields(campaign: Mapping[str, Any]) -> tuple[str, ...]:
    """The fields of the batch that are open, in the order of :data:`BATCH_FIELDS`."""
    if is_own(campaign):
        raise ValueError("a campaign of its own names no batch: its work is registered with its sequence of tasks")
    batch = campaign["batch"]
    return tuple(name for name in BATCH_FIELDS if batch.get(name) is None)


def require_batch_ready(campaign: Mapping[str, Any]) -> None:
    """Raise unless the configuration is valid (``ValueError``) and no batch field is open (:class:`CampaignNotReady`)."""
    validate_campaign(campaign)
    missing = unfilled_batch_fields(campaign)
    if missing:
        raise CampaignNotReady(missing)
