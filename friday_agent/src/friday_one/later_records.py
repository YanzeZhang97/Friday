"""Readers of the fields framework 1.0.1 added to a campaign's records, for the report; each says so where a record of 1.0 lacks the field.

Two kinds of answer are kept apart: a count that is zero, and :data:`~friday_one.task_account.NOT_ON_RECORD`, which is no count. Where the same
fact can be made again from what 1.0 kept (a monitor's checks, a compaction in a turn's stream, the outcome class of a question),
it is, and ``source`` says ``made_again``. Files are only read, and nothing here is told to a role.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import library_use, observed, questions, retested
from .task_account import NOT_ON_RECORD, answers, calls, check_rows, json_of, lines_of, stage_of

FIELD, MADE_AGAIN = "field", "made_again"
RETRIEVAL = ("lib_index", "lib_find", "lib_card", "lib_source", "search", "show", "similar_code", "overlaps", "worklist")
ROLES = ("actor", "proposer", "curator")


# ------------------------------------------------------------------------------------------------ monitors, by stage
def monitors(directory: Path | str, runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The checks of the task's monitors by stage, from each run's ``monitor`` field, else from its public record by the same function. ``without_a_working_monitor``:
    monitors were called and every call raised, in the whole task; ``stages``: the same by stage."""
    by_stage: dict[str, dict[str, Any]] = {}
    for run in runs:
        outputs = run["outputs"]
        if run["class"] == "look" or not run.get("name") or not isinstance(outputs.get("run"), Mapping):
            continue
        one = outputs.get("monitor") if isinstance(outputs.get("monitor"), Mapping) else None
        source = FIELD if one is not None else MADE_AGAIN
        one = one if one is not None else observed.monitor_of(Path(directory) / "run-root" / "public" / str(run["name"]))
        role, stage = (str(run["sid"]).split(":") + ["", ""])[1], stage_of(run["sid"])
        into = by_stage.setdefault(f"{role}:{stage}", {"runs": 0, "runs_without_a_record": 0, "runs_with_checks": 0, "checks": 0, "raised": 0, "ran": 0, "answered": 0, "acted": 0, "source": {}})
        into["runs"] += 1
        if one is None:
            into["runs_without_a_record"] += 1
            continue
        into["source"][source] = into["source"].get(source, 0) + 1
        into["runs_with_checks"] += bool(one.get("checks"))
        for key in ("checks", "raised", "ran", "answered", "acted"):
            into[key] += int(one.get(key) or 0)
    total = {key: sum(one[key] for one in by_stage.values()) for key in ("runs", "runs_with_checks", "checks", "raised", "ran", "answered", "acted")}
    void = [stage for stage, one in by_stage.items() if one["checks"] and one["raised"] == one["checks"]]
    return {"total": total, "stages": by_stage, "stages_without_a_working_monitor": void, "without_a_working_monitor": bool(total["checks"]) and total["raised"] == total["checks"]}


# ------------------------------------------------------------------------------------------------ services, sizes, the client
def services(runs: Sequence[Mapping[str, Any]]) -> dict[str, Any] | str:
    """Calls of the perception and motion services in the runs that say so, and how many raised, by service."""
    held = [run["outputs"]["services"] for run in runs if isinstance(run["outputs"].get("services"), Mapping)]
    if not held:
        return NOT_ON_RECORD
    raised: Counter[str] = Counter()
    for one in held:
        raised.update({str(name): int(value) for name, value in (one.get("raised") or {}).items()})
    return {"runs": len(held), "calls": sum(int(one.get("calls") or 0) for one in held), "raised": dict(raised)}


def client(directory: Path | str, k: int, role: str, events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The role's turns: answers in each, compactions, answers cut at the client's limit. The step of a turn holds the last two from 1.0.1 on; for an
    earlier record they are read from the kept stream and transcripts."""
    said, turns = answers(directory, k, role), {}
    begun: dict[str, float] = {}
    for event in events:
        sid = str(event.get("step") or "")
        if not sid.startswith(f"turn:{role}:"):
            continue
        if event.get("kind") == "step_started":
            begun.setdefault(sid, float(event["time"]))
        elif event.get("kind") == "step_done":
            outputs, a, b = event.get("outputs") or {}, begun.get(sid, float(event["time"])), float(event["time"])
            turns[sid] = {"answers": sum(a <= one["time"] <= b for one in said) if said else NOT_ON_RECORD,
                          **{key: outputs[key] if key in outputs else NOT_ON_RECORD for key in ("compactions", "response_limit_hits")}}
    kept = observed.client_events(directory, k, role)
    by_field = bool(turns) and all(one["compactions"] != NOT_ON_RECORD for one in turns.values())
    held = [item for one in turns.values() for item in one["compactions"]] if by_field else kept["compactions"]
    return {"turns": turns, "compactions": held, "compactions_from": FIELD if by_field else MADE_AGAIN if turns else None,
            "answers_cut": sum(int(one["response_limit_hits"] or 0) for one in turns.values()) if turns and all(one["response_limit_hits"] != NOT_ON_RECORD for one in turns.values()) else kept["answers_cut_at_the_output_maximum"]}


# ------------------------------------------------------------------------------------------------ the Actor's checks, probes and plans
def checks(directory: Path | str, k: int, events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Checks passed and refused over the stages, the reasons of the refused ones, repeats, and the dry calls of the monitor, in all and ``by_stage``.
    ``of_stage``: the one stage the log of single checks is of, where it does not cover every stage; None where it does."""
    state = json_of(Path(directory) / "tasks" / f"T{k}" / "actor" / "host" / "actor" / "state.json")
    if not isinstance(state, Mapping):
        return {"told": NOT_ON_RECORD}
    count: Counter[str] = Counter()
    for one in (*(state.get("earlier") or ()), state):
        count.update({key: int((one.get("checks") or {}).get(key) or 0) for key in ("passed", "refused")})
    log = state.get("check_log")
    kinds = Counter(str(event.get("kind")) for event in events)
    later = isinstance(log, list)  # the state of 1.0.1: where it has the list, an event that is not there did not happen
    whole = check_rows(state)

    def told(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        return {"refused_by_reason": dict(Counter(str(row.get("refusals")) for row in rows if row.get("refusals"))),
                "monitor_dry": dict(Counter(str((row.get("monitor") or {}).get("conclusion")) for row in rows))}

    return {"passed": count["passed"], "refused": count["refused"], "of_stage": None if whole is not None else state.get("stage"),
            **(told(log) if later else {"refused_by_reason": NOT_ON_RECORD, "monitor_dry": NOT_ON_RECORD}),
            "by_stage": NOT_ON_RECORD if whole is None else {str(stage): told([row for row in whole if row["stage"] == stage]) for stage in dict.fromkeys(row["stage"] for row in whole)},
            **{name: kinds.get(kind, 0) if later else NOT_ON_RECORD for name, kind in (("repeated_checks", "actor_check_repeated"), ("repeated_runs", "actor_run_repeated"),
                                                                                       ("dry_calls_without_an_answer", "actor_monitor_dry_failed"), ("steps_lost", "actor_step_lost"), ("practice_granted", "practice_granted"))}}


def plans(directory: Path | str, runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Of the Actor's own valid runs that ended without the goal, those whose planner found no sequence, and why
    (:func:`friday_one.plan_diagnosis.diagnose`, a function of the public record: the same for a record of 1.0)."""
    from . import forms, plan_diagnosis

    told: dict[str, Any] = {"runs_read": 0, "without_a_sequence": 0, "kinds": {}, "not_read": 0}
    for run in runs:
        outputs = run["outputs"]
        if run["class"] not in ("practice", "verdict") or not outputs.get("valid") or (outputs.get("verdict") or {}).get("completed"):
            continue
        try:
            found = plan_diagnosis.diagnose(forms.planner_rows(Path(directory) / "run-root" / "public" / str(run["name"])))
        except Exception:  # noqa: BLE001 - a run whose rows cannot be read is counted, not guessed
            told["not_read"] += 1
            continue
        told["runs_read"] += 1
        if found is not None:
            told["without_a_sequence"] += 1
            told["kinds"][found["kind"]] = told["kinds"].get(found["kind"], 0) + 1
    return told


# ------------------------------------------------------------------------------------------------ the Proposer's questions
def proposer(directory: Path | str, k: int, task: str, events: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The outcome classes, the reconstruction from the log, whether what was set on a surface came to rest there, and whether the change
    a retest was to make came. None for a task without a challenge."""
    if not any(str(event.get("kind")).startswith("proposer_") for event in events):
        return None
    counted = questions.outcome_counts(events, task)
    retests = [event for event in events if event.get("kind") == "retest_read"]
    # a record of 1.0 does not say whether a retest's change came: read then from the Host's own summary of the run, where it is there
    look = retested.reader(directory)
    again = retested.account(events, task, look=look)
    of_run = {str(row["run"]): row["change"] for item in again["counterexamples"].values() for row in item["retests"]} | {str(row["run"]): row["change"] for item in again["revisions"] for row in item["retests"]}
    word = {retested.MADE: True, retested.NOT_AS_ASKED: True, retested.HOW_IT_CAME_UNKNOWN: True, retested.AFTER_THE_TASK: True, retested.DID_NOT_COME: False,
            **dict.fromkeys(retested.BY_ITS_FAILURE, False), retested.NOT_ASKED: None}
    made = [event["change_made"] if "change_made" in event else word.get(of_run.get(str(event.get("run"))), NOT_ON_RECORD) for event in retests if event.get("start_kind") not in ("registered", "ordinary")]
    chain = questions.attribution(events, task, look=look)
    scenes = lines_of(Path(directory) / "tasks" / f"T{k}" / "proposer" / "host" / "proposer" / "scenes.jsonl")
    field = any("outcome" in event for event in events if event.get("kind") == "proposer_trial_read")
    return {"outcomes": counted, "outcomes_from": FIELD if field else MADE_AGAIN, "rested": questions.rested_counts(events, scenes, task), "attribution": {"ok": chain["ok"], "problems": chain["problems"]},
            "counterexamples_tested_again": again["counts"], "considered": questions.considered(events, task),
            "diversity": questions.diversity(events, [task]),
            "retests": {"read": len(retests), "from_a_registered_start": len(retests) - len(made), "change_came": sum(one is True for one in made), "change_never_came": sum(one is False for one in made), "no_change_asked": sum(one is None for one in made),
                        "not_on_record": sum(one == NOT_ON_RECORD for one in made)}}


# ------------------------------------------------------------------------------------------------ the library
def retrieval(directory: Path | str, k: int) -> dict[str, dict[str, int]]:
    """How often each role read the library, by tool. A call is a question asked of the library, not a use of what it answered."""
    told = {}
    for role in ROLES:
        count = Counter(str(row["tool"]) for row in calls(directory, k, role) if row["tool"] in RETRIEVAL)
        if count:
            told[role] = dict(count)
    return told


def library_used(events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What the Actor's programs did with the library (:mod:`friday_one.library_use`), in counts: of each submission with a verdict, and of the program the task ended with."""
    end = next((event["outputs"]["library_use"] for event in reversed(events) if event.get("kind") == "step_done" and str(event.get("step")).endswith("host:candidates")
                and isinstance((event.get("outputs") or {}).get("library_use"), Mapping)), NOT_ON_RECORD)
    return {"submissions": [{"label": event.get("label"), **library_use.counts(event)} for event in events if event.get("kind") == library_use.EVENT], "at_the_end": end}


def relinks(task_events: Mapping[int, Sequence[Mapping[str, Any]]], log: Sequence[Mapping[str, Any]], runs: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """The final programs' links with the final library (steps ``F:T<k>:relink``), wherever the log keeps them, and the control runs of programs as adopted."""
    rows = {}
    for event in (*log, *(event for events in task_events.values() for event in events)):
        sid = str(event.get("step") or "")
        if event.get("kind") == "step_done" and sid.startswith("F:") and sid.endswith(":relink"):
            outputs = event.get("outputs") or {}
            fit = outputs.get("compatibility") if isinstance(outputs.get("compatibility"), Mapping) else {}
            rows[sid.split(":")[1]] = {"outcome": outputs.get("outcome") or ("linked" if outputs.get("bundle") else NOT_ON_RECORD), "verdict": fit.get("verdict", NOT_ON_RECORD), "changed": len(fit["changed"]) if "changed" in fit else NOT_ON_RECORD,
                                       **({"ran": fit["handed"]["ran"], "numbers_moved": len(fit["handed"]["numbers"])} if "handed" in fit else {})}
    controls = {T: sum(run["class"] == "final_control" for run in told) for T, told in runs.items()}
    return {"by_task": rows, "failed_once": sum(event.get("kind") == "relink_failed" for event in log), "control_runs": {T: count for T, count in controls.items() if count}}


def library_history(directory: Path | str) -> dict[str, Any] | str:
    """Entries offered, added, changed and withdrawn at each release (:func:`friday_one.curation.history.timeline`)."""
    from .curation import history

    try:
        rows = history.timeline(Path(directory) / "store")
    except Exception as error:  # noqa: BLE001 - a store without a release, or of an unknown form
        return f"{NOT_ON_RECORD}: {type(error).__name__}"
    told: dict[str, dict[str, int]] = {}
    for row in rows:
        into = told.setdefault(f"L{row['release']}" if isinstance(row["release"], int) else str(row["release"]), {"entries": 0, "offered": 0, "changed": 0})
        into["entries"] += 1
        into["offered"] += bool(row.get("offered"))
        into["changed"] += bool(row.get("changed"))
    return told


# ------------------------------------------------------------------------------------------------ what a run and a task take
def record_bytes(episodes: Mapping[str, Mapping[str, Any]], runs: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any] | str:
    """Bytes of the runs' records by class, from the episodes' index (1.0.1); the runs without the field are counted apart."""
    told: dict[str, dict[str, int]] = {}
    for one in runs.values():
        for run in one:
            if run["class"] == "look" or not run.get("name"):
                continue
            size, into = (episodes.get(str(run["name"])) or {}).get("record_bytes"), told.setdefault(run["class"], {"runs": 0, "without_the_field": 0, "bytes": 0})
            into["runs"] += 1
            into["without_the_field"] += size is None
            into["bytes"] += int(size or 0)
    return told if any(one["runs"] > one["without_the_field"] for one in told.values()) else NOT_ON_RECORD


def forecast_of(directory: Path | str) -> dict[str, Any]:
    """The forecast of the open tasks (:mod:`friday_one.forecast`), as the disk is when the report is made; or why none is given."""
    from . import forecast
    from .config import Campaign

    try:
        return {"told": forecast.of(Campaign.load(directory))}
    except Exception as error:  # noqa: BLE001 - this framework does not load every earlier registration
        return {"told": NOT_ON_RECORD, "why": f"{type(error).__name__}: {str(error)[:300]}"}


# ------------------------------------------------------------------------------------------------ all of it
def of_tasks(directory: Path | str, opened: Sequence[Mapping[str, Any]], log: Sequence[Mapping[str, Any]], task_events: Mapping[int, Sequence[Mapping[str, Any]]],
             runs: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    per_task = {}
    for one in opened:
        T, k, events = one["T"], one["k"], one["events"]
        per_task[T] = {"monitors": monitors(directory, one["runs"]), "services": services(one["runs"]), "client": {role: client(directory, k, role, events) for role in ROLES},
                       "checks": checks(directory, k, events), "probes": sum(row["tool"] == "probe" for role in ROLES for row in calls(directory, k, role)), "plans": plans(directory, one["runs"]),
                       "proposer": proposer(directory, k, one["task"], events), "retrieval": retrieval(directory, k),
                       "library_used": library_used(events)}
    return {"per_task": per_task, "relinks": relinks(task_events, log, runs), "library_history": library_history(directory),
            "tasks_without_a_working_monitor": [T for T, one in per_task.items() if one["monitors"]["without_a_working_monitor"]]}


def _said(value: Any) -> str:
    if value == NOT_ON_RECORD:
        return "not on record"
    if isinstance(value, Mapping):
        return ", ".join(f"{str(key).replace('_', ' ')} {_said(item)}" for key, item in value.items()) or "none"
    return "—" if value is None else str(value)


def lines(told: Mapping[str, Any]) -> list[str]:
    out = ["## Records of framework 1.0.1, and what an earlier record answers of them", "", "### Monitors, by task and stage", ""]
    void = told["tasks_without_a_working_monitor"]
    if void:
        out += [f"**Executed without a working monitor: {', '.join(void)}.** Every check of every run of these tasks raised.", ""]
    out += ["| task | role and stage | runs | with checks | checks | raised | runs in which it ran / answered / acted | |", "|---|---|---|---|---|---|---|---|"]
    for T, one in told["per_task"].items():
        for stage, item in one["monitors"]["stages"].items():
            word = "no working monitor" if stage in one["monitors"]["stages_without_a_working_monitor"] else ""
            out.append(f"| {T} | {stage.replace(':', ' ')} | {item['runs']} | {item['runs_with_checks']} | {item['checks']} | {item['raised']} | {item['ran']} / {item['answered']} / {item['acted']} | {word} |")
    out += ["", "### Turns, checks and plans", "", "| task | answers of each role | compactions of the context (tokens before to after) | answers cut | checks passed / refused | refused, by reason | dry calls of the monitor | repeated checks / runs | probes | own runs without a sequence |", "|---|---|---|---|---|---|---|---|---|---|"]
    for T, one in told["per_task"].items():
        said = {role: sum(turn["answers"] for turn in item["turns"].values()) for role, item in one["client"].items() if item["turns"] and all(turn["answers"] != NOT_ON_RECORD for turn in item["turns"].values())}
        check = one["checks"]
        part = f" (of {check['of_stage']} only)" if check.get("of_stage") and check["monitor_dry"] != NOT_ON_RECORD else ""
        shrunk = "; ".join(f"{role} {_said(row.get('tokens_before'))} to {_said(row.get('tokens_after'))}" for role, item in one["client"].items() for row in item["compactions"])
        out.append(f"| {T} | {_said(said)} | {shrunk or 'none'} | {sum(item['answers_cut'] for item in one['client'].values())} | {_said(check.get('passed', NOT_ON_RECORD))} / {_said(check.get('refused', NOT_ON_RECORD))} | "
                   f"{_said(check.get('refused_by_reason', NOT_ON_RECORD))}{part} | {_said(check.get('monitor_dry', NOT_ON_RECORD))}{part} | {_said(check.get('repeated_checks', NOT_ON_RECORD))} / {_said(check.get('repeated_runs', NOT_ON_RECORD))} | {one['probes']} | "
                   f"{one['plans']['without_a_sequence']} of {one['plans']['runs_read']}{' (' + _said(one['plans']['kinds']) + ')' if one['plans']['kinds'] else ''} |")
    out += ["", "Calls of the services: " + "; ".join(f"{T} {_said(one['services'])}" for T, one in told["per_task"].items()) + ".", ""]
    asked = {T: one["proposer"] for T, one in told["per_task"].items() if one["proposer"]}
    if asked:
        out += ["### The Proposer's trials", "", "| task | trials | their classes | hypotheses tested | what was set on a surface | retests of a scene: the change came / never / none asked / not on record; from a registered start | rebuilt from the log |", "|---|---|---|---|---|---|---|"]
        for T, one in asked.items():
            count, retest = one["outcomes"], one["retests"]
            out.append(f"| {T} | {count['trials']} | {_said({key: value for key, value in count['trial'].items() if value})} | {count['hypotheses_tested']} | {_said({key: value for key, value in one['rested'].items() if key not in ('trials', 'named') and value})} | "
                       f"{retest['change_came']} / {retest['change_never_came']} / {retest['no_change_asked']} / {retest['not_on_record']}; {retest['from_a_registered_start']} | {'yes' if one['attribution']['ok'] else 'with ' + str(len(one['attribution']['problems'])) + ' remarks'} |")
        weighed = {T: one["considered"] for T, one in asked.items()}
        out += ["", "What the Proposer weighed, from the Host's record of its calls (no role writes it): proposals refused and not asked later in the same words, questions it could not express, scenes that stood and were not "
                "proposed; and every assumption it named that no run tested.", "",
                *(f"- {T}: {one['counts']['asked']} asked, {one['counts']['refused']} refused ({one['counts']['refused_and_never_asked']} not asked later), {one['counts']['not_expressible']} not expressible, "
                  f"{sum(item['scenes']['stood_and_not_proposed'] for item in one['rounds'])} scenes that stood and were not proposed; {one['counts']['assumptions_not_tested']} assumptions not tested"
                  + (": " + "; ".join(f"“{item['assumption']}” ({item['because']})" for item in one["not_tested"]) if one["not_tested"] else "") + "." for T, one in weighed.items())]
        out += ["", *(f"- {T}, a remark on the record: {problem}." for T, one in asked.items() for problem in one["attribution"]["problems"]), ""]
    out += ["### Reading the library", "", "Calls by tool; a call is a question, not a use.", ""] + [f"- {T}: " + ("; ".join(f"{role} {_said(count)}" for role, count in one["retrieval"].items()) or "none") for T, one in told["per_task"].items()]
    out += ["", "What the program a task ended with did with the library it was written under, read by the Host: "
            + "; ".join(f"{T} {_said(one['library_used']['at_the_end'])}" for T, one in told["per_task"].items()) + "."]
    grown = told["library_history"]
    out += ["", "Releases (entries; offered; changed): " + (_said(NOT_ON_RECORD) if not isinstance(grown, Mapping) else "; ".join(f"{label} {one['entries']}, {one['offered']}, {one['changed']}" for label, one in grown.items()) or "none") + "."]
    link = told["relinks"]
    if link["by_task"]:
        out += ["", "Final programs linked with the final library: " + "; ".join(f"{T} {_said(one)}" for T, one in link["by_task"].items()) + f". Links that failed once: {link['failed_once']}. Control runs: {_said(link['control_runs'])}."]
    size = told["record_bytes"]
    out += ["", "Bytes of the runs' records, from the episodes' index: " + ("not on record" if size == NOT_ON_RECORD else "; ".join(f"{name} {one['bytes'] / 1e9:.2f} GB in {one['runs'] - one['without_the_field']} of {one['runs']} runs" for name, one in size.items())) + "."]
    ahead = told["forecast"]
    if ahead["told"] == NOT_ON_RECORD:
        out += ["", f"No forecast: {ahead['why']}."]
    else:
        given = ahead["told"]
        each = "; ".join(f"{name.replace('_', ' ')} {given[name]['a_task']:,} a task ({given[name]['least']:,}–{given[name]['most']:,}), {given[name]['still_at_the_mean']:,} still at the mean" for name in ("wall_h", "budget_tokens", "episodes", "record_gb") if name in given)
        out += ["", f"Forecast (tokens as charged) from {given['closed']} closed tasks for the {given['still']} still to come: {each or 'nothing is known yet'}."]
    return out + [""]
