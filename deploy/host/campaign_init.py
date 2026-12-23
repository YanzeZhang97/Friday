"""The run state of a new campaign: its directory, its run root, its ledger, the evaluator's two host-side files, its launchers. Host side, CPU.

    deploy/friday campaign init --evaluator DIR [--experiment FILE] [--by WHO]
    deploy/friday campaign authorize --by WHO --note WHERE
    deploy/friday campaign ledger

`init` starts from nothing: it reads no earlier ledger, no earlier registration, no run root and no reference archive. What it
needs from outside the repository is the evaluator's two host-side files (DIR holds `handling_reference.v4.json`, the registered
reference of the evaluator, and `motion_reference.json`, which the episode runner wants registered on a run root before its first
development episode). Their values are the host's and are not in the repository; their digests are pinned in deploy/pins/pins.env
and checked here.

The ledger. The frozen framework accepts one campaign configuration (friday_agent.campaign.validate_campaign: the approved W0
configuration, to the value), so the ledger `init` opens is a new, empty ledger *of that configuration*: its first line names that
campaign and its allowance. `init` writes that first line and nothing else. `authorize` writes the entries without which no
development episode and no session of a role may start on such a ledger, on the terms the frozen configuration names and the
experiment's configuration chose among them (`ledger.account`, `ledger.clock_round`): the rounds before the chosen one entered as
not run on this ledger, the chosen round authorized and declared ready, the account registered. They are the operator's entries of
the user's authorization, so `authorize` wants who gives them and where the authorization is recorded. See deploy/CAMPAIGN.md,
"What the frozen framework fixes".

A campaign of its own (framework 0.48.0; experiment.yaml names `campaign` and no `ledger`). `init` writes <campaign>/campaign.yaml
from the experiment's configuration: the campaign's own name, its three limits (a token ceiling, a ceiling of episodes, a window in
hours: each a number, or null for none) and where it is recorded. The model, the roles, the access route and the limits of an
episode are not in that file: the framework holds them to the approved W0 values. The ledger `init` opens is the campaign's own:
its first line names the campaign and its limits, and no round and no account of W0 is on it. `authorize` writes one entry, the
operator's entry of the user's authorization, before which no session and no episode starts. experiment.yaml has to name the
campaign before `init` (`init --experiment FILE`, or the file put into the directory first): the name and the limits are the first
line of the ledger, and are not changed afterwards. See deploy/CAMPAIGN.md, "A campaign of its own".
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
import time
from pathlib import Path

import places as P

LAUNCHER = """#!/bin/bash
# Written by `deploy/friday campaign init` on {at}. Not edited: the logic is the checkout's ({entry}).
# {what}
export FRIDAY_CAMPAIGN_DIR={home}
{config}[ -z "${{GPU:-}}" ] || export FRIDAY_RENDER_GPU="$GPU"
exec {entry} campaign {command} "$@"
"""


def quoted(text: str) -> str:
    return "'" + str(text).replace("'", "'\\''") + "'"


CAMPAIGN_HEAD = """# The configuration of the campaign `{name}`: written by `deploy/friday campaign init` on {at}, from experiment.yaml.
# Not edited: the first line of the ledger holds this name and these limits, and every registration names this file by its digest.
# What it keeps of `{terms}` (the model and the roles, the access route, what a monitor may use, the bounds of a search, the limits
# of an episode) is held to the approved values by the framework and is not written here (friday_agent.campaign.own_campaign).
"""


def ledger():
    return P.own_ledger()


def write_campaign_file(own: dict, *, by: str, at: str) -> dict:
    """Write <campaign>/campaign.yaml, the configuration of a campaign of its own, once; the framework says what is wrong with it."""
    import yaml

    from friday_agent import campaign as campaigns

    if not hasattr(campaigns, "own_campaign"):
        raise SystemExit("experiment.yaml names a campaign of its own (`campaign`), which this framework tree does not know: that form is of framework 0.48.0 and later. "
                         "A frozen tree before it takes the earlier form (`ledger`: a round and an account of the approved W0 configuration)")
    told = P.experiment()
    sources = [str(line) for line in told.get("instructions") or ()] + [f"deploy/friday campaign init, from {P.EXPERIMENT.name} (SHA-256 {P.sha256(P.EXPERIMENT)})"]
    source = {"schema_version": campaigns.OWN_SCHEMA, "campaign": own["name"], "terms_of": campaigns.OWN_TERMS_OF, "limits": dict(own["limits"]), "recorded": {"date": at[:10], "by": by, "sources": sources}}
    problems = campaigns.own_source_problems(source)
    if problems:
        raise SystemExit("experiment.yaml: `campaign` is no campaign of its own: " + "; ".join(problems))
    P.CAMPAIGN_FILE.write_text(CAMPAIGN_HEAD.format(name=own["name"], at=at, terms=campaigns.OWN_TERMS_OF) + yaml.safe_dump(source, sort_keys=False, allow_unicode=True), encoding="utf-8")
    P.CAMPAIGN_FILE.chmod(0o400)
    return {"file": str(P.CAMPAIGN_FILE), "sha256": P.sha256(P.CAMPAIGN_FILE), "name": own["name"], "limits": dict(own["limits"]), "schema_version": campaigns.OWN_SCHEMA, "terms_of": campaigns.OWN_TERMS_OF}


def ledger_told() -> dict:
    led = ledger()
    head = led.entries[0]
    if getattr(led, "own", False):
        told = led.campaign_summary()
        return {"file": str(P.LEDGER), "entries": len(led.entries), "campaign_of_the_first_line": head["campaign"], "limits": told["limits"], "authorized": told["authorized"], "started_at": told["started_at"],
                "ends_at": told["ends_at"], "closed": told["closed"], "elapsed_s": told["elapsed_s"], "usage": told["usage"], "blocked": list(led.blocked), "open_sessions": list(led.open_sessions),
                "episode_refused_now": list(led.development_reset_refusal()), "rounds_and_accounts_of_w0": "none: the ledger is the campaign's own"}
    return {"file": str(P.LEDGER), "entries": len(led.entries), "campaign_of_the_first_line": head["campaign"], "allowance_tokens": led.allowance_tokens, "spent_tokens": led.spent_tokens,
            "blocked": list(led.blocked), "development_round": led.development_round, "round_ready": led.development_round_ready, "round_started_at": led.development_round_started_at,
            "round_ends_at": led.development_round_ends_at, "round_resets": led.development_round_resets, "rounds_entered_as_not_run": len(led.development_rounds_not_run),
            "accounts": led.scopes, "open_sessions": list(led.open_sessions), "reset_refused_now": list(led.development_reset_refusal())}


def write_launchers(at: str) -> dict[str, str]:
    entry = P.DEPLOY / "friday"
    named = os.environ.get("FRIDAY_CONFIG_FILE") or ""
    config = f"export FRIDAY_CONFIG={quoted(named)}\n" if named else ""
    what = {"dev.sh": ("dev", "friday_agent.development on this campaign's run root, configuration directory and ledger; GPU=<index> names the rendering device."),
            "score.sh": ("score", "score.sh RUN PLACED_FILE: the registered evaluator on one run of this campaign (CPU).")}
    P.TOOLS.mkdir(parents=True, exist_ok=True, mode=0o700)
    found = {}
    for name, (command, text) in what.items():
        path = P.TOOLS / name
        path.write_text(LAUNCHER.format(at=at, entry=quoted(entry), home=quoted(P.HOME), config=config, command=command, what=text), encoding="utf-8")
        path.chmod(0o700)
        found[name] = P.sha256(path)
    return found


def evaluator_files(source: Path) -> dict:
    from friday_agent import libero_episode

    told = {}
    reference = source / P.EVALUATOR_REFERENCE
    motion = source / P.MOTION_REFERENCE
    for path in (reference, motion):
        if not path.is_file():
            raise SystemExit(f"--evaluator: {path} is not there (deploy/CAMPAIGN.md, 'The evaluator's two host-side files')")
    pinned = P.pin("PIN_EVALUATOR_REFERENCE_SHA256")
    if P.sha256(reference) != pinned:
        raise SystemExit(f"--evaluator: {reference.name} is not the registered reference of the evaluator (SHA-256 {P.sha256(reference)}; deploy/pins/pins.env names {pinned})")
    target = P.HOST / P.EVALUATOR_REFERENCE
    shutil.copyfile(reference, target)
    target.chmod(0o600)
    told["evaluator_reference"] = {"file": str(target), "sha256": P.sha256(target)}
    digest = libero_episode.register_motion_reference(P.ROOT, json.loads(motion.read_text(encoding="utf-8")))
    pinned = P.pin("PIN_MOTION_REFERENCE_SHA256")
    if digest != pinned:
        raise SystemExit(f"--evaluator: {motion.name} is not the registered motion reference (SHA-256 as registered {digest}; deploy/pins/pins.env names {pinned})")
    told["motion_reference"] = {"file": str(P.HOST / P.MOTION_REFERENCE), "sha256": digest}
    return told


def init(options: argparse.Namespace) -> int:
    if P.RECORD.exists():
        raise SystemExit(f"{P.HOME} holds a campaign already ({P.RECORD.name}): a campaign is made once")
    if P.HOME.exists() and any(path.name not in ("experiment.yaml",) for path in P.HOME.iterdir()):
        raise SystemExit(f"{P.HOME} is not empty: a campaign is made in a directory of its own")
    repository = P.DEPLOY.parent.resolve()
    if repository in P.HOME.resolve().parents or P.HOME.resolve() == repository:
        raise SystemExit(f"{P.HOME} is inside the checkout: the run state of a campaign is kept outside the repository")
    # What the experiment names is read before anything is made: a campaign of its own has its name and its limits in the first line
    # of its ledger, so the file has to name them now (`--experiment FILE`, or experiment.yaml put into the directory first).
    import yaml

    source = options.experiment if options.experiment is not None else (P.EXPERIMENT if P.EXPERIMENT.exists() else P.DEPLOY / "campaign.example.yaml")
    if options.experiment is not None and P.EXPERIMENT.exists():
        raise SystemExit(f"{P.EXPERIMENT} exists and --experiment names another file")
    named = yaml.safe_load(Path(source).read_text(encoding="utf-8"))
    if not isinstance(named, dict):
        raise SystemExit(f"{source} is not a mapping")
    try:
        P.own_terms(named)
    except SystemExit as refused:
        raise SystemExit(f"{refused}\n({source}: copy deploy/campaign.example.yaml, name the campaign and its limits, and give the copy with `init --experiment FILE`)") from None
    # Framework 0.49.0: the number of tasks is checked against what the pool has under the experiment's counting rule before anything is
    # made, so a sequence that asks for more never has a campaign, a ledger or a registration.
    later = P.later_terms(named)
    framework = P.framework()
    registered = P.registered_fingerprints()
    frozen = registered.get(framework["version"]) == framework["code_hash"]
    if not frozen and not options.rehearsal:
        why = "its code is not the code registered for that version (an edited tree)" if framework["version"] in registered else "no fingerprint is registered for that version"
        raise SystemExit(f"the framework tree {framework['tree']} says {framework['version']}, and {why}: a campaign runs a registered frozen version (deploy/pins/pins.env); "
                         "`--rehearsal` makes a campaign that says it is none")
    at = time.strftime("%F %T %Z")
    for directory in (P.HOME, P.ROOT, P.HOST, P.HOST / "dev" / "packages", P.HOST / "scenes", P.PUBLIC, P.ROOT / "workspaces", P.TOOLS, P.LOGS):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(P.HOME, stat.S_IRWXU)
    if options.experiment is not None:
        shutil.copyfile(options.experiment, P.EXPERIMENT)
    elif not P.EXPERIMENT.exists():
        shutil.copyfile(P.DEPLOY / "campaign.example.yaml", P.EXPERIMENT)
    P.EXPERIMENT.chmod(0o600)
    own = P.own_terms()
    configuration = None if own is None else write_campaign_file(own, by=options.by, at=at)
    evaluator = evaluator_files(Path(options.evaluator))
    held = ledger_told()          # opens the ledger: its first line, and nothing else
    launchers = write_launchers(at)
    told = {
        "entry": "campaign", "made_at": at, "by": options.by, "home": str(P.HOME), "rehearsal": bool(options.rehearsal),
        "checkout": {"path": str(repository), **P.checkout()}, "framework": {**framework, "registered_frozen_version": frozen},
        "campaign_configuration": {**configuration, "what": "the campaign's own configuration: its name and its three limits; the ledger was opened under it and every registration names it"}
        if configuration is not None else
        {"file": str(P.campaign_file()), "sha256": P.sha256(P.campaign_file()), "name": held["campaign_of_the_first_line"],
         "what": "the one configuration the frozen framework accepts; the experiment's own terms are in experiment.yaml and in the registration made from it"},
        "run_root": str(P.ROOT), "ledger": str(P.LEDGER), "model_configuration_directory": str(P.CONFIG), "tools": str(P.TOOLS), "launchers": launchers,
        "simulator_adapter": {"file": str(P.WORLD), "sha256": P.sha256(P.WORLD)}, **evaluator,
        "started_from": "nothing: no earlier ledger, registration, run root or reference archive was read",
    }
    P.RECORD.write_text(json.dumps(told, indent=1), encoding="utf-8")
    P.RECORD.chmod(0o600)
    print(json.dumps({"campaign": str(P.HOME), "framework": framework["version"], "registered_frozen_version": frozen, "checkout": told["checkout"], "ledger": held,
                      "evaluator": evaluator, "launchers": sorted(launchers), "experiment": str(P.EXPERIMENT),
                      **({} if configuration is None else {"campaign_configuration": configuration}),
                      **({} if later["counting"] is None else {"tasks": later["counting"], "keep_after_verification": later["keep_after_verification"], "keep_if_repair_fails": later["keep_if_repair_fails"], "carry_forward": later["carry_forward"]}),
                      "next": "fill in experiment.yaml; `campaign authorize` (the operator's entries of the user's authorization); `campaign register library`, then `write`"
                      if configuration is None else "`campaign register library` and `campaign register preview` (CPU; nothing starts); `campaign authorize` is the operator's entry of the user's authorization, then `campaign register write`"},
                     indent=1, default=str))
    return 0


def authorize_own(options: argparse.Namespace) -> int:
    """The operator's one entry of the user's authorization on the ledger of a campaign of its own."""
    if not options.by.strip() or not options.note.strip():
        raise SystemExit("authorize: --by says who enters it, --note where the user's authorization is recorded")
    led = ledger()
    done = []
    if not led.campaign_authorized:
        led.authorize_campaign(by=options.by, note=options.note, checkpoint=("campaign_made_by_deploy_friday_campaign_init", "evaluator_files_checked_against_their_pins"),
                               framework_version=P.record()["framework"]["version"])
        done.append(f"the campaign {led.entries[0]['campaign']} authorized")
    print(json.dumps({"done": done or ["nothing: the entry is on the ledger"], "limits": led.campaign_limits,
                      "what": "a limit that is null refuses nothing; one that is a number binds. The campaign starts with its first session or episode, and a window is counted from there",
                      "ledger": ledger_told()}, indent=1, default=str))
    return 0


def authorize(options: argparse.Namespace) -> int:
    from friday_agent.campaign import load_campaign
    from friday_agent.ledger import UsageLedger

    P.record()
    if P.CAMPAIGN_FILE.is_file():
        return authorize_own(options)
    terms = P.experiment()["ledger"]
    account, number = terms["account"], int(terms["clock_round"])
    campaign = load_campaign(P.campaign_file())
    named = {entry["round"] for entry in campaign["development_clock"].get("rounds", ())}
    accounts = {entry["name"]: entry for entry in campaign["budget"].get("scoped_accounts", ())}
    if number not in named or account not in accounts:
        raise SystemExit(f"the frozen campaign configuration names no round {number} or no account `{account}`: experiment.yaml chooses among the rounds and accounts it names "
                         f"(rounds {min(named)} to {max(named)}; accounts {', '.join(sorted(accounts))})")
    if not options.by.strip() or not options.note.strip():
        raise SystemExit("authorize: --by says who enters it, --note where the user's authorization is recorded")
    done = []

    def led() -> UsageLedger:
        return UsageLedger.open(P.LEDGER, campaign=campaign)

    now = led()
    if now.development_round is not None and now.development_round != number:
        raise SystemExit(f"the ledger is at round {now.development_round}: it cannot be brought to round {number}")
    if now.development_round is None:
        skipped = [value for value in range(2, number) if value not in now.development_rounds_not_run]
        for value in skipped:
            led().record_round_not_run(value, by=options.by, note=f"a new ledger of a new campaign: round {value} of the frozen configuration belongs to another ledger and is not run on this one. {options.note}")
        if skipped:
            done.append(f"rounds {skipped[0]} to {skipped[-1]} entered as not run on this ledger")
        led().authorize_development_round(number, by=options.by, note=options.note)
        done.append(f"round {number} authorized")
    if not led().development_round_ready:
        told = P.record()
        led().declare_round_ready(by=options.by, note=options.note, checkpoint=("campaign_made_by_deploy_friday_campaign_init", "evaluator_files_checked_against_their_pins"), framework_version=told["framework"]["version"])
        done.append(f"round {number} declared ready")
    if account not in led().scopes:
        led().register_scope(account, by=options.by, note=options.note)
        done.append(f"account {account} registered")
    terms = next(entry for entry in campaign["development_clock"]["rounds"] if entry["round"] == number)
    print(json.dumps({"done": done or ["nothing: the entries are on the ledger"], "round": {key: terms[key] for key in ("round", "hours", "development_episodes", "starts_at")},
                      "account": {key: accounts[account].get(key) for key in ("name", "ceiling_tokens", "bounded_by")}, "ledger": ledger_told()}, indent=1, default=str))
    return 0


def resume(options: argparse.Namespace) -> int:
    """The operator's word that a campaign whose ledger a session's end stopped goes on (a usage limit of the login that has reset, a new login).

    The rule is the ledger's (`UsageLedger.resume`): it is refused when the ledger is not stopped, and it lifts the stop and nothing else:
    an allowance that is used up, a limit of the campaign or a session that is still open refuse as before.
    """
    if not options.by.strip() or not options.note.strip():
        raise SystemExit("resume: --by says who enters it, --note why the campaign goes on (what stopped it, and what has changed)")
    P.record()
    led = ledger()
    stopped = [reason for reason in led.blocked if reason.startswith("stopped:")]
    if not stopped:
        raise SystemExit(f"the ledger is not stopped: nothing is entered (what refuses a start now: {list(led.blocked) or 'nothing'})")
    led.resume(by=options.by, note=options.note)
    print(json.dumps({"done": [f"the stop is lifted: {', '.join(stopped)}"], "nothing_starts_now_because": list(ledger().blocked)}, indent=1, default=str))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    made = commands.add_parser("init")
    made.add_argument("--evaluator", required=True, type=Path, help="the directory that holds the evaluator's two host-side files")
    made.add_argument("--experiment", type=Path, help="the experiment's configuration (default: a copy of deploy/campaign.example.yaml to fill in)")
    made.add_argument("--by", default="the operator", help="who makes the campaign")
    made.add_argument("--rehearsal", action="store_true", help="a campaign on a framework tree that is no registered frozen version; its record says so")
    entered = commands.add_parser("authorize")
    entered.add_argument("--by", required=True)
    entered.add_argument("--note", required=True)
    commands.add_parser("ledger")
    lifted = commands.add_parser("resume")
    lifted.add_argument("--by", required=True)
    lifted.add_argument("--note", required=True)
    options = parser.parse_args()
    if options.command == "resume":
        return resume(options)
    if options.command == "init":
        return init(options)
    if options.command == "authorize":
        return authorize(options)
    P.record()
    print(json.dumps(ledger_told(), indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
