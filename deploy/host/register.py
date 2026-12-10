"""The registration of a campaign's sequence of tasks, which starts with an empty learned library. Host side, CPU.

    deploy/friday campaign register show       what would be registered, and what the ledger holds; nothing is written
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
"""

from __future__ import annotations

import hashlib
import json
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
REQUIRED = ("tag", "round", "by", "instructions", "suite", "tasks", "cycle_harness", "identity_rule", "library_compatibility", "matched_runs", "draw", "starts", "ledger", "tokens", "terms")


def configured() -> dict[str, Any]:
    told = P.experiment()
    missing = [key for key in REQUIRED if key not in told]
    if missing:
        raise SystemExit(f"experiment.yaml lacks: {', '.join(missing)} (deploy/campaign.example.yaml shows every entry)")
    if not isinstance(told["instructions"], list) or not told["instructions"] or any("FILL IN" in str(line) for line in told["instructions"]):
        raise SystemExit("experiment.yaml: `instructions` says where the authorization of this experiment is recorded; the template's line is still there")
    if told["suite"] not in libero_episode.POOLS:
        raise SystemExit(f"experiment.yaml: the framework registers no pool `{told['suite']}` (friday_agent.libero_episode.POOLS: {', '.join(libero_episode.POOLS)})")
    return told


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
    prefix = libero_episode.POOLS[suite]["prefix"] + "-"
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
    reference = P.HOST / P.EVALUATOR_REFERENCE
    given["scoring"] = {**SCORING, "reference": {"file": reference.name, "sha256": P.sha256(reference)}}
    given["score_script"] = "score.sh"
    given["matched_runs"] = told["matched_runs"]
    return given


def registration() -> dict[str, Any]:
    told, made = configured(), P.record()
    names, drawn = labels(told), seeds(told)
    tasks = sequence.pool(told["suite"])
    principles = quality_principles.record(int(told.get("quality_principles", 2)))
    held = ledger_now(told)
    if not held["registered"] or held["development_round"] != held["round_wanted"] or not held["round_ready"] or held["blocked"]:
        raise SystemExit("the ledger does not hold what the experiment names (`ledger.account` registered, `ledger.clock_round` authorized and ready, nothing blocked): `campaign authorize`, "
                         f"then again. It holds: {json.dumps(held, default=str)}")
    if not (P.HOST / names["library"] / "L0").exists():
        raise SystemExit("the empty library the sequence starts with is not released: `campaign register library`, then again")
    released = library.read_version(P.HOST / names["library"], "L0")
    scripts = P.host_scripts()
    record = cycle_host.host_record(scripts=scripts, world=P.WORLD)
    pool = libero_episode.POOLS[told["suite"]]
    seeds_listed = [int(seed) for seed in told["starts"]["seeds"]]
    first = int(told["starts"]["first"])
    if first not in seeds_listed or not all(pool["development_seeds"][0] <= seed <= pool["development_seeds"][1] for seed in seeds_listed):
        raise SystemExit(f"experiment.yaml: `starts.seeds` are development seeds of the pool ({pool['development_seeds'][0]} to {pool['development_seeds'][1]}) and hold `starts.first`")
    campaign = load_campaign(P.campaign_file())
    clock = next(entry for entry in campaign["development_clock"]["rounds"] if entry["round"] == held["development_round"])
    harness = int(told["cycle_harness"])
    return {
        "entry": "registration", "round": int(told["round"]), "by": told["by"], "registered_at": time.strftime("%F %T %Z"), "framework_version": friday_agent.FRAMEWORK_VERSION, "instructions": [str(line) for line in told["instructions"]],
        "what": f"a sequence of {int(told['tasks'])} tasks of the pool {told['suite']} that starts with an empty learned library and no helper file: each task one cycle of the cycle's harness, from an Actor's first working "
                "program through the host's ordinary start and the Proposer's questions to the Curator's candidates, with the next task chosen by a session that is given the library and the instructions that are left",
        "tag": told["tag"], "dir": names["dir"], "library_dir": names["library"], "suite": told["suite"], "tasks": int(told["tasks"]), "cycle_harness": harness,
        **({"actor_harness": int(told["actor_harness"])} if "actor_harness" in told else {}),
        "identity_rule": told["identity_rule"], "library_compatibility": bool(told["library_compatibility"]),
        "comparison": {"dimensions": list(sequence.DIMENSIONS), "preference": sequence.PREFERENCE, "what": "registered before the first draw; a short comparison in words by the session that chooses, no weights and no ranking of all pairs; no family is defined"},
        "pool": {"sha256": hashlib.sha256(json.dumps(tasks, sort_keys=True).encode("utf-8")).hexdigest(), "tasks": len(tasks), "from": "the definition files of the suite in the pinned checkout of ASPIRE v1.0 (third_party/LIBERO-PRO)"},
        "draw": {key: drawn[key] for key in ("seed", "instance_seed", "rule", "file", "file_sha256") if key in drawn}
                | {"of": "the distinct instructions of the pool in the order of their text, an instruction that several scenes share counting once (friday_agent.sequence.first_task)"},
        "starts": {"rule": STARTS_RULE.format(low=pool["development_seeds"][0], high=pool["development_seeds"][1], first=first, listed=", ".join(str(seed) for seed in seeds_listed),
                                              check_low=pool["unseen_check_seeds"][0], check_high=pool["unseen_check_seeds"][1], held_low=pool["held_out_seeds"][0], held_high=pool["held_out_seeds"][1]),
                   "first_start": f"d{first}", "registered_development_seeds": seeds_listed},
        "initial_library": {"version": "L0", "label": names["label"], "snapshot_sha256": released["snapshot_sha256"],
                            "what": "the cold library (friday_agent.common_package.cold_library): one source file that defines nothing and an empty catalog"},
        "quality_principles": {"version": principles["version"], "sha256": principles["sha256"]},
        "preferences": "none", "ledger_account": told["ledger"]["account"],
        "common_package": {"sha256": None, "what": "no common file: the sequence starts with an empty learned library"},
        "tools_unavailable_on_this_host": dict(told.get("tools_unavailable_on_this_host") or {}),
        "export_cache": str(P.HOST / "exports"), "export_workers": int(told.get("export_workers", 8)), "host_scripts": scripts, "world": str(P.WORLD),
        "development_clock": {"round": held["development_round"], "hours": clock["hours"], "development_episodes": clock["development_episodes"], "resets_before_this_sequence": held["resets_of_the_round_before_this_sequence"],
                              "ends_at": held["round_ends_at"], "what": "the terms of the round the frozen campaign configuration names; the window opens with the first development reset or the first session of an Actor"},
        "tokens": {"ceiling": told["tokens"].get("ceiling"), "account": told["ledger"]["account"], "account_before_this_sequence": {key: held.get(key) for key in ("spent_tokens_before_this_sequence", "sessions_before_this_sequence", "bounded_by", "ceiling_tokens")},
                   "cumulative_allowance_at_registration": held["cumulative_allowance"], "model": told["tokens"]["model"], "effort": told["tokens"]["effort"], "route": told["tokens"].get("route", "the subscription login of the model client's own configuration directory")},
        "terms": terms_of(told, drawn),
        "campaign": {"home": str(P.HOME), "made_at": made["made_at"], "checkout": made["checkout"], "framework": made["framework"], "ledger_first_line_names": held["campaign_of_the_first_line"],
                     "started_from": made["started_from"]},
        "evidence_terms": {"sealed": f"the seeds {pool['held_out_seeds'][0]} to {pool['held_out_seeds'][1]} are never run in this sequence",
                           "kinds_of_runs": "every run carries its kind, who chose it, and the versions of the program and of the library it ran"},
        "host_at_registration": {"sha256": record["sha256"], "framework_sources_sha256": record["framework_sources_sha256"]},
    }


def show() -> None:
    told = configured()
    names = labels(told)
    brief: dict[str, Any] = {"campaign": str(P.HOME), "framework_version": friday_agent.FRAMEWORK_VERSION, "ledger": ledger_now(told), "registration": str(P.registration()), "registration_exists": P.registration().exists(),
                             "library_exists": (P.HOST / names["library"] / "L0").exists(), "draw": {key: value for key, value in seeds(told).items() if key != "rule"}}
    if brief["library_exists"] and brief["ledger"]["registered"] and brief["ledger"]["round_ready"]:
        made = registration()
        brief.update({key: made[key] for key in ("tag", "dir", "library_dir", "suite", "tasks", "cycle_harness", "identity_rule", "library_compatibility", "initial_library", "ledger_account", "pool")})
        brief["actor_harness"] = made.get("actor_harness", "the framework's default for the cycle's harness")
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
                      "account": told["tokens"]["account_before_this_sequence"], "clock": told["development_clock"], "host_sha256": told["host_at_registration"]["sha256"],
                      "terms": {"library_compatibility": told["library_compatibility"], "matched_runs": told["terms"]["matched_runs"], "identity_rule": told["identity_rule"], "cycle_harness": told["cycle_harness"],
                                "actor_harness": told.get("actor_harness")}, "next": "`campaign do` opens the sequence and draws the first task"}, indent=1, default=str))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "show"
    if command not in ("show", "library", "write"):
        raise SystemExit("register show | library | write")
    {"show": show, "library": make_library, "write": write}[command]()
