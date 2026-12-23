"""The registration of a campaign's sequence of tasks, which starts with an empty learned library. Host side, CPU.

    deploy/friday campaign register show       what would be registered, and what the ledger holds; nothing is written
    deploy/friday campaign register preview    the whole registration as `write` would write it now, printed; nothing is written, and it may be
                                               read before the campaign is authorized (a campaign of its own)
    deploy/friday campaign register library    write the cold library (friday_agent.common_package.cold_library: one source file that defines
                                               nothing, an empty catalog), register it and release it as version L0 of the sequence's own library
    deploy/friday campaign register write      write the registration of the sequence below host_only/ of the campaign's run root; once

Everything that is registered comes from three places and no other: the experiment's configuration (<campaign>/experiment.yaml, the
operator's), the framework that runs (its version, its pool, its registered dimensions of a comparison, its quality principles), and
this campaign's own run state (its ledger, its evaluator reference, its launchers). No earlier round's registration, session or run
is read. This is the general form of the operator's script that registered the sequence of round 40 at UIC (register40.py), which
took the words of its starts, its scoring terms and the names of the public tools from the records of earlier rounds.

The draw of the first task is not made here: `campaign seq open` makes it from what is registered here, by the framework's own rule
(friday_agent.sequence.first_task). The three seeds are the experiment's: either numbers it names, or the first, second and third 64
bits of the SHA-256 of a text file it names (`draw.text_file`: the operator's verbatim copy of the instruction that authorizes the
experiment, written before anything of the pool is read for it; the rule of rounds 35 to 40). No model session, no run, no service.

A campaign of its own (framework 0.48.0; experiment.yaml names `campaign`): the registration names the campaign's configuration by
its file, its digest, its name and its limits (`campaign_configuration`), and no account (`ledger_account`: null): every session and
every episode is entered on the campaign's own ledger. The number of tasks is the stopping rule; the three limits are what the
campaign's file says, each a number or null.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import places as P

import friday_agent
from friday_agent import common_package, cycle_five, cycle_host, development, libero_episode, library, quality_principles, sequence
from friday_agent.campaign import load_campaign
from friday_agent.ledger import UsageLedger

STARTS_RULE = ("the pinned release's own setup for this benchmark: things placed for a seed (init_mode seeded); the development seeds are {low} to {high}, of which {first} is the one "
               "start of a first program and {listed} are registered as the development starts a trial may begin from; the seeds {check_low} to {check_high} are kept for a check on "
               "unseen starts and are not used; the seeds {held_low} to {held_high} are held out and are started from by no plan")
SCORING = {
    "evaluator": "friday_agent.handling, evaluation version 8, with its two registered readings", "evaluation_file": "handling.v8.json",
    "readings": {"primary": "evaluation version 8", "sensitivity": "release_tip_measured_and_not_scored", "reported": "paired counts by task and arm; the cases that differ with their measured angle, on the host's side"},
    "criteria": {"primary_outcome": "the benchmark's goal holds at the end, the placed thing (when the task places one) is released, at rest and upright or flat as registered, and the verdict of the primary reading is clean"},
    "completion_told_to_roles": "evaluation.json: complete (the benchmark's own predicate at the end of the episode)",
}
REQUIRED = ("tag", "round", "by", "instructions", "suite", "tasks", "cycle_harness", "identity_rule", "library_compatibility", "matched_runs", "draw", "starts", "tokens", "terms")


def configured() -> dict[str, Any]:
    told = P.experiment()
    missing = [key for key in REQUIRED if key not in told]
    if missing:
        raise SystemExit(f"experiment.yaml lacks: {', '.join(missing)} (deploy/campaign.example.yaml shows every entry)")
    if not isinstance(told["instructions"], list) or not told["instructions"] or any("FILL IN" in str(line) for line in told["instructions"]):
        raise SystemExit("experiment.yaml: `instructions` says where the authorization of this experiment is recorded; the template's line is still there")
    if not P.pool_known(told["suite"]):
        raise SystemExit(f"experiment.yaml: the framework registers no pool `{told['suite']}` (friday_agent.libero_episode.POOLS: {', '.join(libero_episode.POOLS)}; several joined by '+' are one pool under framework 0.55.0 and later)")
    own = P.own_terms(told)
    if (own is not None) != P.CAMPAIGN_FILE.is_file():
        raise SystemExit("experiment.yaml and the campaign do not agree: a campaign of its own has its campaign.yaml (written by `campaign init`) and names `campaign`; "
                         "one made in the earlier form has none and names `ledger`")
    if type(told["tasks"]) is not int or told["tasks"] < 1:
        raise SystemExit("experiment.yaml: `tasks` is the number of tasks of the sequence, a whole number above zero")
    return told


def own_now(told: dict[str, Any]) -> dict[str, Any]:
    """What the campaign's own configuration and ledger hold now (a campaign of its own)."""
    from friday_agent.cycle_core import load_named_campaign

    own, made = P.own_terms(told), P.record()["campaign_configuration"]
    named = {key: made[key] for key in ("file", "sha256", "name", "limits", "schema_version", "terms_of")}
    if own["name"] != named["name"] or own["limits"] != named["limits"]:
        raise SystemExit(f"experiment.yaml names the campaign `{own['name']}` with the limits {own['limits']}, and the campaign was made as `{named['name']}` with {named['limits']}: "
                         "the name and the limits are the first line of the ledger and are not changed; a campaign with other ones is made anew")
    loaded = load_named_campaign(P.CAMPAIGN_FILE, named)
    if loaded is None:
        raise SystemExit(f"{P.CAMPAIGN_FILE} is not the file `campaign init` wrote (its digest, its name or its limits differ): nothing is registered with it")
    led = P.own_ledger()
    told_now = led.campaign_summary()
    for key, value in (("model", loaded["experiment"]["model"]), ("effort", loaded["experiment"]["effort"])):
        if told["tokens"].get(key) != value:
            raise SystemExit(f"experiment.yaml: `tokens.{key}` is {told['tokens'].get(key)!r}, and the sessions of this campaign run with {value!r} (the registered value, which a campaign of its own keeps)")
    if told["tokens"].get("ceiling") != own["limits"]["tokens"]:
        raise SystemExit(f"experiment.yaml: `tokens.ceiling` is {told['tokens'].get('ceiling')!r} and `campaign.limits.tokens` is {own['limits']['tokens']!r}: the campaign has one token ceiling, or none")
    return {"own": True, "configuration": named, "campaign_of_the_first_line": led.entries[0]["campaign"], "limits": told_now["limits"], "authorized": told_now["authorized"], "started_at": told_now["started_at"],
            "closed": told_now["closed"], "blocked": list(led.blocked), "usage_before_this_sequence": told_now["usage"], "model": loaded["experiment"]["model"], "effort": loaded["experiment"]["effort"],
            "step_budget_of_an_episode": loaded["episode_limits"]["step_budget"], "episode_wall_clock_s": loaded["episode_limits"]["wall_clock_s"]}


def seeds(told: dict[str, Any]) -> dict[str, Any]:
    drawn = told["draw"]
    if drawn.get("text_file"):
        path = Path(drawn["text_file"]).expanduser()
        if not path.is_absolute():
            path = P.HOME / path
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        return {"seed": int(digest[:16], 16), "instance_seed": int(digest[16:32], 16), "ordinary_seed": int(digest[32:48], 16), "file": str(path), "file_sha256": digest,
                "rule": "the first 64 bits of the SHA-256 of the operator's verbatim copy of the instruction that authorizes the experiment, a file written before anything of the pool was read for this "
                        "sequence; for the scene of an instruction that several tasks share, the second 64 bits; for the ordinary development start of a task, the third 64 bits"}
    if any(type(drawn.get(key)) is not int for key in ("seed", "instance_seed", "ordinary_seed")):
        raise SystemExit("experiment.yaml: `draw` names a text file (`text_file`) or three whole numbers (`seed`, `instance_seed`, `ordinary_seed`)")
    return {"seed": drawn["seed"], "instance_seed": drawn["instance_seed"], "ordinary_seed": drawn["ordinary_seed"], "rule": "three numbers the experiment's configuration names, fixed before the draw"}


def labels(told: dict[str, Any]) -> dict[str, str]:
    tag = told["tag"]
    return {"label": f"{tag}-L0", "library": f"library-{tag}", "dir": f"sequence-{tag}"}


def ledger_now(told: dict[str, Any]) -> dict[str, Any]:
    led = UsageLedger.open(P.LEDGER, campaign=load_campaign(P.campaign_file()))
    account, number = told["ledger"]["account"], int(told["ledger"]["clock_round"])
    scope = led.scopes.get(account)
    return {"account": account, "registered": scope is not None, **({} if scope is None else {"ceiling_tokens": scope["ceiling_tokens"], "bounded_by": scope["bounded_by"], "spent_tokens_before_this_sequence": scope["spent_tokens"],
                                                                                             "sessions_before_this_sequence": scope["sessions"]}),
            "development_round": led.development_round, "round_wanted": number, "round_ready": led.development_round_ready, "resets_of_the_round_before_this_sequence": led.development_round_resets,
            "round_ends_at": led.development_round_ends_at, "blocked": list(led.blocked), "campaign_of_the_first_line": led.entries[0]["campaign"],
            "cumulative_allowance": {"allowance_tokens": led.allowance_tokens, "spent_tokens": led.spent_tokens, "what": "the frozen configuration's own count, which a session of a scoped account neither draws on nor consults"}}


def tool_names(suite: str) -> list[str]:
    """The names of the public tools a program has, from the real adapter of a plan of the pool; nothing is built or reset."""
    # Framework 0.55.0: a pool may be made of several suites; the tools are those of a plan of its first one (every suite of the pinned release has the same public tools).
    prefix = (libero_episode.pool_terms(suite)["prefixes"][0] if hasattr(libero_episode, "pool_terms") else libero_episode.POOLS[suite]["prefix"]) + "-"
    plan = next(plan for name, plan in sorted(libero_episode.plans().items()) if name.startswith(prefix))
    return list(development._real_documentation(plan)[1])


def terms_of(told: dict[str, Any], drawn: dict[str, Any]) -> dict[str, Any]:
    given = json.loads(json.dumps(told["terms"]))
    pilot = given["pilot"]
    pilot.setdefault("curator", {}).setdefault("requests", cycle_five.REQUESTS)
    pilot.setdefault("late", {}).setdefault("revisions", cycle_five.LATE_REVISIONS)
    pilot["ordinary"] = {"seed": drawn["ordinary_seed"], "reruns": int((pilot.get("ordinary") or {}).get("reruns", cycle_five.ORDINARY_RERUNS))}
    given.setdefault("scene_requests", {"near_m": list(cycle_five.NEAR_M), "apart_m": list(cycle_five.APART_M), "between": list(cycle_five.BETWEEN), "pair_retries": cycle_five.PAIR_RETRIES,
                                        "reselections": cycle_five.RESELECTIONS})
    if told.get("proposer_harness") == 2:
        # Framework 0.52.0: the gaps the host tries for a placement by outline, and whether a trial may carry one change during its episode; both are told to the Proposer.
        given["scene_requests"].setdefault("near_gap_m", list(cycle_five.NEAR_GAP_M))
        given["scene_requests"].setdefault("apart_gap_m", list(cycle_five.APART_GAP_M))
        given["scene_requests"].setdefault("during", True)
    reference = P.HOST / P.EVALUATOR_REFERENCE
    given["scoring"] = {**SCORING, "reference": {"file": reference.name, "sha256": P.sha256(reference)}}
    given["score_script"] = "score.sh"
    given["matched_runs"] = told["matched_runs"]
    return given


def registration(preview: bool = False) -> dict[str, Any]:
    told, made = configured(), P.record()
    names, drawn = labels(told), seeds(told)
    tasks = sequence.pool(told["suite"])
    principles = quality_principles.record(int(told.get("quality_principles", 2)))
    own = P.own_terms(told) is not None
    distinct = len(sequence.distinct_instructions(tasks))
    # Framework 0.49.0: what the tasks are counted by, with how many were asked for and how many the pool has under the rule; a request
    # beyond that is refused here as it is at `init`. A framework tree before 0.49.0 counts distinct instructions and tags 26 tasks.
    later = P.later_terms(told)
    if own and not later["known"] and not 1 <= told["tasks"] <= min(len(sequence.TASK_LETTERS), distinct):
        raise SystemExit(f"experiment.yaml: `tasks` is {told['tasks']}; under this framework tree a sequence has between 1 and {min(len(sequence.TASK_LETTERS), distinct)} tasks (each is tagged with a letter and has an "
                         f"instruction of its own among the {distinct} distinct ones of the pool)")
    counted = later["counting"]
    by_id = counted is not None and counted["rule"] == "task_ids"
    held = own_now(told) if own else ledger_now(told)
    if own:
        # Before the authorization only a preview is made; a registration is written on a ledger on which something may start.
        refused = [reason for reason in held["blocked"] if not (preview and reason == "campaign_not_authorized")]
        if refused or held["closed"] or (not preview and not held["authorized"]):
            raise SystemExit("the campaign's ledger does not hold what a registration needs (authorized, not closed, nothing blocked): `campaign authorize`, then again. "
                             f"It holds: {json.dumps({key: held[key] for key in ('authorized', 'closed', 'blocked')})}")
    elif not held["registered"] or held["development_round"] != held["round_wanted"] or not held["round_ready"] or held["blocked"]:
        raise SystemExit("the ledger does not hold what the experiment names (`ledger.account` registered, `ledger.clock_round` authorized and ready, nothing blocked): `campaign authorize`, "
                         f"then again. It holds: {json.dumps(held, default=str)}")
    if not (P.HOST / names["library"] / "L0").exists():
        raise SystemExit("the empty library the sequence starts with is not released: `campaign register library`, then again")
    released = library.read_version(P.HOST / names["library"], "L0")
    scripts = P.host_scripts()
    record = cycle_host.host_record(scripts=scripts, world=P.WORLD)
    pool = libero_episode.pool_terms(told["suite"]) if hasattr(libero_episode, "pool_terms") else libero_episode.POOLS[told["suite"]]
    listed = P.task_list(told)      # framework 0.55.0: the tasks of the sequence as the experiment lists them, the first one first; None where it lists none
    seeds_listed = [int(seed) for seed in told["starts"]["seeds"]]
    first = int(told["starts"]["first"])
    if first not in seeds_listed or not all(pool["development_seeds"][0] <= seed <= pool["development_seeds"][1] for seed in seeds_listed):
        raise SystemExit(f"experiment.yaml: `starts.seeds` are development seeds of the pool ({pool['development_seeds'][0]} to {pool['development_seeds'][1]}) and hold `starts.first`")
    campaign = load_campaign(P.campaign_file())
    harness = int(told["cycle_harness"])
    # Framework 0.52.0: the version of what a Proposer is given. 1 where the experiment names none; 2 goes with the fifth version of the cycle's harness.
    proposer = told.get("proposer_harness", 1)
    if proposer not in cycle_five.PROPOSER_HARNESS_VERSIONS or type(proposer) is not int:
        raise SystemExit(f"experiment.yaml: `proposer_harness` is one of {list(cycle_five.PROPOSER_HARNESS_VERSIONS)}")
    if proposer == 2 and harness != 5:
        raise SystemExit("experiment.yaml: `proposer_harness: 2` goes with `cycle_harness: 5`")
    # Framework 0.53.0 (friday_agent.skill_account): whether a Curator compares skills of two tasks part by part and is given the host's account of a verified item.
    whole = told.get("whole_skills", False)
    if type(whole) is not bool:
        raise SystemExit("experiment.yaml: `whole_skills` is true or false")
    if whole and harness != 5:
        raise SystemExit("experiment.yaml: `whole_skills: true` goes with `cycle_harness: 5`")
    # Framework 0.56.0 (friday_agent.across_tasks): whether what another task's own skill showed since a decision brings that decision back to a Curator.
    across = told.get("evidence_across_tasks", False)
    if type(across) is not bool:
        raise SystemExit("experiment.yaml: `evidence_across_tasks` is true or false")
    if across and "evidence_across_tasks" not in sequence.TERMS_OF_EVERY_CYCLE:
        raise SystemExit(f"experiment.yaml: `evidence_across_tasks: true` is a term of framework 0.56.0 and later: this framework tree does not know it ({friday_agent.FRAMEWORK_VERSION})")
    if across and harness != 5:
        raise SystemExit("experiment.yaml: `evidence_across_tasks: true` goes with `cycle_harness: 5`")
    # Framework 0.57.0 (friday_agent.selective_review): whether a Curator chooses by a fixed rule which earlier decisions it looks at again.
    selective = told.get("selective_review", False)
    if type(selective) is not bool:
        raise SystemExit("experiment.yaml: `selective_review` is true or false")
    if selective and "selective_review" not in sequence.TERMS_OF_EVERY_CYCLE:
        raise SystemExit(f"experiment.yaml: `selective_review: true` is a term of framework 0.57.0 and later: this framework tree does not know it ({friday_agent.FRAMEWORK_VERSION})")
    if selective and not across:
        raise SystemExit("experiment.yaml: `selective_review: true` goes with `evidence_across_tasks: true`")
    # Framework 0.58.0 (the user, 2026-12-14, after the blind validation of 0.57.0). Three switches a sequence carries to every cycle it registers:
    # `function_scopes` (a claim of scope may be about a function of the library; a term of a cycle since 0.42.3 that no campaign could set until now),
    # `shared_already` (friday_agent.skill_account: a comparison may name what the library holds already as the smaller part two skills share) and
    # `look_evidence` (friday_agent.look_evidence: a look settles a question on what it read of every task it concerns; an open question is kept).
    switches = {}
    for name, since, goes_with in (("function_scopes", "0.58.0", None), ("shared_already", "0.58.0", ("whole_skills", whole)), ("look_evidence", "0.58.0", ("selective_review", selective))):
        switches[name] = told.get(name, False)
        if type(switches[name]) is not bool:
            raise SystemExit(f"experiment.yaml: `{name}` is true or false")
        if switches[name] and name not in sequence.TERMS_OF_EVERY_CYCLE:
            raise SystemExit(f"experiment.yaml: `{name}: true` is carried by a sequence to its cycles from framework {since} on: this framework tree does not ({friday_agent.FRAMEWORK_VERSION})")
        if switches[name] and harness != 5:
            raise SystemExit(f"experiment.yaml: `{name}: true` goes with `cycle_harness: 5`")
        if switches[name] and goes_with is not None and not goes_with[1]:
            raise SystemExit(f"experiment.yaml: `{name}: true` goes with `{goes_with[0]}: true`")
    if switches["look_evidence"] and not switches["function_scopes"]:
        raise SystemExit("experiment.yaml: `look_evidence: true` goes with `function_scopes: true`: a look that reassesses a function of the library hands its finding over as a claim of scope about that function")
    grasp_service(told)
    # Framework 0.54.0 (friday_agent.actor_start): the operator's starter, given beside the library to the session that prepares a task. No starter where the experiment names none.
    starter = told.get("actor_starter")
    if starter is not None:
        from friday_agent import actor_start

        if starter not in actor_start.STARTER_VERSIONS or type(starter) is not int:
            raise SystemExit(f"experiment.yaml: `actor_starter` is one of {list(actor_start.STARTER_VERSIONS)}; remove the line to give no starter")
        if int(told.get("actor_harness", 0)) < actor_start.HARNESS:
            raise SystemExit(f"experiment.yaml: `actor_starter` goes with `actor_harness: {actor_start.HARNESS}`")
    if own:
        limits = held["limits"]
        unset = [key for key in P.OWN_LIMITS if limits[key] is None]
        of_campaign = {
            "ledger_account": None,
            "campaign_configuration": dict(held["configuration"]),
            "stopping_rule": {"tasks": int(told["tasks"]), **({} if counted is None else {"counted": counted["rule"], "eligible_under_the_rule": counted["eligible"]}), "rule": f"the campaign ends when the boundary after task {int(told['tasks'])} is on record (friday_agent.sequence.Sequence.boundary); a task counts whatever its outcome, "
                                                                   "and one that used up its opportunities is recorded as unresolved (friday_agent.sequence.task_outcome)",
                              "campaign_wide_limits": limits, "limits_not_set": unset,
                              "what": "a limit that is null refuses nothing; one that is a number binds on the campaign's ledger (a token ceiling, a ceiling of episodes, a window in hours from the first session or episode)"},
            "development_clock": {"hours": limits["hours"], "development_episodes": limits["episodes"], "starts_at": campaign["development_clock"]["starts_at"],
                                  "what": "the campaign's own window and ceiling of episodes, each none when null; no round of the approved W0 configuration is used"},
            "tokens": {"ceiling": limits["tokens"], "account": None, "usage_on_the_ledger_before_this_sequence": {key: held["usage_before_this_sequence"][key] for key in ("sessions", "budget_tokens", "full_usage_tokens", "episodes")},
                       "counting": campaign["budget"]["counting"], "model": held["model"], "effort": held["effort"], "route": told["tokens"].get("route", "the subscription login of the model client's own configuration directory")},
            "episode_limits": {"step_budget": held["step_budget_of_an_episode"], "wall_clock_s": held["episode_wall_clock_s"], "what": "the registered limits of one episode, which a campaign of its own keeps"},
        }
    else:
        clock = next(entry for entry in campaign["development_clock"]["rounds"] if entry["round"] == held["development_round"])
        of_campaign = {
            "ledger_account": told["ledger"]["account"],
            "development_clock": {"round": held["development_round"], "hours": clock["hours"], "development_episodes": clock["development_episodes"], "resets_before_this_sequence": held["resets_of_the_round_before_this_sequence"],
                                  "ends_at": held["round_ends_at"], "what": "the terms of the round the frozen campaign configuration names; the window opens with the first development reset or the first session of an Actor"},
            "tokens": {"ceiling": told["tokens"].get("ceiling"), "account": told["ledger"]["account"], "account_before_this_sequence": {key: held.get(key) for key in ("spent_tokens_before_this_sequence", "sessions_before_this_sequence", "bounded_by", "ceiling_tokens")},
                       "cumulative_allowance_at_registration": held["cumulative_allowance"], "model": told["tokens"]["model"], "effort": told["tokens"]["effort"], "route": told["tokens"].get("route", "the subscription login of the model client's own configuration directory")},
        }
    return {
        "entry": "registration", "round": int(told["round"]), "by": told["by"], "registered_at": time.strftime("%F %T %Z"), "framework_version": friday_agent.FRAMEWORK_VERSION, "instructions": [str(line) for line in told["instructions"]],
        "what": f"a sequence of {int(told['tasks'])} tasks of the pool {told['suite']} that starts with an empty learned library and no helper file: each task one cycle of the cycle's harness, from an Actor's first working "
                "program through the host's ordinary start and the Proposer's questions to the Curator's candidates, with the next task chosen by a session that is given the library and the instructions that are left",
        "tag": told["tag"], "dir": names["dir"], "library_dir": names["library"], "suite": told["suite"], "tasks": int(told["tasks"]), "cycle_harness": harness,
        **({} if counted is None else {"task_counting": counted}), **({} if listed is None else {"task_list": listed}), **({"keep_after_verification": True} if later["keep_after_verification"] else {}),
        **({"keep_if_repair_fails": True} if later["keep_if_repair_fails"] else {}),
        **({"carry_forward": True} if later["carry_forward"] else {}),
        **({"actor_harness": int(told["actor_harness"])} if "actor_harness" in told else {}),
        **({"proposer_harness": int(told["proposer_harness"])} if "proposer_harness" in told else {}),      # framework 0.52.0
        **({"whole_skills": True} if whole else {}),      # framework 0.53.0
        **({"evidence_across_tasks": True} if across else {}),      # framework 0.56.0
        **({"selective_review": True} if selective else {}),      # framework 0.57.0
        **{name: True for name, on in switches.items() if on},      # framework 0.58.0
        **({"actor_starter": starter} if starter is not None else {}),      # framework 0.54.0
        "identity_rule": told["identity_rule"], "library_compatibility": bool(told["library_compatibility"]),
        "comparison": {"dimensions": list(sequence.DIMENSIONS), "preference": sequence.PREFERENCE, "what": "registered before the first draw; a short comparison in words by the session that chooses, no weights and no ranking of all pairs; no family is defined"},
        "pool": {"sha256": hashlib.sha256(json.dumps(tasks, sort_keys=True).encode("utf-8")).hexdigest(), "tasks": len(tasks), "from": "the definition files of the suite in the pinned checkout of ASPIRE v1.0 (third_party/LIBERO-PRO)"},
        "draw": {key: drawn[key] for key in ("seed", "instance_seed", "rule", "file", "file_sha256") if key in drawn}
                | {"of": "nothing: the experiment lists its tasks and names the first (`task_list`), so no first task is drawn; the seeds are those of the ordinary starts" if listed is not None else
                         "the task IDs of the pool in their order, each counting (friday_agent.sequence.first_task, counted by benchmark task ID); no scene is drawn apart" if by_id else
                         "the distinct instructions of the pool in the order of their text, an instruction that several scenes share counting once (friday_agent.sequence.first_task)"},
        "starts": {"rule": STARTS_RULE.format(low=pool["development_seeds"][0], high=pool["development_seeds"][1], first=first, listed=", ".join(str(seed) for seed in seeds_listed),
                                              check_low=pool["unseen_check_seeds"][0], check_high=pool["unseen_check_seeds"][1], held_low=pool["held_out_seeds"][0], held_high=pool["held_out_seeds"][1]),
                   "first_start": f"d{first}", "registered_development_seeds": seeds_listed},
        "initial_library": {"version": "L0", "label": names["label"], "snapshot_sha256": released["snapshot_sha256"],
                            "what": "the cold library (friday_agent.common_package.cold_library): one source file that defines nothing and an empty catalog"},
        "quality_principles": {"version": principles["version"], "sha256": principles["sha256"]},
        "preferences": "none", **of_campaign,
        "common_package": {"sha256": None, "what": "no common file: the sequence starts with an empty learned library"},
        "tools_unavailable_on_this_host": dict(told.get("tools_unavailable_on_this_host") or {}),
        "export_cache": str(P.HOST / "exports"), "export_workers": int(told.get("export_workers", 8)), "host_scripts": scripts, "world": str(P.WORLD),
        "terms": terms_of(told, drawn),
        "campaign": {"home": str(P.HOME), "made_at": made["made_at"], "checkout": made["checkout"], "framework": made["framework"], "ledger_first_line_names": held["campaign_of_the_first_line"],
                     "started_from": made["started_from"]},
        "evidence_terms": {"sealed": f"the seeds {pool['held_out_seeds'][0]} to {pool['held_out_seeds'][1]} are never run in this sequence",
                           "kinds_of_runs": "every run carries its kind, who chose it, and the versions of the program and of the library it ran"},
        "host_at_registration": {"sha256": record["sha256"], "framework_sources_sha256": record["framework_sources_sha256"], **grasp_service(told)},
    }


GRASP_TOOLS = ("generate_grasps", "select_grasp")


def grasp_service(told: dict[str, Any]) -> dict[str, Any]:
    """What this host gives the grasp-proposal tools, checked against what the experiment tells the roles of them (framework 0.59.0).

    A host whose settings name the service (`FRIDAY_GRASP_URL`) gives every episode a provider of `generate_grasps`; one that names
    none gives none. The roles are told which tools nothing on this host answers (`tools_unavailable_on_this_host`), so the two
    have to agree, and a named service has to answer when the campaign is registered. Whether a program calls the tools is the
    Actor's. A framework tree that does not know the provider is told nothing new, and nothing is recorded for it.
    """
    variable = getattr(libero_episode, "GRASP_VARIABLE", None)
    if variable is None:
        return {}
    url = (os.environ.get(variable) or "").strip() or None
    named = {name for names in (told.get("tools_unavailable_on_this_host") or {}).values() for name in names}
    if url is not None and named & set(GRASP_TOOLS):
        raise SystemExit(f"experiment.yaml: `tools_unavailable_on_this_host` says nothing on this host answers {', '.join(sorted(named & set(GRASP_TOOLS)))}, and the settings name the "
                         f"grasp-proposal service ({variable}): an episode would give the tools a provider the roles were told is not there. Take the entry out, or the setting.")
    if url is None and not set(GRASP_TOOLS) <= named:
        raise SystemExit(f"experiment.yaml: `tools_unavailable_on_this_host` does not name {' and '.join(GRASP_TOOLS)}, and the settings name no grasp-proposal service ({variable}): "
                         "the roles would be told that tools can be called which nothing on this host answers.")
    if url is not None and not libero_episode.port_answers(url):
        raise SystemExit(f"the settings name the grasp-proposal service at {url} and nothing answers there: a campaign that tells its roles the tools can be called is registered while it does")
    return {"grasp_service": {"url": url, "answered_at_registration": url is not None,
                              "what": "an episode of this host gives `generate_grasps` this provider and is refused while it is silent; whether a program calls it is the Actor's" if url else
                                      "none: the tools answer that their backend is not configured, and the roles are told so"}}


def preview() -> None:
    """The whole registration as `write` would write it now; nothing is written. Its time is the time of the preview."""
    told = registration(preview=True)
    counted = told.get("task_counting")
    print(json.dumps({"preview": True, "written": False, "would_be_written_to": str(P.registration()),
                      # Framework 0.49.0: the number of tasks asked for beside the number the pool has under the selected counting rule.
                      **({} if counted is None else {"tasks": {"requested": counted["requested"], "eligible_under_the_rule": counted["eligible"], "counted": counted["rule"], "what": counted["counts"],
                                                               "tasks_in_the_pool": counted["tasks_in_the_pool"], "distinct_instructions_in_the_pool": counted["distinct_instructions_in_the_pool"]},
                                                     "keep_after_verification": bool(told.get("keep_after_verification")),
                                                     # Framework 0.50.0: whether the hand-over that makes a repair may say that the library is kept if the repair still fails.
                                                     "keep_if_repair_fails": bool(told.get("keep_if_repair_fails")),
                                                     # Framework 0.51.0: whether the host carries a round forward and names the session that corrects a refused hand-over.
                                                     "carry_forward": bool(told.get("carry_forward"))}),
                      "registration": told}, indent=1, default=str))


def show() -> None:
    told = configured()
    names = labels(told)
    own = P.own_terms(told) is not None
    brief: dict[str, Any] = {"campaign": str(P.HOME), "framework_version": friday_agent.FRAMEWORK_VERSION, "ledger": own_now(told) if own else ledger_now(told), "registration": str(P.registration()), "registration_exists": P.registration().exists(),
                             "library_exists": (P.HOST / names["library"] / "L0").exists(), "draw": {key: value for key, value in seeds(told).items() if key != "rule"}}
    if brief["library_exists"] and (not brief["ledger"]["blocked"] or brief["ledger"]["blocked"] == ["campaign_not_authorized"] if own else brief["ledger"]["registered"] and brief["ledger"]["round_ready"]):
        made = registration(preview=True) if own else registration()
        if own:
            brief.update({key: made[key] for key in ("campaign_configuration", "stopping_rule")})
        brief.update({key: made[key] for key in ("tag", "dir", "library_dir", "suite", "tasks", "cycle_harness", "identity_rule", "library_compatibility", "initial_library", "ledger_account", "pool")})
        brief.update({key: made[key] for key in ("task_counting", "keep_after_verification", "keep_if_repair_fails", "carry_forward") if key in made})
        brief["actor_harness"] = made.get("actor_harness", "the framework's default for the cycle's harness")
        brief["proposer_harness"] = made.get("proposer_harness", 1)
        brief["whole_skills"] = bool(made.get("whole_skills"))
        brief["evidence_across_tasks"] = bool(made.get("evidence_across_tasks"))
        brief["selective_review"] = bool(made.get("selective_review"))
        brief.update({name: bool(made.get(name)) for name in ("function_scopes", "shared_already", "look_evidence")})      # framework 0.58.0
        brief["actor_starter"] = made.get("actor_starter")
        brief["terms"] = {key: made["terms"][key] for key in ("limits", "pilot", "scene_requests", "matched_runs", "score_script")}
        brief["host_sha256"] = made["host_at_registration"]["sha256"]
    print(json.dumps(brief, indent=1, default=str))


def make_library() -> None:
    from friday_agent.rehearsal import places

    told = configured()
    names = labels(told)
    where = places(P.ROOT, P.CONFIG, P.LEDGER)
    done = []
    if not (P.HOST / "dev" / "packages" / names["label"]).exists():
        source = P.HOST / f"{names['dir']}-cold-source"
        if source.exists():
            shutil.rmtree(source)
        tools = tool_names(told["suite"])
        common_package.cold_library(source, tool_names=tools)
        development.register_package(where, names["label"], source, by=told["by"], note="the cold library the sequence starts with, written by friday_agent.common_package.cold_library", tool_names=tools)
        shutil.rmtree(source)
        done.append(f"package {names['label']} registered")
    if not (P.HOST / names["library"] / "L0").exists():
        library.release_initial(P.HOST / names["library"], "L0", P.HOST / "dev" / "packages" / names["label"], label=names["label"], by=told["by"], note="the empty library the sequence starts with: it shares no skill and defines no function")
        done.append("version L0 released")
    record = library.read_version(P.HOST / names["library"], "L0")
    package = P.HOST / names["library"] / "L0" / library.PACKAGE_DIR
    print(json.dumps({"done": done or ["nothing: the library is on record"], "files": sorted(path.name for path in package.iterdir()), "shared_skills": record["shared_skills"],
                      "functions": sorted(library.package_functions(package)), "snapshot_sha256": record["snapshot_sha256"]}, indent=1))


def write() -> None:
    target = P.registration()
    if target.exists():
        raise SystemExit(f"{target} exists: a registration is written once")
    told = registration()
    target.write_text(json.dumps(told, indent=1), encoding="utf-8")
    target.chmod(0o600)
    print(json.dumps({"registration": str(target), "sha256": P.sha256(target), "registered_at": told["registered_at"], "framework": told["framework_version"], "dimensions": told["comparison"]["dimensions"],
                      "draw": {key: told["draw"][key] for key in ("seed", "instance_seed")}, "ordinary_seed": told["terms"]["pilot"]["ordinary"]["seed"], "pool_sha256": told["pool"]["sha256"],
                      "account": told["tokens"].get("account_before_this_sequence"), "campaign_configuration": told.get("campaign_configuration"), "stopping_rule": told.get("stopping_rule"),
                      "clock": told["development_clock"], "host_sha256": told["host_at_registration"]["sha256"],
                      "terms": {"library_compatibility": told["library_compatibility"], "matched_runs": told["terms"]["matched_runs"], "identity_rule": told["identity_rule"], "cycle_harness": told["cycle_harness"],
                                "actor_harness": told.get("actor_harness"), "proposer_harness": told.get("proposer_harness", 1), "whole_skills": bool(told.get("whole_skills")), "evidence_across_tasks": bool(told.get("evidence_across_tasks")),
                                "selective_review": bool(told.get("selective_review")),
                                **{name: bool(told.get(name)) for name in ("function_scopes", "shared_already", "look_evidence")},
                                "actor_starter": told.get("actor_starter"),
                                **{key: told[key] for key in ("task_counting", "keep_after_verification", "keep_if_repair_fails", "carry_forward") if key in told}},
                      "next": "`campaign do` opens the sequence and draws the first task"}, indent=1, default=str))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "show"
    if command not in ("show", "preview", "library", "write"):
        raise SystemExit("register show | preview | library | write")
    {"show": show, "preview": preview, "library": make_library, "write": write}[command]()
